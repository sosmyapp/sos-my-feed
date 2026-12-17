"""Extracting the reading text of an article."""

from email.message import Message

from app import articles
from app.articles import ArticleParser, read_article


def test_reader_returns_article_paragraphs_without_page_controls(monkeypatch):
    html = b"""<main><p>Other news</p><article><h1>Title</h1>
        <div>First <em>sentence</em>.</div><aside><p>Subscribe</p></aside>
        <p>Second &amp; last.</p><script>alert(1)</script></article></main>"""
    headers = Message()
    headers["Content-Type"] = "text/html"
    monkeypatch.setattr(articles, "fetch_public", lambda url: (html, url, headers))
    assert read_article("https://example.org") == {
        "title": "",
        "blocks": [
            {"kind": "paragraph", "text": "First sentence."},
            {"kind": "paragraph", "text": "Second & last."},
        ]
    }


def test_related_links_and_media_controls_are_excluded_from_news_text():
    parser = ArticleParser()
    parser.feed(
        '<article><div data-block="media">Play video</div><p>News.</p>'
        '<div data-block="promoList">Other headlines</div></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "News."}]


def test_wikipedia_edit_links_beside_headings_are_left_out():
    parser = ArticleParser()
    parser.feed(
        '<main><div class="mw-heading mw-heading2"><h2 id="History">History</h2>'
        '<span class="mw-editsection"><span class="mw-editsection-bracket">[</span>'
        '<a href="/w/index.php?title=Codex&amp;action=edit&amp;section=2">edit</a>'
        '<span class="mw-editsection-bracket">]</span></span></div><p>Body.</p></main>'
    )
    assert parser.blocks() == [
        {"kind": "heading", "text": "History"},
        {"kind": "paragraph", "text": "Body."},
    ]


def test_wikipedia_footnote_marks_and_maintenance_notes_are_left_out():
    parser = ArticleParser()
    parser.feed(
        '<main><p>The codex<sup class="mw-ref reference" id="cite_ref-1"><a href="#cite_note-1">'
        '<span class="mw-reflink-text"><span class="cite-bracket">[</span>1<span class="cite-bracket">]</span>'
        '</span></a></sup> is a book.<sup class="reference nowrap"><a href="#cite_note-2">[2]</a></sup>'
        ' Its pages<sup class="noprint Inline-Template"><i>[<a href="/wiki/Wikipedia:Citation_needed">'
        'citation needed</a>]</i></sup> turn.</p></main>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "The codex is a book. Its pages turn."}]


def test_wikipedia_lines_above_an_article_are_left_out():
    parser = ArticleParser()
    parser.feed(
        '<main><div id="siteSub" class="noprint">From Wikipedia, the free encyclopedia</div>'
        '<div class="shortdescription nomobile noexcerpt noprint searchaux" style="display:none">'
        'Historical ancestor of the modern book</div>'
        '<div role="note" class="hatnote navigation-not-searchable">Not to be confused with Codec.</div>'
        '<p>The codex is a book.</p></main>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "The codex is a book."}]


def test_wikipedia_lists_below_an_article_are_left_out():
    parser = ArticleParser()
    parser.feed(
        '<main><p>The codex is a book.</p>'
        '<div role="navigation" class="navbox"><table><tr><th>Books</th><td>Folio</td><td>Ebooks</td></tr></table></div>'
        '<div role="navigation" class="navbox authority-control"><div>Authority control databases</div></div>'
        '<div class="printfooter">Retrieved from "https://en.wikipedia.org/w/index.php?title=Codex"</div>'
        '<div id="catlinks" class="catlinks"><div>Categories: <ul><li>Codicology</li></ul></div></div></main>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "The codex is a book."}]


def test_a_wikipedia_infobox_keeps_its_picture_but_not_its_rows():
    parser = ArticleParser("https://en.wikipedia.org/wiki/Ship")
    parser.feed(
        '<main><table class="infobox ib-ship"><tbody><tr><td><span typeof="mw:File">'
        '<img src="//upload.wikimedia.org/ship.jpg" alt="The ship"></span>'
        '<div class="infobox-caption">The ship in the 1930s</div></td></tr>'
        '<tr><th>Armor</th><td>Belt: 240 mm (9.4 in)</td></tr></tbody></table>'
        '<p>The ship was built in Kiel.</p></main>'
    )
    assert parser.blocks() == [
        {"kind": "image", "src": "https://upload.wikimedia.org/ship.jpg", "alt": "The ship", "text": ""},
        {"kind": "paragraph", "text": "The ship was built in Kiel."},
    ]


def test_headings_and_quotations_keep_their_kind():
    parser = ArticleParser()
    parser.feed(
        "<article><p>Opening.</p><h2>Part <em>one</em></h2><p>Body.</p>"
        "<blockquote><p>Quoted line.</p><p>Second quoted line.</p></blockquote><p>Closing.</p></article>"
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Opening."},
        {"kind": "heading", "text": "Part one"},
        {"kind": "paragraph", "text": "Body."},
        {"kind": "quote", "text": "Quoted line."},
        {"kind": "quote", "text": "Second quoted line."},
        {"kind": "paragraph", "text": "Closing."},
    ]


def test_the_text_of_an_article_is_answered(client, monkeypatch):
    headers = Message()
    headers["Content-Type"] = "text/html"
    monkeypatch.setattr(articles, "fetch_public", lambda url: (b"<article><p>News.</p></article>", url, headers))
    response = client.post("/api/article", json={"url": "https://example.org/story"})
    assert response.json() == {"title": "", "blocks": [{"kind": "paragraph", "text": "News."}]}


def test_an_article_that_cannot_be_read_is_reported(client, monkeypatch):
    def offline(url):
        raise OSError("offline")

    monkeypatch.setattr(articles, "fetch_public", offline)
    response = client.post("/api/article", json={"url": "https://example.org/story"})
    assert response.status_code == 502
    assert response.json()["detail"] == "Could not read this article."


def test_images_keep_their_place_caption_and_description():
    """As BBC marks a photo: a picture with a credit, and a caption after a label only screen readers get."""
    parser = ArticleParser("https://www.bbc.com/news/articles/x")
    parser.feed(
        '<article><p>Before.</p><div data-block="image"><figure><picture>'
        '<source srcSet="https://ichef.bbci.co.uk/a/240.jpg.webp 240w" type="image/webp"/>'
        '<img alt="A presenter in the studio" src="https://ichef.bbci.co.uk/a/1920.jpg"/></picture>'
        '<span role="text"><span class="visually-hidden">Image source, </span>BBC</span>'
        '<figcaption><span class="visually-hidden">Image caption, </span><p>Bulletins get a new look</p></figcaption>'
        "</figure></div><p>After.</p></article>"
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Before."},
        {"kind": "image", "src": "https://ichef.bbci.co.uk/a/1920.jpg", "alt": "A presenter in the studio", "text": "Bulletins get a new look"},
        {"kind": "paragraph", "text": "After."},
    ]


def test_a_lazy_image_is_taken_at_a_reading_size_from_its_real_address():
    parser = ArticleParser("https://example.org/news/story")
    parser.feed(
        '<article><p>Text.</p><img src="data:image/gif;base64,R0lG" alt="Map"'
        ' data-srcset="/img/400.jpg 400w, /img/800.jpg 800w, /img/1600.jpg 1600w"/>'
        '<img src="/pixel.gif" width="1" height="1"/></article>'
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Text."},
        {"kind": "image", "src": "https://example.org/img/800.jpg", "alt": "Map", "text": ""},
    ]


def test_a_video_the_site_plays_itself_leads_to_the_page():
    parser = ArticleParser("https://www.bbc.com/news/articles/x")
    parser.feed(
        '<article><div data-block="media"><figure><div data-testid="media-player-container-landscape">'
        "<noscript><h2>To play this video you need to enable JavaScript in your browser.</h2></noscript></div>"
        '<figcaption><span class="visually-hidden">Figure caption, </span><p>New look for the app</p></figcaption>'
        "</figure></div><p>News.</p></article>"
    )
    assert parser.blocks() == [
        {"kind": "video", "src": "", "text": "New look for the app"},
        {"kind": "paragraph", "text": "News."},
    ]


def test_a_youtube_or_vimeo_video_is_kept_to_play_and_other_frames_are_not():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<article><p>Watch:</p><iframe src="https://www.youtube.com/embed/dQw4w9WgXcQ?si=abc"></iframe>'
        '<iframe data-src="//player.vimeo.com/video/76979871?h=1"></iframe>'
        '<iframe src="https://ads.example.net/frame"></iframe><video src="/clip.mp4"></video></article>'
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Watch:"},
        {"kind": "video", "src": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ", "text": ""},
        {"kind": "video", "src": "https://player.vimeo.com/video/76979871", "text": ""},
        {"kind": "video", "src": "", "text": ""},
    ]


def test_the_page_image_leads_an_article_without_pictures():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<html><head><meta property="og:image" content="/lead.jpg"></head>'
        "<body><article><p>Only text.</p></article></body></html>"
    )
    assert parser.blocks() == [
        {"kind": "image", "src": "https://example.org/lead.jpg", "alt": "", "text": ""},
        {"kind": "paragraph", "text": "Only text."},
    ]


def test_images_are_read_from_the_address_the_page_was_found_at(monkeypatch):
    headers = Message()
    headers["Content-Type"] = "text/html"
    page = b'<article><p>News.</p><img src="photo.jpg" alt=""></article>'
    monkeypatch.setattr(articles, "fetch_public", lambda url: (page, "https://example.org/2026/story/", headers))
    assert read_article("https://example.org/s")["blocks"][1]["src"] == "https://example.org/2026/story/photo.jpg"


def test_an_image_is_passed_on_through_the_backend(client, monkeypatch):
    headers = Message()
    headers["Content-Type"] = "image/jpeg"
    asked = []
    monkeypatch.setattr(articles, "fetch_public", lambda url: (asked.append(url), (b"\xff\xd8jpeg", url, headers))[1])
    response = client.get("/api/image", params={"url": "https://ichef.bbci.co.uk/a/1920.jpg"})
    assert response.status_code == 200
    assert response.content == b"\xff\xd8jpeg"
    assert response.headers["content-type"] == "image/jpeg"
    assert asked == ["https://ichef.bbci.co.uk/a/1920.jpg"]


def test_only_pictures_are_passed_on_as_images(client, monkeypatch):
    headers = Message()
    headers["Content-Type"] = "text/html"
    monkeypatch.setattr(articles, "fetch_public", lambda url: (b"<script>", url, headers))
    assert client.get("/api/image", params={"url": "https://example.org/page"}).status_code == 502


def test_the_article_answer_carries_its_pictures(client, monkeypatch):
    headers = Message()
    headers["Content-Type"] = "text/html"
    page = b'<article><p>News.</p><figure><img src="https://example.org/a.jpg" alt="A"><figcaption>Cap</figcaption></figure></article>'
    monkeypatch.setattr(articles, "fetch_public", lambda url: (page, url, headers))
    assert client.post("/api/article", json={"url": "https://example.org/story"}).json() == {
        "title": "",
        "blocks": [
            {"kind": "paragraph", "text": "News."},
            {"kind": "image", "src": "https://example.org/a.jpg", "alt": "A", "text": "Cap"},
        ]
    }


def test_a_quotation_set_in_a_figure_is_still_read():
    parser = ArticleParser("https://example.org/story")
    parser.feed("<article><figure><blockquote><p>Words.</p></blockquote><figcaption>A speaker</figcaption></figure></article>")
    assert parser.blocks() == [{"kind": "quote", "text": "Words."}, {"kind": "paragraph", "text": "A speaker"}]


def test_a_picture_is_taken_at_a_reading_size_from_its_sources():
    """As the Guardian marks a photo: one size per source, told by a width in the address."""
    parser = ArticleParser("https://www.theguardian.com/world/story")
    parser.feed(
        '<article><p>Text.</p><figure><picture>'
        '<source srcSet="https://i.guim.co.uk/img/a.jpg?width=700&amp;dpr=2" media="(min-width: 740px)"/>'
        '<source srcSet="https://i.guim.co.uk/img/a.jpg?width=700&amp;dpr=1" media="(min-width: 740px)"/>'
        '<source srcSet="https://i.guim.co.uk/img/a.jpg?width=465&amp;dpr=2" media="(min-width: 320px)"/>'
        '<img alt="Cairo" src="https://i.guim.co.uk/img/a.jpg?width=445&amp;dpr=1" width="445"/></picture></figure></article>'
    )
    # Twice 465 is the smallest at least as wide as a page is read at.
    assert parser.blocks()[1]["src"] == "https://i.guim.co.uk/img/a.jpg?width=465&dpr=2"


def test_the_widest_size_offered_is_taken_when_none_is_as_wide_as_a_page():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<article><p>Text.</p><picture><source srcset="/a.jpg?width=700"/>'
        '<img alt="A" src="/a.jpg?width=445" width="445"/></picture></article>'
    )
    assert parser.blocks()[1]["src"] == "https://example.org/a.jpg?width=700"


def test_portraits_of_the_writers_and_small_pictures_are_left_out():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<article><p>Text.</p>'
        '<a href="/authors/stevie"><img alt="Stevie" width="36" height="36" src="/s.jpg?w=96"/></a>'
        '<figure><a href="/reporter/list?id=3"><img src="https://img.example.org/reporter/3.jpg" alt="Kim"></a></figure>'
        '<img alt="Icon" srcset="/i.png?w=48 1x, /i.png?w=96 2x"/>'
        '<a href="/full/photo.jpg"><img src="/photo-small.jpg" alt="Photo"/></a></article>'
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Text."},
        {"kind": "image", "src": "https://example.org/photo-small.jpg", "alt": "Photo", "text": ""},
    ]


def test_a_picture_shown_twice_is_kept_once():
    parser = ArticleParser("https://example.org/story")
    parser.feed('<article><img src="/a.jpg" alt="A"/><p>Text.</p><img src="/a.jpg" alt="A"/></article>')
    assert [block["kind"] for block in parser.blocks()] == ["image", "paragraph"]


def test_the_title_a_page_gives_for_sharing_is_its_title():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<html><head><title>Story | Example News</title>'
        '<meta property="og:title" content=" The  story "></head><body><article><p>Text.</p></article></body></html>'
    )
    assert parser.title == "The story"


def test_a_page_without_a_title_for_sharing_is_titled_by_its_title_element():
    parser = ArticleParser("https://example.org/story")
    parser.feed("<html><head><title>A &amp; B\n</title></head><body><article><p>Text.</p></article></body></html>")
    assert parser.title == "A & B"


def test_the_article_answer_carries_the_title_of_its_page(client, monkeypatch):
    headers = Message()
    headers["Content-Type"] = "text/html"
    page = b"<head><title>A page</title></head><article><p>News.</p></article>"
    monkeypatch.setattr(articles, "fetch_public", lambda url: (page, url, headers))
    assert client.post("/api/article", json={"url": "https://example.org/story"}).json()["title"] == "A page"


def test_advertisements_are_left_out():
    """As DW, The Local and Kyiv Post mark the space of an advertisement, labelled for the reader."""
    parser = ArticleParser()
    parser.feed(
        '<article><p>Opening.</p>'
        '<div class="a1amioo0 advertisement no-box"><span class="label-top">Advertisement</span><div class="gpt-slot"></div></div>'
        '<div class="tl-ad-container">Advertisement</div>'
        '<div class="section-wrapper ad_between_paragraphs"><div class="ad-placeholder">Advertisement</div></div>'
        '<div id="topAdv">ADVERTISEMENT</div><p>Closing.</p></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "Opening."}, {"kind": "paragraph", "text": "Closing."}]


def test_the_label_of_an_advertisement_is_left_out_in_any_language():
    parser = ArticleParser()
    parser.feed(
        "<article><p>Opening.</p><p>ADVERTISEMENT</p><div>Anzeige</div><p>광고</p><p>Publicité</p>"
        "<p>Advertisement - Scroll to continue</p><p>Ad blockers hide this.</p><p>Closing.</p></article>"
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Opening."},
        {"kind": "paragraph", "text": "Ad blockers hide this."},
        {"kind": "paragraph", "text": "Closing."},
    ]


def test_buttons_to_share_and_links_to_related_articles_and_comments_are_left_out():
    parser = ArticleParser()
    parser.feed(
        '<article><div class="share"><ul class="share-list"><li>Facebook</li><li>Email</li></ul></div>'
        '<div class="tdm_block_socials">X</div><p>Opening.</p>'
        '<div id="td_social_sharing_article_top"><a>Reddit</a></div>'
        '<div class="related_news"><h2>Related News</h2><p>Another story</p></div>'
        '<section class="noticias-relacionadas btRelatedPosts"><p>Yet another story</p></section>'
        '<div class="comments-box">Comments</div><p>Closing.</p></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "Opening."}, {"kind": "paragraph", "text": "Closing."}]


def test_an_article_named_after_what_stands_around_it_is_still_read():
    """A theme names the article's wrapper after its floating share buttons, and WordPress names
    an article after its tags."""
    parser = ArticleParser()
    parser.feed(
        '<div class="post-content-wrap has-share-float"><p>Opening.</p></div>'
        '<article class="post tag-ads tag-social-media"><p>Closing.</p></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "Closing."}]
    parser = ArticleParser()
    parser.feed('<main><div class="post-content-wrap has-share-float"><p>Opening.</p></div><p>Closing.</p></main>')
    assert parser.blocks() == [{"kind": "paragraph", "text": "Opening."}, {"kind": "paragraph", "text": "Closing."}]


def test_an_article_in_a_layout_named_after_its_advertisements_is_still_read():
    """As Asahi and freeCodeCamp wrap the whole page, and the advertisements in it."""
    story = "A sentence of a long story. " * 8
    parser = ArticleParser()
    parser.feed(
        f'<div class="l-wrapper gate-ad"><div class="inner ad-layout"><p>{story}</p>'
        f'<div class="ad ad--top">Advertisement</div><p>{story}</p>'
        '<div class="related-posts"><p>Other</p></div></div></div>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": story.strip()}] * 2


def test_the_article_is_chosen_without_what_stands_around_it():
    """As the Inquirer follows its article with a longer feed of other stories."""
    parser = ArticleParser()
    parser.feed(
        "<article><p>The story itself.</p></article>"
        '<article><div class="feed-with-ads"><p>Another story, at some length.</p><p>And yet another one.</p>'
        '<div class="ad">Advertisement</div><p>And one more after that.</p></div></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "The story itself."}]


def test_text_set_in_an_element_named_after_advertisements_is_still_read():
    """As Estadão sets the paragraphs between its advertisements, and as a letter pasted from
    Gmail keeps its classes."""
    long = "A paragraph of the article, long enough to be more than the label of an advertisement. " * 3
    parser = ArticleParser()
    parser.feed(
        f'<article><p>{long}</p><div class="styles__MultiParagraphAdStyled-sc-1yb8ue6-0"><p>{long}</p></div>'
        f'<div class="ii gt adO"><p>{long}</p></div><p>{long}</p></article>'
    )
    assert len(parser.blocks()) == 4


def test_links_that_share_the_article_are_left_out():
    """As Substack sets a button to share a post in its text, and as sites list the services."""
    parser = ArticleParser()
    parser.feed(
        '<article><p>Opening.</p><p class="button-wrapper"><a class="button primary"'
        ' href="https://example.substack.com/p/post?utm_content=share&amp;action=share"><span>Share</span></a></p>'
        '<ul><li><a href="https://www.facebook.com/sharer/sharer.php?u=x">Facebook</a></li>'
        '<li><a href="https://twitter.com/intent/tweet?url=x">X</a></li><li><a href="https://wa.me/?text=x">WhatsApp</a></li></ul>'
        '<p>Closing, on <a href="https://www.facebook.com/somebody">Facebook</a>.</p></article>'
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Opening."},
        {"kind": "paragraph", "text": "Closing, on Facebook."},
    ]


def test_the_places_of_advertisements_of_blogs_and_buttons_of_social_networks_are_left_out():
    """As Tistory labels its advertisements, and as Asahi names its buttons of social networks."""
    parser = ArticleParser()
    parser.feed(
        '<article><p>Opening.</p><div class="revenue_unit_wrap"><div class="revenue_unit_item adsense responsive">'
        '<div class="revenue_unit_info">반응형</div></div></div>'
        '<div class="SnsUtilityArea"><div class="SnsBtn"><ul><li>Share</li></ul></div></div><p>Closing.</p></article>'
    )
    assert parser.blocks() == [{"kind": "paragraph", "text": "Opening."}, {"kind": "paragraph", "text": "Closing."}]


def test_links_to_skip_a_part_of_the_page_and_to_prefer_the_site_on_google_are_left_out():
    """As DW and BBC let a part of the page be skipped, and as sites ask to be preferred on Google."""
    parser = ArticleParser()
    parser.feed(
        '<article><a href="https://www.google.com/preferences/source?q=dw.com">Prefer DW on Google</a>'
        '<p>Opening.</p><a href="#post-1"><span>Skip next section What you need to know</span></a>'
        '<a href="#end-of-list">Skip TOP 뉴스 and continue reading</a><p>Passer la publicité</p>'
        '<p>Skip the queue, the guide says; <a href="#tips">skip to the tips</a>.</p></article>'
    )
    assert parser.blocks() == [
        {"kind": "paragraph", "text": "Opening."},
        {"kind": "paragraph", "text": "Skip the queue, the guide says; skip to the tips."},
    ]


def test_the_credit_of_a_picture_is_set_apart_from_its_caption():
    """As DW and Bant set the credit in an element of its own, right after the caption."""
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<article><p>Text.</p><figure><img src="/a.jpg" alt=""><figcaption>Waltz at the UN since September 2025'
        '<small class="copyright">Image: Frank Franklin II/AP</small></figcaption></figure>'
        '<figure><img src="/b.jpg" alt=""><figcaption><span>Morphine, 1995</span>Fotoğraf: Pauline'
        ' — <em>Cure</em>d at the Mus<a href="/m">ée</a></figcaption></figure></article>'
    )
    assert [block["text"] for block in parser.blocks()] == [
        "Text.",
        "Waltz at the UN since September 2025 Image: Frank Franklin II/AP",
        "Morphine, 1995 Fotoğraf: Pauline — Cured at the Musée",
    ]


def test_a_credit_set_apart_keeps_to_the_punctuation_around_it():
    parser = ArticleParser("https://example.org/story")
    parser.feed(
        '<article><p>Text.</p><figure><img src="/a.jpg" alt=""><figcaption>The caddie. (<span>Getty Images</span>)'
        ' Source: <span>Inside Airbnb</span>.<span class="visually-hidden">圖像加註文字，</span><span>案情</span></figcaption>'
        '</figure></article>'
    )
    assert parser.blocks()[1]["text"] == "The caddie. (Getty Images) Source: Inside Airbnb. 案情"


def test_a_line_of_links_is_left_out_as_a_menu():
    """A page of Hacker News sets its menu, the line under a headline, and the head of a comment
    in no element that names them: each is a line of links with little between them."""
    parser = ArticleParser()
    parser.feed(
        '<table><tr><td><span class="pagetop"><b><a href="news">Hacker News</a></b><a href="newest">new</a> | '
        '<a href="front">past</a> | <a href="ask">ask</a> | <a href="submit">submit</a></span></td></tr>'
        '<tr><td><span class="titleline"><a href="item?id=1">Ask HN: A question</a></span></td></tr>'
        '<tr><td class="subtext">25 points by <a href="user?id=a">someone</a> <a href="item?id=1">on Feb 22, 2008</a>'
        ' | <a href="past">past</a> | <a href="fave">favorite</a> | <a href="item?id=1">16&nbsp;comments</a></td></tr>'
        '<tr><td><div class="toptext">The question is asked here.<p>And it goes on.</div></td></tr></table>'
        '<span class="yclinks"><a href="guidelines">Guidelines</a> | <a href="faq">FAQ</a> | <a href="api">API</a></span>'
    )

    assert [block['text'] for block in parser.blocks()] == ['The question is asked here.', 'And it goes on.']


def test_text_with_links_in_it_is_still_read():
    parser = ArticleParser()
    parser.feed(
        '<article><p>See <a href="/a">the first</a>, <a href="/b">the second</a>, and <a href="/c">the third</a> '
        'of the reports that the committee wrote about the harbour last year.</p>'
        '<p><a href="https://example.org/a-long-address">https://example.org/a-long-address</a></p></article>'
    )

    assert [block['text'] for block in parser.blocks()] == [
        'See the first, the second, and the third of the reports that the committee wrote about the harbour last year.',
        'https://example.org/a-long-address',
    ]
