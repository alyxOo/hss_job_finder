"""Aufruf: python -m hss_job_finder.check_pages ADRESSE [ADRESSE ...]

Zeigt, was das Tool auf einer Seite sieht, bevor sie als Quelle in die config.yaml kommt: Antwort, robots.txt, Links zu
Stellen, eingebettete Portale und Feeds. Über den Workflow "Seiten prüfen" läuft das auf GitHub, denn manche Seiten antworten
einem Rechenzentrum anders als dem eigenen Rechner. Jede Adresse bekommt einen Abruf und einen für robots.txt.
"""
from __future__ import annotations

import re
import sys
from urllib import robotparser
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .model import normalize_text
from .net import USER_AGENT, Net

JOBS = re.compile(r"stelle|\bjobs?\b|/jobs?|vacan|vacat|karriere|career|ausschreib|bewerb|position|offre|empleo|[mwd]/[mwd]/[mwdx]", re.I)
MAX_LINKS = 60


def robots_allow(net: Net, url: str) -> str:
    parts = urlparse(url)
    try:
        text = net.text(f"{parts.scheme}://{parts.netloc}/robots.txt")
    except Exception as e:  # noqa: BLE001
        return f"keine robots.txt ({type(e).__name__})"
    parser = robotparser.RobotFileParser()
    parser.parse(text.splitlines())
    return "robots.txt erlaubt" if parser.can_fetch(USER_AGENT, url) else "robots.txt VERBIETET"


def describe(html: str, url: str) -> list[str]:
    """Zeilen für die Ausgabe: Titel, eingebettete Portale, Feeds, Anzeigen als Daten und die Links zu Stellen."""
    soup = BeautifulSoup(html, "lxml")
    anchors = [(normalize_text(a.get_text(" ")) or normalize_text(a.get("title") or a.get("aria-label") or ""), urljoin(url, a["href"]))
               for a in soup.find_all("a", href=True)]
    links = list(dict.fromkeys((text[:110], href.split("#")[0]) for text, href in anchors if JOBS.search(f"{text} {urlparse(href).path}")))
    lines = [f"Titel: {normalize_text(soup.title.get_text()) if soup.title else ''}", f"{len(anchors)} Links, {len(links)} davon zu Stellen"]
    lines += [f"eingebettet: {urljoin(url, f['src'])}" for f in soup.find_all("iframe", src=True)][:5]
    lines += [f"Feed: {urljoin(url, f['href'])}" for f in soup.select('link[type*="rss"][href], link[type*="atom"][href]')][:5]
    postings = html.count('"JobPosting"')
    if postings:
        lines.append(f"{postings} Anzeigen als JobPosting-Daten im Quelltext")
    lines += [f"- {text} | {href}" for text, href in links[:MAX_LINKS]]
    return lines


def main(argv: list[str] | None = None) -> int:
    net = Net(pause=1.0, attempts=1)
    for url in " ".join(sys.argv[1:] if argv is None else argv).split():
        print(f"\n== {url}")
        try:
            response = net.get(url)
        except Exception as e:  # noqa: BLE001  jede Adresse für sich
            print(f"   nicht abrufbar: {type(e).__name__}: {str(e)[:200]}")
            continue
        if not response.encoding or response.encoding.lower() == "iso-8859-1":
            response.encoding = response.apparent_encoding
        print(f"   HTTP {response.status_code}, {response.url}, {robots_allow(net, response.url)}, {len(response.text)} Zeichen")
        for line in describe(response.text, response.url):
            print(f"   {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
