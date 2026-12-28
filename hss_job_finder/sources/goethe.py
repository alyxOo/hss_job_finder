"""Goethe-Institut: zentrale Stellenliste und Karriereseiten der Länder.

Die zentrale Liste (goethe.de/de/kar/ovr.cfm) enthält die Stellen als JSON im
HTML ("jobPostingList"). Sie zeigt aber nur München, die Institute in
Deutschland und ausgewählte Stellen im Ausland. Lehrkraftstellen stehen fast
immer auf den Karriereseiten der Länder (goethe.de/ins/<land>/de/ueb/kar.html).
Diese Seiten haben kein festes Format und laufen deshalb über den
Seitenbeobachter.
"""
from __future__ import annotations

import json
import logging
import random
import re
import sys
import time

from collections.abc import Callable
from datetime import date
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .. import filters as job_filter
from ..model import Job, normalize_text
from ..net import Blocked, Net, is_gone
from . import pages

log = logging.getLogger("hss_job_finder.goethe")

BASE = "https://www.goethe.de"
CENTRAL = BASE + "/de/kar/ovr.cfm"
DETAIL = BASE + "/de/kar/ovr/jpd.cfm"
COUNTRY_PATHS = ("/ins/{cc}/de/ueb/kar.html", "/ins/{cc}/de/uun/kar.html", "/ins/{cc}/de/m/ueb/kar.html")
RESEARCH_AFTER_DAYS = 30
GONE_DAYS = 30          # so lange fragt das Tool eine gelöschte Seite nicht wieder ab
MAX_SUBPAGES = 5        # Unterseiten pro Land, denen gefolgt wird
MAX_PARTNER_PAGES = 30     # Partnerseiten pro Unterseite
RNG = random.Random()      # Reihenfolge der Länderseiten (im Test mit festem Startwert)

# Karriereseiten, die im Menü "Land auswählen" fehlen (geprüft am 13.12.2026)
# Stand des Menüs "Land auswählen" auf goethe.de/de/kar/ovr.cfm am 13.12.2026 (84 Einträge, Oman und VAE
# teilen sich eine Seite). Wird genutzt, wenn die zentrale Seite nicht abrufbar ist und noch keine
# Liste im Merkzettel steht, damit die Länderseiten trotzdem gelesen werden.
DEFAULT_MENU: list[tuple[str, str]] = [
    ("Ägypten", "eg/de/ueb/kar.html"),
    ("Algerien", "dz/de/ueb/kar.html"),
    ("Angola", "ao/de/ueb/kar.html"),
    ("Argentinien", "ar/de/ueb/kar.html"),
    ("Äthiopien", "et/de/ueb/kar.html"),
    ("Australien", "au/de/ueb/kar.html"),
    ("Bangladesch", "bd/de/ueb/kar.html"),
    ("Belgien", "be/de/ueb/kar.html"),
    ("Bosnien-Herzegowina", "ba/de/ueb/aus.html"),
    ("Brasilien", "br/de/ueb/kar.html"),
    ("Bulgarien", "bg/de/ueb/kar.html"),
    ("Burkina Faso", "bf/de/ueb/sta.html"),
    ("Chile", "cl/de/ueb/kar.html"),
    ("China", "cn/de/ueb/kar.html"),
    ("Côte d'Ivoire", "ci/de/ueb/kar.html"),
    ("Dänemark", "dk/de/ueb/kar.html"),
    ("Demokratische Republik Kongo", "cd/de/ueb/kar.html"),
    ("Deutschland", "de/de/uun/job.html"),
    ("Estland", "ee/de/ueb/kar.html"),
    ("Finnland", "fi/de/ueb/kar.html"),
    ("Georgien", "ge/de/ueb/kar.html"),
    ("Griechenland", "gr/de/ueb/kar.html"),
    ("Großbritannien", "gb/de/ueb/kar.html"),
    ("Indien", "in/de/ueb/kar.html"),
    ("Indonesien", "id/de/ueb/kar.html"),
    ("Irland", "ie/de/ueb/kar.html"),
    ("Israel", "il/de/ueb/kar.html"),
    ("Italien", "it/de/ueb/kar.html"),
    ("Japan", "jp/de/ueb/kar.html"),
    ("Jordanien", "jo/de/ueb/kar.html"),
    ("Kamerun", "cm/de/ueb/kar.html"),
    ("Kanada", "ca/de/ueb/kar.html"),
    ("Kasachstan", "kz/de/ueb/kar.html"),
    ("Kenia", "ke/de/ueb/kar.html"),
    ("Kolumbien", "co/de/ueb/kar.html"),
    ("Korea", "kr/de/uun/kar.html"),
    ("Kroatien", "hr/de/ueb/kar.html"),
    ("Lettland", "lv/de/uun/kar.html"),
    ("Libanon", "lb/de/ueb/kar.html"),
    ("Litauen", "lt/de/ueb/kar.html"),
    ("Malaysia", "my/de/ueb/kar.html"),
    ("Marokko", "ma/de/ueb/kar.html"),
    ("Mexiko", "mx/de/ueb/kar.html"),
    ("Myanmar", "mm/de/ueb/kar.html"),
    ("Namibia", "na/de/ueb/kar.html"),
    ("Neuseeland", "nz/de/ueb/kar.html"),
    ("Niederlande", "nl/de/ueb/kar.html"),
    ("Nigeria", "ng/de/ueb/kar.html"),
    ("Nordmazedonien", "mk/de/ueb/kar.html"),
    ("Norwegen", "no/de/ueb/kar.html"),
    ("Oman", "ae/de/ueb/kar.html"),
    ("Pakistan", "pk/de/ueb/kar.html"),
    ("Palästinensische Gebiete", "ps/de/ueb/kar.html"),
    ("Peru", "pe/de/ueb/kar.html"),
    ("Philippinen", "ph/de/ueb/kar.html"),
    ("Polen", "pl/de/sta/war/ueb/kar.html"),
    ("Portugal", "pt/de/ueb/kar.html"),
    ("Ruanda", "rw/de/ueb/kar.html"),
    ("Rumänien", "ro/de/ueb/kar.html"),
    ("Saudi-Arabien", "sa/de/ueb/kar.html"),
    ("Schweden", "se/de/ueb/kar.html"),
    ("Senegal", "sn/de/ueb/kar.html"),
    ("Serbien", "cs/de/ueb/kar.html"),
    ("Singapur", "sg/de/ueb/kar.html"),
    ("Slowakische Republik", "sk/de/ueb/kar.html"),
    ("Slowenien", "si/de/ueb/kar.html"),
    ("Spanien", "es/de/ueb/kar.html"),
    ("Sri Lanka", "lk/de/ueb/kar.html"),
    ("Südafrika", "za/de/ueb/kar.html"),
    ("Sudan", "su/de/ueb/kar.html"),
    ("Taipeh", "tw/de/ueb/kar.html"),
    ("Tansania", "ts/de/ueb/kar.html"),
    ("Thailand", "th/de/ueb/kar.html"),
    ("Togo", "tg/de/ueb/kar.html"),
    ("Tschechische Republik", "cz/de/ueb/kar.html"),
    ("Tunesien", "tn/de/ueb/kar.html"),
    ("Türkei", "tr/de/ueb/kar.html"),
    ("Ungarn", "hu/de/ueb/kar.html"),
    ("Uruguay", "uy/de/ueb/kar.html"),
    ("USA", "us/de/ueb/kar.html"),
    ("Usbekistan", "uz/de/ueb/kar.html"),
    ("Venezuela", "ve/de/ueb/kar.html"),
    ("Vereinigte Arabische Emirate", "ae/de/ueb/kar.html"),
    ("Vietnam SR", "vn/de/ueb/kar.html"),
]


def default_menu() -> dict[str, dict]:
    html = "".join(f'<a href="/ins/{path_part}">{name}</a>' for name, path_part in DEFAULT_MENU)
    return parse_country_menu(html)


EXTRA_PAGES: dict[str, dict] = {
    "fr": {"name": "Frankreich", "url": BASE + "/ins/fr/de/ueb/kar.html"},
}

# ISO 3166-1 alpha-2. Die Goethe-Adressen folgen diesen Kürzeln.
ISO_COUNTRIES = (
    "ad ae af ag al am ao ar at au az ba bd be bf bg bh bi bj bn bo br bs bt bw by bz ca cd cf cg "
    "ch ci cl cm cn co cr cu cv cy cz dj dk dm do dz ec ee eg er es et fi fj fr ga gb gd ge gh gm "
    "gn gq gr gt gw gy hk hn hr ht hu id ie il in iq ir is it jm jo jp ke kg kh km kn kp kr kw kz "
    "la lb lc li lk lr ls lt lu lv ly ma mc md me mg mk ml mm mn mo mr mt mu mv mw mx my mz na ne "
    "ng ni nl no np nz om pa pe pg ph pk pl ps pt py qa ro rs ru rw sa sb sc sd se sg si sk sl sn "
    "so sr ss sv sy sz td tg th tj tl tm tn tr tt tw tz ua ug us uy uz ve vn ye za zm zw"
).split()


def parse_central(html: str) -> list[Job]:
    marker = html.find('"jobPostingList"')
    if marker < 0:
        raise ValueError("Goethe-Zentrale: jobPostingList nicht gefunden, Seitenaufbau geändert?")
    start = html.index("[", marker)
    raw = html[start:].replace('\\"', '"') if html[start + 1:start + 3] == '\\"' else html[start:]
    listing, _ = json.JSONDecoder().raw_decode(raw)
    detail = DETAIL
    m = re.search(r'"detailPageLink"\s*:\s*"([^"]+)"', html)
    if m:
        detail = m.group(1)
    postings = []
    for job in listing:
        haufe = job.get("jobposting_haufe_id") or job.get("jobposting_id")
        country = (job.get("jobposting_country") or "").upper()
        place = job.get("jobposting_location") or ""
        postings.append(Job(
            source="Goethe-Institut (Zentrale)",
            title=job.get("jobposting_job_title", ""),
            url=f"{detail}?job_id={haufe}",
            employer="Goethe-Institut",
            place=place,
            country="" if country in ("", "DE") else (place.split(",")[-1].strip() or country),
            date_text=f"Beginn {job.get('jobposting_entry_date', '')}".strip(),
            context=job.get("jobposting_org_code_label") or job.get("jobposting_org_code") or "",
            trusted=True, preset_area="daf",
        ))
    return postings


class Gone(Exception):
    """Diese Seite gibt es nicht mehr."""


def _days_since(day: str) -> int:
    return (date.today() - date.fromisoformat(day)).days


def _open(net: Net, url: str, gone: dict[str, str]) -> str:
    """Liest eine Seite. Gelöschte merkt sich das Tool in gone, denn goethe.de erlaubt nur wenige Abrufe je Lauf, und eine
    gelöschte Länderseite stand sonst bei jedem Lauf wieder an erster Stelle (Hinweis vom 28.12.2026)."""
    if url in gone:
        raise Gone(url)
    try:
        return net.text(url)
    except requests.HTTPError as e:
        if not is_gone(e):
            raise
        gone[url] = date.today().isoformat()
        raise Gone(url) from e


# "Karriere mit Deutsch" wirbt fürs Deutschlernen und ist keine Stellenseite
CAREER_LINK = re.compile(r"(?:karriere(?!\s+mit)|jobs?|stellen(?:angebote|ausschreibungen|markt)?|offene\s+stellen|arbeiten\s+(?:am|beim|bei))\b", re.I)


def career_links(html: str, page_url: str, cc: str) -> list[str]:
    """Links einer Seite, die nach der Karriereseite des Landes klingen. Die der Institute (/sta/<ort>/) liest read_institutes."""
    found = []
    for a in BeautifulSoup(html, "lxml").select("a[href]"):
        url = urljoin(page_url, a["href"].strip()).split("#")[0]
        if f"/ins/{cc}/" in url and "/sta/" not in url and url not in found and CAREER_LINK.match(normalize_text(a.get_text(" "))):
            found.append(url)
    return found


def career_page(net: Net, stored: dict, cc: str, address: str) -> tuple[str, str, bool]:
    """Adresse und HTML der Karriereseite eines Landes.

    Gibt es sie nicht mehr, steht die neue Adresse oft auf der Seite darüber ("Über uns", .../ueb/kar.html -> .../ueb.html). Sonst
    kommt diese zurück, mit False, denn sie führt noch zu den Instituten des Landes, die eigene Karriereseiten haben."""
    gone, moved = stored.setdefault("gone", {}), stored.setdefault("moved", {})
    try:
        return moved.get(address, address), _open(net, moved.get(address, address), gone), True
    except Gone:
        moved.pop(address, None)
    above = address.rsplit("/", 1)[0] + ".html"
    try:
        html = _open(net, above, gone)
    except Gone:
        return above, "", False
    for url in career_links(html, above, cc):
        try:
            page = _open(net, url, gone)
        except Gone:
            continue
        moved[address] = url
        return url, page, True
    return above, html, False


def outdated_name(stored: dict) -> Callable[[str], bool]:
    """Sagt, ob eine Quelle ein Land unter einem Namen nennt, den das Menü nicht mehr kennt ("Goethe-Institut Südkorea" statt
    "Goethe-Institut Korea"). Ihre Einträge ersetzt kein Lauf mehr, deshalb fallen sie weg."""
    countries = [*(stored.get("menu") or default_menu()).values(), *EXTRA_PAGES.values()]
    known = {"Goethe-Institut (Zentrale)", "Goethe-Institut Deutschland"} | {f"Goethe-Institut {e['name']}" for e in countries}
    # Mit thorough kommen Länder ohne Eintrag im Menü dazu, ihre Namen stehen erst auf der Seite selbst
    return lambda source: source.startswith("Goethe-Institut") and source not in known and not stored.get("found")


def find_country_pages(net: Net, codes: list[str]) -> dict[str, str]:
    """Prüft für jedes Land, unter welcher Adresse die Karriereseite liegt."""
    found = {}
    for nr, cc in enumerate(codes, 1):
        if nr % 25 == 0 or nr == len(codes):
            print(f"  Goethe-Länderseiten: {nr}/{len(codes)} geprüft, {len(found)} gefunden", file=sys.stderr)
        for path_part in COUNTRY_PATHS:
            url = BASE + path_part.format(cc=cc)
            try:
                response = net.get(url, allow_redirects=True)
            except Blocked:
                raise
            except requests.HTTPError:
                continue
            except requests.RequestException as errors:
                log.info("Goethe %s: %s", cc, errors)
                continue
            if f"/ins/{cc}/" in response.url:
                found[cc] = response.url
                break
    log.info("Goethe: %d Länderseiten gefunden", len(found))
    return found


def _country_name(html: str, cc: str) -> str:
    m = re.search(r"<title>([^<]+)</title>", html)
    if m:
        parts = [t.strip() for t in re.split(r"\s[-|–]\s", m.group(1)) if t.strip()]
        if parts:
            return parts[-1].replace("Goethe-Institut", "").strip() or cc.upper()
    return cc.upper()


def _main_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for name in ("script", "style", "noscript", "nav", "footer", "form"):
        for el in soup.find_all(name):
            el.decompose()
    main = soup.find("main") or soup.body or soup
    return normalize_text(main.get_text(" "))


def follow_subpages(net: Net, candidates: list[tuple[str, str, str]], page_url: str, cc: str,
                       country: str, source: str) -> list[Job]:
    """Folgt DaF-Unterseiten, die auf der Karriereseite nur als Teaser stehen.

    Beispiel Mexiko: "Neue Wege gehen" führt zu einer Übersicht mit
    Partnerinstituten, jedes mit eigener Daueranzeige für DaF-Lehrkräfte.
    Gefolgt wird nur Links innerhalb von goethe.de/ins/<land>/, deren Text
    oder Umgebung eindeutig DaF-Bezug hat und die nicht schon selbst eine
    Stelle sind.
    """
    prefix = f"/ins/{cc}/"
    postings: list[Job] = []
    followed: set[str] = set()
    for title, url, context in candidates:
        if len(followed) >= MAX_SUBPAGES:
            break
        address = url.split("#")[0]
        if (prefix not in address or address.lower().endswith(".pdf") or address in followed
                or address.rstrip("/") == page_url.rstrip("/")):
            continue
        sample = Job(source=source, title=title, url=url, context=context, country=country,
                       trusted=True, require_job_word=True)
        if job_filter.score(sample):
            continue  # ist schon selbst eine Stelle
        if job_filter.NOT_A_JOB.match(title.strip(" :.!")):
            continue
        if not any(m.search(f"{title} {context}") for m in job_filter.STRONG):
            continue
        followed.add(address)
        try:
            html = net.text(address)
        except Blocked:
            raise
        except Exception as e:  # noqa: BLE001
            log.info("Goethe %s: Unterseite %s nicht lesbar: %s", cc, address, e)
            continue
        intro = _main_text(html)
        postings.append(Job(source=source, title=title, url=address, country=country,
                              context=f"Daueranzeige: {intro}", trusted=True, preset_area="daf",
                              description=intro))
        # Partnerseiten liegen eine Ebene tiefer: .../nwg.html -> .../nwg/que.html
        deeper = address.rsplit(".html", 1)[0] + "/"
        names: dict[str, str] = {}
        for t2, u2, _ in pages.candidates(html, address):
            u2 = u2.split("#")[0]
            if u2.startswith(deeper) and not u2.lower().endswith(".pdf") and len(t2) >= 4:
                if u2 not in names or len(t2) < len(names[u2]):
                    names[u2] = t2
        for u2, name in list(names.items())[:MAX_PARTNER_PAGES]:
            try:
                partner = _main_text(net.text(u2))
            except Blocked:
                raise
            except Exception as e:  # noqa: BLE001
                log.info("Goethe %s: Partnerseite %s nicht lesbar: %s", cc, u2, e)
                partner = intro
            postings.append(Job(source=source, title=f"{name} ({title})", url=u2, place=name, country=country,
                                  context=f"Daueranzeige: {partner}", trusted=True, preset_area="daf",
                                  description=partner if partner != intro else ""))
    return postings


MAX_INSTITUTES = 15   # Institutsseiten pro Land
INSTITUTE = re.compile(r"/ins/([a-z]{2})/([a-z]{2})/sta/([a-z]{3})(?:/|\.html)")
INSTITUTE_NAME = re.compile(r"Goethe-Institut(?:\s*/\s*Max Mueller Bhavan)?\s+(.+)$")


def institute_pages(html: str, page_url: str, cc: str) -> dict[str, str]:
    """Karriereseiten der Institute eines Landes: {adresse: ort}.

    Die Länderseiten verlinken die Institute nicht immer mit der aktuellen Seite (Indien am 18.12.2026:
    Kolkata mit kar-alt.html, die echte Seite kar.html hat die Stellen). Deshalb zählt jeder Link in den
    Bereich eines Instituts (/ins/<land>/<sprache>/sta/<ort>/), gelesen wird immer dessen Seite ueb/kar.html.
    """
    soup = BeautifulSoup(html, "lxml")
    found: dict[str, str] = {}
    for a in soup.select("a[href]"):
        url = urljoin(page_url, a["href"].strip())
        m = INSTITUTE.search(url)
        if not m or m.group(1) != cc:
            continue
        career = f"{BASE}/ins/{m.group(1)}/{m.group(2)}/sta/{m.group(3)}/ueb/kar.html"
        if career.rstrip("/") == page_url.split("#")[0].rstrip("/"):
            continue
        hit = INSTITUTE_NAME.search(normalize_text(a.get_text(" ")))
        name = hit.group(1).strip() if hit else ""
        if not found.get(career):
            found[career] = name
    return found


def read_institutes(net: Net, html: str, page_url: str, cc: str, country: str, source: str, gone: dict[str, str]) -> list[Job]:
    """Liest die Karriereseiten der Institute eines Landes (Kolkata, Chennai ...) und ordnet ihre Stellen dem Ort zu."""
    postings: list[Job] = []
    for career, name in list(institute_pages(html, page_url, cc).items())[:MAX_INSTITUTES]:
        try:
            page = _open(net, career, gone)
        except Blocked:
            raise
        except Gone:  # die Adresse ist nach dem Muster der übrigen gebildet, nicht jedes Institut hat so eine Seite
            continue
        except Exception as e:  # noqa: BLE001
            log.info("Goethe %s: Institutsseite %s nicht lesbar: %s", cc, career, e)
            continue
        place = name or _institute_name(page)
        for p in pages.jobs_from_page(page, career, source, trusted=True, country=country, area="daf"):
            p.place = p.place or place
            postings.append(p)
    return postings


def _institute_name(html: str) -> str:
    m = re.search(r"<title>([^<]+)</title>", html)
    if m:
        for part in re.split(r"\s[-|–]\s", m.group(1)):
            hit = INSTITUTE_NAME.search(part.strip())
            if hit:
                return hit.group(1).strip()
    return ""


def parse_country_menu(html: str) -> dict[str, dict]:
    """Liest das Menü "Land auswählen" der zentralen Stellenseite.

    Liefert {kürzel: {"name": ..., "url": ...}}. Die Kürzel sind nicht immer
    ISO (Serbien cs, Sudan su, Tansania ts), die Pfade nicht immer kar.html
    (Polen /ins/pl/de/sta/war/ueb/kar.html). Deshalb gilt die Adresse aus
    dem Menü. Zeigen zwei Länder auf dieselbe Seite (Oman und VAE), zählt sie einmal.
    """
    soup = BeautifulSoup(html, "lxml")
    countries: dict[str, dict] = {}
    seen: set[str] = set()
    for a in soup.select('a[href*="/ins/"]'):
        url = urljoin(BASE, a["href"].strip())
        m = re.search(r"/ins/([a-z]{2})/", url)
        name = normalize_text(a.get_text(" "))
        if not m or not name or url in seen:
            continue
        seen.add(url)
        cc = m.group(1)
        if cc in countries:  # zweites Land auf anderer Seite desselben Kürzels
            cc = f"{cc}-{len(countries)}"
        countries[cc] = {"name": name, "url": url}
    return countries


def _page_list(net: Net, cfg: dict, state: dict, central_html: str | None,
                 refresh: bool, errors: list[str]) -> dict[str, dict]:
    stored = state.setdefault("goethe", {})
    listing: dict[str, dict] = {}
    # Ist die zentrale Seite nicht abrufbar (Grund steht schon unter "Goethe-Zentrale"),
    # gilt die zuletzt gespeicherte Länderliste, sonst der Stand vom 13.12.2026
    if central_html:
        try:
            menu = parse_country_menu(central_html)
        except Exception as e:  # noqa: BLE001
            menu = {}
            errors.append(f"Goethe-Ländermenü: {e}")
        if menu:
            stored["menu"] = menu
        else:
            errors.append("Goethe-Ländermenü auf der zentralen Seite nicht gefunden (Seitenaufbau geändert?), "
                          "nutze die gespeicherte Länderliste")
    listing.update(stored.get("menu") or default_menu())
    # Länder mit Karriereseite, die im Menü fehlen
    for cc, entry_cfg in EXTRA_PAGES.items():
        if not any(e["url"] == entry_cfg["url"] for e in listing.values()):
            listing.setdefault(cc, entry_cfg)
    # Optional: alle ISO-Kürzel durchprobieren
    if cfg.get("thorough"):
        old = time.time() - stored.get("searched_at", 0) > RESEARCH_AFTER_DAYS * 86400
        if refresh or old or "found" not in stored:
            print("  Goethe: prüfe alle Länderkürzel, das dauert etwa 10 Minuten", file=sys.stderr)
            pending = [c for c in ISO_COUNTRIES if c not in listing]
            try:
                stored["found"] = find_country_pages(net, pending)
                stored["searched_at"] = time.time()
            except Blocked as e:
                errors.append(f"Goethe-Ländersuche abgebrochen: {e}")
        for cc, url in (stored.get("found") or {}).items():
            if not any(e["url"] == url for e in listing.values()):
                listing.setdefault(cc, {"name": "", "url": url})
    choice = cfg.get("countries", "auto")
    if choice not in (None, "auto", "alle"):
        chosen = {str(c).lower() for c in choice}
        listing = {cc: e for cc, e in listing.items() if cc.split("-")[0] in chosen}
    return listing


def search(net: Net, cfg: dict, state: dict, refresh: bool = False) -> tuple[list[Job], list[str]]:
    postings: list[Job] = []
    errors: list[str] = []
    central_html = None
    done = getattr(net, "done", set())  # ganz gelesene Quellen, für das Browser-Skript (keep_blocked)
    try:
        central_html = net.text(CENTRAL)
        if cfg.get("central", True):
            postings += parse_central(central_html)
            done.add("Goethe-Institut (Zentrale)")
    except Exception as e:  # noqa: BLE001  eine kaputte Quelle soll den Lauf nicht stoppen
        errors.append(f"Goethe-Zentrale: {e}")

    if not cfg.get("country_pages", True):
        return postings, errors

    listing = _page_list(net, cfg, state, central_html, refresh, errors)
    # Länderseiten in zufälliger Reihenfolge (gewünscht am 16.12.2026), aber die Seiten, die am längsten nicht
    # gelesen wurden, zuerst. goethe.de sperrte das Browser-Skript am 16.12.2026 nach 60 von 84 Länderseiten. So kommen
    # über mehrere Läufe alle Länder an die Reihe. read_run: in welchem Lauf eine Seite zuletzt gelesen wurde.
    stored = state.setdefault("goethe", {})
    stored.pop("read_at", None)  # Zeitstempel aus der ersten Fassung vom 16.12.2026
    gone = stored["gone"] = {url: day for url, day in stored.get("gone", {}).items() if _days_since(day) < GONE_DAYS}
    run = stored["run"] = int(stored.get("run", 0)) + 1
    read_run = stored.setdefault("read_run", {})
    order = sorted(listing.items(), key=lambda item: (read_run.get(item[0], 0), RNG.random()))
    # list_pages setzt nur das Browser-Skript: Nach so vielen Abrufen hört es mit den Länderseiten auf, der Rest seiner Abrufe
    # gilt den Anzeigen. Der nächste Lauf beginnt mit den übrigen Ländern.
    limit = cfg.get("list_pages")
    for nr, (cc, entry_cfg) in enumerate(order, 1):
        if limit and net.read["goethe.de"] >= limit:
            net.partial.add("www.goethe.de")
            print(f"  Goethe: {nr - 1} von {len(listing)} Länderseiten gelesen, der nächste Lauf beginnt mit den übrigen", file=sys.stderr)
            break
        if nr % 20 == 0:
            print(f"  Goethe-Länderseiten: {nr}/{len(listing)} gelesen", file=sys.stderr)
        address, known = entry_cfg["url"], entry_cfg["url"] in gone
        country_codes = cc.split("-")[0]
        try:
            url, html, is_career = career_page(net, stored, country_codes, address)
        except Blocked as e:
            errors.append(f"Goethe nach {nr - 1} von {len(listing)} Länderseiten abgebrochen, der nächste Lauf "
                          f"beginnt mit den übrigen: {e}")
            break
        except Exception as e:  # noqa: BLE001
            errors.append(f"Goethe {entry_cfg.get('name') or cc.upper()}: {e}")
            continue
        before, read_run[cc] = read_run.get(cc, 0), run
        country = "" if cc == "de" else (entry_cfg.get("name") or _country_name(html, cc))
        source = f"Goethe-Institut {country or 'Deutschland'}"
        if address in gone and not known:
            errors.append(f"Goethe {country or 'Deutschland'}: " + (f"Die Karriereseite liegt jetzt unter {url}" if is_career else
                          f"Es gibt keine Karriereseite mehr ({address}), nächster Versuch in {GONE_DAYS} Tagen"))
        if is_career:
            postings += pages.jobs_from_page(html, url, source, trusted=True, country=country, area="daf")
        if cfg.get("institutes", True):
            try:
                postings += read_institutes(net, html, url, country_codes, country, source, gone)
            except Blocked as e:
                read_run[cc] = before  # Institute nicht fertig: das Land kommt im nächsten Lauf wieder zuerst
                errors.append(f"Goethe nach {nr} von {len(listing)} Länderseiten abgebrochen, der nächste Lauf "
                              f"beginnt mit den übrigen: {e}")
                break
        if is_career and cfg.get("subpages", True):
            try:
                postings += follow_subpages(net, pages.candidates(html, url), url, country_codes, country, source)
            except Blocked as e:
                errors.append(f"Goethe nach {nr} von {len(listing)} Länderseiten abgebrochen, der nächste Lauf "
                              f"beginnt mit den übrigen: {e}")
                break
        done.add(source)
    return postings, errors
