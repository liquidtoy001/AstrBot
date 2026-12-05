"""Tests for the update_plan tool, its folding and the stale-plan reminder."""

import json
from types import SimpleNamespace

import pytest

from astrbot.core.agent.message import Message, ToolCall
from astrbot.core.astr_agent_runtime.hooks import MainAgentHooks
from astrbot.core.astr_agent_runtime.tools.plan_tools import (
    MAX_PLAN_STEPS,
    MAX_STEP_CHARS,
    PLAN_STALE_TOOL_CALLS,
    UpdatePlanTool,
    advance_plan,
    current_plan,
)

PLAN = [
    {"content": "Read the logs", "status": "completed"},
    {"content": "Fix the parser", "status": "in_progress"},
    {"content": "Run the tests", "status": "pending"},
]


@pytest.mark.asyncio
async def test_valid_plan_is_confirmed_with_the_current_step():
    assert await UpdatePlanTool().call(None, items=PLAN) == (
        'Plan updated: 1/3 done; now "Fix the parser".'
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "items",
    [
        [],
        [{"content": "Step", "status": "done"}],
        [{"content": f"Step {i}", "status": "in_progress"} for i in (1, 2)],
        [
            {"content": f"Step {i}", "status": "pending"}
            for i in range(MAX_PLAN_STEPS + 1)
        ],
        [{"content": "x" * (MAX_STEP_CHARS + 1), "status": "pending"}],
    ],
    ids=[
        "empty",
        "unknown-status",
        "two-in-progress",
        "too-many-steps",
        "step-too-long",
    ],
)
async def test_invalid_plan_is_rejected(items):
    assert (await UpdatePlanTool().call(None, items=items)).startswith("error:")


def _statuses(items):
    return "".join(item["status"][0] for item in items)


def _plan(statuses: str) -> list[dict]:
    names = {"c": "completed", "i": "in_progress", "p": "pending"}
    return [{"content": f"S{n}", "status": names[s]} for n, s in enumerate(statuses, 1)]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("cip", "cci"),  # the step in progress is done, the next starts
        ("ppp", "cip"),  # nothing in progress: the first open step counts
        ("cci", "ccc"),  # the last step finishes the plan
        ("pci", "icc"),  # after the last step, an earlier open step starts
    ],
)
def test_advance_completes_the_current_step_and_starts_the_next(before, after):
    assert _statuses(advance_plan(_plan(before))) == after


def test_advance_on_a_finished_plan_is_none():
    assert advance_plan(_plan("cc")) is None


def _call(
    call_id: str, args: dict, result: str | None = "Plan updated."
) -> list[Message]:
    call = ToolCall(
        id=call_id,
        function=ToolCall.FunctionBody(name="update_plan", arguments=json.dumps(args)),
    )
    messages = [Message(role="assistant", tool_calls=[call])]
    if result is not None:
        messages.append(Message(role="tool", tool_call_id=call_id, content=result))
    return messages


def test_current_plan_folds_this_turns_accepted_calls():
    messages = [
        Message(role="user", content="earlier turn"),
        *_call("old", {"items": _plan("ip")}),
        Message(role="user", content="this turn"),
        *_call("a", {"items": _plan("ipp")}),
        *_call("b", {"advance": True}),
        *_call("c", {"advance": True}, result="error: something"),
        *_call("d", {"advance": True}, result=None),  # still running
    ]
    assert _statuses(current_plan(messages)) == "cip"
    assert current_plan(messages[:3]) is not None
    assert current_plan(messages[:4]) is None


@pytest.mark.asyncio
async def test_advance_call_uses_the_folded_plan():
    messages = [
        Message(role="user", content="go"),
        *_call("a", {"items": _plan("ipp")}),
    ]
    context = SimpleNamespace(messages=messages)
    assert await UpdatePlanTool().call(context, advance=True) == (
        'Plan updated: 1/3 done; now "S2".'
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("messages", "kwargs"),
    [
        ([Message(role="user", content="go")], {"advance": True}),
        ([*_call("a", {"items": _plan("cc")})], {"advance": True}),
        ([], {}),
    ],
    ids=["no-plan", "already-done", "neither"],
)
async def test_bad_advance_is_rejected(messages, kwargs):
    context = SimpleNamespace(messages=messages)
    assert (await UpdatePlanTool().call(context, **kwargs)).startswith("error:")


@pytest.mark.asyncio
async def test_stale_plan_notice_names_the_current_step_and_resets():
    hooks = MainAgentHooks()
    ctx = SimpleNamespace(
        messages=[Message(role="user", content="go"), *_call("a", {"items": PLAN})]
    )
    for _ in range(PLAN_STALE_TOOL_CALLS - 1):
        assert await hooks.tool_results_notice(ctx, ["astrbot_file_read_tool"]) == ""
    notice = await hooks.tool_results_notice(ctx, ["astrbot_file_read_tool"])
    assert '"Fix the parser" as in_progress' in notice
    assert await hooks.tool_results_notice(ctx, ["astrbot_file_read_tool"]) == ""
    # An update resets the count: the reads before it do not add up with the reads after.
    assert await hooks.tool_results_notice(ctx, ["update_plan"]) == ""
    for _ in range(PLAN_STALE_TOOL_CALLS - 1):
        assert await hooks.tool_results_notice(ctx, ["astrbot_file_read_tool"]) == ""
    done = SimpleNamespace(
        messages=[*ctx.messages, *_call("b", {"items": _plan("cc")})]
    )
    assert (
        await MainAgentHooks().tool_results_notice(done, ["x"] * PLAN_STALE_TOOL_CALLS)
        == ""
    )


@pytest.mark.asyncio
async def test_no_reminder_without_an_accepted_plan():
    """With the plan switched off the tool is not offered: a stray call is
    rejected as an unknown tool, so the turn has no plan and gets no reminder."""
    off = SimpleNamespace(
        messages=[
            Message(role="user", content="go"),
            *_call("x", {"items": PLAN}, "error: Tool update_plan not found."),
        ]
    )
    calls = ["astrbot_file_read_tool"] * PLAN_STALE_TOOL_CALLS * 2
    assert await MainAgentHooks().tool_results_notice(off, calls) == ""


@pytest.mark.asyncio
async def test_lenient_inputs_a_list_wins_and_json_strings_decode():
    """Models sometimes send both forms, or the list as a JSON string."""
    context = SimpleNamespace(messages=[*_call("a", {"items": _plan("ip")})])
    both = await UpdatePlanTool().call(context, items=_plan("cc"), advance=True)
    assert both == "Plan updated: all 2 steps done."
    encoded = await UpdatePlanTool().call(None, items=json.dumps(_plan("ip")))
    assert encoded == 'Plan updated: 0/2 done; now "S1".'
    messages = [
        Message(role="user", content="go"),
        *_call("a", {"items": json.dumps(_plan("ipp"))}),
        *_call("b", {"items": _plan("cip"), "advance": True}),
        *_call("c", {"advance": True}),
    ]
    assert _statuses(current_plan(messages)) == "cci"
