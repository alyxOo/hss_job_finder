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
from . import highlights
from .filters.degrees import LIST_BELOW
from .filters.geography import GEO_AREAS
from .markup import keep_content
from .model import Job, normalize_text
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
    text = normalize_text(_main_part(soup).get_text("\n"))
    if len(text) < 20 and soup.body is not None:  # CeMAS: <main> ist nur ein leerer Rahmen, der Text steht daneben
        text = normalize_text(soup.body.get_text("\n"))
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
    # Die Beschreibung ist HTML, bei manchen Seiten noch einmal als Text kodiert ("&lt;p&gt;")
    description = item.get("description") if isinstance(item.get("description"), str) else ""
    text = normalize_text(BeautifulSoup(html_lib.unescape(description), "lxml").get_text("\n"))[:MAX_CHARS] if description else ""
    return {"employer": _name(item.get("hiringOrganization")), "place": place, "country": country, "deadline": deadline,
            "work": work, "remote": remote, "text": text}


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


def pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return normalize_text(" ".join((page.extract_text() or "") for page in reader.pages[:6]))[:MAX_CHARS]


def docx_text(data: bytes) -> str:
    """Text einer Word-Datei (.docx): ein ZIP-Archiv, der Fließtext steht in word/document.xml."""
    import zipfile
    from xml.etree import ElementTree
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    paragraphs = ("".join(t.text or "" for t in para.iter(w + "t")) for para in root.iter(w + "p"))
    return normalize_text("\n".join(x for x in paragraphs if x.strip()))[:MAX_CHARS]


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
    return normalize_text(" ".join(parts))[:MAX_CHARS]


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


CACHE_VERSION = 6  # hochzählen, wenn sich die Schlagworte ändern: gemerkte Ergebnisse werden dann neu gelesen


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
# Stand der Regeln für Honorar und ortsunabhängig. Bis 16.12.2026 galt "selbstständig arbeiten" als Honorar und
# "bewerben Sie sich ausschließlich online" als ortsunabhängig. Ältere Einträge mit Honorar oder ortsunabhängig
# werden deshalb sofort neu gelesen, die mit Anstellung und Honorar zuerst.
# Stand 3: Im Forum Deutsch als Fremdsprache machte der Seitenkopf "Stellenangebote und Honorartätigkeiten" jede
# Anzeige zur Honorarstelle. Forumsanzeigen mit Honorar werden deshalb noch einmal gelesen.
# Stand 4: Die Größe eines Trägers ("über 2.500 Freiberufler*innen") und verneinte englische Angaben ("No ... employee
# benefits are guaranteed") zählen nicht mehr. Anzeigen mit Anstellung und Honorar werden noch einmal gelesen.
# Stand 5: baito-Anzeigen bekamen "Homeoffice" aus dem Feld "Remote: Vor Ort" und fremde Angaben aus den Listen
# "Ähnliche Jobs". Sie werden alle noch einmal gelesen (vom Browser-Skript, der Lauf auf GitHub liest baito nicht).
WORK_RULES = 5


def _old_work(entry: dict, url: str = "") -> int | None:
    """Rang für das Neulesen wegen alter Regeln: 0 Anstellung und Honorar, 1 Honorar oder ortsunabhängig, sonst None."""
    if not entry or entry.get("wr", 0) >= WORK_RULES or entry.get("dead"):
        return None
    wr = entry.get("wr", 0)
    work = entry.get("wk") or []
    honorar = "Honorar" in work
    both = honorar and "Anstellung" in work
    if both and wr < 4:
        return 0
    if "getbaito.com" in url:
        return 0 if both else 1
    if wr >= 3:
        return None
    if wr == 2:  # nach Stand 2 schon gelesen: nur noch das Forum
        return 1 if honorar and "deutsch-als-fremdsprache.de" in url else None
    return 1 if honorar or entry.get("rm") else None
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
    """Der gemerkte Eintrag stammt von den jetzigen Schlagwort-Regeln (oder die Anzeige ist gelöscht)."""
    return bool(entry) and (entry.get("v") == CACHE_VERSION or bool(entry.get("dead")))


# Bis 23.12.2026 falsch gelesen: "Abschluss des Bewerbungsverfahrens" als Studium und ein Master trotz "mindestens Bachelorniveau"
MISREAD_DEGREE = re.compile(r"abschluss\s+(?:des|der|eines)\s+(?:\w+\s+)?\w*(?:verfahren|prozess|vertrag)|mindestens\s+(?:auf\s+)?(?:\w+\s+){0,2}bachelor", re.I)
UNFINISHED_LIST = re.compile(rf"{LIST_BELOW.pattern}|\b(?:kultur|literatur)-", re.I)
CUT_OFF_SALARY = re.compile(r"(?:€|£|\$|[A-Z]{3})\s?\d{3}(?![\d.,])")


# Diese Portale liefern immer den ganzen Text, dort gibt es keine Meldungen, die nur auf die Ausschreibung verweisen
FULL_TEXT_HOST = re.compile(r"(?:^|\.)(?:arbeitsagentur\.de|indeed\.com|stepstone\.de|glassdoor\.de|europa\.eu|linkedin\.com)$|^www\.goethe\.de$")


PHD_IN_TITLE = re.compile(rf"{req.PHD_TITLE.pattern}|{req.POSTDOC.pattern}", re.I)


def _says_nothing(entry: dict) -> bool:
    """Gelesen, aber die Anzeige nannte weder Voraussetzungen noch Sprachen. Ein Master, der nur aus der Entgeltgruppe folgt, zählt nicht."""
    evidence = [e for e in (entry.get("bel") or {}).values() if "Entgeltgruppe" not in e]
    evidence += [found[1] for found in (entry.get("sm") or {}).values() if len(found) > 1 and found[1]]
    return not evidence and not entry.get("s")


def _deadline_long_past(entry: dict) -> bool:
    """Die gemerkte Frist lag schon beim Lesen über ein halbes Jahr zurück."""
    try:
        return (date.fromisoformat(entry["date"]) - date.fromisoformat(entry["dl"])).days > 180
    except (KeyError, ValueError):
        return False


def _usable(s: Job, entry: dict | None) -> bool:
    """Gemerkte Angaben reichen aus. Stellen nur für Geisteswissenschaften brauchen dazu die geprüfte Qualifikation."""
    if entry and entry.get("dead"):
        return True  # gelöscht, bis die Nachprüfung etwas anderes sagt
    if not _current(entry) or ("hq" not in entry and job_filter.humanities_only(s)):
        return False
    # Ab 19.12.2026 gemerkt: Urteil über das Fach (Kulturgeographie) und Wirtschafts- oder Designstudium (Marketing).
    # Ältere Einträge dieser Stellen werden einmal neu gelesen, die übrigen bleiben.
    if any(a in GEO_AREAS for a in s.areas) and "gm" not in entry:
        return False
    if "nl" not in entry and any("Pflicht" in x and not x.startswith("Deutsch") for x in entry.get("s") or []):
        return False  # verlangte Muttersprache wird erst ab 19.12.2026 erkannt
    if "tl" not in entry and highlights.SCHOOL_TEACHER_NL.search(s.title):
        return False  # Lehrkräfte an Schulen in NL und BE werden erst ab 20.12.2026 erkannt
    if "sm" not in entry and s.areas != ["summer_schools"]:
        return False  # verlangtes Studium (Passung) und die strengere Master-Regel gibt es erst ab 23.12.2026
    if entry.get("read") and entry.get("sm") and {job_filter.field_of(a) for a in s.areas} - set(entry["sm"]):
        return False  # die Passung wird je Fachgebiet gemerkt, hier ist ein Fachgebiet dazugekommen
    if entry.get("dg", 0) < 2 and MISREAD_DEGREE.search(json.dumps([entry.get("bel"), entry.get("sm")], ensure_ascii=False)):
        return False
    # Bis 30.12.2026 endete eine lange Aufzählung von Fächern nach 190 Zeichen ("Sprachwissenschaften" dahinter fehlte), eine Liste unter dem
    # Satz und "Kultur- oder Medienwissenschaften" zählten nicht
    subjects = [found[1] for found in (entry.get("sm") or {}).values() if len(found) > 1 and found[0] in ("soft", "other", "any")]
    if entry.get("dg", 0) < 4 and any(len(x) >= 180 for x in subjects) or entry.get("dg", 0) < 5 and any(UNFINISHED_LIST.search(x) for x in subjects):
        return False
    if entry.get("dg", 0) < 3 and entry.get("gm"):
        return False  # bis 28.12.2026 endete der Satz für die Regel über fremde Fächer hinter "bzw." und "Dipl.", Geographie danach zählte nicht
    if "dy" not in entry and _deadline_long_past(entry):
        return False  # Fristen mit dem alten Jahr ("bis 06.01.2026" im Dezember 2026) werden erst ab 28.12.2026 berichtigt
    asked = "Promotion" in (entry.get("a") or []) or entry.get("n") in ("Promotionsstelle", "Postdoc/Promotion verlangt")
    if "ph" not in entry and asked and not PHD_IN_TITLE.search(s.title):
        return False  # bis 28.12.2026 galten auch Wünsche, Angebote und die "Graduate School" einer Universität als verlangte Promotion
    if "ph" not in entry and ("unbezahlt" in (entry.get("a") or []) or any("Muttersprache" in x for x in entry.get("s") or [])):
        return False  # bis 28.12.2026 galten "unbezahlter Urlaub" als unbezahlte Stelle und "Deutsch auf Muttersprachniveau und Englisch" als englische Muttersprache
    if "editorial" in s.areas and "td" not in entry:
        return False  # technische Dokumentation hinter "Redakteur/in" wird erst ab 28.12.2026 erkannt
    if "gp" not in entry and CUT_OFF_SALARY.match(entry.get("g") or "") and s.areas != ["summer_schools"]:
        return False  # bis 23.12.2026 wurde aus "€ 3000" der Betrag "€ 300"
    if "on" not in entry and entry.get("read") and _says_nothing(entry) and not FULL_TEXT_HOST.search(urlparse(s.url).netloc):
        return False  # die Ausschreibung hinter einer kurzen Meldung wird erst ab 28.12.2026 gelesen
    return not ("marketing" in s.areas and "bd" not in entry)


# Die Schnittstelle der Arbeitsagentur liefert kurze Daten statt ganzer Seiten und hat die meisten Stellen: dort je Lauf mehr
HOST_SHARE = {"www.arbeitsagentur.de": 3}


def _choose(postings: list[Job], net: Net, store: dict, today: date, max_new: int, max_per_host: int) -> tuple[list[Job], int]:
    """Welche Anzeigen in diesem Lauf gelesen werden: neue zuerst, dann bekannte zur Nachprüfung.

    Gibt die Liste und die Zahl der neuen darin zurück."""
    def stale(entry: dict, url: str = "") -> bool:
        if entry.get("tried") == today.isoformat():
            return False  # heute schon vergeblich versucht
        if _old_work(entry, url) is not None:
            return True
        try:
            return (today - date.fromisoformat(entry.get("date", ""))).days >= RECHECK_DAYS
        except ValueError:
            return True

    # Stellen aus Handlisten (browser.yaml) hat das Browser-Skript schon gelesen, der Lauf ruft sie nicht selbst ab
    readable = [s for s in postings if not s.manual and not s.description and s.url.startswith("http") and "#" not in s.url
                and urlparse(s.url).netloc not in net.blocked]
    new = [s for s in readable if not _usable(s, store.get(s.key))]
    # Reihenfolge: erst DaF, dann Linguistik, dann die Stellen nur für Geisteswissenschaften. Seiten wie KULTweet
    # sperren nach einer festen Zahl von Abrufen. Vorher gingen die vielen Geisteswissenschafts-Kandidaten vor,
    # und die DaF-Anzeigen derselben Seite kamen nie an die Reihe.
    # Kulturgeographie wie Linguistik: ihre Stellen erscheinen erst mit gelesener Anzeige (rules.py)
    new.sort(key=lambda s: 0 if "daf" in s.areas else 1 if "linguistics" in s.areas or any(a.startswith("geo") or a == "geography" for a in s.areas) else 2)
    # Je Seite höchstens max_per_host neue Anzeigen pro Lauf, der Rest folgt in den nächsten Läufen
    taken: dict[str, int] = {}
    limited = []
    for s in new:
        host = urlparse(s.url).netloc
        if taken.get(host, 0) < max_per_host * HOST_SHARE.get(host, 1):
            taken[host] = taken.get(host, 0) + 1
            limited.append(s)
    # Bekannte Anzeigen nach einer Woche erneut prüfen, damit gelöschte aus dem Bericht verschwinden
    recheck = [s for s in readable if s.key in store and stale(store[s.key], s.url) and not any(s is x for x in limited)]
    # Zuerst die Einträge nach alten Regeln, dann die am längsten nicht geprüften. Was zuletzt nicht lesbar war, kommt hinten dran.
    recheck.sort(key=lambda s: (_rank if (_rank := _old_work(store[s.key], s.url)) is not None else 2,
                                store[s.key].get("tried", ""), store[s.key].get("date", "")))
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
        text = fetched
        was_read = bool(text) and text != s.context
    facts.from_text(s, text, was_read)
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
    places.complete(s, text if was_read else "")
    event = EVENT_DATES.search(text or "") if s.preset_area == "summer_schools" else None
    event = [_iso(*event.groups()[:3]), _iso(*event.groups()[3:])] if event else None
    _event_dates(s, event)
    _degree_hint(s)
    _entry_hint(s)
    # Konnte eine früher gelesene Anzeige diesmal nicht gelesen werden, bleibt ihr alter Eintrag stehen
    # und sie ist im nächsten Lauf wieder dran.
    if was_read or s.key not in store:
        entry = facts.to_cache(s, text, was_read, CACHE_VERSION, today.isoformat())
        entry["wr"] = WORK_RULES
        entry["bd"] = 1  # Wirtschafts- oder Designstudium geprüft (Stand 19.12.2026)
        entry["nl"] = 1  # verlangte Muttersprache und Notruf-Leitstelle geprüft (Stand 19.12.2026)
        entry["tl"] = 1  # Lehrkraft an einer Schule in NL oder BE geprüft (Stand 20.12.2026)
        entry["gp"] = 1  # Gehalt ohne abgeschnittene Beträge (Stand 23.12.2026)
        entry["dg"] = 5  # verlangter Abschluss ohne Datenschutzhinweis, Bachelor reicht, Abkürzungen beenden keinen Satz, lange Fachlisten bis zum Ende (Stand 30.12.2026)
        entry["dy"] = 1  # Jahr der Frist mit den übrigen Daten der Anzeige verglichen (Stand 28.12.2026)
        entry["on"] = 1  # auch die Ausschreibung hinter einer kurzen Meldung gelesen (Stand 28.12.2026)
        entry["ph"] = 1  # Promotion, Muttersprache und unbezahlte Arbeit nur, wo die Anzeige sie nennt (Stand 28.12.2026)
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
