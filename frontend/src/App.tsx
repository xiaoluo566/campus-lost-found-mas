import { useEffect, useState } from 'react'
import { apiRequest } from './api/client'
import type { AgentRegistryDTO, HealthDTO } from './api/types'
import HomePage from './pages/HomePage'
import ItemsPage from './pages/ItemsPage'
import NegotiationStudioPage from './pages/NegotiationStudioPage'
import NotificationsPage from './pages/NotificationsPage'
import AdminEscalationsPage from './pages/AdminEscalationsPage'

const pages = {
  首页: HomePage,
  失物招领: ItemsPage,
  协商工作台: NegotiationStudioPage,
  通知: NotificationsPage,
  管理员复核: AdminEscalationsPage,
}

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
  const [active, setActive] = useState<keyof typeof pages>('首页')
  const Page = pages[active]
  const health = useEndpoint<HealthDTO>('/health')
  const registry = useEndpoint<AgentRegistryDTO>('/agents/registry')
  const mode = health.data?.llm_mode ?? registry.data?.llm_mode

  return (
    <main>
      <header>
        <h1>校园失物招领多智能体协商系统</h1>
        <div role="status">
          <strong className={health.error ? 'error' : ''}>
            {health.error ? '后端连接失败' : health.data ? '后端已连接' : '正在连接后端…'}
          </strong>
          <span>LLM 模式　{mode ?? '待确认'}</span>
        </div>
      </header>
      <nav aria-label="系统页面">
        {(Object.keys(pages) as (keyof typeof pages)[]).map(label => (
          <button key={label} aria-pressed={active === label} onClick={() => setActive(label)}>
            {label}
          </button>
        ))}
      </nav>
      <section className="page"><Page /></section>
      {registry.data ? <Registry {...registry.data} /> : (
        <p role="status">{registry.error ? `注册信息加载失败：${registry.error}` : '正在读取智能体与地标…'}</p>
      )}
    </main>
  )
}
