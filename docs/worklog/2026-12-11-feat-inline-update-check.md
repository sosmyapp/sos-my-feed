---
title: "feat: say what Check for updates finds in Settings, as sos-my-language does"
date: 2026-12-11
branch: feat/inline-update-check
request-source: Claude Code chat, 2026-12-11
---

## Request

**Check for updates** in Settings should not answer in a popup. It should answer inside the
version card, as the other SOS apps do: "You have version x.y.z.", the button, and the result in a
coloured notice below it. The way sos-my-language does it is the one to follow, so the apps of
the series behave alike.

## Changes

- **Desktop**: until now the button asked the desktop app to run its menu's check, which
  answers in its own dialogs (in English). As in sos-my-language, the preload bridge now has
  `check-for-updates`, which looks for the release without a dialog and returns its version and
  whether the app can replace itself, and `install-update`, which installs it as the menu does or
  opens its download page. The menu's **Check for Updates…** and the check made as the app opens
  keep their dialogs, as in sos-my-language.
  - Tidied first (`refactor:` commits): finding an update (`latestUpdate`) and where it can be
    installed (`installation`) are taken out of `checkForUpdates`, with sos-my-language's names.
- **Settings**: the version card is laid out and worded as in sos-my-language (`settings.version`,
  `settings.currentVersion`, `settings.checkUpdates`, `settings.checking`, `settings.upToDate`,
  `settings.newVersion`, `settings.download`, `settings.updateAndRestart`, `settings.installing`,
  `settings.checkFailed`, with that app's texts in all 19 languages). It replaces the keys
  `update.current`, `update.check`, `update.latest`, and `update.uncheckable`.
  - Desktop: "Update and restart" where the app can replace itself, else "Download".
  - Browser: "Download" links to the release page.
  - Android, which sos-my-language does not update in the app: an update found from Settings is
    offered in the card, not in `UpdateDialog`, with **Download and install**, the download's
    progress, and **Cancel**. The dialog still offers an update found as the app opens.
  - When the check fails, the reason is shown ("Could not check for updates: HTTP 403").
- README and README.ko describe what Settings shows.

## Verification

- `frontend`: `npm test` (`stores/update.test.ts`: the desktop app's answer is offered in the
  page, none gives "latest", a failure says why, installing is left to the app, and on Android
  an update asked for in Settings does not open the dialog) and `npm run build`.
- `desktop`: `npm test` and `npx tsc --noEmit`.
- `backend`: `uv run pytest`.
- `frontend/tests/article_reader.py` in Chrome: on the Android app, Settings offers the update found in its card (not the dialog), shows the download's progress, and **Cancel** stops it.
- The built page served by the backend, opened in Chrome with GitHub's reply stubbed: the card
  shows "Version 99.0.0 is available." with **Download**, "You have the latest version.", and
  "Could not check for updates: HTTP 403".
- Not checked in a packaged desktop app or on an Android device.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
