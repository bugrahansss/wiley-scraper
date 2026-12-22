"""Read a journal's current issue and summarise it by section and access label.

    SCRAPEDO_TOKEN=... python examples/issue_summary.py 15213773
"""

import collections
import statistics
import sys

from wiley_scraper import WileyScraper

journal = sys.argv[1] if len(sys.argv) > 1 else "15213773"
wl = WileyScraper()
rows = wl.toc(journal)
print(f"{rows[0]['journal']}, Vol {rows[0]['volume']}, No {rows[0]['issue']}: {len(rows)} articles")
for section, n in collections.Counter(r["section"] for r in rows).most_common():
    print(f"  {n:3}  {section}")
for label, n in collections.Counter(r["access"] or "no label" for r in rows).most_common():
    print(f"  {n:3}  {label}")
print(f"median authors per article: {statistics.median(r['author_count'] for r in rows)}")
print(f"{wl.requests} requests", file=sys.stderr)
