---
title: "chore: release v0.12.3"
date: 2026-12-07
branch: chore/release-v0.12.3
request-source: Claude Code chat, 2026-12-07
---

## Request

Release the fixes merged since v0.12.2 once their PRs have passed CI, and tag the release once this PR passes CI.

## Changes

Raise the version from 0.12.2 to 0.12.3 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.12.2:

- #62 `fix: keep the list as wide as a phone when a summary holds a long link`.
- #63 `fix: leave lines of links out of articles`.

Only fixes: by `docs/git-workflow/versioning.md` this raises PATCH: 0.12.3. Nothing stored changes form; there is nothing to do by hand.

After this PR is merged, tag the merge commit `v0.12.3` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.12.3` passes.
- CI of #62 and #63 passed: Android, backend (pytest and live LLM), desktop, frontend, and Windows. On #63 the live LLM job failed once, on a reply of the model cut short while recommending feeds, and passed when run again; the change does not touch recommending.
- Both fixes were checked on a phone with a debug build.
- Not checked: the packaged desktop app, updating from v0.12.2, and a signed Android build.
