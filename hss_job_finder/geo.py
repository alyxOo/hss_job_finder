"""Orte und Entfernungen für den Umkreisfilter der Seite.

Die Ortsdaten kommen von GeoNames (https://www.geonames.org, Lizenz CC BY 4.0): Orte ab 1.000 Einwohnern weltweit
(cities1000) und Postleitzahlen der deutschsprachigen Länder. Der Lauf lädt sie einmal herunter und legt sie im
Datenordner ab, danach werden sie alle 90 Tage erneuert.

Jede Stelle bekommt Koordinaten über die Postleitzahl oder den Ortsnamen der Anzeige. Die Seite bekommt dazu ein
kleines Ortsverzeichnis (places.json), mit dem sie eine eingegebene Postleitzahl oder einen Ort in Koordinaten umsetzt.

Ortsnamen schreiben die Quellen in verschiedenen Sprachen ("Cologne", "Roma", "București"). Ist eine Stelle über den
Ortsnamen verortet, zeigt die Seite den deutschen Namen aus den alternativen Namen von GeoNames (Köln, Rom, Bukarest).
"""
from __future__ import annotations

import io
import json
import logging
import re
import tempfile
import time
import unicodedata
import zipfile
from pathlib import Path

from .countries import code_from_text, country_code
from .model import Job

log = logging.getLogger(__name__)

BASE = "https://download.geonames.org/export"
CITIES = ("cities1000.txt", f"{BASE}/dump/cities1000.zip")
# Alternative Namen aller Orte (groß, nur einmal in 90 Tagen geladen). Behalten werden die deutschen Namen der Orte.
ALTERNATE = ("alternateNamesV2.txt", f"{BASE}/dump/alternateNamesV2.zip")
GERMAN_FILE = "german.txt"
# Postleitzahlen: deutschsprachige Länder für die Stellen und die Eingabe auf der Seite
POSTAL_COUNTRIES = ("DE", "AT", "CH", "LI", "LU")
REFRESH_DAYS = 90
# Ortsnamen auf der Seite: alle Orte der deutschsprachigen Länder, sonst Orte ab dieser Einwohnerzahl
PAGE_MIN_POPULATION = 15000
# Andere Namen eines Orts ("Cologne" für Köln) nur bei größeren Orten, sonst wird das Verzeichnis sehr groß
ALTERNATE_MIN_POPULATION = 100000


def norm(name: str) -> str:
    """Vergleichbare Form eines Ortsnamens: klein, ß als ss, ohne Klammerzusätze und Satzzeichen."""
    name = re.sub(r"\(.*?\)", " ", name or "").lower().replace("ß", "ss")
    name = re.sub(r"[^\w\s-]", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def _ascii(name: str) -> str:
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()


POSTAL_CODE = re.compile(r"\b(\d{4,5})\b")
# Teile einer Ortsangabe: "Köln, NW, Germany", "Berlin · Hamburg", "Remote, Canada"
PLACE_PARTS = re.compile(r"\s*(?:[,;/|·]|\s-\s|\s–\s)\s*")


# "... in Stuttgart", "... in Hatzfeld (Eder)": Kandidaten für einen Ort im Titel, geprüft gegen das Ortsverzeichnis
TITLE_PLACE = re.compile(r"\b(?:in|im\s+raum|bei)\s+([A-ZÄÖÜ][\w.-]*(?:\s+(?:am|an\s+der|im|ob\s+der)?\s*[A-ZÄÖÜ(][\w.()-]*){0,2})")


# Ort am Ende des Titels: "... (m/w/d) (Potsdam)" (SRL), "..., Verlag Klaus Wagenbach, Berlin" (Börsenverein), "... - Reutlingen",
# "... (w/m/d) Stuttgart-Weilimdorf" (BAMF)
TITLE_END = re.compile(r"(?:\((?:[mwfdx]/){2}[mwfdx]\)\s+|\(|,\s*|\s[-–|]\s*)([A-ZÄÖÜ][\w.-]*(?:\s[\w.()/-]+){0,3}?)\)?\s*$")


class Index:
    def __init__(self) -> None:
        self.cities: dict[tuple[str, str], tuple[float, float, int, int]] = {}
        self.german: dict[int, str] = {}
        self.postal: dict[tuple[str, str], tuple[float, float]] = {}
        self._rows: list[tuple[str, str, float, float, int, list[str], int, str]] = []

    @classmethod
    def from_files(cls, cities: Path, postal: Path | None = None, german: Path | None = None) -> "Index":
        index = cls()
        with open(cities, encoding="utf-8") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if len(p) < 15:
                    continue
                gid, lat, lon, cc, population = int(p[0]), float(p[4]), float(p[5]), p[8], int(p[14] or 0)
                names = [p[1], p[2]]
                if population >= ALTERNATE_MIN_POPULATION:
                    # nur Namen in lateinischer Schrift, die anderen tippt hier niemand ein
                    names += [n for n in p[3].split(",") if n and not re.search(r"\d", n) and all(ord(ch) < 0x250 for ch in n)]
                keys = list(dict.fromkeys(k for k in (norm(n) for n in names) if k))
                index._rows.append((norm(p[1]), cc, lat, lon, population, keys, gid, p[1]))
                for key in keys:
                    old = index.cities.get((cc, key))
                    if not old or population > old[2]:
                        index.cities[(cc, key)] = (lat, lon, population, gid)
        if postal and Path(postal).exists():
            with open(postal, encoding="utf-8") as f:
                for line in f:
                    p = line.rstrip("\n").split("\t")
                    if len(p) >= 11 and p[9] and p[10]:
                        index.postal.setdefault((p[0], p[1]), (float(p[9]), float(p[10])))
        if german and Path(german).exists():
            for line in Path(german).read_text(encoding="utf-8").splitlines():
                gid, _, name = line.partition("\t")
                if gid.isdigit() and name:
                    index.german[int(gid)] = name
        return index

    def _city(self, cc: str, text: str) -> tuple[float, float, int, int] | None:
        key = norm(text)
        for candidate in (key, norm(_ascii(key)), re.sub(r"^\d{4,5}\s+", "", key)):
            hit = self.cities.get((cc, candidate))
            if hit:
                return hit
        return None

    def _name(self, cc: str, text: str) -> tuple[float, float] | None:
        hit = self._city(cc, text)
        return (hit[0], hit[1]) if hit else None

    def german_city(self, s: Job) -> str:
        """Deutscher Name des Orts der Stelle ("Köln" für "Cologne"), leer ohne Treffer oder ohne deutschen Namen."""
        cc = country_code(s)
        for part in PLACE_PARTS.split(s.place or ""):
            hit = self._city(cc, part) if cc and part else None
            if hit:
                return self.german.get(hit[3], "")
        return ""

    def locate(self, s: Job) -> tuple[float, float] | None:
        """Koordinaten einer Stelle: Postleitzahl aus Ort oder Anschrift, sonst der erste bekannte Ortsname."""
        cc = country_code(s)
        if not cc:
            return None
        for text in (s.place, s.address):
            for code in POSTAL_CODE.findall(text or ""):
                if (cc, code) in self.postal:
                    return self.postal[(cc, code)]
        for part in PLACE_PARTS.split(s.place or ""):
            if not part or code_from_text(part) and not self._name(cc, part):
                continue
            hit = self._name(cc, part)
            if hit:
                return hit
        return None

    def _place_from_title(self, s: Job) -> None:
        """Ort aus "... in <Ort>" oder vom Ende des Titels, wenn die Quelle keinen nennt oder ihr Ort unbekannt ist
        (eine Straße). Nur bekannte Orte, sonst bleibt alles, wie es ist."""
        cc = country_code(s)
        end = TITLE_END.search(s.title or "")
        for found in [m.group(1) for m in TITLE_PLACE.finditer(s.title or "")] + ([end.group(1)] if end else []):
            words = found.split()
            for n in (4, 3, 2, 1):
                name = " ".join(words[:n]).strip(" ,.;()")
                # "Stuttgart-Weilimdorf": den Stadtteil kennt das Verzeichnis nicht, die Stadt schon
                name = name if self._city(cc, name) else name.split("-")[0]
                if len(name) >= 3 and self._city(cc, name):
                    s.place = name
                    return

    def annotate(self, postings: list[Job]) -> int:
        """Setzt geo bei allen Stellen, die sich verorten lassen. Gibt die Zahl der verorteten Stellen zurück."""
        found = 0
        for s in postings:
            if not s.place and not s.remote:
                self._place_from_title(s)
            hit = None if s.remote and not s.place else self.locate(s)
            if not hit and s.place and not s.remote:  # etwa eine Straße als Ort ("Conventstr")
                self._place_from_title(s)
                hit = self.locate(s)
            s.geo = (round(hit[0], 3), round(hit[1], 3)) if hit else None
            s.city_de = self.german_city(s) if hit else ""
            # Dieselbe Stelle an mehreren Orten: auch die Orte der gebündelten Anzeigen zählen für Umkreis und Nähe
            for o in s.others:
                spot = self.locate(Job(source="", title="", url="", place=o.get("place", ""), country=s.country)) if o.get("place") else None
                if spot:
                    o["geo"] = [round(spot[0], 3), round(spot[1], 3)]
            found += bool(hit)
        return found

    def gazetteer(self, min_population: int = PAGE_MIN_POPULATION,
                  postal_countries: set[str] | tuple = POSTAL_COUNTRIES) -> dict:
        """Ortsverzeichnis für die Seite: Postleitzahlen der deutschsprachigen Länder und Ortsnamen
        [name, land, breite, länge]. Bei gleichem Namen in einem Land bleibt der größere Ort."""
        postal: dict[str, dict[str, list[float]]] = {}
        for (cc, code), (lat, lon) in self.postal.items():
            if cc in postal_countries:
                postal.setdefault(cc, {})[code] = [round(lat, 3), round(lon, 3)]
        best: dict[tuple[str, str], tuple[int, float, float]] = {}
        named = []
        for _name, cc, lat, lon, population, keys, gid, shown in self._rows:
            if population < min_population and cc not in postal_countries:
                continue
            # Jeder Ort einmal mit seinem Namen, für "Mein Standort"
            named.append([self.german.get(gid) or shown, cc, round(lat, 3), round(lon, 3)])
            for key in keys:
                if best.get((key, cc), (-1,))[0] < population:
                    best[(key, cc)] = (population, lat, lon)
        cities = [[key, cc, round(lat, 3), round(lon, 3)] for (key, cc), (_, lat, lon) in sorted(best.items())]
        return {"p": postal, "c": cities, "n": named, "source": "GeoNames, CC BY 4.0"}


def _download(net, url: str, member: str) -> str:
    data = net.session.get(url, timeout=120).content
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read(member).decode("utf-8")


def german_names(lines, wanted: set[int]) -> dict[int, str]:
    """Deutsche Namen aus alternateNamesV2: bevorzugte Namen zuerst, ohne Kurz-, Umgangs- und historische Namen."""
    found: dict[int, tuple[int, str]] = {}
    for line in lines:
        p = line.rstrip("\n").split("\t")
        if len(p) < 8 or p[2] != "de" or not p[1].isdigit() or int(p[1]) not in wanted or "1" in (p[5], p[6], p[7]):
            continue
        rank = 0 if p[4] == "1" else 1
        gid = int(p[1])
        if gid not in found or rank < found[gid][0]:
            found[gid] = (rank, p[3])
    return {gid: name for gid, (_, name) in found.items()}


def _write_german(net, cities: Path, target: Path) -> None:
    wanted = {int(line.split("\t", 1)[0]) for line in cities.read_text(encoding="utf-8").splitlines() if line[:1].isdigit()}
    with tempfile.TemporaryFile() as tmp:
        with net.session.get(ALTERNATE[1], timeout=600, stream=True) as r:
            r.raise_for_status()
            for chunk in r.iter_content(1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        with zipfile.ZipFile(tmp) as z, z.open(ALTERNATE[0]) as f:
            names = german_names(io.TextIOWrapper(f, encoding="utf-8"), wanted)
    target.write_text("".join(f"{gid}\t{name}\n" for gid, name in sorted(names.items())), encoding="utf-8")


def load(folder: Path, net) -> Index | None:
    """Ortsdaten aus dem Datenordner, bei Bedarf neu von GeoNames. None, wenn sie nicht zu bekommen sind."""
    folder.mkdir(parents=True, exist_ok=True)
    cities, postal = folder / CITIES[0], folder / "postal.txt"
    stale = lambda p: not p.exists() or time.time() - p.stat().st_mtime > REFRESH_DAYS * 86400
    try:
        if stale(cities):
            cities.write_text(_download(net, CITIES[1], CITIES[0]), encoding="utf-8")
        if stale(postal):
            parts = [_download(net, f"{BASE}/zip/{cc}.zip", f"{cc}.txt") for cc in POSTAL_COUNTRIES]
            postal.write_text("".join(parts), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        log.warning("Ortsdaten von GeoNames nicht geladen: %s", e)
        if not cities.exists():
            return None
    german = folder / GERMAN_FILE
    try:
        if stale(german):
            _write_german(net, cities, german)
    except Exception as e:  # noqa: BLE001  ohne deutsche Namen bleiben die Namen der Anzeigen
        log.warning("Deutsche Ortsnamen von GeoNames nicht geladen: %s", e)
    index = Index.from_files(cities, postal, german)
    log.info("Deutsche Ortsnamen: %d", len(index.german))
    return index


def write_gazetteer(index: Index, path: Path) -> None:
    path.write_text(json.dumps(index.gazetteer(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
