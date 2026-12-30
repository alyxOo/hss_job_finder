"""EURES: das Stellenportal der EU mit den Stellen der staatlichen Arbeitsvermittlungen aus rund 30 Ländern.

Die Suchseite https://europa.eu/eures/portal/jv-se/search lädt ihre Treffer über eine öffentliche Schnittstelle
(POST /eures/api/jv-searchengine/public/jv-search/search, ohne Schlüssel, geprüft am 20.12.2026). Jeder Treffer
bringt Titel, Arbeitgeber, Land und den vollen Anzeigentext. Den Ort und das Gehalt liefert erst die Einzelansicht
(GET .../jv/id/<id>), sie wird einmal je Stelle abgerufen und im Merkzettel behalten.

Die robots.txt von europa.eu sperrt /eures/ nicht, verlangt aber 10 Sekunden zwischen zwei Abrufen (net.SLOW_HOSTS).
Gesucht wird ein Wort im Titel (title), je Land und Wort eine Abfrage: Mehrere Wörter verknüpft die Schnittstelle mit "oder".
Oder eine ganze Berufsgruppe (occupations, Nummern der internationalen Klassifikation ISCO-08), eine Abfrage für alle Länder.
Damit kommen auch Stellen, deren Titel in der Landessprache steht. words grenzt sie auf Anzeigen ein, die irgendwo eines
dieser Wörter nennen (geprüft 27.12.2026).
"""
from __future__ import annotations

import html as html_lib
import logging
import re
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

from ..countries import CODE_TO_NAME
from ..markup import block_text
from ..model import Job, normalize_text
from ..net import Blocked

log = logging.getLogger(__name__)

API = "https://europa.eu/eures/api/jv-searchengine/public"
SEARCH_URL = f"{API}/jv-search/search"
DETAIL_URL = API + "/jv/id/{id}?requestLang=de&preferredLang=null"
PAGE_URL = "https://europa.eu/eures/portal/jv-se/jv-details/{id}?lang=de"
PAGE_SIZE = 50
ATTEMPTS = 3  # so oft wird eine Suche gestellt. In jedem Lauf scheitern andere fünf bis sieben von 25 mit HTTP 400 (28.12.2026)
MAX_CHARS = 12000
INTERVALS = {"month": "Monat", "year": "Jahr", "hour": "Stunde", "week": "Woche", "day": "Tag"}


COUNTRY_CODE = {"EL": "GR", "UK": "GB"}  # die EU schreibt Griechenland EL
OCCUPATION = "http://data.europa.eu/esco/isco/C{}"  # ISCO-08, etwa 2353 Sprachlehrkräfte, 2643 Übersetzer und Linguisten


def search_body(word: str, countries: str | list[str], page: int = 1, period: str | None = "LAST_MONTH",
                occupations: list[int] | tuple = (), anywhere: bool = False) -> dict:
    return {
        "resultsPerPage": PAGE_SIZE, "page": page, "sortSearch": "MOST_RECENT",
        "keywords": [{"keyword": word, "specificSearchCode": "EVERYWHERE" if anywhere else "TITLE"}] if word else [],
        "publicationPeriod": period, "occupationUris": [OCCUPATION.format(n) for n in occupations], "skillUris": [],
        "requiredExperienceCodes": [],
        "positionScheduleCodes": [], "sectorCodes": [], "educationAndQualificationLevelCodes": [],
        "positionOfferingCodes": [], "locationCodes": [countries] if isinstance(countries, str) else list(countries),
        "euresFlagCodes": [], "otherBenefitsCodes": [],
        "requiredLanguages": [], "minNumberPost": None, "sessionId": "hss_job_finder",
    }


def _text(raw: str) -> str:
    if not raw:
        return ""
    return block_text(BeautifulSoup(html_lib.unescape(raw), "lxml"))[:MAX_CHARS]


def _date(ms) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).strftime("%d.%m.%Y")
    except (TypeError, ValueError, OSError):
        return ""


# Österreich nennt statt des Arbeitgebers "siehe Beschreibung", Frankreich "Non renseigné". Als Name würden sie Stellen verschiedener Firmen
# zu einer machen (duplicates). Tschechien hängt an den Titel die Berufsgruppe an.
NO_EMPLOYER = re.compile(r"siehe\s+beschreibung|non\s+renseigné|not\s+specified|n/?a|-+", re.I)
OCCUPATION_LABEL = re.compile(r",\s*Lektoři a učitelé jazyků na ostatních školách\s*$")


def job_from_hit(hit: dict) -> Job:
    countries = list((hit.get("locationMap") or {}).keys())
    code = COUNTRY_CODE.get(countries[0].upper(), countries[0].upper()) if countries else ""
    languages = hit.get("availableLanguages") or []
    employer = normalize_text((hit.get("employer") or {}).get("name") or "")
    return Job(
        source="EURES",
        title=OCCUPATION_LABEL.sub("", hit.get("title", "")),
        url=PAGE_URL.format(id=hit["id"]),
        employer="" if NO_EMPLOYER.fullmatch(employer) else employer,
        country=CODE_TO_NAME.get(code, code),
        date_text=_date(hit.get("lastModificationDate") or hit.get("creationDate")),
        description=_text(hit.get("description", "")),
        ad_language=languages[0] if languages else "",
    )


# Kürzel niederländischer Provinzen hinter Ortsnamen (UWV), bleiben groß
PROVINCES = {"ZH", "NH", "GLD", "NB", "LB", "OV", "UT", "FR", "DR", "GR", "ZL", "FL"}
SMALL_WORDS = {"en", "aan", "den", "de", "op", "bij", "in", "het", "ter", "van"}


def city_name(city: str) -> str:
    """Orte in Großbuchstaben normal schreiben, Provinzkürzel und kleine Bindewörter ausgenommen. Spanien schreibt statt des Orts manchmal
    die Nummer der Provinz (ES212)."""
    city = normalize_text(city)
    if re.fullmatch(r"[A-Z]{2}[A-Z]?\d{1,3}", city):
        return ""
    if not city.isupper():
        return city
    words = []
    for i, w in enumerate(city.split(" ")):
        if w in PROVINCES:
            words.append(w)
        elif i and w.lower() in SMALL_WORDS:
            words.append(w.lower())
        else:
            words.append("-".join(part.capitalize() for part in w.split("-")))
    return " ".join(words)


def detail_facts(data: dict) -> dict:
    """Ort, Beginn und Gehalt aus der Einzelansicht. Ansprechpersonen werden nicht übernommen."""
    profiles = data.get("jvProfiles") or {}
    profile = next(iter(profiles.values()), {}) if profiles else {}
    city = next((loc.get("cityName") for loc in profile.get("locations") or [] if loc.get("cityName")), "") or ""
    facts = {"city": city_name(city)}
    start = (profile.get("employmentPeriod") or {}).get("startDate")
    if start:
        facts["start"] = _date(start)
    salaries = ((profile.get("offeredRemunerationPackage") or {}).get("salaries")) or []
    if salaries:
        pay = salaries[0]
        low, high = pay.get("minimumSalary"), pay.get("maximumSalary")
        amount = f"{low}–{high}" if low and high and low != high else str(low or high or "")
        if amount:
            per = INTERVALS.get(pay.get("payingIntervalCode") or "", "")
            facts["salary"] = f"{amount} {pay.get('currencyCode') or ''}{' pro ' + per if per else ''}".strip()
    return facts


def ad_text(net, url: str) -> str:
    """Anzeigentext zu einer Adresse des Portals. Die Seite selbst lädt ihn erst per JavaScript, die Schnittstelle
    liefert ihn direkt. Gebraucht für Stellen, die aus einem früheren Lauf übernommen wurden."""
    job_id = url.split("/jv-details/", 1)[1].split("?", 1)[0]
    data = net.json(DETAIL_URL.format(id=job_id))
    profile = next(iter((data.get("jvProfiles") or {}).values()), {})
    return _text(f"{profile.get('title') or ''}\n{profile.get('description') or ''}")


def apply_detail(s: Job, facts: dict) -> None:
    if facts.get("city") and not s.place:
        s.place = city_name(facts["city"])
    if facts.get("salary") and not s.salary:
        s.salary = facts["salary"]
    if facts.get("start"):
        s.context = f"{s.context} | Beginn {facts['start']}".strip(" |")


def queries(cfg: dict) -> list[dict]:
    """Die Abfragen aus der Konfiguration: Berufsgruppen einmal für alle Länder, Titelwörter einzeln je Land."""
    found = []
    for entry in cfg.get("searches") or []:
        countries = entry.get("countries") or []
        if entry.get("occupations"):
            found.append({"word": entry.get("words", ""), "countries": countries, "occupations": entry["occupations"], "anywhere": True})
        found += [{"word": word, "countries": country} for country in countries for word in entry.get("title") or []]
    return found


def search(net, cfg: dict, state: dict) -> list[Job]:
    found: dict[str, tuple[str, Job]] = {}
    max_pages = int(cfg.get("max_pages", 2))
    period = cfg.get("period", "LAST_MONTH")
    waiting = [(query, 1) for query in queries(cfg)]
    for attempt in range(1, ATTEMPTS + 1):
        failed = []
        for query, page in waiting:
            while page <= max_pages:
                try:
                    data = net.post_json(SEARCH_URL, search_body(page=page, period=period, **query))
                except Blocked:
                    raise  # gesperrt heißt gesperrt: keine weiteren Abrufe in diesem Lauf
                except requests.RequestException as error:
                    answer = " ".join(getattr(error.response, "text", "").split())[:200]
                    log.info("EURES-Suche %s in %s nicht beantwortet (Versuch %d): %s %s", query["word"], query["countries"], attempt, error, answer)
                    failed.append((query, page))
                    last_error = error
                    break
                hits = data.get("jvs") or []
                for hit in hits:
                    if hit.get("id"):
                        job = found.setdefault(hit["id"], (hit["id"], job_from_hit(hit)))[1]
                        job.note_term("EURES", "Beruf " + ", ".join(map(str, query["occupations"])) if query.get("occupations") else query["word"])
                if len(hits) < PAGE_SIZE:
                    break
                page += 1
        if not failed:
            break
        waiting = failed
    if failed and not found:
        raise last_error
    # Ort und Gehalt aus der Einzelansicht, einmal je Stelle, höchstens max_details neue Abrufe pro Lauf und nur
    # für Stellen, die in einen Bereich fallen ("German" im Titel trifft auch Kundenservice mit Deutsch)
    from .. import filters
    stored = state.setdefault("eures", {})
    budget = int(cfg.get("max_details", 40))
    for job_id, s in found.values():
        if job_id not in stored and budget > 0 and filters.areas_of(s):
            budget -= 1
            try:
                stored[job_id] = detail_facts(net.json(DETAIL_URL.format(id=job_id)))
            except Exception as error:  # eine fehlende Einzelansicht hält die Suche nicht auf
                log.info("EURES-Einzelansicht %s nicht lesbar: %s", job_id, error)
                continue
        apply_detail(s, stored.get(job_id, {}))
    if found:  # nach einem fehlgeschlagenen Abruf bleibt der Merkzettel, wie er ist
        for job_id in list(stored):
            if job_id not in found:
                del stored[job_id]
    return [s for _, s in found.values()]
