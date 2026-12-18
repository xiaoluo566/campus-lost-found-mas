# 01 开发规范与系统总体设计文档

> 本文档对应《软件工程》课程大作业纲要第 1~5、7、9、10、13~15 章，统一规范系统需求、纯面向对象架构、UML 2.x 建模、功能实现列表与编码规范。

## 1. 项目定位与建设目标

校园场景中失物招领存在“信息描述碎片化、直接公布物品细节易遭冒领、双方线下交接时间地点反复沟通成本高”三大痛点。本项目定位为**“多智能体协作与博弈型校园失物招领系统（规则与启发式驱动，支持可选缓存 LLM 公开语义增强）”**，同时满足纲要的“纯面向对象建模”、“多智能体 ≥2 个 Agent 协作或博弈”以及“规则分支 ≥3 种”的验收要求：

1. **纯面向对象建模闭环**：利用 Python `abc.ABC`、`@dataclass` 实体封装、继承多态与依赖倒置，严格遵循“领域实体（Entity）-仓储抽象（Repository ABC）-领域服务/智能体（Service/Agent）-控制器（API Router）”分层，禁止在路由层写业务或 SQL。
2. **多智能体协同决策**：通过 `MatcherAgent`、`FinderAgent`、`SeekerAgent`、`ArbiterAgent` 在共享黑板（`NegotiationBlackboard`）上按 `NegotiationStateMachine` 状态机完成“匹配发现 -> 隐私特征核验 -> 时空让步议价 -> 优先级风险仲裁”全流程。
3. **高安全隐私隔离**：拾得者录入的私有防伪特征（`private_features_json`）与标准答案（`expected_answer_canonical`）仅由服务端领域层与本地核验策略读取，永不下发至公开 API 或发送给外部大模型。
4. **离线自包含与一键运行**：默认使用本地启发式引擎与 SQLite 持久化运行，不依赖任何外部网络服务或模型下载；可选配置 OpenAI 兼容接口（带 SQLite 缓存与异常降级）。

---

## 2. 需求分析（用户故事与非功能需求）

参照课程敏捷模板（`1.XXX-用户故事文档.docx`）定义核心迭代用户故事：

### 2.1 核心用户故事

- **US-01 注册与登录账号（Member A，迭代一，High）**
  - 作为校园学生或管理员，我希望使用学号/邮箱与密码注册并登录系统，以便安全地发布失物/招领、发起认领或进行人工复核。
  - 验收条件：学号与邮箱唯一（重复返回 `40901`）；密码使用加盐 PBKDF2-HMAC-SHA256 哈希存储；登录签发 HMAC-SHA256 Bearer Token；无效 Token 返回 `40101`。

- **US-02 发布失物/招领与私有核验特征（Member B，迭代一，High）**
  - 作为拾得者（Finder）或失主（Seeker），我希望发布物品基本信息、图片、交接偏好（`finder_preferences`）与 1~3 条隐藏防伪特征，以便匹配并防止冒领。
  - 验收条件：公开列表/详情仅返回白名单字段，绝不暴露 `private_features`；仅发布者可编辑或下架自己处于 `open` 状态的物品，跨用户操作返回 `40301`；图片校验 MIME/扩展名及大小上限（≤5MB）。

- **US-03 智能匹配候选招领物（Member A，迭代一，High）**
  - 作为失主，我希望针对一条寻物记录触发 `MatcherAgent` 检索并查看 Top-K 招领候选及 5 维得分拆解，以便精准选择认领目标。
  - 验收条件：返回 `0~1` 总分及 5 维细分得分与中文解释；仅匹配 `status == 'open'` 的招领物品。

- **US-04 多智能体核验、议价与仲裁（Member A，迭代二，High）**
  - 作为认领方，我希望回答 `FinderAgent` 提出的隐私特征核验问题并提交交接时空偏好，由 `SeekerAgent` 与 `FinderAgent` 自动议价、由 `ArbiterAgent` 作出裁决。
  - 验收条件：支持 `CHALLENGING` 初次作答及 `NEED_EVIDENCE` 最多 2 次补充作答；`ArbiterAgent` 严格产生 4 种互斥决策分支之一；任何进入 `APPROVED` 的会话必须附带有效 `handover_plan`。

- **US-05 站内通知与管理员升级复核（Member B，迭代二，Medium）**
  - 作为参与方与校园管理员，我希望在匹配、需要补充证据、仲裁批准或升级复核时收到站内通知，并由管理员对 `ESCALATED` 会话执行人工批准（同时确保生成有效交接方案）或驳回。
  - 验收条件：仅消息接收者本人可阅读/标已读自己的通知；仅 `role == 'admin'` 可访问 `/admin/escalations/*`，普通用户返回 `40301`；人工终审记录独立写入 `admin_decision` 与 `audit_logs`。

- **US-06 多智能体协商可视化工作台与全站交互（Member C，迭代二，High）**
  - 作为终端用户与答辩评审，我希望在 Web 页面中完成物品浏览发布、一键匹配、答题提交、逐轮智能体通信时间线观察及线下交接确认。
  - 验收条件：前端类型与 `docs/04-api-contract.md` 100% 对齐；支持 3 分钟路演录屏完整呈现感知-决策-执行闭环。

### 2.2 非功能需求与异常边界
- **性能**：离线模式下单次匹配 < 50ms，单次协商 `start + respond` 端到端 < 100ms。
- **并发与数据一致性**：同一件物品同一时刻最多只允许 1 个活跃协商会话（`negotiating`）；通过数据库事务防止竞态认领导致双花匹配。
- **安全性**：非 `development` 环境启动时拒绝使用默认占位 `SECRET_KEY`；上传文件限制扩展名与字节上限。

---

## 3. 纯面向对象（OOP）分层架构与语言机制

### 3.1 Python OOP 核心机制落点（对应报告第 1、2、7 章）
- **封装（Encapsulation）**：`ItemEntity` 内部维护 `_private_features` 私有属性，仅提供脱敏的 `to_public_dict()` 和受控的 `iter_challenge_specs()`，禁止外部直接访问原始特征字典。
- **继承与多态（Inheritance & Polymorphism）**：`MatcherAgent`、`FinderAgent`、`SeekerAgent`、`ArbiterAgent` 均继承自抽象基类 `AbstractAgent(ABC)`，统一通过 `run_cycle(context)` 多态调度；`OfflineHeuristicAdapter` 与 `OpenAICompatibleAdapter` 多态实现 `ILLMClient(ABC)`。
- **依赖倒置与组合（DIP & Composition）**：`MultiAgentNegotiationOrchestrator` 组合 4 个智能体与 `NegotiationStateMachine`，应用服务层仅依赖 `IUserRepository`、`IItemRepository`、`INegotiationRepository` 与 `IDomainEventBus` 抽象接口。

### 3.2 分层职责与调用规则（严禁跨层反向依赖）
1. `app/api/`：FastAPI 路由、DTO 入参绑定、HTTP 状态码映射与统一 `ApiResponse` 包装。
2. `app/schemas/`：Pydantic v2 输入校验与脱敏输出 DTO。
3. `app/services/`：**唯一持有数据库事务边界与持久化提交职责的应用服务层**，协调仓储与 `MultiAgentNegotiationOrchestrator`。
4. `app/agents/`：**纯内存计算的多智能体编排与策略层**。`MultiAgentNegotiationOrchestrator` 仅操作领域实体与 `NegotiationBlackboard`，**不直接执行数据库写操作**，仅返回结构化执行结果 `NegotiationCycleOutcome` 给 `NegotiationService` 持久化。
5. `app/domain/`：纯 Python 领域实体、值对象、状态机不变量与抽象接口，**零 FastAPI / SQLAlchemy 依赖**。
6. `app/infrastructure/`：SQLAlchemy 2.0 ORM、SQLite WAL/FK 会话、仓储实现与 `DomainEventBus`。
7. `app/core/`：配置、PBKDF2/HMAC 安全模块、领域异常体系与日志。

---

## 4. UML 2.x 系统建模

> 说明：为保障 Markdown/Git 仓库在线渲染，本文档内嵌规范化 Mermaid 图示；课程正式实验报告第 5 章将同步使用 PlantUML 导出标准椭圆/火柴人 UML 2.x 矢量图（含标准 `<<include>>` / `<<extend>>` 关系）。

### 4.1 系统用例图（PlantUML 标准规范源 + 结构视图）

```plantuml
@startuml
left to right direction
actor "失主 (Seeker)" as Seeker
actor "拾得者 (Finder)" as Finder
actor "校园管理员 (Admin)" as Admin

rectangle "校园失物招领多智能体协商系统" {
  usecase "UC-01 注册与登录认证" as UC1
  usecase "UC-02 发布物品与私有特征/偏好" as UC2
  usecase "UC-03 触发智能混合匹配" as UC3
  usecase "UC-04 发起认领与核验作答" as UC4
  usecase "UC-05 补充核验证据" as UC5
  usecase "UC-06 确认线下交接完成" as UC6
  usecase "UC-07 人工升级复核裁决" as UC7
  usecase "UC-08 查看站内通知与统计" as UC8

  UC4 ..> UC5 : <<extend>>\n[Arbiter=REQUIRE_MORE_EVIDENCE]
  UC4 ..> UC7 : <<extend>>\n[Arbiter=ESCALATE_ADMIN]
  UC4 ..> UC6 : <<include>>\n[Arbiter=AUTO_APPROVE]
}

Seeker --> UC1
Seeker --> UC2
Seeker --> UC3
Seeker --> UC4
Seeker --> UC6
Seeker --> UC8

Finder --> UC1
Finder --> UC2
Finder --> UC6
Finder --> UC8

Admin --> UC1
Admin --> UC7
Admin --> UC8
@enduml
```

### 4.2 核心类图（Class Diagram，含业务实体、服务、仓储与 4-Agent）

```mermaid
classDiagram
    class UserEntity {
        +id: int
        +student_no: str
        +email: str
        +role: UserRole
        +reputation_score: int
    }
    class ItemEntity {
        +id: int
        +owner_id: int
        +item_type: ItemType
        +status: ItemStatus
        +estimated_value: float
        -_private_features: list
        +finder_preferences: dict
        +to_public_dict() dict
        +iter_challenge_specs() list
    }
    class NegotiationSessionEntity {
        +id: int
        +state: NegotiationState
        +match_score: float
        +verification_score: float
        +risk_score: float
        +evidence_attempt_count: int
        +arbiter_decision: ArbiterDecision
        +admin_decision: AdminDecision
    }
    class VerificationChallengeEntity {
        +id: int
        +question: str
        -_expected_answer_canonical: str
        +seeker_answer: str
        +answer_score: float
        +is_passed: bool
    }
    class HandoverPlanEntity {
        +meeting_point: str
        +time_slot: str
        +finder_confirmed: bool
        +seeker_confirmed: bool
        +is_both_confirmed() bool
    }
    class NegotiationBlackboard {
        +session: NegotiationSessionEntity
        +lost_item: ItemEntity
        +found_item: ItemEntity
        +challenges: list
        +proposals: list
        +messages: list
        +outcome_decision: ArbiterDecision
    }
    class NegotiationStateMachine {
        +transition(current: NegotiationState, target: NegotiationState) NegotiationState
    }
    class AbstractAgent {
        <<abstract>>
        +agent_id: str
        +role: AgentRole
        +run_cycle(context: NegotiationBlackboard) AgentActionResult
        #perceive(context)* dict
        #decide(observation)* dict
        #act(decision, context)* AgentActionResult
    }
    class MatcherAgent {
        -engine: HybridMatchingEngine
    }
    class FinderAgent {
        -llm_client: ILLMClient
    }
    class SeekerAgent {
        -strategy: RubinsteinBargainingStrategy
    }
    class ArbiterAgent {
        -risk_policy: RiskScoringPolicy
    }
    class MultiAgentNegotiationOrchestrator {
        -matcher: MatcherAgent
        -finder: FinderAgent
        -seeker: SeekerAgent
        -arbiter: ArbiterAgent
        -state_machine: NegotiationStateMachine
        +find_matches(lost_item, found_items, top_k) list~MatchCandidate~
        +start_negotiation(blackboard) NegotiationCycleOutcome
        +process_claim_response(blackboard, answers, seeker_prefs) NegotiationCycleOutcome
    }
    class NegotiationService {
        -item_repo: IItemRepository
        -neg_repo: INegotiationRepository
        -orchestrator: MultiAgentNegotiationOrchestrator
        -event_bus: IDomainEventBus
    }
    class ItemService {
        -item_repo: IItemRepository
    }
    class IItemRepository {
        <<interface>>
    }
    class INegotiationRepository {
        <<interface>>
    }

    AbstractAgent <|-- MatcherAgent
    AbstractAgent <|-- FinderAgent
    AbstractAgent <|-- SeekerAgent
    AbstractAgent <|-- ArbiterAgent
    MultiAgentNegotiationOrchestrator *--> MatcherAgent
    MultiAgentNegotiationOrchestrator *--> FinderAgent
    MultiAgentNegotiationOrchestrator *--> SeekerAgent
    MultiAgentNegotiationOrchestrator *--> ArbiterAgent
    MultiAgentNegotiationOrchestrator --> NegotiationStateMachine
    MultiAgentNegotiationOrchestrator ..> NegotiationBlackboard
    NegotiationService --> MultiAgentNegotiationOrchestrator
    NegotiationService --> IItemRepository
    NegotiationService --> INegotiationRepository
    ItemService --> IItemRepository
    NegotiationSessionEntity *--> VerificationChallengeEntity
    NegotiationSessionEntity o--> HandoverPlanEntity
```

### 4.3 端到端协商业务顺序图（Sequence Diagram，方法与生命周期严格对齐）

```mermaid
sequenceDiagram
    actor Seeker as 失主用户
    participant API as FastAPI NegotiationRouter
    participant Svc as NegotiationService
    participant Repo as SQLite Repositories
    participant Orch as MultiAgentNegotiationOrchestrator
    participant Matcher as MatcherAgent
    participant Finder as FinderAgent
    participant SeekerAg as SeekerAgent
    participant Arbiter as ArbiterAgent
    participant Bus as DomainEventBus

    Seeker->>API: GET /api/v1/negotiations/match/{lost_item_id}?top_k=5
    API->>Svc: match_lost_item(user, lost_item_id, top_k)
    Svc->>Repo: get_by_id & list_open_items(found)
    Svc->>Orch: find_matches(lost_item, found_items, top_k)
    Orch->>Matcher: run_cycle(blackboard)
    Matcher-->>Orch: AgentActionResult(candidates)
    Orch-->>Svc: list[MatchCandidate]
    Svc-->>API: 200 OK (无 private_features)

    Seeker->>API: POST /api/v1/negotiations/start
    API->>Svc: start_session(user, lost_item_id, found_item_id)
    Svc->>Repo: 校验双方物品 open 且锁定为 negotiating
    Svc->>Orch: start_negotiation(blackboard)
    Orch->>Finder: run_cycle(blackboard[GENERATE_CHALLENGES])
    Finder-->>Orch: AgentActionResult(challenges + messages)
    Orch-->>Svc: NegotiationCycleOutcome
    Svc->>Repo: save_session + save_challenges + save_messages
    Svc-->>API: 201 Created (脱敏挑战题面)

    Seeker->>API: POST /api/v1/negotiations/{id}/respond
    API->>Svc: submit_response(user, session_id, answers, seeker_prefs)
    Svc->>Orch: process_claim_response(blackboard, answers, seeker_prefs)
    Orch->>Finder: run_cycle(blackboard[EVALUATE_ANSWERS])
    loop 最多 4 轮时空议价 (仅当核验分 >= 0.45 时进入)
        Orch->>SeekerAg: run_cycle(blackboard[PROPOSE_OR_CONCEDE])
        Orch->>Finder: run_cycle(blackboard[COUNTER_OR_ACCEPT])
    end
    Orch->>Arbiter: run_cycle(blackboard[ADJUDICATE])
    Arbiter-->>Orch: ArbiterDecision + risk_score + messages
    Orch-->>Svc: NegotiationCycleOutcome
    Svc->>Repo: 持久化更新(会话/挑战得分/交接方案/物品状态/消息)
    Svc->>Bus: publish(NegotiationOutcomeEvent)
    Svc-->>API: 200 OK (完整脱敏协商快照)
```

---

## 5. 功能实现列表（对应实验报告第 10 章）

> 严格遵循纲要要求：功能实现列表中**单独一行**明确列出“智能体功能”。

| 功能编号 | 功能名称 | 核心实现类/模块 | 负责人 | 目标状态 |
| --- | --- | --- | --- | --- |
| F01 | 用户注册、登录与权限认证 | `AuthService`, `auth_router`, `core/security.py` | 成员 A | 迭代一完成 |
| F02 | 失物/招领发布、检索与隐私特征管理 | `ItemService`, `item_router`, `item_write_repo` | 成员 B | 迭代一~二完成 |
| **F03** | **智能体功能（4-Agent 混合匹配、隐私核验、多轮议价与风险仲裁）** | **`MultiAgentNegotiationOrchestrator`, `MatcherAgent`, `FinderAgent`, `SeekerAgent`, `ArbiterAgent`, `ILLMClient`** | **成员 A 主导 / B 集成 / C 可视化** | **迭代一~二完成** |
| F04 | 站内通知、管理员升级复核与审计日志 | `NotificationService`, `AdminService`, `event_handlers` | 成员 B | 迭代二完成 |
| F05 | 前端业务界面、协商可视化工作台与全站统计 | `frontend/src/pages/*`, `StatsService` | 成员 C / B | 迭代二完成 |

---

## 6. 编码规范与数据安全红线

1. **Python 后端规范**：Python 3.12+，严格类型注解，PEP 8 风格；只有 `app/services/` 可提交数据库事务，禁止在 `app/api/` 或 `app/agents/` 直接执行 SQL 或提交事务；禁止硬编码密钥。
2. **TypeScript 前端规范**：`tsconfig.json` 开启 `"strict": true`，所有 DTO 复用 `frontend/src/api/types.ts`。
3. **隐私保护红线**：`private_features_json` 与 `expected_answer_canonical` 严禁出现在任何公开响应、`agent_messages.summary`、`decision_reason`、`notifications`、`audit_logs` 或发往外部 LLM 的请求中。

---

## 7. 课程大作业实验报告 16 章对应索引

| 实验报告章节（纲要第四条） | 本仓库对应材料位置 | 负责执笔（A 统稿终审） |
| --- | --- | --- |
| 1 面向对象基本概念 & 2 面向对象编程语言基础 | `docs/01-development-spec.md` 第 3 节 + `backend/app/domain/` | 成员 A |
| 3 开发工具与项目管理 | `docs/02-team-division.md` + Git 提交历史 | 成员 A / B |
| 4 需求分析（核心要求） | `docs/01-development-spec.md` 第 2 节 + `docs/04-api-contract.md` | 成员 A / B |
| 5 UML 系统建模（用例图、类图、顺序图） | `docs/01-development-spec.md` 第 4 节 + PlantUML 源文件 | 成员 A |
| 6 数据库设计 | `docs/03-database-design.md` | 成员 B / A |
| 7 目标软件核心类及软件构架设计（核心要求） | `docs/01-development-spec.md` 第 3~4 节 + `backend/app/` | 成员 A |
| 8 界面设计与实现 | `frontend/src/pages/` + 界面截图 | 成员 C |
| 9 主程序设计与实现 | `backend/app/main.py` + `scripts/seed_demo.py` | 成员 A / B |
| 10 功能实现列表（单独一行列出“智能体功能”） | `docs/01-development-spec.md` 第 5 节 + `docs/04-api-contract.md` | 成员 A / C |
| 11 软件测试与优化（含智能体决策正确性验证） | `docs/06-testing-and-deployment.md` + `backend/tests/` + `docs/test-report.md` | 成员 C / A |
| 12 软件部署与发布 | `docker-compose.yml` + `scripts/start_local.*` + `docs/06-testing-and-deployment.md` | 成员 A |
| 13 总结、14 课程回顾、15 参考文献 | 第 17 周末统一整理（含参考文献清单） | A 统稿，B/C 补充 |
| **16 智能体设计专章（16.1~16.7）** | **`docs/05-agent-architecture.md`（章节结构完全一一对应）** | **成员 A** |
