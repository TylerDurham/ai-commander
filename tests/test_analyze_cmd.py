"""Tests for the analyze command's prompt construction and output path logic."""

from pathlib import Path

from llm_commander.cli.analyze_cmds import (
    DEFAULT_ANALYZE_PROMPT,
    _build_analyze_prompt,
    _resolve_output_path,
)


def test_build_analyze_prompt_combines_prompt_and_csv():
    result = _build_analyze_prompt("Analyze this.", "a,b\n1,2")
    assert result == "Analyze this.\n\nTimings data (CSV):\n" "a,b\n1,2"


def test_default_prompt_mentions_analysis_and_recommendations():
    assert "analysis" in DEFAULT_ANALYZE_PROMPT.lower()
    assert "recommendation" in DEFAULT_ANALYZE_PROMPT.lower()


def test_default_prompt_is_english_text():
    # sanity: the default is a non-trivial instruction, not empty
    assert len(DEFAULT_ANALYZE_PROMPT) > 50


def test_output_path_defaults_to_timings_stem_md():
    timings = Path("/some/dir/timings.csv")
    assert _resolve_output_path(None, timings) == Path("/some/dir/timings.md")


def test_output_path_uses_explicit_output():
    timings = Path("/some/dir/timings.csv")
    explicit = Path("/elsewhere/report.md")
    assert _resolve_output_path(explicit, timings) == explicit
