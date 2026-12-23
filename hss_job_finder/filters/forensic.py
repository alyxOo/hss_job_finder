"""Forensische Linguistik und Phonetik, dazu Stellen, die Absolventen danach antreten.

Recherche 18.12.2026: Aston (Polizei, Nachrichtendienst, Cybersicherheit, "Behavioural analyst"), York (Labore der
Polizei, Sicherheitsdienste, Grenzbehörden), VU Amsterdam (Ermittlung, Behörden, forensisches Institut), LKA Berlin
(Sachverständige für Sprach- und Audioanalyse), BKA (Sprache und Audio), NFI und IND in den Niederlanden.
"""
from __future__ import annotations

import re

from .base import I

# Fachstellen: Text- und Sprechervergleich, Autorenerkennung, Sprachanalyse zur Herkunft (LADO), Rechtslinguistik
FORENSIC_CORE = re.compile(
    r"forensi(?:sche?|c|sch\w*)\s+(?:linguist\w*|linguïst\w*|taalkund\w*|phonet\w*|fonet\w*|speech|speaker|audio\s+analy\w*|"
    r"text\w*|sprach\w*)|forensic\s+linguistics|forensische\s+linguistik|"
    r"autorenerkenn\w*|authorship\s+(?:analy\w*|attribution)|auteursherkenn\w*|"
    r"sprechererkenn\w*|sprechervergleich\w*|speaker\s+(?:identification|recognition|comparison|profil\w*)|"
    r"sprekervergelijk\w*|sprekerherkenn\w*|spraakonderzoek|tonträgerauswert\w*|"
    r"sprach-\s+und\s+audioanalys\w*|sprachsachverständig\w*|"
    r"\blado\b|language\s+analy\w*\s+(?:for\s+the\s+)?(?:determination|of\s+origin)|taalanalis\w*|taalanalyse|"
    r"sprachanalyti\w*\s+(?:\(\w+\)\s+)?herkunft\w*|herkunftsbestimmung|"
    r"legal\s+linguist\w*|jurilinguist\w*|rechtslinguist\w*|juristische\s+linguist\w*|"
    r"deception\s+detection|threat(?:ening)?\s+(?:language|communication)", I)
# Analysestellen, in die Absolventen gehen: nur mit Bezug zu Ermittlung, Sicherheit oder Plattformschutz
FORENSIC_ANALYST = re.compile(
    r"\b(?:osint|socmint)\b|open[-\s]source\s+(?:intelligence|investigat\w*)|threat\s+(?:assessment|intelligence)\s+analy\w*|"
    r"trust\s*(?:&|and|und)\s*safety|behaviou?ral\s+analy\w*|kriminalanaly\w*|criminaliteitsanal\w*|crime\s+analy\w*|"
    r"(?:inlichtingen|intelligence)\s*analy\w*|ermittlungsanaly\w*|investigat\w*\s+analy\w*|counter[-\s]?terror\w*\s+analy\w*", I)
# Intelligence in Wirtschaft und IT, andere Forensik (IT, Buchhaltung, Medizin, Urkunden, Chemie)
FORENSIC_NOT = re.compile(
    r"business\s+intelligence|market\w*\s+intelligence|competitive\s+intelligence|sales\s+intelligence|"
    r"cyber\s*security\s+engineer|it[-\s]?forensi\w*|digital\s+forensi\w*|computer\s+forensi\w*|forensic\s+account\w*|"
    r"forensische?\s+(?:psychiatr\w*|psycholog\w*|patholog\w*|medizin\w*|toxikolog\w*|chemi\w*)|forensic\s+(?:toxicolog\w*|"
    r"patholog\w*|psychiatr\w*|nurs\w*|chemist\w*|scientist\s+dna)|urkunden\w*|trust\s+accountant|"
    r"engineer|developer|entwickler|werkstudent|"
    # IT-Sicherheit und Militärtechnik (Live-Stand 18.12.2026: über die Hälfte der Treffer): keine Sprachanalyse
    r"cyber\w*|network|vulnerabilit\w*|\bdfir\b|\bg?soc\b|\bc?uas\b|malware|fincrime|financial\s+crime|\baml\b", I)
# Intelligence Analyst ohne Bezug zu Polizei, Sicherheit oder Plattform ist meist Wirtschaft
SECURITY_CONTEXT = re.compile(r"law\s+enforcement|polic\w*|polizei|politie|security|sicherheit|veiligheid|defen[cs]e|"
                              r"counter|threat|crime|criminal|krimin\w*|government|behörde|osint|socmint|safety|extrem\w*|terror\w*", I)


def _forensic(title: str, context: str = "") -> int | None:
    if FORENSIC_NOT.search(title):
        return None
    if FORENSIC_CORE.search(title):
        return 6
    # "Threat Intelligence" ist fast immer IT-Sicherheit. Zählt nur mit Bezug zu Personen, Gewalt oder Extremismus.
    if re.search(r"threat\s+intelligence", title, I) and not re.search(
            r"protective|geopolitic\w*|physical|social\s+media|extrem\w*|terror\w*|violen\w*|human|\bpeople\b", title, I):
        return None
    if FORENSIC_ANALYST.search(title):
        if re.search(r"intelligence\s*analy|inlichtingen", title, I) and not SECURITY_CONTEXT.search(
                re.sub(r"intelligence\s*analy\w*", " ", title, flags=I) + " " + context):
            return None
        return 3
    return None
