"""Week 19 Day 5：RAG 安全边界与 ACL 生命周期验收。"""

from sqlalchemy import select

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.models.organization import Membership, Organization
from app.models.rag import RagChunk, RagDocument, RagDocumentAcl
from app.models.user import User
from app.tests.fakes import DeterministicEmbedder


async def _create_user_without_organization(username: str) -> User:
    async with AsyncSessionFactory() as session:
        user = User(
            username=username,
            password_hash="test-password-hash",
        )
        session.add(user)
        await session.commit()
        return user


async def _add_membership(
    *,
    organization_id: int,
    user_id: int,
    role: str,
) -> None:
    async with AsyncSessionFactory() as session:
        session.add(
            Membership(
                organization_id=organization_id,
                user_id=user_id,
                role=role,
            )
        )
        await session.commit()


async def _owner_organization_id(owner_user_id: int) -> int:
    async with AsyncSessionFactory() as session:
        result = await session.execute(
            select(Organization)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == owner_user_id)
        )
        return result.scalar_one().id


async def _seed_restricted_document(
    *,
    tenant_id: str,
    document_id: str,
    content: str,
    owner_user_id: int,
    acl_user_id: int | None = None,
) -> None:
    embedding = DeterministicEmbedder().embed_query(content)
    async with AsyncSessionFactory() as session:
        document = RagDocument(
            tenant_id=tenant_id,
            document_id=document_id,
            source=f"secret/{document_id}.md",
            content=content,
            content_hash=f"secret-hash-{document_id}",
            status="active",
            visibility="restricted",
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
                embedding=embedding,
            )
        )
        if acl_user_id is not None:
            session.add(
                RagDocumentAcl(
                    tenant_id=tenant_id,
                    document_id=document_id,
                    user_id=acl_user_id,
                    permission="read",
                )
            )
        await session.commit()


def _headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


async def test_restricted_document_hidden_from_other_org_member(
    client,
    create_test_user,
) -> None:
    owner = await create_test_user("security-owner")
    member = await _create_user_without_organization("security-member")
    organization_id = await _owner_organization_id(owner.id)
    await _add_membership(
        organization_id=organization_id,
        user_id=member.id,
        role="member",
    )
    tenant_id = f"user:{owner.id}"
    await _seed_restricted_document(
        tenant_id=tenant_id,
        document_id="secret-doc::v1",
        content="秘密制度：仅 owner 可见。",
        owner_user_id=owner.id,
    )

    member_response = await client.post(
        "/rag/query",
        json={"question": "秘密制度是什么？"},
        headers=_headers(member),
    )
    assert member_response.status_code == 200
    assert member_response.json()["refused"] is True
    assert member_response.json()["retrieved_chunk_ids"] == []


async def test_owner_can_read_restricted_document(
    client,
    create_test_user,
    llm_provider,
) -> None:
    owner = await create_test_user("security-owner-2")
    tenant_id = f"user:{owner.id}"
    await _seed_restricted_document(
        tenant_id=tenant_id,
        document_id="secret-doc-2::v1",
        content="秘密制度：仅 owner 可见。",
        owner_user_id=owner.id,
    )
    llm_provider.complete_result = "秘密制度仅 owner 可见 [1]。"

    response = await client.post(
        "/rag/query",
        json={"question": "秘密制度是什么？"},
        headers=_headers(owner),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["citations"][0]["document_id"] == "secret-doc-2::v1"


async def test_explicit_acl_user_can_read_restricted_document(
    client,
    create_test_user,
    llm_provider,
) -> None:
    owner = await create_test_user("security-owner-3")
    reader = await _create_user_without_organization("security-reader-3")
    organization_id = await _owner_organization_id(owner.id)
    await _add_membership(
        organization_id=organization_id,
        user_id=reader.id,
        role="viewer",
    )
    tenant_id = f"user:{owner.id}"
    await _seed_restricted_document(
        tenant_id=tenant_id,
        document_id="secret-doc-3::v1",
        content="秘密制度：授权用户可以查看。",
        owner_user_id=owner.id,
        acl_user_id=reader.id,
    )
    llm_provider.complete_result = "授权用户可以查看 [1]。"

    response = await client.post(
        "/rag/query",
        json={"question": "秘密制度是什么？"},
        headers=_headers(reader),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["citations"][0]["document_id"] == "secret-doc-3::v1"


async def test_org_admin_can_read_restricted_document(
    client,
    create_test_user,
    llm_provider,
) -> None:
    owner = await create_test_user("security-owner-4")
    admin = await _create_user_without_organization("security-admin-4")
    organization_id = await _owner_organization_id(owner.id)
    await _add_membership(
        organization_id=organization_id,
        user_id=admin.id,
        role="admin",
    )
    tenant_id = f"user:{owner.id}"
    await _seed_restricted_document(
        tenant_id=tenant_id,
        document_id="secret-doc-4::v1",
        content="秘密制度：管理员可以查看。",
        owner_user_id=owner.id,
    )
    llm_provider.complete_result = "管理员可以查看 [1]。"

    response = await client.post(
        "/rag/query",
        json={"question": "秘密制度是什么？"},
        headers=_headers(admin),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["citations"][0]["document_id"] == "secret-doc-4::v1"
