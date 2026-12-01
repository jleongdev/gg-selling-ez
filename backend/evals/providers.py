"""Eval harness provider selection (cloud-only ILMU AI)."""

from contextlib import contextmanager

from domains.negotiation.llm_factory import (
    ProviderInfo,
    cloud_provider_info,
    current_provider,
)

CLOUD = "cloud"
CHOICES = (CLOUD,)


def resolve_provider(name: str) -> ProviderInfo:
    """Resolve the eval provider name (cloud-only ILMU AI)."""
    if name != CLOUD:
        raise ValueError(f"unknown provider {name!r} — expected {', '.join(CHOICES)}")
    return cloud_provider_info()


@contextmanager
def pinned_provider(info: ProviderInfo):
    """Serve every turn of the run from `info`, then restore the ContextVar."""
    token = current_provider.set(info)
    try:
        yield info
    finally:
        current_provider.reset(token)


def is_self_hosted(info: ProviderInfo) -> bool:
    """Always False in cloud-only mode."""
    return False
