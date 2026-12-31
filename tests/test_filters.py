"""Welche Stellen in welchen Bereich gehören und welche herausfallen."""
from helpers import *  # noqa: F401,F403


@pytest.mark.parametrize("title", [
    "Lehrkraft für Deutsch als Fremdsprache",
    "Dozent (m/w/d) DaF/DaZ",
    "Deutschlehrerin für Integrationskurse",
    "German Language Teacher",
    "DAAD-Lektorat Deutsch an der Universität Lyon",
    "Lehrer/in (Deutsche Sprache und Landeskunde) (mwd)",
])
def test_filter_detects_daf(title):
    assert F.score(Job(source="x", title=title, url="u"))


@pytest.mark.parametrize("title", [
    "Servicetechniker (m/w/d) DAF Trucks",
    "DAF Dealer Verkäufer",
    "Logopäde (m/w/d), klinische Linguistik",
    "Sales & Purchasing Coordinators in Beijing",
    "Deutschkurse",
    "Lehrkräfteausbildung",
])
def test_filter_excludes_from(title):
    assert not F.score(Job(source="x", title=title, url="u", trusted=True, require_job_word=True))


def test_own_exclusion():
    s = Job(source="x", title="Prüfer DaF", url="u")
    assert not F.score(s, [r"prüfer"])


@pytest.mark.parametrize("title", ["Teacher of German (maternity cover)", "German and French Teacher",
                                   "Lecturer in German", "Head of German", "MFL Teacher (German)",
                                   "German Language Instructor"])
def test_english_titles(title):
    assert F.score(Job(source="Tes", title=title, url="u"))


@pytest.mark.parametrize("title", ["German Speaking Customer Service Agent", "German-speaking Sales Manager"])
def test_english_false_hits(title):
    assert not F.score(Job(source="Indeed UK", title=title, url="u", context="teacher"))


@pytest.mark.parametrize("title, context, expected", [
    ("Wissenschaftliche*r Mitarbeiter*in Germanistische Linguistik", "", {"linguistics"}),
    ("Lektor*in für Deutsch als Fremdsprache", "", {"daf"}),
    ("Computerlinguist (m/w/d) NLP", "", {"computational_linguistics"}),
    ("Research Fellow in Language Data Science", "Computational Linguistics, Historical Linguistics, Morphology", {"linguistics", "computational_linguistics"}),
    ("Logopäde (m/w/d), klinische Linguistik", "", set()),
    ("Sachbearbeiter Einkauf", "", set()),
])
def test_areas_detect(title, context, expected):
    s = Job(source="x", title=title, url="u", context=context)
    all_items = ("daf", "linguistics", "computational_linguistics")
    assert F.score(s, areas=all_items) == bool(expected)
    assert set(s.areas if expected else []) == expected


def test_area_deselected():
    s = Job(source="x", title="Computerlinguist (m/w/d)", url="u")
    assert not F.score(s, areas=("daf", "linguistics"))


def test_full_run_only_linguistics():
    net = LingNet()
    net.requests_made = []
    cfg = {"areas": ["linguistics"], "ad_texts": {"enabled": False}, "sources": {"pages": {"list": [
        {"name": "DaF-Seite", "url": "https://www.uni-goettingen.de/de/441836.html", "area": "daf"}]}}}
    postings, errors = cli.run(cfg, set(), {}, net)
    sources = {s.source for s in postings}
    assert "LINGUIST List" in sources and "jobs.ac.uk" in sources
    assert not any(q.startswith(("Goethe", "DAAD")) for q in sources)
    assert not any("goethe" in u or "daad" in u or "441836" in u for u in net.requests_made)
    ba_terms = {json.loads(u.split("?", 1)[1])["was"] for u in net.requests_made if u.startswith(ba.API_URL)}
    assert "Linguistik" in ba_terms and "Deutsch als Fremdsprache" not in ba_terms
    assert all(s.areas == ["linguistics"] for s in postings)


@pytest.mark.parametrize("title", REAL_DAF)
def test_real_daf_titles(title):
    assert F.score(Job(source="x", title=title, url="u"))


@pytest.mark.parametrize("title", REAL_NOT_DAF)
def test_real_wrong_titles(title):
    assert not F.score(Job(source="x", title=title, url="u"))


def test_language_a_is_first_language():
    a = Job(source="Tes", title="MYP & DP German Teacher - Language A (m/f/d)", url="u")
    b = Job(source="Tes", title="German Teacher - August 2027", url="u")
    assert F.score(a) and F.score(b)
    assert "Deutsch als Erstsprache" in a.hints and a.score_points < b.score_points


def test_mfl_teacher_with_german_in_text():
    s = Job(source="Indeed UK", title="MFL Teacher", url="u", context="We are looking for a teacher of French and German for KS3.")
    assert F.score(s)


@pytest.mark.parametrize("title, expected", [
    ("Lektor*in (m/w/d) im Sachbuchverlag", True),
    ("Volontariat Redaktion Kulturmagazin", True),
    ("Wissenschaftliche Mitarbeiterin Literaturwissenschaft", True),
    ("Kurator*in für Sammlung Moderne", True),
    ("Sachbearbeiter Buchhaltung", False),
])
def test_humanities(title, expected):
    s = Job(source="x", title=title, url="u")
    assert F.score(s, areas=("humanities",)) == expected
    if expected:
        assert "humanities" in s.areas


@pytest.mark.parametrize("country, place, expected", [
    ("Australia", "Sydney", True), ("", "Toronto, ON", True), ("Japan", "", True), ("Taiwan", "Taipei", True),
    ("UK", "London", False), ("Spain", "Madrid", False),
])
def test_working_holiday(country, place, expected):
    s = Job(source="Indeed", title="German teacher", url="u", country=country, place=place)
    assert F.score(s)
    assert ("Working Holiday möglich" in s.hints) == expected


@pytest.mark.parametrize("title, expected", [
    ("Wissenschaftliche Mitarbeiterin (m/w/d) Neuere deutsche Literatur", True),
    ("Lecturer in German", True),
    ("Assistant Professor of German", True),
    ("Doktorandenstelle Germanistische Mediävistik", True),
    ("Professur für Didaktik der deutschen Sprache und Literatur", True),
    ("Sachbearbeiter Personalwesen", False),
])
def test_german_studies(title, expected):
    s = Job(source="x", title=title, url="u")
    assert F.score(s, areas=("german_studies",)) == expected


@pytest.mark.parametrize("text, expected", [
    ("PhD position in experimental phonetics and phonology", ["phonetics", "phonology"]),
    ("Postdoc Syntax und Semantik", ["syntax", "semantics"]),
    ("Lecturer in Pragmatics and Discourse Analysis", ["pragmatics"]),
    ("Wiss. Mitarbeiter Sprachtypologie", ["typology"]),
    ("Sie arbeiten pragmatisch und lösungsorientiert", []),
    ("Lehrkraft DaF", []),
])
def test_subfields(text, expected):
    assert F.subfields_of(text) == expected


@pytest.mark.parametrize("a, b", [
    ("Lehrkraft Deutsch (m/w/d), auch Quereinsteiger", "Lehrkraft Deutsch (w/m/d) auch Quereinsteiger"),
    ("Lehrer*in für DaF", "Lehrer:in für DaF"),
    ("Referent/in Bildung (all genders) in Vollzeit", "Referentin Bildung"),
    ("German Teacher Talent Pool (m/f/d)", "German Teacher Talent Pool"),
])
def test_titles_key_equal(a, b):
    from hss_job_finder.duplicates import title_key
    assert title_key(a) == title_key(b)


@pytest.mark.parametrize("title,context,source,preset,expected", LING_CASES)
def test_linguistics_cases(title, context, source, preset, expected):
    job = Job(source=source, title=title, url="u", context=context, preset_area=preset)
    assert ("linguistics" in F.areas_of(job)) is expected


@pytest.mark.parametrize("title,context,source,trusted", OFF_TOPIC)
def test_off_topic_is_dropped(title, context, source, trusted):
    preset = "linguistics" if source.startswith("LINGUIST") else "daf" if trusted else ""
    job = Job(source=source, title=title, url="u", context=context, trusted=trusted, preset_area=preset)
    assert not F.score(job, areas=AREAS_ALL), job.areas


@pytest.mark.parametrize("title,context,source,trusted,area", ON_TOPIC)
def test_on_topic_is_kept(title, context, source, trusted, area):
    preset = "linguistics" if source.startswith("LINGUIST") else "daf" if trusted else ""
    job = Job(source=source, title=title, url="u", context=context, trusted=trusted, preset_area=preset)
    assert F.score(job, areas=AREAS_ALL) and area in job.areas


@pytest.mark.parametrize("text,expected", HUM_Q_CASES)
def test_humanities_qualification(text, expected):
    assert F.humanities_qualification(text) == expected


def test_patterns_stay_fast_on_awkward_text():
    """Lange Wörter mit Bindestrichen, Punkten und Schrägstrichen (Links, Listen) dürfen keinen Suchausdruck aufhalten."""
    import re as _re, time as _t
    from hss_job_finder import requirements, places, highlights, details
    tokens = ["-".join(["ab"] * 400), ".".join(["Cd"] * 400), "/".join(["ef"] * 400), "x" * 3000, "Ab " * 1500, "- " * 1500, "1 " * 1500]
    seeds = ["Studium", "Hochschulabschluss", "Geisteswissenschaften", "Germanistik", "Bewerbung bis", "Jahre", "Hauptstraße 5,", "€", "Stunden"]
    texts = [f"{a} {t} {b} Ende" for t in tokens for a in seeds for b in seeds[:3]]
    slow = []
    for mod in (F, requirements, places, highlights, details):
        for name, obj in vars(mod).items():
            pats = obj if isinstance(obj, (list, tuple)) else [obj]
            for pat in pats:
                if isinstance(pat, _re.Pattern):
                    start = _t.monotonic()
                    for text in texts:
                        pat.search(text)
                    if _t.monotonic() - start > 2:
                        slow.append(f"{mod.__name__}.{name}")
    assert not slow
    start = _t.monotonic()
    for text in texts:
        F.humanities_qualification(text); places.address_from_text(text); requirements.requirements(text)
        requirements.deadline(text); requirements.salary(text); requirements.weekly_hours(text); requirements.age_limit(text)
    assert _t.monotonic() - start < 5


def test_past_school_year():
    from datetime import date
    today = date(2026, 12, 13)
    assert rules.past_school_year("PRAKTIKUM 2024/2025 an einer Deutschen Auslandsschule", today)
    assert rules.past_school_year("Lehrkraft für Deutsch und Spanisch gesucht – Schuljahr 2025/2026", today)
    assert not rules.past_school_year("DEUTSCHLEHRER*IN FÜR DAF, FÜR DAS SCHULJAHR 2026-2027", today)
    assert not rules.past_school_year("OLK für Deutsch zum Schuljahr 2027/28", today)
    assert not rules.past_school_year("Lehrkraft DaF, Kennziffer 2026/12", today)


@pytest.mark.parametrize("title", ["Freelance Thai Translator", "Linguist (Translator and Copyeditor) German",
                                   "Übersetzer und Dolmetscher (m/w/d) in Vollzeit", "Spanish Curriculum Proofreader"])
def test_translation_jobs_are_not_humanities(title):
    s = Job(source="Indeed", title=title, url="https://x.de/t", context="degree in humanities")
    assert "humanities" not in F.areas_of(s)


def test_doctoral_jobs_are_recognised():
    def job(title, level="", requirements=()):
        s = Job(source="X", title=title, url="https://x.de/" + title)
        s.level, s.requirements, s.areas = level, list(requirements), ["linguistics"]
        return s
    assert rules.doctoral(job("Linguistics MPhil/PhD"))
    assert rules.doctoral(job("Assistant Professor of German"))
    assert rules.doctoral(job("Wissenschaftliche*r Mitarbeiter*in", level="Promotionsstelle"))
    assert rules.doctoral(job("Lecturer in German", requirements=["Promotion"]))
    assert not rules.doctoral(job("Lehrkraft für Deutsch als Fremdsprache", level="Master"))


def test_summer_schools_are_their_own_area():
    from hss_job_finder.sources import linguistlist
    xml = """<rss><channel><item><title>Summer Schools: LOT Winter School 2027 (Netherlands)</title>
    <link>https://l.org/9</link><pubDate>2026-12-10</pubDate><description>Focus: syntax</description></item></channel></rss>"""
    s, = linguistlist.parse_feed(xml, "summer_schools")
    assert s.title == "LOT Winter School 2027 (Netherlands)" and report.country_of(s) == "Niederlande"
    assert F.score(s, [], ("daf", "summer_schools")) and s.areas == ["summer_schools"]
    assert not F.score(s, [], ("daf",))
    assert "nicht aufgenommen" not in report.PAGE


def test_summer_schools_stay_until_their_date():
    from datetime import date
    def school(title, n):
        return Job(source="LINGUIST List (Summer Schools)", title=title, url=f"https://l.org/{n}",
                   date_text="2026-09-01", preset_area="summer_schools")
    state = {}
    first = [school("Naxos Summer School 2027", 1), school("Autumn School 2026", 2)]
    assert cli.keep_summer_schools(state, first, date(2026, 9, 2)) == []
    back = cli.keep_summer_schools(state, [school("New School 2027", 3)], date(2026, 12, 13))
    assert [s.title for s in back] == ["Naxos Summer School 2027"]
    assert len(state["summer_schools"]) == 2
    assert cli.keep_summer_schools(state, [], date(2027, 9, 1)) == [] and state["summer_schools"] == {}


@pytest.mark.parametrize("title,hit", [("Praktikum an einer Deutschen Auslandsschule", True), ("PRAKTIKANT (m/w/d) im Bereich DaF", True),
                                        ("DaF Internship in Cape Town", True), ("Research Intern", True),
                                        ("International School: German Teacher", False), ("Lehrkraft DaF, internes Curriculum", False)])
def test_internship_titles(title, hit):
    assert bool(rules.INTERNSHIP_TITLE.search(title)) == hit


def test_other_required_language():
    def job(*langs):
        s = Job(source="X", title="T", url="https://x.de/" + "".join(langs))
        s.languages = list(langs)
        return s
    ok = {"deutsch", "englisch", "französisch", "spanisch"}
    assert rules.other_required_language(job("Niederländisch Pflicht", "Englisch Pflicht"), ok)
    assert not rules.other_required_language(job("Spanisch Pflicht", "Deutsch Pflicht"), ok)
    assert not rules.other_required_language(job("Italienisch erwünscht"), ok)
    assert not rules.other_required_language(job(), ok)


def test_school_service_abroad_is_dropped_by_pattern():
    from hss_job_finder import highlights
    assert highlights.SCHOOL_SERVICE.search("Lehrkraft DaF - Grundschule")
    assert highlights.SCHOOL_SERVICE.search("German Teacher - 2027-2028 School Year")
    assert highlights.SCHOOL_SERVICE.search("German Teacher 2027-2028")
    assert not highlights.SCHOOL_SERVICE.search("Honorarlehrkraft am Goethe-Institut Ruanda")
    assert not highlights.SCHOOL_SERVICE.search("Lehrkraft für Deutsch als Fremdsprache an einer Sprachschule")


def test_language_name_linguist_is_not_linguistics():
    for title in ("Farsi Linguist (2026-0257)", "Linguist (Korean)"):
        s = Job(source="Indeed USA", title=title, url="https://x.de/" + title, context="degree in linguistics required")
        assert "linguistics" not in F.areas_of(s), title
    ok = Job(source="Indeed", title="Linguistic AI Auditor - Bengali", url="https://x.de/ai")
    assert "linguistics" in F.areas_of(ok)
    assert "Hervorgehoben" not in report.PAGE


def test_summer_school_dates_go_into_context():
    from datetime import date
    s = Job(source="LINGUIST List (Summer Schools)", title="Naxos Summer School", url="https://l.org/1", context="Focus: syntax", preset_area="summer_schools")
    m = details.EVENT_DATES.search("Dates: 04-Jul-2027 - 09-Jul-2027Location: Chora")
    details._event_dates(s, [details._iso(*m.groups()[:3]), details._iso(*m.groups()[3:])])
    assert s.context.startswith("Termin 04.07.2027 bis 09.07.2027. ")
    assert req.latest_date(s.context) == date(2027, 7, 9)


def test_job_for_another_language_is_excluded():
    from hss_job_finder.model import Job
    allowed = {"deutsch", "englisch", "französisch", "spanisch"}
    job = lambda title: Job(source="Indeed", title=title, url="u")
    for title in ["Polish Linguist and Phonetics Specialist", "Linguistic AI Auditor - Bengali", "Linguistic AI Auditor - Chinese Simplified",
                  "Vietnamese Linguist and Phonetics Specialist", "Linguistic AI Auditor - Malay"]:
        assert rules.other_required_language(job(title), allowed), title
    for title in ["German Linguist", "Linguistic AI Auditor - French", "DaF-Lehrkraft", "Lektor für Deutsch in Polen",
                  "Deutschlehrer an der Chinesisch-Deutschen Hochschule"]:
        assert not rules.other_required_language(job(title), allowed), title


def test_language_courses_are_not_linguistic_summer_schools():
    job = lambda title: Job(source="LINGUIST List (Summer Schools)", title=title, url="u", preset_area="summer_schools")
    for title in ["Persian Language Winter School", "Learn Russian through Songs", "South Asia Summer Language Institute (SASLI)",
                  "Wisconsin Intensive Summer Language Institutes (WISLI)", "Summer Institute for Languages of the Muslim World"]:
        assert not F.score(job(title), [], ("summer_schools",)), title
    for title in ["12th Naxos Summer School on Diachronic Linguistics", "LOT Winter School 2027",
                  "Autumn School: Minority and Endangered Language Varieties of Asia"]:
        assert F.score(job(title), [], ("summer_schools",)), title


def test_language_teacher_titles_need_german_context():
    job = lambda title, context="": Job(source="Arbeitsagentur", title=title, url="u", context=context)
    assert F.score(job("Sprach- und Bewerbungsdozent*in (m/w/d)", "Berufssprachkurse für Zugewanderte"), [], ("daf",))
    assert F.score(job("Sprachtrainer Deutsch (m/w/d)"), [], ("daf",))
    assert F.score(job("Sprachlehrkraft (m/w/d)", "Wir suchen für unsere Deutschkurse"), [], ("daf",))
    assert not F.score(job("Sprachdozent (m/w/d)"), [], ("daf",))
    assert not F.score(job("Sprachdozent Englisch"), [], ("daf",))


@pytest.mark.parametrize("text, required", [
    # aus echten Anzeigen der Arbeitsagentur vom 14.12.2026
    ("Abgeschlossenes Studium im Bereich Technische Redaktion oder vergleichbare Qualifikation", False),
    ("Abgeschlossenes Studium in technischer Redaktion, Kommunikationsmanagement oder eine vergleichbare Qualifikation", False),
    ("Studium im Bereich Dokumentation/Redaktion, Kommunikations-/Medienmanagement oder eine Weiterqualifizierung zum technischen Redakteur", False),
    ("Was wir von Dir erwarten: • Quereinstieg möglich • sehr gute Deutschkenntnisse in Wort und Schrift", False),
    ("Du verfügst über eine abgeschlossene technische oder kaufmännische Ausbildung.", False),
    ("Technisches oder kaufmännisches Hochschulstudium | Zertifizierung als technische:r Redakteur:in", False),
    ("Abgeschlossenes Studium, Kenntnisse im Maschinenbau sind von Vorteil.", False),
    ("Als Ingenieurdienstleister bieten wir dir eine Ausbildung an unserer Academy.", False),
    ("Sie haben ein Studium im Bereich Maschinenbau, sind Techniker oder Quereinsteiger?", True),
    ("Erfolgreich absolviertes Hochschulstudium im Maschinenbau, Informatik, der Technischen Redaktion oder vergleichbares Studium", True),
    ("Abgeschlossene Ausbildung zum:zur Technischen Produktdesigner:in, wünschenswerterweise Weiterbildung zum Technischen Redakteur", True),
    ("Abgeschlossenes Studium oder Ausbildung im technischen Bereich mit Erfahrung in technischer Dokumentation", False),
    ("Sie haben eine abgeschlossene technische Ausbildung, z. B. als Elektroniker.", True),
])
def test_technical_degree_required(text, required):
    assert bool(F.technical_degree_required(text)) is required, F.technical_degree_required(text)


def test_techwriting_titles():
    job = lambda title: Job(source="Arbeitsagentur", title=title, url="u")
    for title in ["Technischer Redakteur (m/w/d)", "Technische:r Redakteur:in (all genders)", "Technical Writer (m/w/d)",
                  "Redakteur (m/w/d) Dokumentation & Medienmanagement", "Mitarbeiter technische Dokumentation (m/w/d)",
                  "Redakteur (m/w/d) Technische Dokumentation Defence", "Technischer Redakteur (m/w/d) Quereinstieg",
                  # Praktika und Studentenjobs bleiben, sie zeigen nur den Hinweis auf die Einschreibung
                  "Werkstudent (m/w/d) Technische Redaktion", "Praxissemester Technische Redaktion"]:
        assert F.score(job(title), [], ("techwriting",)), title
    for title in ["Dokumentationsingenieur (m/w/d) Wehrtechnische Systeme", "Clinical Documentation Specialist, Clinician", "Reporter und Lokalredakteur (m/w/d)", "Technischer Zeichner (m/w/d)"]:
        assert not F.score(job(title), [], ("techwriting",)), title


def test_techwriting_job_with_technical_degree_is_dropped():
    from hss_job_finder import facts
    open_job = Job(source="Arbeitsagentur", title="Technischer Redakteur (m/w/d)", url="a")
    tech_job = Job(source="Arbeitsagentur", title="Technischer Redakteur (m/w/d)", url="b")
    for s in (open_job, tech_job):
        F.score(s, [], ("techwriting",))
    facts.from_text(open_job, "Abgeschlossenes Studium der Technischen Redaktion oder vergleichbare Qualifikation.", True)
    facts.from_text(tech_job, "Sie haben ein abgeschlossenes Studium der Elektrotechnik.", True)
    rule = next(drop for message, drop in rules.exclusions({}) if "Technische Redaktion" in message)
    assert not rule(open_job) and rule(tech_job)
    unread = Job(source="Arbeitsagentur", title="Technischer Redakteur (m/w/d)", url="c")
    F.score(unread, [], ("techwriting",))
    waiting = next(drop for message, drop in rules.exclusions({}) if "warten" in message)
    assert waiting(unread) and not waiting(open_job)
    assert "Elektrotechnik" in tech_job.tech_req


def test_annotation_area():
    yes = ["Language Annotator - German", "German Text Annotator – Freelance (Remote)", "German AI Data Rater",
           "LILT | German AI Content Experts", "German Linguist/Speech Data Verifier", "Personalized Internet Assessor - German speakers in Germany",
           "KI-Trainer (m/w/d) Deutsch, Homeoffice", "Datenannotation Deutsch (m/w/d) Minijob"]
    no = ["Swedish AI Data Rater", "German Speaking Rust Coding Evaluation Specialist", "Machine Learning Engineer Annotation Platform",
          "Telugu Audio Transcription QA", "Werkstudent Datenannotation",
          "Specialist Labeling (m/w/d)", "Data Labeler (Spanish Speaker)"]
    for title in yes:
        assert "annotation" in F.areas_of(Job(source="x", title=title, url="u")), title
    for title in no:
        assert "annotation" not in F.areas_of(Job(source="x", title=title, url="u")), title
    # Sprache nur im Text genannt
    assert "annotation" in F.areas_of(Job(source="x", title="AI Data Rater (Remote)", url="u", context="Native German speakers wanted"))
    assert "annotation" not in F.areas_of(Job(source="x", title="AI Data Rater (Remote)", url="u", context="Native Dutch speakers wanted"))


def test_marketing_and_editorial():
    cases = {
        "Content Marketing Manager (m/w/d)": {"marketing"},
        "Werkstudent Social Media": {"marketing"},
        "Social Media Manager (m/w/d) Teilzeit": {"marketing"},
        "Referent:in Presse- und Öffentlichkeitsarbeit": {"marketing"},
        "Texter (m/w/d) Homeoffice": {"marketing"},
        "Online-Redakteur (m/w/d)": {"editorial"},
        "Volontariat Redaktion (m/w/d)": {"editorial"},
        "Lektor:in (m/w/d) Kinder- und Jugendbuch": {"editorial"},
        "Korrektor (m/w/d) für Fachzeitschriften": {"editorial"},
        "Content Redakteur SEO (m/w/d)": {"editorial", "marketing"},
    }
    for title, want in cases.items():
        got = set(F.areas_of(Job(source="x", title=title, url="u"))) & {"marketing", "editorial"}
        assert got == want, (title, got)
    for title in ["Head of Marketing (m/w/d)", "Vertriebsmitarbeiter Marketing & Sales", "Marketing Automation Engineer",
                  "Technischer Redakteur (m/w/d)", "Lektor für Deutsch als Fremdsprache",
                  "Chefredakteur (m/w/d)", "Leitung Unternehmenskommunikation", "Redakteur Materialdaten (m/w/d)",
                  "Redakteur IPL (m/w/d)", "CE-Koordinator / Technische Dokumentation, Redaktion & Compliance (m/w/d)",
                  "wiss. Volontariat Direktion (m/w/d)", "Redakteur (m/w/d) im Bereich technische Dokumentation"]:
        got = set(F.areas_of(Job(source="x", title=title, url="u"))) & {"marketing", "editorial"}
        assert not got, (title, got)


def test_local_terms_use_home_office_nationwide():
    from hss_job_finder.sources import arbeitsagentur
    calls = []

    class Net:
        def get(self, url, params=None, headers=None):
            calls.append(dict(params))
            class R:
                def json(self):
                    return {"stellenangebote": []}
            return R()
    arbeitsagentur.search(Net(), {"search_terms": ["DaF", "Texter"], "local_terms": ["Texter"],
                                  "locations": [{"where": "Stuttgart", "radius": 50}, {}], "offer_types": [1]})
    texter = [c for c in calls if c["was"].startswith("Texter")]
    daf = [c for c in calls if c["was"] == "DaF"]
    assert any(c["was"] == "Texter Homeoffice" and "wo" not in c for c in texter)
    assert any(c.get("wo") == "Stuttgart" for c in texter)
    assert all(c["was"] == "DaF" for c in daf) and not any(c.get("wo") for c in daf)


def test_technical_editor_titles_go_to_techwriting():
    for title in ["Redakteur (m/w/d) im Bereich technische Dokumentation", "Technischer Schreiber / Redakteur (gn) mit Fokus auf Ersatzteilkatalogen",
                  "techn. Redakteur (w/m/d)", "Redakteur Beschreibende Dokumentation (m/w/d)"]:
        assert F.areas_of(Job(source="x", title=title, url="u")).keys() == {"techwriting"}, title  # sonst greift die Regel zum Technikfach nicht


@pytest.mark.parametrize("text, required", [
    ("Abgeschlossenes Studium der Betriebswirtschaftslehre mit Schwerpunkt Marketing.", True),
    ("Du hast ein abgeschlossenes Studium im Bereich Marketing oder eine kaufmännische Ausbildung.", True),
    ("Bachelor in Business Administration or Economics.", True),
    ("Abgeschlossenes Studium im Bereich Marketing, Kommunikation, Germanistik oder vergleichbar.", False),
    ("Studium der Wirtschafts- oder Kommunikationswissenschaften oder Quereinstieg mit Erfahrung.", False),
    ("Abgeschlossenes Studium, idealerweise im Bereich BWL oder Marketing.", False),
    ("Erste Erfahrung im Social-Media-Marketing und sehr gute Deutschkenntnisse.", False),
    ("Abgeschlossenes Hochschulstudium beliebiger Fachrichtung.", False),
    # Durchsicht 19.12.2026: Gestaltung statt Wirtschaft, "Kommunikationsdesign" öffnet die Stelle nicht
    ("Abgeschlossenes Studium im Bereich Grafikdesign, Kommunikationsdesign, Marketing oder einer vergleichbaren Qualifikation.", True),
    ("Du hast ein abgeschlossenes Studium in Design, Mode oder einem vergleichbaren Bereich.", True),
    ("Abgeschlossenes Studium oder Ausbildung in Grafikdesign, Mediendesign oder Mediengestaltung.", True),
    ("Studium der Kommunikationswissenschaft oder des Grafikdesigns.", False),
])
def test_business_degree_required(text, required):
    assert bool(F.business_degree_required(text)) is required, F.business_degree_required(text)


def test_marketing_job_with_business_degree_is_dropped():
    from hss_job_finder import facts
    biz = Job(source="Arbeitsagentur", title="Content Marketing Manager (m/w/d)", url="a")
    open_ = Job(source="Arbeitsagentur", title="Content Marketing Manager (m/w/d)", url="b")
    both = Job(source="Arbeitsagentur", title="Content Redakteur SEO (m/w/d)", url="c")
    for s in (biz, open_, both):
        F.score(s, [], ("marketing", "editorial"))
    facts.from_text(biz, "Abgeschlossenes Studium der Betriebswirtschaftslehre mit Schwerpunkt Marketing.", True)
    facts.from_text(open_, "Studium der Germanistik, Kommunikation oder vergleichbar.", True)
    facts.from_text(both, "Abgeschlossenes Studium der Betriebswirtschaftslehre mit Schwerpunkt Marketing.", True)
    rule = next(drop for message, drop in rules.exclusions({}) if message.startswith("Marketing"))
    assert rule(biz) and not rule(open_) and not rule(both)


# Echte Titel der Arbeitsagentur, von KULTweet, Indeed und jobs.ch (15.12.2026)
@pytest.mark.parametrize("title, want", [
    ("Terminologiemanager (m/w/d)", {"language_services"}),
    ("Übersetzungs- und Terminologiemanager", {"language_services"}),
    ("Prozessverantwortlicher von Terminologie-Prozessen im unternehmensweiten Managementsystem (m/w/d)", {"language_services"}),
    ("UX Writer (French/German) (w/m/d)", {"language_services"}),
    ("Conversation Designer (m/w/d)", {"language_services"}),
    ("Übersetzer:in für Leichte Sprache (m/w/d)", {"language_services"}),
    ("Senior Entwicklungsingenieur (m/w/d) - Sensorfusion & Lokalisierung", set()),
    ("Visual Content Designer (m/w/d) Schwerpunkt Fotografie & Video", set()),
    ("Referent:in für medizinische Datenstrukturen & Terminologie (m/w/d) (Vollzeit/Teilzeit)", set()),
    ("Freelance Localization Specialist - Korean", set()),
    ("Bildungsreferent*in (m/w/d) – Politische Bildung, Demokratieförderung und Projektarbeit", {"education"}),
    ("Dozent (m/w/d) in der Erwachsenenbildung", {"education"}),
    ("Mitarbeiter*in Studierendenmobilität im Team Erasmus+ Outgoing (w/m/d)", {"education"}),
    ("Incoming-Koordinator (w/m/d) / Kennzahl: 84-2026", {"education"}),
    ("E-Learning Autor (m/w/d)", {"education"}),
    ("Learning Content Specialist – Storyboarding & Lehrunterlagen (m/w/d)", {"education"}),
    ("Mitarbeiter/-in (w/m/d) Servicestelle Studienbüro/Studierendensekretariate  Kenn-Nr. 161/2026", {"education"}),
    ("Bildungsberater - Vertrieb (m/w/d)", set()),
    ("Telefonischer Bildungsberater (m/w/d), BildungsPuls GmbH", set()),
    ("Examinierte Pflegefachkraft (m/w/d) in der Erwachsenenbildung", set()),
    ("Schutz- und Sicherheitskraft internationales Büro m/w/d", set()),
    ("Ingenieur / Techniker (m/w/d) Testentwicklung Pharma (1314)", set()),
    ("Bildungsreferent als Leitung Bildungshaus (m/w/d)", set()),
    ("Seminarreferent*in (m/w/d)", {"education"}),
    ("Studienrichtungsmanager (m/w/d) in der Studienrichtung Steuern", {"education"}),
    ("Mitarbeiter/-in (w/m/d) für internationale Programme und regionale Kooperationen", {"education"}),
    ("Sachbearbeitung Outgoing Students (m/w/d)", {"education"}),
    ("Projektkoordination SWF International Partnership HUB (m/w/d)", {"education"}),
    ("Leitung Standortentwicklung Erwachsenenbildung (w/m/d)", set()),
])
def test_language_services_and_education(title, want):
    got = set(F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))) & {"language_services", "education"}
    assert got == want, (title, got)


@pytest.mark.parametrize("title", [
    "Fachkraft (m/w/d) Energiewirtschaft in Teilzeit - Abrechnung und Marktkommunikation",
    "Monteure für Kupfer- und Glasfaserkabel / Kommunikationselektroniker (m/w/d)",
    "Passenger Information and Communication Systems Mechanical Integration (m/f/d)",  # Siemens Spanien, 28.12.2026
])
def test_marketing_technical_false_positives(title):
    assert "marketing" not in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


def test_orientation_courses_count_as_daf():
    job = Job(source="Arbeitsagentur", title="Dozent (m/w/d) für Erstorientierungskurse für Schutzsuchende und Zugewanderte", url="u")
    assert "daf" in F.areas_of(job)


@pytest.mark.parametrize("title, context, want", [
    # KI-Datenarbeit: nur KI-Annotation
    ("AI Language Specialist | German L2 Expertise", "", {"annotation"}),
    ("German Language Specialist - Freelance AI Trainer Project", "", {"annotation"}),
    ("Language Data Specialist German (m/w/d)", "", {"annotation"}),
    ("Sprachdatenmanager (m/w/d)", "", {"annotation"}),
    ("German Language Expert (Remote)", "help us train large language models", {"annotation"}),
    ("LLM Response Evaluator – German Linguist", "evaluate AI-generated texts", {"annotation"}),
    # Sprache gestalten oder verwalten: nur Sprachdienste
    ("Language Quality Manager German (m/w/d)", "", {"language_services"}),
    ("Analytical Linguist (German)", "", {"language_services"}),
    ("Terminologiemanager (m/w/d)", "", {"language_services"}),
    ("UX Writer (French/German) (w/m/d)", "", {"language_services"}),
    # ohne KI-Bezug und ohne Gestaltung: keines von beiden
    ("German Language Expert (Remote)", "localization of marketing material", set()),
])
def test_annotation_and_language_services_are_separate(title, context, want):
    got = set(F.areas_of(Job(source="Indeed", title=title, url="u", context=context))) & {"annotation", "language_services", "linguistics"}
    assert got == want, (title, got)


@pytest.mark.parametrize("title, occupation", [
    ("Deutsch-Dozent (m/w/d) - mit BSK-Zulassung", "Germanist/in"),
    ("Dozent*in Berufssprachkurs BSK (Pflege) & B2-Wiederholerkurse (m/w/d)", "Germanist/in · Lehrer/in - Deutsch als Fremdsprache"),
    ("Lehrkraft / Dozent (m/w/d) für Deutsch – Fachschule Sozialwesen (6 Std./Woche)", "Germanist/in · Quereinstieg geeignet"),
    ("Dozent (m/w/d) für Deutsch als Fremdsprache in Saalfeld und Pößneck", "Dolmetscher/in"),
])
def test_occupation_does_not_turn_daf_course_into_other_fields(title, occupation):
    # Bei der Arbeitsagentur steht im Kontext nur der Beruf, den der Arbeitgeber aus einer Liste wählt
    got = set(F.areas_of(Job(source="Arbeitsagentur", title=title, url="u", context=occupation)))
    assert got & {"daf", "linguistics", "humanities"} == {"daf"}, got


def test_occupation_still_counts_without_daf():
    job = Job(source="Arbeitsagentur", url="u", context="Germanist/in",
              title="Wiss. Mitarbeiter/in (m/w/d) Historische Sprachwissenschaft/Sprachgeschichte des Deutschen")
    assert "linguistics" in F.areas_of(job)


@pytest.mark.parametrize("title, want", [
    # Echte Titel der Arbeitsagentur (Abfrage nach Berufen, 15.12.2026) und aus der Recherche
    ("Dozent:in (m/w/d) DAF/DAZ – Erwachsenenbildung mit Fokus Arbeitsmarktintegration", {"daf", "education"}),
    # Titel in Großbuchstaben, der erste mit Tippfehler (Hueber-Jobbörse, 31.12.2026)
    ("DAF-HONORARLEHRKÄFTE FÜR JUGENDKURS IN HEILBRONN", {"daf"}),
    ("TR_Deutsch-als-Fremdsprache", {"daf"}),  # Name einer PDF-Datei beim BFI Tirol
    ("Sprachlehrer*innen als Honorarkräfte für DAF in Intensivkursen gesucht", {"daf"}),
    ("DAZ-Lehrkraft (m/w/d) für eine Deutschklasse am Staatlichen Beruflichen Schulzentrum in Vilshofen", {"daf"}),
    ("Serviceberater / Kundendienstberater für DAF (m/w/d)", set()),
    ("Kfz-Mechatroniker (m/w/d) mit DAF-Lehrgang", set()),
    ("Trainer für Nutzfahrzeuge, Dozent DAF Trucks (m/w/d)", set()),
    ("Dozent/in (m,w,d) für die Fachsprachprüfung Medizin", {"daf"}),
    ("Content Creation Manager:in (m/w/d)", {"marketing"}),
    ("Content & Campaign Manager (m/w/d)", {"marketing"}),
    ("Media Relations Manager (m/w/d)", {"marketing"}),
    ("Public Relation Management (w/m/d)", {"marketing"}),
    ("Public-Relations-Manager/in", {"marketing"}),
    ("PR (Junior) Account Manager (m/w/d) gesucht! Ab sofort, in Teil- oder Vollzeit.", {"marketing"}),
    ("Lehrkraft für Kommunikation (m/w/d) lebensARTplus Märkischer Kreis/Hemer", set()),
    ("Senior PKI Engineer / Public Key Infrastructure Specialist (m/w/d)", set()),
    ("Key Account Manager (m/w/d) Kommunikationslösungen", set()),
    ("Online-Reporter*in (m/w/d)", {"editorial"}),
    ("Projektmanager (m/w/d) Fremdsprachen Lehrwerke", {"editorial"}),
    ("Ausbilder / Technischer Trainer (m/w/d) Zerspanung, CNC & Metallbearbeitung | Lehrwerkstatt", set()),
    ("Lehrwerkmeister Kraftfahrzeugtechnik (m/w/d)", set()),
    ("AUSSENDIENSTMITARBEITER  / BERATER FÜR BILDUNGSMEDIEN (m/w/d)", set()),
    ("Mitarbeiter (m/w/d) im Kundenservice (Bildungsmedien & digitale Weiterbildung)", set()),
    ("Wissenschaftlicher Koordinator / Wissenschaftliche Koordinator...", {"education"}),
    ("Deutsch4U-Kursleitung (m/w/d) in Bad Wildungen", {"daf"}),
    ("Redakteur (m/w/d) Testentwicklung", {"editorial", "education"}),
    ("Referent*in (w/m/d) für zukunftsfähiges Lehren und Lernen", {"education"}),
    ("Referent:in für Lehrkooperationen (m/w/d) in der Karlsruhe School of Education", {"education"}),
    ("Referent:in Bildungspraxis", {"education"}),
    ("Wissenschaftlich-pädagogische Koordination - Sprache und Berufsorientierung - gesucht", {"education"}),
    ("Koordinator (m/w/d) für die berufliche Bildung in der JVA Neustrelitz", {"education"}),
    ("Projektreferent/-in für internationale Akkreditierung und Studiengangsentwicklung (w/m/d)", {"education"}),
    ("Wissenschaftskoordinator (m/w/d)", {"education"}),
    ("wiss. Postdoc-Koordinatorin bzw. wiss. Postdoc-Koordinator (m/w/d)", {"education"}),
    ("Coordinator (m/f/d) Academic Operations Office", {"education"}),
    ("Mitarbeiter*in (m/w/d) Studienorganisation für den  Bachelorstudiengang Hebammenwissenschaft", {"education"}),
    ("Studienkoordinator / Study Nurse (m/w/d) Universitäres Kinderwunschzentrum", set()),
    ("Studienkoordinator Klinische Forschung (m/w/d)", set()),
    ("Referent (m/w/d) Übersetzungsmanagement und KI-Sprachtechnologie - Defence", {"language_services"}),
    # Recherche 16.12.2026: Redenschreiben und Datenarbeit für Sprecher einer Sprache
    ("Referent*in (w/m/d) als Redenschreiber*in befristet", {"editorial"}),
    ("Speechwriter (m/w/d) für die Geschäftsführung", {"editorial"}),
    ("Data Labeler (German Speaker) - (Global Discovery, Consumer Products)", {"annotation"}),
])
def test_titles_from_occupation_check(title, want):
    areas = {"daf", "marketing", "editorial", "education", "language_services", "annotation"}
    got = set(F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))) & areas
    assert got == want, (title, got)


# Titel von Glassdoor, StepStone, interamt, service.bund.de und KULTweet (im Browser gesammelt am 16.12.2026)
@pytest.mark.parametrize("title,want", [
    ("Translation Project Manager (m/w/d)", {"language_services"}),
    ("Projektmanager (m/w/d), Bereich Übersetzungen - München", {"language_services"}),
    ("Kundenbetreuer, Projektmanager (m/w/d) im Übersetzungsbereich", {"language_services"}),
    ("Projektmanager in einem Übersetzungsbüro gesucht", {"language_services"}),
    ("Senior Translation Project Manager (m/w/d)", set()),
    ("In-house German Video Games Linguist", {"language_services"}),
    ("Language Producer - German, Originals Localization", {"language_services"}),
    ("Copywriting-Trainee (m/w/d) – Remote / Home-Office", {"marketing"}),
    ("Strategische:r Wissenschaftskommunikator:in – Exzellenzuniversität", {"marketing"}),
    ("Italian Market Copywriter & Content Localization Specialist", set()),
    ("Volontariat (m/w/d) in den Programmbereichen Thienemann, Gabriel und Aladin", {"editorial"}),
    ("wissenschaftliche/r / programmverantwortliche/r Mitarbeiter/in (m/w/d) im Fachbereich Fremdsprachen der VHS",
     {"education"}),
    ("Mitarbeitende*n für Internationale Hochschulkooperationen und Global Engagement der UDE (w/m/d)", {"education"}),
    ("Projektbeauftragte*r „Deutsch-Französischer Freiwilligendienst im Hochschulbereich“ (all genders)", {"education"}),
    ("Landesbeauftragte für die Freiwilligen- und Begegnungsarbeit in Frankreich und dem Vereinigten Königreich",
     {"education"}),
    # Meist eine Lehrstelle mit Organisation der Kurse, sie gehört zu den DaF-Stellen (Entscheidung vom 16.12.2026)
    ("Beauftragte/ -r (m/ w/ d) für Sprachkurse u. Prüfungen in Vollzeit, befristet", {"daf"}),
    ("Beauftragte*r für Sprachkurse und Prüfungen (m/w/d), Goethe-Institut Zypern", {"daf"}),
    ("Bundesfreiwilligendienst (BFD) im Museum", set()),
    ("Student Employee (m/w/d) im Bereich Instructional Design", {"education"}),
    ("Fremdsprachenassistenz der Gremienorganisation Kennziffer: 26.177-9120", set()),
    ("Fremdsprachenassistent*in im Lehrbereichssekretariat (m/w/d)", set()),
    ("Fremdsprachenassistenz für Deutsch an Schulen in Frankreich", {"daf"}),
    ("SAMSUNG - Linguistic & AI Test Specialist (m/w/d) für Galaxy AI", {"annotation"}),
])
def test_titles_from_blocked_portals(title, want):
    areas = {"daf", "linguistics", "marketing", "editorial", "education", "language_services", "annotation"}
    got = set(F.areas_of(Job(source="Glassdoor", title=title, url="u"))) & areas
    assert got == want, (title, got)


# Fehlzuordnungen im Nachbau der Seite vom 16.12.2026
@pytest.mark.parametrize("title,want", [
    ("Computerlinguist:in (m/w/d) in der Technischen Kommunikation mit Schwerpunkt KI", {"techwriting"}),
    ("Clinical and Communication Skills Tutor Panel", set()),
    ("Visiting Fellowship in Culture, Communication, and Society", set()),
    ("Digital Marketing Manager - Schwerpunkt niederländischer Markt (m/w/d), Berlin", set()),
    ("Produkttrainer (m/w/d) im Auftrag für Samsung JET Services Marketing GmbH", set()),
    ("(Junior) Customer Success Manager Marketing (all genders)", set()),
    ("Fachdidaktik Spanisch - 0,5 Lektor:in 13TV-L am FB10 der Universität Bremen", set()),
    ("Lektor*in Kinderbuch (M/W/D)", {"editorial"}),
])
def test_media_titles_from_rebuild(title, want):
    got = set(F.areas_of(Job(source="KULTweet", title=title, url="u"))) & {"marketing", "editorial", "techwriting"}
    assert got == want, (title, got)


def test_navigation_link_is_not_a_job():
    assert not F.score(Job(source="Uni Gießen, DaZ in der Praxis", title="Bildergalerie Pressestelle", url="u"),
                       areas=("daf", "marketing"))
    # Überschrift über den PDF-Ausschreibungen beim did deutsch-institut, die Stellen selbst kommen einzeln
    heading = Job(source="did deutsch-institut, Karriere", title="Stellenangebote (PDF-Downloads):", url="u", trusted=True,
                  context="Stellenangebote (PDF-Downloads): Residenzleitung Co-Leitung (Residenzkurse) DaF-Unterricht")
    assert not F.score(heading, areas=("daf",))


def test_goethe_keeps_language_course_management():
    # "Beauftragte*r für Sprachkurse und Prüfungen" organisiert die Spracharbeit eines Instituts, das ist keine Verwaltung
    job = Job(source="Goethe-Institut Zypern", title="Beauftragte*r für Sprachkurse und Prüfungen (m/w/d)", url="u")
    assert F.score(job, areas=("daf", "education"))
    assert not F.score(Job(source="Goethe-Institut Zypern", title="Sachbearbeiter*in Buchhaltung", url="u"),
                       areas=("daf", "education"))


@pytest.mark.parametrize("title", [
    "Sachverständige/Sachverständiger für Sprach- und Audioanalyse",
    "Phonetikerin / Phonetiker (m/w/d) für die Sprechererkennung",
])
def test_forensic_language_jobs_are_linguistics(title):
    assert "linguistics" in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


@pytest.mark.parametrize("title, want", [
    ("Referentin / einen Referenten (w/m/d) Ausstellungen", True),
    ("Kunstvermittler:innen - Skulptur Projekte 2027 (w/m/d)", True),
    ("Mitarbeiter (m/w/d) für Archiv, Ausstellungen, internationale Kulturarbeit", True),
    ("Projektleiter (m/w/d) Messe- und Ausstellungsbau", False),
    ("Junior-Projektleiter (m/w/d) – Messebau, Ausstellungen & Events", False),
    ("Ausstellungsberater (m/w/d)", False),
    ("Vertriebsmitarbeiter (m/w/d) Ausstellung", False),
    ("Museologin/einen Museologen (m/w/d)", True),
    ("Wissenschaftliche Mitarbeiterin (m/w/d) Digital Humanities", True),
    ("Projektmitarbeiter*in Digital Humanities und Edition (m/w/d)", True),
    ("Wissenschaftliche*r Mitarbeiter*in - Zoologisches Institut und Museum", False),
    ("Kustos/Kustodin Botanisches Museum (m/w/d)", False),
])
def test_museum_and_culture_titles_are_humanities(title, want):
    assert ("humanities" in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))) == want


def test_title_that_rules_out_german_teachers_is_not_daf():
    # Glassdoor (16.12.2026): "Onlinelehrer Norwegisch, Schwedisch, ... - KEINE DEUTSCHLEHRER" landete wegen
    # "DEUTSCHLEHRER" bei DaF. Im Anzeigentext darf "keine Deutschlehrer-Ausbildung nötig" aber stehen.
    title = "Onlinelehrer Norwegisch, Schwedisch, Dänisch, Isländisch, Finnisch - KEINE DEUTSCHLEHRER"
    assert not F.score(Job(source="Glassdoor, Linguistik", title=title, url="u"), areas=F.AREAS)
    assert F.score(Job(source="x", title="DaF-Lehrkraft (m/w/d) für Integrationskurse", url="u",
                       context="Quereinstieg möglich, Sie brauchen keine Deutschlehrer-Ausbildung."))


@pytest.mark.parametrize("title, volunteer", [
    ("Aufruf TutorSpace: Ehrenamtliche Deutschlehrer/-innen für ukrainische Geflüchtete", True),
    ("Deutschlehrer (ehrenamtlich) für das Sprachcafé gesucht", True),
    ("Sprachpatin im Ehrenamt", True),
    ("Volunteer German Teacher", True),
    ("Bundesfreiwilligendienst in der Sprachschule", True),
    ("FSJ Kultur im Literaturhaus", True),
    # Bezahlte Stellen rund um Ehrenamt und Freiwilligendienste bleiben
    ("Koordinator*in für ehrenamtliche Deutschkurse (m/w/d)", False),
    ("Bildungsreferent*in (m/w/d) für Freiwilligendienst FEE", False),
    ("Projektbeauftragte*r Deutsch-Französischer Freiwilligendienst im Hochschulbereich", False),
    ("Volunteer Coordinator (m/w/d)", False),
    ("DaF-Lehrkraft (m/w/d) auf Honorarbasis", False),
])
def test_volunteer_positions_are_left_out(title, volunteer):
    # Ehrenamtliche Stellen und Freiwilligendienste sind keine Stellen (Entscheidung vom 16.12.2026)
    assert F.volunteer_position(title) is volunteer


def test_volunteer_teaching_is_not_reported():
    s = Job(source="Uni Gießen, DaZ in der Praxis", title="Aufruf TutorSpace: Ehrenamtliche Deutschlehrer/-innen für "
            "ukrainische Geflüchtete", url="https://www.uni-giessen.de/x", trusted=True, preset_area="daf")
    assert not F.score(s, areas=F.AREAS)


@pytest.mark.parametrize("title, context, linguistics", [
    ("Akademischer Mitarbeiter/Akademische Mitarbeiterin (100%, E 13 TV-L ; m/w/d)",
     "Wissenschaftliche/r Mitarbeiter/in · Suchbegriff: Sprachwissenschaft", True),
    ("wissenschaftliche*r Mitarbeiter*in (w/m/d)", "Wissenschaftliche/r Mitarbeiter/in · Suchbegriff: Linguistik", True),
    ("Akademische/r Mitarbeiter/in (m/w/d, E13 TV-L, 50% oder 2x25%)", "Suchbegriff: Linguistik", True),
    ("Wissenschaftliche*r Projektmitarbeiter*in Ausschreibungs-ID: fb09-0027-wmz-2026", "Suchbegriff: Lexikographie", True),
    ("wissenschaftliche*r Mitarbeiter*in (w/m/d)", "Wissenschaftliche/r Mitarbeiter/in", False),
    ("Logopäde (m/w/d)", "Logopäde/Logopädin · Suchbegriff: Linguistik", False),
    ("VERTRIEBSMITARBEITER (M/W/D) IM INNENDIENST", "Kaufmann/-frau · Suchbegriff: Linguistik", False),
])
def test_field_term_counts_only_for_research_titles(title, context, linguistics):
    s = Job(source="Arbeitsagentur", title=title, url="u", context=context)
    assert ("linguistics" in F.areas_of(s)) is linguistics


@pytest.mark.parametrize("title", [
    # Die Arbeitsagentur kürzt lange Titel mit "..."
    "Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Frem...",
    "Lehrkräfte für die berufsbezogene Sprachförderung von ...",
])
def test_daf_titles_cut_short_or_named_after_the_program(title):
    assert "daf" in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


@pytest.mark.parametrize("title, area", [
    ("Project Manager Translations (all genders) 20h/50%", "language_services"),
    ("Programmplaner in der Produktionsplanung für HV-Motoren (w/m/d)", None),
    ("Projektmanager Programmplanung und Recovery (m/w/d)", None),
    ("Programmplaner/in (m/w/d) für den Fachbereich Sprachen der Volkshochschule", "education"),
    ("Pädagogische/r Mitarbeiter/in Programmplanung Weiterbildung (m/w/d)", "education"),
])
def test_translation_projects_and_programme_planning(title, area):
    found = F.areas_of(Job(source="Indeed", title=title, url="u"))
    if area:
        assert area in found, found
    else:
        assert not {"education", "language_services"} & set(found), found


def test_programme_planning_on_culture_job_board():
    # KULTweet ist eine Stellenbörse für Kultur und Bildung: dort ist Programmplanung keine Produktionsplanung
    title = "Person für den Bereich Programmplanung im Conne Island mit 25h/ Woche, unbefristet"
    assert "education" in F.areas_of(Job(source="KULTweet", title=title, url="u"))
    assert "education" not in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


@pytest.mark.parametrize("title, area", [
    ("Rédacteur web H/F", "editorial"),
    ("Redactor/a de contenidos", "editorial"),
    ("Correcteur / Correctrice", "editorial"),
    ("Chargé de communication (H/F)", "marketing"),
    ("Técnico de comunicación", "marketing"),
    ("Linguiste informaticien", None),
    ("Lingüista para proyecto de diccionario", "linguistics"),
    ("Lexicographe", "language_services"),
    ("Ingénieur pédagogique e-learning", "education"),
    ("Diseñador instruccional", "education"),
])
def test_french_and_spanish_titles(title, area):
    found = F.areas_of(Job(source="Indeed France", title=title, url="u"))
    if area:
        assert area in found, found


@pytest.mark.parametrize("title, area", [
    ("Rédacteur technique (H/F)", "techwriting"),
    ("Redactor técnico", "techwriting"),
    ("Chef de projet localisation", "language_services"),
    ("Gestor de proyectos de traducción", "language_services"),
])
def test_more_foreign_titles(title, area):
    assert area in F.areas_of(Job(source="Indeed France", title=title, url="u"))


def _editor(title, text):
    """Eine gelesene Redaktionsstelle nach dem Lesen, dazu dieselbe aus dem Merkzettel."""
    from hss_job_finder import facts
    s, again = (Job(source="Arbeitsagentur", title=title, url="u") for _ in range(2))
    for job in (s, again):
        F.score(job, [], ("techwriting", "editorial", "humanities"))
    facts.from_text(s, text, True)
    facts.from_cache(again, facts.to_cache(s, text, True, 6, "2026-12-28"))
    for job in (s, again):
        rules.technical_editors([job])
    assert (s.areas, s.tech_req) == (again.areas, again.tech_req)
    return s


@pytest.mark.parametrize("title, text, technical, needs_degree", [
    # Arbeitsagentur, 28.12.2026: "Redakteur/in" ist in Österreich der Beruf, gemeint war sechsmal die Technische Redaktion
    ("Redakteur/in", "Erstellung von techn. Dokumentationen wie z.B. Betriebs- und Installationsanleitungen, Wartungsanleitungen. "
     "Dein Profil: Ausgeprägtes Sprachgefühl und Studium der Technischen Kommunikation", True, False),
    ("Redakteur/in", "Überarbeitung bestehender Betriebs-, Bedienungs-, Wartungs- und Instandhaltungsunterlagen. Mehrjährige Erfahrung in der "
     "technischen Redaktion. Abgeschlossene technische Ausbildung (HTL, Lehre, Meister, FH oder vergleichbar)", True, True),
    ("Redaktionelle MitarbeiterIn (m/w/d)", "für den Bereich Technische Dokumentation (m/w/d). Aktualisierung von technischen Dokumenten wie z.B. "
     "Betriebsanleitungen mit dem Redaktionssystem Schema ST4", True, False),
    # Eine Redaktion, die Technik nur erwähnt
    ("Online-Redakteur (m/w/d)", "Du schreibst Artikel über Elektrofahrräder und erklärst auch mal eine Bedienungsanleitung.", False, False),
    ("Redakteur (m/w/d)", "Abgeschlossenes Studium der Germanistik, Recherche und Erstellung aktueller Fachmeldungen", False, False),
])
def test_editors_of_technical_documents(title, text, technical, needs_degree):
    s = _editor(title, text)
    assert (s.areas == ["techwriting"]) is technical and ("editorial" in s.areas) is not technical
    assert bool(s.tech_req) is needs_degree


@pytest.mark.parametrize("title", [
    # Redaktion als Rechts-, Verwaltungs- oder Bauberuf (Indeed Frankreich und Spanien, Arbeitsagentur, 28.12.2026)
    "Rédacteur juridique (H/F)", "CDD Rédacteur Contentieux (H/F)", "Rédacteur juriste notarial H/F", "Rédacteur / Rédactrice en chimie (H/F)",
    "Rédacteur Rédactrice au Cabinet de l'Adjoint au Maire de Paris F/H", "Redactrice / redacteur memoires techniques",
    "Rédacteur de rapport de diagnostic en peinture murale", "ARQUITECTO REDACTOR DE PROYECTOS",
    "Volljurist (m/w/d) als Lektor im Zivilverfahrensrecht", "Wahlstation Redaktion Recht und Justiz (01/2028 - 12/2028)",
])
def test_legal_and_technical_writers_are_no_editors(title):
    assert not {"editorial", "humanities"} & set(F.areas_of(Job(source="Indeed France", title=title, url="u")))


@pytest.mark.parametrize("title, area", [
    ("Video Editor", "editorial"), ("Junior Video editor", "editorial"), ("Editor Audiovisual Hibrido", "editorial"),
    ("Multimedia Artist ( Photo and Video Editor )", "editorial"), ("Animatic Editor: 2D Comedy", "editorial"),
    ("Global Head External Communications", "marketing"), ("VP Marketing", "marketing"),
])
def test_video_editors_and_heads_are_not_media_jobs(title, area):
    assert area not in F.areas_of(Job(source="Indeed Canada", title=title, url="u"))


def test_content_and_copy_editors_stay():
    for title in ["Content Editor", "Copy Editor", "Editor Jr"]:
        assert "editorial" in F.areas_of(Job(source="Indeed UK", title=title, url="u")), title


@pytest.mark.parametrize("title", [
    "Ausbilder (m/w/d) Elektrotechnik für die Erwachsenenbildung",
    "Sozialpädagoge (m/w/d) in der Erwachsenenbildung",
    "Ärztliche:r Mitarbeiter:in Curriculumsentwicklung",
    "Dozent der Erwachsenenbildung (m/w/d) Alternativ: Handwerker mit Dozentenerfahrung",
    "Head – Instructional Design & Content",
    "Full stack - E-Learning (Instructional Designer & Developer, 3 - 5 yrs)",
    "Bildungskoordinator*in/ Bildungsmanager*in/ Account Manager*in (m/w/d)",
    "SR. Learning & Development Manager (PREFERRED INSTRUCTIONAL DESIGNER EXPERIENCE)",
    'Wissenschaftlicher Mitarbeiter (m/w/d) im Projekt "E-LEARNING AND VIRTUAL-REALITY-TRAINING FOR EMERGENCY DRONE PILOTS"',
    # Bundesweite Suche vom 28.12.2026: Betreuung und Vertrieb bei Bildungsträgern, Unterricht in fremden Fächern
    "Kundenbetreuer in der Erwachsenenbildung (m/w/d) - Kassel, COMCAVE.COLLEGE® KASSEL",
    "Aussendienstmitarbeiter im Bereich Erwachsenenbildung gesucht",
    "EDV-Dozent (m/w/d) in der Erwachsenenbildung",
    "Dozent / Referent in der Erwachsenenbildung im Schwerpunkt DATEV® & LEXWARE®",
    "Dozent (m/w/d) in der Erwachsenenbildung - SWL / Prozesse der Lagerlogistik für Lagerumschulungen",
    "Dozenten (w/m/d) Erwachsenenbildung Umschulungs- und Qualifizierungsmaßnahmen in Bochum",
    "Pädagoge (m/w/d) für Erwachsenenbildung im Bahnbetrieb",
    # Erasmus-Universität Rotterdam, nicht das Austauschprogramm
    "Erasmus Enterprise is looking for a Video- & Content Creative (32 hours per week)",
    "Erasmus Initiatives: Research Funding Advisor",
])
def test_not_education_jobs(title):
    assert "education" not in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u"))


@pytest.mark.parametrize("title, employer, want", [
    ("Studienkoordinator (m/w/d) in Teilzeit", "Universitätsklinikum Regensburg", False),  # klinische Studien
    ("Studienkoordinator (m/w/d) in Teilzeit", "Hochschule Worms", True),
    ("Dozent in der Erwachsenenbildung (m/w/d)", "Weststadt Akademie GmbH", True),
    ("Mitarbeiter*in Studierendenmobilität im Team Erasmus+ Outgoing (w/m/d)", "RWTH Aachen", True),
    ("Erasmus-Koordinator*in (m/w/d)", "Hochschule Bremen", True),
])
def test_education_jobs_by_employer(title, employer, want):
    assert ("education" in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u", employer=employer))) == want


def test_search_note_does_not_make_a_daf_job():
    # "Suchbegriff: Germanistik" im Kontext ist kein Hinweis auf Deutschunterricht
    s = Job(source="Arbeitsagentur", title="Lektor / Lektorin (m/w/d) für Russisch", url="u",
            context="Lektor/in - Verlage · Suchbegriff: Germanistik")
    found = F.areas_of(s)
    assert "daf" not in found and "editorial" not in found


def test_browser_list_entries_are_classified_again():
    # Einträge aus der Liste des Browser-Skripts: alte Einordnungen (alles DaF) werden mit den aktuellen Regeln neu bestimmt
    vol = Job(source="Glassdoor, Lektorat", title="Volontär*in Lektorat für den Bereich Bewusst leben (m/w/d)", url="a",
              manual=True, trusted=True, preset_area="daf", context="geprüft am 16.12.2026")
    assert F.score(vol, [], ["daf", "humanities", "editorial"]) and "daf" not in vol.areas
    no = Job(source="Glassdoor, Linguistik", url="b", manual=True, trusted=True, preset_area="daf",
             title="Onlinelehrer Norwegisch, Schwedisch, Dänisch, Isländisch, Finnisch - KEINE DEUTSCHLEHRER")
    assert not F.score(no, [], ["daf"])
    goethe = Job(source="Goethe-Institut Ruanda", title="Honorarlehrkraft", url="c", manual=True, trusted=True, preset_area="daf")
    assert F.score(goethe, [], ["daf"]) and goethe.areas == ["daf"]


@pytest.mark.parametrize("title, area", [
    ("Full Time English Instructor", "linguistics"), ("Native English Instructor (American English), Sharjah", "linguistics"),
    ("Netherland Dutch Tutor ( Online)", "linguistics"), ("Part-time JAPANESE Language Instructor (HYBRID)", "linguistics"),
    ("English As A Second Language Instructor", "linguistics"), ("Kannada Linguist - FTC", "linguistics"),
    ("Brokerage Export Rater (m/w/d) 100%", "annotation"), ("Clinical Terminologist", "language_services"),
    ("Apelon Terminology Server Administrator", "language_services"),
    ("Security Officer Communications Dispatch", "marketing"), ("Head of Technical Writing #1369", "techwriting"),
    ("Associate Director, Regulatory Affairs, Technical Writer", "techwriting"), ("Lead Technical Writer", "techwriting"),
    ("Video Editor / Content Creator", "humanities"), ("Autocad Editor / Draftman", "humanities"), ("GIS Editor", "editorial"),
    ("Meta Ads Editor", "editorial"), ("Picture Editor", "editorial"), ("Tagesmutter/Tagesvater (m/w/d) - Springerin", "humanities"),
    ("Submit CVs – New Recruitment at HR-on-Wheels", "humanities"),
])
def test_wrong_areas_found_in_the_list(title, area):
    s = Job(source="Indeed", title=title, url="u", context="linguistics degree, humanities")
    assert area not in F.areas_of(s), F.areas_of(s)


def test_language_named_in_a_linguist_title_counts_as_required():
    from hss_job_finder import highlights
    s = Job(source="Indeed", title="Data Linguistic with Dutch", url="u"); s.areas = ["linguistics"]
    assert highlights.required_languages(s) == ["Niederländisch"]
    k = Job(source="Indeed", title="Content Writer (English & Malayalam)", url="u"); k.areas = ["marketing"]
    assert "Malayalam" in highlights.required_languages(k)


def test_manual_entry_with_excluded_title_is_dropped():
    s = Job(source="baito, Erwachsenenbildung", title="Sozialpädagoge (m/w/d) in der Erwachsenenbildung", url="u",
            manual=True, trusted=True, preset_area="education")
    assert not F.score(s, areas=["daf", "education", "humanities"])


def test_publisher_traineeship_from_daf_search_is_not_daf():
    s = Job(source="Indeed", title="Volontär*in Lektorat für den Bereich Bewusst leben (m/w/d)", url="u", trusted=True)
    assert "daf" not in F.areas_of(s)


# Durchsicht der Listen Redaktion & Lektorat und Marketing & Kommunikation (16.12.2026)
@pytest.mark.parametrize("title", [
    "911 EMERGENCY COMMUNICATIONS OFFICER", "Ambulance Communications Officer (Irregularly Scheduled)", "Police Communications Operator",
    "Analista de Despacho – Telecomunicaciones", "Communication Technician", "Ing. Electrónico En Telecomunicaciones/Control",
    "Técnico/a de Redes y Comunicaciones", "Servicio técnico - técnico/a en comunicaciones", "IT & COMMUNICATIONS OFFICER",
    "Guest Service Officer - Communications Center", "Elektroplaner Smart Home als Content Creator",
    "Vendedores(as) de Telemarketing", "Business Development Representative & Marketing", "Co-founder & Digital Marketing Specialist",
    "Digital Marketing Specialist (Bahraini National)", "Public Relations Officer (PRO)", "HR & Public Relations Officer (PRO)",
    "Graphic Designer & Marketing Assistant", "Visual Communication Designer", "Webdesignerin mit SEO/SEM und Social Media gesucht",
    "Mediengestalter Digital & Print – Social Media", "Diseñadora Gráfica/Community Manager",
    "Sr. Marketing Manager", "SR MARKETING MANAGER", "Social Media Lead", "Regional Marketing Leader", "Head de Marketing",
    "Directeur Marketing & Communication France", "Hoofd Social Media – Content & Kwaliteit", "Principal Business Content Writer",
    "Med. Advisor Digital Channel Communication", "Language and Communication Interventionist Aide (Psychology)",
    "Chargé de cours : AEC en Automatisation et contrôle, groupe 30 – Réseaux industriels de communication",
    "Adjunct in Foreign Language German Studies - School of Arts and Communication",
    "Managing Editor, Niagara Dailies (Full-time)", "Executive Editor", "Deputy Editor, Politics", "Rédacteur / Rédactrice en Chef adjoint(e) H/F",
    "Editor de vídeo", "Vidéo Editor", "Arzt als Autor / Fachredakteur (m/w/d)", "Formateur/correcteur - Expert métier gendarmerie (H/F)",
    "Redactor De Tesis En Contabilidad- Remoto Cuenca", "Asesor y redactor de tesis y artículos científicos - Ingeniería",
    "DUBBING IA EDITOR tedesco/svizzero tedesco>italiano", "EKONOMICKÁ FAKULTA - LEKTOR/KA NA KATEDRU CIZÍCH JAZYKŮ",
    "Bibliothekar (m/w/d) für das Lektorat Kinder- und Jugendliteratur",
])
def test_reviewed_titles_are_not_marketing_or_editorial(title):
    found = F.areas_of(Job(source="Indeed", title=title, url="u"))
    assert "marketing" not in found and "editorial" not in found, found


@pytest.mark.parametrize("title", ["Rédacteur Documentation Technique F/H", "Rédacteur Manuel de conduite (H/F)",
                                   "Rédacteur Service Bulletin - Électrique Avionique", "REDACTOR/A TÈCNIC/A", "REDACTOR/A TÉCNICO/A"])
def test_french_and_spanish_technical_writers_count_as_technical_writing(title):
    found = F.areas_of(Job(source="Indeed", title=title, url="u"))
    assert "techwriting" in found and "editorial" not in found, found


@pytest.mark.parametrize("title", ["5 STAGES - ASSISTANT.E RÉDACTEUR.RICE EN CHEF", "Stagiair Promo editor",
                                   "Πρακτική Άσκηση – Social Media Editor", "WE ARE HIRING | 2 STAGIAIRES MARKETING DIGITAL"])
def test_more_internship_titles(title):
    assert rules.INTERNSHIP_TITLE.search(title)


@pytest.mark.parametrize("title", ["Rédacteur Web & Pop Culture (Bénévole)",
                                   "Αρχισυντακτης / Content Editor – Εθελοντική συνεργασία (Remote)"])
def test_more_volunteer_titles(title):
    assert F.volunteer_position(title)


@pytest.mark.parametrize("title", ["Técnico/a de Comunicación y Contenidos", "Communications Officer", "Junior Copywriter",
                                   "Lead Generation Specialist & Content Writer"])
def test_reviewed_marketing_titles_stay(title):
    assert "marketing" in F.areas_of(Job(source="Indeed", title=title, url="u"))


@pytest.mark.parametrize("title", ["Localization QA Lead", "Content Strategist Sr – UX Writer"])
def test_senior_language_service_titles_are_out(title):
    assert "language_services" not in F.areas_of(Job(source="Indeed", title=title, url="u"))


def test_stage_en_is_an_internship():
    assert rules.INTERNSHIP_TITLE.search("Gestion de patrimoine mondiale - Stage en Services linguistiques été 2027")


@pytest.mark.parametrize("title", ["Curriculum Manager - Cyber Security", "Curriculum Designer - Law (A Level)",
                                   "Instructional Designer – Data Science Bootcamp"])
def test_subject_specific_curriculum_roles_are_not_education(title):
    assert "education" not in F.areas_of(Job(source="Indeed", title=title, url="u"))


@pytest.mark.parametrize("title", ["Communications Student Assistant, College of Education", "Werkstudent Marketing (m/w/d)",
                                   "Werkstudium Content - Projektmanagement (all genders)", "Working Student Social Marketing 60%",
                                   "Studentische Hilfskraft Marketing", "Studentische:r Beschäftigte:r im Fachgebiet Englische Sprachwissenschaft", "Jobstudent Social Media & Content Creator"])
def test_student_jobs_are_recognised(title):
    assert rules.STUDENT_JOB.search(title)


@pytest.mark.parametrize("title", ["Forensic Speech Scientist", "Speaker Identification Analyst", "Forensic Phonetician",
                                   "Sprachanalytikerin (m/w/d) Herkunftsbestimmung", "Sachverständige/r Sprechervergleich",
                                   "Forensic Speaker Comparison Expert", "Authorship Analyst (Forensic)"])
def test_forensic_speech_and_text_roles_are_linguistics(title):
    """Recherche 18.12.2026 (LKA Berlin KTI 42, BKA Sprache und Audio, Aston, Marburg): so heißen forensische Stellen."""
    assert "linguistics" in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u", place="Berlin"))


@pytest.mark.parametrize("title", ["Audio Engineer (m/w/d)", "Speaker Coach", "IT-Forensiker (m/w/d)", "Sachverständige/r Urkundenuntersuchung"])
def test_other_forensic_or_speaker_roles_are_not_linguistics(title):
    assert "linguistics" not in F.areas_of(Job(source="Arbeitsagentur", title=title, url="u", place="Berlin"))


@pytest.mark.parametrize("title", ["Forensisch taalkundige", "Onderzoeker vergelijkend spraakonderzoek", "Medewerker sprekervergelijking",
                                   "Taalanalist (IND, herkomstonderzoek)", "Forensic speech and audio analyst"])
def test_dutch_forensic_language_roles_are_linguistics(title):
    """Für später (Master forensische Linguistik in Amsterdam): NFI und IND benennen die Stellen niederländisch."""
    assert "linguistics" in F.areas_of(Job(source="Indeed Netherlands", title=title, url="u", place="Den Haag", country="Niederlande"))


def test_goethe_examiners_are_found():
    """Algerien listet "Prüfende" ohne weiteres Wort (Goethe-Seiten 18.12.2026)."""
    j = Job(source="Goethe-Institut Algerien", title="Prüfende", url="https://www.goethe.de/ins/dz/de/ueb/kar/sld.html",
            country="Algerien", trusted=True, require_job_word=True, preset_area="daf")
    assert F.score(j) and "daf" in F.areas_of(j)


FORENSIC_YES = ["Sachverständige/Sachverständiger für Sprach- und Audioanalyse (m/w/d)", "Forensic Linguist", "Forensisch taalkundige",
                "Linguist/in Autorenerkennung", "Forensic Speech Scientist", "Speaker Comparison Analyst", "OSINT Analyst",
                "Arabic OSINT Analyst", "Threat Assessment Analyst", "Geopolitical Threat Intelligence Analyst", "Trust and Safety Analyst (German)", "Behavioural Analyst",
                "Kriminalanalyst (m/w/d)", "Criminaliteitsanalist", "Intelligence Analyst – Law Enforcement",
                "Language Analyst (LADO)", "Taalanalist IND", "Legal Linguist (German)", "Rechtslinguist (m/w/d)",
                "Lecturer in Forensic Linguistics", "PhD position Forensic Phonetics", "Sprechererkennung und Tonträgerauswertung"]
FORENSIC_NO = ["Threat Intelligence Analyst", "Cyber Threat Intelligence Analyst", "Senior Vulnerability Intelligence Analyst", "Senior Network Intelligence Analyst",
               "Principal DFIR & Threat Intelligence Analyst - SOC Shift Lead", "OSINT CUAS Analyst", "UAS Intelligence Analyst",
               "Embedded Junior GSOC Intelligence Analyst", "Threat Intelligence Analyst - Cyber Defense Center (CDC)", "FinCrime Analyst",
               "Language Analyst (German, AI data)", "Sprachanalytiker (m/w/d) Sprachdaten", "Business Intelligence Analyst", "Market Intelligence Analyst", "IT-Forensiker (m/w/d)", "Digital Forensics Engineer",
               "Forensic Accountant", "Forensische Psychiatrie Pflegekraft", "Competitive Intelligence Manager", "Audio Engineer",
               "Trust Accountant", "Safety Engineer", "Sachverständige/r Urkundenuntersuchung", "Forensic Toxicologist"]


@pytest.mark.parametrize("title", FORENSIC_YES)
def test_forensic_linguistics_area(title):
    """Eigener Bereich (18.12.2026): forensische Linguistik und Phonetik, dazu die Stellen, die Absolventen laut
    Aston, York, VU Amsterdam antreten: Polizei, Nachrichtendienst, Analyse (OSINT, Bedrohung), Trust & Safety, Asyl (LADO)."""
    assert "forensic" in F.areas_of(Job(source="Indeed Netherlands", title=title, url="u", place="Amsterdam", country="Niederlande"))


@pytest.mark.parametrize("title", FORENSIC_NO)
def test_not_forensic_linguistics(title):
    assert "forensic" not in F.areas_of(Job(source="Indeed Netherlands", title=title, url="u", place="Amsterdam", country="Niederlande"))


def test_unified_communications_is_it_not_marketing():
    """Werken voor Nederland, 18.12.2026: "Cisco unified communications specialist" ist eine IT-Stelle."""
    assert "marketing" not in F.areas_of(Job(source="x", title="Cisco unified communications specialist", url="u"))


def test_stuttgart_writer_titles_count_as_technical_writing():
    """Stellentitel aus dem Raum Stuttgart (StepStone, 19.12.2026): Thales sucht einen "Technical Publication Engineer"
    und nimmt auch Kommunikationswissenschaft, BITZER einen "Technical Content Editor"."""
    for t in ["Technical Publication Engineer (m/w/d)", "Technical Content Editor - Products & Applications (m/w/d)"]:
        assert "techwriting" in F.areas_of(Job(source="StepStone", title=t, url="u"))


# Durchsicht der Karriereseiten von Kursträgern, Hochschulen und Verlagen (27.12.2026)
@pytest.mark.parametrize("title,want", [
    ("IT-Systemadministrator Netzwerk & Kommunikation (m/w/d) | Peiting-Herzogsägmühle", set()),
    ("Ergotherapeut (m/w/d) - Beratungsstelle für Unterstützte Kommunikation", set()),
    ("Un analyste fonctionnel SAP (m/f) Service Technologies de l’information et de la communication (TIC)", set()),
    ("KI-Trainer/in | KI-Berater/in | Dozent/in (m/w/d) auf Honorarbasis für Sachsen-Anhalt", set()),
    ("Lehrassistenz (m/w/d) für Pflegeberufe", set()),
    ("Auszubildende*r zum*zur Sozialassistent*in mit Sprachkurs - 38,5 Wochenstunden", set()),
    ("32/0070A Museumshelfer*in (w/m/d)", set()),
    ("Mitarbeiter (m/w/d) Besucherdienst in TZ 14 %, Museum Biberach", set()),
    ("Deutschlehrkraft (m/w/d) für Berufssprachkurse für Auszubildende", {"daf"}),
    ("KI-Trainer (m/w/d) Deutsch, Texte bewerten", {"annotation"}),
    ("Volontariat im Bereich Erinnerungskultur und Geschichte im Stadtraum (w/m/d)", {"humanities"}),
])
def test_titles_from_career_pages(title, want):
    areas = ("daf", "linguistics", "humanities", "marketing", "editorial", "education", "language_services", "annotation")
    s = Job(source="VHS X", title=title, url="u")
    assert set(s.areas if F.score(s, areas=areas) else []) == want


def test_english_name_of_another_language_is_not_daf():
    # Nachhilfeportal: Neben "English teacher jobs" steht "German teacher jobs"
    assert not F.score(Job(source="x", title="English teacher jobs", url="u", context="French teacher jobs, German teacher jobs"))
    assert F.score(Job(source="x", title="German teacher jobs", url="u"))


@pytest.mark.parametrize("title, employer, want", [
    # An Hochschulen ist "Kommunikation" oft das Fach und "Lektor" eine Lehrkraft
    ("Wissenschaftliche*r Mitarbeiter*in im Bereich Lieferketten, Kommunikation und Risikomanagement", "TH Köln", set()),
    ("Research Associate (m/f/x) Communication Architectures for Networked Robotics", "TU Dresden", set()),
    ("Studentische*r Beschäftigte*r (m/w/d) am Fachgebiet „Beratung, Kommunikation und Intervention in der Sozialen Arbeit“", "BTU Cottbus", set()),
    ("JUNIORPROFESSUR (W1) Allgemeine Betriebswirtschaftslehre, insbesondere Marketing und Innovation", "BTU Cottbus", set()),
    ("Studentische Hilfskraft im Marketing", "Universität Münster", {"marketing"}),
    ("Wissenschaftliche Hilfskraft (w/m/d) für Wissenschaftskommunikation und Social Media", "RWTH Aachen", {"marketing", "humanities"}),
    ("Lektor*in Ost-/Südostasien", "Leuphana Universität Lüneburg", {"humanities"}),
    ("Lektorin bzw. Lektor (m/w/d) Politikwissenschaftliche Verfassungs- und Rechtstheorie", "TU Dresden", {"humanities"}),
    ("Lektor*in (m/w/d) im Universitätsverlag", "Universität Göttingen", {"humanities", "editorial"}),
    ("Lektor (m/w/d) Kinderbuch", "Beltz", {"humanities", "editorial"}),
])
def test_research_topics_and_university_lecturers_are_no_media_jobs(title, employer, want):
    s = Job(source=employer, employer=employer, title=title, url="u", require_job_word=True)
    assert set(s.areas if F.score(s, areas=("humanities", "marketing", "editorial")) else []) == want


@pytest.mark.parametrize("title", [
    # zwei Sprachen in einer Stelle (28.12.2026: "German And French Language Teacher" fehlte unter DaF/DaZ)
    "German And French Language Teacher", "German/French Teacher", "French/German Language Instructor", "Teacher, German", "English or German Teacher",
    "Docent Frans/Duits", "Docent Engels en Duits", "Leraar Engels / Duits", "Professeur d'anglais et d'allemand", "Professeur anglais/allemand H/F",
    "Formateur anglais et allemand", "Enseignant(e) de langues (anglais, allemand)", "Insegnante di inglese e tedesco", "Docente di inglese/tedesco",
    # Schreibweisen der Landessprachen
    "Enseignant(e) d’allemand – 70 % à 100 % (août 2027)", "Enseignant·e d'allemand", "Professeur allemand H/F", "Formateur Allemand (H/F)", "Formateur(trice) d'allemand",
    "Intervenant(e) en allemand", "Chargé(e) de cours d'allemand", "Professeur FLE et allemand", "Prof d'allemand (H/F)",
    "Taaltrainer Duits", "Freelance trainer Duits", "Taaldocent Duits", "Docente di lingua tedesca", "Insegnante lingua tedesca", "Docente madrelingua tedesco",
    "Formatore/trice di lingua tedesca", "Lettore di lingua tedesca", "Formador de alemão", "Formador/a de língua alemã", "Professor/a de Alemão",
    "Lektor j. niemieckiego", "Nauczyciel j. niemieckiego", "Lektor/ka języka niemieckiego", "Native speaker niemiecki - lektor", "Korepetytor języka niemieckiego",
    "Lektor nemčiny", "Lektor/ka němčiny", "Učiteľ nemeckého jazyka", "Német nyelvtanár", "Némettanár", "Német nyelvoktató", "Profesor de limba germană", "Lector limba germana",
    "Učitelj nemščine", "Učitelj njemačkog jezika", "Profesor nemačkog jezika", "Учител по немски език", "Преподаватель немецкого языка", "Викладач німецької мови",
    "Καθηγητής Γερμανικών",
])
def test_german_teaching_in_other_languages(title):
    assert "daf" in F.areas_of(Job(source="Indeed", title=title, url="u"))


@pytest.mark.parametrize("title", [
    "Middle School Bilingual Science Teacher (40-60%) (English/German)",
    "German Speaking French Teacher", "French Teacher", "Teacher, French", "English Teacher in German School", "German/English Customer Service Agent",
    "Formateur commercial bilingue allemand (H/F)", "Formateur technique - Allemand courant H/F", "Technicien de maintenance électrique et mécanique - Allemand H/F",
    "Téléconseiller Allemand H/F", "Animateur Mini Club - Germanophone (H/F)", "Assistant commercial anglais/allemand H/F", "Formateur SAP anglais, allemand apprécié",
    "Docent Economie, Duitstalig", "Trainer Duitstalige klantenservice", "Docent Engels", "Insegnante di inglese", "Impiegato commerciale tedesco", "Formatore commerciale con tedesco",
    "Specjalista ds. sprzedaży z językiem niemieckim", "Trener sprzedaży z j. niemieckim", "Obchodní zástupce němčina", "Német nyelvű ügyfélszolgálatos", "Trainer vanzari limba germana",
    "Formador comercial com alemão", "Менеджер со знанием немецкого языка", "Lektor języka angielskiego",
])
def test_jobs_with_german_as_a_skill_are_no_teaching(title):
    assert "daf" not in F.areas_of(Job(source="Indeed", title=title, url="u"))


@pytest.mark.parametrize("title, areas", [
    # In Polen, Tschechien und der Slowakei unterrichtet ein "lektor" Sprachen (EURES, 28.12.2026)
    ("lektor anglického jazyka (m+ž)", set()), ("Lektor AJ metodou Helen Doron English", set()), ("lektor/ka cizích jazyků", set()), ("LEKTOR (m/ž)", set()),
    ("Lektor języka angielskiego (K/M)", set()), ("Lektor języka niemieckiego (K/M)", {"daf"}), ("LEKTOR/-KA NĚMČINY", {"daf"}),
    ("Lektor (m/w/d)", {"editorial", "humanities"}), ("Lektor:in Kinderbuch", {"editorial", "humanities"}), ("Lektorat Sachbuch", {"editorial", "humanities"}),
])
def test_lektor_teaches_languages_in_the_east(title, areas):
    assert set(F.areas_of(Job(source="EURES", title=title, url="u"))) & {"daf", "editorial", "humanities"} == areas


@pytest.mark.parametrize("title, context", [
    # Durchsicht der abgelehnten Titel am 28.12.2026
    ("German (Foreign Language) Teacher am John Paul College in Kalgoorlie-Boulder, Western Australia", ""),
    ("Temporary German Language Acquisition Teacher – January 2027", ""),  # an IB-Schulen heißt so Deutsch als Fremdsprache
    ("Klassenlehrperson Deutsch Intensiv, Bildungszentrum Glarus, 2. Klasse bis 3. Oberstufe, 80 - 100 %, per August 2027", ""),
    ("Pädagogische Mitarbeitende (m/w/d) für das Sprachförderprogramm MITsprache an Bremer Grundschulen", "Sozialarbeiter/in · Lehrer/in - Deutsch als Fremdsprache"),
    ("Dozent:innen und Ehrenamtliche für Sprachförderung (m/w/d) auf Honorarbasis thüringenweit", ""),
])
def test_language_support_and_intensive_german(title, context):
    s = Job(source="Arbeitsagentur", title=title, url="u", context=context)
    assert F.score(s, [], F.AREAS) and "daf" in s.areas


@pytest.mark.parametrize("title", ["Ehrenamtliche Deutschlehrer/-innen für ukrainische Geflüchtete gesucht", "Ehrenamtliche für Sprachförderung", "Erzieher/in an Grundschulen", "Ehrenamtliche und Freiwillige für Deutschkurse"])
def test_volunteers_stay_out(title):
    s = Job(source="Arbeitsagentur", title=title, url="u")
    assert not F.score(s, [], F.AREAS) or "daf" not in s.areas


@pytest.mark.parametrize("source, title, kept", [
    # An der Universität unterrichtet ein Lektor seine Sprache, im Verlag betreut er Bücher (Uni Regensburg, 28.12.2026)
    ("Universität Regensburg", "Lektor / Lektorin (m/w/d) für Fachsprache Recht Spanisch", False),
    ("Universität Regensburg", "Lektor/ Lektorin (m/w/d) für Fachsprache Recht Englisch", False),
    ("Universität Regensburg", "Lektor / Lektorin (m/w/d) für Deutsch als Fremdsprache", True),
    ("Hochschule Bremen", "Lektorat Türkisch", False),
    ("Klett Gruppe, Stellenangebote", "Lektor (m/w/d) Englisch Schulbuch", True),
])
def test_lectors_of_other_languages_at_universities(source, title, kept):
    s = Job(source=source, title=title, url="u")
    assert bool(F.score(s, [], F.AREAS)) is kept


def test_a_school_in_germany_does_not_teach_german():
    """Tes, 30.12.2026: "in Germany" im Titel, verlangt wird Englisch als Muttersprache."""
    teacher = Job(source="Tes", title="Teaching Assistant / Educator for Secondary School in Germany", url="u")
    assert not F.score(teacher) or "daf" not in teacher.areas
    for title in ("Teaching Assistant – German (Secondary School) | Germany", "Modern Languages Teacher: French, Italian, German"):
        assert F.score(Job(source="Tes", title=title, url="u"))
