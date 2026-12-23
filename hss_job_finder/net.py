"""HTTP mit Wartezeit je Host und Wiederholung bei vorübergehenden Fehlern.

Thread-sicher: Verschiedene Seiten werden gleichzeitig abgefragt, dieselbe Seite
aber immer nur nacheinander und mit der Pause dazwischen. Jeder Thread hat seine
eigene requests-Session.
"""
from __future__ import annotations

import gzip
import logging
import threading
import time
from collections.abc import Iterable
from urllib.parse import urlparse

import requests

log = logging.getLogger("hss_job_finder.net")

USER_AGENT = "hss_job_finder/2.0 (persoenliche Stellensuche, +https://github.com/alyxOo/hss_job_finder)"
RETRY_ON = {500, 502, 503, 504}
BLOCK_ON = {403, 429}
# Seiten, die schnelle Abrufe sperren (goethe.de antwortete am 13.12.2026 nach
# rund 100 Abrufen in kurzer Zeit mit 403, daad.de nach mehreren Läufen kurz hintereinander)
SLOW_HOSTS = {"www.goethe.de": 3.0, "goethe.de": 3.0, "www.daad.de": 3.0, "daad.de": 3.0,
              "linguistlist.org": 5.0,  # antwortet bei schnellen Abrufen mit HTTP 429
              "medienjobs.boersenblatt.net": 10.0,  # robots.txt: Crawl-delay 10 (geprüft 16.12.2026)
              "stuttgart.bewerbung.dvvbw.de": 10.0,  # robots.txt: Crawl-delay 10 (geprüft 23.12.2026)
              "www.dla-marbach.de": 5.0,  # robots.txt: Crawl-delay 5 (geprüft 23.12.2026)
              "europa.eu": 10.0}  # EURES, robots.txt von europa.eu: Crawl-delay 10 (geprüft 20.12.2026)


class Blocked(requests.HTTPError):
    """Die Seite hat weitere Abrufe abgelehnt (403/429). Für diesen Lauf nichts mehr abrufen."""


def decode(response) -> str:
    """Text einer Antwort. requests nimmt ohne charset-Angabe ISO-8859-1 an, das verstümmelt Umlaute. Gepackte Dateien
    (sitemap.xml.gz) werden entpackt."""
    if response.content[:2] == b"\x1f\x8b":
        return gzip.decompress(response.content).decode("utf-8", "replace")
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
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
                if response.status_code in BLOCK_ON:
                    self.blocked.add(host)
                    log.warning("%s antwortet mit HTTP %d, keine weiteren Abrufe in diesem Lauf", host, response.status_code)
                    raise Blocked(f"{host} sperrt Abrufe (HTTP {response.status_code}), später erneut versuchen",
                                   response=response)
                if response.status_code not in RETRY_ON:
                    response.raise_for_status()
                    return response
                last_error = requests.HTTPError(f"HTTP {response.status_code}", response=response)
                log.info("HTTP %d bei %s (Versuch %d)", response.status_code, url, attempt)
            if attempt < self.attempts:
                time.sleep(2 ** attempt)
        assert last_error is not None
        if isinstance(last_error, requests.ConnectTimeout):
            self.unreachable[host] = self.unreachable.get(host, 0) + 1
        raise last_error

    def text(self, url: str, **kwargs) -> str:
        return decode(self.get(url, **kwargs))
