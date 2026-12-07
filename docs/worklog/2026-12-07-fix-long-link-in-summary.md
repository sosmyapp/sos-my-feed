---
title: "fix: keep the list as wide as a phone when a summary holds a long link"
date: 2026-12-07
branch: fix/long-link-in-summary
request-source: Claude Code chat, 2026-12-07
---

## Request

On Android, the list looked wrong once the Hacker News feed was subscribed to, and so did an article opened from it: the right side of both was cut off. It looks like a bug; find it on the connected phone and fix it.

## Changes

- A summary of Hacker News is made of links (`Article URL: https://github.com/...`), with no space in them to break a line at. The list of articles was a grid whose one column is as wide as its widest content at least, so the link made every card, and the page, wider than the screen. The WebView then reports the wider page as `innerWidth`, which the reader lays its pages out by, so an article of any feed opened after it was cut off on the right too.
- The lists of `FeedView.vue` and `LibraryView.vue` are now `grid-cols-1` (`minmax(0, 1fr)`), so that nothing in a card can widen the column, and the summary is `wrap-anywhere`, so that a long link breaks into the two lines shown instead of being cut at the first.
- Not changed: a Hacker News post with no link of its own (Ask HN) opens the page of Hacker News, whose menu is read as part of the article. That is a matter of reading the page and is left for a change of its own.

## Verification

- New browser check `check_long_link_on_a_phone` in `frontend/tests/article_reader.py`: on a phone of 360 CSS px, with a summary like those of Hacker News among the articles, the page is as wide as the screen and the reader opened from it stays inside it. It failed before the fix and passes after it.
- `cd frontend && npm test` (238 passed) and `npm run build`.
- `uv run --project backend --with playwright==1.58.0 python frontend/tests/article_reader.py` passes.
- On a phone (1080 px wide, 411 CSS px), with a debug build and the Hacker News feed subscribed to: the page and `innerWidth` are both 411, the summaries end inside their cards, and an article opened from the list is laid out inside the screen.
