"""Week 17 Day 4：文档列表、详情与删除同步的 API 验收。"""

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.rag.chunking import Chunk
from app.rag.documents import Document, DocumentStatus
from app.rag.ingestion_processor import PostgresIngestionProcessor
from app.rag.postgres_dense import PostgresDenseRetriever
from app.rag.postgres_store import PostgresChunkStore, PostgresDocumentStore
from app.tests.fakes import DeterministicEmbedder
from app.workers.rag_ingestion_worker import RagIngestionWorker


async def _create_active_document(
    *,
    tenant_id: str,
    document_id: str,
    source: str,
    content: str,
) -> None:
    embedder = DeterministicEmbedder()
    async with AsyncSessionFactory() as session:
        await PostgresDocumentStore(session, tenant_id=tenant_id).save(
            Document(
                id=document_id,
                source=source,
                content=content,
                metadata={
                    "version": 1,
                    "status": DocumentStatus.ACTIVE.value,
                    "title": "测试文档",
                },
            )
        )
        await session.commit()

    chunk = Chunk(
        id=f"{document_id}::chunk-0-{len(content)}",
        document_id=document_id,
        source=source,
        content=content,
        metadata={},
        start=0,
        end=len(content),
    )
    async with AsyncSessionFactory() as session:
        await PostgresChunkStore(session, tenant_id=tenant_id).save_chunks(
            document_id,
            [chunk],
            embedder=embedder.embed_query,
        )
        await session.commit()


async def test_list_and_get_documents_are_tenant_scoped(
    client,
    create_test_user,
) -> None:
    owner = await create_test_user("doc-list-owner")
    other = await create_test_user("doc-list-other")
    owner_headers = {
        "Authorization": f"Bearer {create_access_token(owner.id)}"
    }
    other_headers = {
        "Authorization": f"Bearer {create_access_token(other.id)}"
    }
    owner_tenant = f"user:{owner.id}"
    other_tenant = f"user:{other.id}"

    await _create_active_document(
        tenant_id=owner_tenant,
        document_id="owner-doc::v1",
        source="owner.md",
        content="owner document",
    )
    await _create_active_document(
        tenant_id=other_tenant,
        document_id="other-doc::v1",
        source="other.md",
        content="other document",
    )

    list_response = await client.get(
        "/rag/documents",
        headers=owner_headers,
    )
    assert list_response.status_code == 200
    body = list_response.json()
    assert [item["document_id"] for item in body["documents"]] == [
        "owner-doc::v1"
    ]

    detail_response = await client.get(
        "/rag/documents/owner-doc::v1",
        headers=owner_headers,
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["source"] == "owner.md"
    assert detail_response.json()["status"] == "active"

    cross_tenant = await client.get(
        "/rag/documents/owner-doc::v1",
        headers=other_headers,
    )
    assert cross_tenant.status_code == 404


async def test_delete_document_removes_chunks_and_is_idempotent(
    client,
    create_test_user,
) -> None:
    user = await create_test_user("doc-delete-owner")
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    tenant_id = f"user:{user.id}"
    document_id = "delete-me::v1"

    await _create_active_document(
        tenant_id=tenant_id,
        document_id=document_id,
        source="delete.md",
        content="delete this document",
    )

    delete_response = await client.delete(
        f"/rag/documents/{document_id}",
        headers=headers,
    )
    assert delete_response.status_code == 204

    detail_response = await client.get(
        f"/rag/documents/{document_id}",
        headers=headers,
    )
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "deleted"

    async with AsyncSessionFactory() as session:
        chunks = await PostgresChunkStore(
            session,
            tenant_id=tenant_id,
        ).list_chunks_by_document(document_id)
        assert chunks == ()

        hits = await PostgresDenseRetriever(
            session,
            tenant_id=tenant_id,
            embedder=DeterministicEmbedder().embed_query,
        ).search("delete", top_k=5)
        assert hits == ()

    second_delete = await client.delete(
        f"/rag/documents/{document_id}",
        headers=headers,
    )
    assert second_delete.status_code == 204


async def test_delete_document_is_tenant_scoped(
    client,
    create_test_user,
) -> None:
    owner = await create_test_user("doc-delete-owner-2")
    other = await create_test_user("doc-delete-other-2")
    owner_headers = {
        "Authorization": f"Bearer {create_access_token(owner.id)}"
    }
    other_headers = {
        "Authorization": f"Bearer {create_access_token(other.id)}"
    }
    tenant_id = f"user:{owner.id}"

    await _create_active_document(
        tenant_id=tenant_id,
        document_id="owner-delete::v1",
        source="owner-delete.md",
        content="owner document",
    )

    owner_list = await client.get("/rag/documents", headers=owner_headers)
    assert owner_list.status_code == 200
    assert owner_list.json()["documents"][0]["document_id"] == "owner-delete::v1"

    response = await client.delete(
        "/rag/documents/owner-delete::v1",
        headers=other_headers,
    )
    assert response.status_code == 404


async def test_reupload_same_content_restores_deleted_document(
    client,
    create_test_user,
    rag_upload_storage,
) -> None:
    user = await create_test_user("doc-restore-owner")
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    tenant_id = f"user:{user.id}"
    document_id = "restore-me::v1"
    content = "same content"

    await _create_active_document(
        tenant_id=tenant_id,
        document_id=document_id,
        source="restore.md",
        content=content,
    )

    delete_response = await client.delete(
        f"/rag/documents/{document_id}",
        headers=headers,
    )
    assert delete_response.status_code == 204

    upload_response = await client.post(
        "/rag/documents",
        headers=headers,
        files={"file": ("restore.md", content.encode(), "text/markdown")},
    )
    assert upload_response.status_code == 202
    job_id = upload_response.json()["job_id"]

    worker = RagIngestionWorker(
        processor=PostgresIngestionProcessor(
            storage=rag_upload_storage,
            embedder=DeterministicEmbedder(),
        ),
    )
    assert await worker.run_once() is True

    async with AsyncSessionFactory() as session:
        document = await PostgresDocumentStore(
            session,
            tenant_id=tenant_id,
        ).get(document_id)
        assert document is not None
        assert document.metadata["status"] == "active"
        chunks = await PostgresChunkStore(
            session,
            tenant_id=tenant_id,
        ).list_chunks_by_document(document_id)
        assert len(chunks) >= 1

        job_response = await client.get(
            f"/rag/documents/ingestion-jobs/{job_id}",
            headers=headers,
        )
        assert job_response.status_code == 200
        assert job_response.json()["status"] == "succeeded"
