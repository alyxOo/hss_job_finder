"""Passung auf der Seite: Punkte mit Gründen, drei Gruppen, eigenes Profil im Browser (js/05b-fit.js, js/10b-profile.js)."""
import shutil

import pytest
from hss_job_finder import facts, highlights, report
from hss_job_finder.model import Job


def job(title, text="", areas=("humanities",), **kw):
    s = Job(source=kw.pop("source", "Indeed"), title=title, url=f"https://example.org/{abs(hash(title))}", areas=list(areas), **kw)
    facts.from_text(s, text or "Wir freuen uns auf dich.", True)
    return s


@pytest.fixture(scope="module")
def open_page(tmp_path_factory):
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        folder = tmp_path_factory.mktemp("fit")

        def open_(jobs, hash_="", width=1400, before=""):
            highlights.mark_by_field(jobs, None, {"languages": ["Englisch", "Französisch", "Spanisch"],
                                                  "exclude_requirements": ["Promotion", "Master/Staatsexamen", "Lehramt/Lehrbefähigung"]})
            out = folder / f"seite{len(list(folder.iterdir()))}.html"
            report.write_html(jobs, [], out)
            page = browser.new_context(viewport={"width": width, "height": 900}).new_page()
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
            if before:  # Speicher vorher füllen, auf einer leeren Seite. Mit add_init_script ist er nach dem Neuladen manchmal leer.
                empty = folder / "leer.html"
                empty.write_text("<!DOCTYPE html><title>leer</title>")
                page.goto(empty.as_uri())
                page.evaluate("() => { " + before + " }")
            page.set_default_timeout(5000)
            page.goto(out.as_uri() + hash_)
            return page
        yield open_
        browser.close()


def score(page, title):
    return page.evaluate("t => fitOf(jobs.find(d => d.title === t))", title)


GOOD = ("Projektkoordination Sprachdienst (m/w/d)", "Hochschulabschluss in Sprachwissenschaften oder vergleichbar. Berufseinsteiger willkommen.")
FAR = ("Copywriter", "Bachelor's degree in Marketing. 5 years of experience in marketing. We are looking for a writer with excellent English skills who loves words and stories.")


def sample():
    return [job(FAR[0], FAR[1], areas=["marketing"], country="India", place="Mumbai", ad_language="en"),
            job("Redakteur (m/w/d)", "Abgeschlossenes Studium. Erste Berufserfahrung.", areas=["humanities", "editorial"], country="Deutschland"),
            job(GOOD[0], GOOD[1], areas=["language_services"], country="Deutschland", hints=["Einstieg möglich"])]


def test_fitting_jobs_come_first_and_poor_ones_are_folded_not_removed(open_page):
    page = open_page(sample())
    titles = lambda: page.locator("tr.job a.title").all_inner_texts()
    assert titles() == [GOOD[0], "Redakteur (m/w/d)"]
    heads = [h.split("\n")[0] for h in page.locator("tr.fit-head").all_inner_texts()]
    assert heads[0].startswith("Passt gut") and heads[1].startswith("Passt teilweise") and heads[2].startswith("Passt eher nicht")
    assert "3 von 3 Stellen" in page.locator("#count").inner_text()  # gezählt wird alles
    page.click('tr.fit-head.poor [data-act="poor"]')
    assert titles()[-1] == "Copywriter"
    page.click('tr.fit-head.poor [data-act="poor"]')
    assert len(titles()) == 2
    page.fill("#search", "copywriter")  # wer sucht, sieht auch die Gruppe unten
    assert titles() == ["Copywriter"]


def test_reasons_are_named(open_page):
    page = open_page(sample())
    good, far = score(page, GOOD[0]), score(page, FAR[0])
    assert good["level"] == "good" and far["level"] == "poor" and good["score"] - far["score"] > 60
    assert "nennt Linguistik oder DaF als Studium" in good["plus"] and "Einstieg möglich" in good["plus"] and not good["minus"]
    assert any("Arbeitserlaubnis für Indien" in m for m in far["minus"]) and "5 Jahre Erfahrung verlangt" in far["minus"]
    page.click("tr.job")
    detail = page.locator("tr.detail").inner_text()
    assert "passt gut" in detail and "Dafür" in detail and "Sprachwissenschaften" in detail  # mit der Textstelle


@pytest.mark.parametrize("better, worse, area", [
    ("Abgeschlossenes Studium der Germanistik.", "Abgeschlossenes Studium der Betriebswirtschaft.", "humanities"),
    ("Abgeschlossenes Hochschulstudium (Bachelor).", "Abgeschlossenes Hochschulstudium (Master).", "humanities"),
    ("Berufseinsteiger willkommen.", "Mindestens 3 Jahre Berufserfahrung.", "humanities"),
    ("Mindestens 1 Jahr Berufserfahrung.", "Mindestens 5 Jahre Berufserfahrung.", "humanities"),
    ("Abgeschlossenes Studium.", "Du bist an einer Hochschule immatrikuliert.", "humanities"),
    ("Studium DaF/DaZ.", "Zulassung für Integrationskurse durch das BAMF nötig.", "daf"),
])
def test_what_the_ad_asks_for_moves_the_score(open_page, better, worse, area):
    page = open_page([job("A", better, areas=[area]), job("B", worse, areas=[area])])
    assert score(page, "A")["score"] > score(page, "B")["score"]


def test_course_leaders_teach_and_do_not_count_as_leaders(open_page):
    page = open_page([job("Kursleitung Deutsch als Fremdsprache", areas=["daf"]), job("Leitung Fachbereich Deutsch", areas=["daf"])])
    assert not any("Leitung" in m for m in score(page, "Kursleitung Deutsch als Fremdsprache")["minus"])
    assert "Leitungs- oder Seniorstelle" in score(page, "Leitung Fachbereich Deutsch")["minus"]


def test_daf_jobs_outside_the_eu_stay_possible_other_jobs_there_do_not(open_page):
    page = open_page([job("German Teacher", areas=["daf"], country="Mexico"), job("Editor", areas=["humanities"], country="Mexico"),
                      job("Lektor", areas=["humanities"], country="Netherlands")])
    teacher, editor, dutch = (score(page, t) for t in ("German Teacher", "Editor", "Lektor"))
    assert teacher["score"] > editor["score"] + 20 and dutch["score"] > editor["score"] + 20


def test_profile_changes_the_order_and_stays_in_the_browser(open_page):
    jobs = [job("Mit Master", "Abgeschlossenes Hochschulstudium (Master) der Germanistik.", areas=["humanities"], country="Deutschland"),
            job("Ohne Master", "Abgeschlossenes Hochschulstudium der Germanistik.", areas=["humanities"], country="Deutschland")]
    page = open_page(jobs)
    titles = lambda: page.locator("tr.job a.title").all_inner_texts()
    before = score(page, "Mit Master")["score"]
    assert titles()[0] == "Ohne Master"
    page.locator('#profile input[data-p="deg"][value="ma"]').check(force=True)
    assert score(page, "Mit Master")["score"] > before + 25
    assert "Master" in page.locator("#profile-line").inner_text()
    assert "profile" not in page.url and "%22ma%22" not in page.url  # was man mitbringt, steht nicht im Link
    page.reload()
    assert page.locator('#profile input[data-p="deg"][value="ma"]').is_checked()


def test_home_place_brings_near_jobs_up(open_page):
    near, far = job("Lektor nah", country="Deutschland", place="Esslingen"), job("Lektor fern", country="Deutschland", place="Kiel")
    near.geo, far.geo = (48.74, 9.31), (54.32, 10.13)
    stored = """localStorage.setItem("hss_job_finder-filter", JSON.stringify({v: 3, where: [{t: "place", label: "Stuttgart (DE)", lat: 48.78, lon: 9.18, cc: "DE", km: "first"}]}))"""
    page = open_page([near, far], before=stored)
    assert score(page, "Lektor nah")["score"] > score(page, "Lektor fern")["score"]
    assert any("km von Stuttgart" in x for x in score(page, "Lektor nah")["plus"])


FRENCH = """localStorage.setItem("hss_job_finder-profile", JSON.stringify({langs: ["Deutsch", "Englisch", "Französisch"]}))"""


def test_languages_follow_my_languages(open_page):
    text = "Nous recherchons une personne pour la rédaction de contenus en français. Vous avez le goût des mots et des textes, et vous aimez travailler en équipe."
    jobs = [job("Rédacteur web", text, areas=["editorial"], country="France", ad_language="fr")]
    page = open_page(jobs)
    assert "Französisch verlangt" in score(page, "Rédacteur web")["minus"]
    page = open_page(jobs, before=FRENCH)
    assert "Französisch verlangt" not in score(page, "Rédacteur web")["minus"]


def test_writing_in_a_foreign_language_is_a_hurdle_teaching_is_not(open_page):
    """Wer Texte auf Französisch schreiben oder korrigieren soll, braucht fast immer Muttersprachniveau. Für Deutschkurse
    in Frankreich reicht gutes Französisch (Liste vom 22.12.2026: eine Korrekturstelle stand bei 75 von 100)."""
    text = "Nous recherchons une personne pour un poste en France. Vous parlez couramment français et vous aimez travailler en équipe."
    jobs = [job("Correcteur de textes", text, areas=["editorial"], country="France", ad_language="fr"),
            job("Professeur d'allemand", text, areas=["daf"], country="France", ad_language="fr"),
            job("Lektor", "Sehr gute Englischkenntnisse.", areas=["editorial"], country="Deutschland")]
    page = open_page(jobs, before=FRENCH)
    assert any(m.startswith("Texte auf Französisch") for m in score(page, "Correcteur de textes")["minus"])
    assert not any("Texte auf" in m for t in ("Professeur d'allemand", "Lektor") for m in score(page, t)["minus"])


def test_same_teaching_job_in_the_eu_comes_before_one_overseas(open_page):
    text = "Studium DaF. German teacher for adults."
    page = open_page([job("Teacher A", text, areas=["daf"], country="India"), job("Teacher B", text, areas=["daf"], country="Spain")])
    assert score(page, "Teacher B")["score"] >= score(page, "Teacher A")["score"] + 8


def test_a_daf_job_you_qualify_for_is_never_folded_away(open_page):
    """Rund 50 Stellen der Goethe-Institute außerhalb der EU standen am 23.12.2026 mit 48 Punkten unter "Passt eher nicht",
    nur weil das Tool ihre Anzeige nicht gelesen hat."""
    s = Job(source="Goethe-Institut Ruanda", title="Honorarlehrkraft", url="https://example.org/ruanda", areas=["daf"], country="Ruanda")
    course = Job(source="Goethe-Institut Jordanien", title="Ausbildung „Grünes Diplom“", url="https://example.org/diplom", areas=["daf"], country="Jordanien")
    calendar = Job(source="Goethe-Institut USA", title="Kalender für Deutschlehrkräfte", url="https://example.org/kalender", areas=["daf"], country="USA")
    head = job("Leitung Fachbereich Deutsch", areas=["daf"], country="Mexico")
    master = job("Deutschlehrer", "Hochschulstudium (Master).", areas=["daf"], country="Mexico")
    page = open_page([s, course, calendar, head, master])
    assert score(page, "Honorarlehrkraft")["level"] == "ok" and "Anzeige nicht gelesen" in score(page, "Honorarlehrkraft")["minus"]
    assert score(page, course.title)["level"] == "ok"  # das Grüne Diplom gehört dazu
    assert all(score(page, x.title)["level"] == "poor" for x in (calendar, head, master))
    assert "keine Stelle" in score(page, calendar.title)["minus"]


def test_internships_do_not_ask_for_years_of_experience(open_page):
    """Ein Praktikum der GIZ stand am 23.12.2026 mit "mehrjährige Erfahrung verlangt" unten. Der Satz meint die Kollegen dort."""
    text = "Studium der Politikwissenschaften. Du arbeitest mit Menschen, die mehrjährige Berufserfahrung mitbringen."
    page = open_page([job("Praktikant*in im Vorhaben Entwicklungspolitik", text), job("Referent*in im Vorhaben Entwicklungspolitik", text)])
    intern, staff = (score(page, t + " im Vorhaben Entwicklungspolitik") for t in ("Praktikant*in", "Referent*in"))
    assert "mehrjährige Erfahrung verlangt" in staff["minus"] and "mehrjährige Erfahrung" in staff["lacks"]
    assert "mehrjährige Erfahrung verlangt" not in intern["minus"] and "mehrjährige Erfahrung" not in intern["lacks"]


def test_minus_words_in_the_search(open_page):
    page = open_page([job("Redakteur Sport", areas=["editorial"]), job("Redakteur Kultur", areas=["editorial"])])
    page.fill("#search", "redakteur -sport")
    assert page.locator("tr.job a.title").all_inner_texts() == ["Redakteur Kultur"]


def test_a_chosen_sort_works_inside_the_groups(open_page):
    jobs = sample() + [job("Aachener Projektkoordination (m/w/d)", GOOD[1], areas=["language_services"], country="Deutschland")]
    page = open_page(jobs)
    page.click('th[data-sort="title"] button')
    titles = page.locator("tr.job a.title").all_inner_texts()
    assert titles == ["Aachener Projektkoordination (m/w/d)", GOOD[0], "Redakteur (m/w/d)"]
    page.click('th[data-sort="fit"] button')
    assert page.evaluate("sort.key") == ""


def test_geography_has_its_own_profile(open_page):
    text = "Abgeschlossenes Studium der Geographie oder Stadtplanung."
    page = open_page([job("Quartiersmanagement (m/w/d)", text, areas=["geo_urban"], country="Deutschland", place="Berlin")], "#field=geo")
    found = score(page, "Quartiersmanagement (m/w/d)")
    assert found["level"] == "good" and "nennt Geographie als Studium" in found["plus"]
    assert page.locator('#profile [data-p="daf"]').count() == 0


def test_nothing_sticks_out_on_a_phone(open_page):
    page = open_page(sample(), width=390)
    wider = page.evaluate("[...document.querySelectorAll('body *')].filter(e => e.offsetParent && !e.closest('.sortbar') && e.getBoundingClientRect().right > innerWidth + 1).map(e => e.id || e.className || e.tagName)")
    assert wider == []


def test_only_jobs_that_are_new_since_the_last_visit(open_page):
    """Wer täglich nachsieht, will nur das Neue sehen: ein Knopf zeigt Stellen seit dem letzten Besuch."""
    old, fresh, poor = job(GOOD[0], GOOD[1], areas=["language_services"], country="Deutschland"), \
        job("Lektor (m/w/d)", "Abgeschlossenes Studium der Germanistik.", areas=["editorial"], country="Deutschland"), \
        job(FAR[0], FAR[1], areas=["marketing"], country="India")
    old.first_seen, fresh.first_seen, poor.first_seen = "2026-12-10", "2026-12-20", "2026-12-20"
    before = """localStorage.setItem("hss_job_finder-visit-ling", JSON.stringify({last: "2026-12-15"}))"""
    page = open_page([old, fresh, poor], before=before)
    titles = lambda: page.locator("tr.job a.title").all_inner_texts()
    button = page.locator("#fresh-button")
    assert button.inner_text().split() == ["Neue", "Stellen", "1"]  # die schlecht passende zählt nicht mit
    assert len(titles()) == 2
    button.click()
    assert titles() == ["Lektor (m/w/d)"] and button.get_attribute("aria-pressed") == "true"
    page.fill("#search", "germanist")
    page.fill("#search", "")
    button.click()
    assert len(titles()) == 2 and button.get_attribute("aria-pressed") == "false"


def test_quotes_show_where_the_ad_text_was_cut(open_page):
    page = open_page(sample())
    assert page.evaluate("quoted('und Studium der Germanistik')") == "„… und Studium der Germanistik“"
    assert page.evaluate("quoted('Studium der Germanistik')") == "„Studium der Germanistik“"
    assert page.evaluate("quoted('A'.repeat(200))").endswith("A …“")


def test_a_job_in_several_cities_counts_where_you_live(open_page):
    """DeutschAkademie sucht in acht Städten mit derselben Anzeige. Gezeigt wurde nur Frankfurt, auch wer in Stuttgart
    suchte, fand die Stelle nicht (23.12.2026)."""
    s = job("Deutsch-Trainer:in (DaF/DaZ) auf Honorarbasis", areas=["daf"], country="Deutschland", place="Frankfurt")
    s.geo = (50.11, 8.68)
    s.others = [{"source": "DeutschAkademie", "url": "https://example.org/stuttgart", "place": "Stuttgart", "geo": [48.78, 9.18]},
                {"source": "DeutschAkademie", "url": "https://example.org/berlin", "place": "Berlin", "geo": [52.52, 13.4]}]
    page = open_page([s])
    row = page.locator("tr.job")
    assert "Frankfurt" in row.inner_text() and "und 2 weitere Orte" in row.inner_text()
    here = {"t": "place", "cc": "DE", "name": "stuttgart", "lat": 48.78, "lon": 9.18, "km": 30}
    assert page.evaluate("w => whereFits(jobs[0], w)", here) and page.evaluate("w => whereFits(jobs[0], {...w, km: 0})", here)
    assert not page.evaluate("w => whereFits(jobs[0], {...w, lat: 54.3, lon: 10.1, name: 'kiel'})", here)
    before = score(page, s.title)["score"]
    page = open_page([s], before="""localStorage.setItem("hss_job_finder-filter", JSON.stringify({v: 3, where: [{t: "place", label: "Stuttgart (DE)", lat: 48.78, lon: 9.18, cc: "DE", km: "first"}]}))""")
    row = page.locator("tr.job")
    assert score(page, s.title)["score"] == before + 14 and "1 km von Stuttgart" in score(page, s.title)["plus"]
    assert row.locator(".c-place").inner_text().startswith("Stuttgart")
    assert row.locator("a.title").get_attribute("href") == "https://example.org/stuttgart"


def test_a_saved_place_filter_works_when_the_page_opens(open_page):
    """Die Liste wird gezeichnet, bevor das Skript zum Feld "Wo?" an der Reihe ist. Mit einem gespeicherten Filter "nur der
    Ort" brach das ganze Skript ab (23.12.2026)."""
    near, far = job("Lektor nah", country="Deutschland", place="Stuttgart"), job("Lektor fern", country="Deutschland", place="Kiel")
    near.geo, far.geo = (48.78, 9.18), (54.32, 10.13)
    stored = """localStorage.setItem("hss_job_finder-filter", JSON.stringify({v: 2, where: [{t: "place", cc: "DE", name: "stuttgart", label: "Stuttgart", lat: 48.78, lon: 9.18, km: 0}]}))"""
    page = open_page([near, far], before=stored)
    assert page.locator("tr.job a.title").all_inner_texts() == ["Lektor nah"]
    assert page.locator("#profile-body *").count() > 5  # auch die Teile danach sind da
