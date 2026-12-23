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


def test_required_heading_after_a_preferred_heading_counts_again():
    text = "**Preferred Qualifications** * Experience in Canva **Minimum Qualifications** * Master's degree in German"
    assert MASTER in req.requirements(text)


@pytest.mark.parametrize("salary, text, asked", [
    ("TV-L E13", "Wir suchen eine Koordination mit abgeschlossenem Hochschulstudium.", True),
    ("TVöD E13", "Abgeschlossenes Hochschulstudium (Bachelor oder Master) erforderlich.", False),
    ("TV-L E11", "Abgeschlossenes Hochschulstudium.", False),
    ("TV-L E9b", "Abgeschlossenes Hochschulstudium.", False),
    ("4.500 € pro Monat", "Abgeschlossenes Hochschulstudium.", False),
])
def test_pay_group_13_means_master(salary, text, asked):
    s = Job(source="t", title="Koordination Öffentlichkeitsarbeit", url="https://a.de/1", salary=salary)
    facts.from_text(s, text, True)
    assert (MASTER in s.requirements) is asked


def test_french_internship_for_master_students_needs_enrollment():
    found = req.requirements("Vous préparez un Master (M1 ou M2) et vous cherchez un stage de 6 mois.")
    assert "Einschreibung nötig" in found and MASTER not in found
