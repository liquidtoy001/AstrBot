import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from astrbot.api.event import MessageChain
from astrbot.api.message_components import Plain
from astrbot.core.platform.sources.webchat import webchat_adapter
from astrbot.core.platform.sources.webchat.webchat_queue_mgr import WebChatQueueMgr
from astrbot.dashboard.api.chat import subscribe_chat_session_history
from astrbot.dashboard.services import chat_service
from astrbot.dashboard.services.chat_service import ChatService, ChatServiceError


@pytest.mark.asyncio
async def test_concurrent_proactive_chains_insert_one_record(monkeypatch, tmp_path):
    adapter = object.__new__(webchat_adapter.WebChatAdapter)
    adapter._webchat_queue_mgr = WebChatQueueMgr()
    adapter.attachments_dir = tmp_path
    inserts = []
    updates = []

    async def insert(**kwargs):
        inserts.append(kwargs)
        # Yield at the database boundary so both sends can observe an unset id.
        await asyncio.sleep(0)
        return SimpleNamespace(id=len(inserts))

    async def update(record_id, **kwargs):
        updates.append((record_id, kwargs))

    monkeypatch.setattr(
        webchat_adapter.db_helper, "insert_platform_message_history", insert
    )
    monkeypatch.setattr(
        webchat_adapter.db_helper, "update_platform_message_history", update
    )
    await asyncio.gather(
        adapter._save_proactive_message("session", MessageChain([Plain("first")])),
        adapter._save_proactive_message("session", MessageChain([Plain("second")])),
    )
    assert len(inserts) == 1
    assert len(updates) == 1
    assert updates[0][0] == 1
    assert updates[0][1]["content"]["message"] == [
        {"type": "plain", "text": "first\n\nsecond"}
    ]


@pytest.mark.asyncio
async def test_history_route_does_not_expose_exception_details():
    service = SimpleNamespace(
        subscribe_session_history=AsyncMock(
            side_effect=ChatServiceError("Internal session details")
        )
    )
    response = await subscribe_chat_session_history(
        "session", auth=SimpleNamespace(username="alice"), service=service
    )
    service.subscribe_session_history.assert_awaited_once_with("alice", "session")
    assert response.status_code == 403
    assert b"Session unavailable" in response.body
    assert b"Internal session details" not in response.body


@pytest.mark.asyncio
async def test_idle_proactive_send_persists_once_and_notifies_viewers(
    monkeypatch, tmp_path
):
    manager = WebChatQueueMgr()
    adapter = object.__new__(webchat_adapter.WebChatAdapter)
    adapter._webchat_queue_mgr = manager
    adapter.attachments_dir = tmp_path
    saved = AsyncMock()
    monkeypatch.setattr(
        webchat_adapter.db_helper, "insert_platform_message_history", saved
    )
    monkeypatch.setattr(webchat_adapter.Platform, "send_by_session", AsyncMock())
    streams = [manager.subscribe_history("session") for _ in range(2)]
    for stream in streams:
        await anext(stream)
    try:
        await adapter.send_by_session(
            SimpleNamespace(session_id="webchat!alice!session"),
            MessageChain([Plain("scheduled reminder")]),
        )
        saved.assert_awaited_once()
        assert saved.call_args.kwargs["user_id"] == "session"
        for stream in streams:
            assert "history_updated" in await asyncio.wait_for(anext(stream), 1)
        assert manager.back_queues == {}
    finally:
        for stream in streams:
            await stream.aclose()


@pytest.mark.asyncio
async def test_history_notifications_are_isolated_coalesced_and_cleaned_up():
    manager = WebChatQueueMgr()
    first = manager.subscribe_history("one")
    second = manager.subscribe_history("one")
    other = manager.subscribe_history("two")
    for stream in (first, second, other):
        assert "history_updated" in await anext(stream)
    try:
        for _ in range(100):
            manager.notify_history_updated("one")
        assert all(q.qsize() == 1 for q in manager._history_subscribers["one"])
        assert all(q.empty() for q in manager._history_subscribers["two"])
        assert "history_updated" in await anext(first)
        assert "history_updated" in await anext(second)
        assert manager.back_queues == {}
        await first.aclose()
        manager.notify_history_updated("one")
        assert "history_updated" in await anext(second)
    finally:
        for stream in (first, second, other):
            await stream.aclose()
    assert manager._history_subscribers == {}


@pytest.mark.asyncio
async def test_cancelled_history_subscription_releases_queue():
    manager = WebChatQueueMgr()
    stream = manager.subscribe_history("session")
    await anext(stream)
    pending = asyncio.create_task(anext(stream))
    await asyncio.sleep(0)
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending
    assert manager._history_subscribers == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [False, True])
async def test_proactive_history_notifies_only_after_persistence(
    monkeypatch, tmp_path, failure
):
    manager = WebChatQueueMgr()
    adapter = object.__new__(webchat_adapter.WebChatAdapter)
    adapter._webchat_queue_mgr = manager
    adapter.attachments_dir = tmp_path
    saved = AsyncMock(
        side_effect=RuntimeError("storage unavailable") if failure else None
    )
    monkeypatch.setattr(
        webchat_adapter.db_helper, "insert_platform_message_history", saved
    )
    stream = manager.subscribe_history("session")
    await anext(stream)
    try:
        if failure:
            with pytest.raises(RuntimeError, match="storage unavailable"):
                await adapter._save_proactive_message(
                    "session", MessageChain([Plain("reminder")])
                )
            assert all(q.empty() for q in manager._history_subscribers["session"])
        else:
            await adapter._save_proactive_message(
                "session", MessageChain([Plain("reminder")])
            )
            saved.assert_awaited_once()
            assert "history_updated" in await asyncio.wait_for(anext(stream), 1)
    finally:
        await stream.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("session", "allowed"),
    [
        (None, False),
        (SimpleNamespace(creator="bob", platform_id="webchat"), False),
        (SimpleNamespace(creator="alice", platform_id="telegram"), False),
        (SimpleNamespace(creator="alice", platform_id="webchat"), True),
    ],
)
async def test_history_subscription_requires_owned_webchat_session(
    monkeypatch, session, allowed
):
    manager = WebChatQueueMgr()
    monkeypatch.setattr(chat_service, "webchat_queue_mgr", manager)
    service = object.__new__(ChatService)
    service.db = SimpleNamespace(
        get_platform_session_by_id=AsyncMock(return_value=session)
    )
    if not allowed:
        with pytest.raises(ChatServiceError):
            await service.subscribe_session_history("alice", "session")
        assert manager._history_subscribers == {}
    else:
        stream = await service.subscribe_session_history("alice", "session")
        assert "history_updated" in await anext(stream)
        await stream.aclose()


@pytest.mark.asyncio
async def test_proactive_turn_is_merged_into_one_bot_message(monkeypatch, tmp_path):
    from astrbot.core.message.components import Json

    manager = WebChatQueueMgr()
    adapter = object.__new__(webchat_adapter.WebChatAdapter)
    adapter._webchat_queue_mgr = manager
    adapter.attachments_dir = tmp_path
    inserted = AsyncMock(return_value=SimpleNamespace(id=42))
    updated = AsyncMock()
    monkeypatch.setattr(
        webchat_adapter.db_helper, "insert_platform_message_history", inserted
    )
    monkeypatch.setattr(
        webchat_adapter.db_helper, "update_platform_message_history", updated
    )
    monkeypatch.setattr(webchat_adapter.Platform, "send_by_session", AsyncMock())
    session = SimpleNamespace(session_id="webchat!alice!session")
    chains = [
        MessageChain(
            type="tool_call",
            chain=[Json(data={"id": "c1", "name": "wait_agent", "args": {}, "ts": 1})],
        ),
        MessageChain(
            type="tool_call_result",
            chain=[Json(data={"id": "c1", "result": "done", "ts": 2})],
        ),
        MessageChain(
            type="agent_stats", chain=[Json(data={"token_usage": {"output": 5}})]
        ),
        MessageChain([Plain("Here are the papers.")]),
        MessageChain(
            type="agent_stats", chain=[Json(data={"token_usage": {"output": 9}})]
        ),
    ]
    for chain in chains:
        await adapter.send_by_session(session, chain)

    inserted.assert_awaited_once()
    content = updated.call_args.kwargs["content"]
    assert updated.call_args.args[0] == 42
    assert content["message"][0] == {
        "type": "tool_call",
        "tool_calls": [
            {
                "id": "c1",
                "name": "wait_agent",
                "args": {},
                "ts": 1,
                "result": "done",
                "finished_ts": 2,
            }
        ],
    }
    assert content["message"][1:] == [{"type": "plain", "text": "Here are the papers."}]
    assert content["agent_stats"] == {"token_usage": {"output": 9}}


def _proactive_adapter(monkeypatch, tmp_path, manager):
    adapter = object.__new__(webchat_adapter.WebChatAdapter)
    adapter._webchat_queue_mgr = manager
    adapter.attachments_dir = tmp_path
    inserted = AsyncMock(side_effect=[SimpleNamespace(id=1), SimpleNamespace(id=2)])
    monkeypatch.setattr(
        webchat_adapter.db_helper, "insert_platform_message_history", inserted
    )
    monkeypatch.setattr(
        webchat_adapter.db_helper, "update_platform_message_history", AsyncMock()
    )
    monkeypatch.setattr(webchat_adapter.Platform, "send_by_session", AsyncMock())
    return adapter, inserted


@pytest.mark.asyncio
async def test_proactive_tool_result_preserves_file_change(monkeypatch, tmp_path):
    from astrbot.core.message.components import Json

    adapter, _ = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    change = {"change_id": "undo-1", "path": "notes.txt", "added": 2}
    for kind, data in (
        ("tool_call", {"id": "call", "name": "astrbot_file_write_tool"}),
        (
            "tool_call_result",
            {"id": "call", "result": "ok", "ts": 2, "file_change": change},
        ),
    ):
        await adapter._save_proactive_message(
            "session", MessageChain(type=kind, chain=[Json(data=data)])
        )
    content = (
        webchat_adapter.db_helper.update_platform_message_history.call_args.kwargs[
            "content"
        ]
    )
    # Removing B2's fix drops the undo metadata from persisted history.
    assert content["message"][0]["tool_calls"][0].get("file_change") == change


@pytest.mark.asyncio
@pytest.mark.parametrize("finished", [False, True])
async def test_proactive_late_tool_completion(monkeypatch, tmp_path, finished):
    """A result after the idle gap still completes its call in the same record."""
    from astrbot.core.message.components import Json

    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    clock = [100.0]
    monkeypatch.setattr(webchat_adapter.time, "time", lambda: clock[0])
    await adapter._save_proactive_message(
        "session",
        MessageChain(type="tool_call", chain=[Json(data={"id": "c", "name": "write"})]),
    )
    clock[0] += 121
    if finished:
        await adapter._save_proactive_message(
            "session",
            MessageChain(
                type="tool_call_result",
                chain=[Json(data={"id": "c", "result": "done", "ts": 222})],
            ),
        )
    await adapter._save_proactive_message(
        "session", MessageChain(type="proactive_end", chain=[])
    )
    inserted.assert_awaited_once()
    content = (
        webchat_adapter.db_helper.update_platform_message_history.call_args.kwargs[
            "content"
        ]
    )
    call = content["message"][0]["tool_calls"][0]
    if finished:
        assert call["result"] == "done"
        assert call["finished_ts"] == 222
    else:
        assert call["phase"] == "unknown"


@pytest.mark.asyncio
async def test_proactive_idle_turn_cache_is_pruned(monkeypatch, tmp_path):
    adapter, _ = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    clock = [100.0]
    monkeypatch.setattr(webchat_adapter.time, "time", lambda: clock[0])
    await adapter._save_proactive_message("old", MessageChain([Plain("old")]))
    clock[0] += 86401
    await adapter._save_proactive_message("new", MessageChain([Plain("new")]))
    assert "old" not in adapter._proactive_turns


@pytest.mark.asyncio
async def test_wait_streams_tracks_new_streams_and_cancels_child_waiters():
    manager = WebChatQueueMgr()
    manager.get_or_create_back_queue("first", "session")
    children = []

    class TrackedEvent(asyncio.Event):
        def __init__(self):
            super().__init__()
            self.started = asyncio.Event()

        async def wait(self):
            children.append(asyncio.current_task())
            self.started.set()
            await super().wait()

    first = TrackedEvent()
    manager._back_queue_close_events["first"] = first
    waiter = asyncio.create_task(manager.wait_streams_closed("session"))
    try:
        await asyncio.wait_for(first.started.wait(), 1)
        manager.get_or_create_back_queue("second", "session")
        second = TrackedEvent()
        manager._back_queue_close_events["second"] = second
        manager.remove_back_queue("first")
        await asyncio.wait_for(second.started.wait(), 1)
        assert not waiter.done()
        waiter.cancel()
        await asyncio.gather(waiter, return_exceptions=True)
        assert all(task.done() for task in children)
    finally:
        manager.remove_back_queue("second")
        waiter.cancel()
        await asyncio.gather(waiter, *children, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancelled_deferred_flush_does_not_discard_messages(
    monkeypatch, tmp_path
):
    manager = WebChatQueueMgr()
    manager.get_or_create_back_queue("stream", "session")
    started = asyncio.Event()

    async def wait(_session):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(manager, "wait_streams_closed", wait)
    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, manager)
    await adapter.send_by_session(
        SimpleNamespace(session_id="webchat!alice!session"),
        MessageChain(
            [Plain("important result")],
            type=webchat_adapter.SUBAGENT_MESSAGE_CHAIN_TYPE,
        ),
    )
    await asyncio.wait_for(started.wait(), 1)
    tasks = list(adapter._deferred_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    inserted.assert_awaited_once()


@pytest.mark.asyncio
async def test_subagent_message_waits_for_the_streaming_reply(monkeypatch, tmp_path):
    manager = WebChatQueueMgr()
    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, manager)
    stream = manager.get_or_create_back_queue("run-1", "session")
    session = SimpleNamespace(session_id="webchat!alice!session")

    await adapter.send_by_session(
        session,
        MessageChain(
            type=webchat_adapter.SUBAGENT_MESSAGE_CHAIN_TYPE,
            chain=[Plain("Mars: the red planet.")],
        ),
    )
    await asyncio.sleep(0)

    # Not spliced into the main reply, not stored before it.
    assert stream.empty()
    inserted.assert_not_awaited()

    manager.remove_back_queue("run-1")
    for _ in range(5):
        await asyncio.sleep(0)

    inserted.assert_awaited_once()
    assert inserted.call_args.kwargs["content"]["message"] == [
        {"type": "plain", "text": "Mars: the red planet."}
    ]


@pytest.mark.asyncio
async def test_subagent_message_is_not_merged_into_the_wakeup_turn(
    monkeypatch, tmp_path
):
    manager = WebChatQueueMgr()
    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, manager)
    session = SimpleNamespace(session_id="webchat!alice!session")

    await adapter.send_by_session(session, MessageChain([Plain("Summary.")]))
    await adapter.send_by_session(
        session,
        MessageChain(
            type=webchat_adapter.SUBAGENT_MESSAGE_CHAIN_TYPE,
            chain=[Plain("Sub-agent note.")],
        ),
    )
    await adapter.send_by_session(session, MessageChain([Plain("done.")]))

    # Two bubbles: the wake-up reply keeps growing, the note stands alone.
    assert inserted.await_count == 2
    assert inserted.call_args.kwargs["content"]["message"] == [
        {"type": "plain", "text": "Sub-agent note."}
    ]
    update = webchat_adapter.db_helper.update_platform_message_history
    assert update.call_args.args[0] == 1
    assert update.call_args.kwargs["content"]["message"] == [
        {"type": "plain", "text": "Summary.\n\ndone."}
    ]


@pytest.mark.asyncio
async def test_proactive_turn_starts_new_record_after_idle_gap(monkeypatch, tmp_path):
    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    now = [100.0]
    monkeypatch.setattr(webchat_adapter.time, "time", lambda: now[0])
    await adapter._save_proactive_message("session", MessageChain([Plain("first")]))
    now[0] += 61
    await adapter._save_proactive_message("session", MessageChain([Plain("second")]))
    assert inserted.await_count == 2
    assert inserted.await_args_list[0].kwargs["content"]["message"] == [
        {"type": "plain", "text": "first"}
    ]
    assert inserted.await_args_list[1].kwargs["content"]["message"] == [
        {"type": "plain", "text": "second"}
    ]


@pytest.mark.asyncio
async def test_proactive_messages_are_separated_unless_a_tool_call_splits_them(
    monkeypatch, tmp_path
):
    from astrbot.core.message.components import Json

    adapter, _ = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    for chain in (
        MessageChain([Plain("The sea part has not returned yet.")]),
        MessageChain([Plain("### Sea")]),
        MessageChain(type="tool_call", chain=[Json(data={"id": "c", "name": "t"})]),
        MessageChain([Plain("Done.")]),
    ):
        await adapter._save_proactive_message("session", chain)
    content = (
        webchat_adapter.db_helper.update_platform_message_history.call_args.kwargs[
            "content"
        ]
    )
    # Without the break the heading would render inline after the sentence.
    assert content["message"][1:] == [
        {
            "type": "plain",
            "text": "The sea part has not returned yet.\n\n### SeaDone.",
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["reasoning", "break", "audio_chunk"])
async def test_proactive_internal_chunks_are_not_saved(monkeypatch, tmp_path, kind):
    adapter, inserted = _proactive_adapter(monkeypatch, tmp_path, WebChatQueueMgr())
    await adapter._save_proactive_message(
        "session", MessageChain(type=kind, chain=[Plain("internal")])
    )
    inserted.assert_not_awaited()
    webchat_adapter.db_helper.update_platform_message_history.assert_not_awaited()
