"""Liest Anforderungen und geforderte Sprachen aus dem Anzeigentext.

Regelbasiert, für deutsche und englische Anzeigen. Das Ergebnis ist eine
Kurzfassung für die Übersicht, kein Ersatz für die Anzeige selbst.
"""
from __future__ import annotations

import re

from .clauses import SOFT, demanded, proof, sentence_around, wishes
from .experience import experience

I = re.IGNORECASE

GERMAN_NATIVE = (
    r"muttersprach\w*:?\s+(?:ist\s+)?deutsch|deutsch\w*(?:\s+(?:und|oder|/)\s+\w+)?\s+(?:als\s+|auf\s+|ist\s+)?muttersprach\w*|"
    r"deutsch\w*\s+muttersprachler\w*|deutsch\w*\s+(?:sprach)?kenntnisse\s+auf\s+muttersprach\w*|"
    r"native\s+german|german\s+native|native[- ](?:level|speakers?)\s+(?:of\s+|in\s+)?german|german\s+(?:at\s+)?(?:a\s+)?native|"
    r"mother\s+tongue\s+(?:is\s+)?german|german\s+(?:as\s+(?:a\s+)?)?mother\s+tongue|"
    r"deutsch\w*\s+(?:\w+\s+){0,3}?(?:niveau\s+)?c2\b|\bc2[- ]niveau\s+(?:in\s+|im\s+)?deutsch|\bgerman\b[^.]{0,20}\bc2\b")

# Nur für das eigene Personal ausgeschrieben (Uni Bremen 30.12.2026, HU Berlin 31.12.2026). "Intern und extern" gilt allen.
OWN_STAFF_ONLY = re.compile(
    r"(?<!externe und )\b(?:universitäts|hochschul|haus|verwaltungs|behörden|dienststellen|landes|konzern)?interne\s+(?:stellen)?ausschreibung\b|"
    r"\bnur\s+für\s+(?:hu|fu|tu|lmu|kit|rwth|uni|universitäts|hochschul|haus)-\s?(?:mitarbeit|beschäftigt)\w*|"
    r"\b(?:stelle|stellenanzeige|(?:stellen)?ausschreibung)\b[^.\n]{0,60}?\brichtet\s+sich\s+(?:nur|ausschließlich|lediglich)\s+an\s+(?:die\s+|alle\s+)?"
    r"(?:\w*interne\b|beschäftigte\b|bedienstete\b|mitarbeitende\b|mitarbeiter)|"
    r"\bbewerb\w*\b[^.\n]{0,40}?\b(?:nur|ausschließlich|lediglich)\s+(?:von\s+|für\s+)?(?:die\s+|bereits\s+)?"
    r"(?:\w*interne[nr]?\s+(?:bewerb|interess|mitarbeit|beschäftigt)\w*|(?:beschäftigte|bedienstete|mitarbeitende)n?\s+(?:de[rs]|im|in|bei)\b)|"
    r"\b(?:nur|ausschließlich|lediglich|rein)\s+intern\s+(?:ausgeschrieben|zu\s+besetzen|besetzt)|"
    r"\b(?:open|available|restricted|limited)\s+(?:only\s+)?to\s+(?:current|internal|existing)\s+(?:(?!external)\w+\s+){0,3}?"
    r"(?:employees|staff|candidates|applicants)\b|\binternal\s+(?:candidates|applicants|employees|staff)\s+only\b", I)

REQUIREMENTS: list[tuple[str, re.Pattern]] = [
    ("Promotion", re.compile(r"(?-i:\bPromotion\b)(?!\s+(of|to|and|or|opportunit|strateg|campaign|activit|material|event|&))|abgeschlossene[rn]?\s+(?:promotion|dissertation)|promoviert|\bph\.?\s?d\b|doctorate|doktorgrad", I)),
    # "Grünes Diplom" ist kein Hochschuldiplom, "Scrum Master" und "Master Data" sind keine Abschlüsse. Das bloße Wort
    # "master" heißt auf Englisch meist etwas anderes ("a master of context", "you master CapCut", Durchsicht 22.12.2026),
    # deshalb zählt es nur mit einem Abschluss daneben. "Wissenschaftliche Hochschulbildung" heißt im öffentlichen Dienst
    # Master, Diplom oder Staatsexamen (Entgeltordnung TV-L, Protokollerklärung Nr. 1), ein Bachelor reicht dort nicht.
    ("Master/Staatsexamen", re.compile(
        r"\bmaster(?:abschluss\w*|studium\w*|grad\w*|niveau|stufe|diplom|['’´]s)\b|\bmaster-(?=\s|abschl|studi|niveau|grad|stufe|diplom)|"
        r"\bmasters?\s+(?:degree|level)\b|\bmasters?\s+(?:in|en)\s+(?!the\b|a\b|an\b|this\b|your\b|our\b)|\bmaster\s+[12]\b|"
        r"\bmaster\s+of\s+(?:arts|science|education|laws|business|fine|philosophy|public|hospital|engineering|\w+\s+administration)|"
        r"(?<!scrum )(?-i:\bMaster)(?=\s*(?:\(|\)|,|/|;|:|\.(?!\w)|$)|\s+(?:oder|or|ou|bzw|und|im|des|der|mit|vorausgesetzt|erforderlich)\b)|"
        r"\bm\.\s?a\.|\bm\.\s?sc\.|\bmsc\s+(?:degree|or|oder|in|abschluss)\b|magister|staatsexamen|(?<!grünes )(?<!grünen )(?<!grüne )\bdiplom\b(?!at)|postgraduate degree|\bbac\s?\+\s?[45]\b|"
        # "Hochschulstudium (mind. MA)", "MA-Abschluss". "MA" allein heißt auch Mitarbeitende
        r"(?:studium|abschluss)\s*\(\s*(?:mind(?:estens|\.)\s*)?(?-i:MA)\s*\)|\bmind(?:estens|\.)\s+(?-i:MA)\b|(?<![/\w])(?-i:MA)-(?:abschluss|studium|niveau)|"
        r"\bwissenschaftliche\w{0,2}\s+hochschul(?:aus)?(?:bildung|studium|abschluss)|\bwissenschaftliche\w{0,2}\s+studium\s+(?:an\s+einer|mit|\()", I)),
    ("Hochschulabschluss", re.compile(
        r"bachelor(?!\s+professional)|\bb\.\s?a\.|hochschulabschluss|hochschulstudium|universitätsabschluss|studienabschluss|"
        # auch mit dem Fach davor: "abgeschlossenes Germanistikstudium", "abgeschlossenes geisteswissenschaftliches Studium"
        r"abgeschlossene[sn]?\s+(?:[\w-]+\s+)?(?!(?:lehramts|master|selbst|grund|vor|probe)\w*)[\w-]*studium\b|\bdegree\b|university graduate|graduate in|\bmind(?:estens|\.)\s+(?:ein\w?\s+)?(?-i:BA)\b(?!\s+\d)", I)),
    # Das bloße Wort "Lehramt" steht auch in Berufsbezeichnungen ("Studierende für Lehramt") und zählt nicht
    ("Lehramt/Lehrbefähigung", re.compile(
        r"lehramts?(?:studium|abschluss|befähigung|prüfung)\w*|\(lehramt\)|"
        r"(?:studium|abschluss|staatsexamen|staatsprüfung|examen)\s+(?:für\s+(?:das\s+|ein\s+)?|im\s+|des\s+)?lehramt\w*|"
        r"lehrbefähigung|\blehrberechtigung|\blehrdiplom\w*|(?<!rechts)(?<!bibliotheks)(?<!archiv)referendariat|(?:2\.|zweite[sn]?)\s*staatsexamen|\bqts\b|\bpg[cd]e\b|"
        r"teaching\s+(license|licence|credential)|qualified teacher|"
        # Niederlande: Lehrbefähigung für Schulen (eerste-/tweedegraads bevoegdheid)
        r"(?:eerste|tweede|1e|2e)[\s-]*(?:of\s+(?:eerste|tweede|1e|2e)[\s-]*)?graads?\s*(?:les|onderwijs)?bevoegdheid|"
        r"(?:les|onderwijs)bevoegdheid|\bbevoegde?\s+docent|"
        # Frankreich und Schweiz, Skandinavien (28.12.2026). "Préparation au CAPES" ist der Inhalt von Kursen
        r"titulaires?\s+(?:du|d['’]une?|de\s+l['’])\s?(?:capes|agrégation|dipl[ôo]me\s+d['’]enseignement)|\b(?:professeur|enseignant)\w*\s+(?:agrégé|certifié)\w*|"
        r"qualification\s+(?:reconnue\s+)?(?:dans|pour|en)\s+l['’]enseignement|dipl[ôo]me\s+d['’]enseignement|(?:titre|dipl[ôo]me)\s+pédagogique|"
        r"(?:abilitazion\w|idoneit[àa])\s+all['’]\s?insegnamento|\bclass[ei]\s+di\s+concorso\b|\bm[áa]ster\s+(?:de(?:l)?|en)\s+(?:formaci[óo]n\s+del\s+)?profesorado|habilitaci[óo]n\s+docente|"
        r"lärarlegitimation|\b(?:legitimerad|behörig)\w?\s+(?:\w+\s+)?lärare|undervisningskompetanse|lærerutdanning|læreruddann\w*|pædagogikum", I)),
    ("DaF/DaZ-Qualifikation", re.compile(
        r"(studium|abschluss|zertifikat|zusatzqualifikation|qualifikation|weiterbildung|ausbildung)\s+"
        r"(in|im\s+(fach|bereich))?\s*(\"|„)?(deutsch als (fremd|zweit)sprache|daf|daz)\b|"
        r"\b(daf|daz)(\s*/\s*daz)?[- ]?(zertifikat|zusatzqualifikation|qualifikation|studium|abschluss)|"
        r"\b(celta|delta)\b.*german|german as a foreign language (qualification|certificate|degree)", I)),
    ("Grünes Diplom", re.compile(r"grüne[sn]? diplom|green diploma", I)),
    ("BAMF-Zulassung", re.compile(r"bamf[- ]?zulassung|zulassung\w*\s+(des|durch\s+das|vom|beim)\s+bamf|zugelassen\w*\s+(durch\s+das|vom|beim)\s+bamf|"
                                  r"zulassung\w*\s+(zur\s+lehrtätigkeit\s+)?(im\s+|in\s+|für\s+)?(integrations|alpha|berufssprach)|"
                                  r"(integrationskurs|alpha|bsk|dafz)[- ]?zulassung|§\s*15\s+(abs\.?\s*\d\s+)?(intv|integrationskurs)", I)),
    ("Arbeitserlaubnis nötig", re.compile(
        r"right to work|work permit|eligib\w* to work|arbeitserlaubnis|arbeitsgenehmigung|aufenthaltstitel|eu[- ]staatsbürger|eu citizen", I)),
    ("Deutsch muttersprachlich/C2", re.compile(GERMAN_NATIVE, I)),
    ("Führerschein", re.compile(r"führerschein|driving licen[cs]e|driver'?s licen[cs]e", I)),
    ("eigenes Auto", re.compile(r"veh[ií]culo\s+propio|coche\s+propio|eigene[sn]?\s+(?:auto|pkw|fahrzeug)|"
                                r"own\s+(?:car|vehicle|transport)|voiture\s+personnelle|v[ée]hicule\s+personnel", I)),
    # Nur für Staatsangehörige eines anderen Landes (Saudisierung, Emiratisierung). "EU citizens" zählt als Arbeitserlaubnis.
    ("nur Staatsangehörige", re.compile(
        r"\b(?:saudi|emirati|uae|bahraini|qatari|omani|kuwaiti|singaporean|malaysian|indian|filipino|nigerian|egyptian|"
        r"pakistani|indonesian|thai|vietnamese|chinese|korean|japanese|us|american|canadian|australian)\s+"
        r"(?:nationals?|citizens?)(?:\s+only)?\b(?!\s+(?:and|or)\s+(?:residents|expats))(?!\s+(?:universit|museum|librar|institut|health|assembly|day\b|team\b))|"
        r"\bsaudi[sz]ation\b|\bemirati[sz]ation\b|"
        r"\bopen\s+(?:only\s+)?to\s+(?:saudi|emirati|bahraini|qatari|omani|kuwaiti)\b", I)),
    ("nur für eigenes Personal", OWN_STAFF_ONLY),
    # Notruf-Leitstelle (Durchsicht 19.12.2026): "Communications Officer" heißt in den USA oft Notrufannahme
    ("Notruf-Leitstelle", re.compile(
        r"\b911\s*(?:calls?|dispatch\w*|/\s*communications|and\s+administrative)|\banswer\w*\s+911\b|computer[- ]aided\s+dispatch|"
        r"dispatch\w*\s+(?:of\s+)?(?:emergency|police|radio|public\s+safety)|emergency\s+dispatch|dispatch\s+(?:center|centre)|"
        r"notrufzentrale|integrierte\s+leitstelle|notrufabfrage", I)),
    ("unbezahlt", re.compile(
        r"\b(?:volunteer|unpaid)\s+(?:\(\s*unpaid\s*\)\s+)?(?:role|position|opportunity|job|internship)\b|"
        r"\bthis\s+(?:role|position)\s+is\s+(?:unpaid|voluntary)|\bunvergütet\w*\b|\bunentgeltliche\w?\s+(?:stelle|volontariat|praktikum|mitarbeit|tätigkeit)|"
        # "unbezahlter Urlaub" ist ein Angebot
        r"\bunbezahlt\w*\b(?!\s+(?:\w+\s+){0,2}(?:\w*urlaub\w*|freistell\w*|auszeit\w*|(?:freie\w*\s+)?tage\w*|sabbatical\w*|pause\w*))|"
        # die Stelle selbst, nicht das Ehrenamt der Bewerbenden, "ehrenamtliche Mitarbeitende" oder "noch eine ehrenamtliche Tätigkeit"
        r"(?<!noch )(?<!noch eine )(?<!keine )(?<!oder )(?<!oder eine )(?<!durch )(?<!durch eine )ehrenamtliche\s+(?:tätigkeit|stelle|mitarbeit)\b", I)),
    # Die Stelle selbst ist ein Praktikum oder eine Ausbildung im Wechsel mit dem Studium, auch wenn der Titel es nicht sagt
    # Wohnsitz im Land der Stelle verlangt, auch bei Fernarbeit ("Based in Poland and available to work remotely")
    ("Wohnsitz im Land nötig", re.compile(
        r"(?i:\bbased\s+in\s+(?:the\s+)?)[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?(?i:\s+and\s+available)|"
        r"(?i:\b(?:must|need\s+to|required\s+to)\s+(?:be\s+)?(?:based|reside|resident|living|live)\s+in\b|"
        r"\bapplicants\s+must\s+be\s+based\s+in\b|\bopen\s+to\s+residents\s+of\b|\bresidents\s+only\b|"
        r"wohnsitz\s+in\s+(?:der|dem)?\s*\w+\s+(?:erforderlich|vorausgesetzt|notwendig))")),
    # Die Stelle verlangt eine laufende Einschreibung an einer Hochschule (Werkstudium, Pflichtpraktikum)
    ("Einschreibung nötig", re.compile(
        r"\b(?:an\s+einer\s+\w+\s+|ordentlich\s+|derzeit\s+|aktuell\s+)?(?:immatrikuliert|eingeschrieben)\b(?!\w*e\s+studierende)|"
        r"\bimmatrikulation\s+an\b|\beingeschriebene?r?(?::r|:in|\*r|\*in)?\s+student\w*|"
        r"\b(?:currently|must\s+be|be)\s+enrolled\b(?!\s+in\s+or\b|\s+or\b)|\benrolled\s+(?:as\s+an?\s+)?(?:full[- ]time\s+)?students?\b|\bproof\s+of\s+enrolment\b|"
        r"\bpflichtpraktikum\b|\bimmatrikulationsbescheinigung\b|\bstudent\s+status\s+(?:is\s+)?required\b|"
        r"(?<!s['’])\binscrit\(?e?\)?s?\s+(?:en|dans\s+(?:une?|l['’]))\s*(?:école|université|établissement|formation|master|licence|cursus|bachelor)|\bconvention\s+de\s+stage\b|"
        r"\bpr[ée]par(?:ez|es)\s+(?:actuellement\s+)?(?:un|une|votre|ton)\s+(?:dipl[ôo]me|master|bac|licence|bachelor|formation)|\bétudiant\(?e?\)?s?\s+(?:actuellement\s+)?en\s+(?:master|licence|bac|école|dernière\s+année)|"
        r"\bmatriculad[oa]\b|\biscritt[oa]\b", I)),
    ("Praktikum laut Anzeige", re.compile(
        r"\b(?:six|three|\d+)[- ]months?\s+internship\b|\bwe\s+offer\s+an?\s+internship\b|\bthis\s+is\s+an?\s+(?:\w+\s+)?internship\b|"
        r"\bjob\s+types?\W{0,8}internship\b(?!\s*,)|\binternship\s*:\s*\d|\binternship\s+(?:duration|period|description)\b|"
        r"\best[áa]gio\s+de\s+at[ée]\b|\boffre\s+de\s+stage\b|\bstage\s+de\s+\d+\s+mois\b|\balternance\b|\bapprenticeship\b", I)),
    ("nur Frauen", re.compile(r"\bfemale\s+(?:applicants?|candidates?)\s+only\b|\bonly\s+female\s+(?:applicants?|candidates?)\b|"
                              r"\b(?:arab\s+)?female\s+only\b|nur\s+(?:für\s+)?(?:frauen|bewerberinnen)\b", I)),
    ("nur Männer", re.compile(r"\bmale\s+(?:applicants?|candidates?)\s+only\b|\bonly\s+male\s+(?:applicants?|candidates?)\b|"
                              r"(?<!fe)\bmale\s+only\b|nur\s+(?:für\s+)?männer\b", I)),
]
# Ein Treffer zählt nicht, wenn sein Umfeld ihn als Wunsch, als erwerbbar oder als eine von mehreren Möglichkeiten nennt.
WINDOW = 70
STUDENTS = re.compile(r"studierende|student\w*|immatrikul\w*|eingeschrieben|enrolled|derzeit|currently\s+(pursuing|enrolled|studying)|"
                      r"berufsbegleitend|absolvieren|studienplatz|studiengang|programme?\b|"
                      r"\bpr[ée]par(?:ez|es|ant)\b|étudiant\w*|\bstage\b|\balternance\b", I)
# Ein Diplom (FH) steht auf der Stufe eines Bachelors. "Master (Universität bzw. Fachhochschule)" verlangt trotzdem den Master.
BACHELOR_TOO = re.compile(r"bachelor|\bb\.\s?a\.|\bb\.\s?sc\.|\bbsc\b|diplom\s*\(\s*fh\s*\)|\bfh[- ]diplom|fachhochschul(?:abschluss|diplom)|"
                          r"(?:bachelor|diplom)\w*\s+(?:einer|an\s+einer|der|von\s+einer)\s+fachhochschul\w*|undergraduate|\bbac\s?\+\s?[23]\b|\blicence\b|"
                          r"\blicencjat\w*|\bbakal[aá][řr]\w*|laurea\s+triennale|\blicenciatur\w*|\blicență\b", I)
# "Master oder vergleichbar, ausgenommen mit einem Bachelorgrad" (Universität Trier)
NOT_A_BACHELOR = re.compile(r"(?:ausgenommen|außer|nicht|kein\w?)\s+(?:\w+\s+){0,3}bachelor\w*", I)
# "auf mindestens Bachelorniveau" (BAMF): Dann verlangt auch ein später genanntes Staatsexamen keinen Master
BACHELOR_ENOUGH = re.compile(r"mindestens\s+(?:auf\s+)?(?:\w+\s+){0,2}bachelor|\bbachelor\w*\s+(?:oder|or)\s+(?:höher|higher)|"
                             r"(?:at\s+least|minimum(?:\s+of)?)\s+(?:an?\s+)?bachelor", I)
# "Studium aus den Bereichen: * Germanistik * Lehramtsstudium Deutsch * Sprachwissenschaft" (Sprachinstitut in Wien, 28.12.2026): Jeder Punkt
# der Liste ist eine Möglichkeit, bis ein "und" vor dem nächsten Punkt sie beendet
ALTERNATIVES = re.compile(r"\baus\s+(?:einem\s+)?de[nrm]\s+(?:folgenden\s+)?(?:bereich|fach|fäch|richtung|disziplin)\w*[^.:*•]{0,40}:|"
                          r"\bein(?:e[rsmn]?)?\s+der\s+(?:unten\s+)?(?:folgenden|genannten)\b[^.:*•]{0,60}:|\b(?:one|any)\s+of\s+the\s+following\b[^.:*•]{0,60}:", I)
ALTERNATIVES_END = re.compile(r"\bund\s*[*•·;\n]|\band\s*[*•·;\n]|\n\s*\n(?!\s*(?:[•*·–-]|oder\b|or\b))|\b(?:wir\s+bieten|ihre\s+aufgaben|we\s+offer)\b", I)
ALTERNATIVES_CHARS = 700
# "Hochschulstudium (Germanistik, DaF, DaZ Lehramt – 1. und 2. Staatsexamen oder Literaturwissenschaften ...)": eine
# von mehreren Möglichkeiten
STATE_EXAM_ALTERNATIVE = re.compile(r"lehramt[^;\n]{0,40}staatsexamen[^;\n]{0,10}\s+oder\s+(?:in\s+)?\w*(?:wissenschaft|pädagog|germanist|vergleichbar|daf\b|daz\b|sprach)", I)
# Überschrift über einer Liste: Was unter "Preferred Qualifications" steht, ist ein Wunsch. Gilt bis zur nächsten Überschrift.
HEADING = re.compile(
    r"(?P<soft>\b(?:preferred|desired|desirable|nice[- ]to[- ]haves?|bonus(?:\s+points)?|wünschenswert\w*|pluspunkte|von\s+vorteil)\b[^.\n:*]{0,40}(?:[:*\n]|={3,}|-{3,}))|"
    r"(?P<hard>\b(?:minimum|basic|required|essential|key|must[- ]have)\s+(?:qualifications?|requirements?|skills?|experience|education)\b|"
    r"\b(?:requirements|qualifications|anforderungen|voraussetzungen|(?:ihr|dein|your)\s+profil\w*|education|formation|required)\b[^.\n:*]{0,40}(?:[:*\n]|={3,}|-{3,}))", I)
OTHER_ROUTE = re.compile(r"(\boder\b|\bor\b|\bbzw\b|/|,)[^.]{0,40}(daf\b|daz\b|deutsch als|germanistik|vergleichbar|gleichwertig|äquivalent|"
                         r"bachelor|master|magister|hochschulstudium|hochschulabschluss|equivalent)|"
                         r"(daf\b|daz\b|deutsch als|germanistik|bachelor|master|magister|hochschulstudium|hochschulabschluss)[^.]{0,40}(\boder\b|\bor\b|\bbzw\b|/)", I)
PHD_CONTEXT = re.compile(r"ph\.?\s?d\.?\s+(students?|candidates?|program\w*|thes[ie]s|projects?|positions?|studentships?|researchers?)|"
                         r"möglichkeit\s+zur\s+promotion|gelegenheit\s+zur\s+promotion|promotionsstudi\w*|promovierende", I)
# Ein Abschluss, den die Stelle ermöglicht ("an opportunity to earn an Executive Master's"), wird nicht verlangt
OFFER = re.compile(r"opportunit\w*|\bearn\b|\bpursue\b|\berwerben\b|wir\s+(bieten|ermöglichen|finanzieren)|we\s+(offer|provide|fund)", I)
# Die Promotion als eine von mehreren Stufen ("Bachelor's, Master's, or PhD", "M.A. und/oder Ph.D.", "Master/PhD")
PHD_ALTERNATIVE = re.compile(
    r"(?:bachelor\w*|master\w*|magister\w*|m\.\s?a\.?|m\.\s?sc\.?)['’]?s?\W{0,3}(?:\w+\W+){0,3}?(?:or|oder|bzw\.?|und/oder|/|,)\s*"
    r"(?:a\s+)?(?:ph\.?\s?d|promotion|doctorate)|"
    r"(?:ph\.?\s?d\.?|promotion|doctorate)\W{0,3}(?:or|oder|bzw\.?|/)\s*(?:a\s+)?(?:master|equivalent|gleichwertig|vergleichbar)|"
    r"promotion\s+oder\s+(?:eine?\s+)?(?:\w+\s+){0,2}beruf(?:serfahrung|spraxis|stätigkeit)", I)
# Promotion als Thema, als Recht der Hochschule oder als Angebot. Deshalb fehlten unter anderem Lehrkräfte für DaF in Saarbrücken und das
# DaF-Praktikum in Stellenbosch (Durchsicht aller gestrichenen Stellen am 28.12.2026)
PHD_NOT_ASKED = re.compile(
    r"promotions(?:recht|verfahren|zentr|gescheh|interess|programm|förder)\w*|(?:zum\s+thema|rund\s+um\s+die)\s+promotion|doktorgrade?\s+(?:zu\s+)?verleih\w*|"
    r"ph\.?\s?d\.?[\s-]+(?:programm\w*|stud(?:y|ies|ium|ien)\w*)|viele\s+(?:davon|von\s+\w+)\s+promoviert|einschließlich\s+promotion|"
    r"wissenschaftler\W*innen\s*\([^)]*promotion", I)
# "wünschenswert die Befähigung für das Lehramt an Gymnasien oder beruflichen Schulen oder die Promotion" (Regensburg)
WISHED_AHEAD = re.compile(r"\b(?:wünschenswert|erwünscht|idealerweise|von\s+vorteil)\s+(?:(?:ist|sind|wäre|wären)\s+)?(?:die|eine?|der|das)\b[^,;.]*$", I)
# "Empfehlungsschreiben einer promovierten Mitarbeiterin": die Promotion gehört zu jemand anderem. "Zeugnisse (Bachelor, Master,
# Promotion)", "copies of all diplomas and transcripts (Bachelor's, Master's, and Doctorate)": Unterlagen, keine Voraussetzung
REFERENCE = re.compile(r"empfehlungsschreiben|gutachten|referenz\w*|recommendation|referee|\btranscripts?\b|\bcopies\s+of\b|\bzeugnisse?\s*\(|\burkunden\s*\(", I)
# Hilfe beim Visum ist ein Angebot, keine Voraussetzung. Tes schreibt unter jede Anzeige einen Hinweis auf Visaregeln.
PERMIT_HELP = re.compile(r"unterstütz\w*|behilflich|hilfe\s+bei|übernahme|übernehmen|assist\w*|support\w*|\bhelp\w*|"
                         r"may\s+apply|check\s+for\s+the\s+latest|not\s+responsible", I)
# "Egal ob du dich im Lehramtsstudium befindest oder ...", "Masterabschluss bevorzugt", "vorzugsweise in Ausbildung für das Lehrdiplom"
NOT_DEMANDED = re.compile(r"\begal,?\s+ob\b|(?:abschluss|studium|degree|examen|\bmaster)\w{0,3}\s+(?:[\w-]+\s+){0,3}bevorzugt\b(?!\s+(?:im|in|mit|aus|der|des)\b)|"
                          r"\bvorzugsweise\s+(?:[\w-]+\s+){0,4}(?:lehrdiplom|lehramt|lehrbefähigung|lehrberechtigung)", I)
SKIP_WHEN = {
    "Promotion": (SOFT, PHD_CONTEXT, PHD_ALTERNATIVE, PHD_NOT_ASKED, REFERENCE, OFFER),
    "Master/Staatsexamen": (SOFT, STUDENTS, BACHELOR_TOO, OFFER, STATE_EXAM_ALTERNATIVE, NOT_DEMANDED),
    "Arbeitserlaubnis nötig": (SOFT, PERMIT_HELP),
    "Lehramt/Lehrbefähigung": (SOFT, STUDENTS, OTHER_ROUTE, NOT_DEMANDED),
    "Grünes Diplom": (SOFT, re.compile(r"betreu|durchführung|erlangen|erfahren sie|auszubilden|bewerben sie sich", I)), "DaF/DaZ-Qualifikation": (SOFT,), "BAMF-Zulassung": (SOFT,), "Führerschein": (SOFT,), "eigenes Auto": (SOFT,),
}


# "PGCE / PGDE or equivalent": Gleichwertig ist hier nur eine andere Lehrbefähigung. Neben CELTA oder DaF ist sie eine von mehreren Möglichkeiten.
SCHOOL_LICENCE = re.compile(r"\b(?:pgce|pgde|qts)\b", I)
LANGUAGE_CERTIFICATE = re.compile(r"\b(?:celta|delta|tefl|tesol|daf|daz)\b|german\s+as\s+a|deutsch\s+als", I)


def _one_of_many(text: str, pos: int) -> bool:
    """Steht die Stelle in einer Liste, von der ein Punkt genügt?"""
    start = None
    for start in ALTERNATIVES.finditer(text, max(0, pos - ALTERNATIVES_CHARS), pos):
        pass
    return bool(start) and not ALTERNATIVES_END.search(text[start.end():pos])


def _only_wished(text: str, pos: int) -> bool:
    """Steht die Stelle unter einer Überschrift wie "Preferred Qualifications"?"""
    last = None
    for last in HEADING.finditer(text, max(0, pos - 900), pos):
        pass
    return bool(last and last.group("soft"))


# Aufzählungen haben oft kein Satzzeichen: Hinter der letzten Voraussetzung steht gleich die Überschrift des nächsten Abschnitts
NEXT_SECTION = re.compile(r"\b(?:was\s+|das\s+)?(?:wir\s+bieten|bieten\s+wir)\b|\bunser\s+angebot\b|\b(?:what\s+)?we\s+offer\b", I)


# "Qualifikation (z. B. Master of Education)", "kein Staatsexamen notwendig", "diplom z oboru výhodou" (tschechisch: von Vorteil)
ONE_EXAMPLE = re.compile(r"\((?:z\.\s?b\.|zum\s+beispiel|beispielsweise|bspw\.?|etwa|e\.\s?g\.|p\.\s?ex\.)[^()]*$", I)
NONE_NEEDED = re.compile(r"\b(?:keine?n?|ohne)\s+(?:\w+\s+){0,2}$|\bwithout\s+(?:\w+\s+){0,6}\(?$", I)
# "wissenschaftliches Hochschulstudium DaF oder einen Hochschulabschluss in Germanistik oder ein 2. Staatsexamen": Der zweite Weg nennt keine Stufe
ANOTHER_DEGREE = re.compile(r"\boder\s+(?:[•*–-]\s*)?ein(?:en|e|es)?\s+(?:abgeschlossene\w*\s+|erfolgreich\s+)*(?:fach)?hochschul(?:abschluss|studium)\b(?![^;•\n]{0,90}\b(?:master|magister|universit|staatsexamen))", I)
# "Du bist Diplom-Ingenieur oder Techniker oder bringst ein gutes technisches Verständnis mit"
JUST_A_SENSE = re.compile(r"\boder\s+(?:bringst|bringen|hast|haben|verfügst|verfügen)\s+(?:[\w-]+\s+){0,5}?(?:verständnis|interesse|affinität|begeisterung|talent)\b", I)
CZECH_WISH = re.compile(r"^\W*(?:\w+\W+){0,3}výhod", I)


def _no_master(sentence: str, start: int, end: int) -> bool:
    """Der ganze Satz lässt einen Bachelor zu, nennt den Master nur als Beispiel oder verneint ihn."""
    return bool(BACHELOR_TOO.search(NOT_A_BACHELOR.sub(" ", sentence)) or ONE_EXAMPLE.search(sentence[:start]) or NONE_NEEDED.search(sentence[:start])
                or CZECH_WISH.search(sentence[end:]) or ANOTHER_DEGREE.search(sentence) or JUST_A_SENSE.search(sentence, end))


# Bedingungen der Stelle selbst stehen auch unter "Wir bieten" ("6 Monate Praktikum", "eine unentgeltliche Stelle")
CONDITIONS = {"unbezahlt", "Praktikum laut Anzeige", "Einschreibung nötig", "Arbeitserlaubnis nötig", "Wohnsitz im Land nötig", "nur Staatsangehörige", "nur für eigenes Personal",
              "nur Frauen", "nur Männer"}


# "Rund 17.000 Studierende sind in über hundert Studienfächern eingeschrieben", "auch als Pflichtpraktikum möglich"
NOT_YOUR_ENROLMENT = re.compile(r"\d[\d.]{2,}\s+(?:\w+\s+)?(?:studierende|students)|\bauch\s+(?:als|im\s+rahmen\s+eines)\s+pflichtprakti|pflichtprakti\w*\s+(?:ist\s+)?(?:ebenfalls\s+|auch\s+)?möglich", I)


def findings(text: str) -> dict[str, str]:
    """Anforderung -> Textstelle, die sie belegt. Nur Treffer, deren Umfeld sie nicht abschwächt."""
    found: dict[str, str] = {}
    whole, asked = text or "", demanded(text)
    bachelor_enough = bool(BACHELOR_ENOUGH.search(asked))
    for name, pattern in REQUIREMENTS:
        text = whole if name in CONDITIONS else asked
        for m in pattern.finditer(text):
            if name == "Master/Staatsexamen" and (bachelor_enough or _only_wished(text, m.start())):
                continue
            if name == "Lehramt/Lehrbefähigung" and _one_of_many(text, m.start()):
                continue
            if name in ("Promotion", "Lehramt/Lehrbefähigung") and (WISHED_AHEAD.search(text, max(0, m.start() - 2 * WINDOW), m.start())
                                                                   or _only_wished(text, m.start())):
                continue
            # Umfeld: derselbe Satz oder Listenpunkt, höchstens WINDOW Zeichen. Wunschwörter gelten nur im selben Satzteil (bis zum Komma).
            first, last = sentence_around(text, m.start(), m.end())
            if name == "Master/Staatsexamen" and _no_master(text[first:last], m.start() - first, m.end() - first):
                continue
            if name == "Lehramt/Lehrbefähigung" and ANOTHER_DEGREE.search(text[first:last]):
                continue
            if name == "Einschreibung nötig" and NOT_YOUR_ENROLMENT.search(text[first:last]):
                continue
            lo, hi = max(first, m.start() - WINDOW), min(last, m.end() + WINDOW)
            stop = NEXT_SECTION.search(text[m.end():hi])
            hi = m.end() + stop.start() if stop else hi
            clause_lo = max(lo, text.rfind(",", lo, m.start()) + 1)
            comma = text.find(",", m.end(), hi)
            clause = text[clause_lo:comma if comma >= 0 else hi]
            around = NOT_A_BACHELOR.sub(" ", text[lo:hi])
            only_licences = name == "Lehramt/Lehrbefähigung" and SCHOOL_LICENCE.search(m.group(0)) and not LANGUAGE_CERTIFICATE.search(text[first:last])
            if any(skip.search(clause if skip is SOFT else around) for skip in SKIP_WHEN.get(name, ()) if not (only_licences and skip is OTHER_ROUTE)):
                continue
            found[name] = proof(text[first:last], m.start() - first, m.end() - first)
            break
    return found


# Unterricht für neu Zugewanderte heißt je Bundesland anders und nennt oft weder DaF noch DaZ: Willkommensklasse (Berlin),
# Vorbereitungsklasse, VKL und VABO (Baden-Württemberg), IVK (Hamburg), Intensivklasse (Hessen), Sprachlernklasse (Niedersachsen).
# Gebraucht vom DaF-Filter und von der Regel zum Lehramt (highlights.py)
NEWCOMER_CLASS = r"(?:willkommens|vorbereitungs|sprachlern|intensiv)klasse\w*|\bVKL\b|\bVABO\b|\bIVK\b"

LANGUAGES = {
    "Englisch": r"englisch\w*|english|anglais|ingl[ée]s",
    "Französisch": r"französisch\w*|french|fran[çc]ais|franc[ée]s",
    "Spanisch": r"spanisch\w*|spanish|castellano|espa[ñn]ol",
    "Portugiesisch": r"portugiesisch\w*|portuguese",
    "Italienisch": r"italienisch\w*|italian",
    "Niederländisch": r"niederländisch\w*|holländisch\w*|dutch",
    "Polnisch": r"polnisch\w*|polish",
    "Tschechisch": r"tschechisch\w*|czech",
    "Slowakisch": r"slowakisch\w*|slovak",
    "Ungarisch": r"ungarisch\w*|hungarian",
    "Rumänisch": r"rumänisch\w*|romanian",
    "Bulgarisch": r"bulgarisch\w*|bulgarian",
    "Kroatisch": r"kroatisch\w*|croatian",
    "Serbisch": r"serbisch\w*|serbian",
    "Griechisch": r"griechisch\w*|greek",
    "Russisch": r"russisch\w*|russian",
    "Ukrainisch": r"ukrainisch\w*|ukrainian",
    "Türkisch": r"türkisch\w*|turkish",
    "Arabisch": r"arabisch\w*|arabic",
    "Persisch": r"persisch\w*|farsi|persian|\bdari\b",
    "Paschto": r"pascht[ou]\b|pashto",
    "Kurdisch": r"kurdisch\w*|kurdish|sorani|kurmandschi",
    "Tigrinya": r"tigrinya|tigrinisch\w*|tigrigna",
    "Amharisch": r"amharisch\w*|amharic",
    "Somali": r"\bsomali\b",
    "Tschetschenisch": r"tschetschenisch\w*|chechen",
    "Aserbaidschanisch": r"aserbaidschanisch\w*|azerbaijani",
    "Tadschikisch": r"tadschikisch\w*|tajik",
    "Hebräisch": r"hebräisch\w*|hebrew",
    "Chinesisch": r"chinesisch\w*|chinese|mandarin|kantonesisch|cantonese",
    "Japanisch": r"japanisch\w*|japanese",
    "Koreanisch": r"koreanisch\w*|korean",
    "Vietnamesisch": r"vietnamesisch\w*|vietnamese",
    "Thai": r"\bthai\b|thailändisch\w*",
    "Indonesisch": r"indonesisch\w*|bahasa\s+indonesia|indonesian",
    "Hindi": r"\bhindi\b",
    "Kasachisch": r"kasachisch\w*|kazakh",
    "Schwedisch": r"schwedisch\w*|swedish",
    "Norwegisch": r"norwegisch\w*|norwegian",
    "Dänisch": r"dänisch\w*|danish",
    "Finnisch": r"finnisch\w*|finnish",
    "Bengalisch": r"bengalisch\w*|bengali|bangla",
    "Malaiisch": r"malaiisch\w*|malay|bahasa\s+(?:melayu|malaysia)",
    "Nepalesisch": r"nepalesisch\w*|nepali",
    "Urdu": r"\burdu\b",
    "Tamil": r"\btamil\w*",
    "Malayalam": r"\bmalayalam\b|\bmalayali\b", "Telugu": r"\btelugu\b", "Kannada": r"\bkannada\b",
    "Marathi": r"\bmarathi\b", "Gujarati": r"\bgujarati\b", "Punjabi": r"\bpunjabi\b",
    "Filipino": r"filipino|tagalog",
    "Suaheli": r"suaheli|swahili|kiswahili",
    "Birmanisch": r"birmanisch\w*|burmese",
    "Khmer": r"\bkhmer\b",
    "Mongolisch": r"mongolisch\w*|mongolian",
    "Usbekisch": r"usbekisch\w*|uzbek",
    "Georgisch": r"georgisch\w*|georgian",
    "Armenisch": r"armenisch\w*|armenian",
    "Albanisch": r"albanisch\w*|albanian",
    "Slowenisch": r"slowenisch\w*|slovenian|slovene",
    "Litauisch": r"litauisch\w*|lithuanian",
    "Lettisch": r"lettisch\w*|latvian",
    "Estnisch": r"estnisch\w*|estonian",
    "Isländisch": r"isländisch\w*|icelandic",
    "Luxemburgisch": r"luxemburgisch(?!e[sr]?\b)\w*|luxembourgish|l[ëe]tzebuergesch",
    "Bosnisch": r"bosnisch\w*|bosnian",
    "Montenegrinisch": r"montenegrinisch\w*|montenegrin",
    "Mazedonisch": r"ma[zk]edonisch\w*|macedonian",
    "Gebärdensprache": r"\w*gebärdensprach\w*|sign\s+languages?|langue\s+des\s+signes",
    "Katalanisch": r"katalanisch\w*|catalan",
    "Schweizerdeutsch": r"schweizerdeutsch\w*|schwyzerd[iü]+tsch|swiss[- ]german|tedesco\s+svizzero",
    "Landessprache": r"landessprache|sprache des gastlandes|local language|language of the host country",
}
# Sprache des Anzeigentexts, erkannt an häufigen Funktionswörtern. Eine Anzeige auf Spanisch verlangt Spanisch.
_STOPWORDS = {
    "de": "und der die das nicht mit für eine ist sie wir ihre auf den dem bei sind werden",
    "en": "the and with you our are will this your have who of to in",
    "fr": "les des une pour avec vous nous est dans sur être qui aux du au",
    "es": "los las una para con por del que usted nuestro está somos el y la al nosotros buscamos ofrecemos trabajo experiencia",
    "it": "della delle per con una sono il gli che nostro siamo di nel alla",
    "pt": "para com uma dos das você nossa são não pelo e em ao",
    "nl": "het een van voor met zijn wij jij ons niet bij je ervaring",
    "pl": "oraz jest dla się nie lub przez będzie pracy na w z",
    "sv": "och att för med som är vi har det inte av",
    "da": "og at med som er vi har det ikke af jeg",
    "no": "og med som er vi har det ikke av å jeg",
    "fi": "ja on että kanssa olla tai sinä me työ",
    "cs": "je pro se na že jsme práce nebo a v",
    # Sprachen, deren Anzeigen herausfallen: erkannt werden müssen sie trotzdem, sonst gelten sie als Italienisch o. Ä.
    "id": "dan yang untuk dengan ini dari kami anda akan adalah dalam pada atau bisa",
    "tr": "ve bir için ile bu olan veya çok iş deneyimi",
    "ro": "și pentru care este sau într să noi vă echipa",
    "hu": "és az hogy egy nem vagy van számára cégünk munka",
}
_STOPWORD_SETS = {code: set(words.split()) for code, words in _STOPWORDS.items()}
LANGUAGE_OF_CODE = {"de": "Deutsch", "en": "Englisch", "fr": "Französisch", "es": "Spanisch", "it": "Italienisch",
                    "pt": "Portugiesisch", "nl": "Niederländisch", "pl": "Polnisch", "sv": "Schwedisch", "da": "Dänisch",
                    "no": "Norwegisch", "fi": "Finnisch", "cs": "Tschechisch", "zh": "Chinesisch", "ja": "Japanisch",
                    "ko": "Koreanisch", "th": "Thai", "ar": "Arabisch", "he": "Hebräisch", "uk": "Ukrainisch", "ru": "Russisch",
                    "el": "Griechisch", "vi": "Vietnamesisch", "id": "Indonesisch", "tr": "Türkisch", "ro": "Rumänisch",
                    "hu": "Ungarisch"}


# Schriften und Buchstaben, an denen sich Sprachen ohne Wortliste erkennen lassen
_SCRIPTS = [("zh", r"[\u4e00-\u9fff]"), ("ja", r"[\u3040-\u30ff]"), ("ko", r"[\uac00-\ud7af]"), ("th", r"[\u0e00-\u0e7f]"),
            ("ar", r"[\u0600-\u06ff]"), ("he", r"[\u0590-\u05ff]"), ("uk", r"[іїєґ]"), ("ru", r"[\u0400-\u04ff]"),
            ("el", r"[\u0370-\u03ff]"), ("vi", r"[ơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹđ]")]


def text_language(text: str) -> str:
    """Sprachkürzel des Texts ("fr"), leer bei zu wenig Text oder ohne klaren Vorsprung einer Sprache."""
    sample = (text or "")[:3000]
    letters = len(re.findall(r"[^\W\d_]", sample))
    for code, pattern in _SCRIPTS:
        # Japanisch vor Chinesisch prüfen wäre genauer, Kana kommen aber nur im Japanischen vor
        if letters and len(re.findall(pattern, sample, re.I)) >= max(5, letters * (0.03 if code == "vi" else 0.3)):
            if code == "zh" and re.search(_SCRIPTS[1][1], sample):
                return "ja"
            return code
    words = re.findall(r"[^\W\d_]+", sample.lower())
    counts = sorted(((sum(w in stop for w in words), code) for code, stop in _STOPWORD_SETS.items()), reverse=True)
    (best, code), (second, _) = counts[0], counts[1]
    return code if best >= 8 and best >= 1.5 * second else ""


LANGUAGE_PATTERNS = {name: re.compile(r"(?<![\w-])(" + pattern + r")(?:(?![\w-])|(?=-(?:sprach)?kenntnis))", I) for name, pattern in LANGUAGES.items()}
# Ein Satz zählt nur, wenn er von Sprachkenntnissen handelt. Sonst wäre
# "Lehrkraft für Englische Linguistik" eine Sprachanforderung.
ABOUT_SKILLS = re.compile(
    r"muttersprach|native|maternelle|lengua materna|moedertaal|madrelingua|mother tongue|kenntnis|sprachkennt|spricht|sprichst|sprechen|beherrsch|niveau|\b[abc][12]\b|fließend|verhandlungssicher|"
    r"fluent|fluency|proficien|speak|spoken|written|command of|skills?\b|knowledge of|level|"
    r"\bstrong\b|excellent|writing|editing|\blanguages?\b|\bsprachen?\b|sprachgebrauch|\bwort\s+und\s+schrift|"
    # Stichpunkte unter "Language:" ("english (required)") und Nachsätze ("arabic is an advantage")
    r"\((?:required|preferred|essential|erforderlich)\)|\b(?:is|are|would be)\s+(?:an?\s+)?(?:added\s+|strong\s+)?"
    r"(?:advantage|plus|asset|preferred|bonus)", I)
CEFR_LEVEL = re.compile(r"\b([ABC][12])\b")
ADVANTAGE = re.compile(r"von vorteil|wünschenswert|erwünscht|wünschen|gerne|hilfreich|\bhilft\b|ein plus|vorteilhaft|"
                     r"desirable|preferred|preferable|advantage|advantageous|\bplus\b|\basset\b|\bbonus\b|nice to have|helpful|"
                     r"beneficial|would be nice|\badditional\b", I)
NOT_NEEDED = re.compile(r"nicht\s+(zwingend|unbedingt)?\s*(erforderlich|notwendig|nötig|voraussetzung)|"
                          r"not\s+(?:a\s+)?(required|necessary|essential|needed|mandatory)|keine\s+\w*kenntnisse\s+(nötig|erforderlich)", I)
REQUIRED = re.compile(r"muttersprach\w*|native|mother tongue|maternelle|indispensable|erforderlich|zwingend|voraussetzung|vorausgesetzt|unabdingbar|setzen\s+wir\s+voraus|"
                     r"benötigt|verlangt|muss|müssen|sehr gute|gute|fließend|verhandlungssicher|\bdu\s+sprichst\b|\bsicher\w*|\bexzellent|hervorragend|ausgezeichnet|\bsouverän|\bwort\s+und\s+schrift|"
                     r"required|essential|must|mandatory|fluent|fluency|excellent|good command|proficient|necessary|"
                     r"\bstrong\b|very good|business[- ]level|full professional", I)
# Muttersprache verlangt ("native or near-native Spanish", "langue maternelle"). "AI-native" ist keine Sprache,
# "native or fluent" lässt eine Alternative offen.
NATIVE = re.compile(r"(?<![\w-])(?:near[- ])?native(?![- ](?:speaking\s+)?(?:customers|clients|users|apps?|compan))|mother\s+tongue|"
                    r"muttersprach\w*|langue\s+maternelle|lengua\s+materna|moedertaal|madrelingua", I)
NATIVE_ALTERNATIVE = re.compile(r"\b(?:or|oder|ou|o)\s+(?:\w+\s+){0,2}?(?:fluent|fließend\w*|verhandlungssicher\w*|courant\w*|"
                                r"bilingu\w*|\bC1\b)|\bC1\b|equivalent|gleichwertig", I)

# Aufzählungen trennen: "•", "-", "*" (Markdown), "✓", "✔" am Zeilen- oder Punktanfang. Stehen die Punkte ohne Zeichen hintereinander
# ("Erfahrung mit Prüfungen von Vorteil Spanischkenntnisse auf dem Niveau C2"), beginnt hinter "von Vorteil" der nächste
SENTENCE_END = re.compile(r"\n+|(?<=[.!?;•])\s+|\s+[-–•✓✔]\s+|(?:^|\s)\*\s+|\s{2,}|[✓✔]|(?<=\bvon Vorteil)\s+(?=[A-ZÄÖÜ])")
# "Spanischkenntnisse auf dem Niveau C2": Die Stufe direkt hinter der Sprache macht sie zur Pflicht
LEVEL_BEHIND = re.compile(r"\s+(?:mindestens\s+)?(?:auf\s+(?:dem\s+)?)?(?:sprach)?(?:niveau\s+)?\(?[abc][12]\b", I)


ABBREVIATION = re.compile(r"\b(mind|min|max|ca|bzw|inkl|ggf|evtl|z\.\s?b|u\.\s?a|d\.\s?h|dr|prof|e\.g|i\.e|approx|etc|\d{1,2})\.$", I)


def _sentences(text: str) -> list[str]:
    parts = [s.strip() for s in SENTENCE_END.split(text) if s and s.strip()]
    sentences: list[str] = []
    for part in parts:
        if sentences and ABBREVIATION.search(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {part}"
        else:
            sentences.append(part)
    return sentences


def requirements(text: str) -> list[str]:
    if not text:
        return []
    found = list(findings(text))
    # "Master" schließt "Hochschulabschluss" ein
    if "Master/Staatsexamen" in found and "Hochschulabschluss" in found:
        found.remove("Hochschulabschluss")
    e = experience(text)
    if e:
        found.append(e)
    return found


HIGH_PAY_GROUP = re.compile(r"\bTV-?(?:L|H|öD)\w*\s*(?:-\w+\s*)?E\s?1[3-5]\b|\bBesoldung\s+A\s?1[3-6]\b", I)


# Höherer Dienst und vierte Qualifikationsebene (Bayern): dieselbe Voraussetzung wie E 13
HIGH_CAREER = re.compile(r"\bhöhere[nr]?\s+(?:\w+\s+){0,3}?(?:\w*verwaltungs)?dienst\w*|\b4\.\s+qualifikationsebene|\blaufbahngruppe\s+2\W{1,4}(?:2\.|zweite[ns]?)\s+einstiegsamt|\b(?:2\.|zweite[ns]?)\s+einstiegsamt\s+(?:der\s+)?laufbahngruppe\s+2\b", I)


def master_by_pay_group(salary: str, text: str) -> bool:
    """Entgeltgruppe E 13 bis E 15 und der höhere Dienst: Sie setzen eine wissenschaftliche Hochschulbildung voraus
    (Entgeltordnung TV-L). Nennt die Anzeige trotzdem einen Bachelor, gilt die Anzeige."""
    high = HIGH_PAY_GROUP.search(salary or "") or HIGH_CAREER.search(text or "")
    # A 13 gibt es auch als Endamt im gehobenen Dienst
    return bool(high) and not re.search(r"\bbachelor|\bb\.\s?a\.|fachhochschul|\bgehobene[nrs]?\s+(?:\w+\s+){0,3}?\w*dienst", text or "", I)


# Entgeltordnung: E 5 bis E 9a sind Gruppen für Ausbildungsberufe, E 9b bis E 12 setzen einen Bachelor voraus. AVR zählt je nach Träger anders
TRAINING_GROUP = re.compile(r"\b(?:TV-?L|TV-H|TVöD[\w-]*)\s+E\s?0?(?:[5-8](?!\d)|9a)\b", I)
DEGREE_GROUP = re.compile(r"\b(?:TV-?L|TV-H|TVöD[\w-]*|Entgeltgruppe)\s+E?\s?0?(?:9[bc]|1[0-2])\b|\bBesoldung\s+A\s?(?:9|1[0-2])\b", I)


def pay_level(salary: str, title: str = "") -> str:
    """Welchen Abschluss die Entgeltgruppe voraussetzt: "training", "degree" oder leer, wenn sie es nicht sagt (auch ab E 13, siehe
    master_by_pay_group). Ein Volontariat wird wie eine Ausbildung bezahlt und verlangt trotzdem oft ein Studium."""
    if TRAINING_GROUP.search(salary or "") and not re.search(r"volont|werkstud|studentisch", title, I):
        return "training"
    return "degree" if DEGREE_GROUP.search(salary or "") else ""


def _native_german(sentence: str) -> bool:
    """Gehört "Muttersprache" zu Deutsch? Es zählt die Sprache, die am nächsten steht: "Deutsch auf Muttersprachniveau und sehr gutes Englisch"."""
    german = [m.span() for m in re.finditer(r"\b(?:deutsch|german)\w*", sentence, I)]
    others = [m.span() for pattern in LANGUAGE_PATTERNS.values() for m in pattern.finditer(sentence)]
    if not german:
        return False

    def distance(spans: list[tuple[int, int]], native: re.Match) -> int:
        return min((max(lo - native.end(), native.start() - hi, 0) for lo, hi in spans), default=len(sentence))
    return all(distance(german, native) <= distance(others, native) for native in NATIVE.finditer(sentence))


def languages(text: str) -> list[str]:
    """Andere Sprachen als Deutsch, mit Stufe und Verbindlichkeit, z. B. 'Spanisch (von Vorteil)'."""
    if not text:
        return []
    outcome: dict[str, tuple[int, str]] = {}
    rank = {"Muttersprache, Pflicht": 4, "Pflicht": 3, "von Vorteil": 2, "nicht nötig": 1, "erwähnt": 0}
    for sentence, below_a_wish in [(s, False) for s in _sentences(demanded(text))] + [(s, True) for s in _sentences(wishes(text))]:
        if not ABOUT_SKILLS.search(sentence):
            continue
        named = [name for name, pattern in LANGUAGE_PATTERNS.items() if pattern.search(sentence)]
        # Vier oder mehr Sprachen in einem Satz sind eine Auswahlliste ("native speakers of English, Spanish, ..."), keine Pflicht
        # "Czech or Slovak", "Korean, Japanese, or Chinese": eine von mehreren genügt, keine ist für sich Pflicht
        choice_list = len(named) >= 4 or (len(named) >= 2 and re.search(r"\b(?:or|oder|ou|o)\b", sentence, I))
        for name in named:
            at = LANGUAGE_PATTERNS[name].search(sentence)
            if re.search(r"(englisch|english)[- ]?(sprachig\w*|speaking)\s+(kund|customer)", sentence, I):
                continue
            if ADVANTAGE.search(sentence) or below_a_wish:
                kind = "von Vorteil"
            elif NOT_NEEDED.search(sentence):
                kind = "nicht nötig"
            elif (REQUIRED.search(sentence) or LEVEL_BEHIND.match(sentence, at.end())) and not choice_list:
                native = NATIVE.search(sentence) and not NATIVE_ALTERNATIVE.search(sentence) and not _native_german(sentence)
                kind = "Muttersprache, Pflicht" if native else "Pflicht"
            else:
                kind = "erwähnt"
            # Die Stufe gehört nur zur Sprache, wenn sie direkt bei ihr steht ("Deutsch A1, gute Koreanischkenntnisse")
            near = sentence[max(0, at.start() - 12):at.end() + 40]
            others = [m.start() for n, pat in LANGUAGE_PATTERNS.items() if n != name for m in pat.finditer(near)]
            german = re.search(r"deutsch|german", near, I)
            cefr = None if others or german else CEFR_LEVEL.search(near)
            text_kind = f"{cefr.group(1)}, {kind}" if cefr else kind
            if name not in outcome or rank[kind] > outcome[name][0]:
                outcome[name] = (rank[kind], text_kind)
    return [f"{name} ({kind})" for name, (_, kind) in outcome.items()]


# ---------- Niveau der Stelle ----------

POSTDOC = re.compile(
    r"postdoc|post-doc|postdoctoral|postdoktorand|habilitation|juniorprofess|\bprofess(or|ur)\b|w[123]-professur|"
    r"assistant professor|associate professor|tenure|abgeschlossene\w*\s+promotion|promotion\s+(ist\s+)?"
    r"(erforderlich|vorausgesetzt|voraussetzung)|phd\s+(is\s+)?(required|essential)|(completed|hold\w*)\s+(a\s+)?(phd|doctorate)|"
    r"\blecturer\b|research fellow", I)
PHD_TITLE = re.compile(r"promotionsstelle|doktorand|promovend|universitätsassisten\S*\s+ohne\s+doktorat|\bph\.?\s?d\b|\bdoctoral\b|\bpr(?:ae|ä|e)-?doc|studentship", I)
PHD_POSITION = re.compile(
    r"promotionsstelle|doktorand|möglichkeit\s+zur\s+(eigenen\s+)?promotion|gelegenheit\s+zur\s+promotion|"
    r"promotion\w*\s+(wird\s+)?(ermöglicht|gefördert)|\b(?:phd|doctoral)\s+(?:position|studentship)|studentship|graduiertenkolleg|ph\.?d\.?\s+assistant|"
    # "Questions about the job: Cheryl Gilford, Doctoral Researcher" nennt nur die Ansprechperson
    r"\b(?:an?|as|the|seek\w*|hir(?:e|ing)|one|two|three|several|\d+)\s+(?:\w+\s+){0,2}(?:phd|doctoral)\s+(?:student|researcher|candidate|fellow)", I)
# Wer ein Graduiertenkolleg verwaltet, an einer Universität mit "Graduate School" unterrichtet oder deren Seite pflegt, promoviert dort nicht.
# Steht die Promotion im Titel, gilt der Titel (Durchsicht am 28.12.2026)
NOT_FOR_A_PHD = re.compile(r"koordinat|coordinat|verwaltung|referent|sachbearbeit|sekretari|assistenz\b|manager|officer|specialist|spezialist|lehrkraft|lektor|"
                           r"lecturer|bibliothe|redakt|öffentlichkeitsarbeit|kommunikation|praktik|volontär|volontariat", I)
# "Senior Lecturer mit Diplom/Master" (Linz): In Österreich lehren sie auch ohne Promotion
MASTER_LECTURER = re.compile(r"\blecturer\b.*\b(?:diplom|master)\b", I)
INTERNSHIP = re.compile(r"praktik|hilfskraft|\bhiwi\b|werkstudent|\bintern(ship)?s?\b|student assistant|studentische|"
                       r"undergraduate|volontariat|trainee", I)
# Mit Genderzeichen: "Wissenschaftliche/r Mitarbeiter/in", "wissenschaftliche*r", "Akademische:r"
RESEARCH_ASSOCIATE = re.compile(r"(wissenschaftliche|akademische)\w*(?:[/*:_]\w*)?\s+mitarbeit|research (assistant|associate)|"
                                r"academic research|"
                                # Lehrkraft für besondere Aufgaben: E 13, setzt einen Master voraus
                                r"lehrkr\w+(?:\s*\([^)]*\))?\s+für\s+besondere\s+aufgaben|\blfba\b", I)


_LECTOR = re.compile(r"\blektor", I)
_INVITED = re.compile(r"\W{0,3}\b(?:invited|visiting|foreign)\s+profess\w+\)?", I)


def without_courtesy_title(title: str) -> str:
    """Koreanische Universitäten nennen ihre Lektorinnen und Lektoren "Invited Professor" (FaDaF, 28.12.2026). Das ist keine Professur."""
    return _INVITED.sub("", title) if _LECTOR.search(title) else title


def level(title: str, text: str, found: list[str]) -> str:
    """Grobe Stufe der Stelle: Praktikum, Bachelor, Master, Promotionsstelle oder Postdoc. Leer, wenn nichts erkennbar."""
    title = without_courtesy_title(title)
    everything = f"{title} {text}"
    if (POSTDOC.search(title) and not MASTER_LECTURER.search(title)) or ("Promotion" in found and POSTDOC.search(everything)):
        return "Postdoc/Promotion verlangt"
    if PHD_TITLE.search(title) or (not NOT_FOR_A_PHD.search(title) and PHD_POSITION.search(everything)):
        return "Promotionsstelle"
    if INTERNSHIP.search(title):
        return "Praktikum/Studierende"
    if "Master/Staatsexamen" in found or RESEARCH_ASSOCIATE.search(title):
        return "Master"
    if "Hochschulabschluss" in found or re.search(r"\bbachelor", everything, I):
        return "Bachelor"
    return ""


# ---------- Gehalt ----------

PAY_SCALE = re.compile(
    r"\b(TV-?L|TVöD(?:-\w+)?|TV-H|TV-?Ärzte|AVR)\b[^.\n]{0,25}?\b(?:E|EG|Entgeltgruppe)\s?(\d{1,2}[a-z]?)\b|"
    r"\b(?:E|EG|Entgeltgruppe)\s?(\d{1,2}[a-z]?)\b[^.\n]{0,25}?\b(TV-?L|TVöD(?:-\w+)?|TV-H)\b|"
    r"\b(?:Besoldungsgruppe|BesGr\.?)\s?([AW]\s?\d{1,2})\b", I)
# Währungskürzel nur als ganzes Wort in Großbuchstaben: sonst wäre "environ 42" ein Betrag in RON und "mars 2026" in ARS
CURRENCY = (r"(?:€|£|\$|¥|₹|₱|Kč|zł|R\$|\bEuro\b|(?-i:\b(?:EUR|GBP|USD|CHF|AUD|CAD|NZD|JPY|MXN|INR|PKR|PHP|AED|SAR|QAR|KWD|"
            r"BHD|OMR|MYR|RM|SGD|HKD|IDR|VND|THB|CNY|RMB|KRW|TWD|CZK|PLN|HUF|RON|SEK|NOK|DKK|TRY|BRL|ARS|CLP|COP|PEN|UYU|EGP|"
            r"NGN|ZAR)\b))")
# "40K", "40.000,-": Tausender-Kürzel und der Strich nach dem Komma
# Ohne (?!\d) würde aus "€ 38000" der Betrag "€ 380"
NUMBER = r"(?:\d{1,3}(?:[.,\s]\d{3})*(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?)(?:[kK]\b|,-{1,2})?"
AMOUNT = rf"(?:{CURRENCY}\s?(?:{NUMBER})|(?:{NUMBER})\s?{CURRENCY})"
UNIT = (r"(?:(?:pro|per|/|je|an|a|p\.)\s?(?:Std\.?|Stunde|hour|hr|h\b|UE|Unterrichtseinheit|45\s?Min\w*|"
           r"Monat|months?|mtl\.?|Jahr\w*|year|annum|a\.|week|Woche|hora|heure|ora|uur|mes|mois|mese|maand)|/\s?Jahresgehalt|"
           r"monatlich|jährlich|stündlich|monthly|annually|hourly|p\.\s?a\.|"
           # "23 € netos/hora", "25 € brut de l'heure", "1.800 € al mes"
           r"(?:netos?|brutos?|brut|net)?\s?(?:/|de\s+l['’]|al|par|por|per|a\s+la)\s?(?:hora|heure|ora|uur|mes|mois|mese|maand))")
MONEY = re.compile(rf"{AMOUNT}(?:\s?(?:–|-|bis|to|und|et|and|y)\s?{AMOUNT}|\s?(?:–|-|bis|to)\s?(?:{NUMBER}))?(?:\s?(?:brutto|netto|gross|brut|netos?)?\s?{UNIT})?", I)
MONEY_WORD = re.compile(r"gehalt|vergütung|verguetung|salary|honorar|lohn|bezahlung|\bpay\b|stipend|"
                       r"entgelt|besoldung|remuneration|wage|aufwandsentschädigung|verdienst|einkommen|\bbrutto|"
                       r"salaris|\bloon\b|vergoeding|salaire|rémunération|indemnité|gratification|sueldo|salario|remuneraci|retribuzion|stipendi|wynagrodzeni|\bmzda\b", I)
# Zuschüsse, Gutscheine, Budgets, Gebühren: Geld, aber kein Gehalt. Entscheidend ist, welches Wort näher am Betrag steht.
BENEFIT = re.compile(r"gutschein|geschenk|zuschuss|zuschüsse|budget|ticket|fahrkarte|vermögenswirksam|\bvwl\b|\b(?:pro|je)\s+kind\b|per\s+child|kindergarten|kinderbetreuung|"
                     r"restaurant|\bessens|verpflegung|gesundheits|fitness|wellness|wellpass|social\s+benefits|voucher|remboursement|transport|mobilité|mobilitäts|"
                     r"empfehlungs|prämie|referral|gebühr|\bfees?\b|tuition|rabatt|discount|\brevenue\b|umsatz|deutschlandweit|deutschlandticket", I)


BIG_NUMBER = re.compile(r"(?-i:M\b|B\b)|\s*(?:billion|million|bn\b|mn\b|mio\b|mrd\b|milliard\w*|millionen|milliarden)", I)
COMPANY_MONEY = re.compile(r"(?:revenue|investment|sales|umsatz|turnover|capital|budget|funding|zuschuss|förderung|volume|"
                           r"(?:telework\w*|travel|meal|transport|internet|phone|housing|relocation|wellness|gym)\s+allowance)"
                           r"\W+(?:\w+\W+){0,4}$", I)
PAY_GROUP = re.compile(r"\b(?:Entgeltgruppe|EG)\s?(\d{1,2}[a-z]?)\b", I)
PAY_SCALE_NAME = re.compile(r"\b(TV-?L|TVöD(?:-[A-Za-z]+)?|TV-H)\b", I)


def _pay_scale_name(raw: str) -> str:
    return re.sub(r"(?i)^tv-?l$", "TV-L", raw).replace("TVÖD", "TVöD")


def _is_benefit(text: str, start: int, end: int) -> bool:
    """Gehört der Betrag zu einem Zuschuss statt zum Gehalt? Gesucht wird im selben Satz."""
    before = re.split(r"[.!?\n*•]\s", text[max(0, start - 70):start])[-1]
    after = re.split(r"[.!?\n*•]\s", text[end:end + 70])[0]

    def distance(pattern: re.Pattern) -> int:
        ahead = [len(before) - m.end() for m in pattern.finditer(before)]
        behind = [m.start() for m in pattern.finditer(after)]
        return min(ahead + behind, default=999)
    benefit = distance(BENEFIT)
    return benefit < 999 and benefit < distance(MONEY_WORD)


def plausible_salary(value: str, work: list[str] | None = None, area: str = "") -> str:
    """Früher gemerkte Beträge: ein kleiner Betrag ohne "pro Stunde" war meist ein Gutschein, bei Summer Schools ist es die Gebühr."""
    if area == "summer_schools":
        return ""
    if not re.search(r"€|\bEUR\b|\bEuro\b|\bCHF\b", value or "", I) or re.search(UNIT, value, I) or "Honorar" in (work or []):
        return value or ""
    amounts = [float(re.sub(r"[.\s](?=\d{3})|,-+", "", x).replace(",", ".")) for x in re.findall(r"\d+(?:[.\s]\d{3})*(?:,\d{1,2})?", value)]
    return "" if amounts and max(amounts) < 400 and not re.search(r"\d\s?k\b", value, I) else value


def salary(text: str) -> str:
    """Gehaltsangabe aus dem Anzeigentext: Tarifgruppe oder Betrag mit Einheit. Leer, wenn nichts dasteht."""
    if not text:
        return ""
    m = PAY_SCALE.search(text)
    if m:
        if m.group(1):
            return f"{_pay_scale_name(m.group(1))} E{m.group(2)}"
        if m.group(3):
            return f"{_pay_scale_name(m.group(4))} E{m.group(3)}"
        return f"Besoldung {m.group(5).replace(' ', '')}"
    pay_grp = PAY_GROUP.search(text)
    if pay_grp:
        name = PAY_SCALE_NAME.search(text)
        return f"{_pay_scale_name(name.group(1))} E{pay_grp.group(1)}" if name else f"Entgeltgruppe {pay_grp.group(1)}"
    candidates = []
    for g in MONEY.finditer(text):
        value = g.group(0).strip(" ,.;")
        if not re.search(r"\d{2,}", value):
            continue
        before = text[max(0, g.start() - 90):g.start()]
        # Umsatz, Investitionen und Zuschüsse sind kein Gehalt ("revenue of SEK 10 billion", "allowance of RON 50")
        if BIG_NUMBER.match(text, g.end()) or COMPANY_MONEY.search(before[-60:]) or _is_benefit(text, g.start(), g.end()):
            continue
        candidates.append((bool(MONEY_WORD.search(before + value)), bool(re.search(UNIT, value, I)), g.start(), value))
    if not candidates:
        return ""
    candidates.sort(key=lambda k: (not k[0], not k[1], k[2]))
    return re.sub(r"\s+", " ", candidates[0][3])[:70]


# ---------- Altersgrenzen ----------
# Nur Sätze, die vom Alter der Bewerber handeln. Sätze über Lernende (Kinder von 6 bis 10 Jahren) zählen nicht.
AGE_WORD = re.compile(r"\balter\b|altersgrenze|lebensjahr|geburtstag|jahre\s+alt|jährige|volljährig|"
                        r"\bage[ds]?\b|years?\s+old|birthday", I)
LEARNERS = re.compile(r"kinder|schüler|lernende|jugendliche|kursteilnehm|children|kids|pupils|students|learners|"
                      r"teenager|klasse|grade", I)
EXPERIENCE_YEARS = re.compile(r"jahre?n?\s+(berufs|unterrichts|lehr)?erfahrung|years?\s+(of\s+)?(teaching\s+|work\s+)?experience", I)
YEARS_PATTERN = r"(?:jahre?n?|years?)"
RANGE = re.compile(r"(?:zwischen|von|between|from|aged?|im\s+alter\s+von)?\s*(\d{2})\s*(?:-|–|bis|und|and|to)\s*(\d{2})\s*" + YEARS_PATTERN + "?", I)
AGE_RANGE = re.compile(r"(?:zwischen|between)\s+\d{2}\s+(?:und|and)\s+\d{2}\s+(?:jahren|years)", I)
AT_MOST = re.compile(r"(?:bis\s+(?:zum\s+alter\s+von\s+)?|nicht\s+älter\s+als\s+|höchstens\s+|maximal\s+|max\.?\s+|"
                        r"up\s+to\s+(?:the\s+age\s+of\s+)?|no\s+older\s+than\s+|maximum\s+age\s+(?:of\s+)?|under\s+the\s+age\s+of\s+|"
                        r"unter\s+|under\s+|younger\s+than\s+|jünger\s+als\s+)(\d{2})", I)
UNDER = re.compile(r"\b(unter|under|younger\s+than|jünger\s+als|under\s+the\s+age\s+of)\s+(\d{2})", I)
COMPLETED = re.compile(r"(\d{2})\.\s*(lebensjahr|geburtstag)\s+(noch\s+)?nicht", I)
BEFORE_BIRTHDAY = re.compile(r"(?:vor\s+(?:dem|ihrem|deinem)|before\s+(?:your|their|the))\s+(\d{2})(?:\.|st|nd|rd|th)?\s*(?:geburtstag|birthday)", I)
AT_LEAST = re.compile(r"(?:mindestens|ab|at\s+least|minimum\s+age\s+(?:of\s+)?|over\s+)\s*(\d{2})\s*" + YEARS_PATTERN, I)


def _sentence_about_age(sentence: str) -> bool:
    return bool(AGE_WORD.search(sentence) or AGE_RANGE.search(sentence)) and not LEARNERS.search(sentence)


def age_limit(text: str) -> tuple[int | None, int | None]:
    """Altersgrenze für Bewerbende aus dem Anzeigentext als (mindestens, höchstens). None, wo nichts dasteht."""
    if not text:
        return None, None
    lo = hi = None
    for sentence in _sentences(text):
        if not _sentence_about_age(sentence):
            continue
        clean = EXPERIENCE_YEARS.sub(" ", sentence)
        if "volljährig" in clean.lower():
            lo = lo or 18
        m = RANGE.search(clean)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 14 <= a < b <= 70:
                lo, hi = lo or a, hi or b
                continue
        m = COMPLETED.search(clean) or BEFORE_BIRTHDAY.search(clean)
        if m:
            hi = hi or int(m.group(1)) - 1
            continue
        m = AT_MOST.search(clean)
        if m and 16 <= int(m.group(1)) <= 70:
            value = int(m.group(1))
            hi = hi or (value - 1 if UNDER.search(clean) else value)
        m = AT_LEAST.search(clean)
        if m and 14 <= int(m.group(1)) <= 70:
            lo = lo or int(m.group(1))
    if lo and hi and lo > hi:
        return None, None
    return lo, hi


def age_text(lo: int | None, hi: int | None) -> str:
    if lo and hi:
        return f"{lo}–{hi} Jahre"
    if hi:
        return f"bis {hi} Jahre"
    if lo:
        return f"ab {lo} Jahre"
    return ""


# ---------- Gehalt in Zahlen (für die Umrechnung im Bericht) ----------
CURRENCY_SIGNS = [
    (re.compile(r"€|\bEUR\b|\bEuro\b", I), "EUR"), (re.compile(r"£|\bGBP\b"), "GBP"), (re.compile(r"\bCHF\b|\bFr\.", I), "CHF"),
    (re.compile(r"\bAUD\b|A\$"), "AUD"), (re.compile(r"\bCAD\b|C\$"), "CAD"), (re.compile(r"\bNZD\b|NZ\$"), "NZD"),
    (re.compile(r"\bMXN\b"), "MXN"), (re.compile(r"\bJPY\b|¥|円"), "JPY"), (re.compile(r"\bUSD\b|US\$"), "USD"),
    (re.compile(r"\bHKD\b|HK\$"), "HKD"), (re.compile(r"\bSGD\b|S\$"), "SGD"), (re.compile(r"\bKRW\b|₩"), "KRW"),
    (re.compile(r"\bPLN\b|zł", I), "PLN"), (re.compile(r"\bCZK\b|Kč"), "CZK"), (re.compile(r"\bSEK\b"), "SEK"),
    (re.compile(r"\bNOK\b"), "NOK"), (re.compile(r"\bDKK\b"), "DKK"), (re.compile(r"\bBRL\b|R\$"), "BRL"),
    (re.compile(r"\bCNY\b|\bRMB\b"), "CNY"), (re.compile(r"\bTRY\b|₺"), "TRY"), (re.compile(r"\bINR\b|₹"), "INR"),
    (re.compile(r"\bPKR\b"), "PKR"), (re.compile(r"\bPHP\b|₱"), "PHP"), (re.compile(r"\bAED\b"), "AED"),
    (re.compile(r"\bSAR\b"), "SAR"), (re.compile(r"\bQAR\b"), "QAR"), (re.compile(r"\bKWD\b"), "KWD"),
    (re.compile(r"\bBHD\b"), "BHD"), (re.compile(r"\bOMR\b"), "OMR"), (re.compile(r"\bMYR\b|\bRM\s?\d"), "MYR"),
    (re.compile(r"\bIDR\b|\bRp\.?\s?\d"), "IDR"), (re.compile(r"\bVND\b|₫"), "VND"), (re.compile(r"\bTHB\b|฿"), "THB"),
    (re.compile(r"\bTWD\b|NT\$"), "TWD"), (re.compile(r"\bHUF\b"), "HUF"), (re.compile(r"\bRON\b"), "RON"),
    (re.compile(r"\bARS\b"), "ARS"), (re.compile(r"\bCLP\b"), "CLP"), (re.compile(r"\bCOP\b"), "COP"),
    (re.compile(r"\bPEN\b"), "PEN"), (re.compile(r"\bUYU\b"), "UYU"), (re.compile(r"\bEGP\b"), "EGP"),
    (re.compile(r"\bNGN\b|₦"), "NGN"), (re.compile(r"\bZAR\b"), "ZAR"),
]
DOLLAR_COUNTRY = [(re.compile(r"austral|sydney|melbourne|brisbane|perth", I), "AUD"),
               (re.compile(r"kanada|canada|toronto|vancouver|montr", I), "CAD"),
               (re.compile(r"neuseeland|new zealand|auckland|wellington", I), "NZD"),
               (re.compile(r"mexi", I), "MXN"), (re.compile(r"hong\s?kong", I), "HKD"), (re.compile(r"singap", I), "SGD"),
               (re.compile(r"taiwan|taipe", I), "TWD")]
UNITS = [("std", r"std|stunde|hour|\bhr\b|/\s?h\b|hourly|stündlich|\bhora\b|heure|\bora\b|\buur\b"),
         ("ue", r"\bue\b|unterrichtseinheit|45\s?min"),
             ("monat", r"monat|month|\bmtl|\bmes\b|\bmois\b|\bmese\b|\bmaand\b"), ("jahr", r"jahr|year|annum|p\.\s?a\.|annual|jährlich"),
             ("woche", r"woche|week"), ("tag", r"\btag\b|\bday\b|daily|täglich")]
NUMBER_RAW = re.compile(r"\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?[kK]\b|\d+(?:[.,]\d{1,2})?")


def parse_number(raw: str) -> float:
    if raw[-1:] in "kK":
        return parse_number(raw[:-1]) * 1000
    s = raw.replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        decimal = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if decimal == "," else ",", "").replace(decimal, ".")
    elif "," in s or "." in s:
        char = "," if "," in s else "."
        parts = s.split(char)
        if len(parts) > 2 or (len(parts[-1]) == 3 and parts[0] != "0"):
            s = s.replace(char, "")
        else:
            s = s.replace(",", ".")
    return float(s)


def salary_numbers(salary: str, country: str = "") -> dict | None:
    """Zerlegt eine Gehaltsangabe in Währung, Betrag (von, bis) und Einheit. None bei Tarifangaben ohne Betrag."""
    if not salary:
        return None
    currency = next((w for pattern, w in CURRENCY_SIGNS if pattern.search(salary)), None)
    if not currency and "$" in salary:
        currency = next((w for pattern, w in DOLLAR_COUNTRY if pattern.search(country)), "USD")
    if not currency:
        return None
    without_id = re.sub(r"\bID:?\s*\d+", " ", salary)
    values_by_kind = [parse_number(z) for z in NUMBER_RAW.findall(without_id)]
    values_by_kind = [w for w in values_by_kind if w > 0][:2]
    if not values_by_kind:
        return None
    unit = next((name for name, pattern in UNITS if re.search(pattern, salary, I)), "")
    return {"w": currency, "von": values_by_kind[0], "bis": values_by_kind[1] if len(values_by_kind) > 1 and values_by_kind[1] > values_by_kind[0] else None, "e": unit}


# ---------- Bewerbungsfrist ----------

MONTHS = {
    "jan": 1, "januar": 1, "january": 1, "jänner": 1, "feb": 2, "februar": 2, "february": 2, "mär": 3, "märz": 3,
    "mar": 3, "march": 3, "apr": 4, "april": 4, "mai": 5, "may": 5, "jun": 6, "juni": 6, "june": 6, "jul": 7,
    "juli": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "okt": 10, "oktober": 10,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dez": 12, "dezember": 12, "dec": 12, "december": 12,
}
# Französisch, Niederländisch, Italienisch, Spanisch, Portugiesisch, soweit anders geschrieben (28.12.2026)
for _number, _names in enumerate((
        "janvier januari gennaio enero janeiro", "février fevrier februari febbraio febrero fevereiro", "mars maart marzo março", "avril aprile abril",
        "mei maggio mayo maio", "juin giugno junio junho", "juillet luglio julio julho", "août aout augustus agosto",
        "septembre settembre septiembre setiembre setembro", "octobre ottobre octubre outubro", "novembre noviembre novembro",
        "décembre decembre dicembre diciembre dezembro"), 1):
    MONTHS.update(dict.fromkeys(_names.split(), _number))
_MONTH = r"(?:" + "|".join(sorted((re.escape(m) for m in MONTHS), key=len, reverse=True)) + r")\.?"
DATE_ISO = re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b")
DATE_DOTS = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](20\d\d|\d\d)\b")
DATE_DASH = re.compile(r"(?<![\d-])(\d{1,2})-(\d{1,2})-(20\d\d)\b")  # "11-01-2027" in den Niederlanden
_NTH = r"(?:st|nd|rd|th|er|º|°|\.)?"
# auch "08-Dec-2026" (LINGUIST List)
DATE_DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:{_NTH}\s+(?:of\s+|de\s+)?|-)({_MONTH})(?:\s*,?\s+(?:de\s+)?|-)(20\d\d)\b", I)
DATE_MONTH_DAY = re.compile(rf"\b({_MONTH})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", I)
DATE_ANY = (rf"(?:\d{{1,2}}[./]\d{{1,2}}[./](?:20\d\d|\d\d)|20\d\d-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}-\d{{1,2}}-20\d\d|"
            rf"\d{{1,2}}(?:{_NTH}\s+(?:of\s+|de\s+)?|-){_MONTH}(?:\s*,?\s+(?:de\s+)?|-)20\d\d|{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+20\d\d)")
DEADLINE = re.compile(
    r"(?:bewerbungsschluss|bewerbungsfrist|einsendeschluss|ende\s+der\s+bewerbungsfrist|"
    r"bewerb\w*\s+(?:\w+\s+){0,6}?bis\s+(?:zum|spätestens)?|bis\s+(?:zum|spätestens)\s+(?=" + DATE_ANY + r"[^.]{0,40}bewerb)|"
    r"closing\s+date|application\s+deadline|deadline(?:\s+for\s+applications)?|applications?\s+close[sd]?(?:\s+on)?|"
    r"apply\s+(?:no\s+later\s+than|by|before)|date\s+limite(?:\s+de\s+candidature)?|fecha\s+l[ií]mite|scadenza|"
    r"sluitingsdatum|afsluitdatum|uiterste\s+(?:sollicitatie)?datum)"
    r"[^.\n]{0,40}?(" + DATE_ANY + r")|"
    # "Candidatures jusqu'au 11 janvier 2027", "Stuur je cv uiterlijk 10 januari 2027", "Candidature entro il 15 gennaio 2027":
    # erst die Bewerbung, dann das Datum gleich hinter "bis". "Solliciteer voor de functie ... per 1 februari" ist keine Frist
    r"\b(?:candidatur\w*|cv|lettre\s+de\s+motivation|portfolio|sollicit\w*|reage(?:er|ren)\w*|motivatie\w*|solicitud\w*)\b[^.\n]{0,80}?"
    r"\b(?:avant\s+le|jusqu['’]au|au\s+plus\s+tard\s+le|pour\s+le|v(?:oo|óó)r|tot(?:\s+en\s+met)?|t/m|uiterlijk(?:\s+(?:op|tot))?|"
    r"entro(?:\s+e\s+non\s+oltre)?(?:\s+il)?|hasta\s+el|até(?:\s+(?:ao\s+)?dia|\s+a)?)"
    r"\W{0,6}(?:[a-zé]{4,10}(?:dag|di|che)?\s+)?(" + DATE_ANY + r")|"
    # "Senden Sie Ihre Bewerbung mit ... und Angabe zum frühestmöglichen Eintrittstermin bis zum 15.01.2027"
    r"\b(?:send|schick|richt|reich)\w*\s+sie\b(?:(?!befrist)[^.!?\n]){0,240}?\b(?:bis\s+(?:spätestens\s+)?(?:zum\s+)?|spätestens\s+bis\s+(?:zum\s+)?)\W{0,4}(" + DATE_ANY + r")", I)


def parse_date(text: str):
    """Erstes Datum im Text als date, sonst None. Versteht 2026-12-31, 31.12.2026, 31. Dezember 2026,
    31 December 2026 und December 31, 2026."""
    from datetime import date
    m = DATE_ISO.search(text)
    candidates = []
    if m:
        candidates.append((m.start(), int(m.group(1)), int(m.group(2)), int(m.group(3))))
    m = DATE_DOTS.search(text)
    if m:
        y = int(m.group(3))
        candidates.append((m.start(), y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1))))
    m = DATE_DASH.search(text)
    if m:
        candidates.append((m.start(), int(m.group(3)), int(m.group(2)), int(m.group(1))))
    m = DATE_DAY_MONTH.search(text)
    if m:
        candidates.append((m.start(), int(m.group(3)), MONTHS[m.group(2).lower().rstrip(".")], int(m.group(1))))
    m = DATE_MONTH_DAY.search(text)
    if m:
        candidates.append((m.start(), int(m.group(3)), MONTHS[m.group(1).lower().rstrip(".")], int(m.group(2))))
    for _, y, mo, d in sorted(candidates):
        try:
            return date(y, mo, d)
        except ValueError:
            continue
    return None


_ANY_DATE = re.compile(DATE_ANY, I)
_MONTH_YEAR = re.compile(rf"\b({_MONTH})\s+(20\d\d)\b", I)
_YEAR = re.compile(r"(?<!\d)(20[2-4]\d)(?!\d)")


def latest_date(text: str):
    """Spätestes Datum, das der Text nennt, sonst None. Ein Monat mit Jahr ("August 2027") zählt bis zum Monatsende,
    ein Jahr allein ("Winter School 2027", "Schuljahr 2027/28") bis zum 31. August dieses Jahres."""
    from datetime import date, timedelta
    found = []
    for m in _ANY_DATE.finditer(text or ""):
        d = parse_date(m.group(0))
        if d:
            found.append(d)
    rest = _ANY_DATE.sub(" ", text or "")  # Jahre aus vollen Daten nicht noch einmal als Jahr allein zählen
    for m in _MONTH_YEAR.finditer(rest):
        month, year = MONTHS[m.group(1).lower().rstrip(".")], int(m.group(2))
        found.append(date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1))
    for m in _YEAR.finditer(_MONTH_YEAR.sub(" ", rest)):
        found.append(date(int(m.group(1)), 8, 31))
    return max(found) if found else None


# "befristet bis zum 31.01.2027", "ist zum 31.01.2027 befristet": das Ende der Stelle. "ab 01.02.2027 befristet bis ..." nennt den Beginn
_UNTIL_BEFORE = re.compile(r"\b(?:bis|until|till)\b[\s:]*(?:zum\s+|einschließlich\s+)?$", I)
_TERM_AFTER = re.compile(r"^\W*(?:\w+\W+)?befrist\w*\b(?!\s+(?:bis|auf|für)\b)", I)


def _meant_next_year(day, text: str) -> bool:
    """Zum Jahreswechsel steht in vielen Anzeigen noch das alte Jahr: Bewerbungsfrist 03.01.2026, Einstellung am 01.02.2027. Nennt die
    Anzeige ein Datum aus den Monaten um dieselbe Frist ein Jahr später, war dieses Jahr gemeint. Das Ende der Befristung zählt nicht."""
    for m in _ANY_DATE.finditer(text):
        other = parse_date(m.group(0))
        if other and other == day or other and -45 <= (other - day).days <= 300 and not (
                _UNTIL_BEFORE.search(text[max(0, m.start() - 25):m.start()]) or _TERM_AFTER.match(text[m.end():m.end() + 30])):
            return True
    return False


def deadline(text: str, today=None) -> str:
    """Bewerbungsfrist aus dem Anzeigentext als ISO-Datum, sonst leer."""
    from datetime import date
    m = DEADLINE.search(text or "")
    found = parse_date(m.group(1) or m.group(2) or m.group(3)) if m else None
    if not found:
        return ""
    if found < (today or date.today()) and (found.month, found.day) != (2, 29):
        later = found.replace(year=found.year + 1)
        found = later if _meant_next_year(later, text) else found
    return found.isoformat()


# ---------- Beginn und Befristung ----------

_DATE_OR_MONTH = rf"(?:{DATE_ANY}|{_MONTH}\s+20\d\d)"
SOON = re.compile(
    r"\bab\s+sofort\b|\bsofortige[nm]?\s+eintritt|(?:nächst|frühest)möglich\w*|baldmöglichst\w*|schnellstmöglich\w*|"
    r"\bstart\s+asap\b|\bas\s+soon\s+as\s+possible\b|\bearliest\s+possible\s+(?:date|start)|\bimmediate\s+start|"
    r"\bstart(?:ing)?\s+immediately\b", I)
START_DATE = re.compile(
    r"(?:\b(?:ab|zum|per)\s+(?:dem\s+)?(?:spätestens\s+|frühestens\s+)?|"
    r"\b(?:beginn|eintritt\w*|arbeitsbeginn|dienstbeginn|stellenantritt|start(?:termin|datum)?|start\s+date|"
    r"starting(?:\s+(?:on|from|in))?)\b[\s:*\-=|]{0,40}(?:ab\s+|zum\s+|am\s+|on\s+|from\s+|in\s+)?)"
    r"(" + _DATE_OR_MONTH + r")", I)
# "bis zum 15.01.2027", "Bewerbungsfrist zum ...": eine Frist, kein Beginn. "schaal 9 per 1 januari 2027" ist der Stand der Gehaltstabelle
NOT_START = re.compile(r"(?:\bbis|frist|bewerb\w*|einsend\w*|deadline|apply|closing|schaal|salaris\w*|prijspeil|\bcao)\W*(?:\w+\W+){0,2}$", I)
_NUM_WORDS = {"ein": 1, "eine": 1, "einem": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7,
              "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "achtzehn": 18, "vierundzwanzig": 24, "one": 1, "two": 2,
              "three": 3, "four": 4, "five": 5, "six": 6, "nine": 9, "twelve": 12, "eighteen": 18, "twenty-four": 24}
_NUM = r"(\d{1,2}|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"
_UNIT = r"(jahre?n?|monate?n?|years?|months?)"
TERM_UNTIL = re.compile(
    r"(?:befrist\w*|vertretung\w*|laufzeit\w*|fixed[- ]term|temporary)\W{1,4}(?:[\w.]+\W+){0,6}?(?:bis|until|till)\s+"
    r"(?:zum\s+|ende\s+|end\s+of\s+)?(" + _DATE_OR_MONTH + r")|"
    r"\bbis\s+(?:zum\s+|ende\s+)?(" + _DATE_OR_MONTH + r")\s+(?:\w+\s+){0,2}?befrist\w*", I)
# Nur mit "befristet", "Dauer" oder einem Vertrag im Satz: "2 Jahre Erfahrung" ist keine Laufzeit
TERM_LENGTH = re.compile(
    r"befrist\w*\s+(?:\w+\s+){0,3}?(?:auf|für)\s+(?:zunächst\s+|vorerst\s+|die\s+dauer\s+von\s+)?" + _NUM + r"\s+" + _UNIT + r"|"
    r"(?:auf|für)\s+(?:zunächst\s+|vorerst\s+|die\s+dauer\s+von\s+)?" + _NUM + r"\s+" + _UNIT + r"\s+(?:\w+\s+){0,2}?befrist\w*|"
    r"(?:fixed[- ]term|temporary|limited)\s+(?:contract\s+|position\s+|role\s+)?(?:of|for|to)\s+" + _NUM + r"\s+" + _UNIT + r"|"
    r"\b" + _NUM + r"[- ](year|month)\s+(?:fixed[- ]term\s+)?(?:contract|position|appointment)|"
    r"\bdauer\W{0,6}" + _NUM + r"\s+" + _UNIT, I)


def _day(raw: str, last: bool = False) -> str:
    """Datum als ISO-Text. Ein Monat mit Jahr ("Januar 2027") zählt als erster oder, mit last, letzter Tag des Monats."""
    from datetime import date, timedelta
    found = parse_date(raw)
    if found:
        return found.isoformat()
    m = _MONTH_YEAR.search(raw)
    if not m:
        return ""
    month, year = MONTHS[m.group(1).lower().rstrip(".")], int(m.group(2))
    if not last:
        return date(year, month, 1).isoformat()
    return (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).isoformat()


def start_date(text: str) -> str:
    """Beginn laut Anzeige: ISO-Datum, "sofort" (ab sofort, zum nächstmöglichen Zeitpunkt) oder leer.
    Gilt die erste Angabe im Text, die Titelzeile kommt also vor dem Anzeigentext."""
    text = text or ""
    found = []
    soon = SOON.search(text)
    if soon:
        found.append((soon.start(), "sofort"))
    for m in START_DATE.finditer(text):
        before, after = text[max(0, m.start() - 30):m.start()], text[m.end():m.end() + 30]
        # "zum 31.12.2027 befristet" nennt das Ende, "per 01.08.2027 befristet bis 31.07.2028" den Beginn
        if NOT_START.search(before) or re.match(r"\W*(?:\w+\W+)?befrist\w*\b(?!\s+(?:bis|auf|für|until|for)\b)", after, I):
            continue
        day = _day(m.group(1))
        if day:
            found.append((m.start(), day))
            break
    return min(found)[1] if found else ""


def fixed_term(text: str) -> tuple[str, int]:
    """Befristung laut Anzeige: (bis-Datum als ISO-Text oder "", Dauer in Monaten oder 0)."""
    text = text or ""
    until = ""
    m = TERM_UNTIL.search(text)
    if m:
        until = _day(m.group(1) or m.group(2), last=True)
    months = 0
    m = TERM_LENGTH.search(text)
    if m:
        number, unit = [g for g in m.groups() if g][:2]
        n = int(number) if number.isdigit() else _NUM_WORDS.get(number.lower(), 0)
        months = n * 12 if unit.lower().startswith(("jahr", "year")) else n
    return until, months


def deadline_from_date_text(date_text: str) -> str:
    """Frist aus dem Datumsfeld der Quelle ("Frist 2027-01-06", "Frist 06.01.2027"). Ohne Jahr: leer."""
    if not date_text.lower().startswith("frist"):
        return ""
    found = parse_date(date_text)
    return found.isoformat() if found else ""


# ---------- Wochenstunden ----------

_HOURS_NUM = r"(\d{1,2}(?:[.,]\d{1,2})?)"
WEEKLY_HOURS = re.compile(
    rf"{_HOURS_NUM}\s*(?:(?:-|–|bis)\s*{_HOURS_NUM}\s*)?(?:std\.?|stunden|h|hours|hrs)\s*"
    rf"(?:/|pro|per|je|in\s+der|a|im|each)\s*(?:woche|week|wk)\b|"
    rf"{_HOURS_NUM}\s*(?:wochenstunden|stunden\s*/\s*woche|hours\s+per\s+week|hours\s*/\s*week|h\s*/\s*woche)", I)


def weekly_hours(text: str) -> float | None:
    """Wochenstunden aus der Anzeige ("39h/ Woche", "20 Stunden pro Woche", "30-35 hours per week"), sonst None.
    Bei einer Spanne zählt der höhere Wert."""
    for m in WEEKLY_HOURS.finditer(text or ""):
        values = [float(v.replace(",", ".")) for v in m.groups() if v]
        hours = max(values) if values else 0
        if 4 <= hours <= 48:
            return hours
    return None


# ---------- Arbeitsform ----------
WORK_FORMS = [
    ("Homeoffice", re.compile(r"home[- ]?office|mobile[sn]?\s+arbeiten|mobile\s+arbeit|mobilarbeit|telearbeit|remote|hybrid\w*|"
                              r"work(ing)?\s+from\s+home|von\s+zu\s?hause\s+(aus\s+)?(arbeiten|unterrichten)|ortsunabhängig\w*|"
                              r"t[ée]l[ée]travail\w*|teletrabajo|teletrabalho|trabalho\s+remoto|smart\s+working|lavoro\s+da\s+remoto|"
                              r"thuiswerk\w*|praca\s+zdalna", I)),
    ("Gleitzeit", re.compile(r"gleitzeit\w*|flexible\w*\s+arbeitszeit\w*|flexible\s+zeiteinteilung|vertrauensarbeitszeit|"
                             r"arbeitszeit\w*\s+flexibel|flexi?time|flexible\s+(working\s+)?hours|flexible\s+schedule|"
                             r"horaires?\s+flexibles?|horario\s+flexible|orario\s+flessibile|flexibele\s+werktijden", I)),
    # Vertrag: Dauer und Art der Beschäftigung
    ("unbefristet", re.compile(r"unbefristet\w*|entfristung|permanent\s+(position|contract|role|post)|open[- ]ended|indefinite\s+contract|\bCDI\b|"
                               # Eckdaten englischer Anzeigen: "Contract type: Permanent", "Full-time, Permanent"
                               r"(?:contract|job|position|role|employment|appointment)(?:\s+(?:types?|status))?\W{0,8}"
                               r"(?:full[- ]time\W{1,4})?permanent\b|full[- ]time\W{1,4}permanent\b|permanent\W{1,4}full[- ]time|"
                               r"statut\s+d.emploi\W{0,8}permanent|contrato\s+indefinido|tempo\s+indeterminato|"
                               r"(?:por\s+)?tempo\s+indeterminado|onbepaalde\s+tijd|czas\s+nieokreślony", I)),
    ("befristet", re.compile(r"(?<!un)befristet\w*|befristung|fixed[- ]term|temporary\s+(position|contract|role|post)|"
                             r"elternzeitvertretung|mutterschutzvertretung|maternity\s+cover|\bCDD\b|zunächst\s+für\s+\w+\s+(jahre?|monate)|"
                             r"(?:contract|job|position|role|employment|worker\s+subtype)(?:\s+(?:types?|status))?\W{0,8}"
                             r"(?:(?:full|part)[- ]time\W{1,4})?(?:term/)?temporary\b|(?:full|part)[- ]time\W{1,4}temporary\b|"
                             r"\btemporary\s*\(\s*\d+\s*(?:months?|years?)\s*\)|\b\d+[- ]months?\s+(?:fixed[- ]term\s+)?contract\b|"
                             r"contrato\s+temporal|tempo\s+determinato|bepaalde\s+tijd|tijdelijk\s+contract|czas\s+określony", I)),
    # Angestellt mit Arbeitsvertrag, als Gegenstück zu Honorar. Sagt nichts über die Dauer (bis 12/2026 "Festanstellung").
    ("Anstellung", re.compile(r"festanstellung|fest\s?angestellt\w*|feste\s+anstellung|festangestellte\w*|sozialversicherungspflichtig\w*|"
                                  r"anstellungsverhältnis|arbeitsvertrag|\bTV-?L\b|\bTVöD\b|entgeltgruppe|salaried|employee\s+benefits|"
                                  r"employment\s+contract", I)),
    # "Selbstständig" allein beschreibt meist die Arbeitsweise ("Sie arbeiten selbstständig"), nur als Vertragsform zählt es
    ("Honorar", re.compile(r"honorar\w*|freiberuf\w*|freelanc\w*|freie[rn]?\s+mitarbeit\w*|auf\s+rechnung|"
                           r"auf\s+selbst(?:st)?ändige[rn]?\s+basis|als\s+selbst(?:st)?ändige[rn]?\b(?!\s+(?:und|team|arbeits))|"
                           r"selbst(?:st)?ändige[rn]?\s+(?:lehrkr|dozent|trainer|kursleit|übersetzer)\w*|"
                           r"self[- ]employed|independent\s+contractor|werkvertrag|lehrauftrag\w*|[àa]\s+la\s+pige|pigiste|"
                           r"auto-?entrepreneur|partita\s+iva|\bzzp\b", I)),
    # Angestellt bei einer Zeitarbeitsfirma, eingesetzt beim Kunden. Solche Anzeigen nennen oft auch "Festanstellung".
    ("Zeitarbeit", re.compile(r"arbeitnehmerüberlassung|zeitarbeit\w*|leiharbeit\w*|personalüberlassung", I)),
]
NO_WORK_FORM = re.compile(r"\b(kein|keine|nicht|ohne|no|not|leider|pas|sans|sin|sem|geen|bez)\b", I)
# Größe des Trägers, keine Vertragsform: "sowie weiteren über 2.500 Freiberufler*innen" (Euro-Schulen, 12/2026)
PEOPLE_COUNT = re.compile(r"\b(?:über|mehr\s+als|rund|ca\.|circa|etwa|knapp|insgesamt|more\s+than|over)\s+"
                          r"\d{1,3}(?:[.,]\d{3})*\s*$", I)
# Englische Angaben zur Anstellung, deren Verneinung oft am Satzanfang steht: "No minimum working hours, continuous
# assignments, or employee benefits are guaranteed" (Anbieter von KI-Sprachaufgaben, 12/2026)
ENGLISH_EMPLOYMENT = re.compile(r"salaried|employee\s+benefits|employment\s+contract", I)
ENGLISH_NEGATION = re.compile(r"\b(no|not|without|neither|nor|never)\b", I)
# baito nennt in den Eckdaten "Remote" als Feldname, gefolgt vom Wert "Vor Ort", "Hybrid" oder "Remote" (12/2026)
ON_SITE_VALUE = re.compile(r"\W{0,3}vor\s+ort\b", I)


SENTENCE_ENDS = (". ", "! ", "? ", "\n")


def _sentence_start(text: str, pos: int) -> int:
    return max(text.rfind(end, 0, pos) for end in SENTENCE_ENDS) + 1


def _near(text: str, m: re.Match, width: int = 25) -> str:
    """Bis zu width Zeichen um den Treffer, nicht über das Satzende hinaus."""
    start = max(m.start() - width, _sentence_start(text, m.start()))
    ends = [i for e in SENTENCE_ENDS if (i := text.find(e, m.end(), m.end() + width)) >= 0]
    return text[start:min(ends) if ends else m.end() + width]


def _not_meant(name: str, text: str, m: re.Match) -> bool:
    """Treffer, die keine Vertragsform der Stelle nennen."""
    if NO_WORK_FORM.search(_near(text, m)):
        return True
    if name == "Honorar" and PEOPLE_COUNT.search(text[max(0, m.start() - 40):m.start()]):
        return True
    if name == "Homeoffice" and m.group(0).lower() == "remote" and ON_SITE_VALUE.match(text, m.end()):
        return True
    return (name == "Anstellung" and ENGLISH_EMPLOYMENT.fullmatch(m.group(0)) is not None
            and ENGLISH_NEGATION.search(text[_sentence_start(text, m.start()):m.start()]) is not None)
CONTRACT_DURATION = ("unbefristet", "befristet")
RENAMED = {"Festanstellung": "Anstellung"}  # alte Namen im Merkzettel und in Handlisten


def current_names(names: list[str]) -> list[str]:
    """Arbeitsformen unter ihren heutigen Namen, ohne Doppelte."""
    return list(dict.fromkeys(RENAMED.get(n, n) for n in names))


def merge_work(primary: list[str], secondary: list[str]) -> list[str]:
    """Arbeitsformen aus zwei Quellen zusammenführen, etwa den Feldern der Arbeitsagentur (primary) und dem
    Anzeigentext (secondary). Nennt primary eine Vertragsdauer, gilt nur diese."""
    fixed = any(w in CONTRACT_DURATION for w in primary)
    merged = list(primary)
    for w in secondary:
        if w not in merged and not (fixed and w in CONTRACT_DURATION):
            merged.append(w)
    return merged


FORUM_HEADER = re.compile(r"stellenangebote\s+und\s+honorartätigkeiten", re.I)


def work_forms(text: str) -> list[str]:
    """Arbeitsform und Vertrag laut Anzeige. "Kein Homeoffice möglich" zählt nicht."""
    # Seitenkopf des Forums Deutsch als Fremdsprache ("Stellenangebote und Honorartätigkeiten") ist keine Vertragsform
    text = FORUM_HEADER.sub(" ", text or "")
    found = []
    for name, pattern in WORK_FORMS:
        for m in pattern.finditer(text or ""):
            if not _not_meant(name, text, m):
                found.append(name)
                break
    return found
