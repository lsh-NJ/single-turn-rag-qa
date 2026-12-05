import pytest

from app.core.security import create_access_token
from app.db.session import AsyncSessionFactory
from app.models.user import User


@pytest.mark.parametrize(
    ("method", "path", "json_body"),
    [
        ("GET", "/rag/documents", None),
        ("GET", "/rag/chunks/chunk-1", None),
        ("POST", "/rag/query", {"question": "未认证"}),
        ("GET", "/users", None),
    ],
)
async def test_resource_endpoints_require_token(client, method, path, json_body):
    response = await client.request(method, path, json=json_body)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_invalid_token_returns_401(client):
    response = await client.get(
        "/rag/documents",
        headers={"Authorization": "Bearer forged-token"},
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_inactive_user_token_returns_401(client):
    async with AsyncSessionFactory() as session:
        user = User(
            username="inactive-token",
            password_hash="unused-valid-test-hash",
            is_active=False,
        )
        session.add(user)
        await session.commit()
        user_id = user.id

    response = await client.get(
        "/rag/documents",
        headers={"Authorization": f"Bearer {create_access_token(user_id)}"},
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
