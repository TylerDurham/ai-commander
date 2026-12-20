---
date-created: 2026-12-20T12:49:09
date-modified: 2026-12-20T12:59:30
---

# AI Commander

Python CLI for hitting OpenAI-compatible endpoints for testing, built with [uv](https://docs.astral.sh/uv/) for project and package management and [Typer](https://typer.tiangolo.com/) for command-line interfaces.

I wrote this tool when I started exploring running models locally, and found myself running `curl` so many times, I figured I'd make life a little easier. It got me

familiar with the [Open AI API Specification](https://developers.openai.com/api/reference/overview/) and I learned a lot about the models I run in my local AI lab.

This tool was built using `Qwen3.8-27B-UD-Q4_K_M` paired with `Qwen3.8-27B-DFlash2` running on the [oMLX](https://omlx.ai/) inference engine on Apple Silicon. A secondary objective of this project was to test local AI coding, documentation, and troubleshooting... and the objective was simple: *Don't use Claude Code*. With the model above, the goal was met. Rather than purely "vibe-coding", I fed _reasonable_ tasks into the agent (my harness was [OpenCode](https://opencode.ai/)), and the models performed ***exceptionally*** well.

## Table of Contents

- [Installation](#installation)
- [Command Examples](#command-examples)
- [Configuration](#configuration)
  - [Environment Variable Values](#environment-variable-values)
- [Running Prompts & Tools](#running-prompts--tools)
  - [Using Prompt Files](#using-prompt-files)
  - [Using Tool Files](#using-tool-files)
  - [Using Extra Request Parameters](#using-extra-request-parameters)
- [Analyzing LLM Performance](#analyzing-llm-performance)
  - [Gathering Timing Stats](#gathering-timing-stats)
  - [Analyzing Timing Stats](#analyzing-timing-stats)
- [Sample Prompts You Can Use](#sample-prompts-you-can-use)
- [How It Works](#how-it-works)
- [Development](#development)

## Installation

Install the `aicmd` command into `~/.local/bin` (so it's directly on your PATH) and set up shell completion:

```bash
./install.sh
```

Or, for local development, install editable into the project environment (run the CLI with `uv run aicmd` from the repo root):

```bash
./install.sh --dev
```

`install.sh` installs [uv](https://docs.astral.sh/uv/) automatically if it's not already present.

## Command Examples

| Command | Description | Example |
| --- | --- | --- |
| `aicmd --help` | Show help | `aicmd --help` |
| `aicmd --version` | Show the version | `aicmd --version` |
| `aicmd config show` | Show the config file location and its contents | `aicmd config show` |
| `aicmd exec` | Execute a prompt against a provider; uses the default provider and model unless given | `aicmd exec "Explain recursion"` |
|  | Specify the provider and model explicitly | `aicmd exec "Explain recursion" --provider openai --model gpt-4o` |
|  | Prompt from a JSON file (prompt arg optional) | `aicmd exec --file spec.json` |
|  | Also send tools from a JSON file | `aicmd exec --file spec.json --tools tools.json` |
|  | Inline prompt + tools file | `aicmd exec "What's the weather?" -t tools.json` |
|  | Append timing stats to a CSV | `aicmd exec "Explain recursion" -T timings.csv` |
| `aicmd analyze` | Send a timings CSV to a model for analysis (default prompt) | `aicmd analyze timings.csv` |
|  | Custom analysis prompt | `aicmd analyze timings.csv "Summarize speed."` |
|  | Use a different model | `aicmd analyze timings.csv --model llama-3.3-70b` |
|  | Use a different provider | `aicmd analyze timings.csv --provider ollama` |
|  | Combine provider, model, and output file | `aicmd analyze timings.csv --provider openai --model gpt-4o -o report.md` |
|  | Write the analysis to a file | `aicmd analyze timings.csv -o report.md` |
| `aicmd provider add` | Add (or update) a provider; `p` is an alias for `provider` | `aicmd provider add openai https://api.openai.com/v1 --token sk-... --default` |
|  | Aliased form | `aicmd p add openai https://api.openai.com/v1 --token sk-... --default` |
| `aicmd provider list` | List all registered providers; `ls` is an alias | `aicmd provider list` |
|  | Aliased form | `aicmd p ls` |
| `aicmd provider validate` | Validate a stored provider by calling its `/models` endpoint | `aicmd provider validate openai` |
| `aicmd provider remove` | Remove a provider; `rm` is an alias | `aicmd provider remove openai` |
|  | Aliased form | `aicmd p rm openai` |
| `aicmd models list` | List models for the default provider; `ls` and `m` are aliases | `aicmd models list` |
|  | List models for a specific provider | `aicmd models list openai` |
|  | Aliased form | `aicmd m list` |
| `aicmd models default` | Validate and pin a provider's default model | `aicmd models default gpt-4o` |

## Configuration

The config lives at `~/.config/ai-commander/config.json` (mode `0600`) and is created automatically. While the config file is set with

`0600` permissions, you may wish to load an `api_token` from `env`. See the next section on ***Environment Variable Values***.

Providers are stored as a list under `"providers"`:

```json
{
  "default_provider": "openai",
  "providers": [
    {
      "name": "openai",
      "url": "https://api.openai.com/v1",
      "api_token": "sk-...",
      "default_model": "gpt-4o"
    },
    {
      "name": "ollama",
      "url": "https://ollama.my-domain.com/v1",
      "api_token": "{env:MY_AI_API_TOKEN}",
      "default_model": "qwen3.5:latest"
    }
  ]
}
```

Each provider carries its own `default_model`, so different providers can default to different models. There is no global default model — the model is always resolved from the selected provider (or passed explicitly with `--model`).

API tokens are stored in plaintext in `config.json`, which is restricted to owner-only permissions. `provider list` masks tokens by default; pass `--show-tokens` to display them. If `--token` is omitted on `provider add`, the token is prompted with hidden input.

### Environment Variable Values

A string value that consists entirely of a single `{env:MY_ENV_VAR}` reference is replaced with the value of that environment variable when the config is loaded. This keeps secrets out of `config.json`:

```json
{
  "providers": [
    {
      "name": "openai",
      "url": "https://api.openai.com/v1",
      "api_token": "{env:OPENAI_API_KEY}",
      "default_model": "gpt-4o"
    }
  ]
}
```

The replacement works at any depth in the config. Only exact `{env:VAR}` values are substituted — strings that merely contain one (e.g. `"prefix-{env:VAR}"`) are left as-is, as are malformed references. If the referenced variable is not set, the command fails with an error naming the variable and the config key, and exits with a non-zero status.

The same syntax works on the command line for `provider add --token` (`-t`):

```bash
aicmd p add openai https://api.openai.com/v1 -t {env:OPENAI_API_KEY}
```

The reference is stored as-is in the config, so the actual token value is never persisted. The resolved value is used only for the endpoint validation that happens before anything is saved, and the variable must be set in the environment for the command to succeed. A plain (non-`{env:...}`) token is stored as-is, as before.

When adding or updating a provider, the CLI calls the OpenAI-compatible `GET /models` endpoint with `Authorization: Bearer <token>`, expects a JSON `data` list, and reports the model count. If the endpoint fails, the change is not saved. `provider validate` performs the same check on an already-stored provider.

The endpoint URL is normalized from the stored base URL: a root URL becomes `/v1/models`, `/chat/completions` URLs are trimmed back to their base path, and existing base paths (such as `/v1` or `/v1beta/openai`) get `/models` appended.

`provider add --default` (or an update with `--default`) pins that provider as `default_provider`. `provider list` marks it with `*`. Removing the default provider clears `default_provider`. `models list` with no argument uses the default provider; otherwise pass a provider name.

`models default <model>` validates that the model exists in a provider's `/models` list (default provider unless `--provider` is given) and pins it as that provider's `default_model`. `provider add` also accepts `--model` to do the same. `provider list` shows each provider's default model; `models list` marks the default model with `*`.

`exec` POSTs a streaming chat-completions payload (`model`, a user message containing the prompt, and `"stream": true`) to the OpenAI-compatible `/chat/completions` endpoint. It shows a spinner until the first chunk arrives, then streams reply content as SSE chunks are received. After completion it prints an execution stats table with total time, tokens/sec, completion tokens (from `usage` when provided, otherwise estimated from character count), prompt/total tokens when available, and chunk count. `--provider` defaults to `default_provider`; `--model` defaults to the resolved provider's `default_model`. `--provider` has shell autocompletion for configured provider names; `--model` autocompletes model IDs from the selected provider (or the default provider). Enable shell completion with `aicmd --install-completion`.

## Running Prompts & Tools

### Using Prompt Files

`exec` can take its prompt from a JSON file via `--file` (`-f`). When `--file` is given, the positional prompt argument is optional (though you can still pass both — the inline prompt is appended to the file's prompt). The file is a JSON object with:

- `prompt` (string) — the user message, and
- optionally `system` (string) — a system prompt sent ahead of the user message.

```json
{
  "system": "You are a terse code reviewer.",
  "prompt": "Review this function for bugs."
}
```

As an alternative to `prompt`, the file may instead contain a `messages` array (the last `user` message is used as the prompt), which is handy when you want to pass a short multi-turn context.

### Using Tool Files

Pass a standalone tools file via `--tools` (`-t`). The file is a JSON array of OpenAI function-tool objects. The tools are sent in the chat-completions request and, if the model responds with a `tool_calls` payload, the requested tool calls are shown in a "Tool calls requested" panel after the reply.

```json
[
  {
    "type": "function",
    "function": {
      "name": "get_weather",
      "description": "Get the current weather for a location.",
      "parameters": {
        "type": "object",
        "properties": {
          "location": { "type": "string" }
        },
        "required": ["location"]
      }
    }
  }
]
```

The tools file is independent of the prompt spec, so you can reuse the same tools file across different prompts. This only *requests* tool calls; the CLI does not execute them. See `samples/agent_tools.json` for a multi-tool example.

> [!Important] Tools are not called!
> The tools specified in the tools file will not be run. It is only to show how the LLM will respond to tool prompts.

### Using Extra Request Parameters

Any prompt-spec key other than `prompt`, `system`, `messages`, and `tools` is passed through to the chat-completions request as-is. This lets you set standard parameters like `temperature`, `max_tokens`, `top_p`, `seed`, or provider-specific ones like `reasoning_effort` without code changes:

```json
{
  "system": "You are a helpful travel planner.",
  "prompt": "Suggest a one-day itinerary for visiting Lisbon in autumn.",
  "temperature": 0.1,
  "max_tokens": 512
}
```

If the provider doesn't recognize a parameter, it will return an error, which is surfaced in the CLI output. See `samples/low_temperature.json` for an example.

## Analyzing LLM Performance

### Gathering Timing Stats

Pass `--timings` (`-T`) a file path to append the run's timing and token stats in `CSV` format. The file is created with a header if it doesn't exist, and appended to if it does — handy for benchmarking the same prompt across models or runs.

**Timing a Simple Prompt:**

```bash
aicmd exec "Explain recursion" -T timings.csv
```

**Timing a File Prompt with Tools:**

```bash
aicmd exec -f ./samples/call_weather_tool.json -T ./samples/agent_tools.json -T timings.csv
```

Columns: `provider, model, Total Time, Tokens per Second, Completion Tokens, Prompt Tokens, Total Tokens, Chunks, Prompt`. The `Prompt` column holds the first 100 characters of the prompt used. Prompt/total token fields are left blank when the provider doesn't report usage; completion tokens are estimated from output length when not provided.

### Analyzing Timing Stats

The `analyze` command sends a timings CSV to a model for analysis. Pass the CSV file path (required) and, optionally, a custom analysis prompt. If no prompt is given, a default prompt is used that asks the model to perform a basic analysis and provide insights and recommendations. `--provider` and `--model` work the same as with `exec`.

```bash
aicmd analyze timings.csv                  # default analysis prompt
aicmd analyze timings.csv "Is latency OK?" # custom analysis prompt
aicmd analyze timings.csv -p openai -m gpt-4o
aicmd analyze timings.csv -o report.md     # write the analysis to report.md
```

The command appends the CSV contents to the analysis prompt and streams the model's reply back to the terminal.

The analysis is always written to a markdown file via `--output` (`-o`). If you supply a path, it's used as-is. If you omit it, the analysis is saved next to the timings file using the same base name with a `.md` extension (e.g. `timings.csv` → `timings.md`). Parent directories are created as needed.

Here's an example of the feature in action:

- [sample-timings.sh](sample-timings.sh) — the script that generated the sample runs
- [sample-timings.csv](sample-timings.csv) — the collected timings data
- [sample-timings.md](sample-timings.md) — the resulting analysis

## Sample Prompts You Can Use

The `samples/` directory contains ready-to-use prompt specs that exercise different `exec` features. Use them as starting points or as a quick smoke test against a provider.

**Basic prompt** — a plain prompt with no system message or extra parameters.

```bash
aicmd exec -f samples/explain_recursion.json
```

**System + prompt** — a system message shapes the model's tone and output format.

```bash
aicmd exec -f samples/summarize.json       # terse two-sentence summary
aicmd exec -f samples/code_review.json     # terse code review
aicmd exec -f samples/travel_planner.json  # travel recommendations
```

**Multi-turn messages** — a `messages` array passes a short conversation; the last user message is the prompt. Useful for testing follow-up behavior.

```bash
aicmd exec -f samples/multi_turn.json
```

**Tool calls** — pair a prompt spec with a tools file via `--tools` (`-t`). The model returns a `tool_calls` payload, which is shown in a "Tool calls requested" panel. The CLI does not execute the tools.

```bash
aicmd exec -f samples/call_weather_tool.json    -t samples/agent_tools.json
aicmd exec -f samples/call_web_search_tool.json -t samples/agent_tools.json
aicmd exec -f samples/call_python_tool.json     -t samples/agent_tools.json
```

**Extra parameters** — pass-through fields like `temperature` and `max_tokens` are sent in the request as-is.

```bash
aicmd exec -f samples/low_temperature.json
```

**Inline prompt with tools** — you can combine a positional prompt argument with `--tools` for a quick one-off:

```bash
aicmd exec "What's the weather in Tokyo?" -t samples/agent_tools.json
```

Each run prints the streamed reply (if any), the tool calls the model requested (if any), and an execution stats table with total time, tokens/sec, completion tokens, prompt/total tokens when available, and chunk count.

## How It Works

The CLI is split into two layers that communicate in one direction:

- **CLI layer** — the `aicmd` entry point builds a root Typer app and registers command groups (`exec`, `config`, `providers`, `models`) on it. Each command group is a Typer sub-app defined in its own module; commands parse arguments, call into the service layer, and render output with Rich. Shell autocompletion for provider and model names is provided by a small shared helper module in the same layer.
- **Service layer** — pure functions, no CLI or HTTP output. Config loading/saving and provider/model lookup logic (defaults, add/remove, resolution) live here, along with the OpenAI-compatible endpoint client that builds request URLs and calls `/models`.

Commands never talk to each other; they all go through the service layer, which keeps the logic testable in isolation. A typical flow: `exec` resolves the requested provider and model (falling back to the defaults from config), the endpoint client POSTs the streaming chat-completions payload, and the command streams the reply back to the terminal while collecting token stats.

## Development

For a local development setup, install editable into the project environment (see [Installation](#installation)):

```bash
./install.sh --dev
uv run aicmd     # run the CLI from the repo root
uv add <package> # add a dependency
```
