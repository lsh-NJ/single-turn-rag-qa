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


- 默认组织取最早 membership，尚未实现 active organization 切换。
- ~~`sentence-transformers` 当前会拉取 CUDA 版 `torch`，镜像过大~~ → 已在本项目 Dockerfile 中固定 CPU-only torch，镜像从约 10GB 降到约 2GB（见「前端工作台」章节的模型与 reranker 运维要点）。
- 本机 50 用户测试不是生产容量证明，尚未做阶梯加压和资源监控。
