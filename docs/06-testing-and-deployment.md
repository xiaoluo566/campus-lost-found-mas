# 06 软件测试、评测与一键部署文档

> 本文档对应《软件工程》课程大作业纲要第 11、12 章，参考课程模板 `5.XXXX-白盒黑盒测试文档.doc` 制定白盒/黑盒测试矩阵、智能体三组基准评测及一键部署方案。

---

## 1. 白盒测试设计（逻辑覆盖与边界条件）

针对核心算法 `ArbiterAgent.adjudicate()`（优先级决策 P1~P6）与 `HybridMatchingEngine.score()` 进行条件/判定与边界覆盖。实际控制流图（CFG）与环形复杂度 $V(G)$ 将在代码实现后依据真实源码分支数在 `docs/test-report.md` 中精确计算并附图（A/B 负责各自模块白盒单测实现，C 负责汇总至总测试报告）。

`backend/tests/test_multi_agent_negotiation.py` 必须严格覆盖以下边界组合：
- **核验分边界**：`0.44` / `0.45`、`0.54` / `0.55`、`0.64` / `0.65`（单题通过线）、`0.71` / `0.72`；
- **风险分边界**：`0.34` / `0.35`、`0.74` / `0.75`；
- **高价值边界**：`499.99` / `500.00` / `500.01`（含高价值低置信 P1 直接拒绝 vs 高价值高核验 P2 升级人工）；
- **议价与补充边界**：第 4 轮压哨达成共识、第 4 轮仍冲突进入 P5 升级、第 3 次总作答（即第 2 次补充）后若 `verification_score < 0.72` 触发 P1 拒绝，若达到 `0.72` 则继续按优先级仲裁；
- **并发与交接边界**：同一物品被并发认领返回 `40901`、管理员批准无方案时自动补齐 `handover_plan`、双方重复确认交接保持幂等。

---

## 2. 黑盒测试矩阵（等价类与异常场景，C 在此基础上补充 UI/E2E）

| 用例编号 | 测试模块 | 输入等价类 / 边界条件 | 预期结果 | 责任阶段 |
| --- | --- | --- | --- | --- |
| `BB-01` | 注册登录 | 重复邮箱或重复学号 | HTTP `409`, `code=40901` | A |
| `BB-02` | 匹配检索 | 丢失“图书馆黑色降噪耳机”匹配同类同区招领 | Top-1 命中目标，含 5 维得分，不含 `private_features` | A |
| `BB-03` | 隐私边界 | 读取 `demo-items` / `match` / `start` / `GET /negotiations/{id}` / `agent_messages` | 响应文本绝不含预设敏感关键词与 `expected_answer_canonical` | A |
| `BB-04` | 合法认领 | 普通价值物品准确回答 2 道隐藏特征且时段兼容 | `AUTO_APPROVE`，生成安全地点交接方案 | A |
| `BB-05` | 冒领拦截 | 冒领者胡乱回答或错误特征 | `REJECT_SUSPICIOUS`，物品自动释放回 `open` | A |
| `BB-06` | 高价值风控 | 物品 `estimated_value=3500`，回答准确（核验分 ≥0.72） | `ESCALATE_ADMIN`，保留 `handover_plan` 等待人工复核 | A |
| `BB-07A` | LLM 在线缓存写入 | `LLM_ENABLED=true` 且模拟上游返回合法特征 JSON | `source="llm_live"`，写入 `llm_cache` 且 `hit_count=0` | A |
| `BB-07B` | LLM 缓存命中 | 相同输入再次调用 `extract_structured_features` | `source="llm_cache"`，不发起上游 HTTP 调用且 `hit_count=1` | A |
| `BB-07C` | LLM 异常降级 | 上游超时或返回非法 JSON | 无感降级至 `OfflineHeuristicAdapter` (`source="offline_heuristic"`)，且不写入污染缓存 | A |
| `BB-08` | 物品 CRUD 与权限 | 合法发布/编辑/删除与非法跨用户编辑或强改 `matched` | 本人合法操作通过，跨用户 `40301`，非法改状态 `40001/40901` | B + C |
| `BB-09` | 端到端全流程 | 浏览器完成注册->发布->匹配->协商->管理员复核/双方交接 | 全流程界面无报错、状态闭环同步 | C（E2E） |

---

## 3. 智能体基准评测验证命令

```bash
cd backend
pytest tests/test_agent_benchmark.py -v -s
```

通过标准（与第 05 章 §16.6 完全对齐）：
- `Top-1 Match Accuracy >= 0.85`（≥20 对匹配样本）
- `Legitimate Claim Approval Rate >= 0.85`（≥20 条普通合法认领样本）
- `Impostor Rejection Rate >= 0.90`（≥20 条冒领样本，拦截未批准）
- `Median Offline Latency < 100ms` 且 `Avg Bargain Rounds <= 4.0`
- 全部用例 0 skipped、零报错通过。

---

## 4. 一键部署方案与自包含保证

### 4.1 路径统一规约
- **本地开发与 `seed_demo.py`**：以 `backend/` 为工作目录解析 `./data/campus_lost_found.db` 与 `./data/uploads/`（或通过 `Path(__file__).resolve()` 解析至 `backend/data/`，确保无论从根目录还是 `backend/` 运行都指向同一数据库与上传目录）。
- **Docker 容器内**：挂载持久化命名卷 `campus_data:/app/data`，容器内 `DATABASE_URL=sqlite:////app/data/campus_lost_found.db` 与 `UPLOAD_DIR=/app/data/uploads`。

### 4.2 Docker Compose 一键启动（自包含设计）
- `backend` 服务：基于 `python:3.12-slim` 构建，默认 `LLM_ENABLED=false` 完全离线运行，配置 `/api/v1/health` 健康检查。
- `frontend` 服务：多阶段 `node:20-alpine` 构建静态资源，由 `nginx:1.27-alpine` 托管并在 `/api` 反向代理至 `http://backend:8000`。
- 验收两种环境：
  1. **正常联网构建**：`docker compose config -q && docker compose up --build -d`
  2. **离线运行/已构建镜像断网验收**：断网状态下无任何外部 API 或模型下载，完整走通全站功能。

### 4.3 本地一键脚本启动（Windows & Linux/macOS）
- Windows：`./scripts/start_local.ps1`
- Linux/macOS：`./scripts/start_local.sh`
- 自动创建 `backend/.venv`、安装依赖、执行幂等 `scripts/seed_demo.py` 并启动 Uvicorn（8000）与前端 Vite（5173）。

### 4.4 常见运行排障
1. **Docker Daemon 未启动**：若出现 `failed to connect to the docker API`，请启动 Docker Desktop，或改用 `./scripts/start_local.ps1`。
2. **端口占用（8000 / 5173）**：修改 `docker-compose.yml` 端口映射或清理残留进程。
3. **重设演示数据库**：删除 `backend/data/campus_lost_found.db` 后重新执行 `python scripts/seed_demo.py`。
