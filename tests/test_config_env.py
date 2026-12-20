"""Unit tests for {env:VAR} value resolution in config loading."""

import json

import pytest

import llm_commander.config as config_module
from llm_commander.config import _resolve_env_values, load_config, resolve_env_value


def write_config(tmp_path, monkeypatch, data):
    file = tmp_path / "config.json"
    file.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(config_module, "CONFIG_FILE", file)
    return file


class TestResolveEnvValues:
    def test_replaces_env_reference_with_set_variable(self, monkeypatch):
        monkeypatch.setenv("MY_API_TOKEN", "s3cr3t")
        assert _resolve_env_values({"api_token": "{env:MY_API_TOKEN}"}, "$") == {
            "api_token": "s3cr3t"
        }

    def test_raises_for_unset_variable(self):
        with pytest.raises(ValueError, match="MY_API_TOKEN"):
            _resolve_env_values({"api_token": "{env:MY_API_TOKEN}"}, "$")

    def test_error_message_includes_key_path(self, monkeypatch):
        monkeypatch.delenv("MISSING_VAR", raising=False)
        with pytest.raises(ValueError, match=r"providers\[0\].api_token"):
            _resolve_env_values(
                {"providers": [{"api_token": "{env:MISSING_VAR}"}]}, "$"
            )

    def test_resolves_references_nested_in_dicts_and_lists(self, monkeypatch):
        monkeypatch.setenv("ENV_URL", "https://api.example.com/v1")
        monkeypatch.setenv("ENV_TOKEN", "token")
        data = {
            "providers": [{"url": "{env:ENV_URL}", "api_token": "{env:ENV_TOKEN}"}],
            "default_provider": "p1",
        }
        resolved = _resolve_env_values(data, "$")
        assert resolved["providers"][0]["url"] == "https://api.example.com/v1"
        assert resolved["providers"][0]["api_token"] == "token"
        assert resolved["default_provider"] == "p1"

    def test_reference_embedded_in_larger_string_is_untouched(self, monkeypatch):
        monkeypatch.setenv("ENV_TOKEN", "token")
        data = {"api_token": "prefix-{env:ENV_TOKEN}-suffix"}
        assert _resolve_env_values(data, "$") == data

    def test_malformed_references_are_untouched(self):
        for value in (
            "{env:}",
            "{env:HAS SPACE}",
            "{env:9VAR}",
            "{env}",
            "{env:VAR} trailing",
            "{env:VAR}{env:OTHER}",
        ):
            data = {"api_token": value}
            assert _resolve_env_values(data, "$") == data

    def test_non_string_values_are_untouched(self):
        data = {"count": 42, "flag": None, "rate": 0.5, "providers": []}
        assert _resolve_env_values(data, "$") == data

    def test_original_data_is_not_mutated(self, monkeypatch):
        monkeypatch.setenv("ENV_TOKEN", "token")
        data = {"providers": [{"api_token": "{env:ENV_TOKEN}"}]}
        copy = json.loads(json.dumps(data))
        _resolve_env_values(data, "$")
        assert data == copy


class TestResolveEnvValue:
    def test_resolves_set_variable(self, monkeypatch):
        monkeypatch.setenv("MY_API_TOKEN", "s3cr3t")
        assert resolve_env_value("{env:MY_API_TOKEN}") == "s3cr3t"

    def test_unset_variable_raises_with_key_path(self):
        with pytest.raises(ValueError, match="Value at '--token'"):
            resolve_env_value("{env:UNSET_TOKEN}", "--token")

    def test_plain_values_pass_through_unchanged(self):
        for value in ("sk-plain", "prefix-{env:X}", "{env:}", "", "sk-{"):
            assert resolve_env_value(value) == value


class TestLoadConfig:
    def test_returns_empty_dict_when_file_missing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config_module, "CONFIG_FILE", tmp_path / "missing.json")
        assert load_config() == {}

    def test_resolves_env_values(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ENV_TOKEN", "token")
        write_config(
            tmp_path,
            monkeypatch,
            {"providers": [{"api_token": "{env:ENV_TOKEN}"}], "default_provider": None},
        )
        config = load_config()
        assert config["providers"][0]["api_token"] == "token"

    def test_unresolved_env_reference_raises(self, tmp_path, monkeypatch):
        monkeypatch.delenv("UNSET_TOKEN", raising=False)
        write_config(tmp_path, monkeypatch, {"api_token": "{env:UNSET_TOKEN}"})
        with pytest.raises(ValueError, match="UNSET_TOKEN"):
            load_config()

    def test_plain_config_without_env_values_is_unchanged(self, tmp_path, monkeypatch):
        data = {"providers": [{"api_token": "sk-..."}], "default_provider": "p1"}
        write_config(tmp_path, monkeypatch, data)
        assert load_config() == data
