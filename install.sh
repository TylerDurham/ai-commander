#!/usr/bin/env bash
#
# install.sh — install the AI Commander CLI (aicmd).
#
# By default the app is installed into ~/.local/bin (via `uv tool install`)
# so `aicmd` is available directly on PATH. Shell completion is installed
# automatically.
#
# With --dev the app is installed editable into the project environment for
# local development (use `uv run aicmd` from the repo root).
#
# Usage:
#   ./install.sh            # install aicmd into ~/.local/bin (default)
#   ./install.sh --dev      # editable install for local development
#   ./install.sh --help     # show this help

set -euo pipefail

# --- helpers -----------------------------------------------------------------

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# --- run from the directory containing this script ---------------------------
cd "$(dirname "${BASH_SOURCE[0]}")"

# --- parse flags -------------------------------------------------------------
dev=0
for arg in "$@"; do
  case "$arg" in
    --dev)  dev=1 ;;
    -h|--help)
      sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) die "unknown option: $arg (see --help)" ;;
  esac
done

# --- ensure uv is available --------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  info "uv not found — installing via the official installer..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  # The installer puts uv in ~/.local/bin; make it visible this run.
  export PATH="$HOME/.local/bin:$PATH"
fi

info "uv version: $(uv --version)"

if [ "$dev" -eq 1 ]; then
  # --- development install (editable, project environment) -------------------
  info "Installing ai-commander in editable mode for development..."
  uv sync --frozen
  info "Done. Run the CLI from the repo root with:  uv run aicmd --help"
else
  # --- standard install (into ~/.local/bin, on PATH) -------------------------
  info "Installing ai-commander into ~/.local/bin..."
  uv tool install . --editable

  # --- install shell completion ---------------------------------------------
  # Try auto-detection first. On some terminals (e.g. tmux, CI) shellingham
  # can't find the shell process and detection fails, so fall back to an
  # explicit shell rather than silently skipping completion.
  info "Installing shell completion..."
  if aicmd --install-completion; then
    info "Shell completion installed (restart your terminal to enable it)."
  else
    case "${SHELL:-}" in
      */zsh)
        info "Shell auto-detection failed — installing zsh completion explicitly..."
        if aicmd --install-completion zsh; then
          info "Zsh shell completion installed (restart your terminal to enable it)."
        else
          warn "Could not install zsh shell completion."
        fi
        ;;
      */bash)
        info "Shell auto-detection failed — installing bash completion explicitly..."
        if aicmd --install-completion bash; then
          info "Bash shell completion installed (restart your terminal to enable it)."
        else
          warn "Could not install bash shell completion."
        fi
        ;;
      *)
        warn "Could not install shell completion (auto-detection failed and SHELL is not zsh/bash)."
        warn "Install it manually with:  aicmd --install-completion zsh"
        ;;
    esac
  fi

  # --- verify ----------------------------------------------------------------
  if aicmd --version >/dev/null 2>&1; then
    info "Install complete. Make sure ~/.local/bin is on your PATH, then run:"
    info "  aicmd --help"
  else
    die "aicmd --version failed — install may have gone wrong."
  fi
fi
