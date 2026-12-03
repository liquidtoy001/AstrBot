from types import SimpleNamespace

import pytest

from astrbot.core.agent.runtime import AgentSessionRef
from astrbot.core.astr_agent_runtime.subagents.store import (
    AgentRecord,
    AgentScope,
    AgentState,
    TaskRecord,
)
from astrbot.dashboard.services.chat_service import ChatService, ChatServiceError

UMO = "webchat:FriendMessage:webchat!alice!s1"


class _Db:
    async def get_platform_session_by_id(self, session_id):
        if session_id != "s1":
            return None
        return SimpleNamespace(
            creator="alice", is_group=False, platform_id="webchat", session_id="s1"
        )


def _agent(agent_id, scope, state, model=None, created_at=0.0):
    return AgentRecord(
        agent_id=agent_id,
        scope=scope,
        runtime="astrbot",
        name="reviewer",
        conversation_id=f"native-{agent_id}",
        options={
            "config": {"model": {"provider_id": model} if model else {}},
            "config_id": "cfg1",
        },
        owner={"sender_id": "alice"},
        parent=AgentSessionRef(runtime="astrbot", session_id=scope.conversation_id),
        turns=[
            TaskRecord(
                1,
                [{"type": "plain", "text": "Review the report"}],
                state=state,
                result="Looks fine " * 100,
                completed_steps=3,
            )
        ],
        created_at=created_at,
    )


async def _async(value):
    return value


def _service(agents, configs=None):
    service = object.__new__(ChatService)
    service.db = _Db()
    store = SimpleNamespace(list=lambda scope: [a for a in agents if a.scope == scope])
    service.core_lifecycle = SimpleNamespace(
        conversation_manager=SimpleNamespace(
            get_curr_conversation_id=lambda umo: _async("c1")
        ),
        subagents=SimpleNamespace(store=store),
        provider_manager=SimpleNamespace(
            inst_map={"p1": SimpleNamespace(get_model=lambda: "gpt-test")}
        ),
        agent_configs=SimpleNamespace(
            list=lambda: _async(
                [SimpleNamespace(config_id="cfg1", name="haiku-worker")]
                if configs is None
                else configs
            )
        ),
    )
    return service


@pytest.mark.asyncio
async def test_list_subagents_returns_current_conversation_agents_newest_first():
    scope = AgentScope(UMO, "c1")
    service = _service(
        [
            _agent("a1", scope, AgentState.COMPLETED, model="p1", created_at=1),
            _agent("a2", scope, AgentState.RUNNING, created_at=2),
            _agent("old", AgentScope(UMO, "c-old"), AgentState.RUNNING),
        ]
    )
    data = await service.list_subagents("alice", "s1")
    assert [a["agent_id"] for a in data["agents"]] == ["a2", "a1"]
    running, done = data["agents"]
    assert done["state"] == "completed"
    assert done["provider_id"] == "p1"
    assert done["model"] == "gpt-test"
    assert done["config_name"] == "haiku-worker"
    assert done["completed_steps"] == 3
    assert done["task"] == "Review the report"
    assert len(done["result"]) == 500
    # Without a configured model the agent follows the main agent's.
    assert running["provider_id"] is None
    assert running["model"] is None
    assert isinstance(data["server_time"], float)


@pytest.mark.asyncio
async def test_list_subagents_requires_the_session_owner():
    service = _service([])
    with pytest.raises(ChatServiceError, match="Permission denied"):
        await service.list_subagents("mallory", "s1")
    with pytest.raises(ChatServiceError, match="not found"):
        await service.list_subagents("alice", "missing")


@pytest.mark.asyncio
async def test_deleted_agent_configuration_keeps_existing_agent_visible():
    service = _service(
        [_agent("a1", AgentScope(UMO, "c1"), AgentState.RUNNING)], configs=[]
    )
    agents = (await service.list_subagents("alice", "s1"))["agents"]
    assert [agent["agent_id"] for agent in agents] == ["a1"]
    assert agents[0]["config_name"] is None


@pytest.mark.asyncio
async def test_conversation_without_subagents_lists_none():
    service = _service([])
    service.core_lifecycle.conversation_manager.get_curr_conversation_id = (
        lambda umo: _async(None)
    )
    assert (await service.list_subagents("alice", "s1"))["agents"] == []
