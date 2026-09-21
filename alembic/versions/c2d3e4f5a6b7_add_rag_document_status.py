"""给 rag_documents 增加检索可见性状态。

Week 17 Day3：
- pending：已写入但 chunk 尚未完成，不可检索；
- active：处理完成，可检索；
- failed：处理失败，不可检索。
已有数据默认 backfill 为 active。

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-09-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c2d3e4f5a6b7"
down_revision: str | Sequence[str] | None = "b1c2d3e4f5a6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rag_documents",
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f("ck_rag_documents_status"),
        "rag_documents",
        "status IN ('pending', 'active', 'failed')",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_rag_documents_status"),
        "rag_documents",
        type_="check",
    )
    op.drop_column("rag_documents", "status")
