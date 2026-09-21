"""添加文档级 ACL 与可见性字段。

Week 19 Day3：
- rag_documents.visibility: organization / restricted；
- rag_documents.owner_user_id：文档所有者；
- rag_document_acl：文档级 read / manage 授权。
已有文档默认 organization 可见，保持向后兼容。

Revision ID: f5a6b7c8d9e0
Revises: e4f5a6b7c8d9
Create Date: 2026-09-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f5a6b7c8d9e0"
down_revision: str | Sequence[str] | None = "e4f5a6b7c8d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rag_documents",
        sa.Column(
            "visibility",
            sa.String(length=16),
            server_default=sa.text("'organization'"),
            nullable=False,
        ),
    )
    op.add_column(
        "rag_documents",
        sa.Column("owner_user_id", sa.BigInteger(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_rag_documents_visibility"),
        "rag_documents",
        "visibility IN ('organization', 'restricted')",
    )

    op.create_table(
        "rag_document_acl",
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=255), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("permission", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "permission IN ('read', 'manage')",
            name=op.f("ck_rag_document_acl_permission"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "document_id"],
            ["rag_documents.tenant_id", "rag_documents.document_id"],
            name=op.f("fk_rag_document_acl_document"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "tenant_id",
            "document_id",
            "user_id",
            "permission",
            name=op.f("pk_rag_document_acl"),
        ),
    )
    op.create_index(
        op.f("ix_rag_document_acl_user"),
        "rag_document_acl",
        ["tenant_id", "user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_rag_document_acl_user"),
        table_name="rag_document_acl",
    )
    op.drop_table("rag_document_acl")
    op.drop_constraint(
        op.f("ck_rag_documents_visibility"),
        "rag_documents",
        type_="check",
    )
    op.drop_column("rag_documents", "owner_user_id")
    op.drop_column("rag_documents", "visibility")
