"""RAG 问答服务（Week 16 Day 1-3）。

服务层负责编排，不负责具体检索算法、prompt 文本或模型协议：
1. 调用 AsyncRetriever 获取证据；
2. 用 RagRefusalPolicy 做生成前的确定性守门；
3. 调用 RagContextBuilder 构造上下文与引用编号；
4. 调用 LLMProvider 生成回答；
5. 识别模型拒答、校验引用并组装 RagAnswer。

Day 1 做基础空证据拒答；Day 2 增加引用解析与未知编号校验；
Day 3 增加低分策略、模型拒答识别和“非拒答回答必须有引用”的校验。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.llm.contracts import LLMMessage, LLMProvider
from app.llm.observability import TokenCounter, TokenUsage
from app.rag.answer import RagAnswer
from app.rag.citation import validate_answer_citations
from app.rag.context_builder import RagContextBuilder
from app.rag.refusal import (
    REFUSAL_ANSWER,
    RagRefusalPolicy,
    RefusalReason,
)
from app.rag.retrieval import (
    AsyncRetriever,
    validate_query,
    validate_top_k,
)


class RagQueryService:
    """把检索、拒答守门、上下文构造和生成串成一条可测试的业务链路。"""

    def __init__(
        self,
        retriever: AsyncRetriever,
        provider: LLMProvider,
        context_builder: RagContextBuilder,
        refusal_policy: RagRefusalPolicy | None = None,
        token_counter: TokenCounter | None = None,
    ) -> None:
        """注入检索器、LLM provider、上下文构造器与可选策略。

        refusal_policy 为空时使用默认策略（只拒绝“确实没有证据”的情况）；
        token_counter 为空时不做 token 计量，响应里也不返回 usage 字段。
        """
        if not isinstance(retriever, AsyncRetriever):
            raise TypeError("retriever must implement AsyncRetriever")
        if not isinstance(provider, LLMProvider):
            raise TypeError("provider must implement LLMProvider")
        if not isinstance(context_builder, RagContextBuilder):
            raise TypeError("context_builder must be a RagContextBuilder")
        if refusal_policy is not None and not isinstance(
            refusal_policy,
            RagRefusalPolicy,
        ):
            raise TypeError("refusal_policy must be a RagRefusalPolicy")
        if token_counter is not None and not callable(token_counter):
            raise TypeError("token_counter must be callable or None")

        self._retriever = retriever
        self._provider = provider
        self._context_builder = context_builder
        self._refusal_policy = refusal_policy or RagRefusalPolicy()
        self._token_counter = token_counter

    async def ask(
        self,
        question: str,
        *,
        top_k: int = 5,
        metadata_filter: Mapping[str, Any] | None = None,
    ) -> RagAnswer:
        """检索证据后生成带引用的回答；证据不足时按策略拒答。

        顺序很重要：先做不需要 LLM 的确定性检查，能拒答就早拒答，省掉一次
        模型调用；生成之后再校验引用，形成“输入守门 + 输出校验”的双保险。
        """
        validate_query(question)
        validate_top_k(top_k)
        if metadata_filter is not None and not isinstance(metadata_filter, Mapping):
            raise TypeError("metadata_filter must be a mapping")

        # 1) 检索：交给具体 retriever（hybrid + 可选 rerank），本层不关心算法。
        hits = await self._retriever.search(
            question,
            top_k=top_k,
            metadata_filter=metadata_filter,
        )
        normalized_hits = tuple(hits)

        # 2) 生成前守门：没有命中或最高分过低时直接拒答，不调用 LLM。
        retrieval_refusal = self._refusal_policy.check_retrieval(normalized_hits)
        if retrieval_refusal is not None:
            return self._refusal(
                reason=retrieval_refusal,
                retrieved_chunk_ids=(),
            )

        # 3) 构造上下文：给证据编号、按 token 预算裁剪，超预算的低排名证据被丢弃。
        context = self._context_builder.build(
            question=question,
            hits=normalized_hits,
        )
        # 4) 如果预算连一条证据都放不下，同样在调用 LLM 前拒答。
        context_refusal = self._refusal_policy.check_context_citations(
            context.citations,
        )
        if context_refusal is not None:
            return self._refusal(
                reason=context_refusal,
                retrieved_chunk_ids=context.retrieved_chunk_ids,
            )

        # 5) 生成：只有通过前面守门的上下文才会真正发给模型。
        answer = await self._provider.complete(context.messages)

        # 6) 模型自己判断资料不足时，统一返回固定拒答文本，方便评测。
        if self._refusal_policy.is_model_refusal(answer):
            return self._refusal(
                reason=RefusalReason.MODEL_REFUSED,
                retrieved_chunk_ids=context.retrieved_chunk_ids,
            )

        # 7) 把回答里的 [n] 映射回本次注入的证据；出现 [99] 会抛异常。
        used_citations = validate_answer_citations(
            answer,
            context.citations,
        )

        # 8) 非拒答回答必须引用证据，否则这次生成结果不可信。
        if self._refusal_policy.should_refuse_missing_citation(
            answer=answer,
            citations=used_citations,
        ):
            return self._refusal(
                reason=RefusalReason.MISSING_CITATION,
                retrieved_chunk_ids=context.retrieved_chunk_ids,
            )

        # 9) 只有通过全部校验的回答才组装成成功结果；retrieved_chunk_ids
        # 保留本次检索到的全部 id，方便排查“检索到但未被引用”的情况。
        usage = self._measure_usage(context.messages, answer)
        return RagAnswer(
            answer=answer,
            citations=used_citations,
            retrieved_chunk_ids=context.retrieved_chunk_ids,
            refused=False,
            input_tokens=usage.input_tokens if usage is not None else None,
            output_tokens=usage.output_tokens if usage is not None else None,
        )

    def _measure_usage(
        self,
        messages: Sequence[LLMMessage],
        answer: str,
    ) -> TokenUsage | None:
        """可选地统计本次调用的 token 用量；未配置计数器时返回 None。"""
        if self._token_counter is None:
            return None
        usage = self._token_counter(messages, answer)
        if not isinstance(usage, TokenUsage):
            raise TypeError("token_counter must return TokenUsage")
        return usage

    @staticmethod
    def _refusal(
        *,
        reason: RefusalReason,
        retrieved_chunk_ids: Sequence[str],
    ) -> RagAnswer:
        """构造统一的拒答响应：固定文案、空引用、带原因码。"""
        return RagAnswer(
            answer=REFUSAL_ANSWER,
            citations=(),
            retrieved_chunk_ids=tuple(retrieved_chunk_ids),
            refused=True,
            refusal_reason=reason.value,
        )
