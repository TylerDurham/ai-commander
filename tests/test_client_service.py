"""Unit tests for the OpenAI-compatible endpoint client."""

import io
import json
import urllib.error
import urllib.request

from llm_commander.service import client

import pytest


class TestModelsEndpoint:
    @pytest.mark.parametrize(
        ("base_url", "expected"),
        [
            # Root URL gets /v1/models
            ("https://api.openai.com", "https://api.openai.com/v1/models"),
            ("https://api.openai.com/", "https://api.openai.com/v1/models"),
            # Existing /v1 base path
            ("https://api.openai.com/v1", "https://api.openai.com/v1/models"),
            # Custom base path (e.g. Ollama-style /v1beta/openai)
            ("https://host.local/v1beta/openai", "https://host.local/v1beta/openai/models"),
            # Already a /models URL
            ("https://host.local/v1/models", "https://host.local/v1/models"),
            # Trailing slash on /models URL
            ("https://host.local/v1/models/", "https://host.local/v1/models"),
        ],
    )
    def test_builds_models_url(self, base_url, expected):
        assert client.models_endpoint(base_url) == expected


class TestChatCompletionsEndpoint:
    @pytest.mark.parametrize(
        ("base_url", "expected"),
        [
            ("https://api.openai.com", "https://api.openai.com/v1/chat/completions"),
            ("https://api.openai.com/v1", "https://api.openai.com/v1/chat/completions"),
            ("https://host.local/v1beta/openai", "https://host.local/v1beta/openai/chat/completions"),
            # Already a /chat/completions URL
            ("https://host.local/v1/chat/completions", "https://host.local/v1/chat/completions"),
            # A /models URL is trimmed back to the base path
            ("https://host.local/v1/models", "https://host.local/v1/chat/completions"),
            # Root of a /models URL maps to /v1
            ("https://host.local/models", "https://host.local/v1/chat/completions"),
        ],
    )
    def test_builds_chat_completions_url(self, base_url, expected):
        assert client.chat_completions_endpoint(base_url) == expected


def _patch_urlopen(monkeypatch, *, body: bytes | None = None, error=None) -> list:
    """Patch urllib.request.urlopen; return a list of captured requests."""
    captured: list[urllib.request.Request] = []

    def fake_urlopen(request, timeout=None, **kwargs):
        captured.append(request)
        if error is not None:
            raise error
        return io.BytesIO(body or b"{}")

    monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
    return captured


def _models_payload(*model_ids: str) -> bytes:
    return json.dumps({"data": [{"id": mid} for mid in model_ids]}).encode("utf-8")


class TestFetchProviderModels:
    def test_returns_model_ids(self, monkeypatch):
        captured = _patch_urlopen(monkeypatch, body=_models_payload("gpt-4o", "gpt-4o-mini"))
        assert client.fetch_provider_models("https://api.openai.com/v1", "tok") == [
            "gpt-4o",
            "gpt-4o-mini",
        ]

    def test_returns_empty_list_for_no_models(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=json.dumps({"data": []}).encode("utf-8"))
        assert client.fetch_provider_models("https://api.openai.com/v1", "tok") == []

    def test_sends_bearer_token_and_accept_header(self, monkeypatch):
        captured = _patch_urlopen(monkeypatch, body=_models_payload("m1"))
        client.fetch_provider_models("https://api.openai.com/v1", "secret")
        request = captured[0]
        assert request.get_header("Authorization") == "Bearer secret"
        assert request.get_header("Accept") == "application/json"
        assert request.get_method() == "GET"

    def test_uses_normalized_models_url(self, monkeypatch):
        captured = _patch_urlopen(monkeypatch, body=_models_payload("m1"))
        client.fetch_provider_models("https://api.openai.com", "tok")
        assert captured[0].full_url == "https://api.openai.com/v1/models"

    def test_passes_timeout(self, monkeypatch):
        def fake_urlopen(request, timeout=None, **kwargs):
            assert timeout == client.MODELS_TIMEOUT_SECONDS
            return io.BytesIO(_models_payload())

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
        client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_http_error_raises_value_error_with_status(self, monkeypatch):
        error = urllib.error.HTTPError(
            url="https://api.openai.com/v1/models",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b""),
        )
        _patch_urlopen(monkeypatch, error=error)
        with pytest.raises(ValueError, match="HTTP 401"):
            client.fetch_provider_models("https://api.openai.com/v1", "bad-token")

    def test_url_error_raises_value_error(self, monkeypatch):
        error = urllib.error.URLError("connection refused")
        _patch_urlopen(monkeypatch, error=error)
        with pytest.raises(ValueError, match="Could not reach"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_timeout_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, error=TimeoutError())
        with pytest.raises(ValueError, match="timed out"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_invalid_json_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=b"not json")
        with pytest.raises(ValueError, match="invalid JSON"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_missing_data_list_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=json.dumps({"models": []}).encode("utf-8"))
        with pytest.raises(ValueError, match="'data' list"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_non_dict_payload_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=json.dumps([]).encode("utf-8"))
        with pytest.raises(ValueError, match="'data' list"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_entry_without_id_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=json.dumps({"data": [{"name": "m1"}]}).encode("utf-8"))
        with pytest.raises(ValueError, match="invalid model entry"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")

    def test_non_string_id_raises_value_error(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=json.dumps({"data": [{"id": 123}]}).encode("utf-8"))
        with pytest.raises(ValueError, match="invalid model entry"):
            client.fetch_provider_models("https://api.openai.com/v1", "tok")


class TestValidateProviderEndpoint:
    def test_returns_model_count(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=_models_payload("m1", "m2", "m3"))
        assert client.validate_provider_endpoint("https://api.openai.com/v1", "tok") == 3

    def test_propagates_fetch_errors(self, monkeypatch):
        _patch_urlopen(monkeypatch, body=b"not json")
        with pytest.raises(ValueError, match="invalid JSON"):
            client.validate_provider_endpoint("https://api.openai.com/v1", "tok")
