"""
Cloud-only ILMU AI LLM factory.

All chat, tool calling, and vision turns route through YTL AI Labs' ILMU AI
cloud platform via its OpenAI-compatible endpoint (`https://api.ilmu.ai/v1`).

The provider info is pinned once per turn by `llm_session()` (also aliased as
`hybrid_llm_session` for backward compatibility) in a ContextVar, bounded by
a per-worker asyncio Semaphore.
"""

import asyncio
import os
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from core.logger import logger

# --- Provider identifiers (also the wire values sent to the UI) -------------
PROVIDER_CLOUD = "cloud_ilmu"
CLOUD_HARDWARE_LABEL = "ILMU AI Cloud"

DEFAULT_ILMU_BASE_URL = "https://api.ilmu.ai/v1"
DEFAULT_ILMU_MODEL = "ilmu-v3.1"
DEFAULT_ILMU_VISION_MODEL = "ilmu-vision-v1.3"

# --- Cloud request bounds ---------------------------------------------------
ILMU_REQUEST_TIMEOUT = float(os.getenv("ILMU_REQUEST_TIMEOUT", "90"))
ILMU_MAX_RETRIES = int(os.getenv("ILMU_MAX_RETRIES", "2"))
ILMU_MAX_CONCURRENCY = int(os.getenv("ILMU_MAX_CONCURRENCY", "8"))

# Created lazily: a Semaphore binds to the running loop, and this module is
# imported long before one exists.
_cloud_semaphore_instance: asyncio.Semaphore | None = None


def _cloud_semaphore() -> asyncio.Semaphore:
    global _cloud_semaphore_instance
    if _cloud_semaphore_instance is None:
        _cloud_semaphore_instance = asyncio.Semaphore(ILMU_MAX_CONCURRENCY)
    return _cloud_semaphore_instance


@dataclass(frozen=True)
class ProviderInfo:
    """Which engine is serving the current turn, for logging and UI attribution."""

    provider: str
    model: str
    hardware: str

    @property
    def is_local(self) -> bool:
        return False

    def as_metadata(self) -> dict:
        """Serializable payload for the `/chat/stream` attribution event."""
        return {"provider": self.provider, "model": self.model, "hardware": self.hardware}


current_provider: ContextVar[ProviderInfo | None] = ContextVar("current_provider", default=None)


def _ilmu_base_url() -> str:
    return (os.getenv("ILMU_BASE_URL") or DEFAULT_ILMU_BASE_URL).rstrip("/")


def _ilmu_model_name() -> str:
    return os.getenv("ILMU_MODEL") or DEFAULT_ILMU_MODEL


def _ilmu_vision_model_name() -> str:
    return os.getenv("ILMU_VISION_MODEL") or DEFAULT_ILMU_VISION_MODEL


def cloud_provider_info() -> ProviderInfo:
    return ProviderInfo(provider=PROVIDER_CLOUD, model=_ilmu_model_name(), hardware=CLOUD_HARDWARE_LABEL)


@asynccontextmanager
async def llm_session():
    """Pin ILMU AI Cloud for the duration of a turn and bound concurrency."""
    info = cloud_provider_info()
    semaphore = _cloud_semaphore()
    await semaphore.acquire()
    token = current_provider.set(info)
    try:
        yield info
    finally:
        current_provider.reset(token)
        semaphore.release()


# Backward-compatible alias for callers/tests referencing the old session helper.
hybrid_llm_session = llm_session


# ---------------------------------------------------------------------------
# Model construction
# ---------------------------------------------------------------------------

_model_cache: dict[tuple, BaseChatModel] = {}


def _build_ilmu_model(temperature: float, model_override: str | None = None) -> ChatOpenAI:
    ilmu_key = os.getenv("ILMU_API_KEY")
    if not ilmu_key:
        raise RuntimeError("Missing ILMU_API_KEY")

    base_url = _ilmu_base_url()
    model_name = model_override or _ilmu_model_name()
    key = (PROVIDER_CLOUD, base_url, model_name, ilmu_key, temperature)

    cached = _model_cache.get(key)
    if cached is not None:
        return cached

    model = ChatOpenAI(
        model=model_name,
        api_key=ilmu_key,
        base_url=base_url,
        temperature=temperature,
        timeout=ILMU_REQUEST_TIMEOUT,
        max_retries=ILMU_MAX_RETRIES,
    )
    _model_cache[key] = model
    return model


def get_chat_model(temperature: float = 0.7, **_: object) -> BaseChatModel:
    """Get the ILMU AI chat model for the current turn."""
    logger.debug(f"Using ILMU AI model: {_ilmu_model_name()}")
    return _build_ilmu_model(temperature)


async def aget_chat_model(temperature: float = 0.7, **_: object) -> BaseChatModel:
    """Asynchronous variant of `get_chat_model`."""
    return get_chat_model(temperature=temperature)
