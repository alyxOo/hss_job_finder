"""Gemeinsame Bausteine der Filter: Hinweise, Ehrenamt, Seitenkacheln ohne Stelle, die Liste der Bereiche."""
from __future__ import annotations

import re

I = re.IGNORECASE

# Ehrenamt und Freiwilligendienste sind keine Stellen (Entscheidung vom 16.12.2026). Bezahlte Stellen, die Ehrenamtliche
# oder Freiwilligendienste koordinieren, betreuen oder leiten, bleiben.
VOLUNTEER = re.compile(r"\behrenamtlich\w*|\bim\s+ehrenamt\b|\(ehrenamt\w*\)|\bvolunteer(s|ing)?\b|\bunpaid\b|b[ée]n[ée]vole|"
                       r"εθελοντ\w*|voluntari[oa]\b|\b\w*vrijwillig\w*|"
                       r"\b(bfd|fsj|föj)\b|bundesfreiwillig(?:e\b|endienst)|freiwillige[sn]?\s+(soziales|kulturelles|ökologisches)\s+jahr", I)
VOLUNTEER_STAFF = re.compile(r"koordin\w*|referent\w*|leitung|leiter\w*|manag\w*|betreu\w*|beauftragte?\w*|"
                             r"co[oö]rdinat\w*|officer", I)


# "Dozent:innen und Ehrenamtliche für Sprachförderung auf Honorarbasis": ein Teil der Stellen ist bezahlt
PAID_AS_WELL = re.compile(r"honorarbasis|honorarkr", I)


def volunteer_position(title: str) -> bool:
    """Ehrenamtliche Tätigkeit oder Freiwilligendienst statt einer Stelle."""
    return bool(VOLUNTEER.search(title)) and not VOLUNTEER_STAFF.search(title) and not PAID_AS_WELL.search(title)


# Dauerhafte Hinweis-Kacheln auf Goethe-Seiten, keine Stellen
NOT_A_JOB = re.compile(
    r"^(lehrkräfteausbildung.*|grünes diplom.*|deutsch lehren lernen.*|karriere|stellenangebote|"
    r"praktikum|einstieg am goethe[- ]institut.*|qualifizierung für lehrkräfte.*|"
    r"digitale (deutschlehrer|lehrkräfte)ausbildung.*|lehrkräfte|unterrichten sie deutsch mit uns.*|"
    r"jetzt bewerben|mehr|weitere informationen|zur stellenausschreibung|"
    r"(deutsch)?kurse?|prüfungen?|deutsch (lernen|unterrichten)|sprachkurse?( und prüfungen)?|"
    r"fortbildungen?( für (deutsch)?lehrkräfte)?|lehrkräfte(fortbildung|qualifizierung).*|"
    r"materialien.*|unterrichtsmaterial.*|angebote für lehrkräfte|aktuelle stellen(angebote|ausschreibungen)?|"
    r"stellenausschreibungen?|offene stellen|praktika( und freiwilligendienste)?|"
    r"freiwilligendienste?|arbeiten (am|beim) goethe[- ]institut|stellenangebote insgesamt|linguistik|germanistik|geisteswissenschaften|ausschreibung hochladen|"
    r"(jobs (&|und) )?stellen(angebote|anzeigen) für \w+( \(\d+\))?|jobs (&|und) stellenangebote.*|bildergalerie.*|"
    r"stellen(angebote|ausschreibungen)\s*\([^)]*\))$",
    I,
)

# Angebote für Lehrkräfte statt Stellen: Goethe-Institut USA ("Kalender für Deutschlehrkräfte") und Athen ("Anmeldung für Lehrkräfte").
# Auch Angebote von Lehrkräften ("Deutschlehrer für Ihre Mitarbeiter", Hueber-Jobbörse)
TEACHER_SERVICE = re.compile(r"^\W*(?:(?:veranstaltungs)?kalender\b|anmeldung\s+(?:für|von)\s+(?:deutsch)?lehrkräfte)|"
                             r"^\W*(?!.*\bgesucht\b)(?:deutsch|daf|daz)-?\s?lehrer(?:in)?\s+für\s+ihre\s+mitarbeit|"
                             r"^\W*(?!.*\bgesucht\b)erfahrene[rn]?\s+(?:deutsch|daf|daz)-?\s?(?:lehrer|dozent)(?:in)?\b.*\bspezialisiert\s+auf\b", I)

# Seitenbeobachter liefern jeden Link einer Seite. Ein Titel muss dort nach
# Stelle oder Ausschreibung klingen, sonst wäre jedes Menü "Deutschkurse" ein Treffer.
JOB_WORD = re.compile(
    r"\([mwfd]/[mwfd]/[mwfd]\)|\([mwfd]/[mwfd]\)|\b[mwfd]\s?/\s?[mwfd]\s?/\s?[dx]\b|lehrkr|lehrer|lehrperson|dozent|stelle|ausschreibung|"
    r"gesucht|\bsucht\b|\bsuchen\b|praktik|assistenz|assistent|lektor|redakt(?:eur|or)|sachbearbeit|honorar|mitarbeit|koordinat|"
    r"referent|beauftragt|teacher|teaching|assistant|position|vacanc|\bjobs?\b|trainer|tutor|volont[aä]r|stipendi|"
    # Frankreich, Belgien, Niederlande
    r"lecteur|lectrice|vacataire|enseignant|professeur|formateur|formatrice|\bdocent|\bleraar|medewerker|"
    r"kursleit|hilfskr(?:aft|äft)|werkstud|trainee|bibliothekar|archivar|kurator(?!i)|akademische\w*\s+r[aä]t|daf-unterricht|nachwuchs|grünes\s+diplom|prüfend|prüfer|bewertend|wissenschaftlich|research|lecturer|professor|professur|"
    r"\bphd\b|ph\.d|doktorand|promotion|postdoc|studentship|fellow|internship|linguist|annotat|transcri",
    I,
)

HINTS = [
    ("Einstieg möglich", re.compile(
        # Nur Wörter, die Einsteiger ausdrücklich ansprechen. "Assistenz", "Praktikum" und "Hospitation" sagen das nicht.
        r"nachwuchs(lehr)?kr\w+|nachwuchsprogramm\w*|berufseinsteiger\w*|berufsanfänger\w*|berufseinstieg\b|"
        r"ohne\s+(unterrichts|berufs)?erfahrung|keine\s+(unterrichts|berufs)?erfahrung\s+(nötig|notwendig|erforderlich)|"
        r"\btrainee\b|volontariat|lehrkräfteausbildung|ausbildung\s+zur\s+lehrkraft|ausbildung\w*\s+grünes\s+diplom|"
        r"quereinsteiger\w*|quereinstieg\w*|(berufs|unterrichts)erfahrung\w*\s+(müssen\s+sie\s+)?(nicht|kein)|"
        r"erste\s+unterrichtserfahrungen?\s+(sind|ist)\s+von\s+vorteil|recent\s+graduates|entry[- ]level|"
        r"no\s+(prior\s+|previous\s+)?(teaching\s+)?experience\s+(is\s+)?(required|necessary|needed)", I)),
    ("Daueranzeige", re.compile(r"^Daueranzeige:")),
    ("Linguistik genannt", re.compile(r"linguistik|sprachwissenschaft", I)),
    ("Erfahrung verlangt", re.compile(
        r"mehrjährig|umfangreiche\s+(unterrichts)?erfahrung|langjährig|berufserfahren|"
        r"nachgewiesene\s+(umfangreiche\s+)?(unterrichts|lehr)", I)),
    ("Prüfung", re.compile(r"prüf(ung|er|ende)|examiner|moderator\b|assessor", I)),
    ("Honorar", re.compile(r"honorar|freiberuf|freelance|selbständig|selbstständig", I)),
    ("BAMF-Zulassung?", re.compile(r"(?i:bamf|integrationskurs|berufssprachkurs)|\bBSK\b|\bIK\b")),
    ("Master/Promotion", re.compile(r"\bmaster\b|promotion|promoviert|staatsexamen", I)),
    ("Stipendium", re.compile(r"stipendi", I)),
    # International Baccalaureate "Language A", "First Language": Deutsch als Muttersprache, nicht DaF
    ("Deutsch als Erstsprache", re.compile(r"\blanguage\s+a\b|first\s+language|erstsprache|muttersprachliche\w*\s+(deutsch)?unterricht|german\s+for\s+native", I)),
    ("Quereinstieg", re.compile(r"quereinst\w*|seiteneinst\w*|career\s+changer|direkteinst\w*", I)),
    ("Studium beliebiger Fachrichtung", re.compile(
        r"(beliebige[rn]?|jeglicher|egal\s+welche[rs]?|gleich\s+welche[rs]?|unabhängig\s+von\s+der)\s+(fach)?(richtung|studienrichtung|disziplin)|"
        r"degree\s+(in|of)\s+any\s+(subject|discipline|field)|any\s+(bachelor'?s\s+)?degree", I)),
    ("Lehrerausbildung (UK)", re.compile(r"trainee\s+teacher|\bscitt\b|teacher\s+training\s+(programme|course)|pgce\s+(course|programme)", I)),
]


# Länder mit Working-Holiday- oder Youth-Mobility-Abkommen mit Deutschland (Auswärtiges Amt, Stand 12/2026)
WORKING_HOLIDAY = re.compile(
    r"\b(andorra|argentin\w*|austral\w*|brasil\w*|brazil|chile|hong\s?kong|israel|japan|tokyo|tokio|osaka|"
    r"süd-?korea|south\s+korea|korea|seoul|neuseeland|new\s+zealand|auckland|wellington|taiwan|taipe[hi]|"
    r"uruguay|montevideo|kanada|canada|toronto|vancouver|montr[eé]al|sydney|melbourne|brisbane|perth|"
    r"buenos\s+aires|santiago|são\s+paulo|sao\s+paulo|rio\s+de\s+janeiro|tel\s+aviv)\b", I)


# Höchstalter für das Visum. Kanada (Youth Mobility) 35, sonst meist 30. Die Länder legen die Regeln selbst fest.
WHV_CANADA = re.compile(r"\b(kanada|canada|toronto|vancouver|montr[eé]al)\b", I)


# Geschlechterformen im Titel: "Referent:in", "Koordinator/-in", "Mitarbeiter(in)", auf Französisch "Chargé(e)", "Concepteur(trice)"
GENDER_IN = re.compile(r"(?<=[^\W\d_])(?:[:*_·•]|/-?)(?=in(?:nen)?\b)|(?<=[^\W\d_])\((in(?:nen)?)\)", I)
GENDER_FRENCH = re.compile(r"(?<=[^\W\d_])(?:[.·•/-]|\()(?:e|fe|ne|trice|rice|ice|euse|ère)\)?(?=[\s,;)/]|$)", I)


def plain_title(title: str) -> str:
    """Titel ohne die Zeichen der Geschlechterformen. "Referent:in Bildung" liest sich dann wie "Referentin Bildung"."""
    return GENDER_FRENCH.sub("", GENDER_IN.sub(lambda m: m[1] or "", title))


def _hits(pattern: list[re.Pattern], text: str) -> int:
    return sum(1 for m in pattern if m.search(text))


LANGUAGE_COURSE = re.compile(r"\blanguage\s+(winter|summer|spring|autumn|fall)\s+school|(summer|winter|intensive)\s+language\s+(institutes?|program\w*|course\w*)|"
                             r"language\s+institutes?\b|institute\s+for\s+languages|\blearn\s+\w+\s+through|\b(sasli|seassi|wisli)\b|"
                             r"sprachkurs\w*|sommersprachkurs\w*", I)
LINGUISTICS_EVENT = re.compile(r"linguisti\w*|sprachwissenschaft\w*|phonet\w*|phonolog\w*|syntax|semanti\w*|pragmati\w*|typolog\w*|corpus|corpora|"
                               r"psycholing\w*|language\s+(documentation|variet\w*|acquisition|change|contact)", I)
AREAS = ("daf", "linguistics", "forensic", "computational_linguistics", "german_studies", "humanities", "techwriting", "annotation", "marketing",
         "editorial", "language_services", "education", "degree",
         "summer_schools",
         # Fachgebiet Kulturgeographie (18.12.2026), Muster in geography.py
         "geo_urban", "geo_mobility", "geo_data", "geo_climate", "geo_migration", "geo_development", "geo_tourism",
         "geography", "geo_degree")
AREA_NAMES = {"daf": "DaF/DaZ", "linguistics": "Linguistik", "forensic": "Forensische Linguistik", "computational_linguistics": "Computerlinguistik",
                 "german_studies": "Germanistik", "humanities": "Geisteswissenschaften", "summer_schools": "Summer Schools",
                 "techwriting": "Technische Redaktion", "annotation": "KI-Annotation",
                 "marketing": "Marketing & Kommunikation", "editorial": "Redaktion & Lektorat",
                 "language_services": "Sprachdienste & UX-Writing", "education": "Bildung & Hochschule",
                 "degree": "Hochschulabschluss/Quereinstieg",
                 "geo_urban": "Stadt- & Regionalentwicklung", "geo_mobility": "Mobilität & Verkehr",
                 "geo_data": "Geodaten & GIS", "geo_climate": "Klima & Nachhaltigkeit",
                 "geo_migration": "Migration & Integration", "geo_development": "Entwicklungszusammenarbeit",
                 "geo_tourism": "Tourismus & Standortmarketing", "geography": "Geographie & Raumforschung",
                 "geo_degree": "Gesellschaft, Kultur & Politik"}

# Fachgebiete: Die Seite zeigt immer eines davon, umschaltbar über einen Knopf. "ling" sind alle Bereiche bis
# 12/2026 (DaF, Linguistik und was Absolventen damit machen), "geo" die Kulturgeographie.
FIELDS = {"ling": "Linguistik & DaF/DaZ", "geo": "Kulturgeographie"}
GEO_FIELD_AREAS = ("geo_urban", "geo_mobility", "geo_data", "geo_climate", "geo_migration", "geo_development", "geo_tourism",
                   "geography", "geo_degree")


def field_of(area: str) -> str:
    """Fachgebiet eines Bereichs: "geo" für die Kulturgeographie, sonst "ling"."""
    return "geo" if area in GEO_FIELD_AREAS else "ling"
