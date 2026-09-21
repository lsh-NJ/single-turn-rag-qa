"""Week 18 Day 1：Reranker 契约与 CrossEncoderReranker 单元测试。"""

from typing import Any

import pytest

from app.core.exceptions import RerankConfigurationError, RerankError
from app.rag.chunking import Chunk
from app.rag.rerank import (
    CrossEncoderReranker,
    create_reranker_from_env,
)
from app.rag.retrieval import ChunkHit


class _FakeCrossEncoder:
    def __init__(self, scores: list[float]) -> None:
        self._scores = scores
        self.predict_calls = 0

    def predict(self, pairs: Any) -> list[float]:
        self.predict_calls += 1
        return self._scores


def _hit(
    *,
    chunk_id: str,
    content: str,
    score: float = 0.0,
    rank: int = 1,
) -> ChunkHit:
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
        score=score,
        rank=rank,
    )


def test_rerank_empty_candidates_returns_empty_without_loading_model() -> None:
    def _raise_loader() -> Any:
        raise AssertionError("model loader should not be called")

    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=_raise_loader,
    )

    assert reranker.rerank("query", (), top_k=5) == ()


def test_rerank_sorts_scores_and_renumbers_rank() -> None:
    model = _FakeCrossEncoder([0.1, 0.9, 0.5])
    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: model,
    )
    candidates = [
        _hit(chunk_id="a", content="apple"),
        _hit(chunk_id="b", content="banana"),
        _hit(chunk_id="c", content="car"),
    ]

    result = reranker.rerank("query", candidates, top_k=3)

    assert [hit.chunk.id for hit in result] == ["b", "c", "a"]
    assert [hit.rank for hit in result] == [1, 2, 3]
    assert [hit.score for hit in result] == [0.9, 0.5, 0.1]
    assert model.predict_calls == 1


def test_rerank_tie_break_is_stable_by_chunk_id() -> None:
    model = _FakeCrossEncoder([0.5, 0.5])
    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: model,
    )

    result = reranker.rerank(
        "query",
        [
            _hit(chunk_id="b", content="banana"),
            _hit(chunk_id="a", content="apple"),
        ],
        top_k=2,
    )

    assert [hit.chunk.id for hit in result] == ["a", "b"]


def test_rerank_truncates_to_top_k() -> None:
    model = _FakeCrossEncoder([0.1, 0.9, 0.5])
    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: model,
    )

    result = reranker.rerank(
        "query",
        [
            _hit(chunk_id="a", content="apple"),
            _hit(chunk_id="b", content="banana"),
            _hit(chunk_id="c", content="car"),
        ],
        top_k=2,
    )

    assert [hit.chunk.id for hit in result] == ["b", "c"]


def test_rerank_rejects_non_finite_score() -> None:
    model = _FakeCrossEncoder([float("nan")])
    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: model,
    )

    with pytest.raises(RerankError, match="non-finite"):
        reranker.rerank("query", [_hit(chunk_id="a", content="apple")])


def test_rerank_rejects_score_count_mismatch() -> None:
    model = _FakeCrossEncoder([0.1, 0.2])
    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: model,
    )

    with pytest.raises(RerankError, match="score count mismatch"):
        reranker.rerank("query", [_hit(chunk_id="a", content="apple")])


def test_rerank_wraps_model_predict_error() -> None:
    class _BrokenModel:
        def predict(self, pairs: Any) -> list[float]:
            raise RuntimeError("model crashed")

    reranker = CrossEncoderReranker(
        model_name="fake",
        model_loader=lambda: _BrokenModel(),
    )

    with pytest.raises(RerankError, match="predict failed"):
        reranker.rerank("query", [_hit(chunk_id="a", content="apple")])


def test_create_reranker_from_env_can_disable(monkeypatch) -> None:
    monkeypatch.setenv("RAG_RERANK_ENABLED", "false")

    assert create_reranker_from_env() is None


def test_create_reranker_from_env_rejects_invalid_switch(monkeypatch) -> None:
    monkeypatch.setenv("RAG_RERANK_ENABLED", "maybe")

    with pytest.raises(RerankConfigurationError):
        create_reranker_from_env()


def test_get_rerank_recall_top_k_from_env_default(monkeypatch) -> None:
    from app.rag.rerank import get_rerank_recall_top_k_from_env

    monkeypatch.delenv("RAG_RERANK_RECALL_TOP_K", raising=False)
    assert get_rerank_recall_top_k_from_env() == 20


def test_get_rerank_recall_top_k_from_env_valid(monkeypatch) -> None:
    from app.rag.rerank import get_rerank_recall_top_k_from_env

    monkeypatch.setenv("RAG_RERANK_RECALL_TOP_K", "7")
    assert get_rerank_recall_top_k_from_env() == 7


def test_get_rerank_recall_top_k_from_env_invalid(monkeypatch) -> None:
    from app.rag.rerank import get_rerank_recall_top_k_from_env

    monkeypatch.setenv("RAG_RERANK_RECALL_TOP_K", "0")
    with pytest.raises(RerankConfigurationError):
        get_rerank_recall_top_k_from_env()
