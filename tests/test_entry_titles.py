"""Einstiegstitel, die zu Linguistik und DaF passen und bis 23.12.2026 durch die Filter fielen."""
import pytest
from hss_job_finder import filters as F
from hss_job_finder.model import Job


@pytest.mark.parametrize("title, area", [
    ("Mitarbeiter/in Kursorganisation Sprachschule (m/w/d)", "education"),
    ("Verwaltungsmitarbeiter/in Integrationskurse (m/w/d)", "education"),
    ("Sachbearbeitung Integrationskurse (m/w/d)", "education"),
    ("Hauptamtlich pädagogische Mitarbeiterin (HPM) Sprachen (m/w/d)", "education"),
    ("Fachbereichsassistenz Sprachen vhs (m/w/d)", "education"),
    ("Mitarbeiter:in Prüfungsorganisation telc", "education"),
    ("Prüfungskoordinator/in Deutsch (m/w/d)", "education"),
    ("Student Advisor Sprachschule Stuttgart", "education"),
    ("Kursmanagement Sprachkurse (m/w/d)", "education"),
    ("Sprachförderkraft (m/w/d)", "daf"),
    ("Sprachförderkraft in Kitas (m/w/d)", "daf"),
    ("Sprachassistent Deutsch in Frankreich", "daf"),
    ("Bewerter/in Deutsch-Prüfungen B1", "daf"),
    ("Dialogdesigner Chatbot (m/w/d)", "language_services"),
    ("Voice Data Specialist German", "annotation"),
])
def test_fitting_entry_titles_are_found(title, area):
    assert area in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


@pytest.mark.parametrize("title", [
    "Prüfungskoordinator klinische Studien (m/w/d)", "Prüfungsmanager Wirtschaftsprüfung (m/w/d)",
    "Kurskoordinator Pflege (m/w/d)", "Sprachassistent Entwickler (m/w/d) Embedded",
    "Leitung Sprachschule (m/w/d)", "Verwaltungsmitarbeiter/in Bürgerbüro (m/w/d)", "Vertriebsmitarbeiter Sprachschule (m/w/d)",
    "Data Specialist (m/w/d)", "Customer Support Agent German",
])
def test_other_titles_stay_out(title):
    found = set(F.areas_of(Job(source="Arbeitsagentur", title=title, url="u")))
    assert not found & {"education", "daf", "language_services", "annotation"}, found
