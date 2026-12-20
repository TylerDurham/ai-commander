"""Tests for exec prompt resolution (file + inline prompt + tools file + extra params)."""

import json
from pathlib import Path

from llm_commander.cli.exec_cmds import _resolve_prompts

import pytest


def _write(tmp_path: Path, name: str, spec: object) -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


class TestResolvePrompts:
    def test_inline_prompt_only(self):
        assert _resolve_prompts("hi", None, None) == ("hi", None, [], {})

    def test_file_prompt_only(self, tmp_path):
        path = _write(tmp_path, "s.json", {"prompt": "from file"})
        assert _resolve_prompts(None, path, None) == ("from file", None, [], {})

    def test_file_with_system(self, tmp_path):
        path = _write(tmp_path, "s.json", {"system": "sys", "prompt": "from file"})
        assert _resolve_prompts(None, path, None) == ("from file", "sys", [], {})

    def test_tools_file_with_inline_prompt(self, tmp_path):
        tool = {
            "type": "function",
            "function": {"name": "search", "description": "d", "parameters": {}},
        }
        tools_path = _write(tmp_path, "tools.json", [tool])
        assert _resolve_prompts("hi", None, tools_path) == ("hi", None, [tool], {})

    def test_tools_file_with_prompt_file(self, tmp_path):
        tool = {
            "type": "function",
            "function": {"name": "search", "description": "d", "parameters": {}},
        }
        prompt_path = _write(tmp_path, "s.json", {"system": "sys", "prompt": "from file"})
        tools_path = _write(tmp_path, "tools.json", [tool])
        assert _resolve_prompts(None, prompt_path, tools_path) == (
            "from file",
            "sys",
            [tool],
            {},
        )

    def test_extra_params_are_passed_through(self, tmp_path):
        path = _write(
            tmp_path,
            "s.json",
            {"prompt": "from file", "temperature": 0.5, "max_tokens": 256},
        )
        assert _resolve_prompts(None, path, None) == (
            "from file",
            None,
            [],
            {"temperature": 0.5, "max_tokens": 256},
        )

    def test_reserved_keys_are_not_extra_params(self, tmp_path):
        path = _write(
            tmp_path,
            "s.json",
            {
                "system": "sys",
                "prompt": "from file",
                "messages": [{"role": "user", "content": "from messages"}],
                "tools": [],
                "temperature": 0.1,
            },
        )
        # messages takes precedence over prompt; tools/none are both reserved
        assert _resolve_prompts(None, path, None) == (
            "from messages",
            "sys",
            [],
            {"temperature": 0.1},
        )

    def test_file_and_inline_prompt_are_appended(self, tmp_path):
        path = _write(tmp_path, "s.json", {"system": "sys", "prompt": "from file"})
        assert _resolve_prompts("extra", path, None) == ("from file\n\nextra", "sys", [], {})

    def test_rejects_missing_file(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            _resolve_prompts(None, tmp_path / "nope.json", None)

    def test_rejects_missing_tools_file(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            _resolve_prompts("hi", None, tmp_path / "nope.json")

    def test_rejects_no_prompt_and_no_file(self):
        with pytest.raises(ValueError, match="prompt argument or a prompt file"):
            _resolve_prompts(None, None, None)
