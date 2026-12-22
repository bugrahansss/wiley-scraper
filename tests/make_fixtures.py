"""Build small fictional Wiley Online Library pages for the tests (Example Journal, Examplewerk authors).

The markup copies the real pages' class names; every title, name and DOI is made up.
"""

import os

HERE = os.path.join(os.path.dirname(__file__), "fixtures")


def item(doi, title, authors, access=None, number="e100", date="01 December 2026"):
    lock = (f'<div class="pull-left"><div class="doi-access-wrapper"><div class="free-access access-type">'
            f'<div class="doi-access">{access}</div></div></div></div>') if access else ""
    names = "".join(f'<span class="comma__item"><a href="/authored-by/x"><span class="author-style">\n {a}</span></a></span>' for a in authors)
    return (f'<div class="issue-item">{lock}<a class="issue-item__title visitable" href="/doi/{doi}">\n'
            f'   <h2>{title}</h2></a><div class="loa"><div class="comma__list">{names}</div></div>'
            f'<ul class="rlist--inline separator issue-item__details"><li class="hidden-sm hidden-xs"><span>{number}</span></li>'
            f'<li class="ePubDate"><span>First Published: </span><span>{date}</span></li></ul></div>')


def toc(page, items, last=2):
    links = "".join(f'<li><a title="{n}" class="{"&#xA; active&#xA; " if n == page else ""}" '
                    f'href="/toc/00000000/2026/1/2?page={n}">{n}</a></li>' for n in range(1, last + 1))
    return ('<html><head><meta property="og:title" content=" Example Journal: Vol 1, No 2"></head><body>'
            '<div class="table-of-content"><div class="issue-items-container">'
            '<h3 id="h1" class="toc__heading section__header" title="RESEARCH ARTICLE">RESEARCH ARTICLE</h3>'
            + "".join(items) + f'</div></div><div class="pagination"><ul class="rlist--inline pagination__list">{links}</ul></div></body></html>')


def main():
    os.makedirs(HERE, exist_ok=True)
    page1 = [item(f"10.0000/example.{n}", f"Example Study {n} of <i>Sample</i> Materials",
                  [f"Example Author {n}a", f"Example Author {n}b"], access=["Open Access", "Free Access", None][n % 3],
                  number=f"e10{n}") for n in range(3)]
    page2 = [item("10.0000/example.9", "Example Study 9", ["Example Author 9a"], number="e109")]
    loi = ('<html><body><h3 class="intro">2026 - Volume 1<span class="journalTitle">, Example Journal</span></h3><ul class="rlist loi__issues">'
           + "".join(f'<li class="card"><div class="loi__issue"><h4 class="parent-item"><a href="/toc/00000000/2026/1/{n}" class="visitable">Volume 1, Issue {n}</a></h4>'
                     f'<div class="coverDate"><label><span class="cover-date-value">{n} June 2026</span></label></div></div></li>' for n in (2, 1))
           + '</ul></body></html>')
    article = ('<html><head><meta name="citation_title" content="Example Study 0 of Sample Materials">'
               '<meta name="citation_author" content="Example Author 0a"><meta name="citation_author" content="Example Author 0b">'
               '<meta name="citation_journal_title" content="Example Journal"><meta name="citation_issn" content="0000-0000">'
               '<meta name="citation_volume" content="1"><meta name="citation_issue" content="2"><meta name="citation_firstpage" content="e100">'
               '<meta name="citation_publication_date" content="2026/06/02"><meta name="citation_online_date" content="2026/05/20">'
               '<meta name="citation_doi" content="10.0000/example.0"><meta name="citation_publisher" content="Example Publisher">'
               '<meta name="citation_fulltext_world_readable" content=""></head><body></body></html>')
    files = {"toc_page1.html": toc(1, page1), "toc_page2.html": toc(2, page2), "loi.html": loi, "article.html": article,
             "blocked.html": "<html><head><title>Just a moment...</title></head><body>cf-chl</body></html>"}
    for name, text in files.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8") as handle:
            handle.write(text)


if __name__ == "__main__":
    main()
