import copy
from types import SimpleNamespace

import pytest
import pytest_asyncio

from astrbot.core import chatui_memory
from astrbot.core.db.sqlite import SQLiteDatabase
from astrbot.core.provider.entities import ProviderRequest
from astrbot.dashboard.services.chat_service import ChatService, ChatServiceError
from astrbot.dashboard.services.chatui_project_service import ChatUIProjectService


def umo(session_id: str) -> str:
    return f"webchat:FriendMessage:webchat!alice!{session_id}"


@pytest_asyncio.fixture
async def db(tmp_path, monkeypatch):
    """Yield a database with four ChatUI conversations of user ``alice``.

    Args:
        tmp_path: Temporary directory holding the database and memory files.
        monkeypatch: Redirects the AstrBot data directory to ``tmp_path``.
    """
    monkeypatch.setattr(chatui_memory, "get_astrbot_data_path", lambda: str(tmp_path))
    database = SQLiteDatabase(str(tmp_path / "memory.db"))
    await database.initialize()
    for session_id in ("p1", "p2", "solo", "other"):
        await database.create_platform_session(creator="alice", session_id=session_id)
    try:
        yield database
    finally:
        await database.engine.dispose()


def plugin_context(db, enabled: bool = True) -> SimpleNamespace:
    """Build the part of the plugin context the memory step reads.

    Args:
        db: Database holding the conversations and projects.
        enabled: Value of ``chatui_memory_enable`` in the system config.

    Returns:
        A stand-in for the plugin context.
    """
    return SimpleNamespace(
        get_config=lambda: {"chatui_memory_enable": enabled}, get_db=lambda: db
    )


async def build(db, origin: str, enabled: bool = True) -> ProviderRequest:
    """Apply the ChatUI memory step to a fresh request.

    Args:
        db: Database holding the conversations and projects.
        origin: Unified message origin of the request.
        enabled: Value of ``chatui_memory_enable`` in the system config.

    Returns:
        The request after the step.
    """
    req = ProviderRequest(prompt="hi", system_prompt="Base")
    await chatui_memory.apply_chatui_memory(
        SimpleNamespace(unified_msg_origin=origin), req, plugin_context(db, enabled)
    )
    return req


async def write_memory(db, origin: str, content: str) -> str:
    """Call the memory tool as the model would in a conversation.

    Args:
        db: Database holding the conversations and projects.
        origin: Unified message origin of the calling conversation.
        content: New memory.

    Returns:
        The tool result.
    """
    wrapper = SimpleNamespace(
        context=SimpleNamespace(
            event=SimpleNamespace(unified_msg_origin=origin),
            context=SimpleNamespace(get_db=lambda: db),
        )
    )
    return await chatui_memory.MemoryWriteTool().call(wrapper, content=content)


def chat_service(db) -> ChatService:
    """Build a ChatService whose history and config managers do nothing.

    Args:
        db: Database holding the conversations and projects.

    Returns:
        The service.
    """

    async def nothing(*args, **kwargs):
        return []

    return ChatService(
        db,
        SimpleNamespace(
            conversation_manager=SimpleNamespace(
                delete_conversations_by_user_id=nothing
            ),
            platform_message_history_manager=SimpleNamespace(
                get=nothing, delete=nothing
            ),
            umop_config_router=SimpleNamespace(delete_route=nothing),
        ),
    )


def memory_text(req: ProviderRequest) -> str:
    return "\n".join(part.text for part in req.extra_user_content_parts)


@pytest.mark.asyncio
async def test_project_instructions_and_shared_memory(db):
    projects = ChatUIProjectService(db)
    project = await projects.create_project(
        "alice", {"title": "Docs", "agent_md": "Answer in British English."}
    )
    for session_id in ("p1", "p2"):
        await db.add_session_to_project(session_id, project["project_id"])

    req = await build(db, umo("p1"))
    # The user's instructions join the system prompt.
    assert req.system_prompt.startswith("Base")
    assert "Answer in British English." in req.system_prompt
    # An empty memory adds nothing to the message; the tool is still offered.
    assert req.extra_user_content_parts == []
    assert chatui_memory.MEMORY_TOOL_NAME in req.func_tool.names()

    assert await write_memory(db, umo("p1"), "Deploys go out on Fridays.") == (
        "Memory saved."
    )
    # Another conversation of the project sees it on its next request, while
    # the system prompt stays the same for prompt caching.
    other = await build(db, umo("p2"))
    assert "Deploys go out on Fridays." in memory_text(other)
    # The memory is a temporary part of this turn, never saved to history.
    assert all(
        part.model_dump_for_context().get("_no_save")
        for part in other.extra_user_content_parts
    )
    assert "Deploys go out on Fridays." not in other.system_prompt
    assert other.system_prompt == req.system_prompt
    assert (await projects.get_project("alice", project["project_id"]))[
        "memory_md"
    ] == "Deploys go out on Fridays."

    # A conversation outside the project has neither.
    solo = await build(db, umo("solo"))
    assert solo.system_prompt == "Base"
    assert "Deploys" not in memory_text(solo)

    await projects.delete_project("alice", project["project_id"])
    assert not chatui_memory.memory_dir(project_id=project["project_id"]).exists()


@pytest.mark.asyncio
async def test_switch_off_leaves_every_request_untouched(db):
    project = await ChatUIProjectService(db).create_project(
        "alice", {"title": "Docs", "agent_md": "Answer in British English."}
    )
    await db.add_session_to_project("p1", project["project_id"])
    await write_memory(db, umo("p1"), "Deploys go out on Fridays.")
    await write_memory(db, umo("solo"), "The user's cat is called Miso.")

    for session_id in ("p1", "solo"):
        req = await build(db, umo(session_id), enabled=False)
        # No instructions, no memory and no memory tool.
        assert req.system_prompt == "Base"
        assert req.extra_user_content_parts == []
        assert req.func_tool is None


@pytest.mark.asyncio
async def test_conversation_memory_stays_with_its_conversation(db):
    await write_memory(db, umo("solo"), "The user's cat is called Miso.")
    assert "Miso" in memory_text(await build(db, umo("solo")))
    assert "Miso" not in memory_text(await build(db, umo("other")))

    service = chat_service(db)
    detail_path = chatui_memory.memory_dir(session_id="solo") / "memory.md"
    assert chatui_memory.read_file(detail_path) == "The user's cat is called Miso."
    # The user can edit or clear it.
    # The run branch renamed update_session_display_name to update_session.
    await service.update_session("alice", "solo", None, memory_md="Likes tea.")
    assert "Likes tea." in memory_text(await build(db, umo("solo")))
    await service.update_session("alice", "solo", None, memory_md="")
    assert not detail_path.exists()
    with pytest.raises(ChatServiceError, match="longer than"):
        await service.update_session(
            "alice",
            "solo",
            None,
            memory_md="x" * (chatui_memory.MEMORY_MD_MAX_CHARS + 1),
        )


@pytest.mark.asyncio
async def test_memory_tool_rejects_memory_over_the_limit(db):
    result = await write_memory(
        db, umo("solo"), "x" * (chatui_memory.MEMORY_MD_MAX_CHARS + 1)
    )
    assert result.startswith("error:")
    assert not (chatui_memory.memory_dir(session_id="solo") / "memory.md").exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "origin",
    [
        "aiocqhttp:GroupMessage:10001",
        "telegram:FriendMessage:42",
        # A WebChat-like ID on another platform is not a ChatUI conversation.
        "aiocqhttp:FriendMessage:webchat!alice!solo",
    ],
)
async def test_other_platforms_get_exactly_the_same_request(db, origin):
    await write_memory(db, umo("solo"), "ChatUI only")
    req = ProviderRequest(prompt="hi", system_prompt="Base")
    before = copy.deepcopy(req.__dict__)
    await chatui_memory.apply_chatui_memory(
        SimpleNamespace(unified_msg_origin=origin), req, plugin_context(db)
    )
    assert req.__dict__ == before
    assert (await write_memory(db, origin, "x")).startswith("error:")


@pytest.mark.asyncio
@pytest.mark.parametrize("session_id", [".", ".."])
async def test_deleting_conversations_removes_only_their_memory(
    db, monkeypatch, session_id
):
    from astrbot.core.message.interactive_ui import view_store

    monkeypatch.setattr(view_store, "delete_session", lambda *args: None)
    service = chat_service(db)
    project = await ChatUIProjectService(db).create_project(
        "alice", {"title": "Docs", "agent_md": "Project rules."}
    )
    await write_memory(db, umo("solo"), "Solo memory.")
    # The open API accepts any session ID, including "." and "..".
    await db.create_platform_session(creator="alice", session_id=session_id)
    await write_memory(db, umo(session_id), "Dot memory.")

    await service.delete_webchat_session("alice", session_id)
    # A thread keeps its own memory, removed with the thread.
    await write_memory(db, umo("thread-1"), "Thread memory.")
    await service.delete_threads_by_ids(["thread-1"], "alice")
    assert not chatui_memory.memory_dir(session_id="thread-1").exists()

    project_dir = chatui_memory.memory_dir(project_id=project["project_id"])
    assert chatui_memory.read_file(project_dir / "agent.md") == "Project rules."
    assert "Solo memory." in memory_text(await build(db, umo("solo")))
