"""Week 19 Day 4：RAG API 审计写入验收。"""

from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.models.audit import AuditLog


async def test_upload_and_query_write_audit_logs(
    client,
    create_test_user,
) -> None:
    user = await create_test_user("audit-user")
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    upload_response = await client.post(
        "/rag/documents",
        headers=headers,
        files={"file": ("audit.md", b"# audit", "text/markdown")},
    )
    assert upload_response.status_code == 202

    query_response = await client.post(
        "/rag/query",
        json={"question": "审计问题不应写入 detail"},
        headers=headers,
    )
    assert query_response.status_code == 200

    async with AsyncSessionFactory() as session:
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.actor_user_id == user.id)
            .order_by(AuditLog.id)
        )
        logs = list(result.scalars())

    assert [log.action for log in logs] == [
        "rag.document.upload",
        "rag.query",
    ]
    assert logs[0].resource_type == "ingestion_job"
    assert logs[1].resource_type == "rag_query"
    serialized_detail = str(logs[1].detail)
    assert "审计问题" not in serialized_detail
