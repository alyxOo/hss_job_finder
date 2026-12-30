"""KI-Annotation und -Bewertung auf Deutsch."""
from __future__ import annotations

import re

from ..model import Job
from .base import I
from .linguistics import _LANGUAGE_NAMES

# KI-Annotation und -Bewertung auf Deutsch: Texte, Audio oder KI-Antworten prüfen, beschriften, bewerten
ANNOTATION_TITLE = re.compile(
    r"annotat\w*|label(?:l)?er\b|data\s+label\w*|data\s+rater|ai\s+rater|\brater\b|ai\s+(?:trainer|tutor|content\s+expert\w*|evaluat\w*)|"
    r"ki[-\s]?(?:trainer\w*|tutor\w*|bewert\w*)|(?:content|response|search|ads?)\s+(?:quality\s+)?(?:evaluat\w*|rater|assessor)|"
    r"internet\s+assessor|(?:ai|ki)\s+translation\s+quality\s+review\w*|(?:speech|voice)\s+data|transcri(?:ber|ption)|transkri\w*|data\s+linguist|linguistic\s+(?:projects?|data|tester|"
    r"evaluat\w*|quality)|prompt\s+(?:writer|engineer)\w*|llm\s+(?:evaluat|train)\w*|"
    r"datenannotation|textbewert\w*|sprachdaten\w*|language\s+data\w*|"
    r"(?:linguist|language|sprach)\w*[^.]{0,20}\b(?:ai|ki)[-\s]?test\w*|(?:ai|ki)[-\s]?test\w*[^.]{0,20}\b(?:linguist|language|sprach|german|deutsch)\w*", I)
# "Language Specialist", "Language Expert", "Language Quality": KI-Datenarbeit nur mit KI-Bezug im Titel oder Text.
# Ohne KI-Bezug ist es meist Übersetzung oder Lokalisierung (Language Quality Manager zählt dann zu den Sprachdiensten).
LANGUAGE_ROLE = re.compile(r"language\s+(?:specialist|expert|quality)\w*|sprachexpert\w*", I)
AI_CONTEXT = re.compile(r"\b(?:ai|ki|llm|genai|gen\s*ai|generative|models?|data|daten|rater|rating|annotat\w*|label\w*|prompt\w*|"
                        r"evaluat\w*|transcri\w*|transkri\w*|speech|chatbot\w*|machine\s+learning|training\s+data)\b", I)
ANNOTATION_GERMAN = re.compile(r"\bgerman\b|\bdeutsch\w*|\bdach\b|deutschsprachig|german[-\s]speaking", I)
# Programmier-Aufgaben ("Coding Evaluation") und Entwicklerstellen gehören nicht dazu
ANNOTATION_NOT = re.compile(r"coding|programm\w*|software|developer|entwickler|engineer(?!.*prompt)|\brust\b|python|java\b|"
                            r"brokerage|export|import|zoll|customs|versicherung|insurance|tarif\w*|freight|fracht|"
                            r"medical|clinical|data\s+scientist|"
                            r"dozent\w*|ki[-\s]?berat\w*", I)  # Kurse über KI statt Arbeit an KI-Daten


def _annotation(posting: Job, title: str) -> int | None:
    if ANNOTATION_NOT.search(title):
        return None
    if not ANNOTATION_TITLE.search(title):
        if not (LANGUAGE_ROLE.search(title) and (AI_CONTEXT.search(LANGUAGE_ROLE.sub(" ", title)) or AI_CONTEXT.search(posting.context))):
            return None
    if ANNOTATION_GERMAN.search(title):
        return 3
    # Andere Sprache im Titel ("Swedish AI Data Rater"): nicht für Deutsch
    if re.search(rf"\b({_LANGUAGE_NAMES}|swedish|danish|norwegian|finnish|catalan|telugu|marathi|greek|czech|romanian|"
                 rf"hungarian|bulgarian|croatian|serbian|slovak|slovenian|estonian|latvian|lithuanian|swiss)\b", title, I):
        return None
    # Eine deutschsprachige Anzeige ("Sprachdatenmanager (m/w/d)", Arbeitsagentur) meint Deutsch
    german_ad = bool(re.search(r"\(\s*[mwfdx]\s*[/|,]\s*[mwfdx]", title, I)) or posting.ad_language == "de" \
        or posting.source.startswith("Arbeitsagentur")
    return 1 if german_ad or ANNOTATION_GERMAN.search(posting.context) else None
