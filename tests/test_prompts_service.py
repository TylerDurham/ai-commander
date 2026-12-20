"""Unit tests for the exec prompt spec file service."""

import json

from llm_commander.service.prompts import (
    extract_extra_params,
    extract_from_messages,
    extract_system_prompt,
    extract_user_prompt,
    load_prompt_file,
    load_tools_file,
    validate_tools,
)

import pytest


class TestLoadPromptFile:
    def test_loads_valid_object(self, tmp_path):
        path = tmp_path / "spec.json"
        path.write_text(json.dumps({"prompt": "hello"}), encoding="utf-8")
        assert load_prompt_file(path) == {"prompt": "hello"}

    def test_rejects_missing_file(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            load_prompt_file(tmp_path / "nope.json")

    def test_rejects_directory(self, tmp_path):
        with pytest.raises(ValueError, match="not a file"):
            load_prompt_file(tmp_path)

    def test_rejects_invalid_json(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        with pytest.raises(ValueError, match="not valid JSON"):
            load_prompt_file(path)

    def test_rejects_non_object_json(self, tmp_path):
        path = tmp_path / "list.json"
        path.write_text(json.dumps(["prompt"]), encoding="utf-8")
        with pytest.raises(ValueError, match="JSON object"):
            load_prompt_file(path)


class TestValidateTools:
    def test_returns_valid_list(self):
        tool = {"type": "function", "function": {"name": "get_weather"}}
        assert validate_tools([tool]) == [tool]

    def test_rejects_non_object_tool(self):
        with pytest.raises(ValueError, match="must be a JSON object"):
            validate_tools(["get_weather"])

    def test_rejects_tool_missing_function_name(self):
        with pytest.raises(ValueError, match="'function' object"):
            validate_tools([{"type": "function"}])

    def test_rejects_tool_with_non_string_name(self):
        with pytest.raises(ValueError, match="'function' object"):
            validate_tools([{"function": {"name": 42}}])


class TestLoadToolsFile:
    def test_loads_valid_array(self, tmp_path):
        path = tmp_path / "tools.json"
        path.write_text(
            json.dumps([{"type": "function", "function": {"name": "search"}}]),
            encoding="utf-8",
        )
        assert load_tools_file(path) == [
            {"type": "function", "function": {"name": "search"}}
        ]

    def test_rejects_missing_file(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            load_tools_file(tmp_path / "nope.json")

    def test_rejects_directory(self, tmp_path):
        with pytest.raises(ValueError, match="not a file"):
            load_tools_file(tmp_path)

    def test_rejects_invalid_json(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        with pytest.raises(ValueError, match="not valid JSON"):
            load_tools_file(path)

    def test_rejects_non_array_json(self, tmp_path):
        path = tmp_path / "obj.json"
        path.write_text(json.dumps({"tools": []}), encoding="utf-8")
        with pytest.raises(ValueError, match="JSON array"):
            load_tools_file(path)

    def test_rejects_empty_array(self, tmp_path):
        path = tmp_path / "empty.json"
        path.write_text(json.dumps([]), encoding="utf-8")
        with pytest.raises(ValueError, match="non-empty array"):
            load_tools_file(path)

    def test_rejects_malformed_tool(self, tmp_path):
        path = tmp_path / "bad_tool.json"
        path.write_text(json.dumps(["not an object"]), encoding="utf-8")
        with pytest.raises(ValueError, match="must be a JSON object"):
            load_tools_file(path)


class TestExtractExtraParams:
    def test_returns_empty_when_no_extra_keys(self):
        assert extract_extra_params({"prompt": "hi"}) == {}

    def test_returns_non_reserved_keys(self):
        spec = {"prompt": "hi", "temperature": 0.5, "max_tokens": 256}
        assert extract_extra_params(spec) == {"temperature": 0.5, "max_tokens": 256}

    def test_excludes_reserved_keys(self):
        spec = {
            "prompt": "hi",
            "system": "sys",
            "messages": [{"role": "user", "content": "x"}],
            "tools": [],
            "top_p": 0.9,
        }
        assert extract_extra_params(spec) == {"top_p": 0.9}

    def test_returns_all_keys_when_no_reserved(self):
        spec = {"temperature": 1.0, "seed": 42}
        assert extract_extra_params(spec) == {"temperature": 1.0, "seed": 42}


class TestExtractSystemPrompt:
    def test_returns_none_when_absent(self):
        assert extract_system_prompt({"prompt": "hi"}) is None

    def test_returns_system_string(self):
        assert extract_system_prompt({"system": "be terse", "prompt": "hi"}) == "be terse"

    def test_rejects_non_string_system(self):
        with pytest.raises(ValueError, match="'system' must be a string"):
            extract_system_prompt({"system": 42})


class TestExtractUserPrompt:
    def test_returns_prompt_string(self):
        assert extract_user_prompt({"prompt": "hi there"}) == "hi there"

    def test_rejects_when_no_prompt_or_messages(self):
        with pytest.raises(ValueError, match="'prompt' string or a 'messages' list"):
            extract_user_prompt({"system": "be terse"})

    def test_rejects_non_string_prompt(self):
        with pytest.raises(ValueError, match="'prompt' must be a string"):
            extract_user_prompt({"prompt": 42})

    def test_rejects_empty_prompt(self):
        with pytest.raises(ValueError, match="must not be empty"):
            extract_user_prompt({"prompt": "   "})

    def test_uses_messages_when_present(self):
        spec = {
            "prompt": "should be ignored",
            "messages": [{"role": "user", "content": "from messages"}],
        }
        assert extract_user_prompt(spec) == "from messages"


class TestExtractFromMessages:
    def test_returns_last_user_message(self):
        messages = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "reply"},
            {"role": "user", "content": "second"},
        ]
        assert extract_from_messages(messages) == "second"

    def test_rejects_empty_list(self):
        with pytest.raises(ValueError, match="non-empty list"):
            extract_from_messages([])

    def test_rejects_non_list(self):
        with pytest.raises(ValueError, match="non-empty list"):
            extract_from_messages({"role": "user"})

    def test_rejects_non_object_message(self):
        with pytest.raises(ValueError, match="JSON object"):
            extract_from_messages(["user: hi"])

    def test_rejects_when_no_user_message(self):
        with pytest.raises(ValueError, match="include a user message"):
            extract_from_messages([{"role": "assistant", "content": "hi"}])

    def test_rejects_empty_user_content(self):
        with pytest.raises(ValueError, match="must not be empty"):
            extract_from_messages([{"role": "user", "content": "   "}])
