---
title: "chore: release v0.14.0"
date: 2026-12-15
branch: chore/release-v0.14.0
request-source: Claude Code chat, 2026-12-15
---

## Request

Release the changes merged since v0.13.0, merge this PR once CI passes, and tag the release, so that the Linux packages can be tried on Ubuntu.

## Changes

Raise the version from 0.13.0 to 0.14.0 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.13.0:

- #68 `feat: say what Check for updates finds in Settings, as sos-my-language does`.
- #69 `Build and release the desktop app for Linux (AppImage and deb)`.

Both add features, so by `docs/git-workflow/versioning.md` this raises MINOR: 0.14.0. Nothing stored changes form, so there is nothing to do by hand.

This is the first release with Linux packages: the new `linux` job of `release.yml` adds `SOS-My-Feed-0.14.0-x86_64.AppImage` and `SOS-My-Feed-0.14.0-amd64.deb` to it.

After this PR is merged, tag the merge commit `v0.14.0` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.14.0` passes.
- CI of #68 and #69 passed: Android, backend (pytest and live LLM), desktop, frontend, Windows, and (in #69) Linux.
- #69's packages were installed and run in a Linux x64 container (see its worklog).
- Not checked: the Linux packages on an Ubuntu desktop by hand (planned on the released files), the packaged macOS app, updating from v0.13.0, and a signed Android build.
