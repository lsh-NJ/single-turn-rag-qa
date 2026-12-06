"""Rerank 检索组合器（Week 18 Day 2）。

职责：
- 调用基础 Retriever 做高召回；
- 调用 Reranker 对候选重新排序；
- 校验 rerank 输出边界；
- rerank 失败时安全降级为原始排序。

不负责：
- 具体召回算法；
- 具体 rerank 模型；
- tenant / metadata 权限过滤（由基础 Retriever 在候选阶段完成）。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from app.rag.rerank import Reranker
from app.rag.retrieval import (
    AsyncRetriever,
    ChunkHit,
    validate_query,
    validate_top_k,
)

logger = logging.getLogger("app")


class RerankedRetriever:
    """先召回候选，再 rerank，最后截断到 top_k 的异步检索器。"""

    def __init__(
        self,
        *,
        base_retriever: AsyncRetriever,
        reranker: Reranker,
        recall_top_k: int = 20,
    ) -> None:
        """recall_top_k 是 rerank 之前的候选池大小，必须 >= 最终 top_k。

        先高召回再精排：召回阶段宁可多取一些候选，交给 CrossEncoder 重新打分，
        最后只返回 top_k，兼顾召回率与排序质量。
        """
        if not isinstance(base_retriever, AsyncRetriever):
            raise TypeError("base_retriever must implement AsyncRetriever")
        if not isinstance(reranker, Reranker):
            raise TypeError("reranker must implement Reranker")
        if isinstance(recall_top_k, bool) or not isinstance(recall_top_k, int):
            raise TypeError("recall_top_k must be an integer")
        if recall_top_k <= 0:
            raise ValueError("recall_top_k must be positive")

        self._base_retriever = base_retriever
        self._reranker = reranker
        self._recall_top_k = recall_top_k

    async def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        metadata_filter: Mapping[str, Any] | None = None,
    ) -> Sequence[ChunkHit]:
        """召回候选 → rerank 重排 → 截断 top_k；rerank 失败时退回原排序。

        返回的 rank 一定从 1 连续编号，上层不需要关心 reranker 是否重排过。
        """
        validate_query(query)
        validate_top_k(top_k)
        if metadata_filter is not None and not isinstance(metadata_filter, Mapping):
            raise TypeError("metadata_filter must be a mapping")

        # 候选池不能小于最终 top_k，否则重排无从选择。
        candidate_k = max(self._recall_top_k, top_k)
        candidates = await self._base_retriever.search(
            query,
            top_k=candidate_k,
            metadata_filter=metadata_filter,
        )
        normalized_candidates = tuple(candidates)
        if not normalized_candidates:
            return ()

        # CrossEncoder 是同步的 CPU/GPU 计算，放进线程池，避免阻塞事件循环。
        try:
            reranked = await asyncio.to_thread(
                self._reranker.rerank,
                query,
                normalized_candidates,
                top_k=top_k,
            )
        # 重排只是“加分项”：模型加载或推理失败时保留原检索顺序，不能因此
        # 让整个问答不可用；异常只记录日志，不向上抛。
        except Exception:
            logger.exception(
                "rerank failed; falling back to original retrieval order",
                extra={
                    "status": "rerank_fallback",
                    "candidate_count": len(normalized_candidates),
                },
            )
            return _fallback(normalized_candidates, top_k)

        if not _is_valid_rerank_result(
            candidates=normalized_candidates,
            result=reranked,
            top_k=top_k,
        ):
            logger.error(
                "rerank returned invalid result; falling back",
                extra={
                    "status": "rerank_invalid",
                    "candidate_count": len(normalized_candidates),
                },
            )
            return _fallback(normalized_candidates, top_k)

        return tuple(reranked)


def _fallback(candidates: Sequence[ChunkHit], top_k: int) -> tuple[ChunkHit, ...]:
    """回退原始排序，并重新编号，避免依赖上游 rank 是否连续。"""
    return tuple(
        ChunkHit(chunk=hit.chunk, score=hit.score, rank=rank)
        for rank, hit in enumerate(candidates[:top_k], start=1)
    )


def _is_valid_rerank_result(
    *,
    candidates: Sequence[ChunkHit],
    result: object,
    top_k: int,
) -> bool:
    """校验 reranker 没有越权、丢候选、重复或打乱 rank。"""
    if isinstance(result, (str, bytes)) or not isinstance(result, Sequence):
        return False
    reranked = tuple(result)
    expected_count = min(top_k, len(candidates))
    if len(reranked) != expected_count:
        return False

    candidate_ids = {candidate.chunk.id for candidate in candidates}
    seen_ids: set[str] = set()
    for expected_rank, hit in enumerate(reranked, start=1):
        if not isinstance(hit, ChunkHit):
            return False
        if hit.chunk.id not in candidate_ids:
            return False
        if hit.chunk.id in seen_ids:
            return False
        if hit.rank != expected_rank:
            return False
        seen_ids.add(hit.chunk.id)
    return True
