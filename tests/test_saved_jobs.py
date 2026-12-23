"""Meine Stellen und Aussortiertes: beides bleibt, auch wenn sich die Liste ändert (js/06b-mine.js)."""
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
    row = page.locator("tr.gone")
    text = row.inner_text()
    assert "Lektor Kinderbuch" in text and "Verlag X" in text and "nicht mehr in der Liste" in text and "20.12.2026" in text
    assert row.locator(".mine-status").input_value() == "beworben" and row.locator(".mine-note").input_value() == "Mail am 20.12."
    assert page.locator("#count").inner_text() == "1 gemerkte Stelle"
    row.locator(".mine-status").select_option("gespraech")
    page.reload()
    page.click("#mine-button")
    assert page.locator("tr.gone .mine-status").input_value() == "gespraech"
    page.locator("tr.gone .star").click()
    assert page.locator("tr.gone").count() == 0 and page.evaluate("Object.keys(mine).length") == 0


def test_saved_and_dismissed_follow_every_address_of_a_job(open_page):
    """Steht dieselbe Stelle beim nächsten Lauf unter ihrer anderen Adresse, bleibt sie gemerkt oder aussortiert."""
    page = open_page(two_places(), before=OPEN + stored(mine={"https://example.org/indeed": {"s": "gemerkt", "n": "", "t": "Lektor", "e": "", "at": "2026-12-20"}}))
    page.click("#mine-button")
    assert titles(page) == ["Lektor"] and page.locator("tr.gone").count() == 0
    page.locator("tr.job .star").click()
    assert page.evaluate("Object.keys(mine).length") == 0
    page = open_page(two_places(), before=OPEN + stored(hidden=["https://example.org/indeed", "https://example.org/laengst-weg"]))
    assert titles(page) == ["Texter"] and "1 von 1 Stellen" in page.locator("#count").inner_text()
    assert "1 aussortiert" in page.locator("#active").inner_text()  # gezählt wird, was es noch gibt
    page.click('[data-act="hidden"]')
    assert titles(page) == ["Lektor"]
    page.locator("tr.job .hide").click()
    assert titles(page) == ["Lektor", "Texter"]


def test_phone_shows_the_list_early_and_the_rest_behind_more(open_page):
    page = open_page(two_places(), width=390, before=OPEN)
    page.evaluate("document.getElementById('filter-box').open = false")
    assert page.locator("#search-save").is_hidden() and page.locator('[data-act="csv"]').is_hidden() and page.locator("#mine-button").is_visible()
    page.click("#more-tools")
    assert page.locator("#search-save").is_visible() and page.get_attribute("#more-tools", "aria-expanded") == "true"
    page = open_page(two_places(), before=OPEN)
    assert page.locator("#search-save").is_visible() and page.locator("#more-tools").is_hidden()


def test_saved_job_without_ad_fits_a_phone(open_page):
    mine = {"https://example.org/weg": {"s": "beworben", "n": "Mail an die Personalabteilung am 20.12.", "t": "Lektor Kinderbuch", "e": "Verlag X", "at": "2026-12-20"}}
    page = open_page(two_places(), width=390, before=OPEN + stored(mine=mine))
    page.evaluate("document.getElementById('filter-box').open = false; showMine = true; render()")
    wider = page.evaluate("[...document.querySelectorAll('tr.gone, tr.gone *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName)")
    assert wider == [] and page.locator("tr.gone .mine-note").bounding_box()["width"] > 200
