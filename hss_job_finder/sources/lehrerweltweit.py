"""Lehrer weltweit: Stellen der Deutschen Auslandsschulen (Weltverband Deutscher Auslandsschulen, WDA).

Die Seite https://www.lehrer-weltweit.de/jobs wird auf dem Server gerendert
(geprüft am 13.12.2026, rund 300 Stellen auf einer Seite). Die Liste steht in
<div class="list"><nav><div class="section"><strong>Land</strong><a ...>.
Jeder Link trägt die Filterwerte als Attribute, zum Beispiel data-scs="#1#25#"
(Fächer) oder data-gda="#4#" (Abschluss). Die Bedeutung der Nummern steht in
den Filtermenüs derselben Seite (<nav class="filter-section" data-filter="scs">).

Übernommen werden Stellen mit dem Fach Deutsch als Fremdsprache, mit einem
DaF-Abschluss (Master DaF, Linguistik mit Schwerpunkt DaF), Praktika mit Deutsch,
Quereinstieg mit Deutsch und Stellen mit DaF im Titel. Reine Mathematik- oder Musikstellen usw. fallen weg.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..model import Job, normalize_text
from ..net import Net

LIST_URL = "https://www.lehrer-weltweit.de/jobs"
FILTER_NAMES = {"scs": "Fächer", "gda": "Abschluss", "tcl": "Laufbahn", "cpb": "Lehrbefähigung", "ora": "Einsatzfeld"}
DAF_TITLE = re.compile(r"\bdaf\b|\bdaz\b|deutsch\s+als\s+(fremd|zweit)sprache|\bdfu\b", re.I)


def _codes(value: str | None) -> list[str]:
    return [c for c in (value or "").split("#") if c]


def _labels(soup: BeautifulSoup) -> dict[str, dict[str, str]]:
    names: dict[str, dict[str, str]] = {}
    for nav in soup.select("nav.filter-section[data-filter]"):
        names[nav["data-filter"]] = {a.get("data-uid", ""): normalize_text(a.get_text(" ")) for a in nav.select("a[data-uid]")}
    return names


def is_daf(values: dict[str, list[str]], names: dict[str, dict[str, str]], title: str) -> bool:
    def has(kind: str, pattern: str) -> bool:
        return any(re.search(pattern, names.get(kind, {}).get(c, ""), re.I) for c in values.get(kind, []))
    daf_subject = has("scs", r"fremdsprache|\bdaf\b")
    german = has("scs", r"^deutsch")
    # Ein DaF-Abschluss zählt nur, wenn die Stelle Deutsch betrifft oder kein Fach nennt,
    # manche Schulen kreuzen ihn auch bei Mathematik oder Musik an
    daf_degree = has("gda", r"\bdaf\b") and (german or daf_subject or not values.get("scs"))
    internship_german = has("tcl", r"praktikum") and german
    career_change_german = german and bool(re.search(r"quereinst", title, re.I))
    return daf_subject or daf_degree or internship_german or career_change_german or bool(DAF_TITLE.search(title))


def read_list(html: str, base: str = LIST_URL, areas: tuple[str, ...] | list[str] = ("daf",)) -> list[Job]:
    soup = BeautifulSoup(html, "lxml")
    names = _labels(soup)
    found: dict[str, Job] = {}
    for section in soup.select("div.list div.section"):
        country_tag = section.find("strong")
        country = normalize_text(country_tag.get_text(" ")) if country_tag else ""
        for a in section.select('a[href*="/job/"]'):
            text = normalize_text(a.get_text(" "))
            title, _, place = text.rpartition(",")
            title, place = (title or text).strip(" ,"), place.strip()
            if len(title.split()) <= 2:
                # Kurze Titel wie "Praktika" oder "ADLK" sagen allein nichts, die Liste nennt nur den Ort
                title = f"{title} an einer Deutschen Auslandsschule"
            values = {kind: _codes(a.get(f"data-{kind}")) for kind in FILTER_NAMES}
            daf = is_daf(values, names, title)
            career_change = "degree" in areas and bool(re.search(r"quereinst|seiteneinst", title, re.I))
            if not (daf and "daf" in areas) and not career_change:
                continue
            facts = []
            for kind in ("scs", "gda", "tcl", "cpb"):
                labels = [names.get(kind, {}).get(c, "") for c in values[kind]]
                labels = [x for x in labels if x]
                if labels:
                    facts.append(f"{FILTER_NAMES[kind]}: {', '.join(labels)}")
            url = urljoin(base, a["href"])
            found.setdefault(url, Job(
                source="Lehrer weltweit (Auslandsschulen)", title=title, url=url, place=place, country=country,
                context=". ".join(facts), trusted=True, preset_area="daf" if daf else "degree"))
    return list(found.values())


def search(net: Net, cfg: dict) -> list[Job]:
    url = cfg.get("url") or LIST_URL
    return read_list(net.text(url), url, cfg.get("areas") or ("daf",))
