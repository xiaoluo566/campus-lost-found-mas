import { expect, test, type Page, type Route } from '@playwright/test'
import type { ItemCreateRequest, ItemPublicDTO, NotificationDTO } from '../src/api/types'

const now = '2026-12-24T10:00:00+08:00'
const student = { id: 1, student_no: 'S001', role: 'student', username: '测试学生', email: 'student@example.test', reputation_score: 0, created_at: now }
const admin = { ...student, role: 'admin', username: '测试管理员' }
const unimplemented = '后端接口尚未开放，暂时无法使用此功能。'
const sampleItem: ItemPublicDTO = {
  id: 14, owner_id: 8, item_type: 'lost', title: '外部账号物品', category: 'card', campus_zone: 'library', event_time: now,
  public_summary: '仅公开摘要。', color: '', brand: '', estimated_value: 0, tags: [], image_url: null, finder_preferences: null,
  status: 'open', private_feature_count: 0, created_at: now, updated_at: now,
}

function json(route: Route, data: unknown, status = 200, code = 0, message = 'ok') {
  return route.fulfill({ status, json: { code, message, data } })
}

async function mock(page: Page, role: 'student' | 'admin', business: (route: Route, url: URL) => Promise<void>) {
  const user = role === 'student' ? student : admin
  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url())
    switch (url.pathname) {
      case '/api/v1/health': return json(route, { status: 'healthy', database: 'ok', llm_mode: 'offline_heuristic', version: 'test' })
      case '/api/v1/agents/registry': return json(route, { agents: [], llm_mode: 'offline_heuristic', campus_zones: [
        { code: 'library', name: '图书馆', x: 0, y: 0, safe_handover_weight: 1 },
      ] })
      case '/api/v1/auth/login': return json(route, { user, token_type: 'bearer', access_token: 'mock-token' })
      case '/api/v1/auth/me': return json(route, user)
      case '/api/v1/stats/overview': return json(route, {
        total_items: 11, open_lost: 4, open_found: 5, total_negotiations: 4, approved_or_completed: 3, recovery_rate: 0.75, avg_bargain_rounds: 2.1,
      })
      default: return business(route, url)
    }
  })
  await page.goto('/')
  await page.getByLabel('邮箱或学号').fill(user.email)
  await page.getByLabel('密码', { exact: true }).fill('Test1234!')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByRole('button', { name: '退出登录' })).toBeVisible()
}

test('物品：筛选分页、权限、私有特征发布、编辑、图片和关闭', async ({ page }) => {
  let ownItem: ItemPublicDTO | undefined
  await mock(page, 'student', async (route, url) => {
    const method = route.request().method()
    switch (`${method} ${url.pathname}`) {
      case 'GET /api/v1/items': {
        const pageNumber = Number(url.searchParams.get('page'))
        const keyword = url.searchParams.get('keyword')
        return json(route, { items: ownItem ? [ownItem] : pageNumber === 1 ? [sampleItem] : [], total: keyword ? 21 : 1, page: pageNumber, page_size: 20 })
      }
      case 'GET /api/v1/items/14': return json(route, sampleItem)
      case 'GET /api/v1/items/15': return json(route, ownItem)
      case 'POST /api/v1/items': {
        const draft = route.request().postDataJSON() as ItemCreateRequest
        expect(draft.private_features).toEqual([{ feature_key: 'sticker', prompt_hint: '盒背图案', expected_answer: '测试私密答案' }])
        expect(draft.finder_preferences?.preferred_zones).toEqual(['library'])
        const { title, item_type, category, campus_zone, event_time, public_summary } = draft
        ownItem = { ...sampleItem, id: 15, owner_id: student.id, title, item_type, category, campus_zone, event_time, public_summary, private_feature_count: 1 }
        return json(route, ownItem, 201)
      }
      case 'PATCH /api/v1/items/15': {
        const draft = route.request().postDataJSON()
        expect(draft).not.toHaveProperty('private_features')
        expect(draft).not.toHaveProperty('item_type')
        ownItem = { ...ownItem!, title: draft.title }
        return json(route, ownItem)
      }
      case 'POST /api/v1/items/15/image': {
        expect(route.request().headers()['content-type']).toMatch(/multipart\/form-data; boundary=/)
        expect(route.request().postDataBuffer()?.toString()).toContain('name="file"; filename="demo.png"')
        return json(route, { item_id: 15, image_url: '/uploads/demo.png' })
      }
      case 'DELETE /api/v1/items/15':
        ownItem = undefined
        return json(route, { deleted_item_id: 15, status: 'closed' })
      default: return json(route, null, 404, 40401, '没有测试数据')
    }
  })
  await page.getByRole('button', { name: '失物招领', exact: true }).click()
  await page.getByRole('button', { name: '查看外部账号物品详情' }).click()
  const details = page.getByRole('region', { name: '物品详情' })
  await expect(details.getByText('仅公开摘要。')).toBeVisible()
  await expect(details.getByRole('button', { name: '编辑物品' })).toHaveCount(0)
  await page.getByLabel('关键词').fill('物品')
  await page.getByRole('button', { name: '查询', exact: true }).click()
  await expect(page.getByText('第 1 / 2 页')).toBeVisible()
  await page.getByRole('button', { name: '下一页' }).click()
  await expect(page.getByText('第 2 / 2 页')).toBeVisible()
  await page.getByRole('button', { name: '发布信息' }).click()
  const form = page.getByRole('group', { name: '发布失物或招领' })
  await form.getByLabel('记录类型').selectOption('found')
  await form.getByLabel('物品类别').selectOption('electronics')
  await form.getByLabel('发生地点').selectOption('library')
  await form.getByLabel('发生时间').fill('2026-12-24T12:00')
  await form.getByLabel('物品标题').fill('耳机招领测试')
  await form.getByLabel('公开描述').fill('灰色耳机，仅展示公开描述。')
  await form.getByLabel('交接地点（可多选）').selectOption('library')
  await form.getByRole('button', { name: '添加核验特征' }).click()
  await form.getByLabel('特征标识 1').fill('sticker')
  await form.getByLabel('核验提示 1').fill('盒背图案')
  await form.getByLabel('正确答案 1').fill('测试私密答案')
  await form.getByRole('button', { name: '发布物品' }).click()
  await expect(details.getByRole('heading', { name: /耳机招领测试/ })).toBeVisible()
  await expect(details).not.toContainText('测试私密答案')
  await details.getByRole('button', { name: '编辑物品' }).click()
  await details.getByLabel('物品标题').fill('修正耳机标题')
  await details.getByRole('button', { name: '保存修改' }).click()
  await expect(details.getByRole('heading', { name: /修正耳机标题/ })).toBeVisible()
  await details.getByLabel(/实物图片/).setInputFiles({ name: 'demo.png', mimeType: 'image/png', buffer: Buffer.from('mock') })
  await details.getByRole('button', { name: '上传图片' }).click()
  await expect(page.getByText('图片已上传。')).toBeVisible()
  await details.getByRole('button', { name: '关闭记录' }).click()
  await details.getByRole('button', { name: '确认关闭' }).click()
  await expect(page.getByText('物品 #15 已关闭。')).toBeVisible()
})

test('通知：按未读筛选、标记已读与会话过期', async ({ page }) => {
  let expired = false
  let notification: NotificationDTO = {
    id: 10, user_id: 1, negotiation_id: 17, category: 'handover', title: '请确认交接', body: '请在指定地点交接。', is_read: false, created_at: now,
  }
  await mock(page, 'student', (route, url) => {
    expect(route.request().headers().authorization).toBe('Bearer mock-token')
    if (expired) return json(route, null, 401, 40101, '登录已失效')
    if (url.pathname.endsWith('/10/read') && route.request().method() === 'PATCH') {
      notification = { ...notification, is_read: true }
      return json(route, notification)
    }
    return json(route, { items: notification.is_read && url.searchParams.get('unread_only') === 'true' ? [] : [notification], unread_count: notification.is_read ? 0 : 1 })
  })
  await expect(page.getByRole('button', { name: '管理员复核' })).toHaveCount(0)
  await page.getByRole('button', { name: '通知', exact: true }).click()
  await expect(page.getByText('未读 1 条')).toBeVisible()
  await page.getByLabel('仅看未读').check()
  await page.getByRole('button', { name: '标记已读' }).click()
  await expect(page.getByText('没有未读通知。')).toBeVisible()
  expired = true
  await page.getByRole('button', { name: '刷新通知' }).click()
  await expect(page.getByText('登录已失效，请重新登录。')).toBeVisible()
})

test('首页统计和管理员批准：核对统计格式与复核请求', async ({ page }) => {
  let decided = false
  const escalation = { id: 17, lost_item_id: 14, found_item_id: 15, verification_score: 1, risk_score: 0.65, updated_at: now, decision_reason: '高价值物品需要人工复核' }
  await mock(page, 'admin', (route, url) => {
    expect(route.request().headers().authorization).toBe('Bearer mock-token')
    if (url.pathname.endsWith('/17/decide')) {
      expect(route.request().method()).toBe('POST')
      expect(route.request().postDataJSON()).toEqual({ decision: 'approve', note: '实物已核对', handover_plan: { meeting_point: 'library', time_slot: '2026-12-25 10:00-11:00' } })
      decided = true
      return json(route, { ...escalation, admin_decision: 'approve' })
    }
    return json(route, decided ? [] : [escalation])
  })
  await expect(page.getByText('75%', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '管理员复核', exact: true }).click()
  await page.getByRole('button', { name: '处理该会话' }).click()
  await page.getByLabel('说明（可选）').fill('实物已核对')
  await page.getByLabel('无有效方案时，指定交接地点和时段').check()
  await page.getByRole('combobox', { name: /交接地点/ }).selectOption('library')
  await page.getByLabel('交接日期').fill('2026-12-25')
  await page.getByLabel('开始时间').fill('10:00')
  await page.getByLabel('结束时间').fill('09:00')
  await page.getByRole('button', { name: '提交复核' }).click()
  await expect(page.getByRole('alert')).toHaveText('交接结束时间必须晚于开始时间。')
  await page.getByLabel('结束时间').fill('11:00')
  await page.getByRole('button', { name: '提交复核' }).click()
  await expect(page.getByText('会话 #17 已批准。')).toBeVisible()
  await expect(page.getByText('当前没有待复核会话。')).toBeVisible()
})

test('未接通的 B 接口显示 501 提示，而不是空数据', async ({ page }) => {
  await mock(page, 'admin', (route) => json(route, null, 501, 50100, '计划中'))
  await page.route('**/api/v1/stats/overview', route => json(route, null, 501, 50100, '计划中'))
  for (const label of ['失物招领', '通知', '管理员复核', '首页']) {
    await page.getByRole('navigation').getByRole('button', { name: label, exact: true }).click()
    await expect(page.getByText(unimplemented)).toBeVisible()
  }
  await expect(page.getByRole('button', { name: '退出登录' })).toBeVisible()
})
