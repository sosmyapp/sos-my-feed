---
title: Build and release the desktop app for Linux (AppImage and deb)
date: 2026-12-15
branch: feat/linux-installer
request-source: Claude Code chat, 2026-12-15
---

## Request

Make a Linux version of the desktop app: releases had installers for macOS, Windows, and Android,
and Linux users had to run the app from source.

## Changes

- **Packages** (`desktop/package.json`): electron-builder now builds an AppImage and a Debian
  package for 64-bit PCs (x64), named `SOS-My-Feed-<version>-x86_64.AppImage` and
  `SOS-My-Feed-<version>-amd64.deb` like the other downloads. The deb names a maintainer (the
  project's GitHub page, no personal address), and `desktopName` ties the window to its menu
  entry, so the desktop shows the app's icon for it.
- **Libraries the deb needs**: electron-builder's default `Depends` leaves out `libasound2` and
  `libgbm1`, and the app stops at launch without them (`libasound.so.2: cannot open shared object
  file`, found by installing the deb in a plain Debian container). The deb now lists them, with
  `libasound2t64` as the alternative for Ubuntu 24.04.
- **Install folder without spaces** (`desktop/scripts/dist.mjs`): the deb installs into
  `/opt/<product name>`, and from `/opt/SOS My Feed` Chromium's setuid sandbox helper fails
  (`LaunchProcess: failed to execvp: /opt/SOS`). On Linux, `npm run dist` and `npm run package`
  now pass `-c.productName=sos-my-feed` to electron-builder, so only the files are named
  `sos-my-feed`. The app's own name comes from `package.json`, so its window title, its menu
  entry (set in `linux.desktop.entry.Name`), and its data folder `~/.config/SOS My Feed/` keep
  "SOS My Feed". Rejected: renaming the product everywhere, which would change the macOS
  bundle name that the updater and the install instructions depend on.
- **uv for Linux** (`desktop/scripts/fetch-uv.mjs`): the pinned uv 0.13.9 gains its
  `x86_64-unknown-linux-gnu` build and SHA-256. Python is not shipped: as on macOS, uv downloads
  it on the first launch.
- **Updates**: unchanged code. On Linux, as on Windows, the app says a new version is out and
  opens the download page.
- **CI** (`.github/workflows/ci.yml`): a `linux` job starts the server the way the installed app
  does on the shipped uv, builds both packages, checks what they hold and the deb's `Depends`,
  and keeps them as an artifact for 7 days.
- **Release** (`.github/workflows/release.yml`, `.github/scripts/release-notes.sh`): a `linux`
  job adds the AppImage and the deb to the release; the release notes say how to install them.
- **Docs**: `README.md`, `README.ko.md`, and `docs/git-workflow/versioning.md` describe the Linux
  packages, the data folder `~/.config/SOS My Feed/`, and updating on Linux. Both READMEs say
  the AppImage may be stopped by Ubuntu 24.04's sandbox restrictions and recommend the deb
  there; this is a known Electron issue that was not reproduced here.

## Verification

- `cd desktop && npm test` (64 tests, new: the Linux targets, names, maintainer, dependencies,
  menu entry, and the build arguments per system) and `npx tsc --noEmit` pass.
- Built in a `node:22-bookworm` container (linux/amd64): `npm run dist -- --publish never`
  produced both packages.
- AppImage, run as a normal user under Xvfb (`--appimage-extract-and-run --no-sandbox`, since
  a container has no FUSE): the first launch downloaded Python and the packages, the backend
  served the pages, and the reader's pages requested `/api/feeds`, `/api/directory`, and
  `/api/settings/llm` with `200 OK`. Data went to `~/.config/SOS My Feed/`.
- Deb, installed with `apt install` in a fresh `node:22-bookworm` container and run as a normal
  user under Xvfb with the sandbox on (the container allowed user namespaces, as a desktop
  does): it installed into `/opt/sos-my-feed` with `/usr/bin/sos-my-feed` and a menu entry named
  "SOS My Feed", started, and its backend answered the pages' requests with `200 OK`; data went
  to `~/.config/SOS My Feed/`. Before the fixes above, the same test failed first on the missing
  `libasound.so.2`, then on the spaces in `/opt/SOS My Feed`.
- Not tried on a desktop by hand.
