"""Lädt den Anzeigentext relevanter Stellen nach und liest Anforderungen und Sprachen heraus.

Nur für Stellen, die den Filter bestanden haben, und nur einmal pro Stelle:
das Ergebnis landet im Merkzettel (state["details"]).
"""
from __future__ import annotations

import base64
import html as html_lib
import io
import json
import logging
import queue
import threading
import time
from collections import defaultdict
from datetime import date
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup

import re

from . import countries, facts, places, requirements as req
from . import filters as job_filter
from . import clauses
from .markup import block_text, keep_content
from .model import Job, normalize_lines, normalize_text
from .net import Blocked, Net, decode, is_gone
from .sources import arbeitsagentur as ba, eures

log = logging.getLogger("hss_job_finder.details")

BA_DETAIL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/{}"
BA_TEXT_FIELDS = ("stellenangebotsBeschreibung", "stellenbeschreibung", "stellenangebotsbeschreibung",
                 "beschreibung", "freieBezeichnung")
MAX_CHARS = 30000


# Abschnitte mit fremden Stellen unter der Anzeige (baito: "Ähnliche Jobs an anderen Orten", 12/2026)
SIMILAR_JOBS = re.compile(r"(ähnliche\s+(jobs|stellen\w*)|similar\s+jobs|weitere\s+(jobs|stellen\w*)\b|"
                          r"das\s+könnte\s+(dich|sie)\s+auch\s+interessieren)", re.I)


def _cut_similar_jobs(soup: BeautifulSoup) -> None:
    """Entfernt Kästen, die mit einer Überschrift wie "Ähnliche Jobs" beginnen. Nur kleine Kästen innerhalb der Seite,
    nie main, article oder body, und nur, wenn die Überschrift das erste Element im Kasten ist. Steht sie mitten in
    der Anzeige oder an deren Ende, bleibt alles stehen."""
    for heading in soup.find_all(["h2", "h3", "h4"]):
        if getattr(heading, "decomposed", False) or heading.parent is None:
            continue
        if not SIMILAR_JOBS.match(heading.get_text(" ", strip=True)):
            continue
        box = heading.parent
        if (box.name not in ("main", "article", "body", "html") and box.find(True) is heading
                and len(box.get_text(" ", strip=True)) <= 3000):
            box.decompose()


# Dasselbe ohne eigenen Kasten: hochschul-job.de zeigt unter der Anzeige andere Stellen, LINGUIST List seine Förderer. Deren "PhD Position" und
# "Graduate School" machten bis 28.12.2026 aus vielen Anzeigen Promotionsstellen.
BEHIND_THE_AD = re.compile(r"\bRelated\s+Jobs\b|\bLINGUIST\s+List\s+is\s+supported\s+by\b|\bEinwilligung\s+verwalten\s+Um\s+dir\b", re.I)
SHORTEST_AD = 100


def _without_what_follows(text: str) -> str:
    end = BEHIND_THE_AD.search(text, SHORTEST_AD)
    return text[:end.start()].rstrip() if end else text


def _main_part(soup: BeautifulSoup):
    """Der Teil der Seite mit der Anzeige. Bei mehreren <article> ist es der längste, vor der Anzeige stehen oft Anreißer aus dem Blog
    (inlingua Kiel). Sind alle kurz, steht die Anzeige daneben."""
    main = soup.find("main")
    if main is not None:
        return main
    articles = soup.find_all("article")
    if len(articles) < 2:
        return articles[0] if articles else soup.body or soup
    longest = max(articles, key=lambda a: len(a.get_text(" ", strip=True)))
    return longest if len(longest.get_text(" ", strip=True)) >= 100 else soup.body or soup


def _soup_text(soup: BeautifulSoup) -> str:
    keep_content(soup)
    for name in ("script", "style", "noscript", "nav", "footer", "form", "header"):
        for el in soup.find_all(name):
            el.decompose()
    _cut_similar_jobs(soup)
    text = block_text(_main_part(soup))
    if len(text) < 20 and soup.body is not None:  # CeMAS: <main> ist nur ein leerer Rahmen, der Text steht daneben
        text = block_text(soup.body)
    return _without_what_follows(text)[:MAX_CHARS]


# ---------- strukturierte Daten der Anzeigenseite (schema.org JobPosting als JSON-LD) ----------
# Viele Bewerbermanagement-Systeme und Jobbörsen (rexx, Personio, join.com, jobs.ch, hochschul-job.de, geprüft 12/2026)
# beschreiben die Anzeige zusätzlich maschinenlesbar für Suchmaschinen. Daraus kommen Arbeitgeber, Ort, Frist und
# Art der Beschäftigung sowie der reine Anzeigentext ohne Seitenleisten. Das Gehalt (baseSalary) bleibt weg:
# jobs.ch trägt dort die eigene Gehaltsschätzung ein, nicht den Betrag aus der Anzeige.

def _ld_items(data):
    """Alle Objekte eines JSON-LD-Blocks, auch in Listen und unter @graph."""
    if isinstance(data, list):
        for x in data:
            yield from _ld_items(x)
    elif isinstance(data, dict):
        yield data
        yield from _ld_items(data.get("@graph") or [])


def job_posting(soup: BeautifulSoup) -> dict | None:
    """Das erste schema.org-JobPosting der Seite, sonst None."""
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except ValueError:
            continue
        for item in _ld_items(data):
            kind = item.get("@type")
            if "JobPosting" in (kind if isinstance(kind, list) else [kind]):
                return item
    return None


# employmentType nach schema.org, dazu die deutschen Werte von jobs.ch. Voll- und Teilzeit sind keine Vertragsart im Bericht.
EMPLOYMENT_WORK = {"CONTRACTOR": "Honorar", "FREELANCE": "Honorar", "TEMPORARY": "befristet", "TEMPORÄR": "befristet"}


def _first(value):
    return value[0] if isinstance(value, list) and value else value


def _name(value) -> str:
    value = _first(value)
    if isinstance(value, dict):
        value = value.get("name") or ""
    return normalize_text(value) if isinstance(value, str) else ""


def _plain(value) -> str:
    """HTML aus den Seitendaten als Text mit Zeilen, bei manchen Seiten ist es noch einmal als Text kodiert ("&lt;p&gt;")."""
    raw = html_lib.unescape(value) if isinstance(value, str) else ""
    return block_text(BeautifulSoup(raw, "lxml")) if "<" in raw else normalize_lines(raw)


# schema.org, credentialCategory in den Worten von Google. Der niedrigste genannte Abschluss zählt
CREDENTIALS = (("bachelor", "Abgeschlossenes Studium (Bachelor)"), ("postgraduate", "Abgeschlossenes Studium (Master)"), ("professional certificate", "Abgeschlossene Berufsausbildung"))


def _demands_in_the_data(item: dict, text: str) -> str:
    """Was die Seitendaten außerhalb der Beschreibung verlangen: eigene Textfelder und die Felder für Abschluss und Erfahrung.
    Abschluss und Monate zählen nur, wenn der Text selbst nichts dazu sagt."""
    flat = normalize_text(text)
    extra = [t for key in ("qualifications", "educationRequirements", "experienceRequirements") if len(t := _plain(item.get(key))) >= 25 and normalize_text(t)[:60] not in flat]
    everything = "\n\n".join([text, *extra])
    credential, experience = _first(item.get("educationRequirements")), _first(item.get("experienceRequirements"))
    if isinstance(credential, dict) and not {"Hochschulabschluss", "Master/Staatsexamen"} & set(req.requirements(everything)):
        named = str(credential.get("credentialCategory") or "").lower()
        extra += [f"• {words}" for key, words in CREDENTIALS if key in named][:1]
    if isinstance(experience, dict) and not req.experience(everything):
        months = re.sub(r"\D", "", str(experience.get("monthsOfExperience") or ""))
        extra += [f"• Mindestens {int(months) // 12} Jahre Berufserfahrung"] if months and 12 <= int(months) <= 120 else []
    return "\n\n".join(extra)


def page_facts(item: dict) -> dict:
    """Angaben aus einem JobPosting: employer, place, country (deutscher Name), deadline (ISO), work, remote, text."""
    place = country = ""
    location = _first(item.get("jobLocation"))
    address = _first(location.get("address")) if isinstance(location, dict) else None
    if isinstance(address, dict):
        place = _name(address.get("addressLocality")) or _name(address.get("addressRegion"))
        country = _name(address.get("addressCountry"))
        if len(country) == 2:
            country = countries.CODE_TO_NAME.get(country.upper(), country)
    kinds = item.get("employmentType") or []
    kinds = [str(k).strip().upper() for k in (kinds if isinstance(kinds, list) else [kinds])]
    remote = "TELECOMMUTE" in str(item.get("jobLocationType") or "").upper()
    work = list(dict.fromkeys(EMPLOYMENT_WORK[k] for k in kinds if k in EMPLOYMENT_WORK)) + (["Homeoffice"] if remote else [])
    deadline = str(item.get("validThrough") or "")[:10]
    posted = str(item.get("datePosted") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline) or (posted and deadline < posted):
        deadline = ""
    text = _plain(item.get("description"))
    if text and (extra := _demands_in_the_data(item, text)):
        text = f"{text}\n\n{extra}"
    return {"employer": _name(item.get("hiringOrganization")), "place": place, "country": country, "deadline": deadline,
            "work": work, "remote": remote, "text": text[:MAX_CHARS]}


def page_text(posting: Job, html: str) -> str:
    """Anzeigentext einer HTML-Seite. Mit JobPosting-Daten: deren Text und Angaben (in posting.from_page)."""
    soup = BeautifulSoup(html, "lxml")
    item = job_posting(soup)
    text = _soup_text(soup)
    if not item:
        return text
    found = page_facts(item)
    posting.from_page = {k: found[k] for k in ("employer", "place", "country", "deadline") if found[k]}
    posting.work = req.merge_work(found["work"], posting.work)
    posting.remote = posting.remote or found["remote"]
    # Der Text aus den Daten hat keine Seitenleisten ("Weitere relevante Jobsuchen ... DaF"). Ist er viel kürzer als
    # der Seitentext, steht dort nur ein Anriss: dann bleibt der Seitentext. Ab 1000 Zeichen ist es kein Anriss, auch
    # wenn die Seite mehr als doppelt so lang ist (baito hängt lange Listen "Ähnliche Jobs" an, 12/2026).
    data_text = found["text"]
    return data_text if len(data_text) >= 1000 or len(data_text) >= max(300, len(text) // 2) else text


# "o" ist in Word ein Kreis, das Zeichen aus der Schriftart Symbol kommt als \uf0b7 an
PDF_BULLET = re.compile("^(?:[•●▪■○◦‣➢➤►▶→✓✔✅❖·*–—\uf0b7\uf0a7\uf0fc-]|o(?=\\s+[A-ZÄÖÜ]))(?:\\s+|$)")
PDF_HEADING = 60  # so lang ist eine Überschrift höchstens
PDF_LABEL = re.compile(r"[^:]{3,40}:\s")  # "Arbeitszeit: 20 Stunden" hinter einer Liste


def lines_of_pdf(text: str) -> str:
    """Eine PDF-Datei bricht jede Zeile am Rand um. Was ein Absatz oder ein Listenpunkt ist, kommt wieder zusammen, Überschriften und
    Listenpunkte behalten ihre Zeile."""
    blocks: list[list[str]] = []  # [Art, Text]
    for line in filter(None, map(normalize_text, text.splitlines())):
        kind, before = blocks[-1] if blocks else ("", "")
        if bullet := PDF_BULLET.match(line):
            blocks.append(["item", line[bullet.end():]])
        elif kind == "item" and not before:  # das Zeichen steht allein in seiner Zeile
            blocks[-1][1] = line
        elif (len(line) <= PDF_HEADING and line[0].isupper() and not re.search(r"[.,;!?]$", line) and (line.endswith(":") or clauses.ANY_HEADING.search(line))
              and not (kind in ("text", "item") and clauses.LINE_GOES_ON.search(before[-30:]))):
            blocks.append(["heading", line])
        elif kind in ("", "heading") or kind == "item" and line[0].isupper() and (re.search(r"[.!?]$", before) or PDF_LABEL.match(line)):
            blocks.append(["text", line])
        elif before.endswith("-") and not re.match(r"(?:und|oder|bzw|sowie|and|or)\b", line):  # Silbentrennung oder "DaF-Lehrkraft"
            blocks[-1][1] = (before[:-1] if line[0].islower() else before) + line
        else:
            blocks[-1][1] = f"{before} {line}"
    out, last = "", ""
    for kind, content in blocks:
        if content:
            out += ("" if not out else "\n" if kind == last == "item" else "\n\n") + ("• " if kind == "item" else "") + content
            last = kind
    return out


def pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return lines_of_pdf("\n".join((page.extract_text() or "") for page in reader.pages[:6]))[:MAX_CHARS]


def docx_text(data: bytes) -> str:
    """Text einer Word-Datei (.docx): ein ZIP-Archiv, der Fließtext steht in word/document.xml."""
    import zipfile
    from xml.etree import ElementTree
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    paragraphs = ("".join(t.text or "" for t in para.iter(w + "t")) for para in root.iter(w + "p"))
    return normalize_lines("\n".join(x for x in paragraphs if x.strip()))[:MAX_CHARS]


def ba_text(net: Net, url: str, posting: Job | None = None) -> str:
    refnr = unquote(unquote(urlparse(url).path.rsplit("/", 1)[-1]))
    encoded = base64.b64encode(refnr.encode()).decode()
    request_headers = {"X-API-Key": ba.API_KEY, "User-Agent": ba.USER_AGENT, "Accept": "application/json"}
    data = net.get(BA_DETAIL.format(encoded), headers=request_headers).json()
    if posting is not None:
        posting.salary = posting.salary or ba.salary(data)
        # Die Detailseite ist neuer als das Suchergebnis und nennt zusätzlich Zeitarbeit
        posting.work = req.merge_work(ba.work_forms(data), posting.work)
        posting.start = posting.start or ba.start(data)
        until, months = ba.term(data)
        posting.term_end, posting.term_months = posting.term_end or until, posting.term_months or months
    parts = [str(data.get(f)) for f in BA_TEXT_FIELDS if isinstance(data.get(f), str)]
    contents = data.get("stellenangebotsinhalte") or {}
    if isinstance(contents, dict):
        parts += [str(v) for v in contents.values() if isinstance(v, str)]
    return normalize_lines("\n".join(parts))[:MAX_CHARS]


SHORT_NOTICE = 1200  # Zeichen: Kürzere Seiten sind oft nur eine Meldung, die Anzeige selbst liegt als Datei daneben
AD_FILE = re.compile(r"ausschreib|stelle|\bjobs?\b|position|vacan|vacat|postdoc|phd|prakti|intern|announce|anzeige|call", re.I)
NOT_THE_AD = re.compile(r"datenschutz|privacy|dsgvo|gdpr|formular|application\s*form|satzung|flyer|brosch|leitfaden|tarif|vergütung|besoldung", re.I)


# Auch "/download/c5d0_en?filename=DGT%20COM%202118.pdf" (EU Careers) und "6679645.pdf?__blob=publicationFile&v=2" (Bundesbehörden)
FILE_LINK = re.compile(r"\.(?:pdf|docx)(?:\?__blob=publicationFile\b.*)?$|[?&]file(?:name)?=[^&]*\.pdf(?:&|$)", re.I)
CLOUD_FILE = re.compile(r"(?:/index\.php)?/s/[A-Za-z0-9]{8,32}/?$")  # ownCloud und Nextcloud: Die Datei liegt unter "/download"
# Links, die eine Meldung zur eigentlichen Ausschreibung führen: die Adresse selbst als Linktext (FaDaF), "Originalinserat anzeigen"
# (Börsenblatt), "Bekijk Engelstalige vacature" (Erasmus-Universität), "Zur vollständigen Stellenausschreibung"
TO_THE_AD = re.compile(
    r"^(?:https?://|www\.)\S+$|\boriginal(?:inserat|anzeige|ausschreibung)|"
    r"\b(?:zur|zum|vollständige\w?|komplette\w?|ausführliche\w?|ganze\w?)\s+(?:vollständigen\s+|kompletten\s+)?(?:stellen)?(?:ausschreibung|anzeige|angebot|inserat)\w*|"
    r"^(?:stellen)?(?:ausschreibung(?:stext)?|anzeige)$|^stellenangebot$|\bengelstalige\s+vacature|\bvacature\s+in\s+het\s+engels|"
    r"\b(?:full|complete|original)\s+(?:job\s+|vacancy\s+)?(?:ad|advert\w*|posting|description|announcement|notice)\b|"
    r"^(?:vacancy|job)\s+(?:notice|description|announcement)$", re.I)
NO_AD_HOST = re.compile(r"(?:^|\.)(?:facebook|twitter|x|linkedin|xing|instagram|youtube|whatsapp|wa|t|addtoany|google|goo|bit|maps\.apple)\.(?:com|de|me|gl|ly|org)$", re.I)
APPLICATION = re.compile(r"bewerbungs?(?:formular|portal|bogen|tool)|/bewerb(?:en|ung)\b|apply|application|registr|login|kontakt|contact", re.I)


def _names_one_ad(url: str) -> bool:
    """Die Adresse gehört zu einer einzelnen Seite, nicht zur Startseite oder einer Liste ("/vacancies/"): eine Nummer oder mehrere
    Wörter im letzten Teil."""
    parts = urlparse(url)
    last = parts.path.rstrip("/").rsplit("/", 1)[-1]
    return bool(re.search(r"\d{3,}", f"{parts.path}?{parts.query}") or len([w for w in re.split(r"[-_+.]|%20", last) if len(w) > 2]) >= 3)


def _other_page(html: str, url: str) -> str:
    """Adresse mit dem vollen Text einer Seite, die ihn selbst nicht zeigt: die Druckansicht von onlyfy (die Anzeige lädt
    dort erst per JavaScript), das PDF zu einer kurzen Meldung (ZAS Berlin) oder die Ausschreibung, auf die sie verweist, auch auf
    einem anderen Server (FaDaF: "Alle Informationen unter https://jobs.uni-bielefeld.de/job/view/5289/...")."""
    soup = BeautifulSoup(html, "lxml")
    here = urlparse(url)
    links = [(a, normalize_text(a.get_text(" ")), urljoin(url, a["href"].strip())) for a in soup.find_all("a", href=True)]
    printed = next((href for _, _, href in links if "/candidate/job/print/" in href and urlparse(href).netloc == here.netloc), "")
    files = list(dict.fromkeys(href for _, text, href in links if urlparse(href).netloc == here.netloc and FILE_LINK.search(href.split("#")[0])
                               and not NOT_THE_AD.search(unquote(f"{text} {href}"))))
    named = [f for f in files if AD_FILE.search(f)]
    if printed or named or len(files) == 1:
        return printed or (named or files)[0]
    for a, text, href in links:
        target = urlparse(href)
        if TO_THE_AD.search(text) and CLOUD_FILE.search(target.path):
            return f"{href.split('?')[0].rstrip('/')}/download"
        if (TO_THE_AD.search(text) and target.scheme in ("http", "https") and href.split("#")[0] != url.split("#")[0] and _names_one_ad(href)
                and not NO_AD_HOST.search(target.netloc) and not a.find_parent(["nav", "footer"])
                and not NOT_THE_AD.search(unquote(href)) and not APPLICATION.search(target.path)):
            return href
    return ""


def _same_job(title: str, text: str) -> bool:
    """Die Seite handelt von dieser Stelle: Mindestens die Hälfte der langen Wörter des Titels kommt darin vor."""
    words = {w for w in re.findall(r"[^\W\d_]{5,}", title.lower())}
    return not words or 2 * sum(w in text.lower() for w in words) >= len(words)


def _with_other_page(net: Net, posting: Job, text: str, html: str) -> str:
    other = _other_page(html, posting.url) if len(text) < SHORT_NOTICE else ""
    if not other:
        return text
    elsewhere = urlparse(other).netloc != urlparse(posting.url).netloc
    try:
        if elsewhere and not net.allowed(other):
            return text
        response = net.get(other)
        # am Inhalt erkannt: Die Druckansicht von onlyfy ist ein PDF, ihre Adresse endet aber nicht auf .pdf
        if response.content.startswith(b"%PDF"):
            more = pdf_text(response.content)
        elif response.content.startswith(b"PK"):  # Word
            more = docx_text(response.content)
        else:
            more = page_text(posting, decode(response) if elsewhere else response.text)
    except Exception as e:  # noqa: BLE001  die Meldung selbst ist gelesen, der Anhang ist nur eine Ergänzung
        log.info("Anhang nicht lesbar: %s (%s)", other, type(e).__name__)
        return text
    if elsewhere and not _same_job(posting.title, more):
        return text
    return f"{text}\n{more}".strip()[:MAX_CHARS]


# Eine Anzeige, die auf eine Anmeldung führt, kann niemand mehr lesen (alte Dateien der Uni Gießen, 28.12.2026)
LOGIN = re.compile(r"/(?:login|log-in|signin|sign-in|cas|idp|sso)(?:[/?]|$)", re.I)


class LoginNeeded(Exception):
    pass


def fetch_text(net: Net, posting: Job) -> str:
    url = posting.url
    if url.startswith(ba.DETAIL_URL):
        return ba_text(net, url, posting)
    if "#" in url or not url.startswith("http"):
        return posting.context  # Eintrag auf einer Sammelseite, mehr Text gibt es nicht
    if url.startswith(eures.PAGE_URL.split("{", 1)[0]):
        return eures.ad_text(net, url)
    response = net.get(url)
    if LOGIN.search(getattr(response, "url", "") or "") and not LOGIN.search(url):
        raise LoginNeeded(response.url)
    kind = response.headers.get("Content-Type", "")
    if url.lower().endswith(".pdf") or "pdf" in kind:
        return pdf_text(response.content)
    if url.lower().split("?")[0].endswith(".docx") or "wordprocessingml" in kind:
        return docx_text(response.content)
    if "html" in kind or not kind:
        html = decode(response)
        return _with_other_page(net, posting, page_text(posting, html), html)
    return ""


# Hochzählen, wenn sich ändert, was aus einer Anzeige gelesen wird: Jede wird dann noch einmal gelesen, neue zuerst, der Rest in den nächsten
# Läufen. Bis dahin gelten die Angaben ab Stand USABLE_SINCE weiter. Stand 7 (30.12.2026): Ausbildungen, Zulassungen, Programme und verlangte
# Berufserfahrung ohne Dauer, Pflicht und Wunsch je Listenpunkt, wie fest das Fach verlangt ist. Stand 8: Fächer aus Listen unter dem
# Satz. Stand 9: Wünsche und Angebote unter eigener Überschrift, Fragenlisten von Indeed, Erfahrung beim Quereinstieg.
# Stand 10: Nachweise, die nur andere betreffen oder für die etwas Vergleichbares genügt, Zeilen in PDF-Dateien.
CACHE_VERSION = 10
USABLE_SINCE = 6


def _entry_hint(s: Job) -> None:
    """"Einstieg möglich" an den gelesenen Anzeigentext binden: verlangte Erfahrung hebt den Hinweis auf."""
    asks = any(r == "mehrjährige Erfahrung" or (r[:1].isdigit() and "Erfahrung" in r and int(r.split()[0]) >= 2)
               for r in s.requirements)
    if asks:
        s.hints = [h for h in s.hints if h != "Einstieg möglich"]
    elif "keine Erfahrung nötig" in s.requirements and "Einstieg möglich" not in s.hints:
        s.hints.append("Einstieg möglich")


def _degree_hint(s: Job) -> None:
    if s.any_degree and "Studium beliebiger Fachrichtung" not in s.hints and "degree" in s.areas:
        s.hints.append("Abschluss ohne festes Fach")


RECHECK_DAYS = 7  # gelesene Anzeigen so oft erneut abrufen, um gelöschte zu erkennen
DEAD = "\x00dead"  # Markierung im Ergebnis von _fetch_parallel
# Ein Gesuch statt einer Stelle: Eine Lehrkraft bietet Unterricht an (Hueber-Jobbörse, 28.12.2026)
SELF_OFFER = re.compile(r"\b(?:biete\s+ich|ich\s+biete)\b(?![^.]*\bsuche\b)[^.]{0,80}(?:unterricht|sprachkurse|nachhilfe)|\bgibt\s+(?:\w+-)?unterricht\s+an\s+(?:einzel|gruppen|privat)", re.I)
SKIPPED = "\x00skipped"  # Zeitbudget aufgebraucht, Anzeige im nächsten Lauf lesen
MAX_MINUTES = 10.0


def _fetch_parallel(net: Net, postings: list[Job], threads: int,
                    max_minutes: float = MAX_MINUTES) -> dict[int, str]:
    """Holt die Anzeigentexte gleichzeitig. Gleiche Seiten wartet Netz trotzdem nacheinander ab.
    Antwortet eine Anzeige mit 404 oder 410, steht DEAD statt des Texts im Ergebnis.
    Nach max_minutes wird nicht weiter gewartet: was bis dahin fehlt, steht als SKIPPED im Ergebnis.
    Die Arbeiter laufen als Daemon-Threads, damit eine hängende Seite den Lauf nicht festhält."""
    durations: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    lock = threading.Lock()

    def fetch(s: Job) -> str:
        start = time.monotonic()
        try:
            return fetch_text(net, s)
        except Blocked:
            return ""
        except LoginNeeded:
            log.info("Anzeige nur mit Anmeldung lesbar: %s", s.url)
            return DEAD
        except Exception as e:  # noqa: BLE001  ein unlesbarer Anhang soll den Lauf nicht stoppen
            if is_gone(e):
                log.info("Anzeige gelöscht: %s", s.url)
                return DEAD
            log.info("Anzeige nicht lesbar: %s (%s)", s.url, e)
            return ""
        finally:
            took = time.monotonic() - start
            host = urlparse(s.url).netloc
            with lock:
                durations[host] += took
                counts[host] += 1
            if took > 30:
                log.info("Langsame Anzeige (%.0f s): %s", took, s.url)

    if not postings:
        return {}
    deadline = time.monotonic() + max_minutes * 60
    todo: queue.Queue = queue.Queue()
    for s in postings:
        todo.put(s)
    results: dict[int, str] = {}
    done = threading.Event()

    def worker() -> None:
        while time.monotonic() < deadline:
            try:
                s = todo.get_nowait()
            except queue.Empty:
                break
            text = fetch(s)
            with lock:
                results[id(s)] = text
                if len(results) == len(postings):
                    done.set()

    workers = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, threads))]
    for w in workers:
        w.start()
    done.wait(max(0.0, deadline - time.monotonic()))
    for w in workers:  # Arbeiter, die gerade nichts mehr holen, enden sofort
        w.join(timeout=0.1)
    with lock:
        final = dict(results)
    skipped = [s for s in postings if id(s) not in final]
    for s in skipped:
        final[id(s)] = SKIPPED
    if skipped:
        log.info("Anzeigentexte: Zeitbudget von %.0f Minuten aufgebraucht, %d von %d folgen im nächsten Lauf",
                 max_minutes, len(skipped), len(postings))
    slow = sorted(durations.items(), key=lambda kv: -kv[1])[:5]
    if slow:
        log.info("Anzeigentexte: längste Wartezeit je Seite: %s",
                 ", ".join(f"{h} {t:.0f} s/{counts[h]} Anzeigen" for h, t in slow))
    return final


# Termin einer Summer School bei der LINGUIST List: "Dates: 04-Jul-2027 - 09-Jul-2027"
EVENT_DATES = re.compile(r"Dates:\s*(\d{1,2})-([A-Za-z]{3})-(\d{4})\s*-\s*(\d{1,2})-([A-Za-z]{3})-(\d{4})")
_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _iso(day: str, month: str, year: str) -> str:
    return f"{year}-{_MONTHS.get(month.lower(), 1):02d}-{int(day):02d}"


def _event_dates(s: Job, event: list[str] | None) -> None:
    """Schreibt den Termin vorn in den Kurztext, damit er im Bericht steht und die Schule bis dahin bleibt."""
    if not event or s.context.startswith("Termin "):
        return
    (y1, m1, d1), (y2, m2, d2) = event[0].split("-"), event[1].split("-")
    s.context = f"Termin {d1}.{m1}.{y1} bis {d2}.{m2}.{y2}. {s.context}"[:600]


def _current(entry: dict | None) -> bool:
    """Die gemerkten Angaben lassen sich verwenden, auch wenn die Anzeige noch einmal gelesen werden soll (oder die Anzeige ist gelöscht)."""
    return bool(entry) and (entry.get("v", 0) >= USABLE_SINCE or bool(entry.get("dead")))


def _usable(s: Job, entry: dict | None) -> bool:
    """Die gemerkten Angaben sind auf dem jetzigen Stand, die Anzeige muss nicht noch einmal gelesen werden."""
    if entry and entry.get("dead"):
        return True  # gelöscht, bis die Nachprüfung etwas anderes sagt
    if not _current(entry) or ("hq" not in entry and job_filter.humanities_only(s)):
        return False  # Stellen nur für Geisteswissenschaften brauchen die geprüfte Qualifikation
    if not entry.get("read"):
        return True  # ließ sich nicht lesen, das wird nicht in jedem Lauf wieder versucht
    if entry["v"] < CACHE_VERSION:
        return False
    # Die Passung wird je Fachgebiet gemerkt. Ist eins dazugekommen, fehlt sie.
    return not (entry.get("sm") and {job_filter.field_of(a) for a in s.areas} - set(entry["sm"]))


# Die Schnittstelle der Arbeitsagentur liefert kurze Daten statt ganzer Seiten und hat die meisten Stellen: dort je Lauf mehr
HOST_SHARE = {"www.arbeitsagentur.de": 3}


def _choose(postings: list[Job], net: Net, store: dict, today: date, max_new: int, max_per_host: int) -> tuple[list[Job], int]:
    """Welche Anzeigen in diesem Lauf gelesen werden: neue zuerst, dann bekannte zur Nachprüfung.

    Gibt die Liste und die Zahl der neuen darin zurück."""
    def stale(entry: dict) -> bool:
        if entry.get("tried") == today.isoformat():
            return False  # heute schon vergeblich versucht
        try:
            # Was sich nicht lesen ließ, ist am nächsten Tag wieder dran, sonst bliebe eine Woche lang offen, was die Anzeige verlangt
            return (today - date.fromisoformat(entry.get("date", ""))).days >= (RECHECK_DAYS if entry.get("read") or entry.get("dead") else 1)
        except ValueError:
            return True

    # Stellen aus Handlisten (browser.yaml) hat das Browser-Skript schon gelesen, der Lauf ruft sie nicht selbst ab
    readable = [s for s in postings if not s.manual and not s.description and s.url.startswith("http") and "#" not in s.url
                and urlparse(s.url).netloc not in net.blocked]
    new = [s for s in readable if not _usable(s, store.get(s.key))]
    # Reihenfolge: erst Anzeigen, die noch nie gelesen sind, dann die nach alten Regeln gelesenen.
    # Darin erst DaF, dann Linguistik, dann die Stellen nur für Geisteswissenschaften. Seiten wie KULTweet
    # sperren nach einer festen Zahl von Abrufen. Vorher gingen die vielen Geisteswissenschafts-Kandidaten vor,
    # und die DaF-Anzeigen derselben Seite kamen nie an die Reihe.
    # Kulturgeographie wie Linguistik: ihre Stellen erscheinen erst mit gelesener Anzeige (rules.py)
    again = {id(s): entry["v"] for s in new if (entry := store.get(s.key)) and _current(entry) and entry.get("read")}
    # Nach alten Regeln gelesen: der älteste Stand zuerst, sonst liest jeder Lauf dieselben Anzeigen noch einmal
    new.sort(key=lambda s: (again.get(id(s), 0), 0 if "daf" in s.areas else 1 if "linguistics" in s.areas or any(a.startswith("geo") or a == "geography" for a in s.areas) else 2))
    # Je Seite höchstens max_per_host neue Anzeigen pro Lauf, der Rest folgt in den nächsten Läufen
    taken: dict[str, int] = {}
    limited = []
    for s in new:
        host = urlparse(s.url).netloc
        if taken.get(host, 0) < max_per_host * HOST_SHARE.get(host, 1):
            taken[host] = taken.get(host, 0) + 1
            limited.append(s)
    # Bekannte Anzeigen nach einer Woche erneut prüfen, damit gelöschte aus dem Bericht verschwinden
    chosen = {id(s) for s in limited}
    recheck = [s for s in readable if s.key in store and stale(store[s.key]) and id(s) not in chosen and _usable(s, store[s.key])]
    # Zuerst die am längsten nicht geprüften. Was zuletzt nicht lesbar war, kommt hinten dran.
    recheck.sort(key=lambda s: (store[s.key].get("tried", ""), store[s.key].get("date", "")))
    to_fetch = (limited + recheck)[:max_new]
    return to_fetch, len([s for s in to_fetch if any(s is x for x in limited)])


def _from_memory(s: Job, old: dict, tried: bool, today: date) -> None:
    """Angaben aus dem Merkzettel übernehmen. tried: Die Anzeige war dran, ließ sich aber nicht lesen (Sperre, keine Antwort).
    Das Datum der letzten Prüfung bleibt dann stehen, sonst gälte sie wieder eine Woche lang als geprüft."""
    facts.from_cache(s, old)
    _event_dates(s, old.get("ev"))
    if tried:
        old["tried"] = today.isoformat()
    _degree_hint(s)
    _entry_hint(s)


def _from_ad(s: Job, fetched: str | None, store: dict, today: date) -> None:
    """Angaben aus dem Anzeigentext bestimmen und merken. fetched ist der gelesene Text oder None."""
    text = s.description
    was_read = bool(text)
    if not text and fetched is not None:
        text = s.read_text = fetched
        was_read = bool(text) and text != s.context
    facts.from_text(s, text, was_read)
    s.rules = CACHE_VERSION
    had_place, had_country, had_employer = bool(s.place), s.country, bool(s.employer)
    page = s.from_page  # aus den schema.org-Daten der Seite, siehe page_text
    s.employer = s.employer or page.get("employer", "")
    s.place = s.place or page.get("place", "")
    if page.get("country") and s.country.strip().lower() in ("", "ort offen"):
        s.country = page["country"]
    # Auf Karriereseiten ist validThrough oft nur "einen Monat nach dem Einstellen". Steht die Anzeige dort noch, zählt ein vergangener
    # Tag deshalb nicht (Eckert Schulen, 27.12.2026)
    over = s.still_listed and page.get("deadline", "") < today.isoformat()
    s.deadline = s.deadline or ("" if over else page.get("deadline", ""))
    places.complete(s, normalize_text(text) if was_read else "")
    event = EVENT_DATES.search(text or "") if s.preset_area == "summer_schools" else None
    event = [_iso(*event.groups()[:3]), _iso(*event.groups()[3:])] if event else None
    _event_dates(s, event)
    _degree_hint(s)
    _entry_hint(s)
    # Konnte eine früher gelesene Anzeige diesmal nicht gelesen werden, bleibt ihr alter Eintrag stehen
    # und sie ist im nächsten Lauf wieder dran.
    if was_read or s.key not in store:
        entry = facts.to_cache(s, text, was_read, CACHE_VERSION, today.isoformat())
        if not had_place and s.place:
            entry["pl"] = s.place
        if s.country != had_country:
            entry["co"] = s.country
        if not had_employer and s.employer:
            entry["em"] = s.employer
        if event:
            entry["ev"] = event
        store[s.key] = entry


def enrich(postings: list[Job], net: Net, state: dict, max_new: int = 120, threads: int = 8,
           max_minutes: float = MAX_MINUTES, max_per_host: int = 60) -> list[str]:
    """Liest die Anzeigentexte und trägt Voraussetzungen, Sprachen, Vertrag usw. ein.

    Gibt Hinweise für den Bericht zurück."""
    store = state.setdefault("details", {})
    today = date.today()
    # Erst festlegen, welche Anzeigen gelesen werden, dann alle gleichzeitig holen
    to_fetch, fetched_count = _choose(postings, net, store, today, max_new, max_per_host)
    texts = _fetch_parallel(net, to_fetch, threads, max_minutes)
    skipped = {i for i, t in texts.items() if t == SKIPPED}
    texts = {i: t for i, t in texts.items() if t != SKIPPED}
    for s in postings:
        old = store.get(s.key)
        if id(s) in skipped and old is None:
            continue  # nicht gelesen und noch nicht bekannt: nichts merken, im nächsten Lauf zuerst dran
        if texts.get(id(s)) == DEAD or SELF_OFFER.search(texts.get(id(s)) or ""):
            s.dead = True
            store[s.key] = {**(old or {}), "dead": True, "date": today.isoformat()}
        elif old and old.get("dead") and id(s) not in texts:
            s.dead = True
        elif _usable(s, old) and not s.description and not texts.get(id(s)):
            _from_memory(s, old, id(s) in texts, today)
        elif _current(old) and old.get("read") and not s.description and not texts.get(id(s)):
            # Gelesen, aber noch ohne eine neuere Angabe: das Bekannte gilt, bis die Anzeige wieder an der Reihe ist
            _from_memory(s, old, False, today)
        else:
            _from_ad(s, texts.get(id(s)), store, today)
    for s in postings:  # auch ungelesene Anzeigen: Ort aus Titel, Einrichtung und Kurztext
        places.complete(s)
    if skipped:
        return [f"Anzeigentexte: {len(skipped)} nicht mehr gelesen (Zeitlimit), der Rest folgt beim nächsten Lauf"]
    if fetched_count >= max_new:
        return [f"Anzeigentexte: nur {max_new} neue gelesen, der Rest folgt beim nächsten Lauf"]
    return []
