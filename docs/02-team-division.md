# 02 团队分工与单 `main` 分支协作规约

> 本项目共 3 名成员（A 组长、B、C），严格按照《软件工程》课程大作业纲要（2025 试行版）设置角色并单独列明“智能体模块”占比。说明：纲要规定“智能体功能+性能”占评分权重 30%，本组在此基础上自主将“智能体模块”在工程工作量中也规划为 30%（A 占 24%，B 占 4%，C 占 2%）。

## 1. 团队角色与总贡献比例（总计 100%）

| 成员 | 团队角色（纲要要求） | 非智能体部分占比 | 智能体模块占比 | **总贡献比例** | 核心交付定位 |
| --- | --- | --- | --- | --- | --- |
| **成员 A（本人）** | **组长 / 架构师 / AI 工程师** | 20% | **24%** | **44%** | 面向对象架构、4-Agent 核心引擎、认证底座、前端契约脚手架、Docker/本地部署、报告统稿 |
| **成员 B** | **后端与数据工程师 / 配置管理员** | 24% | **4%** | **28%** | 失物/招领 CRUD、图片与私有特征管理、事件接入与管理员复核、通知统计、SQLite 数据维护 |
| **成员 C** | **前端开发与测试经理** | 26% | **2%** | **28%** | React 全站界面、多智能体协商可视化工作台、黑盒与 E2E 测试汇总、使用手册、演示视频与 PPT |
| **总计** | 3 人小组 | **70%** | **30%** | **100%** | 完整明细见 [contribution-matrix.csv](contribution-matrix.csv) |

---

## 2. 成员职责与文件级所有权矩阵（零冲突原则）

> **核心原则**：**文件级所有权严格优先于目录级通配**。凡是脚手架占位文件（如 B 的占位路由/服务、C 的占位页面），在 **T2 交接节点** 由 A 提交可运行基线并移交后，原负责人停止直接修改，由接管人全权维护。

### 2.1 成员 A（组长 / 架构师 / AI 工程师 — 44%）

| 模块分类 | 是否智能体 | 占比 | 独占负责的精确文件清单 | 备注 |
| --- | --- | --- | --- | --- |
| 文档与建模 | 否 | 5% | `README.md`, `docs/01`~`06`, `docs/contribution-matrix.csv`, `.gitignore`, `.env.example` | 终稿统稿与契约维护 |
| 核心架构与底座 | 否 | 7% | `backend/pyproject.toml`, `backend/requirements.txt`, `backend/Dockerfile`, `backend/app/__init__.py`, `backend/app/main.py`（独占预挂载全部 8 组路由）, `backend/app/core/*`, `backend/app/domain/*`, `backend/app/infrastructure/__init__.py`, `backend/app/infrastructure/database.py`, `backend/app/infrastructure/orm_models.py`, `backend/app/infrastructure/event_bus.py`, `backend/app/infrastructure/repositories/user_repo.py`, `backend/app/infrastructure/repositories/item_read_repo.py`, `backend/app/infrastructure/repositories/negotiation_repo.py`, `backend/app/schemas/{common,auth_schema,agent_schema}.py`, `backend/app/services/auth_service.py`, `backend/app/api/{deps,health_router,auth_router,agent_router}.py`, `backend/tests/{conftest,test_auth}.py` | 含 9 张表 ORM 定义与测试基线 |
| 多智能体核心引擎 | **是** | **16%** | `backend/app/agents/{__init__,base,protocol,scoring,matcher_agent,finder_agent,seeker_agent,arbiter_agent,coordinator}.py` | 纯 OOP 4-Agent 闭环 |
| LLM 适配器与缓存 | **是** | **4%** | `backend/app/agents/llm_adapter.py`, `backend/app/infrastructure/repositories/llm_cache_repo.py` | 离线降级 + SQLite `llm_cache` |
| 协商服务与评测 | **是** | **4%** | `backend/app/services/negotiation_service.py`, `backend/app/api/negotiation_router.py`, `backend/tests/{test_matching_engine,test_multi_agent_negotiation,test_llm_adapter,test_agent_benchmark,test_negotiation_api}.py` | 含 A 自有代码白盒单元测试与基准评测 |
| 脚手架与一键部署 | 否 | 8% | `docker-compose.yml`, `scripts/{seed_demo.py,start_local.ps1,start_local.sh}`, `frontend/{Dockerfile,nginx.conf,tsconfig.json,vite.config.ts,index.html}`, `frontend/src/main.tsx`, `frontend/src/api/{client.ts,types.ts}`（冻结共享 DTO）；*T2 交接前初建*：`frontend/package.json`, `frontend/src/{App.tsx,styles.css}`, `frontend/src/pages/*` 占位壳与 `item/notification/admin/stats` 501 占位文件 | T2 后上述占位文件移交 B/C |

### 2.2 成员 B（后端业务与数据工程师 / 配置管理员 — 28%）

| 模块分类 | 是否智能体 | 占比 | T2 后接管/新增的精确文件清单 | 备注 |
| --- | --- | --- | --- | --- |
| 物品 CRUD 与状态管理 | 否 | 9% | `backend/app/infrastructure/repositories/item_write_repo.py`（新增）, `backend/app/services/item_service.py`（接管替换 501 占位）, `backend/app/api/item_router.py`（接管替换 501 占位） | 禁止直接修改 `orm_models.py` 与 `main.py` |
| 私有特征与图片上传 | 否 | 6% | `backend/app/schemas/item_schema.py`（接管扩展输入校验）, `backend/app/services/upload_helper.py`（新增安全图片存储至 `UPLOAD_DIR`） | 严控 `private_features` 隐私隔离 |
| 智能体事件接入、复核与审计 | **是** | **4%** | `backend/app/infrastructure/event_handlers.py`（新增订阅 `DomainEventBus`）, `backend/app/schemas/admin_schema.py`, `backend/app/services/admin_service.py`（接管替换占位）, `backend/app/api/admin_router.py`（接管替换 501 占位） | 处理 `ESCALATED` 人工裁决并写入 `audit_logs` |
| 通知、统计与 B 单元测试 | 否 | 9% | `backend/app/schemas/{notification_schema,stats_schema}.py`, `backend/app/services/{notification_service,stats_service}.py`（接管替换占位）, `backend/app/api/{notification_router,stats_router}.py`（接管替换 501 占位）, `backend/tests/{test_items,test_notifications,test_admin_escalation,test_stats}.py` | 清除全部 501 占位；导出正式 `.xlsx` 贡献表 |

### 2.3 成员 C（前端开发与测试经理 — 28%）

| 模块分类 | 是否智能体 | 占比 | T2 后接管/新增的精确文件清单 | 备注 |
| --- | --- | --- | --- | --- |
| 全站页面与组件 | 否 | 12% | `frontend/package.json`（与 `package-lock.json`）, `frontend/src/{App.tsx,styles.css}`, `frontend/src/pages/{HomePage,ItemsPage,NotificationsPage,AdminEscalationsPage}.tsx`, `frontend/src/components/*` | 严格消费 A 冻结的 `frontend/src/api/types.ts` |
| 协商可视化工作台联调 | **是** | **2%** | `frontend/src/pages/NegotiationStudioPage.tsx` 与协商时间线/5维评分图/裁决展示组件 | 联调匹配、答题、议价与确认交接 |
| 黑盒、E2E 与测试报告 | 否 | 7% | `frontend/e2e/*`, `docs/test-report.md` | 组织黑盒/E2E 用例并汇总 A/B 白盒单元测试结果 |
| 用户手册、视频与 PPT | 否 | 7% | `docs/user-manual.md`, 演示视频（≤3 min 含智能体决策录屏）, 路演 PPT（10~13 页） | 负责现场演示计时控制 |

---

## 3. 单 `main` 分支协作规约与交接节奏（T0~T4）

| 阶段 | 里程碑节点 | 成员 A 动作 | 成员 B / C 动作 |
| --- | --- | --- | --- |
| **T0** | **契约冻结** | 完成文档审查修正（含全部表结构、状态、优先级仲裁与 DTO 契约） | 复核业务字段与前端 DTO 无歧义 |
| **T1** | **脚手架构建** | 实现核心层、4-Agent、认证/协商 API、B 的 501 占位文件、前端可编译壳与 Docker 配置 | 准备各自测试清单与 UI 原型 |
| **T2** | **基线交接（记录 Commit ID）** | 跑通全部 A 测试与前端 `tsc/build`，推送至 `origin/main` 并宣布 T2 基线就绪 | 拉取 T2 基线，按 §2.2/§2.3 清单接管各自文件 |
| **T3** | **并行开发** | 维护 Agent 调优、部署与报告第 1~7、16 章 | B 实现全部业务替换 501；C 实现前端页面与 E2E |
| **T4** | **集成验收** | 验证全站零 `50100` 响应、跑通 Compose 与全部测试、整合实验报告 | B 提交正式 Excel 贡献表；C 交付手册、PPT 与演示视频 |

### Git 操作铁律
1. 每次开工及推送前必须先同步：
   ```bash
   git pull --rebase origin main
   ```
2. 提交前缀：`docs:`、`feat(core):`、`feat(agents):`、`feat(items):`、`feat(admin):`、`feat(notifications):`、`feat(ui):`、`test(e2e):`。
3. 如 B 或 C 发现需要调整 `orm_models.py`、`main.py`、`docs/04-api-contract.md` 或 `frontend/src/api/types.ts`，必须由 **A 统一修改并提交**，再通知大家 `pull --rebase`，严禁多人同时修改公共契约文件，禁止 `--force` 覆盖 `main`。
4. 提交前必须运行对应检查（后端 `pytest -v`、前端 `npx tsc --noEmit && npm run build`），严禁提交 `.venv/`、`node_modules/`、`*.db`、`__pycache__/`、`.env`。

---

## 4. 课程进度里程碑（第 14~18 周）与最终交付检查表

### 4.1 周计划
- **第 14 周（选题+需求评审）**：完成 T0/T1/T2，提交全部设计文档与 A 核芯代码基线。
- **第 15 周（UML+智能体方案评审）**：展示 PlantUML/Mermaid 建模与 4-Agent 基准评测；B 完成 `items` CRUD；C 完成页面主框架。
- **第 16~17 周（代码冻结+测试报告）**：清除全部 `50100` 占位接口；完成前后端全链路集成测试与黑/白盒测试报告；整理第 15 章参考文献。
- **第 18 周（路演+评价+打分）**：完成 16 章 PDF 终稿与现场路演。

### 4.2 最终交付检查表（严格对照纲要第六节）

| 交付物 | 纲要硬性约束 | 验收责任人 |
| --- | --- | --- |
| **源码 Git 仓库** | `README.md` 含一键运行命令，零多余运行垃圾，零 `50100` 遗留 | 成员 B（配置管理员）+ 成员 A |
| **实验报告 PDF** | 含目录、完整 **16 章**（第 16 章为智能体专章），**页数 ≤ 40 页** | 成员 A 统稿排版，B/C 补充分章素材 |
| **团队汇报与 PPT** | PPT 页码严格 **10~13 张**；团队汇报 **≤ 7 分钟**，每人均须上台陈述 | 成员 C 主导制作，A/B/C 联合演练 |
| **演示视频** | 时长 **≤ 3 分钟**，必须包含智能体感知-决策-执行录屏；**汇报 + 视频总计 ≤ 10 分钟** | 成员 C 录制剪辑并把控总计时 |
| **可执行交付物** | `docker-compose.yml` 一键启动（提前验证联网构建与断网缓存镜像运行）+ 本地脚本 | 成员 A |
| **团队贡献量 Excel** | 由 `docs/contribution-matrix.csv` 转为正式 `.xlsx`，含成员真实姓名、学号、公式与单独列明的“智能体模块（30%）” | 成员 B |
