"""Tests for tool-call parsing in the exec command."""

from llm_commander.cli.exec_cmds import (
    ParsedToolCall,
    StreamStats,
    _accumulate_tool_call_deltas,
    _finalize_tool_calls,
    _parse_tool_calls,
)


def _delta(name=None, args=None, call_id=None):
    tool_call = {}
    if call_id is not None:
        tool_call["id"] = call_id
    function = {}
    if name is not None:
        function["name"] = name
    if args is not None:
        function["arguments"] = args
    if function:
        tool_call["function"] = function
    return tool_call


class TestAccumulateToolCallDeltas:
    def test_accumulates_id_name_and_arguments(self):
        accum: dict = {}
        _accumulate_tool_call_deltas(accum, 0, [_delta(call_id="call_1", name="get_weather")])
        _accumulate_tool_call_deltas(
            accum, 0, [_delta(args='{"locat')]
        )
        _accumulate_tool_call_deltas(accum, 0, [_delta(args='ion": "Tokyo"}')])
        _finalize_tool_calls(accum, stats := StreamStats())
        assert stats.tool_calls == [
            ParsedToolCall(id="call_1", name="get_weather", arguments='{"location": "Tokyo"}')
        ]

    def test_multiple_calls_keyed_by_index(self):
        accum: dict = {}
        _accumulate_tool_call_deltas(accum, 0, [_delta(call_id="c1", name="a"), _delta(call_id="c2", name="b")])
        _finalize_tool_calls(accum, stats := StreamStats())
        assert [c.name for c in stats.tool_calls] == ["a", "b"]

    def test_ignores_non_list(self):
        accum: dict = {}
        _accumulate_tool_call_deltas(accum, 0, "not a list")
        _finalize_tool_calls(accum, StreamStats())

    def test_entry_without_name_is_dropped(self):
        accum: dict = {}
        _accumulate_tool_call_deltas(accum, 0, [_delta(args='{"x":1}')])
        _finalize_tool_calls(accum, stats := StreamStats())
        assert stats.tool_calls == []


class TestParseToolCalls:
    def test_parses_full_tool_call(self):
        stats = StreamStats()
        _parse_tool_calls(
            [{"id": "c1", "function": {"name": "search", "arguments": '{"q":"x"}'}}],
            stats,
        )
        assert stats.tool_calls == [
            ParsedToolCall(id="c1", name="search", arguments='{"q":"x"}')
        ]

    def test_ignores_non_list(self):
        stats = StreamStats()
        _parse_tool_calls(None, stats)
        _parse_tool_calls("not a list", stats)
        assert stats.tool_calls == []

    def test_skips_malformed_entries(self):
        stats = StreamStats()
        _parse_tool_calls([{"no_function": True}, "junk"], stats)
        assert stats.tool_calls == []
