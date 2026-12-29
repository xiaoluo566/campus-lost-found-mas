import { useEffect, useState, type ReactNode } from 'react'
import { apiRequest } from './api/client'
import type { AgentRegistryDTO, CampusZoneDTO, HealthDTO } from './api/types'
import AuthPanel from './components/AuthPanel'
import { useAuth } from './components/useAuth'
import HomePage from './pages/HomePage'
import ItemsPage from './pages/ItemsPage'
import NegotiationStudioPage from './pages/NegotiationStudioPage'
import NotificationsPage from './pages/NotificationsPage'
import AdminEscalationsPage from './pages/AdminEscalationsPage'

const navigation = ['首页', '失物招领', '协商工作台', '通知', '管理员复核'] as const
const NO_ZONES: CampusZoneDTO[] = []

function useEndpoint<T>(path: string) {
  const [state, setState] = useState<{ data?: T; error?: string }>({})
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    apiRequest<T>(path, { signal }).then(
      data => { if (!signal.aborted) setState({ data }) },
      error => { if (!signal.aborted) setState({ error: error.message }) },
    )
    return () => controller.abort()
  }, [path])
  return state
}

function Registry({ agents, campus_zones }: AgentRegistryDTO) {
  return (
    <section>
      <h2>已注册智能体 <small>{agents.length} 个</small></h2>
      <div className="cards">
        {agents.map(({ agent_id, role, capability }) => (
          <article key={agent_id}>
            <small>{role}</small>
            <h3>{agent_id}</h3>
            <p>{capability}</p>
          </article>
        ))}
      </div>
      <h2>校园地标 <small>{campus_zones.length} 处</small></h2>
      <ul>{campus_zones.map(zone => <li key={zone.code}>{zone.name}</li>)}</ul>
    </section>
  )
}

export default function App() {
  const [active, setActive] = useState<(typeof navigation)[number]>('首页')
  const auth = useAuth()
  const health = useEndpoint<HealthDTO>('/health')
  const registry = useEndpoint<AgentRegistryDTO>('/agents/registry')
  const mode = health.data?.llm_mode ?? registry.data?.llm_mode
  const zones = registry.data?.campus_zones ?? NO_ZONES
  const session = auth.session
  const isAdmin = session?.user.role === 'admin'
  const authentication = auth.checking ? <p role="status">正在验证登录…</p>
    : <AuthPanel onLogin={auth.signIn} notice={auth.notice} />
  let content: ReactNode
  switch (active) {
    case '首页':
      content = <><HomePage />{!session && authentication}</>
      break
    case '失物招领':
      content = <>
        {!session && auth.notice && <p role="status">{auth.notice}</p>}
        <ItemsPage key={session?.user.id ?? 'guest'} token={session?.token} user={session?.user}
          zones={zones} onExpired={auth.signOut} onLogin={() => setActive('首页')} />
      </>
      break
    case '协商工作台':
      content = session ? <NegotiationStudioPage key={session.user.id} {...session} zones={zones} onExpired={auth.signOut} />
        : <><h2>协商工作台</h2><p>请先登录校园账号。</p>{authentication}</>
      break
    case '通知':
      content = session ? <NotificationsPage key={session.user.id} token={session.token} onExpired={auth.signOut} />
        : <><h2>站内通知</h2><p>请先登录校园账号。</p>{authentication}</>
      break
    case '管理员复核':
      content = session && isAdmin ? <AdminEscalationsPage token={session.token} zones={zones} onExpired={auth.signOut} />
        : <><h2>管理员复核</h2>{session ? <p>仅管理员可以访问复核页面。</p> : authentication}</>
      break
  }

  return (
    <main>
      <header>
        <h1>校园失物招领多智能体协商系统</h1>
        <div className="control-row" role="status">
          <strong className={health.error ? 'error' : ''}>
            {health.error ? '后端连接失败' : health.data ? '后端已连接' : '正在连接后端…'}
          </strong>
          <span>运行模式：{mode === 'offline_heuristic' ? '离线规则' : mode === 'openai_compatible' ? '在线模型' : '待确认'}</span>
        </div>
        {auth.session && <div className="control-row">
          <span>{auth.session.user.username} · {isAdmin ? '管理员' : '学生'}</span>
          <button type="button" className="secondary" onClick={() => {
            setActive('首页')
            auth.signOut()
          }}>退出登录</button>
        </div>}
      </header>
      <nav aria-label="系统页面">
        {navigation.filter(label => label !== '管理员复核' || isAdmin).map(label => (
          <button key={label} aria-pressed={active === label} onClick={() => setActive(label)}>
            {label}
          </button>
        ))}
      </nav>
      <section className="page">{content}</section>
      {active === '首页' && (registry.data ? <Registry {...registry.data} /> : (
        <p role="status">{registry.error ? `注册信息加载失败：${registry.error}` : '正在读取智能体与地标…'}</p>
      ))}
    </main>
  )
}
