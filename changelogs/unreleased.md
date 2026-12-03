# Unreleased

- QQ Official: `At(qq="all")` now sends an `@everyone` mention instead of being silently discarded.

- ChatUI 项目新增一级会话分组的后端：新表 `chatui_project_groups`，`session_project_relations` 新增可为空的 `group_id` 列（启动时自动添加，已有对话留在项目根目录）。新接口：`GET/POST /api/v1/chat/projects/{project_id}/groups`、`PATCH/DELETE /api/v1/chat/projects/{project_id}/groups/{group_id}`、`PUT /api/v1/chat/projects/{project_id}/sessions/{session_id}/group`；项目会话列表返回 `group_id`。删除分组时其中的对话回到项目根目录，删除项目时一并删除分组。备份包含分组。
- Backend for one level of conversation groups inside ChatUI projects: a new `chatui_project_groups` table and a nullable `group_id` column on `session_project_relations` (added on startup; existing conversations stay at the project root). New endpoints: `GET/POST /api/v1/chat/projects/{project_id}/groups`, `PATCH/DELETE /api/v1/chat/projects/{project_id}/groups/{group_id}` and `PUT /api/v1/chat/projects/{project_id}/sessions/{session_id}/group`; project session lists return `group_id`. Deleting a group returns its conversations to the project root, and deleting a project deletes its groups. Backups include groups.

