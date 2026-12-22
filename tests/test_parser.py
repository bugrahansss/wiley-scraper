import os

import pytest

from wiley_scraper import (
    PageError, WileyScraper, article_url, journal_code, loi_url, parse_article, parse_loi, parse_toc, toc_url,
)
from wiley_scraper.client import ScrapeError

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
B = "https://onlinelibrary.wiley.com"


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as handle:
        return handle.read()


def test_urls():
    assert journal_code("1521-3773") == "15213773" and journal_code(f"{B}/toc/15213773/current") == "15213773"
    assert toc_url("15213773") == f"{B}/toc/15213773/current"
    assert toc_url(f"{B}/toc/15213773/2026/65/40", 3) == f"{B}/toc/15213773/2026/65/40?page=3"
    assert loi_url("15213773", 2025) == f"{B}/loi/15213773/year/2025"
    assert article_url(f"{B}/doi/full/10.1002/adma.75711") == f"{B}/doi/10.1002/adma.75711"
    assert article_url("10.1002/adma.75711") == f"{B}/doi/10.1002/adma.75711"
    with pytest.raises(ValueError):
        article_url("not-a-doi")
    with pytest.raises(ValueError):
        journal_code(f"{B}/search/whatever")


def test_parse_toc():
    page = parse_toc(load("toc_page1.html"))
    assert page["journal"] == "Example Journal" and page["volume"] == "1" and page["issue"] == "2"
    assert page["page"] == 1 and page["last_page"] == 2 and page["issue_url"] == f"{B}/toc/00000000/2026/1/2"
    rows = page["articles"]
    assert len(rows) == 3
    first = rows[0]
    assert first["title"] == "Example Study 0 of Sample Materials"
    assert first["section"] == "Research Article" and first["access"] == "Open Access"
    assert first["authors"] == ["Example Author 0a", "Example Author 0b"] and first["author_count"] == 2
    assert first["article_number"] == "e100" and first["first_published"] == "01 December 2026"
    assert first["url"] == f"{B}/doi/10.0000/example.0"
    assert rows[2]["access"] is None


def test_parse_loi_and_article():
    issues = parse_loi(load("loi.html"))
    assert [i["issue"] for i in issues] == ["2", "1"] and issues[0]["cover_date"] == "2 June 2026"
    assert issues[0]["journal"] == "Example Journal" and issues[0]["year"] == 2026
    meta = parse_article(load("article.html"))
    assert meta["doi"] == "10.0000/example.0" and meta["publication_date"] == "2026-06-02"
    assert meta["authors"] == ["Example Author 0a", "Example Author 0b"] and meta["open_full_text"] is True


def test_blocked():
    for parse in (parse_toc, parse_loi, parse_article):
        with pytest.raises(PageError):
            parse(load("blocked.html"))


class FakeResponse:
    def __init__(self, text, status=200):
        self.content = text.encode("utf-8")
        self.status_code = status


class FakeSession:
    def __init__(self, pages):
        self.pages = pages
        self.urls = []

    def get(self, url, params=None, timeout=None):
        self.urls.append(params["url"])
        return self.pages.pop(0)


def test_iter_toc_resolves_current_and_retries_502():
    session = FakeSession([FakeResponse("", 502), FakeResponse(load("toc_page1.html")), FakeResponse(load("toc_page2.html"))])
    wl = WileyScraper(token="x", delay=0, session=session)
    rows = wl.toc("00000000")
    assert len(rows) == 4 and wl.requests == 3
    assert session.urls[0].endswith("/toc/00000000/current")
    assert session.urls[2] == f"{B}/toc/00000000/2026/1/2?page=2"


def test_errors():
    wl = WileyScraper(token="x", delay=0, retries=0, session=FakeSession([FakeResponse("", 404)]))
    with pytest.raises(ScrapeError):
        wl.fetch(f"{B}/doi/10.0000/missing")
    with pytest.raises(ValueError):
        WileyScraper(token="")
