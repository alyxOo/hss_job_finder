"""Geisteswissenschaften und Germanistik, Linguistik-Teilbereiche, Abschlüsse ohne festes Fach."""
from __future__ import annotations

import re

from ..model import Job
from .base import I

# Germanistik: Sprach- und Literaturwissenschaft des Deutschen, auch German Studies im Ausland
GER_STRONG = [
    re.compile(r"germanist\w*|deutsche\w*\s+philologie|deutsche\w*\s+sprache\s+und\s+literatur|"
               r"(neuere|ältere|neueste)\w*\s+deutsche\w*\s+literatur\w*|deutsche\w*\s+literaturwissenschaft|"
               r"mediävist\w*|deutschdidaktik|didaktik\s+der\s+deutschen|german(ic)?\s+studies|germanic\s+(languages|philology)|"
               r"(lecturer|lectureship|professor\w*|professorship|instructor|chair)\s+(in|of)\s+german\b|"
               r"department\s+of\s+german|german\s+(literature|linguistics|philology)", I),
]

# Teilbereiche der Linguistik. Werden für Linguistik- und Germanistikstellen erkannt und im Bericht wählbar.
SUBFIELDS = {
    "phonetics": re.compile(r"phonetik|phonetic|lautlehre|sprechwissenschaft|laborphonolog", I),
    "phonology": re.compile(r"phonolog", I),
    "syntax": re.compile(r"\bsyntax|syntakti|syntacti|morphosyntax|grammatiktheorie|generative\s+grammar|generative\s+grammatik", I),
    "semantics": re.compile(r"\bsemanti(k|cs)\b|formale\w*\s+semantik|formal\s+semantics|lexikalische\w*\s+semantik", I),
    "pragmatics": re.compile(r"\bpragmati(k|cs)\b|gesprächsanalyse|diskursanalyse|conversation\s+analysis|discourse\s+analysis|"
                            r"(un)?höflichkeitsforschung|politeness", I),
    "typology": re.compile(r"typolog|sprachvergleich|language\s+documentation|sprachdokumentation|areal\s+linguistics", I),
}
SUBFIELD_NAMES = {"phonetics": "Phonetik", "phonology": "Phonologie", "syntax": "Syntax", "semantics": "Semantik",
                     "pragmatics": "Pragmatik", "typology": "Typologie"}


def subfields_of(text: str) -> list[str]:
    return [name for name, pattern in SUBFIELDS.items() if pattern.search(text or "")]


# Stellen, die nur irgendeinen Hochschulabschluss verlangen, und Quereinstieg für Akademiker
CAREER_CHANGE = re.compile(r"quereinst\w*|seiteneinst\w*|career\s+changer|direkteinst\w*|\btrainee\w*|traineeprogramm\w*|"
                          r"berufseinsteiger\w*|einstiegsprogramm\w*|(hochschul)?absolvent\w*|graduate\s+(programme|program|scheme|trainee)|"
                          r"young\s+professional|nachwuchsprogramm\w*|volontariat|volontär\w*", I)
ACADEMIC = re.compile(r"hochschul|universität|studium|studien|akadem|bachelor|master|absolvent|graduate|degree|"
                        r"lehrkraft|lehrer|referent|wissenschaft|trainee|volontariat|redakt|kultur|bildung|projekt", I)
# Abschluss ohne vorgegebenes Fach: "abgeschlossenes Hochschulstudium" ohne "in X", "beliebiger Fachrichtung" usw.
ANY_DEGREE = re.compile(
    r"(beliebige[rn]?|jeglicher|egal\s+welche[rs]?|gleich\s+welche[rs]?|unabhängig\s+von\s+der|aller|verschiedener)\s+"
    r"(fach)?(richtung|studienrichtung|disziplin|fach)|"
    r"abgeschlossene[sn]?\s+(hochschul|fachhochschul|universitäts|bachelor)?-?\s*studium(?!\s+(in|im|der|des|mit|einer|eines|als|aus|von|zur|zum)\b)|"
    r"hochschulabschluss(?!\s+(in|im|der|des|mit|als|einer|eines|von|zur|zum)\b)|"
    r"\bbachelor\s+of\s+arts\b|\bbachelorabschluss\b(?!\s+(in|im|der|des|mit|als)\b)|"
    r"degree\s+(in|of)\s+any\s+(subject|discipline|field)|any\s+(bachelor'?s\s+)?degree|"
    r"quereinsteiger\w*\s+(mit|aus)\s+(einem\s+)?(hochschul|studium|akadem)", I)

# Stellen für Geisteswissenschaftlerinnen allgemein (Verlag, Redaktion, Kultur, Wissenschaftsbetrieb)
HUM_STRONG = [
    re.compile(r"geisteswissenschaft|(?<!technische )(?<!technischer )redakteur\w*|(?<!technische )redaktion\w*|\b(?:buch|kinderbuch|schulbuch|fach|musik|zeitungs|zeitschriften)?verlag(?!er)\w*|verlags\w*|\blektor(at|in|en|innen)?\b|"
               r"korrektor\w*|korrektorat|übersetzer\w*|übersetzung\w*|translator|dolmetsch\w*|kulturmanag\w*|"
               r"kulturvermittl\w*|museum\w*|museen|kurator\w*|curator|archivar\w*|bibliothek\w*|librarian|"
               r"wissenschaftskommunikation|wissenschaftsmanag\w*|(?<!aus)bildungsreferent\w*|germanist\w*|romanist\w*|"
               r"anglist\w*|philolog\w*|literaturwissenschaft\w*|kulturwissenschaft\w*|(?<!technical )\beditor(ial)?\b|"
               r"copy\s?editor|proofread\w*|content\s+(writer|editor)|"
               r"volontariat|volontär\w*|kunstvermittl\w*|provenienz\w*|kulturarbeit|museolog\w*|digital\s+humanities|"
               # Museumsausstellungen, nicht die Ausstellung eines Möbel- oder Fliesenhauses
               r"\bausstellungen\b|ausstellungs(?:kurat|projekt|koordinat|management|referent|organisation|gestaltung)\w*", I),
]

# Linguistik: Fachbegriffe, die allein eine Linguistik-Stelle anzeigen
LING_STRONG = [
    re.compile(r"linguisti(k|cs?)\b|linguist(in|en|innen)?\b|linguistisch|ling[uü]ist(?:e|a|as|i|ique|ica|ico)s?\b|"
               r"lingüístic[ao]s?\b|linguistique|linguïst\w*|taalwetenschap\w*|"
               # Abteilungen des MPI für Psycholinguistik in Nijmegen
               r"psychology\s+of\s+language|multimodal\s+language|language\s+(?:evolution|comprehension|cognition)\b", I),
    re.compile(r"sprachwissenschaft|sprachwissenschaftlich|germanistische\w*\s+(linguistik|sprachwissenschaft)|"
               r"abteilung\s+(?:grammatik|lexik|pragmatik)\b", I),  # Leibniz-Institut für Deutsche Sprache
    re.compile(r"\b(phonetik|phonetics|phonolog\w*|"
               r"soziolinguist\w*|sociolinguist\w*|psycholinguist\w*|neurolinguist\w*|korpuslinguist\w*|"
               r"corpus linguist\w*|dialektolog\w*|lexikograf\w*|lexikograph\w*|lexicograph\w*|"
               r"language documentation|sprachdokumentation|sprachtypolog\w*|"
               r"historische sprachwissenschaft|sprachwandel|varietätenlinguist\w*|textlinguist\w*|gesprächsforschung|"
               r"forensische linguistik|forensic linguist\w*)\b", I),
    re.compile(r"phonetiker\w*|sprechererkenn\w*|autorenerkenn\w*|sprach-\s+und\s+audioanalys\w*|"
               # Recherche 18.12.2026: Stellen in Kriminaltechnik und Asylverfahren (Sprachanalyse zur Herkunft)
               r"sprechervergleich\w*|forensic\s+(?:speech|phonetic\w*|speaker)|phonetician|"
               r"speaker\s+(?:identification|recognition|comparison)|authorship\s+(?:analy\w*|attribution)|"
               r"sprachanalyti\w*|herkunftsbestimmung|\blado\b|"
               # Niederlande (NFI, IND): forensische taalkunde, (vergelijkend) spraakonderzoek, sprekervergelijking, taalanalyse
               r"forensisch\w*\s+taalkund\w*|taalkundige|spraakonderzoek|sprekervergelijk\w*|sprekerherkenn\w*|"
               r"taalanalis\w*|taalanalyse|forensic\s+speech", I),
]
# Titel, die auch mit geisteswissenschaftlichem Umfeld (Museum, Verlag, Kulturbetrieb) fachfremd sind
HUM_OFFTOPIC = re.compile(r"vertrieb\w*|verkauf\w*|\bsales\b|gebäude\w*|hausmeister|pforte\w*|aufsichtsdienst|fahrer|"
                          r"besucherdienst|besucherservice|museumshelf\w*|museumsaufsicht|aufsichtskr\w*|kassenkr\w*|"
                          r"\bim\s+service\b|marketing\s+manager|\bcrm\b|healthcare|community\s+manag\w*|requisit\w*|"
                          r"ornitholog\w*|zoologisch\w*|botanisch\w*|volljurist\w*|wahlstation|seniorenbeauftrag\w*|caritas|buchhalt\w*|controlling|steuer\w*|"
                          r"software\w*|geschäftsführ\w*|kaufmänn\w*|tagesmutter|tagesvater|kinderbetreu\w*|submit\s+cv\w*|recruitment|"
                          r"übersetz\w*|translat\w*|dolmetsch\w*|interpret(er|ing)\w*|proofread\w*|ausstellungsbau|messebau|"
                          # Durchsicht 30.12.2026: Haus, Wache und Verwaltung im Museum, Rechtspraktika in der Schweiz, Soziale Arbeit
                          r"reinigung\w*|vorarbeiter\w*|sicherheitsmitarbeit\w*|aufsichtspersonal|facility|haustechnik\w*|juristisch\w*|"
                          r"sozialarbeit\w*|sozialpädagog\w*|büromanagement|pflegeschule|bibliotheksfachkraft|techniker\w*|kauf(?:frau|mann|leute)\w*|designer\w*|mediengestalt\w*|naturwissenschaft\w*|sozialrecht\w*|abrechnung\w*|payroll", I)
# Hochschulen nennen das Fach oft nur als Fakultät neben der Stelle: "Koordination der Forschungsgruppe ..." an der Fakultät für
# Geisteswissenschaften (Uni Hamburg, 28.12.2026)
HUM_FACULTY = re.compile(r"\b(?:fakultät|fachbereich|fb\s?\d+|faculty|department|institut|seminar)\b[^.;|]{0,40}?\b(?:geisteswissenschaft|sprach(?:en|wiss)|literatur|"
                         r"philolog|linguisti|germanisti|romanisti|anglisti|slavisti|slawisti|kulturwissenschaft|humanities|linguistics|languages)|"
                         r"\bphilologisch\S*\s+fakultät|\b(?:deutsches|romanisches|englisches|slavisches|philologisches)\s+seminar\b", I)
# Technik, Haus und Computerlinguistik an einer solchen Fakultät
FACULTY_OFFTOPIC = re.compile(r"comput(?:ational|er)|natural\s+language|\bnlp\b|assistenz\b|technik|technisch|labor|hausdienst|hausverwalt|\bit\b|\bit-|informatik|datenmanag|administrator|entwickler|azubi|ausbildung|studienfachberat", I)
# Die Anzeige verlangt ausdrücklich ein geisteswissenschaftliches Studium (Fach und Abschluss nah beieinander).
# Berufsbezeichnungen der Arbeitsagentur wie "Germanist/in" und Schulfächer wie "Fächer: Geschichte" reichen nicht.
HUM_SUBJECT = (r"(geisteswissenschaft\w*|kulturwissenschaft\w*|kunstgeschicht\w*|kunstwissenschaft\w*|"
                        r"geschichtswissenschaft\w*|\bgeschichte\b|historiker\w*|philolog\w*|literaturwissenschaft\w*|"
                        r"sprachwissenschaft\w*|germanist\w*|romanist\w*|anglist\w*|slawist\w*|archäolog\w*|museolog\w*|"
                        r"musikwissenschaft\w*|theaterwissenschaft\w*|medienwissenschaft\w*|religionswissenschaft\w*|"
                        r"philosophie|ethnolog\w*|humanities)")
_DEGREE_WORD = r"(studium|studiengang|studienabschluss|abschluss|hochschul\w*|universitäts\w*|degree|master\w*|magister|diplom\w*|bachelor\w*)"
HUM_DEGREE = re.compile(rf"{_DEGREE_WORD}\W{{1,4}}(?:\S+\s+){{0,8}}?\W{{0,3}}{HUM_SUBJECT}|{HUM_SUBJECT}\W{{1,4}}(?:\S+\s+){{0,3}}?\W{{0,3}}{_DEGREE_WORD}"
                        r"|geisteswissenschaftlich\w*", I)
# Reine Geisteswissenschafts-Stellen bleiben nur, wenn die Anzeige allgemein ein geisteswissenschaftliches
# Studium verlangt oder Linguistik, Germanistik oder DaF unter den Fächern nennt. Eine Anzeige, die nur
# Kunstgeschichte, Archäologie, Bibliothekswesen o. Ä. verlangt, fällt heraus, ebenso eine ohne Fachangabe.
_HUM_ANY = (r"(geisteswissenschaftlich\w*|geistes-\s*(,|und|oder|bzw\.?|/)\s*[\w\s,-]{0,40}?wissenschaft\w*|"
            r"geisteswissenschaft(en)?|humanities|liberal\s+arts|arts\s+and\s+humanities)")
_RELATED = re.compile(r"(verwandt|vergleichbar|ähnlich|benachbart|affin|related|similar|equivalent|relevant)\w*\W+(?:\w+\W+){0,2}$", I)
_SUBJECT_FITS = (r"(linguisti\w*|linguist\w*|sprachwissenschaft\w*|germanist\w*|deutsche\s+philologie|"
                 r"deutsch\s+als\s+(fremd|zweit)sprache|\bdaf\b|\bdaz\b|german\s+studies|"
                 r"angewandte\s+sprachwissenschaft|sprach-\s*(und|oder)\s*literaturwissenschaft\w*)")
HUM_GENERAL = re.compile(rf"{_DEGREE_WORD}\W{{1,4}}(?:\S+\s+){{0,10}}?\W{{0,3}}{_HUM_ANY}|{_HUM_ANY}\W{{1,4}}(?:\S+\s+){{0,4}}?\W{{0,3}}{_DEGREE_WORD}", I)
HUM_FITS = re.compile(rf"{_DEGREE_WORD}\W{{1,4}}(?:\S+\s+){{0,14}}?\W{{0,3}}{_SUBJECT_FITS}|{_SUBJECT_FITS}\W{{1,4}}(?:\S+\s+){{0,4}}?\W{{0,3}}{_DEGREE_WORD}", I)


def humanities_qualification(text: str) -> str:
    """'fits': Anzeige nennt Linguistik, Germanistik oder DaF als Studienfach.
    'general': Anzeige verlangt allgemein ein geisteswissenschaftliches Studium ohne bestimmtes Fach.
    '': weder noch (bestimmtes anderes Fach oder keine Angabe)."""
    if HUM_FITS.search(text):
        return "fits"
    for m in HUM_GENERAL.finditer(text):
        word = re.search(_HUM_ANY, m.group(0), I)
        before = text[max(0, m.start() + word.start() - 40):m.start() + word.start()]
        if not _RELATED.search(before):
            return "general"
    return ""


def humanities_only(posting: Job) -> bool:
    return bool(posting.areas) and set(posting.areas) - {"degree"} == {"humanities"}
