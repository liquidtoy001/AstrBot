# Unreleased

### Chat usage statistics / 聊天用量统计

- Chat Provider 按上游请求尝试记录用量。`insert_provider_stat()` 和旧轮次统计表 `provider_stats` 进入弃用期。历史轮次继续计入 Token 总量，备份仍可导入和导出。
- Chat Providers record usage per upstream attempt. The legacy `insert_provider_stat()` method and `provider_stats` table are deprecated. Historical turn totals continue to contribute to token totals and remain supported in backups.
- 计划在至少一个稳定版本周期后迁移历史轮次汇总。迁移将保留 Token 总量和备份恢复能力，旧表将在验证跨版本升级与备份恢复后退场。
- Historical turn aggregates are planned for migration after at least one stable release cycle. The migration will preserve token totals and backup restore support. Retirement of the legacy table follows verification of direct upgrades and backup restores.

- QQ 官方适配器移除「主动消息使用 Markdown」配置项：主动消息默认使用 Markdown，插件仍可通过 `MessageChain.use_markdown(False)` 强制纯文本。
- QQ Official: remove the `use_markdown` platform option. Proactive messages now default to Markdown; plugins can still force plain text with `MessageChain.use_markdown(False)`.

- The plugin marketplace's Category dropdown moves to an expandable row of localized category filters with plugin counts. The row shows **All** and the total plugin count even when the selected source has no categories. Market installs save the category in the existing installation record.

- QQ Official: failed image uploads no longer log base64 payloads, avoiding dashboard freezes from oversized log entries. Retry attempts decrease from five to three, with one summary warning.
- ChatUI：语音转文字、语音合成或知识库检索（嵌入、重排序）的模型调用失败时，回复照常继续，同时显示一张「语音或知识库模型调用失败」卡片，详情中注明是哪个模型和原因，并可直接跳转到模型配置。此前这些失败只写入日志。其他平台行为不变。
- ChatUI: When the model for speech-to-text, text-to-speech or knowledge base retrieval (embedding, rerank) fails, the reply still goes on and a "speech or knowledge base model failed" card names the model and the cause, with a link to the model configuration. These failures were previously only logged. Other platforms are unchanged.

- Audio: Outbound voice messages no longer transcode MP3 payloads to WAV, which inflated base64 bodies by roughly 4.4x for long audio and could exceed platform frame limits; Satori and WebChat now derive the MIME type and file extension from the actual payload.

- Session waiters now wake their timeout task immediately when completed early, avoiding stale asyncio tasks for the remainder of the configured timeout.

- 「插件 → 管理行为 → 函数工具」现在只列出插件工具。Agent 运行时工具由配置文件的 AI 功能设置控制，MCP 工具可在「插件 → MCP」查看。
- Extensions → Handlers → Function Tools now lists plugin tools. Configure Agent runtime tools in the profile's AI capability settings and view MCP tools under Extensions → MCP Servers.

- WebUI 排队的提示条现在会按时自动关闭：前一条提示显示期间到达的提示不再一直停留到手动关闭。
- WebUI: a toast that is queued while another is shown now closes after its timeout instead of staying until closed by hand.

### ChatUI right panels / ChatUI 右侧面板

- ChatUI 右侧面板之间切换时只显示一个面板，不再出现离开和进入的两个面板并排；单独关闭面板仍有滑出动画。顶栏的面板按钮在面板打开时保持高亮。没有插件提供可选视图时，工作台不显示「＋」（视图列表加载失败时仍显示，以便重试）。
- ChatUI shows one right panel at a time while switching between them, instead of the leaving and entering panels side by side; closing a panel on its own still slides it out. A top bar panel button stays highlighted while its panel is open. The workbench hides **+** while no plugin offers a view (it stays if the view list fails to load, so you can retry).

### ChatUI history / ChatUI 历史记录

- 一轮回复只保存为一条历史记录：流式分段、工具调用和按钮卡片都更新同一条记录，刷新后不再拆成多个气泡（SSE 与 WebSocket 相同）。已拆开的旧记录不会合并。
- Each assistant turn is saved as one history record. Streamed segments, tool calls and button cards update the same record, so a reply no longer splits into several bubbles after a reload (SSE and WebSocket alike). Records split before this change are not merged.
- 工具调用在开始时就占好位置，结果到达后原地更新：中途保存不再把调用拆成两半，耗时正确，后面的按钮卡片也不会排到调用前面。
- A tool call takes its place when it starts and is completed in place when its result arrives, so mid-turn saves no longer split it, its duration is correct, and a later button card stays after it.
- 回复结束时仍未返回的工具调用标为「已中断，结果未知」（实时和刷新后一致），不再一直计时。
- A tool call still without a result when the reply ends is marked **Interrupted, result unknown**, live and after a reload, instead of showing a running timer.
- 同一轮里两段模型消息之间没有工具调用时，补一个段落分隔，避免文字连在一起；只作用于 WebChat，其他平台的输出不变。
- When two model messages in one turn follow each other without a tool call in between, WebChat inserts a paragraph break so the text does not run together. Other platforms are unchanged.
- 按钮回调的数据库读写在工作线程执行（所有平台共用）。回调写入成功后才发送按钮，过期一天以上的回调会从缓存和数据库中清理。
- Button callback database reads and writes run on worker threads across all platforms. Buttons are sent after registration commits, and callbacks expired for over a day are removed from the cache and database.
- 分块上传的清理任务在没有事件循环时不再留下未等待的协程。
- The chunked-upload cleanup task no longer leaves an unawaited coroutine when no event loop is running.

### WebUI dark theme / WebUI 深色主题

- 深色主题下侧边栏和顶栏的外框色改为 `#121212`，比页面背景（`#1a1a1a`）深一级，主内容区的圆角卡片和浅色主题一样能看出来。macOS 桌面版使用自己的半透明外框，不受影响。
- Dark theme: the sidebars and the top bar use `#121212`, one step darker than the page background (`#1a1a1a`), so the rounded content card stands out from them as it does in the light theme. The macOS desktop app keeps its own translucent chrome and is unchanged.

### ChatUI header / ChatUI 顶栏

- 双击 ChatUI 顶栏中间的对话标题即可在原处重命名当前对话（聚焦标题后按 Enter 或 F2 也可以）：回车或点别处保存，Esc 取消；只有项目标题、没有打开对话时，以及在模型配置页时不响应。
- Double-click the conversation title in the middle of the ChatUI header to rename the current conversation in place (or focus the title and press Enter or F2): Enter or clicking elsewhere saves, Esc cancels. A project-only title, or the title on the model provider pages, does nothing.

### ChatUI persona / ChatUI 人格

- ChatUI 输入框的 **+** 菜单新增 **人格**，为当前对话选择人格：跟随配置文件、任一人格或不使用人格。它写入该对话的人格会话覆盖，与 **配置文件 → 管理会话配置映射** 中的人格覆盖项是同一个设置；对话发出第一条消息后可选。
- Add **Persona** to the **+** menu of the ChatUI input box to choose the current conversation's persona: the profile default, any persona, or no persona. It writes the conversation's persona session override, the same setting as the persona override under **Config → Manage session mappings**, and is available after the conversation's first message.

### Overview page / 总览页

- 欢迎 → 总览：保留 `/welcome` 地址，显示每日用量对比、系统状态和机器人错误详情。
- Welcome → Overview: Keep `/welcome` accessible and show daily usage comparisons, system status, and bot error details.
- 总览统计并入 `/api/v1/stats`，新增 `daily_usage` 与 `system`，移除开发阶段的 `/api/v1/stats/overview`。使用 `sections` 选择 `messages`、`daily_usage`、`process`、`system` 或 `instances`；省略时返回全部数据。旧接口 `/api/stat/get` 同样支持。
- Consolidate overview metrics into `/api/v1/stats`, adding `daily_usage` and `system` and removing the development-only `/api/v1/stats/overview`. Use `sections` to select `messages`, `daily_usage`, `process`, `system`, or `instances`; omit it for the full response. Legacy `/api/stat/get` also supports this parameter.

### ChatUI file changes and undo / ChatUI 文件改动与撤销

- 本地运行环境下，写入和编辑文件工具的卡片显示改动预览（路径、增删行数、改动的那一段），并可撤销这一次改动；只有对话所属的用户、且文件仍是改动刚完成时的状态才能撤销，符号链接和被替换的文件会被拒绝，恢复采用原子替换。新增接口 `POST /api/v1/chat/file-changes/{change_id}/undo`（拒绝时返回 409）。删除对话或分支追问时清除其撤销记录。
- In the local computer runtime, file write and edit tool cards show a preview of the change (path, lines added and removed, the changed region) and can undo that change. Only the owner of the conversation can undo, and only while the file is unchanged since; symbolic links and replaced files are refused, and the file is restored with an atomic replace. Adds `POST /api/v1/chat/file-changes/{change_id}/undo` (409 when refused). Deleting a conversation or thread removes its undo records.
### ChatUI messages / ChatUI 消息

- ChatUI 中用户自己的消息也显示复制按钮（此前只有机器人回复可以复制），复制消息中的文字，不含附件和引用；只有图片、文件或空白的消息不显示。
- ChatUI: user messages now have a copy button too (previously only bot replies did). It copies the message text, without attachments or the quoted reply; a message with only an image, a file or whitespace has none.

### Plugin AI documentation / 插件 AI 文档

- 调用 AI → AI：按模型、Agent、工具、会话与对话、其他拆分文档。多 Agent 编排归入构建自定义 Agent 的示例，人格管理归入其他；原 AI 地址保留为概览入口。
- Call AI → AI: Split the guide into Models, Agents, Tools, Sessions and Conversations, and Other APIs. Place multi-agent orchestration under custom Agent construction and persona management under Other APIs. Keep the original AI URL as an overview.

### ChatUI polish / ChatUI 小改进

- ChatUI 报错卡片新增四种：API 密钥被拒、找不到模型、模型需要改用 OpenAI Responses 提供商类型才能调用工具（三者都带「配置模型」按钮），以及频率限制或额度用尽。依赖模型请求失败时的稳定错误代码。
- ChatUI error cards add four cases: a rejected API key, a model that is not found, a model that needs the OpenAI Responses provider type for tool calls (each with a **Configure models** button), and a rate limit or quota. They rely on the stable error codes of failed model requests.
- 模型选择器新增按对话的快速模式开关（输出更快、价格更高）：官方 OpenAI、xAI、OpenRouter 接口发送 `service_tier: "priority"`，官方 Anthropic 接口上的 Claude Opus 5.5、Fable 5.2、Mythos 5.2 发送 `speed: "fast"`。是否支持由后端判断，提供商列表中支持的条目带 `supports_fast_mode: true`；聊天请求新增 `fast_mode`，`ProviderRequest.fast_mode` 可供插件读写。
- Add a per-conversation fast mode switch to the model selector (faster output at a higher price): `service_tier: "priority"` on the official OpenAI, xAI and OpenRouter APIs, and `speed: "fast"` for Claude Opus 5.5, Fable 5.2 and Mythos 5.2 on the official Anthropic API. The backend decides support; supported entries in the provider list carry `supports_fast_mode: true`. Chat requests accept `fast_mode`, and `ProviderRequest.fast_mode` is available to plugins.
- 自己发送的消息也有复制按钮；消息下方的按钮悬停时显示名称和说明。
- Your own messages get a copy button, and the buttons under a message show a name and description on hover.
- 回复进行中时，头像中的 AstrBot 标志播放动画（小星环绕、金蓝交替）；静止时仍是原来的标志，系统开启减少动态效果时不播放。
- While a reply is in progress the AstrBot mark in its avatar is animated (the small star orbits while gold and blue take turns); at rest it is the plain mark, and it stays still when the system asks for reduced motion.
- 桌面端 ChatUI 去掉顶栏右上角的「选项」菜单：语言和主题本来就在左下角「设置 → 通用」里，「检查更新」「修改账户」「退出登录」也移到那里，有新版本时「设置」按钮上显示提示圆点。其他页面和手机端的顶栏菜单不变。
- Desktop ChatUI drops the **Options** menu in the upper-right corner: language and theme were already under **Settings → General** (bottom left), and **Check for updates**, **Change account** and **Log out** move there too; the **Settings** button shows a dot when an update is available. Other pages and phones keep the header menu.
- 桌面端 ChatUI 的右侧面板（会话、工作台、项目文件、讨论串、引用）改为在顶栏下方打开，贴住右侧和底部、左上角圆角，顶栏图标不再随面板开关变化：工作台的标签栏和按钮移进卡片，原来的收起按钮改为 X；面板打开时对应的顶栏按钮保持高亮，再点一次关闭（原来会话按钮的高亮不显示）。工作台展开时只占满聊天区域，左侧栏、顶栏和窗口按钮仍可使用。面板之间切换时旧面板立即让位，不再两个叠在一起；打开项目文件会关掉会话面板（原来两者会同时打开、两个图标同时高亮）。顶栏右侧按钮顺序改为机器人、项目文件、会话、工作台，工作台按钮与会话按钮使用同一套图标和高亮。手机端不变。没有插件提供可选视图时，工作台不显示「＋」（视图列表加载失败时仍显示，以便重试）。
- Desktop ChatUI opens its right panels (Session, workbench, project files, thread, references) below the top bar, flush with the right and bottom edges with a rounded top-left corner, and the top bar icons no longer change when a panel opens: the workbench tabs and buttons move into its card, and its hide button becomes an X. The button of an open panel stays highlighted and closes it when selected again (the Session button's highlight did not show before). An expanded workbench fills only the chat area, so the left sidebar, the top bar and the window buttons stay usable. Switching panels drops the old one at once instead of showing both; opening project files closes the Session panel (both used to stay open with both icons lit). The top bar buttons on the right now read Bot, project files, Session, workbench, and the workbench button uses the same icon set and highlight as the Session button. Phones are unchanged. The workbench hides **+** while no plugin offers a view (it stays if the view list fails to load, so you can retry).

### Tool approval and permission modes / 工具审批与权限档位

- 新增「需要审批的工具」（`agent.config.misc.tool_approval.tools`）和审批超时：名单内的工具执行前需要发起人批准。ChatUI 在输入框上方显示审批卡片，结果收进这轮回复的运行详情；其他平台发送确认码，支持按钮的平台附带按钮。只有发起人的回复有效，后台唤醒不会被当作答复。
- Add **Tools requiring approval** (`agent.config.misc.tool_approval.tools`) and an approval timeout. Listed tools wait for the requester's approval: ChatUI shows an approval card above the input box and keeps the outcome in the reply's run details; other platforms get a reply code, plus buttons where supported. Only the requester's reply counts, and background wakeups never answer an approval.
- 批准创建或修改定时任务（`future_task`）时，同时批准任务到点运行时用到的名单内工具；未经批准的任务向创建者请求批准。
- Approving the creation or edit of a scheduled task (`future_task`) also approves the listed tools it uses on schedule. Tasks created without approval ask their creator.
- ChatUI 新增按对话的权限档位（工作区 / 请求批准 / 完全访问），位于输入框加号旁边。档位只会收窄角色的本地权限策略；「完全访问」不会传给定时任务。审批卡片上的「本对话不再询问」不会放宽访问：在「请求批准」下切到「完全访问」，在「工作区」下保持工作区并显示「工作区 · 不再询问」。新增 `permission_mode` 请求字段（含 `workspace_no_ask`）和 `PUT /api/v1/chat/sessions/{session_id}/permission-mode`（只能修改自己的 WebChat 会话）。
- Add per-conversation permission modes in ChatUI (Workspace / Ask for approval / Full access) next to **+** in the input box. Modes only narrow the role's local permission policy, and Full access never passes to scheduled tasks. **Don't ask again in this conversation** on an approval card never widens access: from Ask for approval it switches to Full access, and from Workspace it stays in the workspace, shown as **Workspace · not asking**. Chat requests accept `permission_mode` (including `workspace_no_ask`), and `PUT /api/v1/chat/sessions/{session_id}/permission-mode` changes it for the caller's own WebChat sessions.
- `ActionRow` 新增可选字段 `single_use`、`title`、`detail`、`tool_call_id`，目前只有 WebChat 使用。
- `ActionRow` gains optional `single_use`, `title`, `detail`, and `tool_call_id` fields, used by WebChat only for now.

### Plugin view documentation / 插件视图文档

- 插件可视化视图、ChatUI 交互卡片 → 可折叠的「插件可视化视图」章节，按独立插件页面、消息交互组件、工作台页面组织教程；共享 Bridge API 和后端 Web API 单独列出。旧文档链接及章节锚点跳转到对应新页面。
- Plugin Views and ChatUI Cards → one collapsible Plugin Views section with standalone page, message component, and workbench tutorials, plus shared Bridge and backend Web API references. Previous document URLs and section anchors redirect to their new locations.

- 三类视图教程分别提供 Meme Manager 独立页面、阅读清单消息演示、上下文用量常驻工作台示例，并附实机截图及示例插件。
- Add target-specific examples: Meme Manager for standalone pages, an interactive reading list for messages, and a resident context-usage workbench, with screenshots and example plugins.

### Plugin view registration / 插件视图注册

- `Star.chatui_views` → `metadata.yaml` 的 `views`：默认标题和描述随声明保存，i18n 的 `views.<name>`（兼容 `pages.<name>`）按字段覆盖；没有翻译时回退到 metadata。旧的独立页面声明省略 target 时仍为 `plugin_page`。
- Move view declarations from `Star.chatui_views` to `metadata.yaml` under `views`. Keep default labels in metadata and override them with i18n `views.<name>` (legacy `pages.<name>` remains supported). Existing declarations without a target remain standalone `plugin_page` views.
- `chat_workbench` + `launcher=True` → `chat_workbench_with_launcher`：同一视图既能由消息或工具打开，也能从工作台「＋」打开。只由插件打开的视图继续使用 `chat_workbench`。
- Replace `chat_workbench` + `launcher=True` with `chat_workbench_with_launcher` for views that can open from messages/tools and from **+**. Keep `chat_workbench` for plugin-opened views without a launcher entry.

### ChatUI appearance / ChatUI 外观

- 桌面端可以拖动 ChatUI 侧边栏的右边缘调整宽度（200–480 px，默认 245 px），双击恢复默认；宽度保存在当前浏览器的 ChatUI 偏好中。
- On desktop, drag the right edge of the ChatUI sidebar to resize it (200–480 px, 245 px by default) and double-click to restore the default; the width is saved in this browser's ChatUI preferences.
- ChatUI 的模型按钮只显示模型名，不再显示提供商 ID；悬停显示完整的提供商 ID，菜单中仍按提供商列出。
- The ChatUI model button shows only the model name instead of the provider ID; hover to see the full provider ID, and the menu still lists entries by provider.
- 消息下方的编辑、重新生成、复制、详情按钮悬停或键盘聚焦时显示名称和一句说明；编辑或重新生成不可用时显示原因，这时它们也可以用 Tab 聚焦查看原因。
- The edit, regenerate, copy and details buttons under a message show a name and a one-line description on hover or keyboard focus. When edit or regenerate is unavailable they show the reason, and they can still be reached with Tab to read it.

### Plugin list ordering / 插件列表排序

- 已安装插件列表：检测到有新版本的插件自动排在列表最前面，其余插件保持原有顺序；用户置顶的插件仍按置顶顺序排在更新分组之后。
- Installed plugins: entries with an available update are listed first, followed by user-pinned plugins in their pinned order and the remaining plugins in their original order.

### ChatUI thinking level / ChatUI 思考程度

- 模型选择器顶部新增按对话的思考程度（低 / 中 / 高），随发送、重新生成、WebSocket 和分支追问一起发送，按提供商类型映射到 OpenAI `reasoning_effort`、Responses `reasoning.effort`、Anthropic 自适应思考或思考预算、Gemini 思考等级或预算；只作用于主提供商，不改动提供商配置。新增 `ProviderRequest.reasoning_effort`，插件可读取或修改。
- Add a per-conversation thinking level (low / medium / high) at the top of the ChatUI model selector. It is sent with messages, regenerations, WebSocket requests, and thread messages, and is mapped per provider type to OpenAI `reasoning_effort`, Responses `reasoning.effort`, Anthropic adaptive thinking or a thinking budget, and a Gemini thinking level or budget. It applies to the primary provider only and leaves provider configuration unchanged. `ProviderRequest.reasoning_effort` is new and available to plugins.
- 聊天请求新增按对话选项 `reasoning_effort`（`POST /api/v1/chat`、重新生成、分支追问消息及 WebSocket `send`），非法值会被忽略。
- Chat requests accept the per-conversation option `reasoning_effort` (`POST /api/v1/chat`, regenerate, thread messages, and WebSocket `send`); invalid values are ignored.

### ChatUI session panel / ChatUI 会话面板

- ChatUI 新增 **会话** 侧边面板（点击顶栏右侧的 **会话** 按钮打开，点击子代理标签也可打开；它和工作台共用右侧区域，同一时间只显示一个）：当前对话的模型、配置文件、人格、上下文分项、累计用量和缓存命中、压缩次数、改动过的文件和子代理。
- Add a **Session** side panel to ChatUI (open it with the **Session** button at the right of the top bar, or by selecting a sub-agent chip; it and the workbench share the right side, one at a time): the conversation's model, config profile, persona, context breakdown, total usage and cache hits, compaction count, changed files, and sub-agents.
- 会话面板可为当前对话设置更早的自动压缩阈值（窗口的 50%/40%/30%，不低于 8192 token 和窗口的 20% 中较大者，与其他按对话选项一起保存，随请求以 `compact_threshold` 发送），并可 **压缩会话** 立即总结较早上下文；回复进行中会被拒绝。
- The Session panel sets an earlier auto-compact threshold for the current conversation (50%/40%/30% of the window, never below the larger of 8192 tokens and 20% of the window, stored with the other per-conversation options and sent as `compact_threshold`) and can **Compact conversation** right away; it is refused while a reply runs.
- 会话面板列出本对话的子代理，显示当前动作、运行时间和累计用量，并可停止；派出子代理的回复下方为每个子代理显示小标签。工具卡片标题写出运行的命令或改动的文件，运行详情中思考块的标题分别统计命令、文件和子代理。
- The Session panel lists the conversation's sub-agents with their current activity, run time, and total usage, and can stop them; replies that started sub-agents show one chip per sub-agent. Tool cards name the command run or the file changed, and thinking block titles in the run details count commands, files, and sub-agents separately.
- 子代理以 AstrBot 星标显示，每个子代理一种颜色，标签和会话面板一致。子代理结果返回后模型的回复显示在派出它们的回复气泡中（只保留一组操作按钮，重新生成从原来那一轮开始），不再单独成为一个气泡；该回复保存时带上 `subagent_results`。
- Sub-agents are marked with the AstrBot star, one color per sub-agent, matching in the chips and the Session panel. The model's reply to returned sub-agent results is shown in the bubble of the reply that started them (one set of actions; regenerate reruns the original turn) instead of a bubble of its own; that reply is saved with `subagent_results`.
- 子代理的模型：通用子代理（以及没有指定模型的专用 Agent）改用派出它的这次请求所用的模型（如 ChatUI 为这条消息选择的模型），不再总是会话默认模型；子代理目录写明每个专用 Agent 的模型并列出可用聊天模型；用户点名的模型没有对应的专用 Agent 时，`spawn_agent` 可传入 `provider_id`，自动新建一个使用该模型的专用 Agent 并在会话所用的配置文件中勾选（同时派出多个只建一个，之后复用；只允许已启用的聊天模型）。此项改动适用于所有平台。
- Sub-agent models: a generic sub-agent (and a specialized agent without a model) now uses the model of the request that started it (such as the model chosen in ChatUI for that message) instead of always the session default; the sub-agent catalog states each specialized agent's model and lists the available chat models; when no specialized agent uses a model the user names, `spawn_agent` takes its `provider_id` and creates a specialized agent on that model, selected in the conversation's profile (one per model even when several spawn at once, reused afterwards; enabled chat models only). This applies to all platforms.
- ChatUI **设置 → 子代理**：修改当前对话所用配置文件的子代理设置；**单独建一份** 为 ChatUI 创建专用配置文件。
- ChatUI **Settings → Subagents**: edit the sub-agent settings of the conversation's config profile; **Create ChatUI profile** gives ChatUI its own profile.
- 新增接口 `GET /api/v1/chat/sessions/{session_id}/subagents`、`POST .../subagents/{agent_id}/cancel`、`POST .../compact`、`GET .../settings`、`PUT .../persona`，只允许会话本人访问。每轮的 `agent_stats` 新增 `context_breakdown` 和 `compactions`。
- Add `GET /api/v1/chat/sessions/{session_id}/subagents`, `POST .../subagents/{agent_id}/cancel`, `POST .../compact`, `GET .../settings`, and `PUT .../persona`, limited to the session's owner. Each turn's `agent_stats` gains `context_breakdown` and `compactions`.

### ChatUI conversation workspace and projects / ChatUI 对话工作区与项目

- 编辑会话名称 → 编辑对话：在侧边栏的对话上点右键选择「编辑对话」（原来是铅笔按钮），除名称外还可以选择所属项目、填写该对话自己的工作区路径（本地绝对路径，或 `data/workspaces` 下的子目录；留空则沿用项目工作区或默认目录）。对话自己的路径优先于项目的工作区设置，保存在服务器上；API 密钥创建的对话不能设置。
- Edit Session Name → Edit conversation: right-click a sidebar conversation and choose **Edit conversation** (formerly the pencil button), which also selects the conversation's project and sets its own workspace path (an absolute local path, or a subfolder of `data/workspaces`; empty keeps the project's or the default workspace). The conversation's path takes priority over the project's workspace setting and is stored on the server. Conversations created with an API key cannot set it.
- 对话可以拖到侧边栏的项目上移入该项目，项目内的对话可以拖到另一个项目，或拖回「最近会话」列表移出项目。
- Drag a conversation onto a project in the sidebar to move it there; a conversation inside a project can be dragged to another project, or back to the **Recent conversations** list to leave its project.
- `PATCH /api/v1/chat/sessions/{session_id}` 新增 `workspace_path`（空字符串表示清除）；会话列表、会话详情和项目会话列表返回 `workspace_path`。`platform_sessions` 表新增 `workspace_path` 列，启动时自动添加。工作区文件面板在对话有自己的路径时显示该目录。
- `PATCH /api/v1/chat/sessions/{session_id}` accepts `workspace_path` (an empty string clears it); session lists, session details and project session lists return `workspace_path`. The `platform_sessions` table gains a `workspace_path` column, added automatically on startup. The workspace files panel shows the conversation's own folder when it has one.
- 项目对话框新增开关「项目内对话共享记忆」（默认关闭）：打开后，项目里每个对话的系统提示词都会带上项目目录里的 `MEMORY.md`（最多 8000 个字符），并提示 Agent 用文件工具把值得长期记住的内容写进去。`chatui_projects` 表新增 `shared_memory` 列，启动时自动添加；项目接口接收 `shared_memory`，并返回 `shared_memory` 和 `memory_path`。
- The project dialog has a new switch, **Share memory between conversations** (off by default): when on, the system prompt of every conversation in the project includes `MEMORY.md` from the project folder (up to 8000 characters) and asks the Agent to record what is worth keeping with its file tools. The `chatui_projects` table gains a `shared_memory` column, added automatically on startup; the project API accepts `shared_memory` and returns `shared_memory` and `memory_path`.
- 侧边栏的对话和项目有了右键菜单：对话可以编辑、移动到项目、置顶、删除；项目可以编辑、置顶、删除。悬停按钮由「铅笔、删除」改为「置顶、删除」，编辑入口改为右键菜单（对话还可以双击顶栏标题）。
- Conversations and projects in the sidebar have a right-click menu: edit, move to project, pin and delete for a conversation; edit, pin and delete for a project. The hover buttons changed from pencil and delete to pin and delete; editing moved to the right-click menu (for a conversation, also a double-click on the header title).
- 置顶：置顶的对话显示在侧边栏顶部的「置顶」分组，项目内置顶的对话和置顶的项目排在各自列表最前面。置顶保存在服务器上（`platform_sessions.pinned`、`chatui_projects.pinned`，启动时自动添加），`PATCH /api/v1/chat/sessions/{session_id}` 和项目接口接收并返回 `pinned`。
- Pinning: pinned conversations are listed in a **Pinned** group at the top of the sidebar; pinned conversations inside a project and pinned projects come first in their lists. Pins are stored on the server (`platform_sessions.pinned` and `chatui_projects.pinned`, added automatically on startup); `PATCH /api/v1/chat/sessions/{session_id}` and the project API accept and return `pinned`.
- 侧边栏里项目内的对话与普通对话使用同一种行样式；项目的删除按钮提示由「删除此对话」改为「删除项目」。
- Conversations inside a project now use the same row style as other sidebar conversations; the tooltip of a project's delete button changed from "Delete this conversation" to "Delete project".
- 侧边栏分组调整：「对话」分组改名为「最近会话」（只列不在任何项目里的对话）；分组标题加粗；项目行只显示项目名，不再显示文件夹图标或表情；项目内的对话缩进并用小一号的字。
- Sidebar grouping: the **Conversations** group is renamed **Recent conversations** (it lists the conversations that are in no project); group titles are bold; a project row shows only the project name, without the folder icon or emoji; and conversations inside a project are indented in smaller text.
- ChatUI 侧边栏顶部新增「聊天对话 / 机器人会话」两个标签。「机器人会话」列出机器人在其他平台上的私聊和群聊，点开后只读显示该会话的模型上下文（不是完整聊天记录），不能发送消息。原来的侧边栏内容在「聊天对话」下。
- The ChatUI sidebar has two new tabs at the top, **Chats** and **Bot sessions**. **Bot sessions** lists the bot's private and group chats on other platforms; opening one shows that session's model context read-only (not the full chat log), and nothing can be sent from there. The previous sidebar content is under **Chats**.
- 项目不再有表情：新建和编辑项目的对话框去掉了选择表情的按钮，项目页标题也不再显示表情或文件夹图标。已保存的表情不会被改动，接口仍然接收和返回 `emoji`。
- Projects no longer have an emoji: the dialog for creating or editing a project lost its emoji button, and the project page title no longer shows an emoji or the folder icon. A stored emoji is left unchanged, and the API still accepts and returns `emoji`.
- 项目里的对话置顶后也显示在侧边栏顶部的「置顶」分组（名称后带项目名），同时在项目内排到最前。会话列表接口因此会返回已置顶的项目内对话，并带 `project_id`、`project_title`。
- A pinned conversation inside a project is now also listed in the **Pinned** group at the top of the sidebar, followed by its project name, and still comes first in its project. The session list API therefore returns pinned conversations of projects, with `project_id` and `project_title`.
- 侧边栏的「聊天对话 / 机器人会话」切换由胶囊形改为下划线式的文字标签；左下角「设置」所在的区域加了分隔线和略深的底色，与上方滚动的列表区分开。
- The **Chats / Bot sessions** switch in the sidebar changed from a pill to underlined text tabs; the area holding **Settings** at the bottom left has a divider and a slightly darker background to set it apart from the scrolling lists above.
- 侧边栏改为同一套中性配色：当前打开的对话、项目和机器人会话用比悬停稍深的灰色底，不再用主题色；左下角「设置」区域只保留一条细分隔线，底色与侧边栏相同；标签下划线改用文字颜色。
- The sidebar uses one set of neutral colors: the open conversation, project or bot session has a grey fill a step darker than hover instead of the theme color; the **Settings** area at the bottom left keeps only a thin divider on the sidebar's own background; the tab underline uses the text color.
- 侧边栏再调整：「聊天对话」（原「我的对话」）和「机器人会话」改为带图标的按钮行，与「模型配置」「创建对话」放在一起，顺序为模型配置、机器人会话、聊天对话、创建对话；侧边栏右侧加一条分隔线；「设置」区域变矮；分组标题改回浅灰、不加粗。
- More sidebar changes: **Chats** (formerly **My chats**) and **Bot sessions** become icon rows next to **Model Configuration** and **New Chat**, in the order Model Configuration, Bot sessions, Chats, New Chat; the sidebar has a divider on its right edge; the **Settings** area is shorter; group titles are light grey and not bold again.
- 机器人会话只读查看：打开时停在最新消息；记录很长时先显示最近 200 条，可点「显示更早的 N 条」继续加载（1000 多条的上下文一次渲染要 1 秒以上）。机器人不知道名字的会话显示会话号，不再显示整串会话标识或「None」。
- Read-only bot sessions: a session opens at its latest message; a long record shows the latest 200 messages first, with **Show N earlier messages** to load more (rendering a context of over a thousand messages at once took more than a second). A session the bot knows no name for is shown by its session number instead of the whole session identifier or "None".

### Model requests / 模型请求

- OpenAI 兼容接口：只有报错明确表示模型不支持工具时，才去掉工具重试，同时去掉 `tool_choice`；警告中附带原始报错。其他和工具有关的错误（如工具参数结构不合法）不再被吞掉。
- OpenAI-compatible APIs: Retry without tools only when the error says the model does not support tools, and drop `tool_choice` together with the tools. The warning includes the original error. Other tool-related errors, such as invalid tool schemas, are no longer hidden.
- Anthropic：除系统提示外，对话末尾也设置缓存断点，工具循环的下一步和下一轮对话可以直接命中历史缓存。断点在清理消息之后设置，并计入工具定义（包括自定义请求体中的工具）上已有的断点，总数不超过 4 个。
- Anthropic: Mark the end of the conversation as a cache breakpoint in addition to the system prompt, so the next tool-loop step and the next turn read the history from the cache. Breakpoints are placed after messages are sanitized and count existing markers on tool definitions, including tools from the custom request body, staying within the limit of four.
- 上下文压缩按本次请求实际使用的模型查找上下文窗口；压缩前的用量以上一次请求上报的 Token 数为基准，加上之后新增消息的估算。
- Context compression looks up the context window of the model actually used for the request. Usage before compression starts from the tokens reported for the previous request and adds an estimate for messages added since.
- 当前模型不能接收音频且未开启语音识别时，模型会收到一条说明，提示用户开启语音识别或换用支持音频的模型，而不是只看到 `[Audio]`。
- When the current model cannot receive audio and speech recognition is off, the model receives a note asking it to tell the user to enable speech recognition or switch to an audio-capable model, instead of a bare `[Audio]` placeholder.
- 模型请求失败时附带稳定的错误代码：API 密钥被拒（401/403）为 `providerAuth`，额度或频率限制（429）为 `providerRateLimit`，模型需要 Responses 接口才能使用工具为 `providerToolsRequireResponses`，模型不存在（404）为 `providerModelNotFound`，其他仍为 `provider_error`。
- Failed model requests carry a stable error code: `providerAuth` for a rejected API key (401/403), `providerRateLimit` for quota or rate limits (429), `providerToolsRequireResponses` when the model needs the Responses API for tools, `providerModelNotFound` for an unknown model (404), and `provider_error` otherwise.
- ChatUI 报错卡片据此新增四种：API 密钥被拒、找不到模型、模型需要改用 OpenAI Responses 提供商类型才能调用工具（三者都带「配置模型」按钮），以及频率限制或额度用尽。
- ChatUI error cards use these codes for four new cases: a rejected API key, a model that is not found, a model that needs the OpenAI Responses provider type for tool calls (each with a **Configure models** button), and a rate limit or quota.

### First-run onboarding / 首次使用引导

- 使用 DeepSeek 官方对话 API 时，首次引导可以复用 API Key，分别配置网页搜索和语音转文字。
- First-run onboarding can reuse an official DeepSeek chat API key to configure web search and speech to text independently.

- 消息平台步骤之后，可通过开关为默认配置文件启用 Agent 本机环境。
- After the messaging platform step, use the new switch to enable Agent access to the local environment in the default configuration profile.

- 新增首次使用引导（`/chat/onboarding`）：在原生 ChatUI 中确认使用须知，按「添加 AI 提供商 → 选择模型 → 测试模型」完成模型配置，再试聊并接入消息平台。仅在全新安装完成账户初始化后自动进入，已有配置、升级、重置密码和普通登录不会触发；仍可从「系统设置 → 维护 → 重新进入首次引导」手动打开。
- Add conversational first-run onboarding inside ChatUI (`/chat/onboarding`) with inline steps for the usage notice, adding an AI provider, choosing and testing a model, trying it in chat, and connecting a messaging platform. Triggered automatically only after account setup on a fresh installation; upgrades, existing configs, password resets, and ordinary logins skip it, while manual reentry remains available in Settings → Maintenance.
