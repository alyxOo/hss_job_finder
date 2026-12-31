"""Karriereseiten vieler Arbeitgeber aus career_pages.yaml: Kursträger, Sprachschulen, Hochschulen und Verlage.

Jede Seite ist ein Eintrag des Seitenbeobachters (pages.watch), nur kürzer geschrieben und zu Gruppen zusammengefasst.
Auf den meisten stehen neben den Stellen auch Kurse, Menüs und Zwischenüberschriften, und niemand sieht Hunderte Seiten
einzeln durch. Deshalb gilt hier strenger als bei den Seiten der config.yaml, was eine Stelle ist (is_ad).
"""
from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from bs4 import BeautifulSoup

from .. import filters as job_filter, rules
from ..duplicates import title_key
from ..markup import HEADINGS, block_text, keep_content
from ..model import Job, normalize_text
from ..net import Net, reason
from ..state import FALLBACK_DAYS, had_jobs, note_source, remember_or_replace
from . import pages

log = logging.getLogger(__name__)

FILE = Path(__file__).resolve().parents[2] / "career_pages.yaml"
THREADS = 16  # verschiedene Server gleichzeitig, jeder einzelne wie immer nacheinander und mit Pause
REPORT_FROM = 0.1  # ab diesem Anteil ausgefallener Seiten steht ein Hinweis im Bericht, einzelne Ausfälle nur im Log
I = re.IGNORECASE


def load(path: Path) -> list[dict]:
    """Die Einträge aller Gruppen. Angaben neben pages (country, area ...) gelten für die ganze Gruppe."""
    entries = []
    for group in (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).values():
        defaults = {key: value for key, value in group.items() if key != "pages"}
        for page in group.get("pages") or []:
            entries.append({"places": [], "employer": page["name"], **defaults, **page})
    return entries


# Wen die Seite sucht. "für Mitarbeitende" und "für Beschäftigte" sind Kurse, keine Stellen.
ROLE = re.compile(r"lehrkr(?:aft|äft)|lehrperson|lehrer|lehrende|dozent|dozier|trainer|ausbilder|kursleit|honorarkr|prüfer|prüfende|sprachförderkr|sprachmittl|"
                  r"(?<!für )mitarbeiter|mitarbeit\b|koordinat|referent|leitung|leiter|assisten[tz]|sachbearbeit|lektor|redakt|volont|"
                  r"praktik|absolvent|tutor|pädagog|berater|teacher|lecturer|instructor|docent|leraar|formateur|formatrice|enseignant|"
                  r"professeur|lecteur|lectrice|vacataire|werkstud|hilfskr(?:aft|äft)", I)
# Geschlechtsangabe oder gegenderte Form: "(m/w/d)", "| m/w/d", "(H/F)", "Mitarbeiter:in", "Volontär/in", "TrainerInnen"
MARKED = re.compile(r"(?i:\b[mwfdxihv]\s?[/|*]\s?[mwfdxih](?:\s?[/|*]\s?(?:[mwfdxi]|div(?:ers)?))?\b)|(?i:\ball\s+genders\b|\((?:gn|a)\))|"
                    r"\w{3,}(?:[*:_]|/-?)(?:in|innen|r|n|e)\b|[a-zäöü]Innen\b")
# Hochschulen schreiben manche Stellen ohne Geschlechtsangabe aus, der Titel beginnt dann mit der Stelle
JOB_START = re.compile(r"^\W*(?:(?:zwei|drei|\d)\s+)?(?:wissenschaftliche\S*\s+mitarbeit|lehrkraft\s+für\s+besondere|(?:junior|vertretungs)?professur|"
                       r"promotionsstelle|doktorand|promovend|universitätsassisten|(?:open\s+)?phd\b|post-?doc|research\s+(?:assistant|associate|fellow)|"
                       r"(?:senior\s+)?lecturer|assistant\s+professor|universitair\s+docent|onderzoeker|ma[iî]tre\s+de\s+conf)", I)
# Was auf Karriereseiten und Kursseiten wie eine Stelle klingt: Abschnitte einer Anzeige, Fortbildungen, Formulare
NOT_AN_AD = re.compile(
    r"^\W*(?:(?:ihre?|deine?|unsere?|das|die|der)\s+)?(?:\w+\s+)?(?:anforderung|voraussetzung|aufgabe|tätigkeit|profil|qualifikation|vorteil|benefit)\w*\b|"
    r"^\W*(?:wir\s+suchen:?\s+)?(?:möglichkeiten?\s+zur?\b|praktikumsplätze|kooperationspartner|betriebe\s+für)|"
    r"^\W*(?:zulassung|zusatzqualifi\w*|(?:fort|weiter)bildung|qualifizierung|informationen?|mehr\s+informationen|hinweise?|download|antrag|formular|"
    r"flyer|merkblatt|häufig|faq|über\s+uns|unser\s+team|arbeiten\s+als|so\s+werden|wie\s+werde|angebote?\s+für|jobs?\s+(?:bei|at)|"
    r"fremdsprachenassisten)\w*\b", I)
# Ein Kurs für Beschäftigte, den der Träger Betrieben anbietet
JOB_COURSE = re.compile(r"\bjob-?\s?(?:bsk|berufssprachkurs)", I)
TEACHING = re.compile(r"lehrkr|lehrperson|lehrer|dozent|trainer|kursleit|honorarkr", I)


SHORTEST_AD = 100  # Zeichen hinter der Überschrift, darunter steht dort keine Anzeige
MAX_TITLE = 150  # längere Titel sind Sätze aus einer Beschreibung, nur Lehrkräfte sucht mancher Träger in einem ganzen Satz


def is_ad(s: Job, areas: list[str]) -> bool:
    """Ist der Eintrag eine Stelle für einen der Bereiche? Setzt wie filters.score die Bereiche der Stelle.
    Portale nennen nur Stellen (require_job_word ist dann nicht gesetzt), dort reicht der Themenfilter."""
    if NOT_AN_AD.search(s.title) or (JOB_COURSE.search(s.title) and not TEACHING.search(s.title)):
        return False
    if not job_filter.score(s, (), areas):
        return False
    marked = bool(MARKED.search(s.title))
    if not s.require_job_word:
        return True
    if "daf" in s.areas:
        return marked or bool(ROLE.search(s.title))
    return len(s.title) <= MAX_TITLE and (marked or bool(JOB_START.search(s.title)))


YEAR = re.compile(r"(?<![\d./-])20\d\d(?!\d)")
FULL_DATE = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(20\d\d)\b")
STALE_DAYS = 365


def is_current(s: Job, today: date) -> bool:
    """Manche Träger lassen Anzeigen jahrelang stehen ("ab dem 24.04.2023"). Nennen Titel und Kurztext nur Tage, die über ein Jahr
    zurückliegen, oder der Titel nur Jahre vor dem letzten, ist die Stelle vergeben. Dasselbe gilt für eine Datei mit so einem Datum
    im Namen, sie fiele später ohnehin weg (rules.drop_outdated). Dann zählt, was die Seite selbst sagt."""
    named = None if s.date_text else rules.named_date(s)
    if named and (today - named).days > STALE_DAYS and not rules.still_ahead(s, today):
        return False
    days = []
    for d, m, y in FULL_DATE.findall(f"{s.title} {s.context}"):
        try:
            days.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    if days and (today - max(days)).days > STALE_DAYS:
        return False
    years = [int(y) for y in YEAR.findall(s.title)]
    return not years or max(years) >= today.year - 1


def _clearness(s: Job) -> tuple:
    """Welcher von zwei Titeln derselben Anzeige klarer ist: einer mit Geschlechtsangabe, dann der kürzere."""
    return (bool(MARKED.search(s.title)), -len(s.title))


def _above_its_twin(s: Job, following: Job | None) -> bool:
    """Eine Überschrift ohne eigenen Text, direkt über einer längeren mit demselben Anfang: der Titel zum Aufklappen bei ILS."""
    return bool(following) and "#" in s.url and s.context.strip() in ("", s.title) and following.title.startswith(s.title + " ")


def one_per_ad(found: list[Job]) -> list[Job]:
    """Jede Anzeige einmal. Seiten nennen sie oft als Überschrift, als Link und noch einmal im Fließtext."""
    best: dict[str, Job] = {}
    for s, following in zip(found, [*found[1:], None]):
        if _above_its_twin(s, following):
            continue
        if s.url not in best or _clearness(s) > _clearness(best[s.url]):
            best[s.url] = s
    linked = [s for s in best.values() if "#" not in s.url]
    kept = []
    for s in best.values():
        if "#" in s.url:  # Überschrift ohne eigene Adresse
            twin = next((x for x in linked if x.title.startswith(s.title) or title_key(x.title) == title_key(s.title)), None)
            if twin is not None:
                twin.title = min(twin.title, s.title, key=len)
                continue
        kept.append(s)
    return kept


# Viele Träger suchen im Fließtext, ohne Überschrift und ohne Link: "Wir suchen immer wieder Lehrkräfte für unsere Integrationskurse
# (mit BAMF-Zulassung)" (LEB Niedersachsen, VHS Herrenberg, VHS Mainz und rund 40 weitere, 27.12.2026)
_CAPITAL = r"(?<!Nachhilfe-)(?<![\w/])(?=(?-i:[A-ZÄÖÜ]))"  # Hauptwort, nicht ".../kursleitung" aus einer Adresse
_TEACHER = (_CAPITAL + r"(?:(?:DaF|DaZ|Deutsch|Sprach|Integrationskurs|Honorar)[\w/-]*)?"
            r"(?:Lehrkr(?:aft|äfte)|Lehrer|Lehrpersonen?|Dozent|Kursleit|Trainer|Honorarkr(?:aft|äfte))\w*(?:[*:/_-]{1,2}in(?:nen)?)?")
_GERMAN_COURSE = (r"(?:Deutsch\s+als\s+(?:Fremd|Zweit)\w*(?:\s?-?\s?(?:/|und|oder)\s?(?:Fremd|Zweit)sprache)?|"
                  r"(?:Integrations|Berufssprach|Alphabetisierungs)-\s*(?:und|oder|/)\s*\w*kurse?\w*|"
                  r"(?:Integrations|Berufssprach|Alphabetisierungs|Deutsch)kurs\w*|\b(?:DaF|DaZ)(?:\s?/\s?(?:DaF|DaZ))?\b|(?-i:\bBSK\b)|BAMF-?\s?Zulassung)")
TEACHER_WANTED = re.compile(rf"(?P<role>{_TEACHER}(?:\s*(?:/|und|oder)\s*{_TEACHER})?)(?P<between>[^.!?]{{0,130}}?)(?P<course>{_GERMAN_COURSE})(?P<note>\s*\([^()]{{3,40}}\))?", I)
GERMAN_TEACHER = re.compile(rf"(?P<role>{_CAPITAL}(?:(?:DaF|DaZ)\b|Deutsch|Integrationskurs)[\w/-]*(?:lehr|dozent|trainer|kursleit)\w*(?:[*:/_-]{{1,2}}in(?:nen)?)?)", I)
# Ohne Kurs, aber klar: "eine zugelassene Lehrkraft optimal mit Alpha-Qualifizierung" (Sprachschule Dr. Ridder)
LICENSED_TEACHER = re.compile(rf"(?:zugelassene[nrs]?|BAMF-zertifizierte[nrs]?)\s+(?P<role>{_TEACHER})", I)
SEARCHING = re.compile(r"\b(?:suchen|sucht|gesucht|auf\s+der\s+suche\s+nach|bewerbung(?:en)?\s+als|bewerben\s+sie\s+sich|meld(?:e|en)\s+(?:dich|sie\s+sich)|"
                       r"haben\s+sie\s+(?:interesse|lust))\b|\([mwfd]\s?/\s?[mwfd]\s?/\s?[dx]\)", I)
OTHER_TOPIC = re.compile(r"\b(?:plätze|anmeld\w*|teilnehm\w*|bewerbungstraining|nachhilfe\w*|förderung)\b", I)
STAFF_COUNT = re.compile(r"\d{2,}\+?\s+(?:\w+\s+)?$")  # "Über 200 Dozenten": eine Zahl über die Schule
# Steht so etwas zwischen Lehrkraft und Kurs, wäre der Wortlaut als Titel unverständlich
NOT_A_TITLE = re.compile(r":|\b(?:um|gesucht|oder\s+in|ihre?|deine?|aufgaben?|optimal|sind|werden|haben|die)\b", I)
SENTENCE_END = re.compile(r"[.!?](?!\s?\d)")  # nicht in "vom 27.01.2027 - 28.09.2027"
SENTENCE = 200  # Zeichen vor und hinter der Stelle, in denen im selben Satz "suchen", "gesucht" oder "(m/w/d)" stehen muss
LONG_GAP = 60  # steht mehr zwischen Lehrkraft und Kurs, ist es meist eine Liste von Fächern


def _main_text(html: str) -> tuple[str, str]:
    """Der Text der Seite in einem Stück, darin wird gesucht, und mit seinen Zeilen."""
    soup = keep_content(BeautifulSoup(html, "lxml"))
    for el in soup.find_all(["script", "style", "noscript", "nav", "footer", "header", "form"]):
        el.decompose()
    main = soup.find("main") or soup.body or soup
    one_sentence = re.compile(r"\.{3}|…")  # "Wir suchen... qualifizierte Dozenten" ist ein Satz
    in_one_piece = one_sentence.sub(" ", normalize_text(main.get_text(" ")))
    for heading in main.find_all(HEADINGS):
        heading.insert(0, pages.HEADING_MARK)
    return in_one_piece, one_sentence.sub(" ", block_text(main))


BEFORE_THE_HIT, BEHIND_THE_HIT = 300, 4000


def _excerpt(lined: str, text: str, m: re.Match) -> str:
    """Der Text rund um die Fundstelle m aus text, in ganzen Zeilen aus lined und nur bis zur nächsten Stelle auf der Seite. Gezählt werden
    Buchstaben und Ziffern, in allem anderen können sich die beiden Fassungen unterscheiden."""
    letters = lambda s: len(re.findall(r"\w", s))
    start, end = max(0, m.start() - BEFORE_THE_HIT), m.end() + BEHIND_THE_HIT
    first, hit, last = letters(text[:start]), letters(text[:m.end()]), letters(text[:end])
    seen, around, after = 0, [], []
    for line in lined.split("\n"):
        before, seen = seen, seen + letters(line)
        if seen > first and before < last:
            (around if before < hit else after).append(line)
    around = [line.replace(pages.HEADING_MARK, "") for line in around]
    excerpt = "\n".join([*around, pages.until_next_job("\n".join(after), m[0])]).strip()
    return excerpt if len(excerpt) <= 2 * (end - start) else text[start:end]  # eine Seite ohne Zeilen


def _wanted_title(role: str, between: str, course: str, note: str) -> str:
    course = {"daf": "DaF", "daz": "DaZ"}.get(course.lower(), course)
    role = re.sub(r"(?<=kräfte)n\b|(?<=[lr]er)n\b", "", role)  # "auf der Suche nach Lehrkräften"
    if re.match(r"DaF|DaZ|Deutsch(?!\w*sprach)|Integrationskurs", role, I):
        title = role
    elif len(between) > LONG_GAP or NOT_A_TITLE.search(re.sub(r"\b(?:für|in)\s+die\b", "", between)):
        title = f"{role} mit {course}" if course.upper().startswith("BAMF") else f"{role} gesucht: {re.sub(r'kursen$', 'kurse', course)}"
    else:
        title = f"{role}{between}{course}{note}"
    title = re.sub(r"\b(für|in)\s+(?:unsere[nmr]?|die|den)\s+", r"\1 ", normalize_text(title))
    title += ")" if title.count("(") > title.count(")") else ""
    return (title + "“" if title.count("„") > title.count("“") else title)[:200]


def wanted_in_text(html: str, url: str, source: str, country: str = "") -> Job | None:
    """Die Suche nach Lehrkräften für Deutsch im Fließtext einer Karriereseite als eine Stelle, sonst None. Der Text der Seite gilt
    als Anzeigentext."""
    text, lined = _main_text(html)
    found = [m for pattern in (TEACHER_WANTED, GERMAN_TEACHER, LICENSED_TEACHER) for m in pattern.finditer(text)]
    for m in sorted(found, key=lambda m: m.start("role")):
        parts = m.groupdict()
        licensed = m.re is LICENSED_TEACHER
        between, course = ":" if licensed else parts.get("between") or "", "Integrationskurse" if licensed else parts.get("course") or ""
        before = SENTENCE_END.split(text[max(0, m.start() - SENTENCE):m.start()])[-1]
        after = SENTENCE_END.split(text[m.end():m.end() + SENTENCE])[0]
        if OTHER_TOPIC.search(between) or STAFF_COUNT.search(before) or not (SEARCHING.search(before) or SEARCHING.search(f"{m[0]} {after}")):
            continue
        return Job(source=source, title=_wanted_title(parts["role"], between, course, parts.get("note") or ""), url=url,
                   country=country, context=text[max(0, m.start() - 200):m.end() + 300], description=_excerpt(lined, text, m))
    return None


NO_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
SITE = re.compile(r"\b(?:Standorte?:?|im\s+(?:Groß)?[Rr]aum)\s+([A-ZÄÖÜ][\w-]+(?:\s(?:am|an\sder|im|ob\sder)\s[A-ZÄÖÜ][\w-]+)?)")


def place_of(s: Job, places: list[str]) -> str:
    """Ort einer Anzeige: im Titel genannt ("[Standort Heilbronn]", "im Raum Ohrdruf"), sonst einer der Orte des Trägers aus Titel oder
    Kurztext, sonst sein einziger Ort. Nennt niemand den Ort, bleibt er leer. Dann suchen ihn später die Anzeige und das Ortsverzeichnis
    (geo.py), und wenn auch die nichts finden, gelten die Orte des Trägers (sites)."""
    site = SITE.search(s.title)
    if site:
        return site[1]
    for text in (s.title, s.context):
        named = [p for p in places if re.search(rf"\b{re.escape(p.split(' (')[0])}\b", text)]
        if len(named) == 1:
            return named[0]
    # "/sprachlehrer-in-frankfurt.htm", "/daf-lehrer-muenchen.htm" (Sprachcaffe)
    path = f"-{urlsplit(s.url).path.lower()}-"
    short = {p: re.split(r"\s+(?:am|an|im|bei|ob|unter|in|vor|\()", p)[0].lower().translate(NO_UMLAUTS).replace(" ", "-") for p in places}
    named = [p for p, name in short.items() if re.search(rf"[^a-z]{re.escape(name)}[^a-z]", path)]
    if len(named) == 1:
        return named[0]
    return places[0] if len(places) == 1 else ""


LANGUAGE_TEACHER = re.compile(r"\bsprach(?:dozent|lehrer|lehrkr|lehrperson|trainer|coach)", I)
# "/uploads/Lehrkraefte-fuer-Deutsch-als-Fremd.pdf", "/dozentinnen-gesucht-deutsch": Wen die Seite sucht, steht nur in der Adresse
WANTED_IN_ADDRESS = re.compile(r"(?:lehrkr(?:ae|%C3%A4|ä)fte?|dozent\w*|kursleit\w*|honorarkr(?:ae|%C3%A4|ä)fte?)[^/]*$", I)


def course_provider_titles(found: list[Job]) -> None:
    """Träger von Integrationskursen (course_provider): Eine Sprachlehrkraft unterrichtet dort Deutsch, wenn keine andere Sprache
    dabeisteht. Links mit dem bloßen Fach ("Deutsch") sind ein Aufruf, wenn ihre Adresse Lehrkräfte nennt."""
    for s in found:
        if LANGUAGE_TEACHER.search(s.title) and not job_filter.OTHER_LANGUAGE_SUBJECT.search(s.title):
            s.trusted, s.preset_area = True, "daf"
        subject = pages.READ_MORE.sub("", s.title)
        if "#" not in s.url and not ROLE.search(subject) and WANTED_IN_ADDRESS.search(s.url) and (
                re.fullmatch(r"\W*deutsch\W*", subject, I) or "daf" in job_filter.areas_of(Job(source=s.source, title=subject, url=s.url))):
            s.title, s.trusted, s.preset_area = f"{subject} (Lehrkräfte gesucht)", True, "daf"


# "Honorarkraft (m/w/d)", "Dozent*innen gesucht", "Kursleitung auf Honorarbasis": Worum es geht, sagt erst die Anzeige
_ROLE_NAME = (r"(?:honorar(?:lehr)?kr(?:aft|äften?)|lehrkr(?:aft|äften?)|(?:lehr|dozier|kursleit)enden?|kursleitung(?:en)?|"
              r"(?:lehrer|dozent(?:en)?|kursleiter|trainer)n?(?:[/*:_-]{0,2}in(?:nen)?)?)")
BARE_TITLE = re.compile(rf"^\W*(?:(?:freiberufliche|engagierte|qualifizierte|neue)[nrs]?\s+)?{_ROLE_NAME}(?:\s*(?:[/|&,]|und|oder|bzw\.?)\s*{_ROLE_NAME})*"
                        r"(?:\s*\(\s*(?:[mwfdxai]\s?[/|*]?\s?){2,4}\))?(?:\s*(?:[-–|,]\s*)?(?:gesucht|auf\s+honorarbasis|(?:in\s+)?(?:teil|voll)zeit|freiberuflich))*\W*$", I)
BARE_DAYS = 7  # so lange gilt, was hinter so einem Titel steht


def look_behind_bare_titles(net: Net, found: list[Job], state: dict, today: date) -> None:
    """Nennt ein Titel nur die Rolle, liest das Tool bei Trägern von Integrationskursen die Anzeige. Geht es darin um Deutschkurse, bekommt
    die Stelle einen klaren Titel. Vier Honorarkräfte der AWO Schleswig-Holstein fehlten deshalb (31.12.2026)."""
    from .. import details  # erst hier, details lädt selbst Teile dieses Pakets
    known = state.setdefault("bare_titles", {})
    for s in found:
        if "#" in s.url or not BARE_TITLE.match(s.title):
            continue
        entry = known.get(s.url)
        if not entry or (today - date.fromisoformat(entry["date"])).days >= BARE_DAYS:
            try:
                text = details.fetch_text(net, Job(source=s.source, title=s.title, url=s.url))
            except Exception as error:  # noqa: BLE001  dann eben im nächsten Lauf
                log.info("%s: Anzeige %s nicht gelesen: %s", s.source, s.url, reason(error))
                continue
            page = "".join(f"<p>{escape(line)}</p>" for line in text.split("\n"))
            wanted = wanted_in_text(f"<main>{page}</main>", s.url, s.source, s.country)
            entry = known[s.url] = {"date": today.isoformat(), "title": wanted.title if wanted else ""}
        s.title = entry["title"] or s.title


# Der Link zur eigentlichen Liste, wenn die Karriereseite selbst nur wirbt (BFI Wien, BFI Steiermark, AOZ, DAA, 31.12.2026):
# "Aktuelle Jobangebote", "Zu den aktuellen Stellenangeboten", "Alle offenen Stellen bei der AOZ"
LIST_LINK = re.compile(
    r"^\W*(?:hier\s+)?(?:(?:zu[rm]?|zu\s+(?:den|unseren|allen))\s+)?(?:(?:alle[nr]?|unsere?[nr]?|die|aktuell|aktuelle[nr]?|offene[nr]?|freie[nr]?)\s+)*"
    r"(?:stellen|stellenangebote?n?|stellenausschreibungen|stellenanzeigen|stellen(?:markt|börse|portal)|jobs|jobangebote?n?|job(?:börse|portal)|"
    r"karriereportal|vacatures|(?:open\s+)?vacancies|open\s+positions|current\s+(?:positions|vacancies|openings)|offres\s+d['’]emploi|ledige\s+stillinger)"
    r"(?:\s+(?:bei|beim|der|des|am|im|in|an|at)\b[^|]{0,40})?\W*$", I)


def list_link(html: str, url: str) -> str:
    """Adresse der Seite mit den Stellen, wenn eine Karriereseite auf sie verweist, sonst leer. Menüs zählen nicht."""
    here = url.split("#")[0].rstrip("/")
    return next((target for title, target, _ in pages.links_and_headings(html, url) if LIST_LINK.match(title) and "#" not in target
                 and target.rstrip("/") != here and not target.lower().endswith((".pdf", ".docx"))), "")


def search(net: Net, cfg: dict, state: dict, areas: list[str], today: date | None = None) -> tuple[list[Job], list[str]]:
    """Alle Karriereseiten lesen, mit names nur diese. Fällt eine aus, gelten für einige Tage ihre letzten Stellen, die übrigen
    laufen weiter."""
    entries = load(cfg.get("file") or FILE)
    if cfg.get("names") is not None:
        entries = [e for e in entries if e["name"] in cfg["names"]]
    days = int(cfg.get("fallback_days", FALLBACK_DAYS))

    def read(entry: dict) -> tuple[list[Job], int, str]:
        """Die Stellen einer Seite, die Zahl aller Einträge darauf und der Fehler, wenn sie nicht zu lesen war."""
        try:
            htmls = {entry["url"]: pages.fetch(net, entry)}
            found = pages.jobs_in(net, htmls[entry["url"]], entry, state, today)
        except Exception as error:  # noqa: BLE001  eine Seite darf die übrigen nicht aufhalten
            return [], 0, reason(error)
        further = "" if entry.get("link_contains") or pages.is_feed(htmls[entry["url"]]) else list_link(htmls[entry["url"]], entry["url"])
        if further:
            try:
                if net.allowed(further):
                    htmls[further] = pages.fetch(net, {**entry, "url": further})
                    found += pages.jobs_in(net, htmls[further], {**entry, "url": further}, state, today)
            except Exception as error:  # noqa: BLE001  die Karriereseite selbst zählt trotzdem
                log.info("Karriereseite %s: Liste %s nicht gelesen: %s", entry["name"], further, reason(error))
        if any("{{" in s.title for s in found):  # leere Vorlage "{{JobOffer.Title}}" (Caritas)
            log.info("Karriereseite %s: Die Liste erscheint erst in einem Browser (javascript: true)", entry["name"])
        if entry.get("course_provider"):
            course_provider_titles(found)
            if "daf" in areas:
                look_behind_bare_titles(net, found, state, today or date.today())
        ads = [s for s in one_per_ad(found) if is_ad(s, areas) and is_current(s, today or date.today())]
        if "daf" in areas and not entry.get("link_contains") and not any("daf" in s.areas for s in ads):
            calls = (wanted_in_text(html, url, entry["name"], entry.get("country", "")) for url, html in htmls.items() if html)
            wanted = next((s for s in calls if s and is_ad(s, areas) and is_current(s, today or date.today())), None)
            if wanted:
                pages.fill_from_source(wanted, entry)
                ads.append(wanted)
        for s in ads:
            html = htmls.get(s.url.split("#")[0]) or htmls[entry["url"]]
            s.still_listed = not pages.is_feed(html)
            if "#" in s.url and not s.description:  # die Anzeige steht auf der Seite selbst
                text = pages.section_text(html, s.url.split("#", 1)[1])
                s.description = f"{s.title}\n\n{text}" if len(text) >= SHORTEST_AD else ""
        return ads, len(found), ""

    with ThreadPoolExecutor(int(cfg.get("threads", THREADS))) as pool:
        outcomes = list(pool.map(read, entries))
    jobs: list[Job] = []
    failed = []
    for entry, (found, count, error) in zip(entries, outcomes):
        note_source(state, entry["name"], count, error, today)
        if error:
            failed.append(entry["name"])
            log.info("Karriereseite %s (%s): %s", entry["name"], entry["url"], error)
        for s in found:
            if entry["name"] in s.place:  # Personio nennt bei Suhrkamp "Suhrkamp Verlag Berlin"
                s.place = s.place.replace(entry["name"], "").strip(" ,-")
            s.place = s.place or place_of(s, entry["places"])
            s.sites = list(entry["places"])
        if not found and not error and not had_jobs(state, entry["name"], days):
            state.get("last_results", {}).pop(entry["name"], None)  # die einzige Stelle ist vergeben
        jobs += remember_or_replace(state, entry["name"], found, bool(error), days, today)
    known = state.get("bare_titles") or {}
    for url in [u for u, e in known.items() if ((today or date.today()) - date.fromisoformat(e["date"])).days > 4 * BARE_DAYS]:
        del known[url]
    log.info("Karriereseiten: %d gelesen, %d nicht erreichbar, %d Stellen", len(entries) - len(failed), len(failed), len(jobs))
    if len(failed) > REPORT_FROM * len(entries):
        return jobs, [f"Karriereseiten: {len(failed)} von {len(entries)} nicht erreichbar"]
    return jobs, []
