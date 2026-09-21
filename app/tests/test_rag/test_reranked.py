"""Week 18 Day 2：RerankedRetriever 组合器测试。"""

import pytest

from app.core.exceptions import RerankError
from app.rag.chunking import Chunk
from app.rag.composition import with_optional_reranker
from app.rag.reranked import RerankedRetriever
from app.rag.retrieval import ChunkHit
from app.tests.fakes import FakeRetriever


def _hit(chunk_id: str, *, rank: int = 1) -> ChunkHit:
    content = f"content-{chunk_id}"
    return ChunkHit(
        chunk=Chunk(
            id=chunk_id,
            document_id="doc-1::v1",
            source="docs/a.md",
            content=content,
            metadata={},
            start=0,
            end=len(content),
        ),
        score=1.0 / rank,
        rank=rank,
    )


class _ReverseReranker:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int, int]] = []

    def rerank(
        self,
        query: str,
        candidates,
        *,
        top_k: int,
    ) -> tuple[ChunkHit, ...]:
        self.calls.append((query, len(candidates), top_k))
        reversed_candidates = tuple(reversed(candidates))[:top_k]
        return tuple(
            ChunkHit(chunk=hit.chunk, score=float(hit.rank), rank=rank)
            for rank, hit in enumerate(reversed_candidates, start=1)
        )


class _BrokenReranker:
    def rerank(self, query, candidates, *, top_k):
        raise RerankError("boom")


class _UnknownChunkReranker:
    def rerank(self, query, candidates, *, top_k):
        return (_hit("not-a-candidate"),)


class _WrongRankReranker:
    def rerank(self, query, candidates, *, top_k):
        first = candidates[0]
        return (ChunkHit(chunk=first.chunk, score=1.0, rank=99),)


async def test_reranked_retriever_uses_reranked_order() -> None:
    base = FakeRetriever([_hit("a"), _hit("b"), _hit("c")])
    reranker = _ReverseReranker()
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=reranker,
        recall_top_k=10,
    )

    result = await retriever.search("query", top_k=2)

    assert [hit.chunk.id for hit in result] == ["c", "b"]
    assert [hit.rank for hit in result] == [1, 2]
    assert reranker.calls == [("query", 3, 2)]
    assert base.calls == [("query", 10, None)]


async def test_reranked_retriever_retrieves_max_of_recall_and_top_k() -> None:
    base = FakeRetriever([_hit("a"), _hit("b")])
    reranker = _ReverseReranker()
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=reranker,
        recall_top_k=5,
    )

    await retriever.search("query", top_k=8)

    assert base.calls == [("query", 8, None)]


async def test_reranked_retriever_passes_metadata_filter() -> None:
    base = FakeRetriever([_hit("a")])
    reranker = _ReverseReranker()
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=reranker,
        recall_top_k=10,
    )

    await retriever.search("query", top_k=1, metadata_filter={"lang": "zh"})

    assert base.calls == [("query", 10, {"lang": "zh"})]
    assert reranker.calls == [("query", 1, 1)]


async def test_reranked_retriever_empty_candidates_does_not_rerank() -> None:
    base = FakeRetriever([])
    reranker = _ReverseReranker()
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=reranker,
        recall_top_k=10,
    )

    result = await retriever.search("query", top_k=5)

    assert result == ()
    assert reranker.calls == []


async def test_reranked_retriever_falls_back_on_rerank_error() -> None:
    base = FakeRetriever([_hit("a"), _hit("b"), _hit("c")])
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=_BrokenReranker(),
        recall_top_k=10,
    )

    result = await retriever.search("query", top_k=2)

    assert [hit.chunk.id for hit in result] == ["a", "b"]
    assert [hit.rank for hit in result] == [1, 2]


async def test_reranked_retriever_falls_back_on_unknown_chunk() -> None:
    base = FakeRetriever([_hit("a"), _hit("b")])
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=_UnknownChunkReranker(),
        recall_top_k=10,
    )

    result = await retriever.search("query", top_k=1)

    assert result[0].chunk.id == "a"


async def test_reranked_retriever_falls_back_on_wrong_rank() -> None:
    base = FakeRetriever([_hit("a"), _hit("b")])
    retriever = RerankedRetriever(
        base_retriever=base,
        reranker=_WrongRankReranker(),
        recall_top_k=10,
    )

    result = await retriever.search("query", top_k=1)

    assert result[0].chunk.id == "a"


def test_reranked_retriever_rejects_invalid_constructor_args() -> None:
    base = FakeRetriever([])
    reranker = _ReverseReranker()

    with pytest.raises(ValueError):
        RerankedRetriever(base_retriever=base, reranker=reranker, recall_top_k=0)
    with pytest.raises(TypeError):
        RerankedRetriever(
            base_retriever=base,
            reranker=reranker,
            recall_top_k=True,
        )


def test_with_optional_reranker_returns_base_when_disabled() -> None:
    base = FakeRetriever([])

    assert with_optional_reranker(base, None) is base


def test_with_optional_reranker_wraps_when_enabled() -> None:
    base = FakeRetriever([])
    result = with_optional_reranker(
        base,
        _ReverseReranker(),
        recall_top_k=5,
    )

    assert isinstance(result, RerankedRetriever)
