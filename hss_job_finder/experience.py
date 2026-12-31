"""Welche Berufserfahrung eine Anzeige verlangt.

experience_found(text) liefert ein Schlagwort und die Textstelle dazu:

  "3 Jahre Erfahrung"       die genannte Zahl, bei "drei bis fünf Jahre" die kleinere
  "keine Erfahrung nötig"   ausdrücklich, auch bei Quereinstieg
  "mehrjährige Erfahrung"   mehrjährig, langjährig, umfangreich
  "erste Erfahrung"
  "Berufserfahrung"         verlangt, aber ohne Dauer ("einschlägige Berufserfahrung", "proven experience")
  "Unterrichtserfahrung"
  "Erfahrung im Arbeitsgebiet"   "Erfahrung in der Erstellung von Konzepten", auch aus einem Praktikum

Gewünschte Erfahrung zählt nicht, ebenso wenig die des Unternehmens und eine, die ein Studium ersetzt ("Studium oder mehrjährige
Berufserfahrung"). Deutsch, Englisch, Französisch, Spanisch, Italienisch, Niederländisch und Portugiesisch.
"""
from __future__ import annotations

import re

from .clauses import STUDY, I, demanded, instead, parts, proof, wished

NUMBER_WORDS = {"ein": 1, "eine": 1, "einem": 1, "einer": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "zehn": 10,
                "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "un": 1, "deux": 2, "trois": 3, "cinq": 5, "dos": 2, "tres": 3, "cinco": 5,
                "due": 2, "tre": 3, "cinque": 5, "twee": 2, "drie": 3, "vijf": 5}
_NUMBER = r"\d{1,2}|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True))
_YEARS = (rf"(?<![\w.,])(?P<n>{_NUMBER})\s*(?:\+|plus\b|(?:-|–|/|bis|to|or|oder|à|a|o|y|e|tot|ou)\s*(?:{_NUMBER})\b)?\s*\+?[\s-]*"
          r"(?:jahre?n?\b|jährige\w*|years?\b['’]?|yrs?\b|ans?\b|années?\b|años?\b|anni\b|anno\b|jaar\b|anos?\b)")
_WORK = r"(?:\b\w*(?<!lebens)(?<!auslands)erfahrung\w*|\b\w*praxis\b|\b(?:unterrichts|lehr|berufs)tätigkeit\b|\b(?:praktische|berufliche)\w?\s+tätigkeit\b|\bexperience\b|\bexpérience\w*|\bexperiencia\w*|\besperienz\w*|\b\w*ervaring\b|\bexperiência\w*)"
YEARS_FIRST = re.compile(rf"{_YEARS},?\s*(?:[\w'’/().-]+\s+){{0,6}}?(?:d['’])?{_WORK}", I)
YEARS_AFTER = re.compile(rf"{_WORK}\W+(?:[\w'’/.-]+\W+){{0,5}}?{_YEARS}(?!\s+(?:alt|old|befrist|garanti|warrant|contract|fixed|temporary|term\b))", I)
# Fragenliste bei Indeed: "Digital marketing: 2 years (Required)", "Lehrer: 1 Jahr (Erforderlich)"
YEARS_LISTED = re.compile(r":\s*(?P<n>\d{1,2})\s*\+?\s*(?:years?|jahre?|ans?|años?|ann[io]|jaar|anos?)\s*\((?:required|erforderlich|requise?|obligatorio|obbligatorio|vereist|obrigatório)\)", I)
# "Berufserfahrung:" über dieser Liste ist nur ihre Überschrift
LABEL = re.compile(r"^[\s*_#]*(?:(?:berufs|unterrichts)?erfahrung(?:en)?|(?:work\s+)?experience|expérience|experiencia|esperienza|(?:werk)?ervaring|experiência)[\s*_]*:[\s*_]*$", I | re.M)
YEARS_AS = re.compile(rf"\b(?:min(?:imum|\.)?(?:\s+of)?|at\s+least|mind(?:estens|\.))\s*{_YEARS}\s+(?:as|als)\s+(?:an?\s+|eine?\s+)?\w", I)  # "Min. 3 years as German Teacher"
MAX_YEARS_ASKED = 10

NONE_NEEDED = re.compile(
    r"erfahrung\w*\s+(?:ist\s+|sind\s+|müssen\s+sie\s+)?(?:dafür\s+|hier\s+)?(?:nicht|keine?)\s+(?:(?:unbedingt|zwingend|zwangsläufig)\s+)?"
    r"(?:erforderlich|nötig|notwendig|(?:voraus|bedingung|verlangt|gefordert|benötigt|gebraucht|pflicht|muss|haben|mitbringen|vorweisen)\w*)|"
    r"keine\s+(unterrichts|berufs)?erfahrung\s+(nötig|notwendig|erforderlich)|ohne\s+(unterrichts|berufs)?erfahrung|"
    r"\bno\s+(?:[\w-]+\s+){0,4}?experience\s+(?:(?:in|with|of|as)\s+(?:[\w-]+\s+){1,7}?)?(?:is\s+)?(?:required|necessary|needed)|\bwithout\s+(?:any\s+)?(?:prior\s+|previous\s+)?experience|\banche\s+senza\s+esperienza|\bnon\s+(?:serv(?:e|ono)|occorr(?:e|ono)|è\s+(?:richiesta|necessaria))\s+(?:\w+\s+){0,2}esperienza|\bmême\s+sans\s+expérience|"
    r"\bberufs(?:einsteiger|anfänger)\W?\w*\s+(?:sind\s+)?(?:(?:auch|ebenfalls|ebenso|herzlich|gerne|ausdrücklich)\s+){0,4}willkommen|"
    r"\bsin\s+experiencia\b|\bgeen\s+ervaring\s+(?:nodig|vereist)|quereinst", I)
# Ein Quereinstieg, der Erfahrung voraussetzt oder nicht die Bewerbenden meint ("Beratung von Studienanfängern und Quereinsteigern")
CHANGER_WITH_EXPERIENCE = re.compile(r"^[^\s,;]*\s+(?:(?:und|oder|/)\s+quereinst\S*\s+)?mit\s+(?:[\w-]+\s+){0,3}?\w*(?:erfahrung|praxis)", I)
CHANGER_NOT_MEANT = re.compile(r"\bnicht\s+an\s+(?:\w+\s+){0,2}$|\b(?:beratung|betreuung|begleitung|studien(?:interessiert|anfänger)\w*)\b[^.]{0,90}$|\bweg\s*\(\s*im\s+$", I)
MANY_YEARS = re.compile(
    rf"\b(?:mehrjährig|langjährig|umfangreich|umfassend|tiefgreifend)\w*\s+(?:[\w(),/-]+\s+){{0,5}}?{_WORK}|\bmehrere\s+jahre\s+(?:[\w-]+\s+){{0,4}}?{_WORK}|"
    r"\b(?:dein|ihr)\w{0,2}\s+langjährig\w*\s+(?:know-how|expertise)|\bals\s+berufserfahrene\w*|"
    r"\b(?:several|many|multiple)\s+years\b(?=[^.]{0,40}experience)|\b(?:extensive|significant|substantial)\s+(?:[\w-]+\s+){0,3}?experience\b|"
    r"(?<!première\s)\bexpérience\w*\s+(?:\w+\s+){0,2}?(?:confirmée|significative|solide)|\bexperiencia\s+(?:\w+\s+){0,2}?(?:sólida|consolidada)|"
    r"\besperienza\s+(?:\w+\s+){0,2}?(?:pluriennale|consolidata)|\b(?:ruime|jarenlange)\s+(?:\w+\s+){0,2}?ervaring", I)
FIRST_STEPS = re.compile(rf"\berste\w*\s+(?:[\w-]+\s+){{0,4}}?{_WORK}|\bsome\s+(?:\w+\s+){{0,2}}?experience\b|\bpremière\s+expérience|\bprima\s+esperienza|\bprimera\s+experiencia|\beerste\s+(?:\w+\s+)?\w*ervaring|"
                         rf"\bpraxiserfahrung\s+durch\s+praktik", I)
AT_WORK = re.compile(
    rf"\bberufs(?:erfahrung|praxis)\w*|\bberufs-\s*(?:und|oder|bzw\.?|/)\s*\w*(?:erfahrung|praxis)\w*|\b(?:einschlägig|fundiert|ausgewiesen|nachgewiesen|nachweisbar|nachweislich|profund|solide)\w*\s+(?:[\w,-]+\s+){{0,3}}?{_WORK}|"
    r"\b(?:proven|solid|demonstrated|demonstrable|professional|relevant|previous|prior|hands-on)\s+(?:[\w-]+\s+){0,3}?experience\b(?!\s+(?:a|an)\s+(?:plus|asset|advantage))|"
    r"\berfahrung\s+als\s+(?=\w)|\bwork(?:ing)?\s+experience\s+(?:in|as|with)\b|\bexperience\s+(?:working\s+)?as\s+an?\b|\bexpérience\s+professionnelle|\besperienza\s+(?:\w+\s+){0,2}?(?:pregressa|comprovata|maturata)|\bexperiencia\s+(?:previa|laboral|profesional|demostrable|comprobable)|\brelevante\s+werkervaring|\baantoonbare\s+ervaring", I)
TEACHING = re.compile(r"unterrichtserfahrung|lehrerfahrung|\btrain(?:ings|er)erfahrung|\b(?:lehrgangs|kurs)leit\w*erfahrung|teaching\s+experience|experience\s+(?:in\s+|of\s+)?teaching|erfahrung\w*\s+(?:im|in\s+der)\s+(?:unterrichten|unterricht|sprachvermittlung)|expérience\s+(?:\w+\s+){0,3}enseignement|"
                      r"experiencia\s+(?:\w+\s+){0,3}(?:docente|enseñanza)|esperienza\s+(?:\w+[\s'’]+){0,3}insegnamento", I)

# "Erfahrung in der Sprachförderung", nicht "Erfahrungen in die Weiterentwicklung einbringen" und nicht "Erfahrung mit MS Office"
IN_THE_FIELD = re.compile(r"(?:^|\b(?:hast|hat|haben|bringst|bringen|besitzt|(?:verfügst|verfügen)\s+über|sowie|und|(?<!oder )bereits)\s+)(?:bereits\s+)?(?:(?:redaktion|journalist|pädagog)\w+\s+|praktische\s+|relevante\s+|gute\s+|umfassende\s+|nachweisbare\s+|konkrete\s+)?"
                          r"erfahrung(?:en)?\s+(?:im(?!\s+umgang)|beim?|auf\s+dem\s+gebiet|in(?!\s+(?:die|den|das|unsere?n?)\b))\s|(?:^|\b(?:have|with|and)\s+)(?:hands-on\s+|practical\s+|strong\s+)?experience\s+(?:working\s+)?in\s", I)

# "Als Unternehmen mit über 20 Jahren Erfahrung" beschreibt die Firma, nicht die Anforderung
ABOUT_THE_COMPANY = re.compile(r"\b(?:ist|sind|als)\s+(?:[\w.-]+\s+){0,6}?\w*(?:träger|schule|institut|anbieter|verein|verlag|dienstleister|akademie|unternehmen|agentur)\w*\s+(?:[\w-]+\s+){0,3}mit\s*$|"
                               r"\bteam\b[^.]{0,110}\bmit\s*$|"
                               r"\b(?:wir|unser\w*|unternehmen\w*|firma|agentur|seit|blick\w*|profitier\w*|our|company|since|nous|notre|nos|depuis|nuestr\w*|desde|nostr\w*|azienda|leader|onze|ons)\b[^.]{0,80}$|"
                               r"\bwe\b[^.]{0,60}$|\b(?:mit|with|avec|con|von|of|than|als)\s+(?:über|mehr\s+als|rund|fast|over|more\s+than|plus\s+de|más\s+de|oltre|meer\s+dan)\s*$|\bmore\s+than\s*$", I)
SEARCHING = re.compile(r"such(?:en|t|st)\b|erwarten|wünschen|setzen\s+(?:wir\s+)?voraus|look(?:ing)?\s+for|seek|require|expect|recherch|cerchiamo|buscamos|requerimos|zoeken|vragen|you\s+(?:have|bring)", I)
# Erfahrung, die man dort sammelt oder nach der sich das Gehalt richtet
OFFERED = re.compile(r"\bsamm(?:eln|elst|le)\b|\bmöcht(?:en|est)\b|\bweiter(?:zu)?geben\b|\bvous\s+(?:vivrez|allez|pourrez|serez)\b|\bexpérience\s+professionnelle\s+unique|\bgewinn(?:en|st)\b|\bgain\w*|\bacquire|\bopportunity\b|\bchance\b|\bmöglichkeit|\bje\s+nach\b|\babhängig\b|\bricht\w+\s+sich\b|\bentsprechend\s+(?:ihrer|deiner|der)|\bgehalt\b|\bvergütung|\bbezahlung|\bbezahlt|\bentgelt|\beingruppier|"
                     r"\b(?:einstufung|eingruppierung)\b|\bvielfalt\s+(?:in|an|von|unserer)\b|\banerkennung\s+(?:\w+\s+){0,2}\w*erfahrung|"
                     r"\büberzahlung|\bsalary\b|\bcompensation\b|\bdepend\w*|\bcommensurate|\bbased\s+on\s+(?:your\s+)?experience|\blernst?\b|\blearn\b|\bbuild\s+your\b|\byou\s+will\b|\byou['’]ll\b|\bprofitier\w*|"
                     r"\bsalaire|\brémunération|\bselon\s+(?:profil|expérience)|\bsegún\b|\ba\s+seconda\b|\bafhankelijk", I)
OTHER_WAY = re.compile(rf"{STUDY.pattern}|\bbac\s?\+|\bformation\b|\blaurea\w*|\blicenciatura\b|\btitulación\b|\b\w*opleiding\b|\bausbildung\b|\bvolontariat\b|\b\w*qualifi[kc]ation\b|\b(?:fort|weiter)bildung\w*\s+(?:im\s+|in\s+)?(?:da[fz]|deutsch|sprach)|\bdiploma\b|\bstudi(?:um|erende)\b", I)


WITH_A_DEGREE = re.compile(r"(?:studium|abschluss|degree)\b[^.;]*\s(?:mit|und|sowie|with|and)\s+(?:[\w-]+\s+){0,2}$", I)


# "Studium oder eine vergleichbare Qualifikation mit Berufserfahrung": Die Erfahrung gehört zum anderen Weg
WITH_THE_OTHER_WAY = re.compile(r"\b(?:oder|bzw\.?|beziehungsweise|alternativ|or)\s+(?:[\w-]+\s+){0,3}?(?:\w*(?:qualifi[kc]ation|ausbildung|training)|(?:quer|seiten)einst\w*)\b[^.;,]*\s(?:mit|with)\s+(?!und\b|and\b)(?:[\w-]+\s+){0,3}$", I)
# "Sie haben bereits Erfahrungen in ... sammeln können" ist verlangt, "die Chance, Erfahrungen zu sammeln" angeboten
# "no prior experience", "ob du bereits Unterrichtserfahrung hast", "How many years", Angaben für den Lebenslauf und der Weg ohne passendes Studium
NEGATED = re.compile(r"\b(?:no|without|keine?n?|ohne)\s+(?:\w+\s+){0,2}$|\bob\s+(?:du|sie|ihr)\s+(?:\w+\s+){0,3}$|\bhow\s+(?:$|(?:many|much|long)\b[^.]*$)|\b(?:cv|curriculum\s+vitae|résumé|lebenslauf)\b[^.]*$|"
                     r"\bohne\s+(?:[\w-]+\s+){0,3}\w*studium\b[^.]*$|\bbei\s+(?:einem\s+)?nicht\s[^.]*$", I)
ALREADY = re.compile(r"\bbereits\b.*\bsammeln\s+können\b", I)


ABBREVIATION = re.compile(r"(?<=\bbzw)\.|(?<=\bz)\.|(?<=\bB)\.|(?<=\bu)\.|(?<=\ba)\.|(?<=\bggf)\.|(?<=\binkl)\.")


def _asked(part: str, m: re.Match) -> bool:
    before = ABBREVIATION.sub("", part[:m.start()])
    if ABOUT_THE_COMPANY.search(before) and not SEARCHING.search(before) or NEGATED.search(before):
        return False
    if wished(part, m.start(), m.end()) or (OFFERED.search(part) and not ALREADY.search(part)):
        return False
    # "Studium mit relevanter Berufserfahrung, alternativ eine Ausbildung": Wer studiert hat, braucht die Erfahrung dazu
    if WITH_THE_OTHER_WAY.search(before):
        return False
    return bool(WITH_A_DEGREE.search(before)) or not instead(part, m.start(), m.end(), OTHER_WAY)


AT_MOST = re.compile(r"\b(?:maxima\w*|maximum|max\.?|höchstens|up\s+to|bis\s+zu|jusqu['’]à|hasta|weniger\s+als|less\s+than)\s*$", I)


def _years(part: str) -> tuple[int, re.Match] | None:
    for pattern in (YEARS_FIRST, YEARS_AFTER, YEARS_LISTED, YEARS_AS):
        for m in pattern.finditer(part):
            raw = m.group("n").lower()
            years = int(raw) if raw.isdigit() else NUMBER_WORDS.get(raw, 0)
            if 0 < years <= MAX_YEARS_ASKED and not AT_MOST.search(part[:m.start("n")]) and _asked(part, m):
                return years, m
    return None


def _none_needed(text: str) -> re.Match | None:
    for m in NONE_NEEDED.finditer(text):
        changer = m.group(0).lower() == "quereinst"
        if not changer or not (CHANGER_WITH_EXPERIENCE.search(text[m.end():m.end() + 120]) or CHANGER_NOT_MEANT.search(text[max(0, m.start() - 120):m.start()])):
            return m
    return None


def experience_found(text: str) -> tuple[str, str]:
    """Schlagwort und Textstelle der verlangten Erfahrung, ("", "") ohne Angabe."""
    sentences = parts(LABEL.sub("", demanded(text)))
    for part in sentences:
        if hit := _years(part):
            return f"{hit[0]} Jahr{'e' if hit[0] > 1 else ''} Erfahrung", proof(part, hit[1].start(), hit[1].end())
    if m := _none_needed(text or ""):
        return "keine Erfahrung nötig", re.sub(r"\s+", " ", text[max(0, m.start() - 60):m.end() + 60]).strip()
    for name, pattern in (("mehrjährige Erfahrung", MANY_YEARS), ("erste Erfahrung", FIRST_STEPS), ("Berufserfahrung", AT_WORK), ("Unterrichtserfahrung", TEACHING),
                          ("Erfahrung im Arbeitsgebiet", IN_THE_FIELD)):
        for part in sentences:
            for m in pattern.finditer(part):
                if _asked(part, m):
                    return name, proof(part, m.start(), m.end())
    return "", ""


def experience(text: str) -> str:
    return experience_found(text)[0]


IN_THE_TITLE = re.compile(r"\b(?:berufs)?erfahrene?[rn]?\b|\bexperienced\b", I)


def title_asks(title: str) -> bool:
    """"Erfahrene Verwaltungskraft" verlangt Erfahrung, auch wenn der Text sie nicht noch einmal nennt."""
    return bool(IN_THE_TITLE.search(title or ""))
