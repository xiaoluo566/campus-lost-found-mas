# 校园失物招领多智能体协商系统 (`campus-lost-found-mas`)

《软件工程》课程期末大作业（2025-2026-1 学期）工程仓库。系统设计采用**纯面向对象（OOP）分层架构**与**多智能体协商引擎（Multi-Agent Negotiation System）**，实现校园失物/招领发布、隐私特征保护下的多维混合匹配、交互式身份核验、多轮交接时空议价、优先级仲裁风险决策与一键容器化部署。

## 核心设计亮点

- **多智能体协作与博弈闭环（4 个 OOP Agent，覆盖纲要多智能体与多分支规则指标）**：
  - `MatcherAgent`（匹配智能体）：5 维可解释混合评分（类别 0.25 + 文本语义 0.30 + 校园空间网格 0.20 + 时间衰减 0.15 + 属性重叠 0.10）。
  - `FinderAgent`（拾得者代理）：基于隐含特征生成隐私保护核验挑战问题，并对认领回答进行模糊语义核验；同时读取拾得者偏好在交接议价中维护拾得者效用函数。
  - `SeekerAgent`（失主代理）：根据时间地点偏好在有限轮次（最多 4 轮）内执行 Rubinstein 让步策略，自动协商校园安全交接点与时段。
  - `ArbiterAgent`（仲裁智能体）：依据核验分、风险分 $R$、高价值门槛与共识状态，按严格优先级决策表输出 4 种确定性互斥分支（`AUTO_APPROVE` / `REQUIRE_MORE_EVIDENCE` / `REJECT_SUSPICIOUS` / `ESCALATE_ADMIN`）。
- **离线自包含 + 可选缓存 LLM 增强**：默认以纯本地 OOP 确定性引擎运行，零外部 API 依赖；当开启 `LLM_ENABLED=true` 且配置 OpenAI 兼容接口时，仅对公开文本启用 LLM 结构化提取增强，内置 SQLite `llm_cache` 持久化缓存并在超时或异常时自动降级。
- **隐私零泄漏边界**：物品私有特征（`private_features_json`）与标准核验答案（`expected_answer_canonical`）仅保留在领域层与本地核验引擎内部，严禁暴露给任何公开 API、认领端 DTO、通信摘要或外发给在线大模型。
- **单 `main` 分支三人协同**：文件级所有权优于目录通配，接口与数据库契约冻结后按明确的 T2 基线接管开发。

## 系统架构概览

```mermaid
flowchart TB
    UI["React + Vite Web 前端 (Member C)"] -->|"REST API /api/v1/*"| API["FastAPI 路由层 (A 建骨架并独占 main.py)"]
    API --> AUTH["认证与依赖注入 (Member A)"]
    API --> SVC["应用服务层 (NegotiationService / ItemService / NotificationService / AdminService)"]
    SVC --> MAS["MultiAgentNegotiationOrchestrator 编排器 (Member A)"]
    MAS --> MA["MatcherAgent"]
    MAS --> FA["FinderAgent"]
    MAS --> SA["SeekerAgent"]
    MAS --> AA["ArbiterAgent"]
    MAS --> LLM["ILLMClient 策略接口 (OfflineHeuristic / OpenAICompatible + SQLite Cache)"]
    SVC --> BUS["DomainEventBus 领域事件总线"]
    SVC --> REPO["Repository 抽象与 SQLAlchemy ORM 实现"]
    BUS --> NOTIF["通知与审计模块 (Member B)"]
    REPO --> DB[("SQLite 持久化数据库 (WAL + FK)")]
```

## 团队分工与贡献比例（团队自主制定，总计 100%，智能体模块占 30%）

| 成员 | 角色定位 | 非智能体工程占比 | 智能体模块占比 | 总贡献比例 | 核心交付模块 |
| --- | --- | --- | --- | --- | --- |
| **成员 A（组长）** | 组长 / 架构师 / AI 工程师 | 20% | 24% | **44%** | 核心架构、用户认证、纯 OOP 领域层、4-Agent 协商引擎、混合匹配与仲裁算法、LLM 缓存适配器、前端脚手架、Docker/本地一键启动、开发文档 |
| **成员 B** | 后端与数据工程师 / 配置管理员 | 24% | 4% | **28%** | 失物/招领全量 CRUD、图片上传、私有特征录入管理、事件总线接入、通知系统、管理员升级复核、统计接口、SQLite 数据维护 |
| **成员 C** | 前端开发与测试经理 | 26% | 2% | **28%** | React 全站页面与 UI/UX、多智能体协商可视化工作台联调、黑盒与 E2E 测试汇总、用户使用手册、演示视频与答辩 PPT |
| **合计** | 3 人团队 | **70%** | **30%** | **100%** | 完整覆盖需求、建模、编码、智能体、测试、部署与汇报交付 |

详细分工文件清单、交接节点与单 `main` 分支协作规约见 [docs/02-team-division.md](docs/02-team-division.md) 与 [docs/contribution-matrix.csv](docs/contribution-matrix.csv)（终稿将导出含公式、姓名、学号的正式 Excel）。

## 一键运行命令（工程实现与交付目标）

> 说明：以下为规划完成脚手架与部署配置后的一键运行入口；当前阶段请先完成契约冻结与底座实现。

### 方式一：Docker Compose 一键启动（推荐交付环境）

```bash
cp .env.example .env
docker compose up --build
```

启动后访问：
- 前端页面：`http://localhost:5173`
- 后端 Swagger 文档：`http://localhost:8000/docs`
- 健康检查：`http://localhost:8000/api/v1/health`

### 方式二：本地一键启动（无需 Docker）

Windows PowerShell：

```powershell
./scripts/start_local.ps1
```

macOS / Linux：

```bash
chmod +x ./scripts/start_local.sh
./scripts/start_local.sh
```

### 手动开发与测试命令（统一以 `backend/` 为后端工作目录）

```bash
# 1. 初始化后端虚拟环境并安装依赖
cd backend
python -m venv .venv
# Windows: .\.venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. 初始化演示数据（幂等，自动解析 backend/data/campus_lost_found.db）
python ../scripts/seed_demo.py

# 3. 运行后端单元测试与智能体基准评测
pytest -v

# 4. 启动后端服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 5. 启动前端脚手架（另开终端）
cd ../frontend
npm install
npm run dev
```

## 文档导航与课程报告 16 章映射

| 文档 | 内容摘要 | 对应《课程大作业纲要》报告章节 |
| --- | --- | --- |
| [docs/01-development-spec.md](docs/01-development-spec.md) | 需求用户故事、纯 OOP 分层架构、UML 2.x 用例/类/顺序图、功能实现列表、编码规范 | 第 1~5、7、9、10、13~15 章 |
| [docs/02-team-division.md](docs/02-team-division.md) | A/B/C 三人职责、智能体独立占比、文件级所有权、T0~T4 交接与终稿交付检查表 | 第 3 章、团队贡献量表 |
| [docs/03-database-design.md](docs/03-database-design.md) | ER 图、9 张核心表物理 Schema、状态生命周期、约束、索引与隐私隔离设计 | 第 6 章 |
| [docs/04-api-contract.md](docs/04-api-contract.md) | 统一响应信封、错误码表、A/B 全部 REST API 与 DTO 完整契约 | 第 4、7、8、10 章 |
| [docs/05-agent-architecture.md](docs/05-agent-architecture.md) | 多智能体类型、PEAS 循环、知识表示、匹配/议价/优先级仲裁、LLM 缓存降级、基准指标与伦理风险 | **第 16 章（16.1~16.7 专章）** |
| [docs/06-testing-and-deployment.md](docs/06-testing-and-deployment.md) | 白盒独立路径、黑盒等价类、Agent 三组基准评测、Docker/本地部署排障 | 第 11、12 章 |
| [docs/contribution-matrix.csv](docs/contribution-matrix.csv) | 团队贡献量百分比明细表（可导入 Excel，单独列明智能体模块） | 交付物《团队贡献量 Excel》 |
