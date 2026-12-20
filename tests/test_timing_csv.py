"""Tests for exec timing CSV output."""

import csv

from llm_commander.cli.exec_cmds import StreamStats, append_timing_csv

HEADER = [
    "provider",
    "model",
    "Total Time",
    "Tokens per Second",
    "Completion Tokens",
    "Prompt Tokens",
    "Total Tokens",
    "Chunks",
    "Prompt",
]


def _stats(**kwargs) -> StreamStats:
    base = dict(
        prompt_tokens=100,
        completion_tokens=200,
        total_tokens=300,
        chunks=10,
        content_chars=800,
    )
    base.update(kwargs)
    return StreamStats(**base)


def _read_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_creates_file_with_header(tmp_path):
    path = tmp_path / "timings.csv"
    append_timing_csv(path, "openai", "gpt-4o", 1.5, _stats(), "Explain recursion in Python.")
    rows = _read_rows(path)
    assert rows[0] == HEADER
    assert len(rows) == 2
    assert rows[1] == [
        "openai",
        "gpt-4o",
        "1.50",
        "133.3",
        "200",
        "100",
        "300",
        "10",
        "Explain recursion in Python.",
    ]


def test_appends_without_repeating_header(tmp_path):
    path = tmp_path / "timings.csv"
    append_timing_csv(path, "openai", "gpt-4o", 1.0, _stats(), "first prompt")
    append_timing_csv(path, "openai", "gpt-4o-mini", 2.0, _stats(chunks=5), "second prompt")
    rows = _read_rows(path)
    assert len(rows) == 3  # header + 2 data rows
    assert rows[1][1] == "gpt-4o"
    assert rows[1][8] == "first prompt"
    assert rows[2][1] == "gpt-4o-mini"
    assert rows[2][7] == "5"
    assert rows[2][8] == "second prompt"


def test_blank_token_fields_when_usage_absent(tmp_path):
    path = tmp_path / "timings.csv"
    append_timing_csv(
        path,
        "local",
        "qwen",
        0.5,
        _stats(prompt_tokens=None, total_tokens=None, completion_tokens=None),
        "hello",
    )
    rows = _read_rows(path)
    # completion is estimated from content_chars (800 / 4 = 200)
    assert rows[1] == ["local", "qwen", "0.50", "400.0", "200", "", "", "10", "hello"]


def test_prompt_truncated_to_100_chars(tmp_path):
    path = tmp_path / "timings.csv"
    long_prompt = "x" * 250
    append_timing_csv(path, "p", "m", 1.0, _stats(), long_prompt)
    rows = _read_rows(path)
    assert len(rows[1][8]) == 100
    assert rows[1][8] == "x" * 100


def test_creates_parent_directories(tmp_path):
    path = tmp_path / "nested" / "dir" / "timings.csv"
    append_timing_csv(path, "p", "m", 1.0, _stats(), "hi")
    assert path.exists()


def test_empty_file_gets_header(tmp_path):
    path = tmp_path / "timings.csv"
    path.write_text("", encoding="utf-8")
    append_timing_csv(path, "p", "m", 1.0, _stats(), "hi")
    rows = _read_rows(path)
    assert len(rows) == 2  # header + 1 row, no duplicate header


def test_all_fields_are_double_quoted(tmp_path):
    path = tmp_path / "timings.csv"
    append_timing_csv(path, "p", "m", 1.0, _stats(prompt_tokens=None, total_tokens=None), "hello, world")
    raw = path.read_text(encoding="utf-8").strip().splitlines()
    # Header line: every column wrapped in double quotes.
    assert raw[0] == ",".join(f'"{col}"' for col in HEADER)
    # Data line: every field wrapped in double quotes, blank fields as "".
    assert raw[1] == '"p","m","1.00","200.0","200","","","10","hello, world"'
