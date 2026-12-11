"""Reads articles in Chrome, against the real backend with the web replaced by fixtures.

Run after building the frontend, with Chrome installed:
    uv run --project backend --with playwright==1.58.0 python frontend/tests/article_reader.py
"""
import json
import os
import re
import socket
import struct
import sys
import tempfile
import time
import zlib
from email.message import Message
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from urllib.parse import quote
from urllib.request import urlopen

import uvicorn
from playwright.sync_api import expect, sync_playwright

# The app reads this when it is imported, so it is set before any `app` import.
os.environ["SOS_MY_FEED_DATA_DIR"] = tempfile.mkdtemp(prefix="sos-my-feed-browser-")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def fixture_picture(width=1200, height=800):
    """A grey PNG, wider than a page is read at."""
    row = b'\x00' + b'\x88\x88\x88' * width
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(row * height)) + chunk(b'IEND', b''))


def fixture_article(url):
    if url.endswith('/offline'):
        raise OSError('Offline fixture')
    headers = Message()
    if url.endswith('.png'):
        headers['Content-Type'] = 'image/png'
        return fixture_picture(), url, headers
    headers['Content-Type'] = 'text/html'
    if url.endswith('/essay'):
        return (b'<head><title>An essay | A site</title><meta property="og:title" content="An essay"></head>'
                b'<article><p>The essay begins.</p></article>'), url, headers
    if url.endswith('/illustrated'):
        return (b'<article><figure><img src="/harbour.png" alt="A harbour"><figcaption>Boats at dawn, '
                b'seen from the old wall of the harbour</figcaption></figure><p>Opening.</p></article>'), url, headers
    if url.endswith('/pictures'):
        return (b'<article><p>Opening.</p><figure><img src="/harbour.png" alt="A harbour">'
                b'<figcaption>Boats at dawn</figcaption></figure><p>Middle.</p>'
                b'<div data-block="media"><figure><div data-testid="media-player-container-landscape"></div>'
                b'<figcaption>Site clip</figcaption></figure></div>'
                b'<iframe src="https://www.youtube.com/embed/dQw4w9WgXcQ"></iframe><p>Closing.</p></article>'), url, headers
    paragraphs = [f'<p>Paragraph {i}. ' + 'Reading words. ' * 15 + '</p>' for i in range(1, 31)]
    return ('<article>' + ''.join(paragraphs) + '</article>').encode(), url, headers


def fixture_model(system, user, **params):
    """A model that says OK to the test request of Settings and explains any word the same way."""
    if 'Reply with the single word OK' in system:
        return 'OK'
    # Feeds recommended: first the topics of what the reader likes, then two of the feeds shown.
    if 'Name what it is about' in system:
        return json.dumps(dict(topics=['science'], keywords=['space']))
    if 'Recommend them up to' in system:
        return json.dumps(dict(picks=[dict(id=1, reason='First fit for you.'), dict(id=2, reason='Second fit for you.')]))
    if user.endswith('Selected: words'):
        return json.dumps(dict(headword='word', pronunciation='wɜːd', part_of_speech='noun', meaning='a unit of language',
                               translation='A long sentence translated into the language of the pages. ' * 12))
    return json.dumps(dict(headword='reading', pronunciation='/ˈriːdɪŋ/', part_of_speech='noun',
                           meaning='the act of looking at written words', translation=''))


def fixture_site(url):
    """The site of the series, which lists its apps and serves their icons."""
    if url.endswith('.svg'):
        return b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"/>', url, Message()
    apps = [dict(slug=slug, name='SOS My ' + slug.title(), tagline='A tagline', summary='A summary.',
                 url=f'https://sosmy.app/{slug}/', icon=f'https://sosmy.app/icons/{slug}.svg', platforms=['macOS'])
            for slug in ('language', 'feed')]
    return json.dumps(dict(apps=apps)).encode(), url, Message()


def fixture_feed(url):
    if url.endswith('/essay') or url.endswith('/blog/'):
        raise ValueError('Not a feed')
    entries = [
        dict(title=title, url='https://example.org/' + path, date='', summary='Saved excerpt.')
        for title, path in [('Long article', 'long'), ('Offline article', 'offline'), ('Pictures article', 'pictures'),
                            ('A long headline about the boats that left the old harbour at dawn today', 'illustrated')]
    ]
    # A summary of the kind Hacker News gives: links, with no space in them to break a line at.
    entries.append(dict(title='Linked article', url='https://example.org/linked', date='',
                        summary='Article URL: https://github.com/someone/open-firmware-for-a-wireless-chip-of-a-router '
                                'Comments URL: https://news.ycombinator.com/item?id=12345678 Points: 5'))
    return dict(title='Source', articles=entries)


def fixture_feed_address(url):
    """The feed a page names: the blog's home page names its feed, and no other page names one."""
    return 'https://example.org/feed' if url == 'https://example.org/blog/' else None


def subscribe():
    """What the reader did before: chose English and the light theme, and subscribed to a feed."""
    with TestClient(app) as client:
        assert client.put('/api/settings', json=dict(language='en', theme='sos', reader_size=20)).status_code == 200
        assert client.post('/api/feeds', json=dict(url='https://example.org/feed')).status_code == 201


def tap(page, across):
    """A tap on the page, `across` of the way from its left edge to its right."""
    size = page.viewport_size
    page.mouse.click(size['width'] * across, size['height'] / 2)


def check_reader(page, url):
    page.goto(url)
    opener = page.get_by_role('button', name='Source Long article')
    opener.click()
    dialog = page.get_by_role('dialog')
    sheet = dialog.locator('article')
    counter = dialog.locator('.counter')
    expect(dialog.get_by_text('Paragraph 30.', exact=False)).to_be_attached()

    # The first article opens with a guide; a tap under it turns no page.
    expect(dialog.get_by_role('heading', name='Reading an article')).to_be_visible()
    dialog.get_by_role('button', name='Next', exact=True).click()
    dialog.get_by_role('button', name='Next', exact=True).click()
    dialog.get_by_role('button', name='All done').click()
    expect(dialog.get_by_role('heading', name='Finished reading?')).to_have_count(0)
    expect(counter).to_have_text(re.compile(r'^1 / \d+$'))
    single = int(counter.inner_text().split(' / ')[1])
    assert single > 3

    # A tap on the right turns forward, the left arrow key back, a tap on the left does nothing on the first page.
    tap(page, 0.9)
    expect(counter).to_have_text(f'2 / {single}')
    page.keyboard.press('ArrowLeft')
    expect(counter).to_have_text(f'1 / {single}')
    tap(page, 0.1)
    expect(counter).to_have_text(f'1 / {single}')

    # A tap on the middle shows the menu, and another hides it.
    menu = dialog.locator('.menu-bar')
    if 'shown' in menu.get_attribute('class'):
        tap(page, 0.5)
    expect(menu).not_to_have_class(re.compile('shown'))
    tap(page, 0.5)
    expect(menu).to_have_class(re.compile('shown'))

    # The view settings: paper colour, text size, and two pages side by side.
    dialog.get_by_role('button', name='View settings', exact=True).click()
    dialog.get_by_role('button', name='Sepia').click()
    expect(dialog).to_have_css('background-color', 'rgb(252, 246, 229)')
    dialog.get_by_role('slider', name='Text size').fill('22')
    expect(sheet).to_have_css('font-size', '22px')
    dialog.get_by_role('button', name='Two pages').click()
    expect(sheet).to_have_css('column-count', '2')
    # Each of the two pages is half as wide as the one was, less the space between them.
    assert sheet.evaluate('el => el.querySelector("p:last-child").getBoundingClientRect().width < el.clientWidth / 2')
    # Escape puts the settings away first; the article stays open.
    page.keyboard.press('Escape')
    expect(dialog.get_by_role('slider', name='Text size')).to_have_count(0)
    expect(dialog).to_be_visible()

    # A narrow window shows one page whatever was chosen, and the last page ends the turning.
    page.set_viewport_size(dict(width=375, height=640))
    expect(sheet).to_have_css('column-count', '1')
    last = int(counter.inner_text().split(' / ')[1])
    # Bound page turns so a navigation regression fails promptly.
    for _ in range(last + 5):
        tap(page, 0.9)
    expect(counter).to_have_text(f'{last} / {last}')
    # The end of the text is on it, once the page has slid in. A paragraph may run over two
    # pages, so each part of it is looked at.
    page.wait_for_function('''() => [...document.querySelector("dialog article p:last-child").getClientRects()]
        .some(part => part.left >= 0 && part.right <= innerWidth)''', timeout=5000)
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)
    expect(opener).to_be_focused()

    # What was chosen is kept: after a reload the guide stays away and the paper is still sepia.
    page.set_viewport_size(dict(width=990, height=750))
    page.reload()
    page.get_by_role('button', name='Source Offline article').click()
    expect(dialog.get_by_text('Saved excerpt.', exact=True)).to_be_visible()
    expect(dialog.get_by_role('heading', name='Reading an article')).to_have_count(0)
    expect(dialog).to_have_css('background-color', 'rgb(252, 246, 229)')
    expect(sheet).to_have_css('font-size', '22px')
    with page.expect_download() as download:
        dialog.get_by_role('button', name='Download as Markdown').click()
    assert re.fullmatch(r'\d{4}-\d\d-\d\d_Offline_article\.md', download.value.suggested_filename)
    dialog.get_by_role('button', name='Close reader').click()
    expect(dialog).to_have_count(0)
    assert len(page.context.pages) == 1
    assert page.url == url

    # The settings page has an address of its own, which opens it directly.
    page.get_by_role('link', name='Settings').click()
    assert page.url == url + 'settings'
    page.reload()
    expect(page.get_by_role('heading', name='Subscriptions')).to_be_visible()

    # The reader's own language has a card of its own: the pages, and the words explained, are in it.
    yours = page.get_by_role('region', name='Your language')
    expect(yours.get_by_role('combobox', name='Language')).to_have_value('en')
    expect(yours).to_contain_text('translated by AI')

    # The app can be recommended: the link is copied, or, when it cannot be, selected by hand.
    share = page.get_by_role('region', name='Recommend this app')
    expect(share.get_by_text('https://sosmy.app/feed/', exact=True)).to_be_visible()
    # Stubbed, so that the test leaves the clipboard of the machine alone.
    page.evaluate('''() => {
        navigator.clipboard.writeText = async text => { window.copied = text }
    }''')
    share.get_by_role('button', name='Copy link').click()
    expect(share.get_by_role('status')).to_have_text('Link copied')
    assert page.evaluate('window.copied') == (
        'https://sosmy.app/feed/?utm_source=sos-my-feed&utm_medium=referral&utm_campaign=app_share')
    page.evaluate('''() => {
        navigator.clipboard.writeText = async () => { throw new Error('denied') }
    }''')
    share.get_by_role('button', name='Copy link').click()
    expect(share.get_by_role('alert')).to_contain_text('Could not copy the link.')
    expect(share.get_by_text('Link copied')).to_have_count(0)

    # The other apps of the series are listed, each with a link to its page on the site.
    others = page.get_by_role('region', name='More SOS apps')
    expect(others.get_by_role('listitem')).to_have_count(1)
    expect(others).to_contain_text('SOS My Language')
    expect(others.get_by_role('link', name='Learn more: SOS My Language')).to_have_attribute(
        'href', 'https://sosmy.app/language/?utm_source=sos-my-feed&utm_medium=referral&utm_campaign=app_list')
    page.wait_for_function('() => document.querySelector("[aria-labelledby=other-apps] img").naturalWidth > 0', timeout=5000)

    # The settings page credits the work the app is built with, and links the licenses it ships.
    expect(page.get_by_role('heading', name='Open source')).to_be_visible()
    expect(page.get_by_text('© 2025 Astral Software Inc.')).to_be_visible()
    notices = page.get_by_role('link', name='Full license texts').get_attribute('href')
    with urlopen(url + notices.lstrip('/')) as response:
        assert b'SIL Open Font License' in response.read()


def check_media(page, url):
    """Pictures and videos in the reader, and the ways to the site's own page."""
    page.goto(url)
    article = 'https://example.org/pictures'
    # Each article in the list also leads to its page on the site.
    expect(page.get_by_role('link', name='Open the original page: Pictures article')).to_have_attribute('href', article)
    page.get_by_role('button', name='Source Pictures article').click()
    dialog = page.get_by_role('dialog')
    sheet = dialog.locator('article')

    # The picture is read through the backend and fits on one page, its caption under it.
    picture = dialog.get_by_role('img', name='A harbour')
    expect(picture).to_have_attribute('src', '/api/image?url=' + quote('https://example.org/harbour.png', safe=''))
    page.wait_for_function('() => document.querySelector("dialog figure img").naturalWidth === 1200', timeout=5000)
    assert picture.evaluate('(img, sheet) => img.getBoundingClientRect().height < sheet.clientHeight', sheet.element_handle())
    expect(dialog.get_by_text('Boats at dawn', exact=True)).to_be_attached()

    # A video the site plays itself is watched there; a YouTube one loads nothing until asked for.
    expect(dialog.get_by_role('link', name='Watch on the original page')).to_have_attribute('href', article)
    expect(dialog.get_by_role('button', name='Play video')).to_be_attached()
    expect(dialog.locator('iframe')).to_have_count(0)

    # The menu opens the site's own page, outside the reader.
    original = dialog.locator('.menu-bar').get_by_role('link', name='Open the original page')
    expect(original).to_have_attribute('href', article)
    expect(original).to_have_attribute('target', '_blank')
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)


def word_on_page(page, word, left, right):
    """The middle of the first `word` on the page shown, between `left` and `right` of the way across."""
    return page.evaluate('''([word, left, right]) => {
        const sheet = document.querySelector("dialog article")
        const walker = document.createTreeWalker(sheet, NodeFilter.SHOW_TEXT)
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            for (let at = node.data.indexOf(word); at >= 0; at = node.data.indexOf(word, at + 1)) {
                const range = document.createRange()
                range.setStart(node, at)
                range.setEnd(node, at + word.length)
                const box = range.getBoundingClientRect()
                if (box.left >= innerWidth * left && box.right <= innerWidth * right && box.top > 0 && box.bottom < innerHeight)
                    return { x: box.left + box.width / 2, y: box.top + box.height / 2, left: box.left, right: box.right }
            }
        }
        return null
    }''', [word, left, right])


def check_headline_on_a_phone(page, url):
    """A headline stays on the first page although the picture after it has no room there."""
    page.set_viewport_size(dict(width=412, height=820))
    page.goto(url)
    page.get_by_role('button', name='Source A long headline').click()
    dialog = page.get_by_role('dialog')
    expect(dialog.get_by_role('img', name='A harbour')).to_be_attached()
    assert dialog.locator('h1').bounding_box()['x'] < 412
    # A picture as wide as a phone leaves room for text.
    assert dialog.get_by_role('img', name='A harbour').bounding_box()['height'] <= 412 * 0.75
    page.set_viewport_size(dict(width=990, height=750))


def check_long_link_on_a_phone(browser, url):
    """A summary with a long link in it stays as wide as a phone, and so does the article opened after it."""
    page = browser.new_page(viewport=dict(width=360, height=800), device_scale_factor=3, is_mobile=True, has_touch=True)
    page.goto(url)
    opener = page.get_by_role('button', name='Source Linked article')
    expect(opener).to_be_visible()
    widths = page.evaluate('[document.documentElement.scrollWidth, innerWidth]')
    assert widths == [360, 360], widths
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    expect(dialog.get_by_text('Paragraph 1.', exact=False)).to_be_visible()
    assert dialog.locator('.view').bounding_box()['x'] + dialog.locator('.view').bounding_box()['width'] <= 360
    page.close()


def check_pages_line_up_on_a_phone(browser, url):
    """Every page of a long text starts at the left edge of the page shown, on a phone whose
    screen is not a whole number of pixels wide, so that no line runs past its right edge."""
    page = browser.new_page(viewport=dict(width=393, height=800), device_scale_factor=2.75)
    # A phone's width in CSS pixels is often fractional (1080 / 2.625 = 411.43); Chrome here
    # takes whole ones, so the margin makes up the fraction.
    page.add_init_script('''addEventListener('DOMContentLoaded', () => document.head.insertAdjacentHTML(
        'beforeend', '<style>dialog.reader { padding-left: 16.6px !important }</style>'))''')
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    counter = dialog.locator('.counter')
    expect(counter).to_have_text(re.compile(r'^1 / ([89]|\d{2,})$'))
    total = int(counter.inner_text().split(' / ')[1])
    view = dialog.locator('.view')
    assert view.evaluate('view => view.getBoundingClientRect().width % 1 !== 0')
    for shown in range(1, total + 1):
        expect(counter).to_have_text(f'{shown} / {total}')
        # Once the page has slid in: the lines on it start where it starts.
        page.wait_for_function('''() => {
            const view = document.querySelector('dialog.reader .view').getBoundingClientRect()
            const lines = [...document.querySelectorAll('dialog.reader article p')].flatMap(p => [...p.getClientRects()])
                .filter(line => line.right > view.left && line.left < view.right)
            return lines.length && lines.every(line => Math.abs(line.left - view.left) < 0.5)
        }''', timeout=2000)
        page.keyboard.press('ArrowRight')
    page.close()


def check_page_from_no_feed(page, url):
    """An address that is not a feed is offered to be read as a page, under the title it gives itself."""
    page.goto(url)
    page.get_by_label('Feed URL').fill('https://www.example.org/essay')
    page.get_by_role('button', name='Subscribe').click()
    page.get_by_role('button', name='Read the page').click()
    dialog = page.get_by_role('dialog')
    expect(dialog.locator('h1')).to_have_text('An essay')
    expect(dialog.get_by_text('example.org', exact=True)).to_be_attached()
    expect(dialog.get_by_text('The essay begins.')).to_be_attached()
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)


def check_named_feed(page, url):
    """The address of a site's page leads to the feed the page names; here one subscribed to already."""
    page.goto(url)
    page.get_by_label('Feed URL').fill('https://example.org/blog/')
    page.get_by_role('button', name='Subscribe').click()
    expect(page.get_by_role('status').filter(has_text='Already subscribed.')).to_be_visible()
    expect(page.get_by_role('button', name='Read the page')).to_have_count(0)


def check_library(page, url):
    """A page that is not a feed is kept in the library and read from there, from the text kept."""
    page.goto(url)
    page.get_by_label('Feed URL').fill('https://www.example.org/essay')
    page.get_by_role('button', name='Subscribe').click()
    page.get_by_role('button', name='Save to my library').click()
    page.get_by_role('status').get_by_role('link', name='My library').click()
    assert page.url == url + 'library'
    with patch('app.articles.fetch_public', side_effect=OSError('Offline fixture')):
        page.get_by_role('button', name='example.org').filter(has_text='An essay').click()
        dialog = page.get_by_role('dialog')
        expect(dialog.locator('h1')).to_have_text('An essay')
        expect(dialog.get_by_text('The essay begins.')).to_be_attached()
        page.keyboard.press('Escape')
    expect(page.get_by_role('button', name='Mark as unread: An essay')).to_be_visible()
    page.get_by_role('button', name='Remove An essay').click()
    expect(page.get_by_text('No pages yet.')).to_be_visible()


def check_shared(page, url):
    """A page shared with the app, or a link dropped on it, is kept in the library and opened;
    shared again, it is found there rather than kept twice."""
    page.goto(url + 'library?save=' + quote('Read this: https://www.example.org/essay.', safe=''))
    dialog = page.get_by_role('dialog')
    expect(dialog.locator('h1')).to_have_text('An essay')
    assert page.url == url + 'library'
    page.keyboard.press('Escape')
    page.goto(url)
    page.evaluate("""() => {
        const data = new DataTransfer()
        data.setData('text/uri-list', 'https://www.example.org/essay')
        document.querySelector('main').dispatchEvent(new DragEvent('drop', { dataTransfer: data, bubbles: true, cancelable: true }))
    }""")
    expect(dialog.locator('h1')).to_have_text('An essay')
    page.keyboard.press('Escape')
    expect(page.get_by_role('button', name='Remove An essay')).to_have_count(1)
    page.get_by_role('button', name='Remove An essay').click()


def show_menu(page, dialog):
    """Brings the reader's menu into sight to stay: after the glimpse of it an article opens with,
    which would hide it again, a tap on the middle."""
    menu = dialog.locator('.menu-bar')
    expect(menu).not_to_have_class(re.compile(r'\bshown\b'), timeout=5000)
    tap(page, 0.5)
    expect(menu).to_have_class(re.compile(r'\bshown\b'))
    page.wait_for_timeout(400)


def check_kept_article(page, url):
    """An article of a feed is kept in the library from the reader, under its feed's title, and
    taken out again the same way."""
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    keep = dialog.get_by_role('button', name='Save to my library')
    show_menu(page, dialog)
    expect(keep).to_have_attribute('aria-pressed', 'false')
    keep.click()
    expect(dialog.get_by_role('status').filter(has_text='Saved to your library.')).to_be_visible()
    expect(keep).to_have_attribute('aria-pressed', 'true')
    page.keyboard.press('Escape')
    page.goto(url + 'library')
    expect(page.get_by_role('heading', name='Long article')).to_be_visible()
    page.get_by_role('button', name='example.org').filter(has_text='Long article').click()
    show_menu(page, dialog)
    keep.click()
    expect(dialog.get_by_role('status').filter(has_text='Removed from your library.')).to_be_visible()
    expect(keep).to_have_attribute('aria-pressed', 'false')
    page.keyboard.press('Escape')
    expect(page.get_by_text('No pages yet.')).to_be_visible()

    # The menu, a button longer, still fits a narrow phone.
    page.set_viewport_size(dict(width=360, height=640))
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    box = dialog.locator('.menu-bar').bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= 360, box
    page.keyboard.press('Escape')
    page.set_viewport_size(dict(width=990, height=750))


def check_reading_place(page, url):
    """A page of the library opens again where it was left."""
    page.goto(url + 'library?save=' + quote('https://example.org/long', safe=''))
    dialog = page.get_by_role('dialog')
    counter = dialog.locator('.counter')
    # Read once the text is laid out: until then it counts as a single page.
    expect(counter).to_have_text(re.compile(r'^1 / ([4-9]|\d{2,})$'))
    total = int(counter.inner_text().split('/')[1])
    tap(page, 0.9)
    tap(page, 0.9)
    expect(counter).to_have_text(f'3 / {total}')
    page.keyboard.press('Escape')
    page.reload()
    page.get_by_role('button', name='example.org').filter(has_text='example.org').first.click()
    expect(counter).to_have_text(f'3 / {total}')
    page.keyboard.press('Escape')
    page.get_by_role('button', name='Remove').first.click()
    expect(page.get_by_text('No pages yet.')).to_be_visible()


def desktop_page(browser):
    """A page as the desktop app shows it, with a stand-in for the browser inside the app that
    notes what it is asked and says what it shows when the test does (`browsed`)."""
    page = browser.new_page(viewport=dict(width=990, height=750))
    page.add_init_script('''
        window.opened = []
        window.placed = []
        window.steps = []
        const heard = new Set()
        window.browsed = (url, title = '') => heard.forEach(hear => hear({ url, title, back: true, forward: false, loading: false }))
        window.sosBrowser = {
            open: url => window.opened.push(url),
            place: box => window.placed.push(box),
            go: step => window.steps.push(step),
            listen(hear) { heard.add(hear); return () => heard.delete(hear) },
        }''')
    return page


def check_browser(browser, url):
    """A page is opened in the browser inside the app, from the library, and its article read in
    the reader or kept; the browser is hidden while the app shows something over it."""
    page = desktop_page(browser)
    placed = lambda: page.evaluate('window.placed.at(-1)')
    page.goto(url + 'library')
    page.get_by_label('Page URL').fill('https://www.example.org/essay')
    page.get_by_role('button', name='Open', exact=True).click()
    page.wait_for_url(re.compile(r'/browse\?url='))
    assert page.evaluate('window.opened') == ['https://www.example.org/essay']
    expect(page.get_by_text('Type the address of a page')).to_be_visible()
    assert placed() is None

    # Shown under the bar, across the window, once a page is open.
    page.evaluate("browsed('https://www.example.org/essay', 'An essay | A site')")
    expect(page.get_by_label('Address')).to_have_value('https://www.example.org/essay')
    page.wait_for_function('window.placed.at(-1)')
    box, bar = placed(), page.locator('main form').bounding_box()
    assert abs(box['y'] - (bar['y'] + bar['height'])) < 2 and box['width'] == 990 and box['y'] + box['height'] == 750, (box, bar)
    page.get_by_role('button', name='Back').click()
    assert page.evaluate('window.steps') == ['back']

    # Read in the reader, under its own title, with the browser hidden until the reader closes.
    page.get_by_role('button', name='Read').click()
    dialog = page.get_by_role('dialog')
    expect(dialog.locator('h1')).to_have_text('An essay')
    assert placed() is None
    page.keyboard.press('Escape')
    page.wait_for_function('window.placed.at(-1)')

    # Kept in the library, and taken out again.
    keep = page.get_by_role('button', name='Save to my library')
    keep.click()
    expect(keep).to_have_attribute('aria-pressed', 'true')
    keep.click()
    expect(keep).to_have_attribute('aria-pressed', 'false')

    # An address typed without its scheme, and one that is none.
    page.get_by_label('Address').fill('example.org/long')
    page.keyboard.press('Enter')
    assert page.evaluate('window.opened.at(-1)') == 'https://example.org/long'
    page.get_by_label('Address').fill('two words')
    page.keyboard.press('Enter')
    expect(page.get_by_role('alert').filter(has_text='Type a web address')).to_be_visible()

    # Hidden under the folded menu of a narrow window, and on leaving.
    page.set_viewport_size(dict(width=360, height=640))
    page.get_by_role('button', name='Menu', exact=True).click()
    page.wait_for_function('window.placed.at(-1) === null')
    page.keyboard.press('Escape')
    page.wait_for_function('window.placed.at(-1)?.width === 360')
    page.get_by_role('button', name='Menu', exact=True).click()
    page.get_by_role('link', name='My feed', exact=True).click()
    page.wait_for_function('window.placed.at(-1) === null')
    page.close()

    # In a browser there is no browser inside: the page opens in a new tab instead.
    plain = browser.new_page(viewport=dict(width=990, height=750))
    plain.goto(url + 'library')
    expect(plain.get_by_role('button', name='Save', exact=True)).to_be_visible()
    expect(plain.get_by_role('button', name='Open', exact=True)).to_have_count(0)
    plain.goto(url + 'browse?url=example.org')
    expect(plain.get_by_text('Here, they open in a new tab.')).to_be_visible()
    expect(plain.get_by_role('link', name='https://example.org/')).to_have_attribute('target', '_blank')
    plain.close()


def check_links_inside(browser, url):
    """The links to an article's page open in the browser inside the app, unless chosen otherwise
    in Settings; from the reader, which closes to show it."""
    page = desktop_page(browser)
    page.goto(url)
    original = page.get_by_role('link', name='Open the original page: Long article')
    original.click()
    page.wait_for_url(re.compile(r'/browse\?url='))
    assert page.evaluate('window.opened.at(-1)') == 'https://example.org/long'

    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    show_menu(page, dialog)
    dialog.get_by_role('link', name='Open the original page').click()
    page.wait_for_url(re.compile(r'/browse\?url='))
    expect(dialog).to_have_count(0)

    # Read there in the reader again: its own link to the page shows the browser, and closing it
    # goes back to the feed the browser was opened from.
    page.evaluate("browsed('https://example.org/long', 'Long article')")
    page.get_by_role('button', name='Read').click()
    show_menu(page, dialog)
    dialog.get_by_role('link', name='Open the original page').click()
    expect(dialog).to_have_count(0)
    assert re.search(r'/browse\?', page.url), page.url
    page.get_by_role('button', name='Read').click()
    show_menu(page, dialog)
    dialog.get_by_role('button', name='Close reader').click()
    page.wait_for_url(url)
    expect(page.get_by_role('button', name='Source Long article')).to_be_visible()

    choice = page.get_by_role('checkbox', name='Open original pages inside the app')
    page.goto(url + 'settings')
    expect(choice).to_be_checked()
    choice.uncheck()
    page.goto(url)
    expect(original).to_have_attribute('target', '_blank')
    page.goto(url + 'settings')
    expect(choice).not_to_be_checked()
    choice.check()
    page.goto(url)
    expect(original).not_to_have_attribute('target', '_blank')
    page.close()

    # In a browser there is nothing to choose: links open in a new tab.
    plain = browser.new_page(viewport=dict(width=990, height=750))
    plain.goto(url + 'settings')
    expect(plain.get_by_text('Every 30 minutes')).to_be_attached()
    expect(plain.get_by_role('checkbox', name='Open original pages inside the app')).to_have_count(0)
    plain.goto(url)
    expect(plain.get_by_role('link', name='Open the original page: Long article')).to_have_attribute('target', '_blank')
    plain.close()


def check_catalog(page, url):
    """Feeds are recommended by the AI model for what the reader likes, with why, and every feed
    of the directory can be listed and searched."""
    # Without a model, the reader is told where to set one up.
    page.goto(url)
    page.get_by_role('button', name='Browse popular feeds').click()
    ask = page.get_by_role('form', name='Ask the AI')
    expect(ask.get_by_text('Set up an AI model to have feeds recommended:')).to_be_visible()
    expect(ask.get_by_role('link', name='Settings')).to_have_attribute('href', '/settings')

    page.goto(url + 'settings')
    ai = page.get_by_role('region', name='AI model')
    ai.get_by_label('API key').fill('test-key-1234')
    ai.get_by_role('button', name='Save and test').click()
    expect(ai.get_by_role('status')).to_contain_text('Saved.')
    page.goto(url)
    page.get_by_role('button', name='Browse popular feeds').click()
    ask.get_by_label('What do you like to read about?').fill('space and stars')
    ask.get_by_role('button', name='Recommend').click()
    recommended = ask.get_by_role('list', name='Recommended feeds')
    expect(recommended.get_by_role('listitem')).to_have_count(2)
    expect(recommended.get_by_text('First fit for you.')).to_be_visible()
    recommended.get_by_role('checkbox').first.check()
    expect(page.get_by_role('button', name='Subscribe (1)')).to_be_enabled()

    every = page.get_by_role('button', name=re.compile(r'^All feeds \(\d+\)$'))
    popular = int(page.locator('ul.grid').last.get_by_role('listitem').count())
    every.click()
    expect(every).to_have_attribute('aria-pressed', 'true')
    listed = page.locator('ul.grid').last.get_by_role('listitem')
    expect(listed).not_to_have_count(popular)
    page.get_by_label('Search feeds').fill('zzzz no such feed')
    expect(listed).to_have_count(0)

    page.goto(url + 'settings')
    ai.get_by_role('button', name='Remove', exact=True).click()
    expect(ai.get_by_text('No model is set up yet.')).to_be_visible()


def check_words(page, url):
    """A word selected in an article is looked up in Wiktionary or on Google, without turning the page."""
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    counter = dialog.locator('.counter')
    expect(dialog.get_by_text('Paragraph 30.', exact=False)).to_be_attached()
    expect(counter).to_have_text(re.compile(r'^1 / \d+$'))
    looked_up = dialog.get_by_role('region', name='Look up a word')

    # A double click on a word in the middle of the page selects it and offers where to look it up.
    word = word_on_page(page, 'Reading', 0.3, 0.7)
    page.mouse.dblclick(word['x'], word['y'])
    expect(looked_up).to_be_visible()
    expect(looked_up.get_by_text('Reading', exact=True)).to_be_visible()
    wiktionary = looked_up.get_by_role('link', name='Look up in Wiktionary')
    expect(wiktionary).to_have_attribute('href', 'https://en.wiktionary.org/w/index.php?search=Reading&go=Go')
    expect(wiktionary).to_have_attribute('target', '_blank')
    google = looked_up.get_by_role('link', name='Search on Google')
    expect(google).to_have_attribute('href', 'https://www.google.com/search?q=Reading+meaning&hl=en')
    expect(counter).to_have_text(re.compile(r'^1 / '))

    # It can be kept in the list of words, with its sentence and article; pressed again, it is taken off.
    save = looked_up.get_by_role('button', name='Save to my words')
    save.click()
    saved = looked_up.get_by_role('button', name='✓ Saved')
    expect(saved).to_have_attribute('aria-pressed', 'true')
    saved.click()
    expect(save).to_have_attribute('aria-pressed', 'false')
    save.click()
    expect(saved).to_be_visible()

    # Escape puts it away first; the article stays open.
    page.keyboard.press('Escape')
    expect(looked_up).to_have_count(0)
    expect(dialog).to_be_visible()

    # A word held on a touch screen is selected by the browser, which then cancels the touch.
    dialog.locator('article').evaluate('''el => {
      const at = (type) => el.dispatchEvent(new PointerEvent(type, { bubbles: true, button: 0, pointerType: 'touch' }))
      at('pointerdown')
      const text = el.querySelector('p:not(.source)').firstChild
      getSelection().setBaseAndExtent(text, 0, text, 'Paragraph'.length)
      return new Promise((done) => setTimeout(() => done(at('pointercancel')), 100))
    }''')
    expect(looked_up.get_by_text('Paragraph', exact=True)).to_be_visible()
    page.keyboard.press('Escape')
    expect(looked_up).to_have_count(0)

    # A word dragged over near the right edge is looked up too, and the page is not turned.
    word = word_on_page(page, 'words', 0.8, 1)
    page.mouse.move(word['left'] + 1, word['y'])
    page.mouse.down()
    page.mouse.move(word['right'] - 1, word['y'], steps=5)
    page.mouse.up()
    expect(looked_up.get_by_text('words', exact=True)).to_be_visible()
    expect(counter).to_have_text(re.compile(r'^1 / '))

    # A tap beside it puts it away, as a tap beside any menu does, without turning the page.
    tap(page, 0.9)
    expect(looked_up).to_have_count(0)
    expect(counter).to_have_text(re.compile(r'^1 / '))
    tap(page, 0.9)
    expect(counter).to_have_text(re.compile(r'^2 / '))
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)

    # The list of words shows the word in its sentence, with the article it came from.
    page.get_by_role('link', name='My words').click()
    assert page.url == url + 'words'
    card = page.get_by_role('listitem').filter(has=page.get_by_role('heading', name='Reading'))
    expect(card.locator('mark')).to_have_text('Reading')
    expect(card.get_by_text('Reading words.', exact=True)).to_be_visible()
    expect(card.get_by_role('link', name='Long article')).to_have_attribute('href', 'https://example.org/long')
    expect(card).to_contain_text('Source')
    card.get_by_role('button', name='Remove Reading').click()
    expect(page.get_by_text('No words yet.', exact=False)).to_be_visible()


def check_explained(page, url):
    """With an AI model set up in Settings, a word selected is explained, and so is the saved word."""
    page.goto(url + 'settings')
    ai = page.get_by_role('region', name='AI model')
    expect(ai.get_by_text('No model is set up yet.')).to_be_visible()
    ai.get_by_label('API key').fill('test-key-1234')
    ai.get_by_role('button', name='Save and test').click()
    expect(ai.get_by_role('status')).to_have_text('Saved. The model answered a test request, so everything is ready.')
    expect(ai).to_contain_text('gemini/gemini-3.1-flash-lite · key ending in 1234')
    expect(ai.get_by_label('API key')).to_have_value('')

    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    expect(dialog.get_by_text('Paragraph 30.', exact=False)).to_be_attached()
    word = word_on_page(page, 'Reading', 0.3, 0.7)
    page.mouse.dblclick(word['x'], word['y'])
    looked_up = dialog.get_by_role('region', name='Look up a word')
    expect(looked_up.get_by_text('the act of looking at written words')).to_be_visible()
    expect(looked_up.get_by_text('/ˈriːdɪŋ/ · noun')).to_be_visible()
    expect(looked_up.get_by_role('link', name='Look up in Wiktionary')).to_be_visible()
    looked_up.get_by_role('button', name='Save to my words').click()
    expect(looked_up.get_by_role('button', name='✓ Saved')).to_be_visible()
    page.keyboard.press('Escape')

    # However long the explanation and wherever the word is, its card stays on a phone's screen.
    for width, height in ((412, 820), (360, 640), (820, 380)):
        page.set_viewport_size(dict(width=width, height=height))
        # The text is laid out anew, which puts a card away.
        page.wait_for_timeout(600)
        for top, bottom in ((0, 0.35), (0.35, 0.65), (0.65, 1)):
            word = page.evaluate('''([top, bottom]) => {
                const walker = document.createTreeWalker(document.querySelector("dialog article"), NodeFilter.SHOW_TEXT)
                for (let node = walker.nextNode(); node; node = walker.nextNode())
                    for (let at = node.data.indexOf("words"); at >= 0; at = node.data.indexOf("words", at + 1)) {
                        const range = document.createRange()
                        range.setStart(node, at)
                        range.setEnd(node, at + 5)
                        const box = range.getBoundingClientRect()
                        const y = box.top + box.height / 2
                        if (box.left >= 0 && box.right <= innerWidth && y >= innerHeight * top && y < innerHeight * bottom) {
                            getSelection().removeAllRanges()
                            getSelection().addRange(range)
                            return true
                        }
                    }
                return false
            }''', [top, bottom])
            if not word:
                continue
            expect(looked_up.get_by_text('a unit of language')).to_be_attached()
            card, save = looked_up.bounding_box(), looked_up.get_by_role('button', name='Save to my words')
            assert card['y'] >= 0 and card['y'] + card['height'] <= height + 1, (width, height, top, card)
            save.scroll_into_view_if_needed()
            expect(save).to_be_in_viewport(ratio=0.95)
            if height > 500:
                assert card['x'] == 0 and card['width'] == width
                # On an upright phone the button is there without scrolling to it.
                assert save.bounding_box()['y'] + save.bounding_box()['height'] <= card['y'] + card['height']
            looked_up.get_by_role('button', name='Close word lookup').click()
            expect(looked_up).to_have_count(0)
    page.set_viewport_size(dict(width=990, height=750))
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)

    page.get_by_role('link', name='My words').click()
    card = page.get_by_role('listitem').filter(has=page.get_by_role('heading', name='Reading'))
    expect(card.get_by_text('the act of looking at written words')).to_be_visible()

    # Removed again, the model is no longer asked.
    page.get_by_role('link', name='Settings').click()
    ai.get_by_role('button', name='Remove', exact=True).click()
    expect(ai.get_by_text('No model is set up yet.')).to_be_visible()


def android_page(browser, newer=False):
    """A page as the Android app shows it, with a stand-in for the app."""
    page = browser.new_page(viewport=dict(width=412, height=820))
    # Notes when the keys are asked for, offers an update if there is one, and passes requests on to the backend.
    page.add_init_script(f'window.newer = {json.dumps(newer)}')
    page.add_init_script('''
        window.keysTaken = []
        window.updateSteps = []
        const offer = { version: '9.0.0', notes: 'https://github.com/sosmyapp/sos-my-feed/releases/tag/v9.0.0' }
        window.sosNative = { onmessage: null, async postMessage(text) {
            const { id, method, path, body, volumeKeys, update } = JSON.parse(text)
            if (update) {
                window.updateSteps.push(update)
                if (update === 'check') {
                    const found = JSON.stringify({ current: '0.8.1', ...(window.newer ? offer : {}) })
                    setTimeout(() => this.onmessage({ data: JSON.stringify({ id, status: 200, body: found }) }), window.checkTakes ?? 0)
                } else if (update === 'install') window.finish = () => this.onmessage({ data: JSON.stringify({ id, status: 204, body: '' }) })
                return
            }
            if (volumeKeys !== undefined) return void window.keysTaken.push(volumeKeys)
            const answer = await fetch(path, { method, body, headers: { 'Content-Type': 'application/json' } })
            this.onmessage({ data: JSON.stringify({ id, status: answer.status, body: await answer.text() }) })
        } }''')
    return page


def check_volume_keys(browser, url):
    """In the Android app the volume keys turn pages while an article is open."""
    page = android_page(browser)
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    dialog = page.get_by_role('dialog')
    counter = dialog.locator('.counter')
    expect(dialog.get_by_text('Paragraph 30.', exact=False)).to_be_attached()
    assert page.evaluate('keysTaken') == [True]
    page.evaluate('sosTurn(true)')
    expect(counter).to_have_text(re.compile(r'^2 / '))
    page.evaluate('sosTurn(false)')
    expect(counter).to_have_text(re.compile(r'^1 / '))
    # A tap turns pages as before.
    tap(page, 0.9)
    expect(counter).to_have_text(re.compile(r'^2 / '))

    # Turned off in the view settings, the keys are given back, and taken again when turned on.
    if 'shown' not in dialog.locator('.menu-bar').get_attribute('class'):
        tap(page, 0.5)
    dialog.get_by_role('button', name='View settings', exact=True).click()
    toggle = dialog.get_by_role('checkbox', name='Turn pages with volume keys')
    toggle.uncheck()
    page.wait_for_function('() => keysTaken.join() === "true,false"', timeout=5000)
    toggle.check()
    page.wait_for_function('() => keysTaken.join() === "true,false,true"', timeout=5000)
    page.keyboard.press('Escape')
    page.keyboard.press('Escape')
    expect(dialog).to_have_count(0)
    page.wait_for_function('() => keysTaken.join() === "true,false,true,false"', timeout=5000)

    # The sound of a video needs the keys.
    page.route('**://www.youtube*/**', lambda route: route.abort())
    page.get_by_role('button', name='Source Pictures article').click()
    dialog.get_by_role('button', name='Play video').dispatch_event('click')
    page.wait_for_function('() => keysTaken.slice(-2).join() === "true,false"', timeout=5000)
    page.close()


def check_update(browser, url):
    """The Android app offers a newer version when it opens, but not over an article."""
    page = android_page(browser, newer=True)
    page.goto(url)
    offer = page.get_by_role('dialog', name='Version 9.0.0 is available')
    expect(offer).to_be_visible()
    offer.get_by_role('button', name='Download and install').click()
    page.evaluate('sosProgress(42)')
    expect(offer.get_by_role('progressbar')).to_have_attribute('value', '42')
    page.evaluate('finish()')
    expect(offer.get_by_role('status')).to_contain_text('Confirm the installation')
    # Back, as Escape does, puts it off.
    page.evaluate('sosBack()')
    expect(offer).to_have_count(0)

    # Put off, it is found again in Settings, which says so in its card rather than in the dialog,
    # and a download can be stopped.
    page.get_by_role('button', name='Menu', exact=True).click()
    page.get_by_role('link', name='Settings').click()
    card = page.locator('section[aria-labelledby=update]')
    expect(card.get_by_role('heading', name='Version')).to_be_visible()
    expect(card).to_contain_text('You have version 0.8.1.')
    card.get_by_role('button', name='Check for updates').click()
    found = card.get_by_role('status').filter(has_text='Version 9.0.0 is available.')
    expect(found).to_be_visible()
    expect(offer).to_have_count(0)
    found.get_by_role('button', name='Download and install').click()
    page.evaluate('sosProgress(42)')
    expect(card.get_by_role('progressbar')).to_have_attribute('value', '42')
    found.get_by_role('button', name='Cancel').click()
    expect(card.get_by_role('progressbar')).to_have_count(0)
    expect(found.get_by_role('button', name='Download and install')).to_be_visible()
    assert page.evaluate('updateSteps') == ['check', 'install', 'check', 'install', 'cancel']

    # Found while an article is read, it waits until the article is closed.
    page.add_init_script('window.checkTakes = 2500')
    page.goto(url)
    page.get_by_role('button', name='Source Long article').click()
    reader = page.locator('dialog.reader')
    expect(reader).to_be_visible()
    page.wait_for_timeout(3000)
    expect(offer).to_have_count(0)
    page.evaluate('sosBack()')
    expect(reader).to_have_count(0)
    expect(offer).to_be_visible()
    page.close()


def check_menu(page, url):
    """The menu folds behind a button where there is no room, and the bar keeps to one row."""
    page.set_viewport_size(dict(width=360, height=640))
    page.goto(url)
    links = page.locator('#nav-links')
    button = page.get_by_role('button', name='Menu', exact=True)
    expect(button).to_have_attribute('aria-expanded', 'false')
    expect(links).not_to_be_visible()

    # It is closed by choosing a page, by Escape, by a tap beside it, and by the phone's back button.
    button.click()
    links.get_by_role('link', name='My words').click()
    assert page.url == url + 'words'
    expect(links).not_to_be_visible()
    button.click()
    expect(links.get_by_role('link', name='My words')).to_have_attribute('aria-current', 'page')
    page.keyboard.press('Escape')
    expect(links).not_to_be_visible()
    expect(button).to_be_focused()
    button.click()
    page.mouse.click(40, 600)
    expect(links).not_to_be_visible()
    button.click()
    assert page.evaluate('sosBack()') is True
    expect(links).not_to_be_visible()
    assert page.evaluate('sosBack()') is False

    # In every language the bar is one row, on a narrow phone and where the links are in a row.
    saved = page.evaluate("fetch('/api/settings').then(answer => answer.json())")
    put = """settings => fetch('/api/settings', { method: 'PUT', body: JSON.stringify(settings),
        headers: { 'Content-Type': 'application/json' } }).then(answer => answer.status)"""
    for language in ('en', 'ko', 'ja', 'zh-Hans', 'zh-Hant', 'es', 'fr', 'de', 'it', 'pt', 'pl', 'ru', 'uk', 'tr',
                     'vi', 'th', 'id', 'hi', 'bn'):
        assert page.evaluate(put, {**saved, 'language': language}) == 200
        for width in (320, 767, 768):
            page.set_viewport_size(dict(width=width, height=640))
            page.goto(url)
            expect(page.locator('html')).to_have_attribute('lang', language)
            (expect(links).to_be_visible if width >= 768 else expect(links).not_to_be_visible)()
            bar = page.locator('nav.navbar')
            assert bar.bounding_box()['height'] <= 72, (language, width, bar.bounding_box())
            assert bar.evaluate('bar => [...bar.querySelectorAll("*")].every(el => el.getBoundingClientRect().right <= innerWidth)'), (language, width)
            assert bar.evaluate("bar => [...bar.querySelectorAll('a')].every(a => a.getClientRects().length === 0 || a.offsetHeight < 50)"), (language, width)
    assert page.evaluate(put, saved) == 200
    page.set_viewport_size(dict(width=990, height=750))


if __name__ == '__main__':
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='warning'))
    with (
        patch('app.articles.fetch_public', side_effect=fixture_article),
        patch('app.subscriptions.download', side_effect=fixture_feed),
        patch('app.subscriptions.feed_address', side_effect=fixture_feed_address),
        patch('app.other_apps.fetch_public', side_effect=fixture_site),
        patch('app.explanations.complete', side_effect=fixture_model),
        patch('app.llm_settings.complete', side_effect=fixture_model),
        patch('app.recommendations.complete', side_effect=fixture_model),
        sync_playwright() as playwright,
    ):
        subscribe()
        Thread(target=server.run, daemon=True).start()
        address = f'http://127.0.0.1:{port}/'
        try:
            for _ in range(100):
                try:
                    urlopen(address + 'api/health')
                    break
                except OSError:
                    time.sleep(0.1)
            browser = playwright.chromium.launch(channel='chrome')
            page = browser.new_page(viewport=dict(width=990, height=750))
            check_reader(page, address)
            check_media(page, address)
            check_headline_on_a_phone(page, address)
            check_long_link_on_a_phone(browser, address)
            check_pages_line_up_on_a_phone(browser, address)
            check_page_from_no_feed(page, address)
            check_named_feed(page, address)
            check_library(page, address)
            check_shared(page, address)
            check_kept_article(page, address)
            check_reading_place(page, address)
            check_words(page, address)
            check_explained(page, address)
            check_catalog(page, address)
            check_menu(page, address)
            check_volume_keys(browser, address)
            check_update(browser, address)
            check_browser(browser, address)
            check_links_inside(browser, address)
            browser.close()
        finally:
            server.should_exit = True
