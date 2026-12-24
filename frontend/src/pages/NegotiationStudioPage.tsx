import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, apiRequest } from '../api/client'
import type {
  CampusZoneDTO, DemoItemsDTO, MatchResultDTO, NegotiationSessionDTO, StartRequest, UserDTO,
} from '../api/types'
import NegotiationDetails, { percent, ScoreBreakdown, stateLabel } from '../components/NegotiationDetails'

const NO_ZONES: CampusZoneDTO[] = []
const EXPIRED_NOTICE = '登录已失效，请重新登录。'

interface StudioProps {
  token: string
  user: UserDTO
  zones?: CampusZoneDTO[]
  onExpired: (message: string) => void
}

export default function NegotiationStudioPage({ token, user, zones = NO_ZONES, onExpired }: StudioProps) {
  const [lostItems, setLostItems] = useState<DemoItemsDTO['lost_items']>([])
  const [sessions, setSessions] = useState<NegotiationSessionDTO[]>([])
  const [selected, setSelected] = useState<NegotiationSessionDTO | null>(null)
  const [match, setMatch] = useState<MatchResultDTO | null>(null)
  const [lostId, setLostId] = useState('')
  const [loading, setLoading] = useState(true)
  const [reload, setReload] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const activeRequest = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    void Promise.all([
      apiRequest<DemoItemsDTO>('/negotiations/demo-items', { signal }),
      apiRequest<NegotiationSessionDTO[]>('/negotiations/list', { token, signal }),
    ]).then(([items, records]) => {
      if (signal.aborted) return
      setLostItems(items.lost_items)
      setSessions(records)
      setSelected(current => current ? records.find(record => record.id === current.id) ?? null : null)
    }, (error: unknown) => {
      if (signal.aborted) return
      if (error instanceof ApiError && error.status === 401) onExpired(EXPIRED_NOTICE)
      else setLoadError(error instanceof Error ? error.message : '工作台加载失败，请重试。')
    }).finally(() => {
      if (!signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [token, onExpired, reload])

  useEffect(() => () => activeRequest.current?.abort(), [])

  const openLostItems = lostItems.filter(item => item.status === 'open' && (item.owner_id === user.id || user.role === 'admin'))
  const selectedLostId = openLostItems.some(item => String(item.id) === lostId) ? lostId : ''
  const blocked = loading || busy

  async function request<T>(path: string, apply: (result: T) => void, body?: unknown) {
    if (activeRequest.current || loading) return
    const controller = new AbortController()
    activeRequest.current = controller
    setBusy(true)
    setActionError('')
    try {
      const result = await apiRequest<T>(`/negotiations${path}`, {
        token, signal: controller.signal, method: body === undefined ? 'GET' : 'POST', body,
      })
      if (!controller.signal.aborted) apply(result)
    } catch (error) {
      if (controller.signal.aborted) return
      if (error instanceof ApiError && error.status === 401) onExpired(EXPIRED_NOTICE)
      else setActionError(error instanceof Error ? error.message : '操作失败，请重试。')
    } finally {
      activeRequest.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  function updateSession(record: NegotiationSessionDTO) {
    setSelected(record)
    setSessions(current => current.some(session => session.id === record.id)
      ? current.map(session => session.id === record.id ? record : session)
      : [record, ...current])
  }

  function findMatches(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedLostId) return
    setMatch(null)
    void request<MatchResultDTO>(`/match/${selectedLostId}`, setMatch)
  }

  function start(lostItemId: number, foundItemId: number) {
    const body: StartRequest = { lost_item_id: lostItemId, found_item_id: foundItemId }
    void request<NegotiationSessionDTO>('/start', record => {
      updateSession(record)
      setLostItems(current => current.filter(item => item.id !== record.lost_item_id))
      setMatch(null)
      setLostId('')
    }, body)
  }

  return <>
    <div className="space-row">
      <h2>协商工作台</h2>
      <button type="button" className="secondary" disabled={blocked} onClick={() => {
        setLoadError('')
        setActionError('')
        setLoading(true)
        setMatch(null)
        setReload(current => current + 1)
      }}>刷新工作台</button>
    </div>
    <p>查找候选招领物品，了解智能体如何核验、议价并给出交接方案。</p>
    {blocked && <p className="activity" role="status">{loading ? '正在加载工作台…' : '正在处理请求…'}</p>}
    {loadError && <p className="error" role="alert">工作台加载失败：{loadError}</p>}
    {actionError && <p className="error" role="alert">操作失败：{actionError}</p>}
    <div className="studio-grid">
      <section className="studio-section" aria-labelledby="matches-heading">
        <h3 id="matches-heading">查找匹配</h3>
        {openLostItems.length > 0 ? (
          <form className="form-stack" onSubmit={findMatches}>
            <label>待匹配失物
              <select value={selectedLostId} onChange={event => {
                setLostId(event.target.value)
                setMatch(null)
                setActionError('')
              }} disabled={blocked} required>
                <option value="">选择一件失物</option>
                {openLostItems.map(item => <option key={item.id} value={item.id}>{item.title} · #{item.id}</option>)}
              </select>
            </label>
            <button className="primary" disabled={!selectedLostId || blocked}>查找候选</button>
          </form>
        ) : !loading && !loadError && <p>没有可匹配的失物。请使用已发布失物的账号，或刷新查看最新状态。</p>}
        {match && <section aria-label="匹配候选">
          <h4>{match.lost_item.title} · {match.candidates.length} 个候选</h4>
          {match.candidates.length === 0 && <p>暂未找到相关招领物品。</p>}
          <div className="candidate-list">
            {match.candidates.map(candidate => (
              <article className="candidate" key={candidate.found_item.id}>
                <div className="space-row"><h5>{candidate.found_item.title}</h5><strong>{percent(candidate.total_score)}</strong></div>
                <p>{candidate.explanation}</p>
                <ScoreBreakdown breakdown={candidate.breakdown} />
                <button type="button" className="secondary" disabled={blocked}
                  onClick={() => start(match.lost_item.id, candidate.found_item.id)}>发起认领</button>
              </article>
            ))}
          </div>
        </section>}
      </section>
      <section className="studio-section" aria-labelledby="sessions-heading">
        <h3 id="sessions-heading">{user.role === 'admin' ? '协商会话' : '我的会话'}</h3>
        {sessions.length === 0 && !loading && !loadError && <p>当前没有会话。</p>}
        <ul className="session-list">
          {sessions.map(session => (
            <li key={session.id}>
              <button type="button" disabled={blocked} aria-pressed={session.id === selected?.id}
                onClick={() => void request<NegotiationSessionDTO>(`/${session.id}`, updateSession)}>
                #{session.id} · {stateLabel[session.state]}
              </button>
            </li>
          ))}
        </ul>
      </section>
    </div>
    {selected && <NegotiationDetails session={selected} user={user} zones={zones} busy={blocked}
      onRespond={body => void request<NegotiationSessionDTO>(`/${selected.id}/respond`, updateSession, body)}
      onConfirm={() => void request<NegotiationSessionDTO>(`/${selected.id}/confirm-handover`, updateSession, {})} />}
  </>
}
