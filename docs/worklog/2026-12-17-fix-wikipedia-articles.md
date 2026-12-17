---
title: "fix(reader): read a Wikipedia article without the page's editing and navigation parts"
date: 2026-12-17
branch: fix/wikipedia-articles
request-source: Claude Code chat, 2026-12-17
---

## Request

While recording a video of the reader for an announcement, Wikipedia articles showed parts of the
page that are not the article: "[edit]" under every section heading, footnote marks ("[1]"), and,
for an article with an infobox, its rows read as a run of short lines ("Belt: 240 mm (9.4 in)")
over the first pages. These were to be fixed before the video was made again.

## Changes

All in `backend/app/articles.py`, with a test for each in `backend/tests/test_articles.py`.

- **MediaWiki's extras by tag and class** (`wiki_extras`, a structural commit first): an element is
  left out, with all it holds, when its tag and one of its classes are a pair of the set. Pairs
  rather than classes alone, since names such as `reference` are common on other sites.
- **"[edit]"**: `span.mw-editsection`, beside each heading.
- **Footnote marks and maintenance notes**: `sup.reference` ("[1]") and `sup.noprint`
  ("[citation needed]", "[page range too broad]").
- **Lines above the article**: `div.noprint` ("From Wikipedia, the free encyclopedia", and the short
  description the page hides) and `div.hatnote` ("Not to be confused with …"). MediaWiki's
  `noprint` marks what a printed page leaves out, which is what a reader leaves out too.
- **Lists below the article**: `div.navbox` (boxes of links to related articles, and "Authority
  control"), `div.printfooter` ("Retrieved from …"), and `div.catlinks` (the categories).
- **Infobox**: `table.infobox` is read like BBC's media blocks: for its pictures alone, so the
  article still opens with the picture at the top of its infobox, without the rows of facts.

Kept: the references and external links at the end, which are part of the article. A year in
brackets in a reference ("(1998) [1980]") is text, not a footnote mark.

## Verification

- Each new test failed first for the expected reason and passes after its change.
- `cd backend && uv run pytest`: 334 passed.
- Two Wikipedia pages saved from the site ("Codex", and "SMS Schleswig-Holstein", which has an
  infobox) read through `ArticleParser`: they start with their lead picture and first paragraph,
  end with their references and external links, and hold no "[edit]", footnote mark, "[citation
  needed]", infobox row, or category.
- "Codex" opened in the reader, run from this branch, shows the headings without "[edit]".
