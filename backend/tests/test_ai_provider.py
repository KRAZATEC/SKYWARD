"""Tests for structured Groq responses without contacting the provider."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import BaseModel

from app.config import Settings
from app.services.ai_provider import AIProviderError, GroqProvider


class ExampleResponse(BaseModel):
    answer: str


def _settings(api_key: str | None) -> Settings:
    return Settings(_env_file=None, groq_api_key=api_key)


def _provider_response(content: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_groq_provider_requires_an_api_key() -> None:
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        GroqProvider(_settings(None))


def test_groq_provider_validates_structured_output() -> None:
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(return_value=_provider_response('{"answer":"Reviewed."}'))
            )
        ),
        close=AsyncMock(),
    )
    with patch("groq.AsyncGroq", return_value=client) as client_factory:
        provider = GroqProvider(_settings("test-key"))
        result = asyncio.run(provider.generate("summarize", ExampleResponse))
        asyncio.run(provider.close())

    assert result.answer == "Reviewed."
    client_factory.assert_called_once()
    request = client.chat.completions.create.call_args.kwargs
    assert request["response_format"] == {"type": "json_object"}
    assert request["model"] == _settings("test-key").groq_model


def test_groq_provider_rejects_invalid_json_schema() -> None:
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(return_value=_provider_response('{"unexpected":"field"}'))
            )
        ),
        close=AsyncMock(),
    )
    with patch("groq.AsyncGroq", return_value=client):
        provider = GroqProvider(_settings("test-key"))
        with pytest.raises(AIProviderError, match="invalid structured data"):
            asyncio.run(provider.generate("summarize", ExampleResponse))
        asyncio.run(provider.close())
