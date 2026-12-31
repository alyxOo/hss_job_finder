"""Einträge aus dem Lauf des lokalen Skripts vom 28.12.2026: Titel, Arbeitgeber und Orte sauber zeigen, Gesuche und fremde Berufe weglassen."""
from datetime import date

import pytest
import yaml

from hss_job_finder import cli, details, filters as F
from hss_job_finder.model import Job
from hss_job_finder.sources import kultweet, pages
from tests.test_geo import index  # noqa: F401  kleines Ortsverzeichnis


def areas(title, **about):
    s = Job(source="Test", title=title, url="https://x.example/1", **about)
    return set(s.areas) if F.score(s, areas=F.AREAS) else set()


# ---------- Arbeitgeber und Titel ----------
@pytest.mark.parametrize("shown", ["Neu Arbeitgeber: S. Fischer Verlag GmbH", "Premium Arbeitgeber: S. Fischer Verlag GmbH", "Arbeitgeber: S. Fischer Verlag GmbH", "S. Fischer Verlag GmbH"])
def test_kultweet_labels_are_not_part_of_the_employer(shown, tmp_path):
    html = f'<ul><li class="box"><a href="stelle-oeffnen.php?anzeige=1"><span class="jobtitle">Lektor*in | Berlin</span></a><span class="firma">{shown}</span></li></ul>'
    assert kultweet.parse_list(html)[0][0].employer == "S. Fischer Verlag GmbH"
    # auch in einer Liste, die noch mit dem Zusatz gespeichert ist
    f = tmp_path / "browser.yaml"
    f.write_text(f"checked: '2026-12-28'\nkeep_days: 21\njobs:\n- {{title: 'Lektor*in', url: 'https://example.org/1', source: KULTweet, employer: '{shown}'}}\n", encoding="utf-8")
    assert cli.manual_jobs([str(f)], today=date(2026, 12, 28))[0].employer == "S. Fischer Verlag GmbH"


@pytest.mark.parametrize("title, want", [
    ("Stellenausschreibung öffnen: Studentische:r Beschäftigte:r im Fachgebiet Englische Sprachwissenschaft (Empirie) - ab 01.04.2027 - Studentische Beschäftigte bei Institut für Anglistik",
     "Studentische:r Beschäftigte:r im Fachgebiet Englische Sprachwissenschaft (Empirie)"),
    ("Stellenausschreibung öffnen: Wissenschaftliche Koordination (m/w/d) im Projekt „Berlin Science Survey“ - befristet bis zum 31.12.2033 - E 13 TV-L HU (Teilzeitbeschäftigung ggf. möglich)",
     "Wissenschaftliche Koordination (m/w/d) im Projekt „Berlin Science Survey“"),
    ("DaF-Lehrkraft (m/w/d) ab 01.02.2027", "DaF-Lehrkraft (m/w/d) ab 01.02.2027"),
    ("Lehrkraft für Deutsch - ab 01.02.2027", "Lehrkraft für Deutsch - ab 01.02.2027"),
])
def test_the_label_of_the_link_is_not_part_of_the_title(title, want):
    assert pages.clean_title(title) == want


# ---------- Orte ----------
@pytest.mark.parametrize("title, place, want", [
    ("Studentische:r Beschäftigte:r", "Lange Straße 40-41, 70173 Stuttgart", "Stuttgart"),
    ("Wissenschaftliche Koordination", "Robert K. Merton Zentrum, Schönhauser Allee 10/11, 70173 Stuttgart", "Stuttgart"),
    ("DaF-/DaZ-Trainer (m/w/d) auf Honorarbasis – Köln & Online", "", "Köln"),
    ("DaF-Lehrkraft (m/w/d) - Stuttgart oder online", "", "Stuttgart"),
    ("Lehrkraft (m/w/d)", "70173 Stuttgart", "70173 Stuttgart"),
])
def test_the_page_shows_the_town_not_the_street(index, title, place, want):  # noqa: F811
    s = Job(source="Test", title=title, url="u", place=place)
    index.annotate([s])
    assert s.place == want and s.geo
    assert s.address == (place if "," in place else "")


# ---------- keine Stellen oder ein anderer Beruf ----------
def test_a_teacher_offering_lessons_is_no_job():
    offers = ["Als Sprachlehrerin DaF im Münchner Westen, biete ich kleinen firmeninternen Gruppen Deutschunterricht an.",
              "Erfahrener DaF-Lehrer, Niveau A1 bis C1, mehrsprachig, gibt Online-Unterricht an Einzelpersonen und Gruppen."]
    ads = ["Wir suchen Dich! Honorarlehrkräfte (m/w/d) für Berufssprachkurse im Gesundheitswesen", "Ich biete ein faires Honorar und suche eine Lehrkraft für meinen Kurs."]
    assert all(details.SELF_OFFER.search(t) for t in offers) and not any(details.SELF_OFFER.search(t) for t in ads)

    class Net:
        blocked = set()

        def allowed(self, url):
            return True

        def get(self, url, **kw):
            import requests
            r = requests.Response()
            r.status_code, r.url, r._content, r.encoding = 200, url, f"<main><h1>Deutsch</h1><p>{offers[0] if url.endswith('1') else ads[0]}</p></main>".encode(), "utf-8"
            r.headers["Content-Type"] = "text/html; charset=utf-8"
            return r
    jobs = [Job(source="Hueber", title="Deutschlehrer für Firmen", url="https://h.example/jobs/1", areas=["daf"]), Job(source="Hueber", title="Honorarlehrkräfte DaF", url="https://h.example/jobs/2", areas=["daf"])]
    details.enrich(jobs, Net(), {})
    assert [s.dead for s in jobs] == [True, False]


@pytest.mark.parametrize("title", ["Deutschlehrer für Ihre Mitarbeiter", "Erfahrener DaF-Lehrer für Online Unterricht, spezialisiert auf die Vorbereitung zur telc-Prüfung",
                                   # verlangt die staatliche Anerkennung als Erzieherin oder Erzieher
                                   "Erzieherin bzw. einen Erzieher (m/w/d) als Sprachförderkraft"])
def test_not_a_job_for_teachers_of_german(title):
    assert "daf" not in areas(title, trusted=True)


@pytest.mark.parametrize("title", ["Erfahrene ÖSD-Prüfer:in/ÖSD-Bewerter:in in China gesucht", "Erfahrene DaF-Lehrkraft für Online-Kurse gesucht", "Sprachförderkraft (m/w/d) in Kitas",
                                   "Honorarkräfte für Sprachförderung an Grundschulen", "Erzieher/in Deutschunterricht"])
def test_still_a_job_for_teachers_of_german(title):
    assert "daf" in areas(title, trusted=True)


def test_an_editor_of_german_and_english_texts_teaches_nobody():
    found = areas("2 tanzschreiber - Lektor*innen 2027 (deutsch und englisch) auf Honorarbasis")
    assert found and "daf" not in found
    assert "daf" in areas("Lektor*in für Deutsch an der Universität Oslo")


def test_road_works_at_the_department_of_urban_development():
    # Stadt Duisburg: Der Titel nennt nur das Amt, die Aufgabe ist Tiefbau
    assert not areas("Technische Sachbearbeitung (w, m, d) Aufbruchgenehmigungen beim Amt für Stadtentwicklung und Projektmanagement", field="geo")
    assert "geo_urban" in areas("Technische Sachbearbeitung Stadtplanung (m/w/d)", field="geo")
    assert "geo_urban" in areas("Sachbearbeitung beim Amt für Stadtentwicklung", field="geo")


def test_ads_the_script_has_read_count_until_github_reads_them_itself(tmp_path, monkeypatch):
    """HU Berlin (31.12.2026): GitHub bekommt die Liste, aber nicht immer jede Anzeige. Dann zählt, was das Skript früher gelesen hat."""
    listed = tmp_path / "browser.yaml"
    listed.write_text(yaml.safe_dump({"checked": "2026-12-30", "keep_days": 21, "jobs": [
        {"title": "Lektorat DaF", "url": "https://hu.example/1", "source": "HU", "details": {"requirements": ["Hochschulabschluss"], "v": 10}},
        {"title": "Vergeben", "url": "https://hu.example/3", "source": "HU", "details": {"requirements": ["Promotion"], "v": 10}}]},
        allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(cli, "MANUAL_DETAILS", {})
    monkeypatch.setattr(cli, "EARLIER_DETAILS", {})
    assert cli.manual_jobs([str(listed)], today=date(2026, 12, 31), read_now={"HU"}) == []
    unread, read = Job(source="HU", title="Lektorat DaF", url="https://hu.example/1"), Job(source="HU", title="Lektorat DaF", url="https://hu.example/1")
    read.ad_read, read.requirements = True, ["Master/Staatsexamen"]
    cli.apply_manual_details([unread, read])
    assert unread.ad_read and unread.requirements == ["Hochschulabschluss"]
    assert read.requirements == ["Master/Staatsexamen"]  # was GitHub selbst gelesen hat, ist neuer
