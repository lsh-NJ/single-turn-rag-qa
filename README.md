# 单轮垂直知识库 RAG 问答（FastAPI + pgvector + React）

Single-turn vertical knowledge-base RAG QA: a multi-tenant FastAPI + PostgreSQL/pgvector + Redis backend with an async ingestion worker, hybrid retrieval (dense + CJK full-text) + RRF + optional rerank, citation validation and layered refusal — plus a React / Vite / TypeScript + Ant Design workbench.

**Topics**: `rag` · `retrieval-augmented-generation` · `knowledge-base` · `fastapi` · `pgvector` · `postgresql` · `redis` · `react` · `vite` · `typescript` · `ant-design` · `hybrid-search` · `rerank` · `citation` · `multi-tenant` · `rbac` · `docker`

## 当前范围（Capability & Non-goals）

**已实现**

- 注册 / 登录、受保护路由；
- 知识库：上传、异步 ingestion 状态轮询、失败重试、删除二次确认；
- 单轮问答：检索 + 生成 + 引用回溯原文 + 拒答；
- 多租户 RBAC、文档级 ACL、审计、Prometheus 指标；
- Hybrid 检索（dense + CJK FTS）+ RRF + 可选 rerank；
- 引用校验（未知编号 fail-closed）与分层拒答策略；
- 浏览器本地问答历史（刷新/切换页面不丢）；
- Docker Compose 一键部署；后端为 CPU-only 镜像。

**当前不做（Non-goals，避免过度声明）**

- 多轮对话与跨轮上下文管理（后端有 chat/conversations，但 RAG 单轮未接）；
- Agent 工具编排接线（`app/tools/` 框架已存在，但未暴露 API 与自身 API 工具集）；
- 知识库级总结、聚合与治理（标签 / 集合 / 版本治理）；
- 结构化抽取页面、多租户管理后台。

## 目录结构

- `frontend/`：React + Vite + TypeScript 单轮垂直知识问答工作台；
- 根目录其余部分：前端依赖的 FastAPI + PostgreSQL/pgvector + Redis 后端源码（未修改 API 契约、业务逻辑与 Alembic 迁移）；
- `docker-compose.yml`：一键启动 `db / redis / migrate / api / worker / rag-ingestion-worker / frontend`。

前端与运维说明见下方「前端工作台（frontend/）」章节；本节之后保留后端原有文档。

---

（以下为后端原有说明）

# AI Chat Backend V2

一个面向生产后端基础训练的多用户 AI Chat + RAG 服务。项目使用 FastAPI、异步 SQLAlchemy、PostgreSQL + pgvector、Redis Streams 和独立 Worker，覆盖认证授权、流式响应、缓存、失败补偿、文档上传与异步 ingestion、Hybrid 检索、Rerank 工程接入、多租户 RBAC/ACL、审计、容器化、CI 与可复现压测。

当前版本不是“调用一次模型 API”的 Demo：它明确处理用户/组织隔离、事务边界、流式响应已经发出后的保存失败、at-least-once 消费产生的重复投递，以及文档级访问控制。

## 已实现能力

- JWT 登录、bcrypt 密码哈希、user/admin RBAC。
- 会话和消息按当前用户隔离，访问不存在或属于其他用户的资源统一返回 404。
- 普通与 SSE 流式 Chat；LLM 调用期间不持有数据库事务。
- PostgreSQL + Alembic 管理结构演进，当前 migration head 为 `a6b7c8d9e0f1`。
- Redis cache-aside 会话列表缓存，按 `user_id` 分键，运行期故障降级到 PostgreSQL。
- 流式 assistant 保存失败后写入 Redis Stream，由独立 Worker 重试。
- at-least-once + 数据库唯一约束实现幂等；pending reclaim、最大重试和 dead-letter stream 均有测试。
- RAG 文档上传、异步 ingestion、文档状态（pending/active/failed/deleted）、删除同步。
- PostgreSQL full-text + pgvector dense + RRF hybrid；可选 CrossEncoder rerank，支持配置关闭和失败降级。
- 组织 / 成员 / 角色 RBAC；文档级 visibility + ACL 在检索 SQL 层过滤；敏感操作审计。
- Docker Compose 运行数据库、Redis、一次性迁移、API 和 Worker。
- Ruff、Pyright、pytest coverage、pre-commit 和 GitHub Actions 质量门禁。
- 独立 `chat_v2_load_test` 环境下的 50 用户 mock LLM 压测。

## 架构

```mermaid
flowchart LR
    Client[Client / Web] --> API[FastAPI API]
    API --> RequestCtx[Request ID\nJSON Logs / Metrics]
    API --> Auth[JWT + Organization RBAC]
    API --> Chat[Chat Service]
    API --> RagQuery[RAG Query Service]
    API --> Ingestion[RAG Ingestion Service]
    API --> Uploads[(rag_uploads volume)]

    Chat --> LLM[DeepSeek / Mock LLM]
    Chat --> Cache[Redis cache-aside]
    Chat -. assist save failed .-> RetryStream[Redis Stream retry]
    RetryStream --> RetryWorker[Message Retry Worker]
    RetryWorker --> PG[(PostgreSQL)]
    RetryWorker -. commit then XACK .-> RetryStream

    RagQuery --> Retriever[Hybrid Retriever + SQL ACL]
    Retriever --> PG
    RagQuery --> LLM

    Ingestion --> Jobs[(rag_ingestion_jobs)]
    Jobs --> RagWorker[RAG Ingestion Worker]
    RagWorker --> Uploads
    RagWorker --> Parser[Parse / Chunk / Embed]
    Parser --> PG

    API --> Audit[(audit_logs)]
```

进程边界：

```text
api                     HTTP 生命周期：认证、RBAC、事务入口、SSE、审计
migrate                 一次性结构升级，成功后才启动 API / worker
worker                  Redis Stream 消息补偿重试
rag-ingestion-worker    领取 DB job，解析 / 切分 / embedding / 激活文档
db / redis              独立数据与缓存服务
```

请求与 RAG 数据流：

```text
请求：Client → API → Service → Repository → PostgreSQL / Redis / LLM
RAG：上传 → ingestion job → worker → chunk + embedding → 检索 → rerank
     → 带引用回答 / 拒答
故障：commit 后 XACK / 租约回收 / 幂等唯一约束 / dead-letter
```

API、migration 和 Worker 共用同一个生产镜像，但以不同进程运行；`api` 和 `rag-ingestion-worker` 通过共享 `rag_uploads` volume 交接原始文件。

## 使用 Docker Compose 启动完整服务

需要 Docker Desktop 或兼容的 Docker Engine。

```bash
cp .env.example .env
```

至少填写以下值：

```dotenv
POSTGRES_PASSWORD=使用独立的数据库密码
JWT_SECRET=至少32字符的随机密钥
DEEPSEEK_API_KEY=真实调用模型时填写
```

可以生成 JWT 随机密钥：

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

启动：

```bash
docker compose up -d --build
docker compose ps --all
```

Compose 会按以下顺序启动：PostgreSQL/Redis 健康 → `alembic upgrade head` 成功 → API、消息重试 Worker、RAG ingestion Worker 启动。`frontend` 服务在 API 健康后启动，Nginx 托管前端静态文件并把 `/auth`、`/rag`、`/health` 反向代理到 `api:8000`。

验证：

```bash
curl -i http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/metrics | head
docker compose logs migrate api worker rag-ingestion-worker frontend
```

- 前端工作台：<http://127.0.0.1:8080>（可用 `FRONTEND_PORT` 覆盖端口）
- 健康检查：<http://127.0.0.1:8000/health>
- 指标：<http://127.0.0.1:8000/metrics>
- OpenAPI：<http://127.0.0.1:8000/docs>

停止容器但保留数据库 volume：

```bash
docker compose down
```

`docker compose down --volumes` 会删除数据库数据，只应在明确需要重建开发环境时使用。

## 前端工作台（frontend/）

`frontend/` 是一个独立构建、可 Docker 部署的单轮垂直知识问答前端，只消费现有后端契约，不重写任何后端业务逻辑。

技术栈：React + Vite + TypeScript、React Router、TanStack Query、Zustand（仅认证状态与 token 持久化）、Ant Design 5。类型由 `openapi-typescript` 从后端 `/openapi.json` 生成到 `src/api/openapi.d.ts`，避免前后端契约手写漂移。

功能范围：

- 注册 / 登录 / 退出登录，受保护路由（未登录访问业务页跳转登录页）；
- 知识库：上传文档、实时查看 ingestion 状态（pending/running/succeeded/failed）、自动轮询并在终态停止、失败重试、删除二次确认、空/加载/错误/无权限状态；
- 问答：单轮提问、`top_k`（1～50，含常用预设）、loading、正常回答、`refused=true` 拒答原因、真实引用（label/source/score/chunk_id/document_id）、一键复制与清空结果。

本地开发（后端需先跑在 `http://localhost:8000`）：

```bash
cd frontend
npm ci
npm run dev            # Vite 代理 /auth /rag /health，避免修改后端 CORS
```

质量门禁与类型生成：

```bash
npm run lint
npm run test -- --run
npm run build
npm run generate:api          # 需要后端已在 8000 端口运行
npm run generate:api:local    # 从仓库内 openapi.json 快照重新生成
```

Docker：`frontend/Dockerfile` 使用 Node 构建阶段 + Nginx 运行阶段；`frontend/nginx.conf` 提供 SPA fallback，并把 `/auth`、`/rag`、`/health` 代理到 `api:8000`。镜像可通过 `NODE_IMAGE` / `NGINX_IMAGE` 构建参数指向镜像站。

模型与 reranker 运维要点：

- `RAG_RERANK_ENABLED` 默认 `false`：完全关闭 cross-encoder rerank（不加载、不下载约 1GB 的 `bge-reranker-base`），检索退化为 Hybrid；改为 `true` 后首次查询会下载模型。
- `HF_ENDPOINT` 可指向模型镜像（例如 `https://hf-mirror.com`）以替代不可直连的 `huggingface.co`。
- `api` / `worker` / `rag-ingestion-worker` 共享命名卷 `hf_cache`（挂载到 `/app/.cache/huggingface`），embedding/reranker 模型只下载一次并在重启、重建容器后保留。
- 后端镜像已固定安装 **CPU-only torch**：Dockerfile 优先使用 `vendor/torch/` 下预下载的 wheel，其次 `TORCH_WHEEL` 直链，最后回退官方 CPU 索引；不再拉取 CUDA 版 torch 与 `nvidia-*` 运行库，镜像从约 10GB 降到约 2.28GB。官方索引不可达时先运行 `scripts/fetch_torch_cpu_wheel.sh` 再 `docker compose build api`。

前端非目标：不实现多轮对话、消息历史、工具调用、Agent 编排、结构化抽取页面与多租户后台。

## 本地开发

开发工具与生产依赖分离：`requirements.txt` 只供生产镜像使用，`requirements-dev.txt` 才包含测试和静态检查工具。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env
# 编辑 .env

docker compose up -d db redis
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

另开两个终端启动 Worker：

```bash
.venv/bin/python -m app.workers.run_message_retry_worker
.venv/bin/python -m app.workers.run_rag_ingestion_worker
```

## 环境变量

| 变量 | 用途 |
| --- | --- |
| `POSTGRES_USER/PASSWORD/DB/HOST/PORT` | PostgreSQL 连接；Compose 内部 host 为 `db` |
| `POSTGRES_TEST_DB` | pytest 专用数据库，名称必须以 `_test` 结尾 |
| `REDIS_URL` | 运行环境 Redis；开发默认 DB 0 |
| `REDIS_TEST_URL` | pytest Redis，必须与运行环境不同且固定为 DB 15 |
| `JWT_SECRET` | HS256 签名密钥，不能为空、不能是示例值且至少 32 字符 |
| `DEEPSEEK_API_KEY/BASE_URL/MODEL` | LLM provider 配置；`DEEPSEEK_API_KEY` 为空时 API 启动 fail-closed |
| `LLM_TEMPERATURE` | 生成温度，默认 0.7；评测建议 0 |
| `LLM_CONTEXT_WINDOW/MAX_OUTPUT_TOKENS/TOKEN_SAFETY_MARGIN` | 上下文预算 |
| `EMBEDDING_MODEL` | 本地 Embedding 模型，默认 `BAAI/bge-small-zh-v1.5` |
| `RAG_UPLOAD_DIR` | RAG 原始上传文件目录；Compose 使用共享 volume |
| `RAG_INGESTION_LEASE_SECONDS/POLL_SECONDS` | ingestion worker 租约与轮询 |
| `RAG_RERANK_ENABLED` | 是否启用 rerank，默认 false；false 时完全回退 Week17 行为 |
| `RERANKER_MODEL` / `RAG_RERANK_RECALL_TOP_K` | reranker 模型与候选召回数 |
| `WORKER_CONSUMER_NAME` | 可选；未设置时使用 hostname + pid |
| `LOG_LEVEL` | API/Worker 日志等级 |
| `LOG_EXCEPTION_TRACEBACK` | 是否在 JSON 日志里输出完整异常堆栈，默认 false |
| `PYTHON_IMAGE` | 可选的 Python 基础镜像覆盖 |
| `FRONTEND_PORT` | 前端 Nginx 对外端口，默认 8080 |
| `NODE_IMAGE` / `NGINX_IMAGE` | 可选的前端构建/运行基础镜像覆盖（受限网络下指向镜像站） |

`.env` 被 Git 和 Docker build context 排除。不要把真实 token、密码或 API key 写入 Compose、测试或文档。

## API

| 接口 | 权限 | 说明 |
| --- | --- | --- |
| `GET /health` | 无 | 进程存活检查；启动阶段已 fail-closed 校验 DB/Redis |
| `GET /metrics` | 无 | Prometheus 文本指标；建议只在内部网络暴露 |
| `POST /auth/register` | 无 | 注册用户 |
| `POST /auth/login` | 无 | 获取 Bearer JWT |
| `GET /users` | admin | 用户列表，不返回密码哈希 |
| `POST /conversations` | 用户 | 创建当前用户的会话 |
| `GET /conversations` | 用户 | 当前用户会话列表 |
| `GET /conversations/{id}/messages` | 用户 | 当前用户会话历史 |
| `POST /chat` | 用户 | 普通回复；可自动创建会话 |
| `POST /chat/stream` | 用户 | 流式回复；会话 ID 位于 `X-Conversation-Id` |
| `POST /structured/extract` | 用户 | 结构化抽取：返回 `conversation_id`、`topic`、`sentiment` |
| `POST /rag/documents` | owner/admin/member | 上传文档，返回 `202 + ingestion job_id` |
| `GET /rag/documents` | 组织成员 | 文档列表，支持 `?status=active` |
| `GET /rag/documents/{document_id}` | 组织成员 | 文档详情 |
| `DELETE /rag/documents/{document_id}` | owner/admin | 软删除文档并同步删除 chunk |
| `GET /rag/documents/ingestion-jobs/{job_id}` | 组织成员 | ingestion 任务状态 |
| `POST /rag/documents/ingestion-jobs/{job_id}/retry` | owner/admin/member | 重试 failed ingestion |
| `POST /rag/query` | 组织成员 | RAG 问答，返回答案、引用、拒答信息 |

OpenAPI 契约：

- JSON：<http://127.0.0.1:8000/openapi.json>
- Swagger UI：<http://127.0.0.1:8000/docs>
- ReDoc：<http://127.0.0.1:8000/redoc>
- 当前应用版本 `0.20.0`，tag 与测试契约见 `app/tests/test_api/test_openapi_api.py`。

## 可观测性与优雅关闭

- 每个 HTTP 响应都带 `X-Request-ID`。合法入站 ID 会被沿用，非法或缺失时服务端生成；该 ID 仅用于日志串联，不代表身份或权限。
- API 与 Worker 输出 JSON 结构化日志，自动注入 `request_id`、`method`、`path`、`status_code`、`duration_ms` 等字段。
- 日志默认不输出完整异常堆栈，避免上游响应正文或敏感数据落盘；排障时可短时设置 `LOG_EXCEPTION_TRACEBACK=true`。
- 敏感字段（password / secret / token / API key / Authorization / 用户正文 / prompt / 文档正文等）在 formatter 层脱敏。
- `/metrics` 暴露：
  - `http_requests_total{method,path,status}`；
  - `http_request_duration_seconds`（histogram）；
  - `http_requests_in_progress`（gauge）。
- `path` 使用 FastAPI 路由模板，避免真实 ID 造成高基数标签；未匹配路由统一记为 `unmatched`。
- API 使用 uvicorn graceful shutdown，Compose `stop_grace_period: 30s`；Worker 收到 SIGTERM 后停止领取新任务，等待当前轮处理后关闭 Redis 与数据库连接池。

## 事务与失败恢复

Chat 路径使用短事务：

```text
创建会话（如需要）/ 保存 user 消息 → commit
                  ↓
          LLM HTTP 调用（无 DB 事务）
                  ↓
          保存 assistant 消息 → commit
```

普通请求在 LLM 失败时保留已经提交的 user 消息。流式响应开始后无法再修改 HTTP 状态码，因此 assistant 最终保存失败不会打断客户端已经收到的内容，而是投递带稳定 `idempotency_key` 的重试任务。

Worker 的顺序固定为：

```text
读取/认领任务 → 校验用户归属 → 幂等写入 → PostgreSQL commit → XACK
```

- commit 前失败：不 ACK，任务保留在 pending。
- commit 后、ACK 前崩溃：任务会再次投递，数据库唯一约束消除重复。
- 超过最大投递次数或任务格式/归属非法：进入 dead-letter stream，再 ACK 原任务。
- PostgreSQL 与 Redis 同时失败：已经发出的流仍不能撤回，系统只能记录脱敏错误，无法保证自动补齐；这是当前双写边界的明确限制。

## 缓存

`GET /conversations` 使用 cache-aside：

```text
读：Redis → miss → PostgreSQL → 回填 Redis
写：PostgreSQL commit → 删除当前 user_id 的缓存 key
```

PostgreSQL 始终是事实来源。运行期间缓存读写失败时 fail-open 到数据库；应用启动和测试依赖检查则 fail-closed。

## ADR 摘要

| 决策 | 当前选择 | 备选方案 | 代价 / 边界 |
| --- | --- | --- | --- |
| RAG ingestion 队列 | PostgreSQL job + `FOR UPDATE SKIP LOCKED` | Redis Stream、Celery | 领取与状态可事务化；数据库承担队列压力，吞吐上限不如专用队列 |
| Retriever / Reranker 边界 | `Protocol` + 组合根 | 继承具体类 | 易替换、易测试；运行期只校验协议表面 |
| 文档 ACL | 在检索 SQL 内过滤后再 top-k | 检索后应用层过滤 | 不会泄露不可见 chunk；SQL 更复杂，索引设计更重要 |
| 审计 | 业务成功后的 best-effort 写入 | transactional outbox | 不阻塞业务；审计可能丢失，不能作为强一致账本 |
| Rerank | 可选、失败降级 | 强制启用 | 保留可用性；不能宣称质量一定提升，需要评测证据 |
| 多租户标识 | `tenant_key` 稳定字符串 | 直接暴露数字主键 | 外部引用稳定、便于数据迁移；需要回填和唯一约束 |
| 压测 LLM | 固定延迟 mock provider | 真实 DeepSeek | 可复现、可比较；不覆盖真实模型延迟、限流和成本 |
| 缓存粒度 | 按 `user_id` cache-aside | 按组织或全局缓存 | 隔离简单；跨用户共享度低，缓存命中率有限 |

## 安全边界

已实现：

```text
JWT + bcrypt
组织成员关系决定 tenant_key，客户端不能传 tenant_id
owner/admin/member/viewer RBAC
文档 visibility + rag_document_acl，检索 SQL 层过滤
审计敏感字段拒绝
Prompt Injection：RAG context 使用 <资料> 边界转义
日志默认不输出完整异常堆栈，并对敏感字段脱敏
```

负例测试位置：

```text
app/tests/test_api/test_rag_rbac_api.py
app/tests/test_api/test_rag_security_api.py
app/tests/test_api/test_audit_api.py
app/tests/test_database/test_rag_acl.py
```

当前缺口：

```text
没有 Refresh Token、主动撤销、登录限流
没有密钥管理服务（当前依赖环境变量）
没有 WAF / Bot 防护
审计不是与业务同事务的 outbox
Prompt Injection 做了边界隔离，但没有宣称完全解决
```

## RAG 评测边界

当前评测只在开发集和人工构造语料上做：

```text
experiments/rag_retrieval_demo.py
experiments/rag_baseline.py
experiments/rag_answer_baseline.py
experiments/build_rag_eval_cases.py
experiments/review_eval_cases.py
```

必须明确写出的限制：

```text
没有独立 holdout 集
没有系统调参
没有用真实生产问题分布验证
没有证明 rerank 提升最终答案质量
引用正确不等于回答正确
拒答率、命中率和延迟需要同时看
```

因此当前结果只能证明“检索和评测链路可运行”，不能作为线上质量承诺。

## 2～4 分钟演示脚本

| 时间 | 动作 | 目的 |
| --- | --- | --- |
| 0:00–0:20 | `docker compose ps --all` | 展示 db / redis / migrate / api / 两个 worker |
| 0:20–0:50 | 注册、登录 | 展示 JWT 认证 |
| 0:50–1:30 | 上传 Markdown，轮询 ingestion job | 展示 202 + 异步处理 |
| 1:30–2:10 | `POST /rag/query` | 展示答案、引用、拒答 |
| 2:10–2:40 | 用 viewer / 无 ACL 用户访问受限文档 | 展示 RBAC / ACL 负例 |
| 2:40–3:10 | 展示 `X-Request-ID`、JSON 日志、`/metrics` | 展示可观测性 |
| 3:10–3:40 | 展示 pytest / Ruff / Pyright | 展示质量门禁 |

演示前准备：

```bash
docker compose up -d --build
docker compose ps --all

curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/metrics | head
```

演示时不要现场改代码、不要打开未提交的临时文件；所有命令和负例都要提前跑通。

## 失败案例

- 首次容器构建曾因 Docker Hub / registry 网络超时失败；这属于镜像拉取阶段，不是 Compose YAML 语法错误。
- 依赖 `sentence-transformers` 时拉取了 CUDA 版 `torch` 和大量 NVIDIA wheels，镜像构建过重，曾导致本机 Docker daemon 崩溃；压测数值因此未完成。
- 真实 LLM 调用曾因错误的 API key 返回 401；启动 fail-closed 会在缺少 key 时直接拒绝启动。
- Chunk metadata 中的 `datetime` 曾导致 JSON 序列化失败；现统一转为 ISO 字符串。
- Worker 在持续高负载下曾不触发 stale recovery；现改为启动时恢复 + 基于 `time.monotonic()` 的周期恢复。
- 早期评测只追求 dev cases 通过，出现过评测过拟合；现已明确禁止把 dev 结果当 holdout 结论。

## 测试和质量门禁

```bash
.venv/bin/ruff check .
.venv/bin/pyright app
.venv/bin/pytest -q --cov=app --cov-branch --cov-report=term-missing
.venv/bin/pre-commit run --all-files
```

测试只允许连接名称以 `_test` 结尾的 PostgreSQL，并强制 Redis DB 15。测试会从空 schema 运行真实迁移，依赖不可用或环境不安全时直接失败，不会回退到开发库。

最近一次本机验收：606 个测试通过。

GitHub Actions 使用干净 Python 环境和独立 PostgreSQL/Redis services 执行 lint、类型检查、覆盖率测试和生产镜像构建。生产镜像不安装 pytest、coverage、Ruff、Pyright 或 pre-commit。

## 50 用户压测

压测使用独立 Compose project、`chat_v2_load_test` 数据库、独立 volume 和固定延迟 mock LLM：

```bash
./load_tests/run_load_test.sh
```

可覆盖参数：

```text
LOAD_USERS              并发用户数
LOAD_SPAWN_RATE         每秒启动用户数
LOAD_RUN_TIME           运行时长
LOAD_RESULT_PREFIX      结果文件前缀，默认 week20
MOCK_LLM_DELAY_MS       mock LLM 固定延迟
PYTHON_IMAGE            基础镜像覆盖
```

压测场景会校验：

```text
POST /chat 与 POST /chat/stream 响应内容
X-Conversation-Id
X-Request-ID
```

Week20 的 mock LLM 基线运行脚本已更新；最近一次尝试在 Docker 镜像构建阶段因本机 Docker daemon 崩溃中断，因此没有可用于 Week20 的新数值。历史可比较基线（Week8，50 用户 / 40 秒 / 30 ms mock）为 2,702 个请求、0% 错误率、聚合 P50 150 ms、P95 370 ms、67.98 RPS。

这些数字包含用户等待时间，只是可比较基线，不代表最大容量；重新运行前不要把它们当作 Week20 验收结果。

## 常用迁移与排障命令

```bash
.venv/bin/alembic heads
.venv/bin/alembic current
.venv/bin/alembic upgrade head
.venv/bin/alembic downgrade -1

docker compose ps --all
docker compose logs --tail=100 api worker migrate
```

不要修改已经发布的 migration；模型变化必须追加新 revision，并用 `alembic check` 和空库升级测试验证一致性。

## Week20 最终验收状态

| 验收项 | 状态 | 证据 / 说明 |
| --- | --- | --- |
| 全量测试 | ✅ 606 passed | `.venv/bin/pytest -q` |
| 静态检查 | ✅ | Ruff、Pyright 0 errors |
| 空白 diff 检查 | ✅ | `git diff --check` |
| 基础 Compose 配置 | ✅ | `docker compose config` |
| load Compose 配置 | ✅ | `docker compose --env-file load_tests/load.env -f docker-compose.yml -f docker-compose.load.yml config` |
| Alembic head | ✅ `a6b7c8d9e0f1` | `.venv/bin/alembic heads` / `current` |
| 空 schema 迁移 | ✅ | pytest fixture 执行 `DROP SCHEMA` → `alembic upgrade head` |
| RAG 垂直切片 | ✅ | `app/tests/test_api/test_rag_e2e_vertical_slice.py` |
| 多租户 / ACL / 审计负例 | ✅ | RBAC、security、audit、ACL 测试 |
| OpenAPI 契约 | ✅ | `app/tests/test_api/test_openapi_api.py` |
| Week20 mock LLM 压测数值 | ⚠️ 未完成 | 生产镜像构建时 Docker daemon 崩溃，未取得新数据 |
| 完整空环境 `docker compose up --build` | ⚠️ 未完成 | 同一构建问题；配置校验已通过 |
| 2～4 分钟演示视频 | ⚠️ 未录制 | 演示脚本已写在 README |
| RAG holdout / 调参 | ⚠️ 明确未做 | 避免把 dev 集结论当线上质量 |

## 项目答辩提纲

| 时间 | 主题 | 要点 | 证据 |
| --- | --- | --- | --- |
| 0–5 min | 项目目标与非目标 | 不是 Demo，重点讲隔离、事务、补偿、权限、可观测 | README 能力列表 |
| 5–10 min | 架构与进程边界 | API / 两个 worker / DB / Redis / volume | 架构图 |
| 10–18 min | 认证与多租户 | JWT、membership、`tenant_key`、RBAC | auth / RBAC 测试 |
| 18–28 min | Chat 事务与流式补偿 | 短事务、流式后保存失败、Redis Stream、幂等 | chat service 测试 |
| 28–40 min | RAG pipeline | ingestion job、chunk/embedding、Hybrid、rerank、ACL、引用 | RAG 测试与垂直切片 |
| 40–48 min | 可靠性与可观测性 | 租约恢复、request id、JSON 日志、`/metrics`、优雅关闭 | Day2 / Day3 材料 |
| 48–55 min | 安全、评测与压测 | ACL 负例、Prompt Injection 边界、dev-only 评测、mock LLM | 安全测试、评测说明、load 脚本 |
| 55–60 min | 失败案例与下一步 | Docker 镜像、审计 outbox、active org、CPU-only 构建 | 失败案例、当前限制 |

答辩原则：

```text
先讲边界，再讲实现
先讲取舍，再讲指标
先讲限制，再讲下一步
不把未验证的东西说成已验证
```

## 当前限制

- 上下文仍固定取最近 20 条，尚未按 tokenizer 和模型预算截断。
- LLM 调用仍直接绑定当前 DeepSeek 兼容协议，provider adapter 顺延到 Week 9。
- 没有 Refresh Token、主动撤销、登录限流和密钥轮换流程。
- 指标是单进程内存指标，尚未接入 Prometheus server、告警规则或 OpenTelemetry tracing。
- Redis/PostgreSQL 双写失败时没有事务性 outbox，无法保证自动补偿。
- 审计当前是 best-effort，可能与业务主事务不一致。
- 默认组织取最早 membership，尚未实现 active organization 切换。
- ~~`sentence-transformers` 当前会拉取 CUDA 版 `torch`，镜像过大~~ → 已在本项目 Dockerfile 中固定 CPU-only torch，镜像从约 10GB 降到约 2GB（见「前端工作台」章节的模型与 reranker 运维要点）。
- 本机 50 用户测试不是生产容量证明，尚未做阶梯加压和资源监控。
