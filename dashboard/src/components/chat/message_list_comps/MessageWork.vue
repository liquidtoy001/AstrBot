<template>
  <div v-if="processBlocks.length" class="message-work">
    <button
      type="button"
      class="process-toggle"
      :aria-expanded="expanded"
      @click="
        expanded = !expanded;
        visited = true;
      "
    >
      <ThinkingIndicator v-if="isStreaming">{{ title }}</ThinkingIndicator>
      <span v-else>{{ title }}</span>
      <ChevronRight
        :size="18"
        :stroke-width="1.75"
        class="process-chevron"
        :class="{ 'is-expanded': expanded }"
        aria-hidden="true"
      />
    </button>
    <div
      class="process-collapse"
      :class="{ 'is-expanded': expanded }"
      :aria-hidden="!expanded"
      :inert="expanded ? undefined : ''"
    >
      <div class="process-collapse-inner">
        <div v-if="visited" class="message-work-content">
          <template v-if="steps">
            <slot :blocks="steps.lead" :offset="0" :flat="true" />
            <section
              v-for="group in steps.groups"
              :key="group.from"
              class="plan-step"
              :class="`is-${group.status}`"
            >
              <div class="plan-step-title">
                <CircleCheck
                  v-if="group.status === 'completed'"
                  :size="16"
                  aria-hidden="true"
                />
                <span
                  v-else-if="group.status === 'in_progress'"
                  class="plan-dot"
                  aria-hidden="true"
                />
                <Circle v-else :size="16" aria-hidden="true" />
                <span>{{ group.title }}</span>
                <span class="d-sr-only">{{
                  tm(`plan.status.${group.status}`)
                }}</span>
              </div>
              <div v-if="group.blocks.length" class="plan-step-body">
                <slot :blocks="group.blocks" :offset="0" :flat="true" />
              </div>
            </section>
          </template>
          <slot v-else :blocks="processBlocks" :offset="0" :flat="false" />
        </div>
      </div>
    </div>
  </div>
  <slot :blocks="finalBlocks" :offset="processBlocks.length" :flat="false" />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ChevronRight, Circle, CircleCheck } from "@lucide/vue";
import ThinkingIndicator from "@/components/chat/ThinkingIndicator.vue";
import { groupByStep } from "@/components/chat/message_list_comps/taskPlan";
import {
  messageBlocks,
  type MessageDisplayBlock,
} from "@/composables/useMessages";
import { useModuleI18n } from "@/i18n/composables";
import "@/components/chat/message_list_comps/processCollapse.css";
import "@/components/chat/message_list_comps/taskPlan.css";

const props = defineProps<{
  blocks: MessageDisplayBlock[];
  isUser: boolean;
  isStreaming: boolean;
  stats?: Record<string, unknown>;
  createdAt?: string;
}>();
const { tm } = useModuleI18n("features/chat");
const expanded = ref(false);
const visited = ref(false);
const now = ref(Date.now());
const liveStart = ref<number | null>(null);
const liveEnd = ref<number | null>(null);
let timer: ReturnType<typeof setInterval> | undefined;

const workBlocks = computed(() => {
  if (props.isUser) return { process: [], response: props.blocks };
  const boundary =
    props.blocks.length -
    (props.blocks[props.blocks.length - 1]?.kind === "content" ? 1 : 0);
  const process: MessageDisplayBlock[] = [];
  const response: MessageDisplayBlock = { kind: "content", parts: [] };
  for (const [index, block] of props.blocks.entries()) {
    if (index >= boundary) {
      response.parts.push(...block.parts);
      continue;
    }
    // Interactive views remain visible even when more tool output follows them.
    const parts = block.parts.filter((part) => {
      if (part.type !== "view") return true;
      response.parts.push(part);
      return false;
    });
    if (!parts.length) continue;
    const previous = process[process.length - 1];
    if (previous?.kind === block.kind) previous.parts.push(...parts);
    else process.push({ kind: block.kind, parts });
  }
  return { process, response: response.parts.length ? [response] : [] };
});
const processBlocks = computed(() => workBlocks.value.process);
const finalBlocks = computed(() => workBlocks.value.response);
// With a plan, the process is shown step by step: each step is a heading over
// what was done for it (see groupByStep). The plan itself is the latest
// update_plan call; while the reply runs it is also docked on the input box.
const steps = computed(() => {
  const grouped = groupByStep(
    processBlocks.value.flatMap((block) => block.parts),
  );
  if (!grouped) return null;
  const { plan } = grouped;
  return {
    plan,
    lead: messageBlocks({ type: "bot", message: grouped.lead }),
    groups: grouped.groups.map((group) => ({
      ...group,
      // A reply that ended early has no step in progress any more.
      status:
        group.status === "in_progress" && !props.isStreaming
          ? "pending"
          : group.status,
      title:
        group.from === group.to
          ? plan.items[group.from].content
          : tm("plan.stepRange", {
              from: group.from + 1,
              to: group.to + 1,
              names: plan.items
                .slice(group.from, group.to + 1)
                .map((item) => item.content)
                .join(tm("plan.separator")),
            }),
      blocks: messageBlocks({ type: "bot", message: group.parts }),
    })),
  };
});

watch(
  () => props.isStreaming,
  (streaming) => {
    clearInterval(timer);
    if (streaming) {
      expanded.value = true;
      visited.value = true;
      now.value = Date.now();
      const created = Date.parse(props.createdAt || "");
      liveStart.value = Number.isFinite(created) ? created : now.value;
      liveEnd.value = null;
      timer = setInterval(() => {
        now.value = Date.now();
      }, 1000);
    } else if (liveStart.value !== null) {
      expanded.value = false;
      liveEnd.value = Date.now();
    }
  },
  { immediate: true },
);
onBeforeUnmount(() => clearInterval(timer));

const workTitle = computed(() => {
  const stats = props.isStreaming ? undefined : props.stats;
  let duration: number | null = null;
  for (const key of ["duration", "total_duration"]) {
    const value = stats?.[key];
    if (value != null && Number.isFinite(Number(value)) && Number(value) >= 0) {
      duration = Number(value);
      break;
    }
  }
  if (
    duration === null &&
    stats?.start_time != null &&
    stats?.end_time != null
  ) {
    const elapsed = Number(stats.end_time) - Number(stats.start_time);
    if (Number.isFinite(elapsed) && elapsed >= 0) duration = elapsed;
  }
  if (duration === null && liveStart.value !== null) {
    duration = ((liveEnd.value ?? now.value) - liveStart.value) / 1000;
  }
  // Older history may have no timing metadata; do not invent a duration for it.
  if (duration === null) return tm("reasoning.workCompleted");
  const total = Math.max(0, Math.floor(duration));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  const time =
    hours > 0
      ? tm("reasoning.durationHours", { hours, minutes, seconds })
      : minutes > 0
      ? tm("reasoning.durationMinutes", { minutes, seconds })
      : tm("reasoning.durationSeconds", { seconds });
  return tm(props.isStreaming ? "reasoning.working" : "reasoning.worked", {
    duration: time,
  });
});
// "Working for 9s · Step 4/5" while running, "Worked for 11s · Plan: 5/5 done" after.
const title = computed(() => {
  const plan = steps.value?.plan;
  if (!plan) return workTitle.value;
  const total = plan.items.length;
  const active = plan.items.findIndex((item) => item.status === "in_progress");
  const summary = props.isStreaming
    ? tm("plan.atStep", {
        step: active >= 0 ? active + 1 : Math.min(total, plan.done + 1),
        total,
      })
    : tm("plan.progress", { done: plan.done, total });
  return `${workTitle.value} · ${summary}`;
});
</script>

<style scoped>
.message-work {
  margin: 6px 0 12px;
}
.message-work-content {
  padding: 0 0 4px;
  margin-top: 2px;
}
.message-work-content > :deep(*) + :deep(*) {
  margin-top: 12px;
}
.plan-step-title {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 14px;
  line-height: 1.6;
  color: rgba(var(--v-theme-on-surface), 0.62);
}
.plan-step-title > svg,
.plan-step-title > .plan-dot {
  flex-shrink: 0;
  margin-top: 3px;
}
.plan-step.is-completed .plan-step-title > svg {
  color: rgb(var(--v-theme-success));
}
.plan-step.is-in_progress .plan-step-title {
  color: rgba(var(--v-theme-on-surface), 0.92);
  font-weight: 500;
}
.plan-step.is-pending .plan-step-title {
  color: rgba(var(--v-theme-on-surface), 0.45);
}
.plan-step-body {
  margin-top: 6px;
  padding-left: 24px;
}
.plan-step-body > :deep(*) + :deep(*) {
  margin-top: 12px;
}
</style>
