"""引用回溯接口 `GET /rag/chunks/{chunk_id}` 的验收。"""

from sqlalchemy import text

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.models.organization import OrganizationRole
from app.rag.chunking import Chunk
from app.rag.documents import Document
from app.rag.postgres_store import PostgresChunkStore, PostgresDocumentStore


async def _seed_chunk(
    *,
    tenant_id: str,
    document_id: str,
    chunk_id: str,
    content: str,
    visibility: str = "organization",
    owner_user_id: int | None = None,
) -> None:
    source = f"docs/{document_id}.md"
    async with AsyncSessionFactory() as session:
        await PostgresDocumentStore(session, tenant_id=tenant_id).save(
            Document(
                id=document_id,
                source=source,
                content=content,
                metadata={"version": 1},
            )
        )
        await PostgresChunkStore(session, tenant_id=tenant_id).save_chunks(
            document_id,
            [
                Chunk(
                    id=chunk_id,
                    document_id=document_id,
                    source=source,
                    content=content,
                    metadata={},
                    start=0,
                    end=len(content),
                )
            ],
        )
        if visibility != "organization" or owner_user_id is not None:
            await session.execute(
                text(
                    "UPDATE rag_documents "
                    "SET visibility = :visibility, owner_user_id = :owner "
                    "WHERE tenant_id = :tenant_id AND document_id = :document_id"
                ),
                {
                    "visibility": visibility,
                    "owner": owner_user_id,
                    "tenant_id": tenant_id,
                    "document_id": document_id,
                },
            )
        await session.commit()


def _headers_for(user_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


async def test_get_chunk_requires_auth(client) -> None:
    response = await client.get("/rag/chunks/chunk-1")

    assert response.status_code == 401


async def test_get_chunk_returns_original_text(
    client,
    create_test_user,
) -> None:
    user = await create_test_user("chunk-reader")
    tenant_id = f"user:{user.id}"
    content = "退款需要先提交申请，审核通过后退款到账。"
    await _seed_chunk(
        tenant_id=tenant_id,
        document_id="doc-refund",
        chunk_id="doc-refund::v1::chunk-0",
        content=content,
    )

    response = await client.get(
        "/rag/chunks/doc-refund::v1::chunk-0",
        headers=_headers_for(user.id),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["chunk_id"] == "doc-refund::v1::chunk-0"
    assert body["document_id"] == "doc-refund"
    assert body["source"] == "docs/doc-refund.md"
    assert body["start"] == 0
    assert body["end"] == len(content)
    assert body["content"] == content


async def test_get_chunk_unknown_returns_404(
    client,
    create_test_user,
) -> None:
    user = await create_test_user("chunk-reader-2")

    response = await client.get(
        "/rag/chunks/does-not-exist",
        headers=_headers_for(user.id),
    )

    assert response.status_code == 404


async def test_get_chunk_is_tenant_scoped(
    client,
    create_test_user,
) -> None:
    user = await create_test_user("chunk-reader-3")
    await _seed_chunk(
        tenant_id="user:999999",
        document_id="doc-other",
        chunk_id="doc-other::v1::chunk-0",
        content="其他租户的内容",
    )

    response = await client.get(
        "/rag/chunks/doc-other::v1::chunk-0",
        headers=_headers_for(user.id),
    )

    assert response.status_code == 404


async def test_get_chunk_respects_document_acl(
    client,
    create_test_user,
) -> None:
    member = await create_test_user(
        "chunk-member",
        organization_role=OrganizationRole.MEMBER.value,
    )
    await _seed_chunk(
        tenant_id=f"user:{member.id}",
        document_id="doc-secret",
        chunk_id="doc-secret::v1::chunk-0",
        content="仅限有权限的用户查看",
        visibility="restricted",
        owner_user_id=999999,
    )

    denied = await client.get(
        "/rag/chunks/doc-secret::v1::chunk-0",
        headers=_headers_for(member.id),
    )
    assert denied.status_code == 404


async def test_get_chunk_admin_can_read_restricted_document(
    client,
    create_test_user,
) -> None:
    admin = await create_test_user(
        "chunk-admin",
        organization_role=OrganizationRole.ADMIN.value,
    )
    await _seed_chunk(
        tenant_id=f"user:{admin.id}",
        document_id="doc-secret",
        chunk_id="doc-secret::v1::chunk-0",
        content="管理员可读",
        visibility="restricted",
        owner_user_id=999999,
    )

    response = await client.get(
        "/rag/chunks/doc-secret::v1::chunk-0",
        headers=_headers_for(admin.id),
    )

    assert response.status_code == 200
    assert response.json()["content"] == "管理员可读"
