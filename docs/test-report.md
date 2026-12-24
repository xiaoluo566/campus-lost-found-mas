# C 前端与集成测试报告

## 验收结果

| 范围 | 方式 | 结果 |
| --- | --- | --- |
| 前端类型检查与生产构建 | `npm run build` | 通过 |
| 物品、通知、首页统计、管理员复核 | Chrome + Playwright，模拟冻结的 API 契约 | 4 条通过 |
| 注册登录与双账号交接 | Chrome + Playwright，真实 FastAPI 与独立 SQLite 演示库 | 2 条通过 |
| 仓库现有后端测试 | Python 3.12，`python -m pytest -q -s` | 62 条通过，另有 12 子用例通过；1 条 TestClient 依赖弃用警告 |

## 黑盒覆盖

| 用例 | 验收点 | 边界 |
| --- | --- | --- |
| C-01 | 物品查询与分页、第三方记录不可编辑、招领发布、普通编辑不覆盖核验特征、图片 multipart 上传、关闭记录 | 模拟 B API；未验证真实存储、图片回显和服务端鉴权 |
| C-02 | 未读筛选、标记已读、会话过期后要求重新登录、学生看不到复核入口 | 模拟 B API；未验证真实通知事件 |
| C-03 | 首页找回率、复核时段校验、管理员批准后移出待办 | 模拟 B API；未验证审计记录或真实会话回写 |
| C-04 | 四组未实现的接口返回 `501` 时提示暂不可用，不显示虚假空结果 | 模拟 B API |
| C-05 | 新用户注册、登录、刷新恢复登录、退出 | 真实 A API |
| C-06 | Alice 匹配校园卡、显示五维得分、作答前页面不暴露标准答案、提交核验与查看协商时间线、Alice/Bob 分别确认交接、双方看到完成状态 | 真实 A API，未依赖 B 的占位接口 |

本次后端基准：Top-1 匹配准确率 95%（19/20），合法认领批准率 100%（20/20），冒领未获批准率 100%（20/20，其中 16 条直接拒绝、3 条补充证据、1 条升级复核）。离线核验协商中位耗时 22.286 ms（发起 + 作答，40 样本），平均议价 0.600 轮。

## 复现步骤（Windows PowerShell）

只跑模拟用例无需启动后端。真实用例需要使用新的演示库，因为双账号确认会关闭该演示物品；不要在日常库或生产库上运行。

后端终端（安装 `backend/requirements.txt` 后，使用 Python 3.12 及以上）：

```powershell
cd backend
$env:APP_ENV = 'development'
$env:LLM_ENABLED = 'false'
$env:DATABASE_URL = "sqlite:///./data/member-c-e2e-$([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()).db"
python ../scripts/seed_demo.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

前端终端：

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5174
```

测试终端：

```powershell
cd frontend
$env:E2E_EXTERNAL = '1'
$env:E2E_CHANNEL = 'chrome' # 使用已安装的 Chrome；若使用 Playwright Chromium，改为安装浏览器并省略此变量
$env:E2E_LIVE = '1'        # 不设置则只跑模拟用例
npm run test:e2e
```

## 待联调

当前 `/items`、`/notifications`、`/stats/overview`、`/admin/escalations` 仍有 `501` 占位。B 完成后需验证浏览器发布 → 匹配 → 协商 → 复核或交接的完整流程，并补跑图片回显、通知派发、权限隔离、审计和统计更新。模拟用例通过不代表这些后端功能已验收。
