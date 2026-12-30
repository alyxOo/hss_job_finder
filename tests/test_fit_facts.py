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


def test_ads_without_the_degree_verdict_are_read_once_more():
    s = job()
    entry = {"v": details.CACHE_VERSION, "read": True, "hq": "fits", "nl": 1, "tl": 1, "bd": 1, "on": 1}
    assert not details._usable(s, entry)
    assert details._usable(s, {**entry, "sm": {}})
    school = job("LOT Winter School", areas=["summer_schools"])
    assert details._usable(school, entry)


def test_ads_with_a_subject_list_that_was_cut_off_are_read_once_more():
    s = job()
    entry = {"v": details.CACHE_VERSION, "read": True, "hq": "fits", "nl": 1, "tl": 1, "bd": 1, "on": 1, "ph": 1, "dy": 1, "dg": 3}
    cut_off = {"sm": {"ling": ["soft", "Hochschulstudium in einer Fachrichtung wie " + "Museologie, " * 13]}}
    assert details._usable(s, {**entry, "sm": {"ling": ["soft", "Studium der Medienwissenschaft"]}})
    assert not details._usable(s, {**entry, **cut_off})
    assert details._usable(s, {**entry, **cut_off, "dg": 4})
    for evidence in ("Abgeschlossenes Masterstudium in einem der folgenden Studiengänge", "Studium im Bereich Kulturmanagement, Kultur- oder Medienwissenschaften"):
        assert not details._usable(s, {**entry, "sm": {"ling": ["other", evidence]}, "dg": 4}), evidence
        assert details._usable(s, {**entry, "sm": {"ling": ["other", evidence]}, "dg": 5}), evidence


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
])
def test_level_from_the_title(title, level):
    assert highlights.career_level(title) == level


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


def test_ads_with_a_cut_off_salary_are_read_once_more():
    """Bis zum 23.12.2026 wurde aus "€ 3000" der Betrag "€ 300". Diese wenigen Anzeigen liest das Tool noch einmal."""
    s = job("Content Manager", areas=["editorial"], country="Niederlande")
    entry = {"v": details.CACHE_VERSION, "read": True, "hq": "fits", "nl": 1, "tl": 1, "bd": 1, "td": False, "sm": {}, "on": 1}
    assert not details._usable(s, {**entry, "g": "€ 300"}) and not details._usable(s, {**entry, "g": "€ 940 - € 104"})
    assert details._usable(s, {**entry, "g": "€ 300", "gp": 1})  # nur einmal
    for fine in ("€ 3.000", "€ 45", "300 €", "42 € pro UE", "TV-L E13", ""):
        assert details._usable(s, {**entry, "g": fine}), fine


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


def test_editorial_ads_from_before_the_technical_check_are_read_once_more():
    """Ob hinter "Redakteur/in" technische Dokumentation steckt, erkennt das Tool seit dem 28.12.2026."""
    entry = {"v": details.CACHE_VERSION, "read": True, "hq": "fits", "nl": 1, "tl": 1, "bd": 1, "gp": 1, "sm": {}, "on": 1}
    editor, teacher = job("Redakteur/in", areas=["editorial"]), job("Lehrkraft DaF", areas=["daf"])
    assert not details._usable(editor, entry) and details._usable(editor, {**entry, "td": True})
    assert details._usable(teacher, entry)
