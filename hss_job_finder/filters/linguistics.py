"""Linguistik: Fachwörter, Forschungsstellen, Sprachdienst-\"Linguists\" und Computerlinguistik."""
from __future__ import annotations

import re

from .base import I

# Unterricht in anderen Fächern als Deutsch ist keine Geisteswissenschaft im Sinn dieses Tools
TEACHING = re.compile(r"lehr(er|kraft|kräfte|amt|person)\w*|\bolk\b|\bbplk\b|\badlk\b|\bdolk\b|teacher|teaching|erzieh\w*", I)
CL_STRONG = [
    re.compile(r"computerlinguist\w*|computational linguist\w*|sprachtechnolog\w*|language technolog\w*|"
               r"natural language processing|\bnlp\b|\bllm\b|speech technolog\w*|sprachverarbeitung|"
               r"language engineer|annotation\w*\s+(engineer|specialist)|machine translation|maschinelle übersetzung", I),
]
# Fachwörter, die auch außerhalb der Linguistik vorkommen: Syntax und Semantik in der IT ("SQL-Syntax",
# "Semantic Layer"), Morphologie in Medizin und Geologie, Typologie in Architektur und Psychologie,
# Spracherwerb in Kita und Schule, "historische Semantik" als Begriffsgeschichte. Sie zählen nur bei
# Forschungs- und Hochschulstellen (Titel nach RESEARCH) und nie für Terminologie in Technik und Medizin.
LING_WEAK = [re.compile(r"\b(morpholog\w*|syntax|(?<!historische )semanti(k|cs)|pragmati(k|cs)|typolog\w*|"
                        r"spracherwerb\w*|language acquisition|"
                        r"morfolog\w*|fonolog\w*|fonetie\w*|semantiek|pragmatiek|taalverwerving)\b", I),  # niederländisch
             # Sprachdidaktik und Mehrsprachigkeit, sonst oft Kita und Schule (23.12.2026)
             re.compile(r"sprachlehr\w*|sprachlern\w*|sprachdidakti\w*|mehrsprachig\w*|sprachbildung\w*|sprachgebrauch\w*|"
                        r"sprachvariation\w*|sprachkontakt\w*|multilingualism", I)]
LING_EXCLUDE = [re.compile(r"klinisch\w*\s+linguist|patholinguist|sprachtherap|logopäd|logoped|speech-language|"
                          r"hearing\s+sciences|audiolog", I)]
# "Linguist" als Berufsbezeichnung für Sprachdienstleistungen: Übersetzen, Dolmetschen und Abhören für Behörden,
# Lokalisierung von Spielen, Software-Tests und KI-Daten mit Muttersprache. Das ist keine Linguistik,
# es sei denn, die Anzeige verlangt ausdrücklich ein Linguistikstudium.
LANGUAGE_SERVICE = re.compile(
    r"^(?=.*\blinguists?\b).*\b(arabic|bengali|chinese|mandarin|cantonese|dutch|english|farsi|persian|french|german|hebrew|hindi|indonesian|"
    r"italian|japanese|korean|malay|polish|portuguese|russian|spanish|swahili|tamil|thai|turkish|ukrainian|urdu|"
    r"vietnamese|samoan|tongan|pidgin|pashto|dari|tagalog|kannada|malayalam|telugu|marathi|gujarati|punjabi|odia)\b|"
    r"\blinguist\w*\s*[-–(/]\s*(translator|interpreter|copy\s?editor)|translator|interpreter|dolmetsch|übersetz|"
    r"linguistic\s+(software\s+)?(tester|testing|qa|validation)|"
    r"video\s?games?\s+linguist|analytic\s+linguist|lead\s+linguist|freelance\s+linguist|\bcat\s+i{1,3}\b|"
    r"intelligence\s+analyst|language\s+services?|locali[sz]ation|linguistic\s+(?:services|supervisor)", I)
# KI- und Datenarbeit für Linguisten (Annotation, Bewertung, Transkription, Prüfung von KI-Texten) zählt als Linguistik,
# auch mit einer Sprache im Titel. Stellen für Entwicklung und Programmierung sind Computerlinguistik und zählen nicht.
_LANGUAGE_NAMES = re.search(r"\\b\((arabic\|[^)]*)\)", LANGUAGE_SERVICE.pattern).group(1)
OTHER_MARKET = re.compile(rf"\b({_LANGUAGE_NAMES}|flemish|nordic|scandinavian|swedish|danish|norwegian|finnish)[\s-]+(?:market|native)\b|"
                          r"\b(?:niederländisch|französisch|italienisch|spanisch|portugiesisch|polnisch|tschechisch|russisch|türkisch|"
                          r"arabisch|chinesisch|japanisch|koreanisch|skandinavisch|nordisch|schwedisch|dänisch|norwegisch|finnisch|"
                          r"britisch|amerikanisch|englisch)\w*\s+markt\w*", I)
# Sigma AI und andere suchen je Sprache: "Spanish Linguistic Projects" verlangt Spanisch als Muttersprache
OTHER_LANGUAGE_PROJECT = re.compile(rf"\b(?!german)(?:{_LANGUAGE_NAMES})\b\s+linguistic\s+projects?", I)
LANGUAGE_NAME_LINGUIST = re.compile(rf"\b({_LANGUAGE_NAMES})\b.*\blinguists?\b|\blinguists?\b.*\b({_LANGUAGE_NAMES})\b", I)
# "ZHCN>EN", "JA -> EN": Sprachpaar einer Übersetzungsstelle
LANGUAGE_PAIR = re.compile(r"\b([a-z]{2}(?:[-_]?[a-z]{2})?)\s*(?:>|→|->)\s*([a-z]{2}(?:[-_]?[a-z]{2})?)\b", I)


def other_language_pair(title: str) -> bool:
    """Nennt der Titel ein Sprachpaar ohne Deutsch?"""
    pair = LANGUAGE_PAIR.search(title)
    return bool(pair) and not any(code.lower().startswith("de") for code in pair.groups())


AI_FOR_LINGUISTS = re.compile(r"\b(ai|ki|llm|data|daten|annotat\w*|label\w*|transcri\w*|transkri\w*|prompt\w*|rater|"
                              r"evaluat\w*|auditor|sigma)\b", I)
CL_TITLE = re.compile(r"computerlinguist\w*|computational\s+linguist\w*|natural\s+language\s+processing|\bnlp\b|"
                      r"sprachtechnolog\w*|language\s+technolog\w*|speech\s+technolog\w*|maschinelle\w*\s+übersetzung|"
                      r"machine\s+translation", I)
CODING_ROLE = re.compile(r"engineer|developer|entwickler|programmier|(?<!speech )scientist|machine\s+learning|\bml\b|software(?!\s+tester)", I)
ASKS_LINGUISTICS = re.compile(r"(degree|background|studies|studium|abschluss|ausbildung)\s+(in|of|der|im\s+fach)?\s*"
                              r"(\w+\s+){0,3}(linguistics|phonetics|sprachwissenschaft|linguistik)", I)
# Verwaltungsstellen an einem Institut für Linguistik sind keine Linguistikstellen
ADMIN_TITLE = re.compile(r"sekretär|sachbearbeit|verwaltungs|office\s+manag|administrat\w*\s+(assistant|officer)|"
                         r"hausmeister|it-?support|systemadministr|academic\s+program\w*\s+specialist", I)
# Forschung und Lehre an Hochschulen. "Promotion" allein ist oft Verkaufsförderung, "Assistant" und "Mitarbeiter" allein Bürojobs.
# "Akademische/r Mitarbeiter/in" heißt die wissenschaftliche Stelle an Hochschulen in Baden-Württemberg.
STUDENT_STAFF = re.compile(r"\bstudentische\w*(?:[/*:_]\w*)?\s+beschäftigt", I)  # so heißen Hilfskräfte an den Universitäten in Berlin
RESEARCH = re.compile(r"wissenschaftlich|akademische\w*(?:[/*:_]\w*)?\s+mitarbeit|research|lecturer|professor|professur|phd|ph\.d|doktorand|promotionsstelle|"
                       r"(zur|mit)\s+promotion|postdoc|studentship|fellow|(teaching|research|instructional)\s+assistant|"
                       r"assistant\s+professor|hilfskraft|tutor|dozent|lektor|instructor", I)
