---
name: bump-version
description: Bump the project version number in pyproject.toml (and the __version__ in src/llm_commander/cli/app.py), then create a git tag for the new version. Use this skill whenever the user asks to bump, increment, or release a version — major, minor, or patch — or says things like "bump the minor", "cut a 1.0.0", "tag the next release", "new version", or "bump-version". The skill takes one argument: major, minor, or patch. If the user does not specify which component, present the choice (showing what each would produce from the current version) and wait for their answer before running anything.
---

# Bump Version

Increment the project version and tag it in git.

## Usage

The skill takes one argument: `major`, `minor`, or `patch`.

If the user did not specify which component to bump (e.g. they just said
"bump the version" or "cut a release"), do **not** guess. First read
`pyproject.toml` to see the current version, then ask the user which component
to bump, presenting `major`, `minor`, and `patch` as options and showing what
each would produce from the current version (e.g. from `0.1.0`: major →
`1.0.0`, minor → `0.2.0`, patch → `0.1.1`). Recommend the one that best fits
the change if you can tell from context, but let the user decide. Only run the
script after they choose.

Once the component is known (either from the user's original request or from
their answer), run the bundled script from the repo root:

```bash
python3 .opencode/skills/bump-version/scripts/bump_version.py <major|minor|patch>
```

## What the script does

1. Reads the current `version` from `pyproject.toml` (e.g. `0.1.0`).
2. Increments the requested component:
   - `major`: `0.1.0` → `1.0.0` (resets minor and patch)
   - `minor`: `0.1.0` → `0.2.0` (resets patch)
   - `patch`: `0.1.0` → `0.1.1`
3. Writes the new version to **both** places that hold it:
   - `pyproject.toml` — the `version = "..."` line
   - `src/llm_commander/cli/app.py` — the `__version__ = "..."` line
     (kept in sync so `llmcmd --version` matches the package version)
4. Stages those two files and commits them with a `chore(release):` message.
5. Tags the commit:
   - annotated tag named `v<version>` (e.g. `v0.2.0`) with a message like `Release v0.2.0`
   - a `latest` moving tag pointing at the same commit, so `git pull` / `latest`
     always resolves to the newest release

The script refuses to run if the working tree has other unstaged changes (besides
the two files it edits) — it only commits the version files, and wants a clean
starting point so the tag points at exactly the release.

## After running

- Show the user the new version and the created tag (the script prints them).
- If the script exits non-zero, report its error message (e.g. unknown bump
  type, unparseable version, dirty tree, or tag already exists).
- If the tag already exists, the script stops without overwriting — tell the user
  to pick a different version (e.g. bump a higher component) or delete the old
  tag first (`git tag -d v0.2.0` and, if present, move `latest`).
- Pushing is left to the user — ask whether they want you to push the commit and
  tags (`git push origin master --tags`).

## Notes

- Versions are plain `MAJOR.MINOR.PATCH`. Pre-release suffixes are not supported
  by this script; if pyproject has one, the script reports an error rather than
  guessing.
- The commit message is `chore(release): bump version to X.Y.Z` — keep it that
  way so release tooling can recognize it.
