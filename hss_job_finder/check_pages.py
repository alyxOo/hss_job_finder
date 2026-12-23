"""Aufruf: python -m hss_job_finder.check_pages ADRESSE [ADRESSE ...]
          python -m hss_job_finder.check_pages --sources "Cornelsen; HateAid"

Zeigt, was das Tool auf einer Seite sieht, bevor sie als Quelle in die config.yaml kommt: Antwort, robots.txt, Links zu
Stellen, eingebettete Portale und Feeds. --sources liest Einträge der config.yaml wie ein Lauf und zeigt ihre Stellen.
Über den Workflow "Seiten prüfen" läuft das auf GitHub, denn manche Seiten antworten einem Rechenzentrum anders als dem
eigenen Rechner. Jede Adresse bekommt einen Abruf und einen für robots.txt.
"""
from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from . import details, facts, filters as job_filter
from .cli import load_config
from .model import Job, normalize_text
from .net import USER_AGENT, Net
from .sources import pages

JOBS = re.compile(r"stelle|\bjobs?\b|/jobs?|vacan|vacat|vacature|karriere|career|ausschreib|bewerb|position|offre|empleo|[mwd]/[mwd]/[mwdx]", re.I)
MAX_LINKS = 60
MAX_HEADINGS = 25
MAX_TEXT = 700
SAMPLE_ADS = 2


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
    """Zeilen für die Ausgabe: Titel, Überschriften, eingebettete Portale, Feeds, Anzeigen als Daten und die Links zu Stellen."""
    soup = BeautifulSoup(html, "lxml")
    anchors = [(normalize_text(a.get_text(" ")) or normalize_text(a.get("title") or a.get("aria-label") or ""),
                urljoin(url, a["href"]).split("#")[0]) for a in soup.find_all("a", href=True)]
    links = list(dict.fromkeys((text[:110], href) for text, href in anchors
                               if href != url.split("#")[0] and (JOBS.search(f"{text} {urlparse(href).path}") or href.lower().endswith(".pdf"))))
    lines = [f"Titel: {normalize_text(soup.title.get_text()) if soup.title else ''}", f"{len(anchors)} Links, {len(links)} davon zu Stellen"]
    headings = dict.fromkeys(normalize_text(h.get_text(" "))[:90] for h in soup.find_all(["h1", "h2", "h3", "h4"])
                             if not h.find_parent(["nav", "footer"]))
    headings.pop("", None)
    if headings:
        lines.append("Überschriften: " + " / ".join(list(headings)[:MAX_HEADINGS]))
    h1 = soup.find("h1")
    if h1 is not None:  # zeigt, warum ein Text fehlt: Köpfe, Formulare und Menüs liest das Tool nicht mit
        lines.append("h1 steht in: " + " > ".join(reversed([el.name for el in h1.parents if el.name not in ("html", "[document]")])))
    lines += [f"eingebettet: {urljoin(url, f['src'])}" for f in soup.find_all("iframe", src=True)][:5]
    lines += [f"Feed: {urljoin(url, f['href'])}" for f in soup.select('link[type*="rss"][href], link[type*="atom"][href]')][:5]
    postings = html.count('"JobPosting"')
    if postings:
        lines.append(f"{postings} Anzeigen als JobPosting-Daten im Quelltext")
    lines += [f"- {text} | {href}" for text, href in links[:MAX_LINKS]]
    read = " ".join(details.page_text(Job(source="", title="", url=url), html).split())
    if len(read) < details.SHORT_NOTICE:  # kurze Meldung: Wo liegt die Anzeige selbst?
        listed = {href for _, href in links}
        inside = [(normalize_text(a.get_text(" "))[:60], urljoin(url, a["href"]).split("#")[0]) for a in soup.find_all("a", href=True)
                  if not a.find_parent(["nav", "footer", "header"])]
        lines += [f"im Text: {text} | {href}" for text, href in dict.fromkeys(inside) if href not in listed and href != url.split("#")[0]][:20]
    return lines + [f"Text, wie ihn das Tool liest, {len(read)} Zeichen: {read[:MAX_TEXT]}"]


def look_at(url: str, net: Net) -> Iterator[str]:
    """Eine Adresse, die noch nicht in der config.yaml steht."""
    yield f"== {url}"
    try:
        response = net.get(url)
    except Exception as e:  # noqa: BLE001  jede Adresse für sich
        yield f"nicht abrufbar: {type(e).__name__}: {str(e)[:200]}"
        return
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        response.encoding = response.apparent_encoding
    yield f"HTTP {response.status_code}, {response.url}, {robots_allow(net, response.url)}, {len(response.text)} Zeichen"
    yield from describe(response.text, response.url)


def try_sources(names: str, net: Net, cfg: dict) -> Iterator[str]:
    """Einträge der config.yaml, deren Name einen der Teile enthält (mit ";" getrennt): ihre Stellen mit Ort und Bereichen,
    + heißt passt, - fällt weg. Dazu die ersten Anzeigen, damit man sieht, ob das Tool auch ihren Text lesen kann."""
    parts = [n.strip().lower() for n in names.split(";") if n.strip()]
    for entry in cfg["sources"]["pages"]["list"]:
        if not any(p in entry["name"].lower() for p in parts):
            continue
        yield f"== {entry['name']}"
        if entry.get("browser_only"):
            yield "liest nur das lokale Skript"
            continue
        try:
            found = pages.watch(net, entry, {})
        except Exception as e:  # noqa: BLE001  jeder Eintrag für sich
            yield f"nicht abrufbar: {type(e).__name__}: {str(e)[:200]}"
            continue
        kept = [s for s in found if job_filter.score(s, (cfg.get("filter") or {}).get("exclude") or [], cfg.get("areas") or [])]
        yield f"{len(found)} Stellen, {len(kept)} davon passen"
        for s in found:
            yield f"{'+' if s in kept else '-'} {s.title} | {s.place} | {', '.join(s.areas) if s in kept else ''} | {s.url}"
            if s in kept and s.context:
                yield f"  Kurztext: {s.context[:200]}"
        for s in (kept or found)[:SAMPLE_ADS]:
            try:
                text = details.fetch_text(net, s)
                yield f"Anzeige gelesen, {len(text)} Zeichen: {normalize_text(text)[:300]} ({s.url})"
                facts.from_text(s, text, bool(text))
                kind, evidence = next(iter(s.degree_fit.values()), ("", ""))
                yield (f"  daraus: Frist {s.deadline or 'keine'}, verlangt {', '.join(s.requirements) or 'nichts'}, "
                       f"Studium {kind or 'nicht genannt'}{f' ({evidence})' if evidence else ''}")
            except Exception as e:  # noqa: BLE001
                yield f"Anzeige nicht lesbar: {type(e).__name__}: {str(e)[:150]} ({s.url})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zeigt, was das Tool auf einer Seite sieht.")
    parser.add_argument("urls", nargs="*", help="Adressen, auch mehrere in einem Argument mit Leerzeichen getrennt")
    parser.add_argument("--sources", default="", help='Einträge der config.yaml, Namensteile mit ";" getrennt')
    parser.add_argument("--config", type=Path, help="Pfad zur config.yaml")
    args = parser.parse_args(argv)
    net = Net(pause=1.0, attempts=1)
    for url in " ".join(args.urls).split():
        for line in look_at(url, net):
            print(line if line.startswith("==") else f"   {line}", flush=True)
    if args.sources.strip():
        for line in try_sources(args.sources, net, load_config(args.config)[0]):
            print(line if line.startswith("==") else f"   {line}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
