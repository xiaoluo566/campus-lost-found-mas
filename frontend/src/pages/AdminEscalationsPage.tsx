import { useState, type FormEvent } from 'react'
import type { AdminDecision, AdminDecisionRequest, CampusZoneDTO, NegotiationSessionDTO } from '../api/types'
import { ApiFeedback, formatDateTime, useApiAction, useResource } from '../components/apiState'
import { percent } from '../components/NegotiationDetails'

function ReviewForm({ zones, pending, onDecide }: {
  zones: CampusZoneDTO[]; pending: boolean; onDecide: (body: AdminDecisionRequest) => void
}) {
  const [decision, setDecision] = useState<AdminDecision>('approve')
  const [overridePlan, setOverridePlan] = useState(false)
  const [error, setError] = useState('')
  const customPlan = decision === 'approve' && overridePlan && zones.length > 0

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const note = String(fields.get('note') ?? '').trim()
    const body: AdminDecisionRequest = { decision, note }
    if (customPlan) {
      const start = String(fields.get('start') ?? '')
      const end = String(fields.get('end') ?? '')
      if (end <= start) {
        setError('交接结束时间必须晚于开始时间。')
        return
      }
      body.handover_plan = {
        meeting_point: String(fields.get('meeting_point') ?? ''),
        time_slot: `${fields.get('day')} ${start}-${end}`,
      }
    }
    setError('')
    onDecide(body)
  }

  return <form className="form-stack" onSubmit={submit}>
    <fieldset className="form-stack" disabled={pending}>
      <legend>提交复核决定</legend>
      <label>复核结论<select value={decision} onChange={event => {
        setDecision(event.target.value === 'approve' ? 'approve' : 'reject')
        setError('')
      }}><option value="approve">批准</option><option value="reject">驳回</option></select></label>
      <label>说明（可选）<textarea name="note" rows={2} maxLength={500} placeholder="请勿填写核验答案等私密信息" /></label>
      {decision === 'approve' && zones.length > 0 && <label className="check-label">
        <input type="checkbox" checked={overridePlan} onChange={event => { setOverridePlan(event.target.checked); setError('') }} />
        无有效方案时，指定交接地点和时段
      </label>}
      {customPlan && <>
        <label>交接地点<select name="meeting_point" required>
          <option value="">选择校园地标</option>
          {zones.map(zone => <option key={zone.code} value={zone.code}>{zone.name}</option>)}
        </select></label>
        <div className="form-grid">
          <label>交接日期<input type="date" name="day" required /></label>
          <label>开始时间<input type="time" name="start" required /></label>
          <label>结束时间<input type="time" name="end" required /></label>
        </div>
      </>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary">{pending ? '提交中…' : '提交复核'}</button>
    </fieldset>
  </form>
}

export default function AdminEscalationsPage({ token, zones, onExpired }: {
  token: string; zones: CampusZoneDTO[]; onExpired: (message: string) => void
}) {
  const sessions = useResource<NegotiationSessionDTO[]>('/admin/escalations', token, onExpired)
  const action = useApiAction(token, onExpired)
  const [selected, setSelected] = useState<number>()
  const [notice, setNotice] = useState('')

  async function decide(id: number, body: AdminDecisionRequest) {
    setNotice('')
    const updated = await action.run<NegotiationSessionDTO>(`/admin/escalations/${id}/decide`, { method: 'POST', body })
    if (updated) {
      setNotice(`会话 #${id} 已${updated.admin_decision === 'approve' ? '批准' : '驳回'}。`)
      setSelected(undefined)
      sessions.refresh()
    }
  }

  return <section className="page-stack" aria-label="管理员复核">
    <div className="space-row"><h2>管理员复核</h2>
      <button type="button" className="secondary" disabled={sessions.loading || action.pending} onClick={sessions.refresh}>刷新队列</button>
    </div>
    <p>核查智能体升级的认领会话。审批结果由后端同步给会话双方。</p>
    <ApiFeedback loading={sessions.loading} error={sessions.error} onRetry={sessions.refresh} />
    <ApiFeedback error={action.error} />
    {notice && <p role="status">{notice}</p>}
    {sessions.data?.length === 0 && <p>当前没有待复核会话。</p>}
    <div className="record-list">{sessions.data?.map(session => <article className="page-stack" key={session.id}>
      <div className="space-row"><h3>会话 #{session.id}</h3><span className="badge">待复核</span></div>
      <p>失物 #{session.lost_item_id} · 招领 #{session.found_item_id} · {formatDateTime(session.updated_at)}</p>
      <p>核验 {percent(session.verification_score)} · 风险 {percent(session.risk_score)}</p>
      <p>{session.decision_reason || '未提供裁决理由。'}</p>
      <button type="button" className="secondary align-start" disabled={action.pending} aria-expanded={selected === session.id}
        onClick={() => { setSelected(selected === session.id ? undefined : session.id); action.clearError() }}>
        {selected === session.id ? '收起复核表单' : '处理该会话'}
      </button>
      {selected === session.id && <ReviewForm zones={zones} pending={action.pending} onDecide={body => void decide(session.id, body)} />}
    </article>)}</div>
  </section>
}
