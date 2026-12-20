"""OpenAI-compatible endpoint client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from urllib.parse import urlparse, urlunparse

MODELS_TIMEOUT_SECONDS = 10


def models_endpoint(url: str) -> str:
    """Build the OpenAI-compatible GET /models URL from a provider base URL."""
    parsed = urlparse(url.rstrip("/"))
    path = parsed.path.rstrip("/")

    if path.endswith("/models"):
        models_path = path
    elif path.endswith("/chat/completions"):
        base_path = path[: -len("/chat/completions")]
        models_path = f"{base_path or '/v1'}/models"
    elif not path:
        models_path = "/v1/models"
    else:
        models_path = f"{path}/models"

    return urlunparse(
        (parsed.scheme, parsed.netloc, models_path, parsed.params, parsed.query, parsed.fragment)
    )


def chat_completions_endpoint(url: str) -> str:
    """Build the OpenAI-compatible POST /chat/completions URL from a provider URL."""
    parsed = urlparse(url.rstrip("/"))
    path = parsed.path.rstrip("/")

    if path.endswith("/chat/completions"):
        chat_path = path
    elif path.endswith("/models"):
        base_path = path[: -len("/models")]
        chat_path = f"{base_path or '/v1'}/chat/completions"
    elif not path:
        chat_path = "/v1/chat/completions"
    else:
        chat_path = f"{path}/chat/completions"

    return urlunparse(
        (parsed.scheme, parsed.netloc, chat_path, parsed.params, parsed.query, parsed.fragment)
    )


def fetch_provider_models(url: str, api_token: str) -> list[str]:
    """Call the provider's OpenAI-compatible /models endpoint and return model IDs."""
    models_url = models_endpoint(url)
    request = urllib.request.Request(
        models_url,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=MODELS_TIMEOUT_SECONDS) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Provider endpoint {models_url} returned HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Could not reach provider endpoint {models_url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ValueError(f"Provider endpoint {models_url} timed out") from exc

    try:
        payload = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Provider endpoint {models_url} returned invalid JSON") from exc

    models = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(models, list):
        raise ValueError(f"Provider endpoint {models_url} response must contain a 'data' list")

    model_ids: list[str] = []
    for model in models:
        model_id = model.get("id") if isinstance(model, dict) else None
        if not isinstance(model_id, str):
            raise ValueError(f"Provider endpoint {models_url} returned an invalid model entry")
        model_ids.append(model_id)
    return model_ids


def validate_provider_endpoint(url: str, api_token: str) -> int:
    """Validate the provider endpoint and return the number of available models."""
    return len(fetch_provider_models(url, api_token))
