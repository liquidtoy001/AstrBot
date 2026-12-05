<template>
  <v-dialog
    :model-value="modelValue"
    max-width="460"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <v-card>
      <v-card-title class="text-h3 pa-4 pb-0 pl-6">
        {{ tm("conversation.edit") }}
      </v-card-title>
      <v-card-text class="session-edit-fields">
        <v-text-field
          v-model="form.display_name"
          :label="tm('conversation.displayName')"
          variant="outlined"
          density="comfortable"
          hide-details
          autofocus
          @keydown.enter="save"
        />
        <v-select
          v-model="form.project_id"
          :items="projectItems"
          :label="tm('conversation.project')"
          variant="outlined"
          density="comfortable"
          hide-details
        />
        <v-text-field
          v-model="form.workspace_path"
          :label="tm('conversation.workspacePath')"
          :hint="tm('conversation.workspacePathHint')"
          variant="outlined"
          density="comfortable"
          persistent-hint
          clearable
          @keydown.enter="save"
        >
          <template v-if="canPickDirectory" #append-inner>
            <v-btn
              icon
              size="x-small"
              variant="text"
              :title="tm('project.workspace.selectPath')"
              @click.stop="pickWorkspaceDirectory"
            >
              <FolderOpen :size="16" />
            </v-btn>
          </template>
        </v-text-field>
        <!-- A conversation in a project uses the project's memory instead. -->
        <p v-if="memoryEnabled && form.project_id" class="session-memory-note">
          {{ tm("conversation.projectMemoryNote") }}
        </p>
        <v-textarea
          v-else-if="memoryEnabled"
          v-model="form.memory_md"
          :label="tm('conversation.memoryMd')"
          :hint="tm('conversation.memoryMdHint')"
          :loading="memoryLoading"
          variant="outlined"
          density="comfortable"
          rows="4"
          auto-grow
          persistent-hint
        />
        <v-alert
          v-if="errorMessage"
          type="error"
          variant="tonal"
          density="compact"
        >
          {{ errorMessage }}
        </v-alert>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="emit('update:modelValue', false)">
          {{ t("core.common.cancel") }}
        </v-btn>
        <v-btn color="primary" variant="tonal" :loading="saving" @click="save">
          {{ t("core.common.save") }}
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { FolderOpen } from "@lucide/vue";
import { useI18n, useModuleI18n } from "@/i18n/composables";
import { getDesktopRuntimeInfo } from "@/utils/desktopRuntime";
import type { Project } from "@/components/chat/ProjectList.vue";

export interface SessionEditData {
  display_name: string;
  // Empty when the conversation belongs to no project.
  project_id: string;
  // Empty to use the project's or the default workspace.
  workspace_path: string;
  // The conversation's own memory.md; set on save only while the memory is
  // enabled and the conversation is in no project.
  memory_md?: string;
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    session: SessionEditData | null;
    projects: Project[];
    saving?: boolean;
    errorMessage?: string;
    // Whether the system config enables project instructions and memory.
    memoryEnabled?: boolean;
    // The conversation's own memory as loaded; it may arrive after opening.
    memory?: string;
    memoryLoading?: boolean;
  }>(),
  {
    saving: false,
    errorMessage: "",
    memoryEnabled: false,
    memory: "",
    memoryLoading: false,
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  save: [data: SessionEditData];
}>();

const { t } = useI18n();
const { tm } = useModuleI18n("features/chat");

const form = ref<SessionEditData>({
  display_name: "",
  project_id: "",
  workspace_path: "",
  memory_md: "",
});
const canPickDirectory = ref(false);

const projectItems = computed(() => [
  { title: tm("conversation.noProject"), value: "" },
  ...props.projects.map((project) => ({
    // Run branch: projects show no emoji.
    title: project.title,
    value: project.project_id,
  })),
]);

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return;
    form.value = {
      display_name: props.session?.display_name || "",
      project_id: props.session?.project_id || "",
      workspace_path: props.session?.workspace_path || "",
      memory_md: props.memory || "",
    };
    const runtimeInfo = await getDesktopRuntimeInfo();
    canPickDirectory.value =
      runtimeInfo.isDesktopRuntime &&
      typeof runtimeInfo.bridge?.pickDirectory === "function";
  },
  { immediate: true },
);

// The memory loads after the dialog opens; take it unless the user has
// already typed something else.
watch(
  () => props.memory,
  (memory, previous) => {
    if (!props.modelValue) return;
    if ((form.value.memory_md || "") === (previous || "")) {
      form.value.memory_md = memory || "";
    }
  },
);

async function pickWorkspaceDirectory() {
  try {
    const selectedPath = await window.astrbotDesktop?.pickDirectory?.(
      form.value.workspace_path || null,
    );
    if (selectedPath) form.value.workspace_path = selectedPath;
  } catch (error) {
    console.warn("[chat-session] Failed to pick workspace directory.", error);
  }
}

function save() {
  emit("save", {
    display_name: form.value.display_name.trim(),
    project_id: form.value.project_id || "",
    // A cleared field is null in Vuetify.
    workspace_path: (form.value.workspace_path || "").trim(),
    ...(props.memoryEnabled && !form.value.project_id
      ? { memory_md: (form.value.memory_md || "").trim() }
      : {}),
  });
}
</script>

<style scoped>
.session-edit-fields {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.session-memory-note {
  margin: 0;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-size: 0.82rem;
}
</style>
