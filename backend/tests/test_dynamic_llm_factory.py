"""Unit tests for the cloud-only ILMU AI LLM factory."""

import os
import sys

import pytest
from langchain_openai import ChatOpenAI

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from domains.negotiation.llm_factory import (
    CLOUD_HARDWARE_LABEL,
    DEFAULT_ILMU_BASE_URL,
    DEFAULT_ILMU_MODEL,
    PROVIDER_CLOUD,
    _model_cache,
    aget_chat_model,
    current_provider,
    get_chat_model,
    llm_session,
)


@pytest.fixture(autouse=True)
def _clear_cache():
    _model_cache.clear()
    yield
    _model_cache.clear()


def test_get_chat_model_returns_ilmu_chat_openai(monkeypatch):
    monkeypatch.setenv("ILMU_API_KEY", "test-ilmu-key")
    monkeypatch.setenv("ILMU_BASE_URL", DEFAULT_ILMU_BASE_URL)
    monkeypatch.setenv("ILMU_MODEL", DEFAULT_ILMU_MODEL)

    model = get_chat_model(temperature=0.5)

    assert isinstance(model, ChatOpenAI)
    assert model.model_name == DEFAULT_ILMU_MODEL
    assert model.openai_api_base == DEFAULT_ILMU_BASE_URL
    assert model.temperature == 0.5


@pytest.mark.asyncio
async def test_aget_chat_model_returns_ilmu_chat_openai(monkeypatch):
    monkeypatch.setenv("ILMU_API_KEY", "test-ilmu-key")
    monkeypatch.setenv("ILMU_MODEL", "ilmu-glm-5.3")

    model = await aget_chat_model(temperature=0.7)

    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "ilmu-glm-5.3"


def test_missing_ilmu_api_key_raises_runtime_error(monkeypatch):
    monkeypatch.setenv("ILMU_API_KEY", "")
    with pytest.raises(RuntimeError, match="Missing ILMU_API_KEY"):
        get_chat_model()


@pytest.mark.asyncio
async def test_llm_session_pins_and_restores_cloud_provider(monkeypatch):
    monkeypatch.setenv("ILMU_API_KEY", "test-ilmu-key")
    monkeypatch.setenv("ILMU_MODEL", DEFAULT_ILMU_MODEL)
    assert current_provider.get() is None

    async with llm_session() as info:
        assert current_provider.get() is info
        assert info.provider == PROVIDER_CLOUD
        assert info.model == DEFAULT_ILMU_MODEL
        assert info.hardware == CLOUD_HARDWARE_LABEL
        assert info.is_local is False
        assert info.as_metadata() == {
            "provider": PROVIDER_CLOUD,
            "model": DEFAULT_ILMU_MODEL,
            "hardware": CLOUD_HARDWARE_LABEL,
        }

    assert current_provider.get() is None
