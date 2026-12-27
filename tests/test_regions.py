"""Niederlande, Raum Stuttgart und Berlin: neue Quellen, Suchen und was dabei nicht verloren gehen darf (23.12.2026)."""
from datetime import date

import pytest
import yaml

from hss_job_finder import cli, details, filters as F, places, rules, terms
from hss_job_finder.model import Job
from hss_job_finder.sources import arbeitsagentur, indeed, pages

ALL = tuple(a for a in F.AREAS if a not in ("computational_linguistics", "german_studies", "degree"))


def config():
    return yaml.safe_load(open("config.yaml", encoding="utf-8"))


def page_entry(name):
    return next(e for e in config()["sources"]["pages"]["list"] if e["name"] == name)


# ---------- Stellen aus den Berlin-Suchen der Kulturgeographie ----------

def test_berlin_searches_also_find_jobs_for_linguists():
    """Die Berlin-Suchen der Kulturgeographie fanden am 23.12.2026 eine OSINT-Stelle mit dem Beruf Sprachwissenschaftler/in,
    ein Volontariat und eine Stelle für vhs-Projekte. Sie fehlten auf der Seite, weil nur Bereiche der Geographie zählten."""
    def areas(title, **kw):
        j = Job(source="Arbeitsagentur", title=title, url="u", place="Berlin", field="geo", **kw)
        return set(j.areas) if F.score(j, areas=ALL) else set()
    assert "forensic" in areas("AWV-2026-143 Experte (m/w/d) für die Informationsgewinnung mittels OSINT",
                               employer="Bundesverwaltungsamt", context="Sprachwissenschaftler/in")
    assert "humanities" in areas("Volontariat (m/w/d/k) Produktion Performative Praktiken HKW")
    assert "education" in areas("Referent*in für vhs: demokratiestark")
    # Marketing aus diesen Suchen bleibt draußen, davon gibt es zu viel
    assert "marketing" not in areas("Referent*in Öffentlichkeitsarbeit Stadtentwicklung")
    assert not areas("Category Marketing Manager (all genders)") - set(F.GEO_AREAS)


def test_the_same_ad_from_two_searches_keeps_the_areas_of_both():
    ling = Job(source="Arbeitsagentur", title="Projektleiter*in (m/w/d) im Bereich Kunst- und Kulturvermittlung", url="u", place="Berlin")
    geo = Job(source="Arbeitsagentur", title="Projektleiter*in (m/w/d) im Bereich Kunst- und Kulturvermittlung", url="u",
              place="Berlin", field="geo")
    jobs = cli.select([ling, geo], {}, list(ALL))
    assert len(jobs) == 1 and {"humanities", "geo_degree"} <= set(jobs[0].areas)


def test_related_geography_area_needs_a_fitting_degree_next_to_other_areas_too():
    """"Gesellschaft, Kultur & Politik" steht nur an einer Stelle, deren gelesene Anzeige ein passendes Studium nennt."""
    def after(fit):
        j = Job(source="Arbeitsagentur", title="Bildungsreferent*in", url="u", place="Berlin", ad_read=True, fit_deg=fit)
        j.areas = ["education", "geo_degree"]
        return rules.after_reading([j], set())[0].areas
    assert after("") == ["education"]
    assert after("Studium der Sozialwissenschaften") == ["education", "geo_degree"]


def test_ads_are_read_again_when_a_field_is_new():
    """Die Passung zum Studium wird je Fachgebiet gemerkt. Kommt ein Fachgebiet dazu, wird die Anzeige noch einmal gelesen."""
    s = Job(source="Arbeitsagentur", title="Bildungsreferent*in", url="u", place="Berlin")
    entry = {"v": details.CACHE_VERSION, "read": True, "date": "2026-12-23", "hq": "", "gm": "", "nl": 1, "bd": 1, "gp": 1,
             "sm": {"geo": ["near", "Studium der Sozialwissenschaften"]}}
    s.areas = ["geo_degree"]
    assert details._usable(s, entry)
    s.areas = ["education", "geo_degree"]
    assert not details._usable(s, entry)
    entry["sm"]["ling"] = ["", ""]
    assert details._usable(s, entry)
    assert details._usable(s, {**entry, "read": False, "sm": {}})  # nicht lesbar: nicht jedes Mal neu


# ---------- Suche in Berlin für Linguistik und DaF ----------

def test_berlin_is_searched_for_linguistics_without_marketing(monkeypatch):
    cfg = config()
    areas = ["daf", "marketing", "education", "humanities"]
    aa = terms.source_terms("arbeitsagentur", cfg["sources"], areas, [])
    berlin = next(p for p in aa["locations"] if p.get("where") == "Berlin")
    assert "Texter" in berlin["skip_terms"] and "Bildungsreferent" not in berlin["skip_terms"]
    calls = []

    class Net:
        def get(self, url, params=None, headers=None):
            calls.append((params["was"], params.get("wo")))
            return type("R", (), {"json": lambda self: {"stellenangebote": []}})()
    arbeitsagentur.search(Net(), {**aa, "search_terms": ["Texter", "Bildungsreferent", "DaF"], "offer_types": [1]})
    assert ("Texter", "Stuttgart") in calls and ("Texter", "Berlin") not in calls
    # DaF und seit dem 27.12.2026 auch Bildung und Redaktion bundesweit. War die Suche vollständig, braucht es keine im Umkreis
    for term in ("DaF", "Bildungsreferent"):
        assert (term, None) in calls and not {(term, "Berlin"), (term, "Stuttgart")} & set(calls)
    # Die eigene Suche der Kulturgeographie bleibt, wie sie war
    geo = terms.geo_terms("arbeitsagentur", cfg["sources"], ["geo_urban"])
    assert geo["locations"] == [{"where": "Berlin", "radius": 50}]


def test_a_term_needed_by_another_area_is_not_skipped():
    q = {"arbeitsagentur": {"search_terms": ["DaF"], "search_terms_marketing": ["Texter", "Volontariat"],
                            "search_terms_humanities": ["Volontariat"],
                            "locations": [{"where": "Berlin", "radius": 50, "without": ["marketing"]}, {}]}}
    c = terms.source_terms("arbeitsagentur", q, ["daf", "marketing", "humanities"], [])
    assert c["locations"][0]["skip_terms"] == ["Texter"]
    assert "skip_terms" not in q["arbeitsagentur"]["locations"][0]  # die Konfiguration bleibt unverändert


def test_indeed_searches_more_places(monkeypatch):
    calls = []
    monkeypatch.setattr(indeed, "_jobspy", lambda: lambda **kw: calls.append((kw.get("location"), kw["search_term"], kw.get("distance"))) or [])
    monkeypatch.setattr(indeed, "_postings", lambda rows, *a: [])
    q = {"indeed": {"location": "Stuttgart", "radius": 50, "search_terms": ["DaF"], "search_terms_marketing": ["Texter"],
                    "local_areas": ["marketing"], "remote": False, "countries_abroad": [], "search_terms_english": [],
                    "more_locations": [{"where": "Berlin", "radius": 40, "without": ["marketing"]}]}}
    c = terms.source_terms("indeed", q, ["daf", "marketing"], [])
    c.update(abroad=False)
    indeed.search(c)
    places_of = {t: {w for w, term, _ in calls if term == t} for t in ("DaF", "Texter")}
    assert places_of == {"DaF": {"Stuttgart", "Berlin", "Deutschland"}, "Texter": {"Stuttgart"}}
    assert ("Berlin", "DaF", 25) in calls  # Indeed rechnet in Meilen: 40 km sind 25 Meilen
    assert not terms.geo_terms("indeed", q, ["geo_urban"]).get("more_locations")


def test_config_searches_forensic_terms_and_dutch_titles():
    q = config()["sources"]
    aa, ind = (terms.source_terms(n, q, ["daf", "linguistics", "forensic", "language_services"], []) for n in ("arbeitsagentur", "indeed"))
    assert {"OSINT", "Verfassungsschutz", "forensische Linguistik"} <= set(aa["search_terms"]) & set(ind["search_terms"])
    assert {"taalkundige", "linguïst"} <= set(ind["terms_by_language"]["nl"])
    assert {"Berlin", "Stuttgart"} <= {p.get("where") for p in aa["locations"]}


# ---------- Niederländische Titel, MPI Nijmegen ----------

@pytest.mark.parametrize("title, area", [
    ("Taalkundige (m/v/x)", "linguistics"), ("Linguïst spraaktechnologie", "linguistics"), ("Docent-onderzoeker taalwetenschap", "linguistics"),
    ("Taaladviseur gemeente Leiden", "language_services"), ("Projectmanager vertalingen", "language_services"),
    ("INTERNSHIP AT PSYCHOLOGY OF LANGUAGE DEPARTMENT", "linguistics"),
    ("Research assistant in the Multimodal Language Department", "linguistics")])
def test_dutch_titles_and_psycholinguistics(title, area):
    assert area in F.areas_of(Job(source="Indeed Netherlands", title=title, url="u", place="Leiden", country="Niederlande"))


# ---------- Neue Quellen ----------

def test_bamf_list_links_to_interamt_with_the_number_in_the_query():
    """Die Adressen unterscheiden sich nur in der Abfrage (stelle?id=...), sie darf nicht wegfallen."""
    html = """<main><table><tr><td><a href="https://interamt.de/koop/app/stelle?id=1519579">mehrere Entscheiderinnen bzw. Entscheider
    (w/m/d) Stuttgart-Weilimdorf BAMF-2026-311</a></td><td>Stuttgart (gehobener Dienst)</td><td>08.01.2027</td></tr>
    <tr><td><a href="https://interamt.de/koop/app/stelle?id=1523200">eine Volljuristin bzw. ein Volljurist (w/m/d), BAMF-2026-390</a></td>
    <td>Nürnberg</td><td>10.01.2027</td></tr></table></main>"""
    entry = next(e for e in config()["sources"]["pages"]["list"] if "bamf.de" in e["url"])
    found = pages.watch(type("N", (), {"text": lambda self, url: html})(), entry, {})
    assert [s.url[-7:] for s in found] == ["1519579", "1523200"]
    assert found[0].employer == "Bundesamt für Migration und Flüchtlinge"
    assert F.score(found[0], areas=ALL) and found[0].areas == ["forensic"]
    assert not F.score(found[1], areas=ALL)


def test_interamt_names_the_place_with_its_postal_code():
    assert places.from_text("Behörde: BAMF Einsatzort PLZ / Ort: 70499 Stuttgart Einsatzort Straße: Beispielweg 1") == "Stuttgart"
    assert places.from_text("Einsatzort PLZ / Ort 90461 Nürnberg | Einsatzdauer unbefristet") == "Nürnberg"


def test_police_list_covers_all_authorities_of_the_state():
    """Die Liste der Polizei Stuttgart zeigt die Stellen aller Dienststellen des Landes, auch die des Landeskriminalamts."""
    html = """<main><ul><li><a href="https://lka.polizei-bw.de/stellenangebote/phonetikerin-phonetiker-w-m-d/">Phonetikerin/Phonetiker (w/m/d)</a></li>
    <li><a href="https://ppaalen.polizei-bw.de/stellenangebote/sachbearbeiter-in-operative-analyse/">Sachbearbeiter/in Operative Analyse (VeRA BW)</a></li>
    <li><a href="/stellenangebote/buerobeschaeftigte-w-m-d-polizei-stuttgart/">Bürobeschäftigte (w/m/d)</a></li>
    <li><a href="https://ppaalen.polizei-bw.de/stellenangebote/ihre-ansprechpartner-fuer-stellenausschreibungen/">Ihre Ansprechpartner für
    Stellenausschreibungen</a></li></ul></main>"""
    entry = next(e for e in config()["sources"]["pages"]["list"] if "polizei-bw.de" in e["url"])
    found = pages.watch(type("N", (), {"text": lambda self, url: html})(), entry, {})
    assert [s.title for s in found if F.score(s, areas=ALL)] == ["Phonetikerin/Phonetiker (w/m/d)", "Sachbearbeiter/in Operative Analyse (VeRA BW)"]
    assert next(s for s in found if "lka." in s.url).employer == "Landeskriminalamt Baden-Württemberg"
    assert next(s for s in found if "ppaalen." in s.url).employer == "Polizei Baden-Württemberg"


def test_feed_titles_that_are_only_a_number_use_the_text():
    """FU Berlin (Feed vom 23.12.2026): der Titel ist die Kennung, die Stelle steht im Text."""
    feed = """<?xml version="1.0"?><rss version="2.0"><channel><item><title>GW-LN-CHIC-2026_D</title>
    <link>https://www.fu-berlin.de/jobs/GW-LN-CHIC-2026_D.html</link><description>Wiss. Mitarbeiter*in (Postdoc) (w/m/d)
    Vollzeitbeschäftigung befristet bis 30.06.2030 Entgeltgruppe 13 TV-L FU Kennung: LN-CHIC-2026 Bewerbungsende: 18.01.2027</description></item>
    <item><title>GW-TIPSY_3</title><link>https://www.fu-berlin.de/jobs/GW-TIPSY_3.html</link><description>Wiss. Mitarbeiter*in (Postdoc) (w/m/d)
    für das Projekt TIPSY: Tipping points in river systems Vollzeitbeschäftigung befristet auf 18 Monate Bewerbungsende: 28.12.2026</description></item>
    <item><title>PG-Lehrkraft Ältere deutsche Literatur und Sprache - WM_06_2026</title><link>https://www.fu-berlin.de/jobs/PG-1.html</link>
    <description>Lehrkraft für besondere Aufgaben (w/m/d) Vollzeitbeschäftigung</description></item>
    <item><title>IT-Administration - PR_Team</title><link>https://example.org/2</link><description>Text der Anzeige</description></item>
    <item><title>Volontariat (m/w/d)</title><link>https://example.org/3</link><description>Text der Anzeige</description></item></channel></rss>"""
    titles = [s.title for s in pages.jobs_from_feed(feed, "FU Berlin")]
    assert titles == ["Wiss. Mitarbeiter*in (Postdoc) (w/m/d)",
                      "Wiss. Mitarbeiter*in (Postdoc) (w/m/d) für das Projekt TIPSY: Tipping points in river systems",
                      "Lehrkraft Ältere deutsche Literatur und Sprache", "IT-Administration - PR_Team", "Volontariat (m/w/d)"]


def test_spelled_out_gender_note_is_shortened():
    html = """<main><ul><li><a href="/SharedDocs/stellenangebote/DE/2026-11-30-dozent.html">Dozent/-in (m/w/d (männlich/weiblich/divers)) für
    Recht am ZNAF</a></li></ul></main>"""
    found = pages.jobs_from_links(html, "https://www.verfassungsschutz.de/x", "BfV", "/SharedDocs/stellenangebote/")
    assert found[0].title == "Dozent/-in (m/w/d) für Recht am ZNAF"


def test_universities_count_for_both_fields_of_study():
    """TU Berlin und Uni Potsdam tragen area: humanities und field: geo: ein Lauf nur für die Kulturgeographie fragt sie weiter
    ab, einer nur für Geisteswissenschaften auch. Seiten nur für die Kulturgeographie bleiben dort draußen."""
    both, geo = {"area": "humanities", "field": "geo"}, {"field": "geo"}
    assert cli.page_wanted(both, ["geo_urban"]) and cli.page_wanted(both, ["humanities"]) and not cli.page_wanted(both, ["daf"])
    assert cli.page_wanted(geo, ["geo_urban"]) and not cli.page_wanted(geo, ["humanities"])
    assert not cli.page_wanted({"area": "geo_urban", "field": "geo"}, ["geo_climate"])
    assert cli.page_wanted({}, ["daf"]) and not cli.page_wanted({"area": "humanities"}, ["geo_urban"])


def test_tu_berlin_leaves_out_jobs_for_enrolled_students():
    """67 von 93 Einträgen des Feeds hießen am 23.12.2026 "Studentische Beschäftigung mit 40 Monatsstunden"."""
    item = "<entry><title>{}</title><link href='https://www.jobs.tu-berlin.de/stellenausschreibungen/{}'/><summary>Text</summary></entry>"
    feed = ("<?xml version='1.0' encoding='utf-8'?><feed xmlns='http://www.w3.org/2005/Atom'>"
            + item.format("Studentische Beschäftigung mit 40 Monatsstunden", 1) + item.format("Wiss. Mitarbeiter*in (d/m/w)", 2) + "</feed>")
    found = pages.watch(type("N", (), {"text": lambda self, url: feed})(), page_entry("TU Berlin, Stellenausschreibungen"), {})
    assert [s.title for s in found] == ["Wiss. Mitarbeiter*in (d/m/w)"]
    assert F.score(found[0], areas=ALL) and "humanities" in found[0].areas


@pytest.mark.parametrize("part, employer", [
    ("mpi.nl", "Max-Planck-Institut für Psycholinguistik"), ("verfassungsschutz.de", "Bundesamt für Verfassungsschutz"),
    ("fb-philosophie-und-geisteswissenschaften", "Freie Universität Berlin")])
def test_new_sources_are_in_the_config(part, employer):
    entry = next(e for e in config()["sources"]["pages"]["list"] if part in e["url"])
    assert entry["employer"] == employer and not entry.get("browser_only")


def test_every_page_has_its_own_name():
    names = [e["name"] for e in config()["sources"]["pages"]["list"]]
    assert len(names) == len(set(names))


def test_lists_that_open_their_entries_by_script():
    """MeesterBaan verlinkt seit 23.12.2026 nur noch die gerade geöffnete Stelle, die übrigen Adressen stehen im Quelltext."""
    from hss_job_finder.sources import pages
    html = """<ul><li data-url="/vacature/374605/docent-duits">Docent Duits</li>
      <li onclick="open('https://www.meesterbaan.nl/vacature/374615/docent-duits-2e-gr-03-fte---05-fte')">Docent Duits</li></ul>
      <a href="/vacature/374605/docent-duits" title="Bekijk deze vacature op een volledige pagina">x</a>
      <a href="/vacature/print/374605/docent-duits">Vacature Printen</a><a href="whatsapp://send">Whatsapp</a>
      <script>var list = [{"url": "\\/vacature\\/374700\\/docent-duits-ziektevervanging"}]</script>"""
    entry = {"name": "MeesterBaan", "url": "https://www.meesterbaan.nl/vacatures/duits/utrecht", "link_contains": "/vacature/", "country": "Niederlande"}
    found = pages.jobs_from_addresses(html, entry["url"], entry["name"], entry["link_contains"], entry["country"])
    assert [(j.title, j.url.split("/")[-2]) for j in found] == [("Docent Duits", "374605"), ("Docent Duits 2e gr", "374615"), ("Docent Duits ziektevervanging", "374700")]


def test_volunteers_and_student_jobs_are_recognised():
    from hss_job_finder import filters, highlights
    assert filters.volunteer_position("Politievrijwilliger Open Source Intelligence")
    assert not filters.volunteer_position("Coördinator vrijwilligers")  # bezahlte Stelle, die Ehrenamtliche betreut
    s = Job(source="Indeed", title="Studentische Beschäftigung mit 40 Monatsstunden", url="u", country="Deutschland")
    assert "Einschreibung nötig" in highlights.hurdles(s, {"languages": ["Englisch"], "exclude_requirements": []})
