#!/usr/bin/env python3
"""Generate an RSS 2.0 feed from stadtrevue.de magazine articles.

The site (TYPO3) has no native feed. We parse the schema.org/Article blocks
found on the homepage and the article archive list pages. Everything the feed
needs -- title, link, category, date, teaser, image -- is present in those
blocks, so no per-article requests are required.

Pure standard library, no third-party dependencies.
"""

from __future__ import annotations

import html
import re
import sys
import urllib.request
from datetime import datetime, timezone
from email.utils import format_datetime

try:
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
except Exception:  # pragma: no cover - fallback if tzdata missing
    BERLIN = timezone.utc

BASE = "https://www.stadtrevue.de"
HOME = BASE + "/"
ARCHIVE = BASE + "/artikel-archiv"
ART_PATH = "/artikel-archiv/artikel-detailansicht/"

# How many archive list pages to crawl in addition to the homepage.
MAX_ARCHIVE_PAGES = 4
# Cap on the number of items in the feed.
MAX_ITEMS = 40

UA = "Mozilla/5.0 (compatible; stadtrevue-rss/1.0; +https://github.com/denkacs-star/stadtrevue-rss)"


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return raw.decode("utf-8", "replace")


def clean(text: str) -> str:
    """Unescape HTML entities and collapse whitespace."""
    text = re.sub(r"\s+", " ", text)
    return html.unescape(text).strip()


def parse_articles(page: str):
    """Yield article dicts from a stadtrevue list page (homepage or archive)."""
    for chunk in re.split(r"<article", page)[1:]:
        block = "<article" + chunk
        end = block.find("</article>")
        if end != -1:
            block = block[: end + len("</article>")]

        m_link = re.search(re.escape(ART_PATH) + r"([a-z0-9\-]+)", block)
        if not m_link:
            continue
        slug = m_link.group(1)

        m_title = re.search(r'title="([^"]+)"', block)
        m_cat = re.search(
            r'class="[^"]*category[^"]*"[^>]*>\s*([^<]+)', block, re.I
        )
        m_date = re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', block)
        m_desc = re.search(
            r'itemprop="description"[^>]*>\s*(?:<p>)?\s*(.*?)\s*(?:</p>)?\s*</div>',
            block,
            re.S,
        )
        m_img = re.search(r'<img[^>]*\ssrc="([^"]+)"', block)

        if not (m_title and m_date):
            continue

        img = m_img.group(1) if m_img else None
        if img and img.startswith("/"):
            img = BASE + img

        yield {
            "slug": slug,
            "link": BASE + ART_PATH + slug,
            "title": clean(m_title.group(1)),
            "category": clean(m_cat.group(1)) if m_cat else None,
            "date": m_date.group(1),
            "description": clean(m_desc.group(1)) if m_desc else "",
            "image": img,
        }


def next_archive_url(page: str, current: int):
    """Return the archive URL for currentPage == current+1, if present."""
    target = current + 1
    m = re.search(
        r'href="(/artikel-archiv[^"]*currentPage%5D=' + str(target) + r'[^"]*)"',
        page,
    )
    if not m:
        return None
    return BASE + html.unescape(m.group(1))


def collect():
    items = {}
    # Newest articles live on the homepage.
    for a in parse_articles(fetch(HOME)):
        items.setdefault(a["slug"], a)

    # Archive pages add depth/history.
    url = ARCHIVE
    for page_no in range(1, MAX_ARCHIVE_PAGES + 1):
        try:
            page = fetch(url)
        except Exception as exc:  # keep whatever we have
            print(f"warn: archive page {page_no} failed: {exc}", file=sys.stderr)
            break
        for a in parse_articles(page):
            items.setdefault(a["slug"], a)
        nxt = next_archive_url(page, page_no)
        if not nxt:
            break
        url = nxt

    result = list(items.values())
    # Sort newest first; ties keep insertion (homepage) order roughly.
    result.sort(key=lambda a: a["date"], reverse=True)
    return result[:MAX_ITEMS]


def pubdate(date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(
        hour=9, minute=0, tzinfo=BERLIN
    )
    return format_datetime(dt)


def build_rss(items) -> str:
    now = format_datetime(datetime.now(tz=BERLIN))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" '
        'xmlns:content="http://purl.org/rss/1.0/modules/content/">',
        "  <channel>",
        "    <title>Stadtrevue Köln – Magazin-Artikel</title>",
        f"    <link>{HOME}</link>",
        "    <description>Inoffizieller RSS-Feed der redaktionellen "
        "Magazin-Artikel von stadtrevue.de</description>",
        "    <language>de-de</language>",
        f"    <lastBuildDate>{now}</lastBuildDate>",
        "    <generator>stadtrevue-rss (github.com/denkacs-star/stadtrevue-rss)</generator>",
        '    <atom:link href="https://denkacs-star.github.io/stadtrevue-rss/feed.xml" '
        'rel="self" type="application/rss+xml"/>',
    ]
    for a in items:
        title = html.escape(a["title"])
        link = html.escape(a["link"])
        desc = html.escape(a["description"])
        parts.append("    <item>")
        parts.append(f"      <title>{title}</title>")
        parts.append(f"      <link>{link}</link>")
        parts.append(f'      <guid isPermaLink="true">{link}</guid>')
        parts.append(f"      <pubDate>{pubdate(a['date'])}</pubDate>")
        if a["category"]:
            parts.append(f"      <category>{html.escape(a['category'])}</category>")
        if desc:
            parts.append(f"      <description>{desc}</description>")
        if a["image"]:
            img = html.escape(a["image"])
            parts.append(
                f'      <enclosure url="{img}" type="image/jpeg" length="0"/>'
            )
            body = f'<p><img src="{img}" alt=""/></p><p>{desc}</p>'
            parts.append(
                f"      <content:encoded><![CDATA[{body}]]></content:encoded>"
            )
        parts.append("    </item>")
    parts.append("  </channel>")
    parts.append("</rss>")
    return "\n".join(parts) + "\n"


INDEX_HTML = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stadtrevue RSS-Feed</title>
<link rel="alternate" type="application/rss+xml" title="Stadtrevue Magazin-Artikel" href="feed.xml">
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 42rem; margin: 3rem auto;
         padding: 0 1rem; line-height: 1.5; color: #1a1a1a; }}
  a {{ color: #c8102e; }}
  code {{ background: #f2f2f2; padding: .1rem .35rem; border-radius: 4px; }}
  .muted {{ color: #666; font-size: .9rem; }}
  ul {{ padding-left: 1.2rem; }}
</style>
</head>
<body>
<h1>Stadtrevue Köln – RSS-Feed</h1>
<p>Inoffizieller RSS-Feed der redaktionellen Magazin-Artikel von
<a href="https://www.stadtrevue.de/">stadtrevue.de</a>.
Wird täglich automatisch aktualisiert.</p>
<p><strong>Feed-Adresse (in den RSS-Reader kopieren):</strong><br>
<code>https://denkacs-star.github.io/stadtrevue-rss/feed.xml</code></p>
<p><a href="feed.xml">→ feed.xml öffnen</a></p>
<h2>Aktuell im Feed ({count} Artikel)</h2>
<ul>
{items}
</ul>
<p class="muted">Zuletzt gebaut: {built} · Quelle: stadtrevue.de ·
<a href="https://github.com/denkacs-star/stadtrevue-rss">Quellcode &amp; Automatik auf GitHub</a></p>
</body>
</html>
"""


def build_index(items) -> str:
    lis = "\n".join(
        '<li><a href="{link}">{title}</a> '
        '<span class="muted">– {cat}, {date}</span></li>'.format(
            link=html.escape(a["link"]),
            title=html.escape(a["title"]),
            cat=html.escape(a["category"] or "—"),
            date=a["date"],
        )
        for a in items
    )
    return INDEX_HTML.format(
        count=len(items),
        items=lis,
        built=datetime.now(tz=BERLIN).strftime("%d.%m.%Y %H:%M"),
    )


def main():
    import os

    outdir = sys.argv[1] if len(sys.argv) > 1 else "public"
    os.makedirs(outdir, exist_ok=True)
    items = collect()
    if not items:
        print("error: no articles parsed – aborting", file=sys.stderr)
        sys.exit(1)
    with open(os.path.join(outdir, "feed.xml"), "w", encoding="utf-8") as fh:
        fh.write(build_rss(items))
    with open(os.path.join(outdir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(build_index(items))
    print(f"wrote {len(items)} items to {outdir}/feed.xml")


if __name__ == "__main__":
    main()
