"""Die einzelnen Quellen und der Abruf im Netz."""
from helpers import *  # noqa: F401,F403


def test_arbeitsagentur_v6():
    data = json.loads(read_fixture("arbeitsagentur_v6.json"))
    postings = [ba.convert(r) for r in ba.result_list(data)]
    hits = relevant_items(postings)
    assert [s.place for s in hits] == ["Plauen", "Stuttgart"]
    assert hits[0].date_text == "2026-12-01"
    assert "BAMF-Zulassung?" in hits[0].hints
    assert hits[0].url.endswith("/jobdetail/10001-1002237798-S")


def test_arbeitsagentur_slash_double_encoded():
    assert ba.detail_url("12265-458710/1-S").endswith("12265-458710%252F1-S")


def test_arbeitsagentur_v4_fallback_and_abroad():
    s = ba.convert({"refnr": "1", "titel": "DaF-Lehrkraft", "arbeitgeber": "A",
                   "arbeitsort": {"ort": "Wien", "land": "Österreich"}})
    assert s.place == "Wien" and s.abroad


def ba_real(ref):
    """Eine Stelle aus der echten v6-Antwort, wie convert() sie liefert."""
    data = json.loads(read_fixture("arbeitsagentur_v6_real.json"))
    return ba.convert(next(r for r in ba.result_list(data) if r["referenznummer"] == ref))


@pytest.mark.parametrize("ref, salary", [
    ("10001-1003203434-S", "42.600–44.300 €/Jahr"),  # Gehaltsspanne
    ("10001-1003918518-S", "42.480 €/Jahr"),         # Festgehalt
    ("10001-1004074849-S", "13,90 €/Std"),           # Festgehalt als Stundenlohn
    ("10001-1004023983-S", ""),                      # keine Angabe
])
def test_arbeitsagentur_salary_from_search_result(ref, salary):
    assert ba_real(ref).salary == salary


@pytest.mark.parametrize("ref, work", [
    ("10001-1003203434-S", {"befristet"}),
    ("10001-1004074849-S", {"unbefristet"}),
    ("10001-1004095357-S", {"befristet", "Homeoffice"}),
])
def test_arbeitsagentur_contract_and_home_office_from_search_result(ref, work):
    assert set(ba_real(ref).work) == work


def test_arbeitsagentur_full_home_office_counts_as_remote():
    assert ba_real("10001-1004089983-S").remote          # 100 % Homeoffice
    assert not ba_real("10001-1004095357-S").remote      # Homeoffice nach Vereinbarung


def test_arbeitsagentur_daf_as_second_occupation():
    # Hauptberuf Fremdsprachenlehrer/in, DaF steht nur als zweiter Beruf in der Anzeige
    assert "daf" in F.areas_of(ba_real("10001-1004023983-S"))


def test_arbeitsagentur_daf_occupation_adds_no_humanities():
    # Hauptberuf Germanist/in, Nebenberufe Sprachwissenschaftler/in und DaF: eine Sprachkursstelle, keine Germanistik
    assert set(F.areas_of(ba_real("10001-1003203434-S"))) & {"daf", "linguistics", "humanities"} == {"daf"}


def test_arbeitsagentur_lateral_entry_hint():
    s = ba_real("10001-1004074849-S")
    assert F.score(s, areas=("editorial",)) and "Quereinstieg" in s.hints


class DetailNet:
    """Antwortet auf den Abruf der Detailseite mit einer festen v4-Antwort."""
    def __init__(self, data):
        self.data = data

    def get(self, url, **kw):
        r = requests.Response(); r.status_code = 200
        r._content = json.dumps(self.data).encode()
        return r


def test_arbeitsagentur_detail_marks_temporary_agency_work():
    data = json.loads(read_fixture("arbeitsagentur_v4_detail.json"))
    s = Job(source="Arbeitsagentur", title=data["stellenangebotsTitel"], url=ba.detail_url(data["referenznummer"]))
    text = details.ba_text(DetailNet(data), s.url, s)
    assert "Arbeitnehmerüberlassung" in text
    assert {"Zeitarbeit", "unbefristet"} <= set(s.work) and s.salary == "48.000–55.000 €/Jahr"


def test_goethe_central():
    postings = goethe.parse_central(read_fixture("goethe_central.html"))
    assert len(postings) == 7
    title = {s.title for s in relevant_items(postings)}
    # Vom Goethe-Institut bleiben DaF-Lehrstellen und die Organisation von Sprachkursen und Prüfungen,
    # nicht Finanzen, Recht, Vergaben oder das Praktikum in der Spracharbeit
    assert title == {"Beauftragte/-r (m/w/d) für Sprachkurse und Prüfungen am Goethe-Institut Zypern"}
    warsaw = next(s for s in postings if "Warschau" in s.title)
    assert warsaw.url == "https://www.goethe.de/de/kar/ovr/jpd.cfm?job_id=12327"
    assert warsaw.country == "Polen"


def test_goethe_central_without_list():
    with pytest.raises(ValueError):
        goethe.parse_central("<html></html>")


def test_goethe_paris_heading_with_pdf():
    url = "https://www.goethe.de/ins/fr/de/ueb/kar.html"
    hits = relevant_items(pages.jobs_from_page(read_fixture("goethe_paris.html"), url, "Goethe FR", True, "Frankreich"))
    assert len(hits) == 1
    assert hits[0].title == "Lehrkraft für Deutsch als Fremdsprache am Goethe-Institut Paris"
    assert hits[0].url.endswith("ausschreibung-lehrkraft_de_dez2026.pdf")


def test_goethe_menu_is_ignored():
    postings = pages.jobs_from_page(read_fixture("goethe_paris.html"), "https://www.goethe.de/ins/fr/de/ueb/kar.html", "G", True)
    assert not any(s.title in ("Deutschkurse", "Prüfungen", "Karriere") for s in postings)


def test_goethe_singapore_links():
    url = "https://www.goethe.de/ins/sg/de/ueb/kar.html"
    hits = relevant_items(pages.jobs_from_page(read_fixture("goethe_singapore.html"), url, "Goethe SG", True, "Singapur"))
    assert [s.url for s in hits] == ["https://www.goethe.de/ins/sg/de/ueb/kar/hlk.html"]


def test_daad_list():
    postings = daad.parse_list(read_fixture("daad_list.html"))
    assert [s.title for s in postings] == ["DAAD-Kurzzeitdozenturen", "Indonesien, Yogyakarta (Langzeitdozentur)"]
    yogya = postings[1]
    assert yogya.date_text == "Beginn September 2027"
    assert yogya.country == "Indonesien" and yogya.place == "Yogyakarta"
    assert yogya.url.endswith("/detail/indonesien-yogyakarta-langzeitdozentur/?lr-id=16")
    assert "Dauer: mindestens 2 Jahre" in yogya.context
    assert len(relevant_items(postings)) == 2


def test_goettingen_only_daf():
    url = "https://www.uni-goettingen.de/de/441836.html"
    title = [s.title for s in relevant_items(pages.jobs_from_page(read_fixture("goettingen.html"), url, "Göttingen"))]
    expected = ["Teaching Assistant", "DAAD-Lehrassistenz", "Deutschassistent", "Fremdsprachenassistenz",
                "DaF Praktikum", "Lehrassistenz-Stipendien", "Lektorat Deutsch als Fremdsprache"]
    for e in expected:
        assert any(e in t for t in title), e
    for wrong in ["Sales", "Gruppenleiter", "Studentische Hilfskraft", "Berlitz", "Kiew"]:
        assert not any(wrong in t for t in title), wrong


def test_change_mode():
    class FakeNet:
        def __init__(self, html): self.html = html
        def text(self, url): return self.html
    state = {}
    entry_cfg = {"name": "DAAD Sprachassistenz", "url": "https://x/", "mode": "change"}
    assert pages.watch(FakeNet("<main>Text A</main>"), entry_cfg, state) == []
    assert pages.watch(FakeNet("<main>Text A</main>"), entry_cfg, state) == []
    changed = pages.watch(FakeNet("<main>Text B, neue Ausschreibung</main>"), entry_cfg, state)
    assert len(changed) == 1 and F.score(changed[0])


def test_key_bei_anchors_with_titles():
    a = Job(source="q", title="Lehrkraft A", url="https://s/#lehrkraft-a")
    b = Job(source="q", title="Lehrkraft B", url="https://s/#lehrkraft-b")
    assert a.key != b.key


def test_goethe_romania_teaser_in_header():
    url = "https://www.goethe.de/ins/ro/de/ueb/kar.html"
    postings = pages.jobs_from_page(read_fixture("goethe_romania.html"), url, "Goethe RO", True, "Rumänien")
    hits = relevant_items(postings)
    assert [s.title for s in hits] == ["DaF Lehrkräfte gesucht!"]
    assert hits[0].url == "https://www.goethe.de/ins/ro/de/ueb/kar/hlk.html"
    assert "Honorar" in hits[0].hints and "Ausland" in hits[0].hints
    assert not any(s.title in ("Deutsch lernen", "Deutsch unterrichten") for s in postings)


def test_goethe_mexico_subpages_and_partner():
    base = "https://www.goethe.de/ins/mx/de/"
    page_map = {
        base + "ueb/kar.html": "goethe_mexico.html",
        base + "spr/unt/ber/nwg.html": "goethe_mexico_nwg.html",
        base + "spr/unt/ber/nwg/que.html": "goethe_mexico_que.html",
        base + "spr/unt/ber/nwg/pot.html": "goethe_mexico_pot.html",
    }

    class Net:
        requests_made = []
        def text(self, url, **kw):
            self.requests_made.append(url)
            if url in page_map:
                return read_fixture(page_map[url])
            raise requests.HTTPError(f"404 {url}")

    net = Net()
    cfg = {"central": False, "countries": ["mx"]}
    state = {"goethe": {"menu": {"mx": {"name": "Mexiko", "url": base + "ueb/kar.html"}}}}
    raw, errors = goethe.search(net, cfg, state)
    hits = {s.title: s for s in relevant_items(raw)}

    assert "Neue Wege gehen" in hits
    que = hits["Heidelberg Institut, Querétaro (Neue Wege gehen)"]
    assert que.url == base + "spr/unt/ber/nwg/que.html"
    assert {"Daueranzeige", "Einstieg möglich", "Linguistik genannt", "Ausland"} <= set(que.hints)
    pot = hits["Centro Cultural Alemán, San Luis Potosi (Neue Wege gehen)"]
    assert "Einstieg möglich" in pot.hints and "Linguistik genannt" not in pot.hints
    # Costa Rica ist nicht erreichbar, bleibt aber mit dem Text der Übersicht drin
    assert "Goethe-Zentrum, San José (Neue Wege gehen)" in hits
    # Grünes Diplom wird hier wirklich gesucht und zählt deshalb
    assert any(t.startswith("GRÜNES DIPLOM") for t in hits)
    # Kein Folgen auf Praktikum, Kulturweit oder "Über uns"
    assert not any(u.endswith(("kar/pra.html", "kar/kwt.html", "ueb.html")) for u in net.requests_made)
    assert len(hits) == 5, list(hits)


def test_block_aborts_goethe():
    from hss_job_finder.net import Blocked

    class Net:
        requests_made = []
        def text(self, url, **kw):
            self.requests_made.append(url)
            if url == goethe.CENTRAL:
                return read_fixture("goethe_central.html")
            raise Blocked("www.goethe.de sperrt Abrufe (HTTP 403)")

    net = Net()
    postings, errors = goethe.search(net, {}, {})
    assert len(net.requests_made) == 2  # Zentrale und eine Länderseite, dann Schluss
    assert any("abgebrochen" in f and "403" in f for f in errors)
    assert any("Warschau" in s.title for s in postings)  # Zentrale bleibt erhalten


def test_net_merkt_block(monkeypatch):
    from hss_job_finder import net as net_module
    n = net_module.Net(pause=0)
    calls = []

    def fake_get(url, **kw):
        calls.append(url)
        r = requests.Response(); r.status_code = 403; r.url = url
        return r
    monkeypatch.setattr(n.session, "get", fake_get)
    monkeypatch.setattr(net_module, "SLOW_HOSTS", {})
    with pytest.raises(net_module.Blocked):
        n.get("https://www.goethe.de/a")
    with pytest.raises(net_module.Blocked):
        n.get("https://www.goethe.de/b")
    assert calls == ["https://www.goethe.de/a"]


def test_a_waiting_page_counts_as_blocked(monkeypatch):
    """Kohlhammer und die VHS Bern zeigen GitHub manchmal mit HTTP 200 nur eine Wartseite. Bis 28.12.2026 sah das aus wie eine leere Liste."""
    from hss_job_finder import net as net_module

    def answer(body):
        r = requests.Response(); r.status_code = 200; r.url = "https://www.kohlhammer.de/karriere"
        r._content, r.encoding, r.headers["Content-Type"] = body.encode(), "utf-8", "text/html"
        return r
    waiting = "<html><head><title>Einen Moment bitte</title><style>" + "x" * 3000 + "</style></head><body><h1>Einen Moment bitte …</h1><div>Loader</div>" \
              "<p>Bitte warten Sie, während Ihre Anfrage geprüft wird …</p></body></html>"
    article = "<html><body><p>Checking your browser: Was diese Meldung bedeutet.</p>" + "<p>Wir erklären, wie Prüfseiten im Netz arbeiten.</p>" * 40 + "</body></html>"
    n = net_module.Net(pause=0)
    monkeypatch.setattr(n.session, "get", lambda url, **kw: answer(article))
    assert "Prüfseiten" in n.text("https://www.kohlhammer.de/karriere")
    monkeypatch.setattr(n.session, "get", lambda url, **kw: answer(waiting))
    with pytest.raises(net_module.Blocked, match="Prüfseite"):
        n.text("https://www.kohlhammer.de/karriere")
    assert "www.kohlhammer.de" in n.blocked
    # Carl Hanser, Zebus Berlin: 170 Zeichen HTML ohne Text, beim nächsten Abruf wieder die ganze Seite
    assert net_module.is_waiting_page('<html><head><link rel="icon" href="data:;"><meta http-equiv="refresh" content="0;/.well-known/x/?r=%2Fjobs"></meta></head></html>')
    assert not net_module.is_waiting_page("<html><body><p>Zurzeit keine offenen Stellen.</p></body></html>")
    assert not net_module.is_waiting_page('<?xml version="1.0"?><rss><channel></channel></rss>') and not net_module.is_waiting_page("")


def test_net_fragt_heute_gesperrte_seiten_nicht_wieder(monkeypatch):
    # Hat eine Seite heute in einem früheren Lauf gesperrt, bekommt sie bis morgen keinen Abruf mehr.
    # "gesperrt" muss in der Meldung stehen, sonst fehlen bei Goethe die Ersatzlinks im Bericht.
    from hss_job_finder import net as net_module
    n = net_module.Net(pause=0, blocked_earlier={"www.kultweet.de"})
    calls = []
    monkeypatch.setattr(n.session, "get", lambda url, **kw: calls.append(url))
    with pytest.raises(net_module.Blocked, match="heute schon gesperrt"):
        n.get("https://www.kultweet.de/stellen")
    assert calls == [] and "www.kultweet.de" in n.blocked


def test_net_keeps_crawl_delay_of_boersenblatt(monkeypatch):
    # robots.txt von medienjobs.boersenblatt.net verlangt 10 s zwischen zwei Abrufen (Crawl-delay: 10, 16.12.2026)
    from hss_job_finder import net as net_module
    n = net_module.Net(pause=0)
    slept = []
    monkeypatch.setattr(net_module.time, "sleep", slept.append)
    n._wait("https://medienjobs.boersenblatt.net/jobs/lektorat")
    n._wait("https://medienjobs.boersenblatt.net/job/lektorin-kinderbuch")
    assert slept and slept[-1] > 9.5


def test_linguistlist_feed():
    postings = linguistlist.parse_feed(read_fixture("linguistlist_jobs.xml"))
    assert [s.title for s in postings][:2] == ["Associate Professor/ Assistant Professor", "Part-Time AI Linguist & Data Annotator"]
    assert postings[0].employer == "The Hang Seng University of Hong Kong"
    assert postings[0].date_text == "2026-12-11" and postings[0].url == "https://linguistlist.org/issues/37/4157/"
    bochum = postings[2]
    assert bochum.title == "Wissenschaftliche*n Mitarbeiter*in (m/w/d) für Linguistik"
    assert bochum.employer == "Ruhr-Universität Bochum (RUB)"
    assert bochum.context.startswith("German; Pragmatics, Semantics, Syntax")
    # LINGUIST List zählt als Linguistik, wenn Titel oder Fachgebiete einen Linguistik-Begriff nennen, nie als DaF.
    # Die erste Anzeige nennt im Feed kein Fach und fällt deshalb weg.
    assert not F.score(postings[0], areas=("linguistics",))
    for s in postings[1:]:
        assert F.score(s, areas=("linguistics",)) and s.areas[0] == "linguistics"
        assert not F.score(s, areas=("daf",))


def test_jobsacuk_list():
    postings = jobsacuk.parse_list(read_fixture("jobsacuk_search.html"))
    assert [s.title for s in postings] == ["PhD Studentships 2027", "Lecturer in Linguistics"]
    assert postings[0].url == "https://www.jobs.ac.uk/job/DTX902/phd-studentships-2027"
    assert postings[0].employer == "Kingston University" and postings[0].place == "Kingston upon Thames"
    assert postings[0].date_text == "Frist 03 Mar"
    lecturer = postings[1]
    assert F.score(lecturer, areas=("linguistics",))
    assert not F.score(postings[0], areas=("linguistics",))  # kein Linguistik-Bezug erkennbar


def test_salary_jobsacuk():
    lecturer = jobsacuk.parse_list(read_fixture("jobsacuk_search.html"))
    assert lecturer[0].salary == "" and lecturer[1].salary == "£51,221 to £67,448 per annum"


def test_salary_indeed():
    from hss_job_finder.sources import indeed
    assert indeed._salary({"min_amount": 20.0, "max_amount": 25.0, "interval": "hourly", "currency": "GBP"}) == "20,00–25,00 GBP/Std"
    assert indeed._salary({"min_amount": float("nan"), "max_amount": None}) == ""


def test_indeed_local_terms(monkeypatch):
    from hss_job_finder.sources import indeed
    import pandas as pd
    calls = []
    def fake(**kw):
        calls.append((kw.get("country_indeed"), kw["search_term"]))
        return pd.DataFrame([])
    monkeypatch.setattr(indeed, "_jobspy", lambda: fake)
    indeed.search({"remote": False, "germany": False, "countries_abroad": ["Spain", "UK"], "search_terms_english": ["German teacher"]})
    assert ("Spain", "profesor de alemán") in calls and ("UK", "profesor de alemán") not in calls
    calls.clear()
    indeed.search({"remote": False, "germany": False, "countries_abroad": ["Spain"], "search_terms_english": ["linguist"], "daf": False})
    assert calls == [("Spain", "linguist")]


def test_aatg():
    from hss_job_finder.sources import aatg
    st, has_next = aatg.parse_list(read_fixture("aatg_search.html"))
    assert has_next and len(st) == 4
    prof = st[0]
    assert (prof.title, prof.employer, prof.place, prof.country) == ("Assistant Professor of German", "Hope College", "Holland, Michigan", "USA")
    passend = [s.title for s in st if F.score(s)]
    assert "German Language teacher- ID: 1103400" in passend
    assert not any("Driver" in t or "AI Trainer" in t for t in passend)
    assert aatg.parse_list(read_fixture("aatg_search.html"), page=2)[1] is False


def test_kultweet():
    from hss_job_finder.sources import kultweet
    st, has_next = kultweet.parse_list(read_fixture("kultweet_list.html"))
    assert has_next and len(st) == 5
    lfba = st[1]
    assert lfba.title.startswith("Lehrkraft für besondere Aufgaben Deutsch als Fremdsprache") and "(m/w/d)" in lfba.title
    assert (lfba.place, lfba.employer, lfba.date_text) == ("Saarbrücken", "Universität des Saarlandes", "Frist 10.01.2027")
    assert lfba.url == "https://www.kultweet.de/stelle-oeffnen.php?anzeige=257301"
    assert st[0].employer == "Stadt Bietigheim-Bissingen" and "​" not in st[0].place
    cyprus = st[2]
    assert cyprus.country == "Zypern" and cyprus.date_text == ""
    passend = {s.title for s in st if F.score(s)}
    assert lfba.title in passend and st[3].title in passend and st[4].title not in passend


def test_kultweet_fields_per_area(monkeypatch):
    from hss_job_finder.sources import kultweet
    fetched = []
    class N:
        def text(self, url):
            fetched.append(url)
            return "<html></html>"
    kultweet.search(N(), {"areas": ["daf"]})
    assert fetched == ["https://www.kultweet.de/jobs.php?af_id=4", "https://www.kultweet.de/jobs.php?af_id=1"]
    fetched.clear()
    kultweet.search(N(), {"areas": ["daf", "humanities"]})
    assert len(fetched) == 6


def test_goethe_default_menu_without_central():
    from hss_job_finder.sources import goethe
    menu = goethe.default_menu()
    assert len(menu) == 83                         # Oman und VAE teilen sich eine Seite
    assert menu["pl"]["url"].endswith("/ins/pl/de/sta/war/ueb/kar.html") and menu["cs"]["name"] == "Serbien"
    errors = []
    listing = goethe._page_list(None, {}, {}, None, False, errors)
    assert errors == [] and "fr" in listing and len(listing) == 84


def test_net_parallel_but_per_host_sequential(monkeypatch):
    import threading
    import time as when
    from concurrent.futures import ThreadPoolExecutor
    from hss_job_finder import net as net_module
    log_entries, lock = [], threading.Lock()

    class FakeResponse:
        status_code = 200
        encoding = "utf-8"
        text = "ok"
        def raise_for_status(self):
            pass

    def fake_get(self, url, **kw):
        start_time = when.monotonic()
        when.sleep(0.05)
        with lock:
            log_entries.append((url.split("/")[2], start_time, when.monotonic()))
        return FakeResponse()

    monkeypatch.setattr(net_module.requests.Session, "get", fake_get)
    n = net_module.Net(pause=0.15)
    urls = [f"https://{h}/{i}" for h in ("a.example", "b.example", "c.example") for i in range(3)]
    start_time = when.monotonic()
    with ThreadPoolExecutor(max_workers=9) as pool:
        list(pool.map(n.get, urls))
    duration = when.monotonic() - start_time
    for host in ("a.example", "b.example", "c.example"):
        times = sorted((a, e) for h, a, e in log_entries if h == host)
        for (a1, e1), (a2, _) in zip(times, times[1:]):
            assert a2 >= e1 and a2 - a1 >= 0.14       # nie gleichzeitig, Pause eingehalten
    # nacheinander wären es 9 Abrufe mit je 0,15 s Pause, parallel etwa ein Drittel
    assert duration < 0.8


def test_arbeitsagentur_radius_only_if_nationwide_incomplete():
    from hss_job_finder.sources import arbeitsagentur
    calls = []

    class FakeResponse:
        def __init__(self, n):
            self.n = n
        def json(self):
            return {"ergebnisliste": [{"stellenangebotsTitel": f"Lehrkraft DaF {i}", "referenznummer": f"10001-{i}-S",
                                        "firma": "X", "stellenlokationen": [{"adresse": {"place": "Berlin"}}]} for i in range(self.n)]}

    class N:
        def get(self, url, params=None, headers=None):
            calls.append((params["was"], params.get("wo"), params["page"]))
            return FakeResponse(100 if params["was"] == "DaF" and not params.get("wo") else 5)

    cfg = {"search_terms": ["DaZ", "DaF"], "locations": [{"where": "Stuttgart", "radius": 50}, {}], "offer_types": [1], "max_pages": 2}
    arbeitsagentur.search(N(), cfg)
    assert ("DaZ", None, 1) in calls and ("DaZ", "Stuttgart", 1) not in calls   # bundesweit vollständig
    assert ("DaF", None, 2) in calls and ("DaF", "Stuttgart", 1) in calls       # bundesweit an der Grenze


def test_repeated_link_text_is_cut():
    from hss_job_finder.sources.pages import clean_title
    assert clean_title("Bibliothekar*in (m/w/d) Bibliothekar*in (m/w/d) Universität zu Lübeck Lübeck") == "Bibliothekar*in (m/w/d)"
    assert clean_title("Lehrkraft für DaF") == "Lehrkraft für DaF"
    # Überschriften vor einer Liste enden mit Doppelpunkt (did deutsch-institut, 16.12.2026)
    assert clean_title("DaF-Lehrkraft / Dozent (m/w/d) in Festanstellung – Hamburg:") == \
        "DaF-Lehrkraft / Dozent (m/w/d) in Festanstellung – Hamburg"


@pytest.mark.parametrize("title,keep", [
    ("Honorarlehrkräfte am Goethe-Institut Bulgarien", True), ("Teilzeit DaF-Lehrkraft am Goethe-Institut Korea", True),
    ("Deutschlehrer/in am Goethe-Institut Slowakei", True),
    ("Prüfende am Goethe-Institut Algerien", True),
    ("Leitung Bibliothek, Literatur & Digitales (m/w/d) am Goethe-Institut Bulgarien", False),
    ("Sachbearbeitung im Sprachkursbüro am Goethe-Institut Warschau", False),
    ("Aushilfe (m/w/d) für Lehrkräftefortbildungen (BKD) am Goethe-Institut Südafrika", False)])
def test_goethe_only_teaching(title, keep):
    s = Job(source="Goethe-Institut (Länderseiten)", title=title, url="https://www.goethe.de/x", manual=True, preset_area="daf", trusted=True)
    assert F.score(s, [], ("daf",)) == keep


@pytest.mark.parametrize("title,keep", [
    ("Grünes Diplom: Ausbildung zur DaF-Lehrkraft am Goethe-Institut Japan", True),
    ("Ausbildung zur Lehrkraft für Deutsch als Fremdsprache (Grünes Diplom) am Goethe-Institut Myanmar", True),
    ("Ausbildung zur Lehrkraft für Deutsch als Fremdsprache am Goethe-Institut X", False),
    ("Auszubildende Kaufleute am Goethe-Institut", False)])
def test_goethe_training_only_green_diploma(title, keep):
    s = Job(source="Goethe-Institut (Länderseiten)", title=title, url="https://www.goethe.de/y", manual=True, preset_area="daf")
    assert F.score(s, [], ("daf",)) == keep


def test_indeed_searches_home_town_and_germany(monkeypatch):
    from hss_job_finder.sources import indeed
    calls = []
    def fake(**kw):
        calls.append((kw.get("location"), kw.get("search_term"), kw.get("country_indeed")))
        return []
    monkeypatch.setattr(indeed, "_jobspy", lambda: fake)
    monkeypatch.setattr(indeed, "_postings", lambda rows, *a: [])
    indeed.search({"location": "Stuttgart", "search_terms": ["DaF"], "countries_abroad": ["Austria"], "search_terms_english": ["German teacher"]})
    assert ("Stuttgart", "DaF", "Germany") in calls and ("Deutschland", "DaF", "Germany") in calls


def test_arbeitsagentur_sends_german_location_parameters():
    seen = []
    class R:
        def json(self): return {"stellenangebote": []}
    class N:
        def get(self, url, params=None, headers=None):
            seen.append(dict(params)); return R()
    ba.search(N(), {"search_terms": ["DaF"], "locations": [{"where": "Stuttgart", "radius": 50}], "offer_types": [1], "max_pages": 1})
    assert seen[0]["wo"] == "Stuttgart" and seen[0]["umkreis"] == 50 and "where" not in seen[0]


def test_forum_skips_last_post_links():
    # Das Forum (Stand 16.12.2026) verlinkt in jeder Zeile auch den letzten Beitrag ("Letzter Beitrag" mit #msg-Anker).
    # Daraus wurden 25 Stellen mit dem Titel "Letzter Beitrag".
    from hss_job_finder.sources import pages
    html = """<table><tr><td><a href="read.php?6,100">CAU Kiel: DaF-Lehrkräfte (m/w/d) gesucht</a></td>
    <td>1.204 1 Redaktion 07.12.26 13:05 <a href="read.php?6,100,100#msg-100">Letzter Beitrag</a> von Redaktion</td></tr></table>"""
    jobs = pages.jobs_from_links(html, "https://x.de/forum/list.php?6", "Forum", "read.php?6,", True, area="daf")
    assert [(j.title, j.url) for j in jobs] == [("CAU Kiel: DaF-Lehrkräfte (m/w/d) gesucht", "https://x.de/forum/read.php?6,100")]


def test_forum_rows_carry_their_date():
    # Das Forum behält Themen über Monate (Februar 2026 im Dezember noch auf Seite 1). Mit dem Datum der Zeile
    # greift die Altersgrenze wie bei anderen Quellen.
    from datetime import date
    from hss_job_finder.sources import pages
    html = """<table><tr><td><a href="read.php?6,300">DAFDozent in Iloilo City</a></td>
    <td>1.458 1 cornelia adzessa 20.07.26 13:53 <a href="read.php?6,300,300#msg-300">Letzter Beitrag</a> von cornelia adzessa</td></tr>
    <tr><td><a href="read.php?6,301">CAU Kiel: DaF-Lehrkräfte (m/w/d) gesucht</a></td>
    <td>412 1 Sven Hänke 10.12.26 14:50 <a href="read.php?6,301,301#msg-301">Letzter Beitrag</a> von Sven Hänke</td></tr></table>"""
    old, new = pages.jobs_from_links(html, "https://x.de/forum/list.php?6", "Forum", "read.php?6,", True, area="daf")
    assert (old.date_text, new.date_text) == ("2026-07-20", "2026-12-10")
    kept = rules.drop_outdated([old, new], {}, today=date(2026, 12, 16))
    assert [s.title for s in kept] == ["CAU Kiel: DaF-Lehrkräfte (m/w/d) gesucht"]


def test_forum_links_keep_query_and_feed_entries():
    from hss_job_finder.sources import pages
    html = """<table><tr><td><a href="read.php?6,100">CAU Kiel: DaF-Lehrkräfte (m/w/d) gesucht</a></td></tr>
    <tr><td><a href="read.php?6,101">Das Deutschkolleg Stuttgart sucht Honorarlehrkräfte</a></td></tr>
    <tr><td><a href="list.php?7">Stellengesuche</a></td></tr></table>"""
    jobs = pages.jobs_from_links(html, "https://x.de/forum/list.php?6", "Forum", "read.php?6,", True, area="daf")
    assert [j.url for j in jobs] == ["https://x.de/forum/read.php?6,100", "https://x.de/forum/read.php?6,101"]
    html = '<a href="/jobboerse/detailseite/lektorat/?a=1">Lektor:in (m/w/d), dtv, München Eingestellt am: 27.11.2026</a>'
    job = pages.jobs_from_links(html, "https://b.de/jobboerse/", "B", "/jobboerse/detailseite/")[0]
    assert job.title == "Lektor:in (m/w/d), dtv, München" and job.url == "https://b.de/jobboerse/detailseite/lektorat/"
    atom = """<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><entry>
    <title>Wiss. Mitarbeiter*in Romanische Sprachwissenschaft</title><link rel="alternate" href="https://r.de/9"/>
    <content type="html">&lt;p&gt;Universität Halle, Frist 24.12.2026&lt;/p&gt;</content></entry></feed>"""
    rss = """<?xml version="1.0"?><rss><channel><item><title>Assistenz Austausch (m/w/d), Berlin</title>
    <link>https://c.com/o/1</link><description><![CDATA[<b>DFJW</b> sucht]]></description></item></channel></rss>"""
    assert pages.is_feed(atom) and pages.is_feed(rss) and not pages.is_feed("<html></html>")
    a = pages.jobs_from_feed(atom, "romanistik.de")[0]
    assert a.url == "https://r.de/9" and "Halle" in a.context
    r = pages.jobs_from_feed(rss, "Connexion")[0]
    assert r.url == "https://c.com/o/1" and r.context == "DFJW sucht"


def test_new_daf_terms():
    from hss_job_finder import filters as F
    for title in ["Dozent*in für BSK B2 (400) am Vormittag in Hamburg gesucht", "Honorarlehrkraft für Job-BSK Pflege in Hamburg",
                  "DAFDozent in Iloilo City"]:
        assert "daf" in F.areas_of(Job(source="x", title=title, url="u")), title
    assert "daf" not in F.areas_of(Job(source="x", title="Werkstattmitarbeiter DAF Trucks", url="u"))
    forum = Job(source="Forum", title="Das Deutschkolleg Stuttgart sucht Honorarlehrkräfte", url="u", trusted=True,
                preset_area="daf", require_job_word=True)
    assert F.score(forum, [], ("daf",))


def test_card_links_use_title_attribute():
    from hss_job_finder.sources import pages
    html = """<a title="Lehrperson Deutsch als Zweitsprache, Netstal" href="/de/stellenangebote/detail/8511/">
    <p>Vor 6 Tagen</p><span>Lehrperson Deutsch als Zweitsprache, Netstal</span><span>Arbeitsort: Netstal</span></a>"""
    job = pages.jobs_from_links(html, "https://www.jobs.ch/de/stellenangebote/?term=x", "jobs.ch", "/stellenangebote/detail/",
                                country="CH")[0]
    assert job.title == "Lehrperson Deutsch als Zweitsprache, Netstal"
    assert "Arbeitsort: Netstal" in job.context and job.url.endswith("/detail/8511/")


def test_swiss_daf_titles():
    from hss_job_finder import filters as F
    for title in ["Lehrperson Deutsch für fremdsprachige Erwachsene", "Kursleitung im Stundenlohn für Deutsch und Allgemeinbildung",
                  "Dozent:in (w/m/d) für die Sprachvermittlung Deutsch"]:
        assert "daf" in F.areas_of(Job(source="x", title=title, url="u")), title
    assert "daf" not in F.areas_of(Job(source="x", title="Sachbearbeiter/-in Verkauf Innendienst (Deutsch / Französisch)", url="u"))


def test_lehrerweltweit_only_daf():
    from hss_job_finder.sources import lehrerweltweit
    jobs = lehrerweltweit.read_list(read_fixture("lehrerweltweit.html"))
    titles = {s.title for s in jobs}
    assert "BPLK Deutsch als Fremdsprache (DaF)" in titles
    assert "Grundschullehrer:in (m/w/d) - Kairo" in titles
    assert "Praktika an einer Deutschen Auslandsschule" in titles
    assert any(t.startswith("Grundschullehrerin/ Grundschullehrer (OLK)") for t in titles)
    assert not any("Mathematik" in t and "DaF" not in t for t in titles)
    assert not any(t.startswith("ADLK") for t in titles)
    bplk = next(s for s in jobs if s.title.startswith("BPLK"))
    assert (bplk.place, bplk.country) == ("Colina", "Chile")
    assert bplk.url == "https://www.lehrer-weltweit.de/job/bplk-deutsch-als-fremdsprache-daf-2811"
    assert "Fächer: Deutsch als Fremdsprache (DaF)" in bplk.context and "Laufbahn: BPLK" in bplk.context
    only_degree = {s.title for s in lehrerweltweit.read_list(read_fixture("lehrerweltweit.html"), areas=("degree",))}
    assert "Deutschlehrer / Quereinsteiger Gymnasium (m/w/d)" in only_degree
    assert "BPLK Deutsch als Fremdsprache (DaF)" not in only_degree


def test_tes_response():
    import json
    from hss_job_finder.sources import tes
    data = json.loads(read_fixture("tes_response.json"))
    jobs = tes.read_response(data)
    assert jobs[0].url == "https://www.tes.com/jobs/vacancy/teacher-of-german-london-1234567"
    assert jobs[0].date_text == "Frist 2027-01-15" and jobs[0].ad_language == "en"
    assert "siteCountry" in tes.search_url("German", 2) and "%22page%22%3A+2" in tes.search_url("German", 2)
    with pytest.raises(ValueError):
        tes.read_response([{"error": {"json": {"message": "bad"}}}])
    with pytest.raises(ValueError):
        tes.read_response([{"result": {}}])


def test_card_links_use_heading_inside_link():
    from hss_job_finder.sources import pages
    html = """<a href="/de/job/lehrauftrag-daf-ku"><div><img alt="KU logo"></div><div><h3>Lehrauftrag DaF</h3>
    <span>Katholische Universität Eichstätt-Ingolstadt</span><span>Eichstätt</span></div></a>"""
    job = pages.jobs_from_links(html, "https://www.getbaito.com/de/jobs?q=x", "baito", "/de/job/")[0]
    assert job.title == "Lehrauftrag DaF" and "Eichstätt" in job.context


def test_umantis_job_list():
    # Klett Sprachen (Stuttgart) im Bewerberportal Umantis: Titel aus dem Link, "Jetzt bewerben" fällt weg
    from hss_job_finder.sources import pages
    jobs = pages.jobs_from_links(read_fixture("umantis_klett.html"), "https://recruitingapp-5212.de.umantis.com/Jobs/1?lang=ger",
                                 "Klett Sprachen (Stuttgart), Stellen", "/Description/")
    assert [(j.title, j.url) for j in jobs] == [("Projektmanager (m/w/d) Fremdsprachen Lehrwerke",
                                                  "https://recruitingapp-5212.de.umantis.com/Vacancies/406/Description/1")]
    assert "Stuttgart" in jobs[0].context and F.areas_of(jobs[0]).keys() >= {"editorial"}


def test_card_title_without_read_more():
    # telc: title-Attribut "Mehr erfahren Redakteur Testentwicklung (m/w/d)", der Titel selbst steht in der Karte
    from hss_job_finder.sources import pages
    jobs = pages.jobs_from_links(read_fixture("telc_jobs.html"), "https://www.telc.net/wir-sind-telc/stellenangebote/",
                                 "telc, Stellen", "/wir-sind-telc/stellenangebote/")
    titles = [j.title for j in jobs]
    assert "Redakteur Testentwicklung (m/w/d)" in titles and "Redakteur Verlag Lehrmaterial Sprachen (m/w/d)" in titles
    assert not any(t.startswith("Mehr erfahren") for t in titles)
    marokko = next(j for j in jobs if "Marokko" in j.title)
    assert "Casablanca" in marokko.context


def test_page_skip_titles_drops_job_seekers():
    # Hueber-Jobbörse: Stellengesuche von Lehrkräften stehen zwischen den Stellenangeboten
    from hss_job_finder.sources import pages

    class N:
        def text(self, url, **kw):
            return ('<main><a href="/jobs/freiberufliche-lehrkraft-fur-ein-daf-training-in-berlin-5xkjwnhd">Freiberufliche Lehrkraft für ein DaF-Training in Berlin</a>'
                    '<a href="/jobs/suche-festanstellung-als-daf-kursleitung-fur-online-bamf-kurse-rblf916y">Suche Festanstellung als DaF-Kursleitung für Online-BAMF-Kurse</a>'
                    '<a href="/jobs/erfahrene-daf-daz-dozentin-m-ed-sucht-lehr-oder-projekttatigkeit-munster-online-u42xztjw">'
                    'Erfahrene DaF-/DaZ-Dozentin (M.Ed.) sucht Lehr- oder Projekttätigkeit – Münster &amp; online</a></main>')
    entry = {"name": "Hueber", "url": "https://www.hueber.de/fuer-lehrende-institutionen/jobboerse-fuer-lehrer", "link_contains": "/jobs/",
             "skip_titles": r"^suche\b|\bsucht\s+(?:eine?\s+)?(?:neue\s+)?(?:lehr|stelle|projekt|tätigkeit|festanstellung|anstellung)"}
    assert [s.title for s in pages.watch(N(), entry, {})] == ["Freiberufliche Lehrkraft für ein DaF-Training in Berlin"]


@pytest.mark.parametrize("ref, start, until, months", [
    ("10001-1004023983-S", "2027-01-15", "2028-12-31", 0),   # Beginn nach der Veröffentlichung, befristet bis
    ("10001-1003918518-S", "sofort", "", 12),                # Beginn am Tag der letzten Änderung, 12 Monate
    ("10001-1004074849-S", "sofort", "", 0),                 # unbefristet
])
def test_arbeitsagentur_start_and_term(ref, start, until, months):
    s = ba_real(ref)
    assert (s.start, s.term_end, s.term_months) == (start, until, months)


def test_page_entry_without_ad_reading_keeps_card_text():
    # read_ads: false (Glassdoor, bis 28.12.2026 auch service.bund.de): nur die Suchseite wird abgerufen, die Anzeigen selbst nicht.
    # Der Kurztext der Karte dient als Anzeigentext, deshalb steht die Stelle nicht zum Lesen an.
    from datetime import date
    from hss_job_finder import details
    from hss_job_finder.sources import pages
    html = (FX / "servicebund_cards.html").read_text(encoding="utf-8")
    class N(FixtureNet):
        def text(self, url, **kw):
            return html
    entry = {"name": "service.bund.de, Germanistik", "url": "https://service.bund.de/stellenangebote?tx_solr%5Bq%5D=x",
             "link_contains": "stellenangebote-detail/", "read_ads": False}
    jobs = pages.watch(N(), entry, {})
    assert jobs and all(s.description and "Bewerbungsfrist" in s.description for s in jobs[:1])
    class B: blocked = set()
    picked, new = details._choose(jobs, B(), {}, date(2026, 12, 16), max_new=10, max_per_host=10)
    assert picked == []


def test_service_bund_ads_are_opened_by_the_local_script_only():
    # Die robots.txt von service.bund.de schließt Such- und Stellenseiten aus. Seit dem 28.12.2026 öffnet das Skript auf dem
    # eigenen Rechner dort auch die Anzeigen, denn die Trefferliste nennt keine Voraussetzungen. GitHub ruft nichts davon ab.
    from datetime import date
    from hss_job_finder import cli, details
    from hss_job_finder.sources import pages
    cfg, _ = cli.load_config(Path(__file__).resolve().parents[1] / "config.yaml")
    entries = [e for e in cfg["sources"]["pages"]["list"] if "service.bund.de" in e["url"]]
    assert entries and all(e["browser_only"] and e["ignore_robots"] for e in entries)
    html = (FX / "servicebund_cards.html").read_text(encoding="utf-8")
    class N(FixtureNet):
        def text(self, url, **kw):
            return html
    class B: blocked = set()
    for entry in entries:
        jobs = pages.watch(N(), entry, {})
        picked, new = details._choose(jobs, B(), {}, date(2026, 12, 28), max_new=10, max_per_host=10)
        assert len(jobs) == 3 and picked == jobs


def test_goethe_starts_with_pages_not_read_last_time():
    # goethe.de sperrte das Browser-Skript am 16.12.2026 nach 60 von 84 Länderseiten. Der nächste Lauf beginnt mit den
    # Seiten, die am längsten nicht gelesen wurden. Sonst kämen die Länder am Ende des Alphabets nie an die Reihe.
    from hss_job_finder.net import Blocked
    codes = ("ar", "bg", "cn", "dk")
    menu = {cc: {"name": cc.upper(), "url": f"https://www.goethe.de/ins/{cc}/de/ueb/kar.html"} for cc in codes}

    class Net:
        def __init__(self, limit):
            self.limit, self.read = limit, []
        def text(self, url, **kw):
            if url == goethe.CENTRAL:
                return "<html></html>"
            if len(self.read) >= self.limit:
                raise Blocked("www.goethe.de sperrt (HTTP 403)")
            self.read.append(url.split("/ins/")[1][:2])
            return "<main></main>"

    cfg, state = {"central": False, "countries": list(codes)}, {"goethe": {"menu": menu}}
    first, second, third = Net(2), Net(2), Net(4)
    goethe.search(first, cfg, state)
    goethe.search(second, cfg, state)
    goethe.search(third, cfg, state)
    # Die Reihenfolge ist zufällig (gewünscht am 16.12.2026), aber die zuletzt nicht gelesenen Seiten kommen zuerst
    assert len(first.read) == 2 and set(second.read) == set(codes) - set(first.read)
    assert set(third.read[:2]) == set(first.read) and set(third.read) == set(codes)


def test_goethe_country_pages_in_random_order(monkeypatch):
    import random
    codes = ("ar", "bg", "cn", "dk", "eg", "fr", "gr", "in", "jp", "ke", "lb", "mx")
    menu = {cc: {"name": cc.upper(), "url": f"https://www.goethe.de/ins/{cc}/de/ueb/kar.html"} for cc in codes}

    class Net:
        def __init__(self):
            self.read = []
        def text(self, url, **kw):
            if url == goethe.CENTRAL:
                return "<html></html>"
            self.read.append(url.split("/ins/")[1][:2])
            return "<main></main>"

    orders = []
    for seed in (1, 2):
        monkeypatch.setattr(goethe, "RNG", random.Random(seed))
        net = Net()
        goethe.search(net, {"central": False, "countries": list(codes)}, {"goethe": {"menu": menu}})
        orders.append(net.read)
    assert sorted(orders[0]) == list(codes) and orders[0] != list(codes) and orders[0] != orders[1]


def _ba_net(listings: dict):
    """Arbeitsagentur-Schnittstelle zum Testen: je Suchbegriff eine feste Trefferliste."""
    class Net:
        def get(self, url, params=None, headers=None):
            items = listings.get(params["was"], []) if params.get("page") == 1 else []
            class R:
                def json(self):
                    return {"ergebnisliste": items}
            return R()
    return Net()


def test_arbeitsagentur_notes_field_term_in_context():
    # Die Suche nach "Sprachwissenschaft" trifft den Anzeigentext. Bei einem Titel ohne Fach (WiMi) steht der Begriff
    # danach im Kontext, damit der Filter das Fach kennt. Begriffe außerhalb der Fachbegriffe hinterlassen nichts.
    wimi = {"refnr": "1", "titel": "Wissenschaftliche/r Mitarbeiter/in (m/w/d)", "arbeitgeber": "Uni",
            "beruf": "Wissenschaftliche/r Mitarbeiter/in", "arbeitsort": {"ort": "Göttingen"}}
    teacher = {"refnr": "2", "titel": "Lehrkraft (m/w/d)", "arbeitgeber": "Schule", "beruf": "Lehrer/in",
               "arbeitsort": {"ort": "Ulm"}}
    net = _ba_net({"Sprachwissenschaft": [wimi], "Linguistik": [wimi], "DaF": [teacher, wimi]})
    found = {s.title: s for s in ba.search(net, {"search_terms": ["DaF", "Sprachwissenschaft", "Linguistik"],
                                                  "field_terms": ["Sprachwissenschaft", "Linguistik"],
                                                  "offer_types": [1]})}
    assert found["Wissenschaftliche/r Mitarbeiter/in (m/w/d)"].context == (
        "Wissenschaftliche/r Mitarbeiter/in · Suchbegriff: Sprachwissenschaft · Suchbegriff: Linguistik")
    assert found["Lehrkraft (m/w/d)"].context == "Lehrer/in"


def test_field_terms_are_the_linguistics_terms():
    cfg = {"arbeitsagentur": {"search_terms": ["DaF"], "search_terms_linguistics": ["Linguistik", "Phonetik"],
                              "search_terms_humanities": ["Lektorat"]}}
    c = cli.source_terms("arbeitsagentur", cfg, ["daf", "linguistics", "humanities"], ["syntax"])
    assert c["field_terms"] == ["Linguistik", "Phonetik", "Syntax"]
    assert cli.source_terms("arbeitsagentur", cfg, ["daf", "humanities"], [])["field_terms"] == []


def test_term_of_a_nationwide_area_is_searched_nationwide():
    # "Lektorat" steht bei Indeed in den Geisteswissenschaften (bundesweit) und in der Redaktion (nur im Umkreis).
    # Bundesweit gewinnt, sonst sucht die Geisteswissenschaft den Begriff nie außerhalb des Umkreises.
    cfg = {"indeed": {"search_terms": ["Deutschlehrer"], "search_terms_humanities": ["Lektorat"],
                      "search_terms_editorial": ["Redakteur", "Lektorat"], "local_areas": ["editorial"]}}
    c = cli.source_terms("indeed", cfg, ["daf", "humanities", "editorial"], [])
    assert c["local_terms"] == ["Redakteur"]
    assert cli.source_terms("indeed", cfg, ["daf", "editorial"], [])["local_terms"] == ["Redakteur", "Lektorat"]


def test_indeed_searches_all_areas_in_the_country_language(monkeypatch):
    # Im Ausland sucht Indeed alle gewählten Bereiche: englische Begriffe überall, dazu die Begriffe der Landessprache
    # (Frankreich französisch, Spanien spanisch, Schweiz und Österreich deutsch)
    from hss_job_finder.sources import indeed
    import pandas as pd
    calls = []
    def fake(**kw):
        calls.append((kw.get("country_indeed"), kw["search_term"]))
        return pd.DataFrame([])
    monkeypatch.setattr(indeed, "_jobspy", lambda: fake)
    cfg = {"indeed": {"germany": False, "remote": False, "search_terms": ["Deutschlehrer"],
                      "search_terms_marketing": ["Texter"], "search_terms_english": ["German teacher"],
                      "search_terms_english_marketing": ["copywriter"], "search_terms_french_marketing": ["rédacteur web"],
                      "search_terms_spanish_marketing": ["redactor publicitario"],
                      "countries_abroad": ["France", "Spain", "Austria", "UK"]}}
    c = cli.source_terms("indeed", cfg, ["daf", "marketing"], [])
    indeed.search(c)
    for country in ("France", "Spain", "Austria", "UK"):
        assert (country, "copywriter") in calls
    assert ("France", "rédacteur web") in calls and ("Spain", "redactor publicitario") in calls
    assert ("Austria", "Texter") in calls and ("Austria", "Deutschlehrer") in calls
    assert ("UK", "rédacteur web") not in calls and ("France", "Texter") not in calls


def test_goethe_headings_and_empty_link_texts():
    """"Aktuelle Stellenausschreibung" ist eine Zwischenüberschrift, "Weitere Information" kein Titel (Kolumbien, Indonesien 18.12.2026)."""
    html = """<html><body><main><h2>Aktuelle Stellenausschreibung</h2><h3>Grünes Diplom</h3><p>Ausbildung zur Lehrkraft</p>
    <p>Deutschlehrkräfte für Kurse in Bogotá gesucht <a href="kar/lhk.html">Weitere Information</a></p></main></body></html>"""
    got = pages.candidates(html, "https://www.goethe.de/ins/co/de/ueb/kar.html")
    titles = [t for t, _, _ in got]
    assert "Aktuelle Stellenausschreibung" not in titles and "Weitere Information" not in titles
    assert any(t.startswith("Deutschlehrkräfte für Kurse in Bogotá") for t in titles)


def test_daad_country_from_title_wins():
    """DAAD führt Bethlehem unter "Israel", der Titel nennt "Palästinensische Gebiete" (18.12.2026)."""
    html = """<html><body><article class="result"><h3 class="result__headline-content">Palästinensische Gebiete - Dar al-Kalima University, Bethlehem (Langzeitdozentur)</h3>
    <a href="/de/x/detail/pal/?lr-id=45">x</a><dl><dt>Standort</dt><dd>Israel</dd></dl></article></body></html>"""
    s = daad.parse_list(html)[0]
    assert s.country == "Palästinensische Gebiete" and s.place == "Bethlehem"


def test_sitemap_titles_from_addresses():
    """Werken voor Nederland lädt die Liste per JavaScript, die Sitemap aber steht als XML bereit (geprüft 18.12.2026).
    Der Titel steht in der Adresse, das Kürzel der Behörde und die Nummer am Ende fallen weg."""
    xml = """<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url><loc>https://www.werkenvoornederland.nl/vacatures/forensisch-taalkundige-spraakonderzoek-NFI-2026-5959</loc><lastmod>2026-12-16T10:37:31Z</lastmod></url>
    <url><loc>https://www.werkenvoornederland.nl/vacatures/coordinator-indicatiestelling-forensische-zorg-ifz-DJI2639-2070-9742</loc></url>
    <url><loc>https://www.werkenvoornederland.nl/over-ons</loc></url></urlset>"""
    jobs = pages.jobs_from_sitemap(xml, "Werken voor Nederland", "/vacatures/", country="Niederlande")
    assert [j.title for j in jobs] == ["Forensisch taalkundige spraakonderzoek", "Coordinator indicatiestelling forensische zorg ifz"]
    assert jobs[0].employer == "Nederlands Forensisch Instituut" and jobs[0].date_text == "2026-12-16" and jobs[0].country == "Niederlande"


def test_more_pages_reads_following_list_pages():
    """EU Careers zeigt die Stellen auf mehreren Seiten (?page=1 …, geprüft 18.12.2026).
    more_pages liest die Folgeseiten und hört auf, sobald eine Seite nichts Neues bringt."""
    seen = []

    class Net:
        def text(self, url, **kw):
            seen.append(url)
            n = {"https://x.eu/jobs_en": 0, "https://x.eu/jobs_en?page=1": 1}.get(url, 0)
            return f'<main><a href="/jobs/translator-{n}_en">German-language translator number {n}</a></main>'

    jobs = pages.watch(Net(), {"url": "https://x.eu/jobs_en", "link_contains": "/jobs/", "more_pages": 5}, {})
    assert [j.title for j in jobs] == ["German-language translator number 0", "German-language translator number 1"]
    assert seen == ["https://x.eu/jobs_en", "https://x.eu/jobs_en?page=1", "https://x.eu/jobs_en?page=2"]


def test_sitemap_agency_codes_become_names():
    """Werken voor Nederland: das Kürzel am Ende der Adresse wird zum Namen der Behörde, soweit bekannt."""
    xml = """<urlset><url><loc>https://www.werkenvoornederland.nl/vacatures/web-redacteur-DEF-2026-1289</loc></url>
    <url><loc>https://www.werkenvoornederland.nl/vacatures/online-redacteur-BD-2026-4120</loc></url>
    <url><loc>https://www.werkenvoornederland.nl/vacatures/onderzoeker-XYZ-2026-1626</loc></url></urlset>"""
    jobs = pages.jobs_from_sitemap(xml, "W", "/vacatures/")
    assert [j.employer for j in jobs] == ["Ministerie van Defensie", "Belastingdienst", "XYZ"]


def test_bka_portal_titles():
    """BKA-Bewerbungsportal (geprüft 18.12.2026): Der Link enthält Titel, Arbeitsbeginn, Ort und Frist.
    Titel ohne "Stellenangebot:", der Rest ist Kontext, der Ort wird erkannt."""
    html = ('<a class="header" href="/job-offer/view/1035"><span>Stellenangebot: Wissenschaftliche Mitarbeiterin '
            '(w/m/d) für Sprach- und Audioanalyse </span><p><span>Arbeitsbeginn: zum nächstmöglichen Zeitpunkt</span>'
            '<span>Wiesbaden</span><span>Bewerbungsfrist: 7. Januar 2027</span></p></a>')
    jobs = pages.jobs_from_links(html, "https://bewerbung.bka.de/job-offer/index", "BKA", "/job-offer/view/")
    assert jobs[0].title == "Wissenschaftliche Mitarbeiterin (w/m/d) für Sprach- und Audioanalyse"
    assert "Wiesbaden" in jobs[0].context


def test_more_pages_can_start_at_two():
    """BKA zählt die Seiten ab 1 (?page=1 ist die erste Seite). page_start: 2 liest danach ?page=2."""
    seen = []

    class Net:
        def text(self, url, **kw):
            seen.append(url)
            n = 2 if url.endswith("page=2") else 1
            return f'<a href="/job-offer/view/{n}">Wissenschaftliche Stelle Nummer {n}</a>'

    jobs = pages.watch(Net(), {"url": "https://b.de/job-offer/index", "link_contains": "/job-offer/view/",
                               "more_pages": 3, "page_start": 2}, {})
    assert len(jobs) == 2 and seen[1] == "https://b.de/job-offer/index?page=2"


def test_arbeitsagentur_keeps_the_address_for_the_berlin_district():
    from hss_job_finder.sources import arbeitsagentur
    raw = {"stellenangebotsTitel": "Stadtplaner*in", "referenznummer": "10000-1-S", "stellenlokationen": [
        {"adresse": {"strasse": "Karl-Marx-Allee", "hausnummer": "90a", "plz": "10243", "ort": "Berlin", "region": "BERLIN",
                     "land": "DEUTSCHLAND"}}]}
    s = arbeitsagentur.convert(raw)
    assert s.place == "Berlin" and s.address == "Karl-Marx-Allee 90a, 10243 Berlin"
    raw["stellenlokationen"][0]["adresse"] = {"plz": "10555", "ort": "Berlin"}
    assert arbeitsagentur.convert(raw).address == "10555 Berlin"


def test_more_pages_with_start_offset():
    """Berliner Karriereportal (18.12.2026): Folgeseiten heißen ?start=20, ?start=40 … (20 Stellen je Seite)."""
    seen = []

    class Net:
        def text(self, url, **kw):
            seen.append(url)
            n = url.rsplit("=", 1)[-1] if "start=" in url else "0"
            return f'<a href="/Stelle-{n}-de-j{n}1.html">Referentin Stadtentwicklung Nummer {n}</a>'

    jobs = pages.watch(Net(), {"url": "https://k.de/stellenangebote.html?filter%5Bvolltext%5D=Stadt", "link_contains": "-j",
                               "more_pages": 2, "page_param": "start", "page_step": 20}, {})
    assert len(jobs) == 2 and seen[1] == "https://k.de/stellenangebote.html?filter%5Bvolltext%5D=Stadt&start=20"


def test_link_selector_takes_title_column():
    """Stellenticket der HU (18.12.2026): Jede Tabellenzeile verlinkt Nummer, Firma, Titel und Datum auf dieselbe
    Anzeige. link_selector nimmt nur den Link aus der Titelspalte."""
    html = ('<table><tr class="offer_list_tr"><td class="column_id"><a href="https://s.de/de/offers/209504/?namespace=x">209504</a></td>'
            '<td class="column_company_name_with_logo"><a href="https://s.de/de/offers/209504/?namespace=x">Jane Street</a></td>'
            '<td class="column_heading"><a href="https://s.de/de/offers/209504/?namespace=x">Junior Content Designer (m/w/d)</a></td>'
            '</tr></table>')
    jobs = pages.jobs_from_links(html, "https://s.de/de/offers/", "Stellenticket", "/offers/", link_selector="td.column_heading a")
    assert [j.title for j in jobs] == ["Junior Content Designer (m/w/d)"] and jobs[0].url == "https://s.de/de/offers/209504/"


def test_atom_feed_author_and_date():
    """Jobportal der Berlin University Alliance (Atom, 18.12.2026): Arbeitgeber steht in author/name, Datum in updated."""
    x = ('<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>t</title><entry><title>Wiss. Mitarbeiter*in '
         'Linguistik</title><link href="https://jobs.berlin-university-alliance.de/stellenangebote/209206"/><author><name>'
         'Humboldt-Universität zu Berlin</name></author><updated>2026-12-17T10:00:00Z</updated><content type="html">'
         '&lt;p&gt;Text&lt;/p&gt;</content></entry></feed>')
    j = pages.jobs_from_feed(x, "BUA", False, "Deutschland", "")[0]
    assert j.employer == "Humboldt-Universität zu Berlin" and j.date_text == "2026-12-17"


def test_career_page_of_one_employer_names_employer_and_place():
    # Bewerbungsportal der Stadt Stuttgart (23.12.2026): die Liste nennt nur den Titel
    html = """<main><ul><li><a href="/36064-koordinator-in-servicedesk-m-w-d/de/job.html">Koordinator/-in Servicedesk / Bürgerkommunikation (m/w/d)</a></li></ul></main>"""

    class N:
        def text(self, url, **kw):
            return html if url.endswith("/index") else "<main></main>"
    found = pages.watch(N(), {"name": "Stadt Stuttgart", "url": "https://stuttgart.bewerbung.dvvbw.de/index", "link_contains": "/de/job.html",
                              "more_pages": 3, "page_start": 2, "country": "Deutschland", "place": "Stuttgart",
                              "employer": "Landeshauptstadt Stuttgart"}, {})
    assert [(s.title, s.employer, s.place) for s in found] == [
        ("Koordinator/-in Servicedesk / Bürgerkommunikation (m/w/d)", "Landeshauptstadt Stuttgart", "Stuttgart")]


def test_date_in_front_of_a_title_is_the_date_of_the_ad():
    # Kolping-Bildungswerk (23.12.2026): "19.11.2026 Sozialpädagoge (m/w/d) o. ä. in Radolfzell" als Linktext
    html = '<ul><li><a href="Dokumente/a.pdf">19.11.2026 Lehrkraft Integrationskurs (m/w/d) in Stuttgart</a></li></ul>'
    s, = pages.jobs_from_links(html, "https://www.kolping-bildung.de/stellenangebote.php", "Kolping", "Dokumente/")
    assert s.title == "Lehrkraft Integrationskurs (m/w/d) in Stuttgart" and s.date_text == "2026-11-19"
    assert s.url == "https://www.kolping-bildung.de/Dokumente/a.pdf"


def test_curated_jobs_carry_what_the_ranking_needs():
    # manual_jobs.yaml: jede Stelle mit Angaben zum Studium, damit die Passung stimmt, und keine doppelte Adresse
    import yaml
    from pathlib import Path
    from hss_job_finder.filters import field_of
    data = yaml.safe_load(Path(__file__).parents[1].joinpath("manual_jobs.yaml").read_text(encoding="utf-8"))
    urls = [e["url"] for e in data["jobs"]]
    assert len(urls) == len(set(urls)) and len(urls) >= 7
    for e in data["jobs"]:
        details = e["details"]
        assert details.get("degree_fit", {}).get(field_of(e["area"]), [""])[0] in ("own", "near", "any"), e["title"]
        assert "@" not in str(e)  # keine E-Mail-Adressen von Ansprechpersonen im öffentlichen Repository


def test_more_ads_per_run_from_the_employment_agency():
    """Die Schnittstelle der Arbeitsagentur verträgt mehr Abrufe als eine Webseite, und dort liegen die meisten neuen Anzeigen (27.12.2026)."""
    from datetime import date
    from hss_job_finder import details

    class N:
        blocked = frozenset()
    jobs = [Job(source=name, title="Redakteur (m/w/d)", url=f"https://{host}/{i}") for name, host in (("Arbeitsagentur", "www.arbeitsagentur.de"), ("X", "x.de")) for i in range(10)]
    picked, _ = details._choose(jobs, N(), {}, date(2026, 12, 27), max_new=50, max_per_host=2)
    assert [sum(s.source == name for s in picked) for name in ("Arbeitsagentur", "X")] == [6, 2]
