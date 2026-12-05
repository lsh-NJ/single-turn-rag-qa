import asyncio
import os
from pathlib import Path

import httpx
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import text

from alembic import command

load_dotenv()
os.environ["POSTGRES_DB"] = os.environ["POSTGRES_TEST_DB"]

if not os.environ["POSTGRES_DB"].endswith("_test"):
    raise RuntimeError(
        f"测试库名必须以 _test 结尾，当前是 {os.environ['POSTGRES_DB']}"
    )


import pytest  # noqa: E402

from app.core.security import create_access_token  # noqa: E402
from app.db.session import AsyncSessionFactory, engine, get_db  # noqa: E402
from app.llm.tokenization import ContextBudget  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.organization import (  # noqa: E402
    Membership,
    Organization,
    OrganizationRole,
)
from app.models.user import User  # noqa: E402
from app.rag.context_builder import RagContextBuilder  # noqa: E402
from app.rag.upload_storage import LocalFileStorage  # noqa: E402
from app.tests.fakes import (  # noqa: E402
    ContentLengthTokenCounter,
    DeterministicEmbedder,
    FakeLLMProvider,
)

# 这是一个固定的有效 bcrypt 哈希，只用于构造不关心密码流程的测试用户。
# 注册/登录测试仍会调用真实的 hash_password / verify_password。
TEST_PASSWORD_HASH = "$2b$12$D6pRJxwBIEpO4eR/l/7OVOmJotevDNKnZxC2.0ebLckx9bpookcpu"


def _upgrade_head() -> None:
    # 绝对路径，不依赖“当前目录刚好是项目根目录”
    ini_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    cfg = Config(str(ini_path))
    command.upgrade(cfg, "head")


async def _recreate_schema_and_upgrade() -> None:
    async with engine.begin() as conn:
        # 测试库已在模块加载时 fail-closed 校验；这里才允许重建 schema。
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    await asyncio.to_thread(_upgrade_head)


@pytest.fixture(scope="session")
async def migrated_schema():
    """整个测试会话只从空库跑一次迁移，确保日常用例使用真实迁移后的结构。"""
    await _recreate_schema_and_upgrade()
    yield


@pytest.fixture
async def fresh_schema(migrated_schema):
    """每个用例清空业务数据。"""
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE memberships, organizations, audit_logs, "
                "users, rag_ingestion_jobs, rag_document_acl, "
                "rag_chunks, rag_documents "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield


@pytest.fixture(scope="module")
async def upgraded_empty_schema():
    """迁移测试专用：从空 schema 升级到 head，一次即可。"""
    await _recreate_schema_and_upgrade()
    yield


@pytest.fixture
def create_test_user(fresh_schema):
    """创建已认证场景需要的用户、个人组织和 owner membership。"""
    async def _create(
        username: str,
        role: str = "user",
        organization_role: str = OrganizationRole.OWNER.value,
    ) -> User:
        async with AsyncSessionFactory() as session:
            user = User(
                username=username,
                password_hash=TEST_PASSWORD_HASH,
                role=role,
            )
            session.add(user)
            await session.flush()
            organization = Organization(
                tenant_key=f"user:{user.id}",
                name=f"{username} 的个人知识库",
            )
            session.add(organization)
            await session.flush()
            session.add(
                Membership(
                    organization_id=organization.id,
                    user_id=user.id,
                    role=organization_role,
                )
            )
            await session.commit()
            return user

    return _create


@pytest.fixture
def llm_provider() -> FakeLLMProvider:
    """测试必须显式注入 provider，绝不自动连接真实模型。"""
    return FakeLLMProvider()


@pytest.fixture
def rag_context_builder() -> RagContextBuilder:
    """测试显式注入稳定、宽裕的预算，不加载生产 tokenizer。"""
    return RagContextBuilder(
        ContentLengthTokenCounter(),
        ContextBudget(context_window=1_000_000, output_reserve=1),
    )


@pytest.fixture
def rag_upload_storage(tmp_path) -> LocalFileStorage:
    """每个测试用独立临时目录，避免上传文件跨用例污染。"""
    return LocalFileStorage(tmp_path / "rag_uploads")


@pytest.fixture
async def client(
    fresh_schema,
    llm_provider,
    rag_context_builder,
    rag_upload_storage,
):
    async def override_get_db():
        async with AsyncSessionFactory() as session:
            yield session

    test_app = create_app(
        llm_provider=llm_provider,
        rag_context_builder=rag_context_builder,
        rag_embedder=DeterministicEmbedder(),
        rag_upload_storage=rag_upload_storage,
        rag_reranker=None,
        rag_reranker_configured=True,
    )
    test_app.dependency_overrides[get_db] = override_get_db
    async with test_app.router.lifespan_context(test_app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=test_app),
            base_url="http://testserver",
        ) as test_client:
            yield test_client
    test_app.dependency_overrides.clear()


@pytest.fixture
async def test_user_id(create_test_user) -> int:
    """为 Repository/Service 测试创建明确的资源所有者。"""
    user = await create_test_user("test-owner")
    return user.id


@pytest.fixture
async def auth_headers(client, create_test_user) -> dict[str, str]:
    """为受保护接口测试提供有效 JWT，认证接口另有专门的真实 bcrypt 用例。"""
    user = await create_test_user("api-user")
    token = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}
