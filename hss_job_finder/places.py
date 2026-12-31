"""Ort einer Stelle aus Titel, Kurztext und Anzeigentext ableiten, wenn die Quelle keinen nennt.

Drei Wege, vom sichersten zum unsichersten:
1. ein beschriftetes Feld im Anzeigentext ("Job Location: Lisbon, Portugal", "Arbeitsort: Kassel"),
2. der Name der Einrichtung ("Universität Göttingen" -> Göttingen, "Goethe-Institut Paris" -> Paris),
3. ein Ländername im Titel einer Seitenquelle ("Fremdsprachenassistenzprogramm in Taiwan").
"""
from __future__ import annotations

import re

from .countries import CODE_TO_NAME, code_from_text
from .model import Job

# Beschriftete Ortsangaben. Die LINGUIST List schreibt die Felder ohne Zeilenumbruch hintereinander,
# deshalb endet die Angabe am nächsten bekannten Feldnamen.
_NEXT_FIELD = (r"(?=\s*(?:Web Address|Minimum Education|Job Title|Job Rank|Dates|Focus|Description|Special Qualifications|"
               r"Specialty Areas|Host Institution|Coordinating Institution|Website|Tuition|Registration)\b|\s*$)")
LABELLED = [
    re.compile(r"(?<![a-z])(?:Job )?Location:\s*([^:|]{2,70}?)" + _NEXT_FIELD),
    # interamt.de: "Einsatzort PLZ / Ort: 70499 Stuttgart"
    re.compile(r"\bEinsatzort\s+PLZ\s*/\s*Ort\s*:?\s*\d{5}\s+([A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:am|an der|im|bei|ob der)\s[A-ZÄÖÜ][\wäöüß]+)?)"),
    # Eine Anschrift: "Arbeitsort: Conventstr 14, 22089 Hamburg"
    re.compile(r"\b(?:Arbeitsort|Dienstort|Einsatzort|Beschäftigungsort|Standort)\s*:\s*[A-ZÄÖÜ][\wäöüß. -]{2,50}?\s\d{1,4}\s?[a-z]?\s*[,|·-]?\s*\d{5}\s+"
               r"([A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:am|an der|im|bei|ob der)\s[A-ZÄÖÜ][\wäöüß]+)?)"),
    re.compile(r"\b(?:Arbeitsort|Dienstort|Einsatzort|Beschäftigungsort|Standort)\s*:\s*(?:Goethe-Institut\s+)?"
               r"([A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:am|an der|im|bei|ob der)\s[A-ZÄÖÜ][\wäöüß]+)?)"),
    # Hueber-Jobbörse: "• KIT, Campus Süd 76131 Karlsruhe Baden-Württemberg Deutschland • Studienkolleg des KIT"
    re.compile(r"•\s[^•]{0,90}?\b\d{4,5}\s+([A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:am|an der|im|bei|ob der)\s[A-ZÄÖÜ][\wäöüß]+)?)"
               r"(?:\s[^•\d]{2,40}?)?\s(?:Deutschland|Österreich|Schweiz)\s+•"),
]
# Einrichtung mit Ortsnamen. Kleingeschriebene Fortsetzungen ("Hochschule für Technik") passen nicht.
_NAME = r"([A-ZÄÖÜ][a-zäöüß]+(?:[- ](?:am|an der|im|ob der)\s[A-ZÄÖÜ][a-zäöüß]+|-[A-ZÄÖÜ][a-zäöüß]+)?)"
INSTITUTION = [
    re.compile(r"\b(?:Universität|Uni|Technische Universität|TU|TH|FH|PH|Hochschule|Volkshochschule|VHS|vhs|"
               r"Goethe-Institut|Hansestadt|Landeshauptstadt|Stadtverwaltung)\s+(?:zu\s+|Bergakademie\s+)?" + _NAME),
    re.compile(r"\b(?:CAU|LMU|FAU|HU|FU|RWTH|KIT|MLU|JGU|WWU|RUB|HHU|OVGU|BTU|FSU|JLU|JMU)\s+" + _NAME),  # "CAU Kiel"
    re.compile(r"\bUniversity of\s+(?!Foreign|Applied|Fine|Performing|Art|Science|Technology|Education|Economics|International|Music|Agricult)"
               r"([A-Z][a-z]+(?: [A-Z][a-z]+)?)"),
    re.compile(r",\s*" + _NAME + r"\s+Bewerbungsende"),  # Museumsbund: "Einrichtung, Stadt Bewerbungsende: ..."
]
# Karten von Jobbörsen: "Vollzeit in Magdeburg (DE)", "in Langenhagen, Han (DE)", "in Trier (DE), Mülheim (DE)" (Jobware)
CARD_PLACE = re.compile(r"\bin\s+([A-ZÄÖÜ][\wäöüß.-]+(?:[ -](?:am|an der|im|ob der|[A-ZÄÖÜ][\wäöüß.-]+))*"
                        r"(?:,\s*[A-ZÄÖÜ][\wäöüß.]+)?)\s+\((DE|AT|CH|LU|LI)\)")
NOT_A_CITY = {"Deutschland", "Europa", "Bayern", "Hessen", "Sachsen", "Thüringen", "Niedersachsen", "Hohenheim", "Arts",
              "Applied", "Technology", "Education", "Stellenangebote", "Bewerbung", "Karriere", "Institut", "Ausland",
              "Angewandte", "Wirtschaft", "Technik", "Sprachen", "Stuttgart-Hohenheim", "Westküste",
              # Satzanfang nach dem Namen ("... am Goethe-Institut Die Ausbildung ..."). "Die" ist auch eine Stadt in Frankreich.
              "Die", "Der", "Das", "Den", "Dem", "Ein", "Eine", "Wir", "Sie", "Ihr", "Ihre", "Unser", "Unsere", "Und", "Oder",
              "Für", "Mit", "Bei", "Im", "In", "Am", "An", "Zum", "Zur", "Als", "Sind", "Ist", "Es", "Bitte", "Hier", "Jetzt",
              "Lehre", "Neu", "Mehr", "Stellen", "Kontakt", "Hauptverwaltung", "IB-Freiwilligendienste", "Goethe-Institut",
              # Volkshochschulen und Universitäten für mehrere Städte ("VHS Mittleres Taubertal")
              "Mittleres", "Oberes", "Unteres", "Südliches", "Nördliches", "Landkreis", "Kreis", "Detmold-Lemgo", "Duisburg-Essen", "Erlangen-Nürnberg",
              "Halle-Wittenberg", "Cottbus-Senftenberg", "Koblenz-Landau", "Kaiserslautern-Landau", "Eichstätt-Ingolstadt",
              # Hochschulen, die nicht nach einer Stadt heißen
              "Baden-Württemberg", "Nordrhein-Westfalen", "Schleswig-Holstein", "Rheinland-Pfalz", "Sachsen-Anhalt", "Mecklenburg-Vorpommern", "Rheinland",
              "Fresenius", "Macromedia", "Bonn-Rhein", "Ruhr", "Ruhr-West", "Niederrhein", "Rhein", "Rhein-Main", "Rhein-Waal", "Bonn-Rhein-Sieg", "Mittelhessen",
              "Anhalt", "Harz", "Ostfalia", "Ostwestfalen-Lippe", "Campus", "Döpfer", "Albstadt-Sigmaringen", "Mittweida-Roßwein", "Magdeburg-Stendal",
              "Merseburg-Halle", "Neubrandenburg-Stralsund", "Weihenstephan-Triesdorf", "Nordhausen-Sondershausen", "Hamm-Lippstadt", "Südwestfalen",
              "Westküste", "Emden-Leer", "Allgäu", "Medien", "Musik", "Gestaltung", "Polizei", "Kunst"}


# Städte außerhalb Deutschlands, die in den Quellen ohne Land vorkommen (Hochschulen in Österreich und der Schweiz)
CITY_COUNTRY = {"Zürich": "Schweiz", "Bern": "Schweiz", "Basel": "Schweiz", "Genf": "Schweiz", "Lausanne": "Schweiz",
                "Luzern": "Schweiz", "Winterthur": "Schweiz", "Freiburg im Üechtland": "Schweiz", "Wien": "Österreich",
                "Graz": "Österreich", "Linz": "Österreich", "Salzburg": "Österreich", "Innsbruck": "Österreich",
                "Klagenfurt": "Österreich", "Vaduz": "Liechtenstein", "Sankt Gallen": "Schweiz", "St. Gallen": "Schweiz", "St Gallen": "Schweiz",
                "Zug": "Schweiz", "Lugano": "Schweiz", "Montreux": "Schweiz"}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" .,;:-")


def from_text(text: str) -> str:
    """Beschriftete Ortsangabe aus dem Anzeigentext, sonst leer."""
    for pattern in LABELLED:
        m = pattern.search(text or "")
        if m:
            value = _clean(m.group(1))
            if 2 <= len(value) <= 70 and value not in NOT_A_CITY and not value.lower().startswith(("http", "online", "remote", "tbd")):
                return value
    return ""


def from_institution(text: str) -> tuple[str, str]:
    """(Stadt, Land) aus dem Namen einer Einrichtung. Ist der Name ein Land ("Goethe-Institut Bulgarien"),
    kommt nur das Land zurück."""
    for pattern in INSTITUTION:
        for m in pattern.finditer(text or ""):
            name = _clean(m.group(1))
            if name in NOT_A_CITY:
                continue
            # Ländernamen aus mehreren Wörtern ("Burkina Faso", "Côte d'Ivoire") zuerst prüfen
            tail = (text or "")[m.start(1):m.start(1) + 40].split()[:3]
            code = next((c for n in (3, 2, 1) if (c := code_from_text(" ".join(tail[:n]).strip(" ,.()|")))), "")
            if code:
                return "", CODE_TO_NAME.get(code, "")
            return name, ""
    return "", ""


def complete(posting: Job, text: str = "") -> None:
    """Trägt Ort und Land nach, wenn sie fehlen. Vorhandene Angaben der Quelle bleiben unverändert."""
    posting.remote = posting.remote or fully_remote(posting, text)
    open_country = posting.country.strip().lower() in ("", "ort offen")
    if not posting.place:
        labelled = from_text(text)
        if labelled:
            posting.place = labelled
            code = code_from_text(labelled)
            if open_country and (code or labelled in CITY_COUNTRY):
                posting.country = CITY_COUNTRY.get(labelled) or CODE_TO_NAME.get(code, posting.country)
                open_country = False
    if not posting.place:
        city, country = from_institution(f"{posting.title} | {posting.employer} | {posting.context}")
        if city:
            posting.place = city
            if open_country and city in CITY_COUNTRY:
                posting.country = CITY_COUNTRY[city]
                open_country = False
        if country and open_country:
            posting.country = country
            open_country = False
    if not posting.place:
        m = CARD_PLACE.search(posting.context or "")
        if m:
            posting.place = _clean(m.group(1))
            if open_country and m.group(2) != "DE":
                posting.country = CODE_TO_NAME.get(m.group(2), posting.country)
                open_country = False
    # Seitenquellen (Stellenbretter von Instituten) nennen das Land oft nur im Titel
    if open_country and posting.require_job_word:
        code = code_from_text(posting.title)
        if code and code != "DE":
            posting.country = CODE_TO_NAME.get(code, "")
            open_country = False
    if open_country and posting.place:
        named = SEARCHED_IN.search(posting.title) or SCHOOL_ABROAD.match(posting.employer)
        code = code_from_text(named[1]) if named else ""
        if code and code != "DE":
            posting.country = CODE_TO_NAME.get(code, "")


# Die Quelle nennt nur die Stadt, das Land steht im Titel ("Prüfer:in in China gesucht") oder im Namen der Schule ("Deutsche Schule
# San Salvador, El Salvador"). Ohne Land gälte die Stelle als eine in Deutschland (28.12.2026)
SEARCHED_IN = re.compile(r"\bin\s+(?:der\s+|den\s+|dem\s+)?([A-ZÄÖÜ][\w-]+(?:\s[A-ZÄÖÜ][\w-]+)?)\s+gesucht")
SCHOOL_ABROAD = re.compile(r"Deutsche\s+(?:\w+\s+)?Schule\b.*,\s*([^,]+)$")


# Vollständig ortsunabhängige Stellen. "Homeoffice möglich" oder Hybrid reicht nicht.
REMOTE_PLACE = re.compile(r"^\s*(ระยะไกล|zdalnie|praca zdalna|remoto|en remoto|a distancia|à distance|thuiswerk\w*|remote|home[- ]?office|work from home|desde casa|teletrabajo|t[ée]l[ée]travail|online|virtual|"
                          r"ortsunabhängig|bundesweit remote|deutschlandweit remote)\b", re.I)
REMOTE_TITLE = re.compile(r"\b(remote|im home[- ]?office|100 ?% ?home[- ]?office|ortsunabhängig|virtuell\w*|"
                          r"online[- ]?(?:lehrkr\w+|dozent\w*|trainer\w*|tutor\w*|lehrer\w*|unterricht\w*|kurs\w*|sprachkurs\w*|teacher|tutor|german))\b", re.I)
REMOTE_TEXT = re.compile(r"\b(100 ?% ?(?:remote|home[- ]?office|online|ortsunabhängig|mobil\w*)|full[y -]{1,2}remote|fully online|remote[- ]only|"
                         r"(?:vollständig|komplett|ausschließlich|rein) (?:remote|online|im home[- ]?office|ortsunabhängig|von zu ?hause)|"
                         r"ortsunabhängig\w* (?:arbeiten|tätigkeit|stelle)|work from anywhere|(?:this is a|fully) remote (?:position|role|job)|"
                         r"deutschlandweit remote|remote[- ]first)\b", re.I)
NOT_FULLY_REMOTE = re.compile(r"\b(hybrid\w*|teilweise (?:remote|im home[- ]?office)|anteilig\w* (?:remote|home[- ]?office)|"
                              r"partly remote|partially remote|präsenzpflicht|tage? (?:pro|die|in der) woche (?:im büro|vor ort))\b", re.I)


# "Bitte bewerben Sie sich ausschließlich online" betrifft die Bewerbung, nicht die Arbeit (Phorms, DIW, 12/2026)
APPLICATION = re.compile(r"bewerb\w*|unterlagen|einreich\w*|\breichen\b|zusend\w*|application|apply|portal|formular", re.I)


def _remote_statement(body: str) -> bool:
    """Ein Satz des Anzeigentexts nennt die Arbeit ortsunabhängig. Sätze über die Bewerbung zählen nicht."""
    for m in REMOTE_TEXT.finditer(body):
        start = max(body.rfind(c, 0, m.start()) for c in ".!?\n") + 1
        ends = [i for i in (body.find(c, m.end()) for c in ".!?\n") if i >= 0]
        if not APPLICATION.search(body[start:min(ends) if ends else len(body)]):
            return True
    return False


def fully_remote(posting: Job, text: str = "") -> bool:
    """Ortsangabe, Titel oder Anzeigentext nennen die Stelle ausdrücklich ortsunabhängig."""
    head = f"{posting.title} {posting.place}"
    if NOT_FULLY_REMOTE.search(head):
        return False
    if REMOTE_PLACE.match(posting.place or "") or REMOTE_TITLE.search(posting.title or ""):
        return True
    body = " ".join(x for x in (posting.context, posting.description, text) if x)
    return _remote_statement(body) and not NOT_FULLY_REMOTE.search(body)


# ---------- Postanschrift aus dem Anzeigentext ----------
_STREET_END = (r"(?i:straße|strasse|str\.|weg|platz|allee|gasse|ring|damm|ufer|chaussee|markt|steig|pfad|"
               r"wall|graben|hof|berg|kai|promenade)")
# "Musterstraße 12, 70173 Stuttgart" oder "Am Hof 3a · 1010 Wien". Postleitzahl mit 4 oder 5 Ziffern.
ADDRESS = re.compile(
    rf"\b((?:[A-ZÄÖÜ][\wäöüß.-]{{0,30}}\s+){{0,3}}[A-ZÄÖÜ]?[\wäöüß.-]{{0,30}}{_STREET_END})\s+(\d{{1,4}}\s?[a-zA-Z]?)\s*[,·|/-]?\s*"
    r"(?:D-|A-|CH-)?(\d{4,5})\s+([A-ZÄÖÜ][\wäöüß.-]+(?:\s(?:am|an der|im|bei|ob der)\s[A-ZÄÖÜ][\wäöüß.-]+)?)")


# Hausnummer und Postleitzahl kurz hintereinander. Nur um solche Stellen herum wird die volle Anschrift
# gesucht, sonst braucht ADDRESS bei langen Texten mit vielen Bindestrich-Wörtern sehr lange.
_NUMBER_PLZ = re.compile(r"\d{1,4}\s?[a-zA-Z]?\s*[,·|/-]?\s*(?:D-|A-|CH-)?\d{4,5}\s+[A-ZÄÖÜ]")


def address_from_text(text: str) -> str:
    """Erste Postanschrift im Text als "Straße Nr, PLZ Ort", sonst leer."""
    text = text or ""
    m = None
    for hit in _NUMBER_PLZ.finditer(text):
        start = max(0, hit.start() - 120)
        m = ADDRESS.search(text[start:hit.end() + 80])
        if m:
            break
    if not m:
        return ""
    street, number, plz, city = (g.strip(" .,;") for g in m.groups())
    return f"{street} {number}, {plz} {city}"
