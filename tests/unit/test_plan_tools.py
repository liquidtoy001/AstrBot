"""Tests for the update_plan tool."""

import pytest

from astrbot.core.astr_agent_runtime.tools.plan_tools import (
    MAX_PLAN_STEPS,
    MAX_STEP_CHARS,
    UpdatePlanTool,
)

PLAN = [
    {"content": "Read the logs", "status": "completed"},
    {"content": "Fix the parser", "status": "in_progress"},
    {"content": "Run the tests", "status": "pending"},
]


@pytest.mark.asyncio
async def test_valid_plan_gets_a_summary():
    assert not (await UpdatePlanTool().call(None, items=PLAN)).startswith("error:")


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
