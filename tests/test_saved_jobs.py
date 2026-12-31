"""Meine Stellen und Aussortiertes: beides bleibt, auch wenn sich die Liste ändert (js/06b-mine.js)."""
import pytest
from test_fit import job, open_page  # noqa: F401
from test_panel import OPEN, stored, titles


def two_places():
    s = job("Lektor", areas=["editorial"], country="Deutschland")
    s.others = [{"source": "Indeed", "url": "https://example.org/indeed", "place": "Stuttgart"}]
    return [s, job("Texter", areas=["editorial"], country="Deutschland")]


def test_a_saved_job_stays_when_the_ad_is_gone(open_page):
    """Wer sich beworben hat, braucht Stand und Notiz auch dann noch, wenn die Anzeige nicht mehr in der Liste steht."""
    mine = {"https://example.org/weg": {"s": "beworben", "n": "Mail am 20.12.", "t": "Lektor Kinderbuch", "e": "Verlag X", "at": "2026-12-20"}}
    page = open_page(two_places(), before=OPEN + stored(mine=mine))
    assert "Lektor Kinderbuch" not in page.locator("#rows").inner_text()
    page.click("#mine-button")
    row = page.locator(".gone")
    text = row.inner_text()
    assert "Lektor Kinderbuch" in text and "Verlag X" in text and "nicht mehr in der Liste" in text and "20.12.2026" in text
    assert row.locator(".mine-status").input_value() == "beworben" and row.locator(".mine-note").input_value() == "Mail am 20.12."
    assert page.locator("#count").inner_text() == "1 gemerkte Stelle"
    row.locator(".mine-status").select_option("gespraech")
    page.reload()
    page.click("#mine-button")
    assert page.locator(".gone .mine-status").input_value() == "gespraech"
    page.locator(".gone .star").click()
    assert page.locator(".gone").count() == 0 and page.evaluate("Object.keys(mine).length") == 0


def test_saved_and_dismissed_follow_every_address_of_a_job(open_page):
    """Steht dieselbe Stelle beim nächsten Lauf unter ihrer anderen Adresse, bleibt sie gemerkt oder aussortiert."""
    page = open_page(two_places(), before=OPEN + stored(mine={"https://example.org/indeed": {"s": "gemerkt", "n": "", "t": "Lektor", "e": "", "at": "2026-12-20"}}))
    page.click("#mine-button")
    assert titles(page) == ["Lektor"] and page.locator(".gone").count() == 0
    page.locator(".job .star").click()
    assert page.evaluate("Object.keys(mine).length") == 0
    page = open_page(two_places(), before=OPEN + stored(hidden=["https://example.org/indeed", "https://example.org/laengst-weg"]))
    assert titles(page) == ["Texter"] and "1 von 1 Stellen" in page.locator("#count").inner_text()
    assert page.locator("#hidden-button").inner_text().split() == ["Aussortiert", "1"]  # gezählt wird, was es noch gibt
    page.click('[data-view="hidden"]')
    assert titles(page) == ["Lektor"]
    page.locator(".job .hide").click()
    assert titles(page) == ["Lektor", "Texter"]


@pytest.mark.parametrize("width", [390, 1000, 1400])
def test_rare_tools_are_in_the_menu(open_page, width):
    """Suche speichern, Währung, PDF, Tabelle, Sichern und Laden stehen unter "Mehr", damit die Liste früher anfängt."""
    page = open_page(two_places(), width=width, before=OPEN)
    if width < 1100:
        page.evaluate("document.getElementById('filter-box').open = false")
    rare = ("#search-save", "#currency", '[data-act="pdf"]', "#pdf-count", '[data-act="csv"]', '[data-act="backup"]')
    assert all(page.locator(x).is_hidden() for x in rare) and page.locator("#mine-button").is_visible()
    page.click("#more-menu > summary")
    assert all(page.locator(x).is_visible() for x in rare)
    panel = page.locator(".menu-panel").bounding_box()
    assert panel["x"] >= 0 and panel["x"] + panel["width"] <= width
    page.keyboard.press("Escape")
    assert page.locator("#search-save").is_hidden()
    page.click("#more-menu > summary")
    page.click("h1")  # ein Klick daneben schließt das Menü
    assert page.locator("#search-save").is_hidden()


def test_open_details_stay_open(open_page):
    """Wer eine Stelle in den geöffneten Details merkt, sieht danach gleich Stand und Notiz und nicht wieder die zugeklappte Zeile."""
    page = open_page(two_places(), before=OPEN)
    row = page.locator(".job", has=page.locator("a.title", has_text="Lektor"))
    row.locator(".toggle").click()
    assert row.locator(".toggle").get_attribute("aria-expanded") == "true" and row.locator(".mine-status").count() == 0
    row.locator(".detail [data-star]").click()
    assert row.locator(".detail .mine-status").input_value() == "gemerkt"
    row.locator(".mine-note").fill("Mail am 20.12.")
    row.locator(".mine-note").blur()
    assert "Mail am 20.12." in row.locator(".mine-tag").inner_text()
    row.locator(".tags").click()  # ein Klick auf die Zeile schließt sie wieder
    assert row.locator(".detail").count() == 0


def test_saved_job_without_ad_fits_a_phone(open_page):
    mine = {"https://example.org/weg": {"s": "beworben", "n": "Mail an die Personalabteilung am 20.12.", "t": "Lektor Kinderbuch", "e": "Verlag X", "at": "2026-12-20"}}
    page = open_page(two_places(), width=390, before=OPEN + stored(mine=mine))
    page.evaluate("document.getElementById('filter-box').open = false; view = 'mine'; render()")
    wider = page.evaluate("[...document.querySelectorAll('.gone, .gone *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName)")
    assert wider == [] and page.locator(".gone .mine-note").bounding_box()["width"] > 200


def test_filter_and_search_lead_back_to_the_list(open_page):
    """Filter und Suche wirken nur in der Liste. Wer sie bei "Meine Stellen" benutzt, landet dort."""
    page = open_page(two_places(), before=OPEN + stored(mine={"https://example.org/indeed": {"s": "gemerkt", "n": "", "t": "Lektor", "e": "", "at": "2026-12-20"}}))
    pressed = lambda: page.locator('.view[aria-pressed="true"]').get_attribute("data-view")
    page.click("#mine-button")
    assert titles(page) == ["Lektor"] and pressed() == "mine"
    page.fill("#search", "texter")
    assert titles(page) == ["Texter"] and pressed() == "all"
    page.click("#mine-button")
    assert titles(page) == ["Lektor"]  # die Suche blendet nichts Gemerktes aus
    page.locator('[data-f="notemp"]').check()
    assert titles(page) == ["Texter"] and pressed() == "all"
    page.click("#mine-button")
    page.click("#mine-button")  # ein zweiter Klick führt auch zurück
    assert pressed() == "all"


def test_sorting_out_can_be_undone_and_takes_a_reason(open_page):
    """Warum eine Stelle nicht passt, zeigt, wo die Regeln eine Lücke haben. Die Gründe bleiben im Browser und stehen in der Sicherung."""
    jobs = [job(f"Lektor {n}", areas=["editorial"], country="Deutschland") for n in "ABC"]
    page = open_page(jobs)
    order = lambda: page.locator(".job a.title").all_inner_texts()
    before = order()
    page.locator(".job .hide").nth(1).click()
    bar = page.locator(".out-bar")
    assert order() == [before[0], before[2]] and before[1] in bar.inner_text()
    # Die Zeile steht dort, wo die Stelle war
    assert page.evaluate("[...document.querySelectorAll('#rows > *')].map(e => e.classList[0])") == ["fit-head", "job", "out-bar", "job"]
    bar.locator("[data-undo]").click()
    assert order() == before and page.locator(".out-bar").count() == 0

    page.locator(".job .hide").nth(1).click()
    bar.locator('[data-why="Fach"]').click()
    assert bar.locator('[data-why="Fach"]').get_attribute("aria-pressed") == "true"
    assert "Fach" in page.evaluate("backupText()") and "passt nicht wegen" in page.evaluate("csvText()").splitlines()[0]
    page.reload()
    assert page.locator(".out-bar").count() == 0
    page.click("#hidden-button")
    row = page.locator(".job")
    assert order() == [before[1]] and "Passt nicht: Fach" in row.inner_text()
    row.locator(".hide").click()  # zurückgeholt: der Grund gilt nicht mehr
    assert order() == before and page.evaluate("Object.keys(why).length") == 0


def test_the_reason_bar_goes_when_the_list_changes(open_page):
    page = open_page([job(f"Lektor {n}", areas=["editorial"], country="Deutschland") for n in "ABC"])
    page.locator(".job .hide").first.click()
    assert page.locator(".out-bar").count() == 1
    page.fill("#search", "lektor")
    assert page.locator(".out-bar").count() == 0


def test_bringing_all_back_forgets_the_reasons(open_page):
    page = open_page([job(f"Lektor {n}", areas=["editorial"], country="Deutschland") for n in "AB"])
    page.locator(".job .hide").first.click()
    page.locator('.out-bar [data-why="Ort"]').click()
    page.click("#hidden-button")
    page.click('[data-act="restore"]')
    assert page.locator(".job").count() == 2 and page.evaluate("Object.keys(why).length") == 0 and page.locator(".out-bar").count() == 0
