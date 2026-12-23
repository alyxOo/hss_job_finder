"""DAAD: freie Lektorate und Dozenturen.

Die Liste wird auf dem Server gerendert. Jede Ausschreibung ist ein
<article class="result"> mit Überschrift, Angaben (Standort, Dauer, Beginn)
und einem Link auf /detail/<slug>/.
"""
from __future__ import annotations

import re

from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from ..countries import CODE_TO_NAME, code_from_text as country_code_of
from ..model import Job, normalize_text
from ..net import Net

LIST_URL = ("https://www.daad.de/de/im-ausland-studieren-forschen-lehren/lehren-im-ausland/"
         "freie-lektorate-und-dozenturen/")


def _without_query(url: str) -> str:
    """Nur lr-id bleibt: ohne sie antwortet die Detailseite mit 404, die übrigen Angaben ändern sich mit der Liste."""
    parts = urlsplit(url)
    ident = "&".join(x for x in parts.query.split("&") if x.startswith("lr-id="))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, ident, ""))


def parse_list(html: str, base: str = LIST_URL) -> list[Job]:
    soup = BeautifulSoup(html, "lxml")
    postings = []
    for article in soup.select("article.result"):
        request_headers = article.select_one(".result__headline-content") or article.find(["h2", "h3"])
        link = article.select_one('a[href*="/detail/"]')
        if not request_headers or not link:
            continue
        details_map = {}
        for dt in article.find_all("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                details_map[normalize_text(dt.get_text(" ")).rstrip(": ")] = normalize_text(dd.get_text(" "))
        site = details_map.get("Standort", "")
        title = normalize_text(request_headers.get_text(" "))
        # Nennt der Titel vorne ein Land ("Palästinensische Gebiete - ..., Bethlehem (Langzeitdozentur)"), gilt es vor
        # dem Standort der Liste (dort "Israel"). Die Stadt steht dann am Ende des Titels.
        head = re.split(r"\s+[-–]\s+|,\s*", title, maxsplit=1)
        if len(head) == 2 and country_code_of(head[0]) and len(head[0].split()) <= 3:
            site_country = CODE_TO_NAME[country_code_of(head[0])]
            city = re.sub(r"\s*\([^)]*\)\s*$", "", head[1]).split(",")[-1].strip()
        else:
            site_country, city = site, site
        postings.append(Job(
            source="DAAD",
            title=request_headers.get_text(" "),
            # lr-page und lr-offset ändern sich mit der Liste, Pfad und lr-id nicht
            url=_without_query(urljoin(base, link["href"])),
            employer="DAAD",
            place=city,
            country=site_country or "Ausland",
            date_text=f"Beginn {details_map['Beginn']}" if details_map.get("Beginn") else "",
            context=" | ".join(f"{k}: {v}" for k, v in details_map.items()),
            trusted=True, preset_area="daf",
        ))
    return postings


def search(net: Net, cfg: dict) -> list[Job]:
    postings, page = [], 1
    while page <= int(cfg.get("max_pages", 5)):
        url = LIST_URL if page == 1 else f"{LIST_URL}?lr-page={page}"
        new = parse_list(net.text(url))
        known_items = {s.url for s in postings}
        new = [s for s in new if s.url not in known_items]
        if not new:
            break
        postings += new
        page += 1
    return postings
