"""Jobbörse der Bundesagentur für Arbeit.

Öffentliche Such-API, dieselbe, die arbeitsagentur.de nutzt. Feldnamen der
Version v6 nach career-ops (providers/arbeitsagentur.mjs) und PBP
(job_scraper/bundesagentur.py), beide MIT. Die alten v4-Namen bleiben als
Rückfall stehen.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import quote

from ..model import Job
from ..net import Net

log = logging.getLogger("hss_job_finder.arbeitsagentur")

API_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs"
API_KEY = "jobboerse-jobsuche"  # öffentlicher Schlüssel der Webseite
DETAIL_URL = "https://www.arbeitsagentur.de/jobsuche/jobdetail/"
# PBP: die API antwortet stabiler mit dem User-Agent der iOS-App
USER_AGENT = "Jobsuche/2.12.0 (de.arbeitsagentur.jobboerse; build:1081; iOS 16.0) Alamofire/5.6.2"
DATE_FIELDS = ("datumErsteVeroeffentlichung", "aktuelleVeroeffentlichungsdatum",
                "ersteVeroeffentlichungsdatum", "veroeffentlichungsdatum")

DEFAULT_TERMS = [
    "Deutsch als Fremdsprache", "Deutsch als Zweitsprache", "DaF", "DaZ",
    "Integrationskurs", "Berufssprachkurs", "Deutschlehrer", "Deutschdozent",
    "Lehrkraft Deutsch", "Sprachlehrer Deutsch", "Lektor Deutsch",
]


def detail_url(refnr: str) -> str:
    # career-ops: die Detailseite braucht einen doppelt kodierten Schrägstrich
    return DETAIL_URL + quote(refnr, safe="").replace("%2F", "%252F")


def _place_and_country(raw: dict) -> tuple[str, str]:
    places, countries = [], []
    for entry_cfg in raw.get("stellenlokationen") or []:
        address = (entry_cfg or {}).get("adresse") or {}
        if address.get("ort"):
            places.append(str(address["ort"]))
        if address.get("land"):
            countries.append(str(address["land"]))
    if not places:
        old = raw.get("arbeitsort") or {}
        if old.get("ort"):
            places.append(str(old["ort"]))
        if old.get("land"):
            countries.append(str(old["land"]))
    countries = [l for l in countries if l.upper() not in {"UNGEKLAERT", "UNGEKLÄRT"}]  # Platzhalter der Arbeitsagentur
    abroad_flag = [l for l in countries if l.lower() not in {"deutschland", "germany"}]
    country = abroad_flag[0] if abroad_flag and len(abroad_flag) == len(countries) else (countries[0] if countries else "")
    return " · ".join(dict.fromkeys(places)), country


PAY_UNIT = {"STUNDENLOHN": "Std", "MONATSGEHALT": "Monat", "JAHRESGEHALT": "Jahr", "TAGESSATZ": "Tag"}


def salary(raw: dict) -> str:
    """Vergütung aus den Feldern der Arbeitsagentur, in der Suche wie auf der Detailseite.
    Eine Spanne steht in gehaltsspanneVon/-Bis, ein fester Betrag in festgehalt (Feldnamen nach PBP und eigener Prüfung)."""
    lower, upper = raw.get("gehaltsspanneVon"), raw.get("gehaltsspanneBis")
    if lower in (None, ""):
        lower, upper = raw.get("festgehalt"), None
    if lower in (None, ""):
        return ""

    def amount(x) -> str:
        x = float(x)
        return f"{x:,.0f}".replace(",", ".") if x >= 100 else f"{x:.2f}".replace(".", ",")
    try:
        span = amount(lower) if upper in (None, "") or float(upper) == float(lower) else f"{amount(lower)}–{amount(upper)}"
    except (TypeError, ValueError):
        return ""
    unit = PAY_UNIT.get(str(raw.get("verguetungsangabe") or "").upper(), "")
    return f"{span} €{'/' + unit if unit else ''}"


def work_forms(raw: dict) -> list[str]:
    """Vertrag und Arbeitsform aus den Feldern der Arbeitsagentur. Die Arbeitgeber füllen sie selbst aus,
    sie gelten deshalb vor dem, was das Tool aus dem Anzeigentext liest (requirements.merge_work)."""
    found = []
    duration = str(raw.get("vertragsdauer") or "").upper()
    if duration in ("UNBEFRISTET", "BEFRISTET"):
        found.append(duration.lower())
    if raw.get("homeofficemoeglich"):
        found.append("Homeoffice")
    if raw.get("istArbeitnehmerUeberlassung"):  # nur auf der Detailseite
        found.append("Zeitarbeit")
    return found


def start(raw: dict) -> str:
    """Beginn aus dem Eintrittszeitraum. Liegt er nicht nach der Veröffentlichung oder der letzten Änderung, hat der
    Arbeitgeber meist nur das Tagesdatum stehen lassen: dann gilt "sofort" (an 1301 Stellen geprüft, 12/2026)."""
    begin = str((raw.get("eintrittszeitraum") or {}).get("von") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", begin):
        return ""
    published = [str(raw.get(f) or "")[:10] for f in ("datumErsteVeroeffentlichung", "aenderungsdatum", *DATE_FIELDS)]
    published.append(str((raw.get("veroeffentlichungszeitraum") or {}).get("von") or "")[:10])
    return begin if begin > max(published) else "sofort"


def term(raw: dict) -> tuple[str, int]:
    """Befristung aus den Feldern: (bis-Datum, Monate). Nur bei befristeten Stellen."""
    if str(raw.get("vertragsdauer") or "").upper() != "BEFRISTET":
        return "", 0
    until = str(raw.get("befristetBis") or "")[:10]
    try:
        months = int(raw.get("befristungInMonaten") or 0)
    except (TypeError, ValueError):
        months = 0
    return (until if re.fullmatch(r"\d{4}-\d{2}-\d{2}", until) else ""), months


DAF_OCCUPATION = "Deutsch als Fremdsprache"


def occupations(raw: dict) -> str:
    """Kontext einer Stelle: der Hauptberuf, den der Arbeitgeber gewählt hat. Steht DaF nur unter den weiteren
    Berufen ("Sprachlehrkraft" mit Hauptberuf Fremdsprachenlehrer/in), kommt dieser Beruf dazu. Andere weitere
    Berufe bleiben weg: Arbeitgeber kreuzen dort oft verwandte Fächer an (Germanist/in, Bildungsreferent/in),
    die sonst Stellen in fremde Bereiche ziehen (geprüft an 1143 Stellen, 12/2026)."""
    main = raw.get("hauptberuf") or raw.get("beruf") or ""
    others = raw.get("alleBerufe") or [raw.get("alternativBeruf1"), raw.get("alternativBeruf2")]
    daf = [b for b in others if b and DAF_OCCUPATION in b and DAF_OCCUPATION not in main]
    parts = [main, *daf[:1]]
    if raw.get("quereinstiegGeeignet"):
        parts.append("Quereinstieg geeignet")
    return " · ".join(p for p in parts if p)


def address(raw: dict) -> str:
    """Anschrift des ersten Arbeitsorts, "Straße Nr, PLZ Ort" oder "PLZ Ort". Die Postleitzahl ergibt in Berlin den
    Bezirk (berlin.py) und überall genauere Koordinaten."""
    for entry_cfg in raw.get("stellenlokationen") or []:
        a = (entry_cfg or {}).get("adresse") or {}
        if a.get("plz") and a.get("ort"):
            street = " ".join(str(a[k]) for k in ("strasse", "hausnummer") if a.get(k))
            return f"{street + ', ' if street else ''}{a['plz']} {a['ort']}"
    return ""


def convert(raw: dict) -> Job | None:
    title = raw.get("stellenangebotsTitel") or raw.get("titel") or ""
    refnr = raw.get("referenznummer") or raw.get("refnr") or ""
    if not title or not refnr:
        return None
    place, country = _place_and_country(raw)
    date_text = next((str(raw[f])[:10] for f in DATE_FIELDS if raw.get(f)), "")
    return Job(
        source="Arbeitsagentur",
        title=title,
        url=detail_url(refnr),
        employer=raw.get("firma") or raw.get("arbeitgeber") or "",
        place=place,
        country=country,
        date_text=date_text,
        context=occupations(raw),
        salary=salary(raw),
        work=work_forms(raw),
        remote=str(raw.get("homeofficeprozent") or "") == "100",
        start=start(raw),
        term_end=term(raw)[0],
        term_months=term(raw)[1],
        address=address(raw),
    )


def note_term(posting: Job, term: str) -> None:
    """Merkt an einer Stelle den Fachbegriff, mit dem die Suche sie gefunden hat. Die Suche liefert keinen Anzeigentext,
    und Titel wie "Wissenschaftliche/r Mitarbeiter/in" nennen kein Fach. Die Suche nach "Linguistik" trifft aber auch
    den Anzeigentext. Der Filter nimmt ein Fach aus dem Kontext nur bei Titeln aus Forschung und Lehre ernst
    (filters.RESEARCH), Logopädie oder Vertrieb mit demselben Begriff bleiben draußen."""
    note = f"Suchbegriff: {term}"
    if note not in posting.context:
        posting.context = f"{posting.context} · {note}" if posting.context else note


def result_list(data: dict) -> list[dict]:
    return data.get("ergebnisliste") or data.get("stellenangebote") or []


def search(net: Net, cfg: dict) -> list[Job]:
    terms = cfg.get("search_terms") or DEFAULT_TERMS
    places = cfg.get("locations") or [{}]
    days = int(cfg.get("days", 30))
    offer_types = cfg.get("offer_types") or [1]
    max_pages = int(cfg.get("max_pages", 3))
    request_headers = {"X-API-Key": API_KEY, "User-Agent": USER_AGENT, "Accept": "application/json"}

    found: dict[str, Job] = {}
    # Bundesweite Suche zuerst. War sie vollständig (weniger Treffer als die Seitengrenze),
    # enthält sie alle Treffer aus dem Umkreis schon, die Umkreissuche wird dann übersprungen.
    # Allgemeine Wörter ("Bildung", "Referent") sucht das Tool nur am ersten genannten Ort, dem eigenen
    home = next((o for o in places if o.get("where")), None)
    home_terms = [w for w in cfg.get("search_terms_home") or [] if w not in terms]
    places = sorted(places, key=lambda o: bool(o.get("where")))
    local_terms = set(cfg.get("local_terms") or [])
    field_terms = set(cfg.get("field_terms") or [])
    queries = 0
    for term in [*terms, *home_terms]:
        for kind in offer_types:
            nationwide_complete = False
            for place in places if term not in home_terms else [home] if home else []:
                if place.get("where") and (nationwide_complete or term in (place.get("skip_terms") or ())):
                    continue
                complete = False
                for page in range(1, max_pages + 1):
                    params = {"was": term, "size": 100, "page": page,
                              "angebotsart": kind, "veroeffentlichtseit": days, "pav": "false"}
                    if term in local_terms and not place.get("where"):
                        # Bundesweit nur Stellen, die Homeoffice nennen. Der Filter arbeitszeit=ho der Schnittstelle
                        # liefert immer 0 Treffer (geprüft 12/2026), deshalb steht das Wort in der Suche.
                        params["was"] = f"{term} Homeoffice"
                    if place.get("where"):
                        # Die Schnittstelle der Arbeitsagentur kennt nur die deutschen Namen "wo" und "umkreis".
                        # Mit "where" und "radius" ignoriert sie den Ort und sucht bundesweit.
                        params["wo"] = place["where"]
                        params["umkreis"] = place.get("radius", 50)
                    data = net.get(API_URL, params=params, headers=request_headers).json()
                    queries += 1
                    listing = result_list(data)
                    for raw in listing:
                        posting = convert(raw)
                        if posting:
                            posting = found.setdefault(posting.url, posting)
                            posting.note_term("Arbeitsagentur", term, place.get("where", ""))
                            if term in field_terms:
                                note_term(posting, term)
                    if len(listing) < 100:
                        complete = True
                        break
                if not place.get("where") and term not in local_terms:
                    nationwide_complete = complete
    log.info("Arbeitsagentur: %d Abfragen", queries)
    log.info("Arbeitsagentur: %d Anzeigen vor dem Filter", len(found))
    return list(found.values())
