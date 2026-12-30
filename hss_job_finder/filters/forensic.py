"""Forensische Linguistik und Phonetik, dazu Stellen, die Absolventen danach antreten.

Recherche 18.12.2026: Aston (Polizei, Nachrichtendienst, Cybersicherheit, "Behavioural analyst"), York (Labore der
Polizei, Sicherheitsdienste, Grenzbehörden), VU Amsterdam (Ermittlung, Behörden, forensisches Institut), LKA Berlin
(Sachverständige für Sprach- und Audioanalyse), BKA (Sprache und Audio), NFI und IND in den Niederlanden.

Durchsicht 23.12.2026: Behörden nennen ihre Stellen oft nur "Auswerter", "Entscheider" oder "Analist". Solche Titel zählen,
wenn der Arbeitgeber eine Sicherheits- oder Asylbehörde ist (AGENCY). Dazu die Auswertung von Hassrede, Desinformation und
Extremismus bei Verbänden und Instituten, viele davon in Berlin.
"""
from __future__ import annotations

import re

from .base import I

# Fachstellen: Text- und Sprechervergleich, Autorenerkennung, Sprachanalyse zur Herkunft (LADO), Rechtslinguistik
FORENSIC_CORE = re.compile(
    r"forensi(?:sche?|c|sch\w*)\s+(?:linguist\w*|linguïst\w*|taalkund\w*|phonet\w*|fonet\w*|speech|speaker|audio\s+analy\w*|"
    r"text\w*|sprach\w*)|forensic\s+linguistics|forensische\s+linguistik|"
    r"\b(?:text|sprach|audio)forensi\w*|"
    r"autorenerkenn\w*|authorship\s+(?:analy\w*|attribution)|auteursherkenn\w*|"
    r"sprechererkenn\w*|sprechervergleich\w*|speaker\s+(?:identification|recognition|comparison|profil\w*)|"
    r"sprekervergelijk\w*|sprekerherkenn\w*|spraakonderzoek|\b(?:spraak|audio)-?\s+en\s+(?:audio|spraak)\w*|tonträgerauswert\w*|\btoelt\b|"
    r"\bsprachauswert\w*|sprach-\s+und\s+(?:audio|text)analys\w*|text-\s+und\s+sprachanalys\w*|\bsprache\s+und\s+audio\b|sprachsachverständig\w*|"
    r"stimm(?:en)?vergleich\w*|\bphonetiker\w*|"
    r"\blado\b|language\s+analy\w*\s+(?:for\s+the\s+)?(?:determination|of\s+origin)|taalanalis\w*|taalanalyse|"
    r"sprachanalyti\w*\s+(?:\(\w+\)\s+)?herkunft\w*|herkunftsbestimmung|"
    r"legal\s+linguist\w*|jurilinguist\w*|rechtslinguist\w*|juristische\s+linguist\w*|"
    r"deception\s+detection|threat(?:ening)?\s+(?:language|communication)", I)
# Analysestellen, in die Absolventen gehen: nur mit Bezug zu Ermittlung, Sicherheit oder Plattformschutz
FORENSIC_ANALYST = re.compile(
    r"\b(?:osint|socmint)\b|open[-\s]source\s+(?:intelligence|investigat\w*)|threat\s+(?:assessment|intelligence)\s+analy\w*|"
    r"behaviou?ral\s+threat\s+assess\w*|(?:influence|information)\s+operations\s+analy\w*|"
    r"trust\s*(?:&|and|und)\s*safety|behaviou?ral\s+analy\w*|kriminalanaly\w*|criminaliteitsanal\w*|crime\s+analy\w*|"
    r"(?:inlichtingen|intelligence)\s*analy\w*|ermittlungsanaly\w*|investigat\w*\s+analy\w*|counter[-\s]?terror\w*\s+analy\w*", I)
# Intelligence in Wirtschaft und IT, andere Forensik (IT, Buchhaltung, Medizin, Urkunden, Chemie)
FORENSIC_NOT = re.compile(
    r"business\s+intelligence|market\w*\s+intelligence|competitive\s+intelligence|sales\s+intelligence|"
    r"cyber\s*security\s+engineer|it[-\s]?forensi\w*|digital\s+forensi\w*|computer\s+forensi\w*|forensic\s+account\w*|"
    r"forensische?\s+(?:psychiatr\w*|psycholog\w*|patholog\w*|medizin\w*|toxikolog\w*|chemi\w*)|forensic\s+(?:toxicolog\w*|"
    r"patholog\w*|psychiatr\w*|nurs\w*|chemist\w*|scientist\s+dna)|urkunden\w*|trust\s+accountant|"
    r"engineer|developer|entwickler|osint\s+tools?\b|rechtsabteilung|domain\s+analytics|"
    # Abgeordnete nationale Sachverständige der EU sind Beamte eines Mitgliedstaats, keine freie Stelle
    r"seconded\s+national\s+expert|"
    # IT-Sicherheit und Militärtechnik (Live-Stand 18.12.2026: über die Hälfte der Treffer): keine Sprachanalyse
    r"cyber\w*|network|vulnerabilit\w*|\bdfir\b|\bg?soc\b|\bc?uas\b|malware|fincrime|financial\s+crime|\baml\b", I)
# Intelligence Analyst ohne Bezug zu Polizei, Sicherheit oder Plattform ist meist Wirtschaft
SECURITY_CONTEXT = re.compile(r"law\s+enforcement|polic\w*|polizei|politie|security|sicherheit|veiligheid|defen[cs]e|"
                              r"counter|threat|crime|criminal|krimin\w*|government|behörde|osint|socmint|safety|extrem\w*|terror\w*", I)

# Sicherheits- und Asylbehörden. Im Titel stehen dort nur Tätigkeiten, das Fach zeigt erst der Arbeitgeber. EU Careers nennt
# in der Liste keinen Arbeitgeber: Analystenstellen kommen dort von Europol, Frontex oder der Asylagentur.
AGENCY = re.compile(r"verfassungsschutz|innenministerium|(?:senatsverwaltung|senator\w*|ministerium)\s+(?:für\s+inneres|des\s+inner)\w*|nachrichtendienst|kriminalamt|bundesverwaltungsamt|\b(?:bka|lka|bnd|bamf|zitis|aivd|mivd|nctv)\b|"
                    r"polizei|\bpolitie\b|marechaussee|zolldirektion|zollkriminal\w*|\bzoll\b|migration\s+und\s+flüchtlinge|naturalisatiedienst|"
                    r"strafgerichtshof|criminal\s+court|europol|eurojust|frontex|border\s+and\s+coast\s+guard|agency\s+for\s+asylum|^eu\s+careers", I)
AGENCY_ROLE = re.compile(
    r"operative[rn]?\s+analyse|operational\s+analyst|intelligence\s+(?:specialist|officer)|\b(?:analist|analyst|analystin)\b|"
    r"\b(?:auswerter\w*|(?:internet|telekommunikations|medien)?auswertung)\b|informationsgewinnung|internet(?:ermittl|recherch|sachbearbeit)\w*|"
    # Bundesnachrichtendienst und BAMF: Sprachauswerter, Sprachmittlung. Welche Sprache verlangt ist, prüft rules.py
    r"sprach(?:auswert|analy|expert|mittl|sachverständ)\w*|"
    r"language\s+(?:analyst|assistant|specialist)|audiobewerk\w*|transcri(?:ber|ption)\w*|transkri\w*|"
    # Landeskriminalämter: "Sachbearbeitung Analyse", Meldedienst für politisch motivierte Kriminalität
    r"sachbearbeit\w*\s+(?:im\s+bereich\s+)?analyse|politisch\s+motiviert\w*|staatsschutz\w*|"
    # Anhörung und Entscheidung im Asylverfahren, in den Niederlanden "hoor- en beslismedewerker"
    r"\bentscheider\w*|hoor\s*-?\s*en\s+beslis\w*|beslismedewerk\w*|"
    r"(?:rechts|links)?extremis\w*|islamis\w*|terroris\w*|spionage\w*", I)
AGENCY_NOT = re.compile(r"\b(?:data|daten\w*|business|it|security|system\w*|verkehr\w*|verkeer)\b|informatie-?analist|finan[zc]\w*|"
                        r"technisch\w*|functioneel|informatik\w*|jurist\w*|volljurist\w*|auszubildend\w*|sekretari\w*|"
                        r"(?:referats|abteilungs|team)leit\w*|teamleider|bürosachbearbeit\w*|\brecht\b", I)
# Auswertung von Sprache im Netz: Hassrede, Desinformation, Extremismus
ONLINE_HATE = re.compile(r"hate\s*-?\s*speech|hassrede|hasskriminalität|hass\s+im\s+netz|desinformation\w*|dis-?\s?information\b|misinformation|"
                         r"extremismus(?:forsch|monitor|analy)\w*|extremism\s+(?:research|analy)\w*|radikalisierungsforsch\w*|"
                         r"online[-\s]radicali[sz]ation", I)

# Beobachtungsstellen für Hass und Extremismus im Netz (23.12.2026): Gezählt wird, wer dort Inhalte auswertet oder forscht,
# nicht Verwaltung, Spenden, Öffentlichkeitsarbeit oder IT
WATCHDOG = re.compile(r"\bcemas\b|hateaid|jugendschutz\.net|amadeu\s+antonio|strategic\s+dialogue", I)
WATCHDOG_ROLE = re.compile(r"research|analy(?:st|se|tik)|monitoring|recherche|content\s+moderation|extremis|\bhate\b|hassrede|radikalisierung|"
                           r"desinformation|disinformation|information\s+operations", I)
WATCHDOG_NOT = re.compile(r"fundrais|spenden|\bit\b|legal|recht|finan[zc]|\bhead\b|leitung|kommunikation|communications|social\s+media|"
                          r"project\s+manager|developer|entwickl", I)


def _forensic(title: str, context: str = "", employer: str = "") -> int | None:
    if FORENSIC_NOT.search(title):
        return None
    if FORENSIC_CORE.search(title):
        return 6
    if ONLINE_HATE.search(title):
        return 3
    # Das Landesamt nennt sich bei der Arbeitsagentur nur "Landesamt Baden-Württemberg", den Verfassungsschutz zeigt der gewählte Beruf
    if (AGENCY.search(employer) or re.search("verfassungsschutz", context, I)) and AGENCY_ROLE.search(title) and not AGENCY_NOT.search(title):
        return 3
    if WATCHDOG.search(employer) and WATCHDOG_ROLE.search(title) and not WATCHDOG_NOT.search(title):
        return 3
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
