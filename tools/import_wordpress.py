#!/usr/bin/env python3
"""Import posts (Aktualności) from the federation's WordPress into content/aktualnosci/.

The WordPress REST API is public, so no login is needed. Each post becomes one editable file:
front matter in an HTML comment, then cleaned HTML (no WordPress classes, inline styles or
commented-out blocks). Links to other WordPress posts and pages are rewritten to the new
site's paths ("~/" is the site root; tools/build.py makes it relative).

Only posts from the last 12 months are migrated (older ones stay on the old site);
--od moves the cut-off date.

    python3 tools/import_wordpress.py                  # add posts from the last 12 months not imported yet
    python3 tools/import_wordpress.py --od 2025-01-01  # add posts published on or after a given date
    python3 tools/import_wordpress.py --force          # re-import them (overwrites edits)
    python3 tools/import_wordpress.py --files          # refresh content/pliki.json (status and size of linked files)

Standard library only.
"""
import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / 'content'
POSTS_DIR = CONTENT / 'aktualnosci'
FILES_JSON = CONTENT / 'pliki.json'
WP = 'https://www.mzskf.krakow.pl/wordpress'
UA = {'User-Agent': 'Mozilla/5.0 (site import)'}

# Old WordPress page paths -> new site paths.
PAGE_MAP = {
    '': '',
    'druki': 'druki/',
    'druki/druki': 'druki/kwm/',
    'druki/druki-kwjm-kwj-kwmld': 'druki/kwjm-kwj-kwmld/',
    'druki/druki-ssm': 'druki/ssm/',
    'regulaminy': 'regulaminy/',
    'wyniki': 'wyniki/',
    'statut': 'federacja/statut/',
    'czlonkowie': 'federacja/czlonkowie/',
    'czlonkowie-2': 'federacja/czlonkowie/',
    'wladze': 'federacja/wladze/',
    'wladze-2': 'federacja/wladze/',
    'o-nas': 'federacja/',
    'linki': 'linki/',
    'kontakt': 'kontakt/',
}

FILE_EXT = re.compile(r'\.(pdf|docx?|xlsx?|rtf|odt|ods|zip|pptx?)$', re.I)


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def fetch_posts():
    posts, page = [], 1
    while True:
        try:
            batch = get_json(f'{WP}/wp-json/wp/v2/posts?per_page=100&page={page}')
        except urllib.error.HTTPError as e:
            if e.code == 400:  # past the last page
                break
            raise
        posts += batch
        if len(batch) < 100:
            break
        page += 1
    return posts


def rewrite_href(href, post_slugs):
    """WordPress URL -> new site path ("~/..."); anything else is returned unchanged."""
    m = re.match(r'https?://(?:www\.)?mzskf\.krakow\.pl/wordpress/?(.*)$', href)
    if not m:
        return href
    rest = m.group(1)
    if rest.startswith('wp-content/'):
        return 'https://www.mzskf.krakow.pl/wordpress/' + rest
    path, _, frag = rest.partition('#')
    path = path.split('?')[0].strip('/')
    pm = re.match(r'\d{4}/\d{2}/\d{2}/([^/]+)$', path)
    if pm and pm.group(1) in post_slugs:
        return f'~/aktualnosci/{pm.group(1)}/' + (f'#{frag}' if frag else '')
    if path in PAGE_MAP:
        return '~/' + PAGE_MAP[path] + (f'#{frag}' if frag else '')
    return href


class Cleaner(HTMLParser):
    """Keeps a small set of tags and attributes; unwraps everything else; drops comments."""
    KEEP = {'p', 'br', 'strong', 'em', 'a', 'ul', 'ol', 'li', 'h2', 'h3', 'table', 'thead', 'tbody',
            'tr', 'th', 'td', 'figure', 'figcaption', 'img', 'blockquote', 'hr', 'sup', 'sub'}
    RENAME = {'b': 'strong', 'i': 'em', 'h1': 'h2', 'h4': 'h2', 'h5': 'h3', 'h6': 'h3'}
    ATTRS = {'a': ('href',), 'img': ('src', 'alt', 'width', 'height'), 'td': ('colspan', 'rowspan'),
             'th': ('colspan', 'rowspan')}
    VOID = {'br', 'img', 'hr'}
    BLOCK = {'p', 'ul', 'ol', 'li', 'h2', 'h3', 'table', 'thead', 'tbody', 'tr', 'figure', 'blockquote', 'hr'}
    SKIP = {'script', 'style', 'iframe', 'form', 'noscript'}

    def __init__(self, post_slugs):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.skip, self.post_slugs = [], [], 0, post_slugs

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        orig, tag = tag, self.RENAME.get(tag, tag)
        if tag not in self.KEEP:
            if tag not in self.VOID:
                self.stack.append((orig, None))  # unwrapped: keep its content, drop the tag
            return
        a = dict(attrs)
        parts = []
        for name in self.ATTRS.get(tag, ()):
            if a.get(name):
                val = a[name]
                if tag == 'a' and name == 'href':
                    val = rewrite_href(val.strip(), self.post_slugs)
                parts.append(f' {name}="{html.escape(val, quote=True)}"')
        if tag == 'img':
            parts.append(' loading="lazy"')
        self.out.append(f'<{tag}{"".join(parts)}>')
        if tag not in self.VOID:
            self.stack.append((orig, tag))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.SKIP and self.RENAME.get(tag, tag) not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or self.RENAME.get(tag, tag) in self.VOID:
            return
        # Close up to the matching start tag; a stray end tag is ignored.
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                while len(self.stack) > i:
                    out = self.stack.pop()[1]
                    if out:
                        self.out.append(f'</{out}>' + ('\n' if out in self.BLOCK else ''))
                return

    def close(self):
        super().close()
        while self.stack:
            out = self.stack.pop()[1]
            if out:
                self.out.append(f'</{out}>')

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False).replace('\xa0', '&nbsp;'))

    def handle_comment(self, data):
        pass  # commented-out blocks are hidden on the live site, so they are not imported


def clean_html(raw, post_slugs):
    c = Cleaner(post_slugs)
    c.feed(raw)
    c.close()
    s = ''.join(c.out)
    s = re.sub(r'[ \t]*\n[ \t]*', '\n', s)
    s = re.sub(r'<(p|li|h2|h3|strong|em)>(\s|&nbsp;|<br>)*</\1>', '', s)  # empty elements
    s = re.sub(r'<br>\s*</p>', '</p>', s)
    s = re.sub(r'<p>\s*<br>', '<p>', s)
    s = re.sub(r'(<p>)\s+', r'\1', s)
    s = re.sub(r'\s+(</p>)', r'\1', s)
    s = re.sub(r'</strong>(\s*)<strong>', r'\1', s)  # WordPress splits bold runs
    # Headings used only to make a whole paragraph bold become bold paragraphs.
    s = re.sub(r'<(h2|h3)>(.*?)</\1>',
               lambda m: m.group(0) if len(text_of(m.group(2))) <= 80
               else '<p><strong>' + re.sub(r'</?strong>', '', m.group(2)).strip() + '</strong></p>',
               s, flags=re.S)
    s = re.sub(r'\n{2,}', '\n', s)
    return s.strip() + '\n'


def text_of(fragment):
    t = re.sub(r'<[^>]+>', ' ', fragment)
    t = html.unescape(t).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def make_excerpt(body, limit=170):
    first = ''
    for p in re.findall(r'<p>(.*?)</p>', body, flags=re.S):
        first = text_of(p)
        if len(first) > 25:
            break
    if not first:
        first = text_of(body)
    if len(first) <= limit:
        return first
    cut = first[:limit].rsplit(' ', 1)[0].rstrip(',;:–-')
    return cut + '…'


def write_post(p, post_slugs, force):
    slug = urllib.parse.unquote(p['slug'])
    target = POSTS_DIR / f"{p['date'][:10]}-{slug}.html"
    if target.exists() and not force:
        return False
    body = clean_html(p['content']['rendered'], post_slugs)
    title = text_of(p['title']['rendered'])
    meta = {
        'title': title,
        'slug': slug,
        'date': p['date'][:10],
        'excerpt': make_excerpt(body),
        'source': p['link'],
    }
    head = '\n'.join(f'{k}: {v}' for k, v in meta.items())
    target.write_text(f'<!--\n{head}\n-->\n{body}', encoding='utf-8')
    return True


def refresh_files():
    """HEAD every file linked from content/ and store its status and size in content/pliki.json."""
    urls = set()
    for f in CONTENT.rglob('*.html'):
        urls.update(u for u in re.findall(r'href="(https?://[^"]+)"', f.read_text(encoding='utf-8'))
                    if FILE_EXT.search(u.split('?')[0]))

    def head(u):
        req = urllib.request.Request(urllib.parse.quote(u, safe=':/?&=%#+'), method='HEAD', headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return u, {'status': r.status, 'size': int(r.headers.get('Content-Length') or 0)}
        except urllib.error.HTTPError as e:
            return u, {'status': e.code, 'size': 0}
        except Exception:  # network trouble: leave the link as it is
            return u, {'status': 0, 'size': 0}

    with ThreadPoolExecutor(4) as ex:
        data = dict(sorted(ex.map(head, urls)))
    FILES_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    bad = [u for u, v in data.items() if v['status'] != 200]
    print(f'{len(data)} plików, {len(bad)} niedostępnych')
    for u in bad:
        print(' ', data[u]['status'], u)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--force', action='store_true', help='nadpisz już zaimportowane wpisy')
    ap.add_argument('--files', action='store_true', help='odśwież content/pliki.json')
    ap.add_argument('--from-json', help='zamiast API użyj zapisanej odpowiedzi /wp/v2/posts')
    ap.add_argument('--od', dest='since', metavar='RRRR-MM-DD',
                    help='importuj wpisy opublikowane od tej daty; domyślnie rok wstecz od dziś')
    args = ap.parse_args()

    if args.files:
        refresh_files()
        return
    if args.since:
        since = date.fromisoformat(args.since)
    else:
        today = date.today()
        since = today.replace(year=today.year - 1, day=28 if (today.month, today.day) == (2, 29) else today.day)
    posts = json.load(open(args.from_json, encoding='utf-8')) if args.from_json else fetch_posts()
    recent = [p for p in posts if p['date'][:10] >= since.isoformat()]
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    # Links between migrated posts become internal; links to older posts keep their WordPress address.
    slugs = {urllib.parse.unquote(p['slug']) for p in recent}
    added = sum(write_post(p, slugs, args.force) for p in recent)
    print(f'Wpisy w WordPressie: {len(posts)}, od {since.isoformat()}: {len(recent)}, zaimportowane teraz: {added}')


if __name__ == '__main__':
    sys.exit(main())
