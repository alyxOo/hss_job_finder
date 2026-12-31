"""Entscheidet, in welche Bereiche eine Anzeige fällt, und vergibt Punkte und Hinweise (areas_of, score).

Die Muster stehen je Bereich in eigenen Dateien: base (gemeinsam), daf, linguistics, humanities, media (Marketing,
Redaktion), techwriting, annotation, language_services, education. Hier werden sie zusammengeführt. Alle Namen bleiben
als filters.X erreichbar.

Lehren aus PBP (stichwort_abgleich.py, MIT): kurze Begriffe wie "DaF" nur als ganzes Wort und in genau dieser
Schreibweise prüfen, sonst trifft "DAF Trucks". Lange Begriffe am Wortanfang, damit deutsche Zusammensetzungen
("Deutschlehrkraft") mitzählen.
"""
from __future__ import annotations

import dataclasses
import re

from ..model import Job
from .base import (  # noqa: F401
    AREAS,
    AREA_NAMES,
    FIELDS,
    GEO_FIELD_AREAS,
    HINTS,
    I,
    JOB_WORD,
    LANGUAGE_COURSE,
    LINGUISTICS_EVENT,
    NOT_A_JOB,
    plain_title,
    TEACHER_SERVICE,
    VOLUNTEER,
    VOLUNTEER_STAFF,
    WHV_CANADA,
    WORKING_HOLIDAY,
    _hits,
    field_of,
    volunteer_position,
)
from .daf import (  # noqa: F401
    CL_WORD,
    DAF_ADMIN,
    EXCLUDE,
    GERMAN_SUBJECT,
    NOT_GERMAN_TEACHING,
    OTHER_LANGUAGE_SUBJECT,
    OTHER_LANGUAGE_TEACHING,
    OTHER_ROLE,
    PUBLISHING_TITLE,
    SEARCH_NOTE,
    STRONG,
    STUDY_PROGRAM,
    TEACHING_LANGUAGES,
    WEAK,
    _daf,
)
from .techwriting import (  # noqa: F401
    QUALIFICATION,
    TECHWRITING_NOT,
    TECHWRITING_TITLE,
    TECH_FIELD,
    technical_degree_required,
    technical_documentation,
)
from .linguistics import (  # noqa: F401
    ADMIN_TITLE,
    AI_FOR_LINGUISTS,
    ASKS_LINGUISTICS,
    CL_STRONG,
    CL_TITLE,
    CODING_ROLE,
    LANGUAGE_NAME_LINGUIST,
    other_language_pair,
    LANGUAGE_SERVICE,
    LING_EXCLUDE,
    LING_WEAK,
    OTHER_LANGUAGE_PROJECT,
    OTHER_MARKET,
    RESEARCH,
    STUDENT_STAFF,
    TEACHING,
    _LANGUAGE_NAMES,
)
from .geography import ENGINEER_TITLE, GEO_AREAS, GEO_NOT, _geography, near_berlin  # noqa: F401
from .forensic import AGENCY, FORENSIC_ANALYST, FORENSIC_CORE, FORENSIC_NOT, SECURITY_CONTEXT, _forensic  # noqa: F401
from .annotation import (  # noqa: F401
    AI_CONTEXT,
    ANNOTATION_GERMAN,
    ANNOTATION_NOT,
    ANNOTATION_TITLE,
    LANGUAGE_ROLE,
    _annotation,
)
from .media import (  # noqa: F401
    BUSINESS_FIELD,
    EDITORIAL_TITLE,
    MARKETING_TITLE,
    MEDIA_NOT,
    OPEN_FIELD,
    VIDEO_EDITING,
    _media,
    business_degree_required,
    video_editing,
)
from .language_services import (  # noqa: F401
    LANGSERV_NOT,
    LANGSERV_TITLE,
    _language_services,
)
from .education import (  # noqa: F401
    CULTURE_BOARDS,
    EDUCATION_NOT,
    EDUCATION_TITLE,
    PROGRAMME_CONTEXT,
    PROGRAMME_PLANNING,
    _education,
)
from .humanities import (  # noqa: F401
    ACADEMIC,
    ANY_DEGREE,
    CAREER_CHANGE,
    FACULTY_OFFTOPIC,
    GER_STRONG,
    HUM_DEGREE,
    HUM_FACULTY,
    HUM_FITS,
    HUM_GENERAL,
    HUM_OFFTOPIC,
    HUM_STRONG,
    HUM_SUBJECT,
    LING_STRONG,
    SUBFIELDS,
    SUBFIELD_NAMES,
    _DEGREE_WORD,
    _HUM_ANY,
    _RELATED,
    _SUBJECT_FITS,
    humanities_only,
    humanities_qualification,
    subfields_of,
)

def _field(posting: Job, title: str, pattern: list[re.Pattern], name: str, use_context: bool = True) -> int | None:
    context = posting.context if use_context else ""
    weak_title = weak_context = 0
    if name == "linguistics":
        if any(m.search(f"{title} {context}") for m in LING_EXCLUDE) or ADMIN_TITLE.search(title):
            return None
        if CODING_ROLE.search(title) or CL_TITLE.search(title):
            return None  # Computerlinguistik und Entwicklung gehören nicht zur Linguistik in diesem Tool
        if OTHER_LANGUAGE_TEACHING.search(title) and not GERMAN_SUBJECT.search(title):
            return None  # Englisch-, Niederländisch- oder Japanischunterricht ist Sprachunterricht, keine Linguistik
        ai_work = bool(AI_FOR_LINGUISTS.search(title)) and not re.search(r"tester|testing|\bqa\b", title, I)
        if LANGUAGE_SERVICE.search(title) and not ai_work and not ASKS_LINGUISTICS.search(f"{context} {posting.description}"):
            return None
        # "Farsi Linguist", "Linguist (Korean)": Sprachdienst für eine bestimmte Sprache, auch wenn die Anzeige
        # ein Linguistikstudium nennt
        if other_language_pair(title) or OTHER_LANGUAGE_PROJECT.search(title) or (LANGUAGE_NAME_LINGUIST.search(title) and not ai_work and not AI_FOR_LINGUISTS.search(context)):
            return None
        # "Computerlinguist" soll nicht über das Teilwort "linguist" als Linguistik zählen
        title, context = CL_WORD.sub(" ", title), CL_WORD.sub(" ", context)
        if RESEARCH.search(title) or STUDENT_STAFF.search(title) or posting.preset_area == "linguistics":
            weak_title, weak_context = _hits(LING_WEAK, title), _hits(LING_WEAK, context)
    in_title = _hits(pattern, title) + weak_title
    in_context = _hits(pattern, context) + weak_context
    if name in ("humanities", "german_studies") and ADMIN_TITLE.search(title):
        return None
    if name == "humanities" and (HUM_OFFTOPIC.search(title) or video_editing(title)):
        return None
    if name == "humanities" and TEACHING.search(title) and not GERMAN_SUBJECT.search(TEACHING_LANGUAGES.sub(" ", title)):
        return None
    if name == "humanities" and (re.search(r"\bcat\s+i{1,3}\b|clearance|intelligence", f"{title} {context}", I)):
        return None
    if name == "humanities" and not in_title and HUM_DEGREE.search(f"{context} {posting.description}"):
        in_context += 2  # wer ein geisteswissenschaftliches Studium verlangt, sucht Geisteswissenschaftler
    if name == "humanities" and not in_title and HUM_FACULTY.search(context) and not FACULTY_OFFTOPIC.search(title):
        return 2 + in_context
    familiar = posting.preset_area == name or (posting.preset_area == "linguistics" and name == "computational_linguistics")
    asks_humanities = name == "humanities" and HUM_DEGREE.search(f"{context} {posting.description}")
    if in_title or (in_context and (familiar or asks_humanities or RESEARCH.search(title))) \
            or (familiar and name == "humanities"):
        return 3 * in_title + in_context + (1 if familiar else 0)
    return None


# In Polen, Tschechien, der Slowakei und Slowenien unterrichtet ein "lektor" Sprachen, mit Büchern hat er nichts zu tun (EURES, 28.12.2026)
LANGUAGE_LECTOR = re.compile(r"\blektor\w*\b[^|]*\b(?:jazyk\w*|język\w*|jezik\w*|[ANFŠ]J|n[eě]mčin\w*|angličtin\w*|niemieck\w*|angielsk\w*|francouz\w*|španěl\w*)\b|"
                             r"\blektor\w*[^|]*\((?:m\s?[+/]\s?ž|ž\s?[+/]\s?m|k\s?[,/]\s?m|m\s?/\s?k)\)", I)


UNIVERSITY = re.compile(r"universit|hochschule|\bcollege\b|sprachenzentrum", I)


def _teaches_another_language(posting: Job, title: str) -> bool:
    """An der Universität unterrichtet ein Lektor seine Sprache ("Lektor/in für Fachsprache Recht Spanisch"), im Verlag betreut er Bücher."""
    return bool(re.search(r"\blektor", title, I) and OTHER_LANGUAGE_SUBJECT.search(title) and not GERMAN_SUBJECT.search(title)
                and UNIVERSITY.search(posting.employer or posting.source))


def areas_of(posting: Job) -> dict[str, int]:
    title = plain_title(posting.title)
    found: dict[str, int] = {}
    daf = _daf(posting, title)
    if daf is not None:
        found["daf"] = daf
    # Bei der Arbeitsagentur steht im Kontext nur der Beruf, den der Arbeitgeber aus einer Liste wählt. Für
    # Sprachkurse kreuzen viele auch Germanist/in oder Dolmetscher/in an. Das macht aus einer DaF-Stelle keine
    # Linguistik- oder Geisteswissenschaftsstelle, dafür muss es im Titel stehen.
    fields_use_context = not (daf is not None and posting.source == "Arbeitsagentur")
    ling = _field(posting, title, LING_STRONG, "linguistics", fields_use_context)
    if ling is not None:
        found["linguistics"] = ling
    cl = _field(posting, title, CL_STRONG, "computational_linguistics")
    if cl is not None:
        found["computational_linguistics"] = cl
    hum = _field(posting, title, HUM_STRONG, "humanities", fields_use_context)
    if hum is not None:
        found["humanities"] = hum
    ger = _field(posting, title, GER_STRONG, "german_studies", fields_use_context)
    if ger is not None:
        found["german_studies"] = ger
    any_deg = _degree(posting, title)
    if any_deg is not None:
        found["degree"] = any_deg
    if TECHWRITING_TITLE.search(title) and not TECHWRITING_NOT.search(title):
        found["techwriting"] = 3
        rest = EDITOR_WORD.sub(" ", TECHWRITING_TITLE.sub(" ", title))
        if "humanities" in found and _field(posting, rest, HUM_STRONG, "humanities", fields_use_context) is None:
            del found["humanities"]  # nur das Wort "Redakteur" hatte gezählt
    found.update(_media(title, posting.employer or posting.source))
    if _education(title, posting.source, posting.employer):
        found["education"] = 3
    forensic = _forensic(title, posting.context, posting.employer or posting.source)
    if forensic is not None:
        found["forensic"] = forensic
    annotation = _annotation(posting, title)
    if annotation is not None:
        # KI-Datenarbeit auf Deutsch gehört nur in die KI-Annotation, nicht zusätzlich zu den Sprachdiensten oder,
        # wenn sie nur über die KI-Wörter als Linguistik zählte ("LLM Response Evaluator – German Linguist"), zur Linguistik
        found["annotation"] = annotation
        if "linguistics" in found and AI_FOR_LINGUISTS.search(title):
            del found["linguistics"]
    elif _language_services(title):
        found["language_services"] = 3
    found.update(_geography(posting, title))
    if LANGUAGE_LECTOR.search(title) or _teaches_another_language(posting, title):
        for area in ("humanities", "editorial", "german_studies"):
            found.pop(area, None)
    return found


def _degree(posting: Job, title: str) -> int | None:
    """Stelle verlangt nur einen Hochschulabschluss (beliebiges Fach) oder ist ein Quereinstieg für Akademiker.
    Ob ein Quereinstieg wirklich ein Studium voraussetzt, prüft cli.nach_anzeige() noch einmal mit dem Anzeigentext."""
    text = f"{posting.context} {posting.description}"
    any_field = bool(ANY_DEGREE.search(f"{title} {text}"))
    career_change = bool(CAREER_CHANGE.search(title))
    familiar = posting.preset_area == "degree"
    if any_field or (career_change and (familiar or ACADEMIC.search(f"{title} {text}"))) or (familiar and career_change):
        return 2 * any_field + 2 * career_change + (1 if familiar else 0)
    if familiar and ACADEMIC.search(title):
        return 1
    return None


EDITOR_WORD = re.compile(r"\bredakt\w*", I)

GOETHE_TEACHING = re.compile(r"lehrkr(aft|äfte)\b|lehrer\w*|dozent|teacher|\bdaf\b|als\s+fremdsprache|sprachkurse?\s+(?:und|u\.|&)\s+prüfung\w*|prüfende\w*|prüfer\w*|bewertende|grüne[sn]?\s+diplom", I)
GOETHE_TRAINING = re.compile(r"ausbildung|auszubildende", I)
GREEN_DIPLOMA = re.compile(r"grüne[sn]?\s+diplom", I)


# Ausschlüsse je Bereich für Einträge, deren Bereich nur gemerkt ist (Handliste, Browser-Skript)
AREA_NOT = {"education": EDUCATION_NOT, "marketing": MEDIA_NOT, "editorial": MEDIA_NOT, "techwriting": TECHWRITING_NOT,
            "language_services": LANGSERV_NOT, "annotation": ANNOTATION_NOT, "humanities": HUM_OFFTOPIC,
            "forensic": FORENSIC_NOT,
            # Kulturgeographie: auch Ingenieurtitel aus dem Browser-Skript (stellenanzeigen.de, Meldung vom 18.12.2026)
            **{a: re.compile(f"{GEO_NOT.pattern}|{ENGINEER_TITLE.pattern}", I) for a in GEO_AREAS}}


def in_field(posting: Job, area: str) -> bool:
    """Stellen aus einer Suche für die Kulturgeographie (field "geo", oder ein gemerkter Bereich der Kulturgeographie)
    zählen auch für Linguistik und DaF: Am 23.12.2026 fehlten so eine OSINT-Stelle in Berlin mit dem Beruf
    Sprachwissenschaftler/in und Volontariate. Nur Marketing bleibt draußen, davon bringen diese Suchen zu viel Fremdes.
    Umgekehrt bekommen Stellen aus den übrigen Suchen Bereiche der Kulturgeographie nur in Berlin und Umgebung."""
    if posting.field == "geo" or posting.preset_area in GEO_FIELD_AREAS:
        return area != "marketing"
    return field_of(area) == "ling" or near_berlin(posting)


def _never_a_job(title: str) -> bool:
    """Klare Ausschlüsse am Titel. Sie gelten auch für Einträge aus Handlisten."""
    return bool(NOT_GERMAN_TEACHING.search(title) or TEACHER_SERVICE.search(title)) or volunteer_position(title)


def score(posting: Job, extra_exclude: list[str] | None = None,
            areas: tuple[str, ...] | list[str] | set[str] = ("daf",)) -> bool:
    """Setzt Bereiche, Punkte und Hinweise. Gibt True zurück, wenn die Stelle in einen der gewählten Bereiche fällt."""
    title = posting.title
    if posting.always_show:
        posting.score_points, posting.hints = 5, ["Seite geändert"]
        posting.areas = [posting.preset_area] if posting.preset_area else []
        return True
    # Vom Goethe-Institut nur Lehrstellen für Deutsch als Fremdsprache und die Organisation von Sprachkursen und
    # Prüfungen, keine Verwaltung, Bibliothek, Praktika oder Aushilfen
    if posting.source.startswith("Goethe-Institut") and not posting.always_show \
            and not GOETHE_TEACHING.search(f"{title} {posting.context}"):
        return False
    # Ausbildungen beim Goethe-Institut nur, wenn es um das Grüne Diplom geht
    if posting.source.startswith("Goethe-Institut") and GOETHE_TRAINING.search(title) \
            and not GREEN_DIPLOMA.search(f"{title} {posting.context}"):
        return False
    if posting.manual:
        # Handliste, von Hand geprüft oder vom Browser-Skript schon gefiltert: die Einträge kommen in den Bericht. Klare
        # Ausschlüsse gelten trotzdem, und die Bereiche bestimmen die aktuellen Regeln. Die Liste des Browser-Skripts
        # kann aus einer älteren Fassung stammen. Erkennen die Regeln am Titel nichts, bleibt der gemerkte Bereich.
        if _never_a_job(title):
            return False
        # ohne den gemerkten Bereich bestimmen, sonst bestätigt der alte Eintrag sich selbst
        neutral = dataclasses.replace(posting, trusted=False, preset_area="")
        found = {a: p for a, p in areas_of(neutral).items() if a in areas and in_field(posting, a)}
        # erkennen die Regeln nichts, gilt der gemerkte Bereich, aber nicht für Titel, die dieser Bereich ausschließt
        if not found and AREA_NOT.get(posting.preset_area or "daf", NOT_GERMAN_TEACHING).search(title):
            return False
        posting.score_points = 3
        posting.areas = sorted(found, key=lambda a: -found[a]) or [posting.preset_area or "daf"]
        return True
    if posting.preset_area == "summer_schools":  # eigener Bereich, kein Stellenfilter
        posting.score_points = 1
        posting.areas = ["summer_schools"]
        # Reine Sprachkurse ("Persian Language Winter School", "Learn Russian through Songs") sind keine Linguistik
        if LANGUAGE_COURSE.search(posting.title) and not LINGUISTICS_EVENT.search(posting.title):
            return False
        return "summer_schools" in areas
    if not title or len(title) < 4:
        return False
    # Hinweis-Kacheln ("Grünes Diplom") nur durchlassen, wenn dort wirklich jemand gesucht wird
    if NOT_A_JOB.match(title.strip(" :.!")) and not re.search(r"\bsuch(t|en)\b", posting.context, I):
        return False
    if posting.require_job_word and not JOB_WORD.search(title):
        return False
    if STUDY_PROGRAM.search(title) or re.match(r"\s*(https?://|www\.)", title):
        return False
    if _never_a_job(title):
        return False
    total = f"{title} {posting.employer} {posting.context}"
    for pattern in EXCLUDE:
        if pattern.search(total):
            return False
    for raw in extra_exclude or []:
        if re.search(raw, total, I):
            return False

    hits = {b: p for b, p in areas_of(posting).items() if b in areas and in_field(posting, b)}
    if not hits:
        return False
    posting.areas = [b for b in AREAS if b in hits]

    score_points = max(hits.values())
    hints = [name for name, pattern in HINTS
                if (pattern.search(posting.context) if name == "Daueranzeige" else pattern.search(total))]
    if posting.abroad:
        hints.insert(0, "Ausland")
        score_points += 1
    where = f"{posting.country} {posting.place} {posting.source}"
    if WORKING_HOLIDAY.search(where):
        hints.append("Working Holiday möglich")
        posting.whv_max = 35 if WHV_CANADA.search(where) else 30
    if "Einstieg möglich" in hints:
        score_points += 2
    if "Erfahrung verlangt" in hints:
        score_points -= 2
    if "Deutsch als Erstsprache" in hints:
        score_points -= 3
    exam_only = "Prüfung" in hints and not re.search(r"lehrkr|unterricht|lehrer|dozent|teacher", total, I)
    if exam_only and "daf" in hits:
        score_points -= 2
    posting.score_points = score_points
    posting.hints = hints
    return True
