---
title: "chore: release v0.15.0"
date: 2026-12-16
branch: chore/release-v0.15.0
request-source: Claude Code chat, 2026-12-16
---

## Request

Release the changes merged since v0.14.0, so that the arm64 Linux packages can be installed on
Ubuntu in a virtual machine on an Apple Silicon Mac.

## Changes

Raise the version from 0.14.0 to 0.15.0 in the three files that carry it (`backend/pyproject.toml`, `frontend/package.json`, `desktop/package.json`) and their lock files. The Android app takes its version from `frontend/package.json`.

Merged since v0.14.0:

- #71 `feat(desktop): build the Linux packages for 64-bit ARM too`, which also fixes the deb's
  sound library on Ubuntu 24.04 (`libasound2t64` first).

It adds a feature, so by `docs/git-workflow/versioning.md` this raises MINOR: 0.15.0. Nothing stored changes form, so there is nothing to do by hand.

This is the first release with arm64 Linux packages: the `linux` job of `release.yml` now also adds `SOS-My-Feed-0.15.0-arm64.AppImage` and `SOS-My-Feed-0.15.0-arm64.deb`.

After this PR is merged, tag the merge commit `v0.15.0` and push the tag.

## Verification

- `.github/scripts/check-version.sh v0.15.0` passes.
- CI of #71 passed, including the new Linux arm64 job.
- #71's arm64 deb was installed and run in Ubuntu 24.04 and Debian 12 arm64 containers (see its worklog).
- Not checked: the Linux packages on an Ubuntu desktop by hand (planned on the released files), the packaged macOS app, updating from v0.14.0, and a signed Android build.
