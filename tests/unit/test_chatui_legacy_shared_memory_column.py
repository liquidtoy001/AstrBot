"""The removed project shared memory leaves an unused column behind.

``chatui_projects.shared_memory`` stays in existing databases (no migration
touches user data). These tests check that projects still work with the
column in every shape it can have, and that nothing reads the old
``MEMORY.md`` any more.
"""

from types import SimpleNamespace

import pytest
from sqlalchemy import text

from astrbot.core.astr_agent_runtime.main_agent import workspace as workspace_build
from astrbot.core.db.sqlite import SQLiteDatabase
from astrbot.core.provider.entities import ProviderRequest
from astrbot.dashboard.services.chatui_project_service import ChatUIProjectService


async def column(db: SQLiteDatabase) -> tuple | None:
    """Return the PRAGMA row of chatui_projects.shared_memory, if any."""
    async with db.engine.connect() as conn:
        rows = (await conn.execute(text("PRAGMA table_info(chatui_projects)"))).all()
    return next((row for row in rows if row[1] == "shared_memory"), None)


async def check_projects_work(db: SQLiteDatabase) -> None:
    """Create, list, update and read a project through the service."""
    service = ChatUIProjectService(db)
    project = await service.create_project(
        "alice", {"title": "Docs", "shared_memory": True}
    )
    # The old field is neither returned nor stored.
    assert "shared_memory" not in project
    assert "memory_path" not in project
    await service.update_project(
        "alice",
        {"project_id": project["project_id"], "title": "Docs 2", "shared_memory": True},
    )
    detail = await service.get_project("alice", project["project_id"])
    assert detail["title"] == "Docs 2"
    assert "shared_memory" not in detail
    listed = await service.list_projects("alice")
    assert "Docs 2" in [item["title"] for item in listed]
    assert all("shared_memory" not in item for item in listed)
    async with db.engine.connect() as conn:
        stored = (
            await conn.execute(
                text(
                    "SELECT shared_memory FROM chatui_projects WHERE project_id = :id"
                ),
                {"id": project["project_id"]},
            )
        ).scalar_one()
    assert not stored


@pytest.mark.asyncio
async def test_new_database_column_without_default_still_takes_new_projects(tmp_path):
    """A table created from the model has the column NOT NULL without a default."""
    db = SQLiteDatabase(str(tmp_path / "new.db"))
    await db.initialize()
    try:
        row = await column(db)
        assert row is not None and row[3] == 1  # NOT NULL
        await check_projects_work(db)
    finally:
        await db.engine.dispose()


@pytest.mark.asyncio
async def test_database_with_the_column_added_later_keeps_working(tmp_path):
    """The user's database got the column by ALTER TABLE with DEFAULT 0."""
    db = SQLiteDatabase(str(tmp_path / "altered.db"))
    await db.initialize()
    try:
        async with db.engine.begin() as conn:
            await conn.execute(
                text("ALTER TABLE chatui_projects DROP COLUMN shared_memory")
            )
            await conn.execute(
                text(
                    "ALTER TABLE chatui_projects "
                    "ADD COLUMN shared_memory BOOLEAN NOT NULL DEFAULT 0"
                )
            )
            # A project that had the old switch on.
            await conn.execute(
                text(
                    "INSERT INTO chatui_projects (project_id, creator, title, "
                    "workspace_type, shared_memory, pinned, created_at, updated_at) "
                    "VALUES ('old', 'alice', 'Old', 'project', 1, 0, "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
        await db.initialize()
        row = await column(db)
        assert row is not None and row[4] == "0"
        detail = await ChatUIProjectService(db).get_project("alice", "old")
        assert detail["title"] == "Old"
        assert "shared_memory" not in detail
        await check_projects_work(db)
        # Saving other fields leaves the old value alone.
        async with db.engine.connect() as conn:
            assert (
                await conn.execute(
                    text(
                        "SELECT shared_memory FROM chatui_projects WHERE project_id='old'"
                    )
                )
            ).scalar_one() == 1
    finally:
        await db.engine.dispose()


@pytest.mark.asyncio
async def test_database_without_the_column_starts_and_gets_it_back(tmp_path):
    """An upstream database never had the column; startup adds it unused."""
    db = SQLiteDatabase(str(tmp_path / "upstream.db"))
    await db.initialize()
    try:
        async with db.engine.begin() as conn:
            await conn.execute(
                text("ALTER TABLE chatui_projects DROP COLUMN shared_memory")
            )
        assert await column(db) is None
        await db.initialize()
        assert await column(db) is not None
        await check_projects_work(db)
    finally:
        await db.engine.dispose()


@pytest.mark.asyncio
async def test_old_memory_file_is_neither_read_nor_touched(tmp_path, monkeypatch):
    workspaces = tmp_path / "workspaces"
    monkeypatch.setattr(
        "astrbot.core.workspace.get_astrbot_workspaces_path", lambda: str(workspaces)
    )
    monkeypatch.setattr(
        workspace_build, "get_astrbot_workspaces_path", lambda: str(workspaces)
    )
    db = SQLiteDatabase(str(tmp_path / "projects.db"))
    await db.initialize()
    try:
        await db.create_platform_session(creator="alice", session_id="s1")
        project = await ChatUIProjectService(db).create_project(
            "alice", {"title": "P", "workspace_type": "project"}
        )
        await db.add_session_to_project("s1", project["project_id"])
        async with db.engine.begin() as conn:
            await conn.execute(
                text("UPDATE chatui_projects SET shared_memory = 1"),
            )
        memory_file = workspaces / f"project_{project['project_id']}" / "MEMORY.md"
        memory_file.parent.mkdir(parents=True)
        memory_file.write_text("Deploys go out on Fridays.", encoding="utf-8")

        req = ProviderRequest(prompt="hi", system_prompt="Base")
        await workspace_build.apply_workspace_instructions(
            SimpleNamespace(
                unified_msg_origin="webchat:FriendMessage:webchat!alice!s1"
            ),
            req,
            SimpleNamespace(_db=db),
        )
        assert req.system_prompt == "Base"
        assert memory_file.read_text(encoding="utf-8") == "Deploys go out on Fridays."
    finally:
        await db.engine.dispose()
