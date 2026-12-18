# 05 智能体设计专章（对应实验报告第 16 章）

> 本章结构严格对齐《软件工程》课程大作业纲要（2025 试行版）“第 16 章 智能体设计专章”全部 7 个子节（16.1~16.7），确保工程实现与实验报告直接一一对应。

---

## 16.1 智能体类型与目标

本系统构建**协作与有限博弈混合型多智能体系统（Multi-Agent Negotiation System, MAS）**，满足纲要“多智能体：≥2 个 Agent 协作或博弈”要求。系统内部设计 4 个纯面向对象智能体子类：

| 智能体类 | 角色类型 | 核心目标函数（Goal / Utility） |
| --- | --- | --- |
| `MatcherAgent` | 信息检索与语义对齐智能体 | 最大化寻物与招领库存间的真实物主 Top-K 召回率，提供 5 维可解释匹配依据。 |
| `FinderAgent` | 拾得者代理与防冒领守护智能体 | 1) 在绝不泄漏私有答案的前提下提出挑战并评估回答可信度；2) 依据拾得者偏好 (`finder_preferences`) 维护交接时空效用。 |
| `SeekerAgent` | 失主代理与时效优化智能体 | 在最多 4 轮有限议价内按 Rubinstein 折扣因子让步，最大化失主尽快安全取回物品的效用。 |
| `ArbiterAgent` | 风险评估与终局仲裁智能体 | 结合核验分、风险分 $R$、物品价值与议价共识，通过无重叠优先级决策表执行 4 分支风险分流。 |

---

## 16.2 环境-感知-决策-执行循环（PEAS 与消息协议）

### 16.2.1 PEAS 环境建模
- **Performance**：Top-1 匹配准确率 ≥85%、冒领拦截率 ≥90%、合法认领通过率 ≥85%、交接议价达成率、平均议价轮次 ≤4、离线协商耗时 <100ms。
- **Environment**：由 `NegotiationBlackboard`（共享黑板）、SQLite 持久化物品库与校园 10 地标拓扑网格构成的部分可观测非完全信息环境。
- **Actuators**：生成 `AgentMessage`、更新黑板提案/评判、推动 `NegotiationStateMachine` 状态迁移、产出交接协议与仲裁裁决结果。
- **Sensors**：物品公开/私有属性（按智能体角色隔离可见性）、认领回答、双方时空偏好、用户信用分与历史失败认领次数。

### 16.2.2 统一抽象基类与 FIPA-ACL 通信原语
所有智能体继承 `AbstractAgent(ABC)`，由 `MultiAgentNegotiationOrchestrator` 统一调用模板方法 `run_cycle(blackboard)`，顺序执行 `perceive -> decide -> act`。每步通信生成标准 `AgentMessage`，`performative` 固定为 8 种：`PROPOSE`、`CHALLENGE`、`RESPOND`、`COUNTER_PROPOSE`、`VERIFY`、`ACCEPT`、`REJECT`、`ESCALATE`。
其中当 `ArbiterAgent` 输出 `REQUIRE_MORE_EVIDENCE` 时，发送 `performative="CHALLENGE"` 且 `content={"action": "require_more_evidence", "remaining_attempts": ...}`，确保前端时间线精准识别并引导补充作答。

---

## 16.3 知识表示与数据结构

### 16.3.1 校园 10 地标空间知识网格
| 地标编码 | 中文名称 | 坐标 `(x, y)` | 安全交接权重 |
| --- | --- | --- | --- |
| `library` | 中心图书馆一楼服务台 | `(0.50, 0.55)` | `1.00` |
| `teaching_building_a` | 教学楼 A 座大厅 | `(0.35, 0.50)` | `0.92` |
| `teaching_building_b` | 教学楼 B 座门厅 | `(0.42, 0.42)` | `0.90` |
| `canteen_1` | 第一食堂门口公告栏 | `(0.65, 0.60)` | `0.95` |
| `canteen_2` | 第二食堂生活服务站 | `(0.72, 0.48)` | `0.92` |
| `dorm_north` | 北区宿舍值班室 | `(0.25, 0.80)` | `0.88` |
| `dorm_south` | 南区宿舍楼下驿站 | `(0.78, 0.25)` | `0.88` |
| `gym` | 体育馆南门前台 | `(0.20, 0.30)` | `0.85` |
| `lab_center` | 实验实训中心一楼大厅 | `(0.55, 0.32)` | `0.90` |
| `security_office` | 校园保卫处失物招领处 | `(0.50, 0.50)` | `1.00` |

### 16.3.2 共享黑板核心数据结构 (`NegotiationBlackboard`)
黑板对象承载单次生命周期全部上下文：`session`（会话状态、尝试次数、历史得分）、`lost_item`、`found_item`（仅 `FinderAgent`/`ArbiterAgent` 可读内部私有特征）、`challenges`、`seeker_preferences`、`finder_preferences`、`proposals`（逐轮议价列表）、`messages`（待落盘的 `AgentMessage` 列表）、`outcome_decision` 与 `handover_plan`。

### 16.3.3 严格 9 态协商状态机 (`NegotiationStateMachine`)

```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> CHALLENGING: start_negotiation (FinderAgent 生成挑战)
    CHALLENGING --> BARGAINING: respond (verification_score >= 0.45 进入议价)
    CHALLENGING --> ARBITRATING: respond (verification_score < 0.45 跳过议价直接仲裁)
    CHALLENGING --> REJECTED: 48小时超时自动释放
    BARGAINING --> ARBITRATING: 达成共识或达到第 4 轮
    ARBITRATING --> APPROVED: AUTO_APPROVE (含有效 handover_plan)
    ARBITRATING --> NEED_EVIDENCE: REQUIRE_MORE_EVIDENCE (最多 2 次补充)
    ARBITRATING --> REJECTED: REJECT_SUSPICIOUS
    ARBITRATING --> ESCALATED: ESCALATE_ADMIN
    NEED_EVIDENCE --> BARGAINING: 补充作答重审 (verification_score >= 0.45)
    NEED_EVIDENCE --> ARBITRATING: 补充作答重审 (verification_score < 0.45)
    NEED_EVIDENCE --> REJECTED: 48小时超时自动释放
    ESCALATED --> APPROVED: Admin 人工批准 (确保生成 handover_plan)
    ESCALATED --> REJECTED: Admin 人工驳回
    APPROVED --> COMPLETED: 双方线下确认交接
```

---

## 16.4 算法/模型选型、决策机制与训练流程说明

> **选型与训练适用性说明**：本项目主引擎采用**多智能体规则推理 + 可解释启发式混合评分 + 有限轮次博弈议价**，属于多智能体与确定性规则范式，**不涉及深度学习/机器学习模型参数训练**。全部权重与阈值计划通过三组共 60 条独立标注样本在实现后进行校准与验证；可选的大模型仅作为公开文本结构化抽取增强适配器。

### 16.4.1 `MatcherAgent`：5 维混合匹配引擎 (`HybridMatchingEngine`)
$$S(L, F) = 0.25\,S_{\text{cat}} + 0.30\,S_{\text{text}} + 0.20\,S_{\text{spatial}} + 0.15\,S_{\text{time}} + 0.10\,S_{\text{attr}}$$
- **类别分 $S_{\text{cat}}$**：同类别 `1.0`；强兼容类（如 `card`↔`bag`、`electronics`↔`other`）`0.25`；其余 `0.0`。
- **文本分 $S_{\text{text}}$**：中英文正则分词 + 字符 2-gram TF 余弦相似度（融合 `title + public_summary + tags`）。
- **空间分 $S_{\text{spatial}}$**：10 地标欧氏距离 $d$ 的高斯核 $\exp(-d^2 / (2 \times 0.35^2))$，同地点 `1.0`。
- **时间分 $S_{\text{time}}$**：设 $\Delta t = (t_{\text{found}} - t_{\text{lost}})$（小时）。若 $-2 \le \Delta t$，得 $\exp(-\max(0, \Delta t) / 72)$；若 $-24 \le \Delta t < -2$，得 `0.45`；若 $\Delta t < -24$（拾得远早于丢失），惩罚为 `0.10`。
- **属性分 $S_{\text{attr}}$**：存在子项（颜色同义词归一化、品牌匹配、非空标签 Jaccard）按有效子项等权平均；若某项双方皆空则不拉低分母，全空时给中性基准 `0.50`。
- **同分稳定排序**：按 `(-total_score, -text_score, found_item.id)` 确定性排序。

### 16.4.2 `FinderAgent`：隐私核验挑战与评分
1. **挑战生成**：从 `found_item` 隐藏特征生成 1~3 道核验问题；若用户未填私有特征，自动基于物品类别与公共特征兜底生成 1 道细节确认题（如描述具体外观磨损或内部附带物）。
2. **语义评分**：仅在本地计算答案归一化精确/包含分、汉字 2-gram 重叠与关键词命中加权得分（`0.6 * token_overlap + 0.4 * char_ngram_sim`，完全包含或同义匹配保底 `>= 0.85`）。单题 $\ge 0.65$ 判为通过；整体 `verification_score` 为各题得分算术平均。

### 16.4.3 `SeekerAgent` vs `FinderAgent`：有限轮次时空议价
- **偏好来源与缺省策略**：`SeekerAgent` 读取请求的 `seeker_preferences`；`FinderAgent` 读取 `found_item.finder_preferences`（若拾得者未填写，默认取 `[found_item.campus_zone, "library", "security_office"]` 与标准安全时段 `["次日 12:30-13:00", "次日 18:00-18:30"]`）。时段统一采用 `"YYYY-MM-DD HH:MM-HH:MM"` 或规范相对时段格式。
- **效用函数**：
  $$U_i(p, t) = 0.55\,U_{\text{zone}, i}(p) + 0.35\,U_{\text{slot}, i}(t) + 0.10\,\text{safe\_weight}(p)$$
  其中命中首选地点/时段得 `1.0`，命中备选次序按 `0.85 / 0.70` 递减，未命中但属校园安全点给 `0.40`。
- **让步协议（最多 4 轮）**：双方接受阈值随轮次 $r \in \{1,2,3,4\}$ 递减：$\tau(r) = 0.82 - 0.10(r-1)$。每轮交替出价并检查是否满足对方 $\tau(r)$；若第 4 轮仍无完全重合方案，则从候选笛卡尔积中选取 Nash 乘积 $U_{\text{seeker}} \cdot U_{\text{finder}}$ 最高者作为保底推荐，并在黑板标记 `bargain_consensus = True`（当共同效用均 $\ge 0.45$ 时）或 `False`（极端冲突时交仲裁转人工协调）。

### 16.4.4 `ArbiterAgent`：风险评分公式与无重叠优先级仲裁表
1. **确定性风险评分公式 $R \in [0, 1]$**：
   $$R = \text{clamp}\Big(0.45\,(1 - S_{\text{verify}}) + 0.20\,V_{\text{risk}} + 0.20\,C_{\text{rep}} + 0.15\,F_{\text{hist}}, \; 0.0, \; 1.0\Big)$$
   - $S_{\text{verify}}$：当前核验综合得分；
   - $V_{\text{risk}}$：高价值风险因子（取双方物品估值最大值 `effective_value = max(lost_item.estimated_value, found_item.estimated_value)`）：当 `effective_value >= 500` 时为 `0.70`，`200 <= effective_value < 500` 时为 `0.25`，否则 `0.0`；
   - $C_{\text{rep}}$：信用折扣 $\max(0.0, (100 - \text{reputation\_score}) / 100.0)$（信用分 100 为 `0.0`，低于 100 线性上升）；
   - $F_{\text{hist}}$：历史异常因子 `min(1.0, (prior_rejected_claims + max(0, evidence_attempt_count - 1)) / 3.0)`，其中 `prior_rejected_claims` 统计该 `seeker_id` 过往因 `REJECT_SUSPICIOUS` 或管理员 `admin_decision == 'reject'` 被驳回的会话数（不含 48 小时无操作超时释放），`evidence_attempt_count` 为当前会话已累计提交作答次数。
2. **严格按优先级执行的 6 条互斥判定规则（输出 4 种决策分支）**：

| 优先级 | 触发条件（首条命中即返回，消除一切重叠与空白） | 输出仲裁分支 | 会话目标状态 |
| --- | --- | --- | --- |
| **P1** | `verification_score < 0.45` OR `risk_score >= 0.75` OR (`evidence_attempt_count >= 3` 且 `verification_score < 0.72`) | `REJECT_SUSPICIOUS` | `REJECTED` |
| **P2** | `effective_value >= 500`（未命中 P1 的高价值物品强制复核） | `ESCALATE_ADMIN` | `ESCALATED` |
| **P3** | `risk_score >= 0.35` AND `verification_score >= 0.55` | `ESCALATE_ADMIN` | `ESCALATED` |
| **P4** | `verification_score < 0.72`（未达高风险且仍有补充机会） | `REQUIRE_MORE_EVIDENCE` | `NEED_EVIDENCE` |
| **P5** | `not bargain_consensus`（虽核验通过但交接完全冲突） | `ESCALATE_ADMIN` | `ESCALATED` |
| **P6** | 其余合法场景（高核验 `>= 0.72`、低风险 `< 0.35`、非高价值且达成交接共识） | `AUTO_APPROVE` | `APPROVED` |

> **边界说明**：若高价值物品（`>= 500`）认领者胡乱回答导致命中 P1（如 `verification_score < 0.45`），则直接拦截为 `REJECT_SUSPICIOUS`；仅当未命中 P1 时才升级人工复核，确保明显冒领无需浪费人工审核资源。

### 16.4.5 `ILLMClient`：公开语义增强、SQLite 缓存与隐私隔离
- 默认使用 `OfflineHeuristicAdapter`，完全离线自包含；
- 当 `LLM_ENABLED=true` 时，**仅允许对公开物品描述调用 `extract_structured_features(public_text)`**；**严禁**将 `private_features` 或 `expected_answer_canonical` 发送至外部在线大模型；
- 在线成功结果才写入 `llm_cache`（初始 `hit_count=0`，命中后 `+1`）；网络超时或非法 JSON 自动降级至 `OfflineHeuristicAdapter`，且**降级结果不污染在线缓存**。

---

## 16.5 与 OO 系统的接口设计

1. **纯内存编排**：`MultiAgentNegotiationOrchestrator` 通过 `run_cycle` 驱动 4 个智能体，产出 `NegotiationCycleOutcome`；数据库持久化与 `DomainEventBus.publish(...)` 均由 `NegotiationService` 在统一事务边界内完成。
2. **领域事件矩阵**：发布 `MATCH_COMPLETED`、`EVIDENCE_REQUIRED`、`ARBITER_APPROVED`、`ARBITER_ESCALATED`、`ARBITER_REJECTED`、`ADMIN_RESOLVED`、`HANDOVER_COMPLETED` 七类事件，供 Member B 的 `event_handlers.py` 生成站内通知与审计日志。

---

## 16.6 性能评估与统一评测口径

在 `backend/tests/test_agent_benchmark.py` 中维护**三组独立标注样本集（共 60 条评测样本）**以保证统计置信度：

| 评测样本组 | 样本量 | 考核指标与计算分母 | 目标阈值 |
| --- | --- | --- | --- |
| **匹配评测集** | **≥ 20 对** | **Top-1 匹配准确率** = Top-1 命中真实招领物次数 / 寻物样本总数 | **≥ 85%** |
| **合法认领集** | **≥ 20 条** | **合法认领通过率** = 普通价值合法认领输出 `AUTO_APPROVE` 次数 / 普通合法认领总数 | **≥ 85%** |
| **冒领拦截集** | **≥ 20 条** | **冒领拦截率** = (`REJECT_SUSPICIOUS` + `ESCALATE_ADMIN` + `REQUIRE_MORE_EVIDENCE` 拦截未批准数) / 冒领样本总数（同时统计直接 `REJECT_SUSPICIOUS` 占比） | **≥ 90%** |
| **运行性能集** | 全量会话 | **离线端到端延迟中位数**（`start + respond`）与 **平均议价轮次** | **< 100ms，≤ 4 轮** |

---

## 16.7 伦理与风险控制

1. **隐私数据物理隔离**：`private_features_json` 与 `expected_answer_canonical` 仅停留在领域与本地评估层，严禁写入 `AgentMessage.summary`、`decision_reason`、`notifications`、`audit_logs` 或外部 LLM 请求。
2. **高价值强人工兜底**：预估价值 `>= 500` 元且通过初筛（未触发 P1 明显冒领）的认领申请，依据 P2 规则强制进入 `ESCALATED` 队列交由校园管理员人工复核。
3. **校园安全点约束与可追溯审计**：交接地点严格受限于 10 个校内监控公共地标，且全流程智能体消息与管理员裁决写入 `agent_messages` 与 `audit_logs`。
