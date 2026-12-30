"""Stellen, die erst nach dem Lesen wegfielen, obwohl sie passen (Durchsicht vom 30.12.2026, 273 und 324 gestrichene Stellen gelesen)."""
import pytest

from hss_job_finder import filters as F, rules
from hss_job_finder.filters.degrees import degree_match
from hss_job_finder.model import Job

ALL = [a for a in F.AREAS if a not in ("computational_linguistics", "german_studies", "degree")]


def areas(title, **job):
    s = Job(source="Test", title=title, url="https://example.org/1", **job)
    return set(s.areas) if F.score(s, [], ALL) else set()


def read(title, areas, kind="", evidence="", field="ling", **job):
    return Job(source="Test", title=title, url="https://example.org/1", areas=areas, ad_read=job.pop("ad_read", True), degree_fit={field: [kind, evidence]}, **job)


@pytest.mark.parametrize("title, employer", [
    ("Volontär (m/w/d)", "BNN Badische Neueste Nachrichten Badendruck GmbH"), ("Volontäre (m/w/d)", "Neue Pressegesellschaft mbH & Co. KG"),
    ("Volontäre (m/w/d)", "BBR Brandenburgischer Rundfunk"), ("Volontäre (m/w/d)", "Schwarzwälder Bote Medienvermarktung"),
    ("Volontäre (m/w/d)", "NIEDERBAYERN TV Deggendorf"), ("Programmvolontär*innen", "NORDDEUTSCHER RUNDFUNK"), ("VolontärIn gesucht", "D R W - Verlag Weinbrenner GmbH")])
def test_trainees_at_newspapers_and_stations_belong_to_editorial(title, employer):
    assert "editorial" in areas(title, employer=employer)


def test_trainees_elsewhere_do_not():
    for title, employer in [("Wissenschaftliches Volontariat im Stadtmuseum", "Stadtverwaltung Ludwigshafen"), ("Volontär/in gesucht", "Kunstauktionshaus Schloss"),
                            ("Volontär (m/w/d)", "Museum für Medienkunst")]:
        assert "editorial" not in areas(title, employer=employer), title


def test_entry_jobs_stay_when_the_ad_names_no_subject():
    stays = lambda s: bool(rules.after_reading([s], set()))
    for title in ("Volontariat Kulturreferat", "Assistenz – Kulturvermittlung", "Mitarbeiter:in im Bereich Kulturvermittlung", "Praktikum im Buchverlag", "Pflichtpraktikum"):
        assert stays(read(title, ["humanities"])), title
    assert not stays(read("Volontariat Kulturreferat", ["humanities"], ad_read=False))  # ungelesen ist offen, was verlangt wird
    assert not stays(read("Volontariat Museum", ["humanities"], "other", "Studium der Kunstgeschichte"))
    for title in ("Bibliotheksmitarbeiter:in", "Mitarbeiter im Kassen- und Kundenservice", "Gemälderestaurator"):
        assert not stays(read(title, ["humanities"])), title


def test_shortened_subjects_and_lists_below_the_sentence():
    assert degree_match("Abgeschlossenes Studium im Bereich Kulturmanagement, Kultur- oder Medienwissenschaften", "ling")[0] == "near"
    text = "Abgeschlossenes Masterstudium in einem der folgenden Studiengänge:\n- Geschichte\n- Germanistik\n- Kunstgeschichte\n\nWir bieten Kurse in Linguistik."
    kind, evidence = degree_match(text, "ling")
    assert kind == "near" and "Germanistik" in evidence
    assert degree_match(text.replace("- Germanistik\n", ""), "ling")[0] == "other"


def dropped(s):
    return [message for message, drops in rules.exclusions({}) if drops(s)]


def test_policy_jobs_open_to_every_degree_stay_for_geography():
    for title in ("Vorstandsreferent*in in der Abteilung Programm & Politik", "Projektreferent*in für Mitgliederbindung und Aktivenaufbau",
                  "Referent*in für gewerkschaftliche Tarifarbeit", "Referentin / Referent Forschungsstrategie / Verbundprojekte",
                  "Projektmanager:in | Education & Innovation in Berlin"):
        assert not dropped(read(title, ["geo_degree"], "any", "Abgeschlossenes Hochschulstudium", "geo")), title
    for title in ("Referent*in - Physische Sicherheit", "Referent Steuern", "Referent Eisenbahnbetriebsleitung", "Launch Manager – Studio Launch & Operations",
                  "Referent*in in der gewerkschaftlichen Rechtsberatung", "SPD-Parteivorstand: Referent*in IT-Management"):
        assert dropped(read(title, ["geo_degree"], "any", "Abgeschlossenes Hochschulstudium", "geo")), title
    assert dropped(read("Vorstandsreferent*in Programm & Politik", ["geo_degree"], "any", "bis zum erfolgreichen Abschluss", "geo"))


def test_a_fitting_subject_keeps_the_geography_area():
    s = read("Koordinator*in Programmplanung und Veranstaltungsmanagement", ["humanities", "geo_degree"], "near", "Kultur- oder Medienwissenschaften", "geo")
    assert [j.areas for j in rules.after_reading([s], set())] == [["humanities", "geo_degree"]]
