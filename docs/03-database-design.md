# 03 数据库设计文档（SQLite 持久化）

> 本文档对应《软件工程》课程大作业纲要第 6 章，规范系统的概念模型（ER 图）、逻辑模型、9 张物理数据表结构、状态生命周期及隐私隔离规则。

## 1. 数据库选型与运行时约束

- **数据库引擎**：SQLite 3（内嵌持久化存储，满足课程“必须持久化”与“部署依赖自包含”要求）。
- **路径解析基准**：本地开发与脚本统一以 `backend/` 为工作目录基准（默认 `./data/campus_lost_found.db`），Docker 容器内通过环境变量映射至 `/app/data/campus_lost_found.db`。
- **连接与并发配置**：
  - `PRAGMA journal_mode=WAL;`
  - `PRAGMA foreign_keys=ON;`
  - `PRAGMA busy_timeout=5000;`
- **ORM 框架**：SQLAlchemy 2.0 声明式映射，集中定义并由成员 A 独占维护于 `backend/app/infrastructure/orm_models.py`。

---

## 2. 概念模型（ER 图）

```mermaid
erDiagram
    USERS ||--o{ ITEMS : "publishes (owner_id)"
    USERS ||--o{ NEGOTIATIONS : "initiates (seeker_id)"
    USERS ||--o{ NEGOTIATIONS : "responds (finder_id)"
    USERS ||--o{ NOTIFICATIONS : "receives (user_id)"
    USERS |o--o{ AUDIT_LOGS : "triggers (actor_id nullable)"
    ITEMS ||--o{ NEGOTIATIONS : "lost_item_id"
    ITEMS ||--o{ NEGOTIATIONS : "found_item_id"
    NEGOTIATIONS ||--o{ AGENT_MESSAGES : "contains"
    NEGOTIATIONS ||--o{ VERIFICATION_CHALLENGES : "generates"
    NEGOTIATIONS ||--o| HANDOVER_PLANS : "agrees_on"
    NEGOTIATIONS |o--o{ NOTIFICATIONS : "links (negotiation_id nullable)"
    NEGOTIATIONS |o--o{ AUDIT_LOGS : "records (negotiation_id nullable)"

    USERS {
        int id PK
        string student_no UK
        string email UK
        string username
        string role
        int reputation_score
    }
    ITEMS {
        int id PK
        int owner_id FK
        string item_type
        string title
        string category
        string campus_zone
        float estimated_value
        text finder_preferences_json
        text private_features_json
        string status
    }
    NEGOTIATIONS {
        int id PK
        int lost_item_id FK
        int found_item_id FK
        int seeker_id FK
        int finder_id FK
        string state
        float match_score
        float verification_score
        float risk_score
        int evidence_attempt_count
        string arbiter_decision
        string admin_decision
    }
    AGENT_MESSAGES {
        int id PK
        int negotiation_id FK
        int round_no
        string sender_agent
        string receiver_agent
        string performative
        text content_json
    }
    VERIFICATION_CHALLENGES {
        int id PK
        int negotiation_id FK
        string feature_key
        string question
        string expected_answer_canonical
        string seeker_answer
        float answer_score
        bool is_passed
        text attempt_history_json
    }
    HANDOVER_PLANS {
        int id PK
        int negotiation_id FK
        string meeting_point
        string time_slot
        int round_agreed
        bool finder_confirmed
        bool seeker_confirmed
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        int negotiation_id FK
        string category
        string title
        bool is_read
    }
    LLM_CACHE {
        string cache_key PK
        string task_type
        string model_name
        text response_json
        int hit_count
    }
    AUDIT_LOGS {
        int id PK
        int actor_id FK
        int negotiation_id FK
        string action
        text detail_json
    }
```

---

## 3. 物理表结构定义（9 张核心表）

### 3.1 `users`（用户表，Member A）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 用户唯一 ID |
| `student_no` | `VARCHAR(32)` | NOT NULL, UNIQUE | 学号/工号 |
| `email` | `VARCHAR(128)` | NOT NULL, UNIQUE | 校园邮箱 |
| `username` | `VARCHAR(64)` | NOT NULL | 显示昵称 |
| `password_hash` | `VARCHAR(255)` | NOT NULL | PBKDF2-HMAC-SHA256 哈希串 |
| `role` | `VARCHAR(16)` | NOT NULL, DEFAULT `'student'` | `student` / `admin` |
| `reputation_score` | `INTEGER` | NOT NULL, DEFAULT `100` | 校园信用分（约束区间 `0 <= reputation_score <= 200`） |
| `created_at` | `DATETIME` | NOT NULL | 创建时间（UTC） |

### 3.2 `items`（失物与招领物品表，A 建表/读接口，B 写接口）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 物品 ID |
| `owner_id` | `INTEGER` | NOT NULL, FK -> `users.id` | 发布用户 ID |
| `item_type` | `VARCHAR(16)` | NOT NULL | `lost`（寻物）/ `found`（招领） |
| `title` | `VARCHAR(120)` | NOT NULL | 物品标题 |
| `category` | `VARCHAR(32)` | NOT NULL | `electronics`/`card`/`keys`/`book`/`bag`/`accessory`/`other` |
| `color` | `VARCHAR(32)` | NOT NULL, DEFAULT `''` | 主色系 |
| `brand` | `VARCHAR(64)` | NOT NULL, DEFAULT `''` | 品牌/型号关键词 |
| `campus_zone` | `VARCHAR(64)` | NOT NULL | 校园标准地标编码（见第 05 章 10 地标） |
| `event_time` | `DATETIME` | NOT NULL | 丢失或拾得时间（ISO-8601 UTC） |
| `estimated_value` | `FLOAT` | NOT NULL, DEFAULT `0.0` | 预估价值（`>= 0.0`，≥500 元触发高价值人工复核） |
| `public_summary` | `TEXT` | NOT NULL | 公开描述（不包含隐私防伪细节） |
| `tags_json` | `TEXT` | NOT NULL, DEFAULT `'[]'` | JSON 字符串数组 `list[str]` |
| `image_url` | `VARCHAR(255)` | NULL | 上传图片相对路径 |
| `finder_preferences_json` | `TEXT` | NOT NULL, DEFAULT `'{}'` | 拾得者交接偏好 `{"preferred_zones":[...],"preferred_slots":[...]}` |
| `private_features_json` | `TEXT` | NOT NULL, DEFAULT `'[]'` | **绝密私有特征列表** `[{"feature_key","prompt_hint","expected_answer"}]` |
| `status` | `VARCHAR(24)` | NOT NULL, DEFAULT `'open'` | `open` / `negotiating` / `matched` / `closed` |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

**索引**：`idx_items_type_status(item_type, status)`, `idx_items_category(category)`, `idx_items_owner(owner_id)`。

### 3.3 `negotiations`（多智能体协商会话表，Member A）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 会话 ID |
| `lost_item_id` | `INTEGER` | NOT NULL, FK -> `items.id` | 关联寻物记录 |
| `found_item_id` | `INTEGER` | NOT NULL, FK -> `items.id` | 关联招领记录 |
| `seeker_id` | `INTEGER` | NOT NULL, FK -> `users.id` | 发起认领的用户 ID |
| `finder_id` | `INTEGER` | NOT NULL, FK -> `users.id` | 招领物品发布者 ID |
| `state` | `VARCHAR(32)` | NOT NULL | 9 态严格枚举：`INIT`/`CHALLENGING`/`BARGAINING`/`ARBITRATING`/`APPROVED`/`NEED_EVIDENCE`/`REJECTED`/`ESCALATED`/`COMPLETED` |
| `match_score` | `FLOAT` | NOT NULL, DEFAULT `0.0` | `MatcherAgent` 总分（`0.0 <= match_score <= 1.0`） |
| `match_breakdown_json` | `TEXT` | NOT NULL, DEFAULT `'{}'` | 5 维得分明细 JSON |
| `verification_score` | `FLOAT` | NOT NULL, DEFAULT `0.0` | `FinderAgent` 核验综合得分（`0.0 <= verification_score <= 1.0`） |
| `risk_score` | `FLOAT` | NOT NULL, DEFAULT `0.0` | `ArbiterAgent` 风险分（`0.0 <= risk_score <= 1.0`） |
| `evidence_attempt_count` | `INTEGER` | NOT NULL, DEFAULT `0` | 已提交核验作答次数（初次 1 次 + 最多补充 2 次，上限 3） |
| `arbiter_decision` | `VARCHAR(32)` | NULL | `AUTO_APPROVE`/`REQUIRE_MORE_EVIDENCE`/`REJECT_SUSPICIOUS`/`ESCALATE_ADMIN`（始终保留原始智能体裁决） |
| `admin_decision` | `VARCHAR(32)` | NULL | `approve`/`reject`（管理员终审字段，不覆盖 `arbiter_decision`） |
| `admin_note` | `TEXT` | NOT NULL, DEFAULT `''` | 管理员终审备注 |
| `decision_reason` | `TEXT` | NOT NULL, DEFAULT `''` | 脱敏可解释仲裁理由 |
| `round_count` | `INTEGER` | NOT NULL, DEFAULT `0` | 当前已执行交接议价轮次（`0 <= round_count <= 4`） |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

**索引**：`idx_neg_seeker(seeker_id)`, `idx_neg_finder(finder_id)`, `idx_neg_state(state)`。

### 3.4 `agent_messages`（智能体通信轨迹表，Member A）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 消息 ID |
| `negotiation_id` | `INTEGER` | NOT NULL, FK -> `negotiations.id` ON DELETE CASCADE | 所属会话 |
| `round_no` | `INTEGER` | NOT NULL, DEFAULT `0` | 所属轮次 |
| `sender_agent` | `VARCHAR(32)` | NOT NULL | `MatcherAgent`/`FinderAgent`/`SeekerAgent`/`ArbiterAgent`/`System` |
| `receiver_agent` | `VARCHAR(32)` | NOT NULL | 接收智能体或 `Broadcast` |
| `performative` | `VARCHAR(24)` | NOT NULL | `PROPOSE`/`CHALLENGE`/`RESPOND`/`COUNTER_PROPOSE`/`VERIFY`/`ACCEPT`/`REJECT`/`ESCALATE` |
| `summary` | `VARCHAR(255)` | NOT NULL | 脱敏人类可读消息摘要 |
| `content_json` | `TEXT` | NOT NULL, DEFAULT `'{}'` | 结构化负载（严禁写入标准答案或原始私有特征） |
| `created_at` | `DATETIME` | NOT NULL | 时间戳 |

### 3.5 `verification_challenges`（隐私核验挑战表，Member A）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 挑战 ID |
| `negotiation_id` | `INTEGER` | NOT NULL, FK -> `negotiations.id` ON DELETE CASCADE | 所属会话 |
| `feature_key` | `VARCHAR(64)` | NOT NULL | 特征键（如 `lockscreen`, `sticker`） |
| `question` | `TEXT` | NOT NULL | 脱敏后的核验提问 |
| `expected_answer_canonical` | `TEXT` | NOT NULL | **内部标准答案（严禁输出至公开 DTO 或外部 LLM）** |
| `seeker_answer` | `TEXT` | NULL | 最新一次认领回答 |
| `answer_score` | `FLOAT` | NULL | 最新一次语义核验得分（`0.0 <= answer_score <= 1.0`） |
| `is_passed` | `BOOLEAN` | NOT NULL, DEFAULT `0` | 是否单项通过（`answer_score >= 0.65`） |
| `attempt_history_json` | `TEXT` | NOT NULL, DEFAULT `'[]'` | 历史作答与得分留痕数组（含初次作答与后续补充） `[{"attempt", "answer", "score", "at"}]` |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |

### 3.6 `handover_plans`（交接方案协议表，Member A）

> **状态不变量**：任何进入 `APPROVED` 状态的协商会话（包含自动批准与管理员人工批准）**必须**在同事务内关联一条有效的 `handover_plans` 记录。

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 方案 ID |
| `negotiation_id` | `INTEGER` | NOT NULL, UNIQUE, FK -> `negotiations.id` ON DELETE CASCADE | 一对一所属会话 |
| `meeting_point` | `VARCHAR(64)` | NOT NULL | 达成共识的校园安全交接点 |
| `time_slot` | `VARCHAR(64)` | NOT NULL | 标准化交接时段（如 `2026-12-19 18:00-18:30`） |
| `utility_seeker` | `FLOAT` | NOT NULL | 失主代理效用值（`0.0~1.0`） |
| `utility_finder` | `FLOAT` | NOT NULL | 拾得者代理效用值（`0.0~1.0`） |
| `round_agreed` | `INTEGER` | NOT NULL | 达成共识轮次（`0` 表示人工或保底指定） |
| `finder_confirmed` | `BOOLEAN` | NOT NULL, DEFAULT `0` | 拾得者线下确认完成 |
| `seeker_confirmed` | `BOOLEAN` | NOT NULL, DEFAULT `0` | 失主线下确认完成 |
| `updated_at` | `DATETIME` | NOT NULL | 更新时间 |

### 3.7 `notifications`（站内通知表，A 建表，B 负责业务读写）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 通知 ID |
| `user_id` | `INTEGER` | NOT NULL, FK -> `users.id` | 接收用户 ID |
| `negotiation_id` | `INTEGER` | NULL, FK -> `negotiations.id` ON DELETE SET NULL | 关联协商会话 |
| `category` | `VARCHAR(32)` | NOT NULL | `match_found`/`negotiation_update`/`escalation`/`handover` |
| `title` | `VARCHAR(120)` | NOT NULL | 通知标题 |
| `body` | `TEXT` | NOT NULL | 脱敏通知正文 |
| `is_read` | `BOOLEAN` | NOT NULL, DEFAULT `0` | 已读标记 |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |

### 3.8 `llm_cache`（大模型结果缓存表，Member A）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `cache_key` | `VARCHAR(64)` | PK | SHA-256(`prompt_version + ":" + task_type + ":" + model_name + ":" + normalized_input`) |
| `task_type` | `VARCHAR(32)` | NOT NULL | `extract_features` |
| `model_name` | `VARCHAR(64)` | NOT NULL | 模型标识 |
| `response_json` | `TEXT` | NOT NULL | 在线模型成功返回的合法结构化响应 JSON（降级离线结果不写入此表） |
| `hit_count` | `INTEGER` | NOT NULL, DEFAULT `0` | 后续命中次数统计（首次写入为 `0`，每次命中 `+1`） |
| `created_at` | `DATETIME` | NOT NULL | 首次写入时间 |

### 3.9 `audit_logs`（风控与管理审计日志表，A 建表，A/B 写入）

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| `id` | `INTEGER` | PK, AUTOINCREMENT | 日志 ID |
| `actor_id` | `INTEGER` | NULL, FK -> `users.id` | 操作人（系统智能体事件可为空） |
| `negotiation_id` | `INTEGER` | NULL, FK -> `negotiations.id` ON DELETE SET NULL | 关联会话 |
| `action` | `VARCHAR(64)` | NOT NULL | 如 `ARBITER_APPROVED`、`ARBITER_ESCALATED`、`ARBITER_REJECTED`、`ADMIN_APPROVED`、`ADMIN_REJECTED`、`HANDOVER_COMPLETED` |
| `detail_json` | `TEXT` | NOT NULL, DEFAULT `'{}'` | 脱敏上下文细节 |
| `created_at` | `DATETIME` | NOT NULL | 创建时间 |

---

## 4. 物品生命周期与并发认领锁规则

系统采用**单件物品同时最多 1 个活跃协商会话**的事务保护模型，A 与 B 严格遵循如下联动状态表：

| 业务触发事件 | 会话状态 (`negotiations.state`) | 失物状态 (`lost_item.status`) | 招领状态 (`found_item.status`) |
| --- | --- | --- | --- |
| 用户发布物品 (B) | — | `open` | `open` |
| 发起协商 `start` (A) | `CHALLENGING` | `negotiating` | `negotiating` |
| 仲裁需补充 `REQUIRE_MORE_EVIDENCE` (A) | `NEED_EVIDENCE` | `negotiating` | `negotiating` |
| 仲裁升级 `ESCALATE_ADMIN` (A) | `ESCALATED` | `negotiating` | `negotiating` |
| 仲裁拒绝 `REJECT_SUSPICIOUS` / 管理员驳回 (A/B) | `REJECTED` | `open`（自动释放） | `open`（自动释放） |
| 仲裁批准 `AUTO_APPROVE` / 管理员批准 (A/B) | `APPROVED` | `matched` | `matched` |
| 双方确认交接完成 `confirm-handover` (A) | `COMPLETED` | `closed` | `closed` |

- **并发防双花**：`POST /negotiations/start` 在事务内检查双方物品 `status == 'open'`，若任一物品已被锁定为 `negotiating`/`matched`/`closed`，返回 `40901`。
- **超时释放机制**：若处于 `CHALLENGING`/`NEED_EVIDENCE` 超过 48 小时未更新，后续查询或管理任务可由系统自动将其归档为 `REJECTED` 并释放双方物品回 `open`。
- **接口隔离**：成员 B 的 `PATCH /items/{item_id}` 仅允许修改基础描述信息或将 `open` 主动关闭为 `closed`，**严禁**用户直接将物品改为 `negotiating` 或 `matched`。
