"""AATG Job Board (American Association of Teachers of German), USA.

https://jobs.aatg.org/jobs?keywords=<begriff> wird auf dem Server gerendert
(geprüft am 13.12.2026, 25 Treffer pro Seite, weitere mit &page=2). Jeder
Treffer ist ein <li class="job-card"> mit Link, Arbeitgeber und Ort.
Die Börse mischt viele fremde Anzeigen ein (Fahrer an der „German Lane“,
KI-Trainer), die der Filter danach aussortiert.
"""
from __future__ import annotations

from urllib.parse import quote

from bs4 import BeautifulSoup

from ..model import Job, normalize_text
from ..net import Net

BASE = "https://jobs.aatg.org"


def parse_list(html: str, page: int = 1) -> tuple[list[Job], bool]:
    soup = BeautifulSoup(html, "lxml")
    postings = []
    for card in soup.select("li.job-card"):
        a = card.select_one("a.job-link[href]") or card.select_one('a[href*="/job/"]')
        if not a:
            continue
        details_map = [normalize_text(s.get_text(" ")) for s in card.select(".job-meta span")]
        details_map = [x for x in details_map if x]
        postings.append(Job(
            source="AATG Job Board (USA)",
            title=a.get_text(" "), url=a["href"],
            employer=details_map[0] if details_map else "",
            place=details_map[1] if len(details_map) > 1 else "",
            country="USA", ad_language="en",
        ))
    return postings, bool(soup.select_one(f'a[href*="page={page + 1}"]'))


def search(net: Net, cfg: dict) -> list[Job]:
    found: dict[str, Job] = {}
    for term in cfg.get("search_terms") or ["german"]:
        for page in range(1, int(cfg.get("pages", 2)) + 1):
            url = f"{BASE}/jobs?keywords={quote(term)}" + (f"&page={page}" if page > 1 else "")
            postings, has_next = parse_list(net.text(url), page)
            for s in postings:
                found.setdefault(s.url, s)
            if not postings or not has_next:
                break
    return list(found.values())
