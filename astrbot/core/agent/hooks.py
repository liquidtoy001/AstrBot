from typing import Generic

import mcp

from astrbot.core.agent.tool import FunctionTool
from astrbot.core.provider.entities import LLMResponse

from .run_context import ContextWrapper, TContext


class BaseAgentRunHooks(Generic[TContext]):
    async def on_agent_begin(self, run_context: ContextWrapper[TContext]) -> None: ...
    async def on_llm_response(
        self,
        run_context: ContextWrapper[TContext],
        llm_response: LLMResponse,
    ) -> None:
        """Handle a final model reply independently from execution cleanup.

        Args:
            run_context: Context associated with the response.
            llm_response: Final model response, available before delivery.
        """

    async def on_tool_start(
        self,
        run_context: ContextWrapper[TContext],
        tool: FunctionTool,
        tool_args: dict | None,
    ) -> None: ...
    async def on_tool_end(
        self,
        run_context: ContextWrapper[TContext],
        tool: FunctionTool,
        tool_args: dict | None,
        tool_result: mcp.types.CallToolResult | None,
    ) -> None: ...
    async def tool_results_notice(
        self,
        run_context: ContextWrapper[TContext],
        tool_names: list[str],
    ) -> str:
        """Return text to append to the last tool result of a step.

        Args:
            run_context: Context after the step's tool calls ran.
            tool_names: Names of the tools called in this step.

        Returns:
            A notice for the model, or an empty string.
        """
        return ""

    async def on_agent_done(
        self,
        run_context: ContextWrapper[TContext],
        llm_response: LLMResponse | None,
    ) -> None:
        """Handle execution exit, including failures and cancellation.

        Args:
            run_context: Context with run_end_reason and any run_error populated
                by the built-in tool-loop runner.
            llm_response: Final response, or None if execution produced none.
        """
