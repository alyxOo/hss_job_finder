"""Der ganze Lauf: Merkzettel, Anzeigentexte, Dubletten, Handlisten, veraltete Stellen."""
from helpers import *  # noqa: F401,F403


def test_honorarlehrkraft_only_at_daf_sources():
    # "Honorarlehrkraft" ist beim Goethe-Institut DaF, bei der Arbeitsagentur oft Mathe oder Pflege
    assert F.score(Job(source="Goethe-Institut Mexiko", title="Honorarlehrkräfte gesucht", url="u", trusted=True, preset_area="daf"))
    assert not F.score(Job(source="Arbeitsagentur", title="Nachwuchslehrkraft (m/w/d) mit Lust auf organisatorische Tätigkeiten",
                           url="u", context="Altenpfleger/in"))


def test_gesperrte_seiten_gelten_bis_tagesende():
    from datetime import date
    state = {}
    state_store.remember_blocked(state, {"www.goethe.de"}, date(2026, 12, 15))
    # ein zweiter Lauf am selben Tag ergänzt die Liste
    state_store.remember_blocked(state, {"www.kultweet.de"}, date(2026, 12, 15))
    assert state_store.blocked_today(state, date(2026, 12, 15)) == {"www.goethe.de", "www.kultweet.de"}
    # am nächsten Tag wird wieder abgefragt, und die alte Liste verschwindet
    assert state_store.blocked_today(state, date(2026, 12, 16)) == set()
    state_store.remember_blocked(state, set(), date(2026, 12, 16))
    assert "blocked_hosts" not in state


def test_lauf_laesst_heute_gesperrte_seiten_aus(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"data_dir: {tmp_path / 'daten'}\n", encoding="utf-8")
    seen = []

    def fake_run(cfg_, only, state, net, *rest, **kw):
        seen.append(set(net.blocked))
        net.blocked.add("www.kultweet.de")  # wie nach einer Antwort mit HTTP 403
        return [], []
    monkeypatch.setattr(cli, "run", fake_run)
    monkeypatch.setattr(cli.fx, "fetch", lambda net, state: {})
    monkeypatch.setattr(cli.wage_level, "fetch", lambda net, state: {})
    monkeypatch.setattr(cli.geo, "load", lambda folder, net: None)
    for _ in range(2):
        assert cli.main(["--config", str(cfg), "--no-browser"]) == 0
    assert seen == [set(), {"www.kultweet.de"}]


def test_new_and_seen(tmp_path):
    state = {}
    a = Job(source="q", title="DaF-Lehrkraft", url="https://a")
    state_store.mark([a], state, "2026-12-13")
    assert a.new
    b = Job(source="q", title="DaF-Lehrkraft", url="https://a")
    state_store.mark([b], state, "2026-12-14")
    assert not b.new and b.first_seen == "2026-12-13"
    state_store.save(tmp_path / "z.json", state)
    assert state_store.load(tmp_path / "z.json") == state


def test_full_run_with_failing_source():
    cfg = {"sources": {
        "arbeitsagentur": {"search_terms": ["DaF"], "max_pages": 1},
        "goethe": {"countries": ["fr", "sg"]},
        "pages": {"list": [{"name": "Göttingen", "url": "https://www.uni-goettingen.de/de/441836.html"},
                             {"name": "Kaputt", "url": "https://kaputt.example/"}]},
    }}
    state = {}  # Ländermenü kommt aus goethe_zentrale.html
    postings, errors = cli.run(cfg, set(), state, FixtureNet())
    sources = {s.source for s in postings}
    assert {"Arbeitsagentur", "DAAD", "Göttingen"} <= sources
    assert any(q.startswith("Goethe-Institut ") and "Zentrale" not in q for q in sources)
    assert any("Kaputt" in f for f in errors)
    assert len({s.key for s in postings}) == len(postings)


def test_example_config_is_valid():
    cfg, _ = cli.load_config(cli.EXAMPLE)
    assert set(cfg["sources"]) == set(cli.SOURCES)
    assert "UK" in cfg["sources"]["indeed"]["countries_abroad"]


def test_details_enrich_and_remember():
    class Net:
        blocked = set()
        requests_made = []
        def get(self, url, **kw):
            self.requests_made.append(url)
            r = requests.Response(); r.status_code = 200; r.url = url
            r.headers["Content-Type"] = "text/html; charset=utf-8"
            r._content = read_fixture("goethe_mexico_pot.html").encode()
            return r
    net = Net()
    state = {}
    s = Job(source="Goethe", title="Lehrkraft DaF", url="https://www.goethe.de/x.html")
    details.enrich([s], net, state)
    assert s.ad_read and "keine Erfahrung nötig" in s.requirements
    # zweiter Lauf: aus dem Merkzettel, kein neuer Abruf
    s2 = Job(source="Goethe", title="Lehrkraft DaF", url="https://www.goethe.de/x.html")
    details.enrich([s2], net, state)
    assert len(net.requests_made) == 1 and s2.requirements == s.requirements


def test_details_ba_detail_url():
    class Net:
        blocked = set()
        url = None
        def get(self, url, **kw):
            Net.url = url
            r = requests.Response(); r.status_code = 200
            r._content = json.dumps({"stellenangebotsBeschreibung": "Sie haben ein DaF-Zertifikat. Englischkenntnisse sind von Vorteil."}).encode()
            return r
    s = Job(source="Arbeitsagentur", title="DaF-Lehrkraft", url=ba.detail_url("12265-458710/1-S"))
    details.enrich([s], Net(), {})
    import base64
    assert Net.url.endswith(base64.b64encode(b"12265-458710/1-S").decode())
    assert s.languages == ["Englisch (von Vorteil)"] and "DaF/DaZ-Qualifikation" in s.requirements


def test_details_pdf():
    from pypdf import PdfWriter
    import io
    w = PdfWriter(); w.add_blank_page(100, 100); buffer = io.BytesIO(); w.write(buffer)
    assert details.pdf_text(buffer.getvalue()) == ""


def test_after_ad():
    from hss_job_finder.cli import after_reading
    def make(title, areas, **kw):
        s = Job(source="x", title=title, url=title)
        s.areas = areas
        for k, v in kw.items():
            setattr(s, k, v)
        return s
    without_degree = make("Quereinsteiger Vertrieb", ["degree"], ad_read=True, requirements=["Führerschein"])
    with_degree = make("Trainee Marketing", ["degree"], ad_read=True, requirements=["Hochschulabschluss"])
    unread = make("Quereinstieg Kultur", ["degree"], ad_read=False)
    any_field = make("Referent", ["degree"], ad_read=True, any_degree=True)
    syntax = make("Postdoc Syntax", ["linguistics"], subfields=["syntax"])
    phonetics = make("PhD Phonetics", ["linguistics"], subfields=["phonetics"])
    daf_ling = make("Lektor DaF und Linguistik", ["daf", "linguistics"], subfields=[])
    title = [s.title for s in after_reading([without_degree, with_degree, unread, any_field, syntax, phonetics, daf_ling], {"syntax"})]
    assert title == ["Trainee Marketing", "Quereinstieg Kultur", "Referent", "Postdoc Syntax", "Lektor DaF und Linguistik"]
    assert len(after_reading([syntax, phonetics], set())) == 2


def test_employer_key():
    from hss_job_finder.duplicates import employer_key
    assert employer_key("Nord Anglia Education") == employer_key("Nord Anglia International School Dubai")
    assert employer_key("St. George’s, The British International School") == employer_key("St. George's, The British School")
    assert employer_key("Grone-Bildungszentren GmbH") != employer_key("Grone Schulen Niedersachsen")


def test_mark_bundle_not_new_if_part_known():
    s = Job(source="Tes", title="German Teacher", url="t1")
    s.others = [{"source": "Indeed UK", "url": "i1", "place": "", "key": Job(source="Indeed UK", title="German Teacher", url="i1").key}]
    state = {"seen": {s.others[0]["key"]: {"first": "2026-12-01", "last": "2026-12-01"}}}
    state_store.mark([s], state, "2026-12-13")
    assert s.new is False and s.first_seen == "2026-12-01"
    assert state["seen"][s.key]["first"] == "2026-12-01"


def test_run_order_stays_despite_parallel():
    import time as when
    from hss_job_finder.cli import _parallel
    steps = [("langsam", lambda: (when.sleep(0.1), ["a"])[1]), ("schnell", lambda: ["b"]),
                ("kaputt", lambda: 1 / 0), ("tupel", lambda: (["c"], ["Hinweis"]))]
    result = _parallel(steps, 4)
    assert result[0] == (["a"], "") and result[1] == (["b"], "") and result[2][0] is None and "division" in result[2][1]
    assert result[3] == ((["c"], ["Hinweis"]), "")


def test_fallback_from_last_run():
    from datetime import date
    from hss_job_finder.cli import remember_or_replace
    state = {}
    daad = [Job(source="DAAD", title="DAAD-Lektorat Germanistik, Universität Hanoi", url="https://daad/1",
                   place="Hanoi", country="Vietnam", trusted=True, preset_area="daf")]
    assert remember_or_replace(state, "DAAD", daad, False, today=date(2026, 12, 13)) == daad
    # Ausfall zwei Tage später: Stellen kommen aus dem Merkzettel zurück
    fallback = remember_or_replace(state, "DAAD", [], True, today=date(2026, 12, 15))
    assert [s.title for s in fallback] == [daad[0].title] and fallback[0].from_run == "2026-12-13"
    assert fallback[0].trusted and fallback[0].key == daad[0].key
    # zu alt: nichts mehr
    assert remember_or_replace(state, "DAAD", [], True, today=date(2026, 12, 21)) == []
    # leeres Ergebnis ohne Ausfall überschreibt nichts und ersetzt nichts
    assert remember_or_replace(state, "DAAD", [], False, today=date(2026, 12, 14)) == []
    assert state["last_results"]["DAAD"]["date"] == "2026-12-13"


def test_run_uses_fallback_and_marks(monkeypatch):
    from hss_job_finder.sources import daad as daad_module
    def broken(net, cfg):
        raise requests.HTTPError("www.daad.de sperrt Abrufe (HTTP 403)")
    monkeypatch.setattr(daad_module, "search", broken)
    state = {"last_results": {"DAAD": {"date": "2026-12-12", "jobs": [
        {"source": "DAAD", "title": "DAAD-Lektorat Deutsch als Fremdsprache, Universität Hanoi", "url": "https://daad/1",
         "employer": "", "place": "Hanoi", "country": "Vietnam", "date_text": "", "context": "", "trusted": True,
         "require_job_word": False, "preset_area": "daf", "ad_language": "", "salary": ""}]}}}
    cfg = {"areas": ["daf"], "ad_texts": {"enabled": False}, "fallback_days": 100000,
           "sources": {q: {"enabled": q == "daad"} for q in cli.SOURCES}}
    from hss_job_finder.net import Net
    postings, errors = cli.run(cfg, set(), state, Net())
    assert any("DAAD" in f and "403" in f for f in errors)
    hanoi = [s for s in postings if "Hanoi" in s.title]
    assert hanoi and "aus Lauf vom 12.12.2026" in hanoi[0].hints


def test_outdated_jobs_are_dropped():
    from datetime import date
    today = date(2026, 12, 13)
    jobs = [Job(source="Tes", title="a", url="1", deadline="2026-12-12"),
            Job(source="Tes", title="b", url="2", deadline="2026-12-13"),
            Job(source="Indeed", title="c", url="3", date_text="2026-09-01"),
            Job(source="Indeed", title="d", url="4", date_text="2026-11-20"),
            Job(source="DAAD", title="e", url="5", date_text="Beginn 2025-01-01"),
            Job(source="Arbeitsagentur", title="f", url="6", date_text="2026-03-24"),
            Job(source="Indeed", title="g", url="7", dead=True),
            # Über ein Jahr alt gilt bei allen Quellen als veraltet, auch bei der Arbeitsagentur (Entscheidung vom 16.12.2026)
            Job(source="Arbeitsagentur", title="h", url="8", date_text="2025-11-24")]
    state = {}
    kept = rules.drop_outdated(jobs, state, 60, today)
    assert [s.title for s in kept] == ["b", "d", "e", "f"]
    assert state["last_run"] == {"expired": 1, "too_old": 2, "dead": 1}


@pytest.mark.parametrize("title, url, old", [
    ("Casa Cultural Colombo Alemana: DaF Lehrer/-innen gesucht",
     "https://www.uni-giessen.de/de/fbz/fb05/germanistik/absprache/profdaz/dateien/aussschreibung-daf-lehrkraft-april-2023-1.pdf", True),
    ("DaF-Lehrkraft", "https://example.org/news/2025/11/daf-lehrkraft.html", True),
    ("Lehrkraft DaF ab März 2024", "https://example.org/stelle", True),
    ("DaF-Lehrkraft", "https://example.org/ausschreibung-15.04.2024.pdf", True),
    # Kein Datum: Nummern am Ende einer Adresse sind Kennungen, keine Jahre
    ("Lehkraft für Deutsch als Fremdsprache", "https://www.lehrer-weltweit.de/job/lehkraft-fuer-deutsch-als-fremdsprache-2004", False),
    ("Stellenausschreibung Lehrkraft DaF", "https://www.goethe.de/resources/files/pdf361/de_stellenausschreibung-lehrkraft_2027.pdf", False),
    ("DaF-Lehrkraft", "https://example.org/news/2026/03/daf-lehrkraft.html", False),
])
def test_ads_dated_more_than_a_year_ago_are_dropped(title, url, old):
    # Anzeigen ohne lesbares Datum, deren Titel oder Adresse einen Monat oder ein Datum nennt, das über ein Jahr
    # zurückliegt (Uni Gießen: PDF "april-2023", nicht lesbar), sind veraltet (Entscheidung vom 16.12.2026)
    from datetime import date
    state = {}
    kept = rules.drop_outdated([Job(source="Uni Gießen, DaZ in der Praxis", title=title, url=url)], state, 60, date(2026, 12, 16))
    assert (not kept) is old


def test_prune_forgets_long_unseen_jobs():
    from hss_job_finder import state as state_store
    state = {"seen": {"alt": {"first": "2026-01-01", "last": "2026-03-01"}, "neu": {"first": "2026-12-01", "last": "2026-12-13"}},
             "details": {"alt": {}, "neu": {}}}
    state_store.prune(state, "2026-12-13")
    assert list(state["seen"]) == ["neu"] and list(state["details"]) == ["neu"]


def test_bundle_employer_written_with_space():
    from hss_job_finder import duplicates
    a = Job(source="Indeed Mexico", title="Profesora de alemán para niños", url="1", employer="Efeltech Academy")
    b = Job(source="Indeed Mexico", title="Profesora de alemán para niños", url="2", employer="efel tech academy")
    assert len(duplicates.bundle([a, b])) == 1


def test_deleted_ad_is_marked_dead():
    import requests
    from hss_job_finder import details

    class Gone:
        blocked: set = set()

        def get(self, url, **kw):
            r = requests.Response(); r.status_code = 404; r.url = url
            raise requests.HTTPError("404", response=r)
    s = Job(source="Indeed", title="DaF-Lehrkraft", url="https://example.org/job/1")
    state = {}
    details.enrich([s], Gone(), state, threads=1)
    assert s.dead and state["details"][s.key]["dead"]


def test_fetch_budget_skips_rest(monkeypatch):
    import time as _t
    from hss_job_finder import details
    def slow(net, s):
        _t.sleep(0.3 if "slow" in s.url else 0)
        return "Text"
    monkeypatch.setattr(details, "fetch_text", slow)
    jobs = [Job(source="X", title=f"T{i}", url=f"https://a.de/{i}") for i in range(3)] + \
           [Job(source="X", title="S", url="https://b.de/slow")]
    res = details._fetch_parallel(None, jobs, threads=4, max_minutes=0.1 / 60)
    assert [res[id(j)] for j in jobs[:3]] == ["Text"] * 3
    assert res[id(jobs[3])] == details.SKIPPED
    assert details._fetch_parallel(None, jobs, threads=2, max_minutes=0) == {id(j): details.SKIPPED for j in jobs}


def test_skipped_new_ad_is_not_remembered(monkeypatch):
    from hss_job_finder import details
    monkeypatch.setattr(details, "_fetch_parallel",
                        lambda net, jobs, threads, max_minutes=10: {id(j): details.SKIPPED for j in jobs})
    s = Job(source="KULTweet", title="Volontariat Museum", url="https://museum.de/stelle")
    s.areas = ["humanities"]
    class N: blocked = set()
    state = {}
    hints = details.enrich([s], N(), state, max_new=5, threads=1, max_minutes=0)
    assert s.key not in state["details"] and s.hum_q is None
    assert any("Zeitlimit" in h for h in hints)


def test_old_ad_with_coming_date_stays():
    from datetime import date
    today = date(2026, 12, 13)
    def job(title):
        return Job(source="Indeed", title=title, url="https://x.de/" + title, date_text="2026-08-01")
    kept = rules.drop_outdated([job("DaF-Lehrkraft ab 01.02.2027"), job("DaF-Lehrkraft"), job("Kurs im März 2026")], {}, 60, today)
    assert [s.title for s in kept] == ["DaF-Lehrkraft ab 01.02.2027"]


def test_manual_list_expires(tmp_path):
    from datetime import date
    f = tmp_path / "g.yaml"
    f.write_text("source: Goethe-Institut (Länderseiten)\nchecked: '2026-12-13'\nkeep_days: 30\narea: daf\n"
                 "jobs:\n- {country: Frankreich, title: Lehrkraft für Deutsch als Fremdsprache am Goethe-Institut Paris, url: 'https://www.goethe.de/x.pdf'}\n",
                 encoding="utf-8")
    s, = cli.manual_jobs([str(f)], date(2026, 12, 20))
    assert s.country == "Frankreich" and s.preset_area == "daf" and "13.12.2026" in s.context
    assert cli.manual_jobs([str(f)], date(2027, 1, 13)) == []
    assert cli.manual_jobs([str(tmp_path / "fehlt.yaml")]) == []


def test_ads_are_read_daf_first_and_capped_per_site():
    from hss_job_finder import details
    asked = []
    class N:
        blocked = set()
        def get(self, url, **kw):
            asked.append(url)
            class R:
                headers = {"Content-Type": "text/html"}; encoding = "utf-8"; apparent_encoding = "utf-8"
                text = "<main>Abgeschlossenes geisteswissenschaftliches Studium. Bachelor.</main>"; content = b""
            return R()
    hum = [Job(source="KULTweet", title=f"Referent Kultur {i}", url=f"https://www.kultweet.de/h{i}") for i in range(6)]
    for j in hum: j.areas = ["humanities"]
    daf = Job(source="KULTweet", title="Lehrkraft DaF", url="https://www.kultweet.de/daf"); daf.areas = ["daf"]
    other = Job(source="Uni", title="Lehrkraft DaF", url="https://www.uni.example/x"); other.areas = ["daf"]
    details.enrich(hum + [daf, other], N(), {}, max_new=50, threads=1, max_per_host=3)
    kult = [u for u in asked if "kultweet" in u]
    assert kult[0].endswith("/daf") and len(kult) == 3 and "https://www.uni.example/x" in asked


def test_stale_stored_results_are_pruned():
    from datetime import date
    from hss_job_finder import cli
    state = {"last_results": {"StepStone": {"date": "2026-11-01", "jobs": []},
                              "Tes": {"date": "2026-12-14", "jobs": []}}}
    cli.remember_or_replace(state, "Tes", [Job(source="Tes", title="German Teacher", url="u")], False, today=date(2026, 12, 15))
    assert "StepStone" not in state["last_results"] and "Tes" in state["last_results"]


def test_fallback_keeps_contract_and_remote():
    # Bei einem Ausfall der Arbeitsagentur sollen Vertrag und Homeoffice aus ihren Feldern nicht verloren gehen
    from datetime import date
    state = {}
    job = Job(source="Arbeitsagentur", title="Redakteur (m/w/d)", url="https://ba/1", work=["unbefristet", "Homeoffice"],
              remote=True)
    cli.remember_or_replace(state, "Arbeitsagentur", [job], False, today=date(2026, 12, 13))
    fallback = cli.remember_or_replace(state, "Arbeitsagentur", [], True, today=date(2026, 12, 14))
    assert fallback[0].work == ["unbefristet", "Homeoffice"] and fallback[0].remote


class PageNet:
    """Liefert eine feste Anzeigenseite und zählt die Abrufe."""
    blocked = set()

    def __init__(self, fixture):
        self.fixture = fixture
        self.calls = 0

    def get(self, url, **kw):
        self.calls += 1
        r = requests.Response(); r.status_code = 200; r.url = url
        r.headers["Content-Type"] = "text/html; charset=utf-8"
        r._content = read_fixture(self.fixture).encode()
        return r


def test_ad_text_comes_from_job_posting_data():
    # jobs.ch hängt an jede Anzeige "Weitere relevante Jobsuchen ... Deutsch als Fremdsprache | DaF" an
    s = Job(source="jobs.ch, Germanistik", title="Lehrer/-in Deutsch und Französisch, 30-83%", url="https://www.jobs.ch/x/")
    text = details.fetch_text(PageNet("jobposting_jobsch.html"), s)
    assert "Ihr Profil" in text and "befristet bis 31.07.2028" in text
    assert "Weitere relevante Jobsuchen" not in text and "Gehaltsschätzung" not in text


def test_job_posting_gives_employer_country_and_contract():
    s = Job(source="jobs.ch, Germanistik", title="Lehrer/-in Deutsch und Französisch, 30-83%", url="https://www.jobs.ch/x/")
    details.enrich([s], PageNet("jobposting_jobsch.html"), {})
    assert (s.employer, s.place, s.country) == ("Kanton Solothurn", "Solothurn", "Schweiz")
    assert "befristet" in s.work
    assert s.salary == ""  # baseSalary ist bei jobs.ch nur die Gehaltsschätzung der Seite, nicht Teil der Anzeige


def test_job_posting_deadline_and_double_encoded_text_are_remembered():
    net, state = PageNet("jobposting_hochschuljob.html"), {}
    s = Job(source="hochschul-job.de, Geisteswissenschaften", title="Bibliothekar*in (B.A. oder Dipl.) | EG 9b",
            url="https://hochschul-job.de/job/x/")
    details.enrich([s], net, state)
    assert (s.employer, s.place, s.deadline) == ("Folkwang Universität der Künste", "Essen", "2027-01-11")
    text = details.fetch_text(PageNet("jobposting_hochschuljob.html"), Job(source=s.source, title=s.title, url=s.url))
    assert "nächstmöglichen Zeitpunkt" in text and "hsjob" not in text  # "&lt;div class=hsjob-…&gt;" ist entschlüsselt
    # zweiter Lauf aus dem Merkzettel: dieselben Angaben ohne neuen Abruf
    s2 = Job(source=s.source, title=s.title, url=s.url)
    details.enrich([s2], net, state)
    assert net.calls == 1 and (s2.employer, s2.place, s2.deadline) == ("Folkwang Universität der Künste", "Essen", "2027-01-11")


def test_job_posting_contractor_counts_as_fee_based():
    s = Job(source="Lingoda, Stellen", title="DaF Lehrkraft bei Lingoda und GIFED (m/w/d)", url="https://join.com/x")
    details.enrich([s], PageNet("jobposting_join.html"), {})
    assert "Honorar" in s.work and (s.place, s.country) == ("Tunis", "Tunesien")


def test_job_posting_telecommute_is_remote():
    # schema.org: jobLocationType TELECOMMUTE heißt vollständig ortsunabhängig
    facts = details.page_facts({"@type": "JobPosting", "title": "UX Writer (m/w/d)", "jobLocationType": "TELECOMMUTE",
                                "applicantLocationRequirements": {"@type": "Country", "name": "DE"}})
    assert facts["remote"] and facts["work"] == ["Homeoffice"]


def test_a_source_that_is_suddenly_empty_keeps_its_last_jobs():
    """Lehrer weltweit lieferte am 23.12.2026 in einem Lauf eine leere Liste ohne Fehler, zwölf Stellen fehlten auf der Seite."""
    from datetime import date, timedelta
    today = date.today()
    jobs = [Job(source="Lehrer weltweit", title=f"Lehrkraft DaF {i}", url=f"https://x/{i}") for i in range(6)]
    state = {}
    raw, errors = cli.collect([("Lehrer weltweit", lambda: list(jobs))], {}, state)
    assert len(raw) == 6 and errors == []
    raw, errors = cli.collect([("Lehrer weltweit", lambda: [])], {}, state)
    assert len(raw) == 6 and all(s.from_run == today.isoformat() for s in raw) and "leer" in errors[0]
    state["last_results"]["Lehrer weltweit"]["date"] = (today - timedelta(days=30)).isoformat()
    assert cli.collect([("Lehrer weltweit", lambda: [])], {}, state) == ([], [])  # nach einer Woche ist die Liste wirklich leer
    few = {}
    cli.collect([("Kleine Seite", lambda: jobs[:2])], {}, few)
    assert cli.collect([("Kleine Seite", lambda: [])], {}, few) == ([], [])  # bei wenigen Stellen ist das normal


def test_employer_name_has_no_character_codes():
    # Börsenblatt medien.jobs (12/2026): In den Daten der Seite steht der Name kodiert, "GmbH &amp; Co. KG"
    found = details.page_facts({"@type": "JobPosting", "title": "Lektor:in (m/w/d)",
                                "hiringOrganization": {"name": "Verlag C.H.BECK GmbH &amp; Co. KG"}})
    assert found["employer"] == "Verlag C.H.BECK GmbH & Co. KG"


def test_old_windows_characters_in_titles():
    # Titel vom 23.12.2026: Anführungszeichen und Striche aus einer alten Windows-Kodierung
    s = Job(source="x", title="Lehrkraft im Bereich \x84Deutsch als Fremdsprache\x93 \x96 Teilzeit", url="u")
    assert s.title == "Lehrkraft im Bereich „Deutsch als Fremdsprache“ – Teilzeit"
    assert Job(source="x", title="Deutschlehrer*in für die Schulstufen 7¿9", url="u").title == "Deutschlehrer*in für die Schulstufen 7–9"


def test_stored_employer_name_has_no_character_codes():
    # Früher gemerkte Namen gelten weiter, bis die Anzeige neu gelesen wird
    s = Job(source="x", title="Lektor:in (m/w/d)", url="https://example.org/1")
    facts.from_cache(s, {"read": True, "em": "Verlag C.H.BECK GmbH &amp; Co. KG"})
    assert s.employer == "Verlag C.H.BECK GmbH & Co. KG"


def test_job_posting_teaser_keeps_page_text():
    # Manche Seiten tragen in die Daten nur einen Anriss ein: dann zählt der Text der Seite
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Redakteur (m/w/d)", "description": "<p>Kurzer Anriss.</p>",
          "hiringOrganization": {"@type": "Organization", "name": "Verlag"}}
    page = (f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body><main>'
            + "<p>Ihre Aufgaben: Sie redigieren Texte und betreuen Autorinnen und Autoren.</p>" * 20 + "</main></body></html>")
    s = Job(source="x", title="Redakteur (m/w/d)", url="https://example.org/1")
    text = details.page_text(s, page)
    assert "Sie redigieren Texte" in text and s.from_page == {"employer": "Verlag"}


@pytest.mark.parametrize("valid, posted, deadline", [
    ("2027-01-11", "2026-12-14", "2027-01-11"),
    ("2026-01-01T00:00:00+01:00", "2026-12-01", ""),   # vor der Veröffentlichung: kein echtes Datum
    ("bald", "", ""),
])
def test_job_posting_deadline_must_be_a_real_date(valid, posted, deadline):
    assert details.page_facts({"@type": "JobPosting", "validThrough": valid, "datePosted": posted})["deadline"] == deadline


def test_old_work_facts_are_read_again_first():
    # Bis 16.12.2026 galt "selbstständig arbeiten" als Honorar und "bewerben Sie sich ausschließlich online" als
    # ortsunabhängig. Gemerkte Anzeigen mit Honorar oder ortsunabhängig werden deshalb sofort neu gelesen, die
    # mit Anstellung und Honorar zuerst. Neu gelesene tragen den Stand der Regeln und sind danach normal dran.
    from datetime import date
    from hss_job_finder import details
    today = date(2026, 12, 16)
    jobs = {name: Job(source="X", title=name, url=f"https://a.de/{name}") for name in
            ("normal", "honorar", "beides", "remote", "neu_gelesen", "alt")}
    store = {jobs["normal"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-15", "wk": ["unbefristet"]},
             jobs["honorar"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-15", "wk": ["Honorar"]},
             jobs["beides"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-15", "wk": ["Anstellung", "Honorar"]},
             jobs["remote"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-15", "wk": [], "rm": True},
             jobs["neu_gelesen"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-15", "wk": ["Honorar"],
                                       "wr": details.WORK_RULES},
             jobs["alt"].key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-01", "wk": []}}
    class N: blocked = set()
    picked, new = details._choose(list(jobs.values()), N(), store, today, max_new=10, max_per_host=10)
    assert [s.title for s in picked] == ["beides", "honorar", "remote", "alt"] and new == 0


def test_daily_run_does_not_read_ads_from_the_browser_list():
    # Stellen aus der Handliste (browser.yaml) hat das Browser-Skript schon gelesen. Der tägliche Lauf ruft sie nicht
    # selbst ab, auch nicht bei Seiten, die nur das Skript lesen darf (Glassdoor, service.bund.de).
    from datetime import date
    from hss_job_finder import details
    s = Job(source="Glassdoor, Germanistik", title="Lehrkraft DaF", url="https://www.glassdoor.de/job-listing/x.htm?jl=1",
            manual=True)
    class N: blocked = set()
    picked, new = details._choose([s], N(), {}, date(2026, 12, 16), max_new=10, max_per_host=10)
    assert picked == [] and new == 0


def test_forum_ads_with_fee_are_read_again():
    # Regelstand 3: Forumsanzeigen mit Honorar aus dem Seitenkopf werden noch einmal gelesen, andere nicht
    from datetime import date
    from hss_job_finder import details
    forum = Job(source="Forum Deutsch als Fremdsprache", title="Festanstellung DaF",
                url="https://www.deutsch-als-fremdsprache.de/austausch/forum/read.php?6,1")
    other = Job(source="X", title="Honorarlehrkraft", url="https://a.de/1")
    store = {forum.key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-16", "wk": ["Anstellung", "Honorar"], "wr": 2},
             other.key: {"v": details.CACHE_VERSION, "read": True, "on": 1, "sm": {}, "date": "2026-12-16", "wk": ["Honorar"], "wr": 2}}
    class N: blocked = set()
    picked, _ = details._choose([forum, other], N(), store, date(2026, 12, 16), max_new=10, max_per_host=10)
    assert picked == [forum]


def test_ads_with_both_contract_forms_are_read_again_after_rule_four():
    # Regelstand 4: Trägergröße ("über 2.500 Freiberufler*innen") und verneinte englische Angaben zählen nicht mehr.
    # Gelesene Anzeigen mit Anstellung und Honorar kommen deshalb noch einmal dran, andere nicht.
    from datetime import date
    from hss_job_finder import details
    both = Job(source="BA", title="Lehrkraft DaF", url="https://www.arbeitsagentur.de/jobsuche/jobdetail/1")
    fee = Job(source="BA", title="Honorarlehrkraft", url="https://www.arbeitsagentur.de/jobsuche/jobdetail/2")
    store = {both.key: {"v": details.CACHE_VERSION, "read": True, "sm": {}, "date": "2026-12-16", "wk": ["Anstellung", "Honorar"], "wr": 3},
             fee.key: {"v": details.CACHE_VERSION, "read": True, "sm": {}, "date": "2026-12-16", "wk": ["Honorar"], "wr": 3}}
    class N: blocked = set()
    picked, _ = details._choose([both, fee], N(), store, date(2026, 12, 16), max_new=10, max_per_host=10)
    assert picked == [both]


def test_long_job_posting_text_wins_over_page_with_similar_jobs():
    # baito (12/2026): Die Seite hängt "Ähnliche Jobs" an und ist so mehr als doppelt so lang wie die Anzeige.
    # Ein Text in den Daten ab 1000 Zeichen ist kein Anriss: er gilt, sonst landen fremde Titel ("Honorarkraft") im Text.
    ad = "<p>Unsere Schule sucht eine Lehrkraft für Deutsch in den Klassen 9 bis 13. Sie unterrichten in Teilzeit.</p>" * 12
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Deutschlehrer (m/w/d)", "description": ad,
          "hiringOrganization": {"@type": "Organization", "name": "Rudolf Steiner Schule Siegen"}}
    similar = "<li><a href='/de/job/x'>Honorarkraft (m/w/d) für Deutsch als Zweitsprache, remote</a></li>" * 40
    page = (f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body><main><article>'
            "<dl><dt>Standort</dt><dd>Siegen</dd><dt>Remote</dt><dd>Vor Ort</dd></dl>"
            f"{ad}<h2>Ähnliche Jobs an anderen Orten</h2><ul>{similar}</ul></article></main></body></html>")
    s = Job(source="baito, Deutsch als Fremdsprache", title="Deutschlehrer (m/w/d)", url="https://www.getbaito.com/de/job/1")
    text = details.page_text(s, page)
    assert "Klassen 9 bis 13" in text and "Honorarkraft" not in text and "Ähnliche Jobs" not in text


def test_baito_ads_are_read_again_after_rule_five():
    # Regelstand 5: baito-Anzeigen bekamen "Homeoffice" aus dem Feld "Remote: Vor Ort" und fremde Angaben aus
    # "Ähnliche Jobs". Sie werden noch einmal gelesen (das macht das Browser-Skript), andere Anzeigen nicht.
    from datetime import date
    from hss_job_finder import details
    baito = Job(source="baito, Deutsch als Fremdsprache", title="Deutschlehrer", url="https://www.getbaito.com/de/job/1")
    other = Job(source="BA", title="Lehrkraft DaF", url="https://www.arbeitsagentur.de/jobsuche/jobdetail/1")
    store = {baito.key: {"v": details.CACHE_VERSION, "read": True, "sm": {}, "date": "2026-12-16", "wk": ["Homeoffice"], "wr": 4},
             other.key: {"v": details.CACHE_VERSION, "read": True, "sm": {}, "date": "2026-12-16", "wk": ["Anstellung", "Honorar"], "wr": 4}}
    class N: blocked = set()
    picked, _ = details._choose([baito, other], N(), store, date(2026, 12, 16), max_new=10, max_per_host=10)
    assert picked == [baito]


def test_similar_jobs_sections_are_cut_from_page_text():
    # baito (12/2026): Abschnitte "Ähnliche Jobs" listen fremde Stellen ("Honorarkraft", "BAMF-Zulassung"). Ohne
    # langen Text in den Seitendaten zählt der Seitentext, dann ohne diese Abschnitte.
    page = ("<html><body><main><article><h1>Deutschlehrer (m/w/d)</h1><p>Wir suchen eine Lehrkraft für Deutsch in Teilzeit.</p>"
            "<section><h3>Ähnliche Jobs</h3><ul><li>Honorarkraft DaZ (m/w/d)</li><li>Fachsprachlehrer mit BAMF-Zulassung</li></ul>"
            "</section><div><h3>Ähnliche Jobs an anderen Orten</h3><a href='/x'>Honorarlehrkraft Integrationskurs</a></div>"
            "</article></main></body></html>")
    text = details.page_text(Job(source="Test", title="t", url="u"), page)
    assert "Lehrkraft für Deutsch in Teilzeit" in text and "Honorar" not in text and "BAMF" not in text
    # Steht die Überschrift direkt in der Anzeige, bleibt die Anzeige ganz
    flat = "<html><body><main><h2>Ihre Aufgaben</h2><p>Unterricht in Integrationskursen.</p><h2>Ähnliche Jobs</h2></main></body></html>"
    assert "Unterricht in Integrationskursen" in details.page_text(Job(source="Test", title="t", url="u"), flat)
    # Ebenso, wenn die Überschrift erst am Ende eines kleinen Kastens mit der Anzeige steht
    box = ("<html><body><main><div class='content'><h2>Stellenbeschreibung</h2><p>Lektorat Deutsch als Fremdsprache.</p>"
           "<h2>Weitere Stellenangebote</h2><ul><li>Hausmeister</li></ul></div></main></body></html>")
    assert "Lektorat Deutsch als Fremdsprache" in details.page_text(Job(source="Test", title="t", url="u"), box)


def test_french_internship_titles_count_as_internships():
    assert rules.INTERNSHIP_TITLE.search("Stage – Ingénieur pédagogique et Digital Learning (H/F)")
    assert rules.INTERNSHIP_TITLE.search("Stage docent Duits")
    assert not rules.INTERNSHIP_TITLE.search("Backstage Manager")


def test_old_cached_ad_language_is_not_trusted():
    """Die Spracherkennung vom 16.12.2026 hielt Spanisch oft für Niederländisch. Alte gemerkte Werte gelten nicht mehr."""
    from hss_job_finder import facts
    s = Job(source="Indeed Ecuador", title="Docente Virtual De Marketing Digital", url="u")
    facts.from_cache(s, {"v": 1, "read": True, "al": "nl"})
    assert s.ad_language == ""
    s.ad_language = "es"
    t = Job(source="Indeed Ecuador", title="Docente", url="u")
    facts.from_cache(t, facts.to_cache(s, "", True, 1, "2026-12-16"))
    assert t.ad_language == "es"


def test_review_file_lists_postings_with_text(tmp_path):
    """--review schreibt für eine Durchsicht jede Stelle mit Einordnung und Anzeigentext in eine Datei."""
    import gzip, json
    s = Job(source="Indeed", title="DaF-Lehrkraft", url="u", description="Wir suchen eine Lehrkraft. " * 300)
    s.areas = ["daf"]
    cli.write_review([s], tmp_path / "review.jsonl.gz")
    rows = [json.loads(line) for line in gzip.open(tmp_path / "review.jsonl.gz", "rt", encoding="utf-8")]
    assert rows[0]["title"] == "DaF-Lehrkraft" and rows[0]["areas"] == ["daf"] and len(rows[0]["text"]) <= 4000
    assert {"need", "requirements", "salary", "work", "start", "term_end", "deadline", "place", "country"} <= set(rows[0])


def test_unpaid_and_nationals_only_are_dropped():
    keep = Job(source="Indeed", title="Content Writer", url="a"); keep.requirements = ["Hochschulabschluss"]
    unpaid = Job(source="Indeed", title="Communications Officer", url="b"); unpaid.requirements = ["unbezahlt"]
    nationals = Job(source="Indeed", title="Marketing Manager", url="c"); nationals.requirements = ["nur Staatsangehörige"]
    rules_ = rules.exclusions({})
    dropped = [s.url for s in (keep, unpaid, nationals) if any(test(s) for _, test in rules_)]
    assert dropped == ["b", "c"]


def test_geo_field_searches_berlin_separately(monkeypatch):
    """Kulturgeographie (18.12.2026): eigene Suchen bei Arbeitsagentur und Indeed nur in Berlin und Umgebung.
    Die Suchen für Linguistik und DaF bleiben dabei genau wie vorher."""
    import yaml
    from hss_job_finder import cli
    from hss_job_finder.sources import arbeitsagentur, indeed
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    cfg["sources"]["indeed"]["enabled"] = True
    calls = {}
    monkeypatch.setattr(arbeitsagentur, "search", lambda net, c: calls.setdefault("aa", []).append(c) or
                        [Job(source="Arbeitsagentur", title="Stadtplaner*in", url=f"u{len(calls['aa'])}", place="Berlin")])
    monkeypatch.setattr(indeed, "search", lambda c: calls.setdefault("in", []).append(c) or ([], []))
    ling = ["daf", "linguistics"]
    before = {n for n, _ in cli.source_steps(cfg, {"arbeitsagentur", "indeed"}, {}, None, ling, False)}
    steps = dict(cli.source_steps(cfg, {"arbeitsagentur", "indeed"}, {}, None, ling + ["geo_urban", "geography"], False))
    assert set(steps) == before | {"Arbeitsagentur (Kulturgeographie)", "Indeed (Kulturgeographie)"}
    steps["Arbeitsagentur"]()
    plain = calls["aa"][-1]
    assert "Stadtplanung" not in plain["search_terms"] and "Deutsch als Fremdsprache" in plain["search_terms"]
    found = steps["Arbeitsagentur (Kulturgeographie)"]()
    geo = calls["aa"][-1]
    assert "Stadtplanung" in geo["search_terms"] and "Deutsch als Fremdsprache" not in geo["search_terms"]
    assert geo["locations"] == [{"where": "Berlin", "radius": 50}] and not geo.get("local_terms")
    assert all(s.field == "geo" for s in found)
    steps["Indeed (Kulturgeographie)"]()
    c = calls["in"][-1]
    assert c["location"] == "Berlin" and c["nationwide"] is False and c["remote"] is False and c["abroad"] is False
    assert "Stadtplanung" in c["search_terms"] and "urban planner" in c["search_terms"]


def test_geo_pages_mark_their_jobs(monkeypatch):
    from hss_job_finder.sources import pages
    html = '<html><body><main><ul><li><a href="/jobs/stadtplaner">Stadtplaner*in (m/w/d)</a></li></ul></main></body></html>'
    net = type("N", (), {"text": lambda self, url: html})()
    found = pages.watch(net, {"url": "https://example.org/jobs", "name": "Beispiel", "link_contains": "/jobs/",
                              "field": "geo", "place": "Berlin"}, {})
    assert found and all(s.field == "geo" and s.place == "Berlin" for s in found)


def test_old_entries_of_geo_and_marketing_jobs_are_read_again():
    """Ab 19.12.2026 werden das Fachurteil (Kulturgeographie) und das Design-/Wirtschaftsstudium (Marketing) gemerkt.
    Ältere Einträge dieser Stellen gelten als nicht ausreichend, andere bleiben gültig."""
    from hss_job_finder import details
    old = {"v": details.CACHE_VERSION, "read": True, "wr": details.WORK_RULES, "sm": {}, "on": 1}
    geo = Job(source="x", title="Stadtplaner*in", url="u"); geo.areas = ["geo_urban"]
    mk = Job(source="x", title="Content Creator", url="u"); mk.areas = ["marketing"]
    daf = Job(source="x", title="DaF-Lehrkraft", url="u"); daf.areas = ["daf"]
    assert not details._usable(geo, old) and not details._usable(mk, old)
    assert details._usable(daf, old)
    assert details._usable(geo, {**old, "gm": ""}) and details._usable(mk, {**old, "bd": 1})


def test_old_entries_with_a_required_foreign_language_are_read_again():
    """Ab 19.12.2026 wird eine verlangte Muttersprache erkannt. Ältere Einträge mit einer Pflichtsprache außer
    Deutsch werden einmal neu gelesen."""
    from hss_job_finder import details
    old = {"v": details.CACHE_VERSION, "read": True, "wr": details.WORK_RULES, "sm": {}}
    s = Job(source="x", title="Copy Editor", url="u"); s.areas = ["media"]
    assert not details._usable(s, {**old, "s": ["Spanisch (Pflicht)"]})
    assert details._usable(s, {**old, "s": ["Deutsch (Pflicht)", "Englisch (von Vorteil)"]})
    assert details._usable(s, {**old, "s": ["Spanisch (Pflicht)"], "nl": 1})


def test_curated_list_loads():
    """manual_jobs.yaml: von Hand recherchierte Stellen erscheinen auf der Seite (Vorgabe vom 20.12.2026)."""
    from datetime import date
    from pathlib import Path
    import yaml
    from hss_job_finder import cli
    root = Path(__file__).resolve().parent.parent
    data = yaml.safe_load((root / "manual_jobs.yaml").read_text(encoding="utf-8"))
    checked = date.fromisoformat(str(data["checked"]))
    jobs = cli.manual_jobs([str(root / "manual_jobs.yaml")], checked)
    assert jobs and all(j.title and j.url.startswith("https://") and j.preset_area for j in jobs)
    assert "manual_jobs.yaml" in (root / "config.yaml").read_text(encoding="utf-8")


AD_TEXTS = {  # Warum die Stelle herausfällt: Titel und Anzeigentext
    "Promotion": ("Akademische Rätin / Akademischer Rat (m/w/d) Germanistische Linguistik", "Einstellungsvoraussetzung ist eine abgeschlossene Promotion in Germanistischer Linguistik."),
    "Lehramt": ("Lehrkraft (m/w/d) für Deutsch und Geschichte am Gymnasium", "Sie haben das Zweite Staatsexamen für das Lehramt an Gymnasien."),
    "Technikfach": ("Technischer Redakteur (m/w/d)", "Abgeschlossenes Studium im Maschinenbau oder in der Elektrotechnik."),
    "Wirtschaft": ("Marketing Manager (m/w/d)", "Abgeschlossenes Studium der Betriebswirtschaftslehre mit Schwerpunkt Marketing."),
    "Pflichtsprache": ("Redakteur (m/w/d) Kommunikation", "Verhandlungssichere Polnischkenntnisse in Wort und Schrift sind zwingend erforderlich."),
    "Muttersprache": ("Lokalisierung und Linguistik (m/w/d)", "Sie sind Muttersprachler (Türkisch) und haben ein Studium der Linguistik."),
    "Ehrenamt": ("Redakteur (m/w/d) für unser Magazin", "Diese Position ist unbezahlt. Es handelt sich um eine ehrenamtliche Tätigkeit ohne Vergütung."),
    "ohne Studium": ("Bibliotheksbeschäftigte (m/w/d) in der Abteilung Erwerbung", "Abgeschlossene Ausbildung als Fachangestellte für Medien- und Informationsdienste."),
    "gelöscht": ("Lektor (m/w/d) im Verlag", None),
    "bleibt": ("Lehrkraft (m/w/d) für Deutsch als Fremdsprache", "Abgeschlossenes Hochschulstudium und Erfahrung im Unterricht mit Erwachsenen."),
}


def test_ads_that_were_sorted_out_are_not_read_again_every_time():
    """Bis zum 28.12.2026 vergaß jeder Lauf alle Anzeigen, die nicht auf der Seite landeten, und las sie beim nächsten Mal wieder.
    Das waren Hunderte Abrufe je Lauf, und manche Seiten sperrten deshalb."""
    from hss_job_finder import state as state_store
    urls = {f"https://uni{n}.example/stelle/{n}": name for n, name in enumerate(AD_TEXTS)}
    listing = "".join(f'<li><a href="{url}">{AD_TEXTS[name][0]}</a></li>' for url, name in urls.items())
    cfg = yaml_config()
    asked = []

    class Net:
        blocked: set = set()

        def text(self, url, **kw):
            return f"<html><body><ul>{listing}</ul></body></html>"

        def get(self, url, **kw):
            asked.append(urls[url])
            r = requests.Response(); r.url, r.encoding = url, "utf-8"
            title, text = AD_TEXTS[urls[url]]
            r.status_code = 200 if text else 404
            r.headers["Content-Type"] = "text/html; charset=utf-8"
            r._content = f"<html><body><main><h1>{title}</h1><p>{text} Wir freuen uns auf Ihre Bewerbung. {'Weitere Angaben zur Stelle. ' * 20}</p></main></body></html>".encode()
            if not text:
                raise requests.HTTPError("HTTP 404", response=r)
            return r
    state = {}
    for _ in range(3):
        jobs, errors = cli.run(cfg, {"pages"}, state, Net())
        state_store.mark(jobs, state)
        state_store.prune(state)
        assert [j.title for j in jobs] == [AD_TEXTS["bleibt"][0]] and not errors
    assert sorted(asked) == sorted(AD_TEXTS)  # jede Anzeige genau einmal

    # Steht eine Anzeige nirgends mehr, verschwindet sie nach einem Monat auch aus dem Gedächtnis
    from datetime import date, timedelta
    later = date.today() + timedelta(days=state_store.KEEP_SORTED_OUT + 1)
    state_store.prune(state, later.isoformat())
    assert len(state["details"]) == 1


def yaml_config():
    return {"areas": ["daf", "linguistics", "humanities", "editorial", "marketing", "education", "techwriting"], "exclude_doctoral": True, "exclude_teaching_license": True,
            "native_languages": ["Deutsch"], "allowed_required_languages": ["Deutsch", "Englisch"], "max_age_days": 0,
            "sources": {"pages": {"enabled": True, "list": [{"name": "Test", "url": "https://liste.example/", "link_contains": "/stelle/"}]}}}
