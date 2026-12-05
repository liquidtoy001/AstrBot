"""A step-by-step task plan the model keeps up to date while it works.

ChatUI shows the plan as a checklist; it is a progress display for the user.
The plan needs no storage of its own: the first call sends the whole list,
later calls usually just advance it, and both the runtime (``current_plan``)
and the page (dashboard ``taskPlan.ts``) fold a turn's calls into the current
plan. Tool calls are already streamed, saved in the history and restored on
reload.
"""

import json

from pydantic import Field
from pydantic.dataclasses import dataclass

from astrbot.core.agent.message import Message
from astrbot.core.agent.run_context import ContextWrapper
from astrbot.core.agent.tool import FunctionTool, ToolExecResult
from astrbot.core.astr_agent_runtime.context import AstrAgentContext

UPDATE_PLAN_TOOL_NAME = "update_plan"
PLAN_STATUSES = ("pending", "in_progress", "completed")
# A plan is a short checklist; longer input is sent back so the model can trim it.
MAX_PLAN_STEPS = 20
MAX_STEP_CHARS = 200
# Tool calls without a plan update before the runtime reminds the model.
PLAN_STALE_TOOL_CALLS = 8


def _as_list(items: object) -> object:
    """Accept a plan list that the model sent JSON-encoded as a string.

    Args:
        items: The ``items`` argument as received.

    Returns:
        The decoded list, or the argument unchanged.
    """
    if isinstance(items, str):
        try:
            return json.loads(items)
        except json.JSONDecodeError:
            return items
    return items


def advance_plan(items: list[dict]) -> list[dict] | None:
    """Complete the current step and start the next one.

    The current step is the one in progress, or else the first one not
    completed; the next one is the first not completed after it, or else the
    first not completed at all. dashboard ``taskPlan.ts`` applies the same rule.

    Args:
        items: The plan before the update.

    Returns:
        The updated plan, or None when every step is already completed.
    """
    open_steps = [i for i, item in enumerate(items) if item["status"] != "completed"]
    if not open_steps:
        return None
    current = next(
        (i for i in open_steps if items[i]["status"] == "in_progress"), open_steps[0]
    )
    advanced = [{**item} for item in items]
    advanced[current]["status"] = "completed"
    following = [i for i in open_steps if i != current]
    if following:
        later = [i for i in following if i > current]
        advanced[(later or following)[0]]["status"] = "in_progress"
    return advanced


def current_plan(messages: list[Message]) -> list[dict] | None:
    """Fold this turn's accepted ``update_plan`` calls into the current plan.

    Only calls since the user's latest message count, as the page folds one
    reply; rejected calls and calls still waiting for their result are skipped.

    Args:
        messages: Context messages, oldest first.

    Returns:
        The current plan, or None when this turn has none (for example because
        compaction dropped it).
    """
    start = next(
        (
            i
            for i in range(len(messages) - 1, -1, -1)
            if messages[i].role == "user" and not messages[i]._turn_continuation
        ),
        -1,
    )
    turn = messages[start + 1 :]
    results = {m.tool_call_id: str(m.content) for m in turn if m.role == "tool"}
    plan = None
    for message in turn:
        if message.role != "assistant" or not message.tool_calls:
            continue
        for call in message.tool_calls:
            call = call if isinstance(call, dict) else call.model_dump()
            function = call.get("function") or {}
            result = results.get(call.get("id"))
            if (
                function.get("name") != UPDATE_PLAN_TOOL_NAME
                or result is None
                or result.startswith("error:")
            ):
                continue
            try:
                args = json.loads(function.get("arguments") or "{}")
            except json.JSONDecodeError:
                continue
            if not isinstance(args, dict):
                continue
            items = _as_list(args.get("items"))
            if isinstance(items, list) and items:
                plan = items
            elif args.get("advance") and plan:
                plan = advance_plan(plan) or plan
    return plan


@dataclass
class UpdatePlanTool(FunctionTool[AstrAgentContext]):
    name: str = UPDATE_PLAN_TOOL_NAME
    description: str = (
        "Show the user a checklist of the steps of a multi-step task and keep it "
        "current. When a task has three or more distinct steps, call this first, "
        "before any other tool, with the whole list in `items` and the first step "
        "in_progress. Make each step a chunk of work you finish before starting "
        "the next (several similar items can share a step), not a phase such as "
        "reading everything first. After finishing a step, send `advance: true` "
        "in the same "
        "response as your next tool call, not on its own; for the last step, send "
        "it with that step's final tool call. Send `items` again only when the "
        "plan changes. Skip it for simple questions, quick single-step changes "
        "and small talk, and never make a one-step plan."
    )
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "The whole plan, in order. Send it first, and again only if the plan changes.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "content": {
                                "type": "string",
                                "description": "The step, in a few words.",
                            },
                            "status": {
                                "type": "string",
                                "enum": list(PLAN_STATUSES),
                            },
                        },
                        "required": ["content", "status"],
                    },
                },
                "advance": {
                    "type": "boolean",
                    "description": "true: mark the current step completed and start the next one.",
                },
            },
        }
    )

    async def call(
        self,
        context: ContextWrapper[AstrAgentContext],
        **kwargs,
    ) -> ToolExecResult:
        """Check the plan update and confirm it to the model.

        Args:
            context: Current agent execution context; its messages hold the
                turn's earlier plan calls, needed to advance.
            **kwargs: ``items``, the whole plan, or ``advance``.

        Returns:
            A short confirmation naming the current step, or an error the
            model can correct.
        """
        # A whole list wins over advance when both are sent.
        items = _as_list(kwargs.get("items"))
        if not (isinstance(items, list) and items) and kwargs.get("advance"):
            plan = current_plan(context.messages)
            if not plan:
                return (
                    "error: there is no plan in this turn to advance; send the "
                    "whole list in items."
                )
            items = advance_plan(plan)
            if items is None:
                return "error: every step is already completed; send items to change the plan."
        if not isinstance(items, list) or not items:
            return "error: send items, a non-empty list of {content, status}, or advance: true."
        if len(items) > MAX_PLAN_STEPS:
            return f"error: a plan can have at most {MAX_PLAN_STEPS} steps."
        for item in items:
            if (
                not isinstance(item, dict)
                or not str(item.get("content") or "").strip()
                or item.get("status") not in PLAN_STATUSES
            ):
                return (
                    "error: every item needs a non-empty content and a status of "
                    "pending, in_progress or completed."
                )
            if len(str(item["content"])) > MAX_STEP_CHARS:
                return f"error: keep each step under {MAX_STEP_CHARS} characters."
        if sum(item["status"] == "in_progress" for item in items) > 1:
            return "error: only one step can be in_progress at a time."
        done = sum(item["status"] == "completed" for item in items)
        if done == len(items):
            return f"Plan updated: all {done} steps done."
        # Naming the current step lets the model check that an advance landed
        # where it meant; the rest of the confirmation stays as short as Codex's.
        current = next(
            (item["content"] for item in items if item["status"] == "in_progress"),
            None,
        )
        summary = f"Plan updated: {done}/{len(items)} done"
        return f'{summary}; now "{current}".' if current else f"{summary}."
