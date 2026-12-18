import type { StatsOverviewDTO } from '../api/types'

// TODO(Member C): GET /stats/overview 接入首页统计。
export default function HomePage({ stats }: { stats?: StatsOverviewDTO }) {
  return (
    <>
      <h2>系统概览</h2>
      <p>{stats ? `统计物品：${stats.total_items}` : '下方可查看智能体分工与校园地标。物品和找回率统计待接入。'}</p>
    </>
  )
}
