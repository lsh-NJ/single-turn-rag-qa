# 单轮垂直知识库 RAG 问答（FastAPI + pgvector + React）

面向企业垂直知识库的**单轮** RAG 问答：上传文档后异步切分入库，查询时用
dense + 中文全文混合检索、RRF 融合与可选重排找证据，再让模型基于证据回答并给出
可回溯的引用；证据不足或引用非法时按分层策略拒答。

技术栈：FastAPI · PostgreSQL/pgvector · SQLAlchemy 2 · Alembic · React 18 ·
Vite · TypeScript · Ant Design。

## 功能范围

- 注册 / 登录、JWT 认证与受保护路由；
- 知识库：上传、异步 ingestion（状态轮询、失败重试、删除二次确认）；
- 单轮问答：混合检索（dense + CJK 全文）、RRF、可选 rerank；
- 引用校验（未知编号 fail-closed）、引用回溯原文、分层拒答；
- 多租户 RBAC、文档级 ACL、审计日志、Prometheus 指标；
- 浏览器本地问答历史（刷新/切换页面不丢）；
- Docker Compose 一键部署，后端为 CPU-only 镜像。

## 目录结构

```text
app/
  api/          auth / user / rag 路由
  core/         认证、依赖、日志、指标、中间件、异常
  db/           异步会话与 ORM Base
  llm/          provider 契约、DeepSeek adapter、V4 tokenizer 与上下文预算
  models/       user / organization / rag / audit
  rag/          解析、切分、embedding、pgvector、FTS、RRF、rerank、引用、拒答
  repositories/ 组织、用户、ingestion job 数据访问
  services/     问答编排、文档、ingestion、审计
  workers/      RAG ingestion worker
  tests/        单元与 PostgreSQL 集成测试
alembic/        数据库迁移
frontend/       React 单页工作台（查询、引用、文档管理）
```

## 代码导读

一次查询（按调用顺序）：

1. [app/api/rag.py](app/api/rag.py)：`rag_query` 解析组织上下文、组装检索器；
2. [app/services/rag_service.py](app/services/rag_service.py)：`RagQueryService.ask` 串联检索、拒答、上下文与生成；
3. [app/rag/composition.py](app/rag/composition.py)：dense + FTS + RRF 的组合根；
4. [app/rag/context_builder.py](app/rag/context_builder.py)：给证据编号并按 token 预算裁剪；
5. [app/rag/citation.py](app/rag/citation.py) 与 [app/rag/refusal.py](app/rag/refusal.py)：引用校验与分层拒答。

一次入库：
[app/api/rag.py](app/api/rag.py) 上传 → [app/rag/ingestion_processor.py](app/rag/ingestion_processor.py) → 解析/切分 → [app/rag/ingestion.py](app/rag/ingestion.py) → [app/rag/postgres_store.py](app/rag/postgres_store.py)。

更完整的链路说明见 [app/rag/__init__.py](app/rag/__init__.py) 顶部 docstring。

## 快速开始（Docker Compose）

```bash
cp .env.example .env
# 至少填写 POSTGRES_PASSWORD、JWT_SECRET、DEEPSEEK_API_KEY
docker compose up --build
```

- 前端：http://localhost:8080
- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health

Compose 会启动 `db / migrate / api / rag-ingestion-worker / frontend`。
embedding 与 reranker 模型缓存在 `hf_cache` 卷中；默认关闭 reranker
（`RAG_RERANK_ENABLED=false`），检索退化为 Hybrid。

## 本地开发

要求 **Python 3.12**（必须；代码使用 3.11+ 的 `StrEnum`，且
`sentence-transformers>=6` 不支持 3.9/3.10）、Node 20、带 pgvector 的 PostgreSQL 17。

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env  # 按需修改
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
.venv/bin/python -m app.workers.run_rag_ingestion_worker  # 另开一个终端

cd frontend
npm ci
npm run dev
```

> 如果创建环境时报 `No matching distribution found for sentence-transformers`，
> 说明当前解释器是 3.9/3.10。删除 `.venv`，用 Python 3.12 重建即可；
> 也可以用 `uv venv .venv --python 3.12` 快速切换。

## 关键配置

| 变量 | 作用 |
| --- | --- |
| `DEEPSEEK_API_KEY / DEEPSEEK_BASE_URL / DEEPSEEK_MODEL` | LLM 供应商 |
| `LLM_CONTEXT_WINDOW / LLM_MAX_OUTPUT_TOKENS / LLM_TOKEN_SAFETY_MARGIN` | 上下文预算 |
| `EMBEDDING_MODEL` | 默认 `BAAI/bge-small-zh-v1.5`（512 维） |
| `RAG_RERANK_ENABLED / RERANKER_MODEL` | 可选重排 |
| `RAG_INGESTION_LEASE_SECONDS / POLL_SECONDS` | ingestion 任务租约与轮询 |
| `RAG_UPLOAD_DIR` | 上传文件目录 |
| `JWT_SECRET` | JWT 签名密钥（至少 32 字符） |

## 测试与质量

```bash
.venv/bin/ruff check .
.venv/bin/pyright app
POSTGRES_DB=rag_test POSTGRES_TEST_DB=rag_test .venv/bin/pytest -q
```

测试需要可用的 PostgreSQL（启用 pgvector）与 `POSTGRES_TEST_DB`；
集成测试会重建 public schema 后执行 `alembic upgrade head`。

## 设计要点

- **租户隔离**：`tenant_id` 只由服务端从组织 membership 推导，客户端请求体不接受；
  检索在 SQL 层先按租户与文档 ACL 过滤，再排序取 top-k。
- **引用可信**：模型只能引用本次检索注入的编号；出现未知编号按上游错误处理（502），
  非拒答回答缺少引用也会转为拒答。
- **分层拒答**：检索为空、上下文无有效引用、模型自述资料不足、引用缺失分别记录原因。
- **异步 ingestion**：上传只登记任务；worker 用租约领取、解析、切分、embedding 入库，
  失败可重试，内容哈希去重并按文档版本推进。
- **部署体积**：Dockerfile 固定 CPU-only torch，避免 sentence-transformers 拉取 CUDA
  依赖；镜像约 2GB。
