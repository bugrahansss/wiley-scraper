"""Fetch Wiley Online Library pages through the Scrape.do API.

Wiley sits behind Cloudflare: a plain request gets a 403 "Just a moment..." page.
Through Scrape.do the full server-rendered page comes back for 1 credit; the first
attempt sometimes fails with a 502 (not charged), so the client retries.
robots.txt sets Crawl-delay: 1; this client waits 2 seconds between requests and
only requests allowed paths (/toc/, /loi/, /doi/), never /search or /action.
"""

from __future__ import annotations

import os
import time
from typing import Dict, Iterator, List, Optional

import requests

from .parser import PageError, article_url, loi_url, parse_article, parse_loi, parse_toc, toc_url

API_URL = "https://api.scrape.do/"
TOKEN_ENV = "SCRAPEDO_TOKEN"


class ScrapeError(RuntimeError):
    """Raised when a page cannot be fetched."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class WileyScraper:
    """Issue tables of contents, lists of issues and article metadata from onlinelibrary.wiley.com.

    >>> wl = WileyScraper(token="YOUR_SCRAPEDO_TOKEN")
    >>> articles = wl.toc("https://onlinelibrary.wiley.com/toc/15213773/current")
    >>> issues = wl.issues("15213773", year=2026)
    >>> meta = wl.article("10.1002/anie.202500001")
    """

    def __init__(self, token: Optional[str] = None, delay: float = 2.0, timeout: float = 120.0,
                 retries: int = 3, session: Optional[requests.Session] = None):
        self.token = token or os.environ.get(TOKEN_ENV, "")
        if not self.token:
            raise ValueError(f"A Scrape.do API token is required. Pass token=... or set {TOKEN_ENV}.")
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.retries = max(0, retries)
        self.session = session or requests.Session()
        self.requests = 0
        self._last = 0.0

    def fetch(self, url: str) -> str:
        """HTML of ``url`` through Scrape.do. A 404 is the site's answer and is not retried."""
        last_error: Optional[ScrapeError] = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if self._last and wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.requests += 1
            try:
                response = self.session.get(API_URL, params={"token": self.token, "url": url}, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = ScrapeError(f"Request failed: {exc}")
            else:
                if response.status_code == 200 and response.content:
                    return response.content.decode("utf-8", errors="replace")
                last_error = ScrapeError(f"Request failed with status {response.status_code}", response.status_code)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    break
            if attempt < self.retries:
                time.sleep(1 + attempt)
        assert last_error is not None
        raise last_error

    def _parsed(self, url: str, parse):
        last: Optional[Exception] = None
        for _ in range(2):  # a rare Cloudflare page slips through; one retry
            try:
                return parse(self.fetch(url))
            except PageError as exc:
                last = exc
        raise last

    def toc_page(self, ref: str, page: int = 1) -> Dict:
        """One page (20 articles) of an issue's table of contents."""
        return self._parsed(toc_url(ref, page), parse_toc)

    def iter_toc(self, ref: str, max_pages: int = 50) -> Iterator[Dict]:
        """Every article of an issue, page by page. 'current' is resolved to the issue's own URL after page 1."""
        first = self.toc_page(ref, 1)
        yield from first["articles"]
        base = first.get("issue_url") or ref
        for number in range(2, min(first["last_page"], max(1, max_pages)) + 1):
            page = self.toc_page(base, number)
            if page["page"] != number or not page["articles"]:
                break
            yield from page["articles"]

    def toc(self, ref: str, **kwargs) -> List[Dict]:
        return list(self.iter_toc(ref, **kwargs))

    def issues(self, ref: str, year: Optional[int] = None) -> List[Dict]:
        """Issues of a journal (the latest year by default, or one given year)."""
        return self._parsed(loi_url(ref, year), parse_loi)

    def article(self, doi: str) -> Dict:
        """Bibliographic metadata of one article from its citation_* meta tags."""
        return self._parsed(article_url(doi), parse_article)
