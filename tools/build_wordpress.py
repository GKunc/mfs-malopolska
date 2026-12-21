#!/usr/bin/env python3
"""Build the WordPress version of the site: a block theme (ZIP) and the content to import (WXR).

    python3 tools/build_wordpress.py
    python3 tools/build_wordpress.py --adres https://www.example.pl/wordpress   # WordPress in a subfolder
    python3 tools/build_wordpress.py --bez-plikow                               # documents stay on the old server

Output (in wordpress/):
  mfs-motyw.zip   the theme: wordpress/motyw/ plus css/styles.css, js/main.js and favicon.svg of the static site,
                  file sizes for document links and the block patterns defined below
  mfs-tresc.xml   pages (with parent pages, so the section tabs work), the posts in content/aktualnosci/
                  and the linked documents as attachments; WordPress downloads them during import
                  when "Download and import file attachments" is ticked, and rewrites the links

The pages come from content/strony/*.html, the same sources as the static site (tools/build.py).
Their HTML becomes editor blocks: sections become Group blocks with the same CSS classes, headings,
paragraphs, lists, buttons and FAQ (Details) become their core blocks, and elements with no block of
their own (definition lists, the members search, the animated lanes) become Custom HTML blocks.

Links: "~/druki/kwm/" becomes "/druki/kwm/" (or the --adres URL plus the path). Posts are linked as
/aktualnosci/<slug>/, the permalink structure that Appearance → Konfiguracja MFS sets.

Standard library only.
"""
import argparse
import html
import json
import re
import shutil
import struct
import sys
import zipfile
import zlib
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402  (static site generator: content reading, sections, file sizes)

ROOT = build.ROOT
WP = ROOT / 'wordpress'
THEME_SRC = WP / 'motyw'
THEME_SLUG = 'mfs'
BUILD_DIR = WP / 'build'
# Address the import file says it comes from. The importer's "change URLs that link to the previous site"
# option (ticked by default) rewrites links under it to the new site's address: a placeholder (.invalid is
# reserved) leaves the document links to the old server alone and turns "/druki/kwm/" into the new address.
SOURCE = 'https://mfs-tresc.invalid'
TZ = ZoneInfo('Europe/Warsaw')
TODAY = date.today()

# Page hierarchy and order. Parents come from the path ("druki/kwm/" is a child of "druki/").
MENU_ORDER = ['', 'aktualnosci/', 'druki/', 'regulaminy/', 'wyniki/', 'federacja/', 'kontakt/', 'linki/']
# Tab labels: build.SECTIONS keeps them for the static site; WordPress reads them from the "etykieta_zakladki" field.
TAB_LABELS = {path: label for _, (_, _, tabs) in build.SECTIONS.items() for path, label in tabs}
SECTION_NAMES = {path: name for _, (name, path, tabs) in build.SECTIONS.items() if tabs}

# Lists of documents use the theme's list styles (Lista → Style), so editors can pick them too.
DOC_LIST_STYLES = {'': 'is-style-dokumenty', 'doc-list--green': 'is-style-dokumenty-kwm',
                   'doc-list--blue': 'is-style-dokumenty-kwj', 'doc-list--magenta': 'is-style-dokumenty-ssm',
                   'doc-list--yellow': 'is-style-dokumenty-rodo'}


# ---------- HTML tree ----------

VOID = {'area', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
INLINE = {'a', 'abbr', 'b', 'br', 'cite', 'code', 'em', 'i', 'img', 'mark', 'q', 's', 'small', 'span',
          'strong', 'sub', 'sup', 'time', 'u'}
CONTAINERS = {'div', 'section', 'aside', 'article', 'header', 'footer', 'main'}
# Elements with no core block of their own: kept as they are in a Custom HTML block.
RAW = {'address', 'audio', 'button', 'canvas', 'dl', 'figure', 'form', 'iframe', 'input', 'label', 'nav',
       'object', 'select', 'svg', 'table', 'textarea', 'video'}


class Node:
    def __init__(self, tag, attrs=(), parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, list(attrs), parent, []

    def get(self, name):
        return next((v for k, v in self.attrs if k == name), None)

    @property
    def classes(self):
        return (self.get('class') or '').split()


class TreeBuilder(HTMLParser):
    """HTML to a tree. Entities stay as written (&nbsp;), comments are dropped."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.root = self.cur = Node('#root')

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def _text(self, text):
        kids = self.cur.children
        if kids and isinstance(kids[-1], str):
            kids[-1] += text
        else:
            kids.append(text)

    def handle_data(self, data):
        self._text(data)

    def handle_entityref(self, name):
        self._text(f'&{name};')

    def handle_charref(self, name):
        self._text(f'&#{name};')


def parse(text):
    builder = TreeBuilder()
    builder.feed(text)
    builder.close()
    return builder.root


def attrs_html(attrs):
    return ''.join(f' {k}' if v is None else f' {k}="{html.escape(v)}"' for k, v in attrs)


def outer(node):
    if isinstance(node, str):
        return node
    inner = ''.join(outer(c) for c in node.children)
    if node.tag in VOID:
        return f'<{node.tag}{attrs_html(node.attrs)}>'
    return f'<{node.tag}{attrs_html(node.attrs)}>{inner}</{node.tag}>'


def inline_html(nodes):
    """Inline content of a paragraph, heading or list item, on one line."""
    text = ''.join(outer(n) for n in nodes)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\s*<br>\s*', '<br>', text)
    return text.strip()


def is_inline(node):
    return isinstance(node, str) or node.tag in INLINE


def blank(node):
    return isinstance(node, str) and not node.strip()


def elements(node):
    return [c for c in node.children if not isinstance(c, str)]


# ---------- blocks ----------

def attrs_json(attrs):
    """Block attributes as WordPress serializes them (no "--" or markup inside the HTML comment)."""
    text = json.dumps(attrs, ensure_ascii=False, separators=(',', ':'))
    return (text.replace('--', '\\u002d\\u002d').replace('<', '\\u003c').replace('>', '\\u003e')
            .replace('&', '\\u0026').replace('\\"', '\\u0022'))


def block(name, attrs=None, inner=None):
    opening = f'wp:{name}' + (' ' + attrs_json(attrs) if attrs else '')
    if inner is None:
        return f'<!-- {opening} /-->'
    return f'<!-- {opening} -->\n{inner}\n<!-- /wp:{name} -->'


def class_attr(classes):
    return f' class="{html.escape(" ".join(classes))}"' if classes else ''


def id_attr(node):
    return f' id="{html.escape(node.get("id"))}"' if node.get('id') else ''


def paragraph(inner, classes=(), node=None):
    attrs = {'className': ' '.join(classes)} if classes else None
    anchor = id_attr(node) if node is not None else ''
    return block('paragraph', attrs, f'<p{anchor}{class_attr(classes)}>{inner}</p>')


def heading(node):
    level = int(node.tag[1])
    attrs = {}
    if level != 2:
        attrs['level'] = level
    if node.classes:
        attrs['className'] = ' '.join(node.classes)
    classes = ['wp-block-heading'] + node.classes
    return block('heading', attrs, f'<h{level}{id_attr(node)}{class_attr(classes)}>{inline_html(node.children)}</h{level}>')


def html_block(node):
    return block('html', None, outer(node).strip())


def list_classes(classes):
    """doc-list (+ colour) becomes one of the theme's list styles; other classes stay."""
    if 'doc-list' not in classes:
        return classes
    colour = next((c for c in classes if c.startswith('doc-list--')), '')
    rest = [c for c in classes if c != 'doc-list' and not c.startswith('doc-list--')]
    return [DOC_LIST_STYLES[colour]] + rest


def list_ok(node):
    """A list whose items hold only inline content (and nested lists) can be a List block."""
    for child in node.children:
        if blank(child):
            continue
        if isinstance(child, str) or child.tag != 'li' or set(dict(child.attrs)) - {'class', 'id'}:
            return False
        for c in child.children:
            if not (is_inline(c) or (c.tag in ('ul', 'ol') and list_ok(c))):
                return False
    return True


def list_block(node):
    classes = list_classes(node.classes)
    attrs = {}
    if node.tag == 'ol':
        attrs['ordered'] = True
    if classes:
        attrs['className'] = ' '.join(classes)
    items = []
    for li in elements(node):
        inline = [c for c in li.children if isinstance(c, str) or c.tag not in ('ul', 'ol')]
        nested = ''.join(list_block(c) for c in elements(li) if c.tag in ('ul', 'ol'))
        item_attrs = {'className': ' '.join(li.classes)} if li.classes else None
        items.append(block('list-item', item_attrs,
                           f'<li{id_attr(li)}{class_attr(li.classes)}>{inline_html(inline)}{nested}</li>'))
    tag = node.tag
    return block('list', attrs or None,
                 f'<{tag}{id_attr(node)}{class_attr(["wp-block-list"] + classes)}>' + '\n\n'.join(items) + f'</{tag}>')


def group(inner_blocks, tag='div', classes=(), node=None, full=False):
    attrs = {}
    if tag != 'div':
        attrs['tagName'] = tag
    if full:
        attrs['align'] = 'full'
    if classes:
        attrs['className'] = ' '.join(classes)
    html_classes = ['wp-block-group'] + (['alignfull'] if full else []) + list(classes)
    anchor = id_attr(node) if node is not None else ''
    return block('group', attrs or None, f'<{tag}{anchor}{class_attr(html_classes)}>' + '\n\n'.join(inner_blocks) + f'</{tag}>')


def is_button(node):
    return not isinstance(node, str) and node.tag == 'a' and 'btn' in node.classes


def buttons(links, classes=()):
    items = []
    for a in links:
        extra = ['is-style-outline' if c == 'btn--ghost' else c for c in a.classes if c not in ('btn', 'btn--small')]
        attrs = {'className': ' '.join(extra)} if extra else None
        items.append(block('button', attrs,
                           f'<div{class_attr(["wp-block-button"] + extra)}><a class="wp-block-button__link wp-element-button" '
                           f'href="{html.escape(a.get("href") or "")}">{inline_html(a.children)}</a></div>'))
    attrs = {'className': ' '.join(classes)} if classes else None
    return block('buttons', attrs, f'<div{class_attr(["wp-block-buttons"] + list(classes))}>' + '\n\n'.join(items) + '</div>')


def news_query(options):
    """The {{aktualnosci ...}} placeholder: the latest posts as a Query Loop block."""
    limit = int(options.get('limit', 10))
    level = int(options.get('h', 'h2')[1])
    query = {'perPage': limit, 'pages': 0, 'offset': 0, 'postType': 'post', 'order': 'desc', 'orderBy': 'date',
             'author': '', 'search': '', 'exclude': [], 'sticky': '', 'inherit': False}
    title = block('post-title', {'level': level, 'isLink': True} if level != 2 else {'isLink': True})
    template = block('post-template', {'className': 'news'},
                     block('post-date', {'format': 'j F Y', 'className': 'news-date'}) + '\n\n'
                     + group([title, block('post-excerpt', {'excerptLength': 55})], classes=['news-body']))
    return block('query', {'queryId': 1, 'query': query}, '<div class="wp-block-query">' + template + '</div>')


class Converter:
    def __init__(self, top_full):
        self.top_full = top_full  # pages: top-level sections span the full width

    def children(self, node, depth):
        out, run = [], []

        def flush():
            if any(not blank(x) for x in run):
                out.extend(self.inline_run(run))
            run.clear()

        for child in node.children:
            if is_inline(child):
                run.append(child)
            else:
                flush()
                out.extend(self.element(child, depth))
        flush()
        return out

    def inline_run(self, run):
        items = [x for x in run if not blank(x)]
        text = ''.join(x for x in items if isinstance(x, str))
        placeholder = re.fullmatch(r'\s*\{\{aktualnosci([^}]*)\}\}\s*', text) if len(items) == 1 else None
        if placeholder:
            return [news_query(dict(re.findall(r'(\w+)=(\w+)', placeholder.group(1))))]
        if all(is_button(x) for x in items):
            return [buttons(items)]
        if len(items) == 1 and not isinstance(items[0], str) and items[0].tag == 'span' and items[0].classes:
            return [paragraph(inline_html(items[0].children), items[0].classes)]
        return [paragraph(inline_html(run))]

    def element(self, node, depth):
        tag = node.tag
        names = set(dict(node.attrs))
        if tag in ('script', 'style', 'template'):
            return []  # JSON-LD of the home page: the theme adds the organisation data
        if tag in RAW:
            return [html_block(node)]
        if tag in CONTAINERS:
            # aria-label(ledby) has no place in a Group block; other attributes (hidden, role, aria-hidden) keep the HTML.
            if names - {'class', 'id', 'aria-label', 'aria-labelledby'}:
                return [html_block(node)]
            kids = [c for c in node.children if not blank(c)]
            if kids and all(is_button(c) for c in kids):
                return [buttons(kids, node.classes)]
            inner = self.children(node, depth + 1)
            if inner and all(b.startswith('<!-- wp:html') for b in inner):
                return [html_block(node)]
            return [group(inner, tag, node.classes, node, full=self.top_full and depth == 0)]
        # Lists lose aria-label like groups do; any other attribute keeps the HTML as it is.
        if names - {'class', 'id'} - ({'aria-label', 'aria-labelledby'} if tag in ('ul', 'ol') else set()):
            return [html_block(node)]
        if tag == 'p':
            if not all(is_inline(c) for c in node.children):
                return [html_block(node)]
            return [paragraph(inline_html(node.children), node.classes, node)]
        if re.fullmatch(r'h[1-6]', tag):
            return [heading(node)]
        if tag in ('ul', 'ol'):
            if list_ok(node):
                return [list_block(node)]
            # Cards (programmes, timeline, results): the list becomes a group of groups.
            cards = [group(self.children(li, depth + 2), 'div', li.classes, li) for li in elements(node) if li.tag == 'li']
            return [group(cards, 'div', node.classes, node, full=self.top_full and depth == 0)]
        if tag == 'details':
            summary = next((c for c in elements(node) if c.tag == 'summary'), None)
            rest = Node('#rest')
            rest.children = [c for c in node.children if c is not summary]
            inner = '\n\n'.join(self.children(rest, depth + 1))
            title = inline_html(summary.children) if summary else ''
            return [block('details', None, f'<details class="wp-block-details"><summary>{title}</summary>{inner}</details>')]
        if tag == 'hr':
            return [block('separator', None, '<hr class="wp-block-separator has-alpha-channel-opacity"/>')]
        if tag == 'blockquote':
            return [block('quote', None, '<blockquote class="wp-block-quote">' + '\n\n'.join(self.children(node, depth + 1)) + '</blockquote>')]
        return [html_block(node)]

    def convert(self, text):
        return '\n\n'.join(self.children(parse(text), 0))


# ---------- content ----------

def resolve(text, base):
    """~/path → the site address + path (root-relative by default)."""
    return re.sub(r'(href|src)="~/([^"]*)"', lambda m: f'{m.group(1)}="{base}{m.group(2)}"', text)


def page_slug(path):
    return path.rstrip('/').split('/')[-1] if path else 'strona-glowna'


def load_pages(base):
    pages = []
    for f in sorted((build.CONTENT / 'strony').glob('*.html')):
        meta, body = build.read(f)
        path = meta.get('path', '')
        if path == 'aktualnosci/':
            body = ''  # the posts page: the theme lists the posts
        content = Converter(top_full=True).convert(resolve(body, base))
        pages.append({'path': path, 'meta': meta, 'content': content})
    order = {p: i for i, p in enumerate(MENU_ORDER)}
    ids = {}
    for i, page in enumerate(sorted(pages, key=lambda p: (p['path'].count('/'), order.get(p['path'], 99), p['path']))):
        page['id'] = 1001 + i
        ids[page['path']] = page['id']
    for page in pages:
        path = page['path']
        parent = path.rstrip('/').rsplit('/', 1)[0] + '/' if path.count('/') > 1 else None
        page['parent'] = ids.get(parent, 0)
        siblings = [t for t, _ in next((tabs for _, (_, sp, tabs) in build.SECTIONS.items() if sp == parent), [])] if parent else []
        page['order'] = siblings.index(path) if path in siblings else order.get(path, 50)
    return sorted(pages, key=lambda p: p['id'])


def load_posts(base):
    posts = build.load_posts()
    for i, post in enumerate(sorted(posts, key=lambda p: (p['day'], p['slug']))):
        post['id'] = 2001 + i
        post['content'] = Converter(top_full=False).convert(resolve(post['body'], base))
    return sorted(posts, key=lambda p: p['id'])


FILE_LINK = re.compile(r'<a\b[^>]*\bhref="(https?://[^"]+)"[^>]*>(.*?)</a>', re.S)


def attachments(pages, posts):
    """Documents linked from the content (first use: page or post that becomes the file's parent)."""
    found = {}
    for item in pages + posts:
        for url, text in FILE_LINK.findall(item['content']):
            bare = url.split('#')[0].split('?')[0]
            if not build.FILE_EXT.search(bare) or url in found:
                continue
            if build.FILES.get(url, {}).get('status') not in (None, 200):
                continue  # gone from the old server
            title = html.unescape(re.sub(r'<[^>]+>', '', text)).replace('\xa0', ' ').strip()
            found[url] = {'url': url, 'title': title or Path(bare).name, 'parent': item['id']}
    # The same link text on many files (the results archive): the file name tells them apart in the Media Library.
    # The importer skips an item whose title and date match one it already has, so every title must differ.
    titles = [f['title'] for f in found.values()]
    for f in found.values():
        if titles.count(f['title']) > 1:
            f['title'] += f' ({Path(f["url"]).name})'
    titles = [f['title'] for f in found.values()]
    for f in found.values():
        if titles.count(f['title']) > 1:  # the same file name in two folders
            f['title'] = f['title'][:-1] + f', {Path(f["url"]).parent.name})'
    return [dict(v, id=3001 + i) for i, v in enumerate(found.values())]


# ---------- WXR ----------

def cdata(text):
    return '<![CDATA[' + str(text).replace(']]>', ']]]]><![CDATA[>') + ']]>'


def wp_dates(day, hour=12):
    local = datetime(day.year, day.month, day.day, hour, 0, tzinfo=TZ)
    utc = local.astimezone(ZoneInfo('UTC'))
    return (local.strftime('%Y-%m-%d %H:%M:%S'), utc.strftime('%Y-%m-%d %H:%M:%S'),
            local.strftime('%a, %d %b %Y %H:%M:%S %z'))


def item(post_id, title, slug, content, excerpt, day, post_type, status='publish', parent=0, order=0,
         link='', meta=(), extra=''):
    local, gmt, pub = wp_dates(day)
    metas = ''.join(f'\n\t\t<wp:postmeta>\n\t\t\t<wp:meta_key>{cdata(k)}</wp:meta_key>\n\t\t\t<wp:meta_value>{cdata(v)}</wp:meta_value>\n\t\t</wp:postmeta>'
                    for k, v in meta)
    return f'''
	<item>
		<title>{cdata(title)}</title>
		<link>{html.escape(link)}</link>
		<pubDate>{pub}</pubDate>
		<dc:creator>{cdata('mfs')}</dc:creator>
		<guid isPermaLink="false">{html.escape(extra or f'{SOURCE}/?p={post_id}')}</guid>
		<description></description>
		<content:encoded>{cdata(content)}</content:encoded>
		<excerpt:encoded>{cdata(excerpt)}</excerpt:encoded>
		<wp:post_id>{post_id}</wp:post_id>
		<wp:post_date>{cdata(local)}</wp:post_date>
		<wp:post_date_gmt>{cdata(gmt)}</wp:post_date_gmt>
		<wp:post_modified>{cdata(local)}</wp:post_modified>
		<wp:post_modified_gmt>{cdata(gmt)}</wp:post_modified_gmt>
		<wp:comment_status>{cdata('closed')}</wp:comment_status>
		<wp:ping_status>{cdata('closed')}</wp:ping_status>
		<wp:post_name>{cdata(slug)}</wp:post_name>
		<wp:status>{cdata(status)}</wp:status>
		<wp:post_parent>{parent}</wp:post_parent>
		<wp:menu_order>{order}</wp:menu_order>
		<wp:post_type>{cdata(post_type)}</wp:post_type>
		<wp:post_password>{cdata('')}</wp:post_password>
		<wp:is_sticky>0</wp:is_sticky>{metas}
	</item>'''


def wxr(pages, posts, files, base):
    out = []
    for page in pages:
        meta = page['meta']
        title = html.unescape(re.sub(r'<[^>]+>', '', meta['title'])).replace('\xa0', ' ')
        fields = [('opis', html.unescape(meta.get('description', '')))]
        if page['path'] in TAB_LABELS:
            fields.append(('etykieta_zakladki', TAB_LABELS[page['path']]))
        if page['path'] in SECTION_NAMES:
            fields.append(('etykieta_dzialu', SECTION_NAMES[page['path']]))
        out.append(item(page['id'], title, page_slug(page['path']), page['content'], html.unescape(meta.get('lead', '')), TODAY,
                        'page', parent=page['parent'], order=page['order'], link=base + page['path'],
                        meta=[f for f in fields if f[1]], extra=f'{SOURCE}/?page_id={page["id"]}'))
    for post in posts:
        body = item(post['id'], post['title'], post['slug'], post['content'], post['excerpt'], post['day'], 'post',
                    link=f'{base}aktualnosci/{post["slug"]}/')
        out.append(body.replace('\t\t<wp:is_sticky>0</wp:is_sticky>',
                                '\t\t<wp:is_sticky>0</wp:is_sticky>\n\t\t<category domain="category" nicename="komunikaty"><![CDATA[Komunikaty]]></category>'))
    for f in files:
        name = Path(f['url'].split('?')[0]).stem.lower()
        slug = re.sub(r'[^a-z0-9]+', '-', name).strip('-')
        body = item(f['id'], f['title'], slug, '', '', TODAY, 'attachment', status='inherit', parent=f['parent'],
                    link=f['url'], extra=f['url'])
        out.append(body.replace('\n\t</item>', f'\n\t\t<wp:attachment_url>{cdata(f["url"])}</wp:attachment_url>\n\t</item>'))
    return f'''<?xml version="1.0" encoding="UTF-8" ?>
<!-- Treść strony Małopolskiej Federacji Sportu do importu w WordPressie: Narzędzia → Import → WordPress.
     Wygenerowane przez tools/build_wordpress.py z plików content/; nie edytuj ręcznie. -->
<rss version="2.0"
	xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/"
	xmlns:content="http://purl.org/rss/1.0/modules/content/"
	xmlns:wfw="http://wellformedweb.org/CommentAPI/"
	xmlns:dc="http://purl.org/dc/elements/1.1/"
	xmlns:wp="http://wordpress.org/export/1.2/">
<channel>
	<title>Małopolska Federacja Sportu</title>
	<link>{SOURCE}</link>
	<description>Szkolenie i współzawodnictwo sportowe młodzieży w Małopolsce</description>
	<pubDate>{wp_dates(TODAY)[2]}</pubDate>
	<language>pl-PL</language>
	<wp:wxr_version>1.2</wp:wxr_version>
	<wp:base_site_url>{SOURCE}</wp:base_site_url>
	<wp:base_blog_url>{SOURCE}</wp:base_blog_url>
	<wp:author>
		<wp:author_id>1</wp:author_id>
		<wp:author_login>{cdata('mfs')}</wp:author_login>
		<wp:author_email>{cdata('')}</wp:author_email>
		<wp:author_display_name>{cdata('Małopolska Federacja Sportu')}</wp:author_display_name>
		<wp:author_first_name>{cdata('')}</wp:author_first_name>
		<wp:author_last_name>{cdata('')}</wp:author_last_name>
	</wp:author>
	<wp:category>
		<wp:term_id>2</wp:term_id>
		<wp:category_nicename>{cdata('komunikaty')}</wp:category_nicename>
		<wp:category_parent>{cdata('')}</wp:category_parent>
		<wp:cat_name>{cdata('Komunikaty')}</wp:cat_name>
	</wp:category>
	<generator>tools/build_wordpress.py</generator>
{''.join(out)}
</channel>
</rss>
'''


# ---------- theme ----------

PATTERNS = [
    ('sekcja-dokumentow', 'Sekcja z dokumentami', 'Nagłówek z opisem po lewej i lista dokumentów po prawej, jak na stronach Druki.', '''
<div class="block block--tight"><div class="wrap docs-page">
<section class="doc-section">
  <div class="doc-section-head"><h2>Nazwa grupy dokumentów</h2><p>Kiedy i do czego są potrzebne te dokumenty.</p></div>
  <ul class="doc-list"><li><a href="#">Nazwa dokumentu – zaznacz tekst i wstaw link do pliku z Biblioteki mediów</a></li><li><a href="#">Kolejny dokument</a></li></ul>
</section>
</div></div>'''),
    ('dokument-wyrozniony', 'Wyróżniony dokument', 'Ciemny pas z opisem i przyciskiem do pobrania, np. zasady na dany rok.', '''
<div class="block block--tight"><div class="wrap docs-page">
<section class="feature-doc">
  <div><p class="program-code">Przeczytaj przed zaplanowaniem akcji</p><h2>Tytuł dokumentu</h2><p>Krótki opis: czego dotyczy i od kiedy obowiązuje.</p></div>
  <a class="btn" href="#">Pobierz dokument</a>
</section>
</div></div>'''),
    ('karty-programow', 'Karty programów', 'Trzy karty z kolorowym paskiem: KWM, KWJm/KWJ/KWMłd i SSM.', '''
<div class="block"><div class="wrap">
<ul class="programs">
  <li class="program program--green"><p class="program-code">KWM</p><h3>Kadra wojewódzka młodzików</h3><p>Opis programu.</p><a href="#">Druki KWM</a></li>
  <li class="program program--blue"><p class="program-code">KWJm, KWJ, KWMłd</p><h3>Kadry juniorów i młodzieżowców</h3><p>Opis programu.</p><a href="#">Druki KWJm, KWJ i KWMłd</a></li>
  <li class="program program--magenta"><p class="program-code">SSM</p><h3>System sportu młodzieżowego</h3><p>Opis programu.</p><a href="#">Druki SSM</a></li>
</ul>
</div></div>'''),
    ('nota-dofinansowanie', 'Informacja o dofinansowaniu', 'Wymagana informacja o źródle dofinansowania, nad listą druków.', '''
<div class="block block--tight"><div class="wrap docs-page">
<div class="funding-note"><p>Program dofinansowano ze środków Funduszu Rozwoju Kultury Fizycznej, których dysponentem jest Minister Sportu i&nbsp;Turystyki.</p><p>Projekt zrealizowano przy wsparciu finansowym Województwa Małopolskiego.</p></div>
</div></div>'''),
]


def pattern_php(slug, title, description, source):
    markup = Converter(top_full=True).convert(source)
    return (f'<?php\n/**\n * Title: {title}\n * Slug: {THEME_SLUG}/{slug}\n * Categories: mfs\n'
            f' * Description: {description}\n * Viewport Width: 1280\n */\n?>\n{markup}\n')


def png(width, height, pixel):
    """A small PNG writer (RGB) for the theme screenshot."""
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            rows.extend(pixel(x, y))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(rows), 9)) + chunk(b'IEND', b''))


def screenshot():
    """1200×900: the logo's four slanted bars on navy with the brand stripe, like the site header."""
    navy, colours = (21, 35, 59), [(138, 192, 42), (255, 199, 0), (46, 192, 240), (230, 0, 126)]
    w, h = 1200, 900

    def pixel(x, y):
        if y >= h - 40:
            return colours[min(3, x * 4 // w)]
        if 250 <= y < 650:
            shift = (650 - y) * 0.29  # slant of the logo bars
            for i, colour in enumerate(colours):
                left = 380 + i * 120 + shift
                if left <= x < left + 70:
                    return colour
        return navy
    return png(w, h, pixel)


def build_theme(files):
    target = BUILD_DIR / THEME_SLUG
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(THEME_SRC, target)
    shutil.copy(ROOT / 'css' / 'styles.css', target / 'assets' / 'css' / 'styles.css')
    shutil.copy(ROOT / 'js' / 'main.js', target / 'assets' / 'js' / 'main.js')
    shutil.copy(ROOT / 'favicon.svg', target / 'assets' / 'favicon.svg')
    sizes = {url: v['size'] for url, v in build.FILES.items() if v.get('status') == 200 and v.get('size')}
    (target / 'assets' / 'pliki.json').write_text(json.dumps(sizes, indent=1, sort_keys=True), encoding='utf-8')
    (target / 'patterns').mkdir(exist_ok=True)
    for slug, title, description, source in PATTERNS:
        (target / 'patterns' / f'{slug}.php').write_text(pattern_php(slug, title, description, source), encoding='utf-8')
    (target / 'screenshot.png').write_bytes(screenshot())
    archive = WP / 'mfs-motyw.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(target.rglob('*')):
            if f.is_file() and f.name != '.DS_Store':
                z.write(f, Path(THEME_SLUG) / f.relative_to(target))
    return archive


def main():
    parser = argparse.ArgumentParser(description='Motyw WordPress i plik importu treści strony MFS.')
    parser.add_argument('--adres', default='', help='adres strony WordPress, gdy nie stoi w głównym katalogu domeny')
    parser.add_argument('--bez-plikow', action='store_true', help='bez dokumentów jako załączników (zostają na starym serwerze)')
    args = parser.parse_args()
    base = (args.adres.rstrip('/') + '/') if args.adres else '/'

    pages, posts = load_pages(base), load_posts(base)
    files = [] if args.bez_plikow else attachments(pages, posts)
    (WP / 'mfs-tresc.xml').write_text(wxr(pages, posts, files, base), encoding='utf-8')
    archive = build_theme(files)
    raw = sum(p['content'].count('<!-- wp:html') for p in pages)
    print(f'Gotowe: {archive.relative_to(ROOT)} i wordpress/mfs-tresc.xml: {len(pages)} stron, {len(posts)} wpisów, '
          f'{len(files)} dokumentów do pobrania przy imporcie, {raw} bloków „Własny HTML”.')


if __name__ == '__main__':
    main()
