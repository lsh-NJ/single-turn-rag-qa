import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from dotenv import load_dotenv

from app.core.exceptions import InvalidTokenError
from app.core.security import create_access_token, decode_access_token
from app.db.session import AsyncSessionFactory
from app.repositories.user_repository import UserRepository

load_dotenv()
JWT_SECRET = os.environ["JWT_SECRET"]


async def test_create_token_valid():
    token = create_access_token(1)
    user_id: int = decode_access_token(token)
    assert user_id == 1


async def test_token_expired():
    token = create_access_token(1, -1)

    with pytest.raises(InvalidTokenError) as exc_info:
        decode_access_token(token)

    assert str(exc_info.value) == "认证超时"


async def test_fake_secret_token():
    payload = {
        "sub": "1",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }

    fake_token = jwt.encode(
        payload,
        "37105b0c30fec67c72f89f7e1c9d78dees4e0f8b8d8a95d3c34e7vb610b3ce11",
        algorithm="HS256",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(fake_token)


async def test_fake_id_token(fresh_schema):
    payload = {
        "sub": "-1",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }

    token = jwt.encode(
        payload,
        JWT_SECRET,
        algorithm="HS256",
    )

    user_id = decode_access_token(token)
    async with AsyncSessionFactory() as session:
        user_repository = UserRepository(session)
        user = await user_repository.get_by_id(user_id)
        assert user is None
