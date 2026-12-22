# wiley-scraper

[![PyPI](https://img.shields.io/pypi/v/wiley-scraper)](https://pypi.org/project/wiley-scraper/)
[![Python](https://img.shields.io/pypi/pyversions/wiley-scraper)](https://pypi.org/project/wiley-scraper/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A Python scraper for [Wiley Online Library](https://onlinelibrary.wiley.com) journal pages. Three jobs:

- **Table of contents:** every article of an issue, the current one by default: section, title, DOI, URL, access label (Open Access, Free Access or none), authors, article number and first-published date, 20 per page.
- **List of issues:** a journal's issues for a year, with volume, issue, cover date and TOC URL.
- **Article metadata:** the `citation_*` meta tags of an article page: title, journal, ISSN, volume, issue, article number, publication and online dates, publisher, authors and whether the full text is open.

Output as Python dicts, JSON or CSV. Bibliographic metadata only: no abstracts, no full text, no PDFs.

```bash
pip install wiley-scraper
```

## Before you scrape: Wiley reserves text and data mining

Wiley publishes a TDM reservation for the whole site: [`/.well-known/tdmrep.json`](https://onlinelibrary.wiley.com/.well-known/tdmrep.json) has `"tdm-reservation": 1`, and its policy grants mining only with Wiley's consent (TDM@wiley.com) or for scientific research under Article 3 of the EU DSM Directive. Read it, and Wiley's terms of use, before you run this, and get consent where your use needs it. For large-scale bibliographic data, Crossref's open API is often the better source. This is not legal advice.

## Why a plain request fails

| Request | Result |
| --- | --- |
| `requests.get(...)` | 403, Cloudflare "Just a moment..." page |
| Scrape.do, default | 200, the full server-rendered page (0.3 MB for a TOC page) in 8 to 20 seconds |

Pages are fetched through the [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=wiley-scraper) API, 1 credit per page. The first attempt sometimes comes back as a 502 (not charged); the client retries.

## Where the data is

The pages are server-rendered HTML, no JSON blob:

- **TOC:** each article is a `div.issue-item` under a `h3.toc__heading` section title. Inside: `a.issue-item__title` (DOI in the href, title in the `h2`), `span.author-style` per author, `div.doi-access` for the access label, the article number and the `ePubDate` "First Published" date. Journal, volume and issue come from `og:title` ("Advanced Materials: Vol 38, No 71").
- **Paging:** 20 articles per page, `?page=2`, `?page=3`; the pagination links also give the issue's real URL when you start from `/toc/<code>/current`.
- **Article:** `citation_title`, `citation_author`, `citation_doi`, `citation_publication_date` and the other `citation_*` tags in the head.

## Quick start

```python
from wiley_scraper import WileyScraper

wl = WileyScraper(token="YOUR_SCRAPEDO_TOKEN")  # or set SCRAPEDO_TOKEN

articles = wl.toc("15213773")                    # current issue of a journal (code = online ISSN without the dash)
for a in articles[:3]:
    print(a["section"], a["access"], a["doi"], a["author_count"])

issues = wl.issues("15213773", year=2026)         # list of issues
meta = wl.article("10.1002/adma.75711")           # one article's citation metadata
```

### Command line

```bash
export SCRAPEDO_TOKEN=your_token

wiley-scraper toc 15213773 -f csv -o current_issue.csv
wiley-scraper toc "https://onlinelibrary.wiley.com/toc/15213773/2026/65/40" -f csv -o issue40.csv
wiley-scraper issues 15213773 --year 2026 -f csv -o issues.csv
wiley-scraper article -i dois.txt -f csv -o articles.csv
```

### Output

TOC row (from the fictional test page in [`tests/fixtures`](tests/fixtures/toc_page1.html)):

```json
{
  "journal": "Example Journal",
  "volume": "1",
  "issue": "2",
  "section": "Research Article",
  "title": "Example Study 0 of Sample Materials",
  "doi": "10.0000/example.0",
  "url": "https://onlinelibrary.wiley.com/doi/10.0000/example.0",
  "access": "Open Access",
  "authors": ["Example Author 0a", "Example Author 0b"],
  "author_count": 2,
  "article_number": "e100",
  "first_published": "01 December 2026",
  "page": 1
}
```

## Traps

- **No label is not "closed".** `access` is `Open Access`, `Free Access` or `None`. `None` usually means subscription, but the label is all the page shows; check the article's `open_full_text` (from `citation_fulltext_world_readable`) when it matters.
- **First published is not the issue date.** Articles go online weeks before the print issue: in the Angewandte issue dated 21 December 2026, 78 of 86 articles were first published in November.
- **`current` moves.** `/toc/<code>/current` points at a different issue every week; store `volume` and `issue`, and page with the issue's own URL (the client does this for you).
- **Covers and frontispieces are articles too.** Sections like Cover, Frontispiece and Issue Information have DOIs; filter on `section` if you only want research.

## Using it responsibly

Read the TDM reservation above first. The scraper only requests paths robots.txt allows (`/toc/`, `/loi/`, `/doi/`, never `/search` or `/action`), 2 seconds apart (robots.txt: `Crawl-delay: 1`), and reads bibliographic metadata only. Keep volumes modest.

## Run it with Scrape.do

Every page is one Scrape.do call at 1 credit: no proxy pool to run, no Cloudflare check to work around, no browser to host. [Get 1000 free credits and start scraping with Scrape.do](https://dashboard.scrape.do/sign-up?utm_source=github&utm_medium=readme&utm_campaign=wiley-scraper).

Also: [Apify actor](https://apify.com/scrapedo/wiley-scraper) (no code) · [Hugging Face Space](https://huggingface.co/spaces/bugrahans/wiley-scraper) (demo).

## License

MIT
