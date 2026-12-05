import json

import httpx
import pytest

from app.core.exceptions import (
    LLMConfigurationError,
    LLMResponseFormatError,
    LLMTimeoutError,
    LLMUpstreamError,
)
from app.llm.contracts import LLMMessage, LLMProvider, LLMRole
from app.llm.providers.deepseek import DeepSeekConfig, DeepSeekProvider

TEST_CONFIG = DeepSeekConfig(
    base_url="https://llm.test",
    api_key="test-api-key",
    model="test-model",
    max_tokens=2048,
)
TEST_MESSAGES = [
    LLMMessage(role=LLMRole.SYSTEM, content="system prompt"),
    LLMMessage(role=LLMRole.USER, content="你好"),
]


def test_config_from_env_fails_closed_when_required_value_is_missing() -> None:
    with pytest.raises(LLMConfigurationError, match="DEEPSEEK_API_KEY"):
        DeepSeekConfig.from_env(
            {
                "DEEPSEEK_BASE_URL": "https://llm.test",
                "DEEPSEEK_MODEL": "test-model",
                "LLM_MAX_OUTPUT_TOKENS": "2048",
            }
        )


def test_config_from_env_reads_temperature() -> None:
    config = DeepSeekConfig.from_env(
        {
            "DEEPSEEK_BASE_URL": "https://llm.test",
            "DEEPSEEK_API_KEY": "test-api-key",
            "DEEPSEEK_MODEL": "test-model",
            "LLM_MAX_OUTPUT_TOKENS": "2048",
            "LLM_TEMPERATURE": "0",
        }
    )

    assert config.temperature == 0.0


async def test_provider_satisfies_llm_provider_contract() -> None:
    async with httpx.AsyncClient() as client:
        assert isinstance(DeepSeekProvider(client, TEST_CONFIG), LLMProvider)


async def test_complete_translates_contract_to_provider_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert request.headers["Authorization"] == "Bearer test-api-key"
        assert payload["model"] == "test-model"
        assert payload["messages"] == [
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "你好"},
        ]
        assert payload["thinking"] == {"type": "disabled"}
        assert payload["max_tokens"] == 2048
        assert payload["temperature"] == 0.7
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "模型回复"}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = DeepSeekProvider(client, TEST_CONFIG)
        assert await provider.complete(TEST_MESSAGES) == "模型回复"


async def test_complete_wraps_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("sensitive timeout detail", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = DeepSeekProvider(client, TEST_CONFIG)
        with pytest.raises(LLMTimeoutError, match="request timeout"):
            await provider.complete(TEST_MESSAGES)


async def test_complete_wraps_malformed_response() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    ) as client:
        provider = DeepSeekProvider(client, TEST_CONFIG)
        with pytest.raises(LLMResponseFormatError):
            await provider.complete(TEST_MESSAGES)


async def test_complete_upstream_error_does_not_expose_response_body() -> None:
    sensitive_body = "secret upstream diagnostic and user content"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text=sensitive_body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = DeepSeekProvider(client, TEST_CONFIG)
        with pytest.raises(LLMUpstreamError) as error:
            await provider.complete(TEST_MESSAGES)

    assert "503" in str(error.value)
    assert sensitive_body not in str(error.value)
