"""Was unter einer Überschrift wie "Wünschenswert:" oder "Wir bieten:" steht, ist nicht verlangt. Bei 70 von 2.700 Anzeigen vom 30.12.2026
galt ein Wunsch als Voraussetzung."""
import pytest

from hss_job_finder import highlights, qualifications, requirements as req
from hss_job_finder.clauses import demanded, wishes
from hss_job_finder.filters.degrees import degree_asked
from hss_job_finder.model import Job

AD = """Ihr Profil:

• Abgeschlossenes Studium der Germanistik
• Sehr gute Deutschkenntnisse

{heading}

• Zulassung für Berufssprachkurse
• Mehrjährige Berufserfahrung in der Erwachsenenbildung
• Sehr gute Englischkenntnisse
• telc-Prüferlizenz

Wir bieten:

• Ein Volontariat in unserer Redaktion"""


@pytest.mark.parametrize("heading", [
    "Wünschenswert:", "**Wünschenswert**", "Wünschenswert", "Wünschenswert, aber nicht vorausgesetzt:", "Von Vorteil sind:", "Darüber hinaus sind folgende Kompetenzen wünschenswert:",
    "Folgende Qualifikationen sind von Vorteil", "Nice-to-have:", "### Nice to have", "Preferred Qualifications", "Das wäre schön, ist aber kein Muss", "Wir freuen uns, wenn Sie:",
    "Besonders freuen wir uns über", "Pluspunkte sammelst du mit:", "Darüber hinaus bringen Sie idealerweise mit:", "• Wünschenswerte Voraussetzungen:", "Costituiscono un plus",
])
def test_a_heading_for_wishes(heading):
    text = AD.format(heading=heading)
    assert "Berufssprachkurse" not in demanded(text) and "telc-Prüferlizenz" in wishes(text)
    assert "Germanistik" in demanded(text) and "Volontariat" not in demanded(text) + wishes(text)
    assert qualifications.asked(text, "Lehrkraft Deutsch als Fremdsprache") == {}
    assert req.experience(text) == ""
    assert req.languages(text) == ["Englisch (von Vorteil)"]


@pytest.mark.parametrize("heading", [
    "Das wünschen wir uns von dir:", "Das bringen Sie idealerweise mit:", "Wir freuen uns auf Sie, weil Sie", "Key Requirements & Desirables", "Auf dieses Profil freuen wir uns", "Zwingend erforderlich:",
    "Sehr gute Kenntnisse in MS Office; gute Englischkenntnisse wünschenswert",
])
def test_a_heading_for_demands(heading):
    text = AD.format(heading=heading)
    assert wishes(text).strip() == ""
    assert "Zulassung Berufssprachkurse" in qualifications.asked(text, "Lehrkraft Deutsch als Fremdsprache")
    assert req.experience(text) == "mehrjährige Erfahrung"


@pytest.mark.parametrize("heading, offered", [("Wir bieten:", True), ("**Das bieten wir Ihnen**", True), ("What we offer", True), ("Unsere Benefits", True), ("Was wir erwarten und bieten:", False), ("Ihr Profil", False)])
def test_what_is_offered_is_not_asked(heading, offered):
    text = f"Aufgaben:\n• Texte schreiben\n\n{heading}\n\n• Anerkennung Ihrer Berufserfahrung im Verlag\n• Volontariat\n\nJetzt bewerben"
    assert ("Volontariat" not in demanded(text)) is offered and "Jetzt bewerben" in demanded(text)
    assert ("Volontariat" in qualifications.asked(text, "Redaktion")) is not offered


def test_a_wish_section_without_bullets_ends_at_the_empty_line():
    text = "Ihr Profil:\nStudium der Linguistik\n\nVon Vorteil:\nBerufserfahrung im Verlag\nGrafikprogramme\n\nBerufserfahrung im Archiv ist Voraussetzung."
    assert "Archiv" in demanded(text) and "Verlag" not in demanded(text)


def test_an_item_that_ends_with_a_colon_does_not_end_the_section():
    text = "• Wünschenswerte Voraussetzungen:\n• IT-Fachkenntnisse, insbesondere mit:\n• Datenbanksystemen\n• mehrjährige Berufserfahrung im Archiv\n\nWas wir von Ihnen benötigen:\n• Lebenslauf"
    assert demanded(text).strip().startswith("• Wünschenswerte") and "Archiv" not in demanded(text) and "Lebenslauf" in demanded(text)


def test_a_wished_subject_counts_as_a_wish():
    text = "Ihr Profil:\n• Freude am Schreiben\n\nWünschenswert:\n• Abgeschlossenes Studium der Betriebswirtschaft"
    assert degree_asked(text, "ling")[0] == "other" and degree_asked(text, "ling")[2] == "wish"
    assert degree_asked("Von Vorteil:\n• Studium der Linguistik", "ling")[0] == "own"
    assert degree_asked("Ihr Profil:\n• Studium der Germanistik\n\nVon Vorteil:\n• Studium der Betriebswirtschaft", "ling")[0] == "near"


def test_a_course_from_the_title_is_open_when_the_permit_is_only_wished():
    text = "Ihr Profil:\n• Zulassung für Integrationskurse\n\nDas wäre schön:\n• Zulassung für Berufssprachkurse"
    assert "Zulassung Berufssprachkurse" not in qualifications.asked(text, "Trainer:in für Berufssprachkurse")


@pytest.mark.parametrize("text, name", [
    # Der Wunsch am Satzende gilt für alles davor, wenn "sind" oder "wären" steht oder "und" verbindet
    ("• Berufserfahrung und Fachkenntnisse in vergleichbarer Funktion und im Umgang mit Medien, Sponsoren und Publikum wären wünschenswert", ""),
    ("• mehrjährige Erfahrung und praktische Kenntnisse über Geschäftsprozesse im Bereich Marketing, Öffentlichkeitsarbeit oder Lektorat wünschenswert", ""),
    ("• Mehrjährige Berufserfahrung im Verlag, Kenntnisse in InDesign wünschenswert", "mehrjährige Erfahrung"),
    ("• Sie haben mehrjährige Berufserfahrung im Verlag, Kenntnisse in InDesign und Photoshop sind von Vorteil", "mehrjährige Erfahrung"),
])
def test_a_wish_at_the_end_of_a_sentence(text, name):
    assert req.experience(text) == name


def test_a_profile_without_a_heading_ends_the_offers():
    """Communication Manager, 30.12.2026: Das Profil steht ohne Überschrift unter "Unser Angebot"."""
    text = ("### **Unser Angebot**\n* Weiterbildung\n* Sie haben die Möglichkeit zum Homeoffice\n* Sie verfügen über mehrjährige Berufserfahrung in der Redaktion\n"
            "* Abgeschlossenes Studium der Linguistik")
    assert req.experience(text) == "mehrjährige Erfahrung" and degree_asked(text, "ling")[0] == "own"
    assert "Homeoffice" not in demanded(text)


def test_conditions_count_wherever_they_stand():
    assert "unbezahlt" in req.findings("Wir bieten:\n• Eine unentgeltliche Stelle / Volontariat\n• Obst")
    assert "Praktikum laut Anzeige" in req.findings("What we offer:\n• 6 months internship\n• Fruit")
    assert "Führerschein" not in req.findings("Wünschenswert:\n• Führerschein Klasse B")


def test_desired_skills_are_the_profile():
    assert req.experience("**Desired Skills and Experience**\n* 2-3 years digital marketing experience") == "2 Jahre Erfahrung"
