"""Aufruf: hss_job_finder [--config DATEI] [--only QUELLEN] [--areas BEREICHE] [--goethe-refresh] [--no-browser]"""
from __future__ import annotations

import argparse
import json
import faulthandler
import os
import logging
import re
import sys
import time
import webbrowser
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import yaml

from . import berlin, report, wages as wage_level, details, duplicates, facts, geo, highlights, filters as job_filter, rates as fx, state as state_store
from .model import Job, employer_name
from .places import NOT_A_CITY
from .terms import DEFAULT_TERMS, GEO_LOCATIONS, SOURCE_AREAS, SUBFIELD_TERMS, geo_terms, source_terms  # noqa: F401
from .rules import MAX_AGE_DAYS, after_reading, drop_outdated, exclusions, still_ahead, technical_editors
from .net import Net, reason
from .state import FALLBACK_DAYS, STORED_FIELDS, failing_since, fell_short, had_jobs, note_source, remember_or_replace
from .sources import aatg, arbeitsagentur, career_pages, daad, eures, goethe, indeed, jobsacuk, kultweet, lehrerweltweit, linguistlist, pages, tes

SOURCES = ("arbeitsagentur", "goethe", "daad", "lehrerweltweit", "tes", "aatg", "linguistlist", "jobsacuk", "kultweet",
           "eures", "pages", "career_pages", "indeed")
# Welche Quelle für welchen Bereich sucht. Arbeitsagentur, Indeed und die Seitenbeobachter suchen für alle.
CAREER_PAGES = "Karriereseiten"  # merkt sich Stellen und Ausfälle je Seite selbst (sources/career_pages.py)


# Die eine Konfiguration des Projekts liegt im Projektordner neben dem Paket
EXAMPLE = Path(__file__).resolve().parent.parent / "config.yaml"


CONFIG_DIRS = [Path.home() / ".config" / "hss_job_finder"]

def load_config(path_part: Path | None) -> tuple[dict, Path]:
    candidates = [path_part] if path_part else [d / "config.yaml" for d in CONFIG_DIRS] + [Path("config.yaml"), EXAMPLE]
    for k in candidates:
        if k and k.exists():
            cfg = yaml.safe_load(k.read_text(encoding="utf-8")) or {}
            _find_career_pages(cfg, k)
            return cfg, k
    raise SystemExit(f"Keine Konfiguration gefunden: {path_part}")


def _find_career_pages(cfg: dict, config_path: Path) -> None:
    """Die Liste der Karriereseiten liegt neben der config.yaml, sonst im Ordner, in dem das Tool startet. Neben dem Programm
    liegt sie nur, solange das Paket nicht installiert ist (auf GitHub ist es das)."""
    chosen = (cfg.get("sources") or {}).get("career_pages")
    if not chosen or chosen.get("file"):
        return
    name = career_pages.FILE.name
    chosen["file"] = next((p for p in (config_path.parent / name, Path(name)) if p.is_file()), career_pages.FILE)


def script_hosts(cfg: dict) -> tuple[str, ...]:
    """Server der Seiten, die ihre Stellen erst im Browser laden (javascript: true). Liegen die Anzeigen auf einem anderen Server, der
    auch einen Browser braucht, steht er dort als Liste."""
    sources = cfg.get("sources") or {}
    listed, watched = sources.get("career_pages") or {}, sources.get("pages") or {}
    entries = career_pages.load(listed.get("file") or career_pages.FILE) if listed.get("enabled") else []
    entries += [e for e in watched.get("list") or [] if not e.get("browser_only")] if watched.get("enabled", True) else []
    hosts = set()
    for e in entries:
        if e.get("javascript"):
            hosts |= {urlparse(e["url"]).netloc} | set(e["javascript"] if isinstance(e["javascript"], list) else [])
    return tuple(sorted(h.lower().removeprefix("www.") for h in hosts))


def open_net(cfg: dict, blocked_earlier: Iterable[str]) -> Net:
    """Die Verbindung eines Laufs. Seiten, die ein Skript brauchen, liest das installierte Chrome, alle übrigen der einfache Abruf."""
    options = {"pause": float(cfg.get("pause_seconds", 1.0)), "blocked_earlier": blocked_earlier}
    hosts = script_hosts(cfg)
    if hosts:
        from . import browser
        try:
            return browser.BrowserNet(hosts=hosts, headless=True, own_chrome=True, identify=True, **options)
        except RuntimeError as e:
            logging.warning("Seiten, die einen Browser brauchen, fehlen diesmal: %s", e)
    return Net(**options)


def mark_field(outcome, field: str):
    """Merkt an jeder Stelle, für welches Fachgebiet die Suche lief (Job.field)."""
    for s in (outcome[0] if isinstance(outcome, tuple) else outcome):
        s.field = field
    return outcome


def page_wanted(entry_cfg: dict, areas: list[str]) -> bool:
    """Gehört eine Seite zu den gewählten Bereichen? Mit area zählt dieser Bereich, mit field: geo die Kulturgeographie.
    Hochschulen wie die TU Berlin tragen beides (area: humanities, field: geo) und zählen für beide Fachgebiete."""
    area, geo = entry_cfg.get("area"), entry_cfg.get("field") == "geo"
    geo_chosen = any(job_filter.field_of(a) == "geo" for a in areas)
    if not area:
        return geo_chosen or not geo
    return area in areas or (geo and geo_chosen and job_filter.field_of(area) == "ling")


def source_steps(cfg: dict, only: set[str], state: dict, net: Net, areas: list[str], goethe_refresh: bool) -> list[tuple]:
    """Die Quellen dieses Laufs als (Name, Aufruf). Eine neue Quelle wird hier eingetragen."""
    q = cfg.get("sources", {})
    subfields = [x for x in (cfg.get("subfields") or []) if x in SUBFIELD_TERMS]

    def active(name: str) -> bool:
        if only and name not in only:
            return False
        if name in SOURCE_AREAS and not SOURCE_AREAS[name] & set(areas):
            return False
        # browser_only: die Quelle sperrt GitHub bei jedem Lauf, nur das Skript auf dem eigenen Rechner liest sie
        if q.get(name, {}).get("browser_only") and not cfg.get("browser_run"):
            return False
        return q.get(name, {}).get("enabled", name != "indeed")

    # Linguistik und DaF suchen wie bisher, die Kulturgeographie sucht eigens in Berlin und Umgebung
    ling_areas = [a for a in areas if job_filter.field_of(a) == "ling"]
    geo_areas = [a for a in areas if job_filter.field_of(a) == "geo"]

    def terms(name: str) -> dict:
        return source_terms(name, q, ling_areas, subfields)

    steps = []
    if active("arbeitsagentur") and terms("arbeitsagentur")["search_terms"]:
        steps.append(("Arbeitsagentur", lambda: arbeitsagentur.search(net, terms("arbeitsagentur"))))
    if active("daad"):
        steps.append(("DAAD", lambda: daad.search(net, q.get("daad", {}))))
    if active("lehrerweltweit"):
        steps.append(("Lehrer weltweit", lambda: lehrerweltweit.search(net, {**q.get("lehrerweltweit", {}), "areas": areas})))
    if active("tes"):
        steps.append(("Tes", lambda: tes.search(net, q.get("tes", {}))))
    if active("aatg"):
        steps.append(("AATG", lambda: aatg.search(net, q.get("aatg", {}))))
    if active("kultweet"):
        steps.append(("KULTweet", lambda: kultweet.search(net, {**q.get("kultweet", {}), "areas": areas})))
    if active("linguistlist"):
        steps.append(("LINGUIST List", lambda: linguistlist.search(net, q.get("linguistlist", {}))))
    if active("jobsacuk") and terms("jobsacuk")["search_terms"]:
        steps.append(("jobs.ac.uk", lambda: jobsacuk.search(net, terms("jobsacuk"))))
    if active("eures"):
        steps.append(("EURES", lambda: eures.search(net, q.get("eures", {}), state)))
    if active("indeed"):
        steps.append(("Indeed", lambda: indeed.search(terms("indeed"))))
    if geo_areas and active("arbeitsagentur") and geo_terms("arbeitsagentur", q, geo_areas)["search_terms"]:
        steps.append(("Arbeitsagentur (Kulturgeographie)",
                      lambda: mark_field(arbeitsagentur.search(net, geo_terms("arbeitsagentur", q, geo_areas)), "geo")))
    if geo_areas and active("indeed") and geo_terms("indeed", q, geo_areas)["search_terms"]:
        steps.append(("Indeed (Kulturgeographie)", lambda: mark_field(indeed.search(geo_terms("indeed", q, geo_areas)), "geo")))
    if active("goethe"):
        steps.append(("Goethe-Institut", lambda: goethe.search(net, q.get("goethe", {}), state, refresh=goethe_refresh)))
    if active("career_pages"):
        chosen = {"fallback_days": cfg.get("fallback_days", FALLBACK_DAYS), **q.get("career_pages", {})}
        steps.append((CAREER_PAGES, lambda: career_pages.search(net, chosen, state, areas)))
    if active("pages"):
        for entry_cfg in q.get("pages", {}).get("list", []):
            if not page_wanted(entry_cfg, areas):
                continue
            # browser_only: Seiten, die nur das Browser-Skript auf dem eigenen Rechner erreicht
            if entry_cfg.get("browser_only") and not cfg.get("browser_run"):
                continue
            steps.append((entry_cfg.get("name", entry_cfg.get("url")),
                             lambda entry_cfg=entry_cfg: pages.watch(net, entry_cfg, state)))
    return steps


def collect(steps: list[tuple], cfg: dict, state: dict) -> tuple[list[Job], list[str]]:
    """Alle Quellen gleichzeitig abfragen. Net sorgt dafür, dass jede einzelne Seite trotzdem nur
    nacheinander und mit Pause abgefragt wird. Die Ergebnisse werden in der festen Reihenfolge der
    Schritte zusammengesetzt, damit Bündeln und Sortieren stabil bleiben. Fällt eine Quelle aus,
    springen ihre Stellen aus dem letzten gelungenen Lauf ein."""
    raw: list[Job] = []
    errors: list[str] = []
    outcomes = _parallel(steps, int(cfg.get("parallel", 8)))
    for (name, _), (outcome, error_text) in zip(steps, outcomes):
        if name == CAREER_PAGES and not error_text:
            raw += outcome[0]
            errors += outcome[1]
            continue
        if error_text:
            errors.append(f"{name}: {error_text}{failing_since(state, name)}")
            postings = []
        elif isinstance(outcome, tuple):  # Indeed und Goethe liefern (stellen, fehler)
            postings = outcome[0]
            errors += outcome[1]
            error_text = "; ".join(outcome[1]) if not postings else ""
        else:
            postings = outcome
        days = int(cfg.get("fallback_days", FALLBACK_DAYS))
        if not error_text:  # leer oder fast leer, ohne eine Fehlermeldung (Lehrer weltweit am 23.12.2026)
            empty = not postings and had_jobs(state, name, days)
            error_text = "Die Liste kam leer zurück" if empty else fell_short(state, name, len(postings))
            errors += [f"{name}: {error_text}{failing_since(state, name)}"] if error_text else []
        note_source(state, name, len(postings), error_text)
        raw += remember_or_replace(state, name, postings, bool(error_text), days)
    return raw, errors


def select(raw: list[Job], cfg: dict, areas: list[str]) -> list[Job]:
    """Themenfilter, doppelte Adressen entfernen, dieselbe Stelle aus mehreren Quellen bündeln."""
    extra = (cfg.get("filter") or {}).get("exclude") or []
    by_key: dict[str, Job] = {}
    for s in raw:
        if not job_filter.score(s, extra, areas):
            continue
        # Dieselbe Anzeige aus zwei Suchen derselben Quelle (Linguistik und Kulturgeographie): die Bereiche beider zählen
        first = by_key.setdefault(s.key, s)
        first.areas += [a for a in s.areas if a not in first.areas]
    jobs = list(by_key.values())
    for s in jobs:
        if s.from_run:
            j, m, d = s.from_run.split("-")
            s.hints.append(f"aus Lauf vom {d}.{m}.{j}")
    before_count = len(jobs)
    jobs = duplicates.bundle(jobs, last=card_only(cfg))
    if before_count != len(jobs):
        logging.info("Duplikate: %d Anzeigen zu %d Stellen gebündelt", before_count, len(jobs))
    return jobs


def card_only(cfg: dict) -> set[str]:
    """Seiten, deren Anzeigen nicht geöffnet werden (read_ads: false). Sie sollen beim Bündeln nicht Hauptanzeige werden."""
    return {e.get("name") for e in ((cfg.get("sources") or {}).get("pages") or {}).get("list", [])
            if e.get("read_ads") is False}


def _note_dropped(before: list[Job], after: list[Job], reason: str) -> list[Job]:
    """Merkt sich an den gestrichenen Stellen den Grund und gibt die übrigen zurück."""
    kept = {id(s) for s in after}
    for s in before:
        if id(s) not in kept:
            s.dropped = reason
    return after


def run(cfg: dict, only: set[str], state: dict, net: Net, goethe_refresh: bool = False,
         areas: list[str] | None = None, hits: list[Job] | None = None) -> tuple[list[Job], list[str]]:
    """Ein Lauf: Quellen abfragen, filtern, Anzeigen lesen, Ausschlüsse anwenden. hits nimmt alle Treffer vor dem Filter auf."""
    areas = [b for b in (areas or cfg.get("areas") or ["daf"]) if b in job_filter.AREAS]
    raw, errors = collect(source_steps(cfg, only, state, net, areas, goethe_refresh), cfg, state)
    read_now = {s.source for s in raw if not s.from_run}
    raw += keep_summer_schools(state, raw)
    raw += manual_jobs(cfg.get("manual_files") or [], read_now=read_now)
    fill_manual_gaps(raw, cfg)
    if hits is not None:
        hits += raw
    jobs = select(raw, cfg, areas)

    d = cfg.get("ad_texts") or {}
    if d.get("enabled", True):
        logging.info("Lese Anzeigentexte für Anforderungen und Sprachen")
        errors += details.enrich(jobs, net, state, int(d.get("max_new", 120)), int(cfg.get("parallel", 8)),
                                 float(d.get("max_minutes", details.MAX_MINUTES)), int(d.get("max_per_host", 60)))
    apply_manual_details(jobs)
    jobs = technical_editors(jobs, areas)
    # Ort und Arbeitgeber stehen oft erst nach dem Lesen der Anzeige fest: noch einmal bündeln
    before_count = len(jobs)
    jobs = duplicates.bundle(jobs, last=card_only(cfg))
    if before_count != len(jobs):
        logging.info("Duplikate nach dem Lesen: %d Anzeigen zu %d Stellen gebündelt", before_count, len(jobs))
    # Summer Schools mit Termin merken, damit sie bis zum Termin bleiben, auch wenn sie aus dem Feed fallen
    for s in jobs:
        if s.preset_area == "summer_schools" and s.key in state.get("summer_schools", {}):
            state["summer_schools"][s.key].update(context=s.context, place=s.place, country=s.country)

    jobs = _note_dropped(jobs, drop_outdated(jobs, state, int(cfg.get("max_age_days", MAX_AGE_DAYS))), "nicht mehr aktuell")
    for message, drops in exclusions(cfg):
        kept = [s for s in jobs if not drops(s)]
        if len(kept) != len(jobs):
            logging.info(message, len(jobs) - len(kept))
        jobs = _note_dropped(jobs, kept, message.replace("%d ", ""))
    return _note_dropped(jobs, after_reading(jobs, set(cfg.get("subfields") or [])), "Fach passt nicht"), errors


MANUAL_DETAILS: dict[str, dict] = {}   # Angaben aus von Hand gelesenen Anzeigentexten, je URL
EARLIER_DETAILS: dict[str, dict] = {}  # Angaben des Skripts zu Quellen, die dieser Lauf selbst gelesen hat


def apply_manual_details(postings: list[Job]) -> None:
    """Trägt die von Hand gelesenen Angaben ein, weil das Tool die Anzeige selbst nicht lesen darf. Bekam dieser Lauf zwar die Liste
    einer Quelle, aber nicht jede Anzeige (HU Berlin), zählt dort, was das Skript auf dem eigenen Rechner früher gelesen hat."""
    for s in postings:
        det = MANUAL_DETAILS.get(s.url) or (None if s.ad_read else EARLIER_DETAILS.get(s.url))
        if not det:
            continue
        facts.from_details(s, det)


LOCAL_LIST = "browser.yaml"  # die Liste des Skripts auf dem eigenen Rechner (fetch_jobs.sh)


def manual_jobs(files: list[str], today: date | None = None, read_now: set[str] | frozenset = frozenset()) -> list[Job]:
    """Von Hand geprüfte Stellen aus YAML-Dateien (source, checked, keep_days, area, jobs mit title, url, country).
    Für Seiten, die das Tool nicht selbst lesen darf. Die Einträge verfallen keep_days Tage nach checked.
    read_now: Quellen, die dieser Lauf selbst gelesen hat. Ihre Einträge aus der Liste des Skripts zählen nicht mehr, sonst blieben
    vergebene Stellen stehen, wenn eine Seite GitHub nur vorübergehend gesperrt hatte."""
    today = today or date.today()
    found = []
    for name in files:
        path = Path(name)
        if not path.is_file():
            logging.info("Handliste %s fehlt", name)
            continue
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        try:
            age = (today - date.fromisoformat(str(data.get("checked", "")))).days
        except ValueError:
            age = 10 ** 6
        if age > int(data.get("keep_days", 30)):
            logging.info("Handliste %s ist älter als %s Tage und wird übersprungen", name, data.get("keep_days", 30))
            continue
        d, m, y = str(data["checked"])[8:10], str(data["checked"])[5:7], str(data["checked"])[:4]
        for e in data.get("jobs") or []:
            if path.name == LOCAL_LIST and e.get("source") in read_now:
                if e.get("details"):
                    EARLIER_DETAILS[e["url"]] = e["details"]
                continue
            # Ein Eintrag mit eigenem Datum (seen) stammt aus einem früheren Lauf und verfällt nach diesem Datum
            try:
                if e.get("seen") and (today - date.fromisoformat(str(e["seen"]))).days > int(data.get("keep_days", 30)):
                    continue
            except ValueError:
                pass
            if e.get("details"):
                # Dieselbe Adresse in zwei Listen (eigene Liste und Skript): beide Angaben zählen, die spätere geht vor
                MANUAL_DETAILS[e["url"]] = {**MANUAL_DETAILS.get(e["url"], {}), **e["details"]}
            title = pages.READ_MORE.sub("", e["title"])  # die Liste des Skripts kann noch mit älteren Regeln entstanden sein
            title = pages.clean_title(title) if path.name == LOCAL_LIST else title
            found.append(Job(source=e.get("source") or data.get("source", "Handliste"), title=title, url=e["url"],
                             country=e.get("country", ""), place="" if e.get("place") in NOT_A_CITY else e.get("place", ""),
                             trusted=True, manual=True,
                             employer=employer_name(e.get("employer", "")), date_text=e.get("date", ""),
                             preset_area=e.get("area") or data.get("area", ""), context=f"geprüft am {d}.{m}.{y}"))
    return found


def last_local_read(files: list[str]) -> str:
    """Tag, an dem das Skript auf dem eigenen Rechner zuletzt gelesen hat (TT.MM.JJJJ), leer ohne dessen Liste."""
    for name in files:
        path = Path(name)
        if path.name == LOCAL_LIST and path.is_file():
            checked = re.search(r"^checked: '?(\d{4})-(\d{2})-(\d{2})", path.read_text(encoding="utf-8"), re.M)
            if checked:
                return ".".join(reversed(checked.groups()))
    return ""


def fill_manual_gaps(postings: list[Job], cfg: dict) -> None:
    """Einträge aus dem Browser-Skript nennen Arbeitgeber und Ort nicht immer. Dann gelten die Angaben ihrer Quelle."""
    known = {e.get("name"): e for e in ((cfg.get("sources") or {}).get("pages") or {}).get("list", [])}
    for s in postings:
        if s.manual and s.source in known:
            pages.fill_from_source(s, known[s.source])


def keep_summer_schools(state: dict, raw: list[Job], today: date | None = None) -> list[Job]:
    """Der Feed der LINGUIST List zeigt nur die 20 neuesten Summer Schools. Schulen, deren Termin noch kommt,
    bleiben deshalb im Merkzettel und kommen zurück, bis der Termin vorbei ist."""
    today = today or date.today()
    store = state.setdefault("summer_schools", {})
    current = [s for s in raw if s.preset_area == "summer_schools"]
    if current:  # nur nach einem erfolgreichen Abruf speichern
        for s in current:
            store[s.key] = {f: getattr(s, f) for f in STORED_FIELDS}
    urls = {s.url for s in current}
    back = []
    for key in list(store):
        s = Job(**store[key])
        if not still_ahead(s, today):
            if s.url not in urls:
                del store[key]
            continue
        if s.url not in urls:
            back.append(s)
    return back


def _parallel(steps: list, threads: int) -> list[tuple]:
    """Führt die Schritte gleichzeitig aus. Liefert je Schritt (ergebnis, fehlertext) in der Reihenfolge der Schritte."""
    def execute(step):
        name, fetch = step
        logging.info("Lese %s", name)
        start_time = time.monotonic()
        try:
            outcome = fetch(), ""
        except Exception as e:  # noqa: BLE001  eine Quelle darf den Lauf nicht stoppen
            outcome = None, reason(e)
            logging.info("%s: %s: %s", name, type(e).__name__, str(e)[:300])
        logging.info("Fertig: %s (%.0f s)", name, time.monotonic() - start_time)
        return outcome
    if threads <= 1:
        return [execute(s) for s in steps]
    with ThreadPoolExecutor(max_workers=threads) as pool:
        return list(pool.map(execute, steps))


# Die Anforderungen stehen oft weit hinten. Mit 4.000 Zeichen fehlte bei 4 von 10 Anzeigen das Ende (30.12.2026).
REVIEW_CHARS = 15000


def write_review(postings: list[Job], path: Path) -> None:
    """Jede Stelle mit ihrer Einordnung und dem Anzeigentext, um die Regeln an echten Anzeigen zu prüfen."""
    import gzip
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for s in postings:
            row = {"title": s.title, "url": s.url, "source": s.source, "employer": s.employer, "place": s.place,
                   "country": s.country, "areas": s.areas, "need": highlights.page_languages(s), "languages": s.languages,
                   "requirements": s.requirements, "salary": s.salary, "work": s.work, "start": s.start,
                   "term_end": s.term_end, "deadline": s.deadline, "ad_language": s.ad_language, "read": s.ad_read,
                   "context": s.context[:600], "text": (s.description or s.read_text)[:REVIEW_CHARS], "found_by": s.found_by}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_hits(hits: list[Job], postings: list[Job], path: Path) -> None:
    """Alle Treffer vor dem Filter mit den Suchbegriffen, die sie gefunden haben, ihren Bereichen (leer: vom Filter aussortiert) und
    ob sie am Ende auf der Seite stehen. Daran sieht man, was ein Suchbegriff bringt und was der Filter zu Unrecht streicht.
    Nach dem Lesen gestrichene Stellen nennen den Grund (dropped) und das verlangte Studium (degree)."""
    import gzip
    addresses = lambda s: (s.url, *(o["url"] for o in s.others))
    on_page = {url for s in postings for url in addresses(s)}
    struck = {url: s for s in hits if s.dropped for url in addresses(s)}
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for s in hits:
            row = {"title": s.title, "url": s.url, "source": s.source, "employer": s.employer, "place": s.place, "country": s.country,
                   "areas": s.areas, "on_page": s.url in on_page, "found_by": s.found_by, "context": "" if s.description else s.context[:200]}
            if s.url in struck and s.url not in on_page:
                gone = struck[s.url]
                row |= {"dropped": gone.dropped, "degree": " | ".join(": ".join(found[:2]) for found in gone.degree_fit.values() if any(found))}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    import warnings
    from bs4 import XMLParsedAsHTMLWarning
    # XHTML-Seiten beginnen mit <?xml ...>, lxml liest sie trotzdem richtig. Die Warnung füllt nur das Log.
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    if os.environ.get("CI"):
        # Hängt ein Lauf auf GitHub, zeigt das Log nach 25 Minuten, an welcher Stelle
        faulthandler.dump_traceback_later(25 * 60, exit=False)
    p = argparse.ArgumentParser(prog="hss_job_finder",
                                description="Sucht Stellen für DaF, Linguistik, Germanistik und Geisteswissenschaften.")
    p.add_argument("--config", type=Path, help="Konfigurationsdatei (Standard: ~/.config/hss_job_finder/config.yaml)")
    p.add_argument("--only", "--nur", dest="only", help=f"nur diese Quellen, durch Komma getrennt: {', '.join(SOURCES)}")
    p.add_argument("--areas", "--bereiche", dest="areas",
                   help=f"nur diese Bereiche, durch Komma getrennt: {', '.join(job_filter.AREAS)}")
    p.add_argument("--goethe-refresh", "--goethe-neu", dest="goethe_refresh", action="store_true",
                   help="mit thorough: true alle Goethe-Länderkürzel neu prüfen")
    p.add_argument("--no-browser", "--ohne-browser", dest="no_browser", action="store_true",
                   help="Bericht nicht automatisch öffnen")
    p.add_argument("--create-config", "--config-anlegen", dest="create_config", action="store_true",
                   help="Beispielkonfiguration nach ~/.config/hss_job_finder/ kopieren")
    p.add_argument("-v", "--verbose", "--ausfuehrlich", dest="verbose", action="store_true")
    p.add_argument("--review", action="store_true",
                   help="zum Durchsehen: jede Stelle mit Einordnung und Anzeigentext (data/review.jsonl.gz) und alle Treffer der "
                        "Suchbegriffe vor dem Filter (data/hits.jsonl.gz)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(message)s")

    if a.create_config:
        target = CONFIG_DIRS[0] / "config.yaml"
        if target.exists():
            print(f"Gibt es schon: {target}")
            return 1
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Angelegt: {target}")
        return 0

    cfg, config_path = load_config(a.config)
    only = {{"seiten": "pages"}.get(x.strip().lower(), x.strip().lower()) for x in a.only.split(",")} if a.only else set()
    if only - set(SOURCES):
        p.error(f"Unbekannte Quelle: {', '.join(sorted(only - set(SOURCES)))}")

    data_dir = Path(cfg.get("data_dir") or state_store.default_data_dir()).expanduser()
    state = state_store.load(data_dir / state_store.STATE_FILE)
    today = date.today()
    earlier = state_store.blocked_today(state, today)
    net = open_net(cfg, earlier)
    if earlier:
        logging.info("Heute schon gesperrt, kein Abruf bis morgen: %s", ", ".join(sorted(earlier)))

    print(f"Konfiguration: {config_path}")
    areas = [x.strip().lower() for x in a.areas.split(",")] if a.areas else None
    if areas and set(areas) - set(job_filter.AREAS):
        p.error(f"Unbekannter Bereich: {', '.join(sorted(set(areas) - set(job_filter.AREAS)))}")
    hits: list[Job] = []
    postings, errors = run(cfg, only, state, net, a.goethe_refresh, areas, hits if a.review else None)
    # Umkreisfilter der Seite: Koordinaten je Stelle und ein Ortsverzeichnis für die Eingabe
    places_index = geo.load(data_dir / "geonames", net)
    if places_index:
        found = places_index.annotate(postings)
        logging.info("Orte: %d von %d Stellen verortet", found, len(postings))
        geo.write_gazetteer(places_index, data_dir / "places.json")
    found = berlin.annotate(postings)
    logging.info("Berlin: %d Stellen mit Bezirk", found)
    state_store.mark(postings, state)
    state_store.prune(state)
    rates = fx.fetch(net, state)
    wages = wage_level.fetch(net, state)
    net.close()
    state_store.remember_blocked(state, net.blocked, today)
    state_store.remember_unreachable(state, net.silent, today)
    highlights.mark_by_field(postings, rates, cfg.get("highlights") or {})
    for line in state_store.source_overview(state, today):
        logging.info(line)
    state_store.save(data_dir / state_store.STATE_FILE, state)

    started = datetime.now()
    reports_dir = data_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    html_path = reports_dir / f"hss_job_finder_{started:%Y-%m-%d}.html"
    local_read = last_local_read(cfg.get("manual_files") or [])
    report.write_html(postings, errors, html_path, started, rates, wages, local_read)
    report.write_html(postings, errors, data_dir / "latest.html", started, rates, wages, local_read)
    if a.review:
        write_review(postings, data_dir / "review.jsonl.gz")
        write_hits(hits, postings, data_dir / "hits.jsonl.gz")
    report.write_csv(postings, reports_dir / f"hss_job_finder_{started:%Y-%m-%d}.csv")

    new = [s for s in postings if s.new]
    print(f"{len(postings)} Stellen, davon {len(new)} neu")
    for s in report.sorted_jobs(new)[:25]:
        print(f"  NEU  {s.title[:80]}  [{s.place or s.country or s.source}]")
    for f in errors:
        print(f"  Fehler: {f}", file=sys.stderr)
    print(f"Bericht: {html_path}")
    if not a.no_browser:
        webbrowser.open(html_path.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
