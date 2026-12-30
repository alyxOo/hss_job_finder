"""Stellen, die im Bericht oben angeheftet werden.

Eine Stelle wird hervorgehoben, wenn sie erreichbar ist und mehrere Vorzüge zusammenkommen.
Der Bericht nennt die Gründe bewusst nicht, er zeigt nur die Gruppe oben.

Erreichbar heißt: kein Ausschlusskriterium aus der Konfiguration (etwa Promotion verlangt), keine Pflichtsprache
außer den bekannten Sprachen, keine mehrjährige Erfahrung, keine Daueranzeige und keine Stelle aus einem früheren Lauf.

Vorzüge (Punkte):
- Gehalt im oberen Viertel dieses Laufs (2 Punkte). Stundenlöhne werden nur mit Stundenlöhnen verglichen (mindestens
  25 EUR), Monatsgehälter nur mit Monatsgehältern (mindestens 2.000 EUR), weil eine Umrechnung über angenommene
  Wochenstunden Honorarstellen zu hoch bewerten würde
- Land mit sehr hoher Lebensqualität (1 Punkt), siehe HIGH_HDI
- Einstieg möglich (1 Punkt)
- Programm oder Arbeitgeber aus der DaF-Welt mit fester Struktur: DAAD, Goethe-Institut, PAD, Bundesprogrammlehrkraft (1 Punkt)
Hervorgehoben wird ab 3 Punkten, höchstens MAX_PINNED Stellen.
"""
from __future__ import annotations

import re

from .countries import country_code
from .model import Job
from . import requirements as req
from .requirements import salary_numbers

# Länder mit einem Human Development Index von mindestens 0,900 laut UNDP, Human Development Report 2026,
# Statistical Annex, Tabelle 1 (Werte für 2025, veröffentlicht am 1.12.2026):
# https://hdr.undp.org/sites/default/files/2026_HDR/HDR26_Statistical_Annex_HDI_Table.pdf
HIGH_HDI = {
    "IS", "NO", "CH", "HK", "DK", "DE", "SE", "AU", "NL", "BE", "IE", "FI", "AE", "SG", "KR", "GB", "NZ", "US",
    "CA", "LU", "LI", "MT", "SI", "CY", "JP", "AT", "ES", "FR", "AD", "SA", "IT", "PL", "GR", "IL", "BH", "CZ", "EE",
}
STRUCTURED = re.compile(r"\bdaad\b|goethe|\bpad\b|fremdsprachenassist|bundesprogrammlehrkraft|\bbplk\b|lehrassistenz", re.I)
MIN_GOOD_PAY = {"m": 2000.0, "h": 25.0}  # EUR im Monat, EUR pro Stunde
MAX_PINNED = 12
POINTS_NEEDED = 3


def pay_eur(posting: Job, rates: dict | None) -> tuple[float, str] | None:
    """Höchster Betrag in Euro, als ("m", Monatsbetrag) oder ("h", Stundenlohn), ohne Stunden in Monate umzurechnen."""
    pay = salary_numbers(posting.salary, f"{posting.country} {posting.place} {posting.source}")
    if not pay:
        return None
    amount = pay["bis"] or pay["von"]
    table = (rates or {}).get("rates") or {}
    if pay["w"] != "EUR":
        if not table.get(pay["w"]):
            return None
        amount = amount / table[pay["w"]]
    if pay["e"] in ("std", "ue"):
        return amount * (4 / 3 if pay["e"] == "ue" else 1), "h"
    factor = {"monat": 1, "jahr": 1 / 12, "woche": 52 / 12}.get(pay["e"])
    return (amount * factor, "m") if factor else None


# Schuldienst: Deutsch als Schulfach an Regelschulen und entsandte Lehrkräfte setzen ein Lehramt voraus
SCHOOL_SERVICE = re.compile(r"grundschul\w*|primarstufe|sekundarstufe|\bsek\.?\s?(i|1|ii|2)\b|gymnasi\w*|realschul\w*|"
                            r"gesamtschul\w*|oberschul\w*|gemeinschaftsschul\w*|stadtteilschul\w*|sekundarschul\w*|"
                            r"förderschul\w*|mittelschul\w*|hauptschul\w*|regionalschul\w*|volksschul\w*|primarschul\w*|"
                            r"secondary|primary|"
                            r"\b(myp|dp|gcse|a-level)\b|trainee teacher|head of german|\bmfl\b|\b(adlk|bplk|dolk)\b|"
                            r"\b[12]e\s+gr\b|\b[12]e[\s-]*graads?\b|eerstegraads|tweedegraads|schooljaar|school year|school district|"
                            r"(high|middle|elementary) school|"
                            r"\bk-?12\b|classroom teacher|\bqts\b|teacher\b.{0,12}\b20\d\d\s?[-/]\s?(20)?\d\d\b", re.I)
# Fächer, die es nur an allgemeinbildenden Schulen gibt, und zwei Schulfächer im Titel ("Deutsch und Englisch")
SCHOOL_SUBJECTS = re.compile(r"gesellschaftslehre|sachunterricht|arbeitslehre|wirtschaft-arbeit-technik|\bWAT\b|"
                             r"geisteswissenschaftlichem\s+beifach|\bbeifach\b|"
                             r"\bdeutsch\b\s*(?:und|oder|und/oder|,|/)\s*(?:englisch|französisch|mathematik|geschichte|politik|"
                             r"sport|religion|ethik|kunst|musik|biologie|erdkunde|geographie|latein|spanisch|informatik)", re.I)
# Arbeitgeber: Schulbehörden und allgemeinbildende Schulen. Sprach-, Volkshoch-, Hoch- und Musikschulen zählen nicht.
SCHOOL_EMPLOYER = re.compile(r"schulamt|schulbehörde|kultusministerium|bildungsministerium|landesschulbehörde|"
                             r"(?<!sprach)(?<!volkshoch)(?<!hoch)(?<!musik)(?<!fahr)(?<!tanz)(?<!kunst)(?<!abend)"
                             r"(?<!fach)(?<!berufsfach)(?<!berufs)(?<!pflege)schule\b|gymnasium|"
                             r"(grund|real|gesamt|gemeinschafts|stadtteil|sekundar|förder|ober|mittel|haupt)schule", re.I)
# Allgemeinbildende Schulen in Tschechien, der Slowakei, Polen, Ungarn, Rumänien, Kroatien und Estland. Frankreich fehlt hier mit Absicht:
# Dort vertreten auch Lehrkräfte ohne Staatsprüfung an Schulen.
SCHOOL_EMPLOYER_ABROAD = re.compile(r"\bgymnázium|\bzáklad(?:ní|ná)\s+škola|\bspojená\s+škola|\bszkoł\w+\s+podstawow\w+|\bliceum\b|\bgimnázium|"
                                    r"\báltalános\s+iskola|\bliceul\b|\bșcoala\b|\bosnovna\s+škola|gümnaasium|põhikool", re.I)
# Assistenz, Nachhilfe, Praktika und Klassen für neu Zugewanderte verlangen kein Lehramt, außer die Anzeige sagt es
NOT_TEACHER = re.compile(r"assist\w*|nachhilfe|lernbegleit\w*|betreu\w*|praktik\w*|intern\b|internship|hospitation|"
                         r"teamer|educator|quereinst\w*|seiteneinst\w*|" + req.NEWCOMER_CLASS, re.I)
# Deutschkurse für Erwachsene. "Deutschtrainer" und "Kursleitung Deutsch" sind DaF, auch ohne das Wort (Sprachinstitut in Wien, 28.12.2026)
DAF_WORD = re.compile(r"\bdaf\b|\bdaz\b|als\s+(fremd|zweit)sprache|fremd-\s*und\s*zweitsprache|foreign language|"
                      r"integrationskurs\w*|berufssprachkurs\w*|\bbsk\b|\bolk\b|ortslehrkr\w*|sprachkurs\w*|"
                      r"\bdeutsch-?\s?(?:trainer|kurs|coach)\w*|\bsprach-?(?:trainer|coach)\w*|\bkursleit\w*", re.I)
# Redaktionen von Schulbuchverlagen nennen im Titel die Schulform ("Redakteur Grundschule", Raabe in Stuttgart)
EDITORIAL_ROLE = re.compile(r"redakt\w*|\blektor\w*|\bautor\w*|volont\w*", re.I)
# Niederlande und Belgien: Lehrkräfte an Schulen brauchen eine Lehrbefähigung (bevoegdheid, pedagogisch diploma)
TEACHER_TITLE = re.compile(r"lehrer\w*|lehrkr\w*|teacher|\bfachlehr\w*", re.I)
SCHOOL_TEACHER_NL = re.compile(r"\b(docent|leraar|lerares|leerkracht)\b", re.I)
SCHOOL_WORDS_NL = re.compile(r"\b(vmbo|havo|vwo|mavo|lyceum|gymnasium|atheneum|scholengemeenschap|scholengroep|"
                             r"voortgezet\s+onderwijs|secundair\s+onderwijs|middelbare\s+school|basisschool|"
                             r"praktijkonderwijs|onderbouw|bovenbouw|lerarenopleiding|leerlingen|scholieren|scholen|"
                             r"onze\s+school|freinetonderwijs|school)\b", re.I)
PROFESSOR = re.compile(r"profess(or|ur)\w*|tenure|habilitation|\bpostdoc\w*|postdoctoral|\blecturer\b", re.I)
LOCAL_ONLY = "Arbeitserlaubnis vor Ort nötig"  # Anzeige nimmt nur Bewerbungen mit bestehender Arbeitserlaubnis im Land
# EU, EWR und Schweiz: Arbeiten ohne eigene Erlaubnis
FREE_MOVEMENT = {"DE", "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
                 "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "CH"}
YEARS = re.compile(r"(\d+) Jahr")


TITLE_LANGUAGE_ROLE = re.compile(r"linguist\w*|annotat\w*|transcri\w*|transkri\w*|\brater\b|evaluator|writer|editor|"
                                 r"specialist|native speaker|muttersprachler\w*|übersetz\w*|translat\w*|redakt\w*|texter", re.I)


def required_languages(s: Job) -> list[str]:
    """Pflichtsprachen der Anzeige außer Deutsch, dazu die Sprache des Anzeigentexts (eine Anzeige auf Spanisch verlangt
    Spanisch). Bei DaF-Stellen keine: unterrichtet wird auf Deutsch, die Landessprache ist dort keine Voraussetzung."""
    if "daf" in s.areas:
        return []
    names = [entry.split(" ")[0] for entry in s.languages if "Pflicht" in entry]
    # Arbeitssprache im Titel: "Data Linguistic with Dutch", "Content Writer (English & Malayalam)"
    if TITLE_LANGUAGE_ROLE.search(s.title):
        names += [n for n, p in req.LANGUAGE_PATTERNS.items() if n != "Landessprache" and p.search(s.title)]
    ad = req.LANGUAGE_OF_CODE.get(s.ad_language, "")
    return [n for n in dict.fromkeys(names + [ad]) if n and n not in ("Deutsch", "Landessprache")]


# Deutsche Stellentitel: Geschlechterangabe (m/w/d) oder gegenderte Endung (Redakteur:in, Lektor*in, LehrerIn)
GERMAN_TITLE = re.compile(r"\b[mwdMWD]\s*[/|I]\s*[mwdMWD](?:\s*[/|I]\s*(?:[mwdMWD]|div))?\b|\w(?::|\*|_)in(?:nen)?\b|[a-zäöü]In(?:nen)?\b|"
                          r"/-in\b|\b(?:[Ff]ür|und|mit|im|der|die|das|Mitarbeiter\w*|Stelle)\b|^\w*(?:ung|keit|schaft|spezialist|manager)\*")


def page_languages(s: Job) -> list[str]:
    """Sprachen, die man für die Stelle braucht, zum Abgleich mit "Das bringe ich mit" auf der Seite: die Pflichtsprachen und die Sprache der Anzeige, hier auch
    Deutsch, damit sich deutschsprachige Stellen gezielt wählen lassen. DaF-Stellen gelten als Deutsch: unterrichtet wird
    auf Deutsch, die Landessprache ist keine Voraussetzung (im Lauf fallen sie deshalb nie wegen der Sprache heraus).
    Ohne erkannte Sprache gilt bei Stellen in Deutschland, Österreich und Liechtenstein Deutsch."""
    if "daf" in s.areas:
        return ["Deutsch"] + [name for name in ("Schweizerdeutsch", "Gebärdensprache") if req.LANGUAGE_PATTERNS[name].search(s.title)]
    # ohne gelesenen Anzeigentext: Sprache von Titel und Kurztext
    language = s.ad_language or req.text_language(f"{s.title}. {s.context}") or (
        "de" if GERMAN_TITLE.search(s.title) or s.source.startswith("Arbeitsagentur") else "")
    german = language == "de" or any(entry.startswith("Deutsch") and "Pflicht" in entry for entry in s.languages)
    others = required_languages(s)
    if not german and not others and not language and country_code(s) in ("DE", "AT", "LI"):
        german = True
    return (["Deutsch"] if german else []) + others


# Stufe laut Titel: Leitung und Seniorstellen verlangen Berufserfahrung, auch wenn die Anzeige keine Jahre nennt.
# Eine Kurs-, Gruppen- oder Seminarleitung unterrichtet und führt niemanden, sie zählt nicht als Leitung.
TEACHING_LEAD = re.compile(r"\b(?!(?:fach|arbeits|projekt|nachwuchs|forschungs)gruppen)[\w-]*(?:kurs|gruppen|seminar|workshop|übungs|spiel|sprach\w*)[- ]?leit(?:er|ung|end)\w*", re.I)
SENIOR_TITLE = re.compile(r"\bsenior\b|\bsr\b\.?|\blead\b(?!\s+gen)|\bhead\s+of\b|\bdirector\b|\bprincipal\b|\bchief\b|\bvice\s+president\b|\bvp\b|"
                          # jede Leitung, aber nicht Begleitung, Anleitung, Einleitung, Weiterleitung ...
                          r"\b(?:\w+[- ]?)?leiter(?:/?-?in|:in|\*in|_in)?\b|(?<!\w)(?:\w+(?<!beg)(?<!an)(?<!ein)(?<!weiter)(?<!über)(?<!\bzu)(?<!\bab)(?<!\bum)(?<!\bher))?leitung\b|"
                          r"\bteamlead\b|\bchefredakt\w*|\bdirecteur|\bdirectrice|\bresponsable\b|\bjefe\b|\bgerente\b", re.I)
INTERN_TITLE = re.compile(r"praktik(?:um|a|ant)\w*|\bintern(?:ship)?\b|\bstagiaires?\b|\bstage\b|\bprácticas\b|\bbecari[oa]\b|\btirocinio\b|\best[áa]gio\b", re.I)
JUNIOR_TITLE = re.compile(r"\bjunior\b|\bjr\b\.?|\btrainee\w*|volont[äa]r\w*|volontariat|assistenz\b|\bassistant\b(?!\s+(?:prof|director|manager|head|lecturer|principal))|"
                          r"berufseinst\w*|\beinsteiger\w*|quereinst\w*|absolvent\w*|entry[- ]level|\bgraduate\b", re.I)
MID_TITLE = re.compile(r"\bmid[- ]?level\b|\bintermediate\b|\bexperienced\b|\b(?:berufs)?erfahrene?[rn]?\b|\w*verantwortliche?[rn]?\b|\bIII?\b", re.I)


def career_level(title: str) -> str:
    """"senior", "mid", "junior", "intern" (Praktikum) oder leer. "Junior" geht vor ("Junior Team Lead")."""
    title = title or ""
    if INTERN_TITLE.search(title) and not re.search(r"volont", title, re.I):
        return "intern"
    if JUNIOR_TITLE.search(title):
        return "junior"
    if SENIOR_TITLE.search(TEACHING_LEAD.sub(" ", title)):
        return "senior"
    return "mid" if MID_TITLE.search(title) else ""


# Studentenjobs setzen eine Einschreibung voraus
STUDENT_JOB = re.compile(r"werkstudent\w*|\bstud\.\s+(?:aushilf|hilfskr|mitarbeit)\w*|werkstudium|pflicht\W{0,3}praktik\w*|praxissemester|working\s+student|student\s+(?:assistant|worker|employee|job)\b|"
                         r"studentische\w*(?:[:*_/]\w*)?\s+(?:hilfskr\w*|mitarbeit\w*|aushilf\w*|beschäftig\w*)|\bhilfskraft\b|\bhiwi\b|\bstudienassistent(?:\*?in|:in|innen)?\b|"
                         r"\b(?:(?:neben)?jobs?|praktikum|praktika|praxisjahr)\s+für\s+(?:studierende|student)\w*|jobstudent|studentenjob|studentermedhjælper|bijbaan\s+student|student\s+bijbaan", re.I)
ENROLLMENT = "Einschreibung nötig"
# In Frankreich gibt es ein "stage" nur mit einer Vereinbarung der Hochschule (convention de stage)
FRENCH_INTERNSHIP = re.compile(r"\bstages?\b|\bstagiaires?\b", re.I)


def needs_teaching_license(posting: Job) -> bool:
    """Verlangt die Stelle ein Lehramt? DaF-Stellen (DaF, DaZ, Integrations- und Sprachkurse) nie, auch wenn die
    Anzeige ein Lehramt nennt. Sonst: laut Anzeige, als Lehrkraft an einer allgemeinbildenden Schule (Titel, Fächer,
    Arbeitgeber) oder an einer Schule in den Niederlanden oder Belgien. Berufliche Schulen, Assistenz, Nachhilfe und
    Praktika nur, wenn die Anzeige es verlangt."""
    title = posting.title
    if DAF_WORD.search(title):
        return False
    if "Lehramt/Lehrbefähigung" in posting.requirements:
        return True
    if NOT_TEACHER.search(title) or EDITORIAL_ROLE.search(title) and not TEACHER_TITLE.search(title):
        return False
    if SCHOOL_SERVICE.search(title) or (TEACHER_TITLE.search(title) and SCHOOL_SUBJECTS.search(title)):
        return True
    if TEACHER_TITLE.search(title) and SCHOOL_EMPLOYER.search(posting.employer or ""):
        return True
    if "daf" in posting.areas and SCHOOL_EMPLOYER_ABROAD.search(posting.employer or ""):
        return True
    return bool(SCHOOL_TEACHER_NL.search(title)
                and SCHOOL_WORDS_NL.search(f"{title}\n{posting.employer}\n{posting.description}"))


def hurdles(posting: Job, cfg: dict) -> list[str]:
    """Was der Anzeige nach fehlt. Leer heißt: nichts Erkennbares spricht gegen eine Bewerbung."""
    known = {x.lower() for x in (cfg.get("languages") or ["Englisch"])}
    blocked = list(cfg.get("exclude_requirements") or ["Promotion"])
    found = [r for r in blocked if r in posting.requirements]
    if posting.level == "Postdoc/Promotion verlangt" or PROFESSOR.search(req.without_courtesy_title(posting.title)):
        if "Promotion" in blocked and "Promotion" not in found:
            found.append("Promotion")
    if "Lehramt/Lehrbefähigung" in blocked and "Lehramt/Lehrbefähigung" not in found and needs_teaching_license(posting):
        found.append("Lehramt/Lehrbefähigung")
    if "Master/Staatsexamen" in blocked and "Master/Staatsexamen" not in found and posting.level == "Master":
        found.append("Master/Staatsexamen")
    # Arbeitserlaubnis: in EU, EWR und der Schweiz für Deutsche kein Hindernis, anderswo schon
    if LOCAL_ONLY in posting.requirements:
        found.append(LOCAL_ONLY)
    elif "Arbeitserlaubnis nötig" in posting.requirements and country_code(posting) not in FREE_MOVEMENT:
        found.append("Arbeitserlaubnis nötig")
    for name in required_languages(posting):
        if name.lower() not in known:
            found.append(f"{name} Pflicht")
    if ENROLLMENT in posting.requirements or STUDENT_JOB.search(posting.title) or country_code(posting) == "FR" and FRENCH_INTERNSHIP.search(posting.title):
        found.append(ENROLLMENT)
    for r in posting.requirements:
        m = YEARS.match(r)
        if m and int(m.group(1)) >= 3:
            found.append(f"{m.group(1)} Jahre Erfahrung")
    return found


def reachable(posting: Job, cfg: dict) -> bool:
    blocked = set(cfg.get("exclude_requirements") or ["Promotion"])
    if blocked & set(posting.requirements) or posting.level == "Postdoc/Promotion verlangt":
        return False
    if hurdles(posting, cfg):
        return False
    if "Erfahrung verlangt" in posting.hints or "Daueranzeige" in posting.hints or posting.from_run:
        return False
    years = re.match(r"(\d+) Jahr", next((r for r in posting.requirements if "Jahr" in r), ""))
    return not (years and int(years.group(1)) >= 3)


def mark(postings: list[Job], rates: dict | None, cfg: dict | None = None) -> None:
    """Setzt hurdles bei allen Stellen und highlight bei den besten erreichbaren."""
    cfg = cfg or {}
    for s in postings:
        s.hurdles = [] if s.areas == ["summer_schools"] else hurdles(s, cfg)
    by_kind: dict[str, list[float]] = {"m": [], "h": []}
    for s in postings:
        p = pay_eur(s, rates)
        if p:
            by_kind[p[1]].append(p[0])
    good_pay = {}
    for kind, values in by_kind.items():
        values.sort()
        quartile = values[int(len(values) * 0.75)] if len(values) >= 4 else 0
        good_pay[kind] = max(MIN_GOOD_PAY[kind], quartile)
    scored = []
    for s in postings:
        s.highlight = False
        if s.always_show or s.areas == ["summer_schools"] or not reachable(s, cfg):
            continue
        pay = pay_eur(s, rates)
        points = 2 * bool(pay and pay[0] >= good_pay[pay[1]]) + (country_code(s) in HIGH_HDI) \
            + ("Einstieg möglich" in s.hints) + bool(STRUCTURED.search(f"{s.source} {s.title}"))
        if points >= POINTS_NEEDED:
            scored.append((points, s.score_points, s))
    for _, _, s in sorted(scored, key=lambda x: (-x[0], -x[1]))[:int(cfg.get("max", MAX_PINNED))]:
        s.highlight = True


def mark_by_field(postings: list[Job], rates: dict | None, cfg: dict | None = None) -> None:
    """Wie mark, aber je Fachgebiet für sich: Die Kulturgeographie nimmt der Linguistik keine angehefteten Plätze weg
    und verschiebt nicht die Gehaltsschwelle. Stellen mit Bereichen aus beiden Fachgebieten zählen zur Linguistik."""
    from .filters import field_of
    geo = [s for s in postings if s.areas and all(field_of(a) == "geo" for a in s.areas)]
    ids = {id(s) for s in geo}
    mark([s for s in postings if id(s) not in ids], rates, cfg)
    if geo:
        mark(geo, rates, cfg)
