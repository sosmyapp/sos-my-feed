---
title: "feat: show the version and look for updates in Settings everywhere"
date: 2026-12-11
branch: feat/version-in-settings
request-source: Claude Code chat, 2026-12-11
---

## Request

Show the current version of the app in Settings, and let the reader check there whether a new version is out.

## Changes

- Before, only the Android app showed its version and a **Check for updates** button in Settings. The desktop app could look for updates only from its menu, and pages run from source showed neither.
- The version comes from `frontend/package.json` when the frontend is built (`__APP_VERSION__`, defined in `frontend/vite.config.ts`). All parts of the project share one version (see `docs/git-workflow/versioning.md`), so the pages show the right version on every platform without asking the backend or the app. On Android, the version the app reports still replaces it when an update is looked for.
- `check()` of the update store (`frontend/src/stores/update.ts`) now takes `asked`, which is true when the reader presses the button. Each platform does the following:
  - **Android**: works as before. The app looks for an update when it opens and offers it in the dialog.
  - **Desktop**: the preload gives the pages `window.sosUpdates`. When asked, it sends `update:check`, and the main process runs the same check as **Check for Updates…** in the menu, showing its own dialogs, which can install the update. The pages do not check when they open, because the desktop app already checks at startup.
  - **Browser (run from source)**: when asked, the page reads GitHub's latest release of this repository. If it is newer, Settings names it and links to its release page; the checkout is updated with git. The reply is checked as the desktop and Android apps check it: drafts and prereleases are ignored, the version must be `x.y.z`, and links go only to this repository's releases.
- Considered and rejected: a backend request that asks GitHub for the latest release. The desktop and Android apps already check for themselves, so it would only serve the browser. And `fetch_public` is for addresses the reader supplies, not for this one fixed address.
- No new texts: Settings reuses `update.current`, `update.check`, `update.title`, `update.notes`, `update.latest`, and `update.uncheckable`. The desktop app's dialogs remain in English, as before.
- `README.md` (Updates) and `README.ko.md` (업데이트) mention the button in Settings.

## Verification

- New tests in `frontend/src/stores/update.test.ts`: the version is known before any check, outside Android; in the desktop app the check is sent to the app only when asked; in a browser a newer release is found, this version and prereleases are not offers, a link outside the project's releases is replaced, a failed request says so, and nothing is fetched when the pages open. These tests failed before the change.
- `cd frontend && npm test`: 247 passed; `npm run build` passed.
- `cd desktop && npm test`: 56 passed; `npx tsc --noEmit` passed.
- `cd backend && uv run pytest`: 329 passed.
- In Chrome, with the built frontend served by the backend: Settings shows "Version 0.12.3". **Check for updates** reached GitHub and showed "This is the latest version.". With GitHub's reply replaced by a release `v0.13.0`, it showed "Version 0.13.0 is available" and a "What's new" link.
- Not checked by hand: the button in the packaged desktop app and on a phone. The Android gradle tests were not run, since no Android code changed.
