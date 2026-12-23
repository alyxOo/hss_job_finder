"""LINGUIST List: Stellen und Praktika für Linguistinnen und Linguisten weltweit.

Öffentliche RSS-Feeds (geprüft am 13.12.2026, je 20 neueste Einträge):
  https://linguistlist.org/issues/rss/jobs
  https://linguistlist.org/issues/rss/internships
Titel haben die Form "Jobs: <Sprache>; <Fachgebiete>: <Stelle>, <Einrichtung>".
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..countries import CODE_TO_NAME, code_from_text
from ..model import Job, normalize_text
from ..net import Net

FEEDS = {
    "jobs": "https://linguistlist.org/issues/rss/jobs",
    "internships": "https://linguistlist.org/issues/rss/internships",
    # Sommer-, Herbst-, Winter- und Frühjahrsschulen. Die Adresse braucht das kodierte Leerzeichen (geprüft am 13.12.2026).
    "summer_schools": "https://linguistlist.org/issues/rss/summer%20schools",
}
PREAMBLE = re.compile(r"^(Jobs|Internships|Support|Summer Schools):\s*", re.IGNORECASE)


def split_title(raw: str) -> tuple[str, str, str]:
    """'Jobs: German; Syntax: Wiss. Mitarbeiter*in, Uni X' -> (Stelle, Einrichtung, Fachgebiete)."""
    rest = PREAMBLE.sub("", normalize_text(raw))
    subject = ""
    # Fachgebiete stehen vor dem letzten ": " vor der Stellenbezeichnung
    if ": " in rest:
        subject, rest = rest.rsplit(": ", 1) if rest.count(": ") == 1 else rest.split(": ", 1)
    posting, _, institution = rest.rpartition(", ")
    if not posting:
        posting, institution = rest, ""
    return posting.strip(), institution.strip(), subject.strip()


def _text(item, name: str) -> str:
    el = item.find(name)
    return el.get_text() if el else ""


def _pub_date(raw: str) -> str:
    """RSS-Datum ("Fri, 11 Dec 2026 10:00:00 GMT") als ISO-Datum."""
    from email.utils import parsedate_to_datetime
    if re.match(r"\d{4}-\d{2}-\d{2}", raw or ""):
        return raw[:10]
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return raw[:10]


def parse_feed(xml: str, kind: str = "jobs") -> list[Job]:
    soup = BeautifulSoup(xml, "xml")
    postings = []
    for item in soup.find_all("item"):
        raw = _text(item, "title")
        link = normalize_text(_text(item, "link") or _text(item, "guid"))
        if not raw or not link:
            continue
        posting, institution, subject = split_title(raw)
        if kind == "summer_schools":  # Titel ist der Name der Schule, ohne Einrichtung dahinter
            posting, institution, subject = PREAMBLE.sub("", normalize_text(raw)), "", ""
        description = normalize_text(_text(item, "description"))
        date_text = _pub_date(_text(item, "pubDate"))
        # Der Feed nennt kein Land. Steht eines im Namen der Einrichtung oder im Titel, gilt das,
        # sonst bleibt der Ort offen (die Stellen sind weltweit, nicht in Deutschland).
        code = code_from_text(institution) or code_from_text(f"{posting}, {institution}")
        country = CODE_TO_NAME.get(code, "") if code else ""
        postings.append(Job(
            source="LINGUIST List" + {"internships": " (Praktika)", "summer_schools": " (Summer Schools)"}.get(kind, ""),
            title=posting or raw,
            url=link,
            employer=institution,
            country=country or "Ort offen",
            date_text=date_text,
            context=f"{subject} | {description}"[:600],
            ad_language="en",
            trusted=True,
            preset_area="summer_schools" if kind == "summer_schools" else "linguistics",
        ))
    return postings


def search(net: Net, cfg: dict) -> list[Job]:
    postings: list[Job] = []
    for kind in cfg.get("feeds") or ["jobs", "internships"]:
        postings += parse_feed(net.text(FEEDS[kind]), kind)
    return postings
