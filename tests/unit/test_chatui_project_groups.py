import pytest
import pytest_asyncio
from sqlalchemy import text

from astrbot.core.db.sqlite import SQLiteDatabase
from astrbot.dashboard.services.chatui_project_service import (
    ChatUIProjectService,
    ChatUIProjectServiceError,
)


@pytest_asyncio.fixture
async def db(tmp_path):
    """Yield a database with two conversations of ``alice`` and one of ``bob``.

    Args:
        tmp_path: Temporary directory holding the database.
    """
    database = SQLiteDatabase(str(tmp_path / "groups.db"))
    await database.initialize()
    for creator, session_id in (("alice", "a1"), ("alice", "a2"), ("bob", "b1")):
        await database.create_platform_session(creator=creator, session_id=session_id)
    try:
        yield database
    finally:
        await database.engine.dispose()


async def grouping(service, project_id) -> dict:
    sessions = await service.get_project_sessions("alice", project_id)
    return {session["session_id"]: session["group_id"] for session in sessions}


@pytest.mark.asyncio
async def test_group_lifecycle_keeps_conversations_in_the_project(db):
    service = ChatUIProjectService(db)
    project_id = (await service.create_project("alice", {"title": "P"}))["project_id"]
    for session_id in ("a1", "a2"):
        await service.add_session_to_project(
            "alice", {"project_id": project_id, "session_id": session_id}
        )

    group = await service.create_group("alice", project_id, "  Drafts  ")
    assert group["name"] == "Drafts"
    await service.set_session_group("alice", project_id, "a1", group["group_id"])
    assert await grouping(service, project_id) == {"a1": group["group_id"], "a2": None}

    await service.rename_group("alice", project_id, group["group_id"], "Done")
    assert [g["name"] for g in await service.list_groups("alice", project_id)] == [
        "Done"
    ]

    # Moving out of a group keeps the conversation in the project.
    await service.set_session_group("alice", project_id, "a1", None)
    assert await grouping(service, project_id) == {"a1": None, "a2": None}

    # Deleting a group returns its conversations to the project root.
    await service.set_session_group("alice", project_id, "a2", group["group_id"])
    await service.delete_group("alice", project_id, group["group_id"])
    assert await service.list_groups("alice", project_id) == []
    assert await grouping(service, project_id) == {"a1": None, "a2": None}

    # Deleting the project removes its groups too.
    other = await service.create_group("alice", project_id, "Other")
    await service.delete_project("alice", project_id)
    assert await db.get_chatui_project_group(other["group_id"]) is None


@pytest.mark.asyncio
async def test_groups_are_checked_against_the_user_and_project(db):
    service = ChatUIProjectService(db)
    first = (await service.create_project("alice", {"title": "One"}))["project_id"]
    second = (await service.create_project("alice", {"title": "Two"}))["project_id"]
    await service.add_session_to_project(
        "alice", {"project_id": first, "session_id": "a1"}
    )
    foreign = await service.create_group("alice", second, "Elsewhere")

    with pytest.raises(ChatUIProjectServiceError, match="Missing key: name"):
        await service.create_group("alice", first, "   ")
    with pytest.raises(ChatUIProjectServiceError, match="Permission denied"):
        await service.create_group("bob", first, "Mine")
    with pytest.raises(ChatUIProjectServiceError, match="not found"):
        await service.set_session_group("alice", first, "a1", foreign["group_id"])
    with pytest.raises(ChatUIProjectServiceError, match="not found"):
        await service.delete_group("alice", first, foreign["group_id"])
    # a2 belongs to alice but is not in the project.
    with pytest.raises(ChatUIProjectServiceError, match="does not belong"):
        await service.set_session_group("alice", first, "a2", None)
    with pytest.raises(ChatUIProjectServiceError, match="Permission denied"):
        await service.set_session_group("alice", first, "b1", None)


@pytest.mark.asyncio
async def test_existing_database_gains_the_group_column(tmp_path):
    path = str(tmp_path / "old.db")
    database = SQLiteDatabase(path)
    async with database.engine.begin() as conn:
        await conn.execute(
            text(
                "CREATE TABLE session_project_relations ("
                "id INTEGER PRIMARY KEY, session_id VARCHAR(100) NOT NULL, "
                "project_id VARCHAR(36) NOT NULL)"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO session_project_relations (session_id, project_id) "
                "VALUES ('legacy', 'p')"
            )
        )
    await database.initialize()
    try:
        assert await database.get_project_session_group_ids("p") == {"legacy": None}
    finally:
        await database.engine.dispose()
