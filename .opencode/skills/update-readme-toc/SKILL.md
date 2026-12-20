---
name: update-readme-toc
description: Regenerate the "Table of Contents" section in the project README from its current markdown headings. Use this skill whenever the user asks to update, refresh, regenerate, or rebuild the README's table of contents (TOC), or when they rename, add, or remove headings in README.md and the TOC links go stale. Also use it if the user says things like "fix the TOC", "my TOC links are broken", or "add the new section to the table of contents", even if they don't name this skill.
---

# Update README Table of Contents

Regenerate the `## Table of Contents` section in `README.md` so its links match the
headings that actually exist in the file. Run it from the repo root.

## How

Run the bundled script — it does the whole job deterministically:

```bash
python3 .opencode/skills/update-readme-toc/scripts/update_toc.py
```

The script:

1. Parses `README.md` for headings (`#` through `######`).
2. Builds a nested TOC (skipping the `#` title and the TOC section itself).
3. Computes GitHub-style anchors for each heading (lowercased, spaces to dashes,
   punctuation stripped, duplicates disambiguated with `-1`, `-2`, ...).
4. Replaces the existing `## Table of Contents` block in place, or inserts one
   right after the first `#` title if the section doesn't exist yet.

Subsections are indented with two spaces per level, like GitHub's rendered TOC.

## After running

- Show the user a short summary: how many entries were written, and whether the
  section was replaced or newly created (the script prints this).
- If the script exits non-zero, report the error (e.g. `README.md` not found).
- The script only ever touches the TOC section — never other README content.
  Do not let it rewrite anything else; if the user wants other changes, make those
  separately.

## Notes

- Anchors are computed GitHub's way, so the links work on GitHub, GitLab, and
  anywhere that renders GitHub-flavored markdown.
- Heading levels: `##` entries get no indent, `###` get 2 spaces, `####` get 4,
  etc.
- The script is idempotent — safe to run repeatedly.
