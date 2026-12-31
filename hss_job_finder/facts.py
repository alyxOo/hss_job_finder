"""Was das Tool aus einer Anzeige liest, an einer Stelle.

Die Angaben einer Stelle (Voraussetzungen, Sprachen, Vertrag, Frist ...) entstehen aus dem Anzeigentext
(from_text), werden im Merkzettel abgelegt (to_cache) und von dort zurückgeholt (from_cache). Dieselben
Angaben wandern in die Handlisten (to_details) und zurück (from_details).

Ein neues Feld wird nur hier ergänzt: in from_text und, wenn es gemerkt oder weitergegeben werden soll,
in CACHE bzw. DETAILS. Sonderfälle stehen in den Funktionen selbst.
"""
from __future__ import annotations

import re
from datetime import date

from . import filters as job_filter, places, qualifications, requirements as req
from .experience import experience_found, title_asks
from .filters.degrees import degree_asked
from .filters.geography import GEO_AREAS, fitting_degree, geo_degree_mismatch
from . import highlights
from .model import Job, normalize_text

# Feld am Job -> Kurzname im Merkzettel. Diese Felder werden ohne Sonderregel gemerkt und zurückgeholt.
CACHE = {"requirements": "a", "languages": "s", "evidence": "bel", "work": "wk", "level": "n", "any_degree": "any",
         "tech_req": "tr", "tech_doc": "td", "biz_req": "br", "geo_mis": "gm", "fit_deg": "fd", "degree_fit": "sm"}
# Felder, die in einer Handliste unter "details" stehen
DETAILS = ("requirements", "languages", "level", "salary", "deadline", "weekly_hours", "evidence", "work", "hints", "hum_q",
           "tech_req", "tech_doc", "biz_req", "start", "term_end", "term_months", "ad_language", "degree_fit")


def _start_and_term(s: Job, start: str, until: str, months: int) -> None:
    """Beginn und Befristung zusammenführen. Ein Datum schlägt "sofort": Die Arbeitsagentur setzt den Beginn oft auf den
    Tag der Veröffentlichung, die Anzeige nennt dann den echten Termin. Was die Quelle als Feld liefert, bleibt sonst.
    Eine unbefristete Stelle hat keine Befristung, eine Befristung macht die Stelle befristet."""
    if not s.start or (s.start == "sofort" and start not in ("", "sofort")):
        s.start = start or s.start
    s.term_end = s.term_end or until
    s.term_months = s.term_months or months
    if "unbefristet" in s.work:
        s.term_end, s.term_months = "", 0
    elif (s.term_end or s.term_months) and "befristet" not in s.work:
        s.work.append("befristet")


def _in_one_piece(s: Job, text: str) -> str:
    """Der Anzeigentext ohne Zeilen. Daten, Beträge und Anschriften gehen über Zeilen hinweg ("Bewerbungsfrist:" und darunter der Tag).
    Anzeigen von Indeed bleiben, wie sie kommen."""
    return text if s.description and s.source.startswith("Indeed") else normalize_text(text)


def _deadline(s: Job, text: str) -> str:
    """Bewerbungsfrist laut Anzeige. Liegt sie Monate vor der Frist in der Trefferliste, stammt sie aus einer früheren
    Ausschreibung, und die der Trefferliste gilt (Landeshauptstadt Düsseldorf, 28.12.2026)."""
    named, listed = req.deadline(_in_one_piece(s, text) or s.context), req.deadline(s.context)
    if named and listed and (date.fromisoformat(listed) - date.fromisoformat(named)).days > 180:
        return listed
    return named or listed


PROOFS_SINCE = 7  # Stand der Regeln (details.CACHE_VERSION), ab dem Nachweise und verlangte Erfahrung ohne Dauer mitgelesen sind


def _experience(title: str, text: str) -> tuple[str, str]:
    """Verlangte Erfahrung und ihre Textstelle. "Erfahrene Verwaltungskraft" verlangt sie schon im Titel."""
    asked, proof = experience_found(text)
    return (asked, proof) if asked or not title_asks(title) else ("Berufserfahrung", title)


def _catch_up(s: Job) -> None:
    """Nach älteren Regeln gelesen: Nachweise und Erfahrung ergänzen, die der Titel oder eine gemerkte Textstelle verlangt.
    Das gilt, bis die Anzeige wieder gelesen wird, für die Listen des Skripts also bis zu seinem nächsten Lauf."""
    about_degree = [fit[1] for fit in s.degree_fit.values() if len(fit) > 1 and fit[1]]
    # Die Textstellen haben keine Zeilen mehr: vor "Lehrerfahrung: Mindestens 2 Jahre" beginnt ein neuer Punkt
    quotes = "\n\n".join(re.sub(r"\s+(?=[A-ZÄÖÜ][\w/-]+:\s)", "\n\n", quote) for quote in dict.fromkeys([*s.evidence.values(), *about_degree]))
    found = qualifications.asked(quotes, s.title, "daf" in s.areas)
    found |= {name: where for name, where in req.findings(quotes).items() if name == "Lehramt/Lehrbefähigung"}
    s.level = s.level or req.level(s.title, "", s.requirements)
    asked, proof = _experience(s.title, f"{s.title}\n\n{quotes}")
    known = [name for name in s.requirements if "rfahrung" in name]
    if asked and (not known or known == ["Unterrichtserfahrung"] and asked.endswith(("Jahr Erfahrung", "Jahre Erfahrung", "mehrjährige Erfahrung"))):
        s.requirements = [name for name in s.requirements if name not in known]
        found[asked] = proof
    s.requirements = s.requirements + [name for name in found if name not in s.requirements]  # neue Liste, die alte gehört zum Merkzettel
    s.evidence = {**found, **s.evidence}


def from_text(s: Job, text: str, was_read: bool) -> None:
    """Alle Angaben aus Titel und Anzeigentext neu bestimmen. text ist der Anzeigentext mit seinen Zeilen oder leer."""
    # Was verlangt wird, steht in Zeilen und Listenpunkten (asked_text), alles andere wird im Text ohne Zeilen gesucht (source_text)
    lines, text = text or s.context, _in_one_piece(s, text)
    asked_text = "\n\n".join(x for x in (s.title, lines) if x)
    body = text or s.context
    source_text = " ".join(x for x in (s.title, body) if x)
    s.requirements = req.requirements(asked_text)
    # Lehrkraft an einer niederländischen oder belgischen Schule: Lehrbefähigung nötig (bevoegdheid)
    if (highlights.SCHOOL_TEACHER_NL.search(s.title) and highlights.SCHOOL_WORDS_NL.search(source_text)
            and not highlights.DAF_WORD.search(s.title) and "Lehramt/Lehrbefähigung" not in s.requirements):
        s.requirements.append("Lehramt/Lehrbefähigung")
    s.evidence = req.findings(asked_text)
    if "Master/Staatsexamen" not in s.requirements and req.master_by_pay_group(s.salary or req.salary(body), source_text):
        s.requirements = ["Master/Staatsexamen"] + [r for r in s.requirements if r != "Hochschulabschluss"]
        paid = req.HIGH_PAY_GROUP.search(s.salary or req.salary(body))
        s.evidence["Master/Staatsexamen"] = f"{s.salary or req.salary(body)}: Diese Entgeltgruppe setzt einen Master voraus." if paid else (
            "Höherer Dienst: Diese Laufbahn setzt einen Master voraus, wie Entgeltgruppe 13.")
    # Ausbildung, Volontariat, Zulassungen, Programme (qualifications.py) und die Textstelle zur verlangten Erfahrung
    extra = qualifications.asked(lines, s.title, "daf" in s.areas)
    s.requirements += [name for name in extra if name not in s.requirements]
    asked_experience, proof = _experience(s.title, asked_text)
    if asked_experience and asked_experience not in s.requirements:
        s.requirements.append(asked_experience)
    s.evidence = {**extra, **s.evidence, **({asked_experience: proof} if asked_experience else {})}
    s.work = req.merge_work(s.work, req.work_forms(source_text))  # was die Quelle als Feld liefert, bleibt
    _start_and_term(s, req.start_date(source_text), *req.fixed_term(source_text))
    s.languages = req.languages(asked_text)
    s.ad_language = req.text_language(text) or s.ad_language
    s.ad_read = was_read
    s.level = req.level(s.title, body, s.requirements)
    if not s.salary:
        s.salary = req.plausible_salary(req.salary(body), s.work, s.preset_area)
    s.age_min, s.age_max = req.age_limit(source_text)
    s.subfields = job_filter.subfields_of(source_text)
    s.any_degree = bool(job_filter.ANY_DEGREE.search(source_text))
    s.deadline = req.deadline_from_date_text(s.date_text) or _deadline(s, text) or s.deadline  # sonst die der Quelle
    s.weekly_hours = req.weekly_hours(f"{s.title} {body}")
    s.address = s.address or places.address_from_text(body)  # die Anschrift der Quelle (Arbeitsagentur) geht vor
    s.hum_q = job_filter.humanities_qualification(source_text) if was_read or s.description else None
    s.tech_doc = "editorial" in s.areas and job_filter.technical_documentation(body)
    s.tech_req = job_filter.technical_degree_required(f"{s.title}\n{body}") if "techwriting" in s.areas or s.tech_doc else ""
    s.biz_req = job_filter.business_degree_required(body) if "marketing" in s.areas else ""
    # Verlangtes Studium, gemessen am Abschluss des Fachgebiets: die Seite ordnet die Stellen danach (Passung)
    s.degree_fit = {f: list(degree_asked(asked_text, f)) for f in dict.fromkeys(job_filter.field_of(a) for a in s.areas)}
    # Kulturgeographie: das Urteil über das verlangte Fach wird gemerkt, damit es auch in Läufen ohne Anzeigentext gilt
    geo = any(a in GEO_AREAS for a in s.areas)
    s.geo_mis = geo_degree_mismatch(text, s.context) if geo else ""
    s.fit_deg = fitting_degree(f"{s.context}\n{text}") if geo else ""


def to_cache(s: Job, text: str, was_read: bool, version: int, today: str) -> dict:
    """Eintrag für den Merkzettel. Die Frist wird ohne das Datum der Quelle gemerkt, das kann sich ändern."""
    entry = {"v": version, "read": was_read, "date": today, "g": s.salary, "age": [s.age_min, s.age_max],
             "sub": s.subfields, "dl": _deadline(s, text) or s.from_page.get("deadline", ""),
             "wh": s.weekly_hours, "adr": s.address, "sb": s.start, "te": s.term_end, "tm": s.term_months}
    entry.update({short: getattr(s, name) for name, short in CACHE.items()})
    if s.hum_q is not None:
        entry["hq"] = s.hum_q
    if s.remote:
        entry["rm"] = True
    if s.ad_language:
        entry["al2"] = s.ad_language  # "al2": Spracherkennung ab 16.12.2026, ältere Werte unter "al" gelten nicht mehr
    return entry


def from_cache(s: Job, old: dict) -> None:
    """Gemerkte Angaben zurückholen. Was die Quelle selbst liefert (Gehalt, Ort, Datum, Vertrag), geht vor."""
    from_source = list(s.work)
    for name, short in CACHE.items():
        setattr(s, name, old.get(short, type(getattr(s, name))()))
    s.work = req.merge_work(from_source, req.current_names(s.work))
    _start_and_term(s, old.get("sb", ""), old.get("te", ""), old.get("tm", 0))
    s.ad_read = old["read"]
    s.salary = s.salary or req.plausible_salary(old.get("g", ""), s.work, s.preset_area)
    s.age_min, s.age_max = (old.get("age") or [None, None])
    s.subfields = old.get("sub", job_filter.subfields_of(f"{s.title} {s.context}"))
    s.deadline = req.deadline_from_date_text(s.date_text) or old.get("dl", "") or s.deadline
    s.weekly_hours = old.get("wh") or req.weekly_hours(f"{s.title} {s.context}")
    s.address = s.address or old.get("adr") or places.address_from_text(s.context)
    s.hum_q = old.get("hq")
    s.place = s.place or old.get("pl", "")
    s.employer = s.employer or normalize_text(old.get("em", ""))
    if old.get("co") and s.country.strip().lower() in ("", "ort offen"):
        s.country = old["co"]
    s.remote = s.remote or bool(old.get("rm"))
    s.ad_language = req.text_language(s.description) or old.get("al2") or s.ad_language
    s.rules = old.get("v", 0)
    if s.rules < PROOFS_SINCE:
        _catch_up(s)
    # "unbezahlt" streicht die Stelle, deshalb muss die gemerkte Textstelle auch nach der heutigen Regel dafür sprechen
    if "unbezahlt" in s.requirements and s.evidence.get("unbezahlt") and "unbezahlt" not in req.findings(s.evidence["unbezahlt"]):
        s.requirements = [r for r in s.requirements if r != "unbezahlt"]


def to_details(s: Job) -> dict:
    """Angaben einer gelesenen Anzeige für eine Handliste. Leere Felder bleiben weg."""
    details = {name: getattr(s, name) for name in DETAILS}
    details["remote"] = s.remote or None
    details["v"] = s.rules
    return {k: v for k, v in details.items() if v}


def from_details(s: Job, det: dict) -> None:
    """Angaben aus einer Handliste eintragen. Die Anzeige gilt damit als gelesen."""
    s.requirements = list(det.get("requirements") or [])
    s.languages = list(det.get("languages") or [])
    s.level = det.get("level", "")
    s.salary = det.get("salary", "") or s.salary
    s.deadline = det.get("deadline", "")
    s.weekly_hours = det.get("weekly_hours")
    s.hum_q = det.get("hum_q", s.hum_q)
    s.evidence = dict(det.get("evidence") or {})
    s.work = req.current_names(list(det.get("work") or []))
    s.remote = s.remote or bool(det.get("remote"))
    s.tech_req = det.get("tech_req", "")
    s.tech_doc = bool(det.get("tech_doc"))
    s.biz_req = det.get("biz_req", "")
    s.degree_fit = dict(det.get("degree_fit") or {})
    s.ad_language = det.get("ad_language") or s.ad_language
    _start_and_term(s, det.get("start", ""), det.get("term_end", ""), int(det.get("term_months") or 0))
    s.hints = list(dict.fromkeys(s.hints + list(det.get("hints") or [])))
    s.ad_read = True
    s.rules = det.get("v", 0)
    if s.rules < PROOFS_SINCE:
        _catch_up(s)
