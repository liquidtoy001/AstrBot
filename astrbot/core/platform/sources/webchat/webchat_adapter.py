import asyncio
import os
import time
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from astrbot import logger
from astrbot.core import db_helper
from astrbot.core.astr_agent_runtime.permission_mode import (
    set_conversation_permission_mode,
)
from astrbot.core.db.po import PlatformMessageHistory
from astrbot.core.message.components import InteractiveView, Json
from astrbot.core.message.interactive_ui import view_store
from astrbot.core.message.message_event_result import MessageChain
from astrbot.core.platform import (
    AstrBotMessage,
    MessageMember,
    MessageType,
    Platform,
    PlatformMetadata,
)
from astrbot.core.platform.agent_wakeup_event import AgentWakeupEvent
from astrbot.core.platform.astr_message_event import (
    MessageSesion,
    streaming_response_event,
)
from astrbot.core.utils.astrbot_path import get_astrbot_data_path
from astrbot.core.utils.session_lock import session_lock_manager

from ...register import register_platform_adapter
from .message_parts_helper import (
    message_chain_to_storage_message_parts,
    parse_webchat_message_parts,
)
from .request_flags import (
    resolve_webchat_chat_options,
    resolve_webchat_request_flags,
)
from .webchat_event import WebChatMessageEvent
from .webchat_queue_mgr import WebChatQueueMgr, webchat_queue_mgr

# MessageChain.type set by send_message_to_user when a sub-agent sends it.
SUBAGENT_MESSAGE_CHAIN_TYPE = "subagent_message"


async def _extract_conversation_id(session_id: str) -> str:
    """Resolve the conversation in a WebChat session identifier.

    Args:
        session_id: Raw conversation ID or a qualified WebChat session ID.

    Returns:
        The raw conversation ID used for delivery and history.
    """
    parts = session_id.split("!", 2)
    if len(parts) != 3 or parts[0] != "webchat":
        return session_id
    _, owner, conversation_id = parts
    if "!" not in conversation_id:
        return conversation_id

    # Either the account name or the conversation ID can contain the separator.
    candidate = conversation_id
    while True:
        session = await db_helper.get_platform_session_by_id(candidate)
        if session and session.platform_id == "webchat" and session.creator == owner:
            return candidate
        thread = await db_helper.get_webchat_thread_by_id(candidate)
        if thread and thread.creator == owner:
            return candidate
        segment, separator, candidate = candidate.partition("!")
        if not separator:
            return conversation_id
        owner = f"{owner}!{segment}"


class QueueListener:
    def __init__(
        self,
        webchat_queue_mgr: WebChatQueueMgr,
        callback: Callable,
        stop_event: asyncio.Event,
    ) -> None:
        self.webchat_queue_mgr = webchat_queue_mgr
        self.callback = callback
        self.stop_event = stop_event

    async def run(self) -> None:
        """Register callback and keep adapter task alive."""
        self.webchat_queue_mgr.set_listener(self.callback)
        try:
            await self.stop_event.wait()
        finally:
            await self.webchat_queue_mgr.clear_listener()


@register_platform_adapter("webchat", "webchat", support_ui_interaction=True)
class WebChatAdapter(Platform):
    def __init__(
        self,
        platform_config: dict,
        platform_settings: dict,
        event_queue: asyncio.Queue,
    ) -> None:
        super().__init__(platform_config, event_queue)

        self.settings = platform_settings
        self.imgs_dir = os.path.join(get_astrbot_data_path(), "webchat", "imgs")
        self.attachments_dir = Path(get_astrbot_data_path()) / "attachments"
        os.makedirs(self.imgs_dir, exist_ok=True)
        self.attachments_dir.mkdir(parents=True, exist_ok=True)

        self.metadata = PlatformMetadata(
            name="webchat",
            description="webchat",
            id="webchat",
            support_proactive_message=True,
            support_ui_interaction=True,
        )
        self._shutdown_event = asyncio.Event()
        self._webchat_queue_mgr = webchat_queue_mgr

    async def send_by_session(
        self,
        session: MessageSesion,
        message_chain: MessageChain,
    ) -> None:
        conversation_id = await _extract_conversation_id(session.session_id)
        history_platform_id = "webchat"
        if any(
            isinstance(part, InteractiveView) for part in message_chain.chain
        ) and await db_helper.get_webchat_thread_by_id(conversation_id):
            history_platform_id = "webchat_thread"
        if message_chain.type == "proactive_end":
            await self._save_proactive_message(
                conversation_id, message_chain, history_platform_id
            )
            return
        active_request_ids = self._webchat_queue_mgr.list_back_request_ids(
            conversation_id
        )
        stream_request_ids = [
            req_id for req_id in active_request_ids if not req_id.startswith("ws_sub_")
        ]
        target_request_ids = stream_request_ids or active_request_ids

        if stream_request_ids and message_chain.type == SUBAGENT_MESSAGE_CHAIN_TYPE:
            # A sub-agent's message would land inside the main reply that is
            # still streaming (mid-sentence). Hold it until that reply is saved
            # and store it as its own message after it.
            pending = self.__dict__.setdefault("_deferred_messages", {})
            if conversation_id in pending:
                pending[conversation_id].append(message_chain)
            else:
                pending[conversation_id] = [message_chain]

                async def flush() -> None:
                    try:
                        await self._webchat_queue_mgr.wait_streams_closed(
                            conversation_id
                        )
                    finally:
                        chains = pending.pop(conversation_id, [])
                        for chain in chains:
                            try:
                                await self._save_proactive_message(
                                    conversation_id, chain, history_platform_id
                                )
                            except Exception as e:
                                logger.error(
                                    f"[WebChatAdapter] Failed to save deferred message: {e}",
                                    exc_info=True,
                                )

                tasks = self.__dict__.setdefault("_deferred_tasks", set())
                task = asyncio.create_task(flush())
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            await super().send_by_session(session, message_chain)
            return

        if not target_request_ids:
            # No active streams to consume this proactive message.
            # Persist directly and return to avoid creating an unused queue.
            try:
                await self._save_proactive_message(
                    conversation_id, message_chain, history_platform_id
                )
            except Exception as e:
                logger.error(
                    f"[WebChatAdapter] Failed to save proactive message: {e}",
                    exc_info=True,
                )
                # Nobody would see an unsaved message: fail the send so callers
                # (e.g. a tool approval request) do not wait for an answer.
                raise
            await super().send_by_session(session, message_chain)
            return

        for request_id in target_request_ids:
            await WebChatMessageEvent._send(
                request_id,
                message_chain,
                conversation_id,
                streaming=True,
                emit_complete=True,
                history_platform_id=history_platform_id,
            )

        # If only passive subscription queues exist for this conversation,
        # keep a proactive save as a fallback since they are not tied to
        # the normal streaming persistence path.
        if not stream_request_ids:
            try:
                await self._save_proactive_message(
                    conversation_id, message_chain, history_platform_id
                )
            except Exception as e:
                logger.error(
                    f"[WebChatAdapter] Failed to save proactive message: {e}",
                    exc_info=True,
                )
                raise

        await super().send_by_session(session, message_chain)

    # Chains of one proactive turn (a sub-agent wake-up or scheduled task) are
    # merged into one bot message, like a normal reply, until it goes quiet.
    PROACTIVE_TURN_GAP_SECONDS = 60
    _INTERNAL_CHAIN_TYPES = {"break", "reasoning", "audio_chunk"}

    async def _save_proactive_message(
        self,
        conversation_id: str,
        message_chain: MessageChain,
        history_platform_id: str = "webchat",
    ) -> None:
        """Persist a proactive chain into the current proactive bot message.

        Tool calls and their results become one ``tool_call`` part, usage stats
        go to ``agent_stats``, and only real content is stored as message parts,
        so internal chains no longer appear as raw JSON messages.

        Args:
            conversation_id: ChatUI session the message belongs to.
            message_chain: One chain sent by the proactive turn.
        """
        async with session_lock_manager.acquire_lock(
            f"proactive_history:{conversation_id}"
        ):
            turns = self.__dict__.setdefault("_proactive_turns", {})
            now = time.time()
            for key, cached in list(turns.items()):
                if now - cached["updated_at"] > 86400:
                    turns.pop(key, None)
            kind = message_chain.type
            # A sub-agent's message is its own bubble, apart from any wake-up turn.
            own_bubble = kind == SUBAGENT_MESSAGE_CHAIN_TYPE
            turn = None if own_bubble else turns.get(conversation_id)
            if kind == "proactive_end" and turn is None:
                return
            pending = turn and any(
                not call.get("finished_ts") for call in turn["tool_calls"]
            )
            if turn is None or (
                kind != "proactive_end"
                and not pending
                and now - turn["updated_at"] > self.PROACTIVE_TURN_GAP_SECONDS
            ):
                turn = {"id": None, "tool_calls": [], "parts": [], "agent_stats": None}
                if not own_bubble:
                    turns[conversation_id] = turn
            turn["updated_at"] = now
            while len(turns) > 1024:
                turns.pop(next(iter(turns)))

            new_views: list[dict] = []
            first = message_chain.chain[0] if message_chain.chain else None
            data = (
                first.data
                if isinstance(first, Json) and isinstance(first.data, dict)
                else None
            )
            if kind == "tool_call" and data is not None:
                turn["tool_calls"].append(dict(data))
                turn["tool_since_text"] = True
            elif kind == "tool_call_result" and data is not None:
                for call in turn["tool_calls"]:
                    if call.get("id") == data.get("id"):
                        call["result"] = data.get("result")
                        call["finished_ts"] = data.get("ts")
                        call.pop("phase", None)
                        if isinstance(data.get("file_change"), dict):
                            call["file_change"] = data["file_change"]
                        break
            elif kind == "approval_result" and data is not None:
                for part in turn["parts"]:
                    if part.get("type") == "actionrow" and part.get(
                        "tool_call_id"
                    ) == data.get("tool_call_id"):
                        part["outcome"] = data.get("outcome")
            elif kind == "proactive_end":
                for call in turn["tool_calls"]:
                    if not call.get("finished_ts"):
                        call["phase"] = "unknown"
            elif kind == "agent_stats" and data is not None:
                turn["agent_stats"] = data
            elif kind in self._INTERNAL_CHAIN_TYPES or (kind and data is not None):
                return
            else:
                parts = await message_chain_to_storage_message_parts(
                    message_chain,
                    session_id=conversation_id,
                    history_platform_id=history_platform_id,
                    insert_attachment=db_helper.insert_attachment,
                    attachments_dir=self.attachments_dir,
                )
                new_views = [part for part in parts if part.get("type") == "view"]
                for index, part in enumerate(parts):
                    last = turn["parts"][-1] if turn["parts"] else None
                    if (
                        part.get("type") == "plain"
                        and last
                        and last.get("type") == "plain"
                    ):
                        # Proactive turns are not streamed, so each chain is a
                        # whole message. Like a streamed WebChat reply, start
                        # it on a new paragraph unless a tool call came between.
                        if index == 0 and not turn.get("tool_since_text"):
                            last["text"] += "\n\n"
                        last["text"] += part["text"]
                    else:
                        turn["parts"].append(part)
                if parts:
                    turn["tool_since_text"] = False

            message_parts = (
                [{"type": "tool_call", "tool_calls": turn["tool_calls"]}]
                if turn["tool_calls"]
                else []
            ) + turn["parts"]
            if not message_parts:
                return
            content = {"type": "bot", "message": message_parts}
            if turn["agent_stats"] is not None:
                content["agent_stats"] = turn["agent_stats"]
            # A reply to delivered sub-agent results records those agents, so
            # ChatUI can show it inside the bubble of the reply that started them.
            event = streaming_response_event.get()
            if isinstance(event, AgentWakeupEvent) and event.get_extra(
                "_subagent_wakeup"
            ):
                agent_ids = event.get_extra("_subagent_result_agents")
                if agent_ids:
                    turn["subagent_results"] = list(agent_ids)
            if turn.get("subagent_results"):
                content["subagent_results"] = turn["subagent_results"]
            if turn["id"] is None:
                record = await db_helper.insert_platform_message_history(
                    platform_id=history_platform_id,
                    user_id=conversation_id,
                    content=content,
                    sender_id="bot",
                    sender_name="bot",
                )
                turn["id"] = getattr(record, "id", None)
            else:
                await db_helper.update_platform_message_history(
                    turn["id"], content=content
                )
            # Interactive views belong to the history message that shows them.
            for part in new_views:
                await asyncio.to_thread(
                    view_store.bind_message,
                    part["id"],
                    str(turn["id"]),
                    platform_id=self.meta().id,
                    session_id=conversation_id,
                    history_platform_id=history_platform_id,
                )
            self._webchat_queue_mgr.notify_history_updated(conversation_id)
            if kind == "proactive_end":
                turns.pop(conversation_id, None)

    async def _get_message_history(
        self, message_id: int
    ) -> PlatformMessageHistory | None:
        return await db_helper.get_platform_message_history_by_id(message_id)

    async def _parse_message_parts(
        self,
        message_parts: list,
        depth: int = 0,
        max_depth: int = 1,
    ) -> tuple[list, list[str]]:
        """解析消息段列表，返回消息组件列表和纯文本列表

        Args:
            message_parts: 消息段列表
            depth: 当前递归深度
            max_depth: 最大递归深度（用于处理 reply）

        Returns:
            tuple[list, list[str]]: (消息组件列表, 纯文本列表)
        """

        async def get_reply_parts(
            message_id: Any,
        ) -> tuple[list[dict], str | None, str | None] | None:
            history = await self._get_message_history(message_id)
            if not history or not history.content:
                return None

            reply_parts = history.content.get("message", [])
            if not isinstance(reply_parts, list):
                return None

            return reply_parts, history.sender_id, history.sender_name

        components, text_parts, _ = await parse_webchat_message_parts(
            message_parts,
            strict=False,
            include_empty_plain=True,
            verify_media_path_exists=False,
            reply_history_getter=get_reply_parts,
            current_depth=depth,
            max_reply_depth=max_depth,
            cast_reply_id_to_str=False,
        )
        return components, text_parts

    async def convert_message(self, data: tuple) -> AstrBotMessage:
        username, cid, payload = data

        abm = AstrBotMessage()
        abm.self_id = "webchat"
        abm.sender = MessageMember(username, username)

        abm.type = MessageType.FRIEND_MESSAGE

        abm.session_id = f"webchat!{username}!{cid}"

        abm.message_id = payload.get("message_id")

        # 处理消息段列表
        message_parts = payload.get("message", [])
        abm.message, message_str_parts = await self._parse_message_parts(message_parts)

        logger.debug(f"WebChatAdapter: {abm.message}")

        abm.timestamp = int(time.time())
        abm.message_str = "".join(message_str_parts)
        abm.raw_message = data
        return abm

    def run(self) -> Coroutine[Any, Any, None]:
        async def callback(data: tuple) -> None:
            abm = await self.convert_message(data)
            await self.handle_msg(abm)

        bot = QueueListener(self._webchat_queue_mgr, callback, self._shutdown_event)
        return bot.run()

    def meta(self) -> PlatformMetadata:
        return self.metadata

    def create_event(self, message: AstrBotMessage) -> WebChatMessageEvent:
        """Creates a WebChat message event.

        Args:
            message: AstrBot message object to wrap.

        Returns:
            Created WebChat message event.
        """
        message_event = WebChatMessageEvent(
            message_str=message.message_str,
            message_obj=message,
            platform_meta=self.meta(),
            session_id=message.session_id,
        )

        raw_message = getattr(message, "raw_message", None)
        if isinstance(raw_message, tuple) and len(raw_message) >= 3:
            payload = raw_message[2]
            if isinstance(payload, dict):
                message_event.set_extra("view_session_id", raw_message[1])
                message_event.set_extra(
                    "view_history_platform_id",
                    payload.get("_platform_history_id", self.meta().id),
                )
                # This object is supplied only by the authenticated view action route.
                from astrbot.core.message.components import UIInteraction

                interaction = payload.get("_ui_interaction")
                if isinstance(interaction, UIInteraction):
                    message.message = [interaction]
                    message.message_str = ""
                    message_event.message_str = ""
                    message_event.set_extra(
                        "ui_plugin_module", payload["_ui_plugin_module"]
                    )
                message_event.set_extra("locale", payload.get("locale"))
                flags = resolve_webchat_request_flags(payload)
                message_event.set_extra("flags", flags)
                for key, value in flags.items():
                    message_event.set_extra(key, value)
                message_event.set_extra(
                    "selected_provider", payload.get("selected_provider")
                )
                message_event.set_extra("selected_model", payload.get("selected_model"))
                for key, value in resolve_webchat_chat_options(payload).items():
                    message_event.set_extra(key, value)
                # Sub-agents and queued calls of this conversation follow the
                # mode of its latest message (a thread keeps its own). Requests
                # that do not state a mode (button clicks in threads, plugin
                # view actions, other clients) must not reset it.
                if "permission_mode" in payload:
                    set_conversation_permission_mode(
                        message_event.session_id,
                        message_event.get_extra("permission_mode"),
                    )
                message_event.set_extra("action_type", payload.get("action_type"))
                message_event.set_extra("turn_id", payload.get("turn_id"))
                message_event.set_extra(
                    "thread_selected_text", payload.get("thread_selected_text")
                )
                api_key_allow_admin_role = payload.get("_api_key_allow_admin_role")
                if isinstance(api_key_allow_admin_role, bool):
                    message_event.set_extra(
                        "_api_key_allow_admin_role",
                        api_key_allow_admin_role,
                    )

        return message_event

    async def handle_msg(self, message: AstrBotMessage) -> None:
        self.commit_event(self.create_event(message))

    async def terminate(self) -> None:
        self._shutdown_event.set()
