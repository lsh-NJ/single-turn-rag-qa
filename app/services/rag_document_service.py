"""文档生命周期服务（Week 17 Day 4）。

负责：
- 查询当前租户的文档列表和详情；
- 软删除文档，并在同一事务中物理删除 chunk，保证检索层立即同步。

不负责：
- 文档内容解析和 ingestion（在 ingestion service / worker）；
- 权限模型（tenant_id 由上层从认证信息推导）。
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.documents import Document, DocumentStatus
from app.rag.postgres_store import PostgresChunkStore, PostgresDocumentStore


class RagDocumentService:
    """租户作用域的文档查询与删除。"""

    def __init__(self, session: AsyncSession, *, tenant_id: str) -> None:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        self._session = session
        self._tenant_id = tenant_id

    async def list_documents(
        self,
        *,
        status: DocumentStatus | None = None,
    ) -> Sequence[Document]:
        return await PostgresDocumentStore(
            self._session,
            tenant_id=self._tenant_id,
        ).list_documents(status=status)

    async def get_document(self, document_id: str) -> Document | None:
        return await PostgresDocumentStore(
            self._session,
            tenant_id=self._tenant_id,
        ).get(document_id)

    async def delete_document(self, document_id: str) -> bool:
        """软删除文档并物理删除 chunk；返回 False 表示文档不存在。"""
        document_store = PostgresDocumentStore(
            self._session,
            tenant_id=self._tenant_id,
        )
        document = await document_store.get(document_id)
        if document is None:
            return False

        await PostgresChunkStore(
            self._session,
            tenant_id=self._tenant_id,
        ).delete_by_document(document_id)
        await document_store.delete(document_id)
        await self._session.commit()
        return True
