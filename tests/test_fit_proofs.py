"""Was einem für eine Stelle fehlt (js/05b-fit.js): Pflichtnachweise schicken sie nach unten, anderes hält sie höchstens bei "teilweise".

Anlass vom 30.12.2026: "ich bin nicht zufrieden mit den treffern, manche benötigen zusätzliche qualifikationen"."""
import pytest

from hss_job_finder import facts
from hss_job_finder.model import Job
from test_fit import job, open_page, score  # noqa: F401  open_page ist eine Vorgabe für die Tests

GERMANIST = "* Abgeschlossenes Studium der Germanistik oder Linguistik\n* Berufseinsteiger willkommen\n"


def test_a_missing_training_puts_a_job_at_the_bottom_with_the_reason(open_page):
    plain, trained = job("Redakteur A", GERMANIST, areas=["editorial"], country="Deutschland"), \
        job("Redakteur B", GERMANIST + "* Ein abgeschlossenes Volontariat", areas=["editorial"], country="Deutschland")
    similar = job("Redakteur C", GERMANIST + "* Ein abgeschlossenes Volontariat oder eine vergleichbare Ausbildung", areas=["editorial"], country="Deutschland")
    page = open_page([plain, trained, similar])
    a, b, c = (score(page, f"Redakteur {x}") for x in "ABC")
    assert a["level"] == "good" and not a["lacks"]
    assert b["level"] == "poor" and b["lacks"] == ["Volontariat"] and b["barred"] == ["Volontariat"] and "Volontariat verlangt" in b["minus"]
    assert c["level"] == "ok" and c["lacks"] == ["Volontariat oder Vergleichbares"] and not c["barred"]


@pytest.mark.parametrize("line, name", [
    ("* Eine abgeschlossene kaufmännische Ausbildung", "Berufsausbildung"),
    ("* die Laufbahnbefähigung für das erste Einstiegsamt der Laufbahngruppe 2", "Verwaltungslaufbahn"),
    ("* Sehr gute Spanischkenntnisse auf dem Niveau C1", "Spanisch"),
    ("* Du bist an einer Hochschule immatrikuliert", "Einschreibung nötig"),
])
def test_formal_demands_put_a_job_at_the_bottom(open_page, line, name):
    page = open_page([job("Projektassistenz", GERMANIST + line, areas=["humanities"], country="Deutschland")])
    found = score(page, "Projektassistenz")
    assert name in found["barred"] and found["level"] == "poor"


@pytest.mark.parametrize("line, name", [
    ("* Einschlägige Berufserfahrung im Kulturbereich", "Berufserfahrung"),
    ("* Mindestens 3 Jahre Berufserfahrung", "3 Jahre Erfahrung"),
    ("* Eine kaufmännische Ausbildung oder vergleichbare Berufserfahrung", "Berufsausbildung oder Vergleichbares"),
    ("* Führungserfahrung", "Führungserfahrung"),
])
def test_what_one_can_make_up_for_leaves_a_job_in_the_middle_at_most(open_page, line, name):
    page = open_page([job("Projektassistenz", "* Abgeschlossenes Studium der Germanistik oder Linguistik\n" + line, areas=["linguistics"], country="Deutschland")])
    found = score(page, "Projektassistenz")
    assert name in found["lacks"] and not found["barred"] and found["level"] != "good"


def test_experience_counts_when_one_has_it(open_page):
    page = open_page([job("Projektassistenz", "* Studium der Germanistik\n* Einschlägige Berufserfahrung im Kulturbereich", areas=["humanities"], country="Deutschland")],
                     before="""localStorage.setItem("hss_job_finder-profile", JSON.stringify({exp: 2}))""")
    assert not score(page, "Projektassistenz")["lacks"]


COURSE = "* Studium DaF/DaZ\n* BAMF-Zulassung für Berufssprachkurse\n* Alpha-Zulassung\n* Gültige Prüferlizenz telc"


def test_course_permits_are_named_and_can_be_ticked(open_page):
    """Zusatzqualifikationen für Kurse des BAMF lassen sich nachholen. Wer sie hat, hakt sie an."""
    page = open_page([job("Lehrkraft DaF", COURSE, areas=["daf"], country="Deutschland"), job("Lehrkraft DaZ", "* Studium DaF/DaZ", areas=["daf"], country="Deutschland")])
    found = score(page, "Lehrkraft DaF")
    assert found["level"] == "ok" and not found["barred"]
    assert {"Zulassung Berufssprachkurse", "Zulassung Alphabetisierung", "Prüferlizenz"} <= set(found["lacks"])
    assert score(page, "Lehrkraft DaZ")["level"] == "good"
    for key in ("bamf", "bsk", "alpha", "exam"):
        page.locator(f'#profile input[data-p="{key}"]').check(force=True)
    found = score(page, "Lehrkraft DaF")
    assert not found["lacks"] and found["level"] == "good"
    page.reload()
    assert page.locator('#profile input[data-p="alpha"]').is_checked()


@pytest.mark.parametrize("line, level, lacks, barred", [
    ("* Abgeschlossenes Studium der Betriebswirtschaft", "poor", True, True),
    ("* Abgeschlossenes Studium der Betriebswirtschaft oder eine vergleichbare Qualifikation", "ok", True, False),
    ("* Abgeschlossenes Studium, vorzugsweise der Betriebswirtschaft", None, False, False),
    ("* Abgeschlossenes Studium der Kommunikationswissenschaften", "ok", True, False),
    ("* Abgeschlossenes Studium der Kommunikationswissenschaften oder vergleichbar", None, False, False),
])
def test_how_firmly_the_subject_is_asked_decides(open_page, line, level, lacks, barred):
    page = open_page([job("Referent", f"{line}\n* Berufseinsteiger willkommen", areas=["linguistics"], country="Deutschland")])
    found = score(page, "Referent")
    assert ("anderes Studium" in found["lacks"]) == lacks and ("anderes Studium" in found["barred"]) == barred
    if level:
        assert found["level"] == level or (level == "ok" and found["level"] == "poor" and not barred)


def test_forensic_jobs_with_a_master_stay_in_sight(open_page):
    """Wunsch vom 27.12.2026: forensische Linguistik, "Auch wenn die Master benötigen"."""
    text = "* Abgeschlossenes Masterstudium der Linguistik\n* Sehr gute Deutschkenntnisse"
    page = open_page([job("Forensische Linguistin", text, areas=["forensic"], country="Deutschland"), job("Linguistin", text, areas=["linguistics"], country="Deutschland")])
    assert score(page, "Forensische Linguistin")["level"] == "ok" and score(page, "Linguistin")["level"] == "poor"


def test_the_group_at_the_bottom_says_how_many_lack_something(open_page):
    page = open_page([job("Redakteur A", GERMANIST, areas=["editorial"], country="Deutschland"),
                      job("Redakteur B", GERMANIST + "* Ein abgeschlossenes Volontariat", areas=["editorial"], country="Deutschland")])
    head = page.locator(".fit-head.poor").inner_text()
    assert "Passt eher nicht" in head and "bei 1 fehlt dir etwas Verlangtes" in head
    page.click('.fit-head.poor [data-act="poor"]')
    row = page.locator(".job", has_text="Redakteur B")
    assert row.locator(".flag.warn").all_inner_texts() == ["Volontariat"]
    row.click()
    assert "Fehlt dir" in row.locator(".detail").inner_text()


def test_pay_groups_tell_the_level(open_page):
    """E 9b bis E 12 setzt einen Bachelor voraus, E 5 bis E 9a eine Ausbildung (Entgeltordnung)."""
    page = open_page([job("A", "Wir freuen uns.", areas=["humanities"], salary="TV-L E10"), job("B", "Wir freuen uns.", areas=["humanities"], salary="TV-L E6"),
                      job("C", "Wir freuen uns.", areas=["humanities"])])
    a, b, c = (score(page, x) for x in "ABC")
    assert a["score"] > c["score"] > b["score"]
    assert "Entgeltgruppe für einen Bachelorabschluss" in a["plus"] and "Entgeltgruppe für Ausbildungsberufe" in b["minus"]


def test_programs_only_cost_points(open_page):
    page = open_page([job("Referent A", GERMANIST, areas=["marketing"], country="Deutschland"),
                      job("Referent B", GERMANIST + "* Sehr gute Kenntnisse in Photoshop und InDesign\n* Erfahrung mit Google Ads", areas=["marketing"], country="Deutschland")])
    a, b = score(page, "Referent A"), score(page, "Referent B")
    assert a["score"] > b["score"] and not b["lacks"] and "Grafikprogramme verlangt" in b["minus"] and "Anzeigenprogramme verlangt" in b["minus"]


def test_other_jobs_on_a_page_do_not_put_a_training_on_a_teaching_job():
    """Sprachschulen nennen auf einer Seite oft auch die Bürokraft, die sie suchen."""
    s = Job(source="Seiten", title="Dozent*innen mit BAMF-Zulassung", url="https://example.org/1", areas=["daf"])
    facts.from_text(s, "Lehrkräfte mit BAMF-Zulassung.\n\nBüro: abgeschlossene kaufmännische Ausbildung, sicherer Umgang mit Photoshop", True)
    assert s.requirements == ["BAMF-Zulassung"]
    kita = Job(source="Seiten", title="Sprachförderkraft (m/w/d)", url="https://example.org/2", areas=["daf"])
    facts.from_text(kita, "* Abschluss als staatlich anerkannte Erzieherin", True)
    assert kita.requirements == ["pädagogische Ausbildung"]
