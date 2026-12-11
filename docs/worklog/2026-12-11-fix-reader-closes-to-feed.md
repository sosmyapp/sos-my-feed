---
title: "fix: close the reader back to the feed when the browser was opened from an article's link"
date: 2026-12-11
branch: fix/reader-closes-to-feed
request-source: Claude Code chat, 2026-12-11
---

## Request

An article was opened in the reader from the feed. Its original page was opened in the browser inside the app, and **Reader view** was pressed there. Closing that reader with the X of its menu showed the web page again, instead of the list of the feed the article came from.

## Changes

- The link to an article's original page (`OriginalLink.vue`) opens `/browse?url=…`. The reader opened in the browser (`BrowseView.vue`) only closed itself on close, so the browser stayed, and the feed was two steps back.
- The link now adds `back=1` to the browser's address. When the reader opened in such a browser is closed (with its X, Escape, or the phone's back button), the app goes back in its history to the page the link was on: the feed's list, whether the link was in the list or in a reader opened from it.
- The reader's own link to the original page still shows the browser: `ArticleReader` now says, as it closes, whether it closed to show the page (`close` carries `toPage`), and then nothing goes back. In the browser that link replaces the browser's entry in the history instead of adding one, so a later close still goes back to the feed.
- Unchanged: a page opened from the library (**Open**), or with an address typed into the browser, has no `back`. Closing its reader shows the browser, as before, since there the page itself is what was opened.
- Considered and rejected: going back whenever the article in the reader is the address the browser was opened with. Sites redirect (with a trailing slash, or another domain), so comparing addresses would fail where it matters most.

## Verification

- `frontend/tests/article_reader.py` (`check_links_inside`): from the reader of an article in the feed, the original page is opened in the browser and read in the reader again. Its own link to the page keeps the browser, and its **Close reader** button goes back to the feed. The test failed before the change (it stayed on `/browse`) and passes now, with all other checks of the script.
- `cd frontend && npm test`: 247 passed; `npm run build` passed.
- Not checked by hand in the desktop app or on a phone.
