"""Week 19 Day 3：文档 ACL 在检索 SQL 层的过滤验收。"""

from collections.abc import Sequence

import pytest

from app.db.session import AsyncSessionFactory
from app.models.rag import (
    RagChunk,
    RagDocument,
    RagDocumentAcl,
)
from app.rag.access import RagAccessContext
from app.rag.postgres_dense import PostgresDenseRetriever
from app.rag.postgres_fts import PostgresFullTextRetriever
from app.tests.fakes import DeterministicEmbedder


def _embedding(text: str) -> list[float]:
    return DeterministicEmbedder().embed_query(text)


async def _seed_document(
    *,
    tenant_id: str,
    document_id: str,
    content: str,
    visibility: str = "organization",
    owner_user_id: int | None = None,
    acl_user_ids: Sequence[int] = (),
) -> None:
    async with AsyncSessionFactory() as session:
        document = RagDocument(
            tenant_id=tenant_id,
            document_id=document_id,
            source=f"docs/{document_id}.md",
            content=content,
            content_hash=f"hash-{document_id}",
            status="active",
            visibility=visibility,
            owner_user_id=owner_user_id,
        )
        session.add(document)
        await session.flush()
        session.add(
            RagChunk(
                tenant_id=tenant_id,
                chunk_id=f"{document_id}::chunk-0-{len(content)}",
                document_id=document_id,
                source=str(document.source),
                content=content,
                chunk_metadata={},
                start=0,
                end=len(content),
                embedding=_embedding(content),
            )
        )
        for user_id in acl_user_ids:
            session.add(
                RagDocumentAcl(
                    tenant_id=tenant_id,
                    document_id=document_id,
                    user_id=user_id,
                    permission="read",
                )
            )
        await session.commit()


@pytest.mark.parametrize("retriever_kind", ["dense", "fts"])
async def test_document_acl_filters_before_ranking(
    fresh_schema,
    retriever_kind: str,
) -> None:
    tenant_id = "org-acl"
    await _seed_document(
        tenant_id=tenant_id,
        document_id="public-doc::v1",
        content="公开制度：所有人都可以查看。",
    )
    await _seed_document(
        tenant_id=tenant_id,
        document_id="secret-doc::v1",
        content="秘密制度：只有授权人可以查看。",
        visibility="restricted",
        owner_user_id=1,
        acl_user_ids=(2,),
    )

    async with AsyncSessionFactory() as session:
        if retriever_kind == "dense":
            retriever = PostgresDenseRetriever(
                session,
                tenant_id=tenant_id,
                embedder=_embedding,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=3,
                    is_admin=False,
                ),
            )
        else:
            retriever = PostgresFullTextRetriever(
                session,
                tenant_id=tenant_id,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=3,
                    is_admin=False,
                ),
            )

        hits = await retriever.search("制度", top_k=10)
        assert [hit.chunk.document_id for hit in hits] == ["public-doc::v1"]

        # owner 可以看到 restricted 文档
        owner_retriever = (
            PostgresDenseRetriever(
                session,
                tenant_id=tenant_id,
                embedder=_embedding,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=1,
                ),
            )
            if retriever_kind == "dense"
            else PostgresFullTextRetriever(
                session,
                tenant_id=tenant_id,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=1,
                ),
            )
        )
        owner_hits = await owner_retriever.search("制度", top_k=10)
        assert {hit.chunk.document_id for hit in owner_hits} == {
            "public-doc::v1",
            "secret-doc::v1",
        }

        # 显式 ACL 用户 2 可以看到 restricted 文档
        acl_retriever = (
            PostgresDenseRetriever(
                session,
                tenant_id=tenant_id,
                embedder=_embedding,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=2,
                ),
            )
            if retriever_kind == "dense"
            else PostgresFullTextRetriever(
                session,
                tenant_id=tenant_id,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=2,
                ),
            )
        )
        acl_hits = await acl_retriever.search("制度", top_k=10)
        assert {hit.chunk.document_id for hit in acl_hits} == {
            "public-doc::v1",
            "secret-doc::v1",
        }

        # admin 可以看到全部
        admin_retriever = (
            PostgresDenseRetriever(
                session,
                tenant_id=tenant_id,
                embedder=_embedding,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=99,
                    is_admin=True,
                ),
            )
            if retriever_kind == "dense"
            else PostgresFullTextRetriever(
                session,
                tenant_id=tenant_id,
                access=RagAccessContext(
                    tenant_key=tenant_id,
                    actor_id=99,
                    is_admin=True,
                ),
            )
        )
        admin_hits = await admin_retriever.search("制度", top_k=10)
        assert {hit.chunk.document_id for hit in admin_hits} == {
            "public-doc::v1",
            "secret-doc::v1",
        }
