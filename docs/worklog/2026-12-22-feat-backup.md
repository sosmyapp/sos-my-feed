---
title: "feat: move everything the reader keeps to another device"
date: 2026-12-22
branch: feat/backup
request-source: Claude Code chat, 2026-12-22
---

## Request

Use what is kept in the app on another computer. OPML moves the subscriptions alone; the other way
was to copy the data folder by hand, which replaces what is on the other computer, carries the API
key along, and is not possible on Android. An export and import of everything was agreed on, since
the app is local and has no server or account to synchronize through.

## Changes

- **The file** (`backend/app/backup.py`, `GET /api/backup`): JSON with a format name and a version,
  holding the subscriptions with the articles read, the words, their explanations, the library with
  its text, and the settings. The articles are left out, since the feeds give them again. The AI
  model and its key are left out, since the file may travel by mail or through a cloud.
- **Importing adds** (`POST /api/backup`) to what is kept and removes nothing, so a file can be
  imported twice. A page in both libraries is as far read as where it was read further. The cost is
  that a removal is not carried over: an item removed on one device comes back from a file that
  still holds it.
- **Settings only when asked for** (`?settings=true`, a checkbox that is off at first): the size of
  the text and the like suit one device and not another.
- **Feeds are added without being read**, so an import works while a feed cannot be reached. The
  page then refreshes them, which brings the articles and forgets the articles read that have left
  their feed.
- **What a file may hold is checked** before anything is kept, and a file with a bad part is refused
  whole. Addresses not on the web are left out, and a video keeps only a player the app knows, since
  it is shown in a frame. A file from a newer version of the format is refused with a message that
  says so. The body must be sent as JSON, so another site cannot slip one in from the browser.
- **Settings check moved** from `bridge.py` to `settings.py` (a structural commit first), since the
  backup needs the same check.
- **Pages**: a Backup section under Settings, in the 19 languages. OPML stays, for other readers.
- **README** and **README.ko** say how to move to another device.

Rejected: keeping `app.db` in a synchronized folder, which can damage it when two devices write, and
synchronizing between devices, which needs a server.

## Verification

- Backend tests over both HTTP and the bridge, frontend tests and build, the reader's browser tests,
  desktop tests and type check, and the Android unit tests and lint.
- In Chrome, with two servers on separate data folders: a backup exported from one and imported into
  the other brought the subscription with its read mark, the word, the page with its place, and the
  settings. The API key set on the first was not in the file. A file that is not a backup was refused.
- Not tried on an Android phone: saving and choosing the file there uses what OPML already uses.
