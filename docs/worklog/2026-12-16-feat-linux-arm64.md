---
title: "feat(desktop): build the Linux packages for 64-bit ARM too"
date: 2026-12-16
branch: feat/linux-arm64
request-source: Claude Code chat, 2026-12-16
---

## Request

The v0.14.0 `.deb` would not install on Ubuntu 24.04 in a virtual machine on an Apple Silicon
Mac. App Center said only "Something went wrong", and `sudo apt install ./…-amd64.deb` said that
every library the package needs "is not installable". The machine is arm64, and the release had
Linux packages for x64 only. The request: add arm64 Linux builds.

## Changes

- **Packages for the builder's processor** (`desktop/package.json`, `desktop/scripts/dist.mjs`):
  the Linux targets no longer fix `x64`. On Linux `dist.mjs` passes `--x64` or `--arm64` from
  `process.arch` to electron-builder, so a package is built for the processor whose uv was
  fetched next to it. Rejected: building both from one x64 machine, which would ship an x64 uv
  inside the arm64 package. The files are named `SOS-My-Feed-<version>-arm64.deb` and
  `SOS-My-Feed-<version>-arm64.AppImage`. The x64 names are unchanged.
- **uv for arm64 Linux** (`desktop/scripts/fetch-uv.mjs`): pins uv 0.13.9's
  `aarch64-unknown-linux-gnu` build and its SHA-256, taken from the release's `.sha256` file and
  checked against the downloaded archive. Every compiled package in `backend/uv.lock` has an
  aarch64 Linux wheel, so the first launch needs no compiler.
- **CI and release** (`.github/workflows/ci.yml`, `.github/workflows/release.yml`): the Linux
  jobs run as a matrix on `ubuntu-latest` (x64) and `ubuntu-24.04-arm` (arm64). CI keeps the
  packages as `linux-packages-x64` and `linux-packages-arm64`.
- **Sound library** (`desktop/package.json`, fix found while testing): the deb asked for
  `libasound2 | libasound2t64`. On Ubuntu 24.04, `libasound2` is also provided by
  `liboss4-salsa-asound2`, an OSS emulation. When neither was installed, apt picked it, and the
  app stopped at launch with `undefined symbol: snd_device_name_get_hint`. The deb now asks for
  `libasound2t64 | libasound2`; Debian 12 has no `libasound2t64` and falls back to `libasound2`.
  This affected the x64 deb too, but probably not an Ubuntu desktop, where `libasound2t64` is
  already installed.
- **Docs**: `README.md`, `README.ko.md`, the release notes (`.github/scripts/release-notes.sh`),
  and `docs/git-workflow/versioning.md` describe the arm64 files and how to tell which processor
  a machine has. The READMEs say to install the deb with `apt` in a terminal, since App Center
  may fail with no reason given.

## Verification

- `cd desktop && npm test` (66 tests; new: the Linux targets without a fixed processor, the
  processor passed per machine, and the sound library order) and `npx tsc --noEmit` pass.
- Built in a `node:22-bookworm` linux/arm64 container: `npm run dist -- --publish never`
  produced `SOS-My-Feed-0.14.0-arm64.AppImage` and `SOS-My-Feed-0.14.0-arm64.deb`.
  `file` shows the app and the shipped uv as ARM aarch64 ELF, and the deb's `Architecture` is
  `arm64`.
- That deb was installed with `apt install` in fresh `ubuntu:24.04` and `debian:bookworm` arm64
  containers and run as a normal user under Xvfb (`--no-sandbox`). Before the sound fix it
  stopped on Ubuntu 24.04 with the symbol error above, after apt had installed
  `liboss4-salsa-asound2`. With the fix, apt installed `libasound2t64`, the first launch
  downloaded Python and the packages, and the backend answered the app's own pages with
  `200 OK` (`/`, `/api/feeds`, `/api/settings`, `/api/feeds/refresh`, `/api/settings/llm`).
- The arm64 CI job runs on GitHub's `ubuntu-24.04-arm` runner for this PR.
- Not tried on a desktop by hand.
