#!/usr/bin/env python3
"""Build the federation's site (theme 1, "Bieżnie") from content/ into static pages.

    python3 tools/build.py

Sources:
  content/strony/*.html       one file per page: front matter in an HTML comment, then the page's content
  content/aktualnosci/*.html  one file per post (tools/import_wordpress.py writes them)
  content/pliki.json          status and size of linked files (tools/import_wordpress.py --files)

Output: index.html and the folders aktualnosci/, druki/, regulaminy/, wyniki/, federacja/, kontakt/, linki/.
They are generated: edit content/ and run the build again instead of editing them.

In content, "~/" at the start of a link means the site root; the build makes every link relative,
so the site works from any folder (e.g. GitHub Pages) and from a local server.
Links to documents (PDF, DOCX, XLSX...) get their type and size; links to files that no longer
exist on the server are shown as "plik niedostępny". A file copied to pliki/ (same path as after
wp-content/uploads/ on the old site) is linked locally instead of from the old site.

Standard library only.
"""
import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / 'content'
SITE = 'Małopolska Federacja Sportu'
# Keep the draft out of search engines until it replaces the official site; set to False before going live.
NOINDEX = True

NAV = [('aktualnosci', 'Aktualności'), ('druki', 'Druki'), ('regulaminy', 'Regulaminy'),
       ('wyniki', 'Wyniki'), ('federacja', 'Federacja')]
# Section: (name, path, tabs). Tabs are the sub-pages shown as a tab bar under the page title.
SECTIONS = {
    'aktualnosci': ('Aktualności', 'aktualnosci/', []),
    'druki': ('Druki', 'druki/', [
        ('druki/', 'Zasady i dofinansowanie'), ('druki/kwm/', 'KWM'),
        ('druki/kwjm-kwj-kwmld/', 'KWJm, KWJ, KWMłd'), ('druki/ssm/', 'SSM'), ('druki/rodo/', 'RODO')]),
    'regulaminy': ('Regulaminy', 'regulaminy/', []),
    'wyniki': ('Wyniki', 'wyniki/', []),
    'federacja': ('Federacja', 'federacja/', [
        ('federacja/', 'O federacji'), ('federacja/statut/', 'Statut'),
        ('federacja/czlonkowie/', 'Członkowie'), ('federacja/wladze/', 'Władze')]),
    'kontakt': ('Kontakt', 'kontakt/', []),
    'linki': ('Przydatne linki', 'linki/', []),
}
GENERATED_DIRS = ['aktualnosci', 'druki', 'regulaminy', 'wyniki', 'federacja', 'kontakt', 'linki']
MONTHS = ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia',
          'września', 'października', 'listopada', 'grudnia']
FILE_EXT = re.compile(r'\.(pdf|docx?|xlsx?|rtf|odt|ods|zip|pptx?)$', re.I)
UPLOADS = 'https://www.mzskf.krakow.pl/wordpress/wp-content/uploads/'

esc = html.escape


# ---------- reading content ----------

def read(path):
    text = path.read_text(encoding='utf-8')
    m = re.match(r'<!--\n(.*?)\n-->\n?', text, re.S)
    if not m:
        sys.exit(f'{path}: brak nagłówka z tytułem (<!-- title: ... -->)')
    meta = {}
    for line in m.group(1).splitlines():
        key, sep, value = line.partition(':')
        if sep:
            meta[key.strip()] = value.strip()
    return meta, text[m.end():]


def load_posts():
    posts = []
    for f in sorted((CONTENT / 'aktualnosci').glob('*.html')):
        meta, body = read(f)
        meta['body'] = body
        meta['day'] = date.fromisoformat(meta['date'])
        posts.append(meta)
    posts.sort(key=lambda p: (p['day'], p['slug']), reverse=True)
    return posts


FILES = {}
if (CONTENT / 'pliki.json').exists():
    FILES = json.loads((CONTENT / 'pliki.json').read_text(encoding='utf-8'))


# ---------- helpers ----------

def rel_root(path):
    return '../' * path.count('/')


def link(root, target):
    return (root + target) or './'


def long_date(d):
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def file_size(n):
    if n < 1024 * 1024:
        return f'{max(1, round(n / 1024))} kB'
    return f'{n / 1024 / 1024:.1f} MB'.replace('.', ',')


def local_copy(url):
    """Path under pliki/ if the document was copied into the site, else None."""
    if not url.startswith(UPLOADS):
        return None
    rel = 'pliki/' + url[len(UPLOADS):]
    return rel if (ROOT / rel).is_file() else None


def decorate_files(text, root):
    """Adds type and size to document links; marks links to missing files."""
    def repl(m):
        url, attrs, inner = m.group(1), m.group(2), m.group(3)
        bare = url.split('#')[0].split('?')[0]
        ext = FILE_EXT.search(bare)
        if not ext or 'class="filetype"' in inner:
            return m.group(0)
        label = ext.group(1).upper()
        local = local_copy(url)
        info = FILES.get(url, {})
        if local:
            url, size = root + local, (ROOT / local).stat().st_size
        elif info.get('status') not in (None, 0, 200):
            return (f'<span class="file-missing">{inner} '
                    f'<span class="filetype">plik niedostępny</span></span>')
        else:
            size = info.get('size', 0)
        if size:
            label += f' · {file_size(size)}'
        return f'<a href="{url}"{attrs}>{inner} <span class="filetype">{label}</span></a>'
    return re.sub(r'<a href="([^"]+)"([^>]*)>(.*?)</a>', repl, text, flags=re.S)


def resolve_links(text, root):
    return re.sub(r'(href|src)="~/([^"]*)"', lambda m: f'{m.group(1)}="{link(root, m.group(2))}"', text)


# ---------- page parts ----------

def head(title, description, root):
    robots = '\n  <meta name="robots" content="noindex, nofollow">' if NOINDEX else ''
    return f'''<!DOCTYPE html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <!-- Before the stylesheet: applies the saved light/dark choice and marks JS as on, so nothing flashes or shifts. -->
  <script>(function(d){{d.classList.add('js');try{{var t=localStorage.getItem('theme');if(t==='light'||t==='dark')d.setAttribute('data-theme',t)}}catch(e){{}}}})(document.documentElement)</script>
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">{robots}
  <meta name="theme-color" content="#15233b">
  <link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{SITE}">
  <meta property="og:locale" content="pl_PL">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..100,400..900&amp;display=swap">
  <link rel="stylesheet" href="{root}css/styles.css">
</head>
<body>
  <a class="skip-link" href="#main">Przejdź do treści</a>
'''


def header(root, section, path):
    items = []
    for key, label in NAV:
        target = SECTIONS[key][1]
        attrs = ' aria-current="page"' if path == target else ''
        if section == key:
            attrs += ' class="is-active"'
        items.append(f'        <a href="{link(root, target)}"{attrs}>{label}</a>')
    kontakt = ' aria-current="page"' if path == 'kontakt/' else ''
    items.append(f'        <a class="btn btn--small" href="{link(root, "kontakt/")}"{kontakt}>Kontakt</a>')
    home_current = ' aria-current="page"' if path == '' else ''
    nav = '\n'.join(items)
    return f'''
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="{link(root, '')}"{home_current} aria-label="{SITE} – strona główna">
        <svg class="brand-mark" viewBox="0 0 46 40" width="46" height="40" aria-hidden="true">
          <path d="M4 34 12 6h5L9 34z" fill="#8ac02a"/>
          <path d="M13 34 21 6h5l-8 28z" fill="#ffc700"/>
          <path d="M22 34 30 6h5l-8 28z" fill="#2ec0f0"/>
          <path d="M31 34 39 6h5l-8 28z" fill="#e6007e"/>
        </svg>
        <span class="brand-name"><span>Małopolska</span> <span>Federacja Sportu</span></span>
      </a>
      <nav id="site-nav" aria-label="Główna">
{nav}
      </nav>
      <div class="header-actions">
        <button type="button" class="icon-btn theme-toggle" aria-label="Tryb ciemny" aria-pressed="false">
          <svg class="icon-moon" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>
          <svg class="icon-sun" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></g></svg>
        </button>
        <button type="button" class="icon-btn menu-toggle" aria-label="Menu" aria-expanded="false" aria-controls="site-nav">
          <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
        </button>
      </div>
    </div>
  </header>
'''


def page_head(meta, root, section, path, extra=''):
    crumbs = [f'<li><a href="{link(root, "")}">Strona główna</a></li>']
    if section and SECTIONS[section][1] != path:
        name, target, _ = SECTIONS[section]
        crumbs.append(f'<li><a href="{link(root, target)}">{name}</a></li>')
    lead = f'\n      <p class="lead">{meta["lead"]}</p>' if meta.get('lead') else ''
    tabs = ''
    if section and SECTIONS[section][2]:
        name = SECTIONS[section][0]
        current = ' aria-current="page"'
        items = '\n'.join(
            f'          <li><a href="{link(root, t)}"{current if t == path else ""}>{label}</a></li>'
            for t, label in SECTIONS[section][2])
        tabs = f'''
    <nav class="tabs" aria-label="{name}: zakładki">
      <ul class="wrap">
{items}
      </ul>
    </nav>'''
    return f'''
    <header class="page-head">
      <div class="wrap">
        <nav class="crumbs" aria-label="Jesteś tutaj"><ol>{''.join(crumbs)}</ol></nav>
        <h1>{meta["title"]}</h1>{lead}{extra}
      </div>
      <div class="page-stripe" aria-hidden="true"></div>{tabs}
    </header>
'''


def footer(root):
    pages = [('aktualnosci/', 'Aktualności'), ('druki/', 'Druki'), ('druki/rodo/', 'RODO'),
             ('regulaminy/', 'Regulaminy'), ('wyniki/', 'Wyniki'), ('federacja/', 'Federacja'),
             ('kontakt/', 'Kontakt'), ('linki/', 'Przydatne linki')]
    page_links = '\n'.join(f'          <li><a href="{link(root, t)}">{label}</a></li>' for t, label in pages)
    return f'''
  <footer class="site-footer">
    <div class="stripe" aria-hidden="true"></div>
    <div class="wrap footer-inner">
      <div>
        <p class="footer-brand">{SITE}</p>
        <p>ul. Śląska 5/1, 30-003 Kraków<br>NIP 675-12-19-067<br>
          <a href="tel:+48504244576">504 244 576</a> · <a href="mailto:mfs@mfs.malopolska.pl">mfs@mfs.malopolska.pl</a></p>
      </div>
      <nav aria-label="Strona">
        <h2 class="footer-title">Na stronie</h2>
        <ul class="footer-cols">
{page_links}
        </ul>
      </nav>
      <nav aria-label="Instytucje">
        <h2 class="footer-title">Instytucje</h2>
        <ul>
          <li><a href="https://www.gov.pl/web/sport">Ministerstwo Sportu i Turystyki</a></li>
          <li><a href="https://www.malopolska.pl/">Województwo Małopolskie</a></li>
          <li><a href="https://www.olimpijski.pl/">Polski Komitet Olimpijski</a></li>
          <li><a href="https://www.insp.waw.pl/">Instytut Sportu – Państwowy Instytut Badawczy</a></li>
        </ul>
      </nav>
      <p class="footer-funding">Zadania federacji są dofinansowane ze środków Funduszu Rozwoju Kultury Fizycznej, którego dysponentem jest Minister Sportu i&nbsp;Turystyki, oraz z&nbsp;budżetu Województwa Małopolskiego.</p>
      <p class="copyright">&copy; <span id="year">{date.today().year}</span> {SITE}</p>
    </div>
  </footer>
  <script src="{root}js/main.js" defer></script>
</body>
</html>
'''


def news_list(posts, root, heading, limit=None, home=False):
    if home:
        posts = [p for p in posts if p.get('home') != 'no']
    items = []
    for p in posts[:limit]:
        d = p['day']
        items.append(f'''  <li>
    <time datetime="{d.isoformat()}"><span class="day">{d.day}</span> <span class="month">{MONTHS[d.month - 1]} {d.year}</span></time>
    <div>
      <{heading}><a href="{link(root, 'aktualnosci/' + p['slug'] + '/')}">{esc(p['title'])}</a></{heading}>
      <p>{esc(p['excerpt'])}</p>
    </div>
  </li>''')
    return '<ol class="news">\n' + '\n'.join(items) + '\n</ol>'


def fill_placeholders(body, posts, root):
    def repl(m):
        opts = dict(re.findall(r'(\w+)=(\w+)', m.group(1) or ''))
        limit = int(opts['limit']) if 'limit' in opts else None
        return news_list(posts, root, opts.get('h', 'h2'), limit, home=opts.get('home') == 'yes')
    return re.sub(r'\{\{aktualnosci([^}]*)\}\}', repl, body)


def finish(text, root):
    return decorate_files(resolve_links(text, root), root)


def write(path, text):
    out = ROOT / path / 'index.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')


# ---------- build ----------

def build_page(meta, body, posts):
    path = meta.get('path', '')
    if '..' in path or path.startswith('/') or (path and not path.endswith('/')):
        sys.exit(f'Zła ścieżka strony: {path!r} (np. "druki/kwm/")')
    root = rel_root(path)
    section = meta.get('section', '')
    body = fill_placeholders(body, posts, root)
    title = meta.get('doc_title') or f'{meta["title"]} – {SITE}'
    title = re.sub(r'<[^>]+>', '', html.unescape(title))
    if meta.get('layout') == 'home':
        main = body
    else:
        main = page_head(meta, root, section, path) + body
    page = (head(title, meta.get('description', ''), root) + header(root, section, path)
            + f'\n  <main id="main">\n{main}\n  </main>\n' + footer(root))
    write(path, finish(page, root))
    return path


def build_post(post, newer, older):
    path = f'aktualnosci/{post["slug"]}/'
    root = rel_root(path)
    when = f'\n        <p class="page-meta"><time datetime="{post["day"].isoformat()}">{long_date(post["day"])}</time></p>'
    meta = {'title': esc(post['title'])}
    nav = []
    if newer:
        nav.append(f'<a class="post-nav-newer" href="{link(root, "aktualnosci/" + newer["slug"] + "/")}">'
                   f'<span>Nowszy wpis</span>{esc(newer["title"])}</a>')
    if older:
        nav.append(f'<a class="post-nav-older" href="{link(root, "aktualnosci/" + older["slug"] + "/")}">'
                   f'<span>Starszy wpis</span>{esc(older["title"])}</a>')
    main = '    <article>' + page_head(meta, root, 'aktualnosci', path, when) + f'''
      <div class="block block--tight">
        <div class="wrap">
          <div class="prose">
{post["body"].strip()}
          </div>
        </div>
      </div>
    </article>
    <nav class="post-nav" aria-label="Inne wpisy">
      <div class="wrap post-nav-inner">
        {''.join(nav)}
        <a class="post-nav-all" href="{link(root, 'aktualnosci/')}">Wszystkie aktualności</a>
      </div>
    </nav>
'''
    page =(head(f'{post["title"]} – {SITE}', post['excerpt'], root) + header(root, 'aktualnosci', path)
            + f'\n  <main id="main">\n{main}\n  </main>\n' + footer(root))
    write(path, finish(page, root))
    return path


def main():
    posts = load_posts()
    pages = [read(f) for f in sorted((CONTENT / 'strony').glob('*.html'))]
    # Generated folders are rebuilt from scratch, so a removed page or post leaves nothing behind.
    for name in GENERATED_DIRS:
        target = ROOT / name
        if target.is_dir():
            shutil.rmtree(target)
    built = [build_page(meta, body, posts) for meta, body in pages]
    for i, post in enumerate(posts):
        built.append(build_post(post, posts[i - 1] if i else None, posts[i + 1] if i + 1 < len(posts) else None))
    missing = sum(1 for v in FILES.values() if v.get('status') not in (0, 200))
    print(f'Gotowe: {len(built)} stron ({len(pages)} zakładek, {len(posts)} wpisów). '
          f'Pliki w pliki.json: {len(FILES)}, niedostępne: {missing}.')


if __name__ == '__main__':
    main()
