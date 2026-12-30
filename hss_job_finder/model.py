"""Gemeinsames Datenmodell für alle Quellen."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field


# Zeichen aus der alten Windows-Kodierung, die als Steuerzeichen ankommen: \x84 ist „, \x96 ist –
WINDOWS_CHARACTERS = {i: bytes([i]).decode("cp1252", "ignore") or None for i in range(0x80, 0xa0)}
CHARACTER_CODE = re.compile(r"&(?:#\d{1,7}|#x[0-9a-fA-F]{1,6}|[a-zA-Z]{2,8});")


def normalize_text(text: str) -> str:
    """Leerraum zusammenfassen und Ränder abschneiden."""
    text = CHARACTER_CODE.sub(lambda m: html.unescape(m[0]), text or "")  # "GmbH &amp; Co. KG" aus doppelt kodierten Seiten
    text = re.sub(r"[\u00ad\u200b\u200c\u200d\u2060\ufeff]", "", text)  # auch weiche Trennstriche
    text = re.sub(r"(?<=\d)¿(?=\d)", "–", text.translate(WINDOWS_CHARACTERS))  # auch "Schulstufen 7¿9"
    text = text.replace("\u2217", "*")  # "Mitarbeiter∗in" mit dem Rechenzeichen
    return re.sub(r"\s+", " ", text).strip()


LINE_BULLET = re.compile("^[-–—*·•▪■●○◦‣➢➤►▶→✓✔✅❖¿\uf0b7\uf0a7]\\s+(?=\\S)")


def normalize_lines(text: str) -> str:
    """Wie normalize_text, aber Zeilen und Listenpunkte bleiben. Jeder Listenpunkt beginnt mit "• ", zwischen zwei Punkten steht keine leere
    Zeile."""
    lines = [LINE_BULLET.sub("• ", normalize_text(line)) for line in (text or "").splitlines()]
    return re.sub(r"(?m)^(•.*)\n\n(?=•)", r"\1\n", re.sub(r"\n{3,}", "\n\n", "\n".join(lines))).strip()


EMPLOYER_LABEL = re.compile(r"^(?:(?:premium|neu|top)\s+)*arbeitgeber:\s*", re.I)


def employer_name(text: str) -> str:
    """Name des Arbeitgebers ohne die Marken davor ("Neu Arbeitgeber: S. Fischer Verlag GmbH", KULTweet)."""
    return EMPLOYER_LABEL.sub("", normalize_text(text))


@dataclass
class Job:
    source: str                 # z. B. "Arbeitsagentur", "Goethe-Institut Paris"
    title: str
    url: str
    employer: str = ""
    place: str = ""
    country: str = ""              # leer oder "Deutschland" heißt Inland
    date_text: str = ""             # Veröffentlichung, Beginn oder Frist, wie die Quelle es liefert
    context: str = ""           # Umgebungstext für Filter und Hinweise
    trusted: bool = False  # Quelle ist selbst schon DaF-nah (Goethe, DAAD)
    require_job_word: bool = False  # Seitenbeobachter: Titel muss nach Stelle klingen
    manual: bool = False  # aus einer Handliste (von Hand geprüft oder vom Browser-Skript schon gefiltert): kein Themenfilter
    always_show: bool = False  # z. B. "Seite geändert", ohne Filter
    description: str = ""      # voller Anzeigentext, falls vorhanden (für Anforderungen und Sprachen)
    read_text: str = ""        # in diesem Lauf gelesener Anzeigentext, nur für die Durchsicht (--review), wird nicht gemerkt
    ad_language: str = ""  # "de" oder "en", wenn bekannt
    preset_area: str = ""   # Quelle gehört fest zu einem Bereich: "daf" (Goethe, DAAD), "linguistik" (LINGUIST List)
    # Vom Filter gesetzt
    score_points: int = 0
    hints: list[str] = field(default_factory=list)
    new: bool = False
    first_seen: str = ""
    requirements: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    ad_read: bool = False
    areas: list[str] = field(default_factory=list)
    level: str = ""
    salary: str = ""            # wie angegeben, z. B. "TV-L E13" oder "24–26 €/Std"
    age_min: int | None = None  # Altersgrenze für Bewerbende laut Anzeige
    age_max: int | None = None
    whv_max: int | None = None    # Höchstalter für ein Working-Holiday-Visum im Land der Stelle
    subfields: list[str] = field(default_factory=list)  # Linguistik: phonetik, syntax, ...
    any_degree: bool = False  # Anzeige verlangt nur einen Abschluss, kein bestimmtes Fach
    others: list[dict] = field(default_factory=list)  # dieselbe Stelle bei anderen Quellen oder an anderen Orten
    dead: bool = False             # Anzeige antwortet mit 404 oder 410, also nicht mehr online
    weekly_hours: float | None = None  # Wochenstunden laut Anzeige, stehen auf der Seite neben dem Gehalt
    hurdles: list[str] = field(default_factory=list)  # was laut Anzeige fehlt (Promotion, Lehramt, Sprache ...)
    highlight: bool = False        # wird im Bericht oben angeheftet
    address: str = ""             # Postanschrift aus dem Anzeigentext
    deadline: str = ""            # Bewerbungsfrist als ISO-Datum, aus dem Datumsfeld oder dem Anzeigentext
    hum_q: str | None = None       # "fits", "general" oder "" laut Anzeigentext, None = noch nicht gelesen
    evidence: dict = field(default_factory=dict)  # Anforderung -> Textstelle der Anzeige, die sie belegt
    rules: int = 0  # Stand der Regeln, nach denen die Anzeige gelesen ist (details.CACHE_VERSION)
    work: list[str] = field(default_factory=list)  # laut Anzeige: Homeoffice, Gleitzeit, befristet, unbefristet, Anstellung, Honorar, Zeitarbeit
    geo_mis: str = ""              # Textstelle, an der nur ein für Kulturgeographie fremdes Fach verlangt wird
    fit_deg: str = ""              # Textstelle mit einem Studium, das ein Abschluss in Kulturgeographie erfüllt
    # Verlangtes Studium je Fachgebiet: {"ling": ["soft", Textstelle, "similar"]}, Arten und Verbindlichkeit siehe filters/degrees.py
    degree_fit: dict[str, list[str]] = field(default_factory=dict)
    biz_req: str = ""              # Textstelle, an der nur ein Wirtschafts- oder Designfach verlangt wird (Marketing)
    tech_req: str = ""             # Textstelle, an der ein Technikfach verlangt wird (Technische Redaktion)
    tech_doc: bool = False         # Redaktionsstelle, die laut Anzeige technische Dokumentation schreibt
    remote: bool = False           # laut Quelle oder Anzeigentext vollständig ortsunabhängig
    reused_url: bool = False       # die Adresse gehört nacheinander zu verschiedenen Anzeigen (IDS Mannheim: stelle1, stelle2)
    still_listed: bool = False     # steht auf der Karriereseite des Arbeitgebers, ist also noch offen, auch wenn sie älter ist
    sites: list[str] = field(default_factory=list)  # Orte des Arbeitgebers, gelten, wenn die Anzeige keinen nennt (geo.py)
    from_run: str = ""            # Datum, wenn die Stelle aus einem früheren Lauf übernommen wurde (Quelle ausgefallen)
    from_page: dict = field(default_factory=dict)  # Arbeitgeber, Ort, Land, Frist aus den schema.org-Daten der Anzeigenseite
    start: str = ""                # Beginn laut Anzeige: ISO-Datum oder "sofort"
    term_end: str = ""             # befristet bis (ISO-Datum)
    term_months: int = 0           # befristet für so viele Monate, wenn die Anzeige eine Dauer statt eines Datums nennt
    geo: tuple[float, float] | None = None  # Breite und Länge des Orts (geo.py), für den Umkreisfilter der Seite
    city_de: str = ""  # deutscher Name des Orts, wenn die Stelle über den Ortsnamen verortet ist (geo.py)
    district: str = ""  # Berlin: "Berlin-<Ortsteil> (<Bezirk>)" oder "Berlin-<Bezirk>" (berlin.py)
    found_by: list[str] = field(default_factory=list)  # Suchbegriffe, die sie gefunden haben: "Arbeitsagentur: Redakteur (Berlin)"
    dropped: str = ""  # nach dem Lesen gestrichen, mit dem Grund (für die Durchsicht der Treffer)
    # Fachgebiet der Suche, die die Stelle gefunden hat: "geo" (Kulturgeographie) oder leer (alle Fachgebiete).
    # Eine Stelle aus einer Suche für die Kulturgeographie bekommt nur Bereiche dieses Fachgebiets.
    field: str = ""

    def __post_init__(self) -> None:
        self.title = normalize_text(self.title)
        self.employer = normalize_text(self.employer)
        self.place = normalize_text(self.place)
        self.context = normalize_text(self.context)[:600]

    def note_term(self, portal: str, term: str, where: str = "") -> None:
        """Merkt einen Suchbegriff, der die Stelle gefunden hat. So zeigt die Durchsicht (--review), was ein Begriff bringt."""
        note = f"{portal}: {term}{f' ({where})' if where else ''}"
        if note not in self.found_by:
            self.found_by.append(note)

    @property
    def key(self) -> str:
        """Stabiler Schlüssel für 'schon gesehen'.

        Eine eigene URL je Stelle ist der beste Schlüssel. Zeigt die URL nur
        auf die Sammelseite (Anker oder gleiche Seite für mehrere Einträge),
        zählt der Titel mit, ebenso bei Adressen, die nacheinander zu
        verschiedenen Anzeigen gehören (reused_url).
        """
        base = self.url
        if "#" in self.url or not self.url or self.reused_url:
            base = f"{self.url.split('#')[0]}|{self.title.lower()}"
        return hashlib.sha1(f"{self.source}|{base}".encode()).hexdigest()[:16]

    @property
    def abroad(self) -> bool:
        return bool(self.country) and self.country.lower() not in {"deutschland", "germany", "de"}
