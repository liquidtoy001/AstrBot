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
      <span v-if="activity.issues.length" class="activity-flag">
        <TriangleAlert :size="13" class="text-warning" aria-hidden="true" />
        {{ tm("activity.flagged", { count: activity.issues.length }) }}
      </span>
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
          <div v-if="activity.toolCount && !isStreaming" class="activity-line">
            <span>{{ summary }}</span>
            <button
              v-if="activity.issues.length"
              type="button"
              class="activity-filter"
              :aria-pressed="issuesOnly"
              @click="issuesOnly = !issuesOnly"
            >
              {{ issuesOnly ? tm("activity.showAll") : tm("activity.showFlagged") }}
            </button>
          </div>
          <ReasoningTimeline
            v-if="issuesOnly && activity.issues.length"
            :parts="[{ type: 'tool_call', tool_calls: activity.issues }]"
            :is-dark="isDark"
            :is-streaming="isStreaming"
          />
          <slot v-else :blocks="processBlocks" :offset="0" />
        </div>
      </div>
    </div>
  </div>
  <slot :blocks="finalBlocks" :offset="processBlocks.length" />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ChevronRight, TriangleAlert } from "@lucide/vue";
import ThinkingIndicator from "@/components/chat/ThinkingIndicator.vue";
import type { MessageDisplayBlock } from "@/composables/useMessages";
import { summarizeToolActivity } from "@/utils/chatToolActivity";
import ReasoningTimeline from "./ReasoningTimeline.vue";
import { useModuleI18n } from "@/i18n/composables";
import "@/components/chat/message_list_comps/processCollapse.css";

const props = defineProps<{
  blocks: MessageDisplayBlock[];
  isUser: boolean;
  isStreaming: boolean;
  isDark?: boolean;
  stats?: Record<string, unknown>;
  createdAt?: string;
}>();
const { tm } = useModuleI18n("features/chat");
const expanded = ref(false);
const visited = ref(false);
const issuesOnly = ref(false);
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
const activity = computed(() =>
  summarizeToolActivity(processBlocks.value.flatMap((block) => block.parts)),
);
const summary = computed(() =>
  Object.entries(activity.value.categories)
    .filter(([, count]) => count > 0)
    .map(([category, count]) => tm(`activity.${category}`, { count }))
    .join(tm("reasoning.summarySeparator")),
);
watch(() => activity.value.issues.length, (count) => {
  if (!count) issuesOnly.value = false;
});

watch(
  () => props.isStreaming,
  (streaming) => {
    clearInterval(timer);
    if (streaming) {
      expanded.value = true;
      issuesOnly.value = false;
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

const title = computed(() => {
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
</script>

<style scoped>
.message-work {
  margin: 6px 0 12px;
}
.activity-flag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 0.8125rem;
}
.activity-line {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0 12px;
  margin-bottom: 4px;
  font-size: 0.8125rem;
  color: rgba(var(--v-theme-on-surface), 0.62);
}
.activity-filter {
  padding: 0;
  border: 0;
  background: transparent;
  color: rgb(var(--v-theme-primary));
  font: inherit;
  cursor: pointer;
}
.activity-filter:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
  border-radius: 4px;
}
.message-work-content {
  padding: 0 0 4px;
  margin-top: 2px;
}
.message-work-content > :deep(*) + :deep(*) {
  margin-top: 12px;
}
</style>
