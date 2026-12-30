"""Die Leiste links: jede Angabe steht nur einmal da (js/02-boxes.js, js/08-where.js, js/10b-profile.js).

"Das bringe ich mit" und "Ort zuerst" bestimmen die Reihenfolge, alles andere blendet aus."""
import json

import pytest
from test_fit import job, open_page, score  # noqa: F401

STUTTGART = {"t": "place", "cc": "DE", "name": "stuttgart", "label": "Stuttgart (DE)", "lat": 48.78, "lon": 9.18}


def titles(page):
    return sorted(page.locator(".job a.title").all_inner_texts())


def stored(**keys):
    return "".join(f"localStorage.setItem('hss_job_finder-{k}', {json.dumps(json.dumps(v))}); " for k, v in keys.items())


OPEN = "localStorage.setItem('hss_job_finder-poor', '1');"


def places_jobs():
    near = job("Lektor nah", areas=["editorial"], country="Deutschland", place="Esslingen")
    far = job("Lektor fern", areas=["editorial"], country="Deutschland", place="Kiel")
    near.geo, far.geo = (48.74, 9.31), (54.32, 10.13)
    return [near, far]


def test_every_setting_is_there_once(open_page):
    page = open_page([job("Lektor", areas=["editorial"], country="Deutschland")])
    text = page.locator("#sidebar").inner_text()
    assert "Das bringe ich mit" in text and "Mein Profil" not in text and "Meine Sprachen" not in text
    for once in ("Abschluss", "Erfahrung", "Nachweise", "Sprachen", "Ausland", "Bereich"):
        assert text.count(once) == 1, once
    assert page.locator("#f-deg, #p-home, [data-wish], #lang-box, [data-f='langs'], [data-f='nohurdle']").count() == 0


def test_a_place_first_sorts_and_hides_nothing(open_page):
    page = open_page(places_jobs(), before=OPEN + stored(filter={"v": 3, "where": [{**STUTTGART, "km": 25}]}))
    assert titles(page) == ["Lektor nah"]
    page.select_option("#where-km", "first")
    assert titles(page) == ["Lektor fern", "Lektor nah"]
    assert score(page, "Lektor nah")["score"] > score(page, "Lektor fern")["score"]
    assert any("km von Stuttgart" in x for x in score(page, "Lektor nah")["plus"])
    assert "Stuttgart" not in page.url and "stuttgart" not in page.url  # der eigene Ort steht nicht im Link
    page.reload()
    assert page.input_value("#where") == "Stuttgart" and page.evaluate("ui.km.selectedOptions[0].text") == "zuerst"


def test_near_jobs_lead_every_group(open_page):
    """"Stuttgart zuerst" heißt: In jeder Gruppe stehen die Stellen in der Nähe oben, auch vor besser bewerteten."""
    good = "Studium DaF oder Germanistik. Berufseinsteiger willkommen."
    near, far = job("DaF nah", "Deutschkurse für Erwachsene. Studium.", areas=["daf"], country="Deutschland", place="Esslingen"), job("DaF fern", good, areas=["daf"], country="Deutschland", place="Kiel")
    near.geo, far.geo = (48.74, 9.31), (54.32, 10.13)
    order = lambda page: page.locator(".job a.title").all_inner_texts()
    page = open_page([far, near])
    assert order(page) == ["DaF fern", "DaF nah"]
    page = open_page([far, near], before=stored(filter={"v": 3, "where": [{**STUTTGART, "km": "first"}]}))
    assert score(page, "DaF nah")["level"] == score(page, "DaF fern")["level"] == "good"
    assert score(page, "DaF nah")["score"] < score(page, "DaF fern")["score"] and order(page) == ["DaF nah", "DaF fern"]


def abroad_jobs():
    return [job(f"Teacher {c}", "Studium DaF.", areas=["daf"], country=c) for c in ("Deutschland", "Spain", "Mexico")]


def test_abroad_hides_jobs_abroad(open_page):
    page = open_page(abroad_jobs(), before=OPEN)
    assert len(titles(page)) == 3
    page.locator('#f-abroad input[value="eu"]').check(force=True)
    assert titles(page) == ["Teacher Deutschland", "Teacher Spain"]
    page.locator('#f-abroad input[value="no"]').check(force=True)
    assert titles(page) == ["Teacher Deutschland"]
    assert "nur Deutschland" in page.locator("#active").inner_text()
    # Wer selbst ein Land aussucht, meint dieses Land
    page.evaluate("pick({t: 'country', cc: 'MX', label: 'Mexiko'})")
    assert titles(page) == ["Teacher Mexico"] and page.locator("#f-abroad").is_hidden()
    page.click("#where-clear")
    assert titles(page) == ["Teacher Deutschland"] and page.locator("#f-abroad").is_visible()


def test_only_jobs_i_qualify_for(open_page):
    jobs = [job("Bachelor", "Abgeschlossenes Studium der Germanistik.", country="Deutschland"),
            job("Master", "Abgeschlossenes Hochschulstudium (Master) der Germanistik.", country="Deutschland"),
            job("Jahre", "Mindestens 4 Jahre Berufserfahrung.", country="Deutschland"),
            job("Immatrikuliert", "Du bist an einer Hochschule immatrikuliert.", country="Deutschland"),
            job("BWL", "Abgeschlossenes Studium der Betriebswirtschaft.", country="Deutschland"),
            job("BAMF", "Zulassung für Integrationskurse durch das BAMF nötig.", areas=["daf"], country="Deutschland")]
    page = open_page(jobs, before=OPEN)
    box = page.locator('[data-f="enough"]')
    assert len(titles(page)) == 6  # ohne den Haken stehen sie nur weiter unten
    box.check()
    assert titles(page) == ["Bachelor"]
    assert "reicht" in page.locator("#active").inner_text()
    page.locator('#profile input[data-p="deg"][value="ma"]').check(force=True)
    assert titles(page) == ["Bachelor", "Master"]
    page.locator('#profile input[data-p="bamf"]').check(force=True)
    page.locator('#profile input[data-p="enrolled"]').check(force=True)
    assert titles(page) == ["BAMF", "Bachelor", "Immatrikuliert", "Master"]
    page.locator('#profile input[data-p="exp"][value="3"]').check(force=True)
    assert "Jahre" in titles(page)


def test_a_job_that_asks_for_more_is_never_a_good_fit(open_page):
    """Eine Dozentenstelle mit Masterpflicht stand am 23.12.2026 mit 70 Punkten unter "Passt gut". Seit dem 30.12.2026 steht sie ganz unten."""
    s = job("Dozent für Deutsch (m/w/d)", "Hochschulstudium (Master) DaF oder Germanistik. Berufseinsteiger willkommen.", areas=["daf"], country="Deutschland", place="Stuttgart")
    s.geo = (48.78, 9.18)
    page = open_page([s], before=stored(filter={"v": 3, "where": [{**STUTTGART, "km": "first"}]}))
    assert score(page, s.title)["lacks"] == ["Master/Staatsexamen"] and score(page, s.title)["level"] == "poor"
    page.locator('#profile input[data-p="deg"][value="ma"]').check(force=True)
    assert score(page, s.title)["level"] == "good"


def test_languages_sort_and_only_the_switch_hides(open_page):
    text = "Nous recherchons une personne pour la rédaction de contenus en français. Vous avez le goût des mots et des textes, et vous aimez travailler en équipe."
    page = open_page([job("Rédacteur", text, areas=["editorial"], country="France", ad_language="fr")], before=OPEN)
    assert titles(page) == ["Rédacteur"] and "Französisch verlangt" in score(page, "Rédacteur")["minus"]
    page.locator('[data-f="enough"]').check()
    assert titles(page) == []
    page.locator('#profile input[data-p="langs"][value="Französisch"]').check(force=True)
    assert titles(page) == ["Rédacteur"] and "Französisch verlangt" not in score(page, "Rédacteur")["minus"]
    page.reload()
    assert page.locator('#profile input[data-p="langs"][value="Französisch"]').is_checked()
    assert "Franz" not in page.url  # was man mitbringt, steht nicht im Link


def area_jobs():
    return [job("Texter", areas=["marketing"], country="Deutschland"), job("Pressereferent", areas=["humanities", "marketing"], country="Deutschland"),
            job("Lektor", areas=["editorial"], country="Deutschland"), job("Kursleitung", areas=["daf", "humanities"], country="Deutschland", work=["Honorar"])]


def area(page, name):
    return page.locator(f'#f-area input[value="{name}"]')


def number(page, selector):
    return page.locator(selector).locator("xpath=..").locator(".n").inner_text()


def test_one_box_per_area_shows_or_hides_it(open_page):
    """23.12.2026: Haken und Minus nebeneinander waren einer zu viel. Haken an heißt, der Bereich ist zu sehen."""
    page = open_page(area_jobs(), before=OPEN)
    assert page.locator("#f-area input").count() == page.locator("#f-area input:checked").count() == 4 and page.locator("#f-area button").count() == 0
    area(page, "Marketing & Kommunikation").uncheck()
    assert titles(page) == ["Kursleitung", "Lektor", "Pressereferent"]  # gehört auch zu den Geisteswissenschaften
    assert " ".join(page.locator("#active [data-applied]").inner_text().split()) == "ohne Marketing & Kommunikation"
    page.reload()
    assert not area(page, "Marketing & Kommunikation").is_checked() and len(titles(page)) == 3
    page.locator("#active [data-applied]").click()
    assert area(page, "Marketing & Kommunikation").is_checked() and len(titles(page)) == 4


def test_only_one_area_takes_two_clicks(open_page):
    page = open_page(area_jobs(), before=OPEN)
    page.click('[data-areas="none"]')
    assert titles(page) == [] and "Kein Bereich ist angehakt" in page.locator("#rows").inner_text()
    area(page, "DaF/DaZ").check()
    assert titles(page) == ["Kursleitung"]  # auch wenn sie noch einen anderen Bereich hat
    assert " ".join(page.locator("#active [data-applied]").inner_text().split()) == "Bereich nur DaF/DaZ"
    page.click('[data-areas="all"]')
    assert len(titles(page)) == 4 and page.locator("#active [data-applied]").count() == 0


def test_numbers_are_plain_counts(open_page):
    """Die Zahl sagt, wie viele Stellen es davon gibt, gemessen an den übrigen Filtern. Ohne Plus und Minus."""
    page = open_page(area_jobs(), before=OPEN)
    marketing, honorar = '#f-area input[value="Marketing & Kommunikation"]', '[data-f="work"][value="Honorar"]'
    assert number(page, marketing) == "2" and number(page, honorar) == "1"
    page.locator(marketing).uncheck()
    assert number(page, marketing) == "2" and number(page, '[data-f="notemp"]') == "3"  # der eigene Haken ändert die Zahl nicht
    page.locator(honorar).check()
    assert number(page, '#f-area input[value="DaF/DaZ"]') == "1" and number(page, marketing) == "0" and number(page, honorar) == "1"
    assert all(n.isdigit() for n in page.locator("#sidebar .check .n").all_inner_texts())


def test_settings_from_before_the_merge_are_taken_over(open_page):
    """Bis 23.12.2026: Ort, Ausland und Wunschbereiche im Profil, Sprachen, Abschluss und Hürden im Filter."""
    before = OPEN + stored(filter={"v": 2, "where": [], "areas": [], "deg": ["ba"], "work": ["Honorar"], "langs": ["Deutsch", "Französisch"], "nohurdle": True},
                           profile={"deg": "ma", "exp": 2, "daf": True, "bamf": True, "enrolled": False, "abroad": "eu",
                                    "home": {"label": "Stuttgart", "lat": 48.78, "lon": 9.18, "cc": "DE"}, "like": {"Marketing & Kommunikation": -1, "DaF": 1}})
    page = open_page([job("Texter", areas=["marketing"]), job("DaF", areas=["daf"])], before=before)
    f, p = page.evaluate("F"), page.evaluate("P")
    assert (f["abroad"], f["without"], f["enough"], f["work"]) == ("eu", ["Marketing & Kommunikation"], True, ["Honorar"])
    assert f["where"][0]["km"] == "first" and page.input_value("#where") == "Stuttgart"
    assert (p["deg"], p["exp"], p["bamf"], p["langs"]) == ("ma", 2, True, ["Deutsch", "Französisch"])
    assert not {"deg", "langs", "nohurdle", "areas"} & set(f) and not {"home", "abroad", "like"} & set(p)
    page.click('[data-areas="all"]')
    page.reload()
    assert page.evaluate("F.without") == []  # der Umzug läuft nur einmal


def test_old_links_and_saved_searches_still_open(open_page):
    jobs = [job("DaF A", areas=["daf"], country="Deutschland"), job("Lektor", areas=["editorial"], country="Deutschland")]
    old = {"v": 2, "where": [], "areas": ["DaF"], "deg": ["ba"], "work": [], "langs": ["Deutsch"], "nohurdle": False, "entry": False}
    page = open_page(jobs, "#field=ling&f=" + json.dumps(old).replace(" ", ""), before=OPEN)
    assert titles(page) == ["DaF A"] and page.evaluate("P.langs") == ["Deutsch", "Englisch"]  # ein Link ändert nicht, was man mitbringt
    page = open_page(jobs, before=OPEN + stored(**{"searches-ling": [{"name": "alt", "f": old, "q": "", "seen": []}]}))
    page.click("[data-saved='0']")
    assert titles(page) == ["DaF A"]


def test_the_renamed_area_keeps_saved_filters_links_and_searches(open_page):
    """Der Bereich DaF heißt seit dem 23.12.2026 DaF/DaZ. Wer ihn abgewählt oder verschickt hatte, merkt davon nichts."""
    jobs = [job("Kurs A", areas=["daf"], country="Deutschland"), job("Lektor", areas=["editorial"], country="Deutschland")]
    without = {"v": 4, "without": ["DaF"]}
    page = open_page(jobs, before=OPEN + stored(filter=without))
    assert titles(page) == ["Lektor"] and page.evaluate("F.without") == ["DaF/DaZ"] and not area(page, "DaF/DaZ").is_checked()
    page.click('[data-areas="all"]')
    assert sorted(titles(page)) == ["Kurs A", "Lektor"]
    page = open_page(jobs, "#field=ling&f=" + json.dumps(without).replace(" ", ""), before=OPEN)
    assert titles(page) == ["Lektor"]
    page = open_page(jobs, before=OPEN + stored(**{"searches-ling": [{"name": "s", "f": without, "q": "", "seen": []}]}))
    page.click("[data-saved='0']")
    assert titles(page) == ["Lektor"]
    page = open_page(jobs, before=OPEN + stored(profile={"deg": "ba", "like": {"DaF": -1}}))
    assert page.evaluate("F.without") == ["DaF/DaZ"]


def test_the_sorting_place_survives_links_and_saved_searches(open_page):
    """Der eigene Ort steht nie im Link. Wer sein Lesezeichen oder eine Suche öffnet, soll ihn trotzdem behalten."""
    jobs = [job("DaF A", areas=["daf"], country="Deutschland"), job("Lektor", areas=["editorial"], country="Deutschland")]
    home = stored(filter={"v": 3, "where": [{**STUTTGART, "km": "first"}]})
    page = open_page(jobs, "#field=ling&f=" + json.dumps({"v": 3, "areas": ["DaF"]}).replace(" ", ""), before=OPEN + home)
    assert titles(page) == ["DaF A"] and page.input_value("#where") == "Stuttgart"
    page = open_page(jobs, "#field=ling&f=" + json.dumps({"v": 3, "where": [{"t": "country", "cc": "DE", "label": "Deutschland"}]}).replace(" ", ""), before=OPEN + home)
    assert page.input_value("#where") == "Deutschland"  # ein Ort im Link geht vor
    page = open_page(jobs, before=OPEN + home + stored(**{"searches-ling": [{"name": "s", "f": {"v": 3, "areas": ["DaF"]}, "q": "", "seen": []}]}))
    page.click("[data-saved='0']")
    assert titles(page) == ["DaF A"] and page.input_value("#where") == "Stuttgart"


def test_another_town_keeps_the_chosen_radius(open_page):
    page = open_page(places_jobs(), before=OPEN + stored(filter={"v": 3, "where": [{**STUTTGART, "km": "first"}]}))
    page.evaluate("pick({t: 'place', kind: 'Ort', label: 'Kiel (DE)', name: 'kiel', lat: 54.32, lon: 10.13, cc: 'DE', km: 25})")
    assert page.input_value("#where") == "Kiel" and page.input_value("#where-km") == "first" and len(titles(page)) == 2
    page.evaluate("pick({t: 'country', cc: 'DE', label: 'Deutschland'}); pick({t: 'place', kind: 'Ort', label: 'Kiel (DE)', name: 'kiel', lat: 54.32, lon: 10.13, cc: 'DE', km: 25})")
    assert page.input_value("#where-km") == "25" and titles(page) == ["Lektor fern"]


def test_reset_shows_everything_and_keeps_what_i_bring(open_page):
    page = open_page(abroad_jobs(), before=OPEN + stored(filter={"v": 3, "where": [{**STUTTGART, "km": "first"}]}))
    page.locator('#profile input[data-p="deg"][value="ma"]').check(force=True)
    page.locator('#f-abroad input[value="no"]').check(force=True)
    page.locator('.sheet-foot [data-act="reset"]').click()
    assert len(titles(page)) == 3 and page.locator('#f-abroad input[value="world"]').is_checked()
    assert page.locator('#profile input[data-p="deg"][value="ma"]').is_checked()
    assert page.input_value("#where") == "Stuttgart"  # "zuerst" blendet nichts aus und bleibt
    page.select_option("#where-km", "50")
    page.locator('.sheet-foot [data-act="reset"]').click()
    assert page.input_value("#where") == ""


@pytest.mark.parametrize("width", [390, 1000, 1400])
def test_the_panel_fits_its_width(open_page, width):
    jobs = [job(f"Stelle {a}", areas=[a], country="Deutschland") for a in ("marketing", "language_services", "humanities", "daf", "tech_writing")]
    page = open_page(jobs, width=width)
    page.evaluate("document.getElementById('filter-box').open = true")
    cut = page.evaluate("""[...document.querySelectorAll('.filters *')].filter(e => e.offsetParent && e.getBoundingClientRect().right >
        document.querySelector('.filters').getBoundingClientRect().right + 1).map(e => e.className || e.tagName)""")
    assert cut == []
