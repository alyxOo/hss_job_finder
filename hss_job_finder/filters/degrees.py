"""Welches Studium eine Anzeige verlangt, gemessen am Abschluss des Fachgebiets.

Das ist das stärkste Zeichen dafür, dass eine Stelle passt: Nennt die Anzeige das eigene Fach, zählt der Abschluss dort.
degree_match(text, field) liefert die Art und die Textstelle, auf die sie sich stützt:

  "own"    nennt das eigene Fach (Linguistik, Sprachwissenschaft, DaF, DaZ; Kulturgeographie: Geographie)
  "near"   nennt ein nahes Fach (Germanistik, Philologien, Geisteswissenschaften, Übersetzen; Planung, Sozialwissenschaften)
  "soft"   nennt ein angrenzendes Fach (Kommunikation, Medien, Journalismus, Pädagogik)
  "other"  nennt nur fremde Fächer
  "any"    verlangt einen Abschluss, aber kein bestimmtes Fach
  ""       nennt keinen Abschluss

degree_asked nennt dazu, wie fest das Fach verlangt wird: "" nur dieses, "similar" auch etwas Vergleichbares, "wish" nur gewünscht.

Geprüft an den Anzeigen des Laufs vom 22.12.2026.
"""
from __future__ import annotations

import re

from ..clauses import demanded, wishes
from .base import I

# Wörter, die einen verlangten Abschluss anzeigen, in den Sprachen der Anzeigen
DEGREE_WORD = re.compile(
    r"\b\w{0,24}studium\b(?!\s+generale)|\b\w{0,12}studienabschl[uü]ss\w{0,3}\b|\b(?:fach)?hochschulabschl[uü]ss\w{0,3}\b|"
    # "Hochschulabsolvent*in der ...", "Absolvent:in eines Studiums"
    r"\b(?:studien|hochschul|universitäts|uni-?)absolvent\w{0,5}(?:[*:/_]-?\w{1,5})?|\babsolvent\w{0,5}(?:[*:/_]-?\w{1,5})?\s+(?:eines|des)\s+(?:[\w-]+\s+){0,3}?\w{0,24}studiums\b|"
    r"\bmind(?:estens|\.)\s+(?:ein\w?\s+)?(?-i:BA)\b(?!\s+\d)|"
    r"\buniversitätsabschl[uü]ss\w{0,3}\b|\bhochschul(?:aus)?bildung\b|\b(?:uni|fh)[-/ ](?:fh-)?abschluss\b|\bakademische\w{0,2}\s+(?:abschluss|ausbildung|grad|hintergrund)\b|"
    # nicht "sechs Monate nach Abschluss des Bewerbungsverfahrens" aus dem Datenschutzhinweis
    r"\babschluss\b(?!\s+(?:des|der|eines|dieses|ihres)\s+(?:\w+\s+)?\w*(?:verfahren|prozess|vertr[aä]g|gespräch|projekt|phase|arbeiten|auswahl|lehrg[aä]ng|ausbildung|probezeit|schulung|einarbeitung))(?!\s*,\s+(?:[\w-]+,?\s+){1,5}?von\s+\w*(?:vertr[aä]g|vereinbarung))|\bbachelor\w{0,12}(?:['’´]s)?|\bmaster(?:abschluss|studium|grad|diploma|['’´]s)\b|\bmaster(?=\s+(?:in\s+[A-ZÄÖÜ]|[12]\b|en\s))|\bmagister\b|\bdiplom\b|\bstudiengangs?\b|\bstudienrichtung\b|"
    r"(?<!\bdual )(?<!\bjoint )(?<!\bdouble )\bdegrees?\b(?!\s+(?:of\s+(?!arts\b|science\b|bachelor|master)|celsius|students?\b))|\bundergraduate\b|\bgraduated?\s+(?:in|of)\b|\b(?:BA|BSc|MA|MSc)\b(?=\s+(?:in|degree|or)\b)|"
    r"\bdiploma\s+(?:in|di)\b|\bqualification\s+in\b|"
    r"\bdipl[ôo]m(?:e|é|ée|és|ées)\b|(?<!driving )\blicence\b(?=\s+(?:en|de|professionnelle|\d|ou|,|d['’]))|\bbac\s?\+\s?\d|\bformation\s+(?:sup[ée]rieure|universitaire|en(?!\s+(?:ligne|lien|alternance|présentiel|distanciel|interne|continu|cours)\b)|de\s+niveau)\b|\b[ée]tudes\s+(?:sup[ée]rieures|en|de)\b|"
    r"\blicenciad[oa]s?\b|\blicenciatura\b|\bgrado\s+(?:en|universitario)\b|\btitulaci[óo]n\b|\btitulad[oa]\b|\bgraduad[oa]\s+en\b|\bestudios\s+(?:en|de|superiores)\b|\bformaci[óo]n\s+(?:en|acad[ée]mica|universitaria)\b|"
    r"\blaurea\w{0,2}\b|\btitolo\s+di\s+studio\b|\bopleiding\b|\bhbo\b|\bwo[- ](?:niveau|opleiding|werk)|\bafgeronde\b|"
    r"\bgradua[çc][ãa]o\b|\bforma[çc][ãa]o\s+(?:em|superior|acad[êe]mica)\b|\bensino\s+superior\b|\bcurso\s+superior\b|\bwykształceni\w{0,3}\b", I)
# Davor heißt es nicht "verlangt", sondern "bereitet darauf vor" oder "während": kein verlangter Abschluss
NOT_ASKED = re.compile(r"(?:\bauf\s+(?:ein|das|ihr|dein|ihre|deine)\w{0,2}|\bwährend\s+(?:des|deines|ihres|eines)|\bneben\s+(?:dem|deinem|ihrem)|\bzum|\bfürs?|"
                       r"\bbegleitend\s+(?:zu|zum)\s*\w{0,6}|\bim\s+(?:laufenden\s+)?|\bsich\s+(?:gut\s+)?mit|\bmit\s+(?:deinem|ihrem)|\bhigh|\bfair|\bcertain|\blarge|\bstrong|360[- ]?|"
                       r"\begal,?\s+ob\b[^.]{0,30})\s*$", I)
# Danach steht, dass es ohne geht: "ist kein Muss". Ein passendes Fach zählt trotzdem ("Studium der Germanistik von Vorteil, aber kein Muss").
NOT_NEEDED = re.compile(r"\bkein(?:e)?\s+(?:muss|voraussetzung|bedingung)\b|\bnicht\s+(?:zwingend\s+)?(?:erforderlich|notwendig|nötig|vorausgesetzt)\b|\bnot\s+(?:strictly\s+)?(?:required|necessary)\b", I)
# Die Einrichtung beschreibt sich selbst: "5.500 Studierende in 30 Bachelor- und Masterstudiengängen"
SELF_DESCRIPTION = re.compile(r"\bstudierende\w{0,2}\b[^.]{0,40}\b(?:bachelor|master|studieng[aä]ng)|\b(?:\d+|zahlreiche\w?|mehrere\w?|unser\w{0,2}|verschiedene\w?)\s+(?:\w{3,20}-?(?:\s+und|,)\s+)?\w{0,20}(?:studieng[aä]nge\w?|bachelor-?\s+und\s+master)|"
                              r"\bstudents\b[^.]{0,40}\b(?:bachelor|master|degree)\b[\w\s'’-]{0,30}\bprogram|\bstudium\s+und\s+lehre\b|\blive-studium\b|\bbietet\s+(?:[\w-]+\s+){0,6}?[\w-]*studium\w*|\b(?:bildungs|studien|lehr)angebot\b|\babschlüsse\s+(?:der|des|an\s+der)\s+\w+\s+sind\b", I)
ASKED = re.compile(r"abgeschlossen|erfolgreich|voraus|verfüg|mitbring|\babschluss\b|\bcompleted\b|\brequired\b|\bholds?\b", I)
# "Als förderlich werden die Fachrichtungen Rechtswissenschaften (u.a. Diplom-Juristinnen ...) angesehen": kein verlangtes Fach
ONLY_HELPS = re.compile(r"\bförderlich\b", I)
SENTENCE_END = re.compile(r"[!?;•·▪✓✔\n]|(?<!\bB)(?<!\bM)(?<!\bA)(?<!\bz)(?<!\bz\.\sB)(?<!\bu)(?<!\bo)(?<!\bd)(?<!\bDr)(?<!\bdr)(?<!\bbzw)(?<!\bggf)(?<!\binkl)(?<!\bca)(?<!\bAbs)(?<!\bDipl)(?<!\buniv)(?<!\bpäd)(?<!\bkaufm)(?<!\bwiss)(?<!\bstaatl)(?<!\bIng)(?<!\binsb)(?<!\bevtl)(?<!\bbspw)(?<!\bmind)(?<!\bSc)(?<!\be)(?<!\bi)(?<!\bu\.a)(?<!\b\d)\.(?=\s|$)|\s[*–-]\s|"
                          # ein neues Verb: "ein medizinisches Studium abgeschlossen und verfügst optimalerweise über ein Volontariat"
                          r"\bund\s+(?=(?:verfügst|verfügen|bringst|bringen|(?:hast|haben)\s+(?:bereits|idealerweise|optimalerweise|erste))\b)")
BEFORE, AFTER = 70, 190
# Lange Aufzählungen von Fächern gehen darüber hinaus, bis zum Satzende oder bis zu den übrigen Anforderungen (30.12.2026)
LIST_AFTER = 520
LIST_ENDS = re.compile(r"erfahrung|kenntnis|fähigkeit|interesse|niveau|\bexperience\b|\bknowledge\b|\bskills?\b|\bfluent|\berfaring|\bervaring|\bexp[ée]rience|\besperienza|\bexperiencia", I)

LING_OWN = re.compile(
    r"\blinguist\w{0,6}|\bling[uü][ií]st\w{0,8}|sprachwissenschaft\w{0,6}|"
    # "Sprach- oder Kommunikationswissenschaften", "Sprach-, Literatur- und Kulturwissenschaften"
    r"\bsprach-\s?(?:,|und|oder|/|bzw\.?|&)[\w\s,/&.-]{0,50}wissenschaft\w{0,3}|"
    r"\bdaf\b|\bdaz\b|\bdafz\b|deutsch\s+als\s+(?:fremd|zweit)\w{0,8}|german\s+as\s+a\s+(?:foreign|second)\s+language|"
    r"\btaalkund\w{0,3}|\btaalwetenschap\w{0,4}|sciences\s+du\s+langage|\bfle\b|\bjęzykoznaw\w{0,5}|\bglottolog\w{0,4}", I)
LING_NEAR = re.compile(
    r"germanist\w{0,6}|\bgerman(?:ic)?\s+(?:studies|languages?|philology|literature)\b|"
    r"(?<!fluent\s)(?<!proficient\s)(?<!proficiency\s)(?<!fluency\s)(?<!skills\s)(?<!level\s)\bin\s+(?:\w+(?:\s+or|\s+and|,|/)\s+){0,3}german\b|"
    r"\bsprach(?:en)?studium\w{0,2}|studium\s+(?:in|im\s+fach|des|der)\s+deutsch\w{0,2}\b|studium\s+(?:einer|der|von)\s+(?:\w+\s+){0,2}(?:fremd)?sprachen?\b|"
    r"\b\w{0,10}philolog\w{0,5}|\bfilolog\w{0,5}|\bromanist\w{0,4}|\banglist\w{0,4}|\bslawist\w{0,4}|geisteswissenschaft\w{0,6}|\bgeistes-|\bhumanit\w{0,6}|\bliberal\s+arts\b|"
    r"\b(?:modern|foreign|applied)\s+languages?\b|\blanguages?\s+(?:degree|studies)\b|\bdegree\s+in\s+(?:\w+(?:,|/|\s+or|\s+and)\s+){0,3}languages?\b|fremdsprach\w{0,14}|\bneuphilolog\w{0,4}|"
    r"\b(?:fach|fächer)\w{0,2}\s+(?:\w+(?:,|/|\s+und|\s+oder)\s*){0,3}(?:spanisch|französisch|englisch|italienisch|russisch|portugiesisch|niederländisch|polnisch|latein)\b(?!kennt|\s+kennt)|"
    r"\b(?:licence|master|dipl[ôo]me|formation|[ée]tudes)\s+(?:d['’]|en\s+)allemand\w{0,2}\b|[üu]bersetz\w{0,14}|dolmetsch\w{0,12}|\btranslation\b|\btranslation\s+studies|\binterpreting\b|literaturwissenschaft\w{0,4}|\bliterature\b|\bliterary\b|kulturwissenschaft\w{0,4}|"
    # "Studium mit kaufmännischem, sprachlichem oder touristischem Hintergrund"
    r"\bsprachlich\w*\s+(?:[\w/-]+\s+){0,4}?(?:hintergrund|anteil\w*|ausrichtung|schwerpunkt|studium|studiengang|studienfach|bereich|fachrichtung|abschluss|ausbildung)\b|"
    r"\btraducci[óo]n\b|\btraduction\b|\btraduzione\b|\bvertal\w{0,5}|\bletras\b|\blettres\b|\blettere\b|\blingue\b|\bidiomas\b|\blangues?\b|\bhumanidades\b|"
    # "Kultur- oder Medienwissenschaften" (30.12.2026)
    r"\b(?:kultur|literatur)-\s?(?:,|und|oder|/|bzw\.?|&)[\w\s,/&.-]{0,50}wissenschaft\w{0,3}|"
    r"\bgeesteswetenschap\w{0,4}|\bletteren\b|\btalen\b|\bduits\b|\bsprachen\b(?!\s*:)", I)
# Pädagogik allgemein. Sozial-, Heil- oder Religionspädagogik sind eigene Berufe
SPECIAL_PEDAGOGY = r"(?:sozial|religions|heil|sonder|kindheits|elementar|früh|wirtschafts|gemeinde)-?pädagog\w*"
PEDAGOGY = rf"(?!{SPECIAL_PEDAGOGY})\b\w*(?<!sozial)(?<!sozial-)(?<!religions)(?<!heil)(?<!sonder)(?<!kindheits)(?<!elementar)(?<!früh)(?<!wirtschafts)(?<!gemeinde)pädagog\w{{0,5}}"
LING_SOFT = re.compile(
    r"kommunikation\w{0,16}|\bmedien\w{0,16}|journalis\w{0,5}|publizist\w{0,3}|\bcommunicati\w{0,4}|\bmedia\b|\benglish\b|\beducation\b|" + PEDAGOGY + r"|\bpédagog\w{0,5}|"
    r"erziehungswissenschaft\w{0,4}|bildungswissenschaft\w{0,4}|erwachsenenbildung|\bdidakti\w{0,3}|instructional\s+design|sozialwissenschaft\w{0,4}|social\s+sciences?|"
    r"technische\w{0,2}\s+(?:redak\w+|kommunikation|dokumentation)|technical\s+(?:writing|communication)|creative\s+writing|\bpublishing\b|\bverlagsw\w{0,8}|buchwissenschaft\w{0,4}|"
    r"\bperiodismo\b|comunicaci[óo]n|journalisme|giornalismo|comunicazione|communicatie|journalistiek|comunica[çc][ãa]o|jornalismo", I)
# Geographie als Fach. "Geographische Informationssysteme" oder "geographische Daten" sind eine Aufgabe, kein Studium.
GEOGRAPHY = r"geogra(?:ph|f)(?!isch\w{0,2}\s+(?:informations|daten|karten|lage|gebiet|region|verteil|analys|auswert|einheit|grenz))\w*"
GEO_OWN = re.compile(GEOGRAPHY + r"|\b\w{0,8}raumwissenschaft\w{0,4}|raumforschung|\burban\s+studies\b|stadtforschung", I)
GEO_NEAR = re.compile(
    r"stadt-?\s?(?:,|und|/|&)[\w\s,/&-]{0,30}planung|\bstadtplan\w{0,5}|\bregionalplan\w{0,4}|\braumplan\w{0,4}|raumordnung|urbanist\w{0,3}|stadtentwickl\w{0,4}|"
    r"sozialwissenschaft\w{0,4}|\bsozial-|soziolog\w{0,3}|politikwissenschaft\w{0,4}|politolog\w{0,3}|\bpolitik-|kulturwissenschaft\w{0,4}|\bkultur-|gesellschaftswissenschaft\w{0,4}|geisteswissenschaft\w{0,6}|\bgeistes-|"
    r"ethnolog\w{0,3}|anthropolog\w{0,3}|social\s+sciences?|\bsociology\b|political\s+science|(?:urban|spatial|regional|city)\s+(?:planning|development)|development\s+studies|"
    r"umweltwissenschaft\w{0,4}|environmental\s+(?:science|studies)|nachhaltigkeit\w{0,14}|sustainability|tourismus\w{0,12}|verkehrsplan\w{0,4}|mobilitäts\w{0,14}|\bhumanities\b", I)
GEO_SOFT = re.compile(
    r"volkswirtschaft\w{0,6}|verwaltungswissenschaft\w{0,4}|public\s+(?:policy|administration)|kommunikation\w{0,16}|landschafts\w{0,14}|\bumwelt\w{0,14}|architektur|geoinformat\w{0,4}|"
    r"kartogra\w{0,5}|wirtschaftswissenschaft\w{0,4}|\bwirtschafts-|" + PEDAGOGY + r"|\bjournalis\w{0,4}|\beconomics\b", I)
# Fremde Fächer, auch vor dem Abschlusswort ("betriebswirtschaftliches Studium", "engineering degree")
OTHER = re.compile(
    r"betriebswirt\w{0,10}|\bbwl\b|\bvwl\b|wirtschaft\w{0,18}|kaufmänn\w{0,4}|\bmarketing\b|\bvertrieb\b|\binformati(?:k|cs|on)\w{0,10}|\bcomputer\b|software|\btechni\w{0,8}|\bmint\b|"
    r"ingenieur\w{0,14}|engineer\w{0,4}|\bscience\b|naturwissenschaft\w{0,6}|\bbiolog\w{0,3}|chemi\w{0,5}|physi\w{0,3}|mathemat\w{0,4}|medi[zc]in\w{0,4}|medical|pharma\w{0,5}|\blife\s+science|"
    r"[ée]cole\s+de\s+commerce|m[ée]canique|[ée]lectronique|\bjura\b|\bjurist\w{0,5}|rechtswissenschaft\w{0,4}|\blaw\b|\bdroit\b|\bderecho\b|\bbusiness\b|\bfinance\b|\baccounting\b|\bdesign\b|gestaltung|\bgrafik\w{0,6}|maschinenbau|elektrotechnik|bauwesen|"
    r"bibliothek\w{0,14}|informationswissenschaft\w{0,3}|psycholog\w{0,3}|sozialarbeit|soziale\w?\s+arbeit|" + SPECIAL_PEDAGOGY + r"|\bsport\w{0,12}|\bmusik\w{0,12}|\bkunst\w{0,12}|\bhistory\b|\bgeschichte\b|architekt\w{0,3}", I)
# Der Abschluss ist an ein Fach gebunden ("Studium der ...", "degree in ..."), das in keiner Liste steht
BOUND = re.compile(r"^\W{0,3}(?:\([^)]{0,60}\)\s*)?(?:[12]\s+(?:ou\s+(?:master\s+)?[12]\s+)?)?(?:in|im|der|des|of|en|em|fachrichtung|im\s+bereich|mit\s+(?:schwerpunkt|fachbezug))\s+(?!any\b|a\s+relevant|a\s+related|one\s+of|"
                   r"eine[rmn]?\s+(?:für\s+die\s+[\w-]+\s+)?(?:relevanten|geeigneten|vergleichbaren|einschlägigen|beliebigen)|allen?\b|verschieden|jeweilig|"
                   # "hbo- of wo-werk- en denkniveau", "bachelordiploma en 3 jaar ervaring": Niederländisch "of" heißt "oder" und "en" heißt "und"
                   r"denk|\d|een\b|[wm]o\b|hbo\b|mbo\b|gelijkwaardig|vergelijkbaar|minimaal|minstens|ervaring|relevante\s+ervaring|je\b|jouw)\w", I)
FIELDS = {"ling": (LING_OWN, LING_NEAR, LING_SOFT), "geo": (GEO_OWN, GEO_NEAR, GEO_SOFT)}
RANK = {"own": 5, "near": 4, "soft": 3, "other": 2, "any": 1, "": 0}


def _window(text: str, m: re.Match) -> tuple[str, str]:
    """Der Satzteil um das Abschlusswort: was davor steht und was folgt, höchstens BEFORE und AFTER Zeichen."""
    before = text[max(0, m.start() - BEFORE):m.start()]
    parts = [e.end() for e in SENTENCE_END.finditer(before)]
    if parts:
        before = before[parts[-1]:]
    elif m.start() > BEFORE and re.match(r"\w", before) and re.match(r"\w", text[m.start() - BEFORE - 1]):
        before = re.sub(r"^\w+", "", before)  # Das Fenster beginnt mitten im Wort
    after = text[m.end():m.end() + AFTER]
    stop = SENTENCE_END.search(after)
    return before, after[:stop.start()] if stop else after


# "in einem der folgenden Studiengänge:" oder "Hochschulabschluss (Master oder Diplom) der" und darunter die Fächer, je eines pro Zeile oder Punkt
LIST_BELOW = re.compile(r"\b(?:folgende|genannte|nachstehende|aufgeführte)\w{0,2}\s+(?:\w+\s+){0,2}\w*(?:studi|fach|fäch|richtung|bereich|disziplin)\w*\W{0,6}$|"
                        r"\b(?:den|der)\s+(?:studien)?(?:fächern?|fachrichtung(?:en)?|richtung(?:en)?|gäng\w{1,2}|bereichen?)\W{0,6}$|"
                        r"(?<!-)\b(?:in|im|der|des|aus|of)\W{0,3}$", I)
ITEM_END = re.compile(r"\n|\s[*–-]\s|[•·▪●✓✔]")
NOT_AN_ITEM = re.compile(LIST_ENDS.pattern + r"|\b(?:aufgaben|angebot|bieten|profil|kontakt|wir|uns|sie|ihre?|deine?|unsere?|you|we|our)\b|bewerb", I)


def _subjects_below(text: str, pos: int) -> str:
    found = []
    for item in ITEM_END.split(text[pos:pos + LIST_AFTER]):
        item = item.strip(" \t-*:;,")
        if item and (len(item) > 70 or len(found) > 11 or NOT_AN_ITEM.search(item)):
            break
        found += [item] if item else []
    return ", ".join(found)


# "Hochschulstudium, journalistische Erfahrungen durch Praktika", "Studium und erste Erfahrung im Marketing": Ab hier geht es nicht mehr um das Fach
OTHER_DEMAND = re.compile(LIST_ENDS.pattern.replace("|niveau", ""), I)
SEPARATOR = re.compile(r",|;|\+|\s(?:und|sowie|oder|mit|and|or|with|plus|et|ou|avec|con|met|o|y|e)\s", I)
# Zwischen dem Trennzeichen und "Erfahrung" stehen nur beschreibende Wörter. Im Fließtext ohne Satzzeichen kann dort noch ein Fach stehen:
# "Studium der Germanistik oder der Sprachwissenschaft Erste Erfahrung im Unterrichten"
ONLY_DESCRIBES = re.compile(r"\s*(?:[A-ZÄÖÜ][\w-]*\s+)?(?:[a-zäöü(][\w-]*\s+){0,5}$")


def _subjects(text: str, m: re.Match) -> tuple[str, str, str]:
    """Was hinter dem Abschlusswort zum Fach gehört, auch eine lange Aufzählung ("in Fächern wie Kunstgeschichte, Geschichte, Sprachwissenschaften"),
    dazu die Fächer, die als Liste darunter stehen, und was statt des Studiums genügt ("oder vergleichbare Erfahrung")."""
    after = text[m.end():m.end() + LIST_AFTER]
    end = SENTENCE_END.search(after)
    sentence = after[:end.start()] if end else after
    below = _subjects_below(text, m.end() + len(sentence)) if LIST_BELOW.search(sentence) else ""
    sentence = sentence.replace("**", "")
    demand = OTHER_DEMAND.search(sentence)
    word = re.search(r"[\w-]*$", sentence[:demand.start()]).start() if demand else 0
    cuts = list(SEPARATOR.finditer(sentence, 0, word)) if demand else []
    if not cuts or not ONLY_DESCRIBES.match(sentence[cuts[-1].end():word]):
        return sentence[:max(word, AFTER)] if demand else sentence, below, ""
    return sentence[:cuts[-1].start()], below, sentence[cuts[-1].start():] if re.search(r"\b(?:oder|or|ou|o)\b", cuts[-1].group(0), I) else ""


def _evidence(listed: str, subject: re.Match | None) -> str:
    """Höchstens 200 Zeichen. Steht das Fach weiter hinten, bleiben der Anfang und die Umgebung des Fachs."""
    text = re.sub(r"\s+", " ", listed).strip(" -*:,")
    if not subject or subject.group(0) in text[:200]:
        return text if len(text) <= 200 else text[:200].rsplit(" ", 1)[0]
    at = text.index(subject.group(0)) if subject.group(0) in text else 200
    return f"{text[:100].rsplit(' ', 1)[0]} … {text[max(100, at - 40):at + 55].split(' ', 1)[-1]}"[:200]


def _sentence_before(text: str, pos: int) -> str:
    """Der Satz bis zum Abschlusswort, auch wenn er länger ist als das Fenster BEFORE."""
    return SENTENCE_END.split(text[max(0, pos - 250):pos])[-1] or ""


# "Betreuung der Bachelorstudierenden", "Sie bearbeiten Masterprüfungsangelegenheiten": Der Abschluss ist Gegenstand der Arbeit
A_TASK = re.compile(
    r"^\W*(?:(?:sie|du)\s+(?:bearbeite|betreue|berate|berätst|organisier|unterstütz|koordinier|pfleg|erstell|prüf|verwalte|begleite)\w*|"
    r"(?:die\s+)?(?:betreuung|beratung|bearbeitung|pflege|organisation|unterstützung|koordination|koordinierung|mitarbeit|verwaltung|erstellung|durchführung|vorbereitung|weiterentwicklung|begleitung|abwicklung)\b)", I)
# "Dienstleistungen wie Finanzen, Personal, Studium, Bibliothek": Abteilungen einer Verwaltung
A_SERVICE = re.compile(r"\bdienstleistungen\s+(?:wie|in\s+den\s+bereichen|rund\s+um)\b", I)
# "Bei ausländischem Hochschulabschluss bitten wir um ...", "Hochschulabschlüsse außerhalb der EU"
DEGREE_FROM_ABROAD = re.compile(r"\bausländische\w*\s+$", I)
ABROAD = re.compile(r"^\s+(?:außerhalb|im\s+ausland|aus\s+dem\s+ausland)\b", I)


def asked_degrees(text: str):
    """Die Stellen, an denen die Anzeige einen Abschluss verlangt: Treffer, Text danach und der ganze Satzteil."""
    for m in DEGREE_WORD.finditer(text or ""):
        before, after = _window(text, m)
        span = f"{before}{m.group(0)}{after}"
        sentence = _sentence_before(text, m.start())
        if A_TASK.search(sentence) or A_SERVICE.search(sentence) or DEGREE_FROM_ABROAD.search(before) or ABROAD.search(after):
            continue
        if not NOT_ASKED.search(before) and (ASKED.search(span) or not SELF_DESCRIPTION.search(span)):
            yield m, after, span


# "Studiengang – Bachelorgrad oder Diplom (FH) – in": Der Einschub steht wie in Klammern und beendet den Satz nicht
INSERTED = re.compile(r" [–-] ((?:bachelor|master|diplom|magister|univ|fh\b|b\.\s?a|m\.\s?a)[^\n–]{0,50}) [–-] (?=\w)", I)


# Das Fach ist nur gewünscht: "Studium, idealerweise in Germanistik", "Idealerweise ein Studium im Bereich Marketing"
ONLY_WISHED = re.compile(r"\b(?:idealerweise|am\s+besten|im\s+idealfall|vorzugs?weise|bevorzugt|möglichst|gerne|optimalerweise|bestenfalls|wünschenswert|preferably|ideally|preferred|idéalement|de\s+préférence|"
                         r"preferibil?mente|preferiblemente|bij\s+voorkeur)\b", I)
# Auch etwas Vergleichbares genügt, oder die Fächer stehen nur als Beispiele da
SOMETHING_SIMILAR = re.compile(
    r"\babitur\s*(?:/|oder)|\boder\s+(?:haben|hast|verfügen|verfügst|bringen|bringst)\b|vergleichbar|ähnlich|gleichwertig|\bverwandt|angrenzend|\bo\.\s?ä\b|\bz\.\s?b\b|beispielsweise|zum\s+beispiel|\betwa\b|\bbspw\b|\bu\.\s?a\.|\boder\s+(?:eine?r?\s+)?andere|"
    r"\b(?:related|similar|equivalent|comparable)\b|\brelevant\s+(?:field|discipline|degree|subject)|\bsuch\s+as\b|\be\.\s?g\b|équivalent|similaire|\bconnexe|\bsimilares\b|\baf[íi]n(?:es)?\b|\baffin[ei]\b|\bequipollent|"
    r"vergelijkba|gelijkwaardig|soortgelijk|bijvoorbeeld|\bzoals\b|par\s+exemple|por\s+ejemplo|ad\s+esempio", I)


WISHED_BEHIND = re.compile(r"mooi\s+meegenomen|geen\s+vereiste|\best\s+un\s+(?:plus|atout)|\bserai(?:t|ent)\s+(?:un\s+(?:plus|atout)|appréci)|\bvon\s+vorteil\b|\bwünschenswert\b|\bkein\s+muss\b|\bis\s+(?:an?\s+)?(?:plus|advantage|preferred)", I)


def _firmness(before: str, after: str, listed: str, subject: re.Pattern) -> str:
    """Wie fest das Fach verlangt wird: "" nur dieses, "similar" auch Vergleichbares, "wish" nur gewünscht."""
    m = subject.search(after)
    # "(idealerweise Master)" gehört zum Abschluss, nicht zum Fach
    between = re.sub(r"\([^()]{0,25}\)", " ", after[:m.start()]) if m else ""
    if ONLY_WISHED.search(between) or ONLY_WISHED.search(before[-45:]) or WISHED_BEHIND.search(after):
        return "wish"
    return "similar" if SOMETHING_SIMILAR.search(listed) else ""


def degree_asked(text: str, field: str = "ling") -> tuple[str, str, str]:
    """Art des verlangten Abschlusses ("own", "near", "soft", "other", "any", ""), die Textstelle dazu und bei "soft" und "other", wie fest das Fach
    verlangt wird."""
    asked = _asked_in(demanded(text), field)
    # Unter "Wünschenswert:" zählt das eigene oder ein nahes Fach, ein anderes ist nur gewünscht
    wish = _asked_in(wishes(text), field)
    if RANK[wish[0]] > max(RANK[asked[0]], RANK["any"]):
        return (*wish[:2], "wish" if wish[0] in ("soft", "other") else wish[2])
    return asked


def _asked_in(text: str, field: str) -> tuple[str, str, str]:
    own, near, soft = FIELDS[field]
    best = ("", "", "")
    text = INSERTED.sub(r" (\1) ", text)
    for m, after, span in asked_degrees(text):
        before, subject = span[:len(span) - len(after)], None
        named, below, instead = _subjects(text, m)
        short = named if len(named) <= AFTER else named[:AFTER].rsplit(" ", 1)[0]
        listed, close = f"{before}{named} {below}", f"{before}{short} {below}"
        if subject := own.search(listed):
            kind = "own"
        elif subject := near.search(listed):
            kind = "near"
        elif soft.search(close):
            kind = "soft"
        elif (OTHER.search(close) or BOUND.search(f"{named} {below}")) and not ONLY_HELPS.search(_sentence_before(text, m.start()) + after):
            kind = "other"
        else:
            kind = "any"
        if kind in ("other", "any") and NOT_NEEDED.search(after):
            continue
        if RANK[kind] > RANK[best[0]]:
            firm = ""
            if kind in ("soft", "other"):
                firm = _firmness(before[:-len(m.group(0))], f"{after} {below}", f"{listed} {instead}", soft if kind == "soft" else OTHER)
            best = (kind, _evidence(listed if subject else close, subject), firm)
            if kind == "own":
                break
    return best


def degree_match(text: str, field: str = "ling") -> tuple[str, str]:
    """Art des verlangten Abschlusses und die Textstelle dazu."""
    return degree_asked(text, field)[:2]
