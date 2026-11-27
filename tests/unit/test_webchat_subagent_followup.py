"""A WebChat reply to delivered sub-agent results records those agents."""

from types import SimpleNamespace

import pytest

from astrbot.core.message.message_event_result import MessageChain
from astrbot.core.platform.agent_wakeup_event import AgentWakeupEvent
from astrbot.core.platform.astr_message_event import (
    AstrMessageEvent,
    streaming_response_event,
)
from astrbot.core.platform.sources.webchat import webchat_adapter
from astrbot.core.platform.sources.webchat.webchat_adapter import WebChatAdapter
from astrbot.core.platform.sources.webchat.webchat_queue_mgr import WebChatQueueMgr


def _event(cls, wakeup: bool):
    event = object.__new__(cls)
    event._extras = (
        {
            "_subagent_wakeup": ["webchat:FriendMessage:s", "c"],
            "_subagent_result_agents": ["aa11", "bb22"],
        }
        if wakeup
        else {"_subagent_result_agents": ["aa11"]}
    )
    event.message_str = "Review these delegated task results."
    return event


@pytest.fixture
def saved(monkeypatch, tmp_path):
    # Proactive turns insert one record and update it with every later chain;
    # rows holds the latest content of each record.
    rows = []

    async def insert(**kwargs):
        rows.append(kwargs["content"])
        return SimpleNamespace(id=len(rows) - 1)

    async def update(record_id, content=None):
        rows[record_id] = content

    monkeypatch.setattr(
        webchat_adapter,
        "db_helper",
        SimpleNamespace(
            insert_platform_message_history=insert,
            update_platform_message_history=update,
            insert_attachment=None,
        ),
    )
    adapter = object.__new__(WebChatAdapter)
    adapter.attachments_dir = tmp_path
    adapter._webchat_queue_mgr = WebChatQueueMgr()
    return adapter, rows


@pytest.mark.asyncio
async def test_subagent_wakeup_reply_records_the_delivered_agents(saved):
    adapter, rows = saved
    token = streaming_response_event.set(_event(AgentWakeupEvent, True))
    try:
        await adapter._save_proactive_message("s", MessageChain().message("done"))
    finally:
        streaming_response_event.reset(token)
    assert rows[0]["subagent_results"] == ["aa11", "bb22"]
    assert rows[0]["message"][0]["text"] == "done"


@pytest.mark.asyncio
async def test_marker_survives_later_chains_of_the_same_wakeup_turn(saved):
    from astrbot.core.message.components import Json

    adapter, rows = saved
    token = streaming_response_event.set(_event(AgentWakeupEvent, True))
    try:
        for chain in (
            MessageChain(type="tool_call", chain=[Json(data={"id": "c", "name": "t"})]),
            MessageChain(
                type="tool_call_result",
                chain=[Json(data={"id": "c", "result": "ok", "ts": 1})],
            ),
            MessageChain().message("done"),
            MessageChain(type="proactive_end", chain=[]),
        ):
            await adapter._save_proactive_message("s", chain)
    finally:
        streaming_response_event.reset(token)
    # One record for the whole turn, still carrying the marker.
    assert len(rows) == 1
    assert rows[0]["subagent_results"] == ["aa11", "bb22"]
    assert [part["type"] for part in rows[0]["message"]] == ["tool_call", "plain"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cls", "wakeup"),
    [
        (AgentWakeupEvent, False),  # scheduled task or plugin wake-up
        (AstrMessageEvent, True),  # not a wake-up event at all
        (None, False),  # plugin push outside any event
    ],
)
async def test_other_proactive_messages_stay_unmarked(saved, cls, wakeup):
    adapter, rows = saved
    token = streaming_response_event.set(_event(cls, wakeup) if cls else None)
    try:
        await adapter._save_proactive_message("s", MessageChain().message("hi"))
    finally:
        streaming_response_event.reset(token)
    assert "subagent_results" not in rows[0]
