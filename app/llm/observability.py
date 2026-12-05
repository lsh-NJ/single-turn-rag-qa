"""Provider-neutral 的 LLM token 用量类型。

RAG 服务只在生成完成后记录 token 用量，不记录用户消息或模型输出正文。
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.llm.contracts import LLMMessage


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """一次调用的 token 用量。"""

    input_tokens: int
    output_tokens: int

    def __post_init__(self) -> None:
        for field_name, value in (
            ("input_tokens", self.input_tokens),
            ("output_tokens", self.output_tokens),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{field_name} must be an integer")
            if value < 0:
                raise ValueError(f"{field_name} must not be negative")

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


TokenCounter = Callable[[Sequence[LLMMessage], str], TokenUsage]
