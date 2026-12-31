"""Seitenbeobachter: liest Stellenlisten aus beliebigen HTML-Seiten.

Für Seiten ohne Schnittstelle, zum Beispiel Stellenbörsen von DaF-Instituten
an Hochschulen oder Karriereseiten einzelner Goethe-Institute. Jeder Link und
jede Zwischenüberschrift wird ein Kandidat. Ob es eine DaF-Stelle ist,
entscheidet danach filter.py.
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import date
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup, Comment, Tag

from ..countries import CODE_TO_NAME, code_from_text
from ..markup import block_text, keep_content
from ..model import Job, normalize_text
from ..net import Blocked, Net, is_gone
from ..requirements import parse_date
from . import bite

log = logging.getLogger(__name__)

# Linktexte ohne eigenen Inhalt. Dann zählt der Text drumherum.
MEANINGLESS = re.compile(
    r"^(zur\s+\w*ausschreibung|(?:stellen)?ausschreibung|mehr|mehr\s+info\w*|weiter\w*|hier|details?|"
    r"pdf|download|link|weitere\s+information(?:en)?|information(?:en)?|mehr\s+erfahren|jetzt\s+bewerben|"
    r"read\s+more|more|zur\s+stellenanzeige|zum\s+angebot|nähere\s+informationen|»|›|>)$",
    re.IGNORECASE,
)
DROP = ["script", "style", "noscript", "nav", "footer", "form", "svg", "button", "select"]
CONTAINERS = ["li", "p", "td", "dd", "article"]
# Menüs, Brotkrumen, Fußzeilen und Sprachwahl anhand von class, id oder role
MENU = re.compile(
    r"(^|[-_\s])(nav|navbar|navigation|menu|menue|breadcrumbs?|footer|flyout|metanav|"
    r"skiplinks?|cookie\w*|language-?switch\w*|sprachwahl)([-_\s]|$)",
    re.IGNORECASE,
)


# Sitzungsnummern in Adressen ("PHPSESSID=…", ";jsessionid=…") wechseln bei jedem Abruf, dieselbe Anzeige wäre jeden Tag neu
SESSION = re.compile(r";jsessionid=[^?#]*|(?<=[?&])(?:PHPSESSID|jsessionid|ASPSESSIONID\w*)=[^&#]*&?", re.I)


def without_session(url: str) -> str:
    return SESSION.sub("", url).rstrip("?&")


def _links_from(soup: BeautifulSoup, url: str) -> str:
    """Adresse, von der aus die Links der Seite zählen: die der Seite oder die im <base> (TYPO3)."""
    base = soup.find("base", href=True)
    return urljoin(url, base["href"].strip()) if base is not None else url


# Seiten, die nie eine Anzeige sind, auch wenn sie neben einer verlinkt sind
NO_AD_LINK = re.compile(r"entgelttabelle|tarifvertrag|tarif-?tabelle|datenschutz|privacy|/author/|/autor/|/tag/", re.I)


def _is_no_ad(url: str, base_url: str) -> bool:
    """Entgelttabellen und Datenschutzhinweise neben einer Anzeige (VHS Hamburg), Startseiten anderer Anbieter ("DaF" als Link auf
    deutsch-als-fremdsprache.de), Seiten über der Liste und Adressen des eigenen Rechners oder Netzes ("http://localhost:8080/…" bei
    difo Dresden)."""
    try:
        target, base = urlsplit(url), urlsplit(base_url)
        own_network = not target.hostname or "." not in target.hostname or re.fullmatch(r"[\d.]+|.*:.*", target.hostname)
    except ValueError:  # kaputte Adresse
        return True
    host = lambda part: part.netloc.lower().removeprefix("www.")
    if NO_AD_LINK.search(url) or own_network:
        return True
    if host(target) != host(base):
        return target.path in ("", "/") and not target.query
    # Der Weg zurück: "Unsere Ansprechpersonen finden Sie hier" führt von /ueber-uns/kursleitende-gesucht nach /ueber-uns (VHS Nagold)
    return bool(not target.query and target.path.strip("/") and base.path.startswith(target.path.rstrip("/") + "/") and base.path.rstrip("/") != target.path.rstrip("/"))


# Titel einer Karte, die keine Überschrift hat: Klasse "title", "h3" oder "jobs-overview__job-title" (Kolping, Caritas, Beltz).
# Dachzeilen ("supTitle", "subtitle") passen nicht.
CARD_TITLE = re.compile(r"(?:^|[-_])(?:job)?(?:title|titel|headline|heading|h[1-4])$", re.I)


def _is_card_title(t: Tag) -> bool:
    """Ein Element mit einer solchen Klasse, aber keine Beschriftung wie "Stellenbezeichnung:" (Kreis Offenbach)."""
    return any(CARD_TITLE.search(name) for name in t.get("class") or []) and not t.get_text(" ").rstrip().endswith(":")


def _is_label(link_text: str) -> bool:
    """Linktexte, die nichts über die Stelle sagen: "Mehr erfahren", "Details ansehen", "Weiter zur Stellenbeschreibung"."""
    return bool(MEANINGLESS.match(link_text) or NO_TITLE.match(link_text))


def _is_second_line(h: Tag) -> bool:
    """TYPO3 schreibt unter den Titel eine zweite Zeile als eigene Überschrift, oft den Ort oder gar nichts (Sprachcaffe)."""
    return h.parent is not None and h.parent.name == "header" and h.find_previous_sibling(["h1", "h2", "h3", "h4"]) is not None


def _title_in_card(a: Tag) -> str:
    heading = a.find(["h1", "h2", "h3", "h4", "h5"]) or a.find(_is_card_title)
    return normalize_text(heading.get_text(" ")) if heading is not None else ""


def _card_heading(a: Tag) -> tuple[str, str]:
    """(Überschrift, Text) der Karte um einen Link ohne eigenen Titel: ein leerer Link über der ganzen Karte (hochschul-job.de) oder
    "mehr erfahren". Nur, wenn die Karte genau eine Überschrift und genau einen solchen Link hat."""
    for box in a.parents:
        if not isinstance(box, Tag) or box.name in ("main", "body", "html", "ul", "ol", "section", "table", "tbody", "tr"):
            break
        headings = [h for h in box.find_all(["h2", "h3", "h4", "h5"]) if not _is_second_line(h)]
        if not headings:
            continue
        untitled = [x for x in box.find_all("a", href=True) if not x["href"].startswith(("#", "mailto:", "tel:", "javascript:"))
                    and (not (text := normalize_text(x.get_text(" "))) or _is_label(text))]
        if len(headings) > 1 or len({x["href"] for x in untitled}) > 1:
            break
        return normalize_text(headings[0].get_text(" ")), normalize_text(box.get_text(" "))
    return "", ""


def _bold_title(a: Tag) -> str:
    """Der Titel einer Karte ohne Überschrift, in der er nur fett gedruckt ist (NESTOR), solange sie keinen anderen Link hat."""
    for box in a.parents:
        if not isinstance(box, Tag) or box.name in ("main", "body", "html") or len({x["href"] for x in box.find_all("a", href=True)}) > 1:
            break
        bold = next((t for b in box.find_all(["strong", "b"]) if len(t := normalize_text(b.get_text(" "))) >= 6), "")
        if bold:
            return bold
    return ""


FORM_ADDRESS = re.compile(r"kontakt|contact|bewerb|formular|\bapply\b|application", re.I)


def _forms(main: Tag, links_from: str, base_url: str) -> set[str]:
    """Adressen hinter "Jetzt bewerben" und "mehr", die keine Anzeige sind, sondern ein Formular für alle: eine Stelle auf derselben Seite
    ("#bewerbung") oder eine Kontaktseite unter mehreren Überschriften. Sonst bekämen alle Stellen diese eine Adresse und nur eine bliebe
    übrig (Akademischer Verein zu Euregio, 28.12.2026)."""
    forms, headings = set(), {}
    for a in main.find_all("a", href=True):
        text = normalize_text(a.get_text(" ")) or normalize_text(a.get("title", ""))
        if a["href"].startswith(("mailto:", "tel:", "javascript:", "#")) or text and not _is_label(text):
            continue
        target = without_session(urljoin(links_from, a["href"].strip()))
        page, _, mark = target.partition("#")
        headings.setdefault(target, set()).add(_card_heading(a)[0])
        if mark and page.rstrip("/") == base_url.split("#")[0].rstrip("/") or FORM_ADDRESS.search(page) and len(headings[target] - {""}) > 1:
            forms.add(target)
    return forms


WORD = re.compile(r"[^\W\d_]{5,}")


def _row_title(a: Tag, link_text: str) -> tuple[str, str]:
    """(Titel, Text der Zeile) für einen Link, der nur eine Kennziffer nennt ("a51/26" bei der Uni Trier): die erste andere Spalte
    seiner Tabellenzeile mit einem Wort."""
    row = a.find_parent("tr")
    if row is None or WORD.search(link_text):
        return "", ""
    cells = [normalize_text(cell.get_text(" ")) for cell in row.find_all(["td", "th"]) if a not in cell.descendants]
    return next((text for text in cells if WORD.search(text)), ""), normalize_text(row.get_text(" "))


def _anchor(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower())[:60].strip("-")


def _container_text(el: Tag) -> str:
    for ancestors in el.parents:
        if isinstance(ancestors, Tag) and ancestors.name in CONTAINERS:
            text = normalize_text(ancestors.get_text(" "))
            if 10 <= len(text) <= 600:
                return text
            break
    return ""


WINDOW = re.compile(r"""window\.open\(\s*['"]([^'"]+)""")


def _window_links(soup: BeautifulSoup) -> BeautifulSoup:
    """Links, die ein Fenster öffnen, bekommen dessen Adresse: <a href="#" onclick="window.open('https://...')"> (hr4you)."""
    for a in soup.select('a[href="#"][onclick]'):
        target = WINDOW.search(a["onclick"])
        if target:
            a["href"] = target[1]
    return soup


def candidates(html: str, base_url: str) -> list[tuple[str, str, str]]:
    """(Titel, URL, Kontext) für jeden Link und jede Überschrift, die eine Stelle sein kann. Zwischenüberschriften wie
    "Stellenangebote (PDF-Downloads):" sind keine."""
    return [x for x in links_and_headings(html, base_url) if not HEADING.search(x[0])]


@lru_cache(maxsize=64)  # career_pages sieht dieselbe Seite zweimal an
def links_and_headings(html: str, base_url: str) -> tuple[tuple[str, str, str], ...]:
    """(Titel, URL, Kontext) für jeden Link und jede Überschrift im Inhalt der Seite, ohne Menüs und Fußzeile."""
    soup = keep_content(_window_links(BeautifulSoup(html, "lxml")))
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for name in DROP:
        for el in soup.find_all(name):
            el.decompose()
    # Seitenkopf weg, aber nicht die <header> in Teasern und Artikeln: dort steht
    # bei Goethe der Titel der Ausschreibung
    for el in soup.find_all("header"):
        if not el.find_parent(["main", "article", "section", "li"]):
            el.decompose()
    whole = len((soup.body or soup).get_text())
    for el in soup.find_all(lambda t: isinstance(t, Tag) and t.attrs is not None and MENU.search(
            " ".join(t.get("class") or []) + " " + str(t.get("id") or "") + " " + str(t.get("role") or ""))):
        if el.name in ("html", "body", "main") or getattr(el, "decomposed", False):
            continue
        if el.find(["main", "article", "h1"]) and len(el.get_text()) > 0.5 * whole:
            continue  # die Hülle um den ganzen Inhalt trägt zufällig so eine Klasse (AWO Heinsberg)
        el.decompose()
    main = soup.find("main") or soup.body or soup
    links_from = _links_from(soup, base_url)
    forms = _forms(main, links_from, base_url)

    # Links mit gleichem Titel sind verschiedene Stellen, wenn sie verschiedene Adressen haben ("Wissenschaftliche*r Mitarbeiter*in" bei
    # jeder Universität). Eine Überschrift zählt nur, wenn es keinen Link mit ihrem Titel gibt.
    outcome: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    seen_links: set[tuple[str, str]] = set()
    for a in main.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue  # "#..." sind Sprungmarken innerhalb der Seite ("Auf dieser Seite")
        target = without_session(urljoin(links_from, href))
        if _is_no_ad(target, base_url):
            continue
        link_text = normalize_text(a.get_text(" ")) or normalize_text(a.get("title", ""))
        if target in forms and (not link_text or _is_label(link_text)):
            continue
        environment = _container_text(a)
        # Ganze Karte als Link (kolping.jobs): Der Titel ist ihre Überschrift, der Rest Kontext
        heading_text = _title_in_card(a)
        if len(heading_text) >= 6 and heading_text != link_text:
            environment, link_text = link_text, heading_text
        row_title, row_text = _row_title(a, link_text)
        if row_title:
            environment, link_text = row_text, row_title
        if not link_text or _is_label(link_text):
            beside, card_text = _card_heading(a)
            if len(beside) >= 6:
                environment, link_text = card_text, beside
        if not link_text or _is_label(link_text) or len(link_text) < 6:
            title = normalize_text(environment.replace(link_text, "")) if link_text else environment
            if not environment:
                title = _bold_title(a) or (_title_from_address(href) if ABOUT_A_JOB.search(link_text) else "")
            if not title:
                continue
        else:
            title = link_text
            # "<b>DaF Praktikum</b> an der Uni X <a>Zur Ausschreibung</a>" ist oben
            # abgedeckt. Hier: Linktext ist der Titel, die Umgebung ergänzt.
        title = title[:220]
        if (title.lower(), target) not in seen_links:
            seen_links.add((title.lower(), target))
            seen.add(title.lower())
            outcome.append((title, target, environment or title))

    for h in main.find_all(["h2", "h3", "h4"]):
        title = normalize_text(h.get_text(" "))
        if len(title) < 6:
            continue
        # Text nach der Überschrift bis zur nächsten Überschrift
        parts, link, over_list = [], "", False
        for neighbour in h.next_elements:
            if isinstance(neighbour, Tag) and neighbour.name in ("h2", "h3", "h4") and neighbour is not h:
                break
            if isinstance(neighbour, Tag) and neighbour.name == "table" and len(neighbour.find_all("th")) >= 3 and neighbour.find("a", href=True):
                over_list = True  # "Wissenschaftliche Mitarbeiter/-innen" über einer Tabelle mit Stellen (Uni Trier)
                break
            if isinstance(neighbour, Tag) and neighbour.name == "a" and neighbour.get("href") and not link:
                link = urljoin(links_from, neighbour["href"])
                link = "" if _is_no_ad(link, base_url) else link
            if isinstance(neighbour, str):
                parts.append(neighbour)
            if sum(len(t) for t in parts) > 600:
                break
        if over_list:
            continue
        context = normalize_text(" ".join(parts))
        url = link if link and link.lower().endswith(".pdf") else f"{base_url}#{_anchor(title)}"
        title = title[:220]
        if title.lower() not in seen:
            seen.add(title.lower())
            outcome.append((title, url, context))
    return tuple(outcome)


HEADING = re.compile(r"^(aktuelle\s+|offene\s+|unsere\s+|freie\s+)?(stellenangebote?|stellenausschreibung(?:en)?|stellenanzeigen?|"
                     r"ausschreibung(?:en)?|jobs|karriere)\b[^–-]{0,30}:?$", re.I)


# Hinter dem Titel im selben Link: Größe einer Datei, Angaben zur Stelle oder der Anfang des Anzeigentexts
FILE_SIZE = re.compile(r"\s*\(?(?:pdf,?\s*)?\d+(?:[.,]\d+)?\s?[KM]B\s*(?:/\s*PDF)?\)?\s*$", re.I)
TITLE_DETAILS = re.compile(r"[\s,;|–-]+(?:Bewerbungsfrist|Bewerbungsschluss|Bewertung|Eingruppierung|Entgeltgruppe|Arbeitszeit|Arbeitsbeginn|Einsatzort|"
                           r"Dienstort|bis\s+Datum)\s*:.*$")
AD_TEXT = re.compile(r"(\((?:[mwfdx]\s?/\s?){1,2}[mwfdx]\))\s+(?:Die|Der|Das|Als|Wir|Sie|Zur?|Für|Unsere?|Ihre?|In|Im|Bei)\s.*$")
LONG_TITLE = 100
# Was immer der Anfang des Anzeigentexts ist, die Vergütung in Klammern und der Name des Portals
AD_SECTION = re.compile(r"(?<=\S)\s+(?:(?:Ihre?|Deine?)\s+(?:Aufgaben?|Profil|Tätigkeit\w*)|Wir\s+(?:bieten|suchen|erwarten))\b.*$|"
                        r"\s*\((?:EG?|A|W|TV-?[LH]|BesGr\.?|Entgeltgruppe|Bes\.-?Gr\.?)\s?\d{1,2}[a-z]?\b.*$|"
                        r"[\s,]+EG?\s?\d{1,2}[a-z]?\s+TV-?[LH]\b(?=\s*(?:$|,?\s*(?:\d|(?:un)?befristet|Vollzeit|Teilzeit|ab\b|zum\b))).*$|"
                        r"\s+Vollzeit,\s+Teilzeit\s+möglich\b.*$|"
                        r"\s*\|\s*(?:Stellen|Karriere|Job)-?portal\b.*$")
# Kennziffern: "TUV2612-05" (Uni Köln), "[V000011594]" (RWTH), "(Kennziffer SG21)" (Uni Bremen), "26/D11" mit Tag und Rubrik
# dahinter (Uni Greifswald), "- 11/0440/2" (Stadt Salzgitter)
AD_NUMBER = re.compile(r"\s*\[V?\d{5,}\]\s*$|\s+[A-Z]{2,5}\d{4}-\d{1,3}\s*$|"
                       r"\s+\d{2}/[A-Z]{1,2}\d{2,3}(?=\s*$|\s+\d{1,2}\.\d{1,2}\.20\d\d).*$|\s+[-–]\s*\d{1,2}/\d{4}(?:/\d{1,4})?\s*$|"
                       r"\s*\((?:Kennziffer|Kennzahl|Kenn-?Nr\.?|Ref\.?(?:-?\s?Nr\.?)?)\s*:?\s?[^()]{2,25}\)\s*$", re.I)
# "Stellenanzeige:" oder eine Kennziffer davor: "41/13 - Koordinator:in" (Stadt Chemnitz), "248/2027 Wissenschaftliche" (Uni Magdeburg)
# "T546-2026 — Projektmitarbeiter:in" (TU Darmstadt, Uni Frankfurt)
# "Stellenausschreibung öffnen:" ist die Beschriftung des Links für Vorleseprogramme (HU Berlin)
AD_TITLE_PREFIX = re.compile(r"^(?:(?:stellenanzeige|stellenausschreibung|stellenangebot)(?:\s+öffnen)?\s*(?::\s*|\s(?=(?:Lehr|Dozent|Sprach|Honorar|Vertrags|Mitarbeit|"
                             r"Wissenschaftlich|Akademisch|Referent|Redakt|Volont|Projekt|Prakti|Leit)))|\d{2}(?:-\d{1,2})?/\d{1,4}\s+[-–]\s+|"
                             r"\d{1,4}/20\d\d\s+|[A-Z]{1,2}\d{1,4}-20\d\d\s+[—–-]\s+)(?=[^\W\d_])", re.I)
# Beginn oder Ende der Befristung, wenn dahinter noch mehr steht: "... - ab 01.04.2027 - Studentische Beschäftigte bei Institut für Anglistik"
TITLE_TAIL = re.compile(r"\s+[-–]\s+(?:ab|befristet\s+bis(?:\s+zum)?)\s+\d{1,2}\.\d{1,2}\.20\d\d\b.{5,}$")
LEADING_SIGN = re.compile(r"^[+•·»>–-]+\s+")
DESCRIPTION_OF = re.compile(r"^(?:unsere\s+)?stellenbeschreibung\s+(?:für\s+)?(?=(?-i:[A-ZÄÖÜ]))", re.I)  # "Unsere Stellenbeschreibung für Sprachlehrer" (Berlitz)


def clean_title(title: str) -> str:
    """Manche Seiten wiederholen den Titel im Linktext ("Bibliothekar*in (m/w/d) Bibliothekar*in (m/w/d) Universität ...").
    Dann bleibt nur der erste Titel. Ein Doppelpunkt am Ende (Überschrift vor einer Liste), eine Dateigröße, Kennziffern, das Wort
    "Stellenanzeige:" davor und der Anfang des Anzeigentexts fallen weg."""
    title = FILE_SIZE.sub("", title.rstrip().rstrip(":").rstrip())
    title = DESCRIPTION_OF.sub("", AD_TITLE_PREFIX.sub("", LEADING_SIGN.sub("", title)))
    for extra in (TITLE_TAIL, TITLE_DETAILS, AD_SECTION, AD_NUMBER):
        short = extra.sub("", title)
        title = short if len(short) >= 10 else title
    title = without_articles(title.rstrip(" -–|,;:"))
    title = AD_TEXT.sub(r"\1", title) if len(title) > LONG_TITLE else title
    words = title.split()
    for n in range(len(words) // 2, 1, -1):
        if words[:n] == words[n:2 * n]:
            return " ".join(words[:n])
    return title


# Überschriften, die zu einer Anzeige gehören und keine neue anfangen, auch wenn sie so groß sind wie deren Titel
AD_PART = re.compile(r"^\W*(?:ihre?|deine?|unser\w*|das|die|was|wir|wen|wer|darauf|warum|aufgaben\w*|tätigkeit\w*|profil|anforderung\w*|voraussetzung\w*|"
                     r"qualifikation\w*|benefits|über\s+uns|rahmenbedingungen|vergütung|arbeitszeit|bewerbung\w*)\b", re.I)
GENDERED = re.compile(r"\([mwfdx]\s?/", re.I)
SECTION_CHARS = 5000
NEXT_TITLE = 100  # so lang ist der Titel einer weiteren Stelle höchstens


HEADING_MARK = "\x02"  # steht vor dem Text einer Überschrift, solange der Text noch zerlegt wird
A_JOB = re.compile(r"\b(?:kursleit|dozent|lehrkr|lehrperson|trainer|mitarbeit|honorarkr|fachkr|sachbearbeit|prüfer|coach|lehrgang|leitung)\w*|\bgesucht\b", re.I)
ROLES = {"honora", "lehrkr", "lehrer", "lehrpe", "dozent", "dozier", "kursle", "traine", "mitarb", "fachkr", "gesuch", "freibe", "person", "qualif"}


def until_next_job(text: str, title: str) -> str:
    """Der Text bis zum Titel einer anderen Stelle: eine kurze Zeile mit "(m/w/d)" oder eine Überschrift, die eine Stelle nennt. Auf manchen
    Seiten ist er nur fett gedruckt (Deuko Hannover). Hat er mehr als die Rolle mit title gemeinsam, ist es dieselbe Stelle."""
    words = lambda s: {w[:6].lower() for w in re.findall(r"[^\W\d_]{5,}", s)}
    own = words(title) - ROLES or words(title)
    lines = []
    for line in text.split("\n"):
        heading, line = line.startswith(HEADING_MARK), line.replace(HEADING_MARK, "")
        another = len(line) <= NEXT_TITLE and GENDERED.search(line) or heading and A_JOB.search(line) and not AD_PART.match(line)
        if another and not line.startswith("•") and not own & words(line):
            break
        lines.append(line)
    return "\n".join(lines).rstrip()


def section_text(html: str, anchor: str) -> str:
    """Text einer Anzeige, die auf der Seite selbst steht: alles hinter ihrer Überschrift bis zur nächsten Anzeige. anchor ist der
    Teil der Adresse hinter dem "#", wie ihn candidates bildet."""
    soup = keep_content(BeautifulSoup(html, "lxml"))
    for name in DROP:
        for el in soup.find_all(name):
            el.decompose()
    levels = ["h1", "h2", "h3", "h4", "h5", "h6"]
    start = next((h for h in soup.find_all(levels) if _anchor(normalize_text(h.get_text(" "))) == anchor), None)
    if start is None:
        return ""
    start_title = start.get_text(" ")
    kept, length, inside = set(), 0, set(map(id, start.descendants))
    for el in start.next_elements:
        if isinstance(el, Tag) and el.name in levels and id(el) not in inside and el.name <= start.name:
            title = normalize_text(el.get_text(" "))
            if not AD_PART.match(title) or GENDERED.search(title):
                break
        if isinstance(el, str) and not isinstance(el, Comment) and id(el) not in inside:
            kept.add(id(el))
            length += len(el)
            if length > SECTION_CHARS:
                break
    for el in soup.find_all(string=True):  # alles andere fällt weg, die Zeilen und Listenpunkte der Seite bleiben
        if id(el) not in kept:
            el.extract()
    return until_next_job(block_text(soup), normalize_text(start_title))


def jobs_from_page(html: str, url: str, source: str, trusted: bool = False,
                      country: str = "", area: str = "") -> list[Job]:
    found = []
    for title, target, context in candidates(html, url):
        title, place = split_address(title)
        title, day = split_date(clean_title(title))
        found.append(Job(source=source, title=clean_title(title) if day else title, url=target, context=context, date_text=day,
                         country=country, preset_area=area, trusted=trusted, require_job_word=True, place=place))
    return found


# "Redakteur (m/w/d) Werderstraße 10, 69469 Weinheim", "Verwaltungshelfer (w/m/d) für unsere Sprachschule 44339 Dortmund Teilzeit"
ADDRESS_BEHIND = re.compile(
    r"^(?P<title>.{10,}?)[\s,|–-]+(?:[A-ZÄÖÜ][\wäöüß.-]*(?:str\.|straße|strasse|weg|platz|allee|gasse|ring|damm|ufer)\s+\d+\s?[a-z]?,?\s+)?"
    r"(?P<place>\d{5}\s+(?:(?:Bad|Sankt|St\.|Groß|Klein|Neu|Alt|Hohen|Markt|Schwäbisch)\s)?(?!Euro\b)[A-ZÄÖÜ][\wäöüß-]+"
    r"(?:\s(?:am|an\sder|im|in\sder|bei|ob\sder)\s[A-ZÄÖÜ][\wäöüß-]+)?)(?:[\s,].*)?$")


def split_address(title: str) -> tuple[str, str]:
    """Trennt eine Anschrift oder "PLZ Ort" hinter dem Titel ab. Gibt den Titel und den Ort (sonst leer) zurück."""
    m = ADDRESS_BEHIND.match(title)
    return (m["title"].strip(), m["place"]) if m else (title, "")


# Uni Graz und Salzburg: <a href="..."><td>Titel <span>Institut</span></td><td>Institut</td></a>. Ein Link darf keine Zellen
# enthalten, der Parser setzt sie deshalb dahinter und der Link ist leer. Als Blöcke bleiben sie darin.
LINKED_CELL = re.compile(r"(<a\b[^>]*>\s*)<td\b[^>]*>\s*([^<]+)", re.I)
TABLE_TAG = re.compile(r"<(/?)(?:table|thead|tbody|tr|td|th)\b", re.I)


def _cells_as_blocks(html: str) -> str:
    return TABLE_TAG.sub(r"<\1div", LINKED_CELL.sub(r"\1<h4>\2</h4><td>", html)) if LINKED_CELL.search(html) else html


def jobs_from_links(html: str, url: str, source: str, link_contains: str, trusted: bool = False,
                    country: str = "", area: str = "", link_selector: str = "") -> list[Job]:
    """Für Stellenbörsen mit festem Adressmuster: nur Links, deren Adresse link_contains enthält.
    Der Linktext ist der Titel, eingebettete Stilangaben werden vorher entfernt."""
    soup = _window_links(BeautifulSoup(_cells_as_blocks(html), "lxml"))
    for el in soup.find_all(["style", "script", "noscript", "svg"]):  # auch aus dem Kontext der Karten
        el.decompose()
    found, seen = [], set()
    links_from = _links_from(soup, url)
    # link_selector: nur diese Links (CSS), etwa die Titelspalte, wenn eine Zeile mehrere Links auf dieselbe Anzeige hat
    anchors = soup.select(link_selector) if link_selector else soup.find_all("a", href=True)
    for a in anchors:
        if not a.get("href") or link_contains not in a["href"]:
            continue
        text = normalize_text(a.get_text(" "))
        # Ganze Karten als Link: Der Titel steht im title-Attribut (jobs.ch) oder in einer Überschrift
        # innerhalb des Links (baito), der Rest ist Kontext
        heading = a.find(["h1", "h2", "h3", "h4"])
        label = normalize_text(a.get("title") or "")
        label = "" if TECHNICAL_NAME.match(label) or label.endswith(":") else label  # "Gehe zu:" (Uni Bayreuth)
        headline = normalize_text(heading.get_text(" ")) if heading else ""
        # Das Attribut nennt manchmal mehr als den Titel: "... - ab 01.04.2027 - Studentische Beschäftigte bei Institut für ..." (HU Berlin)
        if len(headline) >= 10 and AD_TITLE_PREFIX.sub("", label).startswith(headline):
            label = headline
        title = label or headline or END_NOTE.sub("", text)
        title = AD_NUMBER.sub("", FILE_NUMBER.sub("", without_articles(CARD_DETAILS.sub("", CARD_PREFIX.sub("", AD_TITLE_PREFIX.sub("", title))))))
        title = title_from_file_name(READ_MORE.sub("", title))  # telc: title="Mehr erfahren Redakteur Testentwicklung (m/w/d)"
        text = title if READ_MORE.sub("", text) == title else text  # Zoll: "Externer Link Mitarbeit Zollzahlstelle"
        title = GENDER_NOTE.sub(r"(\1)", title)
        # Jobware: 'Job "Titel" ansehen', Arbeitgeber und Ort stehen daneben in der Karte
        view = VIEW_LINK.match(title)
        if view:
            title = normalize_text(view.group(1))
        # Kachel mit leerem Link (Klett Gruppe): Titel aus der obersten Überschrift der Kachel
        card = _tile(a, link_contains) if not title else None
        place = ""
        if card is None and NO_TITLE.match(title):  # "Mehr lesen", "Link zur Stellenausschreibung"
            title = _title_beside(a, link_contains, text)
            text = title
        if card is not None:
            heads = card.find_all(["h1", "h2", "h3", "h4", "h5"])
            top = min(heads, key=lambda h: h.name)
            title = normalize_text(top.get_text(" "))
            # Eine weitere, kurze Überschrift ohne Ziffern und Geschlechtsangabe ist der Ort ("Stuttgart", "Madrid, Spanien")
            place = next((t for h in heads if h is not top and 2 <= len(t := normalize_text(h.get_text(" "))) <= 40
                          and not re.search(r"\d|\([mwfdx]/", t, re.I)), "")
        # Die Abfrage bleibt, wenn sie zum Muster gehört, etwa bei Foren ("read.php?6,123")
        target = without_session(urljoin(links_from, a["href"]))
        if "?" not in link_contains:
            target = target.split("?")[0]
        title, lead = split_date(title)
        if len(title) < 6 or target in seen or GENERIC_LINK.match(title):
            continue
        seen.add(target)
        # Der Linktext nennt nur dann mehr als den Titel, wenn neben Artikel und Kennziffer noch etwas bleibt
        context = text if title not in (text, AD_NUMBER.sub("", without_articles(text))) and not view else ""
        employer = date_text = ""
        if not context:
            # Tabellen- und Listenzeilen (Umantis), Karten (Jobware) und Kacheln (Klett): Ort und Art stehen
            # neben dem Link in derselben Zeile
            row = card if card is not None else a.find_parent(["tr", "li", "article"]) or a.find_parent(class_="matchElement") or a.find_parent("p")
            row_text = _until_next_job(row, a, link_contains, title) if row is not None else ""
            context = row_text if row_text != title and len(row_text) <= 600 else ""
            if context:
                employer = _employer_in(row, title)
                context = _card_text(context, title, text if view else "", employer)
            if row is not None:
                employer, place, context = _card_fields(row, employer, place, context)
            # Foren (Phorum, phpBB): Datum des letzten Beitrags in der Zeile, damit alte Themen herausfallen
            day = FORUM_DATE.search(row_text) if FORUM_LINK.search(link_contains) else None
            if day:
                date_text = f"20{day.group(3)}-{day.group(2)}-{day.group(1)}"
        date_text = date_text or lead
        if not place and re.search(r"\.(?:personio|onlyfy)\.", url) and text.startswith(title):
            m = PERSONIO_PLACE.match(text[len(title):].strip())
            place = m.group(1).strip() if m else ""
        # Das Forum Deutsch als Fremdsprache schneidet lange Titel ab: "Kursleitungen auf Honorarbasis gesucht ("
        found.append(Job(source=source, title=title[:200].rstrip(" -–|,;("), url=target, country=country, preset_area=area, trusted=trusted,
                         context=context[:600], place=place, employer=employer, date_text=date_text))
    return found


# Personio und onlyfy zeigen hinter dem Titel Ort und Vertragsart: "Stuttgart Teilzeit Freelancing", "Leiden | Teilzeit Details"
PERSONIO_PLACE = re.compile(r"^((?:[A-ZÄÖÜ][\wäöüß./()-]*|am|an|der|im|ob)(?:,?\s(?:[A-ZÄÖÜ][\wäöüß./()-]*|am|an|der|im|ob)){0,4}?)\s*[·,|]?\s*"
                            r"(?=Vollzeit|Teilzeit|Voll-|Freelanc|Festanstellung|Praktikum|Werkstudent|Aushilfe|Minijob|Permanent|Full|Part|Befristet)")
MONTHS = ("januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember")
LEADING_DATE = re.compile(rf"^(\d{{1,2}})\.\s?(?:(\d{{1,2}})\.\s?|({'|'.join(MONTHS)})\s)(20\d\d)\s*[|:–-]?\s+(?=\S)", re.I)
LEADING_DAY = re.compile(rf"^(\d{{1,2}})\.\s?({'|'.join(m[:3] for m in MONTHS)})(?:[a-zä]{{0,6}}\.?)\s+(?=[^\W\d_])", re.I)
FAR_AHEAD = 31  # ein Tag ohne Jahr, der weiter in der Zukunft läge, meint das letzte Jahr


def split_date(title: str, today: date | None = None) -> tuple[str, str]:
    """Trennt ein Datum vor dem Titel ab: "19.11.2026 Lehrkraft (m/w/d) in Radolfzell" (Kolping), "16. Dezember 2026 Teamassistenz"
    (Uni Bremen), "20. Nov. Lektor*in" (Leuphana). Gibt den Titel und das Datum (ISO, sonst leer) zurück."""
    lead = LEADING_DATE.match(title)
    if lead:
        month = int(lead[2]) if lead[2] else MONTHS.index(lead[3].lower()) + 1
        return title[lead.end():], f"{lead[4]}-{month:02d}-{int(lead[1]):02d}"
    short = LEADING_DAY.match(title)
    if not short:
        return title, ""
    today = today or date.today()
    month = next(i for i, name in enumerate(MONTHS, 1) if name.startswith(short[2].lower()))
    try:
        day = date(today.year, month, int(short[1]))
        day = day.replace(year=today.year - 1) if (day - today).days > FAR_AHEAD else day
    except ValueError:
        return title, ""
    return title[short.end():], day.isoformat()


# Themenlisten von Foren: "20.07.26 13:53" in der Zeile
FORUM_LINK = re.compile(r"read\.php|viewtopic\.php|showthread\.php")
FORUM_DATE = re.compile(r"\b(\d{2})\.(\d{2})\.(\d{2})\s+\d{1,2}:\d{2}\b")
# Link einer Karte, der den Titel in Anführungszeichen nennt: 'Job "Lehrkraft DaF (m/w/d)" ansehen' (Jobware)
VIEW_LINK = re.compile(r'^(?:job|stelle|stellenangebot|stellenanzeige)\s+["„“»«](.+)["“”«»]\s+(?:ansehen|anzeigen|öffnen)$', re.I)


# Name aus dem Redaktionssystem statt eines Titels: title="Interamt_Link_Title" (BAMF)
TECHNICAL_NAME = re.compile(r"^\w+_\w+$")
# Linktexte, die nichts über die Stelle sagen. Der Titel steht dann daneben.
NO_TITLE = re.compile(r"^(?:(?:hier\s+)?mehr(?:\s+(?:lesen|erfahren|infos?|informationen|dazu))?|lerne\s+mehr|weiter(?:lesen)?|details?|"
                      # auch "Weiter zur Stellenbeschreibung", "Hier geht's zur Stellenausschreibung"
                      r"(?:(?:link|weiter|hier(?:\s+geht\W?s)?)\s+)?zu[rm]?\s+"
                      r"(?:stellen-?\s?(?:ausschreibung|beschreibung|anzeige|angebot)|ausschreibung(?:stext)?|anzeige|stelle|job)|"
                      r"(?:vollständige\s+)?(?:stellen)?(?:ausschreibung|anzeige)(?:\s+(?:ansehen|lesen|öffnen))?|read\s+more|learn\s+more|"
                      # Polizei Baden-Württemberg "Details ansehen", ISD "Job ansehen"
                      r"(?:details?|jobs?|stelle|(?:stellen)?(?:angebot|anzeige))\s+(?:ansehen|anschauen|anzeigen|öffnen|lesen)|"
                      r"view\s+(?:job|details?|vacancy))"
                      r"\s*(?:\(pdf\S*\)|pdf)?\s*[»>→.…]*$", re.I)


def _title_beside(a, link_contains: str, link_text: str) -> str:
    """Titel zu einem Link, der nur "Mehr lesen" heißt: der kurze Text derselben Tabellen- oder Listenzeile, die
    Überschrift der Kachel oder die letzte Überschrift vor dem Link, sonst die Adresse."""
    def beside(el) -> str:
        return normalize_text(el.get_text(" ").replace(link_text, " ")).strip(" -–:|»>")
    def targets(el) -> set[str]:
        return {x["href"] for x in el.find_all("a", href=True) if link_contains in x["href"]}
    heads = ["h1", "h2", "h3", "h4", "h5"]
    row = a.find_parent(["tr", "li", "article"])
    if row is not None:
        head = row.find(heads) if len(targets(row)) <= 2 else None
        value = normalize_text(head.get_text(" ")) if head is not None else beside(row)
        if 6 <= len(value) <= 160 and not HEADING.search(value):
            return value
    el = a
    for _ in range(5):
        el = el.parent
        if el is None or el.name in ("body", "html", "main"):
            break
        if len(targets(el)) > 1:
            break
        head = el.find(heads) or el.find(_is_card_title)  # Kolping: <span class="ce-job-teaser-title">
        if head is not None and len(normalize_text(head.get_text(" "))) >= 6:
            return normalize_text(head.get_text(" "))
        if el.find_previous(heads) is None and len(beside(el)) >= 6:
            value = beside(el)
            return value if len(value) <= 160 else value[:160].rsplit(" ", 1)[0]
    # Überschrift vor dem Link, wenn dazwischen keine andere Stelle verlinkt ist
    head = a.find_previous(heads)
    if head is not None:
        first = head.find_next("a", href=lambda h: bool(h) and link_contains in h)
        value = normalize_text(head.get_text(" "))
        # "Aktuelle Stellenausschreibungen" steht über allen Stellen und ist kein Titel
        if first is not None and first["href"] == a["href"] and len(value) >= 6 and not HEADING.search(value):
            return value
    return _title_from_address(a["href"], link_contains)


ABOUT_A_JOB = re.compile(r"stelle|job|ausschreibung|anzeige|vacanc", re.I)


def _title_from_address(address: str, link_contains: str = "") -> str:
    """Aus "/stellen/aktuelle/wiss-volontaer-m/w/d-kennziffer-26-39/" wird "Wiss Volontär (m/w/d) Kennziffer 26 39"."""
    address = re.sub(r"(?<=-)m/w/d(?![^-/])", "m-w-d", address.split("?")[0])
    slug = address.partition(link_contains)[2].strip("/").replace("/", "-") if link_contains else ""
    if len(slug) < 6:
        slug = address.rstrip("/").rsplit("/", 1)[-1]
    words = re.sub(r"^(?:stellen)?(?:ausschreibung|anzeige|angebot)-|(?<=\w-m-w-d)-\d$|\.html?$", "", slug)
    words = re.sub(r"-m-w-d(?=-|$)", " (m/w/d)", words).replace("-", " ").strip()
    # Umlaute zurück, damit die Filter die Wörter erkennen: "fuer", "volontaer", aber nicht "neue" und "aktuelle"
    words = re.sub(r"(?<![aeq])ue(?!ll)", "ü", words.replace("ae", "ä").replace("oe", "ö"))
    return " ".join(w[:1].upper() + w[1:] if len(w) > 3 else w for w in words.split())


def _tile(a, link_contains: str, levels: int = 4):
    """Nächste Kachel um einen Link ohne Text: das erste Elternelement mit einer Überschrift und nur diesem einen Stellenlink."""
    el = a
    for _ in range(levels):
        el = el.parent
        if el is None or el.name in ("body", "html"):
            return None
        if el.find(["h1", "h2", "h3", "h4", "h5"]):
            links = [x for x in el.find_all("a", href=True) if link_contains in x["href"]]
            return el if len(links) == 1 else None
    return None


def jobs_from_addresses(html: str, url: str, source: str, link_contains: str, country: str = "", area: str = "") -> list[Job]:
    """Für Listen, die ihre Einträge nicht verlinken, sondern per Skript öffnen (MeesterBaan, 23.12.2026): alle Adressen der Form
    link_contains/Nummer/Name, die irgendwo im Quelltext stehen. Der Name ist der Titel ("docent-duits-2e-graads")."""
    from urllib.parse import urljoin
    found: dict[str, Job] = {}
    for path in re.findall(rf"((?:https?://[\w.-]+)?{re.escape(link_contains)}\d+/[a-z0-9-]+)", html.replace("\\/", "/")):
        name = re.sub(r"\s+\d+\s+fte\b.*$", "", " ".join(path.rsplit("/", 1)[1].replace("-", " ").split()))
        name = re.sub(r"\b(?:duits|engels|frans|spaans|nederlands)\b", lambda m: m[0].capitalize(), name)  # Sprachen groß
        target = urljoin(url, path)
        if len(name) >= 6 and target not in found:
            found[target] = Job(source=source, title=name[0].upper() + name[1:], url=target, country=country, preset_area=area)
    return list(found.values())


def title_from_file_name(title: str) -> str:
    """"TR_Deutsch-als-Fremdsprache" -> "Trainer/in Deutsch als Fremdsprache" (BFI Tirol). Titel mit Leerzeichen bleiben, wie sie sind."""
    if "_" not in title or " " in title:
        return title
    words = re.sub(r"-als-", " als ", title.replace("_", " "))
    words = re.sub(r"deutsch\s?als\s?frem\w{0,3}sprache", "Deutsch als Fremdsprache", words, flags=re.I)  # auch "DeutschalsFremsprache"
    return re.sub(r"^TR(?= )", "Trainer/in", re.sub(r"(?<=\w)\(", " (", words))


def without_articles(title: str) -> str:
    """Behörden suchen "eine Volljuristin bzw. einen Volljuristen", als Titel reicht "Volljuristin bzw. Volljuristen"."""
    short = ARTICLE.sub("", title)
    return SECOND_ARTICLE.sub(r"\1", short) if short != title else title


def _until_next_job(row, a, link_contains: str, title: str) -> str:
    """Text einer Zeile bis zur nächsten Stelle. Bei Börsenblatt medien.jobs steckt jede folgende Stelle im HTML in der Zeile
    der vorigen, ihr Text gehört nicht dazu."""
    text = normalize_text(row.get_text(" "))
    start = max(0, text.find(title))
    for other in row.find_all("a", href=True):
        if link_contains not in other["href"] or other["href"].split("?")[0] == a["href"].split("?")[0]:
            continue
        name = normalize_text(other.get_text(" "))
        end = text.find(name, start + len(title)) if len(name) >= 12 else -1
        if end > 0:
            return text[:end].strip()
    return text


def _card_fields(row, employer: str, place: str, context: str) -> tuple[str, str, str]:
    """Karten mit eigenen Feldern (Glassdoor, softgarden): Arbeitgeber, Ort, Gehalt und Kurzbeschreibung. Steht unter dem Titel
    "Arbeitgeber | Ort" (service.bund.de), werden beide getrennt."""
    def field(css: str) -> str:
        el = row.select_one(css)
        return normalize_text(el.get_text(" ")) if el is not None else ""
    employer = employer or field('[class*="EmployerName"], .job-teaser__location li:last-child')  # Glassdoor, Hueber
    place = place or field('[data-test="emp-location"], .location-view-item').strip(" ,;")
    snippet = field('[data-test="descSnippet"]')
    if snippet:
        snippet = re.sub(r"[…\s]*&hellip;|…", " ", snippet)
        context = normalize_text(" ".join(x for x in (snippet, field('[data-test="detailSalary"]')) if x))
    if " | " in employer:
        name, where = employer.rsplit(" | ", 1)
        if not place and 2 <= len(where.strip()) <= 40 and not re.search(r"\d", where):
            employer, place = name.strip(), where.strip()
    return employer, place, context


def _employer_in(row, title: str) -> str:
    """Arbeitgeber einer Karte: der Block direkt nach der Überschrift mit dem Titel (Klett: <p>, Jobware: nächster div)."""
    el = next((h for h in row.find_all(["h1", "h2", "h3", "h4", "h5"]) if normalize_text(h.get_text(" ")) == title), None)
    for _ in range(2):
        if el is None:
            return ""
        nxt = el.find_next_sibling()
        if nxt is not None:
            value = normalize_text(nxt.get_text(" "))
            plausible = (3 <= len(value) <= 90 and not CARD_LABEL.match(value)
                         and not re.search(r"\([mwfdx]/|\d{1,2}\.\d{1,2}\.\d{2,4}|\((?:DE|AT|CH)\)", value, re.I))
            return value if plausible else ""
        el = el.parent
    return ""


# Beschriftete Angaben unter dem Titel ("Beginn: variabel" bei Hueber) sind kein Arbeitgeber
CARD_LABEL = re.compile(r"^(?:beginn|start|datum|frist|bewerbungsfrist|ort|arbeitsort|einsatzort|eintritt\w*|arbeitsbeginn|"
                        r"vertragsart|umfang|befristung|erstellt|kategorie)\s*:", re.I)
# Bedienelemente und Hinweise auf Karten ("Gehalt anzeigen", "Neu" vor dem Arbeitgeber bei Jobware)
CARD_BUTTONS = re.compile(r"\b(?:gehalt\s+anzeigen|merken|job\s+speichern)\b", re.I)
# Dieselbe Zeile zweimal hintereinander (Jobware zeigt Ort und Datum für Handy und Desktop)
REPEATED = re.compile(r"(\S.{10,}?)(?:\s+\1)+(?=\s|$)")


def _card_text(context: str, title: str, link_text: str = "", employer: str = "") -> str:
    """Kurztext einer Karte ohne den Titel, den Linktext und den Arbeitgeber (der steht im eigenen Feld). Den
    Logo-Ersatz am Anfang ("B" vor "BilSE ..."), Knöpfe und doppelte Zeilen lässt er weg."""
    for part in (link_text, title):
        if part:
            context = context.replace(part, " ")
    context = normalize_text(context)
    if employer and len(context) > 2 and context[1] == " " and context[0] == employer[0]:
        context = context[2:]
    context = re.sub(r"^neu\s+", "", context, flags=re.I)
    if employer and context.startswith(employer):
        context = context[len(employer):].lstrip(" ,|–-")
    return normalize_text(REPEATED.sub(r"\1", normalize_text(CARD_BUTTONS.sub(" ", context))))


# Links ohne Titel daneben: "Jetzt bewerben", "Zur Bewerbung", "Details" (stellenanzeigen.de),
# "Letzter Beitrag" (Forum Deutsch als Fremdsprache, Link auf den letzten Beitrag eines Themas)
GENERIC_LINK = re.compile(r"^(?:jetzt\s+|direkt\s+)?(?:bewerben|zur\s+bewerbung|details?|mehr\s+infos?|apply(?:\s+now)?|"
                          r"letzte[rn]?\s+beitrag|neueste[rn]?\s+beitrag|last\s+post)\s*[!.]?$", re.I)
# Linkbeschriftung vor dem Titel einer Karte
READ_MORE = re.compile(r"^(?:öffnen\s+der\s+stellenanzeige\s+für|externer\s+link|mehr\s+erfahren|weiterlesen|read\s+more|learn\s+more|zur\s+stelle|zum\s+job)\s*[:–-]?\s+", re.I)
# Datumszeilen am Ende eines Linktexts, etwa beim Börsenverein ("..., Hildesheim Eingestellt am: 11.12.2026")
END_NOTE = re.compile(r"\s*(?:eingestellt\s+am|veröffentlicht\s+am|online\s+seit):?\s*[\d.]+\s*$", re.I)
# Verfassungsschutz: "Dozent/-in (m/w/d (männlich/weiblich/divers))"
GENDER_NOTE = re.compile(r"\(([mwd]/[mwd]/[mwd])\s*\(\s*(?:männlich|weiblich|divers)[^()]{0,30}\)\s*\)", re.I)
# Karten, in denen auf den Titel Angaben zur Stelle folgen (BKA: "Stellenangebot: … Arbeitsbeginn: … Ort Bewerbungsfrist: …")
# oder die Rubrik vor dem Datum steht (ZAS: "Aktuell 06.10.2026 Position in ...")
# oder der Arbeitgeber sich nennt ("Der Südwestrundfunk sucht dich als Redakteur")
# oder nur das Wort davorsteht (Verfassungsschutz: "Stellenangebot Dozent/-in")
CARD_PREFIX = re.compile(r"^(?:(?:stellenangebot|stellenausschreibung)(?:\s*:\s*|\s+(?=(?-i:[A-ZÄÖÜ])))|aktuell\s+(?=\d{1,2}\.)|(?:der|die|das)\s+[^.:]{3,40}?\s+sucht\s+(?:dich|sie)\s+als\s+)", re.I)
# BAMF: "mehrere Entscheiderinnen bzw. Entscheider (w/m/d) Stuttgart-Weilimdorf BAMF-2026-311". Der Artikel zählt nur
# kleingeschrieben, "Eine Welt" bleibt stehen.
ARTICLE = re.compile(r"^(?:eine\s+)?Stelle\s+als\s+|^(?:mehrere|einen?|ein)\s+(?=[A-ZÄÖÜ])")  # "eine Stelle als wissenschaftliche/r …" (IDS)
SECOND_ARTICLE = re.compile(r"(?<=\w)(\s*/\s*|\s+(?:bzw\.|oder)\s+)(?:einen?|ein)\s+(?=[A-ZÄÖÜ])")
FILE_NUMBER = re.compile(r"[\s,]+[A-ZÄÖÜ]{2,6}-20\d\d-\d{1,5}$")
CARD_DETAILS = re.compile(r"\s*(?:arbeitsbeginn|bewerbungsfrist|einsatzort|dienstort)\s*:.*$", re.I)


def is_feed(text: str) -> bool:
    head = text.lstrip()[:400].lower()
    return head.startswith("<?xml") and ("<rss" in head or "<feed" in head) or head.startswith(("<rss", "<feed"))


# Kultur Management Network stellt die Art der Stelle voran: "Anstellung - Teamassistenz (m/w/d)"
BOARD_PREFIX = re.compile(r"^(?:anstellung|praktikum|kurzzeit|ausbildung|volontariat|freie\s+mitarbeit|ehrenamt)\s+-\s+(?=\S)", re.I)
PERSON = re.compile(r"^(?:(?:Prof|Dr|PD|Apl|Jun)\.?[ -]?)*[A-ZÄÖÜ][a-zäöüßéèáóíç]+(?:[ -][A-ZÄÖÜ][a-zäöüßéèáóíç]+){1,2}$")
INSTITUTION_WORD = re.compile(r"universi|hochschule|institut|akademie|academy|verlag|stiftung|zentrum|allian|museum|amt\b|stadt|schule|school|"
                              r"college|verband|verein|redaktion|bibliothek|theater|group|gruppe|gesellschaft|ministerium|agentur|kolleg", re.I)


# FU Berlin: Der Feed nennt als Titel nur die Kennung ("GW-LN-CHIC-2026_D"), die Stelle steht am Anfang des Texts. Manche
# Kennungen sind lesbar ("PG-Lehrkraft Ältere deutsche Literatur und Sprache - WM_06_2026"), dort fällt nur der Code weg.
CODE_TITLE = re.compile(r"^(?=\S*\d)[A-Z]{2,4}-\S+$")
CODE_AROUND = re.compile(r"^(?:PG|GW)-(?=[A-ZÄÖÜ][a-zäöü]{3})|\s+-\s+[A-Z]{2,4}_\d{2}_20\d\d$")
CONDITIONS = re.compile(r"\s*(?:\b(?:mit\s+)?\d{2}\s?%|\b(?:mit\s+)?(?:Voll|Teil)zeitbeschäftigung|\b(?:un)?befristet\b|\bEntgeltgruppe\b|\bKennung\b).*$", re.S)


def _named_title(title: str, context: str) -> str:
    if not CODE_TITLE.match(title):
        return CODE_AROUND.sub("", title)
    head = CONDITIONS.sub("", context).strip(" ,;:-–")
    return head[:200] if len(head) >= 6 else title


def jobs_from_feed(text: str, source: str, trusted: bool = False, country: str = "", area: str = "") -> list[Job]:
    """RSS- und Atom-Feeds: jeder Eintrag eine Stelle, die Beschreibung wird Kontext."""
    soup = BeautifulSoup(text, "xml")
    found = []
    for item in soup.find_all(["item", "entry"]):
        title = normalize_text(item.find("title").get_text(" ")) if item.find("title") else ""
        link_el = item.find("link")
        link = ""
        if link_el is not None:
            link = (link_el.get("href") or link_el.get_text() or "").strip()
        body = item.find(["description", "content", "summary"])
        context = normalize_text(BeautifulSoup(body.get_text(), "lxml").get_text(" ")) if body else ""
        title = _named_title(BOARD_PREFIX.sub("", title), context)
        if len(title) < 6 or not link:
            continue
        # Atom: Arbeitgeber in author/name (Jobportal der Berlin University Alliance), Datum in updated oder published
        author = item.find("author")
        name = author.find("name") if author is not None else None
        employer = normalize_text(name.get_text(" ")) if name is not None else ""
        if PERSON.match(employer) and not INSTITUTION_WORD.search(employer):
            employer = ""  # Ansprechperson (romanistik.de), nicht der Arbeitgeber
        day = item.find(["published", "updated", "pubDate"])
        found.append(Job(source=source, title=title[:220], url=link, context=context[:1500] or title, employer=employer,
                         date_text=feed_day(day.get_text() if day is not None else ""), country=country, preset_area=area,
                         trusted=trusted))
    return found


def feed_day(text: str) -> str:
    """Tag eines Eintrags als ISO-Datum: Atom schreibt "2026-12-21T10:00:00Z", RSS "Mon, 21 Dec 2026 10:00:00 +0000"."""
    iso = re.match(r"\s*(\d{4}-\d{2}-\d{2})", text)
    if iso:
        return iso[1]
    try:
        return parsedate_to_datetime(text.strip()).date().isoformat()
    except (TypeError, ValueError):
        return ""


# Behördenkürzel und Nummer am Ende einer Adresse aus der Sitemap: "-NFI-2026-5959", "-DJI2639-2070-9742"
SLUG_TAIL = re.compile(r"-([A-Z][A-Z0-9]{1,9})-(\d{4})-(\d{3,6})$")
# Häufige Kürzel bei Werken voor Nederland (aus der Sitemap vom 18.12.2026)
AGENCY_NAMES = {"DEF": "Ministerie van Defensie", "KL": "Koninklijke Landmacht", "KM": "Koninklijke Marine",
                "KLU": "Koninklijke Luchtmacht", "KMAR": "Koninklijke Marechaussee", "BD": "Belastingdienst",
                "DJI": "Dienst Justitiële Inrichtingen", "NFI": "Nederlands Forensisch Instituut",
                "IND": "Immigratie- en Naturalisatiedienst", "OM": "Openbaar Ministerie", "RO": "Rechtspraak",
                "RVO": "Rijksdienst voor Ondernemend Nederland", "RVB": "Rijksvastgoedbedrijf", "RWS": "Rijkswaterstaat",
                "RIVM": "RIVM", "NVWA": "NVWA", "BZ": "Ministerie van Buitenlandse Zaken",
                "BZK": "Ministerie van Binnenlandse Zaken", "JUS": "Ministerie van Justitie en Veiligheid",
                "JUSB": "Ministerie van Justitie en Veiligheid", "OCW": "Ministerie van OCW", "SZW": "Ministerie van SZW",
                "DUO": "DUO", "AIVD": "AIVD", "MIVD": "MIVD", "NCSC": "NCSC", "CJIB": "CJIB", "KVK": "KVK",
                "RVDK": "Raad voor de Kinderbescherming"}


def jobs_from_sitemap(xml: str, source: str, link_contains: str, country: str = "", area: str = "") -> list[Job]:
    """Für Börsen, deren Liste per JavaScript lädt, die aber eine Sitemap aller Stellen anbieten (Werken voor Nederland).
    Der Titel kommt aus der Adresse, das Datum aus lastmod. Den Anzeigentext liest später details.py."""
    found = []
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
        if not loc or link_contains not in loc.group(1):
            continue
        url = loc.group(1)
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        tail = SLUG_TAIL.search(slug)
        code = re.sub(r"\d+$", "", tail.group(1)) if tail else ""
        employer = AGENCY_NAMES.get(code, code)
        words = (slug[:tail.start()] if tail else slug).replace("-", " ").strip()
        if len(words) < 6:
            continue
        day = re.search(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})", block)
        found.append(Job(source=source, title=words[:1].upper() + words[1:], url=url, employer=employer, country=country,
                         preset_area=area, date_text=day.group(1) if day else ""))
    return found


# Eine Karte in den Daten einer Next.js-Seite: "href":"/vacatures/docent-duits","aria-label":"Docent Duits, Hogeschool Rotterdam"
CARD_DATA = re.compile(r'"href":"(?P<path>[^"]+)","aria-label":"(?P<title>[^"]+), (?P<employer>[^",]+)"')
CARD_DATA_PLACE = re.compile(r'"aria-label":"(?:Locatie|Ort|Location|Lieu): ([^",]+)')


def jobs_from_card_data(html: str, url: str, source: str, link_contains: str, country: str = "", area: str = "") -> list[Job]:
    """Für Portale, deren Stellenkarten nur in den Daten stehen, aus denen der Browser die Seite baut (Werken bij hogescholen)."""
    data = "".join(re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)).replace('\\n', "\n").replace('\\"', '"')
    data = re.sub(r"\s*\n\s*", "", data)
    cards = [m for m in CARD_DATA.finditer(data) if link_contains in m["path"]]
    found = []
    for card, end in zip(cards, [m.start() for m in cards[1:]] + [len(data)]):
        place = CARD_DATA_PLACE.search(data, card.end(), end)
        found.append(Job(source=source, title=card["title"][:200], url=urljoin(url, card["path"]), employer=card["employer"], country=country,
                         place=place.group(1) if place else "", preset_area=area))
    return found


ADS_PER_RUN = 40


def ad_title(html: str) -> str:
    """Titel einer Anzeigenseite: aus den schema.org-Daten, sonst die Überschrift, sonst der Seitentitel."""
    from ..details import job_posting
    soup = BeautifulSoup(html, "lxml")
    posting = (job_posting(soup) or {}).get("title")
    if isinstance(posting, str) and posting.strip():
        return normalize_text(posting)
    heading = soup.find("h1") or soup.title
    return normalize_text(heading.get_text(" ")) if heading else ""


def jobs_from_ads(net: Net, xml: str, source: str, link_contains: str, state: dict, country: str = "", area: str = "") -> list[Job]:
    """Sitemap, deren Adressen keinen Titel enthalten (b-ite: /jobposting/<Prüfsumme>). Der Titel kommt aus der Anzeige, einmal
    je Anzeige, danach aus dem Merkzettel. Höchstens ADS_PER_RUN neue Anzeigen je Lauf, der Rest kommt im nächsten."""
    days = {}
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc, day = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block), re.search(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})", block)
        if loc and link_contains in loc[1]:
            days[loc[1]] = day[1] if day else ""
    store = state.setdefault("ad_titles", {})
    known = store[source] = {url: title for url, title in store.get(source, {}).items() if url in days}
    for url in [u for u in days if u not in known][:ADS_PER_RUN]:
        try:
            known[url] = ad_title(net.text(url))
        except Blocked:
            raise
        except requests.HTTPError as error:  # abgelaufen (HTTP 410), steht noch in der Sitemap
            log.info("%s: Anzeige %s nicht lesbar: %s", source, url, error)
    return [Job(source=source, title=title[:200], url=url, country=country, preset_area=area, date_text=days[url])
            for url, title in known.items() if len(title) >= 6]


INTERAMT_AD = "https://interamt.de/koop/app/stelle?id="
INTERAMT_CELL = 'data-field="StellenangebotId"'


def jobs_from_interamt(html: str, source: str, country: str = "", area: str = "") -> list[Job]:
    """Trefferliste von interamt.de für eine Behörde (?partner=Nummer). Die Links der Tabelle gelten nur für die laufende Sitzung,
    die feste Adresse der Anzeige steckt in ihrer Nummer."""
    found = []
    for row in BeautifulSoup(html, "lxml").find_all("tr"):
        cell = {td["data-field"]: normalize_text(td.get_text(" ")) for td in row.find_all("td", attrs={"data-field": True})}
        number, title = re.search(r"\d+", cell.get("StellenangebotId", "")), cell.get("Stellenbezeichnung", "")
        if not number or not title:
            continue
        until = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", cell.get("Bewerbungsfrist", ""))
        found.append(Job(source=source, title=without_articles(title), url=INTERAMT_AD + number[0], employer=cell.get("Behoerde", ""),
                         place=re.sub(r"\b\d{5}\s+", "", cell.get("PLZOrte", "")), country=country, preset_area=area,
                         date_text=cell.get("Von", ""), context=cell.get("TarifEbeneDisplayString") or cell.get("BesoldungGruppeDisplayString", ""),
                         deadline="-".join(reversed(until.groups())) if until else ""))
    return found


def page_text_hash(html: str) -> str:
    soup = keep_content(BeautifulSoup(html, "lxml"))
    for name in DROP:
        for el in soup.find_all(name):
            el.decompose()
    main = soup.find("main") or soup.body or soup
    return hashlib.sha1(normalize_text(main.get_text(" ")).encode()).hexdigest()


def fill_from_source(s: Job, entry_cfg: dict) -> None:
    """Arbeitgeber und Ort, die für alle Stellen einer Quelle gelten (Karriereseite eines Arbeitgebers, einer Stadt).
    context: Fach aller Stellen, wenn die Titel keines nennen (ZAS: Sprachwissenschaft).
    employers: Arbeitgeber je nach Adresse der Anzeige (Polizei: lka.polizei-bw.de ist das Landeskriminalamt).
    place_unless: Stellen mit diesem Wort im Titel sind woanders, ihr Land steht im Titel (telc: Marokko)."""
    by_address = next((name for part, name in (entry_cfg.get("employers") or {}).items() if part in s.url), "")
    s.employer = by_address or entry_cfg.get("employer") or s.employer
    s.context = " ".join(x for x in (s.context, entry_cfg.get("context", "")) if x)
    if s.place or not entry_cfg.get("place"):
        return
    if entry_cfg.get("place_unless") and re.search(entry_cfg["place_unless"], s.title, re.I):
        s.country = s.country or CODE_TO_NAME.get(code_from_text(s.title), "")
    else:
        s.place = entry_cfg["place"]


# Gesines Jobtipps: "Deutsche Chorjugend: Projektmanager:in für Singaktionen (m/w/d), 10.1."
EMPLOYER_TITLE = re.compile(r"^(?P<employer>[^:]{2,120}):\s+(?P<title>.+?)(?:,\s*(?:ohne\s+(?:bewerbungs)?frist|no\s+deadline|(?:frist:?\s*)?"
                            r"(?P<day>\d{1,2})\.\s?(?P<month>\d{1,2})\.\s?(?P<year>20\d\d)?))?$", re.I)


# FaDaF: "Universität Bielefeld sucht sofort eine Lehrkraft (m/w/d) für ... (45% E13 TV-L), Bewerbungsfrist: 07.01.2027"
SEEKING_TITLE = re.compile(
    r"^(?:(?:Die|Das|Der)\s+)?(?P<employer>.{4,120}?)\s+sucht\s+(?:(?:ab\s+sofort|sofort|(?:ab|zum|im)\s+(?:\d{1,2}\.\s?\d{1,2}\.\s?20\d\d|"
    r"[A-ZÄÖÜ][a-zäöü]+(?:\s+20\d\d)?))\s+)?(?:eine(?:\*n|:n|n|r)?\s+|ein\s+|mehrere\s+)?(?P<title>.{6,}?)"
    r"(?:,?\s*Bewerbungs(?:frist|schluss):?\s*(?P<deadline>\d{1,2}\.\s?\d{1,2}\.\s?(?:20)?\d\d))?[\s,;.]*$")


def split_employer_title(s: Job, today: date) -> None:
    """Trennt "Arbeitgeber: Titel, Frist" und "Arbeitgeber sucht Titel, Bewerbungsfrist". Eine Frist ohne Jahr meint den nächsten
    solchen Tag."""
    seeking = SEEKING_TITLE.match(s.title)
    if seeking:
        s.employer, s.title = s.employer or seeking["employer"].strip(), seeking["title"].strip(" ,;")
        s.title = s.title[:1].upper() + s.title[1:]
        found = parse_date(seeking["deadline"] or "")
        s.deadline = s.deadline or (found.isoformat() if found else "")
        return
    m = EMPLOYER_TITLE.match(s.title)
    if not m:
        return
    s.employer, s.title = s.employer or m["employer"].strip(), m["title"].strip()
    if m["day"]:
        try:
            day = date(int(m["year"] or today.year), int(m["month"]), int(m["day"]))
            if not m["year"] and (today - day).days > 60:
                day = day.replace(year=day.year + 1)
            s.deadline = s.deadline or day.isoformat()
        except ValueError:
            pass


MAX_PAGES = 15  # so viele Seiten einer Liste liest das Tool, wenn der Eintrag nichts anderes sagt (bis 30.12.2026: 5, das schnitt lange Listen ab)
PAGE_NUMBER = re.compile(r"^(?:(?:zur?\s+)?(?:seite|page|pagina)\s+)?(\d{1,2})$", re.I)


# Portale, die unter ihren Listen nur Knöpfe haben, aber ?page=2 verstehen (geprüft am 28.12.2026)
BUTTON_PAGES = {".onlyfy.jobs": 8, "www.jobware.de": 5, "www.werkenbijhogescholen.nl": 6}


def next_pages(html: str, url: str, number: int) -> list[str]:
    """Adressen der Seiten mit dieser Nummer, auf die eine Liste verweist: "2", "Seite 2" oder rel="next". Stehen mehrere Listen auf
    einer Seite (HU Berlin), sind es mehrere. Es zählen nur Adressen derselben Seite, denn auch Kalender und Fußnoten sind Zahlen."""
    here = urlsplit(url)
    folder = re.sub(r"(?:index)?\.\w{3,5}$|/$", "", here.path)
    soup = BeautifulSoup(html, "lxml")
    numbered = [a for a in soup.select("a[href]") if (m := PAGE_NUMBER.match(
        normalize_text(a.get_text(" ")) or normalize_text(a.get("aria-label") or a.get("title") or ""))) and int(m[1]) == number]
    found = []
    for link in numbered or soup.select('link[rel~="next"][href], a[rel~="next"][href]'):
        target = urljoin(_links_from(soup, url), link["href"].strip()).split("#")[0]
        there = urlsplit(target)
        if there.netloc == here.netloc and there.path.startswith(folder) and target != url and target not in found:
            found.append(target)
    return found


def all_pages(net: Net, html: str, entry_cfg: dict, read) -> list[Job]:
    """Die Stellen einer Liste und ihrer Folgeseiten, bis eine nichts Neues bringt.

    Die Folgeseiten nennt die Liste selbst (next_pages). Tut sie das nicht, stehen sie im Eintrag: more_pages sagt, wie viele Seiten es
    höchstens sind (1: nur die erste), page_param, page_start und page_step, wie sie heißen (?page=2, ?start=20). max_pages erlaubt
    mehr als MAX_PAGES Seiten, ohne die Adressen zu nennen. Listen, die ein Skript lädt, hat Chrome schon durchgeblättert (fetch)."""
    url = entry_cfg["url"]
    found = read(html, url)
    if entry_cfg.get("javascript"):
        return found
    urls = {s.url for s in found}
    named, start = "more_pages" in entry_cfg, int(entry_cfg.get("page_start", 1))  # BKA zählt ab 1, die erste Folgeseite ist ?page=2
    param, step = entry_cfg.get("page_param", "page"), int(entry_cfg.get("page_step", 1))
    buttons = next((n for host, n in BUTTON_PAGES.items() if urlsplit(url).netloc.endswith(host)), 0)
    limit, last = int(entry_cfg.get("more_pages") or entry_cfg.get("max_pages") or buttons or MAX_PAGES), [html]
    for i in range(limit - 1):
        if named or buttons:
            following = [f"{url}{'&' if '?' in url else '?'}{param}={(start + i) * step if named else i + 2}"]
        else:
            following = list(dict.fromkeys(p for page in last for p in next_pages(page, url, i + 2)))
        if not named:  # die Seiten in den Listen sind geprüft, diese hier nicht
            following = [p for p in following if net.allowed(p)]
        last = []
        for page in following:
            try:
                page_html = net.text(page)
            except requests.RequestException as error:
                if not named or is_gone(error):  # hinter der letzten Seite (Stadt Stuttgart)
                    log.info("%s: Folgeseite %s nicht gelesen: %s", entry_cfg.get("name"), page, error)
                    continue
                raise
            more = [s for s in read(page_html, page) if s.url not in urls]
            if more:
                last.append(page_html)
                urls |= {s.url for s in more}
                found += more
        if not last:
            break
    else:
        if limit > 1 and (named or buttons or any(next_pages(page, url, limit + 1) for page in last)):
            log.info("%s: Die Liste geht nach %d Seiten weiter", entry_cfg.get("name"), limit)
    return found


def fetch(net: Net, entry_cfg: dict) -> str:
    """HTML der Seite eines Eintrags.

    javascript: Die Seite lädt ihre Stellen erst im Browser. Ohne Chrome wäre sie leer und sähe aus wie eine Liste ohne Stellen. Ihre
    Folgeseiten haben meist keine eigene Adresse, deshalb blättert Chrome gleich weiter (turns).
    bite: Listen des Bewerbungsportals b-ite, wenn die Seite sie nicht selbst im HTML nennt (LMU). Die Seite braucht es dann nicht."""
    if entry_cfg.get("bite"):
        return ""
    if entry_cfg.get("javascript") and not net.uses_browser(entry_cfg["url"]):
        raise requests.RequestException("Die Liste erscheint erst in einem Browser, hier fehlt Chrome")
    turns = {"turns": int(entry_cfg.get("more_pages") or entry_cfg.get("max_pages") or MAX_PAGES) - 1} if entry_cfg.get("javascript") else {}
    return net.text(entry_cfg["url"], **turns)


def watch(net: Net, entry_cfg: dict, state: dict, today: date | None = None) -> list[Job]:
    """Eine Seite aus der Konfiguration lesen.

    modus "eintraege" (Standard): einzelne Stellen aus der Seite holen.
    modus "aenderung": nur melden, wenn sich der Text der Seite geändert hat,
    etwa bei Programmseiten, die einmal im Jahr eine Ausschreibung bekommen.
    """
    return jobs_in(net, fetch(net, entry_cfg), entry_cfg, state, today)


def jobs_in(net: Net, html: str, entry_cfg: dict, state: dict, today: date | None = None) -> list[Job]:
    """Die Stellen einer schon abgerufenen Seite. Folgeseiten und Portale ruft sie bei Bedarf selbst ab."""
    url, name = entry_cfg["url"], entry_cfg.get("name") or entry_cfg["url"]
    if entry_cfg.get("mode") == "change":
        old = state.setdefault("page_hashes", {}).get(url)
        new = page_text_hash(html)
        state["page_hashes"][url] = new
        if old and old != new:
            return [Job(source=name, title=f"Seite geändert: {name}", url=url,
                           context="Der Text dieser Seite hat sich seit dem letzten Lauf geändert.",
                           always_show=True, preset_area=entry_cfg.get("area", ""))]
        return []
    if entry_cfg.get("titles_from_ads"):
        found = jobs_from_ads(net, html, name, entry_cfg["link_contains"], state, entry_cfg.get("country", ""), entry_cfg.get("area", ""))
    elif INTERAMT_CELL in html:
        found = jobs_from_interamt(html, name, entry_cfg.get("country", ""), entry_cfg.get("area", ""))
    elif entry_cfg.get("sitemap"):
        found = jobs_from_sitemap(html, name, entry_cfg.get("link_contains", "/"), entry_cfg.get("country", ""),
                                  entry_cfg.get("area", ""))
    elif entry_cfg.get("card_data"):
        found = all_pages(net, html, entry_cfg, lambda page_html, page_url: jobs_from_card_data(
            page_html, page_url, name, entry_cfg["card_data"], entry_cfg.get("country", ""), entry_cfg.get("area", "")))
    elif is_feed(html):
        found = jobs_from_feed(html, name, bool(entry_cfg.get("trusted")), entry_cfg.get("country", ""),
                               entry_cfg.get("area", ""))
    elif entry_cfg.get("titles_from_address"):
        found = jobs_from_addresses(html, url, name, entry_cfg["link_contains"], entry_cfg.get("country", ""), entry_cfg.get("area", ""))
    elif entry_cfg.get("link_contains"):
        # mehrere Muster, wenn die Anzeigen einer Liste auf verschiedenen Seiten liegen (Zoll)
        patterns = [entry_cfg["link_contains"]] if isinstance(entry_cfg["link_contains"], str) else entry_cfg["link_contains"]

        def read(page_html: str, page_url: str) -> list[Job]:
            return [s for pattern in patterns
                    for s in jobs_from_links(page_html, page_url, name, pattern, bool(entry_cfg.get("trusted")),
                                             entry_cfg.get("country", ""), entry_cfg.get("area", ""), entry_cfg.get("link_selector", ""))]
        found = all_pages(net, html, entry_cfg, read)
    else:
        found = all_pages(net, html, entry_cfg, lambda page_html, page_url: jobs_from_page(
            page_html, page_url, name, bool(entry_cfg.get("trusted")), entry_cfg.get("country", ""), entry_cfg.get("area", "")))
    listings = entry_cfg.get("bite") or bite.listings_in(html)
    if listings:
        found = bite.read(net, listings, name, entry_cfg.get("country", ""), entry_cfg.get("area", "")) + found
    if entry_cfg.get("skip_titles"):  # z. B. Stellengesuche in einer Jobbörse
        skip = re.compile(entry_cfg["skip_titles"], re.I)
        found = [s for s in found if not skip.search(s.title)]
    for s in found:
        if entry_cfg.get("employer_in_title"):
            split_employer_title(s, today or date.today())
        fill_from_source(s, entry_cfg)
        s.reused_url = bool(entry_cfg.get("reused_addresses"))
        s.field = entry_cfg.get("field", "")  # field: geo, Seiten für die Kulturgeographie
        # read_ads: false (Glassdoor): nur die Suchseite abrufen, nicht jede Anzeige.
        # Der Kurztext der Karte gilt als Anzeigentext, damit niemand die Anzeige selbst abruft.
        if entry_cfg.get("read_ads") is False:
            s.description = s.description or s.context or s.title
    return found
