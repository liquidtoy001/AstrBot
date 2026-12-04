"""A step-by-step task plan the model keeps up to date while it works.

ChatUI shows the arguments of the latest call in a reply as a checklist, so
the plan needs no storage of its own: tool calls are already streamed to the
page, saved in the message history and restored on reload.
"""

from pydantic import Field
from pydantic.dataclasses import dataclass

from astrbot.core.agent.run_context import ContextWrapper
from astrbot.core.agent.tool import FunctionTool, ToolExecResult
from astrbot.core.astr_agent_runtime.context import AstrAgentContext

UPDATE_PLAN_TOOL_NAME = "update_plan"
PLAN_STATUSES = ("pending", "in_progress", "completed")
# A plan is a short checklist; longer input is sent back so the model can trim it.
MAX_PLAN_STEPS = 20
MAX_STEP_CHARS = 200


@dataclass
class UpdatePlanTool(FunctionTool[AstrAgentContext]):
    name: str = UPDATE_PLAN_TOOL_NAME
    description: str = (
        "Show the user a short checklist of the steps for the current task and "
        "keep it up to date. When the task needs three or more steps or several "
        "tool calls, or the user asks for several things at once, call this "
        "first, before any other tool. Each time you finish a step, call it "
        "again to mark that step completed and the next one in_progress, before "
        "you start the next step; mark every step completed before your final "
        "answer. Do not use it for a simple question, a single step or small "
        "talk. Every call sends the whole list and replaces the previous one; "
        "keep exactly one step in_progress while you work."
    )
    parameters: dict = Field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": "All steps of the plan, in order.",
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
                }
            },
            "required": ["items"],
        }
    )

    async def call(
        self,
        context: ContextWrapper[AstrAgentContext],
        **kwargs,
    ) -> ToolExecResult:
        """Check the plan and summarize it for the model.

        Args:
            context: Current agent execution context (unused; the plan lives in
                the call's arguments).
            **kwargs: ``items``, the whole plan.

        Returns:
            A one-line summary naming the current step, or an error the
            model can correct.
        """
        items = kwargs.get("items")
        if not isinstance(items, list) or not items:
            return "error: items must be a non-empty list of {content, status}."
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
        summary = f"Plan updated: {done} of {len(items)} steps completed."
        # Naming the current step nudges the model to report each step as it
        # finishes; without it, models tend to update only at the start and end.
        current = next(
            (item["content"] for item in items if item["status"] == "in_progress"),
            None,
        )
        if current:
            summary += f' Now on "{current}"; call update_plan again when it is done.'
        return summary
