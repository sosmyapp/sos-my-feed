---
title: "fix(reader): leave Wikipedia's [edit] links out of the article text"
date: 2026-12-17
branch: fix/wikipedia-edit-links
request-source: Claude Code chat, 2026-12-17
---

## Request

While recording a video of the reader for an announcement, a Wikipedia article ("Codex") showed
"[edit]" under every section heading. It looked out of place, and was to be fixed before the
video was made again.

## Changes

- `backend/app/articles.py`: the parser now hides elements with the class `mw-editsection`, the
  span in which Wikipedia (and other MediaWiki sites) put the "[edit]" link beside each heading.
  It is handled like the text kept for screen readers (`unseen`): the element and all it holds
  are left out. The class is matched exactly, so only MediaWiki's edit links are affected.
- `backend/tests/test_articles.py`: a test with a heading as Wikipedia marks it up now, which
  first failed with a paragraph "[edit]" between the heading and the text.

Left for later: Wikipedia's infobox is still read as a run of short lines at the start of an
article, and footnote markers ("[1]") stay in the text.

## Verification

- The new test failed before the change (`[edit]` read as a paragraph) and passes after it.
- `cd backend && uv run pytest`: 330 passed.
- The Wikipedia article "Codex" opened in the reader, run from this branch, shows the headings
  without "[edit]".
