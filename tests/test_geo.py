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


def _place(index, title, **kw):
    s = Job(source="x", title=title, url="u", **{"country": "Deutschland", "still_listed": True, **kw})
    index.annotate([s])
    return s.place, s.country, bool(s.geo)


def test_the_place_in_the_title_beats_the_only_place_of_the_employer(index):
    # IQ Lingua sitzt in Berlin und sucht in vielen Städten
    assert _place(index, "Lehrer (m/w/d) für Deutsch als Fremdsprache in Stuttgart", place="Berlin", sites=["Berlin"])[0] == "Stuttgart"
    assert _place(index, "Lehrkraft (m/w/d) in Teilzeit", place="Berlin", sites=["Berlin"])[0] == "Berlin"
    # Nennt die Anzeige selbst einen anderen Ort als den des Arbeitgebers, gilt der
    assert _place(index, "Lehrkraft in Berlin und Umgebung", place="Köln", sites=["Berlin", "Köln"])[0] == "Köln"


def test_without_any_place_the_employers_places_count(index):
    assert _place(index, "Lehrkraft (m/w/d)", sites=["Köln", "Stuttgart"]) == ("Köln, Stuttgart", "Deutschland", True)
    # Der Name des Trägers nennt seinen Hauptort (Mannheimer Abendakademie: Ilvesheim, Mannheim)
    assert _place(index, "Lehrkraft (m/w/d)", employer="Stuttgarter Akademie", sites=["Köln", "Stuttgart"])[0] == "Stuttgart, Köln"
    assert _place(index, "Lehrkraft online (m/w/d)", sites=["Köln"], remote=True)[0] == ""


def test_a_school_may_look_for_teachers_in_the_neighbour_country(index):
    # Flying Teachers (Zürich) sucht auch in Deutschland. Der Ort steht im Titel oder dahinter in der Karte
    title = "Lehrperson Deutsch als Fremdsprache in Stuttgart"
    assert _place(index, title, country="Schweiz") == ("Stuttgart", "Deutschland", True)
    assert _place(index, title, country="Schweiz", still_listed=False) == ("", "Schweiz", False)
    card = "Kursleitung Deutsch"
    assert _place(index, card, context=f"{card} Köln Teilzeit") == ("Köln", "Deutschland", True)
    assert _place(index, card, context=f"{card} " + "Wir unterrichten seit vielen Jahren Menschen aus aller Welt in Köln und anderswo. " * 2)[0] == ""


def test_a_source_without_a_country_may_mean_the_neighbour_country(towns):
    # Hueber-Jobbörse, 31.12.2026: Die DeutschAkademie sucht in sechs deutschen Städten und in Wien
    title = "Deutsch-Trainer:in (DaF/DaZ) auf Honorarbasis – "
    assert _place(towns, title + "Wien", country="", still_listed=False) == ("Wien", "Österreich", True)
    assert _place(towns, title + "Wien", country="Deutschland", still_listed=False) == ("", "Deutschland", False)
    assert _place(towns, title + "Marburg", country="", still_listed=False)[:2] == ("Marburg", "")


def test_the_employers_name_before_the_place(index):
    # "… (m/w/d) - Berlitz Dresden", "… - Berlitz Center Mainz/Wiesbaden"
    title = "Trainee für Studienberatung (m/w/d) - Berlitz"
    assert _place(index, f"{title} Stuttgart", employer="Berlitz Deutschland")[0] == "Stuttgart"
    assert _place(index, f"{title} Center Köln/Bonn", employer="Berlitz Deutschland")[0] == "Köln"


@pytest.fixture(scope="module")
def towns(tmp_path_factory):
    """Orte, die GeoNames unter einem längeren Namen führt (gesehen am 27.12.2026)."""
    rows = [("Marburg an der Lahn", "Marburg", 78895, "DE", 50.8), ("Hanau am Main", "Hanau,Khanau", 88648, "DE", 50.1), ("Hansestadt Greifswald", "Greifswald", 59332, "DE", 54.1),
            ("Stade", "Stade", 47533, "NL", 1.0), ("Hansestadt Stade", "Stade", 47533, "DE", 53.6), ("Bad Homburg vor der Höhe", "Bad Homburg", 54248, "DE", 50.2),
            ("Esslingen", "", 92390, "DE", 48.7), ("Garching", "", 17656, "DE", 48.2), ("Sankt Wendel", "", 26000, "DE", 49.5), ("Eisleben", "Lutherstadt Eisleben", 24000, "DE", 51.5),
            ("Fribourg", "Freiburg,Freiburg im Uechtland", 38829, "CH", 46.8), ("Köln", "", 963395, "DE", 50.9), ("Thüringen", "", 2200, "AT", 47.2), ("Ohrdruf", "", 5800, "DE", 50.8),
            ("Wien", "Vienna", 1691468, "AT", 48.2), ("Mühldorf", "Muehldorf am Inn", 18000, "DE", 48.25), ("Neustadt an der Weinstraße", "", 53000, "DE", 49.35), ("Neustadt", "", 15000, "DE", 50.0)]
    path = tmp_path_factory.mktemp("geo") / "cities.txt"
    path.write_text("".join("\t".join([str(i), name, name, other, str(lat), "9.0", "P", "PPL", cc, "", "", "", "", "", str(people)]) + "\n"
                            for i, (name, other, people, cc, lat) in enumerate(rows, 1)), encoding="utf-8")
    return geo.Index.from_files(path)


@pytest.mark.parametrize("place, country, lat", [
    ("Marburg", "Deutschland", 50.8), ("Hanau, HE, Germany", "Deutschland", 50.1), ("Greifswald", "Deutschland", 54.1), ("Stade", "Deutschland", 53.6),
    ("Bad Homburg", "Deutschland", 50.2), ("Esslingen am Neckar", "Deutschland", 48.7), ("Garching b. München", "Deutschland", 48.2), ("Garching bei München, BY, Germany", "Deutschland", 48.2),
    ("St. Wendel", "Deutschland", 49.5), ("Lutherstadt Eisleben", "Deutschland", 51.5), ("Freiburg", "Schweiz", 46.8), ("Köln-Chorweiler, NW, Germany", "Deutschland", 50.9),
    ("Mühldorf a. Inn", "Deutschland", 48.25), ("Neustadt", "Deutschland", 50.0), ("Hansestadt Greifswald", "Deutschland", 54.1),
])
def test_towns_with_longer_or_shorter_names(towns, place, country, lat):
    got = towns.locate(Job(source="x", title="t", url="u", place=place, country=country))
    assert got and got[0] == lat


def test_a_region_is_not_a_town_in_the_neighbour_country(towns):
    # inlingua Berlin: Thüringen ist auch eine Gemeinde in Vorarlberg
    assert _place(towns, "Deutsch-Trainer (m/w/d) im Raum Ohrdruf in Thüringen", place="Berlin", sites=["Berlin"])[:2] == ("Ohrdruf", "Deutschland")
    assert _place(towns, "Deutsch-Trainer (m/w/d) in Thüringen", place="Köln", sites=["Köln"])[:2] == ("Köln", "Deutschland")


def test_an_unknown_place_falls_back_to_the_employers_places(towns):
    # VHS Detmold-Lemgo, VHS Mittleres Taubertal: Der Name der Einrichtung ist kein Ort
    assert _place(towns, "Dozent*in (m/w/d)", place="Mittleres", sites=["Hanau", "Marburg"]) == ("Hanau, Marburg", "Deutschland", True)


def test_a_title_gives_only_the_town(index):
    assert _place(index, "Redakteur (m/w/d) in Stuttgart im Bereich Marketing")[0] == "Stuttgart"
