"""添加 organizations / memberships，并回填旧用户的个人组织。

Week 19 Day1：
- 每个 user 在迁移时获得一个个人 organization；
- tenant_key 使用 `user:{user_id}`，与 Week17/18 已有 RAG 数据兼容；
- 该用户以 owner 身份加入这个 organization。

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
Create Date: 2026-09-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4f5a6b7c8d9"
down_revision: str | Sequence[str] | None = "d3e4f5a6b7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
        sa.Column("tenant_key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(tenant_key) > 0",
            name=op.f("ck_organizations_tenant_key_nonempty"),
        ),
        sa.CheckConstraint(
            "length(name) > 0",
            name=op.f("ck_organizations_name_nonempty"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizations")),
        sa.UniqueConstraint(
            "tenant_key",
            name=op.f("uq_organizations_tenant_key"),
        ),
    )

    op.create_table(
        "memberships",
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "role",
            sa.String(length=16),
            server_default=sa.text("'member'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('owner', 'admin', 'member', 'viewer')",
            name=op.f("ck_memberships_role"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_memberships_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_memberships_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "organization_id",
            "user_id",
            name=op.f("pk_memberships"),
        ),
    )
    op.create_index(
        op.f("ix_memberships_user_id"),
        "memberships",
        ["user_id"],
        unique=False,
    )

    # 回填：每个已有用户一个个人组织，tenant_key 保持与旧 RAG 数据兼容。
    op.execute(
        """
        INSERT INTO organizations (tenant_key, name, created_at)
        SELECT 'user:' || u.id, u.username || ' 的个人知识库', now()
        FROM users AS u
        ON CONFLICT (tenant_key) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO memberships (organization_id, user_id, role, created_at)
        SELECT o.id, u.id, 'owner', now()
        FROM users AS u
        JOIN organizations AS o
          ON o.tenant_key = 'user:' || u.id
        ON CONFLICT (organization_id, user_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_memberships_user_id"),
        table_name="memberships",
    )
    op.drop_table("memberships")
    op.drop_table("organizations")
