"""Answers the pages' requests without a web server, for the Android app.

The Android app opens no port, which any other app of the phone could reach: its pages hand their
requests to the app, which calls `handle`. FastAPI and Pydantic cannot run there, so what a
request may hold is checked here as the models in `routes` check it for HTTP; the tests of the
requests run over both.
"""

import json
import logging
import re
from typing import NamedTuple
from urllib.parse import parse_qs, urlsplit

from . import articles, backup, directory, explanations, llm, llm_settings, opml, other_apps, pages, providers, recommendations, settings, subscriptions, words
from .problem import Problem

JSON = {"Content-Type": "application/json"}


class Answer(NamedTuple):
    status: int
    body: bytes
    headers: dict[str, str]


def _refuse():
    raise Problem(422, "Invalid request.")


def _text(values: dict, key: str, longest: int, shortest: int = 1, default: str | None = None) -> str:
    value = values.get(key, default)
    if not isinstance(value, str) or not shortest <= len(value) <= longest:
        _refuse()
    return value


def _object(body: str) -> dict:
    try:
        values = json.loads(body)
    except ValueError:
        _refuse()
    return values if isinstance(values, dict) else _refuse()


def _subscribe(body, query):
    return 201, subscriptions.subscribe(_text(_object(body), "url", 2000))


def _mark(feed_id, body, query):
    values = _object(body)
    urls, read = values.get("urls"), values.get("read")
    if not isinstance(urls, list) or len(urls) > 1000 or not all(isinstance(url, str) for url in urls):
        _refuse()
    if not isinstance(read, bool):
        _refuse()
    return 204, subscriptions.mark(feed_id, urls, read)


def _article(body, query):
    return 200, articles.article(_text(_object(body), "url", 2000))


def _save_page(body, query):
    values = _object(body)
    return 201, pages.save_page(_text(values, "url", 2000), _text(values, "title", 500, shortest=0, default=""))


def _mark_page(page_id, body, query):
    read = _object(body).get("read")
    if not isinstance(read, bool):
        _refuse()
    return 204, pages.mark_page(page_id, read)


def _place_page(page_id, body, query):
    position = _object(body).get("position")
    # By the exact type: to Python, True is the number 1.
    if type(position) not in (int, float) or not 0 <= position <= 1:
        _refuse()
    return 204, pages.place_page(page_id, position)


def _image(body, query):
    data, media_type = articles.image(_text(query, "url", 2000))
    return Answer(200, data, {"Content-Type": media_type, "Cache-Control": "max-age=86400"})


def _export(body, query):
    return Answer(
        200,
        opml.export(),
        {"Content-Type": "text/x-opml", "Content-Disposition": 'attachment; filename="sos-my-feed.opml"'},
    )


def _export_backup(body, query):
    return Answer(
        200,
        backup.export(),
        {**JSON, "Content-Disposition": 'attachment; filename="sos-my-feed-backup.json"'},
    )


def _restore_backup(body, query):
    with_settings = query.get("settings", "false")
    if with_settings not in ("true", "false"):
        _refuse()
    return 200, backup.restore(_object(body), with_settings == "true")


def _directory(body, query):
    language = query.get("language")
    featured = query.get("featured", "false")
    if language not in directory.LANGUAGES or featured not in ("true", "false"):
        _refuse()
    return 200, [feed for feed in directory.feeds(language) if feed["featured"] or featured == "false"]


def _recommend(body, query):
    values = _object(body)
    language = values.get("language")
    if language not in directory.LANGUAGES:
        _refuse()
    return 200, recommendations.recommend(_text(values, "interests", 500), language)


def _other_apps(body, query):
    locale = _text(query, "locale", 11)
    if not re.fullmatch(r"[a-z]{2}(-[a-z]{2,8})?", locale):
        _refuse()
    return 200, other_apps.other_apps(locale)


def _save_settings(body, query):
    return 200, settings.save_settings(settings.checked({**settings.DEFAULTS, **_object(body)}))


def _save_llm(body, query):
    values = _object(body)
    model, api_key = _text(values, "model", 200, shortest=3), _text(values, "api_key", 500, shortest=0, default="")
    if not re.fullmatch(r"[^/\s]+/\S+", model):
        _refuse()
    provider = model.split("/")[0]
    if llm.send is providers.send and provider not in providers.PROVIDERS:
        raise Problem(422, f"The provider {provider} cannot be used on this device.")
    return 200, llm_settings.save_llm_settings(model, api_key)


def _word_in_sentence(values):
    # The lengths are checked before trimming, as for HTTP.
    word, sentence = _text(values, "word", 100).strip(), _text(values, "sentence", 2000).strip()
    if not word or word.lower() not in sentence.lower():
        _refuse()
    return word, sentence


def _explain(body, query):
    return 200, explanations.explain_word(*_word_in_sentence(_object(body)))


def _save_word(body, query):
    values = _object(body)
    word, sentence = _word_in_sentence(values)
    return 201, words.save_word(
        word,
        sentence,
        _text(values, "article_url", 2000),
        _text(values, "article_title", 500, shortest=0, default=""),
        _text(values, "source", 500, shortest=0, default=""),
    )


ROUTES = [
    (method, re.compile(path), answer)
    for method, path, answer in (
        ("GET", r"/api/health", lambda body, query: (200, {"status": "ok"})),
        ("GET", r"/api/feeds", lambda body, query: (200, subscriptions.list_feeds())),
        ("POST", r"/api/feeds", _subscribe),
        ("POST", r"/api/feeds/refresh", lambda body, query: (200, subscriptions.refresh())),
        ("PUT", r"/api/feeds/([0-9]{1,18})/read", _mark),
        ("DELETE", r"/api/feeds/([0-9]{1,18})", lambda feed, body, query: (204, subscriptions.unsubscribe(feed))),
        ("POST", r"/api/article", _article),
        ("GET", r"/api/image", _image),
        ("GET", r"/api/pages", lambda body, query: (200, pages.list_pages())),
        ("POST", r"/api/pages", _save_page),
        ("GET", r"/api/pages/([0-9]{1,18})/text", lambda page, body, query: (200, pages.page_text(page))),
        ("PUT", r"/api/pages/([0-9]{1,18})/read", _mark_page),
        ("PUT", r"/api/pages/([0-9]{1,18})/position", _place_page),
        ("DELETE", r"/api/pages/([0-9]{1,18})", lambda page, body, query: (204, pages.remove_page(page))),
        ("GET", r"/api/opml", _export),
        ("POST", r"/api/opml", lambda body, query: (200, opml.read(body.encode()))),
        ("GET", r"/api/backup", _export_backup),
        ("POST", r"/api/backup", _restore_backup),
        ("GET", r"/api/directory", _directory),
        ("POST", r"/api/directory/recommend", _recommend),
        ("GET", r"/api/other-apps", _other_apps),
        ("GET", r"/api/settings", lambda body, query: (200, settings.get_settings())),
        ("PUT", r"/api/settings", _save_settings),
        ("GET", r"/api/settings/llm", lambda body, query: (200, llm_settings.get_llm_settings())),
        ("PUT", r"/api/settings/llm", _save_llm),
        ("DELETE", r"/api/settings/llm", lambda body, query: (200, llm_settings.delete_llm_settings())),
        ("POST", r"/api/settings/llm/test", lambda body, query: (204, llm_settings.test_llm_settings())),
        ("POST", r"/api/words/explain", _explain),
        ("GET", r"/api/words", lambda body, query: (200, words.list_words())),
        ("POST", r"/api/words", _save_word),
        ("DELETE", r"/api/words/([0-9]{1,18})", lambda word, body, query: (204, words.remove_word(word))),
    )
]


def _answer(method: str, address: str, body: str) -> Answer:
    parts = urlsplit(address)
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
    for of, path, answer in ROUTES:
        found = path.fullmatch(parts.path)
        if of != method or not found:
            continue
        answered = answer(*map(int, found.groups()), body, query)
        if isinstance(answered, Answer):
            return answered
        status, value = answered
        return Answer(status, b"" if status == 204 else json.dumps(value).encode(), JSON)
    raise Problem(404, "Not found")


def use_providers() -> None:
    """Has models asked directly, where LiteLLM cannot run."""
    llm.send = providers.send


def handle(method: str, address: str, body: str | None = None) -> Answer:
    """Answers a request to an address such as `/api/feeds`; a failure is an answer too."""
    try:
        return _answer(method, address, body or "")
    except Problem as problem:
        return Answer(problem.status, json.dumps({"detail": problem.detail}).encode(), JSON)
    except Exception:
        # The boundary with the app, as the web server is on the desktop.
        logging.getLogger(__name__).exception("The request failed")
        return Answer(500, b'{"detail": "Internal Server Error"}', JSON)
