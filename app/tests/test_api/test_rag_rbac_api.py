"""Week 19 Day 2：RAG 组织角色 RBAC 验收。"""

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.models.user import User


async def test_viewer_can_read_but_cannot_write(client, create_test_user) -> None:
    user = await create_test_user(
        "rag-viewer",
        organization_role="viewer",
    )
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    list_response = await client.get("/rag/documents", headers=headers)
    assert list_response.status_code == 200

    query_response = await client.post(
        "/rag/query",
        json={"question": "没有资料的制度"},
        headers=headers,
    )
    assert query_response.status_code == 200
    assert query_response.json()["refused"] is True

    upload_response = await client.post(
        "/rag/documents",
        headers=headers,
        files={"file": ("viewer.md", b"# viewer", "text/markdown")},
    )
    assert upload_response.status_code == 403

    delete_response = await client.delete(
        "/rag/documents/not-found",
        headers=headers,
    )
    assert delete_response.status_code == 403


async def test_member_can_upload_but_cannot_delete(
    client,
    create_test_user,
) -> None:
    user = await create_test_user(
        "rag-member",
        organization_role="member",
    )
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    upload_response = await client.post(
        "/rag/documents",
        headers=headers,
        files={"file": ("member.md", b"# member", "text/markdown")},
    )
    assert upload_response.status_code == 202

    delete_response = await client.delete(
        "/rag/documents/not-found",
        headers=headers,
    )
    assert delete_response.status_code == 403


async def test_admin_can_delete_document(client, create_test_user) -> None:
    user = await create_test_user(
        "rag-admin",
        organization_role="admin",
    )
    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}

    async with AsyncSessionFactory() as session:
        from app.models.rag import RagDocument

        session.add(
            RagDocument(
                tenant_id=f"user:{user.id}",
                document_id="admin-doc::v1",
                source="admin.md",
                content="admin content",
                content_hash="admin-hash",
            )
        )
        await session.commit()

    delete_response = await client.delete(
        "/rag/documents/admin-doc::v1",
        headers=headers,
    )
    assert delete_response.status_code == 204


async def test_user_without_organization_gets_403(client) -> None:
    async with AsyncSessionFactory() as session:
        user = User(
            username="no-organization",
            password_hash="test-password-hash",
        )
        session.add(user)
        await session.commit()

    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    response = await client.get("/rag/documents", headers=headers)

    assert response.status_code == 403
    assert response.json()["detail"] == "用户不属于任何组织"
