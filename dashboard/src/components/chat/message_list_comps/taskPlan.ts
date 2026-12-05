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
 * Complete the current step and start the next one: the step in progress (or
 * else the first open one) is done, and the first open step after it (or else
 * the first open one) starts. Same rule as backend `advance_plan`.
 *
 * @returns The updated steps, or null when every step is already completed.
 */
export function advancePlan(items: PlanItem[]): PlanItem[] | null {
  const open = items.flatMap((item, i) =>
    item.status === "completed" ? [] : [i],
  );
  if (!open.length) return null;
  const current =
    open.find((i) => items[i].status === "in_progress") ?? open[0];
  const following = open.filter((i) => i !== current);
  const next = following.find((i) => i > current) ?? following[0];
  return items.map((item, i) => ({
    ...item,
    status:
      i === current ? "completed" : i === next ? "in_progress" : item.status,
  }));
}

/**
 * Read the plan after an `update_plan` tool call (see backend plan_tools.py):
 * either the whole list it sends, or `advance: true` applied to the plan so far.
 *
 * @param tool The tool call.
 * @param previous The plan before this call, needed to apply an advance.
 * @returns The steps and how many are completed, or null when the call is not
 *   a plan update, the backend rejected it (its result starts with "error:"),
 *   or it advances a plan this reply does not have, so the previous valid
 *   plan stays on screen.
 */
export function planOf(
  tool: Record<string, unknown>,
  previous: Plan | null = null,
): Plan | null {
  if (tool.name !== "update_plan") return null;
  if (typeof tool.result === "string" && tool.result.startsWith("error:")) {
    return null;
  }
  const args = parseJsonSafe(tool.args ?? tool.arguments) as {
    items?: unknown;
    advance?: unknown;
  } | null;
  // A whole list wins over advance; accept a list sent JSON-encoded.
  let items = args?.items;
  if (typeof items === "string") items = parseJsonSafe(items);
  if (!(Array.isArray(items) && items.length) && args?.advance) {
    items = previous && advancePlan(previous.items);
  }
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
      const next = planOf(tool, plan);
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
