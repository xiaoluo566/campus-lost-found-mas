import { useState } from 'react'
import type { NotificationDTO, NotificationListDTO } from '../api/types'
import { ApiFeedback, formatDateTime, useApiAction, useResource } from '../components/apiState'

const categories: Record<NotificationDTO['category'], string> = {
  match_found: '匹配提醒', negotiation_update: '协商进度', escalation: '人工复核', handover: '交接提醒',
}

export default function NotificationsPage({ token, onExpired }: { token: string; onExpired: (message: string) => void }) {
  const [unreadOnly, setUnreadOnly] = useState(false)
  const notifications = useResource<NotificationListDTO>(`/notifications?unread_only=${unreadOnly}`, token, onExpired)
  const action = useApiAction(token, onExpired)

  async function markRead(id: number) {
    const updated = await action.run<NotificationDTO>(`/notifications/${id}/read`, { method: 'PATCH' })
    if (updated) notifications.refresh()
  }

  return <section className="page-stack" aria-label="站内通知">
    <div className="space-row">
      <h2>站内通知</h2>
      <button type="button" className="secondary" onClick={notifications.refresh} disabled={action.pending || notifications.loading}>刷新通知</button>
    </div>
    <div className="control-row">
      <label className="check-label"><input type="checkbox" checked={unreadOnly} disabled={action.pending}
        onChange={event => { setUnreadOnly(event.target.checked); action.clearError() }} /> 仅看未读</label>
      {notifications.data && <strong role="status">未读 {notifications.data.unread_count} 条</strong>}
    </div>
    <ApiFeedback loading={notifications.loading} error={notifications.error} onRetry={notifications.refresh} />
    <ApiFeedback error={action.error} />
    {notifications.data?.items.length === 0 && <p>{unreadOnly ? '没有未读通知。' : '暂无通知。'}</p>}
    <div className="record-list">
      {notifications.data?.items.map(item => <article className="page-stack" key={item.id}>
        <div className="space-row"><h3>{item.title}</h3><span className="badge">{item.is_read ? '已读' : '未读'}</span></div>
        <p>{item.body}</p>
        <p>{categories[item.category]} · {formatDateTime(item.created_at)}{item.negotiation_id !== null && ` · 会话 #${item.negotiation_id}`}</p>
        {!item.is_read && <button type="button" className="secondary align-start" disabled={action.pending}
          onClick={() => void markRead(item.id)}>标记已读</button>}
      </article>)}
    </div>
  </section>
}
