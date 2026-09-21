"""Week 19 Day 4：审计日志服务测试。"""

import pytest

from app.db.session import AsyncSessionFactory
from app.models.audit import AuditLog
from app.services.audit_service import AuditService


async def test_audit_service_records_event(fresh_schema) -> None:
    async with AsyncSessionFactory() as session:
        log = await AuditService(session).record_and_commit(
            tenant_id="org-a",
            actor_user_id=None,
            action="rag.document.upload",
            resource_type="ingestion_job",
            resource_id="job-1",
            detail={"size_bytes": 10},
        )
        log_id = log.id

    async with AsyncSessionFactory() as session:
        stored = await session.get(AuditLog, log_id)
        assert stored is not None
        assert stored.tenant_id == "org-a"
        assert stored.action == "rag.document.upload"
        assert stored.resource_id == "job-1"
        assert stored.detail == {"size_bytes": 10}


async def test_audit_service_rejects_sensitive_detail(fresh_schema) -> None:
    async with AsyncSessionFactory() as session:
        with pytest.raises(ValueError, match="not allowed"):
            await AuditService(session).record(
                tenant_id="org-a",
                actor_user_id=None,
                action="rag.query",
                resource_type="rag_query",
                detail={"question": "secret question"},
            )


async def test_audit_service_rejects_non_json_detail(fresh_schema) -> None:
    async with AsyncSessionFactory() as session:
        with pytest.raises(ValueError, match="JSON serializable"):
            await AuditService(session).record(
                tenant_id="org-a",
                actor_user_id=None,
                action="rag.query",
                resource_type="rag_query",
                detail={"bad": object()},
            )
