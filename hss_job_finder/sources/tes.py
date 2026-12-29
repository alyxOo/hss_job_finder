"""Tes: Lehrerstellen in Großbritannien und an internationalen Schulen weltweit.

Tes hat keine offizielle API. Die Suchseite lädt ihre Treffer über eine
öffentliche tRPC-Abfrage, deren Aufbau career-ops (providers/tes.mjs, MIT)
am 09.11.2026 dokumentiert hat:
  - limit höchstens 50, sonst kommen null Treffer
  - jeder Schlüssel in filters ist Pflicht, sonst HTTP 400
  - siteCountry "gb" ist die ganze Börse, "us" liefert nichts
"""
from __future__ import annotations

import json
from urllib.parse import urlencode, urljoin

from ..countries import code_from_text
from ..model import Job, normalize_text
from ..net import Net
from ..places import CITY_COUNTRY

ORIGIN = "https://www.tes.com"
SEARCH_URL = ORIGIN + "/jobs/api/trpc/jobs.search"
PAGE_SIZE = 50


def search_url(keyword: str, page: int) -> str:
    payload = {"0": {"json": {
        "limit": PAGE_SIZE,
        "filters": {
            "keywords": keyword, "locations": [], "excludedLocations": [],
            "filters": {"contractTerms": [], "contractTypes": [], "subjects": [], "workplaces": [],
                        "positions": [], "location": {"distance": 30, "distanceUnit": "mi"}},
            "sort": "date", "page": page,
        },
        "siteCountry": "gb",
    }}}
    return f"{SEARCH_URL}?{urlencode({'batch': '1', 'input': json.dumps(payload)})}"


def read_response(data) -> list[Job]:
    first = data[0] if isinstance(data, list) and data else {}
    if isinstance(first, dict) and first.get("error"):
        raise ValueError(f"Tes meldet einen Fehler: {first['error']}")
    content = (((first or {}).get("result") or {}).get("data") or {}).get("json") or {}
    if not isinstance(content.get("jobs"), list):
        raise ValueError("Tes: unerwartete Antwort, Schnittstelle geändert?")
    jobs = []
    for item in content["jobs"]:
        title, path = item.get("title"), item.get("canonicalUrl")
        if not title or not path:
            continue
        place = normalize_text(item.get("displayLocation") or "")
        deadline = ((item.get("application") or {}).get("closeDate") or "")[:10]
        jobs.append(Job(
            source="Tes", title=title, url=urljoin(ORIGIN, path),
            employer=((item.get("employer") or {}).get("name") or ""), place=place,
            # Tes nennt bei Stellen in Großbritannien oft nur Grafschaft oder Stadtteil (Kent, Harrow)
            country=place.split(",")[-1].strip() if code_from_text(place) else CITY_COUNTRY.get(place, "Großbritannien"),
            date_text=f"Frist {deadline}" if deadline else "",
            context=item.get("shortDescription") or "", ad_language="en",
            salary=normalize_text(str(((item.get("salary") or {}).get("range")) or ""))[:70],
        ))
    return jobs


def search(net: Net, cfg: dict) -> list[Job]:
    found: dict[str, Job] = {}
    for keyword in cfg.get("search_terms") or ["German teacher", "teacher of German", "German"]:
        for page in range(1, int(cfg.get("max_pages", 3)) + 1):
            batch = read_response(net.get(search_url(keyword, page)).json())
            for s in batch:
                found.setdefault(s.url, s).note_term("Tes", keyword)
            if len(batch) < PAGE_SIZE:
                break
    return list(found.values())
