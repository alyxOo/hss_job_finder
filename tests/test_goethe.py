"""Goethe-Institut: Seiten und Anzeigen, die es nicht mehr gibt (Hinweis vom 28.12.2026)."""
from collections import Counter
from datetime import date, timedelta

from helpers import *  # noqa: F401,F403
from test_browser import _quiet_net

from hss_job_finder import browser
from hss_job_finder.net import Blocked, reason

INS = "https://www.goethe.de/ins/"
CFG = {"central": False, "subpages": False}
MENU = "".join(f'<a href="{e["url"]}">{e["name"]}</a>' for e in goethe.default_menu().values())
CAREER = """<html><head><title>Karriere - Goethe-Institut {0}</title></head><body><main><h2>Offene Stellen</h2>
<a href="kar/hlk.html">Honorarlehrkraft für Deutsch als Fremdsprache</a><p>Kurse ab Februar</p></main></body></html>"""
ABOUT = """<html><body><nav><a href="/ins/{0}/de/spr/kmd.html">Karriere mit Deutsch</a><a href="{1}">Karriere</a>
<a href="/ins/{0}/de/sta/mon.html">Goethe-Institut Montreal</a></nav><main><h1>Über uns</h1>
<a href="/ins/{0}/de/ueb/auf.html">Lehrkraft gesucht? Aufgaben und Ziele</a></main></body></html>"""


class GoetheNet:
    """Kennt nur die genannten Seiten, alle anderen gibt es nicht (HTTP 404)."""
    blocked: set = set()

    def __init__(self, pages):
        self.pages, self.asked, self.done, self.partial, self.read = pages, [], set(), set(), Counter()

    def text(self, url, **kw):
        if url == goethe.CENTRAL:  # steht am Anfang jedes Laufs, daraus kommt das Ländermenü
            return MENU
        self.asked.append(url)
        if url in self.pages:
            return self.pages[url]
        gone = requests.Response()
        gone.status_code = 404
        raise requests.HTTPError(f"HTTP 404 bei {url}", response=gone)


def _search(pages, state, countries=("ca",)):
    net = GoetheNet(pages)
    jobs, errors = goethe.search(net, {**CFG, "countries": list(countries)}, state)
    return net, relevant_items(jobs), errors


def test_a_deleted_ad_disappears_from_the_list():
    """Das Skript erkannte im Browserfenster kein HTTP 404. So blieb die Vertragslehrkraft in Rom auf der Seite stehen."""
    net = _quiet_net({"goethe.de": 45})
    error_page = "<html><body>Seite nicht gefunden</body></html>"
    net._fetch = lambda url: browser.Page(url, 404, {"content-type": "text/html"}, error_page.encode(), error_page)
    ad = Job(source="Goethe-Institut Italien", title="Vertragslehrkraft", url=INS + "it/de/ueb/kar/lhk.html")
    details.enrich([ad], net, {"details": {ad.key: {"v": 4, "read": True, "date": "2026-12-14"}}})
    assert ad.dead
    with pytest.raises(requests.HTTPError) as caught:
        net.get(INS + "ca/de/ueb/kar.html")
    assert reason(caught.value) == "Die Seite gibt es nicht mehr (HTTP 404)"


def test_an_ad_that_could_not_be_checked_is_not_taken_for_checked():
    """Bricht ein Lauf ab, bevor er eine Anzeige nachprüft, galt sie trotzdem wieder eine Woche lang als geprüft."""
    long_ago = (date.today() - timedelta(days=20)).isoformat()
    ads = [Job(source="Goethe-Institut Italien", title=f"Lehrkraft DaF {n}", url=f"{INS}it/de/ueb/kar/{n}.html") for n in range(3)]
    for ad in ads:
        ad.areas = ["daf"]
    known = {"v": details.CACHE_VERSION, "read": True, "hq": "fits", "nl": 1, "tl": 1, "bd": 1, "gp": 1, "dg": 2, "sm": {}, "wr": details.WORK_RULES}
    state = {"details": {ad.key: {**known, "date": long_ago} for ad in ads}}

    class Net:
        blocked: set = set()
        asked: list = []

        def get(self, url, **kw):
            self.asked.append(url)
            raise Blocked("goethe.de: 45 Seiten gelesen, der Rest kommt im nächsten Lauf dran")
    net = Net()
    details.enrich(ads, net, state, max_new=1)
    assert len(net.asked) == 1 and not any(ad.dead for ad in ads)
    assert {entry["date"] for entry in state["details"].values()} == {long_ago}
    # Im nächsten Lauf kommen zuerst die übrigen dran, eine nie erreichbare Anzeige hält sie nicht auf
    details.enrich(ads, net, state, max_new=1)
    details.enrich(ads, net, state, max_new=1)
    assert len(set(net.asked)) == 3


def test_a_moved_career_page_is_found_through_the_page_above():
    old, new = INS + "ca/de/ueb/kar.html", INS + "ca/de/ueb/job.html"
    pages_now = {INS + "ca/de/ueb.html": ABOUT.format("ca", new), new: CAREER.format("Kanada")}
    state = {}
    net, jobs, errors = _search(pages_now, state)
    assert [j.url for j in jobs] == [INS + "ca/de/ueb/kar/hlk.html"] and jobs[0].source == "Goethe-Institut Kanada"
    assert net.asked[:3] == [old, INS + "ca/de/ueb.html", new] and len(errors) == 1 and new in errors[0]
    # Der nächste Lauf nimmt gleich die neue Adresse
    net, jobs, errors = _search(pages_now, state)
    assert net.asked[0] == new and old not in net.asked and len(jobs) == 1 and not errors


def test_a_country_without_career_page_is_not_asked_every_time():
    old = INS + "ca/de/ueb/kar.html"
    # "Über uns" verweist noch auf die gelöschte Seite, nur das Institut Montreal hat eine eigene
    pages_now = {INS + "ca/de/ueb.html": ABOUT.format("ca", old), INS + "ca/de/sta/mon/ueb/kar.html": CAREER.format("Montreal - Kanada")}
    state = {}
    net, jobs, errors = _search(pages_now, state)
    assert net.asked.count(old) == 1 and len(errors) == 1 and "Kanada" in errors[0] and "keine Karriereseite mehr" in errors[0]
    assert [(j.url, j.place) for j in jobs] == [(INS + "ca/de/sta/mon/ueb/kar/hlk.html", "Montreal")]
    assert "Goethe-Institut Kanada" in net.done  # alte Einträge des Landes fallen damit weg
    net, jobs, errors = _search(pages_now, state)
    assert old not in net.asked and len(jobs) == 1 and not errors
    # nach einem Monat noch ein Versuch
    state["goethe"]["gone"][old] = (date.today() - timedelta(days=goethe.GONE_DAYS)).isoformat()
    assert old in _search(pages_now, state)[0].asked


def test_a_country_without_any_page_goes_to_the_end_of_the_queue():
    state = {}
    net, jobs, errors = _search({INS + "fi/de/ueb/kar.html": CAREER.format("Finnland")}, state, ("ca", "fi"))
    assert len(jobs) == 1 and state["goethe"]["read_run"] == {"ca": 1, "fi": 1}
    assert not _search({INS + "fi/de/ueb/kar.html": CAREER.format("Finnland")}, state, ("ca",))[0].asked


def test_institutes_without_career_page_are_remembered():
    start = INS + "ca/de/ueb/kar.html"
    page = ('<html><body><main><a href="/ins/ca/de/sta/mon.html">Goethe-Institut Montreal</a>'
            '<a href="/ins/ca/de/sta/tor.html">Goethe-Institut Toronto</a></main></body></html>')
    pages_now = {start: page, INS + "ca/de/sta/mon/ueb/kar.html": CAREER.format("Montreal - Kanada")}
    state = {}
    net, jobs, errors = _search(pages_now, state)
    assert len(net.asked) == 3 and len(jobs) == 1 and not errors
    assert _search(pages_now, state)[0].asked == [start, INS + "ca/de/sta/mon/ueb/kar.html"]


def test_a_refused_page_is_not_a_deleted_one():
    class Refusing(GoetheNet):
        def text(self, url, **kw):
            if url == goethe.CENTRAL:
                return super().text(url)
            self.asked.append(url)
            raise Blocked("www.goethe.de sperrt Abrufe (HTTP 403)")
    state, net = {}, Refusing({})
    jobs, errors = goethe.search(net, {**CFG, "countries": ["ca"]}, state)
    assert len(net.asked) == 1 and not state["goethe"].get("gone") and "ca" not in state["goethe"]["read_run"] and "abgebrochen" in errors[0]


def test_entries_under_an_old_country_name_are_dropped():
    """Die ersten Funde vom 14.12.2026 hießen "Goethe-Institut Südkorea". Unter diesem Namen liest kein Lauf mehr."""
    import yaml
    old = yaml.safe_dump({"checked": "2026-12-20", "jobs": [
        {"title": "Aushilfen", "url": INS + "kr/de/uun/kar/ausaus.html", "source": "Goethe-Institut Südkorea"},
        {"title": "Lehrkraft Seoul", "url": INS + "kr/de/uun/kar/onfdau.html", "source": "Goethe-Institut Korea"},
        {"title": "Lehrkraft Paris", "url": INS + "fr/de/ueb/kar/a.html", "source": "Goethe-Institut Frankreich"},
        {"title": "Leitung", "url": "https://www.goethe.de/de/kar/ovr/jpd.cfm?job_id=1", "source": "Goethe-Institut (Zentrale)"},
        {"title": "Lektorat", "url": "https://www.daad.de/x", "source": "DAAD"}]})
    jobs = []
    browser.keep_blocked(jobs, old, {"www.goethe.de", "www.daad.de"}, date(2026, 12, 23), outdated=goethe.outdated_name({}))
    assert [j["title"] for j in jobs] == ["Lehrkraft Seoul", "Lehrkraft Paris", "Leitung", "Lektorat"]


@pytest.mark.parametrize("title", ["Kalender für Deutschlehrkräfte", "Veranstaltungskalender für Lehrkräfte", "Anmeldung für Lehrkräfte"])
def test_calendars_and_registrations_are_no_jobs(title):
    ad = Job(source="Goethe-Institut USA", title=title, url="u", country="USA", trusted=True, preset_area="daf")
    assert not F.score(ad, [], ["daf"])
    by_hand = Job(source="Goethe-Institut USA", title=title, url="u", country="USA", manual=True, trusted=True, preset_area="daf")
    assert not F.score(by_hand, [], ["daf"])
