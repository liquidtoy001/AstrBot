<template>
  <div class="plan-card">
    <button
      type="button"
      class="process-toggle"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <ListChecks :size="17" :stroke-width="1.75" aria-hidden="true" />
      <span>{{ tm("plan.progress", { done, total: items.length }) }}</span>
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
        <ol class="plan-items">
          <li
            v-for="(item, index) in items"
            :key="index"
            class="plan-item"
            :class="`is-${item.status}`"
          >
            <CircleCheck
              v-if="item.status === 'completed'"
              :size="16"
              aria-hidden="true"
            />
            <CircleDot
              v-else-if="item.status === 'in_progress'"
              :size="16"
              aria-hidden="true"
            />
            <Circle v-else :size="16" aria-hidden="true" />
            <span class="plan-item-text">{{ item.content }}</span>
            <span class="sr-only">{{ tm(`plan.status.${item.status}`) }}</span>
          </li>
        </ol>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import {
  ChevronRight,
  Circle,
  CircleCheck,
  CircleDot,
  ListChecks,
} from "@lucide/vue";
import { useModuleI18n } from "@/i18n/composables";
import type { PlanItem } from "@/components/chat/message_list_comps/taskPlan";
import "@/components/chat/message_list_comps/processCollapse.css";

const props = defineProps<{ items: PlanItem[]; isStreaming: boolean }>();
const { tm } = useModuleI18n("features/chat");
const done = computed(
  () => props.items.filter((item) => item.status === "completed").length,
);
// Open while the reply is running; fold into one line when it ends.
const expanded = ref(props.isStreaming);
watch(
  () => props.isStreaming,
  (streaming) => {
    expanded.value = streaming;
  },
);
</script>

<style scoped>
.plan-card {
  margin: 6px 0 12px;
}
.plan-items {
  list-style: none;
  margin: 4px 0 2px;
  padding: 0;
}
.plan-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 14px;
  line-height: 1.6;
  padding: 2px 0;
  color: rgba(var(--v-theme-on-surface), 0.62);
}
.plan-item > svg {
  flex-shrink: 0;
  margin-top: 3px;
}
.plan-item.is-in_progress {
  color: rgba(var(--v-theme-on-surface), 0.92);
  font-weight: 500;
}
.plan-item.is-in_progress > svg {
  color: rgb(var(--v-theme-primary));
}
.plan-item.is-completed > svg {
  color: rgb(var(--v-theme-success));
}
.plan-item.is-completed .plan-item-text {
  text-decoration: line-through;
  text-decoration-color: rgba(var(--v-theme-on-surface), 0.35);
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
</style>
