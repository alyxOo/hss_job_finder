"""Technische Redaktion: Titel, Ausschlüsse und Stellen, die ein Technikstudium verlangen."""
from __future__ import annotations

import re

from .base import I

# Technische Redaktion: Stellen, die Anleitungen und Dokumentation schreiben. In den Bereich kommen nur Titel,
# die das ausdrücklich sagen. Wer ein Technikfach verlangt, fällt nach dem Lesen der Anzeige heraus
# (technical_degree_required, angewandt in cli.exclusions).
TECHWRITING_TITLE = re.compile(
    r"(?:technische(?:[rn]|:r|/r|\*r|_r)?|\btechn\.)\s+redakt\w*|redakt\w*\s+(?:\(\S+\)\s+)?(?:für\s+(?:die\s+)?)?technische\w*\s+dokumentation|"
    r"redakteur\w*\s+(?:\(\S+\)\s+)?(?:beschreibende\s+)?dokumentation|technical\s+writ\w*|technical\s+author|technische[rn]?\s+autor\w*|"
    r"redakt\w*[^.]{0,30}\btechnische\w*\s+dokumentation|technische[rn]?\s+schreiber\w*|"
    r"(?:mitarbeiter|sachbearbeiter|spezialist|experte|referent|fachkraft)\w*\s+(?:\(\S+\)\s+)?(?:in\s+der\s+|für\s+(?:die\s+)?|der\s+)?"
    r"technische\w*\s+(?:dokumentation|kommunikation|redaktion)|information\s+developer|documentation\s+(?:specialist|writer)|"
    # Durchsicht 30.12.2026: Koordination, Anführungszeichen und Bindestrich vor dem Fach, Schweiz und Frankreich
    r"(?:mitarbeiter|sachbearbeiter|spezialist|expert|referent|fachkraft|koordinator|assistent)\w*[^.|]{0,25}?\btechnische\w*\W{1,3}(?:dokumentation|redaktion)|"
    r"technische[rn]?\s+dokumentations(?:fachkraft|spezialist|mitarbeit)\w*|^\W*technische\s+dokumentation\W*$|technik-?\s?redakt\w*|\btech\s+writer|"
    r"\b(?:stage|stagiaire)\s+documentation\s+technique|"
    r"technische[rn]?\s+kommunikation|r[ée]dact(?:eur|rice)\w*\s+techniques?|redactor\w*(?:/a)?\s+t\S{0,4}cnic\w*|"
    r"r[ée]dact(?:eur|rice)\w*\s+(?:de\s+la\s+|de\s+)?(?:documentation\s+technique|manuels?\b|service\s+bulletin)|"
    # Stellentitel aus dem Raum Stuttgart (StepStone, 19.12.2026): Thales, BITZER
    r"technical\s+publications?\s+(?:engineer|specialist|author|editor)|technical\s+content\s+(?:editor|writer|specialist)", I)
# Ausbildungen, Studierendenstellen und Ingenieursstellen mit Dokumentationsanteil gehören nicht dazu
TECHWRITING_NOT = re.compile(r"abschlussarbeit|thesis|duales?\s+studium|ausbildung\s+zu|"
                             r"\bsenior\b|\blead\b|head\s+of|team\s+leader|director|redaktionsleit\w*|"
                             r"auszubildende|azubi|ing[ée]nieur|(?<!publication )(?<!publications )engineer\b|techniker|konstrukteur|clinical|clinician|medical|klinisch|pflege", I)
TECH_FIELD = re.compile(
    r"maschinenbau\w*|elektrotechnik\w*|ingenieur(?!dienst|büro|gesellschaft|leistung|unternehmen)\w*|mechatronik\w*|\btechniker\w*|verfahrenstechnik|fahrzeugtechnik|"
    r"luft-\s*und\s*raumfahrt\w*|informatik\w*|naturwissenschaft\w*|\bmint\b|elektroniker\w*|mechaniker\w*|\bmeister\w*|"
    r"technische[nrs]?\s+(?:aus|berufsaus)bildung|technischen\s+beruf\w*|technische[nrs]?\s+studium|technischen\s+studiengang|"
    r"technische[nrs]?\s+(?:fach)?hochschulstudium|technische[nrs]?\s+abschluss|technische[nrs]?\s+fachrichtung|"
    r"technischen\s+(?:aus|berufsaus)bildung|technischen\s+abschluss|technischen\s+fachrichtung|technische[nr]?\s+(?:zeichner|produktdesigner)\w*", I)
QUALIFICATION = re.compile(r"studium|studiengang|abschluss|ausbildung|qualifikation|qualifiziert|quereinst|hintergrund|background|degree|"
                           r"\bbachelor|\bmaster|diplom|fachrichtung|vorbildung|werdegang", I)


# Woran man im Text einer Redaktionsstelle erkennt, dass es um technische Dokumentation geht
TECH_DOCUMENT = re.compile(
    r"\btechn(?:ische\w*|\.)\s+(?:dokument\w*|redakt\w*|unterlagen|handb[uü]ch\w*)|technical\s+(?:documentation|writing)|"
    r"\b(?:betriebs|bedienungs|wartungs|montage|installations|instandhaltungs)-?(?:anleitung|unterlage|handb[uü]ch)\w*|"
    r"\b(?:betriebs|bedienungs|wartungs|installations)-(?=[\w\s,/-]{0,60}(?:anleitung|unterlagen))|"
    r"\w*(?:produkt|anlagen|maschinen|geräte)dokumentation\w*|maschinenrichtlinie|\bschema\s+st4\b", I)


def technical_documentation(text: str) -> bool:
    """Schreibt die Stelle Anleitungen und Handbücher? Dafür braucht es zwei verschiedene Hinweise, eine einzelne
    Bedienungsanleitung erwähnt auch ein Online-Magazin."""
    return len({m.group(0).lower() for m in TECH_DOCUMENT.finditer(text or "")}) >= 2


def technical_degree_required(text: str) -> str:
    """Textstelle, an der die Anzeige ein Technikfach als Studium oder Ausbildung verlangt, sonst "".

    Gezählt wird ein Technikfach in einem Satz über die Qualifikation. Steht im selben Satzteil nur ein Wunsch
    ("von Vorteil", "idealerweise"), zählt es nicht. "Technische Redaktion oder Maschinenbau" zählt: Die Anzeige
    nennt dann nur technische Wege."""
    for sentence in re.split(r"(?<=[.!?;•])\s+|\n+|\s[-*•]\s", text or ""):
        if not QUALIFICATION.search(sentence):
            continue
        for m in TECH_FIELD.finditer(sentence):
            clause = re.split(r",|\bsowie\b", sentence[max(0, m.start() - 80):m.end() + 80])
            near = next((c for c in clause if m.group(0) in c), sentence)
            if re.search(r"von\s+vorteil|wünschenswert|idealerweise|gerne\s+gesehen|ein\s+plus|vorteilhaft|nice\s+to\s+have|"
                         r"\bplus\b|desirable|preferred", near, I):
                continue
            return re.sub(r"\s+", " ", sentence.strip())[:220]
    return ""
