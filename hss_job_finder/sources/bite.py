"""b-ite: das Bewerbungsportal vieler Hochschulen, Städte, Akademien und Institute.

Die Seiten betten ihre Stellenliste nur ein (data-bite-jobs-api-listing="kunde:liste"), sie erscheint erst per JavaScript.
Dahinter steht eine öffentliche Schnittstelle: Die Datei der Liste nennt den Schlüssel des Kunden, damit antwortet
https://jobs.b-ite.com/api/v1/postings/search mit allen Stellen samt Ort und Frist. Die robots.txt erlaubt beides
(geprüft 27.12.2026).
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import requests

from ..countries import CODE_TO_NAME
from ..model import Job
from ..net import Blocked, Net

log = logging.getLogger(__name__)

LISTING = re.compile(r"""data-bite-jobs-api-listing=["']([\w.-]+:[\w.-]+)""")
LIST_URL = "https://cs-assets.b-ite.com/{}/jobs-api/{}.min.js"
API = "https://jobs.b-ite.com/api/v1/postings/search"
KEY = re.compile(r"""\b[0-9a-f]{40}\b""")
PAGE_SIZE = 100
MAX_PAGES = 10
GERMAN_TIME = ZoneInfo("Europe/Berlin")


def listings_in(html: str) -> list[str]:
    """Die Listen, die eine Seite einbettet, als "kunde:liste"."""
    return list(dict.fromkeys(LISTING.findall(html)))


def _moment(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(value or "").astimezone(GERMAN_TIME)
    except ValueError:
        return None


def _last_day(value: str | None) -> date | None:
    """Letzter Tag für Bewerbungen. "15.01., 0 Uhr" meint das Ende des 14."""
    moment = _moment(value)
    if moment is None:
        return None
    return moment.date() - timedelta(days=1) if moment.time() == time(0) else moment.date()


def job_from_posting(posting: dict, source: str, country: str = "", area: str = "") -> Job:
    address = posting.get("address") or {}
    published, until = _moment(posting.get("activatedOn") or posting.get("startsOn")), _last_day(posting.get("endsOn"))
    return Job(source=source, title=(posting.get("title") or "")[:200], url=posting.get("url") or "",
               employer=(posting.get("employer") or {}).get("name") or "", place=address.get("city") or "",
               country=CODE_TO_NAME.get((address.get("country") or "").upper(), country), preset_area=area,
               date_text=published.date().isoformat() if published else "", deadline=until.isoformat() if until else "")


def read(net: Net, listings: list[str], source: str, country: str = "", area: str = "") -> list[Job]:
    """Alle Stellen der Listen. Listen eines Kunden haben meist denselben Schlüssel und unterscheiden sich nur in der
    Auswahl (Professuren, Verwaltung), jeder Schlüssel wird deshalb einmal abgefragt."""
    keys: dict[str, None] = {}
    for listing in listings:
        customer, name = listing.split(":", 1)
        try:
            key = KEY.search(net.text(LIST_URL.format(customer, name)))
        except Blocked:
            raise
        except requests.HTTPError as error:  # eine Liste ohne Datei hält die übrigen nicht auf
            log.info("%s: Liste %s nicht lesbar: %s", source, listing, error)
            continue
        if key:
            keys[key[0]] = None
    found: dict[str, Job] = {}
    for key in keys:
        for page in range(MAX_PAGES):
            data = net.post_json(API, {"key": key, "channel": 0, "locale": "de", "sort": {"by": "title", "order": "asc"},
                                       "page": {"num": PAGE_SIZE, "offset": page * PAGE_SIZE}})
            postings = data.get("jobPostings") or []
            for posting in postings:
                if posting.get("url") and posting.get("title"):
                    found.setdefault(posting["url"], job_from_posting(posting, source, country, area))
            if len(postings) < PAGE_SIZE:
                break
    return list(found.values())
