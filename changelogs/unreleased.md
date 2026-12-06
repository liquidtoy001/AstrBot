# Unreleased

- ChatUI：语音转文字、语音合成或知识库检索（嵌入、重排序）的模型调用失败时，回复照常继续，同时显示一张「语音或知识库模型调用失败」卡片，详情中注明是哪个模型和原因，并可直接跳转到模型配置。此前这些失败只写入日志。其他平台行为不变。
- ChatUI: When the model for speech-to-text, text-to-speech or knowledge base retrieval (embedding, rerank) fails, the reply still goes on and a "speech or knowledge base model failed" card names the model and the cause, with a link to the model configuration. These failures were previously only logged. Other platforms are unchanged.

### WebUI dark theme / WebUI 深色主题

- 深色主题下侧边栏和顶栏的外框色改为 `#121212`，比页面背景（`#1a1a1a`）深一级，主内容区的圆角卡片和浅色主题一样能看出来。macOS 桌面版使用自己的半透明外框，不受影响。
- Dark theme: the sidebars and the top bar use `#121212`, one step darker than the page background (`#1a1a1a`), so the rounded content card stands out from them as it does in the light theme. The macOS desktop app keeps its own translucent chrome and is unchanged.

### ChatUI persona / ChatUI 人格

- ChatUI 输入框的 **+** 菜单新增 **人格**，为当前对话选择人格：跟随配置文件、任一人格或不使用人格。它写入该对话的人格会话覆盖，与 **配置文件 → 管理会话配置映射** 中的人格覆盖项是同一个设置；对话发出第一条消息后可选。
- Add **Persona** to the **+** menu of the ChatUI input box to choose the current conversation's persona: the profile default, any persona, or no persona. It writes the conversation's persona session override, the same setting as the persona override under **Config → Manage session mappings**, and is available after the conversation's first message.

### ChatUI file changes and undo / ChatUI 文件改动与撤销

- 本地运行环境下，写入和编辑文件工具的卡片显示改动预览（路径、增删行数、改动的那一段），并可撤销这一次改动；只有对话所属的用户、且文件仍是改动刚完成时的状态才能撤销，符号链接和被替换的文件会被拒绝，恢复采用原子替换。新增接口 `POST /api/v1/chat/file-changes/{change_id}/undo`（拒绝时返回 409）。删除对话或分支追问时清除其撤销记录。
- In the local computer runtime, file write and edit tool cards show a preview of the change (path, lines added and removed, the changed region) and can undo that change. Only the owner of the conversation can undo, and only while the file is unchanged since; symbolic links and replaced files are refused, and the file is restored with an atomic replace. Adds `POST /api/v1/chat/file-changes/{change_id}/undo` (409 when refused). Deleting a conversation or thread removes its undo records.
### ChatUI messages / ChatUI 消息

- ChatUI 中用户自己的消息也显示复制按钮（此前只有机器人回复可以复制），复制消息中的文字，不含附件和引用；只有图片、文件或空白的消息不显示。
- ChatUI: user messages now have a copy button too (previously only bot replies did). It copies the message text, without attachments or the quoted reply; a message with only an image, a file or whitespace has none.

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

- 消息下方的编辑、重新生成、复制、详情按钮悬停或键盘聚焦时显示名称和一句说明；编辑或重新生成不可用时显示原因，这时它们也可以用 Tab 聚焦查看原因。
- The edit, regenerate, copy and details buttons under a message show a name and a one-line description on hover or keyboard focus. When edit or regenerate is unavailable they show the reason, and they can still be reached with Tab to read it.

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
### ChatUI sidebar / ChatUI 侧边栏

- 侧边栏的对话和项目有了右键菜单（聚焦的行上按键盘的菜单键也可以打开）：对话可以编辑名称、置顶、删除；项目可以编辑、置顶、删除。悬停时的按钮由编辑和删除改为置顶和删除，编辑移到右键菜单。
- Conversations and projects in the sidebar have a right-click menu, also opened with the context menu key on a focused row: edit name, pin and delete for a conversation; edit, pin and delete for a project. The buttons shown on hover change from edit and delete to pin and delete; editing moves to the right-click menu.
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

### ChatUI task plan / ChatUI 计划清单

- 新增可选的计划清单，默认关闭，在配置文件的 AI → 高级 →“执行设置”里开启“计划清单（仅 ChatUI）”（`agent.config.misc.task_plan`）。开启后提供内置工具 `update_plan`（只在 ChatUI 中提供给模型，子代理不继承）：多步骤的任务里，模型用它列出计划并随进度更新。回复进行中，输入框上方显示进度条（当前步骤和完成数，点开看完整清单，全部完成约 0.8 秒后收起；审批卡出现时让位）；运行过程按步骤分组，每一步下面是为它调用的工具，过程区标题显示进度，结束后写「计划 n/m 已完成」。清单由该条回复里被接受的计划调用推算而来（整份清单，或“完成当前步骤、开始下一步”），随消息历史保存，刷新后仍在；被拒绝的更新显示为普通工具调用。
- Adds an optional task plan, off by default; turn on **Task plan (ChatUI only)** under AI → Advanced → Execution in a configuration (`agent.config.misc.task_plan`). It adds a built-in `update_plan` tool, offered to the model only in ChatUI and not inherited by subagents: for a multi-step task the model lists its plan and updates it as it works. While the reply runs, a progress bar above the input box shows the current step and steps done (click it for the whole list; it leaves about 0.8 s after every step is done and gives way to an approval card). The run details are grouped by step, with the tools used for each step under it; their title shows the progress and, when the reply ends, **Plan: n/m done**. The plan is folded from the reply's accepted calls (a whole list, or "finish this step and start the next"), so it is saved with the message history and survives a reload; a rejected update shows as an ordinary tool call.

### ChatUI project instructions and memory / ChatUI 项目说明与记忆

- 新增默认关闭的系统配置 `chatui_memory_enable`（设置 → 常规 → ChatUI）。打开后，ChatUI 项目可以填写项目说明（agent.md），项目里的每个对话都会在系统提示中读到。Agent 可以用内置工具 `astr_memory_write` 维护记忆（memory.md）：项目里的对话共用项目记忆，不在项目里的对话各有对话记忆。记忆不为空时附在当前消息末尾，不写入历史，也不改变系统提示。只对 ChatUI 生效，其他平台的请求不变；关闭时不注册记忆工具，也不加任何提示内容。项目对话框的「更多设置」和「编辑会话名称」对话框里可以查看和修改。创建和修改项目时可以传 `agent_md`、`memory_md`，单个项目的详情返回它们（项目列表不返回），`PATCH /api/v1/chat/sessions/{session_id}` 新增 `memory_md`，会话详情返回 `memory_md`。不需要改数据库。
- New system setting `chatui_memory_enable` (Settings → General → ChatUI), off by default. When it is on, ChatUI projects can have project instructions (agent.md) that every conversation in the project reads in its system prompt. The Agent keeps a memory (memory.md) with the built-in tool `astr_memory_write`: conversations in a project share the project memory, and a conversation outside any project has its own. A non-empty memory is attached to the current message; it is not saved to the history and does not change the system prompt. Only ChatUI is affected; requests on other platforms are unchanged. While the setting is off, the memory tool is not registered and nothing is added to prompts. View and edit both under **More settings** in the project dialog and in the **Edit Session Name** dialog. Creating and updating a project accept `agent_md` and `memory_md`, and a single project's details return them (the project list does not); `PATCH /api/v1/chat/sessions/{session_id}` accepts `memory_md` and session details return it. No database change.

### ChatUI voice input / ChatUI 语音输入

- ChatUI 输入框的两个语音按钮合成一个：点发送按钮旁的麦克风直接「转成文字」，旁边的 ˄ 打开菜单，可选「转成文字」或「发送语音」。没有语音转文字模型时，点麦克风会打开菜单，「转成文字」一行写明原因并可直接去配置。录音时同一位置变成取消按钮，也可以按 Esc 取消；在聊天页任何位置按住 Ctrl+B 约半秒即开始录音、松开发送（以前要先点一下输入框），小箭头的提示里写明了这个快捷键（macOS 上是 Control+B）。
- The two ChatUI voice buttons become one: the mic next to send starts **Dictate text** right away, and the ˄ beside it opens a menu with **Dictate text** and **Send audio**. Without a speech-to-text model, the mic opens that menu, where **Dictate text** says why and links to the settings. While recording, the same spot cancels, and so does Esc; holding Ctrl+B for about half a second now records anywhere on the chat page, not only in the input box, and the caret's tooltip mentions it (Control+B on macOS).
