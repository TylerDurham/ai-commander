#!/usr/bin/env python3
"""Regenerate the 'Table of Contents' section in README.md.

Parses all headings in the file, builds a nested TOC with GitHub-style
anchors, and replaces (or inserts) the '## Table of Contents' section.
Idempotent: safe to run repeatedly.

Usage:  python3 update_toc.py [path-to-readme]
        (defaults to README.md in the current directory)
"""

import re
import sys
from pathlib import Path

TOC_HEADING = "Table of Contents"
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def github_anchor(text: str) -> str:
    """Compute the GitHub anchor slug for a heading's text."""
    text = text.strip().lower()
    # Drop markdown inline-code backticks and other punctuation GitHub ignores.
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = text.replace(" ", "-")
    return text


def parse_headings(lines: list[str]) -> list[tuple[int, str, int]]:
    """Return (level, title, line_index) for every real heading.

    Skips headings inside fenced code blocks and the TOC section itself.
    """
    headings: list[tuple[int, str, int]] = []
    in_fence = False
    fence_marker: str | None = None
    in_toc = False
    toc_level = 0

    for i, line in enumerate(lines):
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_marker = True, marker
            elif marker == fence_marker:
                in_fence, fence_marker = False, None
            continue
        if in_fence:
            continue

        m = HEADING_RE.match(line)
        if not m:
            continue
        level, title = len(m.group(1)), m.group(2)

        if not in_toc and title.strip() == TOC_HEADING:
            in_toc = True
            toc_level = level
            continue
        if in_toc:
            # TOC ends at the next heading of the same or higher level.
            if level <= toc_level:
                in_toc = False
            else:
                continue

        headings.append((level, title, i))

    return headings


def build_toc(headings: list[tuple[int, str, int]]) -> list[str]:
    """Build the TOC markdown lines with 2-space indentation per level.

    A level-1 title heading (the document's main title) is excluded: a TOC
    that starts by linking to the top of the page is noise, and nesting every
    section under it looks wrong.
    """
    headings = [h for h in headings if h[0] > 1]
    if not headings:
        return []
    min_level = min(level for level, _, _ in headings)
    # Track anchor counts to disambiguate duplicate headings.
    seen: dict[str, int] = {}
    entries: list[tuple[int, str, str]] = []  # (level, anchor, title)
    for level, title, _ in headings:
        base = github_anchor(title)
        count = seen.get(base, 0)
        seen[base] = count + 1
        anchor = base if count == 0 else f"{base}-{count}"
        entries.append((level, anchor, title))

    lines: list[str] = []
    for level, anchor, title in entries:
        indent = "  " * (level - min_level)
        lines.append(f"{indent}- [{title}](#{anchor})")
    return lines


def find_toc_block(lines: list[str]) -> tuple[int, int] | None:
    """Return (start, end_exclusive) of the existing TOC section, or None."""
    in_fence = False
    fence_marker: str | None = None
    for i, line in enumerate(lines):
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_marker = True, marker
            elif marker == fence_marker:
                in_fence, fence_marker = False, None
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m and m.group(2).strip() == TOC_HEADING and len(m.group(1)) == 2:
            # Section runs until the next heading of level <= 2.
            j = i + 1
            in_fence2 = False
            marker2: str | None = None
            while j < len(lines):
                fence = FENCE_RE.match(lines[j])
                if fence:
                    marker = fence.group(1)
                    if not in_fence2:
                        in_fence2, marker2 = True, marker
                    elif marker == marker2:
                        in_fence2, marker2 = False, None
                elif not in_fence2:
                    hm = HEADING_RE.match(lines[j])
                    if hm and len(hm.group(1)) <= 2:
                        break
                j += 1
            return i, j
    return None


def insert_point(lines: list[str]) -> int:
    """Line index where a new TOC section should be inserted: right after the
    first level-1 heading block (and any blank lines following it)."""
    in_fence = False
    fence_marker: str | None = None
    title_end = None
    for i, line in enumerate(lines):
        fence = FENCE_RE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_marker = True, marker
            elif marker == fence_marker:
                in_fence, fence_marker = False, None
            continue
        if in_fence:
            continue
        m = HEADING_RE.match(line)
        if m and len(m.group(1)) == 1:
            title_end = i
            break
        if m and len(m.group(1)) >= 2:
            break
    if title_end is None:
        return 0
    # Skip the title line and any blank lines after it.
    j = title_end + 1
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    return j


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("README.md")
    if not path.is_file():
        print(f"error: {path} not found (run from the repo root)", file=sys.stderr)
        return 1

    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    headings = parse_headings(lines)
    toc_lines = build_toc(headings)
    if not toc_lines:
        print("error: no section headings found in " + path.name, file=sys.stderr)
        return 1
    toc_block = [f"## {TOC_HEADING}\n", "\n"] + [ln + "\n" for ln in toc_lines] + ["\n"]

    block = find_toc_block(lines)
    if block is not None:
        start, end = block
        new_lines = lines[:start] + toc_block + lines[end:]
        mode = "replaced"
    else:
        start = insert_point(lines)
        new_lines = lines[:start] + ["\n"] + toc_block + lines[start:]
        mode = "created"

    path.write_text("".join(new_lines), encoding="utf-8")
    print(f"{path.name}: TOC {mode} with {len(toc_lines)} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
