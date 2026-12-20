"""Unit tests for the provider default model service."""

from llm_commander.service.models import get_provider_default_model

import pytest


class TestGetProviderDefaultModel:
    def test_returns_none_when_unset(self):
        assert get_provider_default_model({}) is None

    def test_returns_none_for_explicit_none(self):
        assert get_provider_default_model({"default_model": None}) is None

    def test_returns_none_for_empty_string(self):
        assert get_provider_default_model({"default_model": ""}) is None

    def test_returns_configured_model(self):
        assert get_provider_default_model({"default_model": "gpt-4o"}) == "gpt-4o"

    def test_rejects_non_string_model(self):
        with pytest.raises(ValueError, match="default_model"):
            get_provider_default_model({"default_model": 42})
