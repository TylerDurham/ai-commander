"""Unit tests for the default model config service."""

from ai_commander.service.models import get_default_model, set_default_model

import pytest


class TestGetDefaultModel:
    def test_returns_none_when_unset(self):
        assert get_default_model({}) is None

    def test_returns_none_for_explicit_none(self):
        assert get_default_model({"default_model": None}) is None

    def test_returns_none_for_empty_string(self):
        assert get_default_model({"default_model": ""}) is None

    def test_returns_configured_model(self):
        assert get_default_model({"default_model": "gpt-4o"}) == "gpt-4o"

    def test_rejects_non_string_model(self):
        with pytest.raises(ValueError, match="default_model"):
            get_default_model({"default_model": 42})


class TestSetDefaultModel:
    def test_stores_model(self):
        config = {}
        set_default_model(config, "gpt-4o")
        assert config["default_model"] == "gpt-4o"

    def test_overwrites_existing_model(self):
        config = {"default_model": "old"}
        set_default_model(config, "new")
        assert config["default_model"] == "new"

    def test_rejects_empty_model(self):
        with pytest.raises(ValueError, match="must not be empty"):
            set_default_model({}, "")

    def test_rejects_blank_model(self):
        with pytest.raises(ValueError, match="must not be empty"):
            set_default_model({}, "   ")
