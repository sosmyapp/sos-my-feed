---
title: "chore: release v0.15.1"
date: 2026-12-17
branch: chore/release-v0.15.1
request-source: Claude Code chat, 2026-12-17
---

## Request

Release the changes merged since v0.15.0, so that Wikipedia articles read cleanly in the
installed apps.

## Changes

Raise the version from 0.15.0 to 0.15.1 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.15.0:

- #73 `fix(reader): read a Wikipedia article without the page's editing and navigation parts`:
  the reader leaves out "[edit]", footnote marks, maintenance notes, the lines above and the lists
  below the article, and reads the infobox for its pictures alone.

Only fixes, a refactor, and docs, so by `docs/git-workflow/versioning.md` this raises PATCH: 0.15.1. Nothing stored changes form, so there is nothing to do by hand.

After this PR is merged, tag the merge commit `v0.15.1` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.15.1` passes.
- CI of #73 passed on every platform.
- `cd backend && uv run pytest` passes.
- Not checked: the packaged apps by hand, and updating from v0.15.0.
