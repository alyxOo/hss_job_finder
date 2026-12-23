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
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Comment, Tag

from ..countries import CODE_TO_NAME, code_from_text
from ..model import Job, normalize_text
from ..net import Blocked, Net

log = logging.getLogger(__name__)

# Linktexte ohne eigenen Inhalt. Dann zählt der Text drumherum.
MEANINGLESS = re.compile(
    r"^(zur\s+\w*ausschreibung|ausschreibung|mehr|mehr\s+info\w*|weiter\w*|hier|details?|"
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


def candidates(html: str, base_url: str) -> list[tuple[str, str, str]]:
    """Liefert (Titel, URL, Kontext) für jeden Link und jede Überschrift."""
    soup = BeautifulSoup(html, "lxml")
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
    for el in soup.find_all(lambda t: isinstance(t, Tag) and t.attrs is not None and MENU.search(
            " ".join(t.get("class") or []) + " " + str(t.get("id") or "") + " " + str(t.get("role") or ""))):
        if el.name not in ("html", "body", "main") and not getattr(el, "decomposed", False):
            el.decompose()
    main = soup.find("main") or soup.body or soup

    outcome: list[tuple[str, str, str]] = []
    for a in main.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue  # "#..." sind Sprungmarken innerhalb der Seite ("Auf dieser Seite")
        link_text = normalize_text(a.get_text(" ")) or normalize_text(a.get("title", ""))
        environment = _container_text(a)
        if not link_text or MEANINGLESS.match(link_text) or len(link_text) < 6:
            if not environment:
                continue
            title = normalize_text(environment.replace(link_text, "")) if link_text else environment
        else:
            title = link_text
            # "<b>DaF Praktikum</b> an der Uni X <a>Zur Ausschreibung</a>" ist oben
            # abgedeckt. Hier: Linktext ist der Titel, die Umgebung ergänzt.
        outcome.append((title[:220], urljoin(base_url, href), environment or title))

    for h in main.find_all(["h2", "h3", "h4"]):
        title = normalize_text(h.get_text(" "))
        if len(title) < 6:
            continue
        # Text nach der Überschrift bis zur nächsten Überschrift
        parts, link = [], ""
        for neighbour in h.next_elements:
            if isinstance(neighbour, Tag) and neighbour.name in ("h2", "h3", "h4") and neighbour is not h:
                break
            if isinstance(neighbour, Tag) and neighbour.name == "a" and neighbour.get("href") and not link:
                link = urljoin(base_url, neighbour["href"])
            if isinstance(neighbour, str):
                parts.append(neighbour)
            if sum(len(t) for t in parts) > 600:
                break
        context = normalize_text(" ".join(parts))
        url = link if link and link.lower().endswith(".pdf") else f"{base_url}#{_anchor(title)}"
        outcome.append((title[:220], url, context))

    seen, unique = set(), []
    for title, url, context in outcome:
        k = title.lower()
        if k not in seen:
            seen.add(k)
            unique.append((title, url, context))
    # Zwischenüberschriften wie "Stellenangebote (PDF-Downloads):" sind keine Stellen
    return [x for x in unique if not HEADING.search(x[0])]


HEADING = re.compile(r"^(aktuelle\s+|offene\s+|unsere\s+|freie\s+)?(stellenangebote?|stellenausschreibung(?:en)?|stellenanzeigen?|"
                     r"ausschreibung(?:en)?|jobs|karriere)\b[^–-]{0,30}:?$", re.I)


def clean_title(title: str) -> str:
    """Manche Seiten wiederholen den Titel im Linktext ("Bibliothekar*in (m/w/d) Bibliothekar*in (m/w/d) Universität ...").
    Dann bleibt nur der erste Titel. Ein Doppelpunkt am Ende (Überschrift vor einer Liste) fällt weg."""
    title = title.rstrip().rstrip(":").rstrip()
    words = title.split()
    for n in range(len(words) // 2, 1, -1):
        if words[:n] == words[n:2 * n]:
            return " ".join(words[:n])
    return title


def jobs_from_page(html: str, url: str, source: str, trusted: bool = False,
                      country: str = "", area: str = "") -> list[Job]:
    return [Job(source=source, title=clean_title(t), url=u, context=k, country=country, preset_area=area,
                   trusted=trusted, require_job_word=True)
            for t, u, k in candidates(html, url)]


def jobs_from_links(html: str, url: str, source: str, link_contains: str, trusted: bool = False,
                    country: str = "", area: str = "", link_selector: str = "") -> list[Job]:
    """Für Stellenbörsen mit festem Adressmuster: nur Links, deren Adresse link_contains enthält.
    Der Linktext ist der Titel, eingebettete Stilangaben werden vorher entfernt."""
    from urllib.parse import urljoin
    soup = BeautifulSoup(html, "lxml")
    for el in soup.find_all(["style", "script", "noscript", "svg"]):  # auch aus dem Kontext der Karten
        el.decompose()
    found, seen = [], set()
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
        label = "" if TECHNICAL_NAME.match(label) else label
        title = label or (normalize_text(heading.get_text(" ")) if heading else "") or END_NOTE.sub("", text)
        title = FILE_NUMBER.sub("", without_articles(CARD_DETAILS.sub("", CARD_PREFIX.sub("", title))))
        title = READ_MORE.sub("", title)  # telc: title="Mehr erfahren Redakteur Testentwicklung (m/w/d)"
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
        target = urljoin(url, a["href"])
        if "?" not in link_contains:
            target = target.split("?")[0]
        lead = LEADING_DATE.match(title)  # "19.11.2026 Lehrkraft (m/w/d) in Radolfzell" (Kolping): Datum gehört nicht zum Titel
        title = title[lead.end():] if lead else title
        if len(title) < 6 or target in seen or GENERIC_LINK.match(title):
            continue
        seen.add(target)
        context = text if text != title and not view else ""
        employer = date_text = ""
        if not context:
            # Tabellen- und Listenzeilen (Umantis), Karten (Jobware) und Kacheln (Klett): Ort und Art stehen
            # neben dem Link in derselben Zeile
            row = card if card is not None else a.find_parent(["tr", "li", "article"])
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
        if lead and not date_text:
            date_text = f"{lead.group(3)}-{int(lead.group(2)):02d}-{int(lead.group(1)):02d}"
        if not place and re.search(r"\.(?:personio|onlyfy)\.", url) and text.startswith(title):
            m = PERSONIO_PLACE.match(text[len(title):].strip())
            place = m.group(1).strip() if m else ""
        found.append(Job(source=source, title=title[:200], url=target, country=country, preset_area=area, trusted=trusted,
                         context=context[:600], place=place, employer=employer, date_text=date_text))
    return found


# Personio und onlyfy zeigen hinter dem Titel Ort und Vertragsart: "Stuttgart Teilzeit Freelancing", "Leiden | Teilzeit Details"
PERSONIO_PLACE = re.compile(r"^((?:[A-ZÄÖÜ][\wäöüß./()-]*|am|an|der|im|ob)(?:,?\s(?:[A-ZÄÖÜ][\wäöüß./()-]*|am|an|der|im|ob)){0,4}?)\s*[·,|]?\s*"
                            r"(?=Vollzeit|Teilzeit|Voll-|Freelanc|Festanstellung|Praktikum|Werkstudent|Aushilfe|Minijob|Permanent|Full|Part|Befristet)")
LEADING_DATE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(20\d\d)\s+(?=\S)")
# Themenlisten von Foren: "20.07.26 13:53" in der Zeile
FORUM_LINK = re.compile(r"read\.php|viewtopic\.php|showthread\.php")
FORUM_DATE = re.compile(r"\b(\d{2})\.(\d{2})\.(\d{2})\s+\d{1,2}:\d{2}\b")
# Link einer Karte, der den Titel in Anführungszeichen nennt: 'Job "Lehrkraft DaF (m/w/d)" ansehen' (Jobware)
VIEW_LINK = re.compile(r'^(?:job|stelle|stellenangebot|stellenanzeige)\s+["„“»«](.+)["“”«»]\s+(?:ansehen|anzeigen|öffnen)$', re.I)


# Name aus dem Redaktionssystem statt eines Titels: title="Interamt_Link_Title" (BAMF)
TECHNICAL_NAME = re.compile(r"^\w+_\w+$")
# Linktexte, die nichts über die Stelle sagen. Der Titel steht dann daneben.
NO_TITLE = re.compile(r"^(?:(?:hier\s+)?mehr(?:\s+(?:lesen|erfahren|infos?|informationen|dazu))?|weiter(?:lesen)?|details?|"
                      r"(?:link\s+)?zu[rm]?\s+(?:stellenausschreibung|stellenanzeige|stellenangebot|ausschreibung|anzeige|stelle|job)|"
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
        head = el.find(heads)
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
    # "/stellen/aktuelle/wiss-volontaer-m/w/d-kennziffer-26-39/" -> "Wiss Volontaer (m/w/d) Kennziffer 26 39"
    slug = a["href"].split("?")[0].partition(link_contains)[2].strip("/").replace("/", "-")
    if len(slug) < 6:
        slug = a["href"].split("?")[0].rstrip("/").rsplit("/", 1)[-1]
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
    """Karten mit eigenen Feldern (Glassdoor): Arbeitgeber, Ort, Gehalt und Kurzbeschreibung. Steht unter dem Titel
    "Arbeitgeber | Ort" (service.bund.de), werden beide getrennt."""
    def field(css: str) -> str:
        el = row.select_one(css)
        return normalize_text(el.get_text(" ")) if el is not None else ""
    employer = employer or field('[class*="EmployerName"]')
    place = place or field('[data-test="emp-location"]')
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
ARTICLE = re.compile(r"^(?:mehrere|einen?|ein)\s+(?=[A-ZÄÖÜ])")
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
        iso = re.match(r"\s*(\d{4}-\d{2}-\d{2})", day.get_text()) if day is not None else None
        found.append(Job(source=source, title=title[:220], url=link, context=context[:1500] or title, employer=employer,
                         date_text=iso.group(1) if iso else "", country=country, preset_area=area, trusted=trusted))
    return found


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
    soup = BeautifulSoup(html, "lxml")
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


def split_employer_title(s: Job, today: date) -> None:
    """Trennt "Arbeitgeber: Titel, Frist". Eine Frist ohne Jahr meint den nächsten solchen Tag."""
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


def watch(net: Net, entry_cfg: dict, state: dict, today: date | None = None) -> list[Job]:
    """Eine Seite aus der Konfiguration lesen.

    modus "eintraege" (Standard): einzelne Stellen aus der Seite holen.
    modus "aenderung": nur melden, wenn sich der Text der Seite geändert hat,
    etwa bei Programmseiten, die einmal im Jahr eine Ausschreibung bekommen.
    """
    url, name = entry_cfg["url"], entry_cfg.get("name") or entry_cfg["url"]
    html = net.text(url)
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
        found = read(html, url)
        # more_pages: Folgeseiten ?page=1, ?page=2 … lesen, bis eine Seite nichts Neues bringt
        urls = {s.url for s in found}
        start = int(entry_cfg.get("page_start", 1))  # BKA zählt ab 1, die erste Folgeseite ist dort ?page=2
        for i in range(start, start + int(entry_cfg.get("more_pages", 0)) - 1):
            # page_param/page_step: andere Zählweise, etwa ?start=20, ?start=40 (Berliner Karriereportal)
            param, step = entry_cfg.get("page_param", "page"), int(entry_cfg.get("page_step", 1))
            page = f"{url}{'&' if '?' in url else '?'}{param}={i * step}"
            try:
                next_html = net.text(page)
            except requests.HTTPError as error:
                if error.response is not None and error.response.status_code in (404, 410):
                    break  # hinter der letzten Seite (Stadt Stuttgart)
                raise
            more = [s for s in read(next_html, page) if s.url not in urls]
            if not more:
                break
            urls |= {s.url for s in more}
            found += more
    else:
        found = jobs_from_page(html, url, name, bool(entry_cfg.get("trusted")),
                               entry_cfg.get("country", ""), entry_cfg.get("area", ""))
    if entry_cfg.get("skip_titles"):  # z. B. Stellengesuche in einer Jobbörse
        skip = re.compile(entry_cfg["skip_titles"], re.I)
        found = [s for s in found if not skip.search(s.title)]
    for s in found:
        if entry_cfg.get("employer_in_title"):
            split_employer_title(s, today or date.today())
        fill_from_source(s, entry_cfg)
        s.field = entry_cfg.get("field", "")  # field: geo, Seiten für die Kulturgeographie
        # read_ads: false (Glassdoor, service.bund.de): nur die Suchseite abrufen, nicht jede Anzeige.
        # Der Kurztext der Karte gilt als Anzeigentext, damit niemand die Anzeige selbst abruft.
        if entry_cfg.get("read_ads") is False:
            s.description = s.description or s.context or s.title
    return found
