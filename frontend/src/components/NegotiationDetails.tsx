import { useState, type FormEvent } from 'react'
import type {
  AgentPerformative, CampusZoneDTO, MatchBreakdownDTO, NegotiationSessionDTO, NegotiationState,
  RespondRequest, UserDTO,
} from '../api/types'

export const stateLabel: Record<NegotiationState, string> = {
  INIT: '待发起', CHALLENGING: '待核验', BARGAINING: '议价中', ARBITRATING: '裁决中',
  APPROVED: '已批准 · 待交接', NEED_EVIDENCE: '待补充证据', REJECTED: '未通过',
  ESCALATED: '待管理员复核', COMPLETED: '已完成交接',
}

const actionLabel: Record<AgentPerformative, string> = {
  PROPOSE: '提出方案', CHALLENGE: '提出核验问题', RESPOND: '回应', COUNTER_PROPOSE: '调整方案',
  VERIFY: '核验', ACCEPT: '批准', REJECT: '拒绝', ESCALATE: '升级复核',
}

const scoreLabels: [keyof MatchBreakdownDTO, string][] = [
  ['category_score', '类别'], ['text_score', '文本'], ['spatial_score', '地点'],
  ['temporal_score', '时间'], ['attribute_score', '属性'],
]

const percentFormatter = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })
export const percent = (value: number) => percentFormatter.format(value)

export function ScoreBreakdown({ breakdown }: { breakdown: MatchBreakdownDTO }) {
  return <dl className="score-breakdown">
    {scoreLabels.map(([key, label]) => (
      <div className="score-row" key={key}>
        <dt>{label}</dt>
        <dd><meter min={0} max={1} value={breakdown[key]} aria-label={`${label}匹配分`} /> {percent(breakdown[key])}</dd>
      </div>
    ))}
  </dl>
}

type ChallengeFormProps = {
  session: NegotiationSessionDTO
  zones: CampusZoneDTO[]
  busy: boolean
  onRespond: (request: RespondRequest) => void
}

function ChallengeForm({ session, zones, busy, onRespond }: ChallengeFormProps) {
  const [error, setError] = useState('')
  const [hasTimePreference, setHasTimePreference] = useState(false)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const field = (name: string) => String(fields.get(name) ?? '').trim()
    const answers = session.challenges.map(({ id }) => ({ challenge_id: id, answer: field(`answer-${id}`) }))
    if (answers.some(({ answer }) => !answer)) {
      setError('请回答每一道核验问题。')
      return
    }
    const start = field('start')
    const end = field('end')
    if (hasTimePreference && start >= end) {
      setError('交接结束时间必须晚于开始时间。')
      return
    }
    const zone = field('zone')
    setError('')
    onRespond({
      answers,
      seeker_preferences: {
        preferred_zones: zone ? [zone] : [],
        preferred_slots: hasTimePreference ? [`${field('day')} ${start}-${end}`] : [],
      },
    })
  }

  return <form className="form-stack" onSubmit={submit}>
    <fieldset disabled={busy} className="form-stack">
      <legend>{session.state === 'NEED_EVIDENCE' ? '补充核验证据' : '回答核验问题'}</legend>
      <p>已提交 {session.evidence_attempt_count} / 3 次。请按物品实际特征作答。</p>
      {session.challenges.map(challenge => (
        <label key={challenge.id}>{challenge.question}
          <input name={`answer-${challenge.id}`} maxLength={512} autoComplete="off" required />
        </label>
      ))}
      {zones.length > 0 && <label>首选交接地点（可选）
        <select name="zone">
          <option value="">不指定，由智能体协商</option>
          {zones.map(zone => <option key={zone.code} value={zone.code}>{zone.name}</option>)}
        </select>
      </label>}
      <label className="check-label">
        <input type="checkbox" checked={hasTimePreference} onChange={event => setHasTimePreference(event.target.checked)} />
        指定交接时段
      </label>
      {hasTimePreference && <div className="form-grid">
        <label>交接日期<input type="date" name="day" required /></label>
        <label>开始时间<input type="time" name="start" required /></label>
        <label>结束时间<input type="time" name="end" required /></label>
      </div>}
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary">提交回答</button>
    </fieldset>
  </form>
}

export default function NegotiationDetails({ session, user, zones, busy, onRespond, onConfirm }:
  ChallengeFormProps & { user: UserDTO; onConfirm: () => void }) {
  const isSeeker = session.seeker_id === user.id
  const isFinder = session.finder_id === user.id
  const awaitingEvidence = session.state === 'CHALLENGING' || session.state === 'NEED_EVIDENCE'
  const plan = session.handover_plan
  const mayConfirm = session.state === 'APPROVED' && plan &&
    ((isSeeker && !plan.seeker_confirmed) || (isFinder && !plan.finder_confirmed))

  return <section className="studio-section" aria-labelledby="session-heading">
    <div className="space-row">
      <h3 id="session-heading">会话 #{session.id}</h3>
      <strong className="badge" role="status">{stateLabel[session.state]}</strong>
    </div>
    <p>失物 #{session.lost_item_id} · 招领 #{session.found_item_id} · 协商 {session.round_count} 轮</p>
    <dl className="summary-scores">
      <div><dt>匹配</dt><dd>{percent(session.match_score)}</dd></div>
      <div><dt>核验</dt><dd>{session.evidence_attempt_count > 0 ? percent(session.verification_score) : '待提交'}</dd></div>
      <div><dt>风险</dt><dd>{session.evidence_attempt_count > 0 ? percent(session.risk_score) : '待评估'}</dd></div>
    </dl>
    {session.decision_reason && <p><strong>裁决理由：</strong>{session.decision_reason}</p>}
    {session.admin_decision && <p><strong>复核结果：</strong>{session.admin_decision === 'approve' ? '批准' : '驳回'}{session.admin_note && ` · ${session.admin_note}`}</p>}
    {session.state === 'ESCALATED' && <p>正在等待管理员处理，当前不能确认交接。</p>}
    {awaitingEvidence && (isSeeker && session.challenges.length > 0 ? (
      <ChallengeForm key={`${session.id}:${session.evidence_attempt_count}`} session={session}
        zones={zones} busy={busy} onRespond={onRespond} />
    ) : <p>核验问题仅由认领人作答。可刷新查看进度。</p>)}
    {plan && <section className="handover-panel" aria-label="线下交接方案">
      <h4>线下交接方案</h4>
      <p>{zones.find(zone => zone.code === plan.meeting_point)?.name ?? plan.meeting_point} · {plan.time_slot}</p>
      <p>失主{plan.seeker_confirmed ? '已' : '未'}确认 · 拾得者{plan.finder_confirmed ? '已' : '未'}确认</p>
      {mayConfirm && <button type="button" className="primary" disabled={busy} onClick={onConfirm}>确认已完成交接</button>}
    </section>}
    <section aria-label="智能体协商时间线">
      <h4>智能体协商时间线</h4>
      {session.agent_messages.length === 0 ? <p>当前没有协商记录。</p> : (
        <ol className="agent-timeline">
          {[...session.agent_messages].sort((first, second) => first.round_no - second.round_no || first.id - second.id).map(message => (
            <li key={message.id}>
              <small>第 {message.round_no} 轮 · {actionLabel[message.performative]}</small>
              <div>{message.sender_agent} → {message.receiver_agent}</div>
              <p>{message.summary}</p>
            </li>
          ))}
        </ol>
      )}
    </section>
  </section>
}
