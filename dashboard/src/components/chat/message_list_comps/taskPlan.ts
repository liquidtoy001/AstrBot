import { parseJsonSafe } from "@/composables/useMessages";

export interface PlanItem {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface Plan {
  items: PlanItem[];
  done: number;
}

const STATUSES = new Set(["pending", "in_progress", "completed"]);

/**
 * Read the plan from an `update_plan` tool call (see backend plan_tools.py).
 *
 * @returns The steps and how many are completed, or null when the call is not
 *   a plan update or the backend rejected it (its result starts with
 *   "error:"), so the previous valid plan stays on screen.
 */
export function planOf(tool: Record<string, unknown>): Plan | null {
  if (tool.name !== "update_plan") return null;
  if (typeof tool.result === "string" && tool.result.startsWith("error:")) {
    return null;
  }
  const args = parseJsonSafe(tool.args ?? tool.arguments);
  const items = (args as { items?: unknown } | null)?.items;
  if (!Array.isArray(items) || !items.length) return null;
  const plan = items.filter(
    (item): item is PlanItem =>
      Boolean(item) &&
      typeof item.content === "string" &&
      STATUSES.has(item.status),
  );
  if (!plan.length) return null;
  return {
    items: plan,
    done: plan.filter((item) => item.status === "completed").length,
  };
}
