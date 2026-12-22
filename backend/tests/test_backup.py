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


def restore(client, backup, settings=False):
    return client.post("/api/backup", json=backup, params={"settings": "true"} if settings else None)


def exported(**kept):
    """A backup file that holds only what is given."""
    return {"format": "sos-my-feed-backup", "version": 1, **kept}


def test_a_backup_is_restored_on_another_device(client, web):
    fill(client)
    backup = client.get("/api/backup").json()
    feeds, words, pages = (client.get(f"/api/{kept}").json() for kept in ("feeds", "words", "pages"))
    empty()
    response = restore(client, backup)
    assert response.status_code == 200
    assert response.json() == {"feeds": 1, "words": 1, "pages": 1}
    # The articles come with the next refresh, and those read are still marked so.
    client.post("/api/feeds/refresh")
    assert without_ids(client.get("/api/feeds").json()) == without_ids(feeds)
    assert without_ids(client.get("/api/words").json()) == without_ids(words)
    restored = client.get("/api/pages").json()
    assert without_ids(restored) == without_ids(pages)
    text = client.get(f"/api/pages/{restored[0]['id']}/text").json()
    assert text["blocks"] == [{"kind": "paragraph", "text": "The essay begins."}]


def test_restoring_twice_adds_nothing_the_second_time(client, web):
    fill(client)
    backup = client.get("/api/backup").json()
    assert restore(client, backup).json() == {"feeds": 0, "words": 0, "pages": 0}
    assert client.get("/api/backup").json() == backup


def test_restoring_keeps_what_is_only_on_this_device(client, web):
    fill(client)
    backup = client.get("/api/backup").json()
    empty()
    add_page("https://example.org/other")
    restore(client, backup)
    assert {page["url"] for page in client.get("/api/pages").json()} == {
        "https://example.org/other",
        "https://example.org/essay",
    }


@pytest.mark.parametrize("here, there", [((1, 0.2), (0, 0.8)), ((0, 0.8), (1, 0.2))])
def test_a_page_on_both_devices_keeps_the_most_that_was_read(client, here, there):
    add_page(read=there[0], position=there[1])
    backup = client.get("/api/backup").json()
    empty()
    add_page(read=here[0], position=here[1])
    restore(client, backup)
    (page,) = client.get("/api/pages").json()
    assert (page["read"], page["position"]) == (True, 0.8)


def test_the_settings_are_restored_only_when_asked_for(client, web):
    fill(client)
    backup = client.get("/api/backup").json()
    empty()
    restore(client, backup)
    assert client.get("/api/settings").json()["theme"] == ""
    restore(client, backup, settings=True)
    assert client.get("/api/settings").json() == backup["settings"]


def test_settings_a_backup_does_not_hold_stay_as_they_are(client):
    client.put("/api/settings", json={"language": "ko", "theme": "sos"})
    restore(client, exported(settings={"language": None, "reader_size": 24}), settings=True)
    settings = client.get("/api/settings").json()
    assert (settings["language"], settings["theme"], settings["reader_size"]) == ("ko", "sos", 24)


def test_a_backup_of_a_newer_version_is_refused_as_such(client):
    response = restore(client, {**exported(), "version": 2})
    assert response.status_code == 422
    assert response.json()["detail"] == "This backup was made by a newer version of the app."


PAGE = {"url": "https://example.org/essay", "title": "", "blocks": [], "read": False, "saved_at": "2026-12-01T10:00:00.000Z", "position": 0}


@pytest.mark.parametrize(
    "backup",
    [
        {},
        {"format": "another", "version": 1},
        {"format": "sos-my-feed-backup"},
        {"format": "sos-my-feed-backup", "version": True},
        exported(feeds={}),
        exported(feeds=["https://example.org/news"]),
        exported(feeds=[{"url": NEWS, "title": 1, "read": []}]),
        exported(feeds=[{"url": NEWS, "title": "News", "read": [1]}]),
        exported(words=[{"word": "begins"}]),
        exported(explanations=[{"language": "en", "word": "a", "sentence": "a", "explained": {"headword": "a"}}]),
        exported(explanations=[{"language": "xx", "word": "a", "sentence": "a", "explained": MEANING}]),
        exported(pages=[{**PAGE, "position": 2}]),
        exported(pages=[{**PAGE, "read": 1}]),
        exported(pages=[{**PAGE, "saved_at": "yesterday"}]),
        exported(pages=[{**PAGE, "blocks": [{"kind": "script", "text": ""}]}]),
        exported(pages=[{**PAGE, "blocks": [{"kind": "image", "text": ""}]}]),
        exported(settings={"theme": "unknown"}),
        exported(settings={"theme": []}),
        exported(settings=[]),
    ],
)
def test_a_file_that_is_not_a_backup_is_refused_whole(client, backup):
    # A good page before the bad part, which must not be kept either.
    good = {**PAGE, "url": "https://example.org/good"}
    if "version" in backup:
        backup = {**backup, "pages": [good, *backup.get("pages", [])]}
    response = restore(client, backup, settings=True)
    assert response.status_code == 422
    assert response.json()["detail"] == "Not a backup of this app."
    assert client.get("/api/pages").json() == []


def test_addresses_not_on_the_web_are_left_out(client):
    word = {"word": "a", "sentence": "a", "article_url": "javascript:alert(1)", "article_title": "", "source": "", "saved_at": PAGE["saved_at"]}
    backup = exported(
        feeds=[{"url": "file:///etc/passwd", "title": "", "read": []}],
        words=[word],
        pages=[{**PAGE, "url": "javascript:alert(1)"}],
    )
    assert restore(client, backup).json() == {"feeds": 0, "words": 0, "pages": 0}


def test_a_page_plays_only_the_players_the_app_knows(client):
    known = "https://www.youtube-nocookie.com/embed/abcdefghijk"
    videos = [{"kind": "video", "src": src, "text": ""} for src in (known, "https://example.org/embed")]
    restore(client, exported(pages=[{**PAGE, "blocks": videos}]))
    (page,) = client.get("/api/pages").json()
    blocks = client.get(f"/api/pages/{page['id']}/text").json()["blocks"]
    assert [block["src"] for block in blocks] == [known, ""]
