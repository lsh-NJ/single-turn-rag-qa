"""面向应用 LLM 契约的 DeepSeek 兼容 HTTP adapter。"""

import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.exceptions import (
    LLMConfigurationError,
    LLMResponseFormatError,
    LLMTimeoutError,
    LLMUpstreamError,
)
from app.llm.contracts import LLMMessage


@dataclass(frozen=True, slots=True)
class DeepSeekConfig:
    base_url: str
    api_key: str
    model: str
    max_tokens: int
    temperature: float = 0.7

    def __post_init__(self) -> None:
        if not 0.0 <= self.temperature <= 2.0:
            raise LLMConfigurationError(
                "LLM_TEMPERATURE 必须在 0 到 2 之间"
            )

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "DeepSeekConfig":
        values = os.environ if environ is None else environ
        required = (
            "DEEPSEEK_BASE_URL",
            "DEEPSEEK_API_KEY",
            "DEEPSEEK_MODEL",
            "LLM_MAX_OUTPUT_TOKENS",
        )
        missing = [name for name in required if not values.get(name)]
        if missing:
            raise LLMConfigurationError(
                "缺少 LLM 配置环境变量: " + ", ".join(missing)
            )

        try:
            max_tokens = int(values["LLM_MAX_OUTPUT_TOKENS"])
        except ValueError as exc:
            raise LLMConfigurationError(
                "LLM_MAX_OUTPUT_TOKENS 必须是正整数"
            ) from exc
        if max_tokens <= 0:
            raise LLMConfigurationError("LLM_MAX_OUTPUT_TOKENS 必须是正整数")

        raw_temperature = values.get("LLM_TEMPERATURE", "0.7")
        try:
            temperature = float(raw_temperature)
        except ValueError as exc:
            raise LLMConfigurationError("LLM_TEMPERATURE 必须是数字") from exc
        if not 0.0 <= temperature <= 2.0:
            raise LLMConfigurationError("LLM_TEMPERATURE 必须在 0 到 2 之间")

        return cls(
            base_url=values["DEEPSEEK_BASE_URL"].rstrip("/"),
            api_key=values["DEEPSEEK_API_KEY"],
            model=values["DEEPSEEK_MODEL"],
            max_tokens=max_tokens,
            temperature=temperature,
        )


class DeepSeekProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        config: DeepSeekConfig,
    ) -> None:
        self._client = client
        self._config = config

    @property
    def _url(self) -> str:
        return f"{self._config.base_url}/chat/completions"

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type": "application/json",
        }

    def _payload(self, messages: Sequence[LLMMessage]) -> dict[str, object]:
        return {
            "model": self._config.model,
            "messages": [
                {"role": message.role.value, "content": message.content}
                for message in messages
            ],
            "temperature": self._config.temperature,
            "thinking": {"type": "disabled"},
            "max_tokens": self._config.max_tokens,
        }

    async def _request(
        self,
        payload: Mapping[str, object],
    ) -> dict[str, Any]:
        try:
            response = await self._client.post(
                self._url,
                headers={**self._headers, "Accept": "application/json"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LLM request timeout") from exc
        except httpx.HTTPStatusError as exc:
            raise LLMUpstreamError(
                f"LLM API returned status {exc.response.status_code}",
                status_code=exc.response.status_code,
            ) from exc
        except httpx.RequestError as exc:
            raise LLMUpstreamError(
                f"LLM API request failed: {type(exc).__name__}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise LLMResponseFormatError(
                "Unexpected LLM API response format"
            ) from exc

        if not isinstance(data, dict):
            raise LLMResponseFormatError("Unexpected LLM API response format")
        return data

    @staticmethod
    def _choice_message(
        data: Mapping[str, Any],
    ) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
        try:
            choices = data["choices"]
            if not isinstance(choices, list) or not choices:
                raise TypeError("choices must be a non-empty list")
            choice = choices[0]
            if not isinstance(choice, Mapping):
                raise TypeError("choice must be an object")
            message = choice["message"]
            if not isinstance(message, Mapping):
                raise TypeError("message must be an object")
            return choice, message
        except (KeyError, TypeError) as exc:
            raise LLMResponseFormatError(
                "Unexpected LLM API response format"
            ) from exc

    async def _request_content(
        self,
        messages: Sequence[LLMMessage],
    ) -> str:
        data = await self._request(self._payload(messages))
        _, message = self._choice_message(data)
        content = message.get("content")
        if not isinstance(content, str):
            raise LLMResponseFormatError(
                "Unexpected LLM API response format"
            )
        return content

    async def complete(self, messages: Sequence[LLMMessage]) -> str:
        return await self._request_content(messages)
