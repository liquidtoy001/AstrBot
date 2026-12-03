import { computed, onUnmounted, ref, watch, type Ref } from "vue";
import { chatApi } from "@/api/v1";

export type SubagentState =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "timed_out"
  | "interrupted";

export type Subagent = {
  agent_id: string;
  name: string;
  state: SubagentState;
  task?: string;
  result?: string | null;
  error?: string | null;
  completed_steps: number;
  started_at?: number | null;
  finished_at?: number | null;
  provider_id?: string | null;
  config_name?: string | null;
  model?: string | null;
};

// One store for the conversation's sub-agents, shared by the chips under
// every reply, so all of them show the same polled state.
const agents = ref<Subagent[]>([]);
const now = ref(Date.now() / 1000);
let loadGeneration = 0;
let currentSession: string | null = null;
let serverClockOffset = 0;
let pollTimer: ReturnType<typeof setTimeout> | null = null;
let clockTimer: ReturnType<typeof setInterval> | null = null;

export function isSubagentActive(agent: Subagent) {
  return agent.state === "running" || agent.state === "pending";
}

async function load(running: boolean) {
  const generation = ++loadGeneration;
  if (pollTimer) clearTimeout(pollTimer);
  pollTimer = null;
  const sessionId = currentSession;
  if (!sessionId) {
    agents.value = [];
    return;
  }
  try {
    const response = await chatApi.listSubagents(sessionId);
    if (generation !== loadGeneration || sessionId !== currentSession) return;
    // On an error the chips keep the last known state until the next poll.
    if (response.data.status === "ok") {
      agents.value = response.data.data.agents || [];
      const serverTime = response.data.data.server_time;
      if (typeof serverTime === "number" && Number.isFinite(serverTime)) {
        serverClockOffset = serverTime - Date.now() / 1000;
        now.value = serverTime;
      }
    }
  } catch {
    if (generation !== loadGeneration || sessionId !== currentSession) return;
  }
  const active = agents.value.some(isSubagentActive);
  // Tick the elapsed timers only while something is running.
  if (active && !clockTimer) {
    clockTimer = setInterval(
      () => (now.value = Date.now() / 1000 + serverClockOffset),
      1000,
    );
  } else if (!active && clockTimer) {
    clearInterval(clockTimer);
    clockTimer = null;
  }
  if (running || active) {
    pollTimer = setTimeout(() => load(running), 2000);
  }
}

/**
 * Drive polling for the current conversation. Call once, from the chat page,
 * with a null session while the conversation has started no sub-agents.
 */
export function useSessionSubagentsPolling(
  sessionId: Ref<string | null>,
  running: Ref<boolean>,
) {
  watch(
    () => [sessionId.value, running.value] as const,
    ([id, isRunning]) => {
      if (id !== currentSession) {
        if (clockTimer) clearInterval(clockTimer);
        clockTimer = null;
        currentSession = id;
        serverClockOffset = 0;
        agents.value = [];
      }
      void load(isRunning);
    },
    { immediate: true },
  );
  onUnmounted(() => {
    loadGeneration += 1;
    if (pollTimer) clearTimeout(pollTimer);
    if (clockTimer) clearInterval(clockTimer);
    pollTimer = null;
    clockTimer = null;
    currentSession = null;
  });
}

export function useSessionSubagents() {
  const byId = computed(
    () => new Map(agents.value.map((agent) => [agent.agent_id, agent])),
  );
  return { byId, now };
}

/** Seconds since the current input started, frozen once it finished. */
export function subagentElapsed(agent: Subagent, nowSeconds: number) {
  if (!agent.started_at) return null;
  const end = agent.finished_at || nowSeconds;
  return Math.max(0, Math.round(end - agent.started_at));
}

export function formatElapsed(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  const rest = String(seconds % 60).padStart(2, "0");
  return `${minutes}:${rest}`;
}

/**
 * Short model name, the same rule for every provider: drop the vendor path,
 * the family prefix and trailing version numbers, so
 * anthropic/claude-haiku-5-5 -> haiku and openai/gpt-6-luna -> luna.
 */
export function subagentModelName(agent: Subagent) {
  const full = String(agent.model || agent.provider_id || "").replace(
    /^.*\//,
    "",
  );
  return (
    full
      .replace(/^(claude|gpt-[\d.]+|gemini-[\d.]+)-/i, "")
      .replace(/(-\d+(\.\d+)?)+$/, "") || full
  );
}

/** Short identity for chips: the model, else the agent config or agent name. */
export function subagentIdentity(agent: Subagent) {
  return subagentModelName(agent) || agent.config_name || agent.name;
}

/** A short task name from the display name or the task's first line. */
export function subagentTaskName(agent: Subagent) {
  // Session names often repeat the agent config or model name already shown
  // in the label ("haiku-worker 火星农场", "luna-火星农场").
  let name = agent.name || "";
  const model = subagentModelName(agent);
  for (const prefix of [
    agent.config_name,
    String(agent.model || "").replace(/^.*\//, ""),
    model,
  ]) {
    if (!prefix || !name.toLowerCase().startsWith(prefix.toLowerCase()))
      continue;
    const rest = name.slice(prefix.length);
    if (rest && !/^[\s:：·_-]/.test(rest)) continue;
    name = rest.replace(/^[\s:：·_-]+/, "");
    break;
  }
  const source =
    name && name !== "worker"
      ? name
      : String(agent.task || "")
          .split(/\r?\n/)
          .find((line) => line.trim()) || agent.name;
  const text = source.trim();
  return text.length > 16 ? `${text.slice(0, 15)}…` : text;
}

/** i18n key suffix for the chip's activity text. */
export function subagentActivity(agent: Subagent) {
  if (agent.state === "pending") return "queued";
  if (agent.state === "running") return "running";
  if (agent.state === "completed") return "done";
  if (agent.state === "cancelled") return "stopped";
  return "failed";
}

// Sub-agent colors: none is the blue or gold of the reply avatar's star, and
// each has a darker shade for light themes and a lighter one for dark themes.
const SUBAGENT_COLORS = [
  { light: "#00845f", dark: "#2cc495" }, // green
  { light: "#6e56cf", dark: "#a996f2" }, // violet
  { light: "#a8558a", dark: "#e09ac6" }, // magenta
  { light: "#c8414b", dark: "#f27a82" }, // coral
];

/** Stable color of one sub-agent, the same in every chip that shows it. */
export function subagentColor(agentId: string) {
  let hash = 0;
  for (const ch of agentId) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return SUBAGENT_COLORS[hash % SUBAGENT_COLORS.length];
}

/** Agent ids returned by spawn_agent calls in a reply's message parts. */
export function spawnedAgentIds(parts: unknown): string[] {
  if (!Array.isArray(parts)) return [];
  const ids: string[] = [];
  for (const part of parts) {
    if (part?.type !== "tool_call" || !Array.isArray(part.tool_calls)) continue;
    for (const call of part.tool_calls) {
      if (call?.name !== "spawn_agent" || !call.result) continue;
      try {
        const result =
          typeof call.result === "string"
            ? JSON.parse(call.result)
            : call.result;
        if (result?.agent_id) ids.push(String(result.agent_id));
      } catch {
        // Unfinished or non-JSON result: no agent yet.
      }
    }
  }
  return ids;
}

/**
 * Map each reply to delivered sub-agent results to the reply that started
 * those sub-agents, so ChatUI shows both in one bubble. A user message or any
 * other reply in between ends the group.
 */
export function subagentFollowUpRoots(
  records: Array<{
    content?: { type?: string; message?: unknown; subagentResults?: string[] };
  }>,
): Map<number, number> {
  const roots = new Map<number, number>();
  let root = -1;
  let spawned = new Set<string>();
  records.forEach((record, index) => {
    if (record.content?.type !== "bot") {
      root = -1;
      return;
    }
    const results = record.content.subagentResults;
    if (root >= 0 && results?.some((id) => spawned.has(id))) {
      roots.set(index, root);
    } else {
      root = index;
      spawned = new Set();
    }
    for (const id of spawnedAgentIds(record.content.message)) spawned.add(id);
  });
  return roots;
}
