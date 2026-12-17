"""Extract the text, pictures, and videos of a public article without running its scripts."""
import re
from html.parser import HTMLParser
from typing import NamedTuple
from urllib.parse import urljoin, urlsplit

from .feeds import UNREADABLE, fetch_public
from .problem import Problem


class State(NamedTuple):
    """What holds inside an element: whether its text is left out, the group it is read into,
    whether it shows a picture or video (whose text, but the caption, is not the article's),
    whether it is inside a link to another page, whether its text is a caption, how many
    figures it is inside, the elements named as standing around the article that it is inside
    (by the order they were opened in), whether it is inside a link to another part of the page,
    and which link it is inside (by the order they were opened in; 0 outside one)."""
    hidden: bool
    group: int
    media: bool = False
    linked: bool = False
    caption: bool = False
    figures: int = 0
    around: tuple[int, ...] = ()
    jump: bool = False
    link: int = 0


# The pictures a page can show; anything else (a script, a page, an SVG) is not passed on.
IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/avif'}
# A picture this wide reads well on a page; of the sizes offered, the next larger one is taken.
READING_WIDTH = 800
# A picture narrower than this is a portrait of the writer, an icon, or a tracking pixel.
SMALLEST_WIDTH = 200
SMALLEST_SIDE = 100
PICTURE_FILE = re.compile(r'\.(jpe?g|png|gif|webp|avif)$', re.I)
# The players kept for the reader, rebuilt from the video's id; YouTube's sets no cookies.
PLAYERS = (
    (re.compile(r'^(?:https?:)?//(?:www\.)?youtube(?:-nocookie)?\.com/embed/([\w-]{6,20})'), 'https://www.youtube-nocookie.com/embed/{}'),
    (re.compile(r'^(?:https?:)?//player\.vimeo\.com/video/(\d+)'), 'https://player.vimeo.com/video/{}'),
)
# The words a page names (in its classes and ids) what stands around an article rather than in
# it, after Mozilla's Readability: advertisements, and the buttons to share the article, links to
# related ones, and comments.
ADVERTS = {'ad', 'ads', 'adv', 'advert', 'adverts', 'advertisement', 'advertisements', 'advertising', 'advt', 'adsense'}
EXTRAS = {'share', 'shares', 'sharing', 'social', 'socials', 'sns', 'related', 'comment', 'comments', 'disqus'}
# The addresses that share a page on a social network or by mail, as its buttons link to them, and
# the one that asks Google to prefer the site.
SHARING = re.compile(
    r'(facebook\.com/sharer|(twitter|x)\.com/(intent|share)|linkedin\.com/share|api\.whatsapp\.com/send|//wa\.me/'
    r'|reddit\.com/submit|pinterest\.[a-z.]+/pin/create|t(elegram)?\.me/share|bsky\.app/intent|threads\.(net|com)/intent'
    r'|[?&]action=share\b|^mailto:\?|google\.[a-z.]+/preferences/source)', re.I)
# What a link to another part of the page says when it lets the reader skip one, as DW and BBC do.
SKIP = re.compile(r'(skip|jump|passer)\b', re.I)
# The text, but links, below which an element standing around an article is left out of it. An
# advertisement's place holds its label, not text: one that holds more is the article's, as a page
# laid out around its advertisements is.
OWN_TEXT = 200
# What labels an advertisement in the languages of the directory, when it stands as a line of its own.
AD_LABELS = {
    'ad', 'ads', 'advertisement', 'advertisements', 'sponsored', 'advertisement - scroll to continue',
    'advertisement - continue reading below', 'story continues below advertisement', 'continua após a publicidade',
    'passer la publicité',
    '광고', '반응형', '広告', '广告', '廣告', 'publicidad', 'anuncio', 'publicité', 'anzeige', 'werbung', 'pubblicità',
    'publicidade', 'anúncio', 'reklama', 'реклама', 'reklam', 'quảng cáo', 'โฆษณา', 'iklan', 'विज्ञापन', 'বিজ্ঞাপন',
}
# The links from which a line is a menu when most of its text is in them, as the line under a
# headline of Hacker News is ("25 points by someone on Feb 22 | past | favorite | 16 comments");
# text that names a few of its sources is not one.
MENU_LINKS = 3
# Words that say an element holds the article.
HOLDS = {'article', 'body', 'column', 'content', 'main'}


# Where an element of a caption is set apart from the text next to it, until the caption is read.
APART = '\x00'


def apart(caption):
    """A caption with a space where an element is set apart (`APART`), but next to punctuation that
    keeps to the word before or after it, or to a space."""
    caption = re.sub(r'\x00+(?=[\s.,;:!?)\]}»”’，。、：；！？）」』]|$)', '', caption)
    caption = re.sub(r'(?<=[\s(\[{«“‘，。、：；！？（「『])\x00+|^\x00+', '', caption)
    return re.sub(r'\x00+', ' ', caption)


def words(name):
    """The words of a class or id, split at dashes, underscores, and capitals."""
    return {word.lower() for word in re.findall(r'[A-Z]*[a-z0-9]+|[A-Z]+', name)}


def around(attrs):
    """What an element stands around an article as, as a name of it says ('advert' or 'extra'),
    unless another of its names says it holds the article (`post-content-wrap has-share-float`);
    None for any other element."""
    named = [words(name) for name in (attrs.get('class', '') + ' ' + attrs.get('id', '')).split()]
    if any(not found.isdisjoint(HOLDS) and found.isdisjoint(ADVERTS | EXTRAS) for found in named):
        return None
    if any(not found.isdisjoint(EXTRAS) for found in named):
        return 'extra'
    if any(not found.isdisjoint(ADVERTS) for found in named):
        return 'advert'
    return None


def left_out(element, total):
    """Whether an element standing around an article is left out of it, by the text it holds:
    little that is not a link, or, but for an advertisement's place, less than half of the text."""
    if element['text'] - element['linked'] < OWN_TEXT:
        return True
    return element['kind'] == 'extra' and element['text'] * 2 < total


def player(src):
    """The address of a YouTube or Vimeo player for an embedded frame; empty for any other frame."""
    for pattern, address in PLAYERS:
        match = pattern.match(src or '')
        if match:
            return address.format(match.group(1))
    return ''


def sizes(srcset):
    """The (width, address) of each candidate of a srcset; the width is the one it is described by,
    or else the one its address asks for (`?width=620`, times `dpr=2`), or else 0."""
    found = []
    for candidate in re.split(r',\s+', (srcset or '').strip()):
        bits = candidate.split()
        if not bits or bits[0].startswith('data:'):
            continue
        described = bits[1][:-1] if len(bits) > 1 and bits[1].endswith('w') else ''
        asked = re.search(r'[?&](?:w|width)=(\d+)', bits[0])
        width = described if described.isdigit() else asked.group(1) if asked else '0'
        ratio = re.search(r'[?&]dpr=(\d+)', bits[0]) if not described else None
        found.append((int(width) * (int(ratio.group(1)) if ratio else 1), bits[0]))
    return found


def picture(attrs, base, sources=()):
    """The address of a picture at a reading size, from the sizes it and its <picture>'s sources
    offer, or else from its (lazily loaded) source; empty for a small picture or an inline image."""
    if any(attrs.get(side, '').isdigit() and int(attrs[side]) < SMALLEST_SIDE for side in ('width', 'height')):
        return ''
    src = ''
    for key in ('data-src', 'data-original', 'data-lazy-src', 'src'):
        if attrs.get(key) and not attrs[key].startswith('data:'):
            src = attrs[key]
            break
    offered = [size for srcset in (attrs.get('data-srcset'), attrs.get('srcset'), *sources) for size in sizes(srcset)]
    # The source's own width, as the <img> says it or its address asks for it; 0 when unknown.
    own = int(attrs['width']) if attrs.get('width', '').isdigit() else (sizes(src)[0][0] if src else 0)
    if src:
        offered.append((own, src))
    known = [size for size in offered if size[0]]
    if known and max(known)[0] < SMALLEST_WIDTH and (own or not src):
        return ''
    wide = [size for size in known if size[0] >= READING_WIDTH]
    if wide:
        src = min(wide)[1]
    elif known and (not src or own and max(known)[0] > own):
        # A source of unknown width is taken as the original; one known to be narrower gives way.
        src = max(known)[1]
    elif not src and offered:
        src = offered[0][1]
    address = urljoin(base, src.strip()) if src else ''
    parts = urlsplit(address)
    if parts.scheme not in ('http', 'https') or parts.path.lower().endswith('.svg'):
        return ''
    return address


class ArticleParser(HTMLParser):
    block_tags = set('article main section div p br hr h2 h3 h4 h5 h6 li blockquote pre'.split())
    ignored = set('head header footer nav aside script style template noscript form button iframe svg h1 video audio'.split())
    news_extras = {'byline', 'metadata', 'eventPromo', 'promoList', 'topicList'}
    # BBC's blocks of a picture or a video: only their captions are read.
    news_media = {'media', 'image'}
    # Text only screen readers are given, such as BBC's "Image caption, ".
    unseen = {'visually-hidden', 'sr-only', 'screen-reader-text'}
    # What a MediaWiki site such as Wikipedia puts in an article but is not its text, by tag and
    # class: the "[edit]" link beside each heading, footnote marks ("[1]"), maintenance notes
    # ("[citation needed]"), the lines above the article ("From Wikipedia, the free encyclopedia",
    # "Not to be confused with …"), and the lists below it (boxes of links to related articles,
    # "Retrieved from …", and the categories). Its `noprint` marks what a printed page leaves out.
    wiki_extras = {('span', 'mw-editsection'), ('sup', 'reference'), ('sup', 'noprint'),
                   ('div', 'noprint'), ('div', 'hatnote'),
                   ('div', 'navbox'), ('div', 'printfooter'), ('div', 'catlinks')}
    headings = set('h2 h3 h4 h5 h6'.split())
    # Elements set inside a word as readily as around one; any other element in a caption, such as
    # the credit of the picture, is set apart from the text next to it.
    phrasing = set('a abbr b bdi bdo code em i mark q s sub sup u'.split())
    # Elements that hold the page or its article, however they are named.
    holders = {'html', 'body', 'main', 'article'}
    void = set('area base br col embed hr img input link meta param source track wbr'.split())

    def __init__(self, base=''):
        super().__init__()
        # The address of the page, against which pictures' addresses are read.
        self.base = base
        # The picture the page gives for sharing; it leads an article that shows none.
        self.page_image = ''
        # The title the page gives for sharing, and the text of its first <title> element.
        self.shared_title = ''
        self.title_parts = []
        self.in_title = False
        self.title_read = False
        # The figures being read: the picture or video each shows, and its caption so far.
        self.figures = []
        # The srcsets of the <picture> being read, for its <img>.
        self.sources = []
        self.stack = []
        self.groups = [[]]
        self.ranks = [0]
        self.state = State(hidden=False, group=0)
        # The elements named as standing around the article, and the text each holds.
        self.elements = []
        self.fragments = []
        # Whether all of the text being collected is in links to other parts of the page.
        self.jumps_only = True
        # The links of the text being collected, and how much of it is in them.
        self.links = set()
        self.linked = 0
        self.link_count = 0

    @property
    def hidden(self):
        return self.state.hidden

    @property
    def group(self):
        return self.state.group

    def flush(self):
        line = ' '.join(''.join(self.fragments).split())
        skip = self.jumps_only and SKIP.match(line)
        menu = len(self.links) >= MENU_LINKS and self.linked * 2 > len(line.replace(' ', ''))
        self.jumps_only = True
        self.links.clear()
        self.linked = 0
        if line and line.lower() not in AD_LABELS and not skip and not menu:
            self.groups[self.group].append({'kind': self.kind(), 'text': line, 'around': self.state.around})
        self.fragments.clear()

    def add(self, block):
        """Puts a picture or video where it stands in the text; the first in a figure takes its caption."""
        self.flush()
        # A picture shown twice (a page's placeholder and the picture itself) is kept once.
        shown = next((b for b in self.groups[self.group] if block['kind'] == 'image' and b.get('src') == block['src']), None)
        if shown is None:
            self.groups[self.group].append({**block, 'around': self.state.around})
            block = self.groups[self.group][-1]
        if self.state.figures and self.figures[-1]['media'] is None:
            self.figures[-1]['media'] = shown or block

    def end_figure(self):
        figure = self.figures.pop()
        caption = ' '.join(apart(''.join(figure['caption'])).split())
        if figure['media'] is not None:
            figure['media']['text'] = caption
        elif caption:
            self.groups[self.group].append({'kind': 'paragraph', 'text': caption, 'around': figure['around']})

    def kind(self):
        """What the text being collected is, by the innermost element that says so."""
        for tag, _ in reversed(self.stack):
            if tag in self.headings:
                return 'heading'
            if tag == 'blockquote':
                return 'quote'
        return 'paragraph'

    def set_apart(self, tag, state):
        """Sets an element inside a caption apart from the text next to it, but for one of phrasing."""
        if state.caption and not state.hidden and tag not in self.phrasing:
            self.figures[-1]['caption'].append(APART)

    def handle_starttag(self, tag, attrs):
        if tag in self.block_tags:
            self.flush()
        self.set_apart(tag, self.state)
        attrs = {name: value or '' for name, value in attrs}
        if tag == 'meta' and attrs.get('property') == 'og:image' and not self.page_image:
            self.page_image = picture({'src': attrs.get('content', '')}, self.base)
        if tag == 'meta' and attrs.get('property') == 'og:title' and not self.shared_title:
            self.shared_title = ' '.join(attrs.get('content', '').split())
        if tag == 'title' and not self.title_read:
            self.in_title = True
        if tag == 'picture':
            self.sources = []
        elif tag == 'source' and (attrs.get('srcset') or attrs.get('data-srcset')):
            self.sources.append(attrs.get('srcset') or attrs.get('data-srcset'))
        if tag == 'img':
            sources, self.sources = self.sources, []
        if tag == 'img' and not self.hidden and not self.state.linked:
            src = picture(attrs, self.base, sources)
            if src:
                self.add({'kind': 'image', 'src': src, 'alt': ' '.join(attrs.get('alt', '').split()), 'text': ''})
        if tag in self.void:
            return
        if not self.hidden:
            if tag == 'iframe' and player(attrs.get('src') or attrs.get('data-src')):
                self.add({'kind': 'video', 'src': player(attrs.get('src') or attrs.get('data-src')), 'text': ''})
            elif tag == 'video' or attrs.get('data-testid', '').startswith('media-player-container'):
                # A video the site plays with its own player: the reader leads to the page.
                self.add({'kind': 'video', 'src': '', 'text': ''})
        self.stack.append((tag, self.state))
        hidden = (self.hidden or tag in self.ignored or 'hidden' in attrs
                  or attrs.get('aria-hidden') == 'true' or attrs.get('data-block') in self.news_extras
                  or not self.unseen.isdisjoint(attrs.get('class', '').split())
                  or any((tag, name) in self.wiki_extras for name in attrs.get('class', '').split())
                  or (tag == 'a' and SHARING.search(attrs.get('href', ''))))
        self.state = self.state._replace(hidden=hidden)
        if self.hidden:
            return
        kind = around(attrs) if tag not in self.holders else None
        if kind:
            # Left out once the page is read, by the text it holds (`left_out`).
            self.elements.append({'kind': kind, 'text': 0, 'linked': 0})
            self.state = self.state._replace(around=(*self.state.around, len(self.elements) - 1))
        if tag == 'a' and attrs.get('href'):
            # A picture in a link to a page is a writer's portrait or a promotion, not the article's.
            self.link_count += 1
            self.state = self.state._replace(linked=not PICTURE_FILE.search(urlsplit(attrs['href']).path),
                                             jump=attrs['href'].startswith('#'), link=self.link_count)
        if tag == 'figure':
            self.flush()
            self.figures.append({'media': None, 'caption': [], 'around': self.state.around})
            self.state = self.state._replace(figures=self.state.figures + 1, media=True)
        elif (attrs.get('data-block') in self.news_media
              # Wikipedia's infobox, a table of facts, is read for its pictures alone.
              or (tag == 'table' and 'infobox' in attrs.get('class', '').split())):
            self.state = self.state._replace(media=True)
        elif tag == 'blockquote':
            # A quotation set in a figure is still read.
            self.state = self.state._replace(media=False)
        elif tag == 'figcaption' and self.state.figures:
            self.flush()
            self.state = self.state._replace(caption=True)
        if attrs.get('itemprop') == 'articleBody' or attrs.get('id') in ('dic_area', 'articleBody'):
            rank = 3
        elif tag == 'article':
            rank = 2
        elif tag == 'main' or attrs.get('role') == 'main':
            rank = 1
        else:
            return
        if rank > self.ranks[self.group]:
            self.flush()
            self.state = self.state._replace(group=len(self.groups))
            self.groups.append([])
            self.ranks.append(rank)

    def handle_endtag(self, tag):
        if tag == 'title' and self.in_title:
            self.in_title, self.title_read = False, True
        if tag in self.void:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            name, state = self.stack[index]
            if name == tag:
                if tag in self.block_tags or state.group != self.group:
                    self.flush()
                while len(self.figures) > state.figures:
                    self.end_figure()
                self.set_apart(tag, state)
                self.state = state
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.hidden:
            return
        if self.state.caption:
            self.figures[-1]['caption'].append(data)
        elif not self.state.media:
            self.fragments.append(data)
            if data.strip() and not self.state.jump:
                self.jumps_only = False
            if data.strip() and self.state.link:
                self.links.add(self.state.link)
                self.linked += len(''.join(data.split()))
        else:
            return
        for element in self.state.around:
            self.elements[element]['text'] += len(data.strip())
            if self.state.linked:
                self.elements[element]['linked'] += len(data.strip())

    @property
    def title(self):
        """The title of the page: the one it gives for sharing, which leaves out the site's name,
        or else its <title>; empty when it has neither."""
        return self.shared_title or ' '.join(''.join(self.title_parts).split())

    def leave_out_around(self, blocks):
        """The blocks of a part of the page without those of the elements standing around the
        article that are left out (`left_out`)."""
        total = sum(len(block['text']) for block in blocks)
        out = {element for block in blocks for element in block['around'] if left_out(self.elements[element], total)}
        return [{key: value for key, value in block.items() if key != 'around'}
                for block in blocks if out.isdisjoint(block['around'])]

    def blocks(self):
        self.flush()
        while self.figures:
            self.end_figure()
        groups = [self.leave_out_around(lines) for lines in self.groups]
        # Pictures and videos do not count toward which part of the page is the article.
        candidates = (i for i, lines in enumerate(groups) if any(line['kind'] not in ('image', 'video') for line in lines))
        best = max(candidates, key=lambda i: (self.ranks[i], sum(len(line['text']) for line in groups[i])),
                   default=None)
        if best is None:
            raise ValueError('No readable content')
        blocks = groups[best]
        if self.page_image and not any(block['kind'] in ('image', 'video') for block in blocks):
            blocks = [{'kind': 'image', 'src': self.page_image, 'alt': '', 'text': ''}, *blocks]
        return blocks


def read_article(url):
    data, address, headers = fetch_public(url)
    if headers.get_content_type() not in ('text/html', 'application/xhtml+xml'):
        raise ValueError('Expected an HTML article')
    charset = headers.get_content_charset()
    if not charset:
        match = re.search(br'<meta\b[^>]*?charset\s*=\s*["\']?([\w.-]+)', data[:4096], re.I)
        charset = match.group(1).decode('ascii') if match else 'utf-8-sig'
    try:
        html = data.decode(charset, errors='replace')
    except LookupError:
        html = data.decode('utf-8', errors='replace')
    parser = ArticleParser(address)
    parser.feed(html)
    parser.close()
    return {'title': parser.title, 'blocks': parser.blocks()}


def article(url):
    try:
        return read_article(url)
    except UNREADABLE as e:
        # The page is gone, is not HTML, or has no text to read; the reader shows the feed's summary.
        raise Problem(502, "Could not read this article.") from e


def image(url):
    """The bytes and type of a picture of an article, read by the backend like the article itself,
    so that the reader's pages load nothing from the sites directly."""
    try:
        data, _, headers = fetch_public(url)
    except UNREADABLE as e:
        raise Problem(502, "Could not read this image.") from e
    if headers.get_content_type() not in IMAGE_TYPES:
        raise Problem(502, "Not an image.")
    return data, headers.get_content_type()
