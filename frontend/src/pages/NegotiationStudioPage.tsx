import type { NegotiationSessionDTO } from '../api/types'

// TODO(Member C): 在 /negotiations 下 GET /match/{lost_item_id}，POST /start、/{session_id}/respond 和 /{session_id}/confirm-handover。
export default function NegotiationStudioPage({ session }: { session?: NegotiationSessionDTO }) {
  return (
    <>
      <h2>协商工作台</h2>
      <p>{session ? `当前会话：${session.state}` : '候选匹配、认领核验、协商时间线和交接确认待接入。'}</p>
    </>
  )
}
