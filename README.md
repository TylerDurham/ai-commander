# AI Commander

Python CLI for hitting OpenAI-compatible endpoints for testing.

A Python CLI built with [uv](https://docs.astral.sh/uv/) for project and package management and [Typer](https://typer.tiangolo.com/) for command-line interfaces.

## Usage

```bash
uv run aicmd --help
uv run aicmd --version
uv run aicmd config show
uv run aicmd models default gpt-4o                        # validates and pins default model
uv run aicmd exec "Explain recursion"                        # uses default provider and model
uv run aicmd exec "Explain recursion" --provider openai --model gpt-4o
uv run aicmd provider add openai https://api.openai.com/v1 --token sk-... --default
uv run aicmd p add openai https://api.openai.com/v1 --token sk-... --default  # alias
uv run aicmd provider list
uv run aicmd provider validate openai
uv run aicmd provider remove openai
uv run aicmd p ls                    # aliases: ls = list, rm = remove
uv run aicmd p rm openai
uv run aicmd models list              # lists models for the default provider
uv run aicmd models ls                # alias for list
uv run aicmd models list openai       # lists models for a specific provider
uv run aicmd m list                   # alias for models
```

## Configuration

The config lives at `~/.config/ai-commander/config.json` (mode `0600`) and is created automatically. Providers are stored as a list under `"providers"`:

```json
{
  "default_provider": "openai",
  "default_model": "gpt-4o",
  "providers": [
    {
      "name": "openai",
      "url": "https://api.openai.com/v1",
      "api_token": "sk-...",
      "default_model": "gpt-4o"
    }
  ]
}
```

API tokens are stored in plaintext in `config.json`, which is restricted to owner-only permissions. `provider list` masks tokens by default; pass `--show-tokens` to display them. If `--token` is omitted on `provider add`, the token is prompted with hidden input.

When adding or updating a provider, the CLI calls the OpenAI-compatible `GET /models` endpoint with `Authorization: Bearer <token>`, expects a JSON `data` list, and reports the model count. If the endpoint fails, the change is not saved. `provider validate` performs the same check on an already-stored provider.

The endpoint URL is normalized from the stored base URL: a root URL becomes `/v1/models`, `/chat/completions` URLs are trimmed back to their base path, and existing base paths (such as `/v1` or `/v1beta/openai`) get `/models` appended.

`provider add --default` (or an update with `--default`) pins that provider as `default_provider`. `provider list` marks it with `*`. Removing the default provider clears `default_provider`. `models list` with no argument uses the default provider; otherwise pass a provider name.

Each provider can carry its own `default_model`. `models default <model>` validates that the model exists in a provider's `/models` list (default provider unless `--provider` is given) and pins it as that provider's `default_model`. `provider add` also accepts `--model` to do the same. `provider list` shows each provider's default model; `models list` marks the effective default model with `*`.

`exec` POSTs a streaming chat-completions payload (`model`, a user message containing the prompt, and `"stream": true`) to the OpenAI-compatible `/chat/completions` endpoint. It shows a spinner until the first chunk arrives, then streams reply content as SSE chunks are received. After completion it prints an execution stats table with total time, tokens/sec, completion tokens (from `usage` when provided, otherwise estimated from character count), prompt/total tokens when available, and chunk count. `--provider` defaults to `default_provider`; `--model` defaults to the resolved provider's `default_model`, falling back to the global `default_model`. `--provider` has shell autocompletion for configured provider names; `--model` autocompletes model IDs from the selected provider (or the default provider). Enable shell completion with `aicmd --install-completion`.

## How It Works

The CLI is split into two layers that communicate in one direction:

- **CLI layer** — the `aicmd` entry point builds a root Typer app and registers command groups (`exec`, `config`, `providers`, `models`) on it. Each command group is a Typer sub-app defined in its own module; commands parse arguments, call into the service layer, and render output with Rich. Shell autocompletion for provider and model names is provided by a small shared helper module in the same layer.
- **Service layer** — pure functions, no CLI or HTTP output. Config loading/saving and provider/model lookup logic (defaults, add/remove, resolution) live here, along with the OpenAI-compatible endpoint client that builds request URLs and calls `/models`.

Commands never talk to each other; they all go through the service layer, which keeps the logic testable in isolation. A typical flow: `exec` resolves the requested provider and model (falling back to the defaults from config), the endpoint client POSTs the streaming chat-completions payload, and the command streams the reply back to the terminal while collecting token stats.

## Development

```bash
uv sync          # install dependencies
uv add <package> # add a dependency
uv run aicmd
```
