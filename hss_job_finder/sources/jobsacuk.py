"""jobs.ac.uk: Hochschulstellen in Großbritannien und weltweit, auch Promotionsstellen (Studentships).

Die Suchseite https://www.jobs.ac.uk/search/<begriff> wird auf dem Server
gerendert (geprüft am 13.12.2026). Jeder Treffer ist ein
<div class="j-search-result__result"> mit Link, Abteilung, Arbeitgeber,
Ort, Gehalt, Datum und Frist.
"""
from __future__ import annotations

from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from ..countries import code_from_text
from ..model import Job, normalize_text
from ..net import Net

BASE = "https://www.jobs.ac.uk"


def parse_list(html: str) -> list[Job]:
    soup = BeautifulSoup(html, "lxml")
    postings = []
    for hits in soup.select("div.j-search-result__result"):
        a = hits.select_one(".j-search-result__text a[href]") or hits.find("a", href=True)
        if not a:
            continue
        department = hits.select_one(".j-search-result__department")
        employer = hits.select_one(".j-search-result__employer")
        place = ""
        for div in hits.find_all("div"):
            text = normalize_text(div.get_text(" "))
            if text.startswith("Location:"):
                place = text.removeprefix("Location:").strip()
                break
        deadline = hits.select_one(".j-search-result__date--blue")
        info = hits.select_one(".j-search-result__info")
        salary = normalize_text(info.get_text(" ")).removeprefix("Salary:").strip() if info else ""
        if salary.lower().startswith(("please see", "see advert", "competitive")):
            salary = ""
        postings.append(Job(
            source="jobs.ac.uk",
            title=a.get_text(" "),
            url=urljoin(BASE, a["href"]),
            employer=normalize_text(employer.get_text(" ")) if employer else "",
            place=place,
            country=place if code_from_text(place) else "Großbritannien",
            date_text=f"Frist {normalize_text(deadline.get_text(' '))}" if deadline else "",
            context=" | ".join(x for x in (normalize_text(department.get_text(" ")) if department else "",
                                           normalize_text(info.get_text(" ")) if info else "") if x),
            ad_language="en",
            salary=salary[:70],
        ))
    return postings


def search(net: Net, cfg: dict) -> list[Job]:
    found: dict[str, Job] = {}
    for term in cfg.get("search_terms") or ["linguistics"]:
        for s in parse_list(net.text(f"{BASE}/search/{quote(term)}")):
            found.setdefault(s.url, s).note_term("jobs.ac.uk", term)
    return list(found.values())
