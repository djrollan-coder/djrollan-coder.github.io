#!/usr/bin/env python3
"""Собирает страницы /uk/ и /es/, ссылки hreflang и sitemap.xml.

Запускать из корня сайта после правки английских страниц, переводов или статей:
    python3 tools/build.py

Источники: английские страницы приложений со словарём setupI18n({...}),
tools/meta.json (заголовки и описания) и tools/articles/<язык>/<статья>.html.
Папки /uk/ и /es/ руками не править: сборка их перезаписывает.
"""
import html, json, pathlib, re, shutil, subprocess
from urllib.parse import urljoin, urlsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://djrollan-coder.github.io"
LANGS = ["uk", "es"]
LOCALE = {"en": "en_US", "uk": "uk_UA", "es": "es_ES"}
NAMES = {"en": "English", "uk": "Українська", "es": "Español"}
APPS = ["", "lingrab", "bigbattery", "allcommander", "allradio", "djiroll", "djpro4"]
META = json.loads((ROOT / "tools/meta.json").read_text())
UI = META["ui"]
esc = lambda s: html.escape(s, quote=True)


def src(path):
    return ROOT / path.lstrip("/") / "index.html" if path.endswith("/") else ROOT / path.lstrip("/")


def load_articles():
    found = {}
    for lang in LANGS:
        for f in sorted((ROOT / "tools/articles" / lang).glob("*.html")):
            head, body = f.read_text().split("\n---\n", 1)
            found[lang, f.stem] = {**json.loads(head), "body": body.strip()}
    return found


ARTICLES = load_articles()


def versions(path):
    """Все языковые адреса английской страницы."""
    out = {"en": path}
    m = re.fullmatch(r"/articles/([\w-]+)\.html", path)
    for lang in LANGS:
        if m:
            if (lang, m[1]) in ARTICLES:
                out[lang] = f"/{lang}{path}"
        elif path.strip("/") in APPS or path == "/articles/":
            out[lang] = f"/{lang}{path}"
    return out


def alternates(path):
    v = versions(path)
    if len(v) == 1:
        return ""
    rows = [f'<link rel="alternate" hreflang="{l}" href="{SITE}{p}">' for l, p in v.items()]
    return "\n".join(rows + [f'<link rel="alternate" hreflang="x-default" href="{SITE}{path}">']) + "\n"


def set_alternates(text, path):
    text = re.sub(r'<link rel="alternate" hreflang=.*?>\n', "", text)
    return re.sub(r'(<link rel="canonical"[^>]*>\n)', lambda m: m[1] + alternates(path), text, count=1)


def set_meta(text, title, desc, url, lang):
    text = re.sub(r"<title>.*?</title>", lambda _: f"<title>{esc(title)}</title>", text, flags=re.S)
    for key, val in {"description": desc, "og:title": title, "og:description": desc, "og:url": url}.items():
        text = re.sub(rf'(<meta (?:name|property)="{key}" content=")[^"]*', lambda m: m[1] + esc(val), text)
    text = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m[1] + url, text)
    text = re.sub(r'<meta property="og:locale".*?>\n', "", text)
    text = text.replace('<meta property="og:image"', f'<meta property="og:locale" content="{LOCALE[lang]}">\n<meta property="og:image"', 1)
    return re.sub(r'<html lang="\w+"', f'<html lang="{lang}"', text)


def localize_links(text, base, lang):
    def fix(m):
        attr, url = m[1], m[2]
        if url.startswith(("#", "mailto:", "data:")) or urlsplit(url).scheme:
            return m[0]
        u = urlsplit(urljoin(base, url))
        path = versions(u.path).get(lang, u.path) if attr == "href" else u.path
        return f'{attr}="{path}{"#" + u.fragment if u.fragment else ""}"'
    head, body = text.split("<body", 1)
    head = re.sub(r'\b(href|src)="([^"]*)"', fix, head)
    return head + "<body" + re.sub(r'(?<![\w-])(href|src)="([^"]*)"', fix, body)


def dictionary(text):
    m = re.search(r"setupI18n\((\{.*\})\);", text, re.S)
    js = f"process.stdout.write(JSON.stringify({m[1]}))"
    return json.loads(subprocess.run(["node", "-e", js], check=True, capture_output=True, text=True).stdout)


def translate(text, words, where):
    missing = []
    def sub(attr, quote):
        nonlocal text
        def one(m):
            if m[3].startswith("t_"):  # заголовки статей ставит post_titles
                return m[0]
            if m[3] not in words:
                missing.append(m[3])
                return m[0]
            return m[1] + quote(words[m[3]]) + m[5]
        text = re.sub(rf'(<(\w+)\b[^>]*\b{attr}="(\w+)"[^>]*>)(.*?)(</\2>)', one, text, flags=re.S)
    sub("data-i18n-html", lambda s: s)
    sub("data-i18n", lambda s: html.escape(s, quote=False))
    if missing:
        print(f"  нет перевода: {where}: {sorted(set(missing))}")
    return re.sub(r' data-i18n(?:-html|-href)?="\w+"', "", text)


def post_titles(text, lang):
    """Ссылки на статьи: берём переведённые, остальные убираем."""
    def one(m):
        slug = re.search(r"articles/([\w-]+)\.html", m[1])
        if not slug:
            return m[0]
        a = ARTICLES.get((lang, slug[1]))
        return re.sub(r"<h3.*?</h3>", lambda _: f"<h3>{a['h1']}</h3>", m[0]) if a else ""
    return re.sub(r'(<a class="post" href="[^"]*").*?</a>\n?', one, text, flags=re.S)


def localize_ld(text, path, lang, desc):
    def one(m):
        data = json.loads(m[1])
        if data.get("@type") in ("SoftwareApplication", "WebSite"):
            data["url"], data["inLanguage"] = f"{SITE}/{lang}{path}", lang
            if "description" in data:
                data["description"] = desc
        return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', one, text, flags=re.S)


def build_app(slug, lang):
    path = f"/{slug}/" if slug else "/"
    text = src(path).read_text()
    title, desc = META["pages"][slug or "home"][lang]
    words = dictionary(text)[lang]
    text = translate(text, words, f"{lang}{path}")
    text = re.sub(r"setupI18n\(\{.*\}\);", "setupFixedLang();", text, flags=re.S)
    text = post_titles(text, lang)
    text = localize_ld(text, path, lang, desc)
    text = localize_links(text, path, lang)
    text = set_meta(text, title, desc, f"{SITE}/{lang}{path}", lang)
    text = text.replace('>About</a>', f'>{UI[lang]["about"]}</a>').replace(">FAQ<", f'>{UI[lang]["faq"]}<')
    text = text.replace(">← All apps</a>", f'>{UI[lang]["back"]}</a>')
    return set_alternates(text, path)


def lang_links(path, own):
    v = versions(path)
    return " · ".join(f'<a href="{p}" hreflang="{l}" lang="{l}">{NAMES[l]}</a>' for l, p in v.items() if l != own)


def card(lang, slug, desc=True):
    a = ARTICLES[lang, slug]
    color = "#34c759" if a["app"] == "bigbattery" else "#5b6cff"
    text = f'<p>{esc(a["desc"])}</p>' if desc else ""
    return (f'<a class="post" href="/{lang}/articles/{slug}.html" style="--glow:{color}">'
            f'<span class="tag">{a["tag"]}</span><h3>{a["h1"]}</h3>{text}</a>')


def build_article(lang, slug):
    a, ui, path = ARTICLES[lang, slug], UI[lang], f"/articles/{slug}.html"
    url = f"{SITE}/{lang}{path}"
    text = src(path).read_text()
    person = {"@type": "Person", "name": "Roman Motornyi", "url": f"{SITE}/about/"}
    crumbs = [(ui["apps"], f"/{lang}/"), (ui["articles"], f"/{lang}/articles/"), (a["h1"], f"/{lang}{path}")]
    ld = [{"@context": "https://schema.org", "@type": "Article", "headline": a["h1"], "description": a["desc"],
           "inLanguage": lang, "datePublished": a["date"], "dateModified": a["date"], "author": person,
           "publisher": person, "image": f"{SITE}/{a['app']}/assets/icon.png", "mainEntityOfPage": url},
          {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": i, "name": n, "item": SITE + p} for i, (n, p) in enumerate(crumbs, 1)]}]
    text = re.sub(r'<script type="application/ld\+json">.*?</script>',
                  lambda _: f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>', text, flags=re.S)
    cta = re.search(r'  <div class="app-cta">.*?</div>\n  </div>\n', text, re.S)[0]
    cta = re.sub(r"<p>.*?</p>", lambda _: f'<p>{ui["cta"][a["app"]]}</p>', cta)
    others = [s for l, s in ARTICLES if l == lang and s != slug]
    body = f'''<article class="article">
  <nav class="crumbs"><a href="/{lang}/">{ui["apps"]}</a> / <a href="/{lang}/articles/">{ui["articles"]}</a></nav>
  <h1>{a["h1"]}</h1>
  <div class="meta"><span><a href="/about/">Roman Motornyi</a></span><time datetime="{a["date"]}">{a["date_text"]}</time><span>{lang_links(path, lang)}</span></div>
{a["body"]}
{cta}  <section class="related">
    <h2>{ui["more"]}</h2>
    <div class="posts">
{chr(10).join(card(lang, s) for s in others)}
    </div>
  </section>
</article>'''
    text = re.sub(r"<article.*</article>", lambda _: body, text, flags=re.S)
    return finish_article(text, path, lang, a["title"], a["desc"])


def finish_article(text, path, lang, title, desc):
    ui = UI[lang]
    text = localize_links(text, path, lang)
    text = text.replace(">Apps</a>", f'>{ui["apps"]}</a>').replace(">Articles</a>", f'>{ui["articles"]}</a>')
    text = text.replace(">About</a>", f'>{ui["about"]}</a>')
    text = set_meta(text, title, desc, f"{SITE}/{lang}{path}", lang)
    return set_alternates(text, path)


def build_list(lang):
    ui, path = UI[lang], "/articles/"
    title, desc = META["pages"]["articles"][lang]
    slugs = [s for l, s in ARTICLES if l == lang]
    text = src(path).read_text()
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "inLanguage": lang,
          "url": f"{SITE}/{lang}{path}", "hasPart": [
              {"@type": "Article", "headline": ARTICLES[lang, s]["h1"], "url": f"{SITE}/{lang}/articles/{s}.html"} for s in slugs]}
    text = re.sub(r'<script type="application/ld\+json">.*?</script>',
                  lambda _: f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>', text, flags=re.S)
    body = f'''<main>
<div class="article">
  <nav class="crumbs"><a href="/{lang}/">{ui["apps"]}</a></nav>
  <h1>{ui["articles"]}</h1>
  <div class="meta"><span>{lang_links(path, lang)}</span></div>
  <p class="intro">{desc}</p>
  <div class="posts">
{chr(10).join(card(lang, s) for s in slugs)}
  </div>
</div>
</main>'''
    text = re.sub(r"<main>.*</main>", lambda _: body, text, flags=re.S)
    return finish_article(text, path, lang, title, desc)


def english_lang_links(text, path):
    """Строка с другими языками под заголовком английских статей."""
    links = lang_links(path, "en")
    text = re.sub(r'<span class="langs">.*?</span>', "", text)
    if links and '<div class="meta">' in text:
        text = re.sub(r'(<div class="meta">.*?)(</div>)', lambda m: f'{m[1]}<span class="langs">{links}</span>{m[2]}', text, count=1)
    return text


def write(path, text):
    f = src(path)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def english_pages():
    skip = {"404.html"}
    for f in sorted(ROOT.rglob("*.html")):
        rel = f.relative_to(ROOT).as_posix()
        if rel.split("/")[0] in {"uk", "es", "tools", "hester"} or rel in skip or rel.startswith("google"):
            continue
        yield "/" + re.sub(r"index\.html$", "", rel)


def sitemap(paths):
    """lastmod меняется, только если содержимое отличается от последнего коммита."""
    today = subprocess.run(["date", "+%F"], capture_output=True, text=True).stdout.strip()
    rows = []
    for p in paths:
        rel = src(p).relative_to(ROOT).as_posix()
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        date = today if git("status", "--porcelain", "--", rel) else git("log", "-1", "--format=%cs", "--", rel)
        rows.append(f"  <url><loc>{SITE}{p}</loc><lastmod>{date or today}</lastmod></url>")
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows) + "\n</urlset>\n")


def main():
    english = list(english_pages())
    for p in english:
        text = src(p).read_text()
        new = set_alternates(text, p)
        if p.startswith("/articles/") and p != "/articles/":
            new = english_lang_links(new, p)
        if new != text:
            src(p).write_text(new)
    made = []
    for lang in LANGS:
        shutil.rmtree(ROOT / lang, ignore_errors=True)
        for slug in APPS:
            p = f"/{lang}/{slug}/" if slug else f"/{lang}/"
            write(p, build_app(slug, lang)); made.append(p)
        write(f"/{lang}/articles/", build_list(lang)); made.append(f"/{lang}/articles/")
        for l, slug in ARTICLES:
            if l == lang:
                p = f"/{lang}/articles/{slug}.html"
                write(p, build_article(lang, slug)); made.append(p)
    sitemap(english + made)
    print(f"Готово: английских {len(english)}, переведённых {len(made)}")


if __name__ == "__main__":
    main()
