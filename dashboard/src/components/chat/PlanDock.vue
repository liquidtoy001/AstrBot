<template>
  <div class="plan-dock">
    <div
      class="process-collapse"
      :class="{ 'is-expanded': expanded }"
      :aria-hidden="!expanded"
      :inert="expanded ? undefined : ''"
    >
      <div class="process-collapse-inner">
        <ol class="plan-dock-list">
          <li
            v-for="(item, index) in plan.items"
            :key="index"
            class="plan-dock-item"
            :class="[
              `is-${item.status}`,
              { 'is-just-done': justDone.has(item.content) },
            ]"
          >
            <CircleCheck
              v-if="item.status === 'completed'"
              :size="16"
              aria-hidden="true"
            />
            <span
              v-else-if="item.status === 'in_progress'"
              class="plan-dot"
              aria-hidden="true"
            />
            <Circle v-else :size="16" aria-hidden="true" />
            <span class="plan-dock-item-text">{{ item.content }}</span>
            <span class="d-sr-only">{{
              tm(`plan.status.${item.status}`)
            }}</span>
          </li>
        </ol>
      </div>
    </div>
    <button
      type="button"
      class="plan-dock-bar"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span class="plan-dock-cells" aria-hidden="true">
        <span
          v-for="(item, index) in plan.items"
          :key="index"
          :class="`is-${item.status}`"
        />
      </span>
      <CircleCheck
        v-if="allDone"
        :size="16"
        class="plan-dock-done"
        aria-hidden="true"
      />
      <span v-else class="plan-dot" aria-hidden="true" />
      <span class="plan-dock-label">
        <transition name="plan-dock-step">
          <span :key="label" class="plan-dock-step">{{ label }}</span>
        </transition>
      </span>
      <span class="plan-dock-count"
        >{{ plan.done }}/{{ plan.items.length }}</span
      >
      <ChevronUp
        :size="16"
        class="plan-dock-chevron"
        :class="{ 'is-expanded': expanded }"
        aria-hidden="true"
      />
    </button>
  </div>
</template>

<script setup lang="ts">
// The plan of the running reply, docked on the input box (see Chat.vue): the
// current step, how far along it is, and the whole list when opened.
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ChevronUp, Circle, CircleCheck } from "@lucide/vue";
import { useModuleI18n } from "@/i18n/composables";
import type { Plan } from "@/components/chat/message_list_comps/taskPlan";
import "@/components/chat/message_list_comps/processCollapse.css";
import "@/components/chat/message_list_comps/taskPlan.css";

const props = defineProps<{ plan: Plan }>();
const { tm } = useModuleI18n("features/chat");
const expanded = ref(false);
const allDone = computed(() => props.plan.done === props.plan.items.length);
const label = computed(() => {
  if (allDone.value) return tm("plan.allDone");
  const { items } = props.plan;
  const active = items.findIndex((item) => item.status === "in_progress");
  const index =
    active >= 0
      ? active
      : items.findIndex((item) => item.status !== "completed");
  return tm("plan.dockStep", { step: index + 1, name: items[index].content });
});

// A step ticked while the dock is shown pops its check. The first render and a
// plan whose steps changed show the state as it is.
const justDone = ref(new Set<string>());
let justDoneTimer: ReturnType<typeof setTimeout> | undefined;
watch(
  () => props.plan.items,
  (items, previous) => {
    if (
      !previous ||
      items.length !== previous.length ||
      items.some((item, index) => item.content !== previous[index].content)
    ) {
      return;
    }
    const ticked = items
      .filter(
        (item, index) =>
          item.status === "completed" && previous[index].status !== "completed",
      )
      .map((item) => item.content);
    if (!ticked.length) return;
    justDone.value = new Set(ticked);
    clearTimeout(justDoneTimer);
    justDoneTimer = setTimeout(() => (justDone.value = new Set()), 600);
  },
);
onBeforeUnmount(() => clearTimeout(justDoneTimer));
</script>

<style scoped>
/* Same place and frame as the docked approval card. */
.plan-dock {
  margin: 0 0 8px;
  padding: 2px 0 8px;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.1);
}

.plan-dock-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 2px;
  border: 0;
  background: transparent;
  color: rgba(var(--v-theme-on-surface), 0.82);
  font: inherit;
  font-size: 13px;
  line-height: 1.6;
  text-align: left;
  cursor: pointer;
}

.plan-dock-bar:focus-visible {
  outline: 2px solid rgb(var(--v-theme-primary));
  outline-offset: 2px;
  border-radius: 4px;
}

/* Cells keep their size; only a long plan squeezes them to fit 30% of the bar. */
.plan-dock-cells {
  display: flex;
  flex-shrink: 0;
  gap: 3px;
  max-width: 30%;
}

.plan-dock-cells > span {
  flex: 0 1 auto;
  width: 12px;
  min-width: 3px;
  height: 3px;
  border-radius: 2px;
  background: rgba(var(--v-theme-on-surface), 0.16);
}

.plan-dock-cells > .is-completed {
  background: rgb(var(--v-theme-success));
}

.plan-dock-cells > .is-in_progress {
  background: rgba(var(--v-theme-primary), 0.6);
}

.plan-dock-done {
  flex-shrink: 0;
  color: rgb(var(--v-theme-success));
}

.plan-dock-bar > .plan-dot {
  flex-shrink: 0;
}

/* Changing step: the old text rises and fades, the new one comes up from below. */
.plan-dock-label {
  display: grid;
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.plan-dock-step {
  grid-area: 1 / 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-dock-step-enter-active {
  transition:
    opacity 240ms cubic-bezier(0.22, 1, 0.36, 1) 80ms,
    transform 240ms cubic-bezier(0.22, 1, 0.36, 1) 80ms;
}

.plan-dock-step-leave-active {
  transition:
    opacity 160ms ease,
    transform 160ms ease;
}

.plan-dock-step-enter-from {
  opacity: 0;
  transform: translateY(8px);
}

.plan-dock-step-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

.plan-dock-count {
  flex-shrink: 0;
  color: rgba(var(--v-theme-on-surface), 0.6);
  font-variant-numeric: tabular-nums;
}

.plan-dock-chevron {
  flex-shrink: 0;
  color: rgba(var(--v-theme-on-surface), 0.6);
  transition: transform 320ms cubic-bezier(0.22, 1, 0.36, 1);
}

.plan-dock-chevron.is-expanded {
  transform: rotate(180deg);
}

.plan-dock-list {
  max-height: 40vh;
  margin: 0 0 6px;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.plan-dock-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 2px 8px;
  border-radius: 6px;
  color: rgba(var(--v-theme-on-surface), 0.82);
  font-size: 14px;
  line-height: 1.6;
  transition: background-color 200ms ease;
}

.plan-dock-item > svg,
.plan-dock-item > .plan-dot {
  flex-shrink: 0;
  margin-top: 3px;
}

.plan-dock-item.is-pending {
  color: rgba(var(--v-theme-on-surface), 0.62);
}

.plan-dock-item.is-pending > svg {
  color: rgba(var(--v-theme-on-surface), 0.38);
}

.plan-dock-item.is-completed > svg {
  color: rgb(var(--v-theme-success));
}

.plan-dock-item.is-completed .plan-dock-item-text {
  opacity: 0.5;
  transition: opacity 220ms ease;
}

.plan-dock-item.is-in_progress {
  background: rgba(var(--v-theme-primary), 0.1);
  color: rgba(var(--v-theme-on-surface), 0.92);
  font-weight: 500;
}

/* Timing as the answered approval card in ButtonActionRow.vue. */
.plan-dock-item.is-just-done > svg {
  animation: plan-check-pop 460ms cubic-bezier(0.34, 1.56, 0.64, 1) both;
}

.plan-dock-item.is-just-done > svg path {
  stroke-dasharray: 20;
  stroke-dashoffset: 20;
  animation: plan-check-draw 360ms cubic-bezier(0.22, 1, 0.36, 1) 160ms forwards;
}

@keyframes plan-check-pop {
  0% {
    opacity: 0;
    transform: scale(0.4);
  }

  55% {
    transform: scale(1.1);
  }
}

@keyframes plan-check-draw {
  to {
    stroke-dashoffset: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .plan-dock-step-enter-active,
  .plan-dock-step-leave-active,
  .plan-dock-chevron,
  .plan-dock-item,
  .plan-dock-item.is-completed .plan-dock-item-text {
    transition: none;
  }

  .plan-dock-item.is-just-done > svg,
  .plan-dock-item.is-just-done > svg path {
    animation: none;
    stroke-dashoffset: 0;
  }
}
</style>
