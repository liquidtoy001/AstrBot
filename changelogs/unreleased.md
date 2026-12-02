# Unreleased

### ChatUI project instructions and memory / ChatUI 项目说明与记忆

- ChatUI 项目可以填写项目说明（agent.md），项目里的每个对话都会在系统提示中读到。Agent 可以用内置工具 `astr_memory_write` 维护记忆（memory.md）：项目里的对话共用项目记忆，不在项目里的对话各有对话记忆。记忆附在当前消息末尾、不写入历史，不影响提示缓存。只对 ChatUI 生效，其他平台的请求不变。项目对话框的「更多设置」和「编辑会话名称」对话框里可以查看和修改。项目接口新增 `agent_md`、`memory_md`，`PATCH /api/v1/chat/sessions/{session_id}` 新增 `memory_md`，会话详情返回 `memory_md`。不需要改数据库。
- ChatUI projects can have project instructions (agent.md) that every conversation in the project reads in its system prompt. The Agent keeps a memory (memory.md) with the built-in tool `astr_memory_write`: conversations in a project share the project memory, and a conversation outside any project has its own. The memory is attached to the current message, not saved to the history, and does not affect prompt caching. Only ChatUI is affected; requests on other platforms are unchanged. View and edit both under **More settings** in the project dialog and in the **Edit Session Name** dialog. The project API accepts and returns `agent_md` and `memory_md`; `PATCH /api/v1/chat/sessions/{session_id}` accepts `memory_md` and session details return it. No database change.
