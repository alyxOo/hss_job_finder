"""Gemeinsames für alle Tests: Importe, Testseiten und Beispieldaten."""
import json
from pathlib import Path
import pytest
import requests
from hss_job_finder import report, cli, rules, filters as F, state as state_store
from hss_job_finder.model import Job
from hss_job_finder.sources import arbeitsagentur as ba, daad, goethe, pages


FX = Path(__file__).parent / "fixtures"


def read_fixture(name):
    return (FX / name).read_text(encoding="utf-8")


def relevant_items(postings):
    return [s for s in postings if F.score(s)]


@pytest.fixture(autouse=True)
def _no_age_limit(monkeypatch):
    """Die Fixtures haben feste Daten. Ohne das würden Läufe mit der Zeit Stellen als zu alt streichen."""
    monkeypatch.setattr(cli, "MAX_AGE_DAYS", 0)


class FixtureNet:
    """Liefert Fixtures statt echter Seiten."""
    blocked: set = set()
    PAGES = {
        goethe.CENTRAL: "goethe_central.html",
        "https://www.goethe.de/ins/fr/de/ueb/kar.html": "goethe_paris.html",
        "https://www.goethe.de/ins/sg/de/ueb/kar.html": "goethe_singapore.html",
        daad.LIST_URL: "daad_list.html",
        "https://www.uni-goettingen.de/de/441836.html": "goettingen.html",
    }

    def text(self, url, **kw):
        if url in self.PAGES:
            return read_fixture(self.PAGES[url])
        if "lr-page=" in url:
            return "<main></main>"
        raise requests.HTTPError(f"404 {url}")

    def get(self, url, **kw):
        if url == ba.API_URL:
            r = requests.Response(); r.status_code = 200
            r._content = (FX / "arbeitsagentur_v6.json").read_bytes()
            return r
        raise requests.HTTPError(f"404 {url}")
from hss_job_finder import requirements as req, details, facts
from hss_job_finder.sources import jobsacuk, linguistlist


class LingNet(FixtureNet):
    PAGES = dict(FixtureNet.PAGES)
    PAGES[linguistlist.FEEDS["jobs"]] = "linguistlist_jobs.xml"
    PAGES[linguistlist.FEEDS["internships"]] = "linguistlist_jobs.xml"
    PAGES["https://www.jobs.ac.uk/search/linguistics"] = "jobsacuk_search.html"
    requests_made: list = []

    def text(self, url, **kw):
        self.requests_made.append(url)
        return super().text(url, **kw)

    def get(self, url, **kw):
        self.requests_made.append(url + "?" + json.dumps(kw.get("params", {}), sort_keys=True))
        return super().get(url, **kw)


REAL_DAF = ["German Trainee Teacher", "Teacher of MFL (French and German)", "German Teacher - August 2027",
            "Teacher of French & German", "French Teacher with German - Secondary", "Teacher of German",
            "Modern Languages Teacher: French, Italian, German", "GCSE/A-Level Tutor - German",
            "Head of German, Full-time from September 2027", "Primary German Teacher (m/f/d)",
            "Trainee Teacher of Secondary German", "German Teacher Talent Pool (m/f/d)",
            "Examiner - GCSE - German (2024 Specification)", "Moderator - International GCSE - German (2017 specification)",
            "Profesor\\a de alemán", "PROFESOR INGLÉS Y ALEMÁN", "PROFESOR CEU LANGUAGES ALEMÁN (EXTRAESCOLARES)",
            "Educador/a Extraescolar Alemán", "Profesor de alemán en Madrid", "GERMAN Teacher KIds&US Getxo /Algorta)",
            "Professeur d'allemand (H/F)", "Insegnante di tedesco", "Docent Duits", "Nauczyciel języka niemieckiego",
            "ドイツ語講師募集", "독일어 강사", "德語老師"]


REAL_NOT_DAF = ["Pastoral and Safeguarding Coordinator", "Early Years Teacher in Bilingual Nursery",
                 "Bilingual Nursery - Assistant role", "General Qualifications Examiner - Internationally based",
                 "Classics Teacher Contract Full Time", "MFL Teacher",
                 "Mathematics Specialist (Fluent in German) - Freelance Trainer Project",
                 "Science Specialist (Fluent in German) - Freelance AI Trainer Project",
                 "CURSO 26/27 – Profesores/as de ESO/Bachiller con nivel C1 de inglés – Valencia",
                 "PROFESOR DE LENGUA ESPAÑOLA EN EDUCACIÓN SECUNDARIA", "PROFESOR DE TIC"]


ECB_XML = """<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
<Cube><Cube time='2026-12-11'><Cube currency='USD' rate='1.0820'/><Cube currency='GBP' rate='0.83505'/>
<Cube currency='AUD' rate='1.6561'/><Cube currency='JPY' rate='174.42'/></Cube></Cube></gesmes:Envelope>"""


LING_CASES = [  # (title, context, source, preset, erwartet Linguistik)
("Technischer Redakteur Automotive und Terminologie (all gender)", "Technische/r Redakteur/in", "Arbeitsagentur", "", False),
("Terminologiemanager (m/w/d)", "Sprachwissenschaftler/in", "Arbeitsagentur", "", False),
("Prozessverantwortlicher von Terminologie-Prozessen im unternehmensweiten Managementsystem", "Sicherheitstechniker/in (IT)", "Arbeitsagentur", "", False),
("Referent:in für medizinische Datenstrukturen & Terminologie (m/w/d)", "Fachinformatiker/in - Daten- und Prozessanalyse", "Arbeitsagentur", "", False),
("Wissenschaftliche/r Mitarbeiter/in Literatur- und Kulturgeschichte / Historische Semantik", "Wissenschaftliche/r Mitarbeiter/in", "Arbeitsagentur", "", False),
("Fremdsprachsekretär*in am Fachbereich Linguistik (w/m/d)", "Eurokaufmann/-frau", "Arbeitsagentur", "", False),
("Klinisch Linguist-logopedist", "Wij zoeken een enthousiaste collega", "Indeed Netherlands", "", False),
("EAL English Language Acquisition Teacher", "EAL Teacher (PYP, MYP) for August 2027", "Tes", "", False),
("CAT II Spanish Linguist", "seeking a qualified professional Spanish linguist to provide language support services", "Indeed USA", "", False),
("Farsi Linguist", "CTC Group is seeking cleared linguists with intelligence experience", "Indeed USA", "", False),
("In-house Polish Video Games Linguist", "game localization company", "Indeed Poland", "", False),
("Linguist (Translator and Copyeditor) German", "About WPP Production", "Indeed UK", "", False),
("Linguistic Software Tester - Vietnamese Native Speakers", "We are searching for native speakers", "Indeed Hong Kong", "", False),
("Part-Time AI Linguist & Data Annotator", "we are building an in-house team of dedicated linguists", "Indeed", "", True),
# Deutsche KI-Datenarbeit gehört seit 15.12.2026 nur in die KI-Annotation
("LLM Response Evaluator – German Linguist", "evaluate AI-generated texts", "Indeed", "", False),
("Computational Linguist (m/w/d)", "Python, NLP-Pipelines", "Arbeitsagentur", "", False),
("Linguistic AI Auditor - Tamil", "Are you a professional linguist or do you hold an academic degree in translation?", "Indeed Singapore", "", True),
("Data Linguistic with Dutch", "Job Title: Data Linguistic with Dutch", "Indeed Poland", "", True),
("Translation Project Manager – Linguistic Validation and eCOA", "Warsaw, Poland", "Indeed Poland", "", False),
("Intelligence Analyst – Linguist", "Navy Full Time", "Indeed Australia", "", False),
("Hawaiian Pidgin Analytic Linguist", "interpretation, translation, and monitoring services", "Indeed USA", "", False),
("Freelance Linguist – Language Services", "Localization Services", "Indeed", "", False),
("German Lead Linguist", "A world-class partner to the games industry", "Indeed UK", "", False),
("Malay and English Linguistic Projects (Remote) | Sigma AI", "Sigma is a leading global", "Indeed Singapore", "", False),  # verlangt Malaiisch
("Linguist-Translator- Russian/Ukrainian", "MUST BE A U.S CITIZEN", "Indeed USA", "", False),
("Linguist - (Caribbean Spanish)", "Title: Linguist", "Indeed USA", "", False),
("Professorship of English Linguistics With a Focus on Language Variation", "computational methods", "LINGUIST List", "linguistics", True),
("Korean Linguist (Part Time)", "Make a Global Impact", "Indeed USA", "", False),
# bleiben
("Polish Linguist and Phonetics Specialist", "hiring native Polish speakers with a background in linguistics or phonetics for an audio annotation project", "Indeed Poland", "", True),
("Assistant Professor of Linguistics", "Faculty", "Indeed USA", "", True),
("Tenure-Track Position in Theoretical Syntax", "The Department of Linguistics at Tel Aviv University", "LINGUIST List", "linguistics", True),
("Wissenschaftliche Mitarbeit auf dem Gebiet Spracherwerb", "Die Leibniz Universität Hannover", "Indeed", "", True),
("Wissenschaftliche/r Mitarbeiter/in (m/w/d) Französische Linguistik", "Justus-Liebig-Universität Gießen", "Indeed", "", True),
("Lehrkraft für besondere Aufgaben (m/w/d) Englische Linguistik", "Lehrkraft für besondere Aufgaben - Hochschulen", "Arbeitsagentur", "", True),
("Part-Time AI Linguist & Data Annotator", "we are building an in-house team of dedicated linguists", "LINGUIST List", "linguistics", True),
("Wiss. Mitarbeiter/in (m/w/d) Historische Sprachwissenschaft/Sprachgeschichte des Deutschen", "Germanist/in", "Arbeitsagentur", "", True),
("Postdoc (m/w/d) Position in Soziophonetik, Sprachvariation und Sound Change", "Allgemeine Sprachwissenschaft", "hochschul-job.de", "", True),
("Senior Java Developer (SQL-Syntax, Semantic Layer)", "Softwareentwicklung", "Arbeitsagentur", "", False),
("MTA Morphologie (m/w/d)", "Medizinisch-technische/r Assistent/in", "Arbeitsagentur", "", False),
("Erzieher (m/w/d) Schwerpunkt Spracherwerb", "Kita", "Arbeitsagentur", "", False),
]


AREAS_ALL = ("daf", "linguistics", "german_studies", "humanities")  # wie in der GitHub-Konfiguration


LWW = "Lehrer weltweit (Auslandsschulen)"


OFF_TOPIC = [  # (Titel, Kontext, Quelle, trusted)
    ("Erzieherin (Kinder von 3 - 6 Jahre) ab März 2027 oder August 2027.", "Fächer: Weitere", LWW, True),
    ("Grundschullehrer:in an einer Deutschen Auslandsschule", "Fächer: Deutsch, Mathematik, Sachkunde", LWW, True),
    ("OLK IN DEM FACH BIOLOGIE IN DER SEKUNDARSTUFE", "Fächer: Biologie", LWW, True),
    ("LEHRKRAFT (SEK I UND II) für Kunst (DFU)", "Fächer: Kunst", LWW, True),
    ("Mathematik- und Physiklehrer(in) (Deutschsprachig)", "Fächer: Mathematik, Physik", LWW, True),
    ("Geschichtslehrer*in 2026-27 an einer Deutschen Auslandsschule", "Fächer: Geschichte", LWW, True),
    ("Teacher of Art (German & English)", "Art teacher", "Tes", False),
    ("Sachbearbeitung (m/w/d) im Bereich Deutsch als Zweitsprache", "Sachbearbeiter/in", "Arbeitsagentur", False),
    ("Sozialpädagogen/-in für Berufssprachkurs B1", "Sozialpädagoge/-pädagogin", "Arbeitsagentur", False),
    ("Mitarbeiter:in für die Gewinnung von Teilnehmenden für unser kostenloses Deutschkursprojekt", "", "Indeed", False),
    ("Management Trainee - Siegen (m_w_d)", "Als weltgrößter Mobilitätsdienstleister", "Indeed", False),
    ("Bachelor of Arts (Fachrichtung Steuern) (m/w/d)", "Betriebswirt/in (Hochschule) - Steuern", "Arbeitsagentur", False),
    ("Duales Studium Bachelor of Arts (m/w/d) - Marketingmanagement", "Marketingfachkraft", "Arbeitsagentur", False),
    ("Student Bachelor of Arts - Fitnessökonomie/Fitnesstraining (w/m/d)", "WER WIR SIND", "Indeed", False),
    ("Vertiefungspraktikum für den Studiengang \"Bachelor of Arts - Public Management\"", "Verwaltungswirt/in", "Arbeitsagentur", False),
    ("Key Account Manager (d/w/m) Versicherungen im Vertrieb", "Karriere bei der BavariaDirekt", "Indeed", False),
    ("Lehrkraft Politische Bildung (m/w/d), auch Quereinsteiger", "Germanist/in", "Arbeitsagentur", False),
    ("Mitarbeiter / Legal Assistant (m/w/d) im Markenrecht", "Germanist/in", "Arbeitsagentur", False),
    ("Promotion (m/w/d)", "Germanist/in", "Arbeitsagentur", False),
    ("Sekretärin / Sekretär (m/w/d) am Lehrstuhl für Deutsche Philologie des Mittelalters", "", "Indeed", False),
    ("Terminologiemanager (m/w/d)", "Sprachwissenschaftler/in", "Arbeitsagentur", False),
    ("Technischer Redakteur Automotive und Terminologie (all gender)", "Technische/r Redakteur/in", "Arbeitsagentur", False),
    ("Nachwuchslehrkraft (m/w/d) mit Lust auf organisatorische Tätigkeiten", "Altenpfleger/in", "Arbeitsagentur", False),
    ("https://www.tu-chemnitz.de/phil/ifgk/germanistik/daf/stellenangebote/", "", "TU Dresden, DaZ/DaF", True),
    ("Tenure-Track Position in Computational Linguistics", "The Department of Linguistics at CU Boulder", "LINGUIST List", True),
    ("Assistant Professor in Natural Language Processing and Communication", "Department of Linguistics", "LINGUIST List", True),
    ("NLP Engineer – Linguistic Data", "Python, PyTorch", "Indeed", False),
    ("Gebäudemanager:in (m/w/d)", "Hochschulabschluss in Kunstgeschichte von Vorteil", "hochschul-job.de, Geisteswissenschaften", False),
    ("Mitarbeiter*in im Pforten- und Aufsichtsdienst (m/w/d)", "Museum", "Deutscher Museumsbund, Stellenangebote", False),
    ("Vertriebsinnendienst (m/w/d)", "abgeschlossenes geisteswissenschaftliches Studium", "Indeed", False),
    ("Stellenangebote insgesamt", "", "Bildungsserver, Stellen für Geisteswissenschaftler", False),
    ("Jobs & Stellenangebote für Geisteswissenschaftler", "", "Bildungsserver, Stellen für Geisteswissenschaftler", False),
    ("Mellon Foundation Native American Scholars Initiative (NASI) Summer Undergraduate Internship",
     "Anthropological Linguistics, General Linguistics", "LINGUIST List (Praktika)", True),
]


ON_TOPIC = [  # (Titel, Kontext, Quelle, trusted, Bereich)
    ("Lehrkraft für Geschichte und Deutsch als Fremdsprache in Mittel- und Oberstufe", "Fächer: Geschichte, DaF", LWW, True, "daf"),
    ("Ortslehrkräfte ab August 2026 (für die Sek 1 / das IB)", "Fächer: Biologie, Deutsch, Englisch", LWW, True, "daf"),
    ("ERZIEHER/INEN DEUTSCHLEHRER/INEN - KINDERGARTEN", "Fächer: Deutsch", LWW, True, "daf"),
    ("Lehrkraft (m/w/d) für Azubi-BSK Pflege gesucht", "Lehrer/in - Deutsch als Fremdsprache", "Arbeitsagentur", False, "daf"),
    ("Volontariat Literatur zur Vorbereitung auf das Berufsbild Lektor:in (m/w/d)",
     "Erfolgreich abgeschlossenes geisteswissenschaftliches Studium", "KULTweet", False, "humanities"),
    ("Kurator*in mit 80%", "Abgeschlossenes Hochschulstudium (Master) der Kunstgeschichte", "KULTweet", False, "humanities"),
    ("Volontariat Kommunikation (m/w/d)", "eine abgeschlossene geisteswissenschaftliche Ausbildung", "KULTweet", False, "humanities"),
    ("Archivar/in (m/w/d)", "Stellenausschreibung", "Indeed", False, "humanities"),
    ("Sprachdozent*innen (m/w/d) für Berufsbezogenes Deutsch für ausgewählte Berufsfelder", "", "Indeed", False, "daf"),
    ("Lehrkraft (m/w/d) für das Fach Deutsch", "", "Indeed", False, "daf"),
    ("Linguistics MPhil/PhD", "Applied Linguistics | Salary: Not Specified", "jobs.ac.uk", False, "linguistics"),
]


HUM_Q_CASES = [
    ("Sie haben ein abgeschlossenes geisteswissenschaftliches Studium (Bachelor oder Master).", "general"),
    ("Voraussetzung: abgeschlossenes Hochschulstudium der Geistes- oder Sozialwissenschaften", "general"),
    ("Bachelor's degree in the humanities or social sciences", "general"),
    ("Abgeschlossenes Studium der Kunstgeschichte, Geschichte oder einer anderen Geisteswissenschaft", "general"),
    ("Abgeschlossenes Studium der Kunstgeschichte oder einer verwandten geisteswissenschaftlichen Disziplin", ""),
    ("Abgeschlossenes Studium der Archäologie (Master)", ""),
    ("Abgeschlossenes Studium der Bibliotheks- und Informationswissenschaft", ""),
    ("Studium der Germanistik, Kunstgeschichte oder Medienwissenschaft", "fits"),
    ("Degree in Translation, Linguistics or a related field", "fits"),
    ("Wir bieten ein tolles Team und flexible Arbeitszeiten.", ""),
]


def _site(tmp_path):
    """Kleine Testseite auf 127.0.0.1 mit Stellenliste, Anzeige, robots.txt und einer gesperrten Seite."""
    import http.server, threading
    pages_ = {
        "/robots.txt": (200, "text/plain", "User-agent: *\nDisallow: /intern/\n"),
        "/jobs": (200, "text/html", "<html><body><main><h1>Stellen</h1><a href='/ad1'>DaF-Lehrkraft (m/w/d) in Lissabon</a></main></body></html>"),
        "/ad1": (200, "text/html", "<html><body><main><h1>DaF-Lehrkraft</h1><p>Abgeschlossenes Hochschulstudium (Bachelor). "
                                   "Unbefristete Festanstellung mit Gleitzeit. Arbeitsort: Lissabon.</p>"
                                   "<script>document.querySelector('p').append(' Nachgeladen per Skript.')</script></main></body></html>"),
        "/zu": (403, "text/html", "<html><body>Forbidden</body></html>"),
        "/datei.pdf": (200, "application/pdf", "%PDF-1.4 Testinhalt"),
        "/intern/x": (200, "text/html", "<html><body>geheim</body></html>"),
    }
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, kind, body = pages_.get(self.path, (404, "text/plain", "nichts"))
            self.send_response(status); self.send_header("Content-Type", kind + "; charset=utf-8"); self.end_headers()
            self.wfile.write(body.encode("utf-8"))
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


__all__ = [name for name in dir() if not name.startswith("__")]
