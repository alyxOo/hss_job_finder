"""Lücken, die der erste Lauf mit den neuen Quellen gezeigt hat (23.12.2026)."""
import pytest
import requests

from hss_job_finder import filters as F, geo, net as net_module, rules
from hss_job_finder.model import Job
from hss_job_finder.sources import pages


# ---------- Links ohne eigenen Titel ----------
def test_title_beside_a_generic_link():
    # Literaturarchiv Marbach: Titel als Text neben "Link zur Stellenausschreibung"
    html = """<main><ul><li><p>Wiss. Volontär (m/w/d) (Kennziffer: 26-39)</p><a href="/stellen/aktuelle/volontaer-m/w/d/">Link zur Stellenausschreibung</a></li>
      <li><p>Leiter IT-Projekte (m/w/d)</p><a href="/stellen/aktuelle/leiter/">Link zur Stellenausschreibung</a></li></ul></main>"""
    found = pages.jobs_from_links(html, "https://www.dla-marbach.de/x", "DLA", "/aktuelle/")
    assert [s.title for s in found] == ["Wiss. Volontär (m/w/d) (Kennziffer: 26-39)", "Leiter IT-Projekte (m/w/d)"]


def test_title_in_a_row_with_two_links_and_slashes_in_the_address():
    # So steht es wirklich dort: zwei Adressen je Zeile, und "m/w/d" mit Schrägstrichen in der Adresse
    html = """<main><table><tr><td>Wiss. Mitarbeiter (m/w/d) Digitales Archiv (Kennziffer: 26-44)</td>
      <td><a href="/x/aktuelle/wiss-mitarbeiter-m/w/d-digitales-archiv-kennziffer-26-44/">Link zur Stellenausschreibung</a>
      <a href="/x/aktuelle/wiss-mitarbeiter-m/w/d-digitales-archiv-kennziffer-26-44/?print=1&no=2"></a><a href="/x/aktuelle/anfahrt/"></a></td></tr></table>
      <div><a href="/x/aktuelle/wiss-volontaer-m/w/d-kennziffer-26-39/">Link zur Stellenausschreibung</a><a href="/x/aktuelle/b/">Mehr lesen</a></div></main>"""
    found = pages.jobs_from_links(html, "https://www.dla-marbach.de/x", "DLA", "/aktuelle/")
    assert [s.title for s in found][:2] == ["Wiss. Mitarbeiter (m/w/d) Digitales Archiv (Kennziffer: 26-44)", "Wiss Volontär (m/w/d) Kennziffer 26 39"]


def test_section_headings_are_no_job_titles():
    # Literaturarchiv Marbach: jede Stelle ist ein <article> ohne Überschrift, darüber steht "Aktuelle Stellenausschreibungen"
    one = """<article><div><p>{t}</p></div><div><a href="/x/aktuelle/{n}/">Link zur Stellenausschreibung</a><a href="/x/aktuelle/{n}/anfahrt/"></a></div></article>"""
    titles = ["Wiss. Mitarbeiter (m/w/d) Digitales Archiv (Kennziffer: 26-44)", "Wiss. Volontär (m/w/d) (Kennziffer: 26-39)"]
    html = "<main><h2>Aktuelle Stellenausschreibungen</h2>" + "".join(one.format(t=t, n=n) for n, t in enumerate(titles)) + "</main>"
    found = pages.jobs_from_links(html, "https://www.dla-marbach.de/x", "DLA", "/aktuelle/")
    assert [s.title for s in found if "Link" not in s.title][:2] == titles
    # ohne Text daneben hilft die Adresse, die Überschrift der ganzen Seite nicht
    html = '<main><h2>Aktuelle Stellenausschreibungen</h2><div><a href="/x/aktuelle/wiss-volontaer-m/w/d-fuer-neue-medien/">Mehr lesen</a></div></main>'
    assert pages.jobs_from_links(html, "https://www.dla-marbach.de/x", "DLA", "/aktuelle/")[0].title == "Wiss Volontär (m/w/d) für Neue Medien"


def test_title_from_the_heading_before_the_link():
    # Überschrift und "Mehr lesen" stehen nicht im selben Kasten
    html = "<main>" + "".join(f'<h3>{t}</h3><div><p>Kurztext zur Stelle.</p></div><div><a href="/stellenangebote/stellenausschreibung-{n}">Mehr lesen</a></div>'
                              for n, t in enumerate(["Wissenschaftliche*n Koordinator*in (m/w/d)", "Arbeitsstellenleiter*in (m/w/d)"])) + "</main>"
    found = pages.jobs_from_links(html, "https://www.bbaw.de/stellenangebote", "BBAW", "/stellenangebote/stellenausschreibung")
    assert [s.title for s in found] == ["Wissenschaftliche*n Koordinator*in (m/w/d)", "Arbeitsstellenleiter*in (m/w/d)"]


def test_title_from_the_heading_above_read_more():
    # Berlin-Brandenburgische Akademie: Überschrift, Kurztext und "Mehr lesen", manchmal zwei Links auf dieselbe Anzeige
    html = """<main><div class="teaser"><h3>Wissenschaftliche*n Koordinator*in (m/w/d)</h3><p>Die Akademie sucht zum 1. März 2027 Verstärkung für das Vorhaben Wörterbuch der deutschen Gegenwartssprache.</p>
      <a href="/stellenangebote/stellenausschreibung-koordinator"><img src="x.jpg"></a><a href="/stellenangebote/stellenausschreibung-koordinator">Mehr lesen</a></div>
      <div class="teaser"><h3>Studentische*n Mitarbeiter*in</h3><a href="/stellenangebote/stellenausschreibung-studentische">Mehr lesen</a></div></main>"""
    found = pages.jobs_from_links(html, "https://www.bbaw.de/stellenangebote", "BBAW", "/stellenangebote/stellenausschreibung")
    assert [s.title for s in found] == ["Wissenschaftliche*n Koordinator*in (m/w/d)", "Studentische*n Mitarbeiter*in"]


def test_title_from_the_address_as_a_last_resort():
    html = '<main><div><a href="/stellenangebote/stellenausschreibung-wissenschaftliche-koordination-m-w-d-1">Mehr lesen</a><a href="/stellenangebote/stellenausschreibung-b">Mehr lesen</a></div></main>'
    found = pages.jobs_from_links(html, "https://www.bbaw.de/stellenangebote", "BBAW", "/stellenangebote/stellenausschreibung")
    assert found[0].title == "Wissenschaftliche Koordination (m/w/d)"


def test_personio_lists_name_the_place():
    # DeutschAkademie: acht Anzeigen mit demselben Titel, nur der Ort unterscheidet sie
    html = "".join(f'<a href="/job/{n}"><h4>Deutsch-Trainer:in (DaF/DaZ) auf Honorarbasis</h4><p>{ort} Teilzeit Freelancing</p></a>'
                   for n, ort in enumerate(["Berlin", "Remote", "Stuttgart", "Frankfurt am Main"]))
    found = pages.jobs_from_links(f"<main>{html}</main>", "https://deutschakademie-lehrerinnende.jobs.personio.de/", "DA", "/job/", area="daf")
    assert [s.place for s in found] == ["Berlin", "Remote", "Stuttgart", "Frankfurt am Main"]


def test_board_prefixes_are_no_part_of_the_title():
    feed = """<?xml version="1.0"?><rss><channel><item><title>Anstellung - Mitarbeiter*in Literatur und Wissenschaft</title><link>https://example.org/1</link></item>
      <item><title>Praktikum - Praktikum (m/w/d) Presse</title><link>https://example.org/2</link></item></channel></rss>"""
    assert [s.title for s in pages.jobs_from_feed(feed, "Kultur Management Network")] == ["Mitarbeiter*in Literatur und Wissenschaft", "Praktikum (m/w/d) Presse"]


# ---------- Abrufe ----------
def test_a_missing_page_ends_the_list_and_does_not_lose_it():
    # Stadt Stuttgart: ?page=15 gibt es nicht (404), die 14 Seiten davor gingen verloren
    class Net:
        def text(self, url, **kw):
            n = int(url.partition("page=")[2] or 0)
            if n > 2:
                error = requests.HTTPError("404"); error.response = requests.Response(); error.response.status_code = 404
                raise error
            return f'<main><a href="/{n}-stelle/de/job.html">Sachbearbeitung Nummer {n} (m/w/d)</a></main>'
    entry = {"name": "Stadt", "url": "https://s.de/index", "link_contains": "/de/job.html", "more_pages": 9}
    assert len(pages.watch(Net(), entry, {})) == 3


def test_a_server_error_on_a_later_page_still_counts_as_an_error():
    class Net:
        def text(self, url, **kw):
            if "page=" in url:
                error = requests.HTTPError("500"); error.response = requests.Response(); error.response.status_code = 500
                raise error
            return '<main><a href="/1-stelle/de/job.html">Sachbearbeitung (m/w/d)</a></main>'
    with pytest.raises(requests.HTTPError):
        pages.watch(Net(), {"name": "Stadt", "url": "https://s.de/index", "link_contains": "/de/job.html", "more_pages": 9}, {})


def test_an_unreachable_host_is_left_alone_after_two_failures(monkeypatch):
    # Berlin University Alliance: jede Anzeige wartete dreimal 20 Sekunden auf eine Verbindung, die nie kam
    n, calls = net_module.Net(pause=0), []

    def no_connection(url, **kw):
        calls.append(url)
        raise requests.ConnectTimeout("keine Verbindung")
    monkeypatch.setattr(n.session, "get", no_connection)
    monkeypatch.setattr(net_module.time, "sleep", lambda s: None)
    for i in range(5):
        with pytest.raises(requests.ConnectionError):
            n.get(f"https://jobs.example.org/{i}")
    assert len(calls) == 2 * n.attempts


def test_a_site_with_a_single_page_counts_as_unreachable_too(monkeypatch):
    # Kulturmanagement und Ecologic haben nur eine Listenseite. Ihr Ausfall fiel erst beim zweiten Abruf auf, den es nie gab,
    # und das Skript auf dem eigenen Rechner hat sie deshalb nicht übernommen (27.12.2026).
    n, answers = net_module.Net(pause=0), {}

    def fetch(url, **kw):
        host = url.split("/")[2]
        if answers.get(host) == "ok":
            r = requests.Response(); r.status_code = 200; r._content = b"ok"
            return r
        raise answers.get(host) or requests.ConnectTimeout("keine Verbindung")
    monkeypatch.setattr(n.session, "get", fetch)
    monkeypatch.setattr(net_module.time, "sleep", lambda s: None)
    answers["www.ecologic.eu"] = requests.ConnectionError("Connection reset by peer")
    for host in ("www.kulturmanagement.net", "www.ecologic.eu"):
        with pytest.raises(requests.ConnectionError):
            n.get(f"https://{host}/liste")
    assert n.silent == {"www.kulturmanagement.net", "www.ecologic.eu"}
    answers["www.ecologic.eu"] = "ok"  # ein späterer Abruf gelingt: die Seite ist doch erreichbar
    n.get("https://www.ecologic.eu/liste")
    assert n.silent == {"www.kulturmanagement.net"}


def test_a_slow_page_does_not_close_the_host(monkeypatch):
    n, calls = net_module.Net(pause=0), []

    def slow(url, **kw):
        calls.append(url)
        raise requests.ReadTimeout("langsam")
    monkeypatch.setattr(n.session, "get", slow)
    monkeypatch.setattr(net_module.time, "sleep", lambda s: None)
    for i in range(3):
        with pytest.raises(requests.RequestException):
            n.get(f"https://www.example.org/{i}")
    assert len(calls) == 3 * n.attempts


# ---------- Welche Stellen bleiben ----------
def test_entry_jobs_open_to_every_degree_stay():
    """Volontariat beim ifa: verlangt ein abgeschlossenes Hochschulstudium, nennt aber kein Fach. Solche Einstiegsstellen
    kann man mit jedem Abschluss bekommen, sie fielen trotzdem weg."""
    def job(title, kind, q=""):
        s = Job(source="X", title=title, url=f"https://example.org/{title}{kind}")
        s.areas, s.hum_q, s.degree_fit = ["humanities"], q, {"ling": [kind, "Abgeschlossenes Hochschulstudium"]}
        return s
    kept = rules.after_reading([job("Volontär:in (m/w/d) in Vollzeit", "any"), job("Trainee Kulturmanagement", "soft"),
                                job("Referent Kultur", "any"), job("Volontariat Museum", "other"), job("Volontariat Archiv", ""),
                                job("Referentin Kommunikation", "near")], set())
    assert [s.title for s in kept] == ["Volontär:in (m/w/d) in Vollzeit", "Trainee Kulturmanagement", "Referentin Kommunikation"]


@pytest.mark.parametrize("title", [
    "Fachbereichsleitung Sprachen (m/w/d)", "Fachbereichsleitung Deutsch und Integration (m/w/d)", "Programmbereichsleitung Deutsch als Fremdsprache (vhs)",
    "Pädagogische Fachbereichsleitung Englisch, Kulturelle Bildung und jungeVHS", "Sachbearbeiter Prüfungsverarbeitung (m/w/d)",
    "Mitarbeiter Prüfungszentrum telc (m/w/d)", "Kursbüroleitung (m/w/d)", "Mitarbeit im Kursbüro (m/w/d)",
])
def test_language_school_organisation(title):
    assert {"education", "daf"} & set(F.areas_of(Job(source="x", title=title, url="u", country="Deutschland")))


@pytest.mark.parametrize("title", ["Fachbereichsleitung Tiefbau (m/w/d)", "Fachbereichsleitung Pflege", "Leitung Prüfungszentrum Fahrzeugtechnik",
                                   "Fachbereichsleitung Programmiersprachen", "Leitung Kursbetrieb Schwimmbad"])
def test_other_organisation_stays_out(title):
    assert not {"education", "daf"} & set(F.areas_of(Job(source="x", title=title, url="u", country="Deutschland")))


# ---------- Mehrere Orte ----------
def test_every_place_of_a_bundled_job_gets_coordinates():
    i = geo.Index()
    i.cities = {("DE", "stuttgart"): (48.78, 9.18, 600000, 1), ("DE", "frankfurt"): (50.11, 8.68, 700000, 2)}
    s = Job(source="DA", title="Deutsch-Trainer:in", url="https://example.org/1", place="Frankfurt", country="Deutschland")
    s.others = [{"source": "DA", "url": "https://example.org/2", "place": "Stuttgart"}, {"source": "DA", "url": "https://example.org/3", "place": "Deutschland"}]
    i.annotate([s])
    assert s.geo == (50.11, 8.68) and s.others[0]["geo"] == [48.78, 9.18] and not s.others[1].get("geo")


def test_button_labels_are_no_part_of_the_title(tmp_path):
    # Berliner Karriereportal: title="Öffnen der Stellenanzeige für Programmsteuerung Städtebauförderung"
    html = '<main><a href="/stelle-j1.html" title="Öffnen der Stellenanzeige für Programmsteuerung Städtebauförderung">Programmsteuerung</a></main>'
    assert pages.jobs_from_links(html, "https://k.de/x", "Berlin", "-j")[0].title == "Programmsteuerung Städtebauförderung"
    import datetime
    from hss_job_finder.cli import manual_jobs
    f = tmp_path / "browser.yaml"  # Einträge eines älteren Laufs
    f.write_text("checked: '2026-12-23'\nkeep_days: 90\njobs:\n- {title: Öffnen der Stellenanzeige für Programmsteuerung, url: 'https://example.org/1'}\n", encoding="utf-8")
    assert manual_jobs([str(f)], today=datetime.date(2026, 12, 23))[0].title == "Programmsteuerung"


def test_details_of_two_lists_for_one_address_are_joined(tmp_path):
    import datetime
    from hss_job_finder import cli
    a, b = tmp_path / "a.yaml", tmp_path / "b.yaml"
    a.write_text("checked: '2026-12-23'\nkeep_days: 90\njobs:\n- {title: DAAD, url: 'https://example.org/d', details: {deadline: '2026-11-24'}}\n", encoding="utf-8")
    b.write_text("checked: '2026-12-23'\nkeep_days: 90\njobs:\n- {title: Seite geändert, url: 'https://example.org/d', details: {hints: [Seite geändert]}}\n", encoding="utf-8")
    jobs = cli.manual_jobs([str(a), str(b)], today=datetime.date(2026, 12, 23))
    cli.apply_manual_details(jobs)
    assert [j.deadline for j in jobs] == ["2026-11-24"] * 2
    cli.MANUAL_DETAILS.pop("https://example.org/d")


@pytest.mark.parametrize("title, wanted", [
    ("Fachliche:r Mitarbeiter:in für digitales Deutschlernen und Moodle (m/w/d)", True),   # Österreich Institut
    ("Altenpflegehelfer/-in (m/w/d) mit Deutschförderung für Migrantinnen / Migranten", False),  # Ausbildung in der Pflege
    ("Pflegefachkraft (m/w/d) mit Deutschkurs", False),
    ("Dozent (m/w/d) Deutschförderung für Pflegekräfte", True), ("Lehrkraft Deutsch für Pflegehelfer (m/w/d)", True),
])
def test_german_courses_for_nurses_need_teachers_not_nurses(title, wanted):
    assert ("daf" in F.areas_of(Job(source="x", title=title, url="u", country="Deutschland"))) == wanted


def test_a_deadline_from_the_source_survives(monkeypatch):
    """Gesines Jobtipps nennt die Frist im Titel, die Anzeige selbst oft nicht."""
    from hss_job_finder import facts
    s = Job(source="Gesines Jobtipps", title="Projektmitarbeit", url="https://example.org/1", deadline="2027-01-10")
    facts.from_text(s, "Wir suchen eine Projektmitarbeit. Abgeschlossenes Studium der Geographie.", True)
    assert s.deadline == "2027-01-10"
    entry = facts.to_cache(s, "Wir suchen eine Projektmitarbeit.", True, 6, "2026-12-23")
    again = Job(source="Gesines Jobtipps", title="Projektmitarbeit", url="https://example.org/1", deadline="2027-01-10")
    facts.from_cache(again, entry)
    assert again.deadline == "2027-01-10"


def test_older_facts_count_until_the_ad_is_read_again(monkeypatch):
    """Kommt eine neue Angabe dazu (Studium, 23.12.2026), werden Anzeigen neu gelesen, höchstens 200 je Seite und Lauf.
    142 Stellen der Technischen Redaktion verschwanden so lange, bis sie an der Reihe waren."""
    from hss_job_finder import details
    from datetime import date
    s = Job(source="Arbeitsagentur", title="Technischer Redakteur (m/w/d)", url="https://www.arbeitsagentur.de/jobsuche/jobdetail/1", country="Deutschland")
    s.areas = ["techwriting"]
    old = {"v": details.CACHE_VERSION, "read": True, "date": date.today().isoformat(), "a": ["Hochschulabschluss"], "s": [], "g": "", "wr": details.WORK_RULES,
           "bd": 1, "nl": 1, "tl": 1, "hq": ""}
    monkeypatch.setattr(details, "_fetch_parallel", lambda net, postings, threads, minutes: {})
    state = {"details": {s.key: dict(old)}}
    details.enrich([s], net_module.Net(pause=0), state, max_new=0)
    assert s.ad_read and s.requirements == ["Hochschulabschluss"]
    assert "sm" not in state["details"][s.key]  # bleibt vorgemerkt, um neu gelesen zu werden


def test_place_and_employer_of_a_source_fill_the_gaps():
    """23.12.2026: Bei telc, vhs stuttgart und Klett Sprachen fehlte der Ort. "Stuttgart zuerst" fand die Stellen nicht."""
    cfg = {"employer": "telc", "place": "Bad Homburg", "place_unless": "Marokko"}
    here = Job(source="telc", title="Redakteur Testentwicklung (m/w/d)", url="u1")
    abroad = Job(source="telc", title="Koordinator Sprachprüfungen Marokko (m/w/d)", url="u2")
    own = Job(source="telc", title="Prüfer (m/w/d)", url="u3", place="Berlin", employer="telc gGmbH")
    for s in (here, abroad, own):
        pages.fill_from_source(s, cfg)
    assert (here.employer, here.place, here.country) == ("telc", "Bad Homburg", "")
    assert (abroad.place, abroad.country) == ("", "Marokko")  # diese Stelle ist in Casablanca
    assert own.place == "Berlin" and own.employer == "telc"
    poland = Job(source="Stiftung in Berlin", title="Referent*in Polen (m/w/d)", url="u4")
    pages.fill_from_source(poland, {"place": "Berlin"})
    assert poland.place == "Berlin"  # ein Land im Titel heißt sonst nicht, dass die Stelle dort ist


def test_hand_kept_entries_use_the_settings_of_their_source():
    from hss_job_finder import cli
    s = Job(source="Klett Sprachen (Stuttgart), Stellen", title="Projektmanager (m/w/d) Fremdsprachen Lehrwerke", url="u5", manual=True)
    cfg = {"sources": {"pages": {"list": [{"name": "Klett Sprachen (Stuttgart), Stellen", "employer": "Ernst Klett Sprachen", "place": "Stuttgart"}]}}}
    cli.fill_manual_gaps([s], cfg)
    assert (s.employer, s.place) == ("Ernst Klett Sprachen", "Stuttgart")


@pytest.mark.parametrize("title, place", [
    ("CAU Kiel: DaF-Lehrkräfte (m/w/d) zur Unterstützung unseres Teams von Lehrbeauftragten", "Kiel"),
    ("DaF-Lehrauftrag an der LMU München", "München"),
    ("Lehrkraft (m/w/d) für das Fach Deutsch", ""),
])
def test_university_with_its_initials_names_the_town(title, place):
    from hss_job_finder import places
    s = Job(source="Forum Deutsch als Fremdsprache", title=title, url="u")
    places.complete(s)
    assert s.place == place


def test_check_pages_shows_what_a_source_offers():
    from hss_job_finder import check_pages
    html = """<title>Karriere</title><link rel="alternate" type="application/rss+xml" href="/jobs.rss">
      <nav><h2>Menü</h2></nav><h1>Offene Stellen</h1><h3>Volontariat Lektorat</h3>
      <iframe src="https://jobs.example.org/embed"></iframe><a href="/impressum">Impressum</a><a href="#stellen">Zu den Stellen</a>
      <a href="/karriere/lektorin#x">Lektor:in (m/w/d)</a><a href="/karriere/lektorin">Lektor:in (m/w/d)</a>
      <a href="/files/flyer.pdf">hier</a><script type="application/ld+json">{"@type": "JobPosting"}</script>"""
    lines = check_pages.describe(html, "https://example.org/karriere")
    assert lines == ["Titel: Karriere", "5 Links, 2 davon zu Stellen", "Überschriften: Offene Stellen / Volontariat Lektorat",
                     "h1 steht in: body", "eingebettet: https://jobs.example.org/embed", "Feed: https://example.org/jobs.rss",
                     "1 Anzeigen als JobPosting-Daten im Quelltext", "- Lektor:in (m/w/d) | https://example.org/karriere/lektorin",
                     "- hier | https://example.org/files/flyer.pdf", "im Text: Impressum | https://example.org/impressum",
                     "Text, wie ihn das Tool liest, 101 Zeichen: Offene Stellen Volontariat Lektorat Impressum Zu den Stellen Lektor:in (m/w/d) Lektor:in (m/w/d) hier"]


def test_check_pages_reads_entries_of_the_config_like_a_run():
    from hss_job_finder import check_pages

    class Offline:
        def text(self, url, **kw):
            if "kaputt" in url:
                raise requests.HTTPError("404")
            return """<ul><li><a href="/job/1">Lektorin Linguistik (m/w/d)</a> <span>Berlin</span></li>
                      <li><a href="/job/2">Koch (m/w/d)</a></li></ul>"""

        def get(self, url, **kw):
            r = requests.Response()
            r.status_code, r._content, r.headers["Content-Type"] = 200, b"<p>Studium der Linguistik</p>", "text/html"
            return r

    entries = [{"name": "Verlag A", "url": "https://a.example/jobs", "link_contains": "/job/", "place": "Berlin"},
               {"name": "Verlag B", "url": "https://kaputt.example/jobs", "link_contains": "/job/"},
               {"name": "Verlag C", "url": "https://c.example/jobs", "link_contains": "/job/", "browser_only": True},
               {"name": "Museum", "url": "https://m.example/jobs", "link_contains": "/job/"}]
    cfg = {"areas": ["linguistics"], "sources": {"pages": {"list": entries}}}
    lines = list(check_pages.try_sources("verlag a; Verlag B;verlag c", Offline(), cfg))
    assert lines[0] == "== Verlag A" and lines[1] == "2 Stellen, 1 davon passen"
    assert lines[2] == "+ Lektorin Linguistik (m/w/d) | Berlin | linguistics | https://a.example/job/1"
    assert lines[3] == "  Kurztext: Berlin"
    assert lines[4] == "- Koch (m/w/d) | Berlin |  | https://a.example/job/2"
    assert lines[5] == "Anzeige gelesen, 22 Zeichen: Studium der Linguistik (https://a.example/job/1)"
    assert lines[6] == "  daraus: Frist keine, verlangt nichts, Studium own (Lektorin Linguistik (m/w/d) Studium der Linguistik)"
    assert lines[7:] == ["== Verlag B", "nicht abrufbar: HTTPError: 404", "== Verlag C", "liest nur das lokale Skript"]


def test_check_pages_shows_the_source_around_a_word():
    """Für den Aufbau einer Liste reicht der sichtbare Text nicht: --around zeigt den Quelltext rund um die ersten Treffer."""
    from hss_job_finder import check_pages
    html = "<p>" + "x" * 5000 + '</p>\n<table>\n  <tr><td id="a">4711</td></tr></table>' + "y" * 5000
    lines = check_pages.source_around(html, r"4711|gibtesnicht")
    assert len(lines) == 1 and lines[0].startswith("Quelltext bei 4711: ") and '<table> <tr><td id="a">4711</td></tr></table>' in lines[0]
    assert len(lines[0]) < 2500 and check_pages.source_around(html, "") == []


def test_check_pages_can_look_like_the_local_script(monkeypatch, capsys, tmp_path):
    """--browser liest wie das Skript auf dem eigenen Rechner, auch Einträge mit browser_only. So lässt sich ein solcher Eintrag
    prüfen, bevor er auf dem eigenen Rechner läuft. Einträge mit ignore_robots bleiben dem eigenen Rechner vorbehalten."""
    from hss_job_finder import browser, check_pages
    seen = {}

    class Fake:
        def __init__(self, hosts=(), **kw):
            seen.update(hosts=hosts, headless=kw.get("headless"))
        def text(self, url, **kw):
            return "User-agent: *" if url.endswith("robots.txt") else "<a href='/job/1'>Lektorin Linguistik (m/w/d)</a>"
        def get(self, url, **kw):
            return browser.Page(url, 200, {"content-type": "text/html"}, self.text(url).encode(), self.text(url))
        def close(self):
            seen["closed"] = True
    cfg = tmp_path / "config.yaml"
    cfg.write_text("""areas: [linguistics]
sources:
  pages:
    list:
      - {name: Verlag C, url: "https://www.c.example/jobs", link_contains: /job/, browser_only: true}
      - {name: Verlag D, url: "https://d.example/jobs", link_contains: /job/, browser_only: true, ignore_robots: true}
""", encoding="utf-8")
    monkeypatch.setattr(browser, "BrowserNet", Fake)
    assert check_pages.main(["--config", str(cfg), "--browser", "--sources", "Verlag", "https://neu.example/liste"]) == 0
    printed = capsys.readouterr().out
    assert set(seen["hosts"]) == {"c.example", "d.example", "neu.example"} and seen["headless"] and seen["closed"]
    assert "+ Lektorin Linguistik (m/w/d) |  | linguistics | https://www.c.example/job/1" in printed
    assert "== Verlag D\n   liest nur das lokale Skript, weil die robots.txt es verbietet" in printed
    assert "== https://neu.example/liste\n   HTTP 200" in printed


def _answer(body: bytes, kind="text/html"):
    r = requests.Response()
    r.status_code, r._content, r.headers["Content-Type"] = 200, body, kind
    return r


def test_a_packed_sitemap_is_unpacked(monkeypatch):
    """Stellenportale von b-ite nennen in der robots.txt eine sitemap.xml.gz (PH Ludwigsburg, Universität Hohenheim)."""
    import gzip
    from hss_job_finder.net import Net
    net = Net(pause=0)
    monkeypatch.setattr(net, "get", lambda url, **kw: _answer(gzip.compress("<loc>https://x.example/ä</loc>".encode()), "application/octet-stream"))
    assert net.text("https://x.example/sitemap.xml.gz") == "<loc>https://x.example/ä</loc>"
    monkeypatch.setattr(net, "get", lambda url, **kw: _answer("<p>Übersetzen</p>".encode()))
    assert net.text("https://x.example/") == "<p>Übersetzen</p>"


def test_sitemap_without_titles_takes_them_from_the_ads():
    """b-ite: Die Adressen der Anzeigen sind Prüfsummen. Der Titel kommt aus der Anzeige, je Anzeige ein Abruf, danach aus dem
    Merkzettel. Abgelaufene Anzeigen antworten mit HTTP 410."""
    asked = []
    ads = {"a1": '<script type="application/ld+json">{"@type": "JobPosting", "title": "Lehrkraft Deutsch als Fremdsprache (m/w/d)"}</script><h1>PH</h1>',
           "b2": "<title>PH</title><h1>Akademische:r Mitarbeiter:in\n (m/w/d) Deutsche Sprache</h1>", "c3": None}

    class Site:
        def text(self, url, **kw):
            asked.append(url)
            if url.endswith(".xml.gz"):
                return "<urlset>" + "".join(f"<url><loc>https://stellen.x.example/jobposting/{k}</loc><lastmod>2026-12-0{i + 1}</lastmod></url>"
                                            for i, k in enumerate(ads)) + "<url><loc>https://stellen.x.example/</loc></url></urlset>"
            if ads[url[-2:]] is None:
                raise requests.HTTPError("410")
            return ads[url[-2:]]
    entry = {"name": "PH X", "url": "https://stellen.x.example/sitemap.xml.gz", "sitemap": True, "titles_from_ads": True,
             "link_contains": "/jobposting/", "area": "humanities", "country": "Deutschland", "place": "Ludwigsburg", "employer": "PH X"}
    state = {}
    found = pages.watch(Site(), entry, state)
    assert [(s.title, s.url[-2:], s.place, s.employer, s.preset_area, s.date_text) for s in found] == [
        ("Lehrkraft Deutsch als Fremdsprache (m/w/d)", "a1", "Ludwigsburg", "PH X", "humanities", "2026-12-01"),
        ("Akademische:r Mitarbeiter:in (m/w/d) Deutsche Sprache", "b2", "Ludwigsburg", "PH X", "humanities", "2026-12-02")]
    assert len(asked) == 4
    asked.clear()
    del ads["a1"]
    assert [s.url[-2:] for s in pages.watch(Site(), entry, state)] == ["b2"]
    assert len(asked) == 2 and asked[1].endswith("c3")  # nur die Liste und die Anzeige ohne Titel
    assert list(state["ad_titles"]["PH X"]) == ["https://stellen.x.example/jobposting/b2"]  # die vergebene Stelle ist vergessen


def test_sitemap_ads_are_read_in_portions():
    class Site:
        def text(self, url, **kw):
            if url.endswith(".gz"):
                return "".join(f"<url><loc>https://x.example/jobposting/{i}</loc></url>" for i in range(100))
            return f"<h1>Stelle Nummer {url.rsplit('/', 1)[1]}</h1>"
    entry = {"name": "Uni X", "url": "https://x.example/sitemap.xml.gz", "sitemap": True, "titles_from_ads": True, "link_contains": "/jobposting/"}
    state = {}
    assert [len(pages.watch(Site(), entry, state)) for _ in range(3)] == [40, 80, 100]


def test_a_blocked_portal_is_not_asked_for_every_ad():
    from hss_job_finder.net import Blocked
    asked = []

    class Site:
        def text(self, url, **kw):
            asked.append(url)
            if url.endswith(".gz"):
                return "".join(f"<url><loc>https://x.example/jobposting/{i}</loc></url>" for i in range(9))
            raise Blocked("403")
    entry = {"name": "Uni X", "url": "https://x.example/sitemap.xml.gz", "sitemap": True, "titles_from_ads": True, "link_contains": "/jobposting/"}
    with pytest.raises(Blocked):
        pages.watch(Site(), entry, {})
    assert len(asked) == 2


INTERAMT = """<h1>Trefferliste</h1><table><thead><tr><th data-field="StellenangebotId">ID</th></tr></thead><tbody>
  <tr class="ia-e-table__row"><td data-field="StellenangebotId" data-label="ID"><a rel="edit" href="./trefferliste?0-1.-editLink&amp;partner=339">
    <span>1525896</span> <span class="ia-sr-only">Stellenausschreibung öffnen</span></a></td>
    <td data-field="Behoerde" data-label="Behörde/Abteilung"> Zentrale Stelle für Informationstechnik im Sicherheitsbereich </td>
    <td data-field="Stellenbezeichnung" data-label="Bezeichnung"> eine Computerlinguistin/einen Computerlinguisten (w/m/d) </td>
    <td data-field="BesoldungGruppeDisplayString" data-label="Besoldung"> A13h </td>
    <td data-field="TarifEbeneDisplayString" data-label="Entgelt"> TVöD-Bund E 13 </td>
    <td data-field="PLZOrte" data-label="PLZ Ort"> 81677 München </td>
    <td class="ia-hidden" data-field="EntfernungString" data-label="Entfernung"> 0 km </td>
    <td data-field="Dienstort" data-label="Dienstort"> Hybrid </td>
    <td data-field="Von" data-label="Eingestellt"> 22.12.2026 </td><td data-field="Bewerbungsfrist" data-label="Frist"> 19.01.2027 </td></tr>
  <tr class="ia-e-table__row"><td data-field="StellenangebotId"><a href="./trefferliste?0-2.-editLink">1500001</a></td>
    <td data-field="Behoerde">Amt X</td><td data-field="Stellenbezeichnung">Sachbearbeitung (m/w/d)</td><td data-field="PLZOrte">10115 Berlin, 53113 Bonn</td></tr>
  </tbody></table>"""


def test_interamt_list_of_an_authority():
    """ZITiS (23.12.2026): Die eigene Seite antwortet GitHub nicht, die Stellen stehen bei interamt.de. Die Links dort gelten nur
    für die laufende Sitzung, die feste Adresse der Anzeige steckt in ihrer Nummer."""
    class Site:
        def text(self, url, **kw):
            return INTERAMT
    entry = {"name": "ZITiS (München), Stellen", "url": "https://interamt.de/koop/app/trefferliste?partner=339", "country": "Deutschland"}
    first, second = pages.watch(Site(), entry, {})
    assert (first.title, first.url) == ("Computerlinguistin/Computerlinguisten (w/m/d)", "https://interamt.de/koop/app/stelle?id=1525896")
    assert (first.employer, first.place, first.country) == ("Zentrale Stelle für Informationstechnik im Sicherheitsbereich", "München", "Deutschland")
    assert (first.date_text, first.context, first.deadline) == ("22.12.2026", "TVöD-Bund E 13", "2027-01-19")
    assert (second.title, second.place, second.employer, second.deadline) == ("Sachbearbeitung (m/w/d)", "Berlin, Bonn", "Amt X", "")
    named = pages.watch(Site(), {**entry, "employer": "ZITiS"}, {})
    assert named[0].employer == "ZITiS"


def test_check_pages_shows_what_would_be_on_the_page():
    """--final: der ganze Ablauf mit den gewählten Einträgen. Bei area: humanities entscheidet erst der Anzeigentext."""
    from hss_job_finder import check_pages
    texts = {"1": "Wir setzen ein abgeschlossenes geisteswissenschaftliches Studium voraus.", "2": "Abgeschlossene Ausbildung als Landwirtin oder Landwirt."}

    class Offline:
        blocked: set = set()

        def text(self, url, **kw):
            return """<ul><li><a href="/job/1">Referentin Kulturprogramm (m/w/d)</a></li><li><a href="/job/2">Mitarbeit auf dem Versuchsgut (m/w/d)</a></li></ul>"""

        def get(self, url, **kw):
            return _answer(f"<main><p>{texts[url[-1]] * 8}</p></main>".encode())
    cfg = {"areas": ["humanities"], "sources": {"pages": {"list": [
        {"name": "Uni A", "url": "https://a.example/jobs", "link_contains": "/job/", "area": "humanities", "country": "Deutschland"},
        {"name": "Andere", "url": "https://b.example/jobs", "link_contains": "/job/", "area": "humanities"}]}}}
    lines = list(check_pages.final_list("uni a", Offline(), cfg))
    assert lines[0] == "== Danach auf der Seite: 1"
    assert lines[1].startswith("Referentin Kulturprogramm (m/w/d) |") and lines[1].endswith("| https://a.example/job/1") and len(lines) == 2


def test_one_list_with_two_kinds_of_addresses():
    """Zoll (23.12.2026): ein Teil der Anzeigen liegt auf der eigenen Seite, der andere im Bewerbungsportal des ITZBund."""
    html = """<ul><li><a href="/SharedDocs/Stellenangebote/koch.html?nn=1">Koch (m/w/d)</a></li>
              <li><a href="https://portal.example/erec/?jobId=77">Sachbearbeitung Operative Analyse</a></li>
              <li><a href="/SharedDocs/Stellenangebote/koch.html?nn=2">Koch (m/w/d)</a></li></ul>"""

    class Offline:
        def text(self, url, **kw):
            return html

    entry = {"name": "Zoll", "url": "https://zoll.example/liste", "link_contains": ["/SharedDocs/Stellenangebote/", "erec/?jobId="]}
    found = pages.watch(Offline(), entry, {})
    assert [(s.title, s.url) for s in found] == [
        ("Koch (m/w/d)", "https://zoll.example/SharedDocs/Stellenangebote/koch.html"),
        ("Sachbearbeitung Operative Analyse", "https://portal.example/erec/?jobId=77")]


def test_news_label_before_the_title():
    """ZAS Berlin: "Aktuell 06.10.2026 Position in Research Area Syntax and Lexicon" steht als ganze Karte im Link."""
    html = """<a href="/aktuelles/details/news/new1-position">Aktuell 06.10.2026 Position in Research Area Syntax and Lexicon</a>"""
    job, = pages.jobs_from_links(html, "https://zas.example/", "ZAS", "/details/news/")
    assert (job.title, job.date_text) == ("Position in Research Area Syntax and Lexicon", "2026-10-06")


# Aus der Probe der neuen Quellen am 23.12.2026 (Workflow "Seiten prüfen")

@pytest.mark.parametrize("link_text", ["Details ansehen", "Job ansehen", "Stelle anzeigen", "View details"])
def test_link_that_only_opens_the_ad_takes_the_heading_beside_it(link_text):
    """Polizei Baden-Württemberg: Alle Stellen der anderen Präsidien hießen "Details ansehen", auch die der Auswerter."""
    html = f"""<div class="karte"><h3>Sachbearbeiter/in Operative Analyse</h3><p>PP Aalen</p>
               <a href="https://ppaalen.example/stellenangebote/sachbearbeiter-in-operative-analyse/">{link_text}</a></div>
               <div class="karte"><h3>Hausmeister/in (w/m/d)</h3>
               <a href="https://ppaalen.example/stellenangebote/hausmeister-in/">{link_text}</a></div>"""
    found = pages.jobs_from_links(html, "https://ppstuttgart.example/", "Polizei", "/stellenangebote/")
    assert [s.title for s in found] == ["Sachbearbeiter/in Operative Analyse", "Hausmeister/in (w/m/d)"]


def test_link_that_only_opens_the_ad_falls_back_to_the_address():
    html = """<a href="https://lka.example/stellenangebote/islamwissenschaftlerin-islamwissenschaftler-w-m-d/">Details ansehen</a>
              <a href="https://lka.example/stellenangebote/reinigungskraft-w-m-d/">Details ansehen</a>"""
    found = pages.jobs_from_links(html, "https://ppstuttgart.example/", "Polizei", "/stellenangebote/")
    assert found[0].title.startswith("Islamwissenschaftlerin Islamwissenschaftler")


def test_external_link_label_is_not_part_of_the_title():
    html = '<a href="https://portal.example/erec/?jobId=77"><span>Externer Link</span> Mitarbeit Zollzahlstelle</a>'
    assert pages.jobs_from_links(html, "https://zoll.example/", "Zoll", "erec/?jobId=")[0].title == "Mitarbeit Zollzahlstelle"


def test_place_on_the_cards_of_onlyfy():
    """De Gruyter Brill sucht in Berlin und in Leiden, der Ort steht nur auf der Karte."""
    html = """<a href="/de/job/abc"><h3>Associate Editor Linguistics</h3><span>Leiden | Teilzeit</span> <span>Details</span></a>
              <a href="/de/job/def"><h3>Marketing Manager DACH (f/m/d)</h3><span>Berlin | Vollzeit</span> <span>Details</span></a>"""
    found = pages.jobs_from_links(html, "https://verlag.onlyfy.jobs/de", "Verlag", "/de/job/")
    assert [(s.title, s.place) for s in found] == [("Associate Editor Linguistics", "Leiden"), ("Marketing Manager DACH (f/m/d)", "Berlin")]


def test_titles_from_addresses_write_the_language_with_a_capital():
    html = 'x "https://www.meesterbaan.nl/vacature/374605/docent-duits-1e-graads" y'
    job, = pages.jobs_from_addresses(html, "https://www.meesterbaan.nl/vacatures/duits/utrecht", "MeesterBaan", "/vacature/")
    assert job.title == "Docent Duits 1e graads"


def test_entry_can_name_the_subject_of_all_its_jobs():
    """ZAS Berlin: "PhD position in project THEVHY" nennt kein Fach, aber alle Stellen dort sind Sprachwissenschaft."""
    class Offline:
        def text(self, url, **kw):
            return '<a href="/Karriere_Stellen/a.pdf">Interns for project "Oral literacy of Greek-German children"</a>'

    entry = {"name": "ZAS", "url": "https://zas.example/karriere", "link_contains": "/Karriere_Stellen/", "area": "linguistics", "context": "Sprachwissenschaft"}
    job, = pages.watch(Offline(), entry, {})
    assert F.score(job, [], ["linguistics"]) and job.areas == ["linguistics"]


class OnePage:
    """Liefert feste Antworten je Adresse und merkt sich die Abrufe."""
    def __init__(self, answers):
        self.answers, self.requested = answers, []

    def get(self, url, **kw):
        self.requested.append(url)
        r = requests.Response()
        r.status_code, r.url = 200, url
        r._content, r.headers["Content-Type"] = self.answers[url]
        r.encoding = "utf-8"
        return r


def test_text_outside_an_empty_main_is_read(monkeypatch):
    """CeMAS: <main> ist nur ein leerer Rahmen, der Text steht daneben."""
    from hss_job_finder import details
    html = f"<body><main><div></div></main><div><h1>Researcher:in</h1><p>{'Studium der Sprachwissenschaft. ' * 12}</p></div><footer>Impressum</footer></body>"
    net = OnePage({"https://c.example/jobs/r": (html.encode(), "text/html")})
    text = details.fetch_text(net, Job(source="C", title="Researcher:in", url="https://c.example/jobs/r"))
    assert "Studium der Sprachwissenschaft" in text and "Impressum" not in text


def test_onlyfy_ads_are_read_from_their_print_page(monkeypatch):
    """Die Anzeigenseite von onlyfy lädt den Text erst per JavaScript, die verlinkte Druckansicht ist ein PDF ohne ".pdf"."""
    from hss_job_finder import details
    monkeypatch.setattr(details, "pdf_text", lambda data: "Degree in linguistics or a related field" if data == b"%PDF-1.4" else "")
    page = '<body><a href="https://v.onlyfy.jobs/candidate/job/print/abc?mode=print&amp;lang=de"></a></body>'
    net = OnePage({"https://v.onlyfy.jobs/de/job/abc": (page.encode(), "text/html"),
                   "https://v.onlyfy.jobs/candidate/job/print/abc?mode=print&lang=de": (b"%PDF-1.4", "application/octet-stream")})
    text = details.fetch_text(net, Job(source="V", title="Associate Editor", url="https://v.onlyfy.jobs/de/job/abc"))
    assert text == "Degree in linguistics or a related field"


def test_short_notice_reads_the_attached_pdf(monkeypatch):
    """ZAS Berlin: Die Meldung hat drei Sätze, Frist und Anforderungen stehen im PDF."""
    from hss_job_finder import details
    monkeypatch.setattr(details, "pdf_text", lambda data: "Deadline: 31 October 2026. PhD in linguistics required.")
    html = """<main><h1>Position in Research Area Syntax</h1><p>invites applications.</p><a href="/files/datenschutz.pdf">Datenschutz</a>
              <a href="/files/position_syntax.pdf">Full announcement</a></main>"""
    net = OnePage({"https://z.example/news/1": (html.encode(), "text/html"), "https://z.example/files/position_syntax.pdf": (b"%PDF", "application/pdf")})
    text = details.fetch_text(net, Job(source="Z", title="Position in Research Area Syntax", url="https://z.example/news/1"))
    assert "invites applications" in text and "31 October 2026" in text
    long = "<main><p>" + "Aufgaben und Anforderungen. " * 60 + '</p><a href="/files/flyer.pdf">Flyer</a></main>'
    net = OnePage({"https://z.example/news/2": (long.encode(), "text/html")})
    details.fetch_text(net, Job(source="Z", title="Stelle", url="https://z.example/news/2"))
    assert net.requested == ["https://z.example/news/2"]  # ausführliche Anzeigen brauchen den Anhang nicht


@pytest.mark.parametrize("title, employer", [
    ("Sachbearbeiter/in Operative Analyse", "Polizei Baden-Württemberg"),
    ("LKA - Sachbearbeitung Analyse (m/w/d) - Kriminalpolizeiliche Meldedienste Politisch motivierte Kriminalität - EG 6 TV-L gesucht", "Landeskriminalamt Niedersachsen"),
    ("(Junior) Researcher:in mit Schwerpunkt Nihilistic Violent Extremism (m/w/d)", "CeMAS"),
    ("Counter-Hate and Extremism Intern", "Institute for Strategic Dialogue"),
    ("Mitarbeiter:in Monitoring und Recherche (m/w/d)", "jugendschutz.net"),
    ("Associate Analyst (P-2)", "Internationaler Strafgerichtshof"),
    ("Transcriber (German)", "Internationaler Strafgerichtshof"),
])
def test_forensic_linguistics_finds_the_new_employers(title, employer):
    job = Job(source="Probe", title=title, employer=employer, url="u")
    assert F.score(job, [], ["forensic"]) and "forensic" in job.areas


@pytest.mark.parametrize("title, employer", [
    ("IT Support Administration", "HateAid"), ("Campaigning Fundraising", "HateAid"), ("Head of Legal & Policy", "HateAid"),
    ("Hausmeister/in (w/m/d)", "Polizei Baden-Württemberg"), ("Mitarbeiterin/Mitarbeiter (w/m/d) als Reinigungskraft", "Landeskriminalamt Baden-Württemberg"),
    ("Islamwissenschaftlerin Islamwissenschaftler (w/m/d)", "Landeskriminalamt Baden-Württemberg"),  # verlangt genau dieses Fach
    ("Mitarbeit Zollzahlstelle", "Zoll"), ("Sachbearbeitung im Bereich Data Science für die Financial Intelligence Unit (FIU)", "Zoll"),
    ("Senior Investigator", "Internationaler Strafgerichtshof"), ("Fire and Safety Officer (G-7)", "Internationaler Strafgerichtshof"),
    ("Project Manager Consultant Strong Cities Network", "Institute for Strategic Dialogue"),
    ("Kommunikationsmanager:in (m/w/d)", "CeMAS"),
])
def test_forensic_linguistics_leaves_other_jobs_of_these_employers_out(title, employer):
    assert not F.score(Job(source="Probe", title=title, employer=employer, url="u"), [], ["forensic"])


def test_broadcaster_that_names_itself_in_the_title():
    """SWR: "Der Südwestrundfunk sucht dich als Redakteur / Redakteurin (w/m/d) in Mainz"."""
    html = """<h2><a href="/karriere/stellenausschreibung-redakteur-100.html">Der Südwestrundfunk sucht dich als Redakteur / Redakteurin (w/m/d) in Mainz</a></h2>"""
    job, = pages.jobs_from_links(html, "https://swr.example/", "SWR", "/karriere/stellenausschreibung-")
    assert job.title == "Redakteur / Redakteurin (w/m/d) in Mainz"


def test_control_room_of_the_police_is_no_marketing():
    title = "Einsatzassistent/-in beim Führungs- und Lagezentrum / Kommunikationsbetriebsstelle (m/w/d)"
    assert not F.score(Job(source="Probe", title=title, employer="Polizei Baden-Württemberg", url="u"), [], list(F.AREAS))


# Aus dem ersten vollen Lauf mit den neuen Quellen (23.12.2026 abends)

def test_technical_link_name_is_not_the_title():
    """BAMF: Alle Links tragen title="Interamt_Link_Title", die Stelle steht im Linktext oder als Überschrift daneben."""
    html = """<ul><li><a title="Interamt_Link_Title" href="https://interamt.de/koop/app/stelle?id=1">Entscheiderin/Entscheider (m/w/d) im Asylverfahren</a></li>
              <li><h3>Sachbearbeitung Sprachmittlung (m/w/d)</h3><a title="Interamt_Link_Title" href="https://interamt.de/koop/app/stelle?id=2">Zur Stellenausschreibung</a></li></ul>"""
    found = pages.jobs_from_links(html, "https://www.bamf.de/x", "BAMF", "interamt.de/koop/app/stelle?")
    assert [s.title for s in found] == ["Entscheiderin/Entscheider (m/w/d) im Asylverfahren", "Sachbearbeitung Sprachmittlung (m/w/d)"]


def test_word_before_the_title_without_a_colon():
    html = '<a href="/SharedDocs/stellenangebote/a.html">Stellenangebot Auswerter/-in (m/w/d) für Extremismus</a>'
    assert pages.jobs_from_links(html, "https://v.example/", "BfV", "/stellenangebote/")[0].title == "Auswerter/-in (m/w/d) für Extremismus"
    html = '<a href="/SharedDocs/stellenangebote/b.html">Stellenangebot im Bereich Auswertung</a>'
    assert pages.jobs_from_links(html, "https://v.example/", "BfV", "/stellenangebote/")[0].title == "Stellenangebot im Bereich Auswertung"


def test_title_cut_after_a_hundred_characters_is_the_same_job():
    """Die Arbeitsagentur kürzt Titel mitten im Wort auf 100 Zeichen."""
    from hss_job_finder import duplicates
    full = "Regierungsbeschäftigte / Regierungsbeschäftigter (EG 11) für die Auswertung im Deliktsbereich Kinderpornografie (w/m/d)"
    a = Job(source="Arbeitsagentur", title=full[:100], employer="Polizeipräsidium Düsseldorf", place="Düsseldorf", url="a")
    b = Job(source="Indeed", title=full, employer="Polizeipräsidium Düsseldorf", place="Düsseldorf, NW, Germany", url="b")
    assert len(duplicates.bundle([a, b])) == 1
    c = Job(source="Arbeitsagentur", title="Mitarbeiter Vertrieb Kunden", employer="Beispiel GmbH", place="Köln", url="c")
    d = Job(source="Indeed", title="Mitarbeiter Vertrieb Kundenservice", employer="Beispiel GmbH", place="Köln", url="d")
    assert len(duplicates.bundle([c, d])) == 2  # kurzer Titel, nichts abgeschnitten


def test_deadline_years_ahead_is_a_placeholder():
    """stellenanzeigen.de und softgarden tragen als Gültigkeit ein oder zwei Jahre ein, das ist keine Bewerbungsfrist."""
    from datetime import date
    today = date(2026, 12, 23)
    assert rules.placeholder_deadline("2028-12-22", today) and rules.placeholder_deadline("2027-11-14", today)
    assert not rules.placeholder_deadline("2027-08-07", today) and not rules.placeholder_deadline("", today)


@pytest.mark.parametrize("title", ["Word Game Linguist (ZHCN>EN) in Amsterdam", "Game Linguist JA -> EN"])
def test_linguist_for_another_language_pair_does_not_fit(title):
    assert not F.score(Job(source="EURES", title=title, url="u"), [], list(F.AREAS))


def test_linguist_for_a_german_pair_fits():
    assert F.score(Job(source="EURES", title="Game Linguist (EN>DE)", url="u"), [], list(F.AREAS))


def test_software_jobs_are_no_humanities():
    title = "Softwareentwickler/in für Moodle und digitale Forschungsinfrastruktur (w/m/d, E13 TV-L, 75-100%)"
    assert not F.score(Job(source="Uni Tübingen", title=title, preset_area="humanities", url="u"), [], ["humanities"])


def test_title_without_article_and_file_number():
    html = """<a href="https://interamt.de/koop/app/stelle?id=1">mehrere Entscheiderinnen bzw. Entscheider (w/m/d) Stuttgart-Weilimdorf BAMF-2026-311</a>
              <a href="https://interamt.de/koop/app/stelle?id=2">eine Volljuristin bzw. ein Volljurist (w/m/d) am Dienstort Nürnberg, BAMF-2026-390</a>
              <a href="https://interamt.de/koop/app/stelle?id=3">Eine Welt Promotor*in (m/w/d)</a>"""
    found = pages.jobs_from_links(html, "https://www.bamf.de/x", "BAMF", "interamt.de/koop/app/stelle?")
    assert [s.title for s in found] == ["Entscheiderinnen bzw. Entscheider (w/m/d) Stuttgart-Weilimdorf",
                                        "Volljuristin bzw. Volljurist (w/m/d) am Dienstort Nürnberg", "Eine Welt Promotor*in (m/w/d)"]


@pytest.mark.parametrize("title, place", [
    ("Entscheiderinnen bzw. Entscheider (w/m/d) Stuttgart-Weilimdorf", "Stuttgart"),  # Stadtteil, bekannt ist die Stadt
    ("Redakteur (m/w/d) Baden-Baden", "Baden-Baden"),
    ("Projektmanager (m/w/d) Rhein-Neckar", ""),
])
def test_place_behind_the_gender_note(title, place):
    index = geo.Index()
    for name in ("Stuttgart", "Baden-Baden", "Baden"):
        index.cities[("DE", geo.norm(name))] = (48.0, 9.0, 600000, 1)
    s = Job(source="Probe", title=title, country="Deutschland", url="u")
    index.annotate([s])
    assert s.place == place


def test_misread_degrees_are_read_again_once():
    from hss_job_finder import details
    job = Job(source="BAMF", title="Entscheiderinnen bzw. Entscheider", url="https://interamt.de/x", areas=["forensic"])
    old = {"v": details.CACHE_VERSION, "read": True, "sm": {"ling": ["other", "Sechs Monate nach Abschluss des Bewerbungsverfahrens werden die Daten"]}}
    assert not details._usable(job, old)
    bachelor = {"v": details.CACHE_VERSION, "read": True, "n": "Master", "sm": {"ling": ["any", "x"]}, "bel": {"Hochschulabschluss": "auf mindestens Bachelorniveau"}}
    assert not details._usable(job, bachelor)
    assert not details._usable(job, {**bachelor, "dg": 1})  # Stand 1 trennte Sätze noch nach "1. Staatsexamen"
    assert details._usable(job, {**old, "dg": 2}) and details._usable(job, {**bachelor, "dg": 2})
