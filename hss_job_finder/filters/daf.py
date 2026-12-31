"""Deutsch als Fremd- und Zweitsprache: Wortlisten, Deutsch als Fach, Ausschlüsse und die DaF-Prüfung."""
from __future__ import annotations

import re

from ..model import Job
from ..requirements import NEWCOMER_CLASS
from .base import I, _hits

TEACHES = r"\b(?:\w*lehrkr|lehrer|lehrperson|dozent|honorarkr|kursleit|unterricht)\w*"

# Treffer, die allein schon eine DaF-Stelle anzeigen
STRONG = [
    # "Beauftragte*r für Sprachkurse und Prüfungen" (Goethe-Institut): meist eine Lehrstelle mit Kursorganisation
    re.compile(r"beauftragte\w*[^.]{0,30}\bsprachkurs\w*|sprachkurse?\s+(?:und|u\.|&)\s+prüfung\w*", I),
    # Auch gekürzt: die Arbeitsagentur schneidet lange Titel ab ("... für Deutsch als Frem...")
    re.compile(r"deutsch[\s_-]+als[\s_-]+(?:fre|zw)", I),
    re.compile(r"(?<![\w/])DaF(?![\w])"),          # nur genau "DaF", nie "DAF"
    re.compile(r"(?<![\w/])DaZ(?![\w])"),
    re.compile(r"german\s+as\s+a\s+(foreign|second)\s+language", I),
    re.compile(r"integrations(?:sprach)?kurs", I),
    re.compile(r"berufssprachkurs", I),
    re.compile(r"erstorientierungskurs\w*", I),  # BAMF-Kurse für Neuzugewanderte, Unterricht in einfachem Deutsch
    re.compile(r"(?<![\w/])(?:Job-?)?BSK(?![\w])"),     # Berufssprachkurs, nur in Großbuchstaben
    re.compile(r"\bdaf[-\s]?(?:dozent|lehr(?!gang)|lektor|trainer|kursleit)", I),  # auch "DAFDozent"
    # "DAF" heißt auch ein Lkw. Neben einem Wort für Unterricht ist es das Fach ("Honorarkräfte für DAF", "DAZ-Lehrkraft")
    re.compile(r"^(?!(?i:.*(?:truck|lkw|nutzfahrz|mechatronik)))"
               r"(?=(?i:.*(?:lehrk|(?<!fahr)lehrer|lehrperson|lehr(?:be)?auftrag|dozent|honorar|kursleit|unterricht|sprachkurs)))"
               r".*(?<![\w/])DA[FZ](?!\w)"),
    re.compile(r"alphabetisierungskurs", I),
    # Die Zulassung des BAMF brauchen nur Lehrkräfte für Integrations- und Berufssprachkurse
    re.compile(rf"{TEACHES}[^|]{{0,60}}\bBAMF\b|\bBAMF\b[^|]{{0,40}}{TEACHES}", I),
    re.compile(rf"{TEACHES}[^|]{{0,60}}\balpha(?:betisierung|-?kurs)|\balpha(?:betisierung|-?kurs)\w*[^|]{{0,60}}{TEACHES}", I),
    re.compile(rf"{TEACHES}[^|]{{0,60}}(?:{NEWCOMER_CLASS})|(?:{NEWCOMER_CLASS})[^|]{{0,60}}{TEACHES}", I),
    re.compile(r"\bda[fz]\s*/\s*da[fz]\b", I),           # "DAF/DAZ" in Großbuchstaben, nie Lkw
    re.compile(r"fachsprach(?:prüfung|kurs)\w*", I),        # Fachsprachprüfung Medizin/Pflege: Deutsch für Fachkräfte
    re.compile(r"\bdeutsch-?(lehr|dozent|trainer|tutor|kurs|assistent|lektor|förder|unterricht|koordinat)", I),
    re.compile(r"\bdeutsch\s(?:lehrkr|lehrer|dozent|trainer|tutor)\w*", I),  # "Deutsch Trainer (m/w/d)" (inlingua Oldenburg)
    re.compile(r"\bausbilder\w*(?:[/:*_]\w+)*\s+(?:in|für)\s+deutsch\b", I),  # so heißen Lehrkräfte bei Prolingua in Luxemburg
    re.compile(r"\b(?:unterstützung|verstärkung|mitarbeit)\s+(?:für|in|bei)\s+(?:der|die|den)\s+sprachförder(?:ung|unterricht|kurs)\w*", I),
    re.compile(r"\bdeutsch\w*[- ]kursleit\w*", I),  # "Deutsch4U-Kursleitung"
    # Schweiz: "Lehrperson", "Kursleitung im Stundenlohn für Deutsch"
    re.compile(r"\b(lehrperson\w*|(?:sprach)?kursleit\w*)\b[^.,;]{0,40}\bdeutsch\b", I),
    re.compile(r"\böif\b[^.]{0,30}\bprüf(?:er|ende)\w*|\bprüf(?:er|ende)\w*[^.]{0,30}\böif\b", I),  # Deutschprüfungen des Österreichischen Integrationsfonds
    re.compile(r"\b(sprach|deutsch)vermittlung\b|\bsprachvermittlung\s+deutsch", I),
    re.compile(r"\b(\w*lehrkr\w*|lehrer\w*|dozent\w*|trainer\w*|tutor\w*|kursleit\w*)\s+(\(\S+\)\s+)?(für\s+|im\s+bereich\s+)?deutsch\b", I),
    # auch "Sprachtrainer/innen für Luxemburgisch und Deutsch"
    re.compile(r"\bsprach(?:lehrkr|lehrer|dozent|trainer|coach)\w*(?:[/:*_-]\w+)*\s+(?:\(\S+\)\s+)?(?:für\s+)?(?:\w+(?:\s*[,&/]\s*|\s+und\s+)){0,3}deutsch", I),
    re.compile(r"\b(lehr|sprach|fremdsprachen)assistenz", I),
    re.compile(r"\b(?:teaching\s+assistant|assistant\s+teacher|assistenzlehr\w*|unterrichtsassisten\w*)\b.*\b(deutsch\b|german)", I),
    # Durchsicht 23.12.2026: Sprachkurse ohne "Deutsch" im Titel, das Niveau oder "DE" verrät es ("Sprachdozent für A2 Teilnehmer",
    # "Sprachtrainer | DE & EN"), und Deutsch als Schulfach mit Quereinstieg
    re.compile(r"^(?!.*\b(?:englisch|französisch|spanisch|italienisch|portugiesisch|polnisch|russisch|türkisch|arabisch|niederländisch|japanisch|"
               r"chinesisch)).*\bsprach(?:dozent|lehrer|lehrkr|trainer|coach)\w*.*\b[ABC][12]\b", I),
    re.compile(r"\bSprach(?:trainer|lehrer|dozent|coach)\w*[^.]{0,20}\bDE\b"),
    re.compile(r"\b(?:lehrkr|lehrer)\w*\b[^.|]{0,60}\b(?:unterrichts)?fach\s+deutsch\b(?!e|sprachig)", I),
    re.compile(r"\b(?:honorarkr|dozent|lehrkr|kursleit)\w*\b[^.]{0,40}\bsprachförder(?:ung|kurs|programm|angebot)\w*", I),
    re.compile(r"\b(deutsch|daf|daad)[- ]?lektor", I),
    re.compile(r"\bdeutschlern\w*|\bdeutsch-?angebot\w*", I),  # "digitales Deutschlernen" (Österreich Institut)
    # Sprachförderung in Kitas und Schulen (in Baden-Württemberg "SprachFit"): auch mit DaF-/DaZ-Qualifikation (23.12.2026)
    re.compile(r"\bsprachförder(?:kr|lehrkr|dozent)\w*", I),
    re.compile(r"\bsprachassistent\w*\s+(?:für\s+)?(?:deutsch|german|daf)\b", I),
    re.compile(r"\b(?:bewert|prüf)(?:er|ende)\w*\b[^.]{0,20}\bdeutsch\b", I),
    # "Lektor*innen (deutsch und englisch)" lesen Texte in beiden Sprachen (Tanzbüro Berlin, 28.12.2026)
    re.compile(r"\blektor\w*\b(?![^.(]{0,60}\(\s*deutsch\w*\s*(?:und|&|/|,)\s*englisch)[^.]{0,60}\b(deutsch|germanistik)", I),
    re.compile(r"\bgerman\s+(language\s+)?(teacher|instructor|lecturer|tutor|trainer|assistant|lektor|teaching|faculty|educator|facilitator|adjunct)", I),
    re.compile(r"\b(teacher|lecturer|instructor|professor|tutor|assistant|head|coordinator|examiner|moderator)\s+(in|of|for|with)\s+(\w+\s*(&|and|/|,)?\s*){0,2}"
               r"german\b(?!\s+(?:international\s+)?(?:schools?|kindergarten|nursery|speaking))", I),
    re.compile(r"\bgerman\s+\w+\s+(teacher|tutor|lecturer|instructor|educator)\b", I),
    # Durchsicht 30.12.2026: "German B2 Telc Tutor", "Faculty Interest Pool - German", "Language Tutor | German, Spanish"
    re.compile(r"\bgerman\s+(?:(?:language|online|telc|goethe|[abc][12])\s+){2,3}(?:teacher|tutor|trainer|instructor)\b", I),
    re.compile(r"\b(?:adjunct|faculty)\b[^.|]{0,60}[-–(]\s*german\b(?!\s+speaking)", I),
    re.compile(r"\blanguages?\s+(?:tutor|teacher|instructor|lecturer)s?\b[^.]{0,40}\bgerman\b(?!\s+speaking)|\blecturer\b[^.]{0,60}\blanguages?\b[^.]{0,60}\bgerman\b", I),
    re.compile(r"\bgerman\s+or\s+\w+\s+(?:foreign\s+)?(?:language\s+)?(?:teacher|lecturer|instructor|tutor)\b", I),
    re.compile(r"\b(teacher|tutor|lecturer|instructor)\s*[-–:(]\s*german\b", I),
    re.compile(r"\b(examiner|moderator|assessor)\b[^.]{0,40}\bgerman\b", I),
    # Landessprachen, wie Indeed sie in den jeweiligen Ländern liefert
    re.compile(r"\b(profesor|docente|maestr[oa]|educador|tutor)\w*(\W{1,3}a)?\b[^.]{0,30}\balem[aá]n\b|\balem[aá]n\b[^.]{0,20}\b(profesor|docente|maestr|educador)", I),
    re.compile(r"\bprofessor\w*\s+de\s+alem[aã]o\b", I),
    re.compile(r"\b(professeur|enseignant|formateur|formatrice|lecteur|lectrice|vacataire|ma[iî]tre\s+de\s+langues?)\w*\s+"
               r"(d'|d’|de\s+l['’]|en\s+)allemand\b", I),
    re.compile(r"\b(insegnante|docente|professore|professoressa)\s+(di\s+)?tedesco\b", I),
    re.compile(r"\b(docent|leraar|lerares)\s+duits\b", I),
    re.compile(r"\b(nauczyciel|lektor)\w*\s+(języka\s+)?niemieckiego\b", I),
    re.compile(r"\b(lektor|učitel)\w*\s+(německého\s+jazyka|němčiny)\b", I),
    re.compile(r"\balmanca\s+öğretmen", I),
    re.compile(r"ドイツ語\s?(講師|教師|の先生|教員)|독일어\s?(강사|교사|선생)|德[语語]\s?(老师|老師|教师|教師|讲师|講師)"),
    re.compile(r"\bgerman\s+(and|&|/)\s+\w+\s+(teacher|lecturer|instructor|tutor)", I),
    re.compile(r"\b\w+\s+(and|&|/)\s+german\s+(teacher|lecturer|instructor|tutor)", I),
    re.compile(r"\b(mfl|modern (foreign )?languages?)\b[^.]{0,40}\bgerman\b|\bgerman\b[^.]{0,40}\b(mfl|modern (foreign )?languages?)\b", I),
    re.compile(r"\bgerman\s+studies\b", I),
    re.compile(r"\bdeutsche[nr]?\s+sprach(e|kurse?)\b", I),
    re.compile(r"\b(\w*lehrkr(aft|äfte)|lehrer\w*|dozent\w*|sprachdozent\w*|trainer\w*)\b[^.|]{0,30}\b(für\s+(das\s+fach\s+)?)?deutsch\b(?!e|sprachig)|"
               r"berufsbezogene\w*\s+(?:deutsch|sprachförder\w*)|deutsch\s+für\s+den\s+beruf", I),
    re.compile(r"\bgoethe-institut\w*\b.*\b(lehrkr|unterricht|sprachkurs)", I),
    re.compile(r"\bnémet(?:nyelv)?(?:tanár|oktató)\w*", I),
    # Durchsicht 30.12.2026: Lehrkraft für Integrationskurse ("IK"), Klassen für Geflüchtete an Berufsschulen in Bayern, SprachFit in
    # Baden-Württemberg, Vorbereitung auf TestDaF. "Integrationslehrer" heißt in Österreich eine Lehrkraft für Inklusion.
    re.compile(r"(?<!auf )\bdeutsch\s+unterrichten\b|\bintegrationslehrkr\w*|berufsintegrationsklass\w*|\bsprachfit\b|\btestdaf[-\s]?(?:vorbereitung|kurs|prüfer|prüfend)\w*", I),
    # "Language Acquisition" ist an IB-Schulen die Fremdsprache, "Deutsch Intensiv" in der Schweiz der Unterricht für neu Zugezogene (28.12.2026)
    re.compile(r"\bgerman\s+language\s+acquisition\b|\bgerman\s+\(foreign\s+language\)\s+(?:teacher|lecturer)|\bdeutsch[-\s]?intensiv\w*", I),
    re.compile(r"\bpädagogische\w*\s+(?:mitarbeit|fachkr)\w*[^.]{0,50}\bsprachförder\w*|\b(?:honorarkr|dozent|lehrkr|kursleit)\w*[^.]{0,40}\bsprachförder\w*", I),
]

# Unterricht in Deutsch in anderen Sprachen: wer unterrichtet und wie das Fach heißt. Dazwischen dürfen nur Bindewörter, weitere Sprachen
# und Geschlechtsendungen stehen, sonst wäre "Formateur commercial bilingue allemand" eine Lehrstelle (28.12.2026).
TEACHING_ABROAD = [(re.compile(who, I), re.compile(subject, I)) for who, subject in (
    (r"teachers?|lecturers?|instructors?|tutors?|trainers?|educators?", r"german"),
    (r"(?:taal)?(?:docent|trainer|coach)(?:e|en)?|leraar|leraren|lerares", r"duits"),
    (r"prof(?:esseure?)?s?|enseignante?s?|formateurs?|formatrices?|lecteurs?|lectrices?|vacataires?|intervenante?s?|chargée?s?", r"allemand"),
    (r"insegnant[ei]|docent[ei]|professor(?:e|i|essa)|format(?:ore|ori|rice)|lettore|lettrice", r"tedesc[oa]"),
    (r"profess?or(?:a|es|as)?|formador(?:a|es)?|docentes?|maestr[oa]s?|instructor(?:a|es|as)?", r"alem[aá]n|alem[aã]o|alemã"),
    (r"nauczyciel\w*|lektor\w*|korepetytor\w*", r"niemieck\w+"),
    (r"učite[lľ]\w*|lektor\w*", r"n[eě]m(?:čin|eck)\w*"),
    (r"(?:nyelv)?(?:tanár|oktató)\w*", r"német"),
    (r"profesor(?:i|oar[ăa])?|lectori?", r"german[ăa]"),
    (r"učitelj\w*|profesor\w*|predavač\w*|nastavni[kc]\w*|lektor\w*", r"nem(?:ščin|šk|ačk)\w*|njemačk\w*"),
    (r"учител\w*|преподавател\w*|вчител\w*|викладач\w*|репетитор\w*", r"немск\w*|немецк\w*|німецьк\w*"),
    (r"καθηγητ\w*|καθηγήτ\w*|δασκάλ\w*|δάσκαλ\w*", r"γερμανικ\w*"),
)]
ANY_GERMAN = re.compile("|".join(rf"\b(?:{subject.pattern})\b" for _, subject in TEACHING_ABROAD), I)
LINK_WORDS = set("""and or of language languages en of zakelijk nt2 et ou d de l la langue langues cours fle di e o lingua lingue madrelingua in y del do da
    a para idioma idiomas lengua língua j języka i jazyka nyelv nyelvi és limba limbii jezika za по език езика языка мови native speaker speakers
    ne trice rice ice ka ca h f m w x s à domicile
    english french spanish italian dutch russian polish portuguese latin chinese japanese arabic esl engels frans spaans italiaans nederlands
    anglais espagnol italien français francais néerlandais russe portugais chinois arabe inglese francese spagnolo italiano inglés francés español
    inglês francês espanhol angielskiego francuskiego hiszpańskiego angličtiny francouzštiny španělštiny""".split())
# Steht das hinter "Deutsch", ist es eine Kenntnis oder ein Ort: "Teacher, German speaking", "Teacher in German School", "allemand courant"
NO_SUBJECT_AFTER = re.compile(r"speaking|schools?|kindergartens?|nursery|market|compan\w+|courante?|exigée?|obligatoire|souhaitée?|appréciée?|requis|bilingue|"
                              r"nati(?:f|ve)|conversationnel|professionnel|fluente|obbligatorio", I)


def teaches_german(title: str) -> bool:
    """Unterricht in Deutsch nach einem Titel in einer anderen Sprache: "Docent Frans/Duits", "Enseignant(e) d'allemand", "Német nyelvtanár"."""
    if not ANY_GERMAN.search(title):
        return False
    words = re.findall(r"[^\W\d_]+", title.lower())
    for who, subject in TEACHING_ABROAD:
        for i, word in enumerate(words):
            first, second = (who, subject) if who.fullmatch(word) else (subject, who)
            if not first.fullmatch(word):
                continue
            j = i + 1
            while j < len(words) and words[j] in LINK_WORDS and not second.fullmatch(words[j]):
                j += 1
            if j < len(words) and second.fullmatch(words[j]):
                behind = words[j + 1] if second is subject and j + 1 < len(words) else ""
                if not NO_SUBJECT_AFTER.fullmatch(behind):
                    return True
    return False


# Schwache Treffer: zählen nur bei Quellen, die selbst DaF-nah sind (Goethe, DAAD)
WEAK = [
    re.compile(r"\b(honorar|vertrags|nachwuchs|orts)lehrkr", I),  # Goethe-Begriffe, anderswo auch für Mathe oder Pflege
    re.compile(r"lehrkr(aft|äfte)", I),  # auch "Fachlehrkraft"
    # Prüfende bei Sprachprüfungen (Goethe Algerien, Jordanien): zählt nur bei vertrauten Quellen oder mit DaF im Text
    re.compile(r"\bprüfend\w*|\bprüfer(?:in|innen)?\b|\bbewertend\w*", I),
    # "Sprachdozent", "Sprach- und Bewerbungsdozent*in": zählt nur zusammen mit DaF im Anzeigentext
    re.compile(r"\bsprach(-\s+und\s+\w+?)?(dozent|lehrer|lehrkr|trainer)", I),
    re.compile(r"\bunterricht", I),
    re.compile(r"\bsprach(kurs|arbeit|abteilung|programm|training|förder|lehrlern|vermittl)", I),
    re.compile(r"lektor(at|in|en)?\b", I),
    re.compile(r"dozentur", I),
    re.compile(r"prüf(ung|er)", I),
    re.compile(r"\bteacher\b|\bteaching\b", I),
]

# Was nie eine DaF-Stelle ist, egal was sonst passt
EXCLUDE = [
    re.compile(r"\bdaf\s+(trucks?|dealer|service|lkw)", I),
    re.compile(r"logopäd|sprachtherapeut|sprachheil|stimmtherap", I),
    re.compile(r"zahnmedizin|zahnarzt", I),
    re.compile(r"german[- ]speaking\s+(customer|sales|account|support|agent|recruiter)|customer\s+(service|support)", I),
    re.compile(r"german\s+shepherd", I),
    re.compile(r"\bai\s+(trainer|tutor)\b|\bai\s+training\b", I),
]
# Der Titel schließt Deutschlehrkräfte aus: "Onlinelehrer Norwegisch, Schwedisch, ... - KEINE DEUTSCHLEHRER"
# (Glassdoor, 12/2026). Nur im Titel, im Anzeigentext kann "keine Deutschlehrer-Ausbildung nötig" stehen.
NOT_GERMAN_TEACHING = re.compile(r"\bkeine\s+deutsch\s*-?\s*lehr\w*|\bno\s+german\s+teachers?\b", I)


# Deutsch als Fach im Titel. "Deutsche Schule", "Deutschen Auslandsschule" und "deutschsprachig" zählen nicht.
GERMAN_SUBJECT = re.compile(r"\bdeutsch(?!e[nrs]?\b|sprachig)|deutsche\w*\s+sprache|\bdaf\b|\bdaz\b|\bdam\b|"
                            r"\bgerman\b(?!y)|alem[aá]n|allemand|tedesco|\bduits\b|niemieck", I)
# "(German & English)" nennt die Unterrichtssprache, nicht das Fach
TEACHING_LANGUAGES = re.compile(r"\(\s*(german|deutsch|english|englisch)\w*\s*(&|and|und|/|,)\s*(german|deutsch|english|englisch)\w*\s*\)", I)
# Stellen für andere Fächer und Aufgaben an Schulen, die über Deutsche Auslandsschulen oder DaF-Begriffe im Kontext hereinkommen
OTHER_ROLE = re.compile(r"erzieher\w*|kindergarten\w*|vorschul\w*|\bkita\b|krippe|grundschul\w*|primarschul\w*|primarstufe|"
                        r"schulleitung|klassenleitung|gymnasiallehrer\w*|biolog\w*|chemi\w*|physik\w*|physics|mathemati\w*|"
                        r"\bmaths?\b|\bkunst\b|\bart\b|musik\w*|\bmusic\b|\bsport\w*|geschicht\w*|history|geograph\w*|"
                        r"informatik|computer\s+science|sachkunde|ethik|naturwissenschaft\w*|\bscience\b", I)
# "Sprachförderprogramm an Bremer Grundschulen": die Schule ist nur der Ort
LANGUAGE_SUPPORT = re.compile(r"sprachförder", I)
# "Erzieherin bzw. Erzieher als Sprachförderkraft": verlangt die staatliche Anerkennung (Stadt Barsinghausen, 28.12.2026)
CHILDCARE_TITLE = re.compile(r"^(?!.*(?:lehrer|lehrkr|dozent|deutsch))\W*(?:eine?n?\s+)?(?:staatlich\s+anerkannte\w*\s+)?(?:erzieher|kinderpfleger|heilerziehungspfleger|sozialassistent)\w*", I)
# Verwaltung, Sozialarbeit und Vertrieb rund um Sprachkurse sind keine DaF-Stellen
DAF_ADMIN = re.compile(r"sachbearbeit\w*|verwaltungsfachkraft|sozialpädagog(?!ik)\w*|sozialarbeiter\w*|"
                       r"gewinnung\s+von\s+teilnehmenden|teilnehmendengewinnung|vertrieb\w*|"
                       r"sekretariat\w*|gremien\w*|verwaltungs\w*|vorstandsassist\w*|geschäftsführungsassist\w*|teamassist\w*", I)
# Stellen und Ausbildungen in der Pflege, bei denen ein Deutschkurs dazugehört. Wer dort unterrichtet, wird Dozent oder
# Lehrkraft genannt.
CARE_JOB = re.compile(r"^(?!.*\b(?:dozent|lehrkr|lehrer|trainer|kursleit|sprachlehr|tutor)).*(?:pflegehelf|pflegefach|pflegekr|pflegeberuf|altenpfleg|krankenpfleg)\w*", I)
# "KI-Trainer (m/w/d) Deutsch" bewertet Texte einer KI
AI_TRAINER = re.compile(r"\bki[-\s]?(?:trainer|tutor)", I)
# Studienplätze für ein Bachelorstudium (auch dual) und Praktika im Bachelorstudium. Master und Promotion bleiben.
STUDY_PROGRAM = re.compile(r"duale[sn]?\s+studium|dualstudier\w*|dual\w*\s+studier\w*|\bstudent\s+bachelor|"
                           r"bachelor\s*(of\s+(arts|science))?\s*[-–(]?\s*(studium|studiengang|student)|bachelorstudi\w*|"
                           r"(für\s+den|im)\s+studiengang\s+\W?bachelor|studienplatz|\bausbildung\s+zu[mr]\b|ausbildungsplatz|^\s*(?:azubi\b|auszubildende)|"
                           # Frankreich: "alternance" ist die Ausbildung im Betrieb neben dem Studium
                           r"ausbildungspl[aä]tz\w*|^\s*b\.\s?(?:a|sc|eng)\.\s|^\W*dhbw\s*[-–]|"
                           r"^(?!.*\bstage\b).*(?:\balternan(?:ce|te?)\b|\bapprentie?\b|\ben\s+apprentissage\b)|"
                           r"undergraduate\s+(internship|research|summer|scholar|students?\b|program(me)?\b(?!\s+advis))", I)


# Vermerk der Arbeitsagentur-Suche im Kontext ("· Suchbegriff: Germanistik", sources/arbeitsagentur.note_term)
SEARCH_NOTE = re.compile(r"\s*·?\s*Suchbegriff:\s*[^·]+")


# Eine andere Sprache als Fach im Titel. "englischsprachig" und "Arabischkenntnisse" sind kein Fach.
OTHER_LANGUAGE_SUBJECT = re.compile(r"\b(?:englisch|französisch|italienisch|spanisch|portugiesisch|polnisch|tschechisch|russisch|ukrainisch|türkisch|"
                                    r"arabisch|persisch|niederländisch|schwedisch|norwegisch|dänisch|finnisch|griechisch|rumänisch|ungarisch|"
                                    r"japanisch|chinesisch|koreanisch|latein|"
                                    r"english|french|spanish|italian|portuguese|polish|russian|turkish|arabic|dutch|swedish|norwegian|danish|finnish|"
                                    r"japanese|chinese|mandarin|korean)(?!\w*(?:sprachig|kenntnis|[- ]speaking))", I)
PUBLISHING_TITLE = re.compile(r"lektorat|volontär\w*|volontariat|verlag\w*", I)
# Hauptberuf bei der Arbeitsagentur: Wer ihn wählt, sucht eine Lehrkraft für Deutsch, auch wenn der Titel nur "Dozent:in" sagt
DAF_MAIN_OCCUPATION = re.compile(r"^Lehrer/in - Deutsch als Fremdsprache")
TEACHING_ROLE = re.compile(r"lehrkr\w*|\blehrer\w*|\bdozent\w*|trainer\w*|kursleit\w*|seminarleit\w*|\btutor\w*", I)


def _daf(posting: Job, title: str) -> int | None:
    """Punkte, wenn die Stelle eine DaF-Stelle ist, sonst None."""
    subject_title = TEACHING_LANGUAGES.sub(" ", title)
    has_german = bool(GERMAN_SUBJECT.search(subject_title))
    if DAF_ADMIN.search(title) or CARE_JOB.match(title) or CHILDCARE_TITLE.match(title) or AI_TRAINER.search(title) or (
            OTHER_ROLE.search(subject_title) and not has_german and not LANGUAGE_SUPPORT.search(title)):
        return None
    if posting.source.startswith("Lehrer weltweit") and not has_german \
            and not re.search(r"Fächer:[^.]*\b(deutsch|daf|daz)", posting.context, I):
        return None
    # Tes findet mit "German" auch Schulen "in Germany" ("Teaching Assistant / Educator for Secondary School in Germany")
    if posting.source == "Tes" and not has_german and not re.search(r"\blanguages?\b|\bmfl\b", title, I):
        return None
    strong_title = _hits(STRONG, title) or int(teaches_german(subject_title))
    strong_context = _hits(STRONG, SEARCH_NOTE.sub(" ", posting.context))
    weak = _hits(WEAK, title)
    # Verlagsvolontariate und Lektorate im Verlag sind Redaktion, auch wenn eine DaF-Suche sie findet
    if not strong_title and PUBLISHING_TITLE.search(title):
        return None
    # "Lehrkraft für Italienisch", daneben ein Satz über DaF (inlingua Bodensee, 27.12.2026)
    if not strong_title and not has_german and OTHER_LANGUAGE_SUBJECT.search(title):
        return None
    familiar = posting.trusted and posting.preset_area in ("", "daf")
    relevant = strong_title > 0 or (familiar and (weak > 0 or strong_context > 0))
    # Aggregatoren liefern oft nur den Titel. Steht DaF nur im Kontext, reicht das
    # bei freien Portalen, wenn der Titel nach Lehre klingt.
    if not relevant and strong_context > 0 and weak > 0:
        relevant = True
    if posting.source == "Arbeitsagentur" and DAF_MAIN_OCCUPATION.match(posting.context) and TEACHING_ROLE.search(title):
        relevant = True
    return 3 * strong_title + strong_context + weak if relevant else None


CL_WORD = re.compile(r"computerlinguist\w*|computational linguist\w*", I)
# Unterricht in einer anderen Sprache als Deutsch ("Full Time English Instructor", "Dutch Tutor", "ESL Instructor")
OTHER_LANGUAGE_TEACHING = re.compile(
    r"\b(english|englisch|dutch|niederländisch|japanese|japanisch|spanish|spanisch|french|französisch|italian|italienisch|"
    r"chinese|chinesisch|mandarin|korean|koreanisch|arabic|arabisch|russian|russisch|portuguese|portugiesisch|esl|efl|"
    r"hausa|swahili|yoruba|igbo|hindi|urdu|persian|farsi|turkish|ukrainian|hebrew|greek|swedish|norwegian|danish|finnish|polish|vietnamese|thai|indonesian|"
    r"second\s+language)\b[^.]{0,30}\b(instructor|tutor|teacher|trainer|lehrer\w*|lehrkraft|dozent\w*)|\bteso?l\b[^|]{0,60}\bintern\w*", I)
