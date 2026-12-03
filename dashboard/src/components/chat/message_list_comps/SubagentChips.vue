<template>
  <div v-if="chips.length" class="subagent-chips">
    <v-menu
      v-for="chip in chips"
      :key="chip.agent.agent_id"
      location="bottom start"
      :close-on-content-click="false"
    >
      <template #activator="{ props: menuProps }">
        <button
          v-bind="menuProps"
          type="button"
          class="subagent-chip"
          :class="`subagent-chip--${chip.tone}`"
          :title="subagentTaskName(chip.agent)"
          :style="chip.style"
        >
          <SubagentStar
            :agent-id="chip.agent.agent_id"
            :active="chip.tone === 'active'"
            :muted="chip.tone === 'ended'"
          />
          <span class="subagent-chip-name">{{
            subagentIdentity(chip.agent)
          }}</span>
          <span class="subagent-chip-activity">{{ chip.activity }}</span>
        </button>
      </template>
      <v-card class="subagent-card" elevation="4">
        <div class="subagent-card-title">
          <SubagentStar
            :agent-id="chip.agent.agent_id"
            :active="chip.tone === 'active'"
            :muted="chip.tone === 'ended'"
          />
          <span>{{ chip.agent.name }}</span>
        </div>
        <div class="subagent-card-meta">
          {{
            [
              tm(`subagents.states.${chip.agent.state}`),
              tm("subagents.steps", { count: chip.agent.completed_steps }),
              elapsed(chip.agent),
            ]
              .filter(Boolean)
              .join(" · ")
          }}
        </div>
        <div
          v-if="chip.agent.config_name || chip.agent.provider_id"
          class="subagent-card-meta"
        >
          {{
            [
              chip.agent.config_name,
              chip.agent.provider_id && chip.agent.model
                ? `${chip.agent.provider_id} / ${chip.agent.model}`
                : chip.agent.provider_id,
            ]
              .filter(Boolean)
              .join(" · ")
          }}
        </div>
        <div v-if="chip.agent.task" class="subagent-card-clip">
          {{ tm("subagents.task") }}{{ chip.agent.task }}
        </div>
        <div
          v-if="chip.agent.error"
          class="subagent-card-clip subagent-card-error"
        >
          {{ chip.agent.error }}
        </div>
        <div v-else-if="chip.agent.result" class="subagent-card-clip">
          {{ tm("subagents.result") }}{{ chip.agent.result }}
        </div>
      </v-card>
    </v-menu>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import SubagentStar from "@/components/chat/SubagentStar.vue";
import {
  formatElapsed,
  isSubagentActive,
  subagentActivity,
  subagentColor,
  subagentElapsed,
  subagentIdentity,
  subagentTaskName,
  useSessionSubagents,
  type Subagent,
} from "@/composables/useSessionSubagents";
import { useModuleI18n } from "@/i18n/composables";

// One chip per sub-agent a reply started, from the conversation's polled
// sub-agent state; selecting a chip shows that agent's task and result.
const props = defineProps<{
  agentIds: string[];
}>();

const { tm } = useModuleI18n("features/chat");
const { byId, now } = useSessionSubagents();

const chips = computed(() =>
  props.agentIds.flatMap((id) => {
    const agent = byId.value.get(id);
    if (!agent) return [];
    const activity = subagentActivity(agent);
    const color = subagentColor(id);
    return [
      {
        agent,
        activity: tm(`subagents.activity.${activity}`),
        style: { "--agent-light": color.light, "--agent-dark": color.dark },
        tone: isSubagentActive(agent)
          ? "active"
          : activity === "done"
          ? "done"
          : "ended",
      },
    ];
  }),
);

function elapsed(agent: Subagent) {
  const seconds = subagentElapsed(agent, now.value);
  return seconds === null ? "" : formatElapsed(seconds);
}
</script>

<style scoped>
.subagent-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 6px 0 2px;
}

.subagent-chip {
  --agent-color: var(--agent-light);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 3px 10px 3px 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.12);
  border-radius: 999px;
  color: rgba(var(--v-theme-on-surface), 0.72);
  font: inherit;
  font-size: 12px;
  line-height: 1.4;
}

.v-theme--dark .subagent-chip {
  --agent-color: var(--agent-dark);
}

.subagent-chip:hover {
  background: rgba(var(--v-theme-on-surface), 0.05);
}

.subagent-chip-name {
  font-weight: 600;
  color: rgb(var(--v-theme-on-surface));
}

.subagent-chip-activity {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.subagent-chip--active {
  border-color: rgba(var(--v-theme-primary), 0.45);
}

/* Same period and phase as the star, so both breathe in the agent's color. */
.subagent-chip--active .subagent-chip-activity {
  animation: subagent-chip-breathe 2s ease-in-out infinite;
}

@keyframes subagent-chip-breathe {
  0%,
  100% {
    color: rgba(var(--v-theme-on-surface), 0.55);
  }
  50% {
    color: var(--agent-color);
  }
}

@media (prefers-reduced-motion: reduce) {
  .subagent-chip--active .subagent-chip-activity {
    animation: none;
    color: var(--agent-color);
  }
}

.subagent-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 320px;
  max-width: calc(100vw - 32px);
  padding: 10px 12px;
  font-size: 13px;
  line-height: 1.4;
}

.subagent-card-title {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-weight: 600;
  word-break: break-word;
}

.subagent-card-meta {
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-size: 12px;
}

.subagent-card-clip {
  display: -webkit-box;
  overflow: hidden;
  color: rgba(var(--v-theme-on-surface), 0.72);
  font-size: 12px;
  word-break: break-word;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
}

.subagent-card-error {
  color: rgb(var(--v-theme-error));
}
</style>
