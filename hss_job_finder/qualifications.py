"""Nachweise, die eine Anzeige über das Studium hinaus verlangt.

asked(text, title) liefert Schlagwort -> Textstelle. Die Seite rechnet damit (js/05b-fit.js): Fehlt eine Ausbildung oder ein Schein, steht die
Stelle unter "Passt eher nicht", fehlt etwas, das sich nachholen lässt, höchstens unter "Passt teilweise".

  Berufsausbildung, Volontariat                                auch mit dem Zusatz "oder Vergleichbares"
  pädagogische Ausbildung                                      für Kitas und Jugendhilfe
  Zulassung Berufssprachkurse, Zulassung Alphabetisierung      Zusatzqualifikationen für Kurse des BAMF
  Prüferlizenz, Verwaltungslaufbahn, Ausbildereignung (AEVO), Sachkundeprüfung § 34a, DBS-Zertifikat, Führungserfahrung
  Grafikprogramme, Anzeigenprogramme                           sichere Kenntnisse, keine Grundkenntnisse

Anlass (30.12.2026): Viele gut bewertete Stellen verlangten etwas, das ein Bachelor in Linguistik nicht enthält.
"""
from __future__ import annotations

import re

from .clauses import STUDY, I, demanded, instead, open_to_similar, parts, proof, wished, wishes
from .filters.degrees import LING_NEAR, LING_OWN

SIMILAR = " oder Vergleichbares"

# ---------- Ausbildungen ----------
# "Kaufmännische Ausbildung", "Berufsausbildung als ...", "abgeschlossene Ausbildung in Marketing". Eine Ausbildung ohne Angabe des Gebiets
# erfüllt auch ein Studium.
TRADES = r"(?:kaufmännische|technische|handwerkliche|gewerbliche|it-nahe|pflegerische|medizinische|grafische|gestalterische|verwaltungs(?:bezogene|nahe|technische))\w?"
TRAINING = re.compile(
    # dazwischen nur Eigenschaftswörter, nicht "Technische Kommunikation oder vergleichbare Ausbildung"
    rf"\b{TRADES}(?:\s*,|\s+oder|\s+und|\s*/)?\s+(?:(?-i:[a-zäöüß])[\w-]*,?\s+){{0,3}}?(?:berufs)?ausbildung\b|"
    r"\b(?:abgeschlossene|absolvierte|fundierte|solide|anerkannte)\w?\s+(?:[\w-]+,?\s+){0,4}?(?:berufs|fach)?ausbildung\s+(?:als|zum|zur|zu[rm]\W|im|in|auf\s+dem\s+gebiet)\b|"
    r"\b(?:abgeschlossene\w?|erfolgreiche?|eine|mit|hast|haben|verfügen\s+über|mindestens)\s+(?:[\w-]+,?\s+){0,4}?berufsausbildung\b|^\W*berufsausbildung\b|\babgeschlossene\s+(?:\w+\s+)?(?:lehre|berufslehre)\b", I)
# "Ausbildung im Bereich Marketing" meint auch ein Studium
IN_A_SUBJECT = re.compile(r"(?<!berufs)(?<!fach)ausbildung\s+(?:im|in|auf\s+dem\s+gebiet)$", I)
WITHOUT_A_TRADE = re.compile(r"\bberufsausbildung(?:\s*\((?:ab|mind|von)[^()]{0,30}\))?\W*(?:$|sowie|und|oder|mit|,)", I)
NOT_A_TRADE = re.compile(rf"{LING_OWN.pattern}|{LING_NEAR.pattern}|pädagog|journalis|redaktion|lehramt|sprachen\b", I)
# Ausbildung als Angebot oder Thema
TRAINING_OFFERED = re.compile(r"\bwir\s+bieten|\bbei\s+uns\b|\bunsere?\w*\s+(?:\w+\s+){0,3}ausbildung|\babhängig\b|\bje\s+nach\b|\bbewerb\w+\s+um\b|\bausbildungsplatz|\bauszubildende|\bin\s+(?:der|die)\s+(?:berufs)?ausbildung\b|"
                              r"\bverbindet\b|\bvermittelt\b|\bthemen?\b|\binteress\w+\s+an\b|\bberät\w*|\bberatung\b|\bvermittlung\s+in\b|"
                              # "oder Sonstige Beschäftigte, die gleichwertige Fähigkeiten nachweisen. Hierunter fallen ...": ein anderer Weg
                              r"\bhierunter\s+fallen\b", I)

# "Du musst keine abgeschlossene Ausbildung haben", "Beispielsweise haben Sie eine kaufmännische Ausbildung"
NOT_YOURS = re.compile(r"\bkeine?\w?\s+(?:\w+\s+){0,2}$|^\W*(?:beispielsweise|zum\s+beispiel)\b", I)
OF_OTHERS = re.compile(r"\s+(?:unserer|der|von)\s+(?!fachrichtung)", I)  # "in der technischen Ausbildung unserer Service-Ingenieure"
AT_LEAST = re.compile(r"\bmindestens\s+eine\s+(?:[\w-]+,?\s+){0,3}[\w-]*ausbildung\b", I)  # Mit einem Studium hat man mehr
# "Quereinsteiger*innen sind bei uns auch herzlich willkommen": Dann geht es auch ohne die genannte Ausbildung
CHANGERS_WELCOME = re.compile(r"quereinst[^\s,;.]*\s+(?:\w+\s+){0,6}?(?:willkommen|möglich|geeignet)\b|\b(?:auch|gerne?)\s+(?:für\s+|als\s+|mit\s+)?quereinst", I)
STUDY_OR_STUDENTS = re.compile(rf"{STUDY.pattern}|\bstudierende\w?\b", I)  # "Studierende ... und/oder abgeschlossene Berufsausbildung"
JOURNALISM = re.compile(
    r"(?<![\w-])(?:[\w-]*volontariats?|\w*journalistenschule)\b|\b(?:journalistische|redaktionelle)\w?\s+(?:berufs)?ausbildung\b", I)
# "etwa durch Volontariat, Praktika oder freie Mitarbeit" nennt Beispiele für Erfahrung
AS_EXAMPLE = re.compile(r"(?:\betwa|z\.\s?b\.?|zum\s+beispiel|beispielsweise|\bdurch|\bauch|\baus|\bim\s+rahmen|\bwährend|\bnach\s+dem|\bdein\w*|\bihr\w*|\bunser\w*|\bdas|\bdes|\bdem|\bfür\s+(?:ein|unser)\w*|\bstation\w*\s+im)\s+(?:\w+,?\s+){0,3}$|\b(?:au|le|du|de)\s+$", I)
COMPLETED = re.compile(r"\babgeschlossene\w*\s+(?:\w+\s+){0,2}$", I)
NAMED_EXAMPLE = re.compile(r"\b(?:etwa|beispielsweise)\b|z\.\s?b\.?|zum\s+beispiel", I)
STILL_MISSING = re.compile(r"fehlt\s+(?:noch\s+)?(?:die|eine|ein|das)\s+(?:journalistische\w?\s+ausbildung|volontariat)", I)
IS_TRAINEESHIP = re.compile(r"volont|trainee|praktik|hospit|\bstage\b|\bakademie\b", I)
# "für einen Verlag gearbeitet oder eine journalistische Ausbildung absolviert": eine von mehreren Möglichkeiten
AFTER_OR = re.compile(r"\boder\s+(?:eine?n?\s+)?(?:\w+\s+)?$", I)

CHILDCARE = re.compile(
    r"\b(?:ausbildung|abschluss|qualifikation|anerkennung)\s+(?:als|zum|zur|zu[rm]\W{0,3}\w*)\s+(?:[\w:*/.-]+,?\s+){0,4}?(?:erzieher|kinderpfleger|kindheitspädagog|sozialpädagog(?!isch)|sozialarbeiter|heilpädagog(?!isch)|pädagogische\w*\s+fachkr)|"
    r"\b(?:abgeschlossene|fundierte|eine)\w?\s+(?:\w+\s+){0,2}?pädagogische\w?\s+(?:berufs)?ausbildung|\bpädagogische\s+fachkraft\s+(?:nach|gemäß|gem\b|im\s+sinne)|§\s*7\s+(?:abs\.?\s*\d\s+)?kitag|"
    r"\bstaatlich\s+anerkannte\w*(?:[:*/]\w+)?\s+(?:erzieher|sozial(?:pädagog(?!isch)|arbeiter)|kinderpfleger|heilpädagog(?!isch))", I)
ON_THE_WAY = re.compile(r"\bauf\s+dem\s+weg\b|prüfung\s+zu[mr]\b|\bvorbereit|\bunterricht\w*\s+(?:von|für)\b|\bthemen\b|\bwerdende\w?\b|\bzielgruppe", I)
# Ein Studium der Pädagogik ist keine Alternative, die ein sprachwissenschaftlicher Abschluss erfüllt
PEDAGOGY = re.compile(r"pädagog|erziehung|sozial|therap|kindheit", I)

# ---------- Kurse des BAMF ----------
PERMIT = r"(?:zulassung\w*|zugelassen(?!e\w?\s+(?:\w*träger|anbieter|schule))|zusatz-?quali\w*|\bzq\b|qualifizierung\w*)"
VOCATIONAL = r"(?:berufssprach\w*|\bbsk\b|\bdeuf[öo]v\w*)"
LITERACY = r"(?:alphabetisierung\w*|\balpha\b)"


def _permit(course: str) -> re.Pattern:
    return re.compile(rf"\b{PERMIT}[^.;]{{0,90}}?{course}|{course}[-\s]*{PERMIT}", I)


COURSES = {"Zulassung Berufssprachkurse": (_permit(VOCATIONAL), re.compile(VOCATIONAL, I)),
           "Zulassung Alphabetisierung": (_permit(LITERACY), re.compile(LITERACY, I))}
# "Integrationskurse und/oder Berufssprachkurse": Für die einen genügt die normale Zulassung
OTHER_COURSE = re.compile(r"integrationskurs\w*[^.;]{0,40}?(?:oder|/|,|bzw)", I)
COURSE_TITLE_OPEN = re.compile(r"integration|\bik\b|verwalt|sachbearb|koordin|manage|leitung|assist|\bund\s+(?:deutsch|sprach)", I)
# Wer die Zusatzqualifizierung gerade macht oder machen will, kann sich bewerben
IN_PROGRESS = re.compile(r"zulassungsprozess|befristete\w*\s+zulassung|auch\s+ohne\s+(?:\w+-)?zulassung|(?:mit\s+oder\s+ohne)\s+(?:\w+-)?zulassung", I)

# Als Anlage zur Bewerbung oder als Ziel einer Fortbildung ist ein Nachweis nicht verlangt
ONLY_AN_ENCLOSURE = re.compile(r"\berwerb\b|\blebenslauf\b|\banschreiben\b|\banhäng\w*|\bbewerbungsunterlagen\b", I)
EXAMINER = re.compile(r"\bprüf(?:er|end)\w*[- ]?(?:lizenz|berechtigung|zertifikat|qualifizierung|schulung)\w*|\blizenzierte\w*\s+prüfer|\bexaminer\s+licen", I)
EXAMINER_TITLE = re.compile(r"\b(?:ösd|öif|telc|dtz|testdaf|goethe)\W{0,3}prüfer", I)

# ---------- einzelne Scheine ----------
CERTIFICATES: list[tuple[str, re.Pattern, re.Pattern]] = [
    ("Verwaltungslaufbahn", re.compile(
        r"\blaufbahnbefähigung|\bbefähigung\s+für\s+(?:die|den|das)\s+(?:\w+\s+){0,4}?(?:laufbahn|\w*verwaltungsdienst)|\blaufbahnrechtliche\w*\s+voraussetzung|\b(?:verwaltungs|angestellten|beschäftigten)lehrg[aä]ng\w*|"
        r"\bverwaltungsfachwirt", I), re.compile(r"\bsofern\b|\bfalls\b|\bwenn\b|\bbei\s+(?:vorliegen|erfüllung)|\bmöglich\b|\bübernahme\b", I)),
    ("Ausbildereignung (AEVO)", re.compile(r"\baevo\b|\bausbildereignung\w*|\bausbilderschein", I), re.compile(r"nachlass|\berwerb|vorbereitung|weiterentwicklung|\bangebot", I)),
    ("Sachkundeprüfung § 34a", re.compile(r"\bsachkundeprüfung\w*|\bunterrichtung\s+nach\s+§\s*34\s?a", I), re.compile(r"vorbereit\w*|\bbereitest\b|\bkurse?\b|\bunterricht(?!ung)", I)),
    ("DBS-Zertifikat", re.compile(r"\benhanced\s+dbs\b|\bdbs\s+(?:check|certificate|clearance)", I), re.compile(r"\bwe\s+(?:will\s+)?(?:pay|arrange|cover|provide)", I)),
    ("Führungserfahrung", re.compile(
        r"\b(?:führungs|leitungs|personalführungs)erfahrung\w*|\berfahrung\w*\s+in\s+der\s+(?:personal|mitarbeiter|team)?(?:führung|leitung)\s+(?:von\s+|eines\s+|\w+er\s+)?(?:\w+\s+)?(?:team|mitarbeit|personal)|"
        r"\b(?:experience|track\s+record)\s+(?:in\s+|of\s+)?(?:managing|leading)\s+(?:and\s+\w+\s+)?(?:an?\s+)?(?:(?!projects?\b|across\b|with\b)[\w-]+\s+){0,3}?teams?\b", I), re.compile(r"\berste\w?\s+(?:\w+\s+)?(?:führungs|leitungs)|vermitt|\bseminar", I)),
]

# "Für Beamte: laufbahnrechtliche Voraussetzungen, für Tarifbeschäftigte: ein Studium" und "Studium oder Berufsausbildung und Verwaltungslehrgang"
OWN_WAY_FOR_EMPLOYEES = re.compile(r"\btarif(?:lich\w*\s+)?beschäftig", I)
DEGREE_OR = re.compile(rf"(?:{STUDY.pattern}).*\boder\b", I)

# ---------- Programme ----------
SURE_HAND = re.compile(r"kenntnis|erfahr|sicher|umgang|beherrsch|routin|versiert|anwend|\bfit\b|proficien|experience|skill|knowledge|expert|\bknow\b|maîtris|connaissance|expérience|dominio|manejo|"
                       r"conoscen|padronanza|kennis|ervaring|vaardig", I)
BASICS = re.compile(r"grundkenntnis|grundlagen|grundlegend|grundwissen|\berste\w?\b|\bbasic\b|\bbasis|\bbases\b|erlernen|lernbereit|einarbeit|\bnotions\b|interesse|affin|\binterest|vermittelt|\blern(?:st|en)\b|\blearn|\bbuild\s|\bacrobat\b", I)
PROGRAMS = {
    "Grafikprogramme": re.compile(r"\badobe\b(?!\s+(?:analytics|experience|campaign|target|commerce))|photoshop|\bindesign|illustrator\b|creative\s?(?:cloud|suite)|\bpremiere(?:\s+pro)?\b(?=[^.]{0,40}(?:pro|cut|adobe|schnitt|edit))|"
                                  r"after\s?effects|lightroom|final\s?cut|davinci|\bfigma\b|\bcapcut\b|grafik-?programm|(?:bild|video)bearbeitung|videoschnitt|video\s+editing|graphic\s+design", I),
    "Anzeigenprogramme": re.compile(r"\bgoogle\s+ads\b|\bmeta\s+ads\b|\bfacebook\s+ads\b|\bads?\s+manager|\badwords\b|(?-i:\bSEA\b)|\bperformance[- ]marketing|\bpaid\s+(?:social|media|search|campaign)|\bgoogle\s+analytics\b|\bga4\b|"
                                    r"\bmedia\s?buying|\bmarketing[- ]automation", I),
}


# Sprachschulen nennen auf ihrer Stellenseite oft auch die Bürokraft, die sie suchen. Deren Nachweise gelten nicht für Lehrkräfte.
TEACHER = re.compile(r"lehrkr|lehrer|dozent|docent|kursleit|\btrainer|teacher|\btutor|unterricht|\blektor|prof+es+[oe]u?r|enseignant|formateur|insegnante", I)
NOT_FOR_TEACHERS = {"Berufsausbildung", "Berufsausbildung" + SIMILAR, "Grafikprogramme", "Anzeigenprogramme"}


def _trainings(part: str, title: str) -> list[tuple[str, re.Match, bool]]:
    """Ausbildungen in einem Satz: Schlagwort, Fundstelle und ob auch etwas Vergleichbares genügt."""
    found = []
    for m in TRAINING.finditer(part):
        rest = part[m.end():m.end() + 60]
        if NOT_YOURS.search(part[:m.start()]) or OF_OTHERS.match(rest):
            continue
        if (wished(part, m.start(), m.end()) or instead(part, m.start(), m.end(), STUDY_OR_STUDENTS) or TRAINING_OFFERED.search(part[:m.start()])
                or NOT_A_TRADE.search(re.split(r"[,(]| oder ", rest)[0]) or NOT_A_TRADE.search(m.group(0))):
            continue
        general = bool(WITHOUT_A_TRADE.search(m.group(0) + rest)) and not re.search(TRADES, m.group(0), I)
        subject = bool(IN_A_SUBJECT.search(m.group(0))) and not re.search(TRADES, m.group(0), I)
        # ab 25 Zeichen vor der angegebenen Stelle: auch "kaufmännische oder vergleichbare Ausbildung" in der Fundstelle selbst
        similar = open_to_similar(part, m.start() + 25) or bool(AT_LEAST.search(part[:m.end()]))
        found.append(("Berufsausbildung", m, general or subject or similar))
        break
    if not IS_TRAINEESHIP.search(title):
        for m in JOURNALISM.finditer(part):
            before = part[max(0, m.start() - 90):m.start()]
            example = AS_EXAMPLE.search(before) and (not COMPLETED.search(before) or NAMED_EXAMPLE.search(before))
            if example or wished(part, m.start(), m.end()) or instead(part, m.start(), m.end(), STUDY) or TRAINING_OFFERED.search(part[:m.start()]):
                continue
            found.append(("Volontariat", m, open_to_similar(part, m.end()) or bool(AFTER_OR.search(before))))
            break
    m = CHILDCARE.search(part)
    if m and not ON_THE_WAY.search(part) and not wished(part, m.start(), m.end()):
        study = STUDY.search(part)
        fits = study and (LING_OWN.search(part) or LING_NEAR.search(part) or not PEDAGOGY.search(part[study.start():study.end() + 70]))
        if not (fits and instead(part, m.start(), m.end(), STUDY)):
            found.append(("pädagogische Ausbildung", m, False))  # auch etwas Vergleichbares ist hier wieder pädagogisch
    return found


def _enclosure(part: str, m: re.Match) -> bool:
    return bool(ONLY_AN_ENCLOSURE.search(part, max(0, m.start() - 90), m.end() + 20))


def _courses(text: str, sentences: list[str], title: str) -> dict[str, str]:
    """Zulassungen für Berufssprachkurse und Alphabetisierungskurse, aus dem Text oder weil der Titel nur solche Kurse nennt."""
    found: dict[str, str] = {}
    if IN_PROGRESS.search(text):
        return found
    below_a_wish = parts(wishes(text))
    for name, (permit, course) in COURSES.items():
        only_wished = any(permit.search(part) for part in below_a_wish)
        for part in sentences:
            for m in permit.finditer(part):
                if _enclosure(part, m):
                    continue
                if wished(part, m.start(), m.end()):
                    only_wished = True
                elif not OTHER_COURSE.search(part[max(0, m.start() - 10):m.end()]):
                    found.setdefault(name, proof(part, m.start(), m.end()))
        if name not in found and not only_wished and course.search(title) and not COURSE_TITLE_OPEN.search(title):
            found[name] = title
    return found


def _programs(part: str) -> list[tuple[str, re.Match]]:
    return [(name, m) for name, tools in PROGRAMS.items() if (m := tools.search(part)) and SURE_HAND.search(part)
            and not BASICS.search(part) and not wished(part, m.start(), m.end())]


def asked(text: str, title: str = "", german_teaching: bool = False) -> dict[str, str]:
    """Schlagwort -> Textstelle für alles, was die Anzeige über das Studium hinaus verlangt. german_teaching: Stelle im Bereich DaF/DaZ."""
    found: dict[str, str] = {}
    similar: dict[str, str] = {}
    sentences = parts(demanded(text))
    traineeship_possible = bool(STILL_MISSING.search(text or ""))
    changers_welcome = bool(CHANGERS_WELCOME.search(text or ""))
    for part in sentences:
        for name, m, is_open in _trainings(part, title):
            (similar if is_open or name == "Volontariat" and traineeship_possible or name == "Berufsausbildung" and changers_welcome else found).setdefault(name, proof(part, m.start(), m.end()))
        for name, pattern, not_meant in CERTIFICATES:
            m = pattern.search(part)
            if not m or not_meant.search(part) or wished(part, m.start(), m.end()) or instead(part, m.start(), m.end(), STUDY):
                continue
            if name == "Verwaltungslaufbahn" and (OWN_WAY_FOR_EMPLOYEES.search(text) or DEGREE_OR.search(part[:m.start()])):
                continue
            (similar if open_to_similar(part, m.end()) and name.startswith("Ausbilder") else found).setdefault(name, proof(part, m.start(), m.end()))
        if (m := EXAMINER.search(part)) and not wished(part, m.start(), m.end()) and not _enclosure(part, m):
            found.setdefault("Prüferlizenz", proof(part, m.start(), m.end()))
        for name, m in _programs(part):
            found.setdefault(name, proof(part, m.start(), m.end()))
    found |= {name + SIMILAR: where for name, where in similar.items() if name not in found}
    found |= _courses(text or "", sentences, title)
    if EXAMINER_TITLE.search(title):
        found.setdefault("Prüferlizenz", title)
    if german_teaching and TEACHER.search(title):
        found = {name: where for name, where in found.items() if name not in NOT_FOR_TEACHERS}
    return found
