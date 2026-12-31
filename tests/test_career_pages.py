"""Karriereseiten aus career_pages.yaml: Kursträger, Sprachschulen, Hochschulen und Verlage (27.12.2026).

Die Titel stammen von echten Seiten, gelesen am 27.12.2026."""
from datetime import date
from pathlib import Path

import pytest
import requests
import yaml

from hss_job_finder import cli, net
from hss_job_finder.model import Job
from hss_job_finder.net import Blocked
from hss_job_finder.sources import career_pages, pages

AREAS = ["daf", "linguistics", "humanities", "editorial", "education", "marketing", "language_services"]


def ad(title, url="https://x.de/jobs/1", context=""):
    return Job(source="VHS X", title=title, url=url, context=context, require_job_word=True)


# ---------- Was auf einer solchen Seite eine Stelle ist ----------
@pytest.mark.parametrize("title", [
    "Lehrkraft Berufssprachkurs (m/w/d) Bensheim",
    "Deutschdozenten (w/d/m)",
    "DAZ-Dozent*innen mit BSK-Zulassung (m/w/d)",
    "Motivierte und qualifizierte Dozent:innen für unsere Integrations- und Berufssprachkurse (ab sofort)",
    "Lehrkräfte für Deutsch",
    "Sprachtrainer/in für Deutsch (DaF) auf Honorarbasis",
    "Kursleiter*innen für Integrationskurse mit BAMF-Zulassung",
    "DaF/DaZ-Studierende & -Absolvent:innen für die Durchführung schulergänzender Sprachförderung in Harsewinkel gesucht!",
    "Wir suchen neue Mitarbeiter*innen für Alphabetisierungskurse nach IntV",
    "Lehrperson für Deutsch als Fremdsprache A1 – C2",
    "Sprachkursleiter/in Deutsch auf Stundenbasis, ab sofort",
    "TrainerInnen/PrüferInnen Startpaket Deutsch ÖIF (m/w/d)",
    "Recrutement: Lecteur / lectrice d’allemand, INSA Lyon",
    "Recrutement – Vacataire en allemand (année universitaire 2026-2027)",
])
def test_teaching_ads_are_recognised(title):
    assert career_pages.is_ad(ad(title), AREAS)


@pytest.mark.parametrize("title", [
    "JOB-BSK", "Jetzt Job-BSK anfragen", "Häufig gestellte Fragen zum Job-BSK", "Antrag auf Job-BSK stellen", "Antragstellung Job-BSK",
    "Job-BSK: Individuelle Deutschkurse für Beschäftigte", "Course: Job-BSK Hotel & Restaurant Industry",
    "Für Arbeitgeber: Sie sind an einem Job-Berufssprachkurs interessiert?", "Download Flyer - Job-Berufssprachkurse",
    "Mehr Informationen: Berufssprachkurse für Mitarbeitende (BAMF)", "Zulassung als Lehrkraft in Integrationskursen",
    "Anforderungen für den Job als Deutschlehrer (m/w/d) bei inlingua Berlin", "Ihr Aufgabenbereich als Deutschlehrer (m/w/d) bei inlingua Berlin",
    "Endlich sichtbar! Marketing für Selbstständige, Kleinstunternehmen, Vereine und Marketing-Assistenzen",
    "Erika Muster, Marketingmitarbeiterin", "Max Muster Koordinator Volontariate und Ferialeinsätze",
    "Kommunikation mit Vorgesetzten und Schnittstellen", "Social Media Content selbst erstellen",
    "Promotionskolleg der Professional School of Education", "Ausbildung und Volontariat",
    "Planung, Koordination und Verwaltung von Zimmerkontingenten Kommunikation mit Vermieter/innen und externen Partnern Bearbeitung "
    "allgemeiner Verwaltungs- und Organisationstätigkeiten Unterstützung bei ...",
    "Angebot für online-Lehrkräfte", "Fremdsprachenassistenz", "Les tests linguistiques Travaillerpour.be",
    "Working well together: Dr. Erika Muster, Lehrende (Fakultät für Linguistik und Literaturwissenschaft)",
])
def test_courses_and_headings_are_no_ads(title):
    assert not career_pages.is_ad(ad(title, context="Berufssprachkurse und DaF im Beruf"), AREAS)


@pytest.mark.parametrize("title, area", [
    ("Volontär Digitale Medien | m/w/d", "humanities"),
    ("Teamassistenz (m/w/d), Sprachenzentrum", "education"),
    ("Wissenschaftliche:r Mitarbeiter:in für Englische Sprachwissenschaft", "linguistics"),
    ("Redakteur Deutsch | m/w/d", "editorial"),
    # Hochschulen schreiben manche Stellen ohne Geschlechtsangabe aus
    ("Wissenschaftliche Mitarbeit auf dem Gebiet Spracherwerb", "linguistics"),
    ("Lehrkraft für besondere Aufgaben zur Qualifizierung in der germanistischen Linguistik (Postdoc-Phase)", "linguistics"),
    ("Promovendus (PhD): Nederlandse morfologie en constructicografie binnen het NWO-project ‘The Morphicon’", "linguistics"),
])
def test_other_areas_need_a_clear_job_title(title, area):
    s = ad(title)
    assert career_pages.is_ad(s, AREAS) and area in s.areas


def test_teachers_of_other_languages_are_no_daf_ads():
    # inlingua Bodensee: Neben "Lehrkraft für Italienisch" steht ein Satz über DaF
    assert not career_pages.is_ad(ad("Lehrkraft für Italienisch (Präsenztraining)", context="Auch Lehrkräfte für DaF sind willkommen."), AREAS)
    assert career_pages.is_ad(ad("Lehrkraft für Deutsch und Englisch"), AREAS)


def test_portals_list_only_ads_but_also_their_own_name():
    # Personio: "Jobs bei ProfeS Gesellschaft für Bildung und Kommunikation mbH" steht als Link über den Stellen
    portal = ad("Jobs bei ProfeS Gesellschaft für Bildung und Kommunikation mbH")
    portal.require_job_word = False
    assert not career_pages.is_ad(portal, AREAS)
    portal = ad("Redakteur Schulbuch")
    portal.require_job_word = False
    assert career_pages.is_ad(portal, AREAS)


@pytest.mark.parametrize("title, context, open_", [
    ("Für einen Alphabetisierungskurs auf der Veddel suchen wir ab dem 25.05.2023 eine*n Kursleiter*in mit BAMF-Zulassung", "", False),
    ("Stellenausschreibung: Mitarbeit im Bereich Europapolitische Bildung", "Wir suchen zum 01.02.2025 eine:n Mitarbeiter:in", False),
    ("Lehrkraft für Integrationskurse (m/w/d) ab Januar 2024", "", False),
    ("Lehrkraft für Integrationskurse (m/w/d)", "Der Kurs beginnt am 11.01.2027. Erstellt am 01.02.2023", True),
    ("Lehrkraft für Integrationskurse (m/w/d) ab September 2026", "", True),
    ("Lehrkraft für Integrationskurse (m/w/d)", "Seit 1998 unterrichten wir Deutsch.", True),
])
def test_ads_from_years_ago_are_gone(title, context, open_):
    assert career_pages.is_current(ad(title, context=context), date(2026, 12, 27)) is open_


# ---------- Eine Anzeige, ein Eintrag ----------
def test_link_and_text_of_the_same_ad_count_once():
    url = "https://mentor.at/jobs/startpaket"
    found = career_pages.one_per_ad([
        ad("Für das Projekt „Startpaket Deutsch“ suchen wir im gesamten Bundesland Salzburg TrainerInnen/PrüferInnen", url),
        ad("TrainerInnen/PrüferInnen Startpaket Deutsch ÖIF (m/w/d)", url),
        ad("DaF-/DaZ-Dozent*in (m/w/d) in Osnabrück Osnabrück Teilzeit Festanstellung", "https://e.de/job/1"),
        ad("DaF-/DaZ-Dozent*in (m/w/d) in Osnabrück", "https://e.de/#daf-daz-dozent-in"),
        ad("Lehrkraft für Alphabetisierungskurse (m/w/d)", "https://e.de/#lehrkraft")])
    assert [(s.title, s.url) for s in found] == [
        ("TrainerInnen/PrüferInnen Startpaket Deutsch ÖIF (m/w/d)", url),
        ("DaF-/DaZ-Dozent*in (m/w/d) in Osnabrück", "https://e.de/job/1"),  # der Titel der Überschrift, die Adresse der Anzeige
        ("Lehrkraft für Alphabetisierungskurse (m/w/d)", "https://e.de/#lehrkraft")]


def test_session_numbers_do_not_make_an_ad_new_every_day():
    # Türkische Gemeinde Schleswig-Holstein: jede Antwort enthält eine andere PHPSESSID
    html = '<main><a href="/index.php?page=job&amp;PHPSESSID=0geachkf04856mo5&amp;artid=147">Lehrkraft für Integrationskurse in Kiel</a></main>'
    assert pages.jobs_from_page(html, "http://www.tgsh.de/", "TGS-H")[0].url == "http://www.tgsh.de/index.php?page=job&artid=147"
    html = '<main><a href="/jobs;jsessionid=AB12?id=3">Lehrkraft für Integrationskurse in Kiel</a></main>'
    assert pages.jobs_from_page(html, "http://www.x.de/", "X")[0].url == "http://www.x.de/jobs?id=3"


def test_titles_without_the_date_in_front():
    html = """<main><a href="/1">22.12.2026 Lehrperson für Deutsch als Fremdsprache A1 – C2</a><a href="/2">02.10.2026 | Lehrkraft (m/w/d) für Berufssprachkurse</a>
      <a href="/3">16. Dezember 2026 Teamassistenz (m/w/d), Sprachenzentrum</a></main>"""
    found = pages.jobs_from_page(html, "https://x.de/", "X")
    assert [(s.title, s.date_text) for s in found] == [
        ("Lehrperson für Deutsch als Fremdsprache A1 – C2", "2026-12-22"), ("Lehrkraft (m/w/d) für Berufssprachkurse", "2026-10-02"),
        ("Teamassistenz (m/w/d), Sprachenzentrum", "2026-12-16")]


def test_cards_give_their_heading_as_the_title():
    # kolping.jobs: Der ganze Kasten ist ein Link, mit Region, Ort, Titel und Kurztext
    html = """<main><a href="/stellenangebote/lehrkraft-45861"><span>München & Oberbayern</span><span>München</span>
      <h3>Lehrkraft (m/w/d) im Bereich "Deutsch"</h3><p>Januar bis März, 10 Wochenstunden</p></a></main>"""
    found = pages.jobs_from_page(html, "https://kolping.jobs/stellenangebote", "Kolping")
    assert found[0].title == 'Lehrkraft (m/w/d) im Bereich "Deutsch"' and "München" in found[0].context


def test_pages_without_a_charset_are_read_as_utf8():
    # Türkische Gemeinde Schleswig-Holstein nennt keine Kodierung, die Vermutung war mal "Lehrkraft fĂĽr", mal "fÃžr"
    class Answer:
        encoding, apparent_encoding = "ISO-8859-1", "cp1250"
        content = "Lehrkraft für Kurse in Lübeck".encode()

        @property
        def text(self):
            return self.content.decode(self.encoding)
    assert net.decode(Answer()) == "Lehrkraft für Kurse in Lübeck"
    old = Answer()
    old.content, old.apparent_encoding = "Lehrkraft für Kurse".encode("cp1252"), "cp1252"
    assert net.decode(old) == "Lehrkraft für Kurse"


@pytest.mark.parametrize("raw, title", [
    ("Bildungsmanager (m/w/d) Die Kolping-Gruppe Bamberg ist ein renommierter und moderner Bildungsträger mit rund 350 Beschäftigten in der Region",
     "Bildungsmanager (m/w/d)"),
    ("Pressesprecher (m/w/d) 0.21 MB / PDF", "Pressesprecher (m/w/d)"),
    ("Bibliotheksmitarbeiter / Bibliotheksmitarbeiterin (m/w/d), Universitätsbibliothek Bewerbungsschluss: 6. Januar 2027 Weiter",
     "Bibliotheksmitarbeiter / Bibliotheksmitarbeiterin (m/w/d), Universitätsbibliothek"),
    ("34/1810 SB, Quartierslots*in (w/m/d) für die Abteilung Kommunales Integrationsmanagement im Fachbereich Integration / KI Bewertung: EG S11b",
     "34/1810 SB, Quartierslots*in (w/m/d) für die Abteilung Kommunales Integrationsmanagement im Fachbereich Integration / KI"),
    ("Lehrkraft (m/w/d) Für Berufssprachkurse", "Lehrkraft (m/w/d) Für Berufssprachkurse"),
])
def test_titles_end_where_the_ad_text_begins(raw, title):
    assert pages.clean_title(raw) == title


# ---------- Ort ----------
@pytest.mark.parametrize("title, places, expected", [
    ("Lehrkraft DaF (m/w/d) - Festanstellung [Standort Heilbronn]", ["Stuttgart", "Heilbronn"], "Heilbronn"),
    ("Lehrkraft DaF (m/w/d) - Festanstellung [Standort Esslingen]", ["Stuttgart", "Heilbronn"], "Esslingen"),
    ("Lehrkräfte für Deutsch", ["Tübingen"], "Tübingen"),
    ("Deutsch-Trainer (m/w/d) im Raum Ohrdruf in Thüringen", ["Berlin"], "Ohrdruf"),  # inlingua Berlin
    ("Kursleiter:in Deutsch (DaZ/DaF) im Raum Zürich", ["Basel", "Zürich"], "Zürich"),
    ("Deutschlehrkraft (m/w/d) für Berufssprachkurse", ["Ingolstadt", "Bamberg", "Dachau"], ""),  # viele Orte, keiner genannt
])
def test_place_of_an_ad(title, places, expected):
    assert career_pages.place_of(ad(title), places) == expected


# ---------- Die Liste ----------
def test_list_has_groups_with_defaults(tmp_path):
    path = tmp_path / "career_pages.yaml"
    path.write_text("""kurstraeger:
  country: Deutschland
  pages:
    - {name: VHS X, url: "https://vhs-x.de/jobs", places: [Xstadt]}
sprachschulen:
  pages:
    - {name: Schule Y, url: "https://y.ch/jobs", country: Schweiz, link_contains: /job/}
""", encoding="utf-8")
    one, two = career_pages.load(path)
    assert (one["name"], one["country"], one["places"], one["employer"]) == ("VHS X", "Deutschland", ["Xstadt"], "VHS X")
    assert (two["country"], two["link_contains"], two["employer"]) == ("Schweiz", "/job/", "Schule Y")


def test_the_real_list_is_complete_and_unique():
    entries = career_pages.load(cli.EXAMPLE.with_name("career_pages.yaml"))
    assert len(entries) > 500
    assert len({e["name"] for e in entries}) == len(entries) and len({e["url"] for e in entries}) == len(entries)
    assert all(e["url"].startswith("http") and e.get("country") for e in entries)
    assert {"Deutschland", "Österreich", "Schweiz", "Niederlande", "Luxemburg", "Belgien", "Frankreich"} <= {e["country"] for e in entries}


# ---------- Ablauf ----------
PAGE = '<main><h3>Lehrkraft für Integrationskurse (m/w/d)</h3><p>Ab sofort in {}.</p><a href="/kontakt">Kontakt</a></main>'


def _run(tmp_path, answers, state, today=date(2026, 12, 27)):
    path = tmp_path / "career_pages.yaml"
    path.write_text("kurstraeger:\n  country: Deutschland\n  pages:\n" + "".join(
        f'    - {{name: "{host}", url: "https://{host}/jobs", places: [{host.title()}]}}\n' for host in answers), encoding="utf-8")

    class Net:
        def text(self, url, **kw):
            answer = answers[url.split("/")[2]]
            if isinstance(answer, Exception):
                raise answer
            return answer
    return career_pages.search(Net(), {"file": path}, state, ["daf"], today=today)


def test_one_broken_page_does_not_stop_the_others(tmp_path):
    state = {}
    jobs, errors = _run(tmp_path, {"kiel": PAGE.format("Kiel"), "bonn": requests.ConnectTimeout("nichts"), "ulm": Blocked("HTTP 403")}, state)
    assert [(s.title, s.place, s.employer, s.source) for s in jobs] == [("Lehrkraft für Integrationskurse (m/w/d)", "Kiel", "kiel", "kiel")]
    assert errors == ["Karriereseiten: 2 von 3 nicht erreichbar"]


def test_a_page_that_fails_keeps_its_jobs_for_a_week(tmp_path):
    state = {}
    _run(tmp_path, {"kiel": PAGE.format("Kiel")}, state)
    later, _ = _run(tmp_path, {"kiel": requests.ConnectTimeout("nichts")}, state, date(2026, 12, 30))
    assert len(later) == 1 and later[0].from_run == "2026-12-27"
    assert _run(tmp_path, {"kiel": requests.ConnectTimeout("nichts")}, state, date(2027, 1, 9))[0] == []


def test_a_few_failures_are_no_message_on_the_page(tmp_path):
    answers = {f"ort{n}": PAGE.format("x") for n in range(20)} | {"bonn": requests.ConnectTimeout("nichts")}
    assert _run(tmp_path, answers, {})[1] == []


def test_the_run_reads_the_career_pages(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(career_pages, "search", lambda net, cfg, state, areas, **kw: (seen.append(areas) or [], []))
    steps = cli.source_steps({"sources": {"career_pages": {"enabled": True}}}, {"career_pages"}, {}, None, ["daf"], False)
    assert [name for name, _ in steps] == ["Karriereseiten"]
    steps[0][1]()
    assert seen == [["daf"]] and career_pages.FILE.name == "career_pages.yaml" and career_pages.FILE.is_file()


def test_the_list_lies_beside_the_config(tmp_path, monkeypatch):
    """Lauf vom 27.12.2026: Auf GitHub ist das Paket installiert, die Liste liegt dann nicht neben dem Programm."""
    monkeypatch.setattr(career_pages, "FILE", tmp_path / "site-packages" / "career_pages.yaml")
    monkeypatch.setattr(cli, "CONFIG_DIRS", [tmp_path / "nichts"])
    project = tmp_path / "project"
    project.mkdir()
    (project / "config.yaml").write_text("sources: {career_pages: {enabled: true}}\n", encoding="utf-8")
    (project / "career_pages.yaml").write_text("g:\n  pages:\n    - {name: X, url: 'https://x.de/jobs'}\n", encoding="utf-8")

    def listed(path):
        cfg, _ = cli.load_config(path)
        return [e["name"] for e in career_pages.load(cfg["sources"]["career_pages"]["file"])]
    assert listed(project / "config.yaml") == ["X"]
    monkeypatch.chdir(project)  # wie der Workflow: --config config.yaml
    assert listed(Path("config.yaml")) == ["X"]
    # Eigene config.yaml in ~/.config ohne Liste daneben: Dann gilt die im Ordner, in dem das Tool startet
    own = tmp_path / "own"
    own.mkdir()
    (own / "config.yaml").write_text("sources: {career_pages: {enabled: true}}\n", encoding="utf-8")
    assert listed(own / "config.yaml") == ["X"]
    # Eine Angabe in der config.yaml geht vor
    (own / "config.yaml").write_text("sources: {career_pages: {enabled: true, file: andere.yaml}}\n", encoding="utf-8")
    assert cli.load_config(own / "config.yaml")[0]["sources"]["career_pages"]["file"] == "andere.yaml"


# ---------- Gesucht wird im Fließtext ----------
@pytest.mark.parametrize("text, title", [
    # Echte Sätze von Seiten der Kursträger, ohne Überschrift und ohne Link zu einer Anzeige (27.12.2026)
    ("Wir suchen immer wieder Lehrkräfte für unsere Integrationskurse (mit BAMF-Zulassung).", "Lehrkräfte für Integrationskurse (mit BAMF-Zulassung)"),
    ("Stellenangebote Wir suchen ab sofort: Dozenten (m/w/d) auf Honorarbasis oder Festanstellung für Deutsch als Fremdsprache mit BAMF-Zulassung "
     "für Integrationskurse und DeuFöV gesucht", "Dozenten (m/w/d) auf Honorarbasis oder Festanstellung für Deutsch als Fremdsprache"),
    ("Wir suchen ab sofort eine Lehrkraft (w/m/d) für Integrationskurse auf Honorarbasis", "Lehrkraft (w/m/d) für Integrationskurse"),
    ("Aktuell suchen wir Kursleitungen für: Deutsch als Fremdsprache: Alphabetisierungskurs ab Mitte September 2026", "Kursleitungen gesucht: Deutsch als Fremdsprache"),
    ("Wir suchen Lehrkräfte in den Bereichen: Englisch - native speaker Deutsch als Fremdsprache - Lehrkräfte mit Bamf-Zulassung",
     "Lehrkräfte gesucht: Deutsch als Fremdsprache"),
    ("Wir suchen Kursleiter/-innen für folgende Themen: Deutsch als Zweitsprache Lehrkräfte mit BAMF-Zulassung", "Kursleiter/-innen gesucht: Deutsch als Zweitsprache"),
    ("Wir suchen aktuell Dozentinnen / Dozenten insbesondere für folgende Bereiche: Künstlerische Bereiche Sprachbereich Sprachen: Bulgarisch, Dänisch, "
     "Deutsch (DaF/DaZ), Englisch", "Dozentinnen / Dozenten gesucht: DaF/DaZ"),
    ("Wir suchen dringend Lehrkräfte für unsere Integrationskurse und DAF-Kurse in den Landkreisen Göttingen und Northeim", "Lehrkräfte für Integrationskurse"),
    ("DaF/DaZ-Lehrkräfte auf Honorarbasis für Kurse in Präsenz gesucht", "DaF/DaZ-Lehrkräfte"),
    ("Wir suchen einen Dozenten (m/w/d) mit BAMF-Zulassung auf Honorarbasis", "Dozenten (m/w/d) mit BAMF-Zulassung"),
    ("Bewerbungen als Integrationskurs-Dozent*in auf Honorarbasis nehmen wir jedoch gerne entgegen", "Integrationskurs-Dozent*in"),
    ("Lehrkräfte für Integrations- und Deutschkurse gesucht", "Lehrkräfte für Integrations- und Deutschkurse"),
    ("Jobs Wir suchen... qualifizierte Dozenten / Dozentinnen für: - Deutsch als Fremdsprache, vorzugsweise mit Zulassung", "Dozenten / Dozentinnen gesucht: Deutsch als Fremdsprache"),
    ("Wir suchen Sozialpädagogen, Psychologen, Coaches, handwerkliche & kaufmännische Ausbilder, Kommunikations- und Bewerbungstrainer, IT-Dozenten, "
     "Deutschlehrer & Dozenten für Fremdsprachen, Verwaltungskräfte (m/w/d)", "Deutschlehrer"),
    ("Wir suchen Sprachtrainer/in für Deutsch (DaF) auf Honorarbasis", "Sprachtrainer/in für Deutsch (DaF)"),
    ("Wir suchen motivierte Lehrkräfte für Deutsch als Fremd-/Zweitsprache (DaF/DaZ), die gern unterrichten", "Lehrkräfte für Deutsch als Fremd-/Zweitsprache (DaF/DaZ)"),
    ("mehr unter vhs-x.de/kursleitung Aktuell suchen wir Kursleitungen für: Deutsch als Fremdsprache", "Kursleitungen gesucht: Deutsch als Fremdsprache"),
    ("Neue Lehrkräfte und Coaches gesucht Fremdsprachen (Osterode) Deutsch als Fremdsprache", "Lehrkräfte gesucht: Deutsch als Fremdsprache"),
    ("Dozent*innen gesucht Gerne können Sie sich als qualifizierte Dozent*in (mit BAMF-Zulassung als Lehrkraft) bewerben", "Dozent*innen mit BAMF-Zulassung"),
    ("Zum Bewerbungsformular Lehrkräfte auf Honorarbasis (w/m/d) in Berufssprachkursen Zum 01.02.2027 suchen wir Verstärkung", "Lehrkräfte auf Honorarbasis (w/m/d) in Berufssprachkursen"),
    ("Voraussetzungen: Wir suchen Dozent/in für die Fächer: Deutsch/Daf, Mathematik", "Dozent/in gesucht: DaF"),
])
def test_teachers_wanted_in_running_text(text, title):
    html = f"<html><body><nav>Deutschkurse</nav><main><p>Über uns.</p><p>{text}</p></main></body></html>"
    found = career_pages.wanted_in_text(html, "https://x.de/jobs", "VHS X")
    assert (found.title, found.url, found.source) == (title, "https://x.de/jobs", "VHS X")
    assert career_pages.is_ad(found, ["daf"]) and text[:12] in found.description


@pytest.mark.parametrize("text", [
    "Kleine Gruppen, erfahrene DaF-Lehrkräfte, Online oder Präsenz, Bewerbungstraining inklusive.",
    "Unsere Lehrkräfte für Integrationskurse sind vom BAMF zugelassen. Sie suchen einen Kurs?",
    "Wir suchen Kursleiter*innen im kreativen Bereich. Deutsch als Fremdsprache bieten wir in vier Stufen an.",
    "Wir suchen ab sofort Nachhilfe-Lehrkräfte für die Fächer Englisch, Deutsch, Mathematik und Chemie",
    "Wir suchen eine*n Dozent*in für Bewerbungstraining Freie Plätze im Alphabetisierungskurs ab Januar",
])
def test_course_descriptions_are_no_call_for_teachers(text):
    assert career_pages.wanted_in_text(f"<main><p>{text}</p></main>", "https://x.de/jobs", "VHS X") is None


def test_text_counts_only_without_an_ad_of_its_own(tmp_path):
    text = "<p>Wir suchen Lehrkräfte für unsere Integrationskurse.</p>"
    one, _ = _run(tmp_path, {"ulm": f"<main>{text}</main>"}, {})
    assert [(s.title, s.url, s.place) for s in one] == [("Lehrkräfte für Integrationskurse", "https://ulm/jobs", "Ulm")]
    both, _ = _run(tmp_path, {"kiel": PAGE.format("Kiel").replace("</main>", text + "</main>")}, {})
    assert [s.title for s in both] == ["Lehrkraft für Integrationskurse (m/w/d)"]


# ---------- Seiten, deren Inhalt in einem Formular oder im Seitenkopf steckt ----------
def test_content_inside_a_form_or_header_is_read():
    from hss_job_finder import details
    ad = "<h3>Lehrkraft für Integrationskurse (m/w/d)</h3><p>Wir suchen ab sofort Verstärkung für unser Team in Frankfurt.</p>"
    aspx = f'<body><form id="form1"><div><a href="/kurse">Kurse</a><h1>Wir suchen</h1>{ad}</div></form></body>'  # VHS Frankfurt, ASP.NET
    head = f"<body><div><header><nav>Menü</nav><main><h1>Stellenangebote</h1>{ad}</main></header></div></body>"  # VHS Stuttgart
    for html in (aspx, head):
        assert "Lehrkraft für Integrationskurse (m/w/d)" in [s.title for s in pages.jobs_from_page(html, "https://x.de/jobs", "X")]
        assert "Verstärkung" in details.page_text(ad_job := ad_of(html), html), ad_job
    # Ein gewöhnliches Suchformular und der Kopf mit dem Menü fallen weiter weg
    normal = f'<body><header><a href="/jobs/alt">Stelle im Menü (m/w/d)</a></header><form><h3>Stelle suchen (m/w/d)</h3></form><main>{ad}</main></body>'
    assert [s.title for s in pages.jobs_from_page(normal, "https://x.de/jobs", "X")] == ["Lehrkraft für Integrationskurse (m/w/d)"]


def ad_of(html):
    return Job(source="X", title="x", url="https://x.de/jobs/1")


# ---------- Alter ----------
def test_dates_of_rss_feeds_are_read():
    # AGES (Germanistik in Frankreich): Ohne das Datum bliebe eine Ausschreibung vom Februar bis zum nächsten Jahr stehen
    feed = """<?xml version="1.0"?><rss><channel><item><title>Recrutement: Lecteur / lectrice d’allemand, INSA Lyon</title><link>https://ages-info.org/fr/x/</link>
      <pubDate>Mon, 16 Feb 2026 10:12:03 +0000</pubDate><description>Poste à pourvoir</description></item></channel></rss>"""
    assert pages.jobs_from_feed(feed, "AGES")[0].date_text == "2026-02-16"


def test_an_ad_on_the_employers_own_list_may_be_older():
    # Was noch auf der Karriereseite steht, ist offen, auch wenn es vor drei Monaten eingestellt wurde (Bénédict-Schule)
    from hss_job_finder import rules
    old = {"title": "Lehrperson für Deutsch als Fremdsprache", "date_text": "2026-09-14"}
    listed = Job(source="Bénédict", url="https://b.ch/1", still_listed=True, **old)
    board = Job(source="Börse", url="https://b.ch/2", **old)
    ancient = Job(source="Bénédict", url="https://b.ch/3", still_listed=True, title="Lehrperson für Deutsch", date_text="2025-09-14")
    assert rules.drop_outdated([listed, board, ancient], {}, 60, date(2026, 12, 27)) == [listed]


def test_ads_from_career_pages_count_as_listed_but_not_those_of_feeds(tmp_path):
    state = {}
    jobs, _ = _run(tmp_path, {"kiel": PAGE.format("Kiel")}, state)
    assert jobs[0].still_listed and state["last_results"]["kiel"]["jobs"][0]["still_listed"]
    feed = """<?xml version="1.0"?><rss><channel><item><title>Lehrkraft für Integrationskurse (m/w/d)</title><link>https://x.de/1</link>
      <pubDate>Mon, 21 Dec 2026 10:12:03 +0000</pubDate><description>Ab sofort</description></item></channel></rss>"""
    jobs, _ = _run(tmp_path, {"kiel": feed}, {})
    assert [s.still_listed for s in jobs] == [False]


# ---------- Aufbau der Seiten (zweite Durchsicht 27.12.2026) ----------
def _titles(html, base="https://x.de/jobs"):
    return [s.title for s in pages.jobs_from_page(html, base, "X")]


@pytest.mark.parametrize("card, title", [
    # Kolping Bayern: Region und Ort stehen vor dem Titel
    ('<a href="/stellenangebote/45900" class="job-wrapper"><div class="job"><p>Bamberg &amp; Ober- / Mittelfranken Bamberg</p>'
     '<p class="title">Bildungsmanager (m/w/d)</p><p>Die Kolping-Gruppe Bamberg ist ein Bildungsträger</p></div></a>', "Bildungsmanager (m/w/d)"),
    # Caritas-Regionalorganisationen: Fachgebiet als Dachzeile, der Titel nur als Absatz mit der Klasse h3
    ('<a class="listing-item" href="/kursleiterin"><p class="listing-item__supTitle h6 grey">Arbeitsagogik</p>'
     '<p class="h3">Kursleiterin Deutsch und Alphabetisierung (w) (20%)</p><p class="grey">Luzern</p></a>', "Kursleiterin Deutsch und Alphabetisierung (w) (20%)"),
    ('<a href="/jobs/verlagsleitung" class="jobs-overview__link"><div class="jobs-overview__job-title">Verlagsleitung (m/w/d)</div>'
     '<div class="jobs-overview__job-meta">Werderstraße 10, 69469 Weinheim</div></a>', "Verlagsleitung (m/w/d)"),  # Beltz
    # Leuphana: Tag und Monat ohne Jahr vor dem Titel
    ('<a href="/lektorin.html"><div class="date"><span>20.</span><span>Nov.</span></div><div class="text">Lektor*in Ost-/Südostasien</div></a>',
     "Lektor*in Ost-/Südostasien"),
    # Kreis Offenbach: Für schmale Bildschirme steht vor jeder Spalte ihre Beschriftung, die Klasse heißt auch "...-title"
    ('<a class="job_link" href="/redirect.phtml?url_fid=4013.2293.1"><div><span><span class="hide-dt sm-title">Stellenbezeichnung: </span>'
     '<span class="jobtitle">(01/27) Fachbereichsleitung Sprachen (w-m-d) der Volkshochschule</span></span><span><span class="hide-dt sm-title">Bereich: </span>'
     '<span>Fachdienst Volkshochschule</span></span></div></a>', "(01/27) Fachbereichsleitung Sprachen (w-m-d) der Volkshochschule"),
])
def test_the_title_of_a_card(card, title):
    assert _titles(f"<main>{card}</main>") == [title]


def test_a_table_of_ads_whose_link_is_only_the_reference_number():
    # Uni Trier: Der Link heißt "a51/26", die Stelle steht in der nächsten Spalte
    html = """<main><h2>Akademische/Wissenschaftliche Mitarbeiter/-innen</h2><table><tr><th>Kennziffer</th><th>Stelle</th><th>Bereich</th></tr>
      <tr><td><a href="/a51_26_Anglistik.pdf">a51/26 </a></td><td>Wissenschaftliche*r Mitarbeiter*in (m/w/d) (E 13 TV-L, 75 %, befristet zur
      Qualifikation nach WissZeitVG)</td><td>FB II - Anglistik (Prof. Rossa)</td></tr></table></main>"""
    found = pages.jobs_from_page(html, "https://www.uni-trier.de/jobs", "Uni Trier")
    assert [(s.title, s.url) for s in found if ".pdf" in s.url] == [("Wissenschaftliche*r Mitarbeiter*in (m/w/d)", "https://www.uni-trier.de/a51_26_Anglistik.pdf")]
    assert "Anglistik" in next(s for s in found if ".pdf" in s.url).context


@pytest.mark.parametrize("html", [
    # Volkshochschulen klappen ihre Stellen auf: Die Überschrift ist ein Knopf (Ludgerus-Werk) oder ein <summary>
    '<h4 class="accordion-header"><button type="button">Kursleitung Deutsch als Fremdsprache (w/m/d)</button></h4><div>Ab Januar</div>',
    "<details><summary>Kursleitung Deutsch als Fremdsprache (w/m/d)</summary><p>Ab Januar</p></details>",
    # Joomla packt die Liste in ein Formular (Komm-Aktiv), daneben steht viel anderer Text
    '<form><table><tr><th><a href="/kursleitung.html">Kursleitung Deutsch als Fremdsprache (w/m/d)</a></th></tr></table></form><p>' + "Über uns. " * 60 + "</p>",
    # Klasse mit "menu" um den ganzen Inhalt (AWO Heinsberg)
    '<div class="page menu"><article><h4><a href="/kursleitung.html">Kursleitung Deutsch als Fremdsprache (w/m/d)</a></h4></article></div>',
])
def test_ads_in_buttons_forms_and_oddly_named_boxes(html):
    assert "Kursleitung Deutsch als Fremdsprache (w/m/d)" in _titles(f"<html><body>{html}</body></html>")


def test_links_that_are_no_ad_do_not_count_as_one():
    # Hamburger Volkshochschule: Hinter der Überschrift kommt zuerst die Entgelttabelle, dann die Anzeige
    html = """<main><h3>Stellenanzeige: Mitarbeiterin bzw. Mitarbeiter (m/w/d) im Marketing</h3><p>Bezahlung: <a href="https://www.tdl-online.de/TV-L/Entgelttabelle.pdf">EGr. 11</a></p>
      <p><a href="https://stellen.hamburg.de/index.php?ac=jobad&amp;id=44945">Stellenanzeige: Mitarbeiterin bzw. Mitarbeiter (m/w/d) im Marketing | Stellenportal | Freie und Hansestadt Hamburg</a></p></main>"""
    found = career_pages.one_per_ad(pages.jobs_from_page(html, "https://www.vhs-hamburg.de/jobs", "VHS Hamburg"))
    assert [(s.title, s.url) for s in found if "Marketing" in s.title] == [
        ("Mitarbeiterin bzw. Mitarbeiter (m/w/d) im Marketing", "https://stellen.hamburg.de/index.php?ac=jobad&id=44945")]
    # PROFIL KOLLEG: Das Wort "DaF" ist ein Link auf die Startseite einer fremden Seite
    html = '<main><p><strong>Lehrkräfte für Deutsch als Fremdsprache (<a href="http://www.deutsch-als-fremdsprache.de/">DaF</a>)</strong></p></main>'
    assert not [s for s in pages.jobs_from_page(html, "https://www.profil-kolleg.de/karriere/", "X") if "deutsch-als-fremdsprache.de" in s.url]


@pytest.mark.parametrize("raw, title", [
    ("+ Wissenschaftliche*r Mitarbeiter*in im Bereich Lieferketten", "Wissenschaftliche*r Mitarbeiter*in im Bereich Lieferketten"),  # TH Köln
    ("Bibliothekar*in (w/m/d) TUV2612-05", "Bibliothekar*in (w/m/d)"),  # Uni Köln
    ("Bibliothekarin/ Bibliothekar (w/m/d) [V000011594]", "Bibliothekarin/ Bibliothekar (w/m/d)"),  # RWTH
    ("Bibliothekar:in (w/m/d) (Kennziffer SG21)", "Bibliothekar:in (w/m/d)"),  # Uni Bremen
    ("Lehrkräfte (m/w/d) Ihre Aufgaben Unterricht in Deutschkursen", "Lehrkräfte (m/w/d)"),
    ("Lehrkraft (m/w/d) für Deutsch", "Lehrkraft (m/w/d) für Deutsch"),
])
def test_leftovers_around_a_title_are_removed(raw, title):
    assert pages.clean_title(raw) == title


def test_an_address_behind_the_title_is_the_place():
    # CJD: "Schulbibliothekar (w/m/d) für unsere Christophorusschule 34596 Bad Zwesten Teilzeit"
    html = """<main><a href="/1">Schulbibliothekar (w/m/d) für unsere Christophorusschule 34596 Bad Zwesten Teilzeit</a>
      <a href="/2">Verwaltungshelfer (w/m/d) für unsere Sprachschule 44339 Dortmund Geringfügige Beschäftigung</a>
      <a href="/3">Redakteur (m/w/d) Werderstraße 10, 69469 Weinheim</a><a href="/4">Lehrkraft (m/w/d) ab 15000 Euro</a></main>"""
    assert [(s.title, s.place) for s in pages.jobs_from_page(html, "https://x.de", "X")] == [
        ("Schulbibliothekar (w/m/d) für unsere Christophorusschule", "34596 Bad Zwesten"), ("Verwaltungshelfer (w/m/d) für unsere Sprachschule", "44339 Dortmund"),
        ("Redakteur (m/w/d)", "69469 Weinheim"), ("Lehrkraft (m/w/d) ab 15000 Euro", "")]


def test_one_broken_byte_does_not_garble_the_page():
    # Türkische Gemeinde in Schleswig-Holstein: UTF-8 mit einem einzelnen falschen Zeichen
    class Answer:
        content = "Lehrkraft für Integrationskurse in Lübeck, Neumünster".encode() + b" \xa0 "
        encoding = "ISO-8859-1"
        apparent_encoding = "Windows-1250"

        @property
        def text(self):
            return self.content.decode(self.encoding, "replace")
    assert net.decode(Answer()).startswith("Lehrkraft für Integrationskurse in Lübeck, Neumünster")
    latin = Answer()
    latin.content, latin.apparent_encoding = "Lehrkräfte für Lübeck".encode("latin-1"), "ISO-8859-1"
    assert net.decode(latin) == "Lehrkräfte für Lübeck"


# ---------- Suche im Fließtext, zweite Durchsicht ----------
@pytest.mark.parametrize("text, title", [
    # Bénédict-Akademie Koblenz
    ("Wir suchen Lehrkräfte und (Job-)Coaches (m/w/d) Ihre Aufgaben Unterricht in Deutschkursen", "Lehrkräfte gesucht: Deutschkurse"),
    # Lern- und Förderzentrum Bruchsal
    ("Sie suchen eine Festanstellung als Lehrkraft oder in freier Mitarbeit in Integrationskursen und haben eine BAMF-Zulassung?", "Lehrkraft gesucht: Integrationskurse"),
    # PROFIL KOLLEG
    ("Als renommierter Anbieter sind wir immer wieder auf der Suche nach Lehrkräften für Deutsch als Fremdsprache.", "Lehrkräfte für Deutsch als Fremdsprache"),
    # Dolmetscher-Institut Münster
    ("Haben Sie Interesse für das Dolmetscher-Institut als Dozent*in im Bereich Integrationskurse (DaF/DaZ) tätig zu werden?", "Dozent*in im Bereich Integrationskurse (DaF/DaZ)"),
    # SprachHaus Köln
    ("Wenn du gern unterrichtest, zugelassene Lehrkraft für Integrationskurse und/oder BSK bist, melde dich mit Lebenslauf bei uns", "Lehrkraft für Integrationskurse"),
    # Sprachschule Dr. Ridder
    ("Wir suchen eine zugelassene Lehrkraft optimal mit Alpha-Qualifizierung zur Verstärkung unseres Teams", "Lehrkraft gesucht: Integrationskurse"),
])
def test_more_ways_to_look_for_teachers(text, title):
    wanted = career_pages.wanted_in_text(f"<main><p>{text}</p></main>", "https://x.de/jobs", "X")
    assert wanted is not None and wanted.title == title


def test_figures_about_the_school_are_no_ad():
    # Bildungszentrum des Handels Siegen, im Seitenkopf
    html = "<main><p>Über 700 Kurse Über 200 Dozenten (m/w/d) Bis zu 100 % Förderung INTEGRATIONSKURSE BILDUNGSANGEBOTE</p></main>"
    assert career_pages.wanted_in_text(html, "https://x.de/jobs", "X") is None


def test_places_for_trainees_are_no_ad():
    # Private Handelsschule Stendal sucht Betriebe für ihre Kursteilnehmer
    title = "Wir suchen: Möglichkeiten zur Betriebsbesichtigung, Berufsorientierungstage, Praktikumsplätze und sprachkursbegleitende Einstiegsmöglichkeiten"
    assert not career_pages.is_ad(ad(title, context="Deutsch als Fremdsprache"), AREAS)


# ---------- Orte ----------
def _read(tmp_path, entry, html):
    """Eine einzelne Seite lesen, mit genau diesem Eintrag."""
    path = tmp_path / "eine.yaml"
    path.write_text(yaml.safe_dump({"gruppe": {"country": "Deutschland", "pages": [entry]}}, allow_unicode=True), encoding="utf-8")

    class Net:
        def text(self, url, **kw):
            return html
    return career_pages.search(Net(), {"file": path}, {}, AREAS, today=date(2026, 12, 27))[0]


def test_the_employers_places_are_kept_as_a_fallback(tmp_path):
    entry = {"name": "Akademie", "url": "https://a.de/jobs", "places": ["Aachen", "Leverkusen", "Düren", "Alsdorf"]}
    page = '<main><a href="/1">Lehrkraft für Integrationskurse (m/w/d)</a><a href="/2">Lehrkraft für Deutsch (m/w/d) in Düren</a></main>'
    assert [(s.place, s.sites) for s in _read(tmp_path, entry, page)] == [("", entry["places"]), ("Düren", entry["places"])]


def test_the_employers_name_is_not_part_of_the_place(tmp_path):
    # Personio nennt bei Suhrkamp als Ort "Suhrkamp Verlag Berlin"
    entry = {"name": "Suhrkamp Verlag", "url": "https://s.de/", "link_contains": "/job/", "places": ["Berlin"]}
    page = '<main><a href="/job/1"><h3>Volontariat Lektorat (m/w/d)</h3> Suhrkamp Verlag Berlin Teilzeit</a></main>'
    assert [s.place for s in _read(tmp_path, entry, page)] == ["Berlin"]


# ---------- Dritte Durchsicht: ganze Anzeigen auf der Seite selbst, Adressen ----------
def test_relative_addresses_follow_the_base_of_the_page():
    html = '<html><head><base href="https://www.x.de/"></head><body><main><a href="jobs/lehrkraft.html">Lehrkraft für Deutsch (m/w/d)</a></main></body></html>'
    assert [s.url for s in pages.jobs_from_page(html, "https://www.x.de/ueber-uns/karriere/", "X")] == ["https://www.x.de/jobs/lehrkraft.html"]
    assert [s.url for s in pages.jobs_from_links(html, "https://www.x.de/ueber-uns/karriere/", "X", "jobs/")] == ["https://www.x.de/jobs/lehrkraft.html"]


@pytest.mark.parametrize("url", ["http://localhost:8080/JOBANGEBOT.pdf", "http://127.0.0.1/a.pdf", "http://192.168.0.7/a.pdf"])
def test_addresses_of_the_own_computer_are_never_opened(url):
    # difo Dresden verlinkt eine Anzeige auf dem Rechner, auf dem die Seite entstanden ist
    assert not [s for s in pages.jobs_from_page(f'<main><a href="{url}">Dozent*in für Deutsch (m/w/d)</a></main>', "https://difo.de/jobs", "X") if s.url == url]


NARR = """<main><p>Die NARR VERLAGE gehören zu den führenden Wissenschaftsverlagen.</p>
  <h2 class="narr-job__titel">Volontär*in (m / w / d) für die Geisteswissenschaften</h2>
  <h3>Ihre Aufgaben</h3><p>Sie sind zuständig für die redaktionelle Bearbeitung von Manuskripten und die Kommunikation mit Autor*innen.</p>
  <h3>Ihr Profil</h3><p>Sie haben ein geisteswissenschaftliches Studium abgeschlossen, idealerweise mit sprachwissenschaftlichem Schwerpunkt.</p>
  <h2>Mitarbeiter*in Vertrieb (m/w/d)</h2><h2>Ihre Aufgaben</h2><p>Sie betreuen den Buchhandel im Süden und fahren viel mit dem Auto umher.</p>
  <h2>Kontakt</h2><p>Frau Muster</p></main>"""


def test_an_ad_on_the_page_itself_is_read_with_its_sections(tmp_path):
    # Narr Francke Attempto, Berlitz, VHS Böblingen und rund 60 weitere: Die Seite ist die Anzeige, ihr Text folgt auf die Überschrift
    jobs = _read(tmp_path, {"name": "Narr", "url": "https://www.narr.de/stellenanzeige", "places": ["Tübingen"]}, NARR)
    assert [s.title for s in jobs] == ["Volontär*in (m / w / d) für die Geisteswissenschaften"]
    assert "geisteswissenschaftliches Studium" in jobs[0].description and "Buchhandel" not in jobs[0].description


def test_sections_with_headings_of_the_same_size_belong_to_the_ad():
    text = pages.section_text(NARR, "mitarbeiter-in-vertrieb-m-w-d")
    assert "Sie betreuen den Buchhandel" in text and "Frau Muster" not in text and "geisteswissenschaftliches" not in text


def test_a_heading_without_text_stays_unread(tmp_path):
    page = "<main><h3>Lehrkraft für Deutsch (m/w/d)</h3><p>Ab sofort</p></main>"
    assert _read(tmp_path, {"name": "X", "url": "https://x.de/jobs"}, page)[0].description == ""


def test_an_automatic_end_date_does_not_remove_an_ad_the_employer_still_lists():
    # Eckert Schulen: validThrough liegt immer einen Monat hinter dem Einstellen, die Anzeige steht im Dezember noch da
    from hss_job_finder import details
    def read(listed):
        s = Job(source="Eckert", title="Lehrkraft (w/m/d) für Deutsch als Fremdsprache", url="https://e.de/1", still_listed=listed)
        s.from_page = {"deadline": "2026-07-18"}
        details._from_ad(s, "Wir suchen eine Lehrkraft für Deutsch als Fremdsprache. " * 10, {}, date(2026, 12, 27))
        return s.deadline
    assert (read(True), read(False)) == ("", "2026-07-18")


@pytest.mark.parametrize("raw, title", [
    ('Lehrkraft (m/w/d) im Bereich "Deutsch" - KBA2026-68', 'Lehrkraft (m/w/d) im Bereich "Deutsch"'),  # Kolping
    ("Wissenschaftliche*r Mitarbeiter*in (m/w/d) E 13 TV-L, 65 %, befristet bis zum 31. Dezember 2030", "Wissenschaftliche*r Mitarbeiter*in (m/w/d)"),
    ("eine Lehrkraft für einen Berufssprachkurs", "Lehrkraft für einen Berufssprachkurs"),  # IFAK Bochum
    # Uni Greifswald: Kennziffer, Tag, Rubrik und Frist hinter dem Titel
    ("Bibliothekar*in - Leitung der Bereichsbibliothek 26/D11", "Bibliothekar*in - Leitung der Bereichsbibliothek"),
    ("Bibliothekar*in - Leitung der Bereichsbibliothek 26/D11 26.10.2026 | Nichtwissenschaftliches Personal | Frist: 16.11.2026",
     "Bibliothekar*in - Leitung der Bereichsbibliothek"),
    # Stadt Magdeburg
    ("Fachreferent/in Stadtarchiv (m/w/d) bis Datum: 18.01.2027 Arbeitnehmer | TVöD-VKA E 14", "Fachreferent/in Stadtarchiv (m/w/d)"),
    # Stadt Chemnitz: Kennziffer davor, Umfang und Entgelt dahinter
    ("41/13 - Koordinator:in (m/w/d) Bibliotheksprojekte Vollzeit, Teilzeit möglich unbefristet EG 9b", "Koordinator:in (m/w/d) Bibliotheksprojekte"),
    ("50-10/04 - Ansprechpartner:in (m/w/d) Arbeitsmarktintegration Vollzeit, Teilzeit möglich befristet EG 9a",
     "Ansprechpartner:in (m/w/d) Arbeitsmarktintegration"),
    ("Bibliothekarin bzw. Bibliothekar (m/w/d) - 11/0440/2", "Bibliothekarin bzw. Bibliothekar (m/w/d)"),  # Stadt Salzgitter
    ("248/2027 Wissenschaftliche Mitarbeiterin/Wissenschaftlicher Mitarbeiter (m/w/d) Germanistik",
     "Wissenschaftliche Mitarbeiterin/Wissenschaftlicher Mitarbeiter (m/w/d) Germanistik"),  # Uni Magdeburg
    ("Lehrkraft Klasse 5/6 Deutsch als Zweitsprache", "Lehrkraft Klasse 5/6 Deutsch als Zweitsprache"),
    ("Lehrauftrag Deutsch Wintersemester 2026/27", "Lehrauftrag Deutsch Wintersemester 2026/27"),
])
def test_more_leftovers(raw, title):
    assert pages.clean_title(raw) == title


def test_ads_with_the_same_title_and_different_addresses_all_count():
    title = "Wissenschaftliche*r Mitarbeiter*in (m/w/d)"
    html = f"""<main><ul><li><a href="/1.pdf">{title}</a> Germanistik, bis 10.01.2027</li><li><a href="/2.pdf">{title}</a> Anglistik, bis 11.01.2027</li>
      <li><a href="/2.pdf">{title}</a> Anglistik, bis 11.01.2027</li></ul><h3>{title}</h3><p>Zwei Stellen</p></main>"""
    assert [s.url for s in pages.jobs_from_page(html, "https://x.de/jobs", "X")] == ["https://x.de/1.pdf", "https://x.de/2.pdf"]


def test_empty_links_take_the_heading_of_their_card():
    # hochschul-job.de: Der Link über der Karte ist leer, die Überschrift steht daneben. Bis 28.12.2026 stand jede Stelle doppelt auf der Seite.
    html = """<main><ul><li><a href="https://h.de/job/webarchiv/" class="job_listing-clickbox"></a><div><h3>Wissenschaftliche*r Mitarbeiter*in im Projekt „Webarchivierung“</h3>
      <div>Kenntnisse qualitativer Forschungsmethoden</div></div><a href="#" class="job-category"></a><a href="https://h.de/fachgebiet/linguistik/">Linguistik</a></li>
      <li><a href="https://h.de/job/research/" class="job_listing-clickbox"></a><h3>Research Assistant Position 20 – 40 %</h3><p>Master's student in Linguistics</p></li></ul>
      <div><h3>Aktuelles</h3><ul><li>Dozent*in für Deutsch gesucht <a href="/1.pdf">hier</a></li><li>Praktikum DaF in Prag <a href="/2.pdf">hier</a></li></ul></div></main>"""
    found = {}
    for s in pages.jobs_from_page(html, "https://h.de/liste", "X"):
        found.setdefault(s.url, (s.title, s.context))  # je Adresse zählt der erste Eintrag, wie in cli.select
    assert found["https://h.de/job/webarchiv/"][0] == "Wissenschaftliche*r Mitarbeiter*in im Projekt „Webarchivierung“"
    assert "qualitativer Forschungsmethoden" in found["https://h.de/job/webarchiv/"][1]
    assert found["https://h.de/job/research/"][0] == "Research Assistant Position 20 – 40 %"
    assert not [url for url in found if "#wissenschaftliche" in url or "#research" in url]
    # Eine Überschrift über mehreren solchen Links gehört zu keinem von ihnen
    assert found["https://h.de/1.pdf"][0].startswith("Dozent*in für Deutsch") and found["https://h.de/2.pdf"][0].startswith("Praktikum DaF")


def test_one_application_form_for_all_ads_of_a_page():
    """Akademischer Verein zu Euregio, 28.12.2026: Unter jeder Stelle führt "Jetzt bewerben" zum selben Formular auf derselben Seite. Die
    Stellen bekamen alle dessen Adresse, und übrig blieb nur eine davon."""
    apply = '<a class="elementor-button" href="https://akademie.example/stellen/#bewerbung"><span>Jetzt bewerben</span></a>'
    html = f"""<main><h2>Stellenangebote</h2>
      <div class="e-con"><h3>Erzieher/in</h3><p>Sie betreuen eine Spielgruppe mit Kindern.</p>{apply}</div>
      <div class="e-con"><h3>Lehrkraft für Integrationskurse (A1-B1)</h3><p>Sie unterrichten einen Kurs mit maximal 25 Teilnehmern.</p>{apply}</div>
      <div class="e-con"><h3>Lehrkraft für Berufssprachkurse (A2-C2)</h3><p>Sie unterrichten einen Kurs von maximal 16 Teilnehmern.</p>{apply}</div>
      <h2 id="bewerbung">Bewerbung</h2><form><input name="name"></form></main>"""
    # Das Formular kann auch eine eigene Seite sein
    for page, address in ((html, "https://akademie.example/stellen/"), (html, "https://akademie.example/stellen"),
                          (html.replace("stellen/#bewerbung", "kontakt/"), "https://akademie.example/stellen/")):
        found = {s.title: s for s in career_pages.one_per_ad(pages.jobs_from_page(page, address, "Akademie"))}
        integration, vocational = (found[f"Lehrkraft für {course}"] for course in ("Integrationskurse", "Berufssprachkurse"))
        assert integration.url != vocational.url and "25 Teilnehmern" in integration.context and "16 Teilnehmern" in vocational.context
    # Dieselbe Anzeige in der Liste und als Empfehlung behält ihre Adresse
    twice = """<main><div><h3>Stelle des Monats</h3><a href="/job/1">mehr</a></div><div><h3>Lehrkraft DaF (m/w/d)</h3><a href="/job/1">mehr</a></div></main>"""
    assert "https://akademie.example/job/1" in {s.url for s in pages.jobs_from_page(twice, "https://akademie.example/stellen/", "Akademie")}
    # Ein Link mit eigenem Titel auf dieselbe Seite bleibt eine Stelle
    listed = '<main><ul><li><a href="https://akademie.example/stellen/#s1">Lehrkraft für Deutsch als Fremdsprache</a></li></ul></main>'
    assert [s.url for s in pages.jobs_from_page(listed, "https://akademie.example/stellen/", "Akademie")] == ["https://akademie.example/stellen/#s1"]


IDS = """<main><h1>Stellenausschreibungen</h1><p><a href="/org/karriere/stellen/stelle1/">eine Stelle als wissenschaftliche/r Mitarbeiter/in (m/w/d)
  (Kennziffer 15/2026)</a> in der Abteilung Digitale Sprachwissenschaft ( Bewerbungsfrist: 22.01.2027)</p>
  <p><a href="/org/karriere/stellen/stelle4/">eine Stelle als ungeprüfte/geprüfte (BA) studentische Hilfskraft</a> in der Abteilung Grammatik ( Bewerbungsfrist: 01.01.2027 )</p>
  <p><a href="/org/karriere/promotion-am-ids/">Doktorandinnen und Doktoranden am IDS</a></p></main>"""


def test_addresses_that_carry_one_ad_after_the_other():
    """IDS Mannheim: /stelle1/ gehört heute zu dieser und in drei Monaten zu einer anderen Anzeige. Dann zählt der Titel mit, sonst gälte die neue
    Anzeige als schon gesehen und schon gelesen."""
    entry = {"name": "IDS Mannheim", "url": "https://ids.de/org/karriere/stellen/", "link_contains": "/stellen/stelle", "reused_addresses": True}
    first, second = pages.jobs_in(None, IDS, entry, {})
    assert (first.title, second.title) == ("wissenschaftliche/r Mitarbeiter/in (m/w/d)", "ungeprüfte/geprüfte (BA) studentische Hilfskraft")
    assert "22.01.2027" in first.context and "Digitale Sprachwissenschaft" in first.context
    # Alle Forschungsabteilungen des Instituts sind Linguistik, auch wenn das Wort nicht dasteht
    from hss_job_finder import filters
    assert all(filters.score(s, [], filters.AREAS) and "linguistics" in s.areas for s in (first, second))
    later = pages.jobs_in(None, IDS.replace("wissenschaftliche/r Mitarbeiter/in", "Dokumentar/in"), entry, {})[0]
    assert later.url == first.url and later.key != first.key
    assert pages.jobs_in(None, IDS, {**entry, "reused_addresses": False}, {})[0].key != first.key
    # Der Merkzettel für ausgefallene Quellen behält es bei
    from hss_job_finder.state import STORED_FIELDS
    assert Job(**{f: getattr(first, f) for f in STORED_FIELDS}).key == first.key


# Portal aller niederländischen Hogescholen: Die Karten stehen nur in den Daten, aus denen der Browser die Seite baut (Next.js)
HBO = r"""<html><body><main><h1>Alle vacatures</h1></main><script>self.__next_f.push([1,"6c:[\"$\",\"$L19\",\"01a2\",{\"data-testid\":\"VacancyCard\",
\"href\":\"/vacatures/docent-duits-1\",\"aria-label\":\"Docent Duits, lerarenopleiding, Hogeschool Rotterdam\",\"className\":\"group\"}]\n"])</script>
<script>self.__next_f.push([1,"6d:[\"$\",\"li\",null,{\"aria-label\":\"Locatie: Rotterdam\"}],[\"$\",\"li\",null,{\"aria-label\":\"Dienstverband: Tijdelijk\"}]\n"])</script>
<script>self.__next_f.push([1,"6e:[\"$\",\"$L19\",\"01a3\",{\"href\":\"/vacatures/coordinator-productie\",\"aria-label\":\"Coördinator Productie, Codarts Hogeschool voor de Kunsten\"}],
[\"$\",\"a\",null,{\"href\":\"/vacatures/favorieten\",\"className\":\"x\"}]\n"])</script></body></html>"""


def test_cards_that_only_the_page_data_holds(tmp_path):
    found = pages.jobs_in(None, HBO, {"name": "Werken bij hogescholen", "url": "https://hbo.nl/vacatures?search=duits", "card_data": "/vacatures/",
                                      "country": "Niederlande"}, {})
    assert [(s.title, s.employer, s.place, s.url, s.country) for s in found] == [
        ("Docent Duits, lerarenopleiding", "Hogeschool Rotterdam", "Rotterdam", "https://hbo.nl/vacatures/docent-duits-1", "Niederlande"),
        ("Coördinator Productie", "Codarts Hogeschool voor de Kunsten", "", "https://hbo.nl/vacatures/coordinator-productie", "Niederlande")]
    # Der Name in der Liste ist nicht der Arbeitgeber, wenn die Karte einen nennt
    jobs = _read(tmp_path, {"name": "Werken bij hogescholen", "url": "https://hbo.nl/vacatures?search=duits", "card_data": "/vacatures/", "employer": ""}, HBO)
    assert [(s.title, s.employer, s.place) for s in jobs] == [("Docent Duits, lerarenopleiding", "Hogeschool Rotterdam", "Rotterdam")]


def test_only_the_named_pages_are_read(tmp_path):
    path = tmp_path / "career_pages.yaml"
    path.write_text("g:\n  pages:\n" + "".join(f"    - {{name: {n}, url: 'https://{n}.de/jobs'}}\n" for n in ("eins", "zwei")), encoding="utf-8")
    asked = []

    class Net:
        def text(self, url, **kw):
            asked.append(url)
            return PAGE.format("x")
    career_pages.search(Net(), {"file": path, "names": ["zwei"]}, {}, AREAS)
    assert asked == ["https://zwei.de/jobs"]


def test_the_checker_reads_entries_of_the_list_too(tmp_path, monkeypatch):
    from hss_job_finder import check_pages
    path = tmp_path / "career_pages.yaml"
    path.write_text("g:\n  country: Deutschland\n  pages:\n    - {name: VHS Kiel, url: 'https://kiel.de/jobs', places: [Kiel]}\n    - {name: VHS Ulm, url: 'https://ulm.de/jobs'}\n",
                    encoding="utf-8")

    class Offline:
        blocked = frozenset()

        def text(self, url, **kw):
            return PAGE.format("Kiel")

        def get(self, url, **kw):
            raise requests.ConnectTimeout("nichts")
    cfg = {"areas": ["daf"], "sources": {"pages": {"list": []}, "career_pages": {"enabled": True, "file": str(path)}}}
    lines = list(check_pages.try_sources("vhs kiel", Offline(), cfg))
    assert lines[0] == "== VHS Kiel" and lines[1].endswith("1 davon passen") and any("Lehrkraft für Integrationskurse (m/w/d) | Kiel" in line for line in lines)
    assert not any("Ulm" in line for line in lines)


def test_links_that_unfold_a_section_are_headings():
    """TU Dresden, DaZ/DaF (28.12.2026): Der Titel klappt den Text auf (<a href="#" class="accordion-title">), der Link darin heißt nur
    "Stellenausschreibung" oder "hier"."""
    html = """<main><h1>Praktikums- und Jobangebote</h1><div class="accordion" data-accordion="">
      <div class="accordion-item"><a href="#" class="no-icon accordion-title">22.10.2026: Stellenausschreibung Lehrkraft Deutsch als Fremdsprache am John Paul College</a>
        <div class="accordion-content"><p>Hier finden Sie die <a href="/dateien/john-paul-college">Stellenausschreibung</a> mit näheren Informationen.</p></div></div>
      <div class="accordion-item"><a href="#collapse2" class="accordion-title">05.06.2026: Praktikum am DACH-Institut in Medellín, Kolumbien</a>
        <div class="accordion-content"><p>Das Institut sucht motivierte Praktikant:innen für Deutsch als Fremdsprache. Bewerbung bis 15.01.2027.</p></div></div>
      </div></main>"""
    url = "https://tu-dresden.example/stellenangebote"
    found = {s.title: s for s in career_pages.one_per_ad(pages.jobs_from_page(html, url, "TU Dresden, DaZ/DaF"))}
    school, institute = found["Lehrkraft Deutsch als Fremdsprache am John Paul College"], found["Praktikum am DACH-Institut in Medellín, Kolumbien"]
    assert (school.url, school.date_text) == ("https://tu-dresden.example/dateien/john-paul-college", "2026-10-22")
    assert institute.date_text == "2026-06-05" and "Praktikant:innen" in institute.context
    assert "Bewerbung bis 15.01.2027" in pages.section_text(html, institute.url.split("#", 1)[1])
    assert "John Paul" not in pages.section_text(html, institute.url.split("#", 1)[1])


def test_a_menu_that_unfolds_is_no_heading():
    html = '<main><a href="#" class="accordion-title"><h3>Dozent:in Deutsch als Fremdsprache</h3></a><a href="/x" class="accordion-title">Lektorat</a></main>'
    titles = _titles(html)
    assert titles.count("Dozent:in Deutsch als Fremdsprache") == 1


def test_jobs_for_students_count_as_an_ad():
    # die deutSCHule (Berlin), 28.12.2026
    s = Job(source="X", title="Werkstudierende: Deutsch als Fremdsprache (DaF) – Lehre (12h/Woche)", url="https://x.example/#a", require_job_word=True)
    assert career_pages.is_ad(s, ["daf"])
    s = Job(source="X", title="Studentische Hilfskraft Deutsch als Fremdsprache", url="https://x.example/#b", require_job_word=True)
    assert career_pages.is_ad(s, ["daf"])


def test_a_heading_right_above_its_longer_twin_is_the_same_ad():
    # ILS Zürich und ILS Basel (28.12.2026): Der Titel zum Aufklappen und die Überschrift darunter nennen dieselbe Stelle
    html = """<main><h3>Sprachkursleiter/in Deutsch</h3><h4>Sprachkursleiter/in Deutsch auf Stundenbasis, ab sofort</h4><p>Planung und Durchführung von
      Sprachkursen mit Erwachsenen auf den Niveaus A1 bis C1</p>
      <h3>Lehrkraft Deutsch (m/w/d)</h3><p>In Teilzeit, Unterricht am Vormittag und am Nachmittag</p><h3>Lehrkraft Deutsch (m/w/d) in Vollzeit</h3><p>Ab März</p></main>"""
    found = career_pages.one_per_ad(pages.jobs_from_page(html, "https://x.example/offene-stellen/", "ILS Zürich"))
    assert [s.title for s in found] == ["Sprachkursleiter/in Deutsch auf Stundenbasis, ab sofort", "Lehrkraft Deutsch (m/w/d)", "Lehrkraft Deutsch (m/w/d) in Vollzeit"]


# ---------- Die Liste der Stellen auf einer eigenen Seite (31.12.2026) ----------
def _site(tmp_path, answers, forbidden=(), **entry):
    """Eine Karriereseite mit Unterseiten lesen. Gibt die Titel und die abgerufenen Adressen zurück."""
    path = tmp_path / "eine.yaml"
    first = next(iter(answers))
    path.write_text(yaml.safe_dump({"gruppe": {"country": "Österreich", "pages": [{"name": "BFI", "url": first, "places": ["Wien"], **entry}]}}, allow_unicode=True), encoding="utf-8")
    asked = []

    class Net:
        def allowed(self, url):
            return url not in forbidden

        def text(self, url, **kw):
            asked.append(url)
            if url not in answers:
                raise requests.HTTPError(f"HTTP 404 bei {url}")
            return answers[url]
    state = {}
    jobs, _ = career_pages.search(Net(), {"file": path}, state, AREAS, today=date(2026, 12, 31))
    return [s.title for s in jobs], asked, state["sources"]["BFI"]


START = '<main><h2>Arbeiten beim BFI</h2><p>Wir freuen uns auf Sie.</p><a href="/karriere/benefits">Unsere Benefits</a><a href="{}">{}</a></main>'
LIST = '<main><a href="/job/1">Trainer:in Deutsch als Fremdsprache (m/w/d)</a><a href="/job/2">Trainer:in Mechatronik</a></main>'


@pytest.mark.parametrize("label", ["Aktuelle Jobangebote", "Alle offenen Stellen bei der AOZ", "Zu den aktuellen Stellenangeboten", "Hier zu unseren offenen Stellen",
                                   "Offene Stellen", "Stellenangebote", "Zur Jobbörse"])
def test_the_link_to_the_list_of_ads_is_followed(tmp_path, label):
    """BFI Wien, BFI Steiermark, AOZ, DAA: Die Karriereseite wirbt nur, die Stellen stehen eine Seite weiter."""
    titles, asked, source = _site(tmp_path, {"https://bfi.example/karriere": START.format("/karriere/offene-stellen", label), "https://bfi.example/karriere/offene-stellen": LIST})
    assert titles == ["Trainer:in Deutsch als Fremdsprache (m/w/d)"] and len(asked) == 2 and source["jobs"] >= 2


def test_the_list_of_ads_may_lie_on_another_server_but_not_against_its_rules(tmp_path):
    pages_ = {"https://aoz.example/jobs": START.format("https://jobs.aoz.example/liste", "Alle offenen Stellen"), "https://jobs.aoz.example/liste": LIST}
    assert _site(tmp_path, pages_)[0] and not _site(tmp_path, pages_, forbidden={"https://jobs.aoz.example/liste"})[0]
    assert _site(tmp_path, {"https://aoz.example/jobs": pages_["https://aoz.example/jobs"]})[2].get("error") is None  # die Unterseite fehlt, die Seite selbst nicht


@pytest.mark.parametrize("label, address", [("Interne Stellenausschreibungen", "/intern"), ("Initiativbewerbung", "/initiativ"), ("Stellenangebote", "/karriere"),
                                            ("Offene Stellen", "/karriere#offen"), ("Lehrkraft für Deutsch (m/w/d)", "/job/7")])
def test_other_links_are_not_followed(tmp_path, label, address):
    _, asked, _ = _site(tmp_path, {"https://bfi.example/karriere": START.format(address, label)})
    assert asked == ["https://bfi.example/karriere"]


def test_file_names_become_titles(tmp_path):
    """BFI Tirol (31.12.2026) nennt seine Ausschreibungen wie die Dateien: "TR" heißt dort Trainer/in."""
    entry = {"name": "BFI Tirol", "url": "https://bfi.example/jobs", "link_contains": "/f/AMS/", "places": ["Innsbruck", "Reutte"]}
    page = ('<main><a href="/f/AMS/1/AMS_DaF_Reutte_12-2026.pdf">TR_Deutsch-als-Fremdsprache</a>'
            '<a href="/f/AMS/2/AMS_LGL_Reutte_11-2026.pdf">Lehrgangsleitung_Deutsch-als-Fremdsprache(DaF)</a><a href="/f/AMS/3/x.pdf">TR_PSA_Chemie+Physik</a></main>')
    assert [s.title for s in _read(tmp_path, entry, page)] == ["Trainer/in Deutsch als Fremdsprache", "Lehrgangsleitung Deutsch als Fremdsprache (DaF)"]


# ---------- Kursträger des BAMF: Sprachunterricht ist dort Deutsch (31.12.2026) ----------
@pytest.mark.parametrize("title, wanted", [
    ("Sprachdozent (m/w/d)", True), ("Sprachdozenten/-innen für berufsbezogenes Sprachcoaching (m/w/d)", True),   # TERTIA
    ("qualifizierte muttersprachliche Sprachtrainer/innen auf Honorarbasis", True),                             # inlingua Stuttgart
    ("Sprachtrainer/in Italienisch", False), ("Sprachlehrer Englisch (m/w/d)", False), ("Dozent (m/w/d) Mathematik", False),
])
def test_language_teachers_at_course_providers_teach_german(tmp_path, title, wanted):
    entry = {"name": "TERTIA", "url": "https://t.example/jobs", "places": ["Köthen"]}
    page = f'<main><a href="/job/1">{title}</a></main>'
    assert bool(_read(tmp_path, {**entry, "course_provider": True}, page)) is wanted
    assert not _read(tmp_path, entry, page)  # an anderen Schulen kann es jede Sprache sein


def test_the_list_knows_the_course_providers():
    entries = {e["name"]: e for e in career_pages.load(cli.EXAMPLE.with_name("career_pages.yaml"))}
    assert entries["TERTIA Berufsförderung"]["course_provider"] and entries["inlingua Stuttgart"]["course_provider"]
    assert entries["Sprachcaffe"]["course_provider"]  # "Sprachlehrer/in" in Frankfurt: Deutsch, Englisch, Spanisch oder Französisch
    assert not entries["Universität Leipzig"].get("course_provider")


@pytest.mark.parametrize("link, title", [
    ('<a href="/uploads/Lehrkraefte-fuer-Deutsch-als-Fremd-_Zweitsprache.pdf">Deutsch als Fremd-/Zweitsprache</a>', "Deutsch als Fremd-/Zweitsprache (Lehrkräfte gesucht)"),  # VHS Gießen
    ('<a href="/dozentinnen-gesucht-deutsch">Weiterlesen: Deutsch</a>', "Deutsch (Lehrkräfte gesucht)"),                                                                       # VHS Oldenburg
])
def test_the_address_says_who_is_wanted(tmp_path, link, title):
    entry = {"name": "VHS", "url": "https://vhs.example/jobs", "places": ["Lich"], "course_provider": True}
    assert [s.title for s in _read(tmp_path, entry, f"<main>{link}</main>")] == [title]
    other = "<main><a href='/dozentinnen-gesucht-malen'>Weiterlesen: Malen</a><a href='/kurse/deutsch'>Deutsch</a></main>"
    assert not _read(tmp_path, entry, other)


# ---------- Beschriftungen, hinter denen der Titel daneben steht (31.12.2026) ----------
def test_sprachcaffe_links_every_job_with_learn_more(tmp_path):
    def tile(title, line, link):
        return (f'<div><div class="frame"><div id="c1"></div><header><h3>{title}</h3><h4>{line}</h4></header><p>💼 Freie Mitarbeit 🕘Flexibel</p>'
                f'<p class="text-right"><a href="/karriere/deutschland/{link}">Lerne mehr</a></p></div></div>')
    page = "<main><h1>Unsere aktuellen Stellenausschreibungen</h1>" + tile("Integrationskoordinator/in", "Austauschschüler Berlin", "koordinator-berlin.htm") + \
        tile("DaF-Lehrer/in", "&nbsp;", "daf-lehrer-muenchen.htm") + tile("Buchhalter/in", "&nbsp;", "buchhalter.htm") + "</main>"
    found = _read(tmp_path, {"name": "Sprachcaffe", "url": "https://s.example/karriere.htm"}, page)
    assert {s.title: s.url.rsplit("/", 1)[-1] for s in found} == {
        "Integrationskoordinator/in": "koordinator-berlin.htm", "DaF-Lehrer/in": "daf-lehrer-muenchen.htm"}


@pytest.mark.parametrize("label", ["Zur Stellenbeschreibung", "Weiter zur Stellenbeschreibung", "Hier geht’s zur Stellenausschreibung",
                                   "zur Stellen-Ausschreibung", "zum Ausschreibungstext"])
def test_a_label_never_replaces_the_title_beside_it(tmp_path, label):
    page = "<main>" + "".join(f'<div class="kachel"><h3>{title}</h3><p>Honorarbasis</p><a href="/uploads/2026/08/{file}">{label}</a></div>' for title, file in (
        ("Gymnastik", "vhs_Gesundheit.pdf"), ("Deutsch als Fremd-/Zweitsprache", "Lehrkraefte-fuer-Deutsch-als-Fremd-Zweitsprache-1.pdf"))) + "</main>"
    entry = {"name": "VHS Landkreis Gießen", "url": "https://vhs.example/jobs", "places": ["Lich"], "course_provider": True}
    assert [s.title for s in _read(tmp_path, entry, page)] == ["Deutsch als Fremd-/Zweitsprache (Lehrkräfte gesucht)"]


def test_prolingua_looks_for_trainers_in_a_whole_sentence(tmp_path):
    page = ("<main><h2>Prolingua, ein 1983 gegründetes Sprachenzentrum, sucht für den sofortigen Eintritt erfahrene Ausbilder in "
            "DEUTSCH, LUXEMBURGISCH, FRANZÖSISCH und ENGLISCH .</h2><h3>Das Unternehmen</h3><p>Seit 40 Jahren …</p></main>")
    found = _read(tmp_path, {"name": "Prolingua", "url": "https://p.example/stellen/", "places": ["Luxemburg"]}, page)
    assert len(found) == 1 and "daf" in found[0].areas


def test_a_bold_line_is_the_title_of_a_card_without_a_heading(tmp_path):
    """NESTOR: Der Titel steht fett im Fließtext der Karte, der Link heißt nur "zur Stelle"."""
    def card(title, link):
        return (f'<div class="col-lg-4"><div class="card"><div class="card-img-top"><img src="/bild.jpeg"></div><div class="card-body"><p class="card-text"></p>'
                f'<p><strong>{title}</strong></p><div class="text-right"><a href="/karriere/{link}">zur Stelle</a></div></div></div></div>')
    page = "<main><h1>Karriere</h1><div class='row'>" + card("Dozent (m/w/d) für Integrationskurse in Emden", "dozent-m/w/d-emden") + \
        card("Jobcoach (m/w/d) in Emden", "jobcoach-m/w/d-emden") + "</div></main>"
    found = _read(tmp_path, {"name": "NESTOR", "url": "https://n.example/karriere", "places": ["Emden"]}, page)
    assert [(s.title, s.url) for s in found] == [("Dozent (m/w/d) für Integrationskurse in Emden", "https://n.example/karriere/dozent-m/w/d-emden")]


def test_without_any_text_beside_it_the_address_names_the_job():
    html = """<main><div><a href="/karriere/lehrkraft-daf-m-w-d">zur Stelle</a></div><div><a href="/karriere/jobcoach-m/w/d-emden">Stelle ansehen</a></div>
      <div><a href="/ueber-uns">mehr</a></div></main>"""
    assert [t for t, _, _ in pages.links_and_headings(html, "https://n.example/karriere")] == ["Lehrkraft daf (m/w/d)", "Jobcoach (m/w/d) Emden"]


# ---------- Listen, die erst ein Skript lädt (Vergleich mit und ohne Chrome, 31.12.2026) ----------
def test_pages_that_need_chrome_are_marked():
    entries = {e["name"]: e for e in career_pages.load(cli.EXAMPLE.with_name("career_pages.yaml"))}
    for name in ("Caritas Verband Bruchsal", "Caritasverband Konstanz", "Caritasverband für die Region Krefeld", "Caritasverband Wiesbaden-Rheingau-Taunus",
                 "DAA Baden-Württemberg", "DRK Kreis Borken", "Institut national des langues Luxembourg (INLL)", "Oskar Kämmer Schule", "Caritas Neuss",
                 "VHS Filderstadt", "VHS Neckarsulm", "VHS Lahr", "VHS Ibbenbüren", "Kolping Berufsbildung", "Ludwig Fresenius Schulen", "GESA Wuppertal"):
        assert entries[name].get("javascript"), name
    # Die Liste von FOKUS steckt in einem Fenster von join.com, dort steht sie auch ohne Skript
    assert entries["FOKUS Sprachen & Seminare Stuttgart"]["url"] == "https://join.com/companies/fokussprachen"


def test_the_log_names_a_list_that_only_a_script_fills(tmp_path, caplog):
    caplog.set_level("INFO")
    page = '<main><h2>Suchergebnisse</h2><h3><a href="{{JobOffer.Link}}">{{JobOffer.Title}}</a></h3></main>'
    entry = {"name": "Caritas", "url": "https://c.example/jobs.aspx"}
    assert _read(tmp_path, entry, page) == []
    assert "Caritas: Die Liste erscheint erst in einem Browser" in caplog.text
    caplog.clear()
    _read(tmp_path, entry, "<main><h2>Suchergebnisse</h2><h3>Koch (m/w/d)</h3></main>")
    assert "erst in einem Browser" not in caplog.text


# ---------- Titel, die nur die Rolle nennen: Worum es geht, steht in der Anzeige (31.12.2026) ----------
class Site:
    """Mehrere Seiten eines Arbeitgebers, zählt die Abrufe der Anzeigen."""
    def __init__(self, listing, ads):
        self.listing, self.ads, self.asked = listing, ads, []

    def text(self, url, **kw):
        return self.listing

    def allowed(self, url):
        return True

    def get(self, url, **kw):
        self.asked.append(url)
        r = requests.Response()
        r.status_code, r.url, r._content = 200, url, self.ads[url].encode()
        r.headers["Content-Type"] = "text/html; charset=utf-8"
        return r


def _read_site(tmp_path, site, state, provider=True, today=date(2026, 12, 31)):
    path = tmp_path / "eine.yaml"
    entry = {"name": "AWO", "url": "https://awo.example/jobs", "places": ["Neumünster"], "course_provider": provider}
    path.write_text(yaml.safe_dump({"gruppe": {"country": "Deutschland", "pages": [entry]}}, allow_unicode=True), encoding="utf-8")
    return career_pages.search(site, {"file": path}, state, AREAS, today=today)[0]


def test_the_ad_says_what_a_bare_title_leaves_out(tmp_path):
    """AWO Schleswig-Holstein: viermal "Honorarkraft (m/w/d)", gesucht werden Lehrkräfte für Integrationskurse."""
    ads = {"https://awo.example/1": "<main><h1>Honorarkraft (m/w/d)</h1><p>Für unsere Kurse in Neumünster suchen wir Honorarkräfte für Integrationskurse mit BAMF-Zulassung.</p></main>",
           "https://awo.example/2": "<main><h1>Honorarkraft (m/w/d)</h1><p>Wir suchen Honorarkräfte für die Kinderbetreuung und den Fahrdienst.</p></main>",
           "https://awo.example/3": "<main><h1>Dozent*innen gesucht</h1><p>Wir suchen Dozent*innen für Yoga, Töpfern und Deutsch als Fremdsprache.</p></main>",
           "https://awo.example/4": "<main><p>Pflege</p></main>"}
    listing = """<main><a href="/1">Honorarkraft (m/w/d)</a><a href="/2">Honorarkraft (m/w/d)</a><a href="/3">Dozent*innen gesucht</a>
      <a href="/4">Pflegefachkraft (m/w/d)</a></main>"""
    site, state = Site(listing, ads), {}
    found = _read_site(tmp_path, site, state)
    assert [(s.title, s.url, "daf" in s.areas) for s in found] == [
        ("Honorarkraft gesucht: Integrationskurse", "https://awo.example/1", True), ("Dozent*innen gesucht: Deutsch als Fremdsprache", "https://awo.example/3", True)]
    assert sorted(site.asked) == ["https://awo.example/1", "https://awo.example/2", "https://awo.example/3"]
    # Der nächste Lauf weiß es noch und fragt erst nach einer Woche wieder
    site.asked.clear()
    assert [s.title for s in _read_site(tmp_path, site, state)] == [s.title for s in found] and site.asked == []
    _read_site(tmp_path, site, state, today=date(2027, 1, 8))
    assert len(site.asked) == 3


def test_bare_titles_count_only_at_course_providers(tmp_path):
    site = Site('<main><a href="/1">Honorarkraft (m/w/d)</a></main>', {})
    assert _read_site(tmp_path, site, {}, provider=False) == [] and site.asked == []


@pytest.mark.parametrize("title, bare", [
    ("Honorarkraft (m/w/d)", True), ("Dozentinnen und Dozenten gesucht", True), ("Kursleitung (m/w/d) auf Honorarbasis", True), ("Lehrkräfte", True),
    ("Dozenten / Lehrkräfte (m/w/d) auf Honorarbasis", True), ("Lehrkraft (mwd)", True), ("Freiberufliche Dozenten (m/w/d)", True), ("Dozent/in (m/w/d)", True),
    ("Honorarkraft, Kursleiter*in (m/w/d)", True), ("Lehrkraft (m/w/d) für Mathematik", False), ("Dozentenleitfaden", False), ("Pädagogischer Mitarbeiter (m/w/d)", False), ("Dozent (m/w/d) IT", False),
])
def test_bare_titles(title, bare):
    assert bool(career_pages.BARE_TITLE.match(title)) is bare


# ---------- Ort und Titel (31.12.2026) ----------
@pytest.mark.parametrize("address, place", [
    ("https://s.example/flexibel/sprachlehrer-in-frankfurt.htm", "Frankfurt am Main"), ("https://s.example/daf-lehrer-muenchen.htm", "München"),
    ("https://s.example/koordinator/in-berlin.htm", "Berlin"), ("https://s.example/berliner-kurse.htm", ""), ("https://s.example/frankfurt-und-berlin.htm", ""),
])
def test_the_address_names_the_place(address, place):
    """Sprachcaffe: Die Daten der Anzeige nennen den Sitz auf Malta, die Adresse die Schule."""
    s = Job(source="Sprachcaffe", title="Sprachlehrer/in", url=address)
    assert career_pages.place_of(s, ["Frankfurt am Main", "München", "Berlin"]) == place
    for path, where in (("bad-news", ""), ("daf-bad-homburg", "Bad Homburg")):  # "Bad" allein ist kein Ort
        assert career_pages.place_of(Job(source="x", title="Lehrkraft", url=f"https://s.example/{path}/1"), ["Bad Homburg", "Köln"]) == where


def test_a_title_starts_with_the_job():
    assert pages.clean_title("Unsere Stellenbeschreibung für Sprachlehrer (m/w/d)") == "Sprachlehrer (m/w/d)"  # Berlitz
    assert pages.clean_title("Stellenbeschreibung Kursleitung Deutsch (m/w/d)") == "Kursleitung Deutsch (m/w/d)"
    assert pages.clean_title("Stellenbeschreibungen und Einstufung (m/w/d)") == "Stellenbeschreibungen und Einstufung (m/w/d)"


def test_a_date_does_not_end_the_sentence():
    # AWO Schleswig-Holstein, 31.12.2026
    html = """<main><p>Stellenbeschreibung Wir suchen im Zeitraum vom 27.01.2027 - 28.09.2027 eine*n Freiberufliche*n Kursleiter*in, um einen
      Berufssprachkurs DeuFöV B2 mit Brückenmodul durchzuführen.</p></main>"""
    assert career_pages.wanted_in_text(html, "https://awo.example/1", "AWO").title == "Kursleiter*in gesucht: Berufssprachkurs"
    # Ein Punkt am Satzende trennt weiterhin: Hier sucht niemand eine Lehrkraft
    assert career_pages.wanted_in_text("<main><p>Wir suchen Köche. Unsere Dozenten geben Integrationskurse.</p></main>", "https://awo.example/1", "AWO") is None


def test_an_old_file_leaves_the_call_on_the_page(tmp_path):
    """VHS Göttingen, 31.12.2026: Die PDF hinter "Deutsch als Fremdsprache" ist von 2022 und gilt damit als veraltet. Dass die
    Volkshochschule Lehrkräfte sucht, steht aber auf der Seite selbst."""
    page = """<main><h2>Neue Lehrkräfte gesucht</h2><p>Wir suchen Lehrkräfte (m/w/d) für diese Kurse:</p>
      <ul><li><a href="/dateien/%s_Stellenausschreibung_Dozent_Deutsch_Projekt.pdf">Deutsch als Fremdsprache - Berufsvorbereitungskurse</a></li></ul></main>"""
    entry = {"name": "VHS", "url": "https://vhs.example/jobs", "places": ["Göttingen"], "course_provider": True}
    old, new = _read(tmp_path, entry, page % "2022_12_22"), _read(tmp_path, entry, page % "2026_10_22")
    assert [s.url for s in old] == ["https://vhs.example/jobs"] and "Deutsch als Fremdsprache" in old[0].title
    assert [s.url for s in new] == ["https://vhs.example/dateien/2026_10_22_Stellenausschreibung_Dozent_Deutsch_Projekt.pdf"]
