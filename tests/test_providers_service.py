"""Unit tests for the provider config service."""

from ai_commander.service.models import set_default_model
from ai_commander.service.providers import (
    add_provider,
    get_default_provider,
    get_provider_default_model,
    get_providers,
    remove_provider,
    resolve_model,
    resolve_provider,
    set_default_provider,
    set_provider_default_model,
    validate_provider_fields,
)

import pytest


def make_config(providers=None, **root):
    config = {"providers": providers or [], "default_provider": None, "default_model": None}
    config.update(root)
    return config


def make_provider(name="p1", url="https://api.example.com/v1", api_token="token", **extra):
    provider = {"name": name, "url": url, "api_token": api_token, "default_model": None}
    provider.update(extra)
    return provider


class TestGetProviders:
    def test_empty_config_returns_empty_list(self):
        assert get_providers(make_config()) == []

    def test_missing_providers_key_returns_empty_list(self):
        assert get_providers({}) == []

    def test_returns_normalized_providers(self):
        config = make_config(providers=[make_provider()])
        assert get_providers(config) == [make_provider()]

    def test_provider_with_unset_default_model_normalizes_to_none(self):
        config = make_config(providers=[{"name": "p1", "url": "https://a.com", "api_token": "t"}])
        assert get_providers(config)[0]["default_model"] is None

    def test_rejects_non_list_providers(self):
        with pytest.raises(ValueError, match="must be a list"):
            get_providers(make_config(providers={"name": "p1"}))

    def test_rejects_non_object_provider_entry(self):
        with pytest.raises(ValueError, match="must be a JSON object"):
            get_providers(make_config(providers=["p1"]))

    def test_rejects_non_string_default_model(self):
        with pytest.raises(ValueError, match="default_model"):
            get_providers(make_config(providers=[make_provider(default_model=42)]))


class TestValidateProviderFields:
    def test_accepts_valid_fields(self):
        validate_provider_fields("p1", "https://api.example.com/v1", "token")

    def test_rejects_empty_name(self):
        with pytest.raises(ValueError, match="must not be empty"):
            validate_provider_fields("", "https://api.example.com/v1", "token")

    def test_rejects_blank_name(self):
        with pytest.raises(ValueError, match="must not be empty"):
            validate_provider_fields("  ", "https://api.example.com/v1", "token")

    def test_rejects_non_http_url(self):
        for url in ("ftp://api.example.com", "https://", "api.example.com"):
            with pytest.raises(ValueError, match="http:// or https://"):
                validate_provider_fields("p1", url, "token")

    def test_rejects_blank_token(self):
        with pytest.raises(ValueError, match="must not be empty"):
            validate_provider_fields("p1", "https://api.example.com/v1", "  ")


class TestAddProvider:
    def test_adds_new_provider(self):
        config = make_config()
        assert add_provider(config, "p1", "https://api.example.com/v1", "token") is False
        assert get_providers(config) == [make_provider()]

    def test_update_replaces_fields(self):
        config = make_config(providers=[make_provider(api_token="old", default_model="m1")])
        assert add_provider(config, "p1", "https://new.example.com/v1", "new") is True
        updated = get_providers(config)[0]
        assert updated["url"] == "https://new.example.com/v1"
        assert updated["api_token"] == "new"

    def test_update_without_model_preserves_existing_default_model(self):
        config = make_config(providers=[make_provider(default_model="m1")])
        add_provider(config, "p1", "https://new.example.com/v1", "new")
        assert get_providers(config)[0]["default_model"] == "m1"

    def test_update_with_model_overwrites_default_model(self):
        config = make_config(providers=[make_provider(default_model="m1")])
        add_provider(config, "p1", "https://new.example.com/v1", "new", default_model="m2")
        assert get_providers(config)[0]["default_model"] == "m2"

    def test_add_with_default_model(self):
        config = make_config()
        add_provider(config, "p1", "https://api.example.com/v1", "token", default_model="m1")
        assert get_providers(config)[0]["default_model"] == "m1"

    def test_rejects_invalid_fields(self):
        config = make_config()
        with pytest.raises(ValueError, match="must not be empty"):
            add_provider(config, "", "https://api.example.com/v1", "token")


class TestSetProviderDefaultModel:
    def test_sets_default_model(self):
        config = make_config(providers=[make_provider()])
        set_provider_default_model(config, "p1", "m1")
        assert get_provider_default_model(config, get_providers(config)[0]) == "m1"

    def test_clears_default_model_with_none(self):
        config = make_config(providers=[make_provider(default_model="m1")])
        set_provider_default_model(config, "p1", None)
        assert get_provider_default_model(config, get_providers(config)[0]) is None

    def test_rejects_unknown_provider(self):
        config = make_config()
        with pytest.raises(ValueError, match="not found"):
            set_provider_default_model(config, "missing", "m1")

    def test_rejects_blank_model(self):
        config = make_config(providers=[make_provider()])
        with pytest.raises(ValueError, match="must not be empty"):
            set_provider_default_model(config, "p1", "  ")


class TestGetProviderDefaultModel:
    def test_returns_none_for_unset_model(self):
        assert get_provider_default_model(make_config(), make_provider()) is None

    def test_returns_none_for_empty_string(self):
        assert (
            get_provider_default_model(make_config(), make_provider(default_model="")) is None
        )

    def test_returns_configured_model(self):
        assert get_provider_default_model(make_config(), make_provider(default_model="m1")) == "m1"

    def test_rejects_non_string_model(self):
        with pytest.raises(ValueError, match="default_model"):
            get_provider_default_model(make_config(), make_provider(default_model=42))


class TestRemoveProvider:
    def test_removes_provider(self):
        config = make_config(providers=[make_provider(), make_provider(name="p2")])
        assert remove_provider(config, "p1") is True
        assert [p["name"] for p in get_providers(config)] == ["p2"]

    def test_returns_false_for_missing_provider(self):
        config = make_config()
        assert remove_provider(config, "missing") is False

    def test_clears_default_provider_when_removed(self):
        config = make_config(providers=[make_provider()], default_provider="p1")
        remove_provider(config, "p1")
        assert get_default_provider(config) is None

    def test_keeps_default_provider_of_other_provider(self):
        config = make_config(
            providers=[make_provider(), make_provider(name="p2")], default_provider="p2"
        )
        remove_provider(config, "p1")
        assert get_default_provider(config) == "p2"


class TestDefaultProvider:
    def test_get_returns_none_when_unset(self):
        assert get_default_provider(make_config()) is None

    def test_get_returns_none_for_empty_string(self):
        assert get_default_provider(make_config(default_provider="")) is None

    def test_get_rejects_non_string(self):
        with pytest.raises(ValueError, match="default_provider"):
            get_default_provider(make_config(default_provider=42))

    def test_set_requires_provider_to_exist(self):
        config = make_config(providers=[make_provider()])
        with pytest.raises(ValueError, match="not configured"):
            set_default_provider(config, "missing")

    def test_set_stores_provider_name(self):
        config = make_config(providers=[make_provider()])
        set_default_provider(config, "p1")
        assert get_default_provider(config) == "p1"


class TestResolveProvider:
    def test_resolves_by_name(self):
        config = make_config(providers=[make_provider(name="p2"), make_provider()])
        assert resolve_provider(config, "p1")["name"] == "p1"

    def test_falls_back_to_default_provider(self):
        config = make_config(
            providers=[make_provider(name="p2"), make_provider()], default_provider="p2"
        )
        assert resolve_provider(config)["name"] == "p2"

    def test_rejects_missing_name_and_no_default(self):
        with pytest.raises(ValueError, match="no default provider"):
            resolve_provider(make_config())

    def test_rejects_unknown_provider(self):
        config = make_config(providers=[make_provider()])
        with pytest.raises(ValueError, match="not found"):
            resolve_provider(config, "missing")


class TestResolveModel:
    def test_explicit_model_wins(self):
        config = make_config(providers=[make_provider(default_model="m1")], default_model="gm")
        assert resolve_model(config, get_providers(config)[0], "flag") == "flag"

    def test_provider_default_beats_global_default(self):
        config = make_config(
            providers=[make_provider(default_model="m1")], default_model="gm"
        )
        assert resolve_model(config, get_providers(config)[0]) == "m1"

    def test_falls_back_to_global_default(self):
        config = make_config(providers=[make_provider()], default_model="gm")
        assert resolve_model(config, get_providers(config)[0]) == "gm"

    def test_rejects_when_no_model_available(self):
        config = make_config(providers=[make_provider()])
        with pytest.raises(ValueError, match="no default model"):
            resolve_model(config, get_providers(config)[0])
