"""Bezirk und Ortsteil für Stellen in Berlin.

Die Seite zeigt bei Berliner Stellen "Berlin-<Bezirk>" oder "Berlin-<Ortsteil> (<Bezirk>)", wenn die Anzeige eine
Postleitzahl, einen Ortsteil oder ein Bezirksamt nennt. Gesucht wird nur in Ort, Anschrift, Arbeitgeber und Titel,
und nur bei Stellen, die in Berlin liegen. "Mitte" oder "Wedding" in anderem Zusammenhang zählen so nicht.

Quellen (geprüft 18.12.2026):
- Bezirke und ihre 97 Ortsteile: Liste der Ortsteile Berlins (Wikipedia, Stand seit 2012 unverändert)
- Postleitzahlen: Flächen aus berlin-postal-code-areas 1.6.0 (derhuerst, ISC, Daten der Geodateninfrastruktur Berlin)
  und Bezirksgrenzen aus berlin-shapes (m-hoerz, CC BY 3.0 DE, Amt für Statistik Berlin-Brandenburg). Jede
  Postleitzahl gehört zu dem Bezirk, in dem der größte Teil ihrer Fläche liegt. Bei 10789, 10965, 13051 und 13629
  liegt ein Viertel bis die Hälfte der Fläche in einem Nachbarbezirk. Postleitzahlen außerhalb von 10115 bis 14199
  (etwa 15537 Erkner) gehören zu Orten in Brandenburg und fehlen deshalb.
"""
from __future__ import annotations

import re

from .countries import country_code
from .model import Job

BEZIRKE = ("Mitte", "Friedrichshain-Kreuzberg", "Pankow", "Charlottenburg-Wilmersdorf", "Spandau", "Steglitz-Zehlendorf",
           "Tempelhof-Schöneberg", "Neukölln", "Treptow-Köpenick", "Marzahn-Hellersdorf", "Lichtenberg", "Reinickendorf")

_PLZ = {
    "Mitte": "10115 10117 10119 10178 10179 10551 10553 10555 10557 10559 10785 10787 13347 13349 13351 13353 13355 13357 13359",
    "Friedrichshain-Kreuzberg": "10243 10245 10247 10249 10961 10963 10965 10967 10969 10997 10999",
    "Pankow": "10405 10407 10409 10435 10437 10439 13086 13088 13089 13125 13127 13129 13156 13158 13159 13187 13189",
    "Charlottenburg-Wilmersdorf": "10585 10587 10589 10623 10625 10627 10629 10707 10709 10711 10713 10715 10717 10719 10789 13627 14050 14052 14053 14055 14057 14059 14193 14197 14199",
    "Spandau": "13581 13583 13585 13587 13589 13591 13593 13595 13597 13599 13629 14089",
    "Steglitz-Zehlendorf": "12163 12165 12167 12169 12203 12205 12207 12209 12247 12249 14109 14129 14163 14165 14167 14169 14195",
    "Tempelhof-Schöneberg": "10777 10779 10781 10783 10823 10825 10827 10829 12099 12101 12103 12105 12107 12109 12157 12159 12161 12277 12279 12305 12307 12309",
    "Neukölln": "12043 12045 12047 12049 12051 12053 12055 12057 12059 12347 12349 12351 12353 12355 12357 12359",
    "Treptow-Köpenick": "12435 12437 12439 12459 12487 12489 12524 12526 12527 12555 12557 12559 12587 12589",
    "Marzahn-Hellersdorf": "12619 12621 12623 12627 12629 12679 12681 12683 12685 12687 12689",
    "Lichtenberg": "10315 10317 10318 10319 10365 10367 10369 13051 13053 13055 13057 13059",
    "Reinickendorf": "13403 13405 13407 13409 13435 13437 13439 13465 13467 13469 13503 13505 13507 13509",
}
PLZ_BEZIRK = {plz: bezirk for bezirk, codes in _PLZ.items() for plz in codes.split()}

_ORTSTEILE = {
    "Mitte": "Mitte, Moabit, Hansaviertel, Tiergarten, Wedding, Gesundbrunnen",
    "Friedrichshain-Kreuzberg": "Friedrichshain, Kreuzberg",
    "Pankow": "Prenzlauer Berg, Weißensee, Blankenburg, Heinersdorf, Karow, Stadtrandsiedlung Malchow, Pankow, Blankenfelde, "
              "Buch, Französisch Buchholz, Niederschönhausen, Rosenthal, Wilhelmsruh",
    "Charlottenburg-Wilmersdorf": "Charlottenburg, Wilmersdorf, Schmargendorf, Grunewald, Westend, Charlottenburg-Nord, Halensee",
    "Spandau": "Spandau, Haselhorst, Siemensstadt, Staaken, Gatow, Kladow, Hakenfelde, Falkenhagener Feld, Wilhelmstadt",
    "Steglitz-Zehlendorf": "Steglitz, Lichterfelde, Lankwitz, Zehlendorf, Dahlem, Nikolassee, Wannsee, Schlachtensee",
    "Tempelhof-Schöneberg": "Schöneberg, Friedenau, Tempelhof, Mariendorf, Marienfelde, Lichtenrade",
    "Neukölln": "Neukölln, Britz, Buckow, Rudow, Gropiusstadt",
    "Treptow-Köpenick": "Alt-Treptow, Plänterwald, Baumschulenweg, Johannisthal, Niederschöneweide, Altglienicke, Adlershof, "
                        "Bohnsdorf, Oberschöneweide, Köpenick, Friedrichshagen, Rahnsdorf, Grünau, Müggelheim, Schmöckwitz",
    "Marzahn-Hellersdorf": "Marzahn, Biesdorf, Kaulsdorf, Mahlsdorf, Hellersdorf",
    "Lichtenberg": "Friedrichsfelde, Karlshorst, Lichtenberg, Falkenberg, Malchow, Wartenberg, Neu-Hohenschönhausen, "
                   "Alt-Hohenschönhausen, Fennpfuhl, Rummelsburg",
    "Reinickendorf": "Reinickendorf, Tegel, Konradshöhe, Heiligensee, Frohnau, Hermsdorf, Waidmannslust, Lübars, Wittenau, "
                     "Märkisches Viertel, Borsigwalde",
}
ORTSTEILE = {name.strip(): bezirk for bezirk, names in _ORTSTEILE.items() for name in names.split(",")}
# Gängige Namen, die kein amtlicher Ortsteil sind
ALIASES = {"Hohenschönhausen": "Lichtenberg", "Schöneweide": "Treptow-Köpenick", "Treptow": "Treptow-Köpenick",
           "Prenzlberg": "Pankow"}

# Längere Namen zuerst, damit "Charlottenburg-Nord" vor "Charlottenburg" und der Bezirk vor dem Ortsteil greift
_NAMES = sorted({**ORTSTEILE, **ALIASES, **{b: b for b in BEZIRKE}}, key=len, reverse=True)
_ALT = "|".join(re.escape(n) for n in _NAMES)
# "Berlin-Kreuzberg", "Berlin Kreuzberg", "Berlin (Spandau)", "Kreuzberg, Berlin", "12043 Berlin-Neukölln"
NAMED = re.compile(rf"\bBerlin\s*(?:-|–|\s|\(|,\s*)\s*({_ALT})(?![\w-])|(?<![\w-])({_ALT})\s*(?:,|\)|/)?\s*Berlin\b")
# Bezirksamt als Arbeitgeber: "Bezirksamt Spandau von Berlin", "BA Pankow von Berlin"
OFFICE = re.compile(rf"\b(?:Bezirksamt|BA)\s+({'|'.join(re.escape(b) for b in sorted(BEZIRKE, key=len, reverse=True))})\b")
PLZ = re.compile(r"\b(1[0-4]\d{3})\s+Berlin\b|\b(1[0-4]\d{3})\b")
IN_BERLIN = re.compile(r"\bBerlin\b")


def _bezirk_of(name: str) -> str:
    return name if name in BEZIRKE else ORTSTEILE.get(name) or ALIASES.get(name, "")


def _label(name: str) -> str:
    bezirk = _bezirk_of(name)
    return f"Berlin-{name}" if name == bezirk else f"Berlin-{name} ({bezirk})"


def district(s: Job) -> str:
    """"Berlin-<Ortsteil> (<Bezirk>)" oder "Berlin-<Bezirk>", leer, wenn die Stelle nicht in Berlin liegt oder die
    Anzeige nichts Genaueres nennt."""
    if country_code(s) not in ("", "DE"):
        return ""
    employer = re.sub(r"Charlottenburg-\s+Wilmersdorf", "Charlottenburg-Wilmersdorf", s.employer or "")
    office = OFFICE.search(employer)
    where = f"{s.place} | {s.address}"
    if not IN_BERLIN.search(where) and not (office and not s.place):
        return ""
    for text in (s.place, s.address, s.title):
        m = NAMED.search(text or "")
        if m:
            return _label(m.group(1) or m.group(2))
    if office:
        return f"Berlin-{office.group(1)}"
    for text in (s.place, s.address):
        for m in PLZ.finditer(text or ""):
            code = m.group(1) or m.group(2)
            if code in PLZ_BEZIRK and (m.group(1) or IN_BERLIN.search(text)):
                return f"Berlin-{PLZ_BEZIRK[code]}"
    return ""


def annotate(postings: list[Job]) -> int:
    """Setzt district bei allen Stellen. Gibt die Zahl der Stellen mit Bezirk zurück."""
    for s in postings:
        s.district = district(s)
    return sum(bool(s.district) for s in postings)
