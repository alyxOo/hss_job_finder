"""Aufruf: hss_job_finder_browser [--config DATEI] [--only QUELLEN] [--hosts HOSTS] [--out DATEI] [--auto]

Liest Seiten, die das Tool auf GitHub nicht abrufen kann, auf dem eigenen Rechner in einem sichtbaren
Browserfenster: goethe.de sperrt GitHub, daad.de zeitweise, dazu kommen alle Einträge mit browser_only in der config.yaml
(etwa baito, Glassdoor, service.bund.de, stellenanzeigen.de) und alle Seiten, die der letzte Lauf auf GitHub nicht
abrufen konnte. Die passenden Stellen landen als Handliste im Branch
data auf GitHub (browser.yaml), der tägliche Lauf übernimmt sie von dort. Auf dem Rechner bleibt nichts liegen.
Am Ende steht für jede Seite, wie viele Stellen sie gebracht hat.

Regeln, an die sich das Skript hält:
- ein echtes, sichtbares Browserfenster ohne veränderte Kennung und ohne Tarnung
- eine Seite nach der anderen mit Pause, robots.txt wird beachtet. Ausnahme: Seiten, die in der config.yaml mit
  ignore_robots: true stehen (Entscheidung vom 16.12.2026, für wenige Seiten pro Lauf).
- bei HTTP 403/429 oder einer Sicherheitsabfrage (Captcha) hört es für diese Seite auf, es löst nichts selbst
- je Seite nur so viele Abrufe pro Lauf, wie sie bisher ohne Sperre zuließ (HOST_LIMIT), der Rest kommt im nächsten Lauf
- Bilder, Schriften und Videos lädt es nicht, das spart den Seiten die meisten Abrufe
- läuft nur auf dem eigenen Rechner, von Hand oder einmal am Tag von selbst (./fetch_jobs.sh --daily)

Einrichten (einmal): pip install -e ".[browser]". Gebraucht wird ein installiertes Chrome oder Chromium.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import re
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml

from . import facts
from .model import Job
from .net import BLOCK_ON, USER_AGENT, Blocked, Net
from .robots import NOTHING_ALLOWED
from .sources import career_pages, goethe

log = logging.getLogger(__name__)

# Das Skript ruft jede Seite einmal pro Lauf ab. Es startet das normale Chrome des Rechners und steuert es nur
# (own_chrome), weil manche Seiten ein von Playwright selbst gestartetes Fenster ablehnen.
# Feste Hosts sind goethe.de, daad.de und kultweet.de. Die Hosts der Einträge mit browser_only kommen in main() dazu.
# kultweet.de sperrt den Browser nach rund 15 Seiten (14.12.2026), GitHub aber bei jedem Lauf (bis 18.12.2026).
# Deshalb liest nur noch das Skript KULTweet, mit einer Listenseite je Fachgebiet (--list-pages).
BROWSER_HOSTS = ("goethe.de", "daad.de", "kultweet.de")
# geo: die gesperrten Seiten der Kulturgeographie (Menüpunkt 5 in fetch_jobs.sh), pages: alle übrigen Seiten
BROWSER_SOURCES = "goethe,daad,kultweet,pages,geo"
# Quellen mit einer Schnittstelle statt Webseiten. Lehnt sie GitHub ab, fragt das Skript sie vom eigenen Rechner aus ab, aber
# ohne Browserfenster: Chrome zeigt statt der Daten eine Ansicht davon.
API_SOURCES = {"eures": "europa.eu"}


def on_hosts(url: str, hosts) -> bool:
    host = urlparse(url).netloc.lower()
    return any(host == h or host.endswith("." + h) for h in hosts)


def site_name(source: str) -> str:
    """Seite einer Quelle für die Ausgabe: "Glassdoor, Linguistik" wird "Glassdoor", "Goethe-Institut Polen"
    wird "Goethe-Institut", "DAAD Lektorenprogramm" wird "DAAD"."""
    if source.startswith("Goethe"):
        return "Goethe-Institut"
    if source.startswith("DAAD"):
        return "DAAD"
    return source.split(",")[0].strip()


def site_hosts(only: set[str], page_entries: list[dict]) -> dict[str, set[str]]:
    """Alle Seiten, die das Skript in diesem Lauf liest, in der Reihenfolge der config.yaml, mit ihren Hosts."""
    sites: dict[str, set[str]] = {}
    for name, source, host in (("goethe", "Goethe-Institut", "goethe.de"), ("daad", "DAAD", "daad.de"),
                               ("kultweet", "KULTweet", "kultweet.de"), ("eures", "EURES", API_SOURCES["eures"])):
        if name in only:
            sites.setdefault(source, set()).add(host)
    if "pages" in only:
        for e in page_entries:
            sites.setdefault(site_name(e.get("name") or e["url"]), set()).add(
                urlparse(e["url"]).netloc.lower().removeprefix("www."))
    return sites


def site_table(jobs: list[dict], sites: dict[str, set[str]], blocked, partial=()) -> list[str]:
    """Zeilen "Anzahl  Seite" für jede Seite des Laufs, auch ohne Treffer. Markiert sind gesperrte Seiten und solche, die das
    Skript wegen HOST_LIMIT nur zum Teil gelesen hat."""
    counts: dict[str, int] = {name: 0 for name in sites}
    for j in jobs:
        name = site_name(j.get("source", ""))
        counts[name] = counts.get(name, 0) + 1
    lines = []
    for name, count in counts.items():
        hit = lambda hosts: any(on_hosts("https://" + b, sites.get(name, ())) for b in hosts)
        lines.append(f"  {count:4}  {name}" + (" (der Rest kommt im nächsten Lauf)" if hit(partial)
                                               else " (gesperrt, nicht alle Seiten gelesen)" if hit(blocked) else ""))
    return lines


PAUSE = 3.0
# Längere Pausen für einzelne Hosts. goethe.de sperrte am 16.12.2026 nach 60 Seiten mit 3 Sekunden Abstand und am
# 18.12.2026 nach 47 Seiten mit 1,5 Sekunden. Deshalb dort höchstens 5 Abrufe je Minute.
# KULTweet sperrt bei vielen schnellen Abrufen der Anzeigen, Berliner Karriereportal und service.bund.de: Rücksicht auf Behörden,
# deren robots.txt den Abruf ausschließt.
HOST_PAUSE = {"goethe.de": 12.0, "kultweet.de": 8.0, "karriereportal-stellen.berlin.de": 5.0, "service.bund.de": 5.0}


# So viele Seiten liest ein Lauf höchstens, der Rest kommt im nächsten dran. goethe.de sperrte nach 47 bis 60 Seiten,
# KULTweet nach rund 35. Wer vorher aufhört, wird nicht gesperrt und kommt am nächsten Tag weiter.
HOST_LIMIT = {"goethe.de": 45, "kultweet.de": 30}
GOETHE_LIST_PAGES = 28  # davon für die Länderseiten, damit auch für die Anzeigen selbst Abrufe bleiben

# Dateien, die das Skript nicht braucht. Eine Seite im Browser ruft sonst Dutzende Bilder und Schriften mit ab.
SKIP_FILES = ["*.jpg*", "*.jpeg*", "*.png*", "*.gif*", "*.webp*", "*.avif*", "*.svg*", "*.ico*", "*.woff*", "*.ttf*", "*.otf*",
              "*.mp4*", "*.webm*", "*.mp3*"]
# Fenster verkleinert (--auto): Chrome soll die Seiten trotzdem ganz laden
KEEP_LOADING = ("--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding")


def host_pause(host: str, default: float) -> float:
    host = host.lower().removeprefix("www.")
    return max(default, HOST_PAUSE.get(host, 0.0))


# Sicherheitsabfragen. "Nur einen Moment…" ist die deutsche Seite von Cloudflare (Glassdoor-Anzeigen, 16.12.2026).
CHALLENGE = re.compile(r"captcha|are you a (human|robot)|sind sie ein (mensch|roboter)|verify you are human|"
                       r"sicherheitsüberprüfung|access denied|zugriff verweigert|unusual traffic|just a moment|"
                       r"nur einen moment|not a bot|anubis|quick check|checking your browser|"
                       r"überprüfung ihres browsers|browser wird geprüft|ich bin kein roboter|bot[- ]?(check|protection|schutz)", re.I)


# Der Knopf zur nächsten Seite einer Liste, deren Seiten keine eigene Adresse haben: "Nächste Seite" (Düsseldorf), nur als
# aria-label (Bern), ein Pfeil ohne Text als letzter Knopf der Seitenleiste (Salzburg) oder die Zahl hinter der jetzigen Seite
# (Bielefeld). Klickt ihn und sagt, ob es ihn gab.
TURN = """() => {
  const label = e => (e.getAttribute("aria-label") || e.title || e.textContent || "").replace(/\\s+/g, " ").trim();
  const usable = e => e.offsetParent && !e.disabled && e.getAttribute("aria-disabled") !== "true" && !e.closest(".disabled");
  const named = /^(?:zur |go to (?:the )?|(?:ga )?naar (?:de )?)?(?:nächsten? seite|nächste|weiter|next(?: page)?|volgende(?: pagina)?|page suivante|suivante?|mehr (?:laden|anzeigen)|(?:mehr|weitere) (?:stellen|jobs)(?: (?:laden|anzeigen))?)$/i;
  let next = [...document.querySelectorAll("button, a, [role=button]")].find(e => named.test(label(e)) && usable(e));
  for (const bar of next ? [] : document.querySelectorAll("[class*=pagination]")) {
    const arrows = [...bar.querySelectorAll("button, a")];
    const last = arrows[arrows.length - 1];
    if (arrows.length > 1 && !label(last) && usable(last)) { next = last; break; }
    const items = [...bar.querySelectorAll("li")];
    const behind = items[items.findIndex(e => e.classList.contains("active")) + 1];
    if (behind && behind !== items[0] && /^\\d+$/.test(label(behind)) && usable(behind)) { next = behind.querySelector("a, button") || behind; break; }
  }
  if (next) next.click();
  return Boolean(next);
}"""
TURN_SECONDS = 6.0  # so lange darf die nächste Seite einer Liste brauchen


class Page:
    """Antwort im Format, das der Rest des Tools von requests kennt."""

    def __init__(self, url: str, status: int, headers: dict, body: bytes, html: str | None = None):
        self.url, self.status_code, self.content = url, status, body
        self.headers = {k.title(): v for k, v in headers.items()}
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"
        self._html = html

    @property
    def text(self) -> str:
        return self._html if self._html is not None else self.content.decode(self.encoding or "utf-8", "replace")

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code} bei {self.url}", response=self)  # daran erkennt net.is_gone gelöschte Anzeigen


INTERRUPTED = "interrupted by another navigation"  # so meldet Playwright, dass die Seite davor noch lädt
RESTLESS = 6  # so oft wechselt eine Seite beim Laden höchstens ihre Adresse, danach bekommt die nächste einen neuen Tab


def html_of(page) -> str:
    """Das HTML der Seite im Browser. Lädt sie sich nach dem Öffnen selbst noch einmal (jobs.babbel.com), kurz warten."""
    for wait in (500, 1000, 2000):
        try:
            return page.content()
        except Exception as e:  # noqa: BLE001
            if "navigating" not in str(e):
                raise
            page.wait_for_timeout(wait)
    return page.content()


class BrowserNet(Net):
    """Wie Net, holt aber Seiten der genannten Hosts über ein sichtbares Browserfenster.

    Playwright darf nur aus dem Thread benutzt werden, der es gestartet hat. Deshalb läuft der Browser in
    einem eigenen Thread, alle Abrufe gehen über eine Warteschlange dorthin."""

    def __init__(self, hosts=BROWSER_HOSTS, pause: float = 1.0, browser_pause: float = PAUSE, headless: bool = False,
                 channel: str | None = None, own_chrome: bool = False, chrome_path: str | None = None,
                 chrome_args: tuple = (), robots_exceptions: tuple = (), minimized: bool = False,
                 limits: dict[str, int] | None = None, identify: bool = False, **kwargs):
        super().__init__(pause=pause, **kwargs)
        self.hosts = tuple(h.lower() for h in hosts)
        # Hosts, deren robots.txt das Skript auf ausdrücklichen Wunsch nicht anwendet (ignore_robots in config.yaml)
        self.robots_exceptions = tuple(h.lower() for h in robots_exceptions)
        self.browser_pause = browser_pause
        self.headless = headless
        self.channel = channel
        self.own_chrome = own_chrome
        self.chrome_path = chrome_path
        # HSS_JOB_FINDER_CHROME_ARGS: zusätzliche Startoptionen, auf GitHub nötig (--no-sandbox)
        self.chrome_args = tuple(chrome_args) or tuple(os.environ.get("HSS_JOB_FINDER_CHROME_ARGS", "").split())
        self.minimized = minimized
        self.identify = identify  # auf GitHub: Chrome nennt den Namen des Tools, wie der einfache Abruf
        self._process = None
        self.pages_read = 0
        self.limits = HOST_LIMIT if limits is None else limits
        self.read: Counter = Counter()  # gelesene Seiten je Host aus limits
        self.partial: set[str] = set()  # Hosts, die wegen limits nur zum Teil gelesen sind
        self.done: set[str] = set()     # Quellen, die in diesem Lauf ganz gelesen sind (Goethe: Länder)
        self.problems: dict[str, list[str]] = {}  # Host -> warum Seiten nicht gelesen wurden
        self._jobs: queue.Queue = queue.Queue()
        self._last: dict[str, float] = {}
        self._moves = 0  # so oft hat die Seite beim Laden ihre Adresse gewechselt
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._started = threading.Event()
        self._start_error: Exception | None = None
        self._thread.start()
        self._started.wait()
        if self._start_error:
            raise self._start_error

    def uses_browser(self, url: str) -> bool:
        return on_hosts(url, self.hosts)

    # ---------- Browser-Thread ----------
    def _work(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            if self.own_chrome:
                browser = pw.chromium.connect_over_cdp(self._start_own_chrome())
                context = browser.contexts[0] if browser.contexts else browser.new_context()
            else:
                browser = pw.chromium.launch(headless=self.headless, channel=self.channel)
                context = browser.new_context(locale="de-DE")
            page = self._new_tab(context)
        except Exception as e:  # noqa: BLE001
            self._start_error = RuntimeError(
                f"Browser lässt sich nicht starten: {e}. Ist Google Chrome oder Chromium installiert? "
                f"Sonst mit --playwright-browser starten (vorher: playwright install chromium).")
            self._started.set()
            return
        self._started.set()
        while True:
            item = self._jobs.get()
            if item is None:
                break
            url, turns, box = item
            for _ in range(2):
                box.pop("error", None)
                self._moves = 0
                try:
                    box["result"] = self._load(context, page, url, turns)
                    if self._moves > RESTLESS:
                        page = self._fresh_tab(context, page)
                    break
                except Exception as e:  # noqa: BLE001
                    box["error"] = e
                    page = self._fresh_tab(context, page)
                    if INTERRUPTED not in str(e):  # nur wenn die Seite davor gestört hat, lohnt ein zweiter Versuch
                        break
            box["done"].set()
        try:
            browser.close()
            pw.stop()
        except Exception:  # noqa: BLE001
            pass
        if self._process:
            self._process.terminate()

    def _new_tab(self, context):
        tab = context.new_page()
        tab.on("framenavigated", self._count_move)
        self._prepare(context, tab)
        return tab

    def _count_move(self, frame) -> None:
        self._moves += frame.parent_frame is None

    def _fresh_tab(self, context, page):
        """Ein neuer Tab statt des alten. Eine Seite, die sich dauernd selbst neu lädt, bricht sonst jeden weiteren Abruf ab oder
        steht noch da, wenn die nächste gelesen wird."""
        try:
            tab = self._new_tab(context)
        except Exception as e:  # noqa: BLE001
            log.info("Neuer Tab nicht möglich: %s", e)
            return page
        try:
            page.close()
        except Exception:  # noqa: BLE001
            pass
        return tab

    def _prepare(self, context, page) -> None:
        """Bilder und Schriften weglassen, im täglichen Lauf das Fenster verkleinern. Geht etwas davon in einer Chrome-Fassung
        nicht, liest das Skript trotzdem."""
        wishes = [("Network.enable", {}), ("Network.setBlockedURLs", {"urls": SKIP_FILES})]
        try:
            chrome = context.new_cdp_session(page)
            if self.identify:
                wishes.append(("Network.setUserAgentOverride", {"userAgent": f"{page.evaluate('navigator.userAgent')} {USER_AGENT}"}))
            if self.minimized:
                window = chrome.send("Browser.getWindowForTarget")["windowId"]
                wishes.append(("Browser.setWindowBounds", {"windowId": window, "bounds": {"windowState": "minimized"}}))
            for method, params in wishes:
                chrome.send(method, params)
        except Exception as e:  # noqa: BLE001
            log.info("Chrome-Einstellung nicht übernommen: %s", e)

    def _start_own_chrome(self) -> str:
        """Startet das installierte Chrome mit eigenem Profilordner und gibt die Adresse zum Ansteuern zurück."""
        import shutil
        import socket
        import subprocess
        import urllib.request
        binary = self.chrome_path or next((shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium",
                                                                     "chromium-browser", "brave-browser") if shutil.which(n)), None)
        if not binary:
            raise RuntimeError("kein installiertes Chrome oder Chromium gefunden")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        profile = Path.home() / ".cache" / "hss_job_finder_chrome"
        profile.mkdir(parents=True, exist_ok=True)
        args = [binary, f"--remote-debugging-port={port}", f"--user-data-dir={profile}", "--no-first-run",
                "--no-default-browser-check", *(KEEP_LOADING if self.minimized else ()), *self.chrome_args, "about:blank"]
        if self.headless:
            args.insert(1, "--headless=new")
        self._process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        address = f"http://127.0.0.1:{port}"
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # der eigene Rechner, nie über einen Proxy
        for _ in range(60):
            try:
                direct.open(address + "/json/version", timeout=1).read()
                return address
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("Chrome hat nicht rechtzeitig geantwortet")

    def _load(self, context, page, url: str, turns: int = 0) -> Page:
        host = urlparse(url).netloc
        wait = host_pause(host, self.browser_pause) - (time.monotonic() - self._last.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        try:
            # Alles läuft über das Browserfenster selbst. Playwrights eigener Abruf (context.request) ist kein
            # Browser-Abruf: Seiten mit Schutz lehnen ihn ab und sperren danach auch das Fenster.
            path = url.lower().split("?")[0]
            if path.endswith((".pdf", ".docx", ".doc")):
                return self._file(page, url)
            response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout * 2000)
            kind = response.headers.get("content-type", "") if response else ""
            if path.endswith((".txt", ".xml", ".json", ".rss")) or ("xml" in kind and "xhtml" not in kind):
                return Page(page.url, response.status if response else 0, response.headers if response else {},
                            response.body() if response else b"")
            first = html_of(page)
            if CHALLENGE.search(first[:20000]):
                # Prüfseite (Anubis, Cloudflare …) nicht abwarten, sonst löst der Browser sie von selbst.
                # _get meldet sie als Sperre, das Skript liest die Seite in diesem Lauf nicht weiter.
                return Page(page.url, response.status if response else 0,
                            {"content-type": "text/html; charset=utf-8"}, first.encode("utf-8"), first)
            try:
                page.wait_for_load_state("networkidle", timeout=4000)
            except Exception:  # noqa: BLE001  manche Seiten laden endlos nach, der Text steht trotzdem da
                pass
            status = response.status if response else 0
            headers = response.headers if response else {}
            if "pdf" in headers.get("content-type", ""):
                # Nach einer Weiterleitung liegt die Datei beim Ziel: von dort laden, nicht über die alte Adresse
                return self._file(page, page.url or url)
            html = html_of(page)
            for _ in range(turns):
                following = self._turn(page)
                if not following:
                    break
                html += following
            return Page(page.url, status, {**headers, "content-type": "text/html; charset=utf-8"}, html.encode("utf-8"), html)
        finally:
            self._last[host] = time.monotonic()

    def _turn(self, page) -> str:
        """Blättert eine Liste weiter und gibt das HTML der nächsten Seite zurück, leer hinter der letzten."""
        before = page.content()
        if not page.evaluate(TURN):
            return ""
        last, end = before, time.monotonic() + TURN_SECONDS
        while time.monotonic() < end:
            page.wait_for_timeout(500)
            now = page.content()
            if now != before and now == last:  # neu und fertig geladen
                return now
            last = now
        return last if last != before else ""

    def _file(self, page, url: str) -> Page:
        """Datei (PDF, DOCX) aus der geöffneten Seite heraus laden, wie ein Klick auf den Link."""
        import base64
        parts = urlparse(url)
        if urlparse(page.url).netloc != parts.netloc:
            page.goto(f"{parts.scheme}://{parts.netloc}/", wait_until="domcontentloaded", timeout=self.timeout * 2000)
            time.sleep(self.browser_pause)
        got = page.evaluate("""async (u) => {
            const r = await fetch(u, {credentials: "include"});
            const bytes = new Uint8Array(await r.arrayBuffer());
            let s = ""; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 32768));
            return {status: r.status, type: r.headers.get("content-type") || "", data: btoa(s)};
        }""", url)
        return Page(url, got["status"], {"content-type": got["type"]}, base64.b64decode(got["data"]))

    def _fetch(self, url: str, turns: int = 0) -> Page:
        box = {"done": threading.Event()}
        self._jobs.put((url, turns, box))
        box["done"].wait()
        if "error" in box:
            raise requests.ConnectionError(f"{url}: {box['error']}")
        return box["result"]

    # ---------- Schnittstelle wie Net ----------
    def allowed(self, url: str) -> bool:
        return on_hosts(url, self.robots_exceptions) or super().allowed(url)

    def _robots_text(self, address: str) -> str:
        if not self.uses_browser(address):
            return super()._robots_text(address)
        try:
            page = self._fetch(address)
        except requests.RequestException:
            return NOTHING_ALLOWED
        if page.status_code == 200:
            return page.content.decode("utf-8", "replace")
        return "" if 400 <= page.status_code < 500 else NOTHING_ALLOWED

    def get(self, url: str, **kwargs):
        if not self.uses_browser(url):
            return super().get(url, **kwargs)
        try:
            return self._get(url, kwargs.get("turns", 0))
        except Exception as e:  # noqa: BLE001  Grund merken, der Aufrufer behandelt den Fehler wie bisher
            self.problems.setdefault(urlparse(url).netloc, []).append(f"{type(e).__name__}: {str(e)[:160]}")
            if isinstance(e, requests.ConnectionError):
                self.silent.add(urlparse(url).netloc)
            raise

    def _get(self, url: str, turns: int = 0):
        host = urlparse(url).netloc
        if host in self.blocked:
            raise Blocked(f"{host} hat Abrufe in diesem Lauf gesperrt")
        if not self.allowed(url):
            if self._robots[host].unknown:
                raise requests.ConnectionError(f"{host} antwortet nicht, auch nicht auf die Frage nach der robots.txt")
            raise requests.HTTPError(f"robots.txt von {host} schließt {url} aus")
        limited = next((h for h in self.limits if on_hosts(url, (h,))), None)
        if limited and self.read[limited] >= self.limits[limited]:
            self.partial.add(host)
            self.blocked.add(host)
            raise Blocked(f"{host}: {self.limits[limited]} Seiten gelesen, der Rest kommt im nächsten Lauf dran")
        page = self._fetch(url, turns) if turns else self._fetch(url)
        self.pages_read += 1
        if limited:
            self.read[limited] += 1
        if self.pages_read % 20 == 0:
            print(f"  Browser: {self.pages_read} Seiten gelesen, gerade {host.removeprefix('www.')}", file=sys.stderr)
        if page.status_code in BLOCK_ON or (page._html is not None and len(page._html) < 20000 and CHALLENGE.search(page._html)
                                            and not re.search(r"stellen|job|karriere", page._html[:3000], re.I)):
            # Nach einer Weiterleitung (KULTweet → Seite des Arbeitgebers) gilt die Sperre der Seite, die sie zeigt
            where = urlparse(page.url).netloc or host
            self.blocked.add(where)
            raise Blocked(f"{where} sperrt bei {page.url} (HTTP {page.status_code}), keine weiteren Abrufe dort in diesem Lauf")
        page.raise_for_status()
        self.refuse_stand_in(url, page)
        return page

    def close(self) -> None:
        self._jobs.put(None)
        self._thread.join(timeout=10)


def to_manual(postings: list[Job], today: date, keep_days: int = 21) -> dict:
    """Stellen als Handliste. Die aus dem Anzeigentext gelesenen Angaben stehen unter details."""
    jobs = []
    for s in sorted(postings, key=lambda s: (s.source, s.country, s.title)):
        entry = {"title": s.title, "url": s.url, "source": s.source}
        for key, value in (("country", s.country), ("place", s.place), ("area", (s.areas or [s.preset_area])[0]),
                           ("employer", s.employer), ("date", s.date_text)):
            if value:
                entry[key] = value
        if s.ad_read:
            entry["details"] = facts.to_details(s)
        jobs.append(entry)
    return {"source": "Im Browser gelesen", "checked": today.isoformat(), "keep_days": keep_days, "jobs": jobs}


def keep_blocked(jobs: list[dict], old_text: str | None, blocked_hosts, today: date, keep_days: int = 21,
                 read_hosts: set[str] | None = None, done=(), outdated: Callable[[str], bool] = lambda source: False) -> int:
    """Liest ein Lauf eine Seite nur zum Teil, bleiben ihre Einträge aus der vorhandenen Liste stehen. Ebenso die Einträge
    von Seiten, die in diesem Lauf gar nicht gelesen wurden (read_hosts: die Hosts dieses Laufs ohne "www.").
    done: Quellen dieser Seiten, die ganz gelesen sind. Was dort fehlt, ist nicht mehr ausgeschrieben.
    outdated: sagt, ob es eine Quelle unter diesem Namen noch gibt. Sonst käme sie nie mehr an die Reihe.

    Sonst würde ein abgebrochener oder auf einige Quellen beschränkter Lauf eine vollständige Liste durch eine
    halbe ersetzen. Einträge, die älter als keep_days sind, fallen trotzdem heraus."""
    if (not blocked_hosts and read_hosts is None) or not old_text:
        return 0
    try:
        old = yaml.safe_load(old_text) or {}
    except yaml.YAMLError:
        return 0
    checked = str(old.get("checked") or "")
    have = {j["url"] for j in jobs}
    kept = 0
    for entry in old.get("jobs") or []:
        host = urlparse(entry.get("url", "")).netloc
        seen = str(entry.get("seen") or checked)
        try:
            age = (today - date.fromisoformat(seen)).days
        except ValueError:
            continue
        not_read = read_hosts is not None and host.lower().removeprefix("www.") not in read_hosts
        source = entry.get("source", "")
        if (host in blocked_hosts or not_read) and entry["url"] not in have and age <= keep_days and source not in done and not outdated(source):
            jobs.append({**entry, "seen": seen})
            kept += 1
    return kept


# Die Ergebnisse liegen nicht auf dem eigenen Rechner, sondern im Branch "data" auf GitHub, neben dem Merkzettel
# des täglichen Laufs. Der Lauf holt sie von dort. So entstehen in main keine Commits, und lokal bleibt nichts liegen.
DATA_BRANCH = "data"
LIST_FILE = "browser.yaml"            # die Handliste mit den gelesenen Stellen
MEMORY_FILE = "browser_state.json"    # was schon gelesen ist, damit es nicht noch einmal abgerufen wird
GITHUB_FILE = "state.json"            # Merkzettel des Laufs auf GitHub
GITHUB_DAYS = 3                       # so lange gilt, was dort über gesperrte Seiten steht


def _git(folder: Path, *args: str, stdin: str | None = None, env: dict | None = None):
    import subprocess
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, input=stdin,
                          env={**os.environ, **(env or {})})


def remote_read(folder: Path, name: str) -> str | None:
    """Eine Datei aus dem Branch data auf GitHub lesen. None, wenn es sie (noch) nicht gibt."""
    if _git(folder, "fetch", "--quiet", "origin", DATA_BRANCH).returncode != 0:
        return None
    shown = _git(folder, "show", f"FETCH_HEAD:{name}")
    return shown.stdout if shown.returncode == 0 else None


def remote_write(folder: Path, files: dict[str, str], message: str = "Im Browser gelesene Stellen",
                 identity: dict | None = None) -> str:
    """Dateien in den Branch data schreiben, ohne sie im Arbeitsordner anzulegen.

    Die übrigen Dateien des Branches (state.json des täglichen Laufs) bleiben, wie sie sind. Der Branch besteht
    danach aus genau einem Commit. Schreibt jemand anderes zur selben Zeit in den Branch, lehnt GitHub ab,
    dann wird einmal neu geholt und noch einmal versucht.
    identity: Name und E-Mail für den Commit (commit_identity in der config.yaml), sonst gilt die lokale Git-Einstellung."""
    import tempfile
    if _git(folder, "rev-parse", "--is-inside-work-tree").returncode != 0:
        return "Kein Git-Ordner, nichts hochgeladen."
    error = ""
    for _ in range(2):
        has_branch = _git(folder, "fetch", "--quiet", "origin", DATA_BRANCH).returncode == 0
        base = _git(folder, "rev-parse", "FETCH_HEAD").stdout.strip() if has_branch else ""
        with tempfile.TemporaryDirectory() as tmp:
            index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            if base:
                _git(folder, "read-tree", base, env=index)
            for name, text in files.items():
                blob = _git(folder, "hash-object", "-w", "--stdin", stdin=text).stdout.strip()
                _git(folder, "update-index", "--add", "--cacheinfo", f"100644,{blob},{name}", env=index)
            tree = _git(folder, "write-tree", env=index).stdout.strip()
        if base and tree == _git(folder, "rev-parse", f"{base}^{{tree}}").stdout.strip():
            return "Die Liste hat sich nicht geändert, nichts hochzuladen."
        # Ohne Vorgänger: der Branch besteht immer aus genau einem Commit, der neue Stand ersetzt den alten
        who = {}
        if identity:
            who = {"GIT_AUTHOR_NAME": identity["name"], "GIT_AUTHOR_EMAIL": identity["email"],
                   "GIT_COMMITTER_NAME": identity["name"], "GIT_COMMITTER_EMAIL": identity["email"]}
        commit = _git(folder, "commit-tree", tree, "-m", message, env=who).stdout.strip()
        if not commit:
            return "Commit fehlgeschlagen. Sind Name und E-Mail in Git eingestellt (git config user.name, user.email)?"
        lease = [f"--force-with-lease=refs/heads/{DATA_BRANCH}:{base}"] if base else []
        pushed = _git(folder, "push", "--quiet", "origin", f"{commit}:refs/heads/{DATA_BRANCH}", *lease)
        if pushed.returncode == 0:
            return "Hochgeladen."
        error = (pushed.stderr or pushed.stdout).strip()[:200]
    return f"Hochladen fehlgeschlagen: {error}"


def missed_on_github(text: str | None, today: date) -> set[str]:
    """Seiten, die ein Lauf auf GitHub in den letzten Tagen nicht abrufen konnte (gesperrt oder keine Verbindung). Viele Seiten
    lehnen Rechenzentren ab und antworten einem gewöhnlichen Anschluss, deshalb liest das Skript sie mit."""
    try:
        state = json.loads(text or "{}")
    except ValueError:
        return set()
    hosts: set[str] = set()
    for key in ("blocked_hosts", "unreachable_hosts"):
        entry = state.get(key) or {}
        try:
            fresh = (today - date.fromisoformat(str(entry.get("date", "")))).days <= GITHUB_DAYS
        except ValueError:
            continue
        if fresh:
            hosts |= {h.lower().removeprefix("www.") for h in entry.get("hosts", [])}
    return hosts


def take_over(only: set[str], hosts: tuple[str, ...], missed: set[str]) -> tuple[set[str], tuple[str, ...]]:
    """Was GitHub nicht abrufen konnte, kommt zu diesem Lauf dazu (Menüpunkt 4): Quellen mit Schnittstelle als Quelle, alle
    übrigen Hosts für das Browserfenster."""
    if "pages" in only:
        only = only | {name for name, host in API_SOURCES.items() if host in missed}
    return only, hosts + tuple(sorted(h for h in missed - set(API_SOURCES.values()) if not on_hosts("https://" + h, hosts)))


def start_run(folder: Path) -> str:
    """Stößt nach dem Hochladen den Lauf auf GitHub an, damit die Seite gleich neu gebaut wird. Braucht gh."""
    import shutil
    import subprocess
    if not shutil.which("gh"):
        return ("Der Lauf auf GitHub startet erst am nächsten Morgen. Für den Start direkt nach dem Hochladen: "
                "sudo apt install gh, dann einmal gh auth login.")
    done = subprocess.run(["gh", "workflow", "run", "hss_job_finder.yml", "--ref", "main"], cwd=folder, capture_output=True, text=True)
    if done.returncode != 0:
        return f"Lauf auf GitHub nicht gestartet: {(done.stderr or done.stdout).strip()[:200]}"
    return "Lauf auf GitHub gestartet, die Seite ist in etwa 10 Minuten aktuell."


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="hss_job_finder_browser", description=__doc__.split("\n\n")[1],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, help="Pfad zur config.yaml")
    p.add_argument("--only", default=BROWSER_SOURCES, help=f"Quellen, Standard: {BROWSER_SOURCES}")
    p.add_argument("--hosts", default=",".join(BROWSER_HOSTS), help="Hosts, die über den Browser gelesen werden")
    p.add_argument("--out", help="die Liste in diese Datei schreiben statt hochladen (zum Ansehen oder Testen)")
    p.add_argument("--pause", type=float, default=PAUSE, help="Sekunden zwischen zwei Seiten eines Hosts")
    p.add_argument("--playwright-browser", action="store_true",
                   help="das von Playwright mitgebrachte Chromium statt des installierten Chrome benutzen (goethe.de lehnt es ab)")
    p.add_argument("--max-ads", type=int, default=400, help="höchstens so viele Anzeigentexte lesen")
    p.add_argument("--list-pages", type=int, default=1, help="KULTweet: Listenseiten je Fachgebiet (neueste zuerst)")
    p.add_argument("--fresh", action="store_true", help="Gemerktes verwerfen und alle Anzeigen neu lesen")
    p.add_argument("--no-run", action="store_true", help="nach dem Hochladen keinen Lauf auf GitHub starten")
    p.add_argument("--auto", action="store_true", help="für den täglichen Lauf von selbst: das Fenster startet verkleinert")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def _hosts_of(entries: list[dict], flag: str) -> set[str]:
    return {urlparse(e["url"]).netloc.lower().removeprefix("www.") for e in entries if e.get(flag) and e.get("url")}


def browser_config(cfg: dict, only: set[str], hosts: tuple[str, ...], a: argparse.Namespace) -> dict:
    """Die Konfiguration für den Lauf im Browser: keine Handlisten, alle gewählten Quellen an, von den
    beobachteten Seiten nur die, die über den Browser laufen. Alle anderen liest der tägliche Lauf selbst."""
    cfg = {**cfg, "manual_files": [], "browser_run": True, "sources": dict(cfg.get("sources", {}))}
    cfg["ad_texts"] = {**(cfg.get("ad_texts") or {}), "max_new": a.max_ads, "max_minutes": 180, "max_per_host": a.max_ads}
    cfg["parallel"] = 2
    sources = cfg["sources"]
    for name in ("goethe", "daad", "kultweet"):
        if name in only:
            sources[name] = {**(sources.get(name) or {}), "enabled": True}
    if "goethe" in only:
        sources["goethe"]["list_pages"] = GOETHE_LIST_PAGES
    # KULTweet sperrt nach rund 35 Seiten. Wenige Listenseiten lesen, damit Abrufe für die Anzeigen bleiben.
    sources["kultweet"] = {**(sources.get("kultweet") or {}), "max_pages": a.list_pages}
    # Karriereseiten liest sonst GitHub, hier nur die, zu denen es dort keine Verbindung gab
    missed = [e["name"] for e in career_entries(cfg, hosts)] if "pages" in only else []
    sources["career_pages"] = {**(sources.get("career_pages") or {}), "enabled": bool(missed), "names": missed}
    if only & {"pages", "geo"}:
        entries = (sources.get("pages") or {}).get("list", [])
        sources["pages"] = {**(sources.get("pages") or {}),
                            "list": [e for e in entries if (e.get("browser_only") or on_hosts(e.get("url", ""), hosts))
                                     and ("geo" if geo_entry(e) else "pages") in only]}
    return cfg


def career_entries(cfg: dict, hosts: tuple[str, ...]) -> list[dict]:
    """Einträge aus career_pages.yaml auf den Hosts, die dieser Lauf im Browser liest."""
    chosen = cfg.get("sources", {}).get("career_pages") or {}
    if not chosen.get("enabled"):
        return []
    return [e for e in career_pages.load(chosen.get("file") or career_pages.FILE) if on_hosts(e["url"], hosts)]


def geo_entry(entry: dict) -> bool:
    """Seite der Kulturgeographie: field: geo oder ein Bereich dieses Fachgebiets."""
    from .filters import field_of
    return entry.get("field") == "geo" or (bool(entry.get("area")) and field_of(entry["area"]) == "geo")


def run_sources(only: set[str]) -> set[str]:
    """Quellen für cli.run: "geo" sind Seiten wie "pages", nur eine andere Auswahl der Einträge."""
    return (only - {"geo"}) | ({"pages"} if "geo" in only else set()) | ({"career_pages"} if "pages" in only else set())


MEMORY = ("details", "page_hashes", "goethe", "eures", "sources")


def load_memory(text: str | None, fresh: bool) -> dict:
    """Was frühere Läufe gelesen haben. page_hashes: Stand der Seiten, die nur auf Änderungen beobachtet werden.
    goethe: wann welche Länderseite zuletzt gelesen wurde, der nächste Lauf beginnt mit den ältesten. eures: Orte und Gehälter.
    sources: seit wann eine Quelle auch auf dem eigenen Rechner nicht antwortet."""
    if not text or fresh:
        return {}
    try:
        saved = json.loads(text)
    except ValueError:
        return {}
    return {key: saved.get(key, {}) for key in MEMORY}


def memory_text(state: dict) -> str:
    """Nur Gelesenes und Gelöschtes merken. Was diesmal gesperrt war, ist beim nächsten Lauf wieder dran."""
    state["details"] = {k: v for k, v in state.get("details", {}).items() if v.get("read") or v.get("dead")}
    return json.dumps({key: state.get(key, {}) for key in MEMORY}, ensure_ascii=False)


def _read_count(state: dict) -> int:
    return sum(1 for v in state.get("details", {}).values() if v.get("read"))


def print_summary(listing: dict, postings: list[Job], sites: dict[str, set[str]], net: "BrowserNet",
                  errors: list[str], newly_read: int, known: int) -> None:
    """Was der Lauf gebracht hat: Anzeigentexte, Stellen je Seite, nicht gelesene Seiten und Anzeigen."""
    print(f"Anzeigentexte: {newly_read} neu gelesen, {known} aus früheren Läufen gemerkt")
    read = sum(1 for j in listing["jobs"] if j.get("details"))
    print(f"{len(listing['jobs'])} Stellen in der Liste, davon {read} mit gelesenem Anzeigentext "
          f"({len(postings)} in diesem Lauf gelesen, {net.pages_read} Seiten im Browser)")
    print("Stellen je Seite:")
    for line in site_table(listing["jobs"], sites, net.blocked, getattr(net, "partial", ())):
        print(line)
    for f in errors:
        print(f"  Hinweis: {f}", file=sys.stderr)
    for host, reasons in net.problems.items():
        pages = "1 Seite" if len(reasons) == 1 else f"{len(reasons)} Seiten"
        print(f"  {host}: {pages} nicht gelesen. Erster Grund: {reasons[0]}", file=sys.stderr)
        if len(set(reasons)) > 1:
            print(f"    Letzter Grund: {reasons[-1]}", file=sys.stderr)
    without_text = [s for s in postings if not s.ad_read]
    if without_text:
        print(f"Ohne Anzeigentext ({len(without_text)}):", file=sys.stderr)
        for s in without_text:
            reason = "  (gesperrt)" if urlparse(s.url).netloc in net.blocked else ""
            print(f"  {s.title[:60]}  {s.url[:90]}{reason}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    from . import cli, highlights
    a = parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(message)s")
    started = time.monotonic()

    cfg, config_path = cli.load_config(a.config)
    # Seiten mit browser_only bringen ihren Host selbst mit (z. B. baito, das die Liste erst per JavaScript lädt)
    page_entries = (cfg.get("sources", {}).get("pages") or {}).get("list", [])
    hosts = tuple(h.strip().lower() for h in a.hosts.split(",") if h.strip())
    hosts += tuple(sorted(_hosts_of(page_entries, "browser_only") - set(hosts)))
    # Was schon gelesen ist und die bisherige Liste liegen im Branch data auf GitHub, bei --out neben der Zieldatei.
    # So reicht die knappe Seitenzahl mancher Anbieter über mehrere Läufe für alle Anzeigen.
    folder = config_path.resolve().parent
    out = Path(a.out) if a.out else None
    only = {x.strip().lower() for x in a.only.split(",") if x.strip()}
    if not out:
        only, hosts = take_over(only, hosts, missed_on_github(remote_read(folder, GITHUB_FILE), date.today()))
    missed_entries = career_entries(cfg, hosts) if "pages" in only else []
    cfg = browser_config(cfg, only, hosts, a)
    only = run_sources(only)
    sites = site_hosts(only, (cfg["sources"].get("pages") or {}).get("list", []) + missed_entries)
    print(f"Konfiguration: {config_path}")
    print(f"Liest im Browser: {', '.join(sites)}")
    print("Ein Browserfenster öffnet sich" + (" verkleinert" if a.auto else "") + ". Bitte offen lassen, bis das Skript fertig ist.")
    try:
        net = BrowserNet(hosts=hosts, robots_exceptions=tuple(sorted(_hosts_of(page_entries, "ignore_robots"))),
                         pause=float(cfg.get("pause_seconds", 1.0)), browser_pause=a.pause,
                         own_chrome=not a.playwright_browser, minimized=a.auto)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    if out:
        memory_file = out.with_name("." + MEMORY_FILE)
        old_memory = memory_file.read_text(encoding="utf-8") if memory_file.is_file() else None
        old_list = out.read_text(encoding="utf-8") if out.is_file() else None
    else:
        old_memory, old_list = remote_read(folder, MEMORY_FILE), remote_read(folder, LIST_FILE)
    state = load_memory(old_memory, a.fresh)
    known = _read_count(state)
    try:
        postings, errors = cli.run(cfg, only, state, net)
        highlights.mark_by_field(postings, None, cfg.get("highlights") or {})
    finally:
        net.close()
    postings = [s for s in postings if net.uses_browser(s.url) or s.source.startswith(("Goethe", "DAAD", "KULTweet", "EURES"))]
    head = ("# Von hss_job_finder_browser geschrieben: Stellen von Seiten, die das Tool auf GitHub nicht abrufen kann,\n"
            "# auf dem eigenen Rechner in einem Browserfenster gelesen. Nicht von Hand ändern, der nächste Lauf überschreibt die Datei.\n")
    listing = to_manual(postings, date.today())
    read_hosts = {h for hs in sites.values() for h in hs}
    kept = keep_blocked(listing["jobs"], old_list, net.blocked | getattr(net, "partial", set()), date.today(), read_hosts=read_hosts,
                        done=getattr(net, "done", ()), outdated=goethe.outdated_name(state.get("goethe") or {}))
    list_text = head + yaml.safe_dump(listing, allow_unicode=True, sort_keys=False, width=200)
    if kept:
        print(f"{kept} Stellen von Seiten, die diesmal nicht oder nur zum Teil gelesen sind, aus der bisherigen Liste behalten")
    memory = memory_text(state)
    print_summary(listing, postings, sites, net, errors, _read_count(state) - known, known)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(list_text, encoding="utf-8")
        memory_file.write_text(memory, encoding="utf-8")
        print(f"Nicht hochgeladen (--out). Die Liste liegt in {out}.")
    elif not listing["jobs"] and net.problems:
        # Nichts gelesen und Seiten gesperrt: die vorhandene Liste auf GitHub nicht durch eine leere ersetzen
        print("Keine Stellen gelesen, deshalb nichts hochgeladen.")
    else:
        result = remote_write(folder, {LIST_FILE: list_text, MEMORY_FILE: memory}, identity=cfg.get("commit_identity"))
        print(result)
        if result.startswith("Hochgeladen") and not a.no_run:
            print(start_run(folder))
    minutes = round((time.monotonic() - started) / 60)
    print(f"Dauer: {minutes} Minuten" if minutes >= 1 else "Dauer: unter einer Minute")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
