---
title: "chore: release v0.16.0"
date: 2026-12-22
branch: chore/release-v0.16.0
request-source: Claude Code chat, 2026-12-22
---

## Request

Release the backup merged since v0.15.1, so that it can be tried in the installed apps.

## Changes

Raise the version from 0.15.1 to 0.16.0 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.15.1:

- #75 `feat: move everything the reader keeps to another device`: Settings has a Backup section
  that exports the subscriptions, articles read, words, library, and settings to one file, and
  imports such a file into what is kept.

A new feature, so by `docs/git-workflow/versioning.md` this raises MINOR: 0.16.0. Nothing stored changes form, so there is nothing to do by hand.

After this PR is merged, tag the merge commit `v0.16.0` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.16.0` passes.
- CI of #75 passed on every platform.
- The backend, frontend, and desktop tests pass.
- Not checked: the packaged apps by hand (to be tried after the release, the backup on an Android
  phone and in the desktop app's window above all), and updating from v0.15.1.
