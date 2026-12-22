"""Moving everything the reader keeps to another device in one file."""

import json

import pytest

from app import subscriptions
from app.db import get_connection

NEWS = "https://example.org/news"
ONE, TWO = "https://example.org/1", "https://example.org/2"
MEANING = {"headword": "begin", "pronunciation": "", "part_of_speech": "verb", "meaning": "to start", "translation": ""}


def article(url):
    return {"title": "Title", "url": url, "summary": "", "date": ""}


@pytest.fixture
def web(monkeypatch):
    """The feeds that can be read, by their address."""
    feeds = {NEWS: {"title": "News", "articles": [article(ONE), article(TWO)]}}
    monkeypatch.setattr(subscriptions, "download", lambda url: feeds[url])
    return feeds


def add_page(url="https://example.org/essay", read=0, position=0.25):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO saved_pages (url, title, blocks, read, saved_at, position) VALUES (?, 'An essay', ?, ?, ?, ?)",
            (url, json.dumps([{"kind": "paragraph", "text": "The essay begins."}]), read, "2026-12-01T10:00:00.000Z", position),
        )


def fill(client):
    """What a reader keeps: a feed with an article read, a word explained, a page, and settings."""
    feed = client.post("/api/feeds", json={"url": NEWS}).json()
    client.put(f"/api/feeds/{feed['id']}/read", json={"urls": [ONE], "read": True})
    word = {"word": "begins", "sentence": "The essay begins.", "article_url": ONE, "article_title": "Title", "source": "News"}
    client.post("/api/words", json=word)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO word_explanations VALUES ('en', 'begins', 'The essay begins.', ?)", (json.dumps(MEANING),)
        )
    add_page()
    client.put("/api/settings", json={"language": "en", "theme": "sos-night", "reader_size": 24})


def empty():
    """The database as it is on another device."""
    with get_connection() as conn:
        for table in ("feeds", "saved_words", "word_explanations", "saved_pages", "settings"):
            conn.execute(f"DELETE FROM {table}")


def without_ids(items):
    return [{key: value for key, value in item.items() if key != "id"} for item in items]


def test_a_backup_holds_what_the_reader_keeps(client, web):
    fill(client)
    response = client.get("/api/backup")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert 'filename="sos-my-feed-backup.json"' in response.headers["content-disposition"]
    backup = response.json()
    assert (backup["format"], backup["version"]) == ("sos-my-feed-backup", 1)
    assert backup["feeds"] == [{"url": NEWS, "title": "News", "read": [ONE]}]
    assert [word["word"] for word in backup["words"]] == ["begins"]
    assert backup["explanations"][0]["explained"] == MEANING
    assert backup["pages"][0]["blocks"] == [{"kind": "paragraph", "text": "The essay begins."}]
    assert backup["settings"]["theme"] == "sos-night"


def test_a_backup_never_holds_the_model_key(client):
    client.put("/api/settings/llm", json={"model": "gemini/some-model", "api_key": "secret-key-1234"})
    response = client.get("/api/backup")
    assert response.status_code == 200
    assert "secret-key" not in response.text
    assert "llm" not in response.text
