"""Bericht als HTML-Seite und CSV-Datei.

Die Seite ist eine Liste von Einträgen wie in einem Wörterbuch, links ein Register mit allen Filtern.
Schriften: Literata (Überschriften, Stellentitel) und Atkinson Hyperlegible Next (alles andere), von jsDelivr mit fester
Version. Ohne Internet greifen Systemschriften, die Seite funktioniert trotzdem vollständig. Die Zeichen (Phosphor) stehen in
der Seite selbst.
"""
from __future__ import annotations

import base64
import csv
import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from .employers import rating as employer_rating
from .pay import good_pay, warnings as pay_warnings
from .highlights import career_level, page_languages
from .requirements import age_text, pay_level, salary_numbers
from .filters import AREA_NAMES, FIELDS, SUBFIELD_NAMES, field_of
from .countries import COUNTRIES, code_from_text, country_code, country_of, place_display
from .model import Job
from .places import REMOTE_PLACE

CET = timezone(timedelta(hours=1), "CET")

COLUMNS = ["new", "score", "areas", "level", "title", "employer", "place", "country", "date", "salary", "age_limit",
           "subfields", "requirements", "languages", "hints", "ad_read", "source", "url", "also_at", "first_seen"]

CDN = {
    "font_serif": "https://cdn.jsdelivr.net/npm/@fontsource-variable/literata@5.3.1/opsz.min.css",
    "font_serif_italic": "https://cdn.jsdelivr.net/npm/@fontsource-variable/literata@5.3.1/opsz-italic.min.css",
    "font_sans": "https://cdn.jsdelivr.net/npm/@fontsource-variable/atkinson-hyperlegible-next@5.3.1/index.min.css",
}

LINGUISTIC_AREAS = {"linguistics", "german_studies", "computational_linguistics"}


def sorted_jobs(postings: list[Job]) -> list[Job]:
    return sorted(postings, key=lambda s: (bool(s.hurdles), not s.new, -s.score_points, s.source, s.title))


def source_group(source: str) -> str:
    for prefix in ("Goethe-Institut", "Indeed", "Arbeitsagentur", "DAAD", "LinkedIn", "KULTweet", "AATG"):
        if source.startswith(prefix):
            return prefix
    return "Hochschulen und weitere Seiten"


def _extra(s: Job) -> str:
    extra = s.context
    if extra.lower().startswith(s.title.lower()):
        extra = extra[len(s.title):]
    extra = re.sub(r"^Daueranzeige:\s*", "", extra)
    extra = re.sub(r"\*\*|#{2,}\s*|={3,}|-{3,}", " ", extra)  # Markdown aus Indeed-Anzeigen
    extra = re.sub(r"\s{2,}", " ", extra).strip()
    return re.sub(r"\bZur \w*[Aa]usschreibung\b|\bmehr\b\s*$", "", extra).strip(" :.")[:220]


def write_csv(postings: list[Job], file_path: Path) -> None:
    with file_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for s in sorted_jobs(postings):
            w.writerow(["ja" if s.new else "", s.score_points, ", ".join(AREA_NAMES.get(b, b) for b in s.areas),
                        s.level or "ohne Angabe", s.title, s.employer, s.place, country_of(s), s.date_text, s.salary,
                        age_text(s.age_min, s.age_max), ", ".join(SUBFIELD_NAMES[x] for x in s.subfields),
                        "; ".join(s.requirements), "; ".join(s.languages), ", ".join(s.hints),
                        "ja" if s.ad_read else "nein", s.source, s.url,
                        " | ".join(f"{o['source']}: {o['url']}" for o in s.others), s.first_seen])


def _city(place: str, country: str = "") -> str:
    """Erster Teil einer Ortsangabe, ohne Länder und Regionskürzel. Remote-Angaben heißen einheitlich "Ortsunabhängig"."""
    parts = [t.strip() for t in (place or "").split(",") if t.strip()]
    parts = [t for t in parts if not code_from_text(t) and not re.fullmatch(r"[A-Z0-9]{1,3}", t)
             and t.lower() != country.lower()]
    if not parts:
        return ""
    return "Ortsunabhängig" if REMOTE_PLACE.match(parts[0]) else parts[0]


def _shown_place(s: Job) -> str:
    """Ort und Land für die Seite. "zdalnie", "Télétravail" und "Home Office" heißen auch hier einheitlich "Ortsunabhängig"."""
    place, *country = place_display(s).split(" · ")
    return " · ".join(["Ortsunabhängig" if REMOTE_PLACE.match(place) else place, *country])


def city_of(s: Job) -> str:
    return _city(s.place, country_of(s))


def _row(s: Job, rates: dict | None = None) -> dict:
    numbers = salary_numbers(s.salary, f"{s.country} {s.place} {s.source}")
    return {
        "new": s.new, "score": s.score_points, "title": s.title, "url": s.url,
        # Die Länderseiten des Goethe-Instituts nennen den Arbeitgeber nicht eigens
        "employer": s.employer or ("Goethe-Institut" if s.source.startswith("Goethe-Institut") else ""),
        "place": s.place or s.country, "abroad": s.abroad,
        "date": s.date_text, "extra": _extra(s), "requirements": s.requirements, "languages": s.languages,
        "read": s.ad_read, "hints": s.hints, "source": s.source,
        "group": source_group(s.source), "since": s.first_seen,
        "areas": [AREA_NAMES.get(b, b) for b in s.areas], "level": s.level or "ohne Angabe", "salary": s.salary,
        # Bereiche je Fachgebiet: die Seite zeigt je nach Knopf nur die Stellen und Bereiche eines Fachgebiets
        "fields": {f: names for f in FIELDS if (names := [AREA_NAMES.get(b, b) for b in s.areas if field_of(b) == f])},
        "district": s.district,
        "country": country_of(s), "place_display": _shown_place(s), "city": s.city_de or city_of(s),
        "cities": sorted({c for c in [s.city_de or city_of(s)] + [_city(o.get("place", "")) for o in s.others] if c}),
        "deadline": s.deadline, "cc": country_code(s), "remote": s.remote, "work": sorted(set(s.work) | ({"Homeoffice"} if s.remote else set())), "evidence": s.evidence,
        "hours": s.weekly_hours, "hl": s.highlight, "hurdles": s.hurdles, "need": page_languages(s), "geo": list(s.geo) if s.geo else None,
        "start": s.start, "until": s.term_end, "months": s.term_months,
        "address": s.address,
        "other_groups": sorted({source_group(o["source"]) for o in s.others}),
        "others": [{"source": o["source"], "url": o["url"], "place": o.get("place", "")} | ({"geo": o["geo"]} if o.get("geo") else {}) for o in s.others],
        "subfields": [SUBFIELD_NAMES[x] for x in s.subfields if set(s.areas) & LINGUISTIC_AREAS],
        # Für die Passung (js/05b-fit.js): verlangtes Studium je Fachgebiet und Stufe laut Titel
        "deg": s.degree_fit, "lv": career_level(s.title), "grade": pay_level(s.salary, s.title),
        "pay": numbers,
        # Gehalt einordnen (pay.py) und Bewertung des Arbeitgebers (employers.yaml), seit 19.12.2026
        "goodpay": good_pay(s.salary, numbers, rates), "warn": pay_warnings(s.salary, numbers, f"{s.title}\n{s.context}\n{s.description}", country=country_of(s)),
        "rating": employer_rating(s.employer),
        "age_min": s.age_min, "age_max": s.age_max, "age": age_text(s.age_min, s.age_max), "whv": s.whv_max,
    }


def _notice_blocks(errors: list[str], local_read: str = "") -> str:
    """Unter den Erklärungen: wann das Skript auf dem eigenen Rechner zuletzt gelesen hat und welche Quellen fehlen."""
    e = html.escape
    out = ""
    if local_read:
        out += (f"<p>Das Goethe-Institut und einige andere Seiten lassen sich nur von einem eigenen Rechner aus lesen, "
                f"zuletzt geschah das am {e(local_read)}.</p>")
    if errors:
        out += (f'<details class="notice"><summary><svg class="icon" aria-hidden="true"><use href="#i-warning-circle"/></svg>'
                f'{len(errors)} Quelle{"n" if len(errors) != 1 else ""} nicht erreichbar</summary>'
                '<p>Stellen dieser Quellen fehlen oder stammen aus einem früheren Lauf.</p><ul>'
                + "".join(f"<li>{e(f)}</li>" for f in errors) + "</ul></details>")
    return out


def write_html(postings: list[Job], errors: list[str], file_path: Path, when: datetime | None = None,
               rates: dict | None = None, wages: dict | None = None, local_read: str = "") -> None:
    # Immer mitteleuropäische Zeit (CET, UTC+1, ganzjährig ohne Sommerzeit), gleich wo der Lauf rechnet
    when = (when or datetime.now()).astimezone(CET)
    rows = [_row(s, rates) for s in sorted_jobs(postings)]
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    values = {
        **CDN, "date": f"{when:%d.%m.%Y}", "updated": f"{when:%d.%m.%Y} um {when:%H:%M} Uhr CET",
        "total": len(postings), "new": sum(s.new for s in postings), "abroad": sum(s.abroad for s in postings),
        "entry": sum("Einstieg möglich" in s.hints for s in postings), "notices": _notice_blocks(errors, local_read),
        "rates": json.dumps(rates or {}, ensure_ascii=False).replace("</", "<\\/"),
        # Durchschnittlicher Monatslohn je Land in US-Dollar (ILOSTAT) für die Gehaltssortierung
        "wages": json.dumps(wages or {}, ensure_ascii=False).replace("</", "<\\/"),
        # Ländernamen für das Feld "Wo?": deutscher Name und weitere Schreibweisen (ohne die Kürzel mit drei Buchstaben)
        "countries": json.dumps([[cc, name, [n for n in names if len(n) > 3]] for cc, name, names in COUNTRIES],
                                ensure_ascii=False).replace("</", "<\\/"),
    }
    page = PAGE
    for key, value in values.items():
        page = page.replace(f"@@{key}@@", str(value))
    page = page.replace("@@data@@", data)  # zuletzt, damit Text aus Anzeigen keine Platzhalter auslöst
    file_path.write_text(page, encoding="utf-8")


def _svg_address(svg: str) -> str:
    """Eine SVG-Datei als Adresse für ein Attribut, ohne Kommentare und Einrückung."""
    bare = re.sub(r"<!--.*?-->|\s+(?=<)", "", svg, flags=re.S).strip()
    return "data:image/svg+xml," + quote(bare.replace('"', "'"), safe=" =:/'(),;")


def _template() -> str:
    """Die Seite besteht aus dem Ordner page: Gerüst (page.html), Gestaltung (page.css), Zeichen (icons.svg), Zeichen im
    Browser-Tab (favicon.svg), Bedienung (js/*.js) und Schriften für das PDF (fonts). Ausgeliefert wird eine einzige HTML-Datei, in
    die alles eingesetzt ist."""
    folder = Path(__file__).with_name("page")
    read = lambda name: (folder / name).read_text(encoding="utf-8")
    # Die Bedienung steht nach Themen in page/js, in der Reihenfolge der Dateinamen zu einem Skript verbunden
    script = '"use strict"\n' + "\n".join(p.read_text(encoding="utf-8") for p in sorted((folder / "js").glob("*.js")))
    # Die Schriften stehen als Text in der Seite, erst das PDF macht wieder Dateien daraus (js/06c-pdf-file.js)
    font = lambda name: base64.b64encode((folder / "fonts" / name).read_bytes()).decode("ascii")
    parts = {"css": read("page.css"), "icons": read("icons.svg"), "favicon": _svg_address(read("favicon.svg")), "js": script,
             "pdf_serif": font("literata-600.ttf"), "pdf_sans": font("atkinson-hyperlegible-next-400.ttf")}
    page = read("page.html")
    for name, part in parts.items():
        page = page.replace(f"@@{name}@@", part)
    return page


PAGE = _template()


