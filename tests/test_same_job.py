"""Doppelte Anzeigen, Orte und Arbeitgeber, die in der echten Liste vom 22.12.2026 falsch oder leer waren."""
import copy
import itertools

import pytest

from hss_job_finder import geo, places
from hss_job_finder.cli import manual_jobs
from hss_job_finder.duplicates import bundle
from hss_job_finder.model import Job
from hss_job_finder.sources import pages


def job(source, title, employer="", place="", country="Deutschland", url=""):
    return Job(source=source, title=title, employer=employer, place=place, country=country,
               url=url or f"https://example.org/{abs(hash((source, title, employer, place)))}")


SAME = [
    # Titel nennt den Ort, eine Börse kennt den Arbeitgeber nicht
    (job("Jobware", "Lehrkraft für Deutschkurse (m/w/d) in Hatzfeld (Eder)", "Johanniter-Unfall-Hilfe e.V.", "Kassel"),
     job("baito", "Lehrkraft für Deutschkurse (m/w/d) in Hatzfeld (Eder)", "", "Hatzfeld (Eder)")),
    # langer eigener Titel, eine Seite ohne Ort und Arbeitgeber
    (job("Hueber", "CAU Kiel: DaF-Lehrkräfte (m/w/d) zur Unterstützung unseres Teams von Lehrbeauftragten gesucht", "", "Kiel"),
     job("Forum", "CAU Kiel: DaF-Lehrkräfte (m/w/d) zur Unterstützung unseres Teams von Lehrbeauftragten gesucht", "", "", "")),
    # derselbe Arbeitgeber, anders geschrieben
    (job("Indeed", "Bildungsreferent*in (m/w/d) Naturwissenschaften/Pädagogik", "Ijf", "Heilbronn"),
     job("StepStone", "Bildungsreferent*in (m/w/d) Naturwissenschaften/Pädagogik", "Initiative Junge Forscherinnen und Forscher e.V.", "Heilbronn")),
    (job("Indeed", "Lehrkraft (m/w/d) Deutsch", "Berufsbildungszentrum Augsburg der Lehmbaugruppe gGmbH", "Neu-Ulm"),
     job("Arbeitsagentur", "Lehrkraft (m/w/d) Deutsch", "Augsburger Lehmbaugruppe GmbH", "Neu-Ulm")),
    (job("KULTweet", "Kulturmanager:in (m/w/d) für den Kulturverband Sathmarense in Satu Mare", "ifa - Institut für Auslandsbeziehungen", "Satu Mare/ Sathmar", "Rumänien"),
     job("ifa", "Kulturmanager:in (m/w/d) für den Kulturverband Sathmarense in Satu Mare", "Institut für Auslandsbeziehungen", "Sathmar", "Rumänien")),
    (job("Arbeitsagentur", "Lehrkraft (m/w/d) für Deutsch als Zweitsprache (DaZ)", "SIS gemeinnützige gGmbH", "Berlin"),
     job("Klett Gruppe", "Lehrkraft (m/w/d) für Deutsch als Zweitsprache (DaZ)", "SIS Swiss International School gGmbH", "Berlin")),
    # "Lektorin/Lektor" und "Lektor*in" ist derselbe Titel
    (job("Börsenblatt", "Lektorin/Lektor (m/w/d)", "Verlag Klaus Wagenbach", "Berlin"), job("KULTweet", "Lektor*in", "Verlag Klaus Wagenbach GmbH", "Berlin")),
    (job("Arbeitsagentur", "Kulturmanagerin / Kulturmanager (m/w/d) Museum", "Stadt Haselünne", "Haselünne"), job("KULTweet", "Kulturmanager:in Museum", "Stadt Haselünne", "Haselünne")),
    # gebräuchliche Abkürzungen, Jobbörse statt Arbeitgeber, Kürzel in beiden Namen
    (job("Indeed", "Netzwerkkoordinator (m/w/d) Business Improvement Districts", "IHK Berlin", "Berlin"),
     job("StepStone", "Netzwerkkoordinator (m/w/d) Business Improvement Districts", "Industrie- und Handelskammer zu Berlin", "10623 Berlin")),
    (job("Indeed", "Minijob Sozial- und Quartiersmanagement (m/w/d)", "GESOBAU AG", "Berlin"),
     job("Indeed", "Minijob Sozial- und Quartiersmanagement (m/w/d)", "meinestadt.de", "Berlin")),
    (job("KULTweet", "Wissenschaftliche Mitarbeit Wissensmanagement", "DIPF | Leibniz-Institut für Bildungsforschung", "Berlin"),
     job("Indeed", "Wissenschaftliche Mitarbeit Wissensmanagement", "German Institute for International Educational Research (DIPF)", "Berlin")),
]
DIFFERENT = [
    # gleicher Allerweltstitel, verschiedene Arbeitgeber am selben Ort
    (job("Indeed", "Dozent Deutsch als Fremdsprache Hamburg", "Kolping Akademie", "Hamburg"),
     job("Indeed", "Dozent Deutsch als Fremdsprache Hamburg", "Berlitz Deutschland GmbH", "Hamburg")),
    (job("Indeed", "Technischer Redakteur (m/w/d)", "Institut für Berufspädagogik", "Stuttgart"),
     job("Indeed", "Technischer Redakteur (m/w/d)", "Institut für Bildung Stuttgart", "Stuttgart")),
    # Gattungswörter wie Verlag, Leibniz-Institut oder "Berliner" verbinden nichts
    (job("Börsenverein", "Lektor:in (m/w/d) in Vollzeit", "BeBra Verlag", "Berlin"), job("KULTweet", "Lektor*in", "Verlag Klaus Wagenbach GmbH", "Berlin")),
    (job("Indeed", "Wissenschaftliche Mitarbeit", "Leibniz-Institut für Raumbezogene Sozialforschung", "Berlin"),
     job("KULTweet", "Wissenschaftliche Mitarbeit", "Leibniz-Zentrum Moderner Orient", "Berlin")),
    (job("Indeed", "Volontariat Kommunikation", "Berliner Festspiele", "Berlin"), job("KULTweet", "Volontariat Kommunikation", "Berliner Stadtmission", "Berlin")),
    # der Stadtname allein macht aus zwei Einrichtungen nicht eine
    (job("Indeed", "Lehrkraft (m/w/d) Deutsch", "Volkshochschule Stuttgart", "Stuttgart"),
     job("Indeed", "Lehrkraft (m/w/d) Deutsch", "Sprachschule Stuttgart West", "Stuttgart")),
    # Goethe-Institute in verschiedenen Ländern
    (job("Goethe-Institut Bulgarien", "Honorarlehrkräfte", "", "", "Bulgarien"),
     job("Goethe-Institut Ruanda", "Honorarlehrkräfte", "", "", "Ruanda")),
    (job("Forum", "Honorarkräfte für Deutsch als Zweitsprache gesucht", "", "", ""),
     job("Hueber", "Honorarkräfte für Deutsch als Zweitsprache gesucht", "Sprachinstitut Nord", "Lübeck", "Schweden")),
]


@pytest.mark.parametrize("a,b", SAME, ids=[a.title[:30] for a, _ in SAME])
def test_same_job_is_shown_once(a, b):
    assert len(bundle([a, b])) == 1 and len(bundle([b, a])) == 1


@pytest.mark.parametrize("a,b", DIFFERENT, ids=[a.title[:30] for a, _ in DIFFERENT])
def test_different_jobs_stay_apart(a, b):
    assert len(bundle([a, b])) == 2 and len(bundle([b, a])) == 2


def test_a_third_posting_joins_two_groups():
    # Indeed und Glassdoor nennen verschiedene Arbeitgeber, die Jobbörse des Börsenvereins keinen: eine Stelle
    title = "Lektor:in (m/w/d) in Vollzeit, BeBra Verlag, Berlin"
    three = [job("Indeed", title, "Landesverband Nord e. V.", "Berlin"),
             job("Glassdoor", title, "Börsenverein des Deutschen Buchhandels", "Berlin"),
             job("Börsenverein", title, "", "", "")]
    for order in ((0, 1, 2), (2, 1, 0), (1, 2, 0)):
        only, = bundle([copy.deepcopy(three[i]) for i in order])
        assert only.place == "Berlin" and len(only.others) == 2


def test_shortened_titles_of_the_same_job():
    # KULTweet kürzt oder verlängert Titel: "... der Deutschen in Vollzeit, befristet" und "... in Kronstadt/Brașov, Rumänien"
    a = job("KULTweet", "Kulturmanager:in (m/w/d) für das Demokratische Forum der Deutschen in Vollzeit, befristet",
            "ifa - Institut für Auslandsbeziehungen", "Kronstadt/ Brașov, Rumänien", "Rumänien")
    b = job("ifa", "Kulturmanager:in (m/w/d) für das Demokratische Forum der Deutschen in Kronstadt/Brașov, Rumänien",
            "Institut für Auslandsbeziehungen (ifa)", "Kronstadt", "Rumänien")
    c = job("KULTweet", "Kulturmanager:in (m/w/d) für den Kulturverband Sathmarense in Vollzeit, befristet",
            "ifa - Institut für Auslandsbeziehungen", "Satu Mare/ Sathmar, Rumänien", "Rumänien")
    d = job("ifa", "Kulturmanager:in (m/w/d) für den Kulturverband Sathmarense in Satu Mare/Sathmar, Rumänien",
            "Institut für Auslandsbeziehungen (ifa)", "Sathmar", "Rumänien")
    assert len(bundle([a, b, c, d])) == 2 and len(bundle([d, b, c, a])) == 2
    # anderer Ort oder anderer Arbeitgeber: zwei Stellen
    e = job("Indeed", "Lehrkraft Deutsch als Zweitsprache Integrationskurs", "Kolping Akademie", "Ulm")
    f = job("Indeed", "Lehrkraft Deutsch als Zweitsprache Integrationskurs Jugendliche", "Kolping Akademie", "Aalen")
    g = job("Indeed", "Lehrkraft Deutsch als Zweitsprache Integrationskurs Jugendliche", "Berlitz", "Ulm")
    assert len(bundle([e, f, g])) == 3
    # dieselbe Quelle führt zwei Anzeigen eines Arbeitgebers: zwei Stellen (PwC, Arbeitsagentur, 22.12.2026)
    h = job("Arbeitsagentur", "(Senior) Manager - Financial Crime, Compliance & Governance Technology (w/m/d)", "PwC", "Berlin")
    i = job("Arbeitsagentur", "(Senior)Manager - Financial Crime Compliance (w/m/d)", "PwC", "Berlin")
    # ein Minijob ist nicht die volle Stelle
    k = job("Arbeitsagentur", "Social Media Manager / Content Creator (m/w/d) – Minijob", "Rossel", "Kaiserslautern")
    m = job("Indeed", "Social Media Manager / Content Creator (m/w/d) – Teilzeit/Vollzeit", "Rossel", "Kaiserslautern")
    assert len(bundle([h, i])) == 2 and len(bundle([k, m])) == 2


def test_joined_groups_keep_their_addresses():
    # Nach dem Zusammenlegen führt auch eine bekannte Adresse mit anderem Titel zur gemeinsamen Gruppe
    title = "Lektor:in (m/w/d) in Vollzeit, BeBra Verlag, Berlin"
    glassdoor = job("Glassdoor", title, "Börsenverein des Deutschen Buchhandels", "Berlin", url="https://example.org/gd")
    again = job("Google", "Lektor:in BeBra", "BeBra", "Berlin", url="https://example.org/gd")
    only, = bundle([job("Indeed", title, "Landesverband Nord e. V.", "Berlin"), glassdoor, job("Börsenverein", title, "", "", ""), again])
    assert len(only.others) == 3


def test_bundle_prefers_a_city_over_a_country():
    title = "CAU Kiel: DaF-Lehrkräfte (m/w/d) zur Unterstützung unseres Teams von Lehrbeauftragten gesucht"
    only, = bundle([job("Uni Kiel", title, "", "Deutschland"), job("Hueber", title, "", "Kiel")])
    assert only.place == "Kiel"


# ---------- Ort aus dem Titel ----------
@pytest.fixture()
def index():
    i = geo.Index()
    for n, (name, lat, lon) in enumerate([("Potsdam", 52.4, 13.06), ("Berlin", 52.52, 13.41), ("Hamburg", 53.55, 9.99), ("Reutlingen", 48.49, 9.2)]):
        i.cities[("DE", geo.norm(name))] = (lat, lon, 100000, n)
    return i


@pytest.mark.parametrize("title,place,want", [
    ("Stadt- und Regionalplaner/in (m/w/d) (Potsdam)", "", "Potsdam"),                       # SRL
    ("Lektorin/Lektor (m/w/d), Verlag Klaus Wagenbach, Berlin", "", "Berlin"),              # Börsenverein
    ("Lehrkraft für Integrationskurse - Reutlingen", "", "Reutlingen"),
    ("Dozent*in für BSK B2 (400) am Vormittag in Hamburg gesucht", "Conventstr", "Hamburg"),  # Straße statt Ort
    ("Lehrkraft (m/w/d) (Teilzeit)", "", ""),                                                # keine Stadt
    ("Lektorin in Berlin", "Hamburg", "Hamburg"),                                            # die Quelle kennt den Ort
])
def test_place_comes_from_the_title_when_the_source_has_none(index, title, place, want):
    s = job("Test", title, "", place)
    index.annotate([s])
    assert s.place == want and bool(s.geo) == bool(want)


def test_articles_are_no_cities(tmp_path):
    assert places.from_institution("Unterrichten am Goethe-Institut Die Ausbildung dauert ein Jahr") == ("", "")
    assert places.from_institution("Westsächsische Hochschule Zwickau sucht eine Lehrkraft") == ("Zwickau", "")
    assert places.from_institution("Pädagogische Hochschule Ludwigsburg") == ("Ludwigsburg", "")
    for name in ("Hochschule Fresenius", "Hochschule Mittelhessen", "Hochschule Rhein-Main"):
        assert places.from_institution(name + " sucht")[0] == "", name
    # Einträge aus einem älteren Lauf des Skripts tragen das Wort noch als Ort
    f = tmp_path / "browser.yaml"
    f.write_text("checked: '2026-12-19'\nkeep_days: 90\njobs:\n- {title: Grünes Diplom, url: 'https://example.org/1', place: Die, country: Großbritannien}\n", encoding="utf-8")
    import datetime
    assert manual_jobs([str(f)], today=datetime.date(2026, 12, 20))[0].place == ""


# ---------- Arbeitgeber ----------
def test_labels_on_a_card_are_no_employer():
    html = '''<ul><li><h3><a href="/jobs/1">CAU Kiel: DaF-Lehrkräfte (m/w/d)</a></h3><p>Beginn: variabel</p><p>Kiel</p></li>
      <li><h3><a href="/jobs/2">Dozent DaF (m/w/d)</a></h3><p>Sprachschule Nord</p></li></ul>'''
    found = pages.jobs_from_links(html, "https://www.hueber.de/x", "Hueber", "/jobs/")
    assert [s.employer for s in found] == ["", "Sprachschule Nord"]


def test_configured_employer_wins_over_the_guess():
    html = '<ul><li><h3><a href="/stelle/1">Redakteur Testentwicklung (m/w/d)</a></h3><p>vor Ort in Bad Homburg</p></li></ul>'

    class Net:
        def text(self, url, **kw):
            return html
    entry = {"name": "telc (Bad Homburg), Stellen", "url": "https://www.telc.net/x", "link_contains": "/stelle/", "employer": "telc gGmbH"}
    assert [s.employer for s in pages.watch(Net(), entry, {})] == ["telc gGmbH"]


def test_goethe_jobs_name_their_employer_on_the_page():
    from hss_job_finder.report import _row
    assert _row(job("Goethe-Institut Ruanda", "Honorarlehrkräfte", "", "Kigali", "Ruanda"))["employer"] == "Goethe-Institut"
    assert _row(job("Forum", "Honorarlehrkräfte"))["employer"] == ""


def test_contact_person_of_a_feed_is_no_employer():
    # romanistik.de nennt als Autor die Ansprechperson, die Berlin University Alliance den Arbeitgeber
    feed = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Programm mobiklasse.de in Frankreich</title><link href="https://example.org/1"/><author><name>%s</name></author><summary>Text</summary></entry></feed>"""
    names = {"Erika Mustermann": "", "Prof. Dr. Erika Muster-Beispiel": "", "Berlin University Alliance": "Berlin University Alliance",
             "Freie Universität Berlin": "Freie Universität Berlin", "DFKI": "DFKI", "Technische Hochschule Wildau": "Technische Hochschule Wildau"}
    for name, want in names.items():
        assert pages.jobs_from_feed(feed % name, "Test")[0].employer == want, name


def test_job_blog_names_employer_title_and_deadline():
    """Gesines Jobtipps schreibt "Arbeitgeber: Titel, Frist" in den Titel (23.12.2026)."""
    import datetime
    feed = """<?xml version="1.0"?><rss><channel>%s</channel></rss>""" % "".join(
        f"<item><title>{t}</title><link>https://example.org/{i}</link></item>" for i, t in enumerate([
            "Deutsche Chorjugend: Projektmanager:in für bundesweite Singaktionen (m/w/d), 10.1.",
            "Falling Walls Foundation: Project Manager (gn) Programme Berlin Science Week, ohne Bewerbungsfrist",
            "Minor – Projektkontor für Bildung und Forschung: Projektmitarbeit (w/m/d) – Erprobung von KI, 30.12.",
            "The ITSCI Organisation: Reporting Officer, no deadline", "Referent*in Stadtentwicklung (m/w/d)"]))

    class Net:
        def text(self, url, **kw):
            return feed
    found = pages.watch(Net(), {"name": "Gesines Jobtipps", "url": "https://example.org/feed/", "employer_in_title": True}, {}, today=datetime.date(2026, 12, 23))
    assert [(s.employer, s.title, s.deadline) for s in found] == [
        ("Deutsche Chorjugend", "Projektmanager:in für bundesweite Singaktionen (m/w/d)", "2027-01-10"),
        ("Falling Walls Foundation", "Project Manager (gn) Programme Berlin Science Week", ""),
        ("Minor – Projektkontor für Bildung und Forschung", "Projektmitarbeit (w/m/d) – Erprobung von KI", "2026-12-30"),
        ("The ITSCI Organisation", "Reporting Officer", ""), ("", "Referent*in Stadtentwicklung (m/w/d)", "")]


def test_invisible_hyphens_do_not_split_words():
    from hss_job_finder.model import normalize_text
    assert normalize_text("Strate\u00adgische Kommu\u00adni\u00adkation\u200b") == "Strategische Kommunikation"


def test_book_trade_ads_name_publisher_and_town_in_the_title():
    """Die Jobbörse des Börsenvereins schreibt "Titel, Verlag, Ort". Indeed, Glassdoor und stellenanzeigen.de übernehmen
    das und nennen den Verband als Arbeitgeber (23.12.2026)."""
    found = bundle([
        job("Börsenverein des Deutschen Buchhandels, Jobbörse", "Volontariat (m/w/d)/Presse- und Öffentlichkeitsarbeit, Gerstenberg Verlag, Hildesheim", "", "", ""),
        job("Glassdoor, Germanistik", "Volontariat Herstellung Druck und digital, Verlag Frank & Timme, Berlin", "Börsenverein des Deutschen Buchhandels", "Berlin"),
        job("stellenanzeigen.de, Lektorat", "Volontär:in (m/w/d) im Projektmanagement und Lektorat gesucht, Leipzig", "Landesverband Nord e. V.", "Leipzig"),
        job("Indeed", "Referent (m/w/d) für Musik, Kunst und Theater", "Landesverband Nord e. V.", "Kiel"),
        job("Indeed", "Lektorat, Korrektorat, Satz", "Druckerei Meier", "Bonn")])
    assert [(s.title, s.employer, s.place) for s in found] == [
        ("Volontariat (m/w/d)/Presse- und Öffentlichkeitsarbeit", "Gerstenberg Verlag", "Hildesheim"),
        ("Volontariat Herstellung Druck und digital", "Verlag Frank & Timme", "Berlin"),
        ("Volontär:in (m/w/d) im Projektmanagement und Lektorat gesucht", "", "Leipzig"),
        ("Referent (m/w/d) für Musik, Kunst und Theater", "Landesverband Nord e. V.", "Kiel"),
        ("Lektorat, Korrektorat, Satz", "Druckerei Meier", "Bonn")]


def test_the_same_publisher_job_from_two_boards():
    found = bundle([
        job("Indeed", "Lektorin/Lektor (m/w/d), Verlag Klaus Wagenbach, Berlin", "Landesverband Nord e. V.", "Berlin, BE, Germany"),
        job("Börsenblatt medien.jobs, Lektorat", "Lektorin/Lektor", "Verlag Klaus Wagenbach GmbH", "Berlin")])
    assert len(found) == 1 and "Wagenbach" in found[0].employer


def test_unusual_asterisks_are_read_like_the_usual_one():
    from hss_job_finder.model import normalize_text
    assert normalize_text("Mitarbeiter\u2217in") == "Mitarbeiter*in"


def test_contract_words_and_town_after_the_title():
    # Arbeitsagentur und Indeed am 23.12.2026: dieselbe Stelle mit "auf Honorarbasis" und mit "| Honorarbasis | Hamburg"
    a = Job(source="Arbeitsagentur", title="Dozent:in für Deutsch und Schutz & Sicherheit (m/w/d) auf Honorarbasis", url="https://a.example/1",
            employer="Damago GmbH", place="Hamburg", country="Deutschland")
    b = Job(source="Indeed", title="Dozent:in für Deutsch und Schutz & Sicherheit (m/w/d) | Honorarbasis | Hamburg", url="https://b.example/1",
            employer="damago GmbH", place="Hamburg, HH, Germany", country="Deutschland")
    assert len(bundle([a, b])) == 1


def test_institute_with_its_english_name():
    title = "Eine*n wissenschaftliche*n Mitarbeiter*in für das Wissensmanagement"
    a = job("Arbeitsagentur", title, "DIPF Leibniz-Institut für Bildungsforschung und Bildungsinformation", "Berlin")
    b = job("Indeed", title, "German Institute for International Educational Research", "Berlin, BE, Germany")
    assert len(bundle([a, b])) == 1


def test_publisher_job_listed_three_times():
    """Stelle bei Raabe in Stuttgart am 23.12.2026: Klett Gruppe, StepStone und Indeed nennen drei Arbeitgeber."""
    a = job("Klett Gruppe, Stellenangebote", "(Junior-)Redakteur Spanisch/Französisch (m/w/d)", "Dr. Josef Raabe Verlags-GmbH", "Stuttgart")
    b = job("StepStone Stuttgart, redakteur", "(Junior-)Redakteur Spanisch/Französisch (m/w/d)", "Raabe Gesellschaft mit beschränkter Haftung", "70178 Stuttgart")
    c = job("Indeed", "JuniorRedakteur Spanisch/Französisch (m/w/d)", "Ernst Klett AG", "Stuttgart, BW, Germany")
    other = job("Indeed", "Redakteur Spanisch/Französisch (m/w/d)", "Cornelsen Verlag GmbH", "Stuttgart, BW, Germany")
    assert len(bundle([a, b])) == 1 and len(bundle([a, b, c])) == 1 and len(bundle([a, other])) == 2


def test_the_employers_own_page_leads_over_a_job_board():
    title = "(Junior-)Redakteur Spanisch/Französisch (m/w/d)"
    own = job("Klett Gruppe, Stellenangebote", title, "Dr. Josef Raabe Verlags-GmbH", "Stuttgart", url="https://klett.example/1")
    for board in ("StepStone Stuttgart, redakteur", "stellenanzeigen.de, Lektorat", "Jobware, Redaktion"):
        listed = job(board, title, "Raabe Gesellschaft mit beschränkter Haftung", "Stuttgart", url="https://board.example/1")
        listed.context = "Ein langer Anriss, der sonst den Ausschlag gäbe. " * 5
        assert [s.url for s in bundle([listed, copy.deepcopy(own)])] == ["https://klett.example/1"]


def test_short_forms_and_reference_numbers_in_titles():
    """Marbach am 23.12.2026: Das Literaturarchiv gehört der Schillergesellschaft, beide zeigen dasselbe Volontariat."""
    a = job("Deutsches Literaturarchiv Marbach, Stellen", "Wiss Volontär (m/w/d) Kennziffer 26 39", "Deutsches Literaturarchiv Marbach", "Marbach am Neckar")
    b = job("Jobware, Germanistik", "Wissenschaftlicher Volontär (m/w/d)", "Deutsche Schillergesellschaft e.V.", "Marbach")
    c = job("Jobware, Germanistik", "Wissenschaftlicher Mitarbeiter (m/w/d)", "Deutsche Schillergesellschaft e.V.", "Marbach")
    assert len(bundle([a, b])) == 1 and len(bundle([a, c])) == 2
    d, e = (job("Philipps-Universität Marburg", f"Wissenschaftliche*r Projektmitarbeiter*in Ausschreibungs-ID: fb{n}", "Philipps-Universität Marburg", "Marburg") for n in ("10-0045", "09-0012"))
    assert len(bundle([d, e])) == 2  # zwei Kennungen sind zwei Stellen


def test_two_research_posts_of_one_university_stay_apart():
    """Uni Trier, Uni Tübingen: Viele Stellen heißen gleich, das Fach steht nur daneben. Zusammengelegt verschwände die eine mit der anderen."""
    title = "Wissenschaftliche*r Mitarbeiter*in (m/w/d)"
    a = Job(source="Universität Trier", employer="Universität Trier", title=title, url="https://t.de/a51.pdf", place="Trier", context=f"a51/26 {title} FB II Anglistik")
    b = Job(source="Universität Trier", employer="Universität Trier", title=title, url="https://t.de/a60.pdf", place="Trier", context=f"a60/26 {title} FB II Germanistik")
    assert len(bundle([a, b])) == 2
    # IDS Mannheim: drei Hilfskraftstellen in drei Abteilungen
    helpers = [Job(source="IDS", employer="IDS", title="ungeprüfte / geprüfte (BA) studentische Hilfskraft", url=f"https://ids.de/stelle{n}/", place="Mannheim",
                   context=f"in der Abteilung {department}") for n, department in enumerate(("Grammatik", "Pragmatik", "Lexik"))]
    assert len(bundle(helpers)) == 3
    # Dieselbe Stelle auf der Seite der Universität und bei der Arbeitsagentur bleibt eine
    c = Job(source="Arbeitsagentur", employer="Universität Trier", title=title + " Anglistische Linguistik", url="https://aa.de/1", place="Trier")
    d = Job(source="Universität Trier", employer="Universität Trier", title=title + " Anglistische Linguistik", url="https://t.de/a51.pdf", place="Trier")
    assert len(bundle([c, d])) == 1


@pytest.mark.parametrize("a, b, one", [
    # Lauf vom 28.12.2026: Karriereseite der Hochschule und Arbeitsagentur oder Indeed nennen denselben Arbeitgeber verschieden
    (("TU Braunschweig, Verwaltung", "Lehrkraft für besondere Aufgaben (m/w/d) Deutsch als Fremdsprache", "TU Braunschweig", "Braunschweig"),
     ("Arbeitsagentur", "12.29-130/26 Lehrkraft für besondere Aufgaben (m/w/d) Deutsch als Fremdsprache", "Technische Universität Braunschweig", "Braunschweig"), True),
    (("Universität Gießen", "Wissenschaftliche/r Mitarbeiter/in (m/w/d) Deutsch als Zweitsprache", "Universität Gießen", "Gießen"),
     ("Arbeitsagentur", "Wissenschaftliche/r Mitarbeiter/in (m/w/d) Deutsch als Zweitsprache", "Justus-Liebig-Universität", "Gießen, Lahn"), True),
    (("BTU Cottbus-Senftenberg", "Redakteur*in (m/w/d) Standortkommunikation", "BTU Cottbus-Senftenberg", "Senftenberg"),
     ("Indeed", "Redakteur*in (m/w/d) Standortkommunikation", "Landesregierung Brandenburg", "Senftenberg, BB, Germany"), True),
    (("Arbeitsagentur", "Gehobene Redakteurin (m/w/d) 2298", "MDR- Mitteldeutscher Rundfunk", "Erfurt"),
     ("Indeed", "Gehobene Redakteurin (m/w/d)", "Mitteldeutscher Rundfunk", "Erfurt, TH, Germany"), True),
    # Zwei Universitäten in einer Stadt, zwei Jahrgänge, zwei Behörden
    (("Freie Universität Berlin", "Wissenschaftliche*r Mitarbeiter*in Linguistik", "Freie Universität Berlin", "Berlin"),
     ("Humboldt-Universität", "Wissenschaftliche*r Mitarbeiter*in Linguistik", "Humboldt-Universität zu Berlin", "Berlin"), False),
    (("ActiLingua Academy", "Deutschlehrer:in Summer Camp 2026", "ActiLingua Academy", "Wien"),
     ("Indeed", "Deutschlehrer:in Summer Camp 2027", "ActiLingua Academy", "Wien"), False),
    (("Arbeitsagentur", "Redakteur*in Standortkommunikation", "Stadt Senftenberg Wirtschaftsförderung GmbH", "Senftenberg"),
     ("Indeed", "Redakteur*in Standortkommunikation", "Lausitz Energie AG", "Senftenberg, BB, Germany"), False),
])
def test_names_of_universities_and_public_employers(a, b, one):
    pair = [job(*a, url="https://a.example/1"), job(*b, url="https://b.example/1")]
    assert (len(bundle(pair)) == 1) is one


def test_joined_groups_lose_no_posting():
    """Bis zum 28.12.2026: Eine Anzeige verband zwei Gruppen, und die nächste Anzeige derselben Stelle leerte sie. Übrig blieb nur diese
    letzte, oft Glassdoor, und die Anzeige mit den Voraussetzungen war weg."""
    title = "Kulturmanager:in (m/w/d) im Projektbüro"
    ads = [job("Jobware", title, "Kulturstiftung Spree", "", "", url="https://jobware.example/1"),
           job("stellenanzeigen.de", title, "", "Berlin", url="https://stellenanzeigen.example/2"),
           job("Indeed", title, "Kulturstiftung Spree", "Berlin", url="https://indeed.example/3"),
           job("StepStone", title, "Kulturstiftung Spree", "Berlin", url="https://stepstone.example/4"),
           job("Glassdoor", title, "Kulturstiftung Spree", "Berlin", url="https://glassdoor.example/5")]
    for order in itertools.permutations(ads):
        jobs = bundle([copy.deepcopy(s) for s in order], last={"Glassdoor"})
        assert len(jobs) == 1 and jobs[0].source != "Glassdoor", [s.source for s in order]
        assert {jobs[0].url} | {o["url"] for o in jobs[0].others} == {s.url for s in ads}, [s.source for s in order]


# Diesen Titel schreiben viele Hochschulen aus
LFBA = "Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremdsprache"


def test_the_same_common_title_at_three_universities():
    """28.12.2026: hochschul-job.de nennt keinen Ort. Seine Anzeige verband Regensburg, Braunschweig und Zwickau zu einer Stelle, und weil
    Regensburg eine Promotion verlangt, fielen alle drei weg."""
    ads = [job("Universität Regensburg", LFBA, "Universität Regensburg", "Regensburg"),
           job("TU Braunschweig, Verwaltung", LFBA, "TU Braunschweig", "Braunschweig"),
           job("Arbeitsagentur", f"{LFBA} (unbefristet)", "Westsächsische Hochschule Zwickau", "Zwickau"),
           job("hochschul-job.de", LFBA, "", "", "")]
    for order in itertools.permutations(ads):
        assert len(bundle([copy.deepcopy(s) for s in order])) == 4, [s.source for s in order]
    # Nach dem Lesen steht fest, welche Hochschule es ist
    ads[3].employer, ads[3].place = "Universität Regensburg", "Regensburg"
    for order in itertools.permutations(ads):
        jobs = bundle([copy.deepcopy(s) for s in order])
        assert sorted((s.place, len(s.others)) for s in jobs) == [("Braunschweig", 0), ("Regensburg", 1), ("Zwickau", 0)], [s.source for s in order]


def test_an_ad_without_a_place_joins_only_when_it_is_clear_where():
    title = "Wissenschaftliche/r Mitarbeiter/in (m/w/d) - Romanische Sprachwissenschaft / Linguistik"
    rostock, nowhere = job("Universität Rostock", title, "Universität Rostock", "Rostock"), job("romanistik.de", title, "", "", "")
    assert len(bundle([copy.deepcopy(rostock), copy.deepcopy(nowhere)])) == 1 and len(bundle([copy.deepcopy(nowhere), copy.deepcopy(rostock)])) == 1
    other = job("Universität Gießen", title, "Universität Gießen", "Gießen")
    for order in itertools.permutations([rostock, nowhere, other]):
        jobs = bundle([copy.deepcopy(s) for s in order])
        assert sorted(s.place for s in jobs) == ["", "Gießen", "Rostock"], [s.source for s in order]


def test_two_schools_in_one_city_with_the_same_common_title():
    title = "Lehrkraft für Deutsch als Fremd- und Zweitsprache in Integrationskursen"
    two = [job("Arbeitsagentur", title, "Sprachschule Alster GmbH", "Hamburg"), job("Indeed", title, "Bildungswerk Elbe e. V.", "Hamburg")]
    assert len(bundle(two)) == 2

def test_a_title_cut_with_dots_is_the_same_job_even_in_one_source():
    # Arbeitsagentur, 28.12.2026: dieselbe Stelle einmal mit gekürztem und einmal mit vollem Titel
    short = job("Arbeitsagentur", "Mitarbeiter:in (m/w/d) in der Verwaltung der Volkshochschule d...", "Stadt Erftstadt", "Erftstadt", url="https://ba.example/1")
    full = job("Arbeitsagentur", "Mitarbeiter:in (m/w/d) in der Verwaltung der Volkshochschule der Stadt Erftstadt", "Stadt Erftstadt", "Erftstadt", url="https://ba.example/2")
    for order in ([short, full], [full, short]):
        only, = bundle([copy.deepcopy(s) for s in order])
        assert only.title.endswith("Stadt Erftstadt") and len(only.others) == 1
    elsewhere = job("Arbeitsagentur", full.title, "Stadt Brühl", "Brühl", url="https://ba.example/3")
    assert len(bundle([copy.deepcopy(short), elsewhere])) == 2
    # Ohne Punkte sind es in einer Quelle zwei Anzeigen
    plain = job("Arbeitsagentur", "Mitarbeiter:in (m/w/d) in der Verwaltung der Volkshochschule", "Stadt Erftstadt", "Erftstadt", url="https://ba.example/4")
    assert len(bundle([plain, copy.deepcopy(full)])) == 2


def test_the_same_job_despite_a_common_title():
    # Euro-Schulen nennen sich bei Glassdoor mit Kürzel, die Universität Gießen dort auf Englisch
    title = "Lehrkraft (m/w/d) für Deutsch als Zweit-/Fremdsprache (DaZ/DaF)"
    schools = [job("Arbeitsagentur", title, "Euro-Schulen-Organisation GmbH", "Heidelberg, Neckar"), job("Euro-Schulen", title, "Euro-Schulen", "Heidelberg"),
               job("Glassdoor", title, "ESO - Euro-Schulen-Organisation", "Heidelberg")]
    title = "Wissenschaftliche/r Mitarbeiter/in (m/w/d) Deutsch als Zweitsprache"
    giessen = [job("Arbeitsagentur", title, "Justus-Liebig-Universität", "Gießen, Lahn"), job("Universität Gießen", title, "Universität Gießen", "Gießen"),
               job("Indeed", title, "Justus-Liebig-Universität Gießen", "Gießen, HE, Germany"), job("Glassdoor", title, "Justus Liebig University Giessen", "Gießen")]
    # dieselbe Kennziffer, einmal ohne Ort und Arbeitgeber
    title = "Lehrkraft für besondere Aufgaben Deutsch als Fremdsprache und Französisch (m/w/d), Kennziffer W 1552"
    saar = [job("Arbeitsagentur", title, "Hochschule für Technik und Wirtschaft des Saarlandes", "Saarbrücken"), job("service.bund.de", title, "", "", "")]
    # zweimal dasselbe im selben Forum
    title = "Hochschule Fulda sucht DAF-Lehrkraft Präsenz"
    forum = [job("Forum", title, "", "", "", url="https://forum.example/1"), job("Forum", title, "", "", "", url="https://forum.example/2")]
    for group in (schools, giessen, saar, forum):
        for order in itertools.permutations(group):
            assert len(bundle([copy.deepcopy(s) for s in order])) == 1, [f"{s.source}: {s.employer}" for s in order]


def test_a_job_at_a_goethe_institute_on_another_board():
    # Deutsch-Französisches Jugendwerk, 28.12.2026: Als Arbeitgeber stand dort das Jugendwerk selbst (OFAJ), und die Stelle stand zweimal auf der Seite
    title = "Lehrkraft für Deutsch als Fremdsprache"
    board = job("Deutsch-Französisches Jugendwerk, Stellenmarkt", f"{title} am Goethe-Institut Lyon", "OFAJ", "Lyon", "Frankreich")
    own, paris = job("Goethe-Institut Frankreich", f"{title} Lyon", "", "", "Frankreich"), job("Goethe-Institut Frankreich", f"{title} Paris", "", "", "Frankreich")
    for order in itertools.permutations([board, own, paris]):
        jobs = bundle([copy.deepcopy(s) for s in order])
        assert sorted((s.source, s.place, len(s.others)) for s in jobs) == [("Goethe-Institut Frankreich", "", 0), ("Goethe-Institut Frankreich", "Lyon", 1)]
    alone = bundle([copy.deepcopy(board)])[0]
    assert (alone.employer, alone.title) == ("Goethe-Institut", board.title)
    named = bundle([job("Indeed", "Assistenz am Goethe-Institut Rom", "Goethe-Institut e.V.", "Rom", "Italien")])[0]
    assert named.employer == "Goethe-Institut e.V."


def test_the_country_comes_from_the_same_town():
    """DeutschAkademie (28.12.2026): dieselbe Stelle in Frankfurt, Stuttgart und Wien, auf der Seite stand "Frankfurt, Österreich"."""
    def job(place, country, number):
        return Job(source="DeutschAkademie", title="Deutsch-Trainer:in (DaF/DaZ) auf Honorarbasis", employer="DeutschAkademie", place=place,
                   country=country, url=f"https://x.example/job/{number}")
    main, = bundle([job("Frankfurt", "", 1), job("Stuttgart", "", 2), job("Wien", "Österreich", 3)])
    assert (main.place, main.country) in (("Frankfurt", ""), ("Stuttgart", ""), ("Wien", "Österreich"))
    main, = bundle([job("Frankfurt", "", 1), job("Frankfurt", "Deutschland", 2)])
    assert (main.place, main.country) == ("Frankfurt", "Deutschland")
    main, = bundle([job("Frankfurt", "", 1), job("", "Deutschland", 2)])
    assert (main.place, main.country) == ("Frankfurt", "Deutschland")


@pytest.mark.parametrize("place, address, want", [
    # Durchsicht aller Orte der Seite am 28.12.2026: Die Postleitzahl war bekannt, als Ort stand trotzdem die Straße da
    ("Conventstr", "Conventstr 14, 22089 Hamburg", "Hamburg"),
    ("Esplande", "Esplanade 6, 20354 Hamburg", "Hamburg"),
    ("Berlin", "Musterstraße 1, 22089 Hamburg", "Berlin"),  # die Quelle kennt den Ort
])
def test_a_street_is_no_town(index, place, address, want):
    index.postal.update({("DE", "22089"): (53.57, 10.06), ("DE", "20354"): (53.56, 9.99)})
    s = job("Forum", "Dozent*in für BSK B2", "", place)
    s.address = address
    index.annotate([s])
    assert s.place == want and s.geo


def test_teaching_is_no_town(index):
    # "Lehre" ist auch eine Gemeinde bei Wolfsburg
    index.cities[("DE", "lehre")] = (52.33, 10.67, 11000, 99)
    s = job("die deutSCHule", "Werkstudierende: Deutsch als Fremdsprache (DaF) – Lehre (12h/Woche)", "die deutSCHule", "Berlin")
    s.sites = ["Berlin"]
    index.annotate([s])
    assert s.place == "Berlin"


def test_one_job_on_five_boards_is_one():
    """VHS Krefeld (28.12.2026): Einmal ist die Stadt der Arbeitgeber, einmal die Volkshochschule, und die Arbeitsagentur nennt die VHS
    nicht im Titel. Die Stelle stand fünfmal auf der Seite."""
    long, short = "wissenschaftliche/r programmverantwortliche/r Mitarbeiter/in (m/w/d) im Fachbereich Fremdsprachen der VHS", \
                  "wissenschaftliche/r programmverantwortliche/r Mitarbeiter/in (m/w/d) im Fachbereich Fremdsprachen"
    ads = [job("service.bund.de", long.replace("e/r p", "e/r / p"), "Stadt Krefeld", "Krefeld"), job("Arbeitsagentur", short, "Stadt Krefeld", "Krefeld"),
           job("Indeed", long, "Volkshochschule Krefeld", "Krefeld, NW, Germany"), job("Indeed", long, "Stadt Krefeld", "Krefeld, NW, Germany"),
           job("VHS Krefeld", long, "VHS Krefeld", "Krefeld")]
    for n, order in enumerate(itertools.permutations(range(5))):
        if n % 7 == 0:
            assert len(bundle([copy.deepcopy(ads[i]) for i in order])) == 1, order


def test_a_city_and_its_adult_education_centre():
    teacher = "Lehrkraft für Integrationskurse (m/w/d)"
    assert len(bundle([job("Indeed", teacher, "Stadt Krefeld", "Krefeld"), job("VHS", teacher, "Volkshochschule Krefeld", "Krefeld")])) == 1
    assert len(bundle([job("Indeed", teacher, "Stadt Krefeld", "Krefeld"), job("AWO", teacher, "AWO Kreisverband", "Krefeld")])) == 2


def test_the_same_wording_is_the_same_job_even_under_other_employers():
    # Erzbischöfliches Ordinariat (Arbeitsagentur), Erzbistum Berlin und Caritasverband (Indeed) am 28.12.2026: eine Ausschreibung, drei Arbeitgeber
    asked = "ein erfolgreich abgeschlossenes Hochschulstudium (Bachelor) mit den Schwerpunkten Umweltingenieurwesen, Energie- und Umwelttechnik"

    def ad(source, employer, said):
        s = Job(source=source, title="Sachbearbeiter:in Klimaschutz (m/w/d)", url=f"https://x.example/{employer}", employer=employer, place="Berlin")
        s.degree_fit = {"geo": ["near", said]}
        return s
    same = [ad("Arbeitsagentur", "Erzbischöfl. Ordinariat Zentrale Verwaltung", asked), ad("Indeed", "Erzbistum Berlin KdöR", asked), ad("Indeed", "Deutscher Caritasverband e. V.", asked + ".")]
    assert len(bundle(same)) == 1
    other = ad("Indeed", "Bezirksamt Pankow von Berlin", "Abgeschlossenes Studium der Umweltwissenschaften oder Geographie mit Berufserfahrung")
    assert len(bundle([*same, other])) == 2
    assert len(bundle([ad("Indeed", "Firma A", ""), ad("Indeed", "Verein B", "")])) == 2


def test_hueber_names_the_school_on_its_card():
    """Karte vom 31.12.2026: Unter der Zeile mit dem Beginn steht die Schule in einer eigenen Liste."""
    card = """<li class="ais-Hits-item"><div class="job-teaser"><div class="job-teaser__flags"><span>Deutsch</span></div>
      <h2 class="job-teaser__title"><a href="/jobs/%s">%s</a></h2><div class="job-teaser__time"><strong>Beginn:</strong> 01.02.2027</div>
      <ul class="job-teaser__location">%s</ul><div class="job-teaser__buttons"><a href="/jobs/%s">Zur Anzeige</a></div></div></li>"""
    html = "<ul>" + card % ("a", "Trainer:in - Deutsch als Fremdsprache in Solingen (m/w/d)", "<li><svg></svg> WBS GRUPPE</li>", "a") + \
        card % ("b", "Erfahrener DaF Lehrer für Online Unterricht", "", "b") + "</ul>"
    found = pages.jobs_from_links(html, "https://www.hueber.de/x", "Hueber", "/jobs/")
    assert [(s.title[:12], s.employer) for s in found] == [("Trainer:in -", "WBS GRUPPE"), ("Erfahrener D", "")]


@pytest.mark.parametrize("line, place, country", [
    ("Opernring 1 Stiege E 1010 Wien Österreich", "Wien", "Österreich"),
    ("KIT, Campus Süd 76131 Karlsruhe Baden-Württemberg Deutschland", "Karlsruhe", ""),
    ("Mainzer Landstraße 349 60326 Frankfurt am Main Hessen Deutschland", "Frankfurt am Main", ""),
    ("Lütjenburger Strasse 40 24306 Schleswig-Holstein Deutschland", "", ""),  # der Ort fehlt, das Bundesland ist keiner
    ("Mönckebergstr. 11 20095 Deutschland", "", ""),
])
def test_the_address_line_of_an_ad_names_the_place(line, place, country):
    text = f"« Zurück zur Übersicht Deutsch Vor Ort Lehrauftrag DaF Beginn: nach Absprache • {line} • Studienkolleg Beschreibung Wir suchen"
    s = job("Hueber", "Lehrauftrag DaF", "")
    s.country = ""
    places.complete(s, text)
    assert (s.place, s.country) == (place, country)
