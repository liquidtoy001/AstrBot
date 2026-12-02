export interface PlanItem {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

const STATUSES = new Set(["pending", "in_progress", "completed"]);

/**
 * Read the plan from an `update_plan` tool call (see backend plan_tools.py).
 *
 * @returns The steps, or null when the call is not a valid plan update.
 */
export function planItemsOf(tool: Record<string, unknown>): PlanItem[] | null {
  if (tool.name !== "update_plan") return null;
  let args = tool.args ?? tool.arguments;
  if (typeof args === "string") {
    try {
      args = JSON.parse(args);
    } catch {
      return null;
    }
  }
  const items = (args as { items?: unknown } | null)?.items;
  if (!Array.isArray(items) || !items.length) return null;
  const plan = items.filter(
    (item): item is PlanItem =>
      Boolean(item) &&
      typeof item.content === "string" &&
      STATUSES.has(item.status),
  );
  return plan.length ? plan : null;
}
