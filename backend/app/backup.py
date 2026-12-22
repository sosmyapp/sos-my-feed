"""Everything the reader keeps, in one file, to move it to another device. The key of the AI
model is left out, since the file may travel by mail or through a cloud."""

import json
import re
from urllib.parse import urlsplit

from .articles import player
from .db import get_connection
from .explanations import SCHEMA
from .problem import Problem
from .settings import LANGUAGE_NAMES, checked, get_settings, save_settings

FORMAT = "sos-my-feed-backup"
# Raised when a file could no longer be read by the versions of the app before it.
VERSION = 1

# When something was saved, as the database writes it; the lists are sorted by this text.
SAVED_AT = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z")
# The texts each kind of block has, as `Block` in the pages' types.ts.
BLOCKS = {
    "paragraph": ("text",),
    "heading": ("text",),
    "quote": ("text",),
    "image": ("src", "alt", "text"),
    "video": ("src", "text"),
}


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


def _require(valid: bool) -> None:
    if not valid:
        raise Problem(422, "Not a backup of this app.")


def _texts(item, *keys: str) -> dict:
    """Those values of an item of the file, each of which must be a text."""
    _require(isinstance(item, dict) and all(isinstance(item.get(key), str) for key in keys))
    return {key: item[key] for key in keys}


def _items(backup: dict, kept: str) -> list:
    items = backup.get(kept, [])
    _require(isinstance(items, list))
    return items


def _on_the_web(url: str) -> bool:
    try:
        return urlsplit(url).scheme in ("https", "http")
    except ValueError:
        return False


def _feed(item) -> dict:
    feed = _texts(item, "url", "title")
    read = item.get("read")
    _require(isinstance(read, list) and all(isinstance(url, str) for url in read))
    return {**feed, "read": read}


def _word(item) -> dict:
    word = _texts(item, "word", "sentence", "article_url", "article_title", "source", "saved_at")
    _require(bool(SAVED_AT.fullmatch(word["saved_at"])))
    return word


def _explanation(item) -> dict:
    explanation = _texts(item, "language", "word", "sentence")
    _require(explanation["language"] in LANGUAGE_NAMES)
    explained = _texts(item.get("explained"), *SCHEMA["properties"])
    return {**explanation, "explained": json.dumps(explained, ensure_ascii=False)}


def _block(item) -> dict:
    kind = _texts(item, "kind")["kind"]
    _require(kind in BLOCKS)
    block = {"kind": kind, **_texts(item, *BLOCKS[kind])}
    if kind == "video":
        # Shown in a frame of the page, so only the players an article may bring.
        block["src"] = player(block["src"])
    return block


def _page(item) -> dict:
    page = _texts(item, "url", "title", "saved_at")
    blocks, read, position = item.get("blocks"), item.get("read"), item.get("position")
    _require(bool(SAVED_AT.fullmatch(page["saved_at"])))
    _require(isinstance(blocks, list) and isinstance(read, bool))
    # By the exact type: to Python, True is the number 1.
    _require(type(position) in (int, float) and 0 <= position <= 1)
    return {**page, "blocks": json.dumps([_block(block) for block in blocks]), "read": int(read), "position": position}


def _settings(backup: dict) -> dict:
    chosen = backup.get("settings", {})
    _require(isinstance(chosen, dict))
    try:
        return {key: value for key, value in checked(chosen).items() if value is not None}
    except Problem:
        _require(False)


def restore(backup: dict, with_settings: bool = False) -> dict:
    """Adds what a backup holds to what is kept here, and says how much was new. Nothing kept here
    is removed; a page kept in both is as far read as in the one where it was read further. A
    file with a part that cannot be read is refused whole.

    The feeds are not read here: they have no articles until the next refresh, which also forgets
    the articles read that are no longer in their feed."""
    version = backup.get("version")
    _require(backup.get("format") == FORMAT and type(version) is int)
    if version > VERSION:
        raise Problem(422, "This backup was made by a newer version of the app.")
    feeds = [feed for feed in map(_feed, _items(backup, "feeds")) if _on_the_web(feed["url"])]
    words = [word for word in map(_word, _items(backup, "words")) if _on_the_web(word["article_url"])]
    explanations = [_explanation(item) for item in _items(backup, "explanations")]
    pages = [page for page in map(_page, _items(backup, "pages")) if _on_the_web(page["url"])]
    settings = _settings(backup)

    added = {"feeds": 0, "words": 0, "pages": 0}
    with get_connection() as conn:
        for feed in feeds:
            added["feeds"] += conn.execute(
                "INSERT OR IGNORE INTO feeds (url, title) VALUES (?, ?)", (feed["url"], feed["title"])
            ).rowcount
            conn.executemany(
                "INSERT OR IGNORE INTO read_articles (feed_id, url) SELECT id, ? FROM feeds WHERE url = ?",
                [(url, feed["url"]) for url in feed["read"]],
            )
        for word in words:
            added["words"] += conn.execute(
                "INSERT OR IGNORE INTO saved_words (word, sentence, article_url, article_title, source, saved_at)"
                " VALUES (:word, :sentence, :article_url, :article_title, :source, :saved_at)",
                word,
            ).rowcount
        conn.executemany(
            "INSERT OR IGNORE INTO word_explanations (language, word, sentence, explained)"
            " VALUES (:language, :word, :sentence, :explained)",
            explanations,
        )
        for page in pages:
            added["pages"] += conn.execute(
                "INSERT OR IGNORE INTO saved_pages (url, title, blocks, read, saved_at, position)"
                " VALUES (:url, :title, :blocks, :read, :saved_at, :position)",
                page,
            ).rowcount
            conn.execute(
                "UPDATE saved_pages SET read = max(read, :read), position = max(position, :position) WHERE url = :url",
                {key: page[key] for key in ("read", "position", "url")},
            )
    if with_settings:
        save_settings({**get_settings(), **settings})
    return added
