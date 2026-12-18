import type { NotificationListDTO } from '../api/types'

// TODO(Member C): 携带 token 调用 GET /notifications 和 PATCH /notifications/{notification_id}/read。
export default function NotificationsPage({ notifications }: { notifications?: NotificationListDTO }) {
  return (
    <>
      <h2>站内通知</h2>
      <p>{notifications ? `未读通知：${notifications.unread_count}` : '通知列表与已读标记待接入。'}</p>
    </>
  )
}
