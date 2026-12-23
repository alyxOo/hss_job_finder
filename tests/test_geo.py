"""Orte und Entfernungen (GeoNames)."""
from pathlib import Path

import pytest

from hss_job_finder import geo
from hss_job_finder.model import Job

DATA = Path(__file__).parent / "fixtures" / "geonames"


@pytest.fixture(scope="module")
def index():
    return geo.Index.from_files(DATA / "cities.txt", DATA / "postal.txt")


@pytest.mark.parametrize("place, country, expected", [
    ("Stuttgart", "", (48.782, 9.177)),
    ("Köln, NW, Germany", "", (50.938, 6.96)),          # erst die Postleitzahl, sonst der Ort: hier Ort
    ("Cologne", "", (50.933, 6.95)),                     # anderer Name aus GeoNames
    ("70173 Stuttgart", "", (48.782, 9.177)),            # Postleitzahl
    ("Neustadt", "", (49.35, 8.13)),                     # gleicher Name: der größere Ort
    ("Madrid", "Spanien", (40.417, -3.703)),
    ("Remote, Canada", "Kanada", None),
    ("Toronto, ON", "Kanada", (43.7, -79.416)),
])
def test_locate(index, place, country, expected):
    s = Job(source="x", title="t", url="u", place=place, country=country)
    got = index.locate(s)
    if expected is None:
        assert got is None
    else:
        assert got == pytest.approx(expected, abs=0.02)


def test_gazetteer_for_the_page(index):
    data = index.gazetteer(min_population=50000, postal_countries={"DE", "AT"})
    assert data["p"]["DE"]["70173"] == [48.782, 9.177]
    assert data["p"]["AT"]["1010"] == pytest.approx([48.208, 16.37], abs=0.002)
    names = {(row[0], row[1]) for row in data["c"]}
    assert ("stuttgart", "DE") in names and ("cologne", "DE") in names
    assert ("neustadt", "DE") in names and len([r for r in data["c"] if r[0] == "neustadt"]) == 1


def test_german_city_names_unify_spellings():
    """Köln, Cologne und Koeln heißen auf der Seite einheitlich Köln (deutscher Name aus GeoNames)."""
    index = geo.Index.from_files(DATA / "cities.txt", DATA / "postal.txt", DATA / "german.txt")
    jobs = [Job(source="x", title="t", url=f"u{i}", place=p) for i, p in enumerate(["Cologne", "Koeln, NRW", "Stuttgart"])]
    index.annotate(jobs)
    assert [j.city_de for j in jobs] == ["Köln", "Köln", ""]   # ohne deutschen Namen bleibt die Angabe der Anzeige


def test_german_names_from_alternate_names():
    lines = [
        "1\t2886242\tde\tKöln\t1\t\t\t\t\t",          # bevorzugter deutscher Name
        "2\t2886242\tde\tColonia Agrippina\t\t\t\t1\t\t",  # historisch
        "3\t3169070\tde\tRom\t\t\t\t\t\t",
        "4\t3169070\ten\tRome\t1\t\t\t\t\t",
        "5\t3169070\tde\tRoma\t\t\t1\t\t\t",          # umgangssprachlich
        "6\t999\tde\tIrgendwo\t\t\t\t\t\t",          # kein bekannter Ort
    ]
    assert geo.german_names(lines, {2886242, 3169070}) == {2886242: "Köln", 3169070: "Rom"}


def test_gazetteer_names_places_once_for_my_location():
    """Für "Mein Standort": jeder Ort einmal, mit seinem Namen (deutsch, sonst der GeoNames-Name), nicht mit
    einem beliebigen anderen Namen am selben Punkt wie "Fa Lan Ke Fu" für Frankfurt."""
    index = geo.Index.from_files(DATA / "cities.txt", DATA / "postal.txt", DATA / "german.txt")
    rows = index.gazetteer(min_population=50000, postal_countries={"DE", "AT"})["n"]
    names = [r[0] for r in rows if r[1] == "DE"]
    assert "Köln" in names and "Stuttgart" in names
    assert "Cologne" not in names and "cologne" not in names and "Koeln" not in names
    assert len(names) == len(set((r[0], r[2], r[3]) for r in rows if r[1] == "DE"))


@pytest.mark.parametrize("title, place", [
    ("Freiberufliche Lehrkraft für ein DaF-Training in Stuttgart", "Stuttgart"),
    ("Deutsch-Kursleitung (m/w/d) in Köln 4U", "Köln"),
    ("Lehrkraft (m/w/d) in Teilzeit", ""),           # kein Ort
    ("Lehrkraft in Präsenz in Berlin", ""),          # Berlin fehlt im Testverzeichnis: nichts raten
])
def test_place_from_title_when_missing(index, title, place):
    """Nennt die Quelle keinen Ort, aber der Titel "... in <Ort>" (baito, Hueber, 18.12.2026), gilt ein bekannter Ort."""
    s = Job(source="x", title=title, url="u")
    index.annotate([s])
    assert s.place == place and bool(s.geo) == bool(place)
