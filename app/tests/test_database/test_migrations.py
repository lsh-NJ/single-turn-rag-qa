import asyncio
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from alembic import command
from app.db.session import engine


def _alembic_config() -> Config:
    # app/tests/test_database/test_migrations.py 的 parents[3] 是项目根目录
    ini_path = Path(__file__).resolve().parents[3] / "alembic.ini"
    return Config(str(ini_path))


def _head_revision() -> str | None:
    scripts = ScriptDirectory.from_config(_alembic_config())
    return scripts.get_current_head()


# 目标：空库 upgrade head 后，业务表全部存在
async def test_empty_schema_upgrade_creates_all_tables(upgraded_empty_schema):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public'"
            )
        )
        tables = {row[0] for row in rows}

    assert {
        "users",
        "organizations",
        "memberships",
        "audit_logs",
        "rag_documents",
        "rag_chunks",
        "rag_document_acl",
        "rag_ingestion_jobs",
        "alembic_version",
    } <= tables


# 目标：多轮 chat 已废弃，空库迁移后不应再创建 conversations / messages
async def test_empty_schema_has_no_legacy_chat_tables(upgraded_empty_schema):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public'"
            )
        )
        tables = {row[0] for row in rows}

    assert "conversations" not in tables
    assert "messages" not in tables


# 目标：迁移完成后 alembic_version 与代码最新版本一致
async def test_alembic_version_is_at_head(upgraded_empty_schema):
    async with engine.connect() as conn:
        version = (
            await conn.execute(
                text("SELECT version_num FROM alembic_version")
            )
        ).scalar_one()

    assert version == _head_revision()


async def test_migration_backfill_user_is_inactive(upgraded_empty_schema):
    async with engine.connect() as conn:
        is_active = (
            await conn.execute(
                text("SELECT is_active FROM users WHERE username = 'default'")
            )
        ).scalar_one()

    assert is_active is False


# 目标：ORM 模型与迁移 head 一致，不存在遗漏的新迁移
async def test_models_match_migration_head(upgraded_empty_schema):
    await asyncio.to_thread(command.check, _alembic_config())


async def test_organization_migration_backfills_personal_membership(
    upgraded_empty_schema,
):
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT u.id, o.tenant_key, m.role "
                "FROM users AS u "
                "LEFT JOIN organizations AS o "
                "  ON o.tenant_key = 'user:' || u.id "
                "LEFT JOIN memberships AS m "
                "  ON m.organization_id = o.id AND m.user_id = u.id"
            )
        )
        backfilled = list(rows)

    assert backfilled
    for user_id, tenant_key, role in backfilled:
        assert tenant_key == f"user:{user_id}"
        assert role == "owner"
