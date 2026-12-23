"""KULTweet: Stellenmarkt für Geistes-, Kultur- und Sozialwissenschaftler:innen.

https://www.kultweet.de/jobs.php wird auf dem Server gerendert (geprüft am
13.12.2026, 45 Anzeigen pro Seite, weitere mit &page=2). Jede Anzeige ist ein
<li class="box"> mit .firma, .jobtitle ("Titel | Ort"), .undertitle (Anforderung)
und .ort ("Ort: … | Frist: …"). Gesucht wird nach Arbeitsfeld (af_id), damit
nicht alle gut 1000 Anzeigen geladen werden müssen.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..countries import code_from_text
from ..model import Job, normalize_text
from ..net import Net

BASE = "https://www.kultweet.de"
FIELDS = {
    "languages": 4,          # Sprachen | Übersetzung | Tourismus
    "education": 1,           # Bildung | Pädagogik | Soziales | Fundraising
    "publishing": 9,            # Verlagswesen | Buchhandel
    "archive": 5,            # Archiv | Bibliothek | Information | Dokumentation
    "culture": 3,            # Kunst | Kultur | Film | Musik
    "media": 2,            # Journalismus | PR | Medien | Kommunikation
    "politics": 7,           # Politik | Soziologie | Entwicklungshilfe
    "hr": 8,          # Personal | Beratung | Coaching
    "business": 11,       # Wirtschaft | Verwaltung | Recht
}
FIELDS_PER_AREA = {
    "daf": ["languages", "education"],
    "linguistics": ["languages"],
    "computational_linguistics": ["languages"],
    "german_studies": ["languages", "publishing", "culture"],
    "humanities": ["languages", "publishing", "archive", "culture", "media", "education"],
    "degree": ["languages", "education", "publishing", "archive", "culture", "media", "politics", "hr", "business"],
}


def parse_list(html: str, page: int = 1) -> tuple[list[Job], bool]:
    soup = BeautifulSoup(html, "lxml")
    postings = []
    for box in soup.select("li.box"):
        a = box.select_one('a[href*="stelle-oeffnen"]')
        title_tag = box.select_one(".jobtitle")
        if not a or not title_tag:
            continue
        title, _, place = normalize_text(title_tag.get_text(" ")).partition(" | ")
        company = box.select_one(".firma")
        employer = normalize_text(company.get_text(" ")) if company else ""
        employer = re.sub(r"^(Premium\s+)?Arbeitgeber:\s*", "", employer)
        sub = box.select_one(".undertitle")
        line = normalize_text(box.select_one(".ort").get_text(" ")) if box.select_one(".ort") else ""
        deadline = re.search(r"Frist:\s*(.+)$", line)
        # "Wien, Österreich" nennt ein Land, "Berlin, Köln" zwei Städte: nur ein bekanntes Land übernehmen
        country = re.search(r",\s*([A-ZÄÖÜ][\wäöüß-]+)$", place)
        if country and not code_from_text(country.group(1)):
            country = None
        postings.append(Job(
            source="KULTweet",
            title=re.sub(r"\(m/\s*w/\s*d\)", "(m/w/d)", title),
            url=urljoin(BASE, a["href"]),
            employer=employer, place=place or line.removeprefix("Ort:").split("|")[0].strip(),
            country=country.group(1) if country else "",
            date_text=f"Frist {deadline.group(1)}" if deadline and "ohne" not in deadline.group(1) else "",
            context=normalize_text(sub.get_text(" ")) if sub else "",
        ))
    has_next = bool(soup.select_one(f'a[href*="page={page + 1}"]'))
    return postings, has_next


def search(net: Net, cfg: dict) -> list[Job]:
    fields = cfg.get("fields") or []
    if not fields:
        for b in cfg.get("areas") or ["daf"]:
            fields += [f for f in FIELDS_PER_AREA.get(b, []) if f not in fields]
    found: dict[str, Job] = {}
    for field_name in fields:
        field_id = FIELDS.get(field_name, field_name)
        for page in range(1, int(cfg.get("max_pages", 6)) + 1):
            url = f"{BASE}/jobs.php?af_id={field_id}" + (f"&page={page}" if page > 1 else "")
            postings, has_next = parse_list(net.text(url), page)
            for s in postings:
                found.setdefault(s.url, s)
            if not has_next:
                break
    return list(found.values())
