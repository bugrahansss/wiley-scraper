"""Parse Wiley Online Library journal pages: list of issues, issue tables of contents, article metadata.

Everything here is bibliographic metadata that the pages show openly: titles, authors,
DOIs, issue numbers, dates, access type. No abstracts, full text or PDFs are read.
"""

from __future__ import annotations

import html as _html
import re
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlsplit

BASE = "https://onlinelibrary.wiley.com"
PAGE_SIZE = 20

TOC_FIELDS = [
    "journal", "volume", "issue", "section", "title", "doi", "url", "access",
    "authors", "author_count", "article_number", "first_published", "page",
]
ISSUE_FIELDS = ["journal", "year", "volume", "issue", "cover_date", "url"]
ARTICLE_FIELDS = [
    "doi", "title", "journal", "issn", "volume", "issue", "article_number", "publication_date",
    "online_date", "publisher", "authors", "author_count", "open_full_text", "url",
]

BLOCKED_MARKERS = ("Just a moment...", "cf-chl", "Attention Required", "Access Denied")


class PageError(ValueError):
    """The page is not the expected Wiley page (blocked, missing or changed)."""


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _check(page_html: str) -> None:
    if any(m in page_html[:20000] for m in BLOCKED_MARKERS):
        raise PageError("Blocked page (Cloudflare check) instead of Wiley content")


def journal_code(ref: str) -> str:
    """The journal's code (its online ISSN without the dash, e.g. 15213773) from a URL or a bare code."""
    text = str(ref).strip()
    if re.fullmatch(r"\d{7}[\dXx]", text):
        return text.upper()
    if re.fullmatch(r"\d{4}-\d{3}[\dXx]", text):
        return text.replace("-", "").upper()
    match = re.search(r"/(?:toc|loi|journal)/(\d{7}[\dXx])", urlsplit(text).path if "://" in text else text)
    if not match:
        raise ValueError(f"No journal code in {ref!r}; use e.g. 15213773 or {BASE}/toc/15213773/current")
    return match.group(1).upper()


def toc_url(ref: str, page: int = 1) -> str:
    """Table-of-contents URL: /toc/<code>/current or /toc/<code>/<year>/<volume>/<issue>, with ?page=N."""
    text = str(ref).strip()
    path = urlsplit(text).path if "://" in text else ""
    match = re.match(r"^/toc/(\d{7}[\dXx])/(current|\d{4}/\d+/[\w-]+)/?$", path)
    base = f"{BASE}/toc/{match.group(1).upper()}/{match.group(2)}" if match else f"{BASE}/toc/{journal_code(text)}/current"
    return base + (f"?page={page}" if page > 1 else "")


def loi_url(ref: str, year: Optional[int] = None) -> str:
    """List-of-issues URL for a journal, optionally for one year."""
    code = journal_code(ref)
    return f"{BASE}/loi/{code}" + (f"/year/{int(year)}" if year else "")


def article_url(doi: str) -> str:
    """Article page for a DOI (10.1002/...) or a Wiley /doi/ URL."""
    text = str(doi).strip()
    if "://" in text:
        path = urlsplit(text).path
        match = re.match(r"^/doi/(?:abs/|full/|epdf/)?(10\.\d{4,9}/\S+)$", path)
        if not match:
            raise ValueError(f"Not a Wiley article URL: {doi}")
        text = match.group(1)
    if not re.match(r"^10\.\d{4,9}/\S+$", text):
        raise ValueError(f"Not a DOI: {doi}")
    return f"{BASE}/doi/{text}"


def _og_title(page_html: str) -> str:
    m = re.search(r'<meta property="og:title" content="([^"]*)"', page_html)
    return _html.unescape(m.group(1)).strip() if m else ""


def _canonical_issue(page_html: str) -> Dict:
    """Journal, volume and issue of a TOC page; 'current' resolves through the pagination or og:title."""
    title = _og_title(page_html)
    journal, volume, issue = None, None, None
    m = re.match(r"^(.*?):\s*Vol\s+(\S+),\s*No\s+(\S+)", title)
    if m:
        journal, volume, issue = m.group(1).strip(), m.group(2), m.group(3)
    elif title:
        journal = title.split(":")[0].strip()
    return {"journal": journal, "volume": volume, "issue": issue}


def parse_toc(page_html: str) -> Dict:
    """One page of an issue's table of contents: up to 20 articles plus the issue and the page count."""
    _check(page_html)
    if 'class="issue-item' not in page_html:
        raise PageError("No table of contents in the page")
    meta = _canonical_issue(page_html)
    block = re.search(r'class="[^"]*pagination__list"[\s\S]*?</ul>', page_html)
    links = re.findall(r'href="(/toc/[^"?]+)\?page=(\d+)"', block.group(0)) if block else []
    active = re.search(r'title="(\d+)" class="\s*active\s*"', _html.unescape(block.group(0))) if block else None
    page = int(active.group(1)) if active else 1
    last_page = max([page] + [int(n) for _, n in links])
    issue_path = links[0][0] if links else None
    rows: List[Dict] = []
    section = None
    for chunk in re.split(r'(?=<h3[^>]*class="toc__heading)|(?=<div class="issue-item">)', page_html):
        head = re.match(r'<h3[^>]*class="toc__heading[^"]*"[^>]*title="([^"]*)"', chunk)
        if head:
            section = _html.unescape(head.group(1)).strip().title()
            continue
        if not chunk.startswith('<div class="issue-item">'):
            continue
        link = re.search(r'class="issue-item__title[^"]*" href="/doi/([^"]+)">\s*<h2>([\s\S]*?)</h2>', chunk)
        if not link:
            continue
        access = re.search(r'<div class="doi-access">([^<]*)</div>', chunk)
        authors = [_text(a) for a in re.findall(r'<span class="author-style">([\s\S]*?)</span>', chunk)]
        number = re.search(r'class="hidden-sm hidden-xs"><span>([^<]+)</span>', chunk)
        published = re.search(r'class="ePubDate"[^>]*><span>[^<]*</span><span>([^<]+)</span>', chunk)
        doi = _html.unescape(link.group(1))
        rows.append({
            **meta,
            "section": section,
            "title": _text(link.group(2)),
            "doi": doi,
            "url": f"{BASE}/doi/{doi}",
            "access": access.group(1).strip().title() if access else None,
            "authors": authors,
            "author_count": len(authors),
            "article_number": number.group(1).strip() if number else None,
            "first_published": published.group(1).strip() if published else None,
            "page": page,
        })
    return {**meta, "page": page, "last_page": last_page,
            "issue_url": BASE + issue_path if issue_path else None, "articles": rows}


def parse_loi(page_html: str) -> List[Dict]:
    """Issues listed on a list-of-issues page: volume, issue, cover date and TOC URL."""
    _check(page_html)
    journal = re.search(r'<span class="journalTitle">,\s*([^<]+)</span>', page_html)
    out: List[Dict] = []
    seen = set()
    for m in re.finditer(r'<div class="loi__issue"><h4 class="parent-item"><a href="(/toc/[^"]+)"[^>]*>([^<]*)</a></h4>'
                         r'(?:<div class="coverDate"><label><span class="cover-date-value">([^<]*)</span>)?', page_html):
        path = m.group(1)
        if path in seen:
            continue
        seen.add(path)
        parts = re.match(r"/toc/\w+/(\d{4})/(\d+)/([\w-]+)", path)
        out.append({
            "journal": _html.unescape(journal.group(1)).strip() if journal else None,
            "year": int(parts.group(1)) if parts else None,
            "volume": parts.group(2) if parts else None,
            "issue": parts.group(3) if parts else None,
            "cover_date": (m.group(3) or "").strip() or None,
            "url": BASE + path,
        })
    if not out and "loi__issues" not in page_html:
        raise PageError("No list of issues in the page")
    return out


def _metas(page_html: str, name: str) -> List[str]:
    return [_html.unescape(v).strip() for v in re.findall(r'<meta name="' + re.escape(name) + r'" content="([^"]*)"', page_html)]


def parse_article(page_html: str) -> Dict:
    """Bibliographic metadata from an article page's citation_* meta tags (no abstract, no full text)."""
    _check(page_html)
    doi = _metas(page_html, "citation_doi")
    if not doi:
        raise PageError("No citation metadata in the page (missing article or changed layout)")
    one = lambda n: (_metas(page_html, n) or [None])[0]
    authors = _metas(page_html, "citation_author")
    date = one("citation_publication_date")
    online = one("citation_online_date")
    return {
        "doi": doi[0],
        "title": one("citation_title"),
        "journal": one("citation_journal_title"),
        "issn": one("citation_issn"),
        "volume": one("citation_volume"),
        "issue": one("citation_issue"),
        "article_number": one("citation_firstpage"),
        "publication_date": date.replace("/", "-") if date else None,
        "online_date": online.replace("/", "-") if online else None,
        "publisher": one("citation_publisher"),
        "authors": authors,
        "author_count": len(authors),
        "open_full_text": bool(_metas(page_html, "citation_fulltext_world_readable")),
        "url": f"{BASE}/doi/{doi[0]}",
    }
