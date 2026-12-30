"""Indeed (Deutschland und Ausland) und optional LinkedIn über JobSpy.

JobSpy (python-jobspy, MIT) wird nur gebraucht, wenn diese Quelle aktiv ist:
    pip install -e ".[abroad]"
In Deutschland findet Indeed vor allem private Sprachschulen. Im Ausland
sucht es mit englischen Begriffen nach Stellen wie "German Teacher".
"""
from __future__ import annotations

import logging

from .. import places
from ..countries import code_from_text
from ..highlights import FREE_MOVEMENT
from ..requirements import text_language
from ..model import Job

GERMAN_TERMS = ["Deutsch als Fremdsprache", "DaF Lehrkraft", "Integrationskurs Lehrkraft"]
ENGLISH_TERMS = ["German teacher", "German lecturer", "teacher of German"]
# Ländernamen wie JobSpy sie für Indeed erwartet
ABROAD = ["UK", "Ireland", "USA", "Canada", "Australia", "New Zealand", "Netherlands", "Belgium",
           "Spain", "France", "Italy", "Switzerland", "Austria", "Poland", "Czech Republic",
           "Luxembourg", "Sweden", "Norway", "Denmark", "Finland",
           "Singapore", "Hong Kong", "United Arab Emirates", "Mexico", "Vietnam",
           # Working-Holiday-Länder
           "Japan", "South Korea", "Taiwan", "Argentina", "Chile", "Brazil", "Uruguay", "Israel"]
REMOTE_TERMS = ["Deutsch als Fremdsprache", "Deutschlehrer", "Deutschtrainer", "Linguist"]
REMOTE_COUNTRIES = ["Germany", "Austria", "Switzerland", "UK", "Ireland", "USA", "Canada"]
# Indeed zeigt in nicht englischsprachigen Ländern meist Titel in der Landessprache.
# Geprüft am 13.12.2026: es.indeed.com liefert für "German teacher" fast nur "Profesor de alemán".
COUNTRY_TERMS = {
    "Spain": ["profesor de alemán"], "Mexico": ["profesor de alemán"], "Argentina": ["profesor de alemán"],
    "Chile": ["profesor de alemán"], "Uruguay": ["profesor de alemán"], "Brazil": ["professor de alemão"],
    # Sprachschulen und Firmenkurse: in Frankreich "formateur", in den Niederlanden "trainer" (28.12.2026)
    "France": ["professeur d'allemand", "formateur allemand"], "Belgium": ["professeur d'allemand", "docent Duits"],
    "Italy": ["insegnante di tedesco", "docente di tedesco"], "Netherlands": ["docent Duits", "trainer Duits"], "Poland": ["nauczyciel niemieckiego", "lektor niemieckiego"],
    "Czech Republic": ["lektor němčiny"],
    "Switzerland": ["Deutsch als Fremdsprache", "Deutsch als Zweitsprache", "DaF", "Deutschlehrer"],
    "Austria": ["Deutsch als Fremdsprache", "Deutsch als Zweitsprache", "DaF", "Deutschtrainer", "ÖIF", "ÖSD"],  # Prüfungen (30.12.2026)
    "Luxembourg": ["Deutsch als Fremdsprache", "Deutschlehrer", "professeur d'allemand"],
    # Skandinavien und Finnland: nur deutsche und englische Begriffe. Anzeigen in der Landessprache
    # setzen die Landessprache voraus und sind deshalb nicht gesucht.
    "Sweden": ["Deutschlehrer", "Deutsch als Fremdsprache"], "Norway": ["Deutschlehrer", "Deutsch als Fremdsprache"],
    "Denmark": ["Deutschlehrer", "Deutsch als Fremdsprache"], "Finland": ["Deutschlehrer", "Deutsch als Fremdsprache"], "Japan": ["ドイツ語講師"], "South Korea": ["독일어 강사"],
    "Taiwan": ["德語老師"], "Vietnam": ["German teacher"],
}

# Landessprachen, in denen das Tool im Ausland alle gewählten Bereiche sucht (Begriffe aus der config.yaml)
COUNTRY_LANGUAGES = {
    "Austria": ["de"], "Switzerland": ["de", "fr"], "Luxembourg": ["de", "fr"], "France": ["fr"], "Belgium": ["fr", "nl"],
    "Netherlands": ["nl"],
    "Canada": ["fr"], "Morocco": ["fr"], "Spain": ["es"], "Mexico": ["es"], "Argentina": ["es"], "Chile": ["es"],
    "Uruguay": ["es"], "Colombia": ["es"], "Peru": ["es"], "Ecuador": ["es"], "Costa Rica": ["es"], "Panama": ["es"],
    "Venezuela": ["es"],
}


def _jobspy():
    try:
        from jobspy import scrape_jobs
    except ImportError as e:
        raise RuntimeError('Für Indeed/LinkedIn bitte  pip install -e ".[abroad]"  ausführen') from e
    return scrape_jobs


KM_PER_MILE = 1.609  # Indeed rechnet den Umkreis in Meilen, die Konfiguration in Kilometern


INTERVAL = {"hourly": "Std", "daily": "Tag", "weekly": "Woche", "monthly": "Monat", "yearly": "Jahr"}


def _salary(z: dict) -> str:
    def parse_number(x):
        try:
            f = float(x)
        except (TypeError, ValueError):
            return None
        return None if f != f or f <= 0 else f  # NaN aussortieren
    lower, upper = parse_number(z.get("min_amount")), parse_number(z.get("max_amount"))
    if lower is None and upper is None:
        return ""
    w = str(z.get("currency") or "").replace("nan", "")
    unit = INTERVAL.get(str(z.get("interval") or ""), "")
    f = lambda x: f"{x:,.0f}".replace(",", ".") if x >= 100 else f"{x:.2f}".replace(".", ",")
    span = f(lower or upper) if not (lower and upper) or lower == upper else f"{f(lower)}–{f(upper)}"
    return f"{span} {w}{'/' + unit if unit else ''}".strip()


def _postings(table, source: str, country: str, language: str, remote: bool = False) -> list[Job]:
    postings = []
    for z in table.to_dict("records"):
        url = str(z.get("job_url") or "")
        if not url:
            continue
        place = ", ".join(str(z[k]) for k in ("city", "state") if z.get(k) and str(z[k]) != "nan") or str(z.get("location") or "")
        description = str(z.get("description") or "")
        postings.append(Job(
            source=source, title=str(z.get("title") or ""), url=url,
            employer=str(z.get("company") or ""), place=place if place != "nan" else "",
            country=country, date_text=str(z.get("date_posted") or "")[:10],
            context=description[:600], description=description if description != "nan" else "",
            # Sprache am Anzeigentext erkannt, sonst die des Landes (eine Anzeige auf Spanisch verlangt Spanisch)
            ad_language=text_language(description) or language,
            salary=_salary(z), remote=remote,
        ))
    return postings


def search(cfg: dict) -> tuple[list[Job], list[str]]:
    scrape_jobs = _jobspy()
    days = int(cfg.get("days", 30))
    n_count = int(cfg.get("results", 100))
    found: dict[str, Job] = {}
    errors: list[str] = []

    def remember(postings, term, where, remote=False):
        for s in postings:
            s = found.setdefault(s.url, s)
            s.remote = s.remote or remote
            s.note_term("Indeed", term, f"{where}, remote" if remote else where)

    # Begriffe der Bereiche mit sehr vielen Stellen (Marketing, Redaktion, Bildung): nur im Umkreis und ortsunabhängig
    local_terms = [t for t in (cfg.get("local_terms") or []) if isinstance(t, str)]
    if cfg.get("germany", True):
        # Erst der eigene Ort mit Umkreis, dann ganz Deutschland. Früher las diese Stelle den falschen
        # Schlüssel ("place"), der Ort aus der Konfiguration ("location") wurde deshalb nie benutzt.
        home = cfg.get("location") or cfg.get("place") or ""
        # nationwide: false (Kulturgeographie): nur der eigene Ort mit Umkreis
        radius = int(cfg.get("radius", 50))
        spots = [(home, radius, ())] if home else []
        # Weitere Orte (Berlin) mit eigenem Umkreis, skip_terms wie bei der Arbeitsagentur
        spots += [(p["where"], int(p.get("radius", radius)), p.get("skip_terms") or ()) for p in cfg.get("more_locations") or []]
        if cfg.get("nationwide", True) and home != "Deutschland":
            spots.append(("Deutschland", radius, local_terms))
        for where, distance, skipped in spots:
            # Allgemeine Wörter ("Bildung", "Referent") nur am eigenen Ort
            general = cfg.get("search_terms_home") or [] if where == home else []
            for term in dict.fromkeys([*(cfg.get("search_terms") or GERMAN_TERMS), *general]):
                if term in skipped:
                    continue
                try:
                    remember(_postings(scrape_jobs(site_name=["indeed"], search_term=term,
                                                location=where, distance=round(distance / KM_PER_MILE),
                                                results_wanted=n_count, hours_old=days * 24, country_indeed="Germany",
                                                description_format="markdown"), "Indeed", "", "de"), term, where)
                except Exception as e:  # noqa: BLE001
                    errors.append(f"Indeed DE ({term}, {where}): {e}")

    terms_en = cfg.get("search_terms_english") or ENGLISH_TERMS
    # Außerhalb von EU, EWR und Schweiz bleiben nur Stellen für DaF, Linguistik und KI-Annotation auf der Seite
    # (rules.out_of_reach), andere Begriffe braucht das Tool dort nicht zu suchen
    few = cfg.get("terms_outside_eu")
    outside = lambda country: few is not None and code_from_text(country) not in FREE_MOVEMENT
    # Ortsunabhängige Stellen: Indeeds eigener Filter "Remote", seit JobSpy 1.5 auch mit dem Alter der Anzeige (hours_old)
    if cfg.get("remote", True):
        for country in cfg.get("remote_countries") or REMOTE_COUNTRIES:
            german = country in ("Germany", "Austria", "Switzerland")
            terms = (cfg.get("search_terms_remote") or REMOTE_TERMS) if german else few if outside(country) else terms_en
            if country == "Germany":
                terms = list(dict.fromkeys(list(terms) + local_terms))
            for term in terms:
                try:
                    table = scrape_jobs(site_name=["indeed"], search_term=term, results_wanted=n_count, is_remote=True,
                                        hours_old=days * 24, country_indeed=country, description_format="markdown")
                    postings = _postings(table, "Indeed" if country == "Germany" else f"Indeed {country}",
                                         "" if country == "Germany" else country, "de" if german else "en", remote=True)
                    if term in local_terms:
                        # Der Filter "Remote" nimmt auch Hybridstellen in anderen Städten mit. Für Marketing, Redaktion
                        # und Bildung bleibt nur, was Ort, Titel oder Anzeigentext ortsunabhängig nennt.
                        postings = [s for s in postings if places.fully_remote(s)]
                    remember(postings, term, country, remote=True)
                except Exception as e:  # noqa: BLE001
                    errors.append(f"Indeed Remote {country} ({term}): {e}")
                    break
    # DaF-Begriffe in der Landessprache je Land, ergänzt um "country_terms" aus der config.yaml
    country_terms = {**COUNTRY_TERMS, **(cfg.get("country_terms") or {})}
    for country in (cfg.get("countries_abroad") or ABROAD) if cfg.get("abroad", True) else []:
        # DaF-Begriffe in der Landessprache nur, wenn DaF überhaupt gesucht wird
        extra = list(country_terms.get(country, [])) if cfg.get("daf", True) else []
        by_language = cfg.get("terms_by_language") or {}
        if not outside(country):
            extra += [w for code in COUNTRY_LANGUAGES.get(country, []) for w in by_language.get(code, [])]
        for term in list(dict.fromkeys((few if outside(country) else terms_en) + extra)):
            try:
                remember(_postings(scrape_jobs(site_name=["indeed"], search_term=term, results_wanted=n_count,
                                            hours_old=days * 24, country_indeed=country, description_format="markdown"),
                                f"Indeed {country}", country, "en"), term, country)
            except Exception as e:  # noqa: BLE001
                errors.append(f"Indeed {country} ({term}): {e}")
                break  # dieses Land sperrt oder wird nicht unterstützt, nächstes Land

    if cfg.get("linkedin", False):
        for term in terms_en:
            try:
                remember(_postings(scrape_jobs(site_name=["linkedin"], search_term=term,
                                            location=cfg.get("linkedin_location", "Europe"), results_wanted=n_count,
                                            hours_old=days * 24, linkedin_fetch_description=True),
                                "LinkedIn", "Ausland", "en"), term, "LinkedIn")
            except Exception as e:  # noqa: BLE001
                errors.append(f"LinkedIn ({term}): {e}")
                break
    logging.getLogger("hss_job_finder.indeed").info("Indeed (%s): %d Anzeigen vor dem Filter, %d Fehler",
                                                 cfg.get("location") or "Deutschland", len(found), len(errors))
    return list(found.values()), errors
