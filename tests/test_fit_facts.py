"""Angaben für die Passung: verlangtes Studium und Stufe laut Titel, gemerkt und auf der Seite."""
import pytest
from hss_job_finder import details, facts, highlights, report
from hss_job_finder.model import Job


def job(title="Lektor (m/w/d)", areas=("humanities",), **kw):
    return Job(source="t", title=title, url="https://a.de/1", areas=list(areas), **kw)


def test_degree_is_read_per_field():
    s = job(areas=["humanities", "geo_degree"])
    facts.from_text(s, "Abgeschlossenes Studium der Germanistik oder Soziologie.", True)
    assert s.degree_fit["ling"][0] == "near" and s.degree_fit["geo"][0] == "near"
    s = job()
    facts.from_text(s, "Abgeschlossenes Studium der Linguistik.", True)
    assert list(s.degree_fit) == ["ling"] and s.degree_fit["ling"][0] == "own" and "Linguistik" in s.degree_fit["ling"][1]


def test_degree_survives_the_cache_and_hand_lists():
    s = job()
    facts.from_text(s, "Studium der Sprachwissenschaft", True)
    entry = facts.to_cache(s, "Studium der Sprachwissenschaft", True, details.CACHE_VERSION, "2026-12-23")
    again = job()
    facts.from_cache(again, entry)
    assert again.degree_fit == s.degree_fit
    from_list = job()
    facts.from_details(from_list, facts.to_details(s))
    assert from_list.degree_fit == s.degree_fit


@pytest.mark.parametrize("title, level", [
    ("Senior UX Writer", "senior"), ("Head of Content", "senior"), ("Teamleitung Lektorat (m/w/d)", "senior"),
    ("Leiter:in Kommunikation", "senior"), ("Sr. Technical Writer", "senior"), ("Principal Learning Designer", "senior"),
    ("Pädagogische Fachleitung DaF", "senior"),
    ("Junior Redakteur (m/w/d)", "junior"), ("Volontariat im Lektorat", "junior"), ("Trainee Marketing", "junior"),
    ("Redaktionsassistenz (m/w/d)", "junior"), ("Editorial Assistant", "junior"), ("Berufseinsteiger Redaktion", "junior"),
    ("Praktikum im Bereich DaF", "intern"), ("Marketing Intern", "intern"), ("Stagiaire communication (H/F)", "intern"),
    ("Volontariat Produktion Performative Praktiken", "junior"), ("Volontär/Praktikant (d/m/w) Europäische Projekte", "junior"),
    ("Mid-Level OSINT Analyst", "mid"), ("Instructional Designer II", "mid"),
    # Eine Kursleitung unterrichtet, sie leitet keine Abteilung
    ("Deutsch4U-Kursleitung (m/w/d) in Eschwege", ""), ("Kursleiterin Deutsch und Alphabetisierung (w)", ""),
    ("Deutsch-Kursleitung (m/w/d)", ""), ("Kursleiter*in „Sprachkurs – Deutsch für Migrant*innen“", ""),
    ("Kursleitung für Deutsch als Fremdsprache auf Honorarbasis", ""), ("Sprachkursleitung DaF", ""),
    ("(Junior-)Redakteur Spanisch/Französisch (m/w/d)", "junior"),
    ("Redakteur (m/w/d)", ""), ("Leitfaden-Redakteur", ""), ("Assistant Professor of German", ""), ("Lead Generation Copywriter", ""),
    ("Lehrkraft für Leiterinnenkurse", ""),
    # Liste vom 30.12.2026: jede Leitung zählt, nicht nur Team und Abteilung
    ("Programmbereichsleitung (m/w/d) Fremdsprachen", "senior"), ("Pädagogische Fachbereichsleitung Englisch", "senior"),
    ("Fachgruppenleiter:in im Bereich Innovative Ländliche Räume", "senior"), ("Redaktionsleitung Kinderbuch", "senior"),
    ("DaF/DaZ-Kursleitende (m/w/d) für Deutschkurse im offenen Programm", ""), ("Seminarleiter (m/w/d)", ""),
    ("Sachbearbeiter/-in (m/w/d) Integrationsbegleitung", ""), ("Anleitung und Betreuung von Sprachgruppen", ""),
    ("Referent*in der Geschäftsführung", ""),
    ("Erfahrene DaF- oder DaZ-Lehrkraft in Nordhessen gesucht", "mid"), ("Fachverantwortliche/-r Integrationsberatung", "mid"),
])
def test_level_from_the_title(title, level):
    assert highlights.career_level(title) == level


@pytest.mark.parametrize("salary, title, group", [
    ("TV-L E6", "Teamassistenz im Sprachenzentrum", "training"), ("TVöD E9a", "Sachbearbeitung", "training"), ("TVöD-VKA E8", "Koordination", "training"),
    ("TV-L E9b", "Referent", "degree"), ("TVöD E11", "Referent", "degree"), ("TV-L E10", "Referent", "degree"), ("Entgeltgruppe 9c", "Bildungsreferent*in", "degree"),
    ("Besoldung A11", "Sachbearbeitung", "degree"),
    ("TV-L E13", "Referent", ""), ("TVöD E9", "Bildungsreferent*in", ""), ("TV-L E3", "Studentische Aushilfe", ""), ("3.500 €", "Redakteur", ""), ("", "Redakteur", ""),
    # Ein Volontariat wird wie eine Ausbildung bezahlt, verlangt aber ein Studium. Bei AVR heißt dieselbe Zahl je nach Träger etwas anderes
    ("TV-L E6", "Volontärin / Volontär (m/w/d) - Pressereferat", ""), ("AVR E8", "Lehrkraft für Deutschkurse", ""),
])
def test_pay_group_tells_training_from_degree(salary, title, group):
    """E 5 bis E 9a sind Gruppen für Ausbildungsberufe, E 9b bis E 12 setzen einen Bachelor voraus (Entgeltordnung)."""
    from hss_job_finder import requirements as req
    assert req.pay_level(salary, title) == group
    assert report._row(job(title, salary=salary))["grade"] == group


def test_row_carries_degree_and_level():
    s = job("Junior Lektor (m/w/d)")
    facts.from_text(s, "Studium der Germanistik", True)
    row = report._row(s)
    assert row["deg"]["ling"][0] == "near" and row["lv"] == "junior"


def test_public_employers_do_not_lend_workers():
    from hss_job_finder.rules import after_reading
    jobs = [job("Lehrkraft", areas=["daf"], employer="Stiftung Universität Hildesheim", work=["befristet", "Zeitarbeit"]),
            job("Redakteur", areas=["daf"], employer="Beispiel Personalservice GmbH", work=["Zeitarbeit"])]
    assert [s.work for s in after_reading(jobs, set())] == [["befristet"], ["Zeitarbeit"]]


def test_side_job_for_students_needs_enrollment():
    s = job("Nebenjob für Studierende: Deutsch unterrichten in Kindergruppen", areas=["daf"])
    assert highlights.ENROLLMENT in highlights.hurdles(s, {})
    assert highlights.ENROLLMENT not in highlights.hurdles(job("Deutschkurse für Studierende (Lehrkraft)", areas=["daf"]), {})


def test_free_movement_list_is_the_same_on_the_page():
    import re
    listed = re.search(r"const FREE_MOVEMENT = \[(.*?)\]", report.PAGE, re.S).group(1)
    assert set(re.findall(r'"([A-Z]{2})"', listed)) == highlights.FREE_MOVEMENT


def test_every_area_has_points_on_the_page():
    import re
    from hss_job_finder.filters import AREA_NAMES, FIELDS
    listed = re.search(r"const AREA_POINTS = \{(.*?)\n\}", report.PAGE, re.S).group(1)
    names = set(re.findall(r'"([^"]+)":', listed))
    shown = {AREA_NAMES[a] for areas in (FIELDS.values() if isinstance(FIELDS, dict) else []) for a in areas if a in AREA_NAMES}
    assert shown <= names | {"Germanistik", "Computerlinguistik", "Hochschulabschluss"}, shown - names


def test_an_ad_behind_a_login_is_gone():
    """Uni Gießen, DaZ in der Praxis: Die Ausschreibungen von 2023 führen auf die Anmeldung der Universität."""
    import requests

    class Net:
        blocked = frozenset()

        def get(self, url, **kw):
            r = requests.Response()
            r.status_code, r._content, r.encoding = 200, b"<html><body>Anmelden Fehler</body></html>", "utf-8"
            r.headers["Content-Type"] = "text/html;charset=utf-8"
            r.url = f"https://uni.de/login?came_from={url}" if "alt" in url else url
            return r
    old, fine = job("Lehrkraft DaF", areas=["daf"]), job("Lehrkraft DaZ", areas=["daf"])
    old.url, fine.url = "https://uni.de/dateien/alt.pdf", "https://uni.de/login-hilfe/lehrkraft"
    details.enrich([old, fine], Net(), {})
    assert old.dead and not fine.dead
