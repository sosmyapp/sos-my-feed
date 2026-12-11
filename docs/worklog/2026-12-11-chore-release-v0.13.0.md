---
title: "chore: release v0.13.0"
date: 2026-12-11
branch: chore/release-v0.13.0
request-source: Claude Code chat, 2026-12-11
---

## Request

Release the changes merged since v0.12.3, and tag the release once this PR passes CI.

## Changes

Raise the version from 0.12.3 to 0.13.0 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.12.3:

- #65 `feat: show the version and look for updates in Settings everywhere`.
- #66 `fix: close the reader back to the feed when the browser was opened from an article's link`.

#65 adds a feature, so by `docs/git-workflow/versioning.md` this raises MINOR: 0.13.0. Nothing stored changes form, so there is nothing to do by hand.

After this PR is merged, tag the merge commit `v0.13.0` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.13.0` passes.
- CI of #65 and #66 passed: Android, backend (pytest and live LLM), desktop, frontend, and Windows.
- #65 was checked in Chrome against the built frontend. #66 was checked by hand in the desktop app run from source.
- Not checked: the packaged desktop app, updating from v0.12.3, and a signed Android build.
