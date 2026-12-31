"""Sätze und Listenpunkte einer Anzeige: Wo beginnt und endet eine Anforderung, ist sie verlangt oder nur gewünscht, und nennt
derselbe Satz eine Alternative?

Eine Anforderung gilt nur für ihren Satz oder Listenpunkt (parts). Endet er mit "oder" oder beginnt der nächste mit "alternativ",
gehören beide zusammen. Wunschwörter gelten für ihren Satzteil ("Abitur, idealerweise ein Volontariat"), am Ende eines Satzes auch
für das, was davor steht ("Eine Ausbildung im Bereich X oder Y ist von Vorteil"). Geprüft an 2.000 Anzeigen vom 30.12.2026.
"""
from __future__ import annotations

import re

I = re.IGNORECASE

# Satzende, aber nicht der Punkt einer Abkürzung ("ggf. Nachweise über DaF-Qualifikationen")
SENTENCE_STOP = re.compile(r"(?<!\bggf)(?<!\bbzw)(?<!\bca)(?<!\bevtl)(?<!\binkl)(?<!\bmind)(?<!\bvgl)(?<!\busw)(?<!\bz\.b)(?<!\bu\.a)"
                           r"(?<!\bo\.ä)(?<!\bdr)(?<!\bprof)(?<!\bm\.a)(?<!\bb\.a)(?<!\bm\.sc)(?<!\bb\.sc)(?<!\bph\.d)(?<!\b[a-z])(?<!\b\d)"
                           r"(?<!\betc)(?<!\bsog)(?<!\bbspw)(?<!\binsb)(?<!\bdiv)(?<!\bnr)(?<!\babs)(?<!\bgem)(?<!\btel)(?<!\bstd)(?<!\bmax)(?<!\bmin)(?<!\beidg)(?<!\btechn)(?<!\bst)"
                           r"(?<!\bpäd)(?<!\bkaufm)(?<!\buniv)(?<!\bwiss)(?<!\bstaatl)(?<!\bentspr)(?<!\beinschl)(?<!\bii)[.](?=\s|$)|"
                           r"[;!?•\n](?=\s|$)", I)
SOFT = re.compile(r"von vorteil|wünschenswert|erwünscht|idealerweise|gerne gesehen|ein plus|vorteilhaft|nicht\s+(zwingend|unbedingt)|"
                  r"\bggf\.?|gegebenenfalls|falls\s+vorhanden|sofern\s+vorhanden|if\s+applicable|if\s+available|\boptional\b|"
                  r"kein(e)?\s+(muss|voraussetzung)|bereitschaft|zu\s+erwerben|nachzuholen|bevorzugt\s+mit\b|gerne\s+(?:auch\s+)?mit\b|desirable|preferred|preferably|an advantage|a plus|\bideally\b|"
                  r"not\s+(required|necessary|essential|mandatory|obligatory|needed)|willing(ness)? to|"
                  r"\bun\s+(?:plus|atout)\b|souhait(?:é|able)\w*|appréci(?:é|able)\w*|\bidéalement\b|de\s+préférence|"
                  r"\been\s+(?:pré|pluspunt|voordeel)\b|wenselijk|meriterande|önskvärt|auspicabil\w*|preferibil\w*|valorable|mile\s+widzian\w*", I)
# Weitere Wunschwörter. Sie stehen nicht in SOFT, weil sie dort auch die älteren Regeln (Master, Lehramt) abschwächen würden
WISH = re.compile(rf"{SOFT.pattern}|\bein\s+(?:\w+\s+)?plus\b|optimalerweise|bestenfalls|im\s+idealfall|am\s+besten|\bbevorzugt\b|\bmöglichst\b|nach\s+möglichkeit|vorzugsweise|\bgerne?\b|"
                  r"willkommen|hilfreich|förderlich|nice[\s-]to[\s-]have|\bbonus\b|wäre\w*\s+(?:schön|toll|super|gut|klasse)|rund(?:en|et)\s+(?:ihr|dein|das)\s+profil|"
                  r"nicht\s+(?:erforderlich|nötig|notwendig|voraussetzung)|\b(?:advantage|asset|appreciated|welcome|beneficial|helpful)\b|\bvantaggio\b|recommand[ée]\w*|serait|\bse\s+valorar[áa]|\bplus\s*$|\bmooi\s+meegenomen|gradit\w+|\bliefst\b|bij\s+voorkeur|\boptimal\s+mit\b|\bidealmente\b|\bpreferi\w+mente\b|\bpossibilmente\b", I)

BULLET = r"\n+|[•▪●✓✔;]|(?<!\w)·|·(?!\w)|¿\s|(?:^|\s)[*–-]\s+"  # "Étudiant·e" ist ein Wort
PART_END = re.compile(rf"{BULLET}|{SENTENCE_STOP.pattern}", I)
# "Berufsausbildung im pflegerischen Bereich oder" und darunter "ein Hochschulstudium", "alternativ eine Ausbildung", "(bevorzugt)"
GOES_ON = re.compile(r"(?:\boder|\bbzw|\bbeziehungsweise|\bor|\bou|/)\W*$", I)
# "Sie haben eine abgeschlossene" und in der nächsten Zeile "kaufmännische Ausbildung": Der Satz geht weiter
LINE_GOES_ON = re.compile(r"(?:,|\b(?:und|sowie|für|der|die|das|den|dem|des|mit|in|im|von|vom|zu|zur|zum|an|am|auf|als|eine?[rnms]?|abgeschlossene[srn]?|and|the|of|with|for|to|an?|de|des|la|le|en|et))$", I)
CONTINUES = re.compile(r"(?:und\s*/\s*oder|oder|or|ou|bzw|beziehungsweise|alternativ\w*)\b|\([^()]{3,30}\)\W*$", I)
MARKUP = re.compile(r"\\|\*{2,}|_{2,}|#{2,}|={3,}|-{3,}")
LOST_DASH = re.compile(r"(?<=\d)\?(?=\d)")  # "2?3 years" aus falsch umgewandelten Texten


IN_BRACKETS = re.compile(r"\([^()\n]{0,200}\)")


def _whole_brackets(text: str) -> str:
    """Ein Gedankenstrich in Klammern beginnt keinen Listenpunkt. Die Länge bleibt gleich."""
    return IN_BRACKETS.sub(lambda m: re.sub(r"\s([–-])\s", "\x01\\1\x01", m[0]), text)


def parts(text: str) -> list[str]:
    """Sätze und Listenpunkte, jeder in einer Zeile. Was ein "oder" verbindet, bleibt zusammen."""
    found: list[str] = []
    for piece in PART_END.split(_whole_brackets(LOST_DASH.sub("–", MARKUP.sub(" ", text or "")))):
        piece = re.sub(r"\s+", " ", (piece or "").replace("\x01", " ")).strip(" *=#:,–-+")
        if not piece:
            continue
        if found and (GOES_ON.search(found[-1]) or CONTINUES.match(piece) or piece[0].islower() and LINE_GOES_ON.search(found[-1])):
            found[-1] = f"{found[-1]} {piece}"
        else:
            found.append(piece)
    return found


# ---------- Abschnitte, die nichts verlangen: Wünsche und Angebote ----------
WISHES_BELOW = re.compile(
    r"wünschenswert|erwünscht|von\s+vorteil|vorteilhaft|pluspunkt|gerne\s+gesehen|\bnice[\s-]to[\s-]have|\bbonus\b|^\W*preferred\b|\bdesirables?\b|\bwäre\w?\s+(?:schön|toll|super|ideal|klasse)|"
    r"\(\s*(?:im\s+)?idealfall\w*\s*\)|\bfreuen\s+(?:wir\s+)?uns,?\s+wenn|\bbesonders\s+freuen|\bkein\s+muss\b|\bpunkte(?:n|st)?\b|\bun\s+plus\b|\bles\s+plus\b|\bmooi\s+meegenomen|"
    # "Das bringen Sie idealerweise mit" ist die Überschrift des Profils selbst, "darüber hinaus idealerweise" ein Zusatz
    r"(?=.*\b(?:zusätzlich|außerdem|darüber\s+hinaus|zudem|also|additionally)\b).*\b(?:idealerweise|bestenfalls|im\s+idealfall|ideally)\b", I)
DEMANDS_BELOW = re.compile(r"(?<!nicht\s)\bzwingend|\bkey\b|\bmust\b|\bessential|\banforderung|(?<!nicht\s)\bvorausgesetzt|\brequire(?:d|ments?)\s*(?:&|and)|;", I)
OFFERS_BELOW = re.compile(
    r"\b(?:was|das|es)\s+(?:dich|sie|euch)\b[^.!?]{0,90}\berwartet\b|\b(?:das\s+)?erwartet\s+(?:dich|sie|euch)\b|"
    r"\bwir\s+(?:dir\s+|ihnen\s+|euch\s+)?bieten\b|\bbieten\s+wir\b|\bunsere?\s+(?:angebot|leistungen|extras)\b|\bbenefits?\b|\bperks\b|\b(?:deine|ihre)\s+vorteile\b|\bwe\s+offer\b|\bwhat\s+you\W{0,2}(?:ll|will)?\s+get\b|"
    r"\bfreuen\s+sie\s+sich\s+auf\b|\bnous\s+(?:vous\s+)?offrons\b|\bnos\s+avantages\b|\boffriamo\b|\bofrecemos\b|\b(?:wij|we)\s+bieden\b", I)
# Manche Anzeige hängt das Profil ohne eigene Überschrift an die Angebote: "Unser Angebot: • Teamevents • Sie verfügen über ein Studium"
A_DEMAND = re.compile(r"\W*(?:(?:sie|du|ihr)\s+(?:verfüg|ha(?:st|ben|bt)\b(?!\s+(?:die|eine)\s+(?:möglichkeit|chance|gelegenheit))|bring|konnte|besitz|beherrsch|sprich|sprech)|abgeschlossene|erfolgreich\s+abgeschlossen|"
                      r"you\s+(?:have(?!\s+(?:the|an)\s+(?:opportunity|chance))|bring|hold)\b)", I)
EXPECTS = re.compile(r"erwarten\s+wir|wir\s+erwarten|\bmitbring|\bbringen\s+sie|\bbringst\s+du|\bprofil\b|\bexpect\b", I)
ANY_HEADING = re.compile(rf"{DEMANDS_BELOW.pattern}|{WISHES_BELOW.pattern}|{OFFERS_BELOW.pattern}|voraussetzung|\bprofil|qualifi[kc]ation|requirement|erforderlich", I)
ITEM = re.compile(r"\s*(?:\*\*\s*[•▪●✓✔]|[•▪●✓✔·*–-]|\d{1,2}[.)])\s+\S")  # auch "**• fett gedruckt**"
EMPTY_LINE = re.compile(r"[\s*_#=-]*")
LONGEST_HEADING, LONGEST_LIST = 130, 14


def _is_heading(line: str, following: str) -> bool:
    bare = MARKUP.sub(" ", line).strip(" *#_")
    if len(bare) > LONGEST_HEADING:
        return False
    if ITEM.match(line):
        return bare.endswith(":") and bool(ANY_HEADING.search(bare))
    marked = re.fullmatch(r"\s*(?:#+\s.*|\*\*[^*]+\*\*\s*:?\s*)", line) is not None
    return bare.endswith(":") or marked or bool(ITEM.match(following)) and not re.search(r"[.;,]$", bare)


WISHED, OFFERED = "Wunsch", "Angebot"


def _section(heading: str) -> str:
    """Was unter der Überschrift steht: Wünsche ("Von Vorteil sind:"), Angebote ("Wir bieten:") oder etwas anderes ("")."""
    if WISHES_BELOW.search(heading) and not DEMANDS_BELOW.search(heading):
        return WISHED
    return OFFERED if OFFERS_BELOW.search(heading) and not EXPECTS.search(heading) else ""


def _lines(text: str) -> list[tuple[str, str]]:
    """Jede Zeile und die Art des Abschnitts, in dem sie steht."""
    lines, found = (text or "").split("\n"), []
    section, items, empty, taken = "", False, False, 0
    for i, line in enumerate(lines):
        if EMPTY_LINE.fullmatch(line):
            empty = empty or taken > 0
        elif _is_heading(line, next((x for x in lines[i + 1:i + 4] if not EMPTY_LINE.fullmatch(x)), "")):
            section, taken, empty = _section(MARKUP.sub(" ", line)), 0, False
            found.append((line, ""))
            continue
        elif section:
            is_item = bool(ITEM.match(line))
            items = is_item if not taken else items
            # Die Liste endet mit dem ersten Satz ohne Aufzählungszeichen, eine Liste ohne Zeichen mit der leeren Zeile
            if taken >= LONGEST_LIST or section == OFFERED and A_DEMAND.match(line) or not is_item and (empty or items and not line.strip()[:1].islower()):
                section = ""
            taken, empty = taken + 1, False
        found.append((line, section))
    return found


def demanded(text: str) -> str:
    """Der Text ohne die Abschnitte, die Wünsche oder Angebote nennen."""
    return "\n".join("" if section else line for line, section in _lines(text))


def wishes(text: str) -> str:
    """Nur die Abschnitte, die Wünsche nennen."""
    return "\n".join(line if section == WISHED else "" for line, section in _lines(text))


REACH = 400  # so weit reicht ein Satz höchstens


def sentence_around(text: str, start: int, end: int) -> tuple[int, int]:
    """Anfang und Ende des Satzes oder Listenpunkts um die Stelle text[start:end], mit dem Nachbarn, den ein "oder" anschließt."""
    lo, hi = max(0, start - REACH), min(len(text), end + REACH)
    text = text[:lo] + _whole_brackets(text[lo:hi]) + text[hi:]
    stops = [lo + m.end() for m in PART_END.finditer(text[lo:start])]
    # Zeilenende und Aufzählungszeichen stehen nebeneinander, dazwischen beginnt kein Satz
    stops = [here for here, following in zip(stops, stops[1:] + [start]) if following == start or text[here:following].strip(" *•·\n–-")]
    first = stops.pop() if stops else lo
    while stops and (GOES_ON.search(text[stops[-1]:first].rstrip(" *•·\n–-")) or CONTINUES.match(text[first:])):
        first = stops.pop()
    last = end
    while stop := PART_END.search(text[last:hi]):
        if not GOES_ON.search(text[first:last + stop.start()]) and not CONTINUES.match(text[last + stop.end():hi]):
            return first, last + stop.start()
        last += stop.end()
    return first, hi


PROOF = 190  # Zeichen


def proof(sentence: str, start: int, end: int) -> str:
    """Die Textstelle für die Seite: der Satz, bei langen Sätzen die Umgebung der Stelle sentence[start:end] mit Auslassungen."""
    before = after = ""
    if len(sentence) > PROOF:
        first = max(0, min(start - max(20, PROOF - (end - start)) // 3, len(sentence) - PROOF))
        first = sentence.find(" ", first) + 1 if first else 0
        before, after = "… " if first else "", " …" if first + PROOF < len(sentence) else ""
        sentence = sentence[first:first + PROOF]
        sentence = sentence.rsplit(" ", 1)[0] if after else sentence
    return before + re.sub(r"\s+", " ", MARKUP.sub(" ", sentence)).strip(" *=#:,;–-•·") + after


# Satzteile: bis zum Komma oder bis ein neues Verb beginnt ("ein Volontariat abgeschlossen und hast möglichst Erfahrung")
VERBS = r"(?:hast|habt|haben|bringst|bringen|verfügst|verfügen|bist|sind|besitzt|besitzen|konntest|konnten)"
CLAUSE_END = re.compile(rf",|\s[–-]\s|\b(?:und|sowie)\s+(?={VERBS}\b|idealerweise|möglichst|gerne|bestenfalls|optimalerweise)", I)
# "... ist von Vorteil" am Ende gilt für alles davor, außer es kommt noch eine andere Anforderung dazwischen
WISH_AT_THE_END = re.compile(
    r"(?:\b(?:ist|sind|wäre|wären|is|are|would\s+be|est|sont)\s+(?:\w+\s+){0,3}?|\(\s*|,\s*|\s)(?:von\s+vorteil|wünschenswert|erwünscht|ein\s+plus|bevorzugt|kein\s+muss|keine\s+voraussetzung|"
    r"nicht\s+(?:zwingend\s+)?(?:erforderlich|nötig|notwendig|voraussetzung)|preferred|an?\s+(?:advantage|plus|asset|bonus)|desirable|un\s+(?:plus|atout|vantaggio)|recommand[ée]s?|appréciée?s?|souhaitée?s?|"
    r"mooi\s+meegenomen|een\s+(?:pré|pluspunt|voordeel)|gradit\w+|willkommen|hilfreich)"
    r"\b[^,;]{0,40}(?:,\s*aber\b.{0,60})?\)?\W*$", I)
OTHER_DEMAND = re.compile(r"kenntnis|erfahrung|führerschein|fähigkeit|bereitschaft|interesse|experience|knowledge|skills?\b|expérience|muss\b|zwingend", I)
LINKED = re.compile(r"[^,]*\b(?:und|sowie|and|et)\s+(?:[\w-]+\s+){0,3}[\w-]*", I)
# Der Anfang gilt weiter: "Idealerweise haben Sie A, B und C"
WISH_AT_THE_START = re.compile(r"^(?:idealerweise|im\s+idealfall|bestenfalls|optimalerweise|wünschenswert|von\s+vorteil|gerne|ideally|preferred|idéalement|preferably|bonus|nice\s+to\s+have|pluspunkte?)\b", I)


# "vorzugsweise mit Zulassung für A, Qualifizierung für B und/oder C": Der Wunsch gilt für die ganze Aufzählung
WISH_FOR_ALL = re.compile(r"\b(?:vorzugsweise|idealerweise|gerne?|bestenfalls|möglichst|am\s+besten|optimal|ideally|preferably)\s+(?:mit|with)\b(?!.*\bsowie\b)", I)
# "BAMF-Lizenzen und, falls vorhanden, Prüferlizenzen": Der Einschub davor gilt für das, was folgt
WISH_BEFORE = re.compile(r",\s*(?:falls\s+(?:vorhanden|möglich)|sofern\s+vorhanden|wenn\s+möglich|idealerweise|if\s+(?:possible|available))\s*,\s*$", I)
# Dahinter ist "Bereitschaft" die nächste Anforderung, außer sie steht für die Stelle selbst ("oder die Bereitschaft, sie zu erwerben")
NEXT_READINESS = re.compile(r"(?<!\boder\s)(?<!\boder\sdie\s)(?<!\bbzw\.\s)(?<!\bbzw\.\sdie\s)\bbereitschaft\b", I)


# "3 Jahre Erfahrung in PR (möglichst mit Fokus auf Film)", "Trainingserfahrung (vorzugsweise in AMS-Maßnahmen)": Ein längerer Einschub und
# ein Wunsch, der nur eine Einzelheit nennt, gelten nur für sich
ASIDE = re.compile(r"\((?:[^()\s]+\s+){3,}[^()]*\)|\(\s*(?:idealerweise|vorzugsweise|bevorzugt|möglichst|bestenfalls|am\s+besten|gerne?)\s+"
                   r"(?:im|in|beim?|mit|aus|auf|als|an|für|durch|innerhalb)\b[^()]*\)|\((?:[\w]+\s+)?(?:más|mehr|more|plus|meer|di\s+più)\)", I)


def wished(part: str, start: int, end: int) -> bool:
    """Ist die Stelle part[start:end] nur gewünscht?"""
    part = ASIDE.sub(lambda m: m[0] if m.start() < start < m.end() else " " * len(m[0]), part)
    before = [m.end() for m in CLAUSE_END.finditer(part, 0, start)]
    stop = CLAUSE_END.search(part, end)
    after = NEXT_READINESS.sub(" ", part[end:stop.start() if stop else len(part)])
    if WISH.search(part[before[-1] if before else 0:end] + after) or WISH_AT_THE_START.search(part) or WISH_FOR_ALL.search(part[:start]) or WISH_BEFORE.search(part[:start]):
        return True
    late = WISH_AT_THE_END.search(part, end)
    if not late:
        return False
    other = OTHER_DEMAND.search(part, end, late.start())
    if not other or "," not in part[end:other.start()] and other.group(0).lower() in part[start:end].lower():
        return True  # "Lehrerfahrung: Du hast bereits Erfahrung in Integrationskursen (bevorzugt)" nennt dieselbe Anforderung zweimal
    # "Erfahrung in A und Kenntnisse in B, C und D wären wünschenswert": Der Wunsch gilt für alles, was "und" verbindet
    return bool(LINKED.fullmatch(part[end:other.start()])) and not re.search(rf"\b{VERBS}\b", part[:start], I)


# nicht "Marketing- oder Kommunikationsprojekte"
OR = re.compile(r"(?<!-\s)\boder\b|(?<!-\s)\bbzw\b|\bbeziehungsweise\b|\balternativ\w*|\bor\b|\bou\b|\bo\b(?=\s+[a-z])|\bof\b(?=\s+(?:een|vergelijk))|/", I)
AND = re.compile(r"\bsowie\b|\bund\b(?!\s*/\s*oder)|\band\b(?!\s*/\s*or)|\bet\b|\binklusive\b|\bzusätzlich\b|\s\+\s|\b(?:combined|together|verbunden|gepaart|kombiniert)\s+(?:with|mit)\b|\bmit\s+(?=(?:abgeschlossene|anschließende|zusätzliche|\w*volontariat))|"
                 r"(?<!\boder\s)(?<!\bor\s)\b(?:mit|with|avec|con|met)\s+(?:[\w-]+\s+){0,3}$", I)


def _connector(text: str, last: bool) -> str:
    """"oder" oder "und": das Bindewort, das im Text zuletzt oder zuerst steht."""
    found = sorted([(m.start(), "oder") for m in OR.finditer(text)] + [(m.start(), "und") for m in AND.finditer(text)])
    return found[-1 if last else 0][1] if found else ""


# "Studium oder eine vergleichbare Qualifikation, wie z. B. eine kaufmännische Ausbildung"
AN_EXAMPLE_OF_IT = re.compile(r"\boder\b[^.;]*\b(?:wie|etwa|zum\s+beispiel|beispielsweise|z\.\s?b)\b[^,;]{0,40}$", I)


def instead(part: str, start: int, end: int, other: re.Pattern) -> bool:
    """Nennt der Satz mit other eine Alternative zur Stelle part[start:end]? ("Studium oder Ausbildung")"""
    if other.search(part[start:end]) and _connector(part[start:end], last=True) == "oder":
        return True
    for m in other.finditer(part):
        if m.start() < end and m.end() > start:
            continue
        first_ends, second_starts, second_ends = (m.end(), start, end) if m.start() < start else (end, m.start(), m.end())
        if AN_EXAMPLE_OF_IT.search(part[first_ends:second_starts]):
            return True
        # Zwischen beiden zählt das Bindewort, das direkt vor dem zweiten steht. In einer Aufzählung mit Kommas zählt das nächste dahinter
        # "Qualifikation (DaF oder Germanistik) Unterrichtserfahrung": Das "oder" in der Klammer verbindet die beiden nicht
        between = re.sub(r"\([^()]*\)", " ", part[first_ends:second_starts]).rsplit(",", 1)
        word = _connector(between[-1], last=True)
        if not word and len(between) > 1 and len(between[-1].split()) <= 4 and not re.search(VERBS, between[-1], I):
            word = _connector(part[second_ends:second_ends + 90], last=False)
        if word == "oder":
            return True
    return False


SAME_VALUE = (r"(?:vergleichbar|gleichwertig|gleichgestellt|ähnlich|äquivalent|entsprechend|artverwandt|adäquat|einschlägig|relevant|praktisch|mehrjährig|langjährig|"
              r"equivalent|similar|comparable|related|équivalent|similaire)\w*")
WORTH = (r"(?:\w*qualifi[kc]ation\w*|\w*ausbildung\w*|\w*kenntnis\w*|\w*erfahrung\w*|\w*praxis|\w*abschl[uü]ss\w*|\w*fähigkeit\w*|\w*bildung\w*|\w*studi\w*|\w*diplom\w*|\w*werdegang\w*|"
         r"\w*experience|\w*training|\w*expérience|\w*formation)")
# "oder eine vergleichbare Qualifikation", "oder Berufspraxis", "o. ä.", "Quereinstieg möglich". "Oder in einem ähnlichen Bereich" lässt nur das
# Gebiet offen
EQUIVALENT = re.compile(rf"\boder\s+(?:[\w-]+\s+){{0,3}}?\w*(?:erfahrung|praxis)\b|(?:\boder|\bbzw\.?|\bbeziehungsweise|\bor|\bou|/)\W+(?:\w+\W+){{0,4}}?{SAME_VALUE}\s+(?:[\w-]+\s+){{0,3}}?{WORTH}|"
                        r"(?:\boder|\bbzw\.?|/)\s+(?:vergleichbar|ähnlich|gleichwertig)\b(?!\s+\w)|\bvergleichbares\b|\bgleichwertiges\b|\bähnliches\b|\bo\.\s?ä\b|quereinst\w*|\bor\s+equivalent\b|\bou\s+équivalent\b", I)


def open_to_similar(part: str, end: int) -> bool:
    """Genügt laut dem Satz auch etwas Vergleichbares?"""
    return bool(EQUIVALENT.search(part, max(0, end - 25)))


# Ein Studium als Abschluss, auch "FH/Uni" in der Schweiz. "Matura oder Berufsausbildung" erfüllt jeder mit einem Studium
STUDY = re.compile(r"\b[\w-]*studium\b|\b\w*studienabschl[uü]ss\w*|hochschul(?:abschl[uü]ss|studi|ausbildung|bildung)\w*|\bstudien(?:fach|richtung)\w*|\bakademische\w*\s+(?:ausbildung|abschluss|grad)\w*|"
                   r"\bberufsqualifizierende\w*\s+(?:hochschul)?abschl[uü]ss\w*|\bbachelor\w*|\bmaster(?:abschluss|studium)?\b|\bdegree\b|\buniversität(?:s\w+)?\b|\(\s*(?:fh|uni)\b|\bfh\s*/\s*uni\b|\buni\s*/\s*fh\b|\babitur\b|\bmatura\b|\bhochschulreife\b|\bdiplom\b", I)
