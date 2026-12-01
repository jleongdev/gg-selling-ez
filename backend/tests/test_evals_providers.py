"""Eval harness provider selection tests (cloud-only ILMU AI)."""

import pytest

import domains.negotiation.bot as bot
from domains.negotiation.llm_factory import (
    PROVIDER_CLOUD,
    cloud_provider_info,
    current_provider,
)
from evals.providers import CHOICES, CLOUD, is_self_hosted, pinned_provider, resolve_provider


def test_resolve_cloud():
    assert resolve_provider(CLOUD).provider == PROVIDER_CLOUD


def test_unknown_provider_raises():
    with pytest.raises(ValueError):
        resolve_provider("local")


def test_choices_are_cloud_only():
    assert set(CHOICES) == {CLOUD}


def test_pinning_cloud_selects_the_cloud_prompt_and_temperature():
    with pinned_provider(resolve_provider(CLOUD)):
        info = current_provider.get()
        assert bot.customer_prompt_for(info) == bot.CUSTOMER_AGENT_PROMPT
        assert bot.customer_temperature_for(info) == bot.CLOUD_AGENT_TEMPERATURE


def test_pin_restores_the_previous_provider():
    other = cloud_provider_info()
    token = current_provider.set(other)
    try:
        with pinned_provider(resolve_provider(CLOUD)):
            assert current_provider.get().provider == PROVIDER_CLOUD
        assert current_provider.get() == other
    finally:
        current_provider.reset(token)


def test_pin_restores_even_when_the_run_raises():
    assert current_provider.get() is None
    with pytest.raises(RuntimeError):
        with pinned_provider(cloud_provider_info()):
            raise RuntimeError("scenario blew up")
    assert current_provider.get() is None


def test_is_self_hosted_is_false_for_cloud():
    assert is_self_hosted(resolve_provider(CLOUD)) is False


def test_runner_imports_cleanly():
    import evals.runner as runner

    assert callable(runner.main)
    assert callable(runner.report)
