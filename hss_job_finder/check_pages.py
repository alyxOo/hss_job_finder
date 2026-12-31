"""Aufruf: python -m hss_job_finder.check_pages ADRESSE [ADRESSE ...]
          python -m hss_job_finder.check_pages --sources "Cornelsen; HateAid"
          python -m hss_job_finder.check_pages --terms "Kursleitung; Stadtteilmanagement @Berlin; docent Duits @Netherlands"

Zeigt, was das Tool auf einer Seite sieht, bevor sie als Quelle in die config.yaml kommt: Antwort, robots.txt, Links zu
Stellen, eingebettete Portale und Feeds. --sources liest Einträge der config.yaml und der career_pages.yaml wie ein Lauf und
zeigt ihre Stellen.
--final liest dazu alle passenden Anzeigen und zeigt, welche Stellen am Ende auf der Seite stünden.
--browser liest in Chrome wie das Skript auf dem eigenen Rechner, für Listen, die erst per JavaScript erscheinen.
--terms probiert Suchbegriffe bei Arbeitsagentur und Indeed aus, bevor sie in die config.yaml kommen: + heißt passt, - fällt weg.
--around zeigt den Quelltext rund um ein Wort (regulärer Ausdruck), wenn der Aufbau einer Liste zählt.
Über den Workflow "Seiten prüfen" läuft das auf GitHub, denn manche Seiten antworten einem Rechenzentrum anders als dem
eigenen Rechner. Jede Adresse bekommt einen Abruf und einen für robots.txt.
"""
from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from . import details, facts, filters as job_filter
from .cli import load_config, run
from .model import Job, normalize_text
from .net import Net, decode
from .robots import Robots
from .sources import arbeitsagentur, career_pages, indeed, pages

JOBS = re.compile(r"stelle|\bjobs?\b|/jobs?|vacan|vacat|vacature|karriere|career|ausschreib|bewerb|position|offre|empleo|[mwd]/[mwd]/[mwdx]", re.I)
MAX_LINKS = 60
MAX_HEADINGS = 25
MAX_TEXT = 700
MAX_MISSES = 60  # so viele unpassende Titel je Suchbegriff zeigen
SAMPLE_ADS = 2
AROUND = (500, 1500)  # Zeichen Quelltext vor und hinter dem gesuchten Wort


def robots_allow(net: Net, url: str) -> str:
    parts = urlparse(url)
    try:
        text = net.text(f"{parts.scheme}://{parts.netloc}/robots.txt")
    except Exception as e:  # noqa: BLE001
        return f"keine robots.txt ({type(e).__name__})"
    return "robots.txt erlaubt" if Robots(text).allows(url) else "robots.txt VERBIETET"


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


def source_around(html: str, pattern: str) -> list[str]:
    """Quelltext rund um den ersten Treffer jedes gesuchten Worts ("a|b" sind zwei Wörter), in einer Zeile je Wort."""
    lines = []
    for word in filter(None, pattern.split("|")):
        hit = re.search(word, html)
        if hit:
            lines.append(f"Quelltext bei {word}: {' '.join(html[max(0, hit.start() - AROUND[0]):hit.end() + AROUND[1]].split())}")
    return lines


def look_at(url: str, net: Net, around: str = "") -> Iterator[str]:
    """Eine Adresse, die noch nicht in der config.yaml steht."""
    yield f"== {url}"
    try:
        response = net.get(url)
    except Exception as e:  # noqa: BLE001  jede Adresse für sich
        yield f"nicht abrufbar: {type(e).__name__}: {str(e)[:200]}"
        return
    text = decode(response)
    yield f"HTTP {response.status_code}, {response.url}, {robots_allow(net, response.url)}, {len(text)} Zeichen"
    yield from describe(text, response.url)
    yield from source_around(text, around)


def chosen(names: str, cfg: dict) -> list[dict]:
    """Einträge der config.yaml, deren Name einen der Teile enthält (mit ";" getrennt)."""
    return _named(names, cfg["sources"]["pages"]["list"])


def chosen_career_pages(names: str, cfg: dict) -> list[dict]:
    """Dasselbe für career_pages.yaml."""
    listed = cfg["sources"].get("career_pages") or {}
    return _named(names, career_pages.load(listed.get("file") or career_pages.FILE)) if listed.get("enabled") else []


def _named(names: str, entries: list[dict]) -> list[dict]:
    parts = [n.strip().lower() for n in names.split(";") if n.strip()]
    return [e for e in entries if any(p in e["name"].lower() for p in parts)]


def read_entry(entry: dict, net: Net, cfg: dict) -> tuple[list[Job], list[Job]]:
    """Alle Einträge einer Seite und die passenden. In career_pages.yaml (places) gilt strenger, was eine Stelle ist."""
    found = pages.watch(net, entry, {})
    if "places" in entry:
        return found, career_pages.search(net, {**cfg["sources"]["career_pages"], "names": [entry["name"]]}, {}, cfg.get("areas") or [])[0]
    return found, [s for s in found if job_filter.score(s, (cfg.get("filter") or {}).get("exclude") or [], cfg.get("areas") or [])]


def try_sources(names: str, net: Net, cfg: dict, in_browser: bool = False) -> Iterator[str]:
    """Die Stellen der gewählten Einträge mit Ort und Bereichen, + heißt passt, - fällt weg. Dazu die ersten Anzeigen, damit man
    sieht, ob das Tool auch ihren Text lesen kann."""
    entries = chosen(names, cfg) + chosen_career_pages(names, cfg)
    shown = 300 if len(entries) > 3 else 3000  # Zeichen je Anzeige
    for entry in entries:
        yield f"== {entry['name']}"
        if entry.get("ignore_robots"):
            yield "liest nur das lokale Skript, weil die robots.txt es verbietet"
            continue
        if entry.get("browser_only") and not in_browser:
            yield "liest nur das lokale Skript"
            continue
        try:
            found, kept = read_entry(entry, net, cfg)
        except Exception as e:  # noqa: BLE001  jeder Eintrag für sich
            yield f"nicht abrufbar: {type(e).__name__}: {str(e)[:200]}"
            continue
        yield f"{len(found)} Stellen, {len(kept)} davon passen"
        taken = {s.key for s in kept}
        for s in kept + [s for s in found if s.key not in taken]:
            yield f"{'+' if s in kept else '-'} {s.title} | {s.place} | {', '.join(s.areas) if s in kept else ''} | {s.url}"
            if s in kept and s.context:
                yield f"  Kurztext: {s.context[:200]}"
        for s in (kept or found)[:SAMPLE_ADS]:
            try:
                text = details.fetch_text(net, s)
                yield f"Anzeige gelesen, {len(text)} Zeichen: {normalize_text(text)[:shown]} ({s.url})"
                facts.from_text(s, text, bool(text))
                kind, evidence = next(iter(s.degree_fit.values()), ("", ""))[:2]
                yield (f"  daraus: Frist {s.deadline or 'keine'}, verlangt {', '.join(s.requirements) or 'nichts'}, "
                       f"Studium {kind or 'nicht genannt'}{f' ({evidence})' if evidence else ''}")
            except Exception as e:  # noqa: BLE001
                yield f"Anzeige nicht lesbar: {type(e).__name__}: {str(e)[:150]} ({s.url})"


def final_list(names: str, net: Net, cfg: dict, in_browser: bool = False) -> Iterator[str]:
    """Der ganze Ablauf nur mit diesen Einträgen, vom Filter über das Lesen aller Anzeigen bis zu den Ausschlüssen."""
    entries = [e for e in chosen(names, cfg) if not e.get("ignore_robots")]
    listed = [e["name"] for e in chosen_career_pages(names, cfg)]
    sources = {"pages": {"enabled": True, "list": entries}, "career_pages": {**(cfg["sources"].get("career_pages") or {}), "enabled": bool(listed), "names": listed}}
    jobs, errors = run({**cfg, "manual_files": [], "browser_run": in_browser, "sources": sources}, {"pages", "career_pages"}, {}, net)
    yield f"== Danach auf der Seite: {len(jobs)}"
    for s in jobs:
        yield f"{s.title} | {s.place} | {', '.join(s.areas)} | verlangt {', '.join(s.requirements) or 'nichts'} | {s.url}"
    for error in errors:
        yield f"Hinweis: {error}"


def try_terms(terms: str, net: Net, cfg: dict) -> Iterator[str]:
    """Was ein Suchbegriff bei Arbeitsagentur und Indeed bringt. Hinter @ steht ein Ort in Deutschland (50 km Umkreis) oder ein Land,
    wie Indeed es nennt (dann nur Indeed), ohne @ sucht das Tool bundesweit."""
    q = cfg["sources"]
    for entry in filter(None, (t.strip() for t in terms.split(";"))):
        term, _, where = (x.strip() for x in entry.partition("@"))
        abroad = [where] if where in ((q["indeed"] or {}).get("countries_abroad") or indeed.ABROAD) else []
        home = "" if abroad else where
        yield f"== {entry}"
        searches = [] if abroad else [("Arbeitsagentur", lambda: arbeitsagentur.search(net, {
            **q["arbeitsagentur"], "search_terms": [term], "locations": [{"where": home, "radius": 50} if home else {}], "local_terms": [], "search_terms_home": [], "field_terms": []}))]
        searches.append(("Indeed", lambda: indeed.search({
            **q["indeed"], "search_terms": [term], "location": home, "radius": 50, "more_locations": [], "nationwide": not home, "local_terms": [], "search_terms_home": [],
            "germany": not abroad, "remote": False, "abroad": bool(abroad), "countries_abroad": abroad, "search_terms_english": [term], "terms_outside_eu": [term],
            "terms_by_language": {}, "daf": False})[0]))
        for portal, find in searches:
            try:
                found = find()
            except Exception as e:  # noqa: BLE001  jeder Begriff für sich
                yield f"{portal}: nicht abrufbar, {type(e).__name__}: {str(e)[:200]}"
                continue
            kept = [s for s in found if job_filter.score(s, (cfg.get("filter") or {}).get("exclude") or [], cfg.get("areas") or [])]
            yield f"{portal}: {len(found)} Treffer, {len(kept)} {'passt' if len(kept) == 1 else 'passen'}"
            yield from (f"+ {s.title} | {s.employer} | {s.place} | {', '.join(s.areas)} | {s.url}" for s in kept)
            taken = {id(s) for s in kept}
            yield from (f"- {title}" for title in list(dict.fromkeys(s.title for s in found if id(s) not in taken))[:MAX_MISSES])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zeigt, was das Tool auf einer Seite sieht.")
    parser.add_argument("urls", nargs="*", help="Adressen, auch mehrere in einem Argument mit Leerzeichen getrennt")
    parser.add_argument("--sources", default="", help='Einträge der config.yaml, Namensteile mit ";" getrennt')
    parser.add_argument("--terms", default="", help='Suchbegriffe, mit ";" getrennt, Ort oder Land hinter @')
    parser.add_argument("--final", action="store_true", help="mit --sources: zeigen, was am Ende auf der Seite stünde")
    parser.add_argument("--browser", action="store_true", help="in Chrome lesen wie das lokale Skript, auch Einträge mit browser_only")
    parser.add_argument("--around", default="", help='Quelltext rund um diese Wörter zeigen, mit "|" getrennt')
    parser.add_argument("--config", type=Path, help="Pfad zur config.yaml")
    args = parser.parse_args(argv)
    urls = " ".join(args.urls).split()
    cfg = load_config(args.config)[0] if args.sources.strip() or args.terms.strip() else {}
    entries = chosen(args.sources, cfg) + chosen_career_pages(args.sources, cfg) if cfg else []
    args.browser = args.browser or any(e.get("javascript") for e in entries)
    if args.browser:
        from . import browser
        pages_read = urls + [e["url"] for e in entries] + [f"https://{h}/" for e in entries if isinstance(e.get("javascript"), list) for h in e["javascript"]]
        net = browser.BrowserNet(hosts=tuple(sorted({urlparse(u).netloc.lower().removeprefix("www.") for u in pages_read})),
                                 headless=True, own_chrome=True, attempts=1)
    else:
        net = Net(pause=1.0, attempts=1)
    try:
        for url in urls:
            for line in look_at(url, net, args.around):
                print(line if line.startswith("==") else f"   {line}", flush=True)
        for line in try_terms(args.terms, net, cfg) if args.terms.strip() else ():
            print(line if line.startswith("==") else f"   {line}", flush=True)
        if entries:
            for line in try_sources(args.sources, net, cfg, args.browser):
                print(line if line.startswith("==") else f"   {line}", flush=True)
            for line in final_list(args.sources, net, cfg, args.browser) if args.final else ():
                print(line if line.startswith("==") else f"   {line}", flush=True)
    finally:
        if args.browser:
            net.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
