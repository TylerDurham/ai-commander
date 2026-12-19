# AI Commander

A Python CLI built with [uv](https://docs.astral.sh/uv/) for project and package management and [Typer](https://typer.tiangolo.com/) for command-line interfaces.

## Usage

```bash
uv run aicmd --help
uv run aicmd --version
uv run aicmd config show
uv run aicmd config set model '"gpt-4"'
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
  "providers": [
    {
      "name": "openai",
      "url": "https://api.openai.com/v1",
      "api_token": "sk-..."
    }
  ]
}
```

API tokens are stored in plaintext in `config.json`, which is restricted to owner-only permissions. `provider list` masks tokens by default; pass `--show-tokens` to display them. If `--token` is omitted on `provider add`, the token is prompted with hidden input.

When adding or updating a provider, the CLI calls the OpenAI-compatible `GET /models` endpoint with `Authorization: Bearer <token>`, expects a JSON `data` list, and reports the model count. If the endpoint fails, the change is not saved. `provider validate` performs the same check on an already-stored provider.

The endpoint URL is normalized from the stored base URL: a root URL becomes `/v1/models`, `/chat/completions` URLs are trimmed back to their base path, and existing base paths (such as `/v1` or `/v1beta/openai`) get `/models` appended.

`provider add --default` (or an update with `--default`) pins that provider as `default_provider`. `provider list` marks it with `*`. Removing the default provider clears `default_provider`. `models` with no argument uses the default provider; otherwise pass a provider name.

## Project Structure

```
src/ai_commander/
├── __init__.py        # exports main entry point
├── config.py          # config file load/save/ensure
├── cli/
│   ├── app.py         # root Typer app, callback, registration
│   ├── config.py      # config show/set commands
│   └── __init__.py
├── provider/
│   ├── service.py     # provider CRUD and default-provider logic
│   ├── commands.py    # provider Typer commands
│   └── __init__.py
└── models/
    ├── client.py      # OpenAI-compatible /models endpoint client
    ├── commands.py    # models Typer command
    └── __init__.py
```

## Development

```bash
uv sync          # install dependencies
uv add <package> # add a dependency
uv run ai-commander
```
