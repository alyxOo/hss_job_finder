"""Doppelte Anzeigen erkennen und bündeln.

Dieselbe Stelle taucht oft mehrfach auf: bei Indeed, bei der Arbeitsagentur
und auf der Hochschulseite, oder als eine Anzeige für mehrere Orte. Zwei Anzeigen
gelten als dieselbe Stelle, wenn

- der Titel nach dem Vereinheitlichen gleich ist (ohne „(m/w/d)“, Gender-Endungen,
  Satzzeichen und Füllwörter) und
- der Arbeitgeber passt (die ersten beiden Wörter ohne Rechtsform gleich, am selben Ort reicht ein gemeinsames
  eigenes Wort oder die Abkürzung) oder
- bei fehlendem Arbeitgeber der Ort gleich ist, der Titel selbst den Ort nennt oder ein langer, eigener Titel auf
  einer Seite ohne Ortsangabe steht.

Passt eine Anzeige ohne Ort oder Arbeitgeber zu mehreren Stellen, die sich widersprechen, bleibt sie für sich. Nach dem Lesen ihres
Texts wird noch einmal gebündelt, dann steht meist fest, wohin sie gehört.

Aus jeder Gruppe bleibt eine Anzeige übrig. Bevorzugt wird die Quelle, die am
nächsten am Arbeitgeber ist (Goethe-Institut, DAAD, Hochschulseiten vor
Arbeitsagentur, KULTweet und Indeed). Fehlende Angaben wie Gehalt oder
Arbeitgeber werden aus den anderen ergänzt, die übrigen Fundstellen und Orte
stehen in Stelle.weitere.
"""
from __future__ import annotations

import re

from itertools import combinations

from .countries import country_code
from .model import Job

FILLER_WORDS = {"m", "w", "d", "f", "x", "div", "und", "oder", "für", "fuer", "der", "die", "das", "den", "dem", "des",
                "ein", "eine", "einen", "in", "im", "am", "an", "auf", "als", "mit", "zum", "zur", "a", "the", "of", "for",
                "and", "or", "to", "at", "h", "all", "genders", "gender", "mwd", "wmd", "dmw", "mfd", "fmd", "mfx",
                "vollzeit", "teilzeit", "full", "time", "part", "befristet", "unbefristet"}
LEGAL_FORM = re.compile(r"\b(gmbh|ggmbh|mbh|ag|kg|e\s?v|ev|ug|gbr|ltd|limited|inc|llc|plc|sa|sl|s\s?l|srl|bv|b\s?v|"
                        r"co|kgaa|se|stiftung|the)\b")
# service.bund.de zuletzt: Die Seite kann nur das Skript auf dem eigenen Rechner lesen, die anderen prüft GitHub jeden Tag
PRIORITY = ["Goethe-Institut", "DAAD", "Lehrer weltweit", "LINGUIST", "jobs.ac.uk", "Arbeitsagentur", "Bildungsserver", "KULTweet",
           "AATG", "stellenanzeigen.de", "Jobware", "StepStone", "jobs.ch", "Indeed", "LinkedIn", "service.bund.de"]


LONG_TITLE_WORDS = 5   # ab so vielen Wörtern (ohne Füllwörter) gilt ein Titel als eigen
# Wörter, aus denen viele Hochschulen und Sprachschulen ihre Titel zusammensetzen
COMMON_TITLE = re.compile(
    r"^(?:lehr(?:kraft|kräften?|er|ende|person|beauftragte\w*|auftrag)|dozent\w*|kursleit\w*|trainer\w*|sprach(?:lehr|trainer|dozent|kurs|förder)\w*|honorar\w*|"
    r"freiberuflich\w*|besondere|aufgaben|akademisch\w*|rat|rätin|wissenschaftlich\w*|mitarbeit\w*|studentisch\w*|hilfskr\w*|deutsch\w*|fremd|fremdsprache\w*|"
    r"zweit\w*|daf|daz|dafdaz|bsk|integrations?\w*|berufssprach\w*|alphabetisierung\w*|bamf\w*|zulassung|unterricht\w*|präsenz|online|gesucht|sucht|suchen|"
    r"wir|sie|ihre?|unser\w*|bereich|fach|sowie|von|bei|ab|bis|sofort|institut|fakultät|universität|hochschule|sprachenzentrum|volkshochschule|vhs|\d+)$")


def _distinctive(words: list[str]) -> bool:
    """Ein langer Titel, der für sich eine Stelle bezeichnet. "Lehrkraft für besondere Aufgaben für Deutsch als Fremdsprache" tut das
    nicht."""
    return len(words) >= LONG_TITLE_WORDS and sum(not COMMON_TITLE.match(w) for w in words) >= 2


# "Kennziffer 26 39", "Ausschreibungs-ID: fb10-0045": gehört nicht zum Titel, trennt aber zwei Stellen derselben Einrichtung
REFERENCE = re.compile(r"\b(?:kennziffer|kennzahl|referenznummer|ref\.?-?\s?nr\.?|job-?id|ausschreibungs-?id|stellen-?id)\b\W*(.*)$", re.I)


# Dieselbe Kennung ohne ein Wort davor: "12.29-130/26 Lehrkraft ...", "Gehobene Redakteurin 2298". Eine Jahreszahl gehört zum Titel.
LOOSE_NUMBER = re.compile(r"^\W*\d[\w./-]*[./-]\d[\w./-]*\s+|\s+(?!20\d\d\s*$)\d{4,}\s*$")


def _references(a: Job, b: Job) -> list[str]:
    return [re.sub(r"\W+", "", m[1].lower()) for s in (a, b) if (m := REFERENCE.search(s.title))]


def _other_reference(a: Job, b: Job) -> bool:
    numbers = _references(a, b)
    return len(numbers) == 2 and numbers[0] != numbers[1]


AT_GOETHE = re.compile(r"\b(?:am|beim|im|für\s+das)\s+goethe-?\s?institut\b", re.I)


def title_key(title: str) -> str:
    title = AT_GOETHE.sub(" ", title)  # "Lehrkraft DaF am Goethe-Institut Lyon" heißt bei Goethe "Lehrkraft DaF Lyon"
    t = re.sub(r"(?<=[a-zäöüß]{3})(?=[A-ZÄÖÜ][a-zäöüß]{3})", " ", title).lower()  # "JuniorRedakteur"
    t = re.sub(r"\((\w{3,20})-\)(?=\w)", r"\1 ", t)         # "(Junior-)Redakteur"
    t = re.sub(r"\([^)]{0,30}\)", " ", t)                  # (m/w/d), (all genders), (f/m/d)
    t = re.sub(r"(?<=\w)[*:_/]\s?(in|innen|r|e|n)\b", "", t)  # Lehrer*in, Referent:innen, Mitarbeiter/in
    t = re.sub(r"(?<=[a-zäöüß])innen\b", "", t)
    t = re.sub(r"(ent|ant|ist|eur|og|er|or)in\b", r"\1", t)       # Referentin, Linguistin, Lehrerin
    t = re.sub(r"(?<=kräfte)n\b", "", t)  # "Wir suchen Honorarkräfte", "Bewerbung von Honorarkräften"
    t = re.sub(r"[’'`´]", "", t)
    t = REFERENCE.sub(" ", LOOSE_NUMBER.sub(" ", t))
    t = re.sub(r"\bwiss(?:\.|\b|enschaftliche[rnms]?\b)", "wissenschaftlich", t)
    t = re.sub(r"[^\wäöüß]+", " ", t)
    words = [w for w in t.split() if w not in FILLER_WORDS]
    # "Lektorin/Lektor", "Kulturmanagerin / Kulturmanager": nach dem Vereinheitlichen steht dasselbe Wort zweimal da
    return " ".join(w for i, w in enumerate(words) if i == 0 or w != words[i - 1])


# Dieselbe Einrichtung, einmal ausgeschrieben und einmal abgekürzt
SHORT_NAMES = [(re.compile(long, re.I), short) for long, short in (
    (r"industrie-?\s+und\s+handelskammer(?:\s+(?:zu|für))?", "ihk"), (r"handwerkskammer", "hwk"), (r"deutsche[sn]?\s+rote[sn]?\s+kreuz(?:es)?", "drk"),
    (r"arbeiterwohlfahrt", "awo"), (r"volkshochschule", "vhs"), (r"landeshauptstadt", "stadt"), (r"internationaler\s+bund", "ib"),
    (r"technische\s+universität", "tu"), (r"technische\s+hochschule", "th"), (r"fachhochschule", "fh"), (r"pädagogische\s+hochschule", "ph"),
    (r"christliche[sr]?\s+jugenddorfwerk\s+deutschlands?", "cjd"), (r"berufsfortbildungswerk", "bfw"),
    (r"deutsche\s+schillergesellschaft|deutsches\s+literaturarchiv(?:\s+marbach)?", "dla"),
    (r".*\braabe\b.*", "ernst klett"),  # Raabe gehört zur Klett Gruppe
    (r"german\s+institute\s+for\s+international\s+educational\s+research|dipf\b.*leibniz-institut.*", "dipf"),
    # Universitäten mit Eigennamen in Städten mit mehreren Hochschulen, auch auf Englisch (28.12.2026)
    (r"(?:gottfried[\s-]wilhelm[\s-])?leibniz[\s-]universit(?:ät|y)(?:\s+of)?\s+hann?over", "universität hannover"),
    (r"(?:johann[\s-]wolfgang[\s-])?(?:von[\s-])?goethe[\s-]universit(?:ät|y)(?:\s+frankfurt)?(?:\s+am\s+main)?", "universität frankfurt"),
    (r"ludwig[\s-]maximilians[\s-]universit(?:ät|y)(?:\s+(?:of\s+)?(?:münchen|munich))?|^lmu\b(?:\s+(?:münchen|munich))?", "lmu münchen"),
    (r"karl[\s-]franzens[\s-]universit(?:ät|y)(?:\s+graz)?", "universität graz"),
    (r"paris[\s-]lodron[\s-]universit(?:ät|y)(?:\s+(?:of\s+)?salzburg)?", "universität salzburg"),
    (r"leopold[\s-]franzens[\s-]universit(?:ät|y)(?:\s+innsbruck)?", "universität innsbruck"),
    (r"(?:rheinische\s+)?friedrich[\s-]wilhelms[\s-]universit(?:ät|y)(?:\s+bonn)?", "universität bonn"),
    (r"humboldt[\s-]universit(?:ät|y)(?:\s+(?:zu|of))?(?:\s+berlin)?", "hu berlin"),
    (r"freie\s+universität(?:\s+berlin)?|free\s+university(?:\s+of)?\s+berlin", "fu berlin"), (r"^uni\s+", "universität "))]
ENGLISH_CITY = {"vienna": "wien", "cologne": "köln", "munich": "münchen", "zurich": "zürich", "geneva": "genf", "lucerne": "luzern", "berne": "bern"}
# Manche Anzeigen nennen statt des Arbeitgebers die Börse, auf der sie stehen
JOB_BOARD = re.compile(r"^\s*(?:meinestadt\.de|jobware|stepstone|indeed|glassdoor|jobbörse\w*|stellenanzeigen\.de|kimeta|yourfirm|"
                       r"börsenverein\s+des\s+deutschen\s+buchhandels)\b", re.I)


def _known_as(name: str) -> str:
    """Name des Arbeitgebers mit gebräuchlicher Abkürzung, leer für eine Jobbörse."""
    if JOB_BOARD.match(name or ""):
        return ""
    for pattern, short in SHORT_NAMES:
        name = pattern.sub(short, name or "")
    name = re.sub(r"\buniversity\s+of\s+(?!applied|the\b)(\w+)", lambda m: f"universität {ENGLISH_CITY.get(m[1].lower(), m[1])}", name or "", flags=re.I)
    return re.sub(r"\buniversity\b", "universität", name, flags=re.I)


def employer_key(name: str) -> str:
    n = re.sub(r"[’'`´.]", "", _known_as(name).lower())
    n = LEGAL_FORM.sub(" ", re.sub(r"[^\wäöüß]+", " ", n))
    words = [w for w in n.split() if w not in FILLER_WORDS]
    return " ".join(words[:2])


def _compact(name: str) -> str:
    n = re.sub(r"[’'`´.]", "", _known_as(name).lower())
    n = LEGAL_FORM.sub(" ", re.sub(r"[^\wäöüß]+", " ", n))
    return "".join(w for w in n.split() if w not in FILLER_WORDS)


def place_key(place: str) -> str:
    words = re.sub(r"[^\wäöüß]+", " ", re.sub(r"^\s*\d{4,5}\s+", "", (place or "").lower())).strip()
    return words.split(" ")[0]


COUNTRIES = re.compile(r"^(deutschland|germany|united\s+kingdom|uk|usa|united\s+states|united\s+arab\s+emirates|"
                     r"spain|spanien|france|frankreich|mexico|mexiko|remote|desde\s+casa|homeoffice|bundesweit)\b", re.I)


def _specific_place(s: Job) -> bool:
    """Ort ist eine Stadt, nicht nur das Land (die Arbeitsagentur nennt manchmal nur das Land)."""
    place = (s.place or "").strip()
    return bool(place) and place.lower() != (s.country or "").strip().lower() and not COUNTRIES.match(place)


def _rank(s: Job, last=frozenset()) -> tuple:
    """Reihenfolge in einer Gruppe, die erste wird Hauptanzeige."""
    priority = next((i for i, p in enumerate(PRIORITY) if s.source.startswith(p)), len(PRIORITY) - 3)
    # Hochschul- und Programmseiten (Seitenbeobachter) stehen gleichauf mit DAAD
    if not any(s.source.startswith(p) for p in PRIORITY):
        priority = 1
    # Quellen, deren Anzeigen das Tool nicht öffnet (read_ads: false, etwa Glassdoor), kommen zuletzt: so wird eine
    # gleiche Anzeige mit lesbarem Text die Hauptanzeige
    return (s.source in last, priority, bool(CUT_MARK.search(s.title)), -len(s.context or ""), s.url)


# Wörter, die viele Einrichtungen im Namen tragen. Sie zeigen nicht, dass zwei Namen denselben Arbeitgeber meinen.
COMMON_NAME = re.compile(r"^(?:institut\w*|schulen?|schule|sprachschule|akademie|academy|gruppe|group|bildung\w*|weiterbildung\w*|"
                         r"vereine?|verband\w*|landesverband|landkreis|landratsamt|stadt\w*|stiftung|universit\w*|hochschule\w*|"
                         r"volkshochschule\w*|gemeinn\w*|gesellschaft|zentrum|center|centre|college|consulting|solutions?|personal\w*|"
                         r"service\w*|training\w*|language\w*|sprache\w*|school|education|international\w*|deutsch\w*|german\w*|"
                         r"berufsbildungs\w*|jobportal|niederlassung|standort|gmbh|evangelische\w*|katholische\w*|freie\w*|private?\w*|"
                         r"\w*verlag\w*|medien\w*|media|museum\w*|museen|theater|kultur\w*|agentur\w*|bezirksamt|senatsverwaltung|"
                         r"\w*ministerium|bundes\w*|landes\w*|leibniz\w*|fraunhofer\w*|helmholtz\w*|planck|forschung\w*|"
                         r"\w*wissenschaft\w*|technisch\w*|klinik\w*|krankenhaus|kirche\w*|stadtwerke|werke|holding|deutscher?)$")


# In diesen Städten gibt es mehrere Universitäten, "Universität" im Namen genügt dort nicht
SEVERAL_UNIVERSITIES = {"berlin", "münchen", "hamburg", "stuttgart", "frankfurt", "köln", "hannover", "dresden", "wien", "graz", "linz", "salzburg",
                        "innsbruck", "zürich", "lausanne", "paris", "lyon", "brüssel", "amsterdam", "potsdam", "bonn"}
# Indeed nennt bei Stellen von Hochschulen und Behörden manchmal das Land als Arbeitgeber
STATE = re.compile(r"^(?:Landesregierung|Freistaat|Land)\s+[A-ZÄÖÜ]")
# "Stadt Krefeld" und "VHS Krefeld": Die Volkshochschule gehört der Stadt oder dem Kreis
MUNICIPAL = re.compile(r"^(?:stadt|hansestadt|gemeinde|kreis|landkreis)\b(?:verwaltung)?", re.I)
PUBLIC_BODY = re.compile(r"universität|hochschule|\b(?:tu|btu|th|fh|ph|rwth|haw)\b|ministerium|landesamt|landesbetrieb|museum|bibliothek|archiv", re.I)


def _same_public_employer(a: Job, b: Job) -> bool:
    """"Universität Gießen" und "Justus-Liebig-Universität" am selben Ort, "Landesregierung Brandenburg" und "BTU Cottbus", "Stadt Krefeld"
    und "VHS Krefeld". Nur zusammen mit gleichem Ort verwenden."""
    names = [_known_as(s.employer) for s in (a, b)]
    town = place_key(a.place)
    if all(re.search(r"universität", n, re.I) for n in names) and town not in SEVERAL_UNIVERSITIES:
        return any(re.fullmatch(rf"universität\s+(?:zu\s+)?{re.escape(town)}\W*", n, re.I) for n in names)
    return any(STATE.search(x) and PUBLIC_BODY.search(y) or MUNICIPAL.search(x) and re.match(r"vhs\b", y, re.I) for x, y in (names, names[::-1]))


def _related_employers(a: Job, b: Job) -> bool:
    """Zwei Schreibweisen desselben Arbeitgebers: ein gemeinsames eigenes Wort ("Lehmbaugruppe", "Auslandsbeziehungen"),
    dasselbe Kürzel am Anfang ("SIS ...") oder eine Abkürzung ("Ijf" für "Initiative Junge Forscherinnen und Forscher").
    Der Name der Stadt und Wörter aus dem Titel zählen nicht. Nur zusammen mit gleichem Titel und Ort verwenden."""
    ignore = set(title_key(a.title).split()) | {place_key(a.place), place_key(b.place)}

    def words(name: str) -> list[str]:
        n = LEGAL_FORM.sub(" ", re.sub(r"[^\wäöüß]+", " ", re.sub(r"[’'`´.]", "", name.lower())))
        return [w for w in n.split() if w not in FILLER_WORDS]
    wa, wb = words(_known_as(a.employer)), words(_known_as(b.employer))
    if not wa or not wb:
        return False
    capitals = [set(re.findall(r"\b[A-ZÄÖÜ]{3,6}\b", s.employer)) - {"GMBH", "GGMBH", "KGAA", "KDÖR", "THE", "AND"} for s in (a, b)]
    if capitals[0] & capitals[1]:  # "DIPF | Leibniz-Institut ..." und "German Institute ... (DIPF)"
        return True
    towns = [p for p in (place_key(a.place), place_key(b.place)) if len(p) >= 4]  # auch "Berliner", "Stuttgarter"

    def telling(w: str) -> bool:
        return w not in ignore and not COMMON_NAME.match(w) and not any(w.startswith(p) for p in towns)
    own = [{w for w in ws if len(w) >= 6 and telling(w)} for ws in (wa, wb)]
    if own[0] & own[1]:
        return True
    # "ESO - Euro-Schulen-Organisation" und "Euro-Schulen": der eine Name steckt im anderen
    inner, outer = sorted((wa, wb), key=lambda ws: len("".join(ws)))
    if len("".join(inner)) >= 8 and "".join(inner) in "".join(outer) and any(len(w) >= 4 and telling(w) for w in inner):
        return True
    if wa[0] == wb[0] and len(wa[0]) >= 3 and telling(wa[0]):
        return True
    for short, long in ((wa, wb), (wb, wa)):
        if len(short) == 1 and 3 <= len(short[0]) <= 6 and "".join(w[0] for w in long).startswith(short[0]):
            return True
    return False


# Titel, unter denen eine Hochschule viele Stellen verschiedener Fächer ausschreibt
RESEARCH_POST = re.compile(r"^\W*(?:akademische|wissenschaftliche|wiss\.)\S*(?:\s*/\s*\S+)?\s+mitarbeit|\b(?:studentische|wissenschaftliche)\S*\s+hilfskr|^\W*(?:doktorand|promotionsstelle|phd\b|post-?doc|research\s+(?:assistant|associate))", re.I)


def _two_research_posts(a: Job, b: Job) -> bool:
    """Zwei Stellen derselben Hochschulseite mit gleichem Titel. Das Fach steht nur daneben, zusammengelegt verschwände die eine mit
    der anderen, wenn sie nicht passt."""
    return a.source == b.source and a.url != b.url and a.context != b.context and bool(RESEARCH_POST.search(a.title))


def _same_employer(a: Job, b: Job) -> bool:
    """"Efeltech Academy" und "efel tech academy" sind derselbe Arbeitgeber, "Edel" und "Edel Verlagsgruppe" auch."""
    short, long = sorted((employer_key(a.employer), employer_key(b.employer)), key=len)
    return bool(short) and (short == long or _compact(a.employer) == _compact(b.employer) or long.startswith(short + " "))


def _same_wording(a: Job, b: Job) -> bool:
    """Beide Anzeigen verlangen das Studium mit denselben Worten. Bei gleichem Titel und Ort ist das eine Ausschreibung, auch wenn die
    Börsen verschiedene Arbeitgeber nennen (Erzbistum, Ordinariat und Caritasverband in Berlin, 28.12.2026)."""
    said = [re.sub(r"\W+", " ", " ".join(found[1] for found in (s.degree_fit or {}).values() if len(found) > 1).lower()).strip()[:80] for s in (a, b)]
    return len(said[0]) >= 40 and said[0] == said[1]


def _matches(a: Job, b: Job) -> bool:
    key = title_key(a.title)
    if not key or key != title_key(b.title) or _other_reference(a, b) or _two_research_posts(a, b):
        return False
    words = key.split()
    numbers = _references(a, b)
    if len(numbers) == 2 and len(numbers[0]) >= 3:  # dieselbe Kennziffer, sonst hätte _other_reference sie getrennt
        return True
    if a.source == b.source and a.title == b.title and len(words) >= LONG_TITLE_WORDS and not any(s.employer or _specific_place(s) for s in (a, b)):
        return True  # zweimal dasselbe im selben Forum
    place_a, place_b = place_key(a.place or a.country), place_key(b.place or b.country)
    same_place = bool(place_a) and place_a == place_b
    # Ein langer, eigener Titel am selben Ort ist dieselbe Stelle, auch wenn zwei Börsen den Arbeitgeber
    # verschieden angeben (Glassdoor und stellenanzeigen.de, 18.12.2026)
    if same_place and (_distinctive(words) or _same_wording(a, b)):
        return True
    if employer_key(a.employer) and employer_key(b.employer):
        if _same_employer(a, b):
            return True
        return (same_place or len(words) >= LONG_TITLE_WORDS) and _related_employers(a, b) or same_place and _same_public_employer(a, b)
    if same_place:
        return True
    # Einer Seite fehlt der Arbeitgeber. Der Titel nennt den Ort selbst ("... in Hatzfeld (Eder)", "..., Verlag, Berlin")
    in_title = re.sub(r"[^\wäöüß]+", " ", a.title.lower()).split()
    named = {p for s, p in ((a, place_a), (b, place_b)) if _specific_place(s) and p in in_title}
    if named and len([w for w in words if w not in named]) >= 2:
        return True
    # oder ein langer, eigener Titel steht auf einer Seite ohne Ortsangabe (Forum, Uni-Aushang) im selben Land
    land_a, land_b = country_code(a), country_code(b)
    return _distinctive(words) and land_a == land_b and not (_specific_place(a) and _specific_place(b))


START_WORDS = 3
# Zusätze, die aus demselben Titel eine andere Stelle machen
OTHER_JOB = re.compile(r"\b(?:minijob|werkstudent\w*|studentisch\w*|hilfskraft|praktik\w*|volont\w*|trainee|azubi|ausbildung|leitung|"
                       r"stellvertret\w*|senior|junior|assistenz|vertretung)\b", re.I)


def _title_start(title: str) -> str:
    """Die ersten Wörter eines Titels, leer bei kurzen Titeln."""
    words = title_key(title).split()
    return " ".join(words[:START_WORDS]) if len(words) >= START_WORDS else ""


CUT_MARK = re.compile(r"(?:\.{3}|…)\s*$")


def _shortened(a: Job, b: Job) -> bool:
    """Eine Quelle hat den Titel gekürzt oder ergänzt: der kürzere ist der Anfang des längeren, Arbeitgeber und Ort
    passen. In einer Quelle sind es sonst zwei Anzeigen, außer der kürzere Titel endet mit "..."."""
    short, long = sorted((title_key(a.title), title_key(b.title)), key=len)
    # Die Arbeitsagentur schneidet Titel nach 100 Zeichen ab, auch mitten im Wort
    marked = any(CUT_MARK.search(s.title) and title_key(s.title) == short for s in (a, b))
    cut = marked or 97 <= min(len(a.title), len(b.title)) <= 100
    if (a.source == b.source and not marked) or _other_reference(a, b) or len(short.split()) < START_WORDS or not long.startswith(short if cut else short + " ") \
            or OTHER_JOB.search(long[len(short):]):
        return False
    towns = [{w for w in re.split(r"[^\wäöüß]+", (s.place or "").lower()) if len(w) >= 3} - {(s.country or "").lower()} for s in (a, b)]
    if not towns[0] & towns[1]:
        return False
    return (employer_key(a.employer) == employer_key(b.employer) != "") or _related_employers(a, b) or _same_public_employer(a, b) \
        or _distinctive(short.split())


def _apart(a: Job, b: Job) -> bool:
    """Ort oder Arbeitgeber widersprechen sich. Auch eine dritte Anzeige, die beides nicht nennt, macht daraus nicht eine Stelle."""
    if _matches(a, b) or _shortened(a, b) or _same_employer(a, b) or _related_employers(a, b):
        return False
    towns = [ENGLISH_CITY.get(place_key(s.place), place_key(s.place)) for s in (a, b)]
    if _specific_place(a) and _specific_place(b) and towns[0] != towns[1]:
        return True
    return bool(employer_key(a.employer) and employer_key(b.employer)) and not _same_public_employer(a, b)


def url_key(url: str) -> str:
    """Adresse ohne Sprungmarke "#top". Andere Sprungmarken trennen Stellen auf einer Seite."""
    base, _, mark = (url or "").partition("#")
    return base.rstrip("/").lower() if mark in ("", "top") else (url or "").lower()


# Die Jobbörse des Börsenvereins schreibt "Titel, Verlag, Ort". Andere Börsen übernehmen das und nennen den Verband oder
# seinen Landesverband als Arbeitgeber.
BOOK_TRADE = re.compile(r"börsenverein\s+des\s+deutschen\s+buchhandels|^landesverband\s+[\w,/ -]{3,60}\s+e\.?\s?v\.?$", re.I)
PUBLISHER_TITLE = re.compile(r"^(?P<title>.{6,}?)(?:,\s+(?P<house>[^,]{3,70}))?,\s+(?P<town>[A-ZÄÖÜ][^,\d]{2,40})$")


def _name_the_employer(s: Job) -> None:
    """Steht der Arbeitgeber im Titel, gilt er. Beim Börsenverein stehen dort Verlag und Ort und werden vom Titel getrennt, wenn der Ort zur
    Anzeige passt oder die Jobbörse des Vereins ihn nennt. Das Deutsch-Französische Jugendwerk nennt sich selbst als Arbeitgeber (OFAJ)."""
    if AT_GOETHE.search(s.title or "") and "goethe" not in f"{s.employer} {s.source}".lower():
        s.employer = "Goethe-Institut"
    board = s.source.startswith("Börsenverein")
    m = PUBLISHER_TITLE.match(s.title or "") if board or BOOK_TRADE.search(s.employer or "") else None
    if not m or not (place_key(s.place) == place_key(m["town"]) if s.place else board and m["house"]):
        return
    s.title, s.employer, s.place = m["title"].strip(), (m["house"] or "").strip(), s.place or m["town"].strip()


def bundle(postings: list[Job], last=frozenset()) -> list[Job]:
    """Fasst gleiche Anzeigen zusammen. Reihenfolge der ersten Fundstelle bleibt erhalten.
    last: Quellen, deren Anzeigen nicht geöffnet werden. Sie werden nur Hauptanzeige, wenn es keine andere gibt."""
    groups: list[list[Job]] = []
    by_title: dict[str, list[list[Job]]] = {}
    by_start: dict[str, list[list[Job]]] = {}
    by_url: dict[str, list[Job]] = {}
    for s in postings:
        _name_the_employer(s)
    # Zuerst die Anzeigen mit Ort und Arbeitgeber, zuletzt die ohne beides: Wohin sie gehören, zeigt sich erst, wenn alle anderen da sind
    position = {id(s): i for i, s in enumerate(postings)}
    for s in sorted(postings, key=lambda s: (not _specific_place(s)) + (not employer_key(s.employer))):
        candidates = by_title.setdefault(title_key(s.title), [])
        similar = by_start.setdefault(_title_start(s.title), []) if _title_start(s.title) else []
        # Gleiche Adresse heißt gleiche Anzeige, auch wenn eine Quelle den Titel länger schreibt
        target = by_url.get(url_key(s.url)) if s.url else None
        if target is None:
            same = [g for g in candidates if any(_matches(s, x) for x in g)]
            same += [g for g in similar if not any(g is k for k in same) and any(_shortened(s, x) for x in g)]
            same = [g for g in same if not any(_apart(s, x) for x in g)]
            if any(_apart(x, y) for g, h in combinations(same, 2) for x in g for y in h):
                same = []  # passt zu mehreren Stellen, offen ist, zu welcher
            target = same[0] if same else None
            for g in same[1:]:  # Diese Anzeige verbindet zwei Gruppen (Indeed und Glassdoor mit verschiedenem Arbeitgeber)
                target.extend(g)
                for x in g:
                    by_url[url_key(x.url)] = target
                for known in (*by_title.values(), *by_start.values()):
                    if any(k is g for k in known):  # jede Gruppe nur einmal, sonst leert die nächste Anzeige ihre eigene Gruppe
                        known[:] = [k for k in known if k is not g and k is not target] + [target]
                g.clear()
        if target is None:
            target = []
            groups.append(target)
        for known in (candidates, similar):
            if not any(g is target for g in known):
                known.append(target)
        if s.url:
            by_url.setdefault(url_key(s.url), target)
        target.append(s)
    outcome = []
    for g in sorted(filter(None, groups), key=lambda g: min(position[id(s)] for s in g)):
        if len(g) == 1:
            outcome.append(g[0])
            continue
        g = sorted(g, key=lambda x: _rank(x, last))
        main, rest = g[0], g[1:]
        for x in rest:
            for field_name in ("employer", "salary", "date_text", "place", "country", "context", "description"):
                # Der Kurztext einer Trefferliste würde das Lesen der Hauptanzeige verhindern (details.readable)
                if field_name == "description" and x.source in last:
                    continue
                if field_name == "country" and _specific_place(main) and _specific_place(x) and place_key(main.place) != place_key(x.place):
                    continue  # dieselbe Stelle in Frankfurt und Wien: Frankfurt liegt deshalb nicht in Österreich
                if not getattr(main, field_name) and getattr(x, field_name):
                    setattr(main, field_name, getattr(x, field_name))
            if not _specific_place(main) and _specific_place(x):  # eine Stadt sagt mehr als nur das Land
                main.place, main.country = x.place, x.country or main.country
            main.areas = [b for b in dict.fromkeys(main.areas + x.areas)]
            main.found_by = list(dict.fromkeys(main.found_by + x.found_by))
            main.hints = [h for h in dict.fromkeys(main.hints + x.hints)]
            main.score_points = max(main.score_points, x.score_points)
            main.others.append({"source": x.source, "url": x.url, "place": x.place or x.country, "key": x.key})
            main.others.extend(o for o in x.others if o["url"] not in {w["url"] for w in main.others})  # zweites Bündeln
        places = {place_key(s.place) for s in g if _specific_place(s)}
        if len(places) > 1 and "Mehrere Orte" not in main.hints:
            main.hints.append("Mehrere Orte")
        outcome.append(main)
    return outcome
