"""Rerank 契约与 CrossEncoder 实现（Week 18 Day 1）。

职责边界：
- Retriever 负责从全量 chunk 中高召回候选；
- Reranker 负责对候选重新排序，把最相关的排到前面；
- Reranker 不扩大召回范围，不绕过 tenant / metadata 权限过滤。

本模块只实现工程接入，不负责调参和效果消融。
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable, Sequence
from typing import Any, Protocol, runtime_checkable

from app.core.exceptions import RerankConfigurationError, RerankError
from app.rag.retrieval import ChunkHit, validate_query, validate_top_k

DEFAULT_RERANKER_MODEL = "BAAI/bge-reranker-base"
DEFAULT_RERANK_RECALL_TOP_K = 20


@runtime_checkable
class Reranker(Protocol):
    """provider-neutral 的 reranker 契约。"""

    def rerank(
        self,
        query: str,
        candidates: Sequence[ChunkHit],
        *,
        top_k: int = 5,
    ) -> Sequence[ChunkHit]:
        """对候选重新打分并返回 top_k，rank 从 1 重新编号。"""
        ...


class CrossEncoderReranker:
    """基于 sentence-transformers CrossEncoder 的同步 reranker。

    模型采用懒加载：只有第一次真正 rerank 时才 import 和加载模型，
    避免应用启动和纯逻辑测试被重型依赖拖慢。
    """

    def __init__(
        self,
        model_name: str = DEFAULT_RERANKER_MODEL,
        *,
        device: str | None = None,
        model_loader: Callable[[], Any] | None = None,
    ) -> None:
        """记录模型名与设备，但不在构造时加载模型。

        model_loader 仅用于测试注入替身；生产路径在首次 rerank 时才 import
        sentence-transformers 并加载 CrossEncoder，避免拖慢应用启动。
        """
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("model_name must be a non-empty string")
        if device is not None and (
            not isinstance(device, str) or not device.strip()
        ):
            raise ValueError("device must be a non-empty string or None")
        if model_loader is not None and not callable(model_loader):
            raise TypeError("model_loader must be callable or None")

        self._model_name = model_name.strip()
        self._device = device
        self._model_loader = model_loader
        self._model: Any | None = None

    @property
    def model_name(self) -> str:
        return self._model_name

    def rerank(
        self,
        query: str,
        candidates: Sequence[ChunkHit],
        *,
        top_k: int = 5,
    ) -> Sequence[ChunkHit]:
        """对候选重新打分并返回 top_k，rank 从 1 重新编号。

        每个候选与 query 组成 (query, passage) 对，交给 CrossEncoder 打一个
        相关性分；按分数降序、同分按 chunk_id 升序排序，再截断 top_k。
        """
        validate_query(query)
        validate_top_k(top_k)
        if isinstance(candidates, (str, bytes)) or not isinstance(
            candidates,
            Sequence,
        ):
            raise TypeError("candidates must be a sequence of ChunkHit")

        normalized_candidates = tuple(candidates)
        if not normalized_candidates:
            return ()
        for candidate in normalized_candidates:
            if not isinstance(candidate, ChunkHit):
                raise TypeError("candidates must contain ChunkHit instances")

        # 真正把 (query, chunk 正文) 成对送进模型；这一步是 rerank 的核心。
        model = self._ensure_loaded()
        pairs = [
            (query, candidate.chunk.content)
            for candidate in normalized_candidates
        ]
        try:
            raw_scores = model.predict(pairs)
        except Exception as exc:
            raise RerankError("rerank model predict failed") from exc

        scores = _normalize_scores(raw_scores, len(normalized_candidates))
        ordered = sorted(
            zip(normalized_candidates, scores, strict=True),
            key=lambda item: (-item[1], item[0].chunk.id),
        )
        return tuple(
            ChunkHit(chunk=candidate.chunk, score=score, rank=rank)
            for rank, (candidate, score) in enumerate(ordered[:top_k], start=1)
        )

    def _ensure_loaded(self) -> Any:
        """懒加载模型：成功一次后缓存，后续复用同一个实例。"""
        if self._model is not None:
            return self._model

        if self._model_loader is not None:
            try:
                self._model = self._model_loader()
            except Exception as exc:
                raise RerankConfigurationError(
                    "reranker model load failed"
                ) from exc
            return self._model

        try:
            from sentence_transformers import (
                CrossEncoder,  # type: ignore[import-not-found]
            )
        except ImportError as exc:
            raise RerankConfigurationError(
                "缺少 sentence-transformers，请安装后重试"
            ) from exc

        try:
            self._model = CrossEncoder(
                self._model_name,
                device=self._device,
            )
        except Exception as exc:
            raise RerankConfigurationError(
                f"加载 reranker 模型失败: {self._model_name}"
            ) from exc
        return self._model


def _normalize_scores(raw_scores: object, expected_count: int) -> list[float]:
    """把模型输出统一成有限浮点分数列表。"""
    if hasattr(raw_scores, "tolist"):
        raw_scores = raw_scores.tolist()  # type: ignore[union-attr]
    if isinstance(raw_scores, (int, float)):
        scores: object = [raw_scores]
    else:
        scores = raw_scores

    if isinstance(scores, (str, bytes)) or not isinstance(scores, Sequence):
        raise RerankError("reranker returned invalid scores")
    if len(scores) != expected_count:
        raise RerankError(
            "reranker returned score count mismatch: "
            f"expected {expected_count}, got {len(scores)}"
        )

    normalized: list[float] = []
    for score in scores:
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise RerankError("reranker returned non-numeric score")
        value = float(score)
        if not math.isfinite(value):
            raise RerankError("reranker returned non-finite score")
        normalized.append(value)
    return normalized


def create_reranker_from_env() -> CrossEncoderReranker | None:
    """根据环境变量创建 reranker；关闭时返回 None。

    - `RAG_RERANK_ENABLED=false`：不创建 reranker；
    - `RERANKER_MODEL`：模型名，缺省 BAAI/bge-reranker-base；
    - `RERANKER_DEVICE`：可选设备，如 cpu / cuda。
    """
    raw_enabled = os.environ.get("RAG_RERANK_ENABLED", "true").strip().lower()
    if raw_enabled in {"0", "false", "no", "off"}:
        return None
    if raw_enabled not in {"1", "true", "yes", "on"}:
        raise RerankConfigurationError(
            "RAG_RERANK_ENABLED 必须是 true/false"
        )
    return CrossEncoderReranker(
        os.environ.get("RERANKER_MODEL", DEFAULT_RERANKER_MODEL),
        device=os.environ.get("RERANKER_DEVICE"),
    )


def get_rerank_recall_top_k_from_env() -> int:
    """读取 rerank 候选召回数；非法值 fail-closed。"""
    raw_value = os.environ.get(
        "RAG_RERANK_RECALL_TOP_K",
        str(DEFAULT_RERANK_RECALL_TOP_K),
    )
    try:
        recall_top_k = int(raw_value)
    except ValueError as exc:
        raise RerankConfigurationError(
            "RAG_RERANK_RECALL_TOP_K 必须是整数"
        ) from exc
    if recall_top_k <= 0:
        raise RerankConfigurationError(
            "RAG_RERANK_RECALL_TOP_K 必须是正整数"
        )
    return recall_top_k
