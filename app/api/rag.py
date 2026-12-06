"""RAG 问答 API（Week 16 Day 1-2，Week 19 Day 2 多租户）。

边界：
- 认证由 `get_current_user` 完成；
- `tenant_id` 由服务端从组织 membership 推导，客户端请求体不包含该字段；
- RBAC 由 dependency 完成，API 层不自行判断角色；
- Retriever 由组合根创建，API 层不关心 pgvector / FTS 细节；
- 模型回答引用了不存在的编号时，校验失败按上游响应错误返回 502。
"""

import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import to_http_exception
from app.core.deps import (
    OrganizationContext,
    require_rag_admin,
    require_rag_member,
    require_rag_viewer,
)
from app.core.exceptions import (
    LLMServiceError,
    RagCitationError,
    RagIngestionJobNotRetryableError,
    RagUploadTooLargeError,
    RagUploadValidationError,
)
from app.db.session import get_db
from app.models.organization import OrganizationRole
from app.rag.access import RagAccessContext
from app.rag.answer import RagAnswer
from app.rag.composition import with_optional_reranker
from app.rag.documents import Document, DocumentStatus
from app.rag.ingestion_job import IngestionJob
from app.rag.postgres_store import PostgresChunkStore
from app.repositories.rag_ingestion_job_repository import (
    RagIngestionJobRepository,
)
from app.schemas.rag import (
    RagAnswerResponse,
    RagChunkOut,
    RagCitationOut,
    RagDocumentListResponse,
    RagDocumentOut,
    RagDocumentUploadResponse,
    RagIngestionJobResponse,
    RagQueryRequest,
)
from app.services.audit_service import AuditService
from app.services.rag_document_service import RagDocumentService
from app.services.rag_ingestion_service import RagIngestionService
from app.services.rag_service import RagQueryService

router = APIRouter(tags=["rag"])
logger = logging.getLogger("app")


async def _record_audit(
    session: AsyncSession,
    *,
    context: OrganizationContext,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    detail: dict[str, object] | None = None,
) -> None:
    """尽最大努力写审计；审计失败不破坏已经完成的业务响应。"""
    try:
        await AuditService(session).record_and_commit(
            tenant_id=context.tenant_key,
            actor_user_id=context.user.id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
        )
    except Exception:
        logger.exception(
            "audit write failed",
            extra={
                "tenant_id": context.tenant_key,
                "action": action,
                "resource_type": resource_type,
            },
        )


def _to_response(answer: RagAnswer) -> RagAnswerResponse:
    """把领域对象 RagAnswer 转成稳定的 API 响应模型。"""
    return RagAnswerResponse(
        answer=answer.answer,
        citations=[
            RagCitationOut(
                label=citation.label,
                chunk_id=citation.chunk_id,
                document_id=citation.document_id,
                source=citation.source,
                start=citation.start,
                end=citation.end,
                score=citation.score,
            )
            for citation in answer.citations
        ],
        retrieved_chunk_ids=list(answer.retrieved_chunk_ids),
        refused=answer.refused,
        refusal_reason=answer.refusal_reason,
    )


def _to_upload_response(job: IngestionJob) -> RagDocumentUploadResponse:
    """上传成功后只返回任务摘要；文档内容由 worker 异步处理。"""
    assert job.created_at is not None
    return RagDocumentUploadResponse(
        job_id=job.job_id,
        status=job.status,
        filename=job.filename,
        size_bytes=job.size_bytes,
        content_sha256=job.content_sha256,
        created_at=job.created_at,
    )


def _to_job_response(job: IngestionJob) -> RagIngestionJobResponse:
    """把 ingestion job 的完整状态映射给前端轮询接口。"""
    assert job.created_at is not None
    assert job.updated_at is not None
    return RagIngestionJobResponse(
        job_id=job.job_id,
        filename=job.filename,
        content_type=job.content_type,
        size_bytes=job.size_bytes,
        status=job.status,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _to_document_out(document: Document) -> RagDocumentOut:
    """把存储层 Document 映射成列表/详情响应，并补齐版本与状态默认值。"""
    metadata = document.metadata
    raw_status = metadata.get("status", DocumentStatus.ACTIVE.value)
    return RagDocumentOut(
        document_id=document.id,
        source=document.source,
        version=int(metadata.get("version", 1)),
        status=DocumentStatus(raw_status),
        title=metadata.get("title"),
        created_at=metadata.get("created_at"),
    )


@router.post(
    "/rag/documents",
    response_model=RagDocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_rag_document(
    request: Request,
    file: UploadFile = File(...),
    context: OrganizationContext = Depends(require_rag_member),
    session: AsyncSession = Depends(get_db),
) -> RagDocumentUploadResponse:
    """接收文件并创建异步 ingestion 任务，不在请求内执行解析和 embedding。"""
    data = await file.read()
    try:
        service = RagIngestionService(
            session,
            request.app.state.rag_upload_storage,
        )
        job = await service.create_job(
            tenant_id=context.tenant_key,
            filename=file.filename or "",
            content_type=file.content_type or "",
            data=data,
        )
    except RagUploadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except RagUploadValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await _record_audit(
        session,
        context=context,
        action="rag.document.upload",
        resource_type="ingestion_job",
        resource_id=job.job_id,
        detail={
            "filename": job.filename,
            "size_bytes": job.size_bytes,
        },
    )
    return _to_upload_response(job)


@router.get(
    "/rag/documents",
    response_model=RagDocumentListResponse,
)
async def list_rag_documents(
    document_status: DocumentStatus | None = Query(default=None, alias="status"),
    context: OrganizationContext = Depends(require_rag_viewer),
    session: AsyncSession = Depends(get_db),
) -> RagDocumentListResponse:
    """列出当前组织的文档，可按 status 过滤。"""
    service = RagDocumentService(
        session,
        tenant_id=context.tenant_key,
    )
    documents = await service.list_documents(status=document_status)
    return RagDocumentListResponse(
        documents=[_to_document_out(document) for document in documents],
    )


@router.get(
    "/rag/documents/{document_id}",
    response_model=RagDocumentOut,
)
async def get_rag_document(
    document_id: str,
    context: OrganizationContext = Depends(require_rag_viewer),
    session: AsyncSession = Depends(get_db),
) -> RagDocumentOut:
    """按组织读取一份文档详情。"""
    service = RagDocumentService(
        session,
        tenant_id=context.tenant_key,
    )
    document = await service.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    return _to_document_out(document)


@router.get(
    "/rag/chunks/{chunk_id}",
    response_model=RagChunkOut,
)
async def get_rag_chunk(
    chunk_id: str,
    context: OrganizationContext = Depends(require_rag_viewer),
    session: AsyncSession = Depends(get_db),
) -> RagChunkOut:
    """按 chunk_id 读取片段原文，供前端引用回溯；带租户与文档级 ACL。"""
    access = RagAccessContext(
        tenant_key=context.tenant_key,
        actor_id=context.user.id,
        is_admin=context.role
        in {OrganizationRole.OWNER, OrganizationRole.ADMIN},
    )
    chunk = await PostgresChunkStore(
        session,
        tenant_id=context.tenant_key,
    ).get(chunk_id, access=access)
    if chunk is None:
        raise HTTPException(status_code=404, detail="chunk 不存在")
    return RagChunkOut(
        chunk_id=chunk.id,
        document_id=chunk.document_id,
        source=chunk.source,
        start=chunk.start,
        end=chunk.end,
        content=chunk.content,
    )


@router.delete(
    "/rag/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_rag_document(
    document_id: str,
    context: OrganizationContext = Depends(require_rag_admin),
    session: AsyncSession = Depends(get_db),
) -> None:
    """软删除文档并同步物理删除 chunk。"""
    service = RagDocumentService(
        session,
        tenant_id=context.tenant_key,
    )
    deleted = await service.delete_document(document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="文档不存在")

    await _record_audit(
        session,
        context=context,
        action="rag.document.delete",
        resource_type="document",
        resource_id=document_id,
    )


@router.get(
    "/rag/documents/ingestion-jobs/{job_id}",
    response_model=RagIngestionJobResponse,
)
async def get_rag_ingestion_job(
    job_id: str,
    context: OrganizationContext = Depends(require_rag_viewer),
    session: AsyncSession = Depends(get_db),
) -> RagIngestionJobResponse:
    """按组织读取 ingestion 任务状态，供前端轮询。"""
    repository = RagIngestionJobRepository(
        session,
        tenant_id=context.tenant_key,
    )
    job = await repository.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=404,
            detail="ingestion job 不存在",
        )
    return _to_job_response(job)


@router.post(
    "/rag/documents/ingestion-jobs/{job_id}/retry",
    response_model=RagIngestionJobResponse,
)
async def retry_rag_ingestion_job(
    job_id: str,
    request: Request,
    context: OrganizationContext = Depends(require_rag_member),
    session: AsyncSession = Depends(get_db),
) -> RagIngestionJobResponse:
    """把 failed 任务重新放回 pending，等待 worker 再次处理。"""
    try:
        service = RagIngestionService(
            session,
            request.app.state.rag_upload_storage,
        )
        job = await service.retry_job(
            tenant_id=context.tenant_key,
            job_id=job_id,
        )
    except RagIngestionJobNotRetryableError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="ingestion job 不存在",
        )
    await _record_audit(
        session,
        context=context,
        action="rag.ingestion_job.retry",
        resource_type="ingestion_job",
        resource_id=job.job_id,
    )
    return _to_job_response(job)


@router.post("/rag/query", response_model=RagAnswerResponse)
async def rag_query(
    rag_request: RagQueryRequest,
    request: Request,
    context: OrganizationContext = Depends(require_rag_viewer),
    session: AsyncSession = Depends(get_db),
) -> RagAnswerResponse:
    """单轮 RAG 问答：组装请求级检索器，交给 RagQueryService 编排。

    安全边界：
    - 租户来自服务端解析出的 OrganizationContext，请求体里没有 tenant_id；
    - ACL 上下文随检索器进入 SQL，权限过滤发生在排序/截断之前；
    - reranker 只是可选装饰器，未配置时直接使用 hybrid 检索结果。
    """
    try:
        # 1) 把“当前用户 + 组织”翻译成检索层能用的访问上下文。
        access = RagAccessContext(
            tenant_key=context.tenant_key,
            actor_id=context.user.id,
            is_admin=context.role
            in {OrganizationRole.OWNER, OrganizationRole.ADMIN},
        )
        # 2) 组合根创建 hybrid retriever；这里不关心 pgvector/FTS 细节。
        base_retriever = request.app.state.rag_retriever_factory(
            session,
            access,
            request.app.state.rag_embedder,
        )
        retriever = with_optional_reranker(
            base_retriever,
            request.app.state.rag_reranker,
            recall_top_k=request.app.state.rag_rerank_recall_top_k,
        )
        # 3) 生成前拒答、上下文构造、LLM 调用、引用校验都由服务层完成。
        service = RagQueryService(
            retriever=retriever,
            provider=request.app.state.llm_provider,
            context_builder=request.app.state.rag_context_builder,
        )
        answer = await service.ask(
            rag_request.question,
            top_k=rag_request.top_k,
        )
    except LLMServiceError as exc:
        raise to_http_exception(exc) from exc
    except RagCitationError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    # 审计只记录查询元数据，不记录问题原文或回答正文。
    await _record_audit(
        session,
        context=context,
        action="rag.query",
        resource_type="rag_query",
        detail={
            "top_k": rag_request.top_k,
            "refused": answer.refused,
            "citation_count": len(answer.citations),
        },
    )
    return _to_response(answer)
