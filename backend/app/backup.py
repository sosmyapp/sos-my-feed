"""Everything the reader keeps, in one file, to move it to another device. The key of the AI
model is left out, since the file may travel by mail or through a cloud."""

import json

from .db import get_connection
from .settings import get_settings

FORMAT = "sos-my-feed-backup"
# Raised when a file could no longer be read by the versions of the app before it.
VERSION = 1


def _rows(conn, query: str) -> list[dict]:
    return [dict(row) for row in conn.execute(query)]


def export() -> bytes:
    with get_connection() as conn:
        # The articles of the feeds are left out: they are read again from the feeds.
        feeds = _rows(conn, "SELECT id, url, title FROM feeds ORDER BY id")
        for feed in feeds:
            read = conn.execute("SELECT url FROM read_articles WHERE feed_id = ? ORDER BY url", (feed.pop("id"),))
            feed["read"] = [row["url"] for row in read]
        words = _rows(
            conn, "SELECT word, sentence, article_url, article_title, source, saved_at FROM saved_words ORDER BY id"
        )
        explanations = _rows(conn, "SELECT language, word, sentence, explained FROM word_explanations")
        pages = _rows(conn, "SELECT url, title, blocks, read, saved_at, position FROM saved_pages ORDER BY id")
    for explanation in explanations:
        explanation["explained"] = json.loads(explanation["explained"])
    for page in pages:
        page.update(blocks=json.loads(page["blocks"]), read=bool(page["read"]))
    kept = {"feeds": feeds, "words": words, "explanations": explanations, "pages": pages, "settings": get_settings()}
    return json.dumps({"format": FORMAT, "version": VERSION, **kept}, ensure_ascii=False).encode()
