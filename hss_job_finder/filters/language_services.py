"""Sprachdienste: Terminologie, Lokalisierung, Leichte Sprache, UX-Writing."""
from __future__ import annotations

import re

from .base import I
from .techwriting import TECHWRITING_TITLE
from .linguistics import _LANGUAGE_NAMES, other_language_pair
from .annotation import ANNOTATION_GERMAN

# Sprachdienste: Terminologie, Lokalisierung, Leichte Sprache, Lexikografie, UX-Writing, Conversation Design,
# Taxonomien. Übersetzen und Dolmetschen zwischen Sprachen gehört nicht dazu, Leichte Sprache schon.
LANGSERV_TITLE = re.compile(
    r"terminolog\w*|lexico(?:graph|graf)\w*|lokalisierungs\w*|locali[sz]ation\s+(?:manager|specialist|spezialist|coordinator|koordinat\w*|project|projekt|"
    r"lead|expert)\w*|(?:leichte|einfache)[rn]?\s+sprache|lexiko(?:graph|graf)\w*|wörterbuch\w*|ux[-\s]?writ\w*|"
    r"(?:ux|text|copy)[-\s]?content[-\s]?design\w*|content[-\s]?design\w*\s*[(/,-]?\s*(?:ux|writ|text)\w*|"
    r"dialog(?:e|ue)?[-\s]?design\w*|conversation(?:al)?[-\s]+(?:design|ai\s+design|architect)\w*|chatbot[-\s]?(?:design|redakt|autor|train)\w*|"
    r"voice[-\s]?(?:ui\s+)?design\w*|taxonom(?:ist|e\b|in\b)\w*|ontolog(?:e|in|ist)\b|knowledge\s+engineer|"
    r"analytical\s+linguist|language\s+quality\s+(?:manager|lead|specialist|spezialist)\w*|"
    r"transcreat\w*|sprachberat\w*|sprachdienst\w*|übersetzungsmanag\w*|translation\s+manag\w*|"
    # Recherche 16.12.2026 (Glassdoor, StepStone): Projektmanagement in Übersetzungsbüros, Lokalisierung von Spielen
    r"chef\w*\s+de\s+projets?\s+(?:localisation|traduction)|gestor\w*\s+de\s+proyectos\s+de\s+(?:traducci|localizaci)\w*|"
    r"translation\s+project\s+(?:manag|coordinat)\w*|projekt(?:manag|koordinat)\w*[^.]{0,40}übersetzung\w*|"
    r"project\s+(?:manag|coordinat)\w*[^.]{0,40}translation\w*|übersetzung\w*\s*(?:&|und)\s*projektmanag\w*|"
    r"translation\s+engineering|locali[sz]ation\s+producer|editing\s+and\s+locali[sz]ation|(?:project|account)\s+manag\w*\s*[-–,]\s*languages?\s+services?|"
    r"(?:video\s?)?games?\s+linguist\w*|linguistic\s+(?:qa|quality\s+assurance|review\w*)|"
    r"locali[sz]ation\s+(?:qa|tester|testing)\w*|\blqa\b|language\s+producer\w*|"
    r"sprachtechnolog\w*|language\s+technolog\w*|sprachspezialist\w*(?:[/:*_]\w+)*\s+(?:für\s+)?deutsch\b|"
    # Niederländische Titel (23.12.2026)
    r"taaladvis\w*|taalspecialist\w*|vertaal(?:coördinat|manag|projectmanag)\w*|(?:project)?manager\s+vertaling\w*|(?:eenvoudige|klare|heldere)\s+taal\b|"
    r"(?:verständliche|klare|bürgernahe)[rn]?\s+sprache|rechtssprach\w*|redaktionsstab\w*", I)
LANGSERV_NOT = re.compile(r"\bsenior\b|\bsr\b\.?|\blead\b|head\s+of|leitung|leiter\b|director|(?<!translation\s)engineer(?!.*knowledge)|"
                          r"clinical|klinisch\w*|server|administrator|"
                          r"entwickl\w*|developer|ingenieur|sensor|robot\w*|autonom\w*|medizin\w*|pharma\w*|grafik|graphic|"
                          r"mediengestalt\w*|motion|visual", I)


def _language_services(title: str) -> bool:
    if not LANGSERV_TITLE.search(title) or LANGSERV_NOT.search(title) or TECHWRITING_TITLE.search(title) or other_language_pair(title):
        return False
    # Lokalisierung oder Sprachdaten für eine andere Sprache ("Localization Specialist - Korean") passen nicht
    other = re.search(rf"\b({_LANGUAGE_NAMES}|swedish|danish|norwegian|finnish|greek|czech|romanian|hungarian)\b", title, I)
    return not other or bool(ANNOTATION_GERMAN.search(title))
