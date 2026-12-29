import { expect, test, type Page } from '@playwright/test'

const studentPassword = process.env.DEMO_STUDENT_PASSWORD ?? 'Pass1234!'

async function login(page: Page, email: string, password: string) {
  await page.getByLabel('邮箱或学号').fill(email)
  await page.getByLabel('密码', { exact: true }).fill(password)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByRole('button', { name: '退出登录' })).toBeVisible()
}

test('真实服务：新学生注册、登录、恢复登录和退出', async ({ page }) => {
  const suffix = Date.now().toString()
  const email = `e2e-${suffix}@campus.edu.cn`
  await page.goto('/')
  await page.getByRole('button', { name: '创建账号' }).click()
  await page.getByLabel('学号', { exact: true }).fill(`TEST-${suffix}`)
  await page.getByLabel('邮箱', { exact: true }).fill(email)
  await page.getByLabel('用户名', { exact: true }).fill('浏览器验收账号')
  await page.getByLabel('密码', { exact: true }).fill(studentPassword)
  await page.getByRole('button', { name: '注册', exact: true }).click()
  await expect(page.getByText('账号已注册，请输入密码登录。')).toBeVisible()
  await expect(page.getByLabel('邮箱或学号')).toHaveValue(email)
  await login(page, email, studentPassword)
  await page.reload()
  await expect(page.getByRole('button', { name: '退出登录' })).toBeVisible()
  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page.getByRole('heading', { name: '登录校园账号' })).toBeVisible()
})

test('真实服务：两个账号完成匹配、作答与双方交接', async ({ page, browser, baseURL }) => {
  await page.goto('/')
  await login(page, 'alice@campus.edu.cn', studentPassword)
  await page.getByRole('button', { name: '协商工作台', exact: true }).click()
  const lost = page.getByLabel('待匹配失物')
  const option = lost.getByRole('option', { name: /蓝色卡套校园卡/ })
  await expect(option, '使用新的 SQLite 数据库重新运行 seed_demo.py').toHaveCount(1)
  await lost.selectOption(await option.getAttribute('value') ?? '')
  await page.getByRole('button', { name: '查找候选' }).click()
  const candidate = page.getByRole('article').filter({ has: page.getByRole('heading', { name: /蓝色卡套校园卡/ }) })
  await expect(candidate.locator('meter')).toHaveCount(5)
  await candidate.getByRole('button', { name: '发起认领' }).click()
  const detail = page.getByRole('region', { name: /^会话 #/ })
  await expect(detail.getByText('待核验', { exact: true })).toBeVisible()
  await expect(detail).not.toContainText('星空书签')
  await expect(detail).not.toContainText('黄色格纹挂绳')
  const sessionName = await detail.getByRole('heading', { name: /^会话 #/ }).innerText()
  const sessionId = sessionName.split('#')[1]
  await detail.getByLabel(/内部附带物/).fill('星空书签')
  await detail.getByLabel(/附带了哪些配件/).fill('黄色格纹挂绳')
  await detail.getByLabel('首选交接地点（可选）').selectOption('canteen_1')
  await detail.getByRole('button', { name: '提交回答' }).click()
  await expect(detail.getByText('已批准 · 待交接')).toBeVisible()
  await expect(detail.getByRole('region', { name: '智能体协商时间线' }).getByRole('listitem')).not.toHaveCount(0)
  await detail.getByRole('button', { name: '确认已完成交接' }).click()
  await expect(detail.getByText('失主已确认 · 拾得者未确认')).toBeVisible()

  const finderContext = await browser.newContext({ baseURL })
  try {
    const finder = await finderContext.newPage()
    await finder.goto('/')
    await login(finder, 'bob@campus.edu.cn', studentPassword)
    await finder.getByRole('button', { name: '协商工作台', exact: true }).click()
    await finder.getByRole('button', { name: `#${sessionId} · 已批准 · 待交接`, exact: true }).click()
    await finder.getByRole('button', { name: '确认已完成交接' }).click()
    await expect(finder.getByRole('region', { name: sessionName }).getByText('已完成交接', { exact: true })).toBeVisible()
    await expect(finder.getByText('失主已确认 · 拾得者已确认')).toBeVisible()
  } finally {
    await finderContext.close()
  }
  await page.getByRole('button', { name: '刷新工作台' }).click()
  await expect(detail.getByText('已完成交接', { exact: true })).toBeVisible()
})
