#!/usr/bin/env python3
"""Bump the project version and create a git tag.

Reads the version from pyproject.toml, increments the requested
component (major/minor/patch), writes it to pyproject.toml and to
__version__ in src/llm_commander/cli/app.py, commits those two files,
and creates an annotated v<version> tag plus a moving `latest` tag.

Usage:  python3 bump_version.py <major|minor|patch>
"""

import re
import subprocess
import sys
from pathlib import Path

PYPROJECT = Path("pyproject.toml")
APP_PY = Path("src/llm_commander/cli/app.py")

VERSION_RE = re.compile(r'^version\s*=\s*"(\d+)\.(\d+)\.(\d+)"\s*$', re.MULTILINE)
APP_VERSION_RE = re.compile(r'^__version__\s*=\s*"([^"]+)"\s*$', re.MULTILINE)


def run(cmd: list[str]) -> None:
    """Run a git command, raising on failure with the output."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"error: {' '.join(cmd)} failed:\n{result.stderr.strip()}")


def dirty_files() -> list[str]:
    result = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise SystemExit(f"error: not a git repository (or git failed):\n{result.stderr.strip()}")
    files = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        # Untracked files don't block us; we only commit the version files.
        if line.startswith("??"):
            continue
        files.append(path)
    return files


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("major", "minor", "patch"):
        print("usage: bump_version.py <major|minor|patch>", file=sys.stderr)
        return 1
    part = sys.argv[1]

    if not PYPROJECT.is_file():
        print(f"error: {PYPROJECT} not found (run from the repo root)", file=sys.stderr)
        return 1
    if not APP_PY.is_file():
        print(f"error: {APP_PY} not found (run from the repo root)", file=sys.stderr)
        return 1

    # --- read current version ------------------------------------------------
    text = PYPROJECT.read_text(encoding="utf-8")
    m = VERSION_RE.search(text)
    if not m:
        print(
            f'error: could not find a plain version = "X.Y.Z" line in {PYPROJECT}',
            file=sys.stderr,
        )
        return 1
    major, minor, patch = (int(g) for g in m.groups())

    if part == "major":
        new = (major + 1, 0, 0)
    elif part == "minor":
        new = (major, minor + 1, 0)
    else:
        new = (major, minor, patch + 1)
    new_version = f"{new[0]}.{new[1]}.{new[2]}"
    old_version = f"{major}.{minor}.{patch}"

    print(f"Bumping {old_version} -> {new_version} ({part})")

    # --- ensure a clean-ish tree ----------------------------------------------
    dirty = dirty_files()
    dirty = [f for f in dirty if f not in (str(PYPROJECT), str(APP_PY))]
    if dirty:
        print(
            "error: working tree has other uncommitted changes — commit or stash them first:\n  "
            + "\n  ".join(dirty),
            file=sys.stderr,
        )
        return 1

    # --- make sure the tag doesn't already exist -------------------------------
    tag = f"v{new_version}"
    existing = subprocess.run(
        ["git", "tag", "--list", tag], capture_output=True, text=True
    )
    if existing.stdout.strip():
        print(
            f"error: tag {tag} already exists. Delete it first (git tag -d {tag}) "
            "and, if present, delete/move `latest`.",
            file=sys.stderr,
        )
        return 1

    # --- write the new version to both files ----------------------------------
    pyproject_new = VERSION_RE.sub(f'version = "{new_version}"', text, count=1)
    if pyproject_new == text:
        print("error: failed to update version in pyproject.toml", file=sys.stderr)
        return 1
    PYPROJECT.write_text(pyproject_new, encoding="utf-8")

    app_text = APP_PY.read_text(encoding="utf-8")
    app_new, n = APP_VERSION_RE.subn(f'__version__ = "{new_version}"', app_text, count=1)
    if n != 1:
        print(
            f"error: could not find __version__ = \"...\" in {APP_PY}", file=sys.stderr
        )
        return 1
    APP_PY.write_text(app_new, encoding="utf-8")

    # --- commit the two files --------------------------------------------------
    run(["git", "add", str(PYPROJECT), str(APP_PY)])
    run(
        [
            "git",
            "commit",
            "-m",
            f"chore(release): bump version to {new_version}",
        ]
    )

    # --- tag -------------------------------------------------------------------
    run(
        [
            "git",
            "tag",
            "-a",
            tag,
            "-m",
            f"Release {tag}",
        ]
    )
    # Moving `latest` tag (force, since it may point at an older release).
    # Use -a with a message: a bare `git tag -f latest` would be an annotated
    # tag that opens an editor for its message.
    run(["git", "tag", "-f", "-a", "latest", "-m", f"Latest release: {tag}"])

    print(f"Committed and tagged {tag} (and moved `latest` -> {tag})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
