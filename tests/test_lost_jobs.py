"""Passende Stellen, die das Tool schon holte, die aber nie auf der Seite standen (Durchsicht der Rohtreffer vom 23.12.2026)."""
import pytest
import yaml

from hss_job_finder import filters as F, highlights, rules
from hss_job_finder.model import Job
from hss_job_finder.sources import pages


def areas(title, **kw):
    return set(F.areas_of(Job(source=kw.pop("source", "Indeed"), title=title, url="u", **kw)))


@pytest.mark.parametrize("title", [
    "Assistant Teacher (m/w/d) für das Fach Deutsch", "Assistenzlehrkraft Deutsch (m/w/d)", "Unterrichtsassistenz (m/w/d) Deutsch",
    "Deutsch-Koordinator:in Vorbereitungsprogramm für internationale Studienbewerber:innen (m/w/d)",
    "Sprachtrainer | DE & EN für unsere Baustellenteams | Festanstellung (m/w/d)",
    "Dozent/ Sprachdozent (w/m/d) in Präsenz für A2 Teilnehmer am Standort Düren", "Honorarkraft für Sprachförderung (m/w/d)",
    "Lehrkraft oder Quereinsteiger (m/w/d) für das Unterrichtsfach Deutsch"])
def test_teaching_german(title):
    assert "daf" in areas(title)


@pytest.mark.parametrize("title", [
    "Sprachtrainer Englisch (m/w/d)", "Sprachlehrer Spanisch (B2-Kurse)", "Sales Trainer DE & AT (m/w/d)", "Coach B2B (m/w/d)",
    "Assistant Teacher (m/w/d) für Mathematik", "Koordinator Deutschlandgeschäft (m/w/d)", "Kreditor de Sprachdozent",
    "Erzieher:in für Sprachförderung in der Kita (m/w/d)"])
def test_not_teaching_german(title):
    assert "daf" not in areas(title)


def test_assistants_for_german_need_no_teaching_licence():
    """Phorms in Erlenbach bei Heilbronn, StepStone: Unterrichtsassistenz ohne Lehramt."""
    s = Job(source="StepStone Stuttgart, deutschlehrer", title="Assistant Teacher (m/w/d) für das Fach Deutsch", url="u", place="Erlenbach")
    assert not highlights.needs_teaching_license(s)


def test_course_headings_of_a_german_school_are_jobs():
    """did deutsch-institut überschreibt die Ausschreibungen für seine Sommerkurse mit "DaF-Unterricht Augsburg (Gastfamilienkurs)"."""
    s = Job(source="did deutsch-institut, Karriere", title="DaF-Unterricht Augsburg (Gastfamilienkurs)", url="https://www.did.de/2027_AUG.pdf",
            trusted=True, require_job_word=True)
    assert F.score(s, areas=F.AREAS) and "daf" in s.areas
    assert not F.score(Job(source="did deutsch-institut, Karriere", title="Unterrichtsmaterial für Lehrkräfte", url="u", trusted=True,
                           require_job_word=True), areas=F.AREAS)


@pytest.mark.parametrize("title, wanted", [
    ("Wissenschaftliche*r Mitarbeiter*in (w/m/d) im SprachLehrLernProjekt", True),
    ("Akademische/r Mitarbeiter/in (m/w/d) Mehrsprachigkeit und Sprachbildung", True),
    ("Studentische:r Beschäftigte:r im Fachgebiet Sprachbildung", True),  # HU Berlin, 31.12.2026
    ("Fachberatung Digitalisierung und Sprachbildung", False), ("Erzieher (m/w/d) als Sprachfachkraft", False)])
def test_research_on_language_teaching_is_linguistics(title, wanted):
    assert ("linguistics" in areas(title)) is wanted


@pytest.mark.parametrize("title, wanted", [
    ("Referent (m/w/d) Integration durch Ausbildung – Kümmerer-Projekt, 50%", True), ("Projektmitarbeiter*in Integration durch Sprache", True),
    ("Referent (m/w/d) IT-Integration", False), ("Manager Integration durch Schnittstellen (m/w/d)", False)])
def test_integration_projects_are_education(title, wanted):
    assert ("education" in areas(title)) is wanted


@pytest.mark.parametrize("title, wanted", [("Multimediareporter/ Redakteur (m/w/d) in Ulm", True), ("Multimedia Editor", False)])
def test_multimedia_reporters_write(title, wanted):
    assert ("editorial" in areas(title)) is wanted


def test_a_row_ends_where_the_next_job_begins():
    """Im HTML von Börsenblatt medien.jobs steckt jede folgende Stelle in der Zeile der vorigen. Ein Volontariat bei C.H.Beck
    fiel deshalb heraus, weil in seinem Kurztext "Zahnmedizin" aus der nächsten Anzeige stand."""
    html = """<main><ul><li><a href="/job/volontariat-literatur">Volontariat Literatur, Berufsbild Lektor:in (m/w/d)</a> 07.12.2026, Verlag C.H.BECK
    GmbH & Co. KG München Redaktion <a href="/job/volontariat-literatur?merken=1">Job merken</a>
    <ul><li><a href="/job/editorial-trainee">Editorial Trainee (m/w/d) Zahnmedizin</a> 14.12.2026, Georg Thieme Verlag KG Stuttgart</li></ul></li></ul></main>"""
    found = {s.title: s for s in pages.jobs_from_links(html, "https://medienjobs.boersenblatt.net/jobs", "Börsenblatt", "/job/")}
    first = found["Volontariat Literatur, Berufsbild Lektor:in (m/w/d)"]
    assert "C.H.BECK" in first.context and "Zahnmedizin" not in first.context
    assert F.score(first, areas=F.AREAS)
    assert "Thieme" in found["Editorial Trainee (m/w/d) Zahnmedizin"].context


def test_employers_in_the_humanities_are_judged_by_the_ad():
    """Titel wie "Wiss Mitarbeiter (m/w/d) Digitales Archiv" (Literaturarchiv Marbach), "Regionalkoordination (m/w/d) für Rumänien ..."
    (ifa) oder "Akademische/r Mitarbeiter/in" (Tübingen) nennen kein Fach. Gelesen werden sie alle, auf die Seite kommen nur
    Stellen, deren Anzeige ein geisteswissenschaftliches Studium nennt."""
    listed = yaml.safe_load(open("config.yaml", encoding="utf-8"))["sources"]["pages"]["list"]
    for part in ("dla-marbach.de", "ifa-portal", "bbaw.de", "uni-tuebingen.de", "berlin-university-alliance", "jobs.tu-berlin.de", "uni-potsdam.de"):
        entries = [e for e in listed if part in e["url"]]
        assert entries and all(e["area"] == "humanities" for e in entries), part

    def shown(hum_q):
        s = Job(source="ifa Stuttgart, Jobportal", title="Regionalkoordination (m/w/d) für Rumänien, Serbien, Ungarn und die Ukraine", url="u",
                preset_area="humanities")
        assert F.score(s, areas=F.AREAS)
        s.ad_read, s.hum_q = True, hum_q
        return bool(rules.after_reading([s], set()))
    assert shown("fits") and shown("general") and not shown("")


def test_unread_geography_jobs_still_wait_when_the_page_has_another_area():
    """Die Hochschulseiten in Berlin haben jetzt den Bereich humanities. Ungelesene Stellen, die nur zur Kulturgeographie
    gehören, warten trotzdem auf das Lesen der Anzeige."""
    s = Job(source="TU Berlin, Stellenausschreibungen", title="Wiss. Mitarbeiter*in", url="u", place="Berlin", field="geo", preset_area="humanities")
    s.areas = ["geo_degree"]
    waiting = next(drops for message, drops in rules.exclusions({}) if "Kulturgeographie" in message and "warten" in message)
    assert waiting(s)
    s.preset_area = "geo_urban"
    assert not waiting(s)


@pytest.mark.parametrize("title", [
    "Lehrkräfte für Willkommensklassen (berlinweit)", "Lehrkraft (m/w/d) in einer Willkommensklasse", "Willkommensklasse: Lehrer:in gesucht (m/w/d)",
    "Lehrkraft für Vorbereitungsklassen (VKL) (m/w/d)", "Lehrkraft (m/w/d) VABO", "Pädagogische Fachkraft als Lehrkraft für die VKL-Klassen",
    "Lehrkraft Internationale Vorbereitungsklasse (IVK)", "Lehrkraft Sprachlernklasse (m/w/d)", "Lehrkraft Intensivklasse (m/w/d)",
    "Dozent (m/w/d) Alphabetisierung", "Lehrkraft Alpha-Kurse (m/w/d)", "Kursleitung Alphabetisierung und Zweitschrift (m/w/d)"])
def test_classes_for_newcomers_are_german_as_a_second_language(title):
    """Unterricht für neu Zugewanderte heißt je Bundesland anders, und im Titel steht oft weder DaF noch DaZ (Frage vom 23.12.2026)."""
    assert "daf" in areas(title)


@pytest.mark.parametrize("title", [
    "Erzieher:in für die Vorbereitungsklasse (m/w/d)", "Schulsozialarbeit Willkommensklassen (m/w/d)", "Sekretariat Willkommensschule",
    "Projektleitung Alphabetisierung und Grundbildung (m/w/d)", "Lehrkraft Vorbereitungskurs Mathematik (m/w/d)", "Dozent (m/w/d) Meistervorbereitung"])
def test_other_work_around_these_classes_stays_out(title):
    assert "daf" not in areas(title)


@pytest.mark.parametrize("title, area", [
    # Titel von Karriereseiten, die am 31.12.2026 durch den Filter fielen
    ("Deutsch Trainer (m/w/d)", "daf"), ("Lehrkraft / Dozent (m/w/d) für Integrationssprachkurse (§15 IntV.)", "daf"),
    ("Berlitz Luxemburg sucht: Sprachtrainer/innen für Luxemburgisch und Deutsch. Ich bewerbe mich!", "daf"),
    ("Prolingua, ein 1983 gegründetes Sprachenzentrum, sucht für den sofortigen Eintritt erfahrene Ausbilder in DEUTSCH, LUXEMBURGISCH und FRANZÖSISCH", "daf"),
    ("Wir suchen Dich! Unterstützung für die Sprachförderung im Teamteaching für unsere Azubis", "daf"),
    ("Sprachspezialist:in Deutsch 100 %", "language_services"),
    ("Sachbearbeiter*in (m/w/d) für den Bereich Organisation von Sprachfördermaßnahmen und Lernangeboten", "education"),
])
def test_titles_of_language_schools_that_were_lost(title, area):
    assert area in areas(title)


@pytest.mark.parametrize("title", ["Ausbilder in Deutschland (m/w/d) CNC", "Sprachtrainer/in Italienisch", "Deutsche Dozenten für Pflege", "Unterstützung für die Buchhaltung"])
def test_similar_titles_are_no_german_teaching(title):
    assert "daf" not in areas(title)
