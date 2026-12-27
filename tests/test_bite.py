"""b-ite: das Bewerbungsportal vieler Hochschulen, Städte und Institute (eingebaut 27.12.2026)."""
from datetime import date

from hss_job_finder.sources import bite, pages

PAGE = """<main><h1>Stellenangebote</h1><div data-bite-jobs-api-listing="hochschule-x:main-listing"></div>
  <div data-bite-jobs-api-listing='hochschule-x:prof-listing#rev:3'></div>
  <p><a href="/files/Lehrauftrag_DaF_27.pdf">Lehrbeauftragte/r für Deutsch als Fremdsprache</a></p></main>"""
SCRIPT = 'var s=n.createClient({key:"76df9a0e5222518df0c82f0949985df8b0acc467"}),a=n.createSearchConfig({channel:0,locale:"de"})'
POSTING = {
    "id": "19a1", "title": "Mitarbeiter*in im International Office (m/w/d)", "url": "https://stelle.pro/jobposting/19a10",
    "startsOn": "2026-11-30T23:00:00+00:00", "endsOn": "2027-01-29T22:59:00+00:00", "activatedOn": "2026-12-01T07:48:18+00:00",
    "employer": {"name": "Hochschule X"}, "address": {"postCode": "80539", "city": "München", "country": "de"}}


class Net:
    """Ahmt die drei Abrufe nach: Seite, Liste des Kunden, Schnittstelle."""
    def __init__(self, postings=(POSTING,)):
        self.postings, self.asked = list(postings), []

    def text(self, url, **kw):
        self.asked.append(url)
        return SCRIPT if "cs-assets.b-ite.com" in url else PAGE

    def post_json(self, url, payload):
        self.asked.append((url, payload["key"], payload["page"]["offset"]))
        start, size = payload["page"]["offset"], payload["page"]["num"]
        return {"jobPostings": self.postings[start:start + size], "page": {"offset": start, "total": len(self.postings)}}


def test_lists_named_in_the_page():
    assert bite.listings_in(PAGE) == ["hochschule-x:main-listing", "hochschule-x:prof-listing"]
    assert bite.listings_in("<main></main>") == []


def test_a_posting_becomes_a_job():
    s = bite.job_from_posting(POSTING, "Hochschule X, Stellen")
    assert (s.title, s.url) == ("Mitarbeiter*in im International Office (m/w/d)", "https://stelle.pro/jobposting/19a10")
    assert (s.employer, s.place, s.country) == ("Hochschule X", "München", "Deutschland")
    assert s.deadline == "2027-01-29" and s.date_text == "2026-12-01"


def test_a_deadline_at_midnight_means_the_day_before():
    # 14.01., 23:00 Uhr Weltzeit ist hier der 15.01. um 0 Uhr: Bewerben kann man sich bis zum 14.
    s = bite.job_from_posting({**POSTING, "endsOn": "2027-01-14T23:00:00+00:00"}, "X")
    assert s.deadline == "2027-01-14"


def test_two_lists_with_the_same_key_are_asked_once():
    net = Net()
    found = bite.read(net, ["hochschule-x:main-listing", "hochschule-x:prof-listing"], "Hochschule X")
    assert [s.title for s in found] == ["Mitarbeiter*in im International Office (m/w/d)"]
    assert sum(isinstance(a, tuple) for a in net.asked) == 1


def test_long_lists_are_read_to_the_end():
    many = [{**POSTING, "url": f"https://stelle.pro/jobposting/{n}"} for n in range(230)]
    assert len(bite.read(Net(many), ["x:main-listing"], "X")) == 230


def test_a_watched_page_with_such_a_list_is_read_through_the_interface():
    # Die Liste erscheint erst per JavaScript, im HTML stehen nur weitere Ausschreibungen als PDF
    found = pages.watch(Net(), {"name": "Hochschule X, Stellen", "url": "https://hs-x.de/stellen", "place": "Ingolstadt"}, {}, date(2026, 12, 27))
    assert {s.title: s.place for s in found} == {"Mitarbeiter*in im International Office (m/w/d)": "München",
                                                 "Lehrbeauftragte/r für Deutsch als Fremdsprache": "Ingolstadt"}


def test_the_list_can_be_named_in_the_config():
    # LMU: Die Seite nennt ihre Liste nicht im HTML
    net = Net()
    found = pages.watch(net, {"name": "LMU", "url": "https://lmu.de/stellen", "bite": ["lmu:main-listing"]}, {}, date(2026, 12, 27))
    assert len(found) == 1 and "https://lmu.de/stellen" not in net.asked
