import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import text

import app.models.user  # noqa: F401  # 注册模型，避免运行期 Mapper 配置失败
from app.api.auth import router as auth_router
from app.api.rag import router as rag_router
from app.api.user import router as user_router
from app.core.exceptions import LLMConfigurationError
from app.core.logging import configure_logging
from app.core.metrics import MetricsRegistry
from app.core.middleware import RequestContextMiddleware
from app.db.session import close_db, engine
from app.llm.contracts import LLMProvider
from app.llm.deepseek_v4_tokenizer import DeepSeekV4TokenCounter
from app.llm.providers.deepseek import DeepSeekConfig, DeepSeekProvider
from app.llm.tokenization import ContextBudget
from app.rag.composition import (
    RagRetrieverFactory,
    create_postgres_hybrid_retriever,
)
from app.rag.context_builder import RagContextBuilder
from app.rag.embedding import Embedder, create_embedder_from_env
from app.rag.rerank import (
    Reranker,
    create_reranker_from_env,
    get_rerank_recall_top_k_from_env,
)
from app.rag.upload_storage import FileStorage, LocalFileStorage


def _read_non_negative_int(name: str, *, positive: bool = False) -> int:
    """读取整数环境变量；缺失、非法或越界都转成配置错误。"""
    raw_value = os.environ.get(name)
    if raw_value is None:
        raise LLMConfigurationError(f"缺少 LLM 配置环境变量: {name}")
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise LLMConfigurationError(f"{name} 必须是整数") from exc
    if value < 0 or (positive and value == 0):
        constraint = "正整数" if positive else "非负整数"
        raise LLMConfigurationError(f"{name} 必须是{constraint}")
    return value


def create_app(
    llm_provider: LLMProvider | None = None,
    rag_context_builder: RagContextBuilder | None = None,
    rag_retriever_factory: RagRetrieverFactory | None = None,
    rag_embedder: Embedder | None = None,
    rag_upload_storage: FileStorage | None = None,
    rag_reranker: Reranker | None = None,
    rag_reranker_configured: bool = False,
) -> FastAPI:
    """创建 FastAPI 应用，并在 lifespan 中完成运行期依赖装配。

    所有 '*' 参数都是给测试注入替身用的：生产环境不传，lifespan 会从环境
    变量读取配置并创建真实 DeepSeek provider、embedder、reranker 与检索器。
    显式传入 provider 时，必须同时提供 context builder，避免测试悄悄走到
    真实模型或真实 tokenizer。
    """
    if not isinstance(rag_reranker_configured, bool):
        raise TypeError("rag_reranker_configured must be a boolean")
    configure_logging()
    metrics = MetricsRegistry()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 生产运行必须在启动阶段完成配置校验；测试只能显式传入 fake。
        provider_config = (
            DeepSeekConfig.from_env() if llm_provider is None else None
        )

        # 上下文构造器依赖模型 tokenizer 与预算；测试可注入轻量替身跳过加载。
        runtime_context_builder = rag_context_builder
        if runtime_context_builder is None:
            if provider_config is None:
                raise LLMConfigurationError(
                    "测试必须显式注入 rag_context_builder"
                )
            counter = DeepSeekV4TokenCounter.from_resource(
                model=provider_config.model
            )
            try:
                budget = ContextBudget(
                    context_window=_read_non_negative_int(
                        "LLM_CONTEXT_WINDOW",
                        positive=True,
                    ),
                    output_reserve=provider_config.max_tokens,
                    safety_margin=_read_non_negative_int(
                        "LLM_TOKEN_SAFETY_MARGIN"
                    ),
                )
            except (TypeError, ValueError) as exc:
                raise LLMConfigurationError("LLM 上下文预算配置非法") from exc
            runtime_context_builder = RagContextBuilder(counter, budget)

        runtime_retriever_factory = (
            rag_retriever_factory or create_postgres_hybrid_retriever
        )
        runtime_embedder = rag_embedder or create_embedder_from_env()
        runtime_upload_storage = rag_upload_storage or LocalFileStorage.from_env()
        runtime_reranker = (
            rag_reranker
            if rag_reranker_configured
            else create_reranker_from_env()
        )
        runtime_rerank_recall_top_k = (
            get_rerank_recall_top_k_from_env()
            if runtime_reranker is not None
            else 0
        )

        # 启动即探测数据库；连不上就快速失败，而不是等第一个请求才报错。
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

        timeout = httpx.Timeout(connect=10, read=60, write=30, pool=10)
        limits = httpx.Limits(
            max_connections=100,
            max_keepalive_connections=20,
        )

        async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
            try:
                if llm_provider is not None:
                    app.state.llm_provider = llm_provider
                else:
                    assert provider_config is not None
                    app.state.llm_provider = DeepSeekProvider(
                        client,
                        provider_config,
                    )
                # 这些对象都是请求级处理器共享的无状态/懒加载依赖，放在 app.state。
                app.state.rag_context_builder = runtime_context_builder
                app.state.rag_retriever_factory = runtime_retriever_factory
                app.state.rag_embedder = runtime_embedder
                app.state.rag_upload_storage = runtime_upload_storage
                app.state.rag_reranker = runtime_reranker
                app.state.rag_rerank_recall_top_k = runtime_rerank_recall_top_k
                yield
            finally:
                await close_db()

    application = FastAPI(
        title="Single-turn RAG QA Backend",
        version="1.0.0",
        description=(
            "单轮垂直知识库 RAG 问答后端：JWT 认证、多租户 RBAC、"
            "文档 ACL、异步 ingestion、Hybrid 检索（dense + CJK FTS）、"
            "可选 rerank、引用校验、分层拒答、审计与 Prometheus 指标。"
        ),
        openapi_tags=[
            {
                "name": "auth",
                "description": "注册与登录，返回 Bearer JWT。",
            },
            {
                "name": "user",
                "description": "管理员用户管理接口。",
            },
            {
                "name": "rag",
                "description": (
                    "文档上传、异步 ingestion、Hybrid 检索、"
                    "引用回答、文档 ACL 与多租户权限。"
                ),
            },
        ],
        lifespan=lifespan,
    )
    application.state.metrics = metrics
    application.add_middleware(RequestContextMiddleware, metrics=metrics)

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/metrics", include_in_schema=False)
    async def metrics_endpoint(
        request: Request,
    ) -> PlainTextResponse:
        registry: MetricsRegistry = request.app.state.metrics
        return PlainTextResponse(
            registry.render(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    application.include_router(auth_router)
    application.include_router(user_router)
    application.include_router(rag_router)
    return application


app = create_app()
