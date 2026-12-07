---
title: "fix: leave lines of links out of articles"
date: 2026-12-07
branch: fix/leave-out-menus
request-source: Claude Code chat, 2026-12-07
---

## Request

A post of Hacker News with no link of its own (Ask HN) opens the page of Hacker News in the reader, and the menu of the site was read as part of the article ("Hacker News new | past | comments | ask | show | jobs | submit login"). Found while fixing the width of the list (the worklog of `fix/long-link-in-summary`); fix the reading of such a page too.

## Changes

- The page of Hacker News is laid out in tables and names none of its parts in a way the parser knows: its menu, the line under the headline ("25 points by someone on Feb 22 | past | favorite | 16 comments"), the head of each comment, and the links at its foot were all read as paragraphs.
- `ArticleParser` in `backend/app/articles.py` now counts, for each line it collects, the links in it and how much of its text they hold. A line of three links or more (`MENU_LINKS`) with more than half of its text in them is a menu and is left out. This follows the link density of Mozilla's Readability, by the line instead of by the element.
- Considered and rejected: a rule for `news.ycombinator.com` alone. Breadcrumbs, lists of tags, and menus of other sites laid out without `<nav>` are lines of the same kind, so the rule is general.
- Text that names its sources is still read: the links must hold most of the line, and a paragraph that is one link (an address quoted on a line of its own) has fewer than three.

## Verification

- New tests in `backend/tests/test_articles.py`: `test_a_line_of_links_is_left_out_as_a_menu` (the markup of a page of Hacker News; failed before the change) and `test_text_with_links_in_it_is_still_read`.
- `cd backend && uv run pytest`: 329 passed.
- A page of Hacker News saved from the site (an Ask HN post with 16 comments) read through `ArticleParser`: before, 23 blocks, among them the menu, the line under the headline, 16 heads of comments, and the links at the foot; after, the four paragraphs of the post only.
- On a phone, with a debug build and the Hacker News feed subscribed to: an Ask HN post opened in the reader shows the paragraphs of the post, with no menu, line under the headline, or heads of comments.
