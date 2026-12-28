"""HTTP mit Wartezeit je Host und Wiederholung bei vorübergehenden Fehlern.

Thread-sicher: Verschiedene Seiten werden gleichzeitig abgefragt, dieselbe Seite
aber immer nur nacheinander und mit der Pause dazwischen. Jeder Thread hat seine
eigene requests-Session.
"""
from __future__ import annotations

import gzip
import logging
import re
import threading
import time
from collections.abc import Iterable
from urllib.parse import urlparse

import requests

from .robots import NOTHING_ALLOWED, Robots

log = logging.getLogger("hss_job_finder.net")

USER_AGENT = "hss_job_finder/2.0 (persoenliche Stellensuche, +https://github.com/alyxOo/hss_job_finder)"
RETRY_ON = {500, 502, 503, 504}
BLOCK_ON = {403, 429}
GONE = {404, 410}  # die Seite oder Anzeige ist gelöscht
# Seiten, die schnelle Abrufe sperren (goethe.de antwortete am 13.12.2026 nach
# rund 100 Abrufen in kurzer Zeit mit 403, daad.de nach mehreren Läufen kurz hintereinander)
SLOW_HOSTS = {"www.goethe.de": 3.0, "goethe.de": 3.0, "www.daad.de": 3.0, "daad.de": 3.0,
              "linguistlist.org": 5.0,  # antwortet bei schnellen Abrufen mit HTTP 429
              "medienjobs.boersenblatt.net": 10.0,  # robots.txt: Crawl-delay 10 (geprüft 16.12.2026)
              "stuttgart.bewerbung.dvvbw.de": 10.0,  # robots.txt: Crawl-delay 10 (geprüft 23.12.2026)
              "www.dla-marbach.de": 5.0,  # robots.txt: Crawl-delay 5 (geprüft 23.12.2026)
              "europa.eu": 10.0}  # EURES, robots.txt von europa.eu: Crawl-delay 10 (geprüft 20.12.2026)


class Blocked(requests.HTTPError):
    """Die Seite hat weitere Abrufe abgelehnt (403/429, Prüfseite). Für diesen Lauf nichts mehr abrufen."""


# Prüfseiten, die mit HTTP 200 statt des Inhalts kommen (Kohlhammer, VHS Bern, 28.12.2026): fast kein Text, nur die Bitte zu warten
WAITING = re.compile(r"während ihre anfrage geprüft wird|checking your browser|just a moment|nur einen moment|verify(?:ing)? (?:that )?you are (?:a )?human|"
                     r"enable javascript and cookies to continue|überprüfung ihres browsers|your request is being (?:checked|verified)", re.I)
WAITING_CHARS = 600
# Eine HTML-Seite aus ein paar Zeichen ohne jeden Text ist eine Weiterleitung auf eine Prüfung (Carl Hanser, Zebus Berlin)
EMPTY_HTML = re.compile(r"\s*(?:<!doctype html|<html|<head)", re.I)
EMPTY_CHARS = 2000


def is_waiting_page(html: str) -> bool:
    waits, tiny = bool(WAITING.search(html)), len(html) < EMPTY_CHARS and bool(EMPTY_HTML.match(html))
    if not waits and not tiny:
        return False
    text = " ".join(re.sub(r"<(script|style|noscript|title)\b.*?</\1>|<[^>]+>", " ", html, flags=re.S | re.I).split())
    return len(text) < WAITING_CHARS if waits else not text


# Nach einem Angriff oder bei Wartung leiten alle Adressen auf eine Ersatzseite (DAAD seit 17.12.2026: daad-interim.de).
# Ihr Text ist weder eine leere Liste noch eine Anzeige und keine Änderung einer beobachteten Seite.
STAND_IN = re.compile(r"(?:^|[.-])(?:interim|notfall|notbetrieb|wartung|maintenance)(?:[.-]|$)", re.I)


def stand_in(asked: str, answered: str) -> str:
    """Der Host der Ersatzseite, wenn die Antwort von einer kommt."""
    host = urlparse(answered or "").netloc
    return host if host != urlparse(asked).netloc and STAND_IN.search(host) else ""


def is_gone(error: Exception) -> bool:
    """Die Seite antwortet, dass es sie nicht mehr gibt. Alles andere (Sperre, Zeitüberschreitung) sagt darüber nichts."""
    return getattr(getattr(error, "response", None), "status_code", None) in GONE


def reason(error: Exception) -> str:
    """Warum ein Abruf gescheitert ist, in einem kurzen Satz für den Bericht statt der Meldung des Programms."""
    if isinstance(error, Blocked):
        return str(error)
    if isinstance(error, requests.Timeout):
        return "antwortet nicht"
    if isinstance(error, requests.exceptions.SSLError):
        return "Das Zertifikat der Seite ist ungültig"
    if isinstance(error, requests.ConnectionError):
        gone = any(x in str(error) for x in ("resolve", "Name or service", "NXDOMAIN", "getaddrinfo"))
        return "Die Adresse gibt es nicht mehr" if gone else "keine Verbindung"
    status = getattr(getattr(error, "response", None), "status_code", None)
    if status in GONE:
        return f"Die Seite gibt es nicht mehr (HTTP {status})"
    if status:
        return f"{'Fehler auf dem Server' if status >= 500 else 'lehnt die Abfrage ab'} (HTTP {status})"
    if isinstance(error, ValueError) and not isinstance(error, requests.RequestException):
        return "Die Antwort ist nicht lesbar"
    return str(error)[:200] if isinstance(error, requests.RequestException) else f"{type(error).__name__}: {str(error)[:150]}"


def decode(response) -> str:
    """Text einer Antwort. requests nimmt ohne charset-Angabe ISO-8859-1 an, das verstümmelt Umlaute. Was sich als UTF-8 lesen
    lässt, ist UTF-8, auch mit einzelnen falschen Zeichen (Türkische Gemeinde in Schleswig-Holstein), nur sonst zählt die Vermutung
    aus dem Text. Gepackte Dateien (sitemap.xml.gz) werden entpackt."""
    if response.content[:2] == b"\x1f\x8b":
        return gzip.decompress(response.content).decode("utf-8", "replace")
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        text = response.content.decode("utf-8", "replace")
        broken = text.count("\ufffd")
        if not broken or broken < sum(ch > "\x7f" for ch in text) - broken:
            return text
        response.encoding = response.apparent_encoding
    return response.text


class Net:
    def __init__(self, pause: float = 1.0, timeout: float = 20.0, attempts: int = 3,
                 blocked_earlier: Iterable[str] = ()):
        self.pause = pause
        self.timeout = timeout
        self.attempts = attempts
        self._local = threading.local()
        self._last_request: dict[str, float] = {}
        self._host_locks: dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()
        # Seiten, die heute schon in einem früheren Lauf gesperrt haben, bekommen bis morgen keinen Abruf mehr
        self.blocked_earlier: set[str] = set(blocked_earlier)
        self.blocked: set[str] = set(self.blocked_earlier)
        # Server, zu denen keine Verbindung zustande kommt: Zahl der Abrufe in Folge, die ganz gescheitert sind
        self.unreachable: dict[str, int] = {}
        # Server, die in diesem Lauf keinen einzigen Abruf beantwortet haben, auch Seiten mit nur einem Abruf. Das Skript auf dem
        # eigenen Rechner versucht sie (browser.missed_on_github)
        self.silent: set[str] = set()
        self._robots: dict[str, Robots] = {}

    @property
    def session(self) -> requests.Session:
        s = getattr(self._local, "session", None)
        if s is None:
            s = requests.Session()
            s.headers["User-Agent"] = USER_AGENT
            s.headers["Accept-Language"] = "de-DE,de;q=0.9,en;q=0.5"
            self._local.session = s
        return s

    def _host_lock(self, host: str) -> threading.Lock:
        with self._locks_lock:
            return self._host_locks.setdefault(host, threading.Lock())

    def _wait(self, url: str) -> None:
        host = urlparse(url).netloc
        pause = max(self.pause, SLOW_HOSTS.get(host, 0.0))
        since = time.monotonic() - self._last_request.get(host, 0.0)
        if since < pause:
            time.sleep(pause - since)
        self._last_request[host] = time.monotonic()

    def _refusal(self, host: str) -> str:
        if host in self.blocked_earlier:
            return f"{host} hat heute schon gesperrt, nächster Versuch morgen"
        return f"{host} hat Abrufe in diesem Lauf gesperrt"

    def get(self, url: str, **kwargs) -> requests.Response:
        """GET mit Wiederholung. Wirft requests.HTTPError bei endgültigem Fehler."""
        return self.request("GET", url, **kwargs)

    def post_json(self, url: str, payload: dict, **kwargs):
        """POST mit JSON, gleiche Pausen und Sperrregeln wie GET. Gibt die JSON-Antwort zurück."""
        kwargs.setdefault("headers", {"Accept": "application/json"})
        return self.request("POST", url, json=payload, **kwargs).json()

    def json(self, url: str, **kwargs):
        kwargs.setdefault("headers", {"Accept": "application/json"})
        return self.get(url, **kwargs).json()

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        host = urlparse(url).netloc
        if host in self.blocked:
            raise Blocked(self._refusal(host))
        if self.unreachable.get(host, 0) >= 2:
            raise requests.ConnectionError(f"{host} ist in diesem Lauf nicht erreichbar")
        last_error: Exception | None = None
        for attempt in range(1, self.attempts + 1):
            if host in self.blocked:
                raise Blocked(self._refusal(host))
            # Pro Host nur ein Abruf zur Zeit, damit die Pause auch bei mehreren Threads gilt
            with self._host_lock(host):
                self._wait(url)
                try:
                    response = (self.session.get(url, **kwargs) if method == "GET"
                                else self.session.request(method, url, **kwargs))
                except requests.RequestException as errors:
                    response = None
                    last_error = errors
                    log.info("Netzfehler bei %s (Versuch %d): %s", url, attempt, errors)
            if response is not None:
                self.unreachable.pop(host, None)
                self.silent.discard(host)
                if response.status_code in BLOCK_ON:
                    self.blocked.add(host)
                    log.warning("%s antwortet mit HTTP %d, keine weiteren Abrufe in diesem Lauf", host, response.status_code)
                    raise Blocked(f"{host} sperrt Abrufe (HTTP {response.status_code}), später erneut versuchen",
                                   response=response)
                if response.status_code not in RETRY_ON:
                    response.raise_for_status()
                    self.refuse_stand_in(url, response)
                    return response
                last_error = requests.HTTPError(f"HTTP {response.status_code}", response=response)
                log.info("HTTP %d bei %s (Versuch %d)", response.status_code, url, attempt)
            if attempt < self.attempts:
                time.sleep(2 ** attempt)
        assert last_error is not None
        if isinstance(last_error, (requests.ConnectionError, requests.Timeout)):
            self.silent.add(host)
        if isinstance(last_error, requests.ConnectTimeout):
            self.unreachable[host] = self.unreachable.get(host, 0) + 1
        raise last_error

    def refuse_stand_in(self, url: str, response) -> None:
        """Eine Ersatzseite zählt wie eine Sperre: kein weiterer Abruf in diesem Lauf, die gemerkten Stellen gelten weiter."""
        host = stand_in(url, getattr(response, "url", ""))
        if host:
            self.blocked.add(urlparse(url).netloc)
            raise Blocked(f"Die Seite ist abgeschaltet und leitet auf eine Ersatzseite ({host})", response=response)

    def allowed(self, url: str) -> bool:
        """Erlaubt die robots.txt diese Adresse? Nötig für Seiten, die das Tool selbst findet, die in den Listen sind geprüft."""
        parts = urlparse(url)
        if parts.netloc not in self._robots:
            self._robots[parts.netloc] = Robots(self._robots_text(f"{parts.scheme}://{parts.netloc}/robots.txt"))
        return self._robots[parts.netloc].allows(url)

    def _robots_text(self, address: str) -> str:
        """Gibt es keine robots.txt, macht die Seite keine Vorgabe. Antwortet der Server nur gerade nicht, ist die Vorgabe unbekannt,
        dann liest dieser Lauf dort nichts."""
        try:
            return self.text(address)
        except requests.RequestException as error:
            status = getattr(error.response, "status_code", None) or 0
            return "" if 400 <= status < 500 else NOTHING_ALLOWED

    def uses_browser(self, url: str) -> bool:
        """Liest diese Seite ein richtiger Browser (browser.BrowserNet)?"""
        return False

    def close(self) -> None:
        """Nur ein Browser muss geschlossen werden."""

    def text(self, url: str, **kwargs) -> str:
        """Der Text einer Seite. Eine Prüfseite statt des Inhalts zählt wie eine Sperre, sonst sähe sie aus wie eine leere Liste."""
        response = self.get(url, **kwargs)
        text = decode(response)
        if is_waiting_page(text):
            host = urlparse(url).netloc
            self.blocked.add(host)
            raise Blocked(f"{host} zeigt eine Prüfseite statt des Inhalts, später erneut versuchen", response=response)
        return text
