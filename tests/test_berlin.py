"""Bezirk und Ortsteil für Stellen in Berlin (berlin.py)."""
import pytest

from hss_job_finder import berlin
from hss_job_finder.model import Job


def job(**kw):
    return Job(source=kw.pop("source", "x"), title=kw.pop("title", "Referent*in Stadtentwicklung"), url="u", **kw)


@pytest.mark.parametrize("kw, expected", [
    # Postleitzahl in der Anschrift: der Bezirk, in dem der größte Teil des PLZ-Gebiets liegt
    (dict(place="Berlin", address="Karl-Marx-Straße 83, 12043 Berlin"), "Berlin-Neukölln"),
    (dict(place="10997 Berlin"), "Berlin-Friedrichshain-Kreuzberg"),
    (dict(place="Berlin", address="Hardenbergstraße 32, 10623 Berlin"), "Berlin-Charlottenburg-Wilmersdorf"),
    # Ortsteil im Ort oder im Titel
    (dict(place="Berlin-Kreuzberg"), "Berlin-Kreuzberg (Friedrichshain-Kreuzberg)"),
    (dict(place="Berlin Prenzlauer Berg"), "Berlin-Prenzlauer Berg (Pankow)"),
    (dict(place="Berlin", title="Quartiersmanager*in in Berlin-Moabit"), "Berlin-Moabit (Mitte)"),
    (dict(place="Berlin-Charlottenburg"), "Berlin-Charlottenburg (Charlottenburg-Wilmersdorf)"),
    (dict(place="Berlin (Spandau)"), "Berlin-Spandau"),
    (dict(place="Berlin-Mitte"), "Berlin-Mitte"),
    # Der Ortsteil geht vor der Postleitzahl
    (dict(place="Berlin-Moabit", address="Turmstraße 21, 10559 Berlin"), "Berlin-Moabit (Mitte)"),
    # Bezirksamt als Arbeitgeber
    (dict(place="Berlin", employer="Bezirksamt Friedrichshain-Kreuzberg von Berlin"), "Berlin-Friedrichshain-Kreuzberg"),
    (dict(place="Berlin", employer="BA Pankow von Berlin"), "Berlin-Pankow"),
    (dict(place="Berlin", employer="Bezirksamt Spandau von Berlin Abt. PersFinWiFö - PS II Abr.-"), "Berlin-Spandau"),
    (dict(place="", employer="Bezirksamt Neukölln von Berlin Steuerungsdienst - SE Personal"), "Berlin-Neukölln"),
    # Umgangssprachliche Namen
    (dict(place="Berlin-Hohenschönhausen"), "Berlin-Hohenschönhausen (Lichtenberg)"),
    (dict(place="Berlin-Schöneweide"), "Berlin-Schöneweide (Treptow-Köpenick)"),
])
def test_district(kw, expected):
    assert berlin.district(job(**kw)) == expected


@pytest.mark.parametrize("kw", [
    dict(place="Berlin"),                                         # nichts Genaueres bekannt
    dict(place="Potsdam"),
    dict(place="Erkner", address="Flakenstraße 29, 15537 Erkner"),  # PLZ teils in Berlin, der Ort aber nicht
    dict(place="Frankfurt am Main", title="Referent*in Stadtplanung Westend"),
    dict(place="Stuttgart", address="Hauptstätter Str. 1, 70173 Stuttgart"),
    dict(place="Berlin", title="Start Mitte 2027: Referent*in Stadtentwicklung"),   # "Mitte" als Zeitangabe
    dict(place="Hamburg", title="Stadtplaner*in (m/w/d) Wedding Planner"),
    dict(place="Berlin", country="Kanada"),
])
def test_no_district(kw):
    assert berlin.district(job(**kw)) == ""


def test_postal_codes_cover_all_districts():
    """Jeder Bezirk hat Postleitzahlen, jede liegt im Berliner Bereich 10115 bis 14199."""
    assert len(berlin.BEZIRKE) == 12
    assert set(berlin.PLZ_BEZIRK.values()) == set(berlin.BEZIRKE)
    assert all("10115" <= plz <= "14199" for plz in berlin.PLZ_BEZIRK)
    assert len(berlin.ORTSTEILE) == 97


def test_annotate_sets_district_for_all_jobs():
    jobs = [job(place="Berlin-Kreuzberg"), job(place="Stuttgart")]
    assert berlin.annotate(jobs) == 1
    assert [j.district for j in jobs] == ["Berlin-Kreuzberg (Friedrichshain-Kreuzberg)", ""]
