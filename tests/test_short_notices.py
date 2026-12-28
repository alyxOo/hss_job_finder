"""Kurze Meldungen, die nur auf die eigentliche Ausschreibung verweisen, und Fristen auf Französisch, Niederländisch usw. (28.12.2026)."""
from datetime import date

import pytest
import requests

from hss_job_finder import details, facts, requirements as req, rules
from hss_job_finder.duplicates import bundle
from hss_job_finder.model import Job
from hss_job_finder.sources import pages

AD = ("<html><body><main><h1>{title}</h1><h2>Ihr Profil</h2><ul><li>abgeschlossenes wissenschaftliches Hochschulstudium</li>"
      "<li>abgeschlossene Promotion im Fach</li></ul><p>" + "Wir bieten eine vielseitige Tätigkeit. " * 30 + "</p></main></body></html>")


class Net:
    """Liefert vorbereitete Seiten und merkt sich, welche geholt wurden."""

    def __init__(self, sites, barred=()):
        self.sites, self.barred, self.asked, self.blocked = sites, barred, [], set()

    def allowed(self, url):
        return not any(b in url for b in self.barred)

    def get(self, url, **kw):
        self.asked.append(url)
        r = requests.Response()
        r.url, r.status_code, r.encoding = url, 200, "utf-8"
        body = self.sites[url]
        r._content = body if isinstance(body, bytes) else body.encode()
        r.headers["Content-Type"] = "application/pdf" if isinstance(body, bytes) else "text/html; charset=utf-8"
        return r


def notice(link, title="Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache", around="Alle Informationen unter {}"):
    return f"<html><body><nav><a href='https://x.example/stellenanzeige/menue-1'>Stellenanzeige</a></nav><main><h1>{title}</h1><p>{around.format(link)}</p></main></body></html>"


FOLLOW = {
    # FaDaF: Der Link heißt wie seine Adresse
    "address": ("https://www.fadaf.example/stellenanzeige/bielefeld", "https://jobs.uni.example/job/view/5289/lehrkraft-daf?page_lang=de",
                '<a href="{0}">{0}</a>'),
    # Börsenblatt
    "original": ("https://medienjobs.example/job/lektorin", "https://wpjobs.blob.example/jobs/01a231c7-7fd2/index.html",
                 '<a href="{0}">Originalinserat anzeigen</a>'),
    # Erasmus-Universität: die Anzeige gibt es nur auf Englisch, auf demselben Server
    "english": ("https://www.eur.example/werken/vacatures/international-relations-manager", "https://www.eur.example/en/vacancies/international-relations-manager",
                '<a href="{0}"><span> Bekijk Engelstalige vacature </span></a>'),
    "named": ("https://verband.example/news/stelle", "https://www.traeger.example/karriere/lehrkraft-deutsch-als-zweitsprache",
              'Mehr dazu: <a href="{0}">Zur vollständigen Stellenausschreibung</a>'),
    # Stellenbörse einer Behörde, die nur Eckdaten nennt
    "offer": ("https://service.bund.example/stellenangebote/stellenangebote-detail/lehrkraft-daf", "https://karriere.stadt.example/stellen/lehrkraft-daf-61-2026",
              'Kurzinfo: Vollzeit, unbefristet <a href="{0}">Stellenangebot</a>'),
}


@pytest.mark.parametrize("name", FOLLOW)
def test_a_short_notice_leads_to_the_real_ad(name):
    url, target, link = FOLLOW[name]
    title = "Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache"
    net = Net({url: notice(link.format(target)), target: AD.format(title=title)})
    s = Job(source="Test", title=title, url=url, areas=["daf"])
    text = details.fetch_text(net, s)
    assert net.asked == [url, target] and "abgeschlossene Promotion" in text
    facts.from_text(s, text, True)
    assert rules.doctoral(s)


@pytest.mark.parametrize("target,label", [
    ("https://fusionforenergy.example/vacancies/", "Vacancy notice"),                      # die Liste, nicht die Anzeige
    ("https://www.uni.example/", "https://www.uni.example/"),                              # die Startseite
    ("https://www.facebook.com/uni/posts/12345678", "https://www.facebook.com/uni/posts/12345678"),
    ("https://uni.example/bewerbungsformular/2027-15", "https://uni.example/bewerbungsformular/2027-15"),
    ("https://uni.example/datenschutz/hinweise-zum-verfahren-2027", "https://uni.example/datenschutz/hinweise-zum-verfahren-2027"),
    ("https://uni.example/ueber/unsere-schoene-stadt-am-fluss", "Leben in der Stadt"),
    ("https://stadt.example/karriere/", "Stellenangebot"),                                 # die Übersicht der Stadt
])
def test_other_links_of_a_notice_are_not_followed(target, label):
    url = "https://verband.example/stelle/1"
    net = Net({url: notice(f'<a href="{target}">{label}</a>')})
    details.fetch_text(net, Job(source="Test", title="Lehrkraft Deutsch als Fremdsprache", url=url))
    assert net.asked == [url]


def test_the_linked_page_must_be_about_this_job_and_open_to_programs():
    url, target, link = FOLLOW["address"]
    title = "Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache"
    other = Net({url: notice(link.format(target)), target: AD.format(title="Sekretariat im Dekanat (m/w/d)")})
    assert "Promotion" not in details.fetch_text(other, Job(source="Test", title=title, url=url))
    barred = Net({url: notice(link.format(target))}, barred=["jobs.uni.example"])
    details.fetch_text(barred, Job(source="Test", title=title, url=url))
    assert barred.asked == [url]


def test_the_file_named_in_the_query_is_the_ad():
    # EU Careers: Die Ausschreibung liegt als Datei daneben, ihr Name steht hinter dem Fragezeichen. Das Bewerbungsformular ist sie nicht.
    html = ('<main><a href="/document/download/c858_en?filename=Single%20application%20form%20TA_EN_Nov2026_1.pdf">Download</a>'
            '<a href="/document/download/c5d0_en?filename=DGT%20COM%202026%202118_0.pdf">Download</a></main>')
    assert details._other_page(html, "https://eu-careers.example/jobs/linguist-assistant-0_en") \
        == "https://eu-careers.example/document/download/c5d0_en?filename=DGT%20COM%202026%202118_0.pdf"


def test_files_of_federal_authorities_are_the_ad():
    # Bundesbehörden hängen an die Adressen ihrer PDF-Dateien "?__blob=publicationFile"
    html = ('<main><a href="/SharedDocs/Datenschutz/hinweise.pdf?__blob=publicationFile&amp;v=5">Datenschutz (PDF)</a>'
            '<a href="/IMPORTE/2026/12/6679645.pdf?__blob=publicationFile&amp;v=2">Stellenangebot (PDF, 230 KB)</a></main>')
    assert details._other_page(html, "https://behoerde.example/karriere/referent-1") \
        == "https://behoerde.example/IMPORTE/2026/12/6679645.pdf?__blob=publicationFile&v=2"


def word_file(*paragraphs):
    import io, zipfile
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                         + "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs) + "</w:body></w:document>")
    return data.getvalue()


def test_the_ad_may_be_a_word_file():
    # Kangwon National University (FaDaF, 28.12.2026)
    url, target = "https://www.fadaf.example/stellenanzeige/kangwon", "https://www.fadaf.example/uploads/2027_German-Instructor-Position_KNU.docx"
    net = Net({url: notice(f'<a href="{target}">2027_German Instructor Position</a><a href="{target}">Herunterladen</a>', "Lektorin/Lektor für Deutsch"),
               target: word_file("Lektorin oder Lektor für Deutsch", "Abgeschlossenes Masterstudium in Germanistik oder DaF")})
    text = details.fetch_text(net, Job(source="FaDaF", title="Lektorin/Lektor für Deutsch", url=url))
    assert "Abgeschlossenes Masterstudium" in text


def test_a_shared_file_in_a_university_cloud_is_the_ad():
    # Hochschulen legen Ausschreibungen gern in ihre ownCloud oder Nextcloud: Die Datei selbst steht unter "/download"
    html = '<main><p>Lektorat Deutsch</p><a href="https://owncloud.gwdg.example/index.php/s/uBgYZLxqFjoHJrE">Ausschreibung</a></main>'
    assert details._other_page(html, "https://verband.example/stelle/1") == "https://owncloud.gwdg.example/index.php/s/uBgYZLxqFjoHJrE/download"


def test_ads_read_without_any_requirement_are_read_once_more():
    """Bis zum 28.12.2026 galt eine Meldung ohne Voraussetzungen als gelesen. Sie wird einmal nachgelesen, danach nicht noch einmal."""
    entry = {"v": details.CACHE_VERSION, "read": True, "date": date.today().isoformat(), "a": ["Master/Staatsexamen"], "s": [], "wr": details.WORK_RULES,
             "bel": {"Master/Staatsexamen": "TV-L E13: Diese Entgeltgruppe setzt einen Master voraus."}, "sm": {"ling": ["", ""]}, "hq": "", "nl": 1, "tl": 1, "bd": 1, "gp": 1, "dg": 2}
    s = Job(source="FaDaF", title="Lehrkraft Deutsch als Fremdsprache", url="https://www.fadaf.example/1", areas=["daf"])
    assert not details._usable(s, entry)
    assert details._usable(s, {**entry, "on": 1})
    assert details._usable(s, {**entry, "bel": {"Hochschulabschluss": "abgeschlossenes Studium der Germanistik"}, "a": ["Hochschulabschluss"]})
    assert details._usable(Job(source="Arbeitsagentur", title=s.title, url="https://www.arbeitsagentur.de/jobsuche/jobdetail/1-S", areas=["daf"]), entry)


def test_the_ad_is_the_long_article_not_the_first_one():
    # inlingua Kiel: Vor der Anzeige steht ein Anreißer aus dem Blog, ebenfalls als <article>
    html = ("<html><body><div><article><a href='/blog/1'>Sprachförderung im Unternehmen: Wie der Job-BSK Ihre Mitarbeitenden stärkt</a></article></div>"
            "<article class='job-detail'><header><h1>Deutschtrainer*in</h1></header><div><h3>Ihre Aufgaben</h3><ul><li>Durchführung von Deutschkursen für Erwachsene auf "
            "verschiedenen Niveaustufen</li><li>Unterricht in Präsenz, online oder in hybriden Formaten</li></ul>"
            "<h3>Ihr Profil</h3><ul><li>Abgeschlossenes Studium</li></ul></div></article></body></html>")
    text = details.page_text(Job(source="", title="", url="https://x.example"), html)
    assert "Abgeschlossenes Studium" in text and "Job-BSK" not in text


def test_a_link_to_the_page_above_is_not_the_ad():
    # VHS Oberes Nagoldtal: Unter der Anzeige führt "hier" zur Übersicht "Über uns"
    html = ("<html><body><main><div><h3>Lehrkräfte (m/w/d) für Berufssprachkurse (DeuFöV)</h3><p>Voraussetzung: BAMF-Zulassung als Lehrkraft in Integrationskursen.</p>"
            "<p>Unsere Ansprechpersonen finden Sie <a href='/ueber-uns-1'>hier</a>.</p></div></main></body></html>")
    found = pages.jobs_from_page(html, "https://www.vhson.example/ueber-uns-1/kursleitende-gesucht", "VHS")
    assert [s.url.split("#")[0] for s in found if "Berufssprachkurse" in s.title] == ["https://www.vhson.example/ueber-uns-1/kursleitende-gesucht"]


@pytest.mark.parametrize("text,day", [
    ("Les candidatures sont à adresser avant le 2 août 2026.", "2026-08-02"),
    ("Date limite de candidature : jeudi 14 janvier 2027", "2027-01-14"),
    ("Date limite de l'offre : vendredi 29 janvier 2027", "2027-01-29"),
    ("Candidatures jusqu’au 11 janvier 2027", "2027-01-11"),
    ("Envoi d'une lettre de motivation et si possible portfolio avant le 6 janvier 2027", "2027-01-06"),
    ("Déposez lettre de motivation et CV avant le 04/01/2027", "2027-01-04"),
    ("CV et la copie du diplôme le plus élevé) sont à transmettre pour le 10/01/2027", "2027-01-10"),
    ("Merci d'adresser votre candidature au plus tard le 1er février 2027", "2027-02-01"),
    ("Tewerkstellingspercentage 100% Afsluitdatum 09/01/2027", "2027-01-09"),
    ("Ben je geïnteresseerd in deze functie solliciteer dan voor 6 januari 2027", "2027-01-06"),
    ("Stuur je cv en korte motivatie uiterlijk 10 januari 2027", "2027-01-10"),
    ("* Reageer t/m 4 januari 2027", "2027-01-04"),
    ("Sluitingsdatum: Zondag 3 januari 2027", "2027-01-03"),
    ("Sluitingsdatum: 11-01-2027", "2027-01-11"),
    ("*Je kunt reageren tot 3 januari 2027", "2027-01-03"),
    ("Solliciteer dan uiterlijk **18 januari 2027", "2027-01-18"),
    ("Solliciteer Tot en met 3 januari 2027", "2027-01-03"),
    ("Inizio previsto: 15 febbraio 2027. Candidature entro il 15 gennaio 2027", "2027-01-15"),
    ("Fecha límite: 15 de enero de 2027", "2027-01-15"),
    # Beginn, Gespräche und Veröffentlichung sind keine Frist
    ("Poste à pourvoir idéalement pour le 04/01/2027", ""),
    ("Stage du 1er avril au 30 juillet 2027", ""),
    ("Publié le 15 décembre 2026", ""),
    ("De eerste gesprekken zullen plaatsvinden vanaf 13 januari 2027", ""),
    ("Solliciteer voor de functie van docent Duits per 1 februari 2027", ""),
    ("salaris: € 3625 - € 5178 (schaal 9 per 1 januari 2027)", ""),
])
def test_deadlines_in_other_languages(text, day):
    assert req.deadline(text) == day


def test_the_deadline_of_the_list_beats_an_old_one_in_the_text():
    # Landeshauptstadt Düsseldorf (service.bund.de, 28.12.2026): Im Text steht noch die Frist einer früheren Ausschreibung
    def deadline(text):
        s = Job(source="service.bund.de, Geographie", title="Sachbearbeitung für strategische Verkehrsplanung und ÖPNV", url="https://service.bund.example/1",
                context="Anstellungsverhältnis: unbefristet Bewerbungsfrist: 01.01.2027 Erscheinungsdatum: 16.12.2026", areas=["geo_mobility"])
        facts.from_text(s, text, True)
        assert facts.to_cache(s, text, True, 1, "2026-12-28")["dl"] == s.deadline
        return s.deadline
    assert deadline("Bitte bewerben Sie sich bis zum 16.01.2025 über unser Portal.") == "2027-01-01"
    assert deadline("Bitte bewerben Sie sich bis zum 03.01.2027 über unser Portal.") == "2027-01-03"
    assert deadline("Wir freuen uns auf Ihre Bewerbung über unser Portal.") == "2027-01-01"


def test_a_deadline_from_last_january_is_a_typo():
    # Zum Jahreswechsel steht in vielen Anzeigen noch das alte Jahr: "Bewerbung bis 06.01.2026", Beginn am 01.02.2027 (28.12.2026: mindestens sieben Stellen)
    def kept(deadline, **about):
        s = Job(source="Test", title="Projektmitarbeit (m/w/d)", url="https://x.example/1", **about)
        s.deadline = deadline
        return [j.deadline for j in rules.drop_outdated([s], {}, 60, date(2026, 12, 28))]
    assert kept("2026-01-06", start="2027-02-01") == ["2027-01-06"]
    assert kept("2026-01-06", date_text="2026-12-17") == ["2027-01-06"]  # erst lange nach der eigenen Frist veröffentlicht
    assert kept("2026-01-06") == [] and kept("2026-01-06", start="sofort") == []  # nichts spricht gegen das Datum
    assert kept("2026-01-06", date_text="2025-12-15") == []  # eine alte Anzeige
    assert kept("2025-12-10", start="2027-01-01") == []  # auch mit dem richtigen Jahr vorbei
    assert kept("2026-07-15", date_text="2026-12-17") == []  # kein Jahreswechsel in Sicht
    assert kept("2027-01-06", start="2027-02-01") == ["2027-01-06"]


@pytest.mark.parametrize("text, day", [
    # Senatsverwaltung für Mobilität in Berlin (28.12.2026)
    ("Bewerbungsfrist: 03.01.2026. Einstellungstermin ist voraussichtlich der 01.02.2027, befristet bis zum 31.12.2028.", "2027-01-03"),
    ("Veröffentlicht am 14.12.2026. Bitte bewerben Sie sich bis zum 06.01.2026.", "2027-01-06"),
    ("Bewerbungsfrist: 06.01.2026. Wir freuen uns auf Ihre Unterlagen bis 06.01.2027.", "2027-01-06"),
    # eine alte Anzeige, nur ihre Befristung reicht so weit
    ("Bewerbungsfrist: 06.01.2026. Beginn am 01.02.2026, befristet bis zum 31.01.2027.", "2026-01-06"),
    ("Bewerbungsfrist: 06.01.2026. Beginn am 01.02.2026, die Stelle ist zum 31.01.2027 befristet.", "2026-01-06"),
    # Fristen, die noch laufen, bleiben, wie sie sind
    ("Bewerbungsfrist: 06.01.2027. Das zweite Projekt beginnt am 01.02.2028.", "2027-01-06"),
])
def test_other_dates_in_the_ad_correct_the_year_of_the_deadline(text, day):
    assert req.deadline(text, date(2026, 12, 28)) == day


def test_ads_with_a_deadline_long_past_are_read_once_more():
    s = Job(source="Test", title="DaF-Lehrkraft (m/w/d)", url="https://x.example/lehrkraft", areas=["daf"])
    entry = {"v": details.CACHE_VERSION, "read": True, "date": "2026-12-23", "dl": "2026-01-06", "a": ["Hochschulabschluss"], "bel": {"Hochschulabschluss": "Studium"},
             "sm": {"ling": ["own", "Studium DaF"]}, "on": 1, "ph": 1, "nl": 1, "gp": 1, "dg": 3}
    assert not details._usable(s, entry) and details._usable(s, {**entry, "dy": 1})
    assert details._usable(s, {**entry, "dl": "2026-12-20"}) and details._usable(s, {**entry, "dl": ""})


def test_a_salary_table_is_not_a_start_date():
    assert req.start_date("salaris: € 3625 - € 5178 (schaal 9 per 1 januari 2027)") == ""
    assert req.start_date("Docent Duits per 1 februari 2027") == "2027-02-01"


def test_fadaf_names_employer_title_and_deadline():
    def split(title):
        s = Job(source="FaDaF", title=title, url="https://www.fadaf.example/1")
        pages.split_employer_title(s, date(2026, 12, 28))
        return s.employer, s.title, s.deadline
    assert split("Universität Bielefeld sucht sofort eine Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache (45% E13 TV-L), "
                 "Bewerbungsfrist: 07.01.2027") == \
        ("Universität Bielefeld", "Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache (45% E13 TV-L)", "2027-01-07")
    assert split("Westsächsische Hochschule Zwickau sucht sofort eine Lehrkraft für besondere Aufgaben in Deutsch als Fremdsprache (50%) (unbefristet), "
                 "Bewerbungsfrist 03.01.27") == \
        ("Westsächsische Hochschule Zwickau", "Lehrkraft für besondere Aufgaben in Deutsch als Fremdsprache (50%) (unbefristet)", "2027-01-03")
    assert split("KANGWON NATIONAL UNIVERSITY CHUNCHEON CAMPUS sucht ab März Lektorin/Lektor für Deutsch (Invited Professor) für ein Jahr, Bewerbungsfrist 29.12.2026") == \
        ("KANGWON NATIONAL UNIVERSITY CHUNCHEON CAMPUS", "Lektorin/Lektor für Deutsch (Invited Professor) für ein Jahr", "2026-12-29")
    # Die Liste schneidet die Frist manchmal schon ab, die Klammer am Ende bleibt
    assert split("Universität Bielefeld sucht sofort eine Lehrkraft (m/w/d) für besondere Aufgaben (45% E13 TV-L),")[1] == "Lehrkraft (m/w/d) für besondere Aufgaben (45% E13 TV-L)"
    # Was dazwischen steht, gehört zum Titel
    employer, title, _ = split("Universität Duisburg-Essen sucht für den Einsatzort Essen im Bereich DaF/DaZ eine*n Doktorand*in (w/m/d) zu TV-L 13")
    assert employer == "Universität Duisburg-Essen" and "DaF/DaZ" in title and "Doktorand*in" in title
    assert split("Deutsche Chorjugend: Projektmanager:in für Singaktionen (m/w/d), 10.1.")[:2] == ("Deutsche Chorjugend", "Projektmanager:in für Singaktionen (m/w/d)")


def test_a_lector_called_invited_professor_is_no_professorship():
    # Koreanische Universitäten nennen ihre Lektorinnen und Lektoren so (FaDaF, 28.12.2026)
    assert not rules.doctoral(Job(source="FaDaF", title="Lektorin/Lektor für Deutsch (Invited Professor) für ein Jahr", url="u"))
    assert rules.doctoral(Job(source="x", title="Visiting Assistant Professor of German", url="u"))
    assert rules.doctoral(Job(source="x", title="Professur für Deutsch als Fremdsprache", url="u"))


def test_the_same_university_under_two_names():
    def job(source, title, employer, place):
        return Job(source=source, title=title, employer=employer, place=place, url=f"https://{abs(hash((source, title)))}.example/1")
    title = "Wissenschaftliche Mitarbeit auf dem Gebiet Spracherwerb"
    three = [job("Glassdoor", title, "Leibniz University Hannover", "Hannover"), job("Indeed", title, "Leibniz Universität Hannover", "Hannover, NI, Germany"),
             job("Universität Hannover", title, "Universität Hannover", "Hannover")]
    assert len(bundle(three)) == 1
    # service.bund.de kürzt lange Titel
    long = "Akademische*r Rat/Rätin (m/w/d) als Lehrkraft für besondere Aufgaben in der Historischen Sprachwissenschaft des Deutschen sowie der Älteren deutschen"
    two = [job("service.bund.de", long, "Johannes Gutenberg-Universität Mainz", "Mainz"), job("Universität Mainz", f"{long} Literaturwissenschaft", "Universität Mainz", "Mainz")]
    assert len(bundle(two)) == 1
    # Zwei Hochschulen in derselben Stadt bleiben getrennt
    berlin = [job("a", title, "Humboldt University of Berlin", "Berlin"), job("b", title, "Freie Universität Berlin", "Berlin")]
    assert len(bundle(berlin)) == 2


def test_the_date_in_the_address_of_a_news_post_counts():
    # AGES führt seine Meldungen als Nachrichten: Die Adresse nennt den Tag, die Ausschreibung vom Juli ist im Dezember vorbei
    def kept(url, **kw):
        return bool(rules.drop_outdated([Job(source="AGES", title="Recrutement, vacataire en allemand", url=url, **kw)], {}, 60, date(2026, 12, 28)))
    assert not kept("https://ages-info.example/fr/2026/07/21/recrutement-vacataire-en-allemand/")
    assert kept("https://ages-info.example/fr/2026/12/15/recrutement-vacataire-en-allemand/")
    assert kept("https://ages-info.example/fr/2026/07/21/recrutement-vacataire-en-allemand/", deadline="2027-02-01")
    # Karriereseiten zeigen nur, was offen ist, und Dateien bleiben unter dem Monat liegen, in dem sie hochgeladen wurden
    assert kept("https://www.uni-augsburg.example/stellenangebote/2026/07/21/teamassistenz/", still_listed=True)
    assert kept("https://www.bildungswerk.example/wp-content/uploads/2026/05/Angebot_Honorarkraefte_BSK.pdf")


def test_titles_from_the_script_are_cleaned(tmp_path):
    """Das Skript auf dem eigenen Rechner lief zuletzt mit älteren Regeln, seine Liste enthält noch "Lehrkräfte (PDF, 102 KB)"."""
    from hss_job_finder import cli
    listed = tmp_path / "browser.yaml"
    listed.write_text(f"source: Skript\nchecked: '{date.today()}'\nkeep_days: 30\njobs:\n"
                      "  - {title: 'Lehrkräfte (PDF, 102 KB)', url: 'https://www.goethe.example/1.pdf', source: Goethe-Institut Deutschland}\n"
                      "  - {title: 'Stellenausschreibung Lehrkraft für Deutsch als Fremdsprache Lyon (PDF, 175 KB)', url: 'https://www.goethe.example/2.pdf', source: Goethe-Institut Frankreich}\n",
                      encoding="utf-8")
    assert [s.title for s in cli.manual_jobs([str(listed)])] == ["Lehrkräfte", "Lehrkraft für Deutsch als Fremdsprache Lyon"]


def test_an_optional_licence_is_not_required():
    # VHS Böblingen-Sindelfingen: Onlinekurse "optional mit Zulassung für Integrationskurse"
    assert "BAMF-Zulassung" not in req.requirements("Dozenten für Onlinekurse optional mit Zulassung für Integrationskurse des Bundesamtes für Migration und Flüchtlinge (BAMF)")
    assert "BAMF-Zulassung" in req.requirements("Dozenten mit Zulassung für Integrationskurse des Bundesamtes für Migration und Flüchtlinge (BAMF)")


def test_the_city_behind_the_institute_name():
    from hss_job_finder import places
    assert places.from_text("Standort: Goethe-Institut Johannesburg Beginn: 1. März") == "Johannesburg"
    assert places.from_text("Arbeitsort: Goethe-Institut") == ""
    s = Job(source="Indeed Singapore", title="German Tutor", url="u", place="ระยะไกล, Thailand")
    places.complete(s)
    assert s.remote


def test_the_hand_list_names_the_same_address_as_the_page():
    """Stehen Stellen der Handliste inzwischen auf einer Karriereseite, die das Tool selbst liest, führt dieselbe Adresse beide zusammen."""
    from pathlib import Path
    import yaml
    root = Path(__file__).resolve().parents[1]
    listed = {j["url"].split("#")[0].rstrip("/"): j["url"] for j in yaml.safe_load((root / "manual_jobs.yaml").read_text(encoding="utf-8"))["jobs"]}
    read = {p["url"].split("#")[0].rstrip("/") for group in yaml.safe_load((root / "career_pages.yaml").read_text(encoding="utf-8")).values() for p in group["pages"]}
    assert [u for base, u in listed.items() if base in read and "#" not in u] == []


@pytest.mark.parametrize("title,kept", [
    ("TUTOR BAHASA INGGRIS -DKI JAKARTA", False), ("Neuro Linguistic Specialist", False), ("Neuro-Linguistic Programming Coach", False),
    ("Linguist (m/w/d)", True), ("Neurolinguistics Research Assistant", True),
])
def test_no_linguistics_despite_the_word(title, kept):
    """Englischunterricht in Jakarta und NLP-Coaching standen am 28.12.2026 unter Linguistik."""
    from pathlib import Path
    from hss_job_finder import cli
    cfg, _ = cli.load_config(Path(__file__).resolve().parents[1] / "config.yaml")
    s = Job(source="Indeed", title=title, url="https://x.example/1", context="Degree in Linguistics or Applied Linguistics required")
    assert bool(cli.select([s], cfg, ["linguistics"])) is kept
