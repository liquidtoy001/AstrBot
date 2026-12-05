from typing import TYPE_CHECKING, Any

from mcp.types import CallToolResult

from astrbot.core.agent.hooks import BaseAgentRunHooks
from astrbot.core.agent.run_context import ContextWrapper
from astrbot.core.agent.tool import FunctionTool
from astrbot.core.astr_agent_runtime.context import AstrAgentContext
from astrbot.core.astr_agent_runtime.history import ConversationHistoryObserver
from astrbot.core.astr_agent_runtime.tools.plan_tools import (
    PLAN_STALE_TOOL_CALLS,
    UPDATE_PLAN_TOOL_NAME,
    current_plan,
)
from astrbot.core.pipeline.context_utils import call_event_hook
from astrbot.core.star.star_handler import EventType

if TYPE_CHECKING:
    from astrbot.core.provider.entities import ProviderRequest


class MainAgentHooks(BaseAgentRunHooks[AstrAgentContext]):
    def __init__(
        self,
        request: "ProviderRequest | None" = None,
        *,
        context_observer: ConversationHistoryObserver | None = None,
    ) -> None:
        """Bind hooks to the prepared native request when one is available.

        Args:
            request: Native request with conversation and tool settings.
            context_observer: Host observer for plugin context mutations.
        """
        self._request = request
        self._context_observer = context_observer
        # Tool calls since the model last updated its task plan in this run.
        self._calls_since_plan = 0

    async def tool_results_notice(self, run_context, tool_names) -> str:
        """Remind the model when its task plan has gone stale.

        Args:
            run_context: Context after the step's tool calls ran.
            tool_names: Names of the tools called in this step.

        Returns:
            A notice naming the current step, or an empty string.
        """
        if UPDATE_PLAN_TOOL_NAME in tool_names:
            self._calls_since_plan = 0
            return ""
        self._calls_since_plan += len(tool_names)
        if self._calls_since_plan < PLAN_STALE_TOOL_CALLS:
            return ""
        current = next(
            (
                item
                for item in current_plan(run_context.messages) or []
                if item.get("status") != "completed"
            ),
            None,
        )
        if current is None:
            return ""
        self._calls_since_plan = 0
        return (
            f"{chr(10) * 2}[SYSTEM NOTICE] Your task plan has not been updated for "
            f"{PLAN_STALE_TOOL_CALLS} or more tool calls and still shows "
            f'"{current.get("content")}" as {current.get("status")}. If that step is '
            "done, send update_plan with advance: true in the same response as your "
            "next tool call."
        )

    async def on_agent_begin(
        self, run_context: ContextWrapper[AstrAgentContext]
    ) -> None:
        if self._request is not None:
            from astrbot.core.astr_agent_runtime.main_agent import subagent

            conversation = self._request.conversation
            await subagent.begin_main_agent(
                run_context,
                conversation_id=conversation.cid if conversation is not None else None,
                tools=self._request.func_tool,
            )
        await call_event_hook(
            run_context.context.event,
            EventType.OnAgentBeginEvent,
            run_context,
            context_observer=self._context_observer,
        )

    async def on_llm_response(self, run_context, llm_response) -> None:
        if llm_response.reasoning_content:
            # we will use this in result_decorate stage to inject reasoning content to chain
            run_context.context.event.set_extra(
                "_llm_reasoning_content", llm_response.reasoning_content
            )

        await call_event_hook(
            run_context.context.event,
            EventType.OnLLMResponseEvent,
            llm_response,
            context_observer=self._context_observer,
        )

    async def on_agent_done(self, run_context, llm_response) -> None:
        await call_event_hook(
            run_context.context.event,
            EventType.OnAgentDoneEvent,
            run_context,
            llm_response,
            context_observer=self._context_observer,
        )

    async def on_tool_start(
        self,
        run_context: ContextWrapper[AstrAgentContext],
        tool: FunctionTool[Any],
        tool_args: dict | None,
    ) -> None:
        await call_event_hook(
            run_context.context.event,
            EventType.OnUsingLLMToolEvent,
            tool,
            tool_args,
            context_observer=self._context_observer,
        )

    async def on_tool_end(
        self,
        run_context: ContextWrapper[AstrAgentContext],
        tool: FunctionTool[Any],
        tool_args: dict | None,
        tool_result: CallToolResult | None,
    ) -> None:
        run_context.context.event.clear_result()
        await call_event_hook(
            run_context.context.event,
            EventType.OnLLMToolRespondEvent,
            tool,
            tool_args,
            tool_result,
            context_observer=self._context_observer,
        )


class EmptyAgentHooks(BaseAgentRunHooks[AstrAgentContext]):
    pass
