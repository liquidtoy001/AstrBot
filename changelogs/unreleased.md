# Unreleased

- QQ Official: `At(qq="all")` now sends an `@everyone` mention instead of being silently discarded.

### ChatUI sidebar / ChatUI 侧边栏

- 侧边栏的对话和项目有了右键菜单（聚焦的行上按键盘的菜单键也可以打开）：对话可以编辑名称、置顶、删除；项目可以编辑、置顶、删除。悬停时的编辑和删除按钮不变。
- Conversations and projects in the sidebar have a right-click menu, also opened with the context menu key on a focused row: edit name, pin and delete for a conversation; edit, pin and delete for a project. The edit and delete buttons shown on hover are unchanged.
- 置顶：置顶的对话显示在侧边栏顶部的「置顶」分组；项目里的对话置顶后也出现在这里（名称后带项目名），同时在项目内排到最前；置顶的项目排在项目列表最前，项目里置顶的对话和置顶的项目带一个小图钉标记。置顶不算作对话活动，不改变排序时间。置顶保存在服务器上（`platform_sessions.pinned`、`chatui_projects.pinned`，启动时自动添加）。
- Pinning: pinned conversations are listed in a **Pinned** group at the top of the sidebar; a pinned conversation inside a project is listed there too, followed by its project name, and comes first in its project; pinned projects come first in the project list, and pinned items in the project list show a small pin mark. Pinning does not count as activity, so it leaves the last-activity time unchanged. Pins are stored on the server (`platform_sessions.pinned` and `chatui_projects.pinned`, added automatically on startup).

### ChatUI projects / ChatUI 项目

- 编辑会话名称 → 编辑对话：侧边栏对话的铅笔按钮和右键菜单的「编辑会话名称」现在都打开「编辑对话」，除名称外还可以选择所属项目，或选「不属于任何项目」把对话移出项目。顶栏双击重命名不变。
- Edit Session Name → Edit conversation: the pencil button on a sidebar conversation and the **Edit Session Name** item of its right-click menu now open **Edit conversation**, which also selects the conversation's project, or **No project** to take it out. Renaming in place from the header is unchanged.
- 对话（包括「置顶」分组里的）可以拖到侧边栏的项目上移入该项目，项目内的对话可以拖到另一个项目，或拖回「对话」列表移出项目。移动后 Agent 使用新项目的工作区，原工作区里的文件不会移动。
- Drag a conversation, including one in the **Pinned** group, onto a project in the sidebar to move it there; a conversation inside a project can be dragged to another project, or back to the **Conversations** list to leave its project. After a move the Agent uses the new project's workspace; files in the previous workspace are not moved.
- 删除项目后，其中的对话立即出现在「对话」列表里（此前要刷新页面才出现）。
- After a project is deleted, its conversations appear in the **Conversations** list right away (previously only after reloading the page).
- 「编辑对话」新增工作区路径：填写该对话自己的工作区（本地绝对路径，或 `data/workspaces` 下的子目录；留空则沿用项目工作区或默认目录）。对话自己的路径优先于项目的工作区设置，保存在服务器上；API 密钥创建的对话不能设置。
- **Edit conversation** gains a workspace path: the conversation's own workspace (an absolute local path, or a subfolder of `data/workspaces`; empty keeps the project's or the default workspace). It takes priority over the project's workspace setting and is stored on the server. Conversations created with an API key cannot set it.
- `PATCH /api/v1/chat/sessions/{session_id}` 新增 `workspace_path`（空字符串表示清除）；会话列表、会话详情和项目会话列表返回 `workspace_path`。`platform_sessions` 表新增 `workspace_path` 列，启动时自动添加。工作区文件面板在对话有自己的路径时显示该目录。
- `PATCH /api/v1/chat/sessions/{session_id}` accepts `workspace_path` (an empty string clears it); session lists, session details and project session lists return `workspace_path`. The `platform_sessions` table gains a `workspace_path` column, added automatically on startup. The workspace files panel shows the conversation's own folder when it has one.

- ChatUI 项目新增一级会话分组的后端：新表 `chatui_project_groups`，`session_project_relations` 新增可为空的 `group_id` 列（启动时自动添加，已有对话留在项目根目录）。新接口：`GET/POST /api/v1/chat/projects/{project_id}/groups`、`PATCH/DELETE /api/v1/chat/projects/{project_id}/groups/{group_id}`、`PUT /api/v1/chat/projects/{project_id}/sessions/{session_id}/group`；项目会话列表返回 `group_id`。删除分组时其中的对话回到项目根目录，删除项目时一并删除分组。备份包含分组。
- Backend for one level of conversation groups inside ChatUI projects: a new `chatui_project_groups` table and a nullable `group_id` column on `session_project_relations` (added on startup; existing conversations stay at the project root). New endpoints: `GET/POST /api/v1/chat/projects/{project_id}/groups`, `PATCH/DELETE /api/v1/chat/projects/{project_id}/groups/{group_id}` and `PUT /api/v1/chat/projects/{project_id}/sessions/{session_id}/group`; project session lists return `group_id`. Deleting a group returns its conversations to the project root, and deleting a project deletes its groups. Backups include groups.

- ChatUI 项目里可以建一层分组：右键项目「新建分组」；右键对话「移到分组」，或把对话拖到分组上；点分组名展开或收起（收起状态只存在当前浏览器）；右键分组可以重命名或删除，删除分组时其中的对话回到项目下。
- ChatUI projects can hold one level of groups: right-click a project → **New group**; right-click a conversation → **Move to group**, or drag it onto a group; click a group name to expand or collapse it (the collapsed state stays in this browser); right-click a group to rename or delete it, and deleting a group returns its conversations to the project.

### ChatUI subagents / ChatUI 子代理

- ChatUI 左下角「设置」新增「子代理」页：开关子代理、勾选专用 Agent，或点击「配置专用 Agent」新建、编辑、删除。修改保存在当前对话所用的配置文件中，与「配置文件 → AI → 能力 → 子代理」是同一份设置。新入口：ChatUI `设置 → 子代理`；原入口保留。
- ChatUI's **Settings** (bottom left) adds a **Subagents** page: turn subagents on or off, select specialized agents, or select **Configure Specialized Agents** to create, edit and delete them. Changes are saved to the profile the current conversation uses, the same settings as **Config → AI → Capabilities → Subagents**. New entry: ChatUI `Settings → Subagents`; the existing entry stays.
- 输入框「＋」菜单里的配置文件改为在页面加载时按当前对话解析，不再等到第一次打开这个菜单，所以刷新后「设置 → 子代理」和新建对话都以当前对话的配置文件为准。配置页的测试聊天不变，它的「设置」里也没有「子代理」页。
- The config profile in the input's **+** menu is now resolved for the open conversation when the page loads instead of when the menu is first opened, so after a reload **Settings → Subagents** and new conversations follow the current conversation's profile. The config page's test chat is unchanged and its **Settings** has no **Subagents** page.
