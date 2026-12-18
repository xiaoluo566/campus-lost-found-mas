# 04 REST API 接口契约文档

> 本文档为后端（Member A / Member B）与前端（Member C）之间的唯一接口权威契约，参考课程模板 `4.XXXX-接口设计.docx` 编写。

## 1. 全局协议规范

- **Base URL**：`/api/v1`
- **认证方式**：`Authorization: Bearer <access_token>`（除 `/health`、`/auth/register`、`/auth/login`、`/agents/registry`、`/negotiations/demo-items`、`/items` 公开列表与详情外默认需鉴权）
- **统一响应信封（Success & Error）**：

```json
{
  "code": 0,
  "message": "ok",
  "data": {}
}
```

### 标准枚举定义（前后端共用）
- `ItemType`: `"lost" | "found"`
- `ItemCategory`: `"electronics" | "card" | "keys" | "book" | "bag" | "accessory" | "other"`
- `ItemStatus`: `"open" | "negotiating" | "matched" | "closed"`
- `NegotiationState`: `"INIT" | "CHALLENGING" | "BARGAINING" | "ARBITRATING" | "APPROVED" | "NEED_EVIDENCE" | "REJECTED" | "ESCALATED" | "COMPLETED"`
- `ArbiterDecision`: `"AUTO_APPROVE" | "REQUIRE_MORE_EVIDENCE" | "REJECT_SUSPICIOUS" | "ESCALATE_ADMIN"`
- `AgentPerformative`: `"PROPOSE" | "CHALLENGE" | "RESPOND" | "COUNTER_PROPOSE" | "VERIFY" | "ACCEPT" | "REJECT" | "ESCALATE"`

### 标准业务状态码

| HTTP Status | 业务 `code` | 含义 |
| --- | --- | --- |
| `200` / `201` | `0` | 请求成功 |
| `400` / `422` | `40001` | 参数校验失败或非法输入 |
| `401` | `40101` | 未登录或 Token 无效/过期 |
| `403` | `40301` | 无权限访问该资源（非物品所有者/非会话参与方/非管理员） |
| `404` | `40401` | 目标资源不存在 |
| `409` | `40901` | 资源冲突（邮箱/学号已注册、物品已被其他会话锁定、会话状态不允许当前操作、补充次数耗尽） |
| `501` | `50100` | B 模块预留接口尚未实现（仅用于 A 交付的脚手架阶段，T4 验收前必须清零） |

---

## 2. 成员 A 负责接口（完整实现）

### 2.1 系统健康检查
- **`GET /api/v1/health`**（公开）
  - 响应 `data`：`{"status": "healthy", "database": "ok", "llm_mode": "offline_heuristic", "version": "1.0.0"}`

### 2.2 用户认证模块 (`/auth`)
- **`POST /api/v1/auth/register`**（公开，返回 `201`）
  - 请求体：`{"student_no": "2023001001", "email": "alice@campus.edu.cn", "username": "Alice", "password": "Password123!"}`
  - 响应 `data`：`UserDTO`（`id, student_no, email, username, role, reputation_score, created_at`）
- **`POST /api/v1/auth/login`**（公开，返回 `200`）
  - 请求体：`{"account": "alice@campus.edu.cn", "password": "Password123!"}`（支持邮箱或学号）
  - 响应 `data`：`{"access_token": "...", "token_type": "bearer", "user": UserDTO}`
- **`GET /api/v1/auth/me`**（需鉴权）
  - 响应 `data`：`UserDTO`

### 2.3 智能体注册与能力接口 (`/agents`)
- **`GET /api/v1/agents/registry`**（公开）
  - 响应 `data`：`{"agents": [...], "campus_zones": [{"code", "name", "x", "y", "safe_handover_weight"}], "llm_mode": "offline_heuristic|openai_compatible"}`
- **`GET /api/v1/agents/metrics`**（需鉴权）
  - 响应 `data`：`{"total_negotiations": 12, "decision_counts": {"AUTO_APPROVE": 6, ...}, "llm_cache_entries": 4, "llm_cache_total_hits": 15}`
- **`POST /api/v1/agents/extract-features`**（需鉴权）
  - 请求体：`{"text": "昨天下午在图书馆三楼丢了一个黑色索尼降噪耳机，壳上有小猫贴纸"}`
  - 响应 `data`：`{"category": "electronics", "color": "黑色", "brand": "索尼", "campus_zone": "library", "tags": ["耳机", "降噪", "贴纸"], "source": "offline_heuristic|llm_live|llm_cache"}`

### 2.4 多智能体协商模块 (`/negotiations`)

#### 1) 演示物品查询
- **`GET /api/v1/negotiations/demo-items`**（公开）
  - 返回当前数据库内最近创建的脱敏演示/公开物品摘要（`lost_items: ItemPublicDTO[]`, `found_items: ItemPublicDTO[]`），**严禁包含** `private_features`。

#### 2) 触发智能体混合匹配
- **`GET /api/v1/negotiations/match/{lost_item_id}?top_k=5`**（需鉴权，且 `lost_item.item_type == 'lost'`）
  - 响应 `data`：
    ```json
    {
      "lost_item": { "...ItemPublicDTO..." },
      "candidates": [
        {
          "found_item": { "...ItemPublicDTO..." },
          "total_score": 0.912,
          "breakdown": {
            "category_score": 1.0,
            "text_score": 0.81,
            "spatial_score": 1.0,
            "temporal_score": 0.94,
            "attribute_score": 0.78
          },
          "explanation": "类别完全一致；地点同处图书馆附近；描述与品牌属性高度吻合。"
        }
      ]
    }
    ```

#### 3) 发起多智能体协商会话（生成隐私核验挑战）
- **`POST /api/v1/negotiations/start`**（需鉴权，返回 `201`）
  - 请求体：`{"lost_item_id": 1, "found_item_id": 2}`
  - 业务校验：
    1. 当前用户必须是 `lost_item.owner_id`（或 `admin`）；
    2. `lost_item.item_type == 'lost'` 且 `found_item.item_type == 'found'`，且 `lost_item.owner_id != found_item.owner_id`；
    3. 双方物品当前 `status` 均必须为 `open`，事务内将其原子锁定为 `negotiating`。
  - 响应 `data`：`NegotiationSessionDTO`（初始 `state: "CHALLENGING"`）。

#### 4) 提交认领回答 / 补充证据并执行议价与仲裁
- **`POST /api/v1/negotiations/{session_id}/respond`**（需鉴权）
  - 权限与状态校验：
    1. **仅当前会话的 `seeker_id` 本人**（或 `admin` 调试模式外禁止他人）可提交回答，非本人返回 `40301`；
    2. 仅允许处于 `CHALLENGING` 或 `NEED_EVIDENCE` 状态的会话提交，其他状态返回 `40901`；
    3. `evidence_attempt_count` 最大为 3（初次 1 次 + 最多 2 次补充证据）；若 `challenge_id` 不属于本会话返回 `40001`。
  - 请求体：
    ```json
    {
      "answers": [
        {"challenge_id": 10, "answer": "耳机盒背面有一张白色柴犬贴纸"}
      ],
      "seeker_preferences": {
        "preferred_zones": ["library", "teaching_building_a"],
        "preferred_slots": ["2026-12-19 18:00-18:30", "2026-12-20 12:30-13:00"],
        "urgency": 0.7
      }
    }
    ```
  - 响应 `data`：`NegotiationSessionDTO`（含更新后状态、核验分、风险分、仲裁分支、脱敏理由、可选交接方案与智能体消息轨迹）。

#### 5) 查询我的协商会话与详情
- **`GET /api/v1/negotiations/list`**（需鉴权，返回当前用户作为 `seeker` 或 `finder` 参与的会话列表，`admin` 可看全部）
- **`GET /api/v1/negotiations/{session_id}`**（需鉴权，仅参与方或 `admin` 可读，返回 `NegotiationSessionDTO`）

#### 6) 确认线下交接完成
- **`POST /api/v1/negotiations/{session_id}/confirm-handover`**（需鉴权）
  - 仅当 `state == 'APPROVED'` 且操作者为会话的 `seeker_id` 或 `finder_id` 时允许调用；重复确认幂等返回当前状态；当 `finder_confirmed && seeker_confirmed` 均成立时，会话进入 `COMPLETED`、双方物品同步置为 `closed`。

---

## 3. 成员 B 负责接口（A 预置路由与 501 占位，T2 后 B 接管实现）

### 3.1 物品管理 (`/items`)

> **公共白名单字段定义 (`ItemPublicDTO`)**：
> ```json
> {
>   "id": 2,
>   "owner_id": 2,
>   "item_type": "found",
>   "title": "黑色索尼降噪耳机",
>   "category": "electronics",
>   "color": "黑色",
>   "brand": "索尼",
>   "campus_zone": "library",
>   "event_time": "2026-12-18T14:30:00+08:00",
>   "estimated_value": 1200.0,
>   "public_summary": "在图书馆三楼自习区拾获黑色无线耳机一只含充电盒。",
>   "tags": ["耳机", "降噪"],
>   "image_url": null,
>   "finder_preferences": {
>     "preferred_zones": ["library", "security_office"],
>     "preferred_slots": ["2026-12-19 18:00-18:30"]
>   },
>   "status": "open",
>   "private_feature_count": 1,
>   "created_at": "2026-12-18T15:00:00Z",
>   "updated_at": "2026-12-18T15:00:00Z"
> }
> ```
> 注：`ItemPublicDTO` 严禁包含 `private_features` 原文或答案；非物品发布者/管理员时 `private_feature_count` 可为 `0` 或仅表示是否配置了核验题。

- **`POST /api/v1/items`**（需鉴权，返回 `201`）
  - 请求体 `ItemCreateRequest`（必填：`item_type`, `title`, `category`, `campus_zone`, `event_time`, `public_summary`；可选及默认：`color=""`, `brand=""`, `estimated_value=0.0`, `tags=[]`, `finder_preferences=null`, `private_features=[]`）：
    ```json
    {
      "item_type": "found",
      "title": "黑色索尼降噪耳机",
      "category": "electronics",
      "color": "黑色",
      "brand": "索尼",
      "campus_zone": "library",
      "event_time": "2026-12-18T14:30:00+08:00",
      "estimated_value": 1200.0,
      "public_summary": "在图书馆三楼自习区拾获黑色无线耳机一只含充电盒。",
      "tags": ["耳机", "降噪"],
      "finder_preferences": {
        "preferred_zones": ["library", "security_office"],
        "preferred_slots": ["2026-12-19 18:00-18:30", "2026-12-19 19:00-19:30"]
      },
      "private_features": [
        {"feature_key": "sticker", "prompt_hint": "充电盒外壳图案", "expected_answer": "白色柴犬贴纸"}
      ]
    }
    ```
  - 响应 `data`：`ItemPublicDTO`（不含 `private_features`）。
- **`GET /api/v1/items`**（公开，分页查询）
  - 查询参数：`item_type`, `category`, `campus_zone`, `status`, `keyword`, `page=1`, `page_size=20`
  - 响应 `data`：`{"items": ItemPublicDTO[], "total": int, "page": int, "page_size": int}`
- **`GET /api/v1/items/{item_id}`**（公开，返回 `ItemPublicDTO`）
- **`PATCH /api/v1/items/{item_id}`**（需鉴权，返回 `200`）
  - 权限与状态约束：**仅发布者本人**且物品当前处于 **`status == 'open'`** 时允许编辑（非 `open` 返回 `40901`，非本人返回 `40301`）。
  - 请求体 `ItemUpdateRequest`（全部字段均为可选，未传则不更新）：`{"title"?: str, "category"?: ItemCategory, "color"?: str, "brand"?: str, "campus_zone"?: str, "event_time"?: datetime, "estimated_value"?: float, "public_summary"?: str, "tags"?: list[str], "finder_preferences"?: HandoverPreferenceDTO, "private_features"?: list[PrivateFeatureInput], "status"?: "open" | "closed"}`（严禁手动设置为 `negotiating` 或 `matched`）。
  - 响应 `data`：更新后的 `ItemPublicDTO`。
- **`DELETE /api/v1/items/{item_id}`**（需鉴权，返回 `200`）
  - 权限与状态约束：**仅本人**且物品处于 `status == 'open'` 时允许关闭/删除（已关联非终态会话或非 `open` 返回 `40901`，非本人返回 `40301`）。
  - 响应 `data`：`{"deleted_item_id": int, "status": "closed"}`。
- **`POST /api/v1/items/{item_id}/image`**（需鉴权，返回 `200`，仅本人，`multipart/form-data` 上传 `file`，限制 `.jpg/.jpeg/.png/.webp` 且 `<= 5MB`）
  - 响应 `data`：`{"item_id": int, "image_url": str}`（`ImageUploadDTO`）。

### 3.2 站内通知 (`/notifications`)
> **通知 DTO (`NotificationDTO`)**：
> `{"id": int, "user_id": int, "negotiation_id": int | null, "category": "match_found" | "negotiation_update" | "escalation" | "handover", "title": str, "body": str, "is_read": bool, "created_at": datetime}`

- **`GET /api/v1/notifications`**（需鉴权，支持 `?unread_only=false`）
  - 响应 `data`：`{"items": NotificationDTO[], "unread_count": int}`
- **`PATCH /api/v1/notifications/{notification_id}/read`**（需鉴权，仅接收人本人可标记已读，返回 `200` 及更新后的 `NotificationDTO`）

### 3.3 管理员升级复核与统计 (`/admin` & `/stats`)
- **`GET /api/v1/admin/escalations`**（需 `admin` 角色，普通用户返回 `40301`）
  - 响应 `data`：`NegotiationSessionDTO[]`（按 `updated_at` 倒序返回待复核 `ESCALATED` 会话）
- **`POST /api/v1/admin/escalations/{session_id}/decide`**（需 `admin` 角色，返回 `200`）
  - 前置状态约束：**仅当会话当前 `state == 'ESCALATED'` 时允许调用**，其他状态返回 `40901`。
  - 请求体 `AdminDecisionRequest`：
    ```json
    {
      "decision": "approve",
      "note": "已核对学生证与实物序列号一致",
      "handover_plan": {
        "meeting_point": "security_office",
        "time_slot": "2026-12-19 18:00-18:30"
      }
    }
    ```
  - 处理逻辑：若 `decision == "approve"`，服务端将 `admin_decision` 设为 `"approve"`、会话转为 `APPROVED`、双方物品转为 `matched`，且若无有效 `handover_plan`，则优先采用请求传入值或默认指派 `("security_office", "工作日 12:30-13:00")` 生成交接方案；若 `decision == "reject"`，会话转为 `REJECTED`、双方物品释放回 `open`。均写入 `audit_logs` 并保留原始 `arbiter_decision`。
  - 响应 `data`：更新后的完整 `NegotiationSessionDTO`。
- **`GET /api/v1/stats/overview`**（公开/鉴权均可，返回 `200`）
  - 响应 `data`（`StatsOverviewDTO`）：`{"total_items": int, "open_lost": int, "open_found": int, "total_negotiations": int, "approved_or_completed": int, "recovery_rate": float, "avg_bargain_rounds": float}`

---

## 4. 共享 DTO 与前端 TypeScript 冻结清单（`frontend/src/api/types.ts`）

Member A 在 T1 阶段于 `backend/app/schemas/` 与 `frontend/src/api/types.ts` 同步冻结以下全部类型定义：
- `ApiResponse<T>`
- `UserDTO`
- `ItemPublicDTO` / `ItemPageDTO` / `ItemCreateRequest` / `ItemUpdateRequest` / `ImageUploadDTO` / `HandoverPreferenceDTO`
- `MatchBreakdownDTO` / `MatchCandidateDTO` / `MatchResultDTO`
- `ChallengePublicDTO`（不含标准答案）
- `AgentMessageDTO`（`id, round_no, sender_agent, receiver_agent, performative, summary, content, created_at`）
- `HandoverPlanDTO`（`meeting_point, time_slot, utility_seeker, utility_finder, round_agreed, finder_confirmed, seeker_confirmed, updated_at`）
- `NegotiationSessionDTO`（含 `evidence_attempt_count, arbiter_decision, admin_decision, admin_note, decision_reason, challenges, handover_plan, agent_messages`）
- `NotificationDTO` / `AdminDecisionRequest` / `StatsOverviewDTO`
