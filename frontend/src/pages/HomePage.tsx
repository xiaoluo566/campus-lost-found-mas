import type { StatsOverviewDTO } from '../api/types'
import { ApiFeedback, useResource } from '../components/apiState'

const rate = new Intl.NumberFormat('zh-CN', { style: 'percent', maximumFractionDigits: 1 })

export default function HomePage() {
  const stats = useResource<StatsOverviewDTO>('/stats/overview')
  const values = stats.data && [
    ['物品总数', stats.data.total_items], ['待处理失物', stats.data.open_lost],
    ['待处理招领', stats.data.open_found], ['协商会话', stats.data.total_negotiations],
    ['已批准或完成', stats.data.approved_or_completed], ['找回率', rate.format(stats.data.recovery_rate)],
    ['平均议价轮次', stats.data.avg_bargain_rounds.toFixed(1)],
  ]
  return (
    <section className="page-stack" aria-label="系统概览">
      <h2>系统概览</h2>
      <p>查看校园失物招领与协商进度。智能体分工和校园地标列在页面下方。</p>
      <ApiFeedback loading={stats.loading} error={stats.error} onRetry={stats.refresh} />
      {values && <dl className="stats-grid">
        {values.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      </dl>}
    </section>
  )
}
