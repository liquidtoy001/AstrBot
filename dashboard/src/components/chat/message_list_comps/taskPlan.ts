import { parseJsonSafe, type MessagePart } from "@/composables/useMessages";

export interface PlanItem {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface Plan {
  items: PlanItem[];
  done: number;
}

/** Steps `from`..`to` of the plan (one step unless several were ticked at once) and the parts done for them. */
export interface StepGroup {
  from: number;
  to: number;
  status: PlanItem["status"];
  parts: MessagePart[];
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

/**
 * Split a reply's process parts by plan step.
 *
 * Parts between two plan updates belong to the step the earlier update marked
 * in progress. When the next update ticks several steps at once, those steps
 * form one group with the parts done meanwhile. Without updates during the
 * work, everything stays under the first step. A rejected update is an
 * ordinary call; valid updates are left out, since the steps are the headings.
 *
 * @param parts The reply's process parts, in order.
 * @returns The latest plan, the parts before the first update, and one group
 *   per step or merged steps in plan order (steps nobody worked on have no
 *   parts); null when the reply has no valid plan.
 */
export function groupByStep(
  parts: MessagePart[],
): { plan: Plan; lead: MessagePart[]; groups: StepGroup[] } | null {
  let plan: Plan | null = null;
  let current = 0;
  let pending: MessagePart[] = [];
  const lead: MessagePart[] = [];
  // Group start -> its last step and parts.
  const spans = new Map<number, { to: number; parts: MessagePart[] }>();
  const flush = (to: number) => {
    // Parts keep going to a merged group that already covers the current step.
    const start =
      [...spans].find(
        ([from, span]) => from <= current && current <= span.to,
      )?.[0] ?? current;
    const span = spans.get(start) ?? { to: start, parts: [] };
    span.to = Math.max(span.to, to);
    span.parts.push(...pending);
    spans.set(start, span);
    pending = [];
  };

  for (const part of parts) {
    if (part.type !== "tool_call" || !Array.isArray(part.tool_calls)) {
      pending.push(part);
      continue;
    }
    for (const tool of part.tool_calls) {
      const next = planOf(tool);
      if (!next) {
        pending.push({ ...part, tool_calls: [tool] });
        continue;
      }
      if (!plan) {
        lead.push(...pending);
        pending = [];
      } else {
        let to = current;
        while (
          next.items[to + 1]?.status === "completed" &&
          plan.items[to + 1]?.status !== "completed"
        ) {
          to++;
        }
        flush(to);
      }
      plan = next;
      const active = next.items.findIndex(
        (item) => item.status === "in_progress",
      );
      const open = next.items.findIndex((item) => item.status !== "completed");
      current = active >= 0 ? active : open >= 0 ? open : next.items.length - 1;
    }
  }
  if (!plan) return null;
  flush(current);

  const last = plan.items.length - 1;
  const groups: StepGroup[] = [];
  for (let from = 0; from <= last; ) {
    const to = Math.min(last, spans.get(from)?.to ?? from);
    const steps = plan.items.slice(from, to + 1);
    groups.push({
      from,
      to,
      status: steps.some((item) => item.status === "in_progress")
        ? "in_progress"
        : steps.every((item) => item.status === "completed")
        ? "completed"
        : "pending",
      // Spans past the end (the plan got shorter) fall into the last group.
      parts: [...spans]
        .filter(([start]) => start >= from && (start <= to || to === last))
        .flatMap(([, span]) => span.parts),
    });
    from = to + 1;
  }
  return { plan, lead, groups };
}
