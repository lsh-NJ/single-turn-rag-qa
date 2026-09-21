"""扩展 rag_documents 状态，支持软删除。

Week 17 Day4：
- deleted：文档已软删除，保留审计信息，但检索层不可见。
chunk 在同一事务中被物理删除。

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-09-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d3e4f5a6b7c8"
down_revision: str | Sequence[str] | None = "c2d3e4f5a6b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUS_CONSTRAINT = "ck_rag_documents_status"
_OLD_STATUSES = "status IN ('pending', 'active', 'failed')"
_NEW_STATUSES = "status IN ('pending', 'active', 'failed', 'deleted')"


def upgrade() -> None:
    op.drop_constraint(
        _STATUS_CONSTRAINT,
        "rag_documents",
        type_="check",
    )
    op.create_check_constraint(
        _STATUS_CONSTRAINT,
        "rag_documents",
        _NEW_STATUSES,
    )


def downgrade() -> None:
    # 先把 deleted 数据回退为 failed，避免旧约束校验失败。
    op.execute("UPDATE rag_documents SET status = 'failed' WHERE status = 'deleted'")
    op.drop_constraint(
        _STATUS_CONSTRAINT,
        "rag_documents",
        type_="check",
    )
    op.create_check_constraint(
        _STATUS_CONSTRAINT,
        "rag_documents",
        _OLD_STATUSES,
    )
