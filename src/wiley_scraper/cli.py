"""Command line entry point.

    wiley-scraper toc 15213773 -f csv -o anie.csv                    # current issue
    wiley-scraper toc "https://onlinelibrary.wiley.com/toc/15213773/2026/65/40" -f csv -o issue40.csv
    wiley-scraper issues 15213773 --year 2026
    wiley-scraper article 10.1002/anie.202500001 [DOI ...] | -i dois.txt
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List, Optional

from . import __version__
from .client import TOKEN_ENV, ScrapeError, WileyScraper
from .parser import ARTICLE_FIELDS, ISSUE_FIELDS, TOC_FIELDS, PageError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wiley-scraper", description="Scrape Wiley Online Library issue tables of contents, lists of issues and article metadata into JSON or CSV.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("toc", help="Articles of an issue (the current issue by default)")
    t.add_argument("ref", help="A journal code (15213773), ISSN (1521-3773) or /toc/ URL")
    t.add_argument("--max-pages", type=int, default=50, help="Most TOC pages to read (20 articles, 1 credit each)")
    i = sub.add_parser("issues", help="List of a journal's issues for one year")
    i.add_argument("ref")
    i.add_argument("--year", type=int, help="Year (default: the latest)")
    a = sub.add_parser("article", help="Bibliographic metadata of articles by DOI")
    a.add_argument("dois", nargs="*")
    a.add_argument("-i", "--input", help="Text file with one DOI or article URL per line")
    for p in (t, i, a):
        p.add_argument("-t", "--token", help=f"Scrape.do API token (default: ${TOKEN_ENV})")
        p.add_argument("--delay", type=float, default=2.0, help="Seconds between requests (robots.txt: Crawl-delay 1)")
        p.add_argument("-f", "--format", choices=("json", "csv"), default="json")
        p.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def _write(rows, fields, fmt, stream) -> None:
    if fmt == "csv":
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "; ".join(v) if isinstance(v, list) else v for k, v in row.items()})
    else:
        json.dump(rows, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        wl = WileyScraper(token=args.token, delay=args.delay)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    rows: List[dict] = []
    failures = 0
    try:
        if args.command == "toc":
            fields = TOC_FIELDS
            rows.extend(wl.iter_toc(args.ref, max_pages=args.max_pages))
        elif args.command == "issues":
            fields = ISSUE_FIELDS
            rows.extend(wl.issues(args.ref, args.year))
        else:
            fields = ARTICLE_FIELDS
            refs = list(args.dois)
            if args.input:
                with open(args.input, encoding="utf-8") as handle:
                    refs.extend(line.strip() for line in handle if line.strip() and not line.startswith("#"))
            for ref in refs:
                try:
                    rows.append(wl.article(ref))
                except (ScrapeError, PageError, ValueError) as exc:
                    failures += 1
                    print(f"{ref}: {exc}", file=sys.stderr)
    except (ScrapeError, PageError, ValueError) as exc:
        failures += 1
        print(exc, file=sys.stderr)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            _write(rows, fields, args.format, handle)
    else:
        _write(rows, fields, args.format, sys.stdout)
    print(f"{len(rows)} rows, {wl.requests} requests", file=sys.stderr)
    return 1 if failures and not rows else 0


if __name__ == "__main__":
    sys.exit(main())
