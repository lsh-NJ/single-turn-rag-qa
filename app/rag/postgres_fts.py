"""PostgreSQL 全文检索器（Week 15 Day 4 / Week 16 Day 6）。

说明：
- 这里实现的是 PostgreSQL 内置全文检索，排序函数是 `ts_rank_cd`；
- `ts_rank_cd` 不是 BM25，它是 cover density 排序；本周把它作为
  hybrid 的“稀疏/全文”基线分支，Week14 的 `InMemoryBM25Retriever`
  仍是真正的 BM25 参考实现；
- PostgreSQL `simple` 配置不会自动切分中文。这里在 SQL 里把非 ASCII
  字符逐个用空格隔开后交给 `simple` parser，得到一个无扩展依赖的
  中文字符级 FTS 基线；查询侧用 `OR` 组合字符词项，避免“查询里出现
  一个资料中没有的字符就整条不匹配”。生产环境仍建议换 zhparser/pg_jieba。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from sqlalchemy import and_, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rag import RagChunk, RagDocument
from app.rag.access import RagAccessContext
from app.rag.acl import document_access_condition
from app.rag.bm25 import tokenize
from app.rag.documents import DocumentStatus
from app.rag.postgres_store import row_to_chunk
from app.rag.retrieval import (
    ChunkHit,
    validate_query,
    validate_top_k,
)

# 显式写 regconfig 字面量，让查询表达式尽量与 GIN 表达式索引一致。
_TS_CONFIG = literal_column("'simple'::regconfig")
_CJK_GAP_PATTERN = "([^[:ascii:]])"
_CJK_GAP_REPLACEMENT = " \\1 "


def _segment_cjk(expression: Any) -> Any:
    """把非 ASCII 字符逐字隔开，让 simple parser 能切出中文字符。

    例如：
      "退款怎么申请" -> "退 款 怎 么 申 请"
    """
    return func.regexp_replace(
        expression,
        _CJK_GAP_PATTERN,
        _CJK_GAP_REPLACEMENT,
        "g",
    )


class PostgresFullTextRetriever:
    """基于 PostgreSQL `tsvector` / `ts_rank_cd` 的异步全文检索器。"""

    def __init__(
        self,
        session: AsyncSession,
        *,
        tenant_id: str,
        access: RagAccessContext | None = None,
    ) -> None:
        """绑定一个已开启事务的 session 与租户；access 用于 SQL 层 ACL。

        access 必须与 tenant_id 指向同一租户，避免“查 A 租户、按 B 租户
        的权限过滤”这种越权组合。
        """
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if access is not None:
            if not isinstance(access, RagAccessContext):
                raise TypeError("access must be a RagAccessContext or None")
            if access.tenant_key != tenant_id:
                raise ValueError("access.tenant_key must match tenant_id")
        self._session = session
        self._tenant_id = tenant_id
        self._access = access

    async def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        metadata_filter: Mapping[str, Any] | None = None,
    ) -> Sequence[ChunkHit]:
        """按全文相关度返回 top-k ChunkHit。

        关键点：
        - 索引与查询都用 simple 配置，避免依赖 zhparser/pg_jieba 扩展；
        - 中文按单字切开后，查询用 OR 组合，命中任意一字都能召回；
        - 租户、文档状态、metadata、ACL 全部在 SQL 的 WHERE 里先过滤，
          再 ORDER BY rank + LIMIT，保证权限不会因为截断而泄漏。
        """
        validate_query(query)
        validate_top_k(top_k)
        if metadata_filter is not None and not isinstance(metadata_filter, Mapping):
            raise TypeError("metadata_filter must be a mapping")

        # 右侧表达式必须与迁移里创建的 GIN 表达式索引保持一致，否则用不上索引。
        search_vector = func.to_tsvector(
            _TS_CONFIG,
            _segment_cjk(RagChunk.content),
        )
        if any(ord(char) > 127 for char in query):
            # 中文字符级 FTS：用 OR 组合单字，避免“查询里有一个资料没有的
            # 字符就整条不匹配”；ts_rank_cd 仍然会奖励命中更多字符的文档。
            query_terms = tokenize(query)
            if not query_terms:
                return ()
            ts_query = func.to_tsquery(
                _TS_CONFIG,
                " | ".join(query_terms),
            )
        else:
            # 纯英文/数字保留 PostgreSQL 的 websearch AND 语义。
            ts_query = func.websearch_to_tsquery(_TS_CONFIG, query)
        # ts_rank_cd 是 cover density 排序，不是 BM25；这里只把它当作
        # hybrid 的稀疏分支基线。
        rank = func.ts_rank_cd(search_vector, ts_query).label("rank")

        statement = (
            select(RagChunk, rank)
            .join(
                RagDocument,
                and_(
                    RagDocument.tenant_id == RagChunk.tenant_id,
                    RagDocument.document_id == RagChunk.document_id,
                ),
            )
            .where(
                RagChunk.tenant_id == self._tenant_id,
                RagDocument.status == DocumentStatus.ACTIVE.value,
                search_vector.op("@@")(ts_query),
            )
        )
        # metadata 过滤用 JSONB 包含语义，对应 chunk.metadata 的精确键值。
        if metadata_filter is not None:
            statement = statement.where(
                RagChunk.chunk_metadata.contains(metadata_filter)
            )
        # 文档级 ACL 也必须在 LIMIT 之前生效，否则被截断前的排序会泄露不可见文档。
        if self._access is not None:
            access_condition = document_access_condition(self._access)
            if access_condition is not None:
                statement = statement.where(access_condition)
        statement = statement.order_by(
            rank.desc(),
            RagChunk.chunk_id,
        ).limit(top_k)

        result = await self._session.execute(statement)
        hits: list[ChunkHit] = []
        for hit_rank, row in enumerate(result.all(), start=1):
            chunk_row, rank_value = row
            hits.append(
                ChunkHit(
                    chunk=row_to_chunk(chunk_row),
                    score=float(rank_value),
                    rank=hit_rank,
                )
            )
        return tuple(hits)
