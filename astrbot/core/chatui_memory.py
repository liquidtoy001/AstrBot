"""Project instructions and memory files for ChatUI conversations.

A ChatUI project can have an ``agent.md`` written by the user, which joins the
system prompt of every conversation in the project. ``memory.md`` is kept by
the model through a dedicated tool: conversations in a project share the
project's file, and a conversation outside any project has its own. Only
WebChat sessions are affected; other platforms never reach these files. The
feature is off unless ``chatui_memory_enable`` is set in the system config.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import Field
from pydantic.dataclasses import dataclass

from astrbot.core import logger
from astrbot.core.agent.message import TextPart
from astrbot.core.agent.run_context import ContextWrapper
from astrbot.core.agent.tool import FunctionTool, ToolExecResult, ToolSet
from astrbot.core.astr_agent_runtime.context import AstrAgentContext
from astrbot.core.db import BaseDatabase
from astrbot.core.platform.astr_message_event import AstrMessageEvent
from astrbot.core.provider.entities import ProviderRequest
from astrbot.core.utils.astrbot_path import get_astrbot_data_path
from astrbot.core.workspace import parse_webchat_umo

if TYPE_CHECKING:
    from astrbot.core.star.context import Context

AGENT_MD_MAX_CHARS = 8000
MEMORY_MD_MAX_CHARS = 4000
MEMORY_TOOL_NAME = "astr_memory_write"


def memory_dir(*, project_id: str | None = None, session_id: str = "") -> Path:
    """Return the folder holding a project's or a conversation's files.

    Args:
        project_id: ChatUI project ID, for the project's shared files.
        session_id: ChatUI session ID, used when ``project_id`` is empty.

    Returns:
        ``data/chatui_memory/projects/project_<id>`` or
        ``data/chatui_memory/sessions/session_<id>``. IDs keep only letters,
        digits, ``_`` and ``-``; an ID that loses characters gets a hash suffix,
        so IDs such as ``..`` or ``a/b`` can neither leave the folder nor share
        another ID's files.
    """
    kind, raw_id = ("project", project_id) if project_id else ("session", session_id)
    raw_id = str(raw_id).strip()
    safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", raw_id)
    if safe_id != raw_id:
        safe_id += "_" + hashlib.sha256(raw_id.encode()).hexdigest()[:12]
    return (
        Path(get_astrbot_data_path())
        / "chatui_memory"
        / f"{kind}s"
        / f"{kind}_{safe_id}"
    )


def read_file(path: Path) -> str:
    """Read a memory or instructions file.

    Args:
        path: File to read.

    Returns:
        The stripped text, or an empty string when the file is missing or unreadable.
    """
    try:
        return path.read_text(encoding="utf-8").strip() if path.is_file() else ""
    except OSError as exc:
        logger.warning("Failed to read %s: %s", path, exc)
        return ""


def write_file(path: Path, text: str) -> None:
    """Replace a memory or instructions file; empty text deletes it.

    Args:
        path: File to write.
        text: New content.
    """
    text = text.strip()
    if not text:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(text + "\n", encoding="utf-8")
    temp.replace(path)


async def resolve_memory_files(
    umo: str, db: BaseDatabase
) -> tuple[Path | None, Path] | None:
    """Find the instructions and memory files of a WebChat conversation.

    Args:
        umo: Unified message origin of the conversation.
        db: Database used to find the conversation's project.

    Returns:
        ``(agent.md or None, memory.md)``, where ``agent.md`` exists only for a
        conversation in a project, or None for sessions of other platforms.
    """
    parsed = parse_webchat_umo(umo)
    if not parsed:
        return None
    creator, session_id = parsed
    project = await db.get_project_by_session(session_id=session_id, creator=creator)
    if project:
        folder = memory_dir(project_id=project.project_id)
        return folder / "agent.md", folder / "memory.md"
    return None, memory_dir(session_id=session_id) / "memory.md"


async def apply_chatui_memory(
    event: AstrMessageEvent, req: ProviderRequest, plugin_context: Context
) -> None:
    """Add a ChatUI conversation's instructions, memory and memory tool.

    ``agent.md`` joins the system prompt, which rarely changes. ``memory.md``
    is attached to this turn's user message as a temporary part: it is never
    saved to the history, and updating it leaves the system prompt cacheable.
    Nothing is added while the system config leaves the feature off.

    Args:
        event: Event identifying the conversation.
        req: Request receiving the instructions, memory and tool.
        plugin_context: Gives the system config and the database used to find
            the conversation's project.
    """
    # A system-wide switch: it lives in the default profile, like the
    # project dialog that shows these files.
    if not plugin_context.get_config().get("chatui_memory_enable", False):
        return
    db = plugin_context.get_db()
    if not isinstance(db, BaseDatabase):
        return
    files = await resolve_memory_files(event.unified_msg_origin, db)
    if files is None:
        return
    agent_file, memory_file = files

    if agent_file and (instructions := read_file(agent_file)):
        req.system_prompt = (
            f"{req.system_prompt or ''}\n[Project Instructions]\n"
            "The user wrote these instructions for every conversation in this "
            f"project (agent.md):\n{instructions[:AGENT_MD_MAX_CHARS]}\n"
        )

    memory = read_file(memory_file)
    if len(memory) > MEMORY_MD_MAX_CHARS:
        memory = (
            f"{memory[:MEMORY_MD_MAX_CHARS]}\n[Truncated. Rewrite the memory shorter.]"
        )
    scope = (
        "shared by all conversations in this project"
        if agent_file
        else "of this conversation"
    )
    # An empty memory adds nothing to the message, so conversations that never
    # use it keep the same requests, and the same prompt cache hits, as before.
    if memory:
        req.extra_user_content_parts.append(
            TextPart(
                text=(
                    f'<memory scope="{scope}">\n{memory}\n</memory>\n'
                    f"Use `{MEMORY_TOOL_NAME}` to keep lasting facts, decisions "
                    "and preferences for later conversations; do not store this "
                    "turn's chatter."
                )
            ).mark_as_temp()
        )
    if req.func_tool is None:
        req.func_tool = ToolSet()
    req.func_tool.add_tool(MemoryWriteTool())


@dataclass
class MemoryWriteTool(FunctionTool[AstrAgentContext]):
    name: str = MEMORY_TOOL_NAME
    description: str = (
        "Keep the memory (memory.md) of this ChatUI conversation, or of its "
        "project when it is in one, for later conversations: lasting facts, "
        "decisions and preferences the user states (such as how to address them "
        "or an allergy), not one-off questions or this turn's chatter. Record "
        "only what the user said or confirmed, never your own suggestions. The "
        "current memory, when there is one, comes with the user's message. Pass "
        "the complete new memory: keep entries that are still true, drop "
        "outdated ones, and stay concise. An empty string clears it."
    )
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": (
                        f"The full new memory in Markdown, at most "
                        f"{MEMORY_MD_MAX_CHARS} characters."
                    ),
                },
            },
            "required": ["content"],
        }
    )

    async def call(
        self, context: ContextWrapper[AstrAgentContext], **kwargs
    ) -> ToolExecResult:
        content = str(kwargs.get("content") or "")
        if len(content.strip()) > MEMORY_MD_MAX_CHARS:
            return (
                f"error: The memory is {len(content.strip())} characters; "
                f"shorten it to at most {MEMORY_MD_MAX_CHARS}."
            )
        files = await resolve_memory_files(
            context.context.event.unified_msg_origin,
            context.context.context.get_db(),
        )
        if files is None:
            return "error: Memory is only available in ChatUI conversations."
        try:
            write_file(files[1], content)
        except OSError as exc:
            return f"error: Failed to save the memory: {exc}"
        return "Memory saved." if content.strip() else "Memory cleared."
