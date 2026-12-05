<template>
  <section class="sidebar-section project-list-shell">
    <div class="sidebar-section-header">
      <button
        type="button"
        class="project-section-toggle"
        :aria-expanded="projectsExpanded"
        @click="projectsExpanded = !projectsExpanded"
      >
        <span>{{ tm("project.title") }}</span>
        <ChevronDown
          v-if="projectsExpanded"
          class="expanded-chevron"
          :size="16"
          aria-hidden="true"
        />
        <ChevronRight v-else :size="16" aria-hidden="true" />
      </button>
      <v-btn
        icon
        size="x-small"
        variant="text"
        class="section-action-btn"
        :title="tm('project.create')"
        @click="$emit('createProject')"
      >
        <Plus :size="18" />
      </v-btn>
    </div>

    <div v-show="projectsExpanded" class="project-list-wrap">
      <div v-if="!projects.length" class="project-list-empty">
        {{ tm("project.noProjects") }}
      </div>
      <!-- A conversation dropped on a project or its list moves into it. -->
      <div
        v-for="project in projects"
        :key="project.project_id"
        @dragover="handleSessionDragOver($event, project.project_id)"
        @dragleave="dropTarget = null"
        @drop.prevent="handleSessionDrop($event, project.project_id, null)"
      >
        <div
          class="project-row project-item"
          :class="{
            active: selectedProjectId === project.project_id,
            'drop-target': dropTarget === project.project_id,
          }"
          role="button"
          tabindex="0"
          @click="handleProjectClick(project)"
          @keydown.enter.self="handleProjectClick(project)"
          @keydown.space.self.prevent="handleProjectClick(project)"
          @contextmenu.prevent="openProjectMenu($event, project, null)"
        >
          <span class="project-title-wrap">
            <span class="project-title">{{ project.title }}</span>
            <ChevronDown
              v-if="isProjectExpanded(project.project_id)"
              :size="16"
              class="project-chevron"
            />
            <ChevronRight v-else :size="16" class="project-chevron" />
          </span>
          <Pin
            v-if="project.pinned"
            :size="13"
            class="project-pin-mark"
            aria-hidden="true"
          />
          <span class="project-actions" @click.stop>
            <v-btn
              icon
              size="x-small"
              variant="text"
              class="project-action-btn"
              :title="tm(project.pinned ? 'actions.unpin' : 'actions.pin')"
              @click="$emit('pinProject', project)"
            >
              <PinOff v-if="project.pinned" :size="15" />
              <Pin v-else :size="15" />
            </v-btn>
            <v-btn
              icon
              size="x-small"
              variant="text"
              class="project-action-btn"
              :title="tm('project.delete')"
              @click="handleDeleteProject(project)"
            >
              <Trash2 :size="15" />
            </v-btn>
          </span>
        </div>

        <Transition name="project-session-fade">
          <div
            v-if="isProjectExpanded(project.project_id)"
            class="project-session-list"
          >
            <div
              v-if="loadingProjectIds.includes(project.project_id)"
              class="project-session-empty"
            >
              {{ tm("project.loadingSessions") }}
            </div>
            <template v-else-if="projectRows(project.project_id).length">
              <template
                v-for="row in projectRows(project.project_id)"
                :key="row.group?.group_id || row.session?.session_id"
              >
                <!-- A conversation dropped on a group, or on a conversation in
                     it, moves into that group. -->
                <div
                  v-if="row.group"
                  class="project-group-row"
                  :class="{ 'drop-target': dropTarget === row.group.group_id }"
                  role="button"
                  tabindex="0"
                  :aria-expanded="!isGroupCollapsed(row.group.group_id)"
                  @click="toggleGroup(row.group.group_id)"
                  @keydown.enter="toggleGroup(row.group.group_id)"
                  @keydown.space.prevent="toggleGroup(row.group.group_id)"
                  @contextmenu.prevent="openProjectMenu($event, project, row.group)"
                  @dragover.stop="
                    handleSessionDragOver($event, row.group.group_id)
                  "
                  @drop.stop.prevent="
                    handleSessionDrop($event, project.project_id, row.group.group_id)
                  "
                >
                  <ChevronRight
                    v-if="isGroupCollapsed(row.group.group_id)"
                    :size="14"
                    class="project-chevron"
                  />
                  <ChevronDown v-else :size="14" class="project-chevron" />
                  <span class="project-group-name">{{ row.group.name }}</span>
                  <span class="project-group-count">{{ row.count }}</span>
                </div>
                <div
                  v-else-if="row.session"
                  class="project-session-row"
                  :class="{
                    active: activeSessionId === row.session.session_id,
                    'in-group': row.session.group_id,
                  }"
                  role="button"
                  tabindex="0"
                  draggable="true"
                  @dragstart="
                    $event.dataTransfer?.setData(
                      SESSION_DRAG_TYPE,
                      row.session.session_id,
                    )
                  "
                  @click="$emit('selectSession', row.session.session_id)"
                  @keydown.enter.self="$emit('selectSession', row.session.session_id)"
                  @keydown.space.self.prevent="$emit('selectSession', row.session.session_id)"
                  @dragover.stop="
                    handleSessionDragOver(
                      $event,
                      row.session.group_id || project.project_id,
                    )
                  "
                  @drop.stop.prevent="
                    handleSessionDrop(
                      $event,
                      project.project_id,
                      row.session.group_id || null,
                    )
                  "
                  @contextmenu.prevent="
                    $emit('sessionMenu', $event, row.session, project.project_id)
                  "
                >
                  <span class="project-session-title">
                    {{ sessionTitle(row.session) }}
                  </span>
                  <Pin
                    v-if="row.session.pinned"
                    :size="13"
                    class="project-pin-mark"
                    aria-hidden="true"
                  />
                  <span class="project-session-actions" @click.stop>
                    <v-btn
                      icon
                      size="x-small"
                      variant="text"
                      class="project-action-btn"
                      :title="tm(row.session.pinned ? 'actions.unpin' : 'actions.pin')"
                      @click="$emit('pinSession', row.session, project.project_id)"
                    >
                      <PinOff v-if="row.session.pinned" :size="15" />
                      <Pin v-else :size="15" />
                    </v-btn>
                    <v-btn
                      icon
                      size="x-small"
                      variant="text"
                      class="project-action-btn"
                      :title="tm('actions.deleteChat')"
                      @click="handleDeleteSession(project.project_id, row.session)"
                    >
                      <Trash2 :size="15" />
                    </v-btn>
                  </span>
                  <v-progress-circular
                    v-if="sessionRunning(row.session.session_id)"
                    class="project-session-progress"
                    indeterminate
                    size="14"
                    width="2"
                  />
                </div>
              </template>
            </template>
            <div v-else class="project-session-empty">
              {{ tm("project.noSessions") }}
            </div>
          </div>
        </Transition>
      </div>
    </div>

    <ChatContextMenu
      v-model="projectMenuOpen"
      :position="projectMenuPosition"
      :items="projectMenuItems"
      @select="handleProjectMenu"
    />

    <!-- Names a new group, or renames one. -->
    <v-dialog v-model="groupDialogOpen" max-width="400">
      <v-card>
        <v-card-title class="text-h3 pa-4 pb-0 pl-6">
          {{ tm(groupDialogGroupId ? "project.renameGroup" : "project.newGroup") }}
        </v-card-title>
        <v-card-text>
          <v-text-field
            v-model="groupDialogName"
            :label="tm('project.groupName')"
            variant="outlined"
            density="comfortable"
            hide-details
            autofocus
            @keydown.enter="saveGroup"
          />
        </v-card-text>
        <v-card-actions class="px-6 pb-4">
          <v-spacer />
          <v-btn variant="text" @click="groupDialogOpen = false">
            {{ t("core.common.cancel") }}
          </v-btn>
          <v-btn
            variant="tonal"
            color="primary"
            :disabled="!groupDialogName.trim()"
            @click="saveGroup"
          >
            {{ t("core.common.save") }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </section>
</template>

<script setup lang="ts">
import { chatPreferences } from "@/utils/chatPreferences";
import { computed, ref, watch } from "vue";
import {
  ChevronDown,
  ChevronRight,
  FolderPlus,
  Pencil,
  Pin,
  PinOff,
  Plus,
  Trash2,
} from "@lucide/vue";
import ChatContextMenu from "@/components/chat/ChatContextMenu.vue";
import { useI18n, useModuleI18n } from "@/i18n/composables";
import { askForConfirmation, useConfirmDialog } from "@/utils/confirmDialog";
import { SESSION_DRAG_TYPE } from "@/composables/useProjects";

export interface Project {
  project_id: string;
  title: string;
  emoji?: string;
  description?: string;
  workspace_type?: "session" | "project" | "custom";
  workspace_path?: string | null;
  resolved_workspace_path?: string | null;
  shared_memory?: boolean;
  memory_path?: string | null;
  // Listed before the other projects.
  pinned?: boolean;
  agent_md?: string;
  memory_md?: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectSession {
  session_id: string;
  display_name?: string | null;
  // Listed first in its project and in the sidebar's pinned group.
  pinned?: boolean;
  workspace_path?: string | null;
  // Group inside the project, or none for the project root.
  group_id?: string | null;
  updated_at: string;
}

export interface ProjectGroup {
  group_id: string;
  project_id: string;
  name: string;
}

interface Props {
  projects: Project[];
  projectSessions: Record<string, ProjectSession[]>;
  projectGroups: Record<string, ProjectGroup[]>;
  loadingProjectIds: string[];
  selectedProjectId?: string | null;
  activeSessionId?: string | null;
  isSessionRunning?: (sessionId: string) => boolean;
}

const props = withDefaults(defineProps<Props>(), {
  selectedProjectId: null,
  activeSessionId: null,
});

const emit = defineEmits<{
  selectProject: [projectId: string];
  createProject: [];
  editProject: [project: Project];
  deleteProject: [projectId: string];
  toggleProject: [projectId: string, expanded: boolean];
  selectSession: [sessionId: string];
  deleteSession: [sessionId: string, projectId: string];
  moveSessionToGroup: [sessionId: string, projectId: string, groupId: string | null];
  // A null group ID creates a group.
  saveGroup: [projectId: string, groupId: string | null, name: string];
  deleteGroup: [projectId: string, groupId: string];
  pinProject: [project: Project];
  pinSession: [session: ProjectSession, projectId: string];
  sessionMenu: [event: MouseEvent, session: ProjectSession, projectId: string];
  moveSession: [sessionId: string, projectId: string];
}>();

const { t } = useI18n();
const { tm } = useModuleI18n("features/chat");
const confirmDialog = useConfirmDialog();

const projectsExpanded = ref(chatPreferences().global.projectsExpanded === true);

watch(projectsExpanded, (expanded) => {
  chatPreferences((preferences) => {
    preferences.global.projectsExpanded = expanded;
  });
});

const expandedProjectIds = ref<Set<string>>(readExpandedProjectIds());

watch(
  () => props.selectedProjectId,
  (projectId) => {
    if (projectId) {
      setProjectExpanded(projectId, true);
    }
  },
);

watch(
  () => props.projects.map((project) => project.project_id).join(","),
  () => {
    const validProjectIds = new Set(
      props.projects.map((project) => project.project_id),
    );
    expandedProjectIds.value.forEach((projectId) => {
      if (validProjectIds.has(projectId)) {
        emit("toggleProject", projectId, true);
      }
    });
  },
  { immediate: true },
);

function readExpandedProjectIds() {
  const ids = chatPreferences().global.expandedProjectIds;
  return new Set<string>(Array.isArray(ids) ? ids.filter((id) => typeof id === "string") : []);
}

function persistExpandedProjectIds() {
  chatPreferences((preferences) => {
    preferences.global.expandedProjectIds = [...expandedProjectIds.value];
  });
}

function isProjectExpanded(projectId: string) {
  return expandedProjectIds.value.has(projectId);
}

function setProjectExpanded(projectId: string, expanded: boolean) {
  const next = new Set(expandedProjectIds.value);
  if (expanded) {
    next.add(projectId);
  } else {
    next.delete(projectId);
  }
  expandedProjectIds.value = next;
  persistExpandedProjectIds();
  emit("toggleProject", projectId, expanded);
}

// The project or group ID a dragged conversation is currently over.
const dropTarget = ref<string | null>(null);

function handleSessionDragOver(event: DragEvent, targetId: string) {
  if (!event.dataTransfer?.types.includes(SESSION_DRAG_TYPE)) return;
  event.preventDefault();
  dropTarget.value = targetId;
}

/** Move a dropped conversation into the project, or into one of its groups. */
function handleSessionDrop(
  event: DragEvent,
  projectId: string,
  groupId: string | null,
) {
  dropTarget.value = null;
  const sessionId = event.dataTransfer?.getData(SESSION_DRAG_TYPE);
  if (!sessionId) return;
  const session = projectSessionList(projectId).find(
    (item) => item.session_id === sessionId,
  );
  if (!session && !groupId) {
    emit("moveSession", sessionId, projectId);
  } else if ((session?.group_id || null) !== groupId) {
    emit("moveSessionToGroup", sessionId, projectId, groupId);
  }
}

// Collapsed groups, kept in this browser like the expanded projects.
const collapsedGroupIds = ref<Set<string>>(
  new Set(chatPreferences().global.collapsedProjectGroupIds || []),
);

function isGroupCollapsed(groupId: string) {
  return collapsedGroupIds.value.has(groupId);
}

function toggleGroup(groupId: string) {
  const next = new Set(collapsedGroupIds.value);
  if (!next.delete(groupId)) next.add(groupId);
  collapsedGroupIds.value = next;
  chatPreferences((preferences) => {
    preferences.global.collapsedProjectGroupIds = [...next];
  });
}

function handleProjectClick(project: Project) {
  const nextExpanded = !isProjectExpanded(project.project_id);
  setProjectExpanded(project.project_id, nextExpanded);
  emit("selectProject", project.project_id);
}

function projectSessionList(projectId: string) {
  return props.projectSessions[projectId] || [];
}

function sessionRunning(sessionId: string) {
  return props.isSessionRunning?.(sessionId) || false;
}

function sessionTitle(session: ProjectSession) {
  return session.display_name?.trim() || tm("conversation.newConversation");
}

async function handleDeleteProject(project: Project) {
  const message = tm("project.confirmDelete", { title: project.title });
  if (await askForConfirmation(message, confirmDialog)) {
    emit("deleteProject", project.project_id);
  }
}

/**
 * Rows of an expanded project: each group with its conversation count and,
 * unless collapsed, its conversations; then the conversations in no group.
 * Conversations keep the project's order (pinned first).
 */
function projectRows(projectId: string) {
  const sessions = projectSessionList(projectId);
  const groups = props.projectGroups[projectId] || [];
  const groupIds = new Set(groups.map((group) => group.group_id));
  const rows: { group?: ProjectGroup; count?: number; session?: ProjectSession }[] = [];
  for (const group of groups) {
    const members = sessions.filter((session) => session.group_id === group.group_id);
    rows.push({ group, count: members.length });
    if (!isGroupCollapsed(group.group_id)) {
      rows.push(...members.map((session) => ({ session })));
    }
  }
  rows.push(
    ...sessions
      .filter((session) => !session.group_id || !groupIds.has(session.group_id))
      .map((session) => ({ session: { ...session, group_id: null } })),
  );
  return rows;
}

// The group being named: a new one in groupDialogProjectId, or groupDialogGroupId.
const groupDialogOpen = ref(false);
const groupDialogProjectId = ref("");
const groupDialogGroupId = ref<string | null>(null);
const groupDialogName = ref("");

function openGroupDialog(projectId: string, group: ProjectGroup | null) {
  groupDialogProjectId.value = projectId;
  groupDialogGroupId.value = group?.group_id || null;
  groupDialogName.value = group?.name || "";
  groupDialogOpen.value = true;
}

function saveGroup() {
  const name = groupDialogName.value.trim();
  if (!name) return;
  groupDialogOpen.value = false;
  // A new group shows under an expanded project.
  if (!groupDialogGroupId.value) setProjectExpanded(groupDialogProjectId.value, true);
  emit("saveGroup", groupDialogProjectId.value, groupDialogGroupId.value, name);
}

// The project, or the group in it, whose right-click menu is open.
const menuProject = ref<Project | null>(null);
const menuGroup = ref<ProjectGroup | null>(null);
const projectMenuOpen = ref(false);
const projectMenuPosition = ref<[number, number]>([0, 0]);
const projectMenuItems = computed(() =>
  menuGroup.value
    ? [
        { key: "renameGroup", title: tm("project.renameGroup"), icon: Pencil },
        {
          key: "deleteGroup",
          title: tm("project.deleteGroup"),
          icon: Trash2,
          danger: true,
        },
      ]
    : [
        { key: "edit", title: tm("project.edit"), icon: Pencil },
        { key: "newGroup", title: tm("project.newGroup"), icon: FolderPlus },
        {
          key: "pin",
          title: tm(menuProject.value?.pinned ? "actions.unpin" : "actions.pin"),
          icon: menuProject.value?.pinned ? PinOff : Pin,
        },
        { key: "delete", title: tm("project.delete"), icon: Trash2, danger: true },
      ],
);

function openProjectMenu(
  event: MouseEvent,
  project: Project,
  group: ProjectGroup | null,
) {
  menuProject.value = project;
  menuGroup.value = group;
  projectMenuPosition.value = [event.clientX, event.clientY];
  projectMenuOpen.value = true;
}

async function handleProjectMenu(key: string) {
  const project = menuProject.value;
  const group = menuGroup.value;
  if (!project) return;
  if (key === "edit") emit("editProject", project);
  if (key === "newGroup") openGroupDialog(project.project_id, null);
  if (key === "pin") emit("pinProject", project);
  if (key === "delete") void handleDeleteProject(project);
  if (key === "renameGroup" && group) openGroupDialog(project.project_id, group);
  if (key === "deleteGroup" && group) {
    const message = tm("project.confirmDeleteGroup", { name: group.name });
    if (await askForConfirmation(message, confirmDialog)) {
      emit("deleteGroup", project.project_id, group.group_id);
    }
  }
}

async function handleDeleteSession(projectId: string, session: ProjectSession) {
  const message = tm("conversation.confirmDelete", {
    name: sessionTitle(session),
  });
  if (await askForConfirmation(message, confirmDialog)) {
    emit("deleteSession", session.session_id, projectId);
  }
}

</script>

<style scoped>
.project-list-shell {
  margin-top: 2px;
}

.sidebar-section-header {
  min-height: 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 10px;
  color: var(--chat-section-label);
  font-size: 12px;
  font-weight: 500;
}

.project-section-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 36px;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.project-section-toggle:hover {
  color: rgb(var(--v-theme-on-surface));
}

.project-section-toggle .expanded-chevron {
  opacity: 0;
}

.project-section-toggle:hover .expanded-chevron,
.project-section-toggle:focus-visible .expanded-chevron {
  opacity: 1;
}

.section-action-btn,
.project-action-btn {
  color: var(--chat-muted);
}

.section-action-btn :deep(svg),
.project-action-btn :deep(svg),
.project-chevron {
  flex: 0 0 auto;
  stroke-width: 2;
}

.section-action-btn {
  width: 36px;
  height: 36px;
  min-width: 36px;
}

.section-action-btn:hover,
.project-action-btn:hover {
  color: rgb(var(--v-theme-on-surface));
}

.project-list-wrap,
.project-session-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.project-row {
  width: 100%;
  min-height: 30px;
  border: 0;
  border-radius: var(--astrbot-radius-navigation);
  background: transparent;
  color: inherit;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 4px 10px;
  position: relative;
  box-sizing: border-box;
  cursor: pointer;
  text-align: left;
}

.project-row:hover {
  background: var(--chat-session-active-bg);
}

.project-row:hover,
.project-row:focus-within {
  padding-right: 56px;
}

.project-row.drop-target {
  background: rgba(var(--v-theme-primary), 0.12);
  outline: 1px dashed rgba(var(--v-theme-primary), 0.7);
  outline-offset: -1px;
}

.project-emoji {
  width: 18px;
  flex: 0 0 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
}

.project-title-wrap {
  min-width: 0;
  flex: 1;
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.project-title {
  min-width: 0;
  flex: 0 1 auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  font-weight: 500;
}

.project-title {
  flex: 0 1 auto;
}

.project-session-title {
  flex: 1;
}

.project-chevron,
.project-pin-mark {
  flex: 0 0 auto;
  color: var(--chat-muted);
}

.project-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  position: absolute;
  right: 0;
  top: 50%;
  transform: translateY(-50%);
  visibility: hidden;
}

.project-row:hover .project-actions,
.project-row:focus-within .project-actions {
  visibility: visible;
}

.project-row:hover .project-pin-mark,
.project-row:focus-within .project-pin-mark {
  visibility: hidden;
}

.project-session-list {
  padding: 0 0 6px 12px;
}

.project-group-row {
  min-height: 28px;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 2px 10px;
  border-radius: var(--astrbot-radius-navigation);
  color: var(--chat-muted);
  font-size: 13px;
  cursor: pointer;
}

.project-group-row:hover {
  background: var(--chat-session-active-bg);
  color: rgb(var(--v-theme-on-surface));
}

.project-group-row.drop-target {
  background: var(--chat-session-active-bg);
  outline: 1px dashed rgba(var(--v-theme-primary), 0.7);
  outline-offset: -1px;
}

.project-group-name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.project-group-count {
  flex: 0 0 auto;
  font-size: 12px;
}

.project-session-list .in-group {
  width: calc(100% - 14px);
  margin-left: 14px;
}

.project-group-row {
  min-height: 28px;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 2px 10px;
  border-radius: var(--astrbot-radius-navigation);
  color: var(--chat-muted);
  font-size: 13px;
  cursor: pointer;
}

.project-group-row:hover {
  background: var(--chat-session-active-bg);
  color: rgb(var(--v-theme-on-surface));
}

.project-group-row.drop-target {
  background: var(--chat-session-active-bg);
  outline: 1px dashed rgba(var(--v-theme-primary), 0.7);
  outline-offset: -1px;
}

.project-group-name {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.project-group-count {
  flex: 0 0 auto;
  font-size: 12px;
}

.project-session-list .in-group {
  width: calc(100% - 14px);
  margin-left: 14px;
}

.project-session-fade-enter-active {
  transition: opacity 0.1s ease-out;
}

.project-session-fade-leave-active {
  transition: opacity 0.08s ease-in;
}

.project-session-fade-enter-from,
.project-session-fade-leave-to {
  opacity: 0;
}

.project-list-empty,
.project-session-empty {
  padding: 5px 10px;
  color: var(--chat-muted);
  font-size: 13px;
}
</style>
