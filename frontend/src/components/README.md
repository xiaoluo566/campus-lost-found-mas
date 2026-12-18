# Member C 公共组件建议

页面负责请求与状态管理，展示组件通过 props 接收 `../api/types` 中的 DTO。

| 建议组件 | 数据与职责 |
| --- | --- |
| MatchBreakdownCard | 接收 `MatchCandidateDTO`，展示总分、五维评分和匹配理由。 |
| AgentTimeline | 按轮次展示 `AgentMessageDTO[]` 的发送方、接收方、动作和摘要，避免直接展开原始 content。 |
| ChallengeForm | 根据 `ChallengePublicDTO[]` 收集回答，生成 `RespondRequest`，不在客户端保存标准答案。 |
| HandoverCard | 接收 `HandoverPlanDTO`，展示交接地点、时段和双方确认状态。 |
| ItemCard | 仅展示 `ItemPublicDTO` 的公开字段，通过地标 code 查找名称。 |

调用示例为 `apiRequest<NotificationListDTO>('/notifications', { token })`。
客户端已添加 `/api/v1` 前缀并返回解包后的数据。上传时将 FormData 作为 body 传入。
捕获 `ApiError` 后可按 code 区分登录失效、权限不足和接口待实现（50100）。
