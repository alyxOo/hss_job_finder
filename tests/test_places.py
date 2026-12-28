"""Orte, Länder, ortsunabhängige Stellen, Anschriften."""
from helpers import *  # noqa: F401,F403


def test_goethe_country_pages_find():
    class FakeNet:
        def get(self, url, **kw):
            if url.endswith("/ins/fr/de/ueb/kar.html"):
                r = requests.Response(); r.status_code = 200; r.url = url; return r
            if "/ins/kr/de/uun/kar.html" in url:
                r = requests.Response(); r.status_code = 200; r.url = url; return r
            if "/ins/xx/" in url:  # Umleitung auf die Startseite
                r = requests.Response(); r.status_code = 200; r.url = "https://www.goethe.de/de/index.html"; return r
            raise requests.HTTPError("404")
    found = goethe.find_country_pages(FakeNet(), ["fr", "kr", "xx", "zz"])
    assert set(found) == {"fr", "kr"}


def test_goethe_country_menu():
    menu = goethe.parse_country_menu(read_fixture("goethe_central.html"))
    assert menu["mx"] == {"name": "Mexiko", "url": "https://www.goethe.de/ins/mx/de/ueb/kar.html"}
    assert menu["pl"]["url"].endswith("/ins/pl/de/sta/war/ueb/kar.html")
    assert menu["cs"]["name"] == "Serbien"
    assert sum(e["url"].endswith("/ins/ae/de/ueb/kar.html") for e in menu.values()) == 1  # Oman und VAE


def test_goethe_france_from_extra_list_and_country_choice():
    state = {"goethe": {"menu": goethe.parse_country_menu(read_fixture("goethe_central.html"))}}
    listing = goethe._page_list(None, {"countries": ["fr", "sg", "cs"]}, state, None, False, [])
    assert set(listing) == {"fr", "sg", "cs"}


def test_master_replaces_degree():
    assert req.requirements("abgeschlossenes Studium (Master)") == ["Master/Staatsexamen"]
    # ein gewünschter Master ist keine Voraussetzung
    assert req.requirements("abgeschlossenes Studium, idealerweise Master") == ["Hochschulabschluss"]


def test_indeed_remote_search_marks_jobs(monkeypatch):
    from hss_job_finder.sources import indeed
    import pandas as pd
    calls = []
    def fake(**kw):
        calls.append(kw)
        row = {"job_url": "https://de.indeed.com/x1", "title": "Deutschlehrer", "company": "Schule", "location": "Berlin"}
        return pd.DataFrame([row] if kw.get("is_remote") else [])
    monkeypatch.setattr(indeed, "_jobspy", lambda: fake)
    jobs, errors = indeed.search({"germany": False, "countries_abroad": [], "remote_countries": ["Germany"],
                                  "search_terms_remote": ["Deutschlehrer"]})
    remote_calls = [k for k in calls if k.get("is_remote")]
    # Seit JobSpy 1.5 geht der Filter "Remote" zusammen mit dem Alter. Vorher waren von 95 Treffern 87 zu alt (27.12.2026)
    assert remote_calls and all(k["hours_old"] == 30 * 24 for k in remote_calls)
    assert not errors and [j.remote for j in jobs] == [True]


def test_indeed_searches_local_areas_only_near_home_or_remote(monkeypatch):
    # Marketing, Redaktion und Bildung wie bei der Arbeitsagentur: im Umkreis und ortsunabhängig, nicht bundesweit
    # (Copywriter in Dresden, Köln und Rosenheim im Lauf vom 16.12.2026)
    from hss_job_finder import cli
    from hss_job_finder.sources import indeed
    import pandas as pd
    calls = []
    def fake(**kw):
        calls.append(kw)
        return pd.DataFrame([])
    monkeypatch.setattr(indeed, "_jobspy", lambda: fake)
    cfg = {"indeed": {"location": "Stuttgart", "search_terms": ["Deutschlehrer"], "search_terms_marketing": ["Copywriter"],
                      "local_areas": ["marketing"], "search_terms_remote": ["Deutschlehrer"], "remote_countries": ["Germany"],
                      "countries_abroad": []}}
    c = cli.source_terms("indeed", cfg, ["daf", "marketing"], [])
    indeed.search(c)
    where = {(k["search_term"], k.get("location"), bool(k.get("is_remote"))) for k in calls}
    assert ("Copywriter", "Stuttgart", False) in where and ("Copywriter", None, True) in where
    assert ("Copywriter", "Deutschland", False) not in where
    assert ("Deutschlehrer", "Deutschland", False) in where


def test_indeed_remote_filter_keeps_only_fully_remote_marketing(monkeypatch):
    # Indeeds Filter "Remote" nimmt auch Hybridstellen in anderen Städten mit. Für Marketing und Redaktion zählt nur,
    # was Ort, Titel oder Anzeigentext ortsunabhängig nennt. DaF-Begriffe bleiben wie bisher.
    from hss_job_finder.sources import indeed
    import pandas as pd
    rows = [{"job_url": "https://de.indeed.com/r1", "title": "Copywriter (m/w/d)", "company": "A", "location": "Home Office",
             "description": "Texte für Kampagnen."},
            {"job_url": "https://de.indeed.com/r2", "title": "Copywriter (m/w/d)", "company": "B", "location": "Köln",
             "description": "Hybrid: zwei Tage pro Woche im Büro in Köln."}]
    monkeypatch.setattr(indeed, "_jobspy", lambda: lambda **kw: pd.DataFrame(rows if kw.get("is_remote") else []))
    jobs, errors = indeed.search({"germany": False, "countries_abroad": [], "remote_countries": ["Germany"],
                                  "search_terms_remote": ["Deutschlehrer"], "local_terms": ["Copywriter"]})
    by_url = {j.url: j for j in jobs}
    # Über "Deutschlehrer" kommen beide (wie bisher), über "Copywriter" nur die ortsunabhängige
    assert set(by_url) == {"https://de.indeed.com/r1", "https://de.indeed.com/r2"}
    jobs, errors = indeed.search({"germany": False, "countries_abroad": [], "remote_countries": ["Germany"],
                                  "search_terms_remote": ["Copywriter"], "local_terms": ["Copywriter"]})
    assert [j.url for j in jobs] == ["https://de.indeed.com/r1"] and jobs[0].remote


def test_fully_remote_only_when_stated():
    from hss_job_finder import places
    from hss_job_finder.model import Job
    job = lambda title, place="", text="": Job(source="x", title=title, url="u", place=place, context=text)
    assert places.fully_remote(job("DaF-Lehrkraft", "Remote"))
    assert places.fully_remote(job("Online-Dozent Deutsch als Fremdsprache", "Berlin"))
    assert places.fully_remote(job("DaF-Lehrkraft", "Köln", "Die Stelle ist zu 100 % remote."))
    assert places.fully_remote(job("German Tutor", "", "This is a fully remote position."))
    assert not places.fully_remote(job("DaF-Lehrkraft", "Köln", "Homeoffice ist nach Absprache möglich."))
    assert not places.fully_remote(job("DaF-Lehrkraft (hybrid)", "Remote"))
    assert not places.fully_remote(job("DaF-Lehrkraft", "Köln", "Hybrid: 100 % remote ist nicht möglich, zwei Tage pro Woche im Büro."))


def test_online_application_is_not_remote_work():
    # "Bewerben Sie sich ausschließlich online" betrifft die Bewerbung, nicht die Arbeit (Phorms München, DIW Berlin)
    from hss_job_finder import places
    from hss_job_finder.model import Job
    job = lambda title, place="", text="": Job(source="x", title=title, url="u", place=place, context=text)
    assert not places.fully_remote(job("Lehrer (m/w/d) für die Fächer Deutsch / Geschichte", "München",
                                       "Bitte bewerben Sie sich ausschließlich online über unser Bewerbungsportal."))
    assert not places.fully_remote(job("Wissenschaftliche Mitarbeiterin (w/m/div)", "Berlin",
                                       "Bewerbungen nehmen wir ausschließlich online entgegen."))
    assert not places.fully_remote(job("Referent (m/w/d)", "Bonn", "Ihre Unterlagen reichen Sie bitte komplett online ein."))
    assert places.fully_remote(job("DaF-Lehrkraft", "Leipzig", "Der Unterricht findet ausschließlich online statt."))
    assert places.fully_remote(job("DaF-Lehrkraft", "Leipzig", "Bewerbung per E-Mail. Die Stelle ist zu 100 % remote."))


def test_bundle_sources_and_places():
    from hss_job_finder.duplicates import bundle
    tes = Job(source="AATG", title="German Teacher with a Second Language - Secondary", url="t1",
                 employer="Nord Anglia International School Dubai", place="United Arab Emirates", country="United Arab Emirates")
    indeed = Job(source="Indeed United Arab Emirates", title="German Teacher with a Second Language - Secondary", url="i1",
                    employer="Nord Anglia Education", place="Dubai, DU, United Arab Emirates", salary="AED 15,000 per month")
    places = [Job(source="Arbeitsagentur", title="Lehrkraft Deutsch (m/w/d), auch Quereinsteiger", url=f"ba{i}",
                   employer="Diak.Werk Elbe-Elster", place=o) for i, o in enumerate(["Finsterwalde", "Pritzwalk", "Lübben"])]
    other = Job(source="Indeed Spain", title="German Teacher", url="x1", employer="Escola Global", place="Palma")
    other2 = Job(source="Indeed UK", title="German Teacher", url="x2", employer="Teaching Tomorrow", place="Oxford")
    result = bundle([indeed, tes, *places, other, other2])
    assert len(result) == 4
    dubai = next(s for s in result if "Second Language" in s.title)
    assert dubai.source == "AATG" and dubai.salary == "AED 15,000 per month"
    assert [w["url"] for w in dubai.others] == ["i1"] and "Mehrere Orte" not in dubai.hints
    diak = next(s for s in result if "Quereinsteiger" in s.title)
    assert len(diak.others) == 2 and "Mehrere Orte" in diak.hints


def test_bundle_without_employer_needs_same_place():
    from hss_job_finder.duplicates import bundle
    a = Job(source="Arbeitsagentur", title="Lektor*in im Verlag", url="a", employer="Kosmos Verlag", place="Stuttgart")
    b = Job(source="Bildungsserver, Stellen für Geisteswissenschaftler", title="Lektor/in im Verlag", url="b", place="Stuttgart")
    c = Job(source="KULTweet", title="Lektor/in im Verlag", url="c", place="Berlin")
    result = bundle([a, b, c])
    assert len(result) == 2 and result[0].others[0]["url"] == "b"


@pytest.mark.parametrize("country, place, expected", [
    ("Spain", "", "Spanien"), ("", "Dubai, DU, United Arab Emirates", "Vereinigte Arabische Emirate"),
    ("DEUTSCHLAND", "", "Deutschland"), ("", "Stuttgart", "Deutschland"), ("", "Newark, DE, USA", "USA"),
    ("Mexico", "Desde casa, Mexico", "Mexiko"), ("UK", "London", "Großbritannien"), ("Vietnam SR", "", "Vietnam"),
    ("Tschechische Republik", "", "Tschechien"), ("Korea", "", "Südkorea"), ("USA", "Holland, Michigan", "USA"),
    ("", "Saarbrücken oder Paris, Frankreich", "Frankreich"), ("Taipeh", "", "Taiwan"), ("Côte d'Ivoire", "", "Côte d'Ivoire"),
])
def test_country_of(country, place, expected):
    from hss_job_finder.countries import country_of
    assert country_of(Job(source="x", title="t", url="u", country=country, place=place)) == expected


def test_jobsacuk_country():
    st = jobsacuk.parse_list(read_fixture("jobsacuk_search.html"))
    from hss_job_finder.countries import country_of
    assert all(country_of(s) for s in st) and country_of(st[1]) == "Großbritannien"


@pytest.mark.parametrize("country, place, expected", [
    ("", "Padova, VEN, Italy", "Padova · Italien"), ("Spain", "Madrid", "Madrid · Spanien"),
    ("United Arab Emirates", "United Arab Emirates", "Vereinigte Arabische Emirate"), ("", "Stuttgart", "Stuttgart"),
    ("", "Dubai, DU, United Arab Emirates", "Dubai · Vereinigte Arabische Emirate"), ("DEUTSCHLAND", "", ""),
])
def test_place_ad(country, place, expected):
    from hss_job_finder.countries import place_display
    assert place_display(Job(source="x", title="t", url="u", country=country, place=place)) == expected


def test_address_from_text():
    from hss_job_finder import places
    assert places.address_from_text("Sprachschule XY, Königstraße 12, 70173 Stuttgart. Bewerbung") == "Königstraße 12, 70173 Stuttgart"
    assert places.address_from_text("Adresse: Am Hof 3a, 1010 Wien") == "Am Hof 3a, 1010 Wien"
    assert places.address_from_text("Sie unterrichten 20 Stunden pro Woche in 3 Gruppen") == ""


def test_address_search_is_fast_on_long_hyphen_text():
    import time as _t
    from hss_job_finder import places
    text = "-".join(f"Wort{i}abc" for i in range(4000)) + " Straße"
    start = _t.monotonic()
    assert places.address_from_text(text) == ""
    assert _t.monotonic() - start < 1


def test_linguist_list_country_from_institution():
    from hss_job_finder.sources import linguistlist
    xml = """<rss><channel>
    <item><title>Jobs: Assistant Professor, The Hang Seng University of Hong Kong</title><link>https://l.org/1</link><pubDate>2026-12-11</pubDate><description>x</description></item>
    <item><title>Jobs: Part-Time AI Linguist, Fish Audio</title><link>https://l.org/2</link><pubDate>2026-12-11</pubDate><description>x</description></item>
    </channel></rss>"""
    a, b = linguistlist.parse_feed(xml)
    assert report.country_of(a) == "Hongkong" and report.country_of(b) == "Ort offen"


def test_jobs_from_links_uses_address_pattern():
    html = """<html><body><a href="/stellenangebote--DaF-Lehrkraft-Stuttgart--123-inline.html?x=1"><style>.a{color:red}</style>Lehrkraft Deutsch als Fremdsprache (m/w/d)</a>
    <a href="/jobs/deutschlehrer">Deutschlehrer/in</a><a href="/gehalt">Was ist das Durchschnittsgehalt?</a></body></html>"""
    s, = pages.jobs_from_links(html, "https://www.stepstone.de/jobs/x/in-stuttgart", "StepStone Stuttgart", "/stellenangebote--")
    assert s.title == "Lehrkraft Deutsch als Fremdsprache (m/w/d)"
    assert s.url == "https://www.stepstone.de/stellenangebote--DaF-Lehrkraft-Stuttgart--123-inline.html"


def test_jobs_from_links_card_with_view_link():
    # Jobware: Der Link einer Karte heißt 'Job "Titel" ansehen', Arbeitgeber und Ort stehen in der Karte (article).
    # Skripte in der Karte gehören nicht zum Kontext.
    from hss_job_finder import places
    html = """<html><body><div class="resultlist">
    <article class="card"><div class="job-card"><script>(window._qwikEv||(window._qwikEv=[])).push("d:qinit")</script>
      <div>I</div><h2>Lehrkräfte für Deutsch als Fremdsprache (m/w/d)</h2><div>Institut für Berufspädagogik e.V.</div>
      <div>Vollzeit</div><div>in Magdeburg (DE)</div><div>08.12.2026 veröffentlicht</div>
      <div class="job-card__detail-btn"><a href="/job/lehrkraefte-fuer-deutsch-als-fremdsprache-m-w-d-065485203">Job "Lehrkräfte für Deutsch als Fremdsprache (m/w/d)" ansehen</a></div>
    </div></article></div></body></html>"""
    s, = pages.jobs_from_links(html, "https://www.jobware.de/jobsuche?jw_jobname=Deutsch%20als%20Fremdsprache",
                               "Jobware, Deutsch als Fremdsprache", "/job/")
    assert s.title == "Lehrkräfte für Deutsch als Fremdsprache (m/w/d)"
    assert s.url == "https://www.jobware.de/job/lehrkraefte-fuer-deutsch-als-fremdsprache-m-w-d-065485203"
    # Der Arbeitgeber steht im eigenen Feld, nicht noch einmal im Kurztext
    assert s.employer == "Institut für Berufspädagogik e.V." and "Institut" not in s.context and "qwik" not in s.context
    places.complete(s)
    assert s.place == "Magdeburg"


def test_jobware_real_cards():
    # Zwei echte Karten von jobware.de (16.12.2026), Skripte und Bilder entfernt
    from hss_job_finder import places
    html = (FX / "jobware_cards.html").read_text(encoding="utf-8")
    a, b = pages.jobs_from_links(html, "https://www.jobware.de/jobsuche?jw_jobname=Deutsch%20als%20Zweitsprache",
                                 "Jobware, Deutsch als Zweitsprache", "/job/")
    assert a.title == "Lernbegleitung/Lehrkraft (in Teilzeit) für Deutsch als Zweitsprache (DaF/DaZ) ab 1.1.2027 gesucht!"
    assert b.title == "Lehrer*in für Deutsch als Fremdsprache / Deutsch als Zweitsprache"
    assert b.url == "https://www.jobware.de/job/lehrer-in-fuer-deutsch-als-fremdsprache-deutsch-als-zweitsprache-064010384"
    # Kurztext ohne den Arbeitgeber (steht schon im Feld) und ohne die doppelte Zeile mit Ort und Datum
    assert a.context == "Vollzeit Teilzeit in Darmstadt (DE) 04.11.2026 veröffentlicht"
    assert b.context == "in Güstrow (DE), Bergen auf Rügen (DE) 04.09.2026 veröffentlicht"
    # Arbeitgeber steht in der Karte unter dem Titel. Kurztext ohne Logo-Buchstaben und ohne den Titel noch einmal
    assert (a.employer, b.employer) == ("BAFF-Frauen-Kooperation gGmbH Beschäftigungs Förderung",
                                        "BilSE Bildungs-Service für Europa GmbH")
    assert not b.context.startswith("B ") and "Lehrer*in für Deutsch als Fremdsprache" not in b.context
    for s in (a, b):
        places.complete(s)
    assert (a.place, b.place) == ("Darmstadt", "Güstrow")
    assert F.score(a) and F.score(b)


def test_glassdoor_cards():
    # Glassdoor liest nur das Browser-Skript. Arbeitgeber, Ort, Gehalt und Kurzbeschreibung stehen in eigenen
    # Feldern der Karte (data-test), der Link behält die Nummer der Anzeige (?jl=)
    html = (FX / "glassdoor_cards.html").read_text(encoding="utf-8")
    jobs = pages.jobs_from_links(html, "https://www.glassdoor.de/Job/germanistik-jobs-SRCH_KO0,11.htm",
                                 "Glassdoor, Germanistik", "htm?jl=")
    assert [(j.title, j.employer, j.place) for j in jobs] == [
        ("Lehrkraft für Deutsch als Fremdsprache (DaF) (m/w/d) in Teilzeit", "Frankenberg & Cia", "Würselen"),
        ("Lehrkraft für Deutsch (m/w/d)", "Kolping-Bildungswerk", "Reutlingen"),
        ("Lehrer / Lehrerin für Deutsch", "Rheinland Privatschule", "Düsseldorf")]
    assert jobs[0].url.endswith("_KO0,58_KE59,75.htm?jl=1010313294427")
    assert jobs[0].context.startswith("Als Lehrkraft für Deutsch als Fremdsprache (DaF) unterstützen")
    assert "Kenntnisse und Fähigkeiten: Erwachsenenbildung, Deutsch" in jobs[0].context
    assert not any(x in jobs[0].context for x in ("Schnell bewerben", "Anzeige", "4,0", "hellip", "30T+"))
    assert "20,00 € Pro Stunde" in jobs[2].context


def test_service_bund_cards():
    # service.bund.de liest nur das Browser-Skript. Unter dem Titel steht "Arbeitgeber | Ort"
    html = (FX / "servicebund_cards.html").read_text(encoding="utf-8")
    jobs = pages.jobs_from_links(html, "https://service.bund.de/stellenangebote?tx_solr%5Bq%5D=Germanistik",
                                 "service.bund.de, Germanistik", "stellenangebote-detail/")
    assert [(j.title, j.employer, j.place) for j in jobs] == [
        ("Büroangestellte*r", "Rheinische Friedrich-Wilhelms-Universität Bonn", "Bonn"),
        ("Wissenschaftliche/r Mitarbeiter/in Literatur- und Kulturgeschichte / Historische Semantik", "Universität Siegen",
         "Siegen"),
        ("Bibliothekarin/ Bibliothekar (w/m/d)", "RWTH Aachen University", "Aachen")]
    assert jobs[0].url == "https://service.bund.de/stellenangebote/stellenangebote-detail/bueroangestellter-1"
    assert "Bewerbungsfrist: 03.01.2027" in jobs[0].context


def test_card_text_drops_badge_button_and_repeats():
    # Jobware-Karte (16.12.2026): Hinweis "Neu", Knopf "Gehalt anzeigen", Ort und Datum doppelt (Handy- und Desktopzeile)
    text = pages._card_text("Neu INEOS Manufacturing Deutschland GmbH Vollzeit Gehalt anzeigen in Köln Vor 1 Tag veröffentlicht "
                            "in Köln Vor 1 Tag veröffentlicht", "Customer Service Representative (m/w/d)",
                            employer="INEOS Manufacturing Deutschland GmbH")
    assert text == "Vollzeit in Köln Vor 1 Tag veröffentlicht"


def test_jobs_from_links_skips_generic_link_texts():
    # stellenanzeigen.de: neben dem Titellink stehen Links "Jetzt bewerben" auf dieselbe Stelle oder andere
    html = """<html><body><div><h3><a href="/job/redakteur-swr-stuttgart-123/">Online-Redakteur (w/m/d) in Stuttgart</a></h3>
    <a href="/job/redakteur-swr-stuttgart-123/bewerben/">Jetzt bewerben</a><a href="/job/logopaedie-456/">Jetzt bewerben</a></div></body></html>"""
    found = pages.jobs_from_links(html, "https://www.stellenanzeigen.de/suche/?fulltext=Redakteur", "stellenanzeigen.de", "/job/")
    assert [s.title for s in found] == ["Online-Redakteur (w/m/d) in Stuttgart"]


def test_jobs_from_links_tile_with_empty_link():
    # Klett Gruppe: Der Link über der Kachel hat keinen Text. Der Titel steht in der obersten Überschrift (h2),
    # der Ort in einer kleineren (h4), der Arbeitgeber darunter.
    from hss_job_finder import places
    tile = """<div class="col-md-4 with-headline"><div><div class="header"><div class="startdate">01-01-2027</div><h4>{place}</h4></div>
      <div class="text"><h2>{title}</h2><p>{employer}</p></div>
      <div class="link"><a class="button" href="/karriere/stellenangebote?tx_karriere_stellenangebote%5Baction%5D=show&amp;tx_karriere_stellenangebote%5Bstellenangebot%5D={nr}&amp;cHash=ab12"><i class="arrow"></i></a></div></div></div>"""
    html = "<html><body><div class='career-tiles'>" + tile.format(place="Stuttgart", title="Redakteur (m/w/d) Grundschule",
                                                                  employer="Dr. Josef Raabe Verlags-GmbH", nr=1630) \
        + tile.format(place="Berlin", title="Lehrkraft (m/w/d) für Deutsch als Zweitsprache",
                      employer="SIS Swiss International School gGmbH", nr=1601) + "</div></body></html>"
    a, b = pages.jobs_from_links(html, "https://www.klett-gruppe.de/karriere/stellenangebote", "Klett Gruppe",
                                 "stellenangebote?tx_karriere_stellenangebote")
    assert (a.title, b.title) == ("Redakteur (m/w/d) Grundschule", "Lehrkraft (m/w/d) für Deutsch als Zweitsprache")
    assert a.url == ("https://www.klett-gruppe.de/karriere/stellenangebote?tx_karriere_stellenangebote%5Baction%5D=show"
                     "&tx_karriere_stellenangebote%5Bstellenangebot%5D=1630&cHash=ab12")
    assert "Raabe" in a.context and "SIS" not in a.context
    assert (a.employer, b.employer) == ("Dr. Josef Raabe Verlags-GmbH", "SIS Swiss International School gGmbH")
    assert "Redakteur (m/w/d) Grundschule" not in a.context
    places.complete(a)
    assert a.place == "Stuttgart"


def test_places_from_text_and_institution():
    from hss_job_finder import places
    def done(title, context="", text="", country="", employer=""):
        s = Job(source="Seite", title=title, url="https://x.de/" + title, context=context, country=country, employer=employer, require_job_word=True)
        places.complete(s, text)
        return s.place, s.country
    assert done("Lektorat Deutsch als Fremdsprache", "Uni Göttingen, Lektorat DaF") == ("Göttingen", "")
    assert done("Fremdsprachenassistenzprogramm in Taiwan") == ("", "Taiwan")
    assert done("Wissenschaftliche Assistenz 50 %", "Universität Zürich Zürich") == ("Zürich", "Schweiz")
    assert done("Volontär:in", "Kulturstiftung Hansestadt Lübeck, Lübeck Bewerbungsende: 13.01.2027") == ("Lübeck", "")
    assert done("Honorarlehrkraft am Goethe-Institut Ruanda") == ("", "Ruanda")
    assert done("Assistenz Firmenkurse am Goethe-Institut Burkina Faso") == ("", "Burkina Faso")
    assert done("Employment", text="Job Location: Lisbon, Portugal Web Address: https://x", country="Ort offen") == ("Lisbon, Portugal", "Portugal")
    assert done("Naxos School", text="Dates: 04-Jul-2027 - 09-Jul-2027Location: Chora, Naxos, Greece Minimum Education Level: BA", country="Ort offen") == ("Chora, Naxos, Greece", "Griechenland")
    assert done("Lehrkraft", text="Arbeitsort: Kassel Wir bieten") == ("Kassel", "")
    # Eine Anschrift als Arbeitsort: der Ort steht hinter der Postleitzahl (Forum DaF, did deutsch-institut, 28.12.2026)
    assert done("Dozent*in", text="Arbeitsort: Conventstr 14, 22089 Hamburg Beginn") == ("Hamburg", "")
    assert done("DaF-Lehrkraft", text="Standort: Esplande 6 | 20354 Hamburg") == ("Hamburg", "")
    assert done("Sachbearbeitung", text="Einsatzort: Hauptverwaltung in der Innenstadt") == ("", "")
    assert done("Dozent an der Hochschule für Technik") == ("", "")
    # Volkshochschulen und Universitäten, die nicht nach einer einzelnen Stadt heißen (Karriereseiten, 28.12.2026)
    for name in ("VHS Mittleres Taubertal", "VHS Detmold-Lemgo", "Universität Duisburg-Essen"):
        assert done("Lehrkräfte DaZ / DaF gesucht", employer=name) == ("", ""), name
    keep = Job(source="Indeed", title="Lehrkraft Universität Kassel", url="https://x.de/k", place="Berlin")
    places.complete(keep); assert keep.place == "Berlin"


def test_bosnia_spellings_map_to_one_country():
    from hss_job_finder import countries, report
    for name in ("Bosnien-Herzegowina", "Bosnien und Herzegowina", "Bosnia and Herzegovina"):
        assert countries.code_from_text(name) == "BA", name
    job = Job(source="Goethe-Institut Bosnien-Herzegowina", title="DaF-Lehrkraft", url="u", country="Bosnien-Herzegowina", place="Sarajevo")
    assert report.country_code(job) == "BA"


def test_kultweet_second_city_is_not_a_country():
    from hss_job_finder.sources import kultweet
    box = lambda place: ('<li class="box"><a href="stelle-oeffnen.php?anzeige=1"><span class="jobtitle">Lehrkraft DaF | '
                         + place + '</span></a><span class="firma">Schule</span></li>')
    jobs, _ = kultweet.parse_list("<ul>" + box("Berlin, Köln") + "</ul>")
    assert jobs[0].country == "" and jobs[0].place == "Berlin, Köln"
    jobs, _ = kultweet.parse_list("<ul>" + box("Wien, Österreich") + "</ul>")
    assert jobs[0].country == "Österreich"


def test_bundle_prefers_postings_whose_ad_is_read():
    # Glassdoor liefert nur den Text der Trefferliste (read_ads: false), die Anzeigen dort zeigen eine
    # Sicherheitsabfrage. Steht dieselbe Stelle auch bei der Arbeitsagentur oder Indeed, wird diese die Hauptanzeige,
    # damit ihr Anzeigentext gelesen wird (16.12.2026). Der Kurztext darf das Lesen nicht verhindern.
    from hss_job_finder import cli
    from hss_job_finder.duplicates import bundle
    def jobs():
        card = Job(source="Glassdoor, Deutsch als Fremdsprache", title="Lehrkraft für besondere Aufgaben DaF (m/w/d)", url="g",
                   employer="Hochschule für Technik und Wirtschaft des Saarlandes", place="Saarbrücken", salary="TV-L E13",
                   description="Kurztext aus der Trefferliste")
        ba = Job(source="Arbeitsagentur", title="Lehrkraft für besondere Aufgaben DaF (m/w/d)", url="b",
                 employer="Hochschule für Technik und Wirtschaft des Saarlandes", place="Saarbrücken")
        return [card, ba]
    result = bundle(jobs(), last={"Glassdoor, Deutsch als Fremdsprache"})
    assert len(result) == 1 and result[0].source == "Arbeitsagentur"
    assert result[0].salary == "TV-L E13" and result[0].description == "" and result[0].others[0]["url"] == "g"
    # Im Lauf kommt die Liste aus den Einträgen mit read_ads: false in der config.yaml
    cfg = {"sources": {"pages": {"list": [{"name": "Glassdoor, Deutsch als Fremdsprache", "url": "https://www.glassdoor.de/x",
                                            "read_ads": False}]}}}
    selected = cli.select(jobs(), cfg, ["daf"])
    assert [s.source for s in selected] == ["Arbeitsagentur"]


def test_service_bund_is_the_main_ad_only_when_there_is_no_other():
    # service.bund.de kann nur das Skript auf dem eigenen Rechner lesen. Die Anzeige auf einer anderen Seite prüft GitHub jeden Tag,
    # dort stehen also die neueren Angaben (28.12.2026: drei Stellen, deren Voraussetzungen von der anderen Seite stammen).
    from hss_job_finder.duplicates import bundle
    def ad(source, url):
        return Job(source=source, title="Sachbearbeiter Regionalplanung (m/w/d)", url=url, manual="bund" in url,
                   employer="Regionale Planungsgemeinschaft Havelland-Fläming", place="Teltow")
    bund = "https://service.bund.de/stellenangebote/stellenangebote-detail/sachbearbeiter-regionalplanung"
    for other in ("Arbeitsagentur", "Indeed", "LinkedIn", "stellenanzeigen.de, Stadtplanung in Berlin", "Regionale Planungsgemeinschaft"):
        for order in (1, -1):
            result = bundle([ad("service.bund.de, Geographie", bund), ad(other, "https://andere.example/1")][::order])
            assert [s.source for s in result] == [other] and result[0].others[0]["url"] == bund
    # Von Glassdoor ist nur die Trefferliste bekannt
    result = bundle([ad("Glassdoor, Geographie", "https://www.glassdoor.de/1"), ad("service.bund.de, Geographie", bund)], last={"Glassdoor, Geographie"})
    assert [s.source for s in result] == ["service.bund.de, Geographie"]


INDIA = """<html><body><main><h2>Stellenangebote</h2>
<a href="../../de/sta/ban/ueb/kar.html">Karriere am Goethe-Institut Bangalore</a>
<a href="../../de/sta/kol/ueb/kar-alt.html">Karriere am Goethe-Institut Kolkata</a>
<a href="../../de/sta/kol/ueb/kar/pra.html">Praktikum am Goethe-Institut Kolkata</a>
<a href="../../de/sta/che/ueb/kar.html#i10367054">Praktikum am Goethe-Institut Chennai</a>
<a href="../../de/sta/del.html">Goethe-Institut New Delhi</a>
<a href="https://www.goethe.de/ins/fr/de/sta/par/ueb/kar.html">Paris</a>
</main></body></html>"""
KOLKATA = """<html><head><title>Karriere - Goethe-Institut / Max Mueller Bhavan Kolkata - Max Mueller Bhavan | Indien</title></head>
<body><main><h2>Aktuelle Stellenangebote</h2><h3>Sprache</h3>
<a href="kar/dfl.html">DaF-Lehrer/ DaF-Lehrerin</a><p>Freie Mitarbeit, Kurse ab Januar</p>
<h3>Kultur, Sprache und Information</h3><a href="kar/pra.html">Praktikum</a></main></body></html>"""


def test_goethe_institute_career_pages_use_the_current_page():
    """Die Länderseite Indien verlinkt Kolkata mit einer veralteten Seite (kar-alt.html). Gelesen wird die
    eigentliche Karriereseite jedes Instituts, gefunden über jeden Link in dessen Bereich /sta/<ort>/."""
    url = "https://www.goethe.de/ins/in/de/ueb/kar.html"
    got = goethe.institute_pages(INDIA, url, "in")
    base = "https://www.goethe.de/ins/in/de/sta/"
    assert got == {base + "ban/ueb/kar.html": "Bangalore", base + "kol/ueb/kar.html": "Kolkata",
                   base + "che/ueb/kar.html": "Chennai", base + "del/ueb/kar.html": "New Delhi"}


def test_goethe_search_reads_institute_pages():
    class FakeNet:
        def __init__(self): self.read = []
        def text(self, url, **kw):
            self.read.append(url)
            if url.endswith("/ins/in/de/ueb/kar.html"):
                return INDIA
            if url.endswith("/ins/in/de/sta/kol/ueb/kar.html"):
                return KOLKATA
            raise requests.HTTPError("404")
    net = FakeNet()
    postings, errors = goethe.search(net, {"central": False, "countries": ["in"], "subpages": False}, {})
    teacher = [p for p in postings if p.url.endswith("/sta/kol/ueb/kar/dfl.html")]
    assert teacher and teacher[0].place == "Kolkata" and teacher[0].source == "Goethe-Institut Indien"
    assert not any("kar-alt" in u for u in net.read)


def test_bundle_same_address_with_other_title():
    """Dieselbe Anzeige aus zwei Quellen mit verschieden langem Titel ("Honorarlehrkräfte" und
    "Honorarlehrkräfte am Goethe-Institut Bulgarien") ist eine Stelle. Sprungmarken trennen Stellen auf einer Seite."""
    from hss_job_finder.duplicates import bundle
    url = "https://www.goethe.de/ins/bg/de/ueb/kar/hon.html"
    a = Job(source="Goethe-Institut Bulgarien", title="Honorarlehrkräfte", url=url, country="Bulgarien")
    b = Job(source="Goethe-Institut (Länderseiten)", title="Honorarlehrkräfte am Goethe-Institut Bulgarien", url=url + "#top", country="Bulgarien")
    c = Job(source="Goethe-Institut Bulgarien", title="Praktikum", url="https://www.goethe.de/ins/bg/de/ueb/kar.html#praktikum")
    d = Job(source="Goethe-Institut Bulgarien", title="Grünes Diplom", url="https://www.goethe.de/ins/bg/de/ueb/kar.html#gruenes-diplom")
    result = bundle([a, b, c, d])
    assert len(result) == 3 and len(result[0].others) == 1


def test_bundle_short_and_long_employer_names():
    """"Edel" (Indeed) und "Edel Verlagsgruppe GmbH" (KULTweet) sind derselbe Arbeitgeber (18.12.2026)."""
    from hss_job_finder.duplicates import bundle
    a = Job(source="Indeed", title="Lektor*in Kinderbuch (M/W/D)", url="i", employer="Edel", place="München")
    b = Job(source="KULTweet", title="Lektor*in Kinderbuch (w/ m/ d)", url="k", employer="Edel Verlagsgruppe GmbH", place="München")
    c = Job(source="Indeed", title="Lektor*in Kinderbuch (M/W/D)", url="x", employer="Edeka Verlag", place="München")
    assert len(bundle([a, b, c])) == 2


def test_bundle_long_title_same_city_despite_employer():
    """Ein langer, eigener Titel am selben Ort ist dieselbe Stelle, auch wenn zwei Börsen den Arbeitgeber verschieden angeben."""
    from hss_job_finder.duplicates import bundle
    t = "Volontär:in (m/w/d) im Projektmanagement und Lektorat gesucht, Leipzig"
    a = Job(source="Glassdoor, Lektorat", title=t, url="g", employer="Börsenverein des Deutschen Buchhandels", place="Leipzig")
    b = Job(source="stellenanzeigen.de, Lektorat", title=t, url="s", employer="Landesverband Nord e. V.", place="Leipzig")
    short_a = Job(source="Glassdoor", title="Lehrkraft für Deutsch (m/w/d)", url="1", employer="Gymnasium Steglitz", place="Berlin")
    short_b = Job(source="Glassdoor", title="Lehrkraft für Deutsch (m/w/d)", url="2", employer="Sprachschule Mitte", place="Berlin")
    assert len(bundle([a, b, short_a, short_b])) == 3


def test_second_bundle_keeps_earlier_bundles():
    """Nach dem Lesen der Anzeigen kennt eine Stelle oft erst Ort und Arbeitgeber. Ein zweites Bündeln behält,
    was das erste schon zusammengefasst hat."""
    from hss_job_finder.duplicates import bundle
    t = "Lektor*in Kinderbuch (M/W/D)"
    a = Job(source="Indeed", title=t, url="i", employer="Edel", place="München")
    b = Job(source="Glassdoor", title=t, url="g", employer="Edel", place="München")
    c = Job(source="Börsenblatt", title=t, url="b")          # Ort und Arbeitgeber noch unbekannt
    first = bundle([a, b, c])
    assert len(first) == 2
    c.employer, c.place = "Edel", "München"                  # nach dem Lesen der Anzeige
    second = bundle(first)
    assert len(second) == 1 and {o["url"] for o in second[0].others} | {second[0].url} == {"i", "g", "b"}


@pytest.mark.parametrize("employer,city", [
    ("University of Vienna", "Vienna"), ("University of Leeds", "Leeds"),
    ("Hankuk University of Foreign Studies", ""), ("Breda University of Applied Sciences", ""), ("University of Fine Arts", ""),
])
def test_the_subject_of_a_university_is_not_its_city(employer, city):
    from hss_job_finder import places
    assert places.from_institution(employer)[0] == city


def test_the_mining_academy_is_no_town():
    from hss_job_finder import places
    assert places.from_institution("Verein für Weiterbildung an der TU Bergakademie Freiberg sucht DaF-Dozenten") == ("Freiberg", "")


@pytest.mark.parametrize("country, place, title, employer, name, code", [
    # Durchsicht aller Orte der Seite am 28.12.2026
    ("OESTERREICH", "Wien,Meidling", "Bildungsreferent/in", "", "Österreich", "AT"),  # Arbeitsagentur
    ("CH", "Netstal", "Lehrperson Deutsch als Zweitsprache", "", "Schweiz", "CH"),  # jobs.ch
    ("", "Chieti, CH, Italy", "Docente di tedesco", "", "Italien", "IT"),  # die Provinz Chieti, nicht die Schweiz
    ("", "Qingdao", "Erfahrene ÖSD-Prüfer:in/ÖSD-Bewerter:in in China gesucht", "", "China", "CN"),
    ("", "San Salvador", "Deutsch als Fremdsprache (DaF) SekI/II", "Deutsche Schule San Salvador, El Salvador", "El Salvador", "SV"),
    ("", "Berlin", "Referent/in für die Zusammenarbeit mit China", "", "Deutschland", "DE"),
    ("", "Hamburg", "Lehrkraft für Deutsch", "Deutsche Schule in Frankreich e.V.", "Deutschland", "DE"),
])
def test_the_country_of_a_job(country, place, title, employer, name, code):
    from hss_job_finder import places
    from hss_job_finder.countries import country_code, country_of
    s = Job(source="x", title=title, url="u", employer=employer, place=place, country=country)
    places.complete(s)
    assert (country_of(s), country_code(s)) == (name, code)


@pytest.mark.parametrize("place, country, city, shown", [
    ("zdalnie, Poland", "", "Ortsunabhängig", "Ortsunabhängig · Polen"),
    ("ระยะไกล, Thailand", "", "Ortsunabhängig", "Ortsunabhängig · Thailand"),
    ("Télétravail, France", "", "Ortsunabhängig", "Ortsunabhängig · Frankreich"),
    ("Home Office, Germany", "", "Ortsunabhängig", "Ortsunabhängig"),
    ("Wien,Meidling", "OESTERREICH", "Wien", "Wien, Meidling · Österreich"),
])
def test_remote_reads_the_same_in_every_language(place, country, city, shown):
    from hss_job_finder import report
    row = report._row(Job(source="x", title="t", url="u", place=place, country=country))
    assert (row["city"], row["place_display"]) == (city, shown)
