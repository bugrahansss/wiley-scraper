"""Scrape Wiley Online Library issue tables of contents, lists of issues and article metadata (titles, authors, DOIs, access type) with Python."""

from .client import ScrapeError, WileyScraper
from .parser import (
    ARTICLE_FIELDS, ISSUE_FIELDS, TOC_FIELDS, PageError, article_url, journal_code, loi_url,
    parse_article, parse_loi, parse_toc, toc_url,
)

__version__ = "0.1.0"

__all__ = [
    "WileyScraper", "ScrapeError", "PageError", "TOC_FIELDS", "ISSUE_FIELDS", "ARTICLE_FIELDS",
    "article_url", "journal_code", "loi_url", "parse_article", "parse_loi", "parse_toc", "toc_url",
]
