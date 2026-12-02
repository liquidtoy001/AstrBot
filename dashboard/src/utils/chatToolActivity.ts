import type { MessagePart, ToolCall } from "@/composables/useMessages";

// Result text is arbitrary plugin output. Only an explicit execution outcome
// or a recorded interruption warrants flagging a tool call.
export function toolIssue(tool: Record<string, unknown>) {
  const outcome = tool.outcome;
  if (outcome === "failed" || outcome === "cancelled" || outcome === "rejected")
    return outcome;
  if (!outcome && !tool.finished_ts && tool.phase === "unknown")
    return "interrupted";
  return null;
}

export function toolStatusKey(tool: Record<string, unknown>) {
  const issue = toolIssue(tool);
  if (issue) return `toolStatus.${issue}`;
  return tool.finished_ts || tool.outcome === "completed"
    ? "toolStatus.done"
    : "toolStatus.running";
}

export function summarizeToolActivity(parts: MessagePart[]) {
  let toolCount = 0;
  const categories = {
    execute: 0,
    read: 0,
    write: 0,
    search: 0,
    delegate: 0,
    other: 0,
  };
  const issues: ToolCall[] = [];

  for (const part of parts) {
    if (part.type !== "tool_call" || !Array.isArray(part.tool_calls)) continue;
    for (const call of part.tool_calls) {
      if (!call || typeof call !== "object") continue;
      toolCount++;
      const name = String(call.name || "");
      switch (name) {
        case "astrbot_execute_shell":
        case "astrbot_shell_session":
        case "astrbot_execute_python":
        case "astrbot_execute_ipython":
          categories.execute++;
          break;
        case "astrbot_file_read_tool":
          categories.read++;
          break;
        case "astrbot_file_write_tool":
        case "astrbot_file_edit_tool":
          categories.write++;
          break;
        case "astrbot_grep_tool":
        case "news_search_serpapi":
        case "image_search_serpapi":
        case "finance_search_serpapi":
        case "scholar_search_serpapi":
          categories.search++;
          break;
        case "spawn_agent":
        case "wait_agent":
        case "list_agents":
        case "get_agent_result":
        case "send_message":
        case "cancel_agent":
          categories.delegate++;
          break;
        default:
          if (name.startsWith("web_search_")) categories.search++;
          else if (name.startsWith("transfer_to_")) categories.delegate++;
          else categories.other++;
      }
      if (toolIssue(call)) issues.push(call);
    }
  }

  return { toolCount, categories, issues };
}
