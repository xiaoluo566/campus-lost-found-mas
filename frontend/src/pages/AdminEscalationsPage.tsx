import type { NegotiationSessionDTO } from '../api/types'

// TODO(Member C): 仅管理员调用 GET /admin/escalations 与 POST /admin/escalations/{session_id}/decide。
export default function AdminEscalationsPage({ sessions }: { sessions?: NegotiationSessionDTO[] }) {
  return (
    <>
      <h2>管理员复核</h2>
      <p>{sessions ? `待复核会话：${sessions.length}` : '待复核会话列表与人工裁决待接入。'}</p>
    </>
  )
}
