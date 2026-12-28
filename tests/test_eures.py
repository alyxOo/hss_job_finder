"""EURES (EU-Stellenportal): öffentliche Such-Schnittstelle der Portalseite (eingebaut 20.12.2026)."""
from helpers import *  # noqa: F401,F403

from hss_job_finder.sources import eures

HIT = {
    "id": "ABC123", "title": "Docent Duits 2e graads",
    "description": "Wij zoeken een docent Duits.<br>Je hebt een tweedegraads bevoegdheid.",
    "creationDate": 1781308800000, "lastModificationDate": 1797549477002,
    "locationMap": {"NL": ["NL337"]},
    "positionScheduleCodes": ["parttime"],
    "employer": {"name": "Stichting Voorbeeld"},
    "availableLanguages": ["nl"],
}
DETAIL = {"jvProfiles": {"nl": {
    "locations": [{"countryCode": "nl", "region": "nl337", "cityName": "Leiden", "postalCode": "2334"}],
    "employmentPeriod": {"startDate": 1798761600000},
    "offeredRemunerationPackage": {"salaries": [{"minimumSalary": 3800, "maximumSalary": 5200, "currencyCode": "EUR",
                                                 "payingIntervalCode": "month"}]},
    "personContacts": [{"givenName": "Anna", "familyName": "Muster",
                        "communications": {"emails": [{"uri": "anna@example.org"}]}}],
}}}


def test_body_searches_one_word_in_the_title_of_one_country():
    body = eures.search_body("Duits", "nl", page=2)
    assert body["keywords"] == [{"keyword": "Duits", "specificSearchCode": "TITLE"}]
    assert body["locationCodes"] == ["nl"] and body["page"] == 2 and body["sortSearch"] == "MOST_RECENT"


def test_hit_becomes_a_job_with_link_text_and_country():
    s = eures.job_from_hit(HIT)
    assert s.title == "Docent Duits 2e graads" and s.employer == "Stichting Voorbeeld"
    assert s.url == "https://europa.eu/eures/portal/jv-se/jv-details/ABC123?lang=de"
    assert s.country == "Niederlande" and s.ad_language == "nl"
    assert "tweedegraads bevoegdheid" in s.description and "<br>" not in s.description
    assert s.source == "EURES"


def test_detail_adds_city_and_salary_but_no_contact_person():
    s = eures.job_from_hit(HIT)
    eures.apply_detail(s, eures.detail_facts(DETAIL))
    assert s.place == "Leiden"
    assert "3800" in s.salary and "5200" in s.salary
    facts = eures.detail_facts(DETAIL)
    assert "Muster" not in str(facts) and "anna@" not in str(facts)


def test_search_pages_terms_and_caches_details():
    calls = []

    class FakeNet:
        def post_json(self, url, payload):
            calls.append(("post", payload["keywords"][0]["keyword"], payload["locationCodes"][0], payload["page"]))
            return {"numberRecords": 1, "jvs": [HIT]} if payload["page"] == 1 else {"numberRecords": 1, "jvs": []}

        def json(self, url, **kw):
            calls.append(("get", url))
            return DETAIL

    state = {}
    cfg = {"searches": [{"countries": ["nl"], "title": ["Duits", "German"]}], "max_pages": 2, "max_details": 5}
    jobs = eures.search(FakeNet(), cfg, state)
    assert len(jobs) == 1 and jobs[0].place == "Leiden"
    assert sum(1 for c in calls if c[0] == "get") == 1
    calls.clear()
    eures.search(FakeNet(), cfg, state)  # zweiter Lauf: Ort aus dem Merkzettel, kein neuer Abruf
    assert not any(c[0] == "get" for c in calls)


def test_no_detail_call_for_jobs_outside_the_areas():
    class FakeNet:
        gets = 0
        def post_json(self, url, payload):
            return {"jvs": [{**HIT, "id": "X1", "title": "Customer Service Agent German"}]}
        def json(self, url, **kw):
            FakeNet.gets += 1
            return DETAIL
    eures.search(FakeNet(), {"searches": [{"countries": ["nl"], "title": ["German"]}], "max_pages": 1}, {})
    assert FakeNet.gets == 0


def test_net_posts_json_with_the_same_pause_and_block_rules(monkeypatch):
    from hss_job_finder import net as netmod

    class Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"ok": True}

    sent = {}

    class Session:
        headers = {}
        def request(self, method, url, **kw):
            sent.update(method=method, url=url, json=kw.get("json"))
            return Resp()

    n = netmod.Net(pause=0)
    n._local.session = Session()
    assert n.post_json("https://europa.eu/x", {"a": 1}) == {"ok": True}
    assert sent == {"method": "POST", "url": "https://europa.eu/x", "json": {"a": 1}}
    assert netmod.SLOW_HOSTS["europa.eu"] >= 10  # robots.txt: Crawl-delay 10


def test_city_in_capitals_is_written_normally():
    """UWV liefert Orte oft in Großbuchstaben ("BERKEL EN RODENRIJS", "ROZENBURG ZH")."""
    assert eures.city_name("BERKEL EN RODENRIJS") == "Berkel en Rodenrijs"
    assert eures.city_name("ROZENBURG ZH") == "Rozenburg ZH"
    assert eures.city_name("HOOGVLIET ROTTERDAM") == "Hoogvliet Rotterdam"
    assert eures.city_name("Den Haag") == "Den Haag"


def test_one_failed_search_does_not_stop_the_others():
    # 22.12.2026: HTTP 400 auf eine von vielen Suchen, bis dahin fiel damit die ganze Quelle aus
    class FakeNet:
        def post_json(self, url, payload):
            if payload["keywords"][0]["keyword"] == "Deutsch":
                raise requests.HTTPError("400 Client Error: Bad Request")
            return {"jvs": [HIT]} if payload["page"] == 1 else {"jvs": []}

        def json(self, url, **kw):
            return DETAIL
    cfg = {"searches": [{"countries": ["nl"], "title": ["Deutsch", "Duits"]}], "max_pages": 1}
    assert [s.title for s in eures.search(FakeNet(), cfg, {})] == ["Docent Duits 2e graads"]


def test_a_search_answered_with_an_error_is_asked_again_at_the_end():
    """28.12.2026: In jedem Lauf scheiterten andere fünf bis sieben der 25 Suchen mit HTTP 400, darunter die nach Sprachlehrkräften in zwölf
    Ländern. Deren Stellen fehlten dann bis zum nächsten Lauf auf der Seite."""
    class Moody:
        def __init__(self, failures): self.failures, self.calls = dict(failures), []
        def post_json(self, url, payload):
            word, page = payload["keywords"][0]["keyword"], payload["page"]
            self.calls.append((word, page))
            if self.failures.get((word, page), 0) > 0:
                self.failures[word, page] -= 1
                raise requests.HTTPError("400 Client Error: Bad Request")
            return {"jvs": [{**HIT, "id": f"{word}{page}{i}"} for i in range(50 if page == 1 else 3)]}
        def json(self, url, **kw):
            return DETAIL
    cfg = {"searches": [{"countries": ["nl"], "title": ["Duits", "German", "DaF"]}], "max_pages": 2, "max_details": 0}
    net = Moody({("Duits", 1): 1, ("German", 2): 2})
    assert len(eures.search(net, cfg, {})) == 3 * 53
    # Erst alle Suchen einmal, dann die gescheiterten noch einmal, eine Folgeseite ohne die erste
    assert net.calls == [("Duits", 1), ("German", 1), ("German", 2), ("DaF", 1), ("DaF", 2), ("Duits", 1), ("Duits", 2), ("German", 2), ("German", 2)]
    # Nach drei Versuchen ist Schluss, die übrigen Suchen zählen
    net = Moody({("Duits", 1): 99})
    assert len(eures.search(net, cfg, {})) == 2 * 53 and net.calls.count(("Duits", 1)) == 3


def test_eures_reports_an_error_when_nothing_came_back_or_the_site_blocks():
    from hss_job_finder.net import Blocked

    class Down:
        def __init__(self, error): self.error, self.calls = error, 0
        def post_json(self, url, payload):
            self.calls += 1
            raise self.error
    cfg = {"searches": [{"countries": ["nl"], "title": ["Deutsch", "Duits"]}], "max_pages": 1}
    with pytest.raises(requests.HTTPError):
        eures.search(Down(requests.HTTPError("400")), cfg, {})
    blocked = Down(Blocked("HTTP 429"))
    with pytest.raises(Blocked):
        eures.search(blocked, cfg, {})
    assert blocked.calls == 1  # nach einer Sperre kein weiterer Abruf


def test_ad_text_of_an_older_eures_job_comes_from_the_interface():
    from hss_job_finder import details
    asked = []

    class FakeNet:
        def json(self, url, **kw):
            asked.append(url)
            return {"jvProfiles": {"nl": {"title": "Docent Duits", "description": "Wij zoeken een <b>docent</b> Duits."}}}
    s = Job(source="EURES", title="Docent Duits", url=eures.PAGE_URL.format(id="ABC123"))
    assert "docent Duits" in details.fetch_text(FakeNet(), s)
    assert asked == [eures.DETAIL_URL.format(id="ABC123")]


# ---------- Berufsgruppen (27.12.2026) ----------
def test_body_for_whole_occupation_groups_in_several_countries():
    body = eures.search_body("Deutsch tysk", ["se", "no"], occupations=[2353, 2643], anywhere=True)
    assert body["locationCodes"] == ["se", "no"]
    assert body["occupationUris"] == ["http://data.europa.eu/esco/isco/C2353", "http://data.europa.eu/esco/isco/C2643"]
    assert body["keywords"] == [{"keyword": "Deutsch tysk", "specificSearchCode": "EVERYWHERE"}]
    assert eures.search_body("", ["at"], occupations=[2353])["keywords"] == []  # ohne Wort: die ganze Gruppe


def test_occupations_are_asked_once_for_all_countries():
    # Sprachlehrkräfte heißen in jedem Land anders, die Berufsgruppe ist überall dieselbe
    asked = []

    class FakeNet:
        def post_json(self, url, payload):
            asked.append((payload["locationCodes"], len(payload["occupationUris"]), [k["keyword"] for k in payload["keywords"]], payload["page"]))
            return {"jvs": [{**HIT, "id": f"T{len(asked)}", "title": "Deutsch-Trainer_innen", "locationMap": {"AT": ["AT130"]}}]}

        def json(self, url, **kw):
            return DETAIL

    cfg = {"searches": [{"countries": ["se", "at"], "occupations": [2353], "words": "Deutsch tysk"},
                        {"countries": ["at"], "occupations": [2353, 2643]},
                        {"countries": ["nl"], "title": ["Duits", "German"]}]}
    found = eures.search(FakeNet(), cfg, {})
    assert asked == [(["se", "at"], 1, ["Deutsch tysk"], 1), (["at"], 2, [], 1), (["nl"], 0, ["Duits"], 1), (["nl"], 0, ["German"], 1)]
    assert len(found) == 4 and found[0].country == "Österreich"


def test_greece_has_its_own_code_at_eures():
    assert eures.job_from_hit({**HIT, "locationMap": {"EL": ["EL303"]}}).country == "Griechenland"


def test_language_teachers_are_searched_in_all_eu_countries():
    import yaml
    cfg = yaml.safe_load((Path(__file__).parent.parent / "config.yaml").read_text(encoding="utf-8"))["sources"]["eures"]
    asked = {c for q in eures.queries(cfg) if 2353 in q.get("occupations", ()) for c in q["countries"]}
    assert asked >= {"at", "be", "bg", "hr", "cy", "cz", "dk", "ee", "fi", "fr", "el", "hu", "ie", "it", "lv", "lt", "lu", "mt", "nl", "pl", "pt", "ro", "sk", "si", "es", "se"}


def test_placeholders_and_labels_of_the_employment_services():
    # Österreich schreibt als Arbeitgeber "siehe Beschreibung", Spanien als Ort die Nummer der Provinz, Tschechien hängt die Berufsgruppe an
    s = eures.job_from_hit({**HIT, "title": "LEKTOR/-KA NĚMČINY, Lektoři a učitelé jazyků na ostatních školách", "employer": {"name": "siehe Beschreibung"}})
    assert (s.title, s.employer) == ("LEKTOR/-KA NĚMČINY", "")
    assert eures.job_from_hit({**HIT, "employer": {"name": "Non renseigné"}}).employer == ""
    assert eures.city_name("ES212") == "" and eures.city_name("DEN HAAG") == "Den Haag" and eures.city_name("AMSTERDAM NH") == "Amsterdam NH"
