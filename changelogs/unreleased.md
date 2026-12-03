# Unreleased

- QQ Official: `At(qq="all")` now sends an `@everyone` mention instead of being silently discarded.

### ChatUI sub-agents / ChatUI 子代理

- 派出子代理的回复下方为每个子代理显示一个带星标的小标签（每个子代理一种颜色），写明模型和当前状态（排队中、正在处理、已完成、已停止、未完成）；点击标签查看状态、步数、运行时间、Agent 配置、模型、任务和结果。只有对话里出现过子代理时才会请求，子代理运行期间每 2 秒刷新。
- A reply that started sub-agents shows one star chip per sub-agent below it (one color per sub-agent) with its model and state (queued, working, done, stopped, not finished); select a chip to see its state, steps, run time, agent configuration, model, task, and result. ChatUI only asks for them once a conversation has started a sub-agent, and refreshes every 2 seconds while one runs.
- 新增接口 `GET /api/v1/chat/sessions/{session_id}/subagents`，只允许会话本人访问，返回当前对话的子代理（从新到旧）及服务器时间。
- Add `GET /api/v1/chat/sessions/{session_id}/subagents`, limited to the session's owner. It returns the current conversation's sub-agents, newest first, with the server time.
