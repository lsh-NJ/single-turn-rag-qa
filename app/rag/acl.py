"""文档级 ACL 的 SQL 过滤条件（Week 19 Day 3）。

权限过滤必须在检索 SQL 层完成：
- organization 可见：组织内成员都可读；
- restricted 可见：仅 owner、显式 ACL 或组织 admin/owner 可读；
- admin / owner 角色在检索前已解析为 `is_admin=True`。
"""

from __future__ import annotations

from sqlalchemy import ColumnElement, exists, or_, select

from app.models.rag import RagDocument, RagDocumentAcl
from app.rag.access import RagAccessContext


def document_access_condition(
    access: RagAccessContext,
) -> ColumnElement[bool] | None:
    """返回 RagDocument 的 ACL 过滤条件；管理员返回 None。"""
    if not isinstance(access, RagAccessContext):
        raise TypeError("access must be a RagAccessContext")
    if access.is_admin:
        return None

    acl_exists = exists(
        select(RagDocumentAcl.tenant_id).where(
            RagDocumentAcl.tenant_id == RagDocument.tenant_id,
            RagDocumentAcl.document_id == RagDocument.document_id,
            RagDocumentAcl.user_id == access.actor_id,
            RagDocumentAcl.permission == "read",
        )
    )
    return or_(
        RagDocument.visibility == "organization",
        RagDocument.owner_user_id == access.actor_id,
        acl_exists,
    )
