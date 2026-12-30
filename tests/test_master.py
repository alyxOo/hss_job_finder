"""Wann verlangt eine Anzeige einen Master? Beispiele aus den Anzeigen des Laufs vom 22.12.2026."""
import pytest
from hss_job_finder import facts, requirements as req
from hss_job_finder.model import Job

MASTER = "Master/Staatsexamen"


@pytest.mark.parametrize("text", [
    "Einen Master, Magister oder ein Universitätsdiplom in Sprachwissenschaft",
    "* Master in Germanistik * Alternativ Lehramt Gymnasium",
    "Sie verfügen über ein wissenschaftliches Hochschulstudium (Master- oder vergleichbarer Abschluss) im Bereich Deutsch als Fremdsprache",
    "ein abgeschlossenes Hochschulstudium (M.A.) in einem geistes-, kultur- oder sozialwissenschaftlichen Fach",
    "* You have a master's or doctoral degree in learning design",
    "Education: Master's degree in German; OR Bachelor's degree in German AND Master's degree in another language",
    "**Formation exigée** Bac+5 (Master) obligatoire, dans un domaine directement en lien",
    "* Master 2 en ingénierie pédagogique ou expérience équivalente",
    "**Master of Hospital Administration (MHA) – Mandatory.**",
    "Masterabschluss oder Staatsexamen in Germanistik",
    # Entgeltordnung TV-L, Protokollerklärung Nr. 1: "wissenschaftliche Hochschulbildung" heißt Master, Diplom oder Staatsexamen
    "eine abgeschlossene wissenschaftliche Hochschulbildung in Germanistik",
    "abgeschlossenes wissenschaftliches Hochschulstudium im Fach Deutsch als Zweitsprache",
])
def test_master_is_required(text):
    assert MASTER in req.requirements(text)


@pytest.mark.parametrize("text", [
    "You'll be a master of context as you skilfully address these customer inquiries.",
    "In 1916, skillful master perfumers created a new fresh, refined and modern fragrance.",
    "Generate, revise, and manage Upstream Master Production Records (MPRs)",
    "applying controlled vocabulary to contextualize our master and reference data",
    "You master CapCut, Edits, Canva or equivalent.",
    "from the British Arts & Craft masters to the whimsical world of animation",
    "para marketing.master@example.pt com o assunto",
    "TF1 (« HPI » ou « Master Crimes ») France 2",
    "You will conform, version, master and quality-check marketing assets",
    "If you're a master at turning complex topics into clear copy",
    "we will face challenges, master them and grow beyond our individual limits",
    "Mold-Masters ( www.example.com ) is a leading global supplier",
    "Pflege und Aktualisierung von Kampagnensoftware & Master-Files (Commercial File)",
    "Experience managing content versioning from global masters to locally adapted versions",
    # nur gewünscht: die Überschrift davor sagt es
    "**Preferred Qualifications** * Master's degree in Instructional Design or related field * Experience",
    "*Preferred Qualifications** ============================ * Master's degree. * Knowledge of military culture",
    "Nice-to-haves * Master’s degree in a related field.",
    # Bachelor reicht
    "Abgeschlossenes Hochschulstudium (B. A. / M.A. / Diplom) mit Fachbezug DaF",
    "A recognized Bachelor's or Master's degree in German Language",
    "abgeschlossenes wissenschaftliches Hochschulstudium (mindestens Bachelor) in Germanistik",
    "Une formation de Bac+3 à Bac+5 en communication",
    # eine von mehreren Möglichkeiten
    "Hochschulstudium (Germanistik, DaF, DaZ Lehramt – 1. und 2. Staatsexamen oder Literaturwissenschaften oder Pädagogik o. ä.) oder Vergleichbares",
    # ein geisteswissenschaftliches Studium ist keine "wissenschaftliche Hochschulbildung"
    "Ein abgeschlossenes geisteswissenschaftliches Studium",
])
def test_master_is_not_required(text):
    assert MASTER not in req.requirements(text)


@pytest.mark.parametrize("text", [
    # Durchsicht am 30.12.2026: Der Satz nennt weiter vorn den Bachelor, ein Staatsexamen nur als Beispiel oder verneint es
    "**Ihr Profil:**\n* Einen Bachelor/Master/Magister in DaF/DaZ oder die Lehrbefähigung (1. und 2. Staatsexamen) für das Fach Deutsch.\n* Begeisterung",
    "¿ Abgeschlossenes Studium und/oder Lehramtsprüfung in Deutsch, DaF/DaZ, Pädagogik, Sprachen oder eine vergleichbare, in Österreich anerkannte Qualifikation (z. B. Master of Education) ¿ Teamfähigkeit",
    "* Quereinstieg ist möglich (kein Staatsexamen notwendig)\n* Volle Bezahlung aller AG-Stunden",
    "· Abgeschlossenes Hochschulstudium (z.B. Germanistik, Staatsexamen Deutsch, Lehramt für Schulen, Pädagogik) · Zulassung als Lehrkraft",
    "* VŠ vzděláním (diplom z oboru výhodou), případně SŠ vzděláním s odpovídající praxí ve výuce,",
])
def test_master_is_not_asked_when_the_whole_sentence_is_read(text):
    assert MASTER not in req.requirements(text)


@pytest.mark.parametrize("text", [
    "* Bachelorabschluss\n* Abgeschlossenes Masterstudium der Linguistik",
    "* Abgeschlossenes Hochschulstudium (Master, Diplom oder Magister) der Germanistik",
    "* A recognized professional teaching qualification, such as a Master's in Education, PGCE, PGDE or equivalent, is required.",
])
def test_master_in_its_own_sentence_still_counts(text):
    assert MASTER in req.requirements(text)


def test_required_heading_after_a_preferred_heading_counts_again():
    text = "**Preferred Qualifications** * Experience in Canva **Minimum Qualifications** * Master's degree in German"
    assert MASTER in req.requirements(text)


@pytest.mark.parametrize("salary, text, asked", [
    ("TV-L E13", "Wir suchen eine Koordination mit abgeschlossenem Hochschulstudium.", True),
    ("TVöD E13", "Abgeschlossenes Hochschulstudium (Bachelor oder Master) erforderlich.", False),
    ("TV-L E11", "Abgeschlossenes Hochschulstudium.", False),
    ("TV-L E9b", "Abgeschlossenes Hochschulstudium.", False),
    ("4.500 € pro Monat", "Abgeschlossenes Hochschulstudium.", False),
    ("Besoldung A14", "Abgeschlossenes Hochschulstudium.", True),
    ("Besoldung A13", "Abgeschlossenes Hochschulstudium.", True),
    ("Besoldung A13", "Laufbahn des gehobenen Dienstes, abgeschlossenes Hochschulstudium.", False),
    ("Besoldung A11", "Abgeschlossenes Hochschulstudium.", False),
])
def test_pay_group_13_means_master(salary, text, asked):
    s = Job(source="t", title="Koordination Öffentlichkeitsarbeit", url="https://a.de/1", salary=salary)
    facts.from_text(s, text, True)
    assert (MASTER in s.requirements) is asked


def test_french_internship_for_master_students_needs_enrollment():
    found = req.requirements("Vous préparez un Master (M1 ou M2) et vous cherchez un stage de 6 mois.")
    assert "Einschreibung nötig" in found and MASTER not in found


@pytest.mark.parametrize("text", [
    "* Msc degree in Technical Writing, Translation, English/Linguistics, or related field.",
    "* MSc or more advanced degree in a technical field",
    "* Formation Bac +4/5 en communication, journalisme ou relations publiques",
    "* erfolgreich abgeschlossenes Hochschulstudium (Diplom, Magister, Master oder vergleichbar - ausgenommen mit einem Bachelorgrad), vorzugsweise in den Geisteswissenschaften",
])
def test_master_in_other_words(text):
    assert MASTER in req.requirements(text)


@pytest.mark.parametrize("text", [
    "* BSc/MSc in Communication Science",
    "* Formation Bac+3 à Bac+5 en communication",
    "* Formation Bac+3/4 en marketing",
])
def test_bachelor_is_enough_in_other_words(text):
    assert MASTER not in req.requirements(text)


def master_of(title, text, salary=""):
    s = Job(source="Seiten", title=title, url="https://example.org/1", salary=salary, areas=["humanities"])
    facts.from_text(s, text, True)
    return MASTER in s.requirements


def test_senior_civil_service_needs_a_master():
    """Höherer Dienst und vierte Qualifikationsebene (Bayern) setzen einen Master voraus, wenn die Anzeige keinen Bachelor nennt."""
    assert master_of("Pressereferent (m/w/d) der 4. Qualifikationsebene", "Abgeschlossenes Hochschulstudium im Medienbereich.")
    assert master_of("Referent", "Sie erfüllen die laufbahnrechtlichen Voraussetzungen für den höheren nichttechnischen Verwaltungsdienst.")
    assert master_of("Leitung", "Laufbahngruppe 2, 2. Einstiegsamt des allgemeinen nichttechnischen Verwaltungsdienstes")
    assert not master_of("Sachbearbeitung", "Laufbahngruppe 2, erstes Einstiegsamt. Abgeschlossenes Bachelorstudium der Kulturwissenschaften.")
    assert not master_of("Referent", "Hochschulstudium. Der Aufstieg in den höheren Dienst ist mit einem Bachelor nicht möglich.")


def test_teaching_posts_at_universities_need_a_master():
    assert req.level("Lehrkraft für besondere Aufgaben (m/w/d) Englische Linguistik", "Abgeschlossenes Hochschulstudium", ["Hochschulabschluss"]) == "Master"
    assert req.level("Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremdsprache", "", []) == "Master"


@pytest.mark.parametrize("text", [
    # Phorms, 30.12.2026
    "Opportunities to enter the profession without a German state teaching examination (Staatsexamen)",
    # inlingua: eine von mehreren Möglichkeiten ist ein Hochschulabschluss ohne nähere Stufe
    "• Ein abgeschlossenes wissenschaftliches Hochschulstudium im Bereich Deutsch als Fremdsprache (in Deutschland erworben) oder\n• einen Hochschulabschluss in Germanistik und ein "
    "anerkanntes Hochschulzertifikat DAF/DAZ oder\n• ein erfolgreich abgelegtes 2. Staatsexamen Deutsch oder moderne Fremdsprachen",
])
def test_another_way_without_a_master(text):
    found = req.findings(text)
    assert "Master/Staatsexamen" not in found and "Lehramt/Lehrbefähigung" not in found


@pytest.mark.parametrize("text", [
    "• Master in Germanistik oder ein vergleichbarer Hochschulabschluss",
    "• abgeschlossenes wissenschaftliches Hochschulstudium (Master) oder ein gleichwertiger Hochschulabschluss",
])
def test_an_equal_degree_is_still_a_master(text):
    assert "Master/Staatsexamen" in req.findings(text)


@pytest.mark.parametrize("text, asked", [
    ("- verfügen über ein Hochschulstudium (mind. MA) - beherrschen die deutsche Sprache einwandfrei", True),  # Universität, 30.12.2026
    ("• Abgeschlossenes Hochschulstudium (MA) in Germanistik", True),
    ("• MA-Abschluss in Linguistik", True),
    ("• Abgeschlossenes Studium, mindestens MA", True),
    ("• Abgeschlossenes Hochschulstudium (BA oder MA)", False),
    ("• aufrechtes BA/MA-Studium der Publizistik", False),
    ("• abgeschlossenes Studium (MA/BA)", False),
    ("Wir sind ein Verlag mit 200 MA und suchen Verstärkung für unser Lektorat", False),
    ("Location: Boston, MA. Bachelor's degree in Linguistics", False),
    # Flying Teachers, 30.12.2026: Ein Bachelor genügt laut demselben Listenpunkt
    ("• Abgeschlossenes Lehramtsstudium oder Masterabschluss bevorzugt; Bewerbungen mit Bachelorabschluss sind ebenfalls willkommen", False),
    ("• Masterabschluss bevorzugt", False),
    ("• Masterabschluss in Linguistik; Erfahrung bevorzugt", True),
    ("• ein abgeschlossenes wissenschaftliches Hochschulstudium bevorzugt im Bereich Journalismus", True),
])
def test_the_short_form_of_the_masters_degree(text, asked):
    assert (MASTER in req.requirements(text)) is asked
