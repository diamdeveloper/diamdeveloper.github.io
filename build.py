#!/usr/bin/env python3
"""Build the static developer documentation site.

Renders every Markdown file under static/public/ into HTML using
markdown-it-py, wraps it in the site template (docs.css), generates
the sidebar navigation and index page, and copies static assets
(fonts, images, legal documents) into docs/ — the folder GitHub Pages
serves when the repo's Pages source is set to "/docs".

Usage:
    python3 build.py          # build into ./docs
    python3 build.py --clean  # wipe ./docs first
"""

from __future__ import annotations

import html
import re
import shutil
import sys
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "static" / "public"
OUT = ROOT / "docs"  # GitHub Pages can serve the /docs folder
MAIN_STATIC = ROOT.parent / "static"

SITE_DOMAIN = "https://developer.diamsystems.co.uk"
MAIN_SITE = "https://diamsystems.co.uk"

# ---------------------------------------------------------------------------
# Documentation structure
# ---------------------------------------------------------------------------

SECTIONS = [
    {
        "id": "start",
        "title": "Getting started",
        "desc": "What diamOS is and how to build apps for it.",
        "files": ["developing-apps.md"],
    },
    {
        "id": "tutorials",
        "title": "Tutorials",
        "desc": "Step-by-step guides: drivers, filesystems, encryption.",
        "dirs": ["tutorials"],
        "order": ["hello-world", "filesystem-driver", "block-encryption"],
    },
    {
        "id": "era",
        "title": "Era",
        "desc": "The Era systems language and its toolchain.",
        "dirs": ["era"],
    },
    {
        "id": "driverkit",
        "title": "DriverKit",
        "desc": "C++17 framework for writing real drivers in user space.",
        "dirs": ["driverkit"],
    },
    {
        "id": "portal",
        "title": "Portal",
        "desc": "Hardware services, wire protocol and client APIs.",
        "dirs": ["portal"],
    },
    {
        "id": "shims",
        "title": "Shims",
        "desc": "POSIX compatibility layer over portal services.",
        "dirs": ["shims"],
    },
    {
        "id": "diamfs",
        "title": "diamFS",
        "desc": "The filesystem index daemon behind file search.",
        "dirs": ["diamfs"],
    },
    {
        "id": "server",
        "title": "diamOS Server",
        "desc": "Running, securing and operating diamOS Server.",
        "dirs": ["server"],
    },
    {
        "id": "updates",
        "title": "Updates",
        "desc": "Update channels and the bundle format.",
        "dirs": ["updates"],
    },
    {
        "id": "whitepaper",
        "title": "Whitepaper",
        "desc": "Core technologies overview for diamOS Bloom.",
        "dirs": ["whitepaper"],
    },
    {
        "id": "legal",
        "title": "Legal",
        "desc": "Terms and conditions for diamOS.",
        "dirs": ["legal"],
    },
]

# Files that should appear first within a section, then the rest
# alphabetically by title.
PRIORITY = ["overview", "index", "getting-started", "hello-world"]

TAG_RE = re.compile(r"<[^>]+>")
SLUG_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------

def make_markdown() -> MarkdownIt:
    md = MarkdownIt("default", {"html": True, "linkify": False}).enable("table")

    def add_heading_ids(state):
        """Slugify headings, collect TOC, extract page title, rewrite .md links."""
        env = state.env
        slugs: dict[str, int] = {}
        toc = []
        page_title = None
        plain_title = None

        tokens = state.tokens
        for i, tok in enumerate(tokens):
            if tok.type == "inline" and i > 0 and tokens[i - 1].type == "heading_open":
                level = int(tokens[i - 1].tag[1])
                open_tok = tokens[i - 1]
                label_html = md.renderer.renderInline(
                    tok.children or [], md.options, {}
                )
                text = html.unescape(TAG_RE.sub("", label_html)).strip()

                if open_tok.tag == "h1" and page_title is None:
                    page_title = text or None
                    plain_title = text

                base = SLUG_RE.sub("-", text.lower()).strip("-") or "section"
                count = slugs.get(base, 0)
                slugs[base] = count + 1
                slug = base if count == 0 else f"{base}-{count + 1}"
                open_tok.attrSet("id", slug)

                if level in (2, 3):
                    toc.append({"level": level, "id": slug, "label": label_html})

            if tok.type == "inline":
                for child in tok.children or []:
                    if child.type == "link_open":
                        href = child.attrGet("href") or ""
                        rewritten = rewrite_md_link(href)
                        if rewritten != href:
                            child.attrSet("href", rewritten)

        env["title"] = plain_title or page_title
        env["toc"] = toc

    md.core.ruler.push("heading_ids", add_heading_ids)
    return md


MD_LINK_RE = re.compile(r"^(?!https?://|mailto:|#|//)(.+?\.md)([?#].*)?$")


def rewrite_md_link(href: str) -> str:
    """Rewrite relative .md links to .html for the static output."""
    m = MD_LINK_RE.match(href)
    if not m:
        return href
    path, suffix = m.group(1), m.group(2) or ""
    # Resolve ../ and ./ against the current file's directory at render time;
    # here we keep it simple: .md -> .html preserves the relative structure
    # because output mirrors the source tree.
    return path[:-3] + ".html" + suffix


def render_markdown(md_path: Path, rel: Path) -> dict:
    md = make_markdown()
    text = md_path.read_text(encoding="utf-8")
    env: dict = {}
    body = md.render(text, env)

    # Wrap tables in a scroll container.
    body = re.sub(r"<table>", '<div class="prose__table-wrap"><table>', body)
    body = re.sub(r"</table>", "</table></div>", body)

    title = env.get("title") or rel.stem.replace("-", " ").replace("_", " ")
    return {"title": title, "body": body, "toc": env.get("toc", [])}


# ---------------------------------------------------------------------------
# Site structure
# ---------------------------------------------------------------------------

def collect_pages() -> list[dict]:
    """Return ordered list of {section, rel, md_path, title}."""
    covered: set[Path] = set()
    pages: list[dict] = []

    for sec in SECTIONS:
        sec_files: list[Path] = []
        for f in sec.get("files", []):
            p = SRC / f
            if p.exists():
                sec_files.append(p)
        for d in sec.get("dirs", []):
            dpath = SRC / d
            if dpath.is_dir():
                sec_files.extend(sorted(dpath.rglob("*.md")))

        def sort_key(p: Path):
            stem = p.stem.lower()
            if stem in PRIORITY:
                return (0, PRIORITY.index(stem), p.name.lower())
            explicit = sec.get("order", [])
            if stem in explicit:
                return (0, len(PRIORITY) + explicit.index(stem), p.name.lower())
            return (1, 0, p.name.lower())

        for p in sorted(sec_files, key=sort_key):
            rel = p.relative_to(SRC)
            covered.add(rel)
            pages.append({"section": sec["id"], "rel": rel, "md_path": p})

    # Any leftover markdown files get an "Other" section.
    for p in sorted(SRC.rglob("*.md")):
        rel = p.relative_to(SRC)
        if rel not in covered:
            pages.append({"section": "other", "rel": rel, "md_path": p})

    # Render once to learn titles.
    md = make_markdown()
    for page in pages:
        env: dict = {}
        md.render(page["md_path"].read_text(encoding="utf-8"), env)
        page["title"] = env.get("title") or page["rel"].stem.replace("-", " ").replace("_", " ")
        page["toc"] = env.get("toc", [])
        page["url"] = page_url(page["rel"])

    return pages


def page_url(rel: Path) -> str:
    return rel.with_suffix(".html").as_posix()


def page_rel_url(from_rel: Path, to_rel: Path) -> str:
    """Relative URL from one generated page to another."""
    from_posix = page_url(from_rel)
    import posixpath

    return posixpath.relpath(page_url(to_rel), posixpath.dirname("/" + from_posix))


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------

HEADER = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} — diam Systems Developer</title>
<meta name="description" content="{description}">
<link rel="icon" type="image/png" href="{root}images/favicon.png">
<link rel="apple-touch-icon" href="{root}images/apple-touch-icon.png">
<meta name="theme-color" content="#ffffff">
<link rel="stylesheet" href="{root}assets/docs.css">
<script>
    (function() {{
        if (localStorage.getItem('diam_dark_mode') === '1') {{
            document.documentElement.setAttribute('data-theme', 'dark');
            document.querySelector('meta[name="theme-color"]').setAttribute('content', '#111111');
        }}
    }})();
</script>
</head>
<body>
<header class="docs-header">
    <button type="button" class="docs-nav-toggle" id="nav-toggle" aria-label="Open menu" aria-expanded="false">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
    </button>
    <a class="docs-header__logo" href="{root}index.html">
        <img src="{root}images/star.png" alt="diam Systems">
        <span>developer</span>
        <span class="docs-header__domain">diamsystems.co.uk</span>
    </a>
    <span class="docs-header__spacer"></span>
    <a class="docs-header__link" href="{main_site}">diamsystems.co.uk</a>
    <button type="button" class="docs-header__btn" id="theme-toggle" aria-label="Toggle dark mode">
        <svg id="theme-icon-moon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/></svg>
        <svg id="theme-icon-sun" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="display:none"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
    </button>
</header>
"""

FOOTER = """<footer class="docs-footer">
    <span>&copy; diam Systems Ltd</span>
    <span>
        <a href="{main_site}">diamsystems.co.uk</a>
        &nbsp;&middot;&nbsp;
        <a href="{main_site}/legal/terms">Terms</a>
        &nbsp;&middot;&nbsp;
        <a href="{main_site}/privacy">Privacy</a>
    </span>
</footer>
<script>
(function() {{
    var root = document.documentElement;
    var moon = document.getElementById('theme-icon-moon');
    var sun = document.getElementById('theme-icon-sun');
    function syncIcon() {{
        var dark = root.getAttribute('data-theme') === 'dark';
        moon.style.display = dark ? 'none' : '';
        sun.style.display = dark ? '' : 'none';
    }}
    syncIcon();
    document.getElementById('theme-toggle').addEventListener('click', function() {{
        var dark = root.getAttribute('data-theme') === 'dark';
        if (dark) {{
            root.removeAttribute('data-theme');
            localStorage.removeItem('diam_dark_mode');
            document.querySelector('meta[name="theme-color"]').setAttribute('content', '#ffffff');
        }} else {{
            root.setAttribute('data-theme', 'dark');
            localStorage.setItem('diam_dark_mode', '1');
            document.querySelector('meta[name="theme-color"]').setAttribute('content', '#111111');
        }}
        syncIcon();
    }});

    var toggle = document.getElementById('nav-toggle');
    var nav = document.getElementById('docs-nav');
    var backdrop = document.getElementById('nav-backdrop');
    if (toggle && nav) {{
        function setNav(open) {{
            nav.classList.toggle('is-open', open);
            backdrop.classList.toggle('is-open', open);
            toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        }}
        toggle.addEventListener('click', function() {{ setNav(!nav.classList.contains('is-open')); }});
        backdrop.addEventListener('click', function() {{ setNav(false); }});
    }}

    var search = document.getElementById('docs-search');
    var results = document.getElementById('docs-search-results');
    if (search && results && window.DOCS_PAGES) {{
        var pages = window.DOCS_PAGES;
        var activeIndex = -1;

        function hideResults() {{
            results.hidden = true;
            results.innerHTML = '';
            activeIndex = -1;
            search.setAttribute('aria-expanded', 'false');
        }}

        function renderResults(query) {{
            var q = query.trim().toLowerCase();
            if (!q) {{ hideResults(); return; }}
            var matches = pages.filter(function(p) {{
                return p.t.toLowerCase().indexOf(q) !== -1 ||
                       p.s.toLowerCase().indexOf(q) !== -1;
            }}).slice(0, 8);
            if (!matches.length) {{
                results.innerHTML = '<div class="docs-home__result-empty">No pages found</div>';
            }} else {{
                results.innerHTML = matches.map(function(p, i) {{
                    return '<a class="docs-home__result" href="' + p.u + '" data-i="' + i + '">' +
                        '<span class="docs-home__result-title"></span>' +
                        '<span class="docs-home__result-section"></span></a>';
                }}).join('');
                var links = results.querySelectorAll('.docs-home__result');
                links.forEach(function(a, i) {{
                    var p = matches[i];
                    a.querySelector('.docs-home__result-title').textContent = p.t;
                    a.querySelector('.docs-home__result-section').textContent = p.s;
                }});
            }}
            results.hidden = false;
            search.setAttribute('aria-expanded', 'true');
            activeIndex = -1;
        }}

        search.addEventListener('input', function() {{ renderResults(search.value); }});
        search.addEventListener('keydown', function(e) {{
            var links = results.querySelectorAll('.docs-home__result');
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {{
                e.preventDefault();
                if (!links.length) return;
                activeIndex = e.key === 'ArrowDown'
                    ? (activeIndex + 1) % links.length
                    : (activeIndex - 1 + links.length) % links.length;
                links.forEach(function(a, i) {{ a.classList.toggle('is-active', i === activeIndex); }});
            }} else if (e.key === 'Enter' && activeIndex >= 0 && links[activeIndex]) {{
                window.location.href = links[activeIndex].getAttribute('href');
            }} else if (e.key === 'Escape') {{
                hideResults();
            }}
        }});
        document.addEventListener('click', function(e) {{
            if (!e.target.closest('.docs-home__search')) hideResults();
        }});
    }}
}})();
</script>
</body>
</html>
"""


def root_prefix(rel: Path) -> str:
    """Relative path back to site root, e.g. '../' for top-level dirs."""
    depth = len(rel.parts) - 1  # rel includes filename; dirs = parts-1
    return "../" * depth


def sidebar_html(pages: list[dict], current: dict, root: str) -> str:
    by_section: dict[str, list[dict]] = {}
    for p in pages:
        by_section.setdefault(p["section"], []).append(p)

    parts = ['<nav class="docs-nav" id="docs-nav" aria-label="Documentation">']
    for sec in SECTIONS:
        sec_pages = by_section.get(sec["id"])
        if not sec_pages:
            continue
        parts.append(f'<div class="docs-nav__section"><span class="docs-nav__label">{html.escape(sec["title"])}</span><ul class="docs-nav__list">')
        for p in sec_pages:
            active = " is-active" if p is current else ""
            parts.append(
                f'<li><a class="docs-nav__link{active}" href="{root}{p["url"]}">{html.escape(p["title"])}</a></li>'
            )
        parts.append("</ul></div>")
    other = by_section.get("other")
    if other:
        parts.append('<div class="docs-nav__section"><span class="docs-nav__label">Other</span><ul class="docs-nav__list">')
        for p in other:
            active = " is-active" if p is current else ""
            parts.append(
                f'<li><a class="docs-nav__link{active}" href="{root}{p["url"]}">{html.escape(p["title"])}</a></li>'
            )
        parts.append("</ul></div>")
    parts.append("</nav>")
    parts.append('<div class="docs-nav-backdrop" id="nav-backdrop"></div>')
    return "\n".join(parts)


def toc_html(toc: list[dict]) -> str:
    if not toc:
        return ""
    items = []
    for entry in toc:
        cls = "toc-h3" if entry["level"] == 3 else ""
        items.append(f'<li><a class="{cls}" href="#{entry["id"]}">{entry["label"]}</a></li>')
    return (
        '<aside class="docs-toc"><span class="docs-toc__label">On this page</span>'
        f"<ul>{''.join(items)}</ul></aside>"
    )


def pager_html(pages: list[dict], current: dict, root: str) -> str:
    idx = pages.index(current)
    out = ['<nav class="docs-pager" aria-label="Pagination">']
    if idx > 0:
        prev = pages[idx - 1]
        out.append(
            f'<a href="{root}{prev["url"]}"><span class="docs-pager__dir">Previous</span>'
            f'<span class="docs-pager__title">{html.escape(prev["title"])}</span></a>'
        )
    else:
        out.append("<span></span>")
    if idx < len(pages) - 1:
        nxt = pages[idx + 1]
        out.append(
            f'<a class="docs-pager__next" href="{root}{nxt["url"]}"><span class="docs-pager__dir">Next</span>'
            f'<span class="docs-pager__title">{html.escape(nxt["title"])}</span></a>'
        )
    out.append("</nav>")
    return "\n".join(out)


def section_of(page: dict) -> dict:
    for sec in SECTIONS:
        if sec["id"] == page["section"]:
            return sec
    return {"id": "other", "title": "Other", "desc": ""}


def render_page(page: dict, pages: list[dict]) -> str:
    root = root_prefix(page["rel"])
    sec = section_of(page)
    crumb = (
        f'<div class="docs-breadcrumb"><a href="{root}index.html">Docs</a>'
        f'<span class="docs-breadcrumb__sep">/</span>'
        f'<a href="{root}index.html#{sec["id"]}">{html.escape(sec["title"])}</a>'
        f'<span class="docs-breadcrumb__sep">/</span>{html.escape(page["title"])}</div>'
    )
    description = f"{page['title']} — {sec['title']} — diam Systems developer documentation"

    head = HEADER.format(
        title=html.escape(page["title"]),
        description=html.escape(description),
        root=root,
        main_site=MAIN_SITE,
    )
    body = f"""<div class="docs-shell">
{sidebar_html(pages, page, root)}
<main class="docs-article">
{crumb}
<article class="prose">
{page["body"]}
</article>
{pager_html(pages, page, root)}
</main>
{toc_html(page["toc"])}
</div>
"""
    return head + body + FOOTER.format(main_site=MAIN_SITE)


QUICK_LINKS = [
    ("developing-apps.md", "Developing apps"),
    ("tutorials/hello-world.md", "Hello World driver"),
    ("driverkit/getting-started.md", "DriverKit start"),
    ("era/overview.md", "Era overview"),
    ("portal/overview.md", "Portal overview"),
]

CARDS_PER_SECTION = 5


def render_index(pages: list[dict]) -> str:
    cards = []
    for sec in SECTIONS:
        sec_pages = [p for p in pages if p["section"] == sec["id"]]
        if not sec_pages:
            continue
        first = sec_pages[0]
        links = "".join(
            f'<li><a href="{html.escape(p["url"])}">{html.escape(p["title"])}</a></li>'
            for p in sec_pages[:CARDS_PER_SECTION]
        )
        all_link = (
            f'<a class="docs-home__card-all" href="{first["url"]}">'
            f'All {len(sec_pages)} pages &rarr;</a>'
        )
        cards.append(
            f'<div class="docs-home__card" id="{sec["id"]}">'
            f'<a class="docs-home__card-title" href="{first["url"]}">{html.escape(sec["title"])}</a>'
            f'<span class="docs-home__card-desc">{html.escape(sec.get("desc", ""))}</span>'
            f'<ul class="docs-home__card-links">{links}</ul>'
            f'{all_link}</div>'
        )

    quick = []
    for rel_path, label in QUICK_LINKS:
        match = next((p for p in pages if p["rel"].as_posix() == rel_path), None)
        if match:
            quick.append(
                f'<a class="docs-home__quick-link" href="{match["url"]}">{html.escape(label)}</a>'
            )

    search_index = [
        {
            "t": p["title"],
            "s": section_of(p)["title"],
            "u": p["url"],
        }
        for p in pages
    ]
    import json

    head = HEADER.format(
        title="Developer Documentation",
        description="diamOS developer documentation — apps, drivers, the Era language, the portal, and more.",
        root="",
        main_site=MAIN_SITE,
    )
    body = f"""<div class="docs-shell">
<main class="docs-home">
<p class="docs-home__eyebrow">diam Systems</p>
<h1 class="docs-home__title">Build on <em>diamOS</em></h1>
<p class="docs-home__lede">Developer documentation for the diamOS platform — applications, DriverKit drivers, Era daemons, portal clients, shims and system services.</p>
<div class="docs-home__search">
    <input type="search" id="docs-search" placeholder="Search the docs&hellip;" autocomplete="off" aria-label="Search documentation" role="combobox" aria-expanded="false" aria-controls="docs-search-results">
    <div class="docs-home__results" id="docs-search-results" hidden></div>
</div>
<div class="docs-home__quick">
    <span class="docs-home__quick-label">Start here</span>
    {''.join(quick)}
</div>
<div class="docs-home__grid">
{chr(10).join(cards)}
</div>
</main>
</div>
<script>window.DOCS_PAGES = {json.dumps(search_index)};</script>
"""
    return head + body + FOOTER.format(main_site=MAIN_SITE)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def copy_static_assets() -> None:
    """Copy fonts, images and non-markdown source files into site/."""
    fonts_src = MAIN_STATIC / "fonts"
    fonts_dst = OUT / "fonts"
    fonts_dst.mkdir(parents=True, exist_ok=True)
    wanted = [
        "InstrumentSerif-Regular.woff2",
        "InstrumentSerif-Italic.woff2",
        "InterDisplay-Light.woff2",
        "InterDisplay-Regular.woff2",
        "InterDisplay-Medium.woff2",
        "InterDisplay-SemiBold.woff2",
    ]
    for name in wanted:
        src = fonts_src / name
        if src.exists():
            shutil.copy2(src, fonts_dst / name)

    images_dst = OUT / "images"
    images_dst.mkdir(parents=True, exist_ok=True)
    for name in ["star.png", "favicon.png", "apple-touch-icon.png"]:
        src = MAIN_STATIC / "images" / name
        if src.exists():
            shutil.copy2(src, images_dst / name)

    # Non-markdown files inside the docs source tree (e.g. legal PDFs).
    for src in SRC.rglob("*"):
        if src.is_file() and src.suffix.lower() != ".md" and src.name != ".DS_Store":
            dst = OUT / src.relative_to(SRC)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def main() -> int:
    clean = "--clean" in sys.argv
    if clean and OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    pages = collect_pages()

    # Render markdown pages.
    for page in pages:
        rendered = render_markdown(page["md_path"], page["rel"])
        page["body"] = rendered["body"]
        page["title"] = rendered["title"] or page["title"]
        page["toc"] = rendered["toc"]

    # Re-render once more now that titles are final? Titles come from the same
    # pass; body/toc are already correct. Write files.
    for page in pages:
        html_out = render_page(page, pages)
        dest = OUT / page["url"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html_out, encoding="utf-8")

    (OUT / "index.html").write_text(render_index(pages), encoding="utf-8")

    # Stylesheet lives at site/assets/docs.css; source is ../docs.css
    assets = OUT / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "docs.css", assets / "docs.css")

    copy_static_assets()

    # GitHub Pages custom domain + skip Jekyll processing
    (OUT / "CNAME").write_text("developer.diamsystems.co.uk\n", encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    print(f"Built {len(pages)} documentation pages into {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
