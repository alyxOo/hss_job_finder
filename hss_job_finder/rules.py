"""Regeln für die gesammelten Stellen: Ausschlüsse (Praktika, Promotion, fremde Pflichtsprachen, Sperrwörter aus der
Konfiguration), veraltete Anzeigen und was nach dem Lesen des Anzeigentexts wegfällt. Der Ablauf steht in cli.py."""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from urllib.parse import unquote, urlparse

from . import highlights, filters as job_filter
from . import requirements as req
from .countries import country_code
from .model import Job
from .filters import field_of
from .filters.geography import GEO_AREAS, fitting_degree, geo_degree_mismatch

def exclusions(cfg: dict) -> list[tuple[str, object]]:
    """Ausschlussregeln nach dem Lesen der Anzeigen als (Meldung, Stelle fällt heraus?).

    Jede Regel hängt an einem Schalter in der config.yaml. Summer Schools sind von den Regeln zu
    Stufe, Praktikum und Promotion ausgenommen, weil sie keine Stellen sind."""
    def school(s: Job) -> bool:
        return s.areas == ["summer_schools"]

    rules = []
    levels = set(cfg.get("levels") or [])
    if levels:
        rules.append(("Stufe: %d Stellen außerhalb der gewählten Stufen gestrichen",
                      lambda s: not school(s) and (s.level or "ohne Angabe") not in levels))
    if cfg.get("exclude_internships"):
        rules.append(("Praktika: %d gestrichen", lambda s: not school(s) and (
            bool(INTERNSHIP_TITLE.search(s.title)) or "Praktikum laut Anzeige" in s.requirements)))
    if cfg.get("exclude_student_jobs"):
        rules.append(("Studentenjobs: %d gestrichen", lambda s: not school(s) and bool(STUDENT_JOB.search(s.title))))
    if cfg.get("exclude_teaching_license"):
        rules.append(("Lehramt: %d Stellen, die eine Lehrbefähigung verlangen, gestrichen",
                      lambda s: not school(s) and highlights.needs_teaching_license(s)))
    if cfg.get("exclude_school_service_abroad"):
        rules.append(("Schuldienst im Ausland: %d gestrichen",
                      lambda s: s.abroad and bool(highlights.SCHOOL_SERVICE.search(s.title))))
    # Unbezahlt (Ehrenamt) und nur für Staatsangehörige eines anderen Landes: keine Stelle, auf die man sich bewerben kann
    rules.append(("Unbezahlt: %d gestrichen", lambda s: "unbezahlt" in s.requirements))
    rules.append(("Nur für Staatsangehörige: %d gestrichen", lambda s: "nur Staatsangehörige" in s.requirements))
    # Auch ein Vermerk auf der Karte der Liste zählt ("nur für HU-Mitarbeitende", HU Berlin), die Anzeige wiederholt ihn nicht immer
    rules.append(("Nur für eigenes Personal: %d gestrichen",
                  lambda s: "nur für eigenes Personal" in s.requirements or bool(req.OWN_STAFF_ONLY.search(s.context))))
    # Notrufannahme ("Communications Officer" in den USA) ist keine Kommunikationsstelle
    rules.append(("Notruf-Leitstellen: %d gestrichen", lambda s: "Notruf-Leitstelle" in s.requirements))
    native = {x.lower() for x in cfg.get("native_languages") or []}
    if native:
        rules.append(("Sprachen: %d Stellen mit verlangter anderer Muttersprache gestrichen",
                      lambda s: "daf" not in s.areas and any(
                          "Muttersprache" in entry and entry.split(" ")[0].lower() not in native for entry in s.languages)))
    allowed = {x.lower() for x in cfg.get("allowed_required_languages") or []}
    if allowed:
        rules.append(("Sprachen: %d Stellen mit anderer Pflichtsprache gestrichen",
                      lambda s: other_required_language(s, allowed)))
    # Technische Redaktion nur, wenn kein Technikfach verlangt wird. Gilt für Stellen, die allein über diesen
    # Bereich auf die Seite kämen.
    rules.append(("Technische Redaktion: %d Stellen mit verlangtem Technikfach gestrichen",
                  lambda s: s.areas == ["techwriting"] and bool(s.tech_req)))
    # Ohne gelesenen Anzeigentext ist offen, ob ein Technikfach verlangt wird. Solche Stellen erscheinen erst,
    # wenn die Anzeige gelesen ist (je Seite 60 pro Lauf, der Rest in den nächsten Läufen).
    rules.append(("Technische Redaktion: %d Stellen warten noch auf das Lesen der Anzeige",
                  lambda s: s.areas == ["techwriting"] and not (s.ad_read or s.description)))
    # Marketing nur, wenn nicht ausschließlich ein Wirtschafts- oder Designfach verlangt wird (gilt für Stellen, die allein
    # über Marketing auf die Seite kämen; Stellen auch aus Redaktion oder Linguistik bleiben)
    rules.append(("Marketing: %d Stellen mit verlangtem Wirtschafts- oder Designstudium gestrichen",
                  lambda s: s.areas == ["marketing"] and bool(s.biz_req)))
    # Kulturgeographie: Stellen, die nur über dieses Fachgebiet auf die Seite kämen und laut Anzeige ein fremdes Fach
    # verlangen (Ingenieurwesen, Architektur, Jura, Städtebau). Der Beruf bei der Arbeitsagentur zählt nur, solange die Anzeige ungelesen ist
    rules.append(("Kulturgeographie: %d Stellen mit verlangtem fremdem Fach gestrichen",
                  lambda s: bool(s.areas) and all(field_of(a) == "geo" for a in s.areas)
                  and bool(s.geo_mis or not s.ad_read and geo_degree_mismatch(s.description, s.context))))
    # Kulturgeographie nur mit erfüllbaren Voraussetzungen (Wunsch vom 19.12.2026): Stellen, die allein über dieses
    # Fachgebiet auf die Seite kämen, erscheinen erst mit gelesener Anzeige (sonst ist offen, welches Fach verlangt
    # wird), außer sie stammen von Seiten, die nur Stellen der Stadt- und Raumforschung zeigen (gemerkter Bereich).
    # Studentenjobs verlangen eine Einschreibung und fallen weg.
    geo_only = lambda s: bool(s.areas) and all(field_of(a) == "geo" for a in s.areas)
    rules.append(("Kulturgeographie: %d Stellen warten noch auf das Lesen der Anzeige",
                  lambda s: geo_only(s) and not (s.ad_read or s.description) and s.preset_area not in GEO_AREAS and not s.manual))
    rules.append(("Kulturgeographie: %d Studentenjobs (Einschreibung nötig) gestrichen",
                  lambda s: geo_only(s) and bool(highlights.STUDENT_JOB.search(s.title))))
    # Verwandte Stellen (Gesellschaft, Kultur & Politik): nur, wenn die gelesene Anzeige ein passendes Studium nennt
    rules.append(("Kulturgeographie: %d Stellen ohne passenden Abschluss in der Anzeige gestrichen",
                  lambda s: s.areas == ["geo_degree"] and not _suits_geography(s)))
    if cfg.get("exclude_outside_eu"):
        rules.append(("Außerhalb der EU: %d Stellen, die eine Arbeitserlaubnis brauchen, gestrichen", out_of_reach))
    if cfg.get("exclude_doctoral"):
        rules.append(("Promotion: %d Promotionsstellen und Stellen mit verlangter Promotion gestrichen",
                      lambda s: not school(s) and doctoral(s)))
    return rules
MAX_AGE_DAYS = 60
PUBLISHED = re.compile(r"^\d{4}-\d{2}-\d{2}$")  # Indeed und LINGUIST List liefern ein reines Veröffentlichungsdatum


def out_of_reach(s: Job) -> bool:
    """Stelle außerhalb von EU, EWR und Schweiz, für die man eine Arbeitserlaubnis bräuchte, die der Arbeitgeber kaum
    besorgt. Es bleiben: DaF, Linguistik und KI-Annotation auf Deutsch, Stellen, die Deutsch verlangen oder auf Deutsch
    ausgeschrieben sind, solche, die Linguistik oder DaF als Studium nennen, und Stellen ohne erkennbares Land."""
    country = country_code(s)
    if not country or country in highlights.FREE_MOVEMENT:
        return False
    if {"daf", "linguistics", "annotation", "summer_schools"} & set(s.areas):
        return False
    german = s.ad_language == "de" or "Deutsch muttersprachlich/C2" in s.requirements or any(
        entry.startswith("Deutsch") and "Pflicht" in entry for entry in s.languages)
    return not german and (s.degree_fit.get("ling") or [""])[0] != "own"


def other_required_language(s: Job, allowed: set[str]) -> bool:
    """Die Anzeige verlangt eine Sprache, die nicht in der erlaubten Liste steht ("Niederländisch Pflicht").
    DaF-Stellen nie: unterrichtet wird auf Deutsch, die Landessprache ist dort keine Voraussetzung."""
    if "daf" in s.areas:
        return False
    if any(name.lower() not in allowed for name in highlights.required_languages(s)):
        return True
    # "Polish Linguist", "Linguistic AI Auditor - Bengali", "OSINT mit sehr guten Kenntnissen in Arabisch": die Sprache im
    # Titel ist die Arbeitssprache der Stelle
    if LANGUAGE_ROLE.search(s.title):
        named = [name for name, pattern in req.LANGUAGE_PATTERNS.items() if name != "Landessprache" and pattern.search(s.title)]
        return bool(named) and not any(n.lower() in allowed or n == "Deutsch" for n in named)
    return False


LANGUAGE_ROLE = re.compile(r"linguist\w*|auditor|annotat\w*|transcri\w*|transkri\w*|\brater\b|reviewer|evaluator|specialist|"
                           r"spezialist\w*|translator|übersetzer\w*|interpreter|dolmetscher\w*|native speaker|muttersprachler\w*|"
                           r"phonetic\w*|language expert|sprach(?:expert|auswert|mittl|analy)\w*|proofreader|lektor\w*|content|customer|kundenservice|support|"
                           r"\bosint\b|language\s+analyst\w*|kenntniss\w*\s+in\b", re.I)


INTERNSHIP_TITLE = re.compile(r"praktik\w*|\binternships?\b|\bintern\b|\bstagiaire?s?\b|^\s*stage\b|\bstages?\s*[-–:]|\bstages?\s+(?:en|de|d['’]|chez)\b|πρακτική|hospitation\w*|\bprácticas\b|\btirocinio\b", re.I)
STUDENT_JOB = highlights.STUDENT_JOB
DOCTORAL_TITLE = re.compile(r"\bph\.?\s?d\b|doktorand\w*|promotionsstelle\w*|doctoral|\bpr(?:ae|ä|e)-?doc\b|"
                            r"profess(or|ur)\w*|tenure|habilitation|\bpostdoc\w*|postdoctoral|juniorprofess\w*", re.I)


def doctoral(s: Job) -> bool:
    """Promotionsstelle oder Stelle, die eine Promotion verlangt (auch Professuren und Postdoc)."""
    return s.level in ("Promotionsstelle", "Postdoc/Promotion verlangt") or bool(DOCTORAL_TITLE.search(req.without_courtesy_title(s.title))) \
        or "Promotion" in s.requirements


def ahead_until(s: Job) -> date | None:
    """Spätestes Datum aus Titel, Kurztext und Frist."""
    found = req.latest_date(f"{s.title} {s.context}")
    if s.deadline:
        try:
            limit = date.fromisoformat(s.deadline)
            found = max(found, limit) if found else limit
        except ValueError:
            pass
    return found


def still_ahead(s: Job, today: date) -> bool:
    until = ahead_until(s)
    return bool(until) and until >= today


SCHOOL_YEAR = re.compile(r"\b(20\d\d)\s?[/-]\s?(?:20)?(\d\d)\b")

# Über ein Jahr alt gilt bei allen Quellen als veraltet, auch bei der Arbeitsagentur, die lange laufende Anzeigen immer
# wieder veröffentlicht (Entscheidung vom 16.12.2026)
STALE_AFTER_DAYS = 365
_MONTH_NAMES = {
    1: "jan|januar|january", 2: "feb|februar|february", 3: "mär|märz|maerz|mar|march", 4: "apr|april",
    5: "mai|may", 6: "jun|juni|june", 7: "jul|juli|july", 8: "aug|august", 9: "sep|sept|september",
    10: "okt|oktober|oct|october", 11: "nov|november", 12: "dez|dezember|dec|december"}
_MONTH = {name: nr for nr, names in _MONTH_NAMES.items() for name in names.split("|")}
# Datum in Titel oder Adresse einer Anzeige: "april-2023", "März 2024", "2025/11/", "15.04.2024"
NAMED_MONTH = re.compile(r"(?<![a-zäöü])(" + "|".join(sorted(_MONTH, key=len, reverse=True)) + r")\.?[-_ ]?(20\d\d)(?!\d)", re.I)
NUMERIC_MONTH = re.compile(r"(?<!\d)(20\d\d)[-_/.](0[1-9]|1[0-2])(?!\d)")
FULL_DATE = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\.(20\d\d)(?!\d)")


def named_date(s: Job) -> date | None:
    """Frühestes Datum, das Titel oder Adresse einer Anzeige nennen (Monatsanfang, wenn nur Monat und Jahr)."""
    text = f"{s.title} {unquote(urlparse(s.url).path)}"
    found = []
    for m in NAMED_MONTH.finditer(text):
        found.append((int(m.group(2)), _MONTH[m.group(1).lower()], 1))
    for m in NUMERIC_MONTH.finditer(text):
        found.append((int(m.group(1)), int(m.group(2)), 1))
    for m in FULL_DATE.finditer(text):
        found.append((int(m.group(3)), int(m.group(2)), int(m.group(1))))
    days = []
    for year, month, day in found:
        try:
            days.append(date(year, month, day))
        except ValueError:
            continue
    return min(days) if days else None


NEWS_POST = re.compile(r"/(20\d\d)/(\d{1,2})/(\d{1,2})/")


def published_on(s: Job) -> str:
    """Tag der Veröffentlichung, notfalls aus der Adresse: Nachrichtenseiten führen ihre Meldungen unter "/2026/07/21/" (AGES)."""
    if s.date_text:
        return s.date_text
    m = NEWS_POST.search(urlparse(s.url).path)
    return f"{m[1]}-{int(m[2]):02}-{int(m[3]):02}" if m else ""


def past_school_year(title: str, today: date) -> bool:
    """Titel nennt ein Schuljahr, das schon vorbei ist ("Praktikum 2024/2025"). Ein Schuljahr endet im Sommer."""
    years = [(int(a), 2000 + int(b)) for a, b in SCHOOL_YEAR.findall(title)]
    years = [(a, b) for a, b in years if b == a + 1]
    return bool(years) and all(b < today.year or (b == today.year and today.month >= 9) for a, b in years)


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def right_year(s: Job, today: date) -> str:
    """Bewerbungsfrist, das Jahr notfalls berichtigt. Zum Jahreswechsel steht in vielen Anzeigen noch das alte Jahr: "Bewerbung
    bis 06.01.2026", obwohl sie im Dezember 2026 erschienen ist oder die Stelle im Februar 2027 beginnt (28.12.2026: mindestens
    sieben Stellen, die als abgelaufen galten)."""
    limit = _day(s.deadline)
    if not limit or limit >= today:
        return s.deadline
    meant = _day(f"{limit.year + 1}{s.deadline[4:]}")
    published, start = _day(published_on(s)), _day(s.start)
    too_late = published and (published - limit).days > 180 or start and (start - limit).days > 300
    return meant.isoformat() if meant and too_late and today <= meant <= today + timedelta(days=120) else s.deadline


def drop_outdated(postings: list[Job], state: dict, max_age_days: int = MAX_AGE_DAYS,
                  today: date | None = None) -> list[Job]:
    """Streicht gelöschte Anzeigen, Stellen mit abgelaufener Bewerbungsfrist und veraltete Stellen: veröffentlicht vor
    mehr als max_age_days Tagen (Arbeitsagentur: vor mehr als einem Jahr), ohne Datum mit einem Monat in Titel oder
    Adresse, der über ein Jahr zurückliegt, oder mit einem vergangenen Schuljahr im Titel.
    Die Zahl der gestrichenen Stellen steht danach in state["last_run"]."""
    today = today or date.today()
    kept, expired, too_old, dead = [], 0, 0, 0
    for s in postings:
        if s.dead:
            dead += 1
            continue
        s.deadline = right_year(s, today)
        if s.deadline and s.deadline < today.isoformat():
            expired += 1
            continue
        # Nennt die Anzeige ein Datum, das noch kommt (Beginn, Termin, Frist), bleibt sie trotz altem Veröffentlichungsdatum.
        # Die Arbeitsagentur und die Karriereseiten der Arbeitgeber zeigen nur Anzeigen, die gerade offen sind, auch wenn sie
        # schon lange laufen: Für sie gilt nur die Grenze von einem Jahr.
        ahead = still_ahead(s, today)
        published = published_on(s)
        if PUBLISHED.match(published) and not ahead:
            try:
                age = (today - date.fromisoformat(published)).days
            except ValueError:
                age = None
            if age is not None and (age > STALE_AFTER_DAYS or (max_age_days and age > max_age_days and not s.still_listed
                                                                and not s.source.startswith("Arbeitsagentur"))):
                too_old += 1
                continue
        # Ohne Datum und Frist: ein Monat oder Datum in Titel oder Adresse, das über ein Jahr zurückliegt
        # ("ausschreibung-april-2023.pdf"), macht die Anzeige ebenfalls veraltet
        if not s.date_text and not s.deadline and not ahead:
            named = named_date(s)
            if named and (today - named).days > STALE_AFTER_DAYS:
                too_old += 1
                continue
        if past_school_year(s.title, today):
            too_old += 1
            continue
        kept.append(s)
    if expired or too_old or dead:
        logging.info("Nicht mehr aktuell: %d mit abgelaufener Frist, %d veraltet, %d gelöscht", expired, too_old, dead)
    state["last_run"] = {"expired": expired, "too_old": too_old, "dead": dead}
    return kept


DEGREE_EVIDENCE = {"Hochschulabschluss", "Master/Staatsexamen", "Promotion", "Lehramt/Lehrbefähigung"}


# Hochschulen, Städte, Ämter und Stiftungen verleihen niemanden. Nennt ihre Anzeige Zeitarbeit, geht es um Angebote von
# Personalfirmen, die sie ablehnen (Durchsicht 22.12.2026: Universität Hildesheim, Stadt Potsdam, KZ-Gedenkstätte).
PUBLIC_EMPLOYER = re.compile(r"universit|hochschule|\bstadt\b|landeshauptstadt|landkreis|landratsamt|bezirksamt|gemeinde|\bstiftung\b|"
                             r"ministerium|bundesamt|landesamt|museum|planungsgemeinschaft|regierungspräsidium|gedenkst", re.I)


# Einstieg und Vermittlung: Nennt die gelesene Anzeige kein Fach, steht die Stelle offen. Am 30.12.2026 fehlten so Volontariate
# und Kulturvermittlung. Bei anderen Titeln (Bibliothek, Kasse, Restaurierung) steht die Ausbildung nur nicht dabei.
NEEDS_NO_SUBJECT = re.compile(r"volont[äa]r|volontariat|\btrainee|praktik(?:um|ant)|(?:kultur|kunst)vermittl|buchverlag", re.I)


def _open_to_the_degree(s: Job) -> bool:
    """Die Anzeige nennt das eigene oder ein nahes Fach, oder es ist eine Einstiegsstelle für jeden Abschluss."""
    kind = (s.degree_fit.get("ling") or [""])[0]
    if kind in ("", "any") and NEEDS_NO_SUBJECT.search(s.title):
        return bool(kind or s.ad_read or s.description)
    return kind in ("own", "near") or kind in ("any", "soft") and highlights.career_level(s.title) == "junior"


# Politik, Verbände und Förderung in Berlin: Verlangt die Anzeige nur "ein abgeschlossenes Hochschulstudium" ohne Fach, erfüllt es auch
# ein Abschluss in Kulturgeographie. Bei Recht, Steuern, Technik und Verwaltung von Gebäuden fehlt die Angabe des Fachs nur.
POLICY_TITLE = re.compile(r"politi|programm|projektreferent|projektkoordinat|gewerkschaft|beteiligung|gesellschaft|demokrati|international|europa|"
                          r"forschungsstrateg|wissenschaftliche\S*\s+referent|zuwendung|fördermittel|nachhaltig|klima|umwelt|migration|integration|vielfalt|gleichstellung|"
                          r"menschenrecht|kultur|bildung|\beducation|stadt|region|sozial|jugend|öffentlichkeit|kommunikation", re.I)
SPECIALIST_TITLE = re.compile(r"\brecht(?!sextrem)|steuer|sicherheit|\bit\b|\bit-|techni|vertrieb|\bsales\b|marketing|facility|gebäude|pädagogische\s+fachkraft|leitung", re.I)
EVERY_DEGREE = re.compile(r"hochschulstudium|hochschulabschluss|studienabschluss|abgeschlossenes\s+studium|akademische\s+ausbildung|masterstudium|university\s+degree", re.I)


def _suits_geography(s: Job) -> bool:
    """Das verlangte Studium erfüllt ein Abschluss in Kulturgeographie."""
    kind, evidence = (*(s.degree_fit.get("geo") or []), "", "")[:2]
    return bool(s.fit_deg) or kind in ("own", "near") or bool(fitting_degree(f"{s.context}\n{s.description}")) or bool(
        kind == "any" and EVERY_DEGREE.search(evidence) and POLICY_TITLE.search(s.title) and not SPECIALIST_TITLE.search(s.title))


PLACEHOLDER_DAYS = 270


def technical_editors(postings: list[Job], areas: list[str] | None = None) -> list[Job]:
    """Stellen, die nur "Redakteur/in" heißen und laut Anzeige Anleitungen und Handbücher schreiben, gehören zur Technischen
    Redaktion. In Österreich nennt die Arbeitsagentur alle Redaktionsberufe so."""
    for s in postings:
        if s.tech_doc and "editorial" in s.areas:
            s.areas = [a for a in s.areas if a not in ("editorial", "humanities", "techwriting")] + ["techwriting"]
    return [s for s in postings if areas is None or not s.tech_doc or set(s.areas) & set(areas)]


def placeholder_deadline(deadline: str, today: date | None = None) -> bool:
    """Manche Börsen tragen als Gültigkeit einer Anzeige ein oder zwei Jahre ein (stellenanzeigen.de, softgarden). Das ist
    keine Bewerbungsfrist."""
    return bool(deadline) and (date.fromisoformat(deadline) - (today or date.today())).days > PLACEHOLDER_DAYS


def after_reading(postings: list[Job], subfields: set[str]) -> list[Job]:
    """Zweite Prüfung, nachdem die Anzeigentexte gelesen sind.

    - "Gesellschaft, Kultur & Politik" (geo_degree) bleibt neben anderen Bereichen nur, wenn die Anzeige ein passendes
      Studium nennt. Stellen nur aus diesem Bereich hat exclusions schon geprüft.
    - Stellen, die nur über "Quereinstieg" in den Bereich Hochschulabschluss gekommen sind, bleiben nur,
      wenn die Anzeige ein Studium verlangt. Ungelesene Anzeigen bleiben, damit nichts verloren geht.
    - Reine Geisteswissenschafts-Stellen bleiben nur, wenn die Anzeige allgemein ein geisteswissenschaftliches
      Studium verlangt oder Linguistik, Germanistik oder DaF als Fach nennt. Einstiegsstellen (Volontariat, Trainee)
      bleiben auch, wenn jeder Abschluss reicht.
    - Sind Teilbereiche gewählt, bleiben reine Linguistik- und Germanistikstellen nur mit passendem Teilbereich.
    """
    kept, other_subject = [], 0
    for s in postings:
        if placeholder_deadline(s.deadline):
            s.deadline = ""
        if "geo_degree" in s.areas and len(s.areas) > 1 and not _suits_geography(s):
            s.areas = [a for a in s.areas if a != "geo_degree"]
        if s.areas == ["degree"] and s.ad_read and not (
                s.any_degree or DEGREE_EVIDENCE & set(s.requirements)):
            continue
        # Nur Geisteswissenschaften: bleibt nur mit allgemeinem geisteswissenschaftlichem Studium
        # oder Linguistik/Germanistik/DaF als Fach. Ungelesene Anzeigen fallen heraus.
        if job_filter.humanities_only(s) and s.hum_q not in ("general", "fits") and not _open_to_the_degree(s):
            other_subject += 1
            continue
        if subfields and s.areas and set(s.areas) <= {"linguistics", "german_studies"} \
                and not subfields & set(s.subfields):
            continue
        if "Zeitarbeit" in s.work and PUBLIC_EMPLOYER.search(s.employer or ""):
            s.work = [w for w in s.work if w != "Zeitarbeit"]
        kept.append(s)
    if other_subject:
        logging.info("Geisteswissenschaften: %d Stellen ohne passendes Fach in der Anzeige gestrichen", other_subject)
    return kept
