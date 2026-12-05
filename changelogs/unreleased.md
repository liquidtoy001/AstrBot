# Unreleased

### Tool approval and permission modes / 工具审批与权限档位

- 新增「需要审批的工具」（`agent.config.misc.tool_approval.tools`）和审批超时：名单内的工具执行前需要发起人批准。ChatUI 在输入框上方显示审批卡片，结果收进这轮回复的运行详情；其他平台发送确认码，支持按钮的平台附带按钮。只有发起人的回复有效，后台唤醒不会被当作答复。
- Add **Tools requiring approval** (`agent.config.misc.tool_approval.tools`) and an approval timeout. Listed tools wait for the requester's approval: ChatUI shows an approval card above the input box and keeps the outcome in the reply's run details; other platforms get a reply code, plus buttons where supported. Only the requester's reply counts, and background wakeups never answer an approval.
- 批准创建或修改定时任务（`future_task`）时，同时批准任务到点运行时用到的名单内工具；未经批准的任务向创建者请求批准。
- Approving the creation or edit of a scheduled task (`future_task`) also approves the listed tools it uses on schedule. Tasks created without approval ask their creator.
- ChatUI 新增按对话的权限档位（工作区 / 请求批准 / 完全访问），位于输入框加号旁边。档位只会收窄角色的本地权限策略；「完全访问」不会传给定时任务。审批卡片上的「本对话不再询问」不会放宽访问：在「请求批准」下切到「完全访问」，在「工作区」下保持工作区并显示「工作区 · 不再询问」。新增 `permission_mode` 请求字段（含 `workspace_no_ask`）和 `PUT /api/v1/chat/sessions/{session_id}/permission-mode`（只能修改自己的 WebChat 会话）。
- Add per-conversation permission modes in ChatUI (Workspace / Ask for approval / Full access) next to **+** in the input box. Modes only narrow the role's local permission policy, and Full access never passes to scheduled tasks. **Don't ask again in this conversation** on an approval card never widens access: from Ask for approval it switches to Full access, and from Workspace it stays in the workspace, shown as **Workspace · not asking**. Chat requests accept `permission_mode` (including `workspace_no_ask`), and `PUT /api/v1/chat/sessions/{session_id}/permission-mode` changes it for the caller's own WebChat sessions.
- `ActionRow` 新增可选字段 `single_use`、`title`、`detail`、`tool_call_id`，目前只有 WebChat 使用。
- `ActionRow` gains optional `single_use`, `title`, `detail`, and `tool_call_id` fields, used by WebChat only for now.

### ChatUI task plan / ChatUI 计划清单

- 新增可选的计划清单，默认关闭，在“设置 → 常规 → ChatUI”里开启“启用 ChatUI 计划清单”（系统设置 `chatui_task_plan_enable`，只影响 ChatUI，不影响接入各平台的机器人）。开启后提供内置工具 `update_plan`（只在 ChatUI 中提供给模型，子代理不继承）：多步骤的任务里，模型用它列出计划并随进度更新。回复进行中，输入框上方显示进度条（当前步骤和完成数，点开看完整清单，全部完成约 0.8 秒后收起；审批卡出现时让位）；运行过程按步骤分组，每一步下面是为它调用的工具，过程区标题显示进度，结束后写「计划 n/m 已完成」。清单由该条回复里被接受的计划调用推算而来（整份清单，或“完成当前步骤、开始下一步”），随消息历史保存，刷新后仍在；被拒绝的更新显示为普通工具调用。
- Adds an optional task plan, off by default; turn on **Enable ChatUI Task Plan** under Settings → General → ChatUI (system setting `chatui_task_plan_enable`; it affects ChatUI only, not the bots on messaging platforms). It adds a built-in `update_plan` tool, offered to the model only in ChatUI and not inherited by subagents: for a multi-step task the model lists its plan and updates it as it works. While the reply runs, a progress bar above the input box shows the current step and steps done (click it for the whole list; it leaves about 0.8 s after every step is done and gives way to an approval card). The run details are grouped by step, with the tools used for each step under it; their title shows the progress and, when the reply ends, **Plan: n/m done**. The plan is folded from the reply's accepted calls (a whole list, or "finish this step and start the next"), so it is saved with the message history and survives a reload; a rejected update shows as an ordinary tool call.
