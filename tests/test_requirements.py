"""Schlagworte aus dem Anzeigentext: Voraussetzungen, Sprachen, Gehalt, Fristen, Hürden."""
from helpers import *  # noqa: F401,F403


def test_hints_and_points():
    entry = Job(source="x", title="Trainee DaF in Kenia", url="u", country="Kenia")
    experienced = Job(source="x", title="Lehrkraft DaF", url="u", context="mehrjährige Unterrichtserfahrung")
    assert F.score(entry) and F.score(experienced)
    assert "Ausland" in entry.hints and "Einstieg möglich" in entry.hints
    assert "Erfahrung verlangt" in experienced.hints
    assert entry.score_points > experienced.score_points


def test_requirements_queretaro():
    text = read_fixture("goethe_mexico_que.html")
    a = req.requirements(details.page_text(Job(source="Test", title="t", url="u"), text))
    assert "erste Erfahrung" in a or "keine Erfahrung nötig" in a


def test_languages_queretaro_spanish_of_advantage():
    sentence = "Spanischkenntnisse sind nicht zwingend erforderlich, jedoch von Vorteil."
    assert req.languages(sentence) == ["Spanisch (von Vorteil)"]


@pytest.mark.parametrize("text, expected", [
    ("Sehr gute Englischkenntnisse (mind. B2) setzen wir voraus.", ["Englisch (B2, Pflicht)"]),
    ("Französischkenntnisse sind nicht erforderlich.", ["Französisch (nicht nötig)"]),
    ("Fluent English and conversational Mandarin are required.", ["Englisch (Pflicht)", "Chinesisch (Pflicht)"]),
    ("Knowledge of the local language is an advantage.", ["Landessprache (von Vorteil)"]),
    ("Lehrkraft für besondere Aufgaben Englische Linguistik", []),
    ("Unterricht für Kinder mit türkischer Herkunft", []),
])
def test_languages(text, expected):
    assert req.languages(text) == expected


@pytest.mark.parametrize("text, contained", [
    ("Abgeschlossenes Hochschulstudium DaF und mindestens 2 Jahre Unterrichtserfahrung", ["Hochschulabschluss", "2 Jahre Erfahrung"]),
    ("Master in German Studies, PhD required, right to work in the UK", ["Master/Staatsexamen", "Promotion", "Arbeitserlaubnis nötig"]),
    ("Zulassung zur Lehrtätigkeit in Integrationskursen gemäß § 15 IntV", ["BAMF-Zulassung"]),
    ("Grünes Diplom oder vergleichbare Qualifikation, mehrjährige Erfahrung", ["Grünes Diplom", "mehrjährige Erfahrung"]),
    ("Berufserfahrung müssen Sie nicht unbedingt mitbringen.", ["keine Erfahrung nötig"]),
    ("Zertifikat Deutsch als Fremdsprache erforderlich", ["DaF/DaZ-Qualifikation"]),
])
def test_requirements(text, contained):
    a = req.requirements(text)
    for e in contained:
        assert e in a, (e, a)


@pytest.mark.parametrize("text, label, expected", [
    ("Provide native-level Nepali language vetting for an AI project.", "Deutsch muttersprachlich/C2", False),
    ("Muttersprachliche Kenntnisse in Ukrainisch sowie gute Kenntnisse der deutschen Sprache.", "Deutsch muttersprachlich/C2", False),
    ("We are hiring native speakers of Polish.", "Deutsch muttersprachlich/C2", False),
    ("Muttersprache Deutsch bzw. C1-Niveau für Nicht-Muttersprachler.", "Deutsch muttersprachlich/C2", True),
    ("Deutschkenntnisse auf muttersprachlichem Niveau.", "Deutsch muttersprachlich/C2", True),
    ("Native German speaker or C2.", "Deutsch muttersprachlich/C2", True),
    ("Lehrkraft Deutsch. Berufe: Lehrkraft, Studierende für Lehramt.", "Lehramt/Lehrbefähigung", False),
    ("Abgeschlossenes Lehramtsstudium oder DaF-Studium.", "Lehramt/Lehrbefähigung", False),
    ("Sie haben das 2. Staatsexamen und die Lehrbefähigung für Deutsch.", "Lehramt/Lehrbefähigung", True),
    ("Rechtsreferendariat bei der Handelskammer.", "Lehramt/Lehrbefähigung", False),
    ("Hochschulabschluss (Bachelor- oder Masterabschluss).", "Master/Staatsexamen", False),
    ("Für Studierende im Masterstudium.", "Master/Staatsexamen", False),
    ("Scrum Master für Master Data gesucht.", "Master/Staatsexamen", False),
    ("Ausbildung DaF oder Grünes Diplom.", "Master/Staatsexamen", False),
    ("Abgeschlossenes Hochschulstudium (Master, Magister, Diplom).", "Master/Staatsexamen", True),
    ("Eine abgeschlossene Promotion ist von Vorteil.", "Promotion", False),
    ("We supervise PhD students in linguistics.", "Promotion", False),
    ("A completed PhD in linguistics is required.", "Promotion", True),
    ("Bereitschaft, das Goethe-Prüferzertifikat zu erwerben.", "Prüferlizenz", False),
    ("Das BAMF fördert diesen Kurs.", "BAMF-Zulassung", False),
    ("Lehrkraft mit BAMF-Zulassung gesucht.", "BAMF-Zulassung", True),
])
def test_requirement_keywords_fit_their_context(text, label, expected):
    assert (label in req.requirements(text)) is expected, req.findings(text)


def test_native_language_other_than_german_is_required_language():
    assert "Nepalesisch (Muttersprache, Pflicht)" in req.languages("Provide native-level Nepali language vetting.")
    assert "Polnisch (Muttersprache, Pflicht)" in req.languages("You are a native speaker of Polish.")
    listed = req.languages("We are hiring native speakers of English, Spanish, Portuguese, Japanese and Arabic.")
    assert not any("Pflicht" in x for x in listed)


@pytest.mark.parametrize("title, text, expected", [
    ("Wissenschaftliche Mitarbeiterin Linguistik", "Die Möglichkeit zur Promotion ist gegeben.", "Promotionsstelle"),
    ("PhD Studentships 2027", "", "Promotionsstelle"),
    ("Postdoc in English Linguistics", "", "Postdoc/Promotion verlangt"),
    ("Wissenschaftliche Mitarbeiterin", "abgeschlossene Promotion im Bereich Sprachwissenschaft", "Postdoc/Promotion verlangt"),
    ("Lecturer in Linguistics", "", "Postdoc/Promotion verlangt"),
    ("Studentische Hilfskraft Sprachwissenschaft", "", "Praktikum/Studierende"),
    ("DaF Praktikum in Kenia", "", "Praktikum/Studierende"),
    ("Lehrkraft DaF", "abgeschlossenes Masterstudium DaF", "Master"),
    ("Wissenschaftliche Mitarbeiterin Phonetik", "", "Master"),
    ("Lehrkraft DaF", "abgeschlossenes Hochschulstudium", "Bachelor"),
    ("Honorarlehrkraft DaF", "", ""),
])
def test_level(title, text, expected):
    found = req.requirements(f"{title} {text}")
    assert req.level(title, text, found) == expected


def test_level_filter_in_config():
    net = LingNet()
    cfg = {"areas": ["linguistics"], "levels": ["Promotionsstelle"], "ad_texts": {"enabled": True}, "max_age_days": 0,
           "sources": {"arbeitsagentur": {"enabled": False}, "pages": {"enabled": False}}}
    postings, _ = cli.run(cfg, set(), {}, net)
    assert postings and all(s.level == "Promotionsstelle" for s in postings)


@pytest.mark.parametrize("text, expected", [
    ("Vergütung nach TV-L E13, befristet", "TV-L E13"),
    ("Die Eingruppierung erfolgt nach Entgeltgruppe 13 des Tarifvertrages des Landes Hessen (TV-L).", "TV-L E13"),
    ("Gehalt nach TVöD-Bund EG 9b", "TVöD-Bund E9b"),
    ("Honorar: 24,00 € – 26,00 €/Std.", "24,00 € – 26,00 €/Std"),
    ("Salary: £51,221 to £67,448 per annum", "£51,221 to £67,448 per annum"),
    ("Wir zahlen 30 € pro UE", "30 € pro UE"),
    ("Rücklage von 2.000 Euro nötig. Vergütung 1.850 € monatlich", "1.850 € monatlich"),
    ("Bewerbung bis 2027, Beginn 2026", ""),
])
def test_salary_from_text(text, expected):
    assert req.salary(text) == expected


def test_salary_ba_structured():
    assert ba.salary({"gehaltsspanneVon": 24, "gehaltsspanneBis": 26, "verguetungsangabe": "STUNDENLOHN"}) == "24,00–26,00 €/Std"
    assert ba.salary({"gehaltsspanneVon": 45000, "verguetungsangabe": "JAHRESGEHALT"}) == "45.000 €/Jahr"
    assert ba.salary({}) == ""


@pytest.mark.parametrize("text, expected", [
    ("Das Programm richtet sich an junge Menschen im Alter von 18 bis 26 Jahren.", (18, 26)),
    ("Bewerben können sich Personen zwischen 18 und 30 Jahren.", (18, 30)),
    ("Applicants must be aged 18-35 at the time of application.", (18, 35)),
    ("Sie dürfen bei Antragstellung das 31. Lebensjahr noch nicht vollendet haben.", (None, 30)),
    ("Der Antrag muss vor dem 31. Geburtstag gestellt werden.", (None, 30)),
    ("Altersgrenze: höchstens 29 Jahre bei Beginn der Tätigkeit.", (None, 29)),
    ("Applicants must be under 31 years of age.", (None, 30)),
    ("Sie müssen volljährig sein.", (18, None)),
    ("Sie unterrichten Kinder im Alter von 6 bis 10 Jahren.", (None, None)),
    ("Sie haben 2 bis 3 Jahre Berufserfahrung.", (None, None)),
    ("Unsere Schüler sind zwischen 12 und 18 Jahre alt.", (None, None)),
    ("", (None, None)),
])
def test_age(text, expected):
    assert req.age_limit(text) == expected


def test_age_text():
    assert req.age_text(18, 26) == "18–26 Jahre" and req.age_text(None, 30) == "bis 30 Jahre"
    assert req.age_text(18, None) == "ab 18 Jahre" and req.age_text(None, None) == ""


def test_whv_max_age():
    k = Job(source="Indeed Canada", title="German teacher", url="a", place="Toronto, ON", country="Canada")
    j = Job(source="Indeed Japan", title="German teacher", url="b", place="Tokyo", country="Japan")
    u = Job(source="Indeed UK", title="German teacher", url="c", place="London", country="UK")
    for s in (k, j, u):
        F.score(s)
    assert (k.whv_max, j.whv_max, u.whv_max) == (35, 30, None)


def test_age_is_not_filtered():
    s = Job(source="x", title="Freiwilligendienst Deutschunterricht", url="u",
               context="Für Deutsch als Fremdsprache an Schulen. Für junge Menschen im Alter von 18 bis 25 Jahren.")
    assert F.score(s)
    details.enrich([s], type("N", (), {"blocked": set(), "get": lambda *a, **k: (_ for _ in ()).throw(OSError())})(), {})
    assert (s.age_min, s.age_max) == (18, 25)


@pytest.mark.parametrize("raw, expected", [
    ("51,221", 51221), ("24,00", 24.0), ("1.850", 1850), ("45.000", 45000), ("2.500,50", 2500.5),
    ("1,234.56", 1234.56), ("30", 30), ("0,5", 0.5),
])
def test_number(raw, expected):
    assert req.parse_number(raw) == expected


@pytest.mark.parametrize("salary, country, expected", [
    ("£51,221 to £67,448 per annum", "", {"w": "GBP", "von": 51221, "bis": 67448, "e": "jahr"}),
    ("24,00 € – 26,00 €/Std", "", {"w": "EUR", "von": 24.0, "bis": 26.0, "e": "std"}),
    ("1.850 € monatlich", "", {"w": "EUR", "von": 1850, "bis": None, "e": "monat"}),
    ("30 € pro UE", "", {"w": "EUR", "von": 30, "bis": None, "e": "ue"}),
    ("$45 per hour", "Australia Sydney", {"w": "AUD", "von": 45, "bis": None, "e": "std"}),
    ("$60,000–$65,000", "USA", {"w": "USD", "von": 60000, "bis": 65000, "e": ""}),
    ("20,00–25,00 GBP/Std", "", {"w": "GBP", "von": 20.0, "bis": 25.0, "e": "std"}),
    ("45.000 €/Jahr", "", {"w": "EUR", "von": 45000, "bis": None, "e": "jahr"}),
    ("TV-L E13", "", None),
    ("", "", None),
])
def test_salary_numbers(salary, country, expected):
    assert req.salary_numbers(salary, country) == expected


@pytest.mark.parametrize("title, context, expected", [
    ("Trainee Unternehmenskommunikation", "Abgeschlossenes Hochschulstudium, gern Geisteswissenschaften", True),
    ("Quereinsteiger (m/w/d) Lehrkraft an Grundschulen", "", True),
    ("Referent*in Bildungsprojekte", "Abgeschlossenes Hochschulstudium beliebiger Fachrichtung", True),
    ("Projektassistenz", "Hochschulabschluss (Bachelor) oder vergleichbare Qualifikation", True),
    ("Referent Recht", "Abgeschlossenes Hochschulstudium der Rechtswissenschaften", False),
    ("Quereinsteiger Busfahrer (m/w/d)", "Führerschein Klasse D", False),
    ("Junior Consultant", "Bachelor of Arts oder vergleichbar", True),
])
def test_degree(title, context, expected):
    s = Job(source="Arbeitsagentur", title=title, url="u", context=context)
    assert F.score(s, areas=("degree",)) == expected


def test_hint_career_change():
    s = Job(source="x", title="Quereinsteiger (m/w/d) Lehrkraft an Grundschulen", url="u")
    F.score(s, areas=("degree",))
    assert "Quereinstieg" in s.hints


def test_deadline_from_text_and_date_field():
    from hss_job_finder import requirements as R
    assert R.deadline("Bewerbungsschluss: 15.01.2027.") == "2027-01-15"
    assert R.deadline("Bitte bewerben Sie sich bis zum 31. Januar 2027 per E-Mail") == "2027-01-31"
    assert R.deadline("Closing date: 5th February 2027") == "2027-02-05"
    assert R.deadline("Applications close on January 9, 2027") == "2027-01-09"
    assert R.deadline("Beginn 01.02.2027") == ""
    assert R.deadline_from_date_text("Frist 2027-01-06") == "2027-01-06"
    assert R.deadline_from_date_text("Frist 09 Jan") == ""  # ohne Jahr nicht sicher


def test_company_years_are_not_experience():
    from hss_job_finder import requirements as R
    assert R.experience("Als Unternehmen mit über 20 Jahren Erfahrung im Engineering suchen wir") == ""
    assert R.experience("mindestens 3 Jahre Berufserfahrung") == "3 Jahre Erfahrung"


def test_weekly_hours():
    from hss_job_finder import requirements as R
    assert R.weekly_hours("Teilzeit mit 39,4h/ Woche") == 39.4
    assert R.weekly_hours("30-35 hours per week") == 35
    assert R.weekly_hours("18 Std Unterricht") is None


def test_highlights():
    from hss_job_finder import highlights
    rates = {"rates": {"EUR": 1.0, "MXN": 20.0}}
    def job(title, **kw):
        j = Job(source=kw.pop("source", "Indeed"), title=title, url=title, **kw); j.hints = kw.get("hints", []); return j
    good = job("DAAD-Lektorat Deutsch", source="DAAD", country="Japan", salary="3.000 €/Monat")
    entry = job("Lehrkraft DaF", country="Österreich", salary="3.200 €/Monat"); entry.hints = ["Einstieg möglich"]
    low = job("Profesor de alemán", country="Mexico", salary="8.000 MXN/Monat")
    phd = job("Postdoc DaF", source="DAAD", country="Japan", salary="4.000 €/Monat"); phd.requirements = ["Promotion"]
    spanish = job("DaF Lehrkraft", source="DAAD", country="Spanien", salary="3.000 €/Monat"); spanish.languages = ["Spanisch (C1, Pflicht)"]
    others = [job(f"x{i}", salary="1.000 €/Monat") for i in range(4)]
    highlights.mark([good, entry, low, phd, spanish, *others], rates, {"languages": ["Englisch"]})
    assert good.highlight and entry.highlight
    assert not low.highlight and not phd.highlight and not spanish.highlight
    assert highlights.pay_eur(low, rates) == (400, "m")


def test_humanities_only_kept_only_with_general_degree():
    def job(q, areas=("humanities",)):
        s = Job(source="KULTweet", title="Volontariat Museum", url=f"https://x.de/{q}{len(areas)}")
        s.areas, s.hum_q = list(areas), q
        return s
    kept = rules.after_reading([job("general"), job("fits"), job(""), job(None),
                              job("", ("daf", "humanities")), job(None, ("german_studies", "humanities"))], set())
    assert [(s.hum_q, tuple(s.areas)) for s in kept] == [
        ("general", ("humanities",)), ("fits", ("humanities",)),
        ("", ("daf", "humanities")), (None, ("german_studies", "humanities"))]


def test_hurdles():
    from hss_job_finder import highlights
    cfg = {"languages": ["Englisch", "Französisch"], "exclude_requirements": ["Promotion", "Master/Staatsexamen", "Lehramt/Lehrbefähigung"]}
    def job(title, requirements=(), languages=(), level=""):
        s = Job(source="X", title=title, url="https://x.de/" + title)
        s.requirements, s.languages, s.level = list(requirements), list(languages), level
        return s
    assert highlights.hurdles(job("Lehrkraft für Deutsch als Fremdsprache (m/w/d)"), cfg) == []
    assert highlights.hurdles(job("Lehrkraft DaF - Grundschule"), cfg) == []
    assert highlights.hurdles(job("Lehrkraft (m/w/d) Deutsch Sekundarstufe I und II"), cfg) == ["Lehramt/Lehrbefähigung"]
    assert highlights.hurdles(job("ADLK (Chemie mit Beifach Deutsch)"), cfg) == ["Lehramt/Lehrbefähigung"]
    assert highlights.hurdles(job("Assistant Professor of German"), cfg) == ["Promotion"]
    assert highlights.hurdles(job("Docent Duits", languages=["Niederländisch Pflicht", "Englisch Pflicht"]), cfg) == ["Niederländisch Pflicht"]
    assert highlights.hurdles(job("DaF-Dozent", requirements=["5 Jahre Erfahrung", "Hochschulabschluss"]), cfg) == ["5 Jahre Erfahrung"]


def test_promotion_requirement_ignores_english_promotion():
    assert "Promotion" in req.requirements("Voraussetzung ist eine abgeschlossene Promotion in Germanistik")
    assert "Promotion" in req.requirements("Applicants must hold a PhD in Linguistics")
    assert "Promotion" not in req.requirements("We offer great opportunities for promotion and a friendly team")
    assert "Promotion" not in req.requirements("Sales promotion and marketing. Promotion of events.")


def test_latest_date():
    from datetime import date
    assert req.latest_date("LOT Winter School 2027") == date(2027, 8, 31)
    assert req.latest_date("Beginn 06.01.2027, Bewerbung bis 15.12.2026") == date(2027, 1, 6)
    assert req.latest_date("Start: August 2027") == date(2027, 8, 31)
    assert req.latest_date("German Teacher 2027-2028") == date(2028, 8, 31)
    assert req.latest_date("Lehrkraft DaF (m/w/d)") is None


def test_work_permit_and_master_hurdles():
    from hss_job_finder import highlights
    cfg = {"languages": ["Englisch"], "exclude_requirements": ["Promotion", "Master/Staatsexamen", "Lehramt/Lehrbefähigung"]}
    def job(country, requirements, level=""):
        s = Job(source="X", title="Lehrkraft für Deutsch als Fremdsprache", url="https://x.de/" + country + level, country=country)
        s.requirements, s.level = list(requirements), level
        return s
    assert highlights.hurdles(job("Australien", ["Arbeitserlaubnis vor Ort nötig"]), cfg) == ["Arbeitserlaubnis vor Ort nötig"]
    assert highlights.hurdles(job("USA", ["Arbeitserlaubnis nötig"]), cfg) == ["Arbeitserlaubnis nötig"]
    assert highlights.hurdles(job("Österreich", ["Arbeitserlaubnis nötig"]), cfg) == []
    assert highlights.hurdles(job("Spanien", ["EU-Bürger zugelassen"]), cfg) == []
    assert highlights.hurdles(job("Deutschland", ["Hochschulabschluss"], "Bachelor"), cfg) == []
    assert highlights.hurdles(job("Deutschland", [], "Master"), cfg) == ["Master/Staatsexamen"]
    assert '"Voraussetzungen"' not in report.PAGE and "reqHtml(d)" in report.PAGE


def test_school_jobs_abroad_need_teaching_licence():
    from hss_job_finder import highlights
    cfg = {"languages": ["Englisch"], "exclude_requirements": ["Lehramt/Lehrbefähigung"]}
    a = Job(source="Indeed USA", title="German Teacher - 2027-2028 School Year", url="https://x.de/a", country="USA")
    c = Job(source="Indeed UK", title="German Language Teacher (DaF)", url="https://x.de/c", country="Großbritannien")
    assert highlights.hurdles(a, cfg) == ["Lehramt/Lehrbefähigung"]
    assert highlights.hurdles(c, cfg) == []


def test_entry_hint_keywords():
    pat = dict(F.HINTS)["Einstieg möglich"] if hasattr(F, "HINTS") else None
    for text in ["Pflegefachassistenz (m/w/d)", "Kaufmännische Assistenz", "Unterrichtshospitation und Fachkonferenzen",
                 "Berufseinstiegsbegleiter/in", "Betreuung von Auszubildenden im Grünen Diplom", "praktische Erfahrung"]:
        assert not pat.search(text), text
    for text in ["Du bist Berufseinsteiger:in", "Quereinsteiger willkommen", "No teaching experience needed", "Nachwuchslehrkräfteprogramm 2026"]:
        assert pat.search(text), text


def test_keyword_evidence_is_kept(tmp_path):
    found = req.findings("Wir erwarten ein abgeschlossenes Hochschulstudium (Master) und Muttersprache Deutsch.")
    assert "Master" in found["Master/Staatsexamen"] and "Muttersprache Deutsch" in found["Deutsch muttersprachlich/C2"]


def test_language_level_belongs_to_the_language_next_to_it():
    assert req.languages("Deutschkenntnisse (mind. A1-Niveau) Gute Koreanisch-Kenntnisse erforderlich") == ["Koreanisch (Pflicht)"]
    assert req.languages("Sehr gute Englischkenntnisse (C1) erforderlich.") == ["Englisch (C1, Pflicht)"]


def test_work_forms():
    assert req.work_forms("Wir bieten Gleitzeit und die Möglichkeit zum mobilen Arbeiten.") == ["Homeoffice", "Gleitzeit"]
    assert req.work_forms("Flexible Arbeitszeiten, Unterricht in Präsenz.") == ["Gleitzeit"]
    assert req.work_forms("Homeoffice ist leider nicht möglich.") == []
    assert req.work_forms("Unterricht vor Ort in Stuttgart.") == []


def test_contract_terms():
    assert req.work_forms("Die Stelle ist zunächst auf zwei Jahre befristet, Vergütung nach TV-L E13.") == ["befristet", "Anstellung"]
    assert req.work_forms("Unbefristete Festanstellung in Teilzeit.") == ["unbefristet", "Anstellung"]
    assert req.work_forms("Lehrkraft auf Honorarbasis (freiberuflich).") == ["Honorar"]
    assert req.work_forms("Deutschkurs für Anfänger.") == []


@pytest.mark.parametrize("text, fee", [
    # "selbstständig arbeiten" beschreibt die Arbeitsweise einer Anstellung, keine Honorarstelle
    ("Sie arbeiten selbstständig und im Team. Vergütung nach TV-L E9b.", False),
    ("Eine abwechslungsreiche und selbständige Tätigkeit in einem engagierten Team.", False),
    ("Wir erwarten Selbstständigkeit, Organisationstalent und Teamfähigkeit.", False),
    ("Wir suchen Sie als Selbstständige (m/w/d) für unsere Integrationskurse.", True),
    ("Unterricht auf selbstständiger Basis, 30 € pro Unterrichtseinheit.", True),
    ("Wir suchen selbständige Lehrkräfte für Deutsch als Fremdsprache.", True),
    ("Lehrauftrag im Sommersemester 2027.", True),
])
def test_independent_work_style_is_not_freelance(text, fee):
    assert ("Honorar" in req.work_forms(text)) == fee, text


@pytest.mark.parametrize("text, temp", [
    ("Die Stelle ist ab sofort im Rahmen der Arbeitnehmerüberlassung mit der Option auf Übernahme zu besetzen.", True),
    ("Einsatz in Zeitarbeit bei unserem Kunden in Stuttgart", True),
    ("Keine Zeitarbeit: Sie werden direkt beim Verlag angestellt.", False),
    ("Wir sind ein Fachverlag in Stuttgart.", False),
])
def test_temporary_agency_work(text, temp):
    assert ("Zeitarbeit" in req.work_forms(text)) == temp


def test_contract_from_source_beats_text():
    # Die Arbeitsagentur nennt "unbefristet", im Anzeigentext steht "befristet": das Feld der Quelle gilt
    s = Job(source="Arbeitsagentur", title="Redakteur (m/w/d)", url="u", work=["unbefristet", "Homeoffice"])
    facts.from_text(s, "Die Stelle ist zunächst befristet. Wir bieten Gleitzeit.", True)
    assert sorted(s.work) == ["Gleitzeit", "Homeoffice", "unbefristet"]


def test_contract_from_text_without_source():
    s = Job(source="KULTweet", title="Redakteur (m/w/d)", url="u")
    facts.from_text(s, "Die Stelle ist zunächst befristet. Wir bieten Gleitzeit.", True)
    assert sorted(s.work) == ["Gleitzeit", "befristet"]


def test_remembered_work_keeps_source_facts():
    s = Job(source="Arbeitsagentur", title="Redakteur (m/w/d)", url="u", work=["Homeoffice"])
    facts.from_cache(s, {"read": True, "wk": ["befristet"]})
    assert sorted(s.work) == ["Homeoffice", "befristet"]


def test_docx_ad_is_read():
    import io, zipfile
    from hss_job_finder import details
    xml = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           '<w:p><w:r><w:t>Stellenangebot Deutschlehrer</w:t></w:r><w:r><w:t>In</w:t></w:r></w:p>'
           '<w:p><w:r><w:t>Abgeschlossenes Hochschulstudium, unbefristet.</w:t></w:r></w:p></w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    class R:
        content = buf.getvalue(); headers = {"Content-Type": "application/octet-stream"}
    class N:
        def get(self, url, **kw): return R()
    text = details.fetch_text(N(), Job(source="Goethe", title="x", url="https://www.goethe.de/resources/files/docx6/a.docx"))
    assert "Stellenangebot DeutschlehrerIn" in text and "Hochschulstudium, unbefristet" in text


@pytest.mark.parametrize("text, name, required", [
    # Belege aus gelesenen Anzeigen (Merkzettel vom 15.12.2026), die nichts verlangen
    ("We also offer selected candidates an opportunity to earn an Executive Master’s in International Education from King’s College London.",
     "Master/Staatsexamen", False),
    ("Responsibilities: in-situ proofreading of localised print assets; supporting with master amends; translating, copyediting and quality checking subtitles.",
     "Master/Staatsexamen", False),
    ("Understand our product offering through training. Master the basics of the platform and be able to answer common product questions.",
     "Master/Staatsexamen", False),
    ("Bitte senden Sie ein Empfehlungsschreiben einer Hochschullehrkraft oder einer promovierten wissenschaftlichen Mitarbeiterin bzw. eines Mitarbeiters.",
     "Promotion", False),
    ("Requisitos: Bachelor’s, Master’s, or PhD in Linguistics, Computational Linguistics, or related field.", "Promotion", False),
    ("Abgeschlossenes Studium der Kunstgeschichte o.ä. mit dem Schwerpunkt Bildende Kunst (Master, Magister, Promotion).", "Promotion", False),
    ("We also offer relocation support, assistance with residence and work permit paperwork where required.", "Arbeitserlaubnis nötig", False),
    ("Wir sind Ihnen bei der Wohnungssuche und bei der Abwicklung aller Einreise- und Arbeitsgenehmigungsformalitäten behilflich.",
     "Arbeitserlaubnis nötig", False),
    ("Wir bieten: jährlichen Heimflug - Unterstützung bei der Aufenthalts- und Arbeitsgenehmigung, Übernahme anfallender Kosten.",
     "Arbeitserlaubnis nötig", False),
    ("Please also check for the latest visa and work permit requirements that may apply. Tes is not responsible for the accuracy.",
     "Arbeitserlaubnis nötig", False),
    ("Bitte senden Sie Lebenslauf, relevante Abschluss- und Arbeitszeugnisse sowie ggf. Nachweise über DaF-/DaZ-Qualifikationen per E-Mail.",
     "DaF/DaZ-Qualifikation", False),
    ("Sie können in den USA einen akademischen Abschluss (M.A. und/oder Ph.D.) erwerben und Deutsch als Fremdsprache unterrichten.",
     "Promotion", False),
    ("Minimum Education Level: Research Master/PhD graduate", "Promotion", False),
    ("Abgeschlossenes Hochschulstudium (Master oder Diplom (FH)) in Germanistik.", "Master/Staatsexamen", False),
    # und solche, die etwas verlangen
    ("Abgeschlossenes Studium im Fach Germanistik oder Deutsche Sprachwissenschaft - Promotion Unser Angebot an Sie", "Promotion", True),
    ("Ihr Profil: Sie haben ein erfolgreich abgeschlossenes Masterstudium (Universität, Hochschule bzw. Fachhochschule) in den Fächern "
     "Germanistik oder Linguistik.", "Master/Staatsexamen", True),
    ("Erforderlich ist ein wissenschaftlicher Hochschulabschluss (Master oder vergleichbar) in einem geistes- oder sozialwissenschaftlichen Fach.",
     "Master/Staatsexamen", True),
    ("Sie verfügen über eine erfolgreich abgeschlossene, einschlägige Promotion in Kulturwissenschaft.", "Promotion", True),
    ("Right to Work: Valid right to work in the United Kingdom for the duration of the contract.", "Arbeitserlaubnis nötig", True),
    ("Ihr Profil: Abgeschlossenes Fremdsprachenstudium mit DaF/DaZ-Qualifikation und mehrjährige Unterrichtserfahrung.",
     "DaF/DaZ-Qualifikation", True),
])
def test_requirement_evidence_from_real_ads(text, name, required):
    assert (name in req.findings(text)) == required, req.findings(text)


def test_old_name_festanstellung_from_memory_and_lists():
    # Merkzettel und Handlisten von vor der Umbenennung
    s = Job(source="KULTweet", title="Redakteur (m/w/d)", url="u")
    facts.from_cache(s, {"read": True, "wk": ["Festanstellung", "befristet"]})
    assert s.work == ["Anstellung", "befristet"]
    s2 = Job(source="Goethe", title="Lehrkraft DaF", url="u")
    facts.from_details(s2, {"work": ["Festanstellung", "Anstellung"]})
    assert s2.work == ["Anstellung"]


# Beginn und Befristung: Sätze aus echten Anzeigen (Arbeitsagentur, Indeed, KULTweet, romanistik.de, jobs.ch,
# hochschul-job.de, IQB, 12/2026)
@pytest.mark.parametrize("text, start", [
    ("Für unsere Standorte Mainz oder Berlin suchen wir zum nächstmöglichen Zeitpunkt in Vollzeit und zunächst befristet "
     "auf zwei Jahre eine*n Social Media Redakteur*in.", "sofort"),
    ("Verstärken Sie unser Team in der Bildungsstätte in Mühlhausen! Wir suchen ab 18.01.2027 eine Lehrkraft.", "2027-01-18"),
    ("**Eintrittsdatum** ------------------ 01.05.2027 **Arbeitszeit** --------------- Teilzeit/Vollzeit", "2027-05-01"),
    ("**Eintrittsdatum: 1. Feb 2027** Du möchtest neben Deinem Studium Praxiserfahrung sammeln?", "2027-02-01"),
    ("Munich | Full-time, permanent | Customer Success & GTM | Early career | Start ASAP | Fluent German & English", "sofort"),
    ("Für unser Netzwerk Zertifikatslehrgang suchen wir **ab 01.02.2027** eine engagierte Person.", "2027-02-01"),
    ("**Standort:** Hüttenberg | **Arbeitszeit:** Vollzeit/Teilzeit möglich | **Start:** ab Januar 2027", "2027-01-01"),
    ("Die Stelle ist zum 01.08.2027 zu besetzen und unbefristet.", "2027-08-01"),
    ("Am Lehrstuhl ist zum 01.04.2027 eine bis zum 31.03.2030 befristete Stelle zur wissenschaftlichen Mitarbeit zu besetzen.",
     "2027-04-01"),
    ("Am Romanischen Seminar ist ab spätestens 01.04.2027 folgende Stelle befristet auf 24 Monate zu besetzen.", "2027-04-01"),
    ("Für die Kaufmännische Berufsfachschule Solothurn suchen wir per 01.08.2027 befristet bis 31.07.2028 eine Lehrperson.",
     "2027-08-01"),
    ("Join the University Medical Center at the earliest possible date. The position is initially limited to two years.", "sofort"),
    ("**Zum sofortigen Eintritt** Als erfolgreiches Familienunternehmen entwickeln wir Kupplungen.", "sofort"),
    ("Bildungsbegleiter/in ab sofort", "sofort"),
    ("Bewerbungsfrist: 05.01.2027. Die 1607 gegründete Justus-Liebig-Universität Gießen ist eine traditionsreiche Universität.", ""),
    ("Bitte senden Sie Ihre Bewerbung bis zum 15.01.2027 an die Personalabteilung.", ""),
    ("Du startest als Redakteur:in im Bereich Planung News, zunächst befristet auf zwei Jahre.", ""),
])
def test_start_date(text, start):
    assert req.start_date(text) == start


@pytest.mark.parametrize("text, until, months", [
    ("Wir suchen zum nächstmöglichen Zeitpunkt in Vollzeit und zunächst befristet auf zwei Jahre eine*n Social Media Redakteur*in.",
     "", 24),
    ("Qualifizierungslotsen (m/w/d) - befristet bis 31.08.2029", "2029-08-31", 0),
    ("Schulungsorganisator (w/m/d) befristet als Elternzeitvertretung bis zum 15.05.2027", "2027-05-15", 0),
    ("Schulungsorganisator (w/m/d) auf 2 Jahre befristet mit Option auf Verlängerung", "", 24),
    ("Am Lehrstuhl ist zum 01.04.2027 eine bis zum 31.03.2030 befristete Stelle zur wissenschaftlichen Mitarbeit zu besetzen.",
     "2030-03-31", 0),
    ("Am Romanischen Seminar ist folgende Stelle (100 % Vollzeit) befristet ab 01.04.2027 bis 28.02.2029 zu besetzen.",
     "2029-02-28", 0),
    ("Am Romanischen Seminar ist ab spätestens 01.04.2027 folgende Stelle befristet auf 24 Monate (mit ggf. Verlängerungsoption) "
     "zu besetzen.", "", 24),
    ("Institut für Romanistik, ist ab dem nächstmöglichen Zeitpunkt die auf 3 Jahre befristete Stelle zu besetzen.", "", 36),
    ("Du startest befristet für zwei Jahre und bist zuständig für die Erstellung von Beiträgen.", "", 24),
    ("Dauer der Projektlaufzeit bis zum 31.12.2025 (§ 14 Abs. 1 TzBfG), Vergütung nach E13 TV-L HU.", "2025-12-31", 0),
    ("**Start:** 01.01.2028 **Dauer:** 3 Monate **Ort:** Mainz", "", 3),
    ("In der Forschungsstelle ist ab 1. April 2027 folgende Stelle (in Teilzeit mit 75%) zunächst für zwei Jahre befristet zu besetzen.",
     "", 24),
    ("Join the University Medical Center at the earliest possible date. The position is initially limited to two years.", "", 24),
    ("Fach- und Führungskräfte * Vollzeit * Mindestens 2 Jahre Erfahrung * Bachelor, Abitur + 3 Jahre * Kundendienst", "", 0),
    ("Die Stelle ist zum 01.08.2027 zu besetzen und unbefristet.", "", 0),
])
def test_fixed_term(text, until, months):
    assert req.fixed_term(text) == (until, months)


def test_start_and_term_from_ad_text():
    s = Job(source="KULTweet", title="Lehrer/-in Deutsch und Französisch, 30-83%", url="u")
    facts.from_text(s, "Wir suchen per 01.08.2027 befristet bis 31.07.2028 eine Lehrperson.", True)
    assert (s.start, s.term_end, s.term_months) == ("2027-08-01", "2028-07-31", 0) and "befristet" in s.work


def test_date_in_ad_beats_immediate_start_from_source():
    # Die Arbeitsagentur setzt den Beginn oft auf den Tag der Veröffentlichung, die Anzeige nennt den echten Termin
    s = Job(source="Arbeitsagentur", title="Projektmanager (m/w/d) Fremdsprachen Lehrwerke", url="u", start="sofort")
    facts.from_text(s, "Im Verlag Erwachsenenbildung ist ab 01.02.2027 folgende Position zu besetzen.", True)
    assert s.start == "2027-02-01"


def test_permanent_contract_has_no_term():
    s = Job(source="Arbeitsagentur", title="Redakteur (m/w/d)", url="u", work=["unbefristet"])
    facts.from_text(s, "Die Elternzeitvertretung ist befristet bis 31.12.2027.", True)
    assert (s.term_end, s.term_months) == ("", 0) and s.work == ["unbefristet"]


def test_start_and_term_are_remembered():
    s = Job(source="KULTweet", title="Lehrkraft", url="u")
    facts.from_text(s, "Wir suchen ab 18.01.2027 eine Lehrkraft, zunächst befristet auf zwei Jahre.", True)
    entry = facts.to_cache(s, "Wir suchen ab 18.01.2027 eine Lehrkraft, zunächst befristet auf zwei Jahre.", True, 1, "2026-12-15")
    s2 = Job(source="KULTweet", title="Lehrkraft", url="u")
    facts.from_cache(s2, entry)
    assert (s2.start, s2.term_end, s2.term_months) == ("2027-01-18", "", 24)


def test_forum_header_is_not_a_fee():
    # Die Seiten des Forums Deutsch als Fremdsprache heißen "Stellenangebote und Honorartätigkeiten". Der Seitenkopf
    # machte jede Forumsanzeige zur Honorarstelle (24 von 24 am 16.12.2026).
    text = ("Forum Deutsch als Fremdsprache :: Stellenangebote und Honorartätigkeiten. Festanstellung DaF / DaZ ISF "
            "Frankfurt. Wir bieten eine unbefristete Festanstellung.")
    assert "Honorar" not in req.work_forms(text) and "Anstellung" in req.work_forms(text)
    assert "Honorar" in req.work_forms("Stellenangebote und Honorartätigkeiten. Unterricht auf Honorarbasis, 25 € pro UE.")


def test_company_size_with_freelancers_is_not_a_fee():
    # Euro-Schulen (ESO) beschreiben sich mit "über 2.200 Lehrer*innen ... sowie weiteren über 2.500 Freiberufler*innen".
    # Das ist die Größe des Trägers, nicht die Vertragsform der Stelle (BA 16744-0068161851-S, 16.12.2026).
    text = ("Werden Sie Teil eines Teams aus über 2.200 Lehrer*innen und Führungskräften sowie weiteren über 2.500 "
            "Freiberufler*innen. Wir suchen eine Lehrkraft in Teilzeit. Arbeitgeberzuschuss bei Festanstellung.")
    assert req.work_forms(text) == ["Anstellung"]
    assert "Honorar" in req.work_forms("Wir suchen 5 Honorarlehrkräfte für Integrationskurse.")
    assert "Honorar" in req.work_forms("Start am 01.09.2026 freiberuflich, 35 € pro UE.")


def test_negated_english_benefits_are_not_employment():
    # Anbieter von KI-Sprachaufgaben schreiben "No minimum working hours, continuous assignments, or employee benefits
    # are guaranteed": die Verneinung steht am Satzanfang, weit vor "employee benefits" (Indeed, 16.12.2026)
    text = ("This is a remote, on-demand freelance opportunity. No minimum working hours, continuous assignments, or "
            "employee benefits are guaranteed. This is an independent contractor engagement.")
    assert "Anstellung" not in req.work_forms(text) and "Honorar" in req.work_forms(text)
    assert "Anstellung" in req.work_forms("We offer a competitive salary and employee benefits. No agencies, please.")
    # Nur eine Verneinung vor dem Treffer zählt, nicht eine spätere im selben Satz
    assert "Anstellung" in req.work_forms("This is a salaried position with flexible hours, and we do not work with agencies.")


def test_negation_stays_in_its_sentence():
    # "Kein" im nächsten Satz verneint die Festanstellung davor nicht
    forms = req.work_forms("Wir bieten eine Festanstellung. Kein Homeoffice möglich.")
    assert "Anstellung" in forms and "Homeoffice" not in forms


def test_remote_label_with_on_site_value_is_not_home_office():
    # baito zeigt in den Eckdaten "Remote" als Feldname mit dem Wert "Vor Ort", "Hybrid" oder "Remote"
    assert "Homeoffice" not in req.work_forms("Standort Siegen Remote Vor Ort Anstellungsart Vollzeit, Teilzeit")
    assert "Homeoffice" in req.work_forms("Standort Berlin Remote Hybrid Anstellungsart Vollzeit")


def test_academic_staff_title_is_master_level():
    # "Akademische/r Mitarbeiter/in" heißt die Stelle an Hochschulen in Baden-Württemberg, sonst "Wissenschaftliche/r"
    for title in ["Akademische/r Mitarbeiter/in (m/w/d, E13 TV-L, 50%)", "Wissenschaftliche*r Mitarbeiter*in (w/m/d)",
                  "Wissenschaftliche:r Mitarbeiter:in", "Akademischer Mitarbeiter (m/w/d)"]:
        assert req.level(title, "", []) == "Master", title


@pytest.mark.parametrize("text, code", [
    ("Nous recherchons pour notre école un professeur d'allemand. Vous avez une expérience dans l'enseignement et vous "
     "êtes motivé. Les cours sont donnés dans nos locaux pour des adultes avec des objectifs professionnels.", "fr"),
    ("Buscamos un profesor de alemán para nuestra academia. Las clases son para adultos y los grupos son pequeños. "
     "Ofrecemos un contrato con buenas condiciones para la persona que tenga experiencia.", "es"),
    ("We are looking for a German teacher for our language school. You will teach small groups and you have "
     "experience with adult learners. The position is part-time and the salary is competitive.", "en"),
    ("Wir suchen für unsere Sprachschule eine Lehrkraft für Deutsch als Fremdsprache. Sie unterrichten kleine Gruppen "
     "und haben Erfahrung mit Erwachsenen. Die Stelle ist in Teilzeit und wird nach Tarif bezahlt.", "de"),
    ("Lehrkraft DaF (m/w/d)", ""),
])
def test_text_language(text, code):
    assert req.text_language(text) == code


def test_ad_language_is_read_from_the_text_and_remembered():
    s = Job(source="Indeed Spain", title="Profesor de alemán", url="u", ad_language="en")
    facts.from_text(s, "Buscamos un profesor de alemán para nuestra academia. Las clases son para adultos y los grupos "
                       "son pequeños. Ofrecemos un contrato con buenas condiciones para la persona que tenga experiencia.", True)
    assert s.ad_language == "es"
    entry = facts.to_cache(s, "", True, 4, "2026-12-16")
    s2 = Job(source="Indeed Spain", title="Profesor de alemán", url="u", ad_language="en")
    facts.from_cache(s2, entry)
    assert s2.ad_language == "es"


def test_daf_jobs_are_not_dropped_for_the_local_language():
    s = Job(source="Indeed Spain", title="Profesor de alemán", url="u", ad_language="es")
    s.areas, s.languages = ["daf"], ["Spanisch (C1, Pflicht)"]
    assert not rules.other_required_language(s, {"englisch"})
    s.areas = ["marketing"]
    assert rules.other_required_language(s, {"englisch"})
    s.languages = []
    assert rules.other_required_language(s, {"englisch"})   # Anzeige auf Spanisch
    assert not rules.other_required_language(s, {"englisch", "spanisch"})


@pytest.mark.parametrize("text, code", [
    ("Thực tập sinh sáng tạo nội dung. Chúng tôi đang tìm kiếm ứng viên có kinh nghiệm biên tập video và viết nội dung "
     "cho mạng xã hội, làm việc tại văn phòng ở Hà Nội.", "vi"),
    ("我们正在寻找一名有经验的内容编辑，负责撰写和编辑公司网站及社交媒体的文章。", "zh"),
    ("Мы ищем редактора контента с опытом работы в социальных сетях и хорошими навыками письма.", "ru"),
    ("نبحث عن محرر محتوى لديه خبرة في الكتابة والتحرير لوسائل التواصل الاجتماعي.", "ar"),
])
def test_text_language_other_scripts(text, code):
    assert req.text_language(text) == code
    assert req.LANGUAGE_OF_CODE[code]


@pytest.mark.parametrize("text, code", [
    ("Buscamos docente virtual de marketing digital en Quito. El candidato debe tener experiencia en la enseñanza de "
     "redes sociales y en la gestión de campañas. Ofrecemos un ambiente de trabajo flexible y la posibilidad de crecer "
     "con nosotros en una empresa de educación en línea de América Latina.", "es"),
    ("Kami mencari content creator dan talent untuk konten jualan di toko online kami. Kandidat yang memiliki pengalaman "
     "membuat video untuk media sosial akan diutamakan. Anda akan bekerja dengan tim pemasaran dari kantor kami di Jakarta "
     "dan ini adalah posisi penuh waktu.", "id"),
    ("Wij zoeken een enthousiaste content creator voor ons team in Amsterdam. Je bent verantwoordelijk voor het maken van "
     "video's en de planning van onze social media kanalen. Ervaring met het werken in een team is een pré en je spreekt "
     "vloeiend Nederlands.", "nl"),
    ("Siamo alla ricerca di un social media manager per la nostra agenzia di comunicazione. Il candidato ideale ha "
     "esperienza nella gestione dei profili social e nella creazione di contenuti per i nostri clienti. Offriamo un "
     "contratto a tempo determinato con possibilità di rinnovo.", "it"),
    ("Estamos procurando um analista de marketing digital para a nossa equipe em São Paulo. Você será responsável pelas "
     "campanhas nas redes sociais e pela criação de conteúdo. Oferecemos plano de saúde e um ambiente de trabalho "
     "colaborativo com muitas oportunidades.", "pt"),
])
def test_text_language_separates_close_languages(text, code):
    assert req.text_language(text) == code


# Aus der Durchsicht vom 16.12.2026: Pflichtsprachen in englischen Anzeigen, die nicht erkannt wurden
@pytest.mark.parametrize("text, expected", [
    ("* fluency in spoken and written danish and english.", {"Dänisch": "Pflicht", "Englisch": "Pflicht"}),
    ("✓ 1–3 years of experience ✓ strong arabic & english ✓ excellent communication skills", {"Arabisch": "Pflicht"}),
    ("* creative and proactive * must be **fluent in hindi** * strong english is a plus", {"Hindi": "Pflicht"}),
    ("* strong vietnamese writing, editing, and content creation skills", {"Vietnamesisch": "Pflicht"}),
    ("language:\n* english (required)\n* malay (required)\nwork location: in person", {"Malaiisch": "Pflicht"}),
    ("* very strong command of bahasa melayu, especially grammar", {"Malaiisch": "Pflicht"}),
    ("* fluent in english; arabic is an advantage.", {"Arabisch": "von Vorteil", "Englisch": "Pflicht"}),
    ("* proficient in written and spoken english (hindi & marathi an advantage)", {"Hindi": "von Vorteil"}),
])
def test_required_languages_in_english_ads(text, expected):
    found = {entry.split(" (")[0]: entry.split("(")[1].rstrip(")").split(", ")[-1] for entry in req.languages(text)}
    for name, kind in expected.items():
        assert found.get(name) == kind, found
    assert "Indonesisch" not in found or "indonesia" in text


@pytest.mark.parametrize("text, name, kind", [
    ("Additional fluency in Korean, Japanese, or Simplified Chinese", "Koreanisch", "von Vorteil"),
    ("- Arabic language preferable (not mandatory).", "Arabisch", "von Vorteil"),
    ("While not a mandatory requirement, professional proficiency in Korean (spoken and written) would help", "Koreanisch", "nicht nötig"),
    ("Arabic, Azerbaijani or another foreign language is a strong plus", "Arabisch", "von Vorteil"),
    ("* Fluency in English and Czech or Slovak", "Tschechisch", "erwähnt"),
])
def test_optional_and_alternative_languages_are_not_required(text, name, kind):
    found = {entry.split(" (")[0]: entry.split("(")[1].rstrip(")").split(", ")[-1] for entry in req.languages(text)}
    assert found.get(name) == kind, found


@pytest.mark.parametrize("text, found", [
    ("Saudization: This position is designated for Saudi nationals only, in line with the hotel's objectives.", "nur Staatsangehörige"),
    ("This is a full-time, on-site role in Seef, Bahrain, open to Bahraini fresh graduates.", "nur Staatsangehörige"),
    ("We never charge any fee. This is a volunteer (unpaid) role.", "unbezahlt"),
    ("* Female candidates only (ladies only studio; role involves filming inside the studio)", "nur Frauen"),
    ("Application Question(s): * Only Female Applicant", "nur Frauen"),
])
def test_restrictions_found_in_ad_text(text, found):
    assert found in req.requirements(text)


@pytest.mark.parametrize("text", [
    "Full Time (37.5 hours per week, with 30 minute unpaid break per day)",
    "If you pass that review, we send you an unpaid work-sample project of about 2 hours",
    "Voor Smooth Wax Lounge, een Women Only beautysalon in Nieuwegein, zoeken wij een content creator",
    "EU citizens only, as we cannot sponsor visas.",
])
def test_no_restriction_for_harmless_mentions(text):
    assert not {"nur Staatsangehörige", "unbezahlt", "nur Frauen"} & set(req.requirements(text))


@pytest.mark.parametrize("text, form", [
    ("**Statut d’emploi :** permanent(e) **Exigences**", "unbefristet"),
    ("Position Type:** Full time, Permanent (existing role)", "unbefristet"),
    ("Contract type: Permanent  Salary per annum", "unbefristet"),
    ("Job Types: Full-time, Permanent  Pay: £27,000", "unbefristet"),
    ("**Contract:** Temporary   12 months", "befristet"),
    ("seeking a full-time, temporary (1 year) Project Coordinator", "befristet"),
    ("The role is offered as a temporary (12 months) contract in Turku", "befristet"),
    ("Job Type  Term/Temporary  End Date  02 February 2029", "befristet"),
    ("Lieu : Montréal (télétravail offert deux jours par semaine)", "Homeoffice"),
    ("Ubicación del trabajo: Teletrabajo híbrido en Madrid", "Homeoffice"),
    ("Statut : À la pige. Rémunération en tant que pigiste", "Honorar"),
    ("Opción a contrato indefinido, horario flexible", "unbefristet"),
    ("Horaires flexibles dans des locaux spacieux", "Gleitzeit"),
])
def test_work_forms_in_other_phrasings(text, form):
    assert form in req.work_forms(text)


@pytest.mark.parametrize("text, form", [
    ("Organisation de travail : Temps plein – présence sur site (sans télétravail les 6 premiers mois)", "Homeoffice"),
    ("Télétravail : Pas de télétravail", "Homeoffice"),
    ("Benefits: Health insurance, promotion to permanent employee after probation", "unbefristet"),
    ("We place candidates for jobs (either permanent, temporary or contract staff)", "befristet"),
])
def test_work_forms_not_meant(text, form):
    assert form not in req.work_forms(text)


@pytest.mark.parametrize("text, found", [
    ("* Six months internship, full-time (40 hrs/week), starting January 2027", True),
    ("We offer an internship (12 months) contract based on a hybrid working model", True),
    ("**Job Type:** Internship / Trainee Position  About the Role", True),
    ("Internship: 3 or 6 months. Students can work around their schedule", True),
    ("Carga horária: Estágio de até 30 horas semanais", True),
    ("Content Marketing & Communication - Alternance Paris - Télétravail 2j/semaine", True),
    ("Erste Praxiserfahrung aus einem Praktikum, Traineeship oder einer Junior-Station.", False),
    ("Job Types: Contract, Temporary, Internship, Fresh graduate, Student job", False),
    ("(Stage de fin d'études / pré-embauche ou profil junior/confirmé)", False),
    ("The Communications Officer coordinates our internship program.", False),
])
def test_internship_named_in_ad_text(text, found):
    assert ("Praktikum laut Anzeige" in req.requirements(text)) == found


@pytest.mark.parametrize("text, expected", [
    ("**What we're looking for**\n\n* 5+ years of experience in content marketing", "5 Jahre Erfahrung"),
    ("Lösungen unseren Produkten\n* Mindestens 5 Jahre Berufserfahrung im PR-Bereich", "5 Jahre Erfahrung"),
    ("**Was wir erwarten**\n\n**Must-Have:**\n\n* 1 bis 3 Jahre praktische Erfahrung", "1 Jahr Erfahrung"),  # bei einer Spanne zählt die kleinere Zahl
    ("Wir sind ein etablierter Bildungsträger mit über 6 Jahren Erfahrung in der Erwachsenenbildung.", ""),
    ("Our company has 8 years of experience in digital marketing.", ""),
])
def test_experience_after_a_heading_about_us(text, expected):
    assert req.experience(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Wir bieten 40.000,- Euro brutto / Jahresgehalt auf Vollzeitbasis", "40.000,- Euro brutto / Jahr"),
    ("* Salary of 40K CZK gross per months and employee perks", "40K CZK gross per month"),
    ("**Salary Range:** PKR 80,000–90,000 per month", "PKR 80,000–90,000 per month"),
    ("* Allowance: VND 4,500,000 per month.", "VND 4,500,000 per month"),
])
def test_salary_in_more_currencies(text, expected):
    assert req.salary(text).startswith(expected)


@pytest.mark.parametrize("salary, currency", [("PKR 80,000–90,000 per month", "PKR"), ("40K CZK gross per month", "CZK"),
                                              ("AED 5,000 per month", "AED"), ("₱25,000 monthly", "PHP")])
def test_salary_numbers_know_more_currencies(salary, currency):
    assert req.salary_numbers(salary)["w"] == currency
    if "40K" in salary:
        assert req.salary_numbers(salary)["von"] == 40000


@pytest.mark.parametrize("text", ["With over 2000 employees and revenue of more than SEK 10 billion, we lead the market.",
                                  "An investment of around SEK 400 million in the hotel.",
                                  "* A monthly teleworking allowance of RON 50",
                                  "Environ 42 personnes travaillent en mars 2026 chez nous."])
def test_company_money_is_no_salary(text):
    assert req.salary(text) == ""


@pytest.mark.parametrize("text, expected", [
    ("Condiciones: 23 € netos/hora. Requisitos: Nivel mínimo C1", "23 € netos/hora"),
    ("Rémunération : 25 € brut de l'heure", "25 € brut de l'heure"),
    ("Salario: 1.800 € al mes", "1.800 € al mes"),
])
def test_salary_units_in_other_languages(text, expected):
    assert req.salary(text) == expected
    assert req.salary_numbers(expected)["e"] in ("std", "monat")


@pytest.mark.parametrize("text", ["Vehículo propio (imprescindible).", "Ein eigenes Auto ist erforderlich.",
                                  "You must have your own car and a valid driving licence."])
def test_own_car_is_a_requirement(text):
    assert "eigenes Auto" in req.requirements(text)


@pytest.mark.parametrize("text", ["- 3+ years of proven results - Based in Poland and available to work remotely",
                                  "Applicants must be based in the Philippines.", "You must reside in Canada to apply.",
                                  "Open to residents of the United States only."])
def test_residence_in_country_is_a_requirement(text):
    assert "Wohnsitz im Land nötig" in req.requirements(text)


def test_experience_in_indeed_question_list():
    assert req.experience("Experience: * Digital marketing: 2 years (Required) * Online Marketing: 2 years (Required)") == "2 Jahre Erfahrung"


@pytest.mark.parametrize("text", ["Du bist an einer Hochschule immatrikuliert.", "Voraussetzung: Immatrikulation an einer deutschen Hochschule",
                                  "Du bist eingeschriebene:r Student:in", "Sie sind ordentlich eingeschrieben an einer Universität",
                                  "You are currently enrolled in a Bachelor's or Master's program", "Must be enrolled as a student",
                                  "Es handelt sich um ein Pflichtpraktikum im Rahmen deines Studiums",
                                  "Vous êtes étudiant(e) inscrit(e) dans une école", "convention de stage obligatoire"])
def test_enrollment_is_a_requirement(text):
    assert "Einschreibung nötig" in req.requirements(text)


@pytest.mark.parametrize("text", ["Abgeschlossenes Studium der Germanistik", "Students will learn German in small groups",
                                  "Unsere Kurse richten sich an eingeschriebene Studierende der Universität"])
def test_enrollment_not_read_into_other_text(text):
    assert "Einschreibung nötig" not in req.requirements(text)


def test_enrollment_hurdle():
    from hss_job_finder import highlights
    cfg = {"languages": ["Englisch"]}
    def job(title, requirements=()):
        s = Job(source="X", title=title, url="https://x.de/" + title)
        s.requirements = list(requirements)
        return s
    assert highlights.hurdles(job("Werkstudent Marketing (m/w/d)"), cfg) == ["Einschreibung nötig"]
    assert highlights.hurdles(job("Studentische:r Beschäftigte:r Linguistik"), cfg) == ["Einschreibung nötig"]
    assert highlights.hurdles(job("Praktikum Redaktion", ["Einschreibung nötig"]), cfg) == ["Einschreibung nötig"]
    assert highlights.hurdles(job("Praktikum Redaktion"), cfg) == []
    assert highlights.hurdles(job("Werkstudent Redaktion", ["Einschreibung nötig"]), cfg) == ["Einschreibung nötig"]


@pytest.mark.parametrize("text", ["Colas Rail s'inscrit dans une démarche de qualité", "Le projet s'inscrit dans l'environnement de recherche",
                                  "Currently enrolled in or recently graduated from a post-secondary program"])
def test_enrollment_not_from_verbs_or_alternatives(text):
    assert "Einschreibung nötig" not in req.requirements(text)


@pytest.mark.parametrize("text", [
    "Je bent in het bezit van een 1e graads bevoegdheid voor het vak Duits.",
    "Wij zoeken iemand met een tweedegraads lesbevoegdheid voor Duits.",
    "Je hebt een 1e of 2e graads bevoegdheid.",
    "Een bevoegde docent Duits.",
])
def test_dutch_teaching_qualification(text):
    """MeesterBaan (Niederlande, 20.12.2026): Schulen verlangen eine niederländische Lehrbefähigung (bevoegdheid)."""
    assert "Lehramt/Lehrbefähigung" in req.findings(text)


@pytest.mark.parametrize("text, needed", [
    # Le Régent International School und Internationella Engelska Skolan (EURES, 28.12.2026)
    ("Le/la candidat(e) idéal(e) disposera d’une qualification reconnue dans l’enseignement, d’une maîtrise de l’allemand équivalente à celle d’un locuteur natif", True),
    ("Vi söker nu en behörig lärare i tyska på 50%.", True), ("Vi söker dig som är engagerad och kvalificerad lärare med lärarlegitimation.", True),
    ("Kvalifikasjoner: Relevant undervisningskompetanse, PPU", True), ("Du har pædagogikum i tysk.", True),
    ("Enseignant titulaire du CAPES ou de l'agrégation d'allemand", True), ("Poste ouvert aux professeurs agrégés ou certifiés d'allemand", True),
    ("Diplôme d'enseignement ou titre pédagogique jugé équivalent exigé", True),
    # Wunsch, oder das Fach, auf dessen Prüfung die Kurse vorbereiten
    ("Le CAPES d'allemand serait un plus.", False), ("Être titulaire du CAPES d'allemand est un atout.", False), ("Lärarlegitimation är meriterande.", False),
    ("Cours de préparation au CAPES et à l'agrégation d'allemand en licence et master", False),
])
def test_teaching_licence_in_french_and_the_nordic_countries(text, needed):
    assert ("Lehramt/Lehrbefähigung" in req.findings(text)) == needed


@pytest.mark.parametrize("text", ["Un master en linguistique serait un plus.", "Master souhaité.", "Een master is een pré.", "Laurea magistrale preferibile. Master auspicabile."])
def test_wishes_in_other_languages_are_no_requirement(text):
    assert "Master/Staatsexamen" not in req.findings(text)


@pytest.mark.parametrize("text", [
    # Anzeigen vom 23.12.2026: Zuschüsse, Gutscheine und Budgets standen in der Spalte Gehalt
    "betriebliche Gesundheitskurse, ein monatlicher Geschenkgutschein im Wert von 50€ und ein Umzugspaket",
    "die Entscheidung zwischen 300 EUR Feel Free Gesundheitsbudget pro Jahr oder Wellpass",
    "Angebote in der Region und tausende Angebote deutschlandweit für nur 20 Euro im Monat, den Rest zahlen wir! Deutschlandticket",
    "Weihnachtsgeld, betriebliche Altersvorsorge, vermögenswirksame Leistungen (40 € bei Vollzeittätigkeit), Job-Ticket",
    "Kindergartenzuschuss. Wir unterstützen deine Familie mit bis zu 100 € pro Kind",
    "We grew from close to zero to around **$100M in revenue**, backed by a16z",
    "flexible compensation policy: 180€ every month to be used on a range of social benefits",
    "Mise en place du Forfait mobilité durable: remboursement jusqu'à 600€ des frais de transport en commun",
    "Carte restaurant créditée de 12€ par journée travaillée",
    "Learning & Development: Benefit from a €1,500 annual learning budget",
])
def test_benefits_are_no_salary(text):
    assert req.salary(text) == ""


@pytest.mark.parametrize("text, expected", [
    ("Salaris\n\n€ 4.500 – € 5.500\n\nProfiel", "€ 4.500 – € 5.500"),
    ("Das Mindestentgelt beträgt EUR 3.404,- brutto monatlich, dazu ein Essenszuschuss von 8 Euro", "EUR 3.404"),
    ("Honorar 42 € pro UE, dazu ein Fahrtkostenzuschuss von 50 €", "42 € pro UE"),
    ("Ihr Monatslohn € 3.652,48. Kantine und Fitnessstudio", "€ 3.652,48"),
    ("Wir zahlen 25 € pro Stunde", "25 € pro Stunde"),
    ("Dublin 4, Full-Time / Permanent. €38000 + excellent benefits including healthcare", "€38000"),
    ("The Internship Allowance for this role is € 940 - € 1040 per month in Portugal", "€ 940 - € 1040 per month"),
    ("Salaire: € 2500 brut par mois", "€ 2500 brut par mois"),
    ("Rémunération : Entre 30 € et 35 € de l'heure", "30 € et 35 € de l'heure"),
])
def test_pay_next_to_benefits_is_still_found(text, expected):
    assert req.salary(text).startswith(expected)


def test_stored_small_amounts_and_course_fees_are_no_salary():
    from hss_job_finder import facts
    def stored(amount, **kw):
        s = Job(source="x", title="T", url="u", **kw)
        facts.from_cache(s, {"read": True, "g": amount})
        return s.salary
    assert stored("80 €") == "" and stored("50,00 €") == ""
    assert stored("42 € pro UE") == "42 € pro UE" and stored("2.500 EUR") == "2.500 EUR" and stored("TV-L E13") == "TV-L E13"
    assert stored("$33.00") == "$33.00"  # in den USA ist das ein Stundenlohn
    assert stored("45 €", work=["Honorar"]) == "45 €"
    assert stored("390 EUR", preset_area="summer_schools") == ""  # Teilnahmegebühr


@pytest.mark.parametrize("text,asked", [
    # In einer Aufzählung ohne Satzzeichen folgt auf die letzte Voraussetzung gleich die Überschrift "Wir bieten"
    ("Ihr Profil abgeschlossenes Hochschulstudium abgeschlossene Promotion im Fach Wir bieten eine vielseitige Tätigkeit", True),
    ("Your profile PhD in Linguistics We offer a friendly team", True),
    ("Wir bieten Ihnen die Möglichkeit zur Promotion", False),
    ("We offer the opportunity to earn a PhD", False),
    ("Die Gelegenheit zur Promotion wird gegeben", False),
])
def test_a_doctorate_before_the_heading_we_offer_is_required(text, asked):
    assert ("Promotion" in req.requirements(text)) is asked


def test_certificates_to_hand_in_are_no_requirements():
    """Kangwon National University (28.12.2026): Wer einen Doktor hat, legt die Urkunde bei. Verlangt ist ein Bachelor."""
    text = ("Position Requirements Native German speaker. Bachelor's degree or higher. We are one of the 10 Flagship Korean National Universities. "
            "Required Application Documents Copies of all diplomas and academic transcripts (Bachelor's, Master's, and Doctorate).")
    found = req.requirements(text)
    assert "Promotion" not in found and "nur Staatsangehörige" not in found and "Hochschulabschluss" in found
    assert "Promotion" not in req.requirements("Bitte reichen Sie Zeugnisse (Bachelor, Master, Promotion) ein.")
    assert "Promotion" in req.requirements("Sie haben eine abgeschlossene Promotion. Bitte reichen Sie Zeugnisse ein.")
    assert "nur Staatsangehörige" in req.requirements("Korean nationals only") and "nur Staatsangehörige" in req.requirements("This role is for Saudi nationals")


@pytest.mark.parametrize("text", [
    "Wykształcenie wyższe (licencjat lub magister) filologia niemiecka", "Laurea triennale o magistrale in lingue, master gradito", "Vysokoškolské vzdělání (bakalář nebo magister)",
])
def test_a_bachelor_in_other_languages_is_enough(text):
    assert "Master/Staatsexamen" not in req.requirements(text)


# ---------- Verlangt die Stelle wirklich eine Promotion? (Durchsicht aller 211 gestrichenen Stellen am 28.12.2026) ----------
@pytest.mark.parametrize("text, needed", [
    # Lehrkraft DaF in Regensburg und Saarbrücken: beide waren zu Unrecht gestrichen
    ("abgeschlossenes Hochschulstudium (Master, Magister, Diplom oder gleichwertiger Abschluss) in Deutsch als Fremdsprache und/oder Germanistik, wünschenswert die "
     "Befähigung für das Lehramt an Gymnasien oder beruflichen Schulen oder die Promotion Fachdidaktische Qualifikation", False),
    ("Die htw saar verfügt über ein eigenständiges Promotionsrecht und bietet die Möglichkeit, Promotionsverfahren durchzuführen und Doktorgrade zu verleihen.", False),
    ("Im Postgraduate-Bereich werden ein einjähriges Honours-Studium sowie ein MA- und PhD-Programm angeboten.", False),  # DaF-Praktikum Stellenbosch
    ("Ein Team mit starkem Mathematik- und Physik-Hintergrund, viele davon promoviert.", False),
    ("Ein abgeschlossenes Studium (Master, Diplom, Lehramt oder jeweils gleichwertig; gerne auch mit Promotion)", False),
    ("Das GraduateCenter ist die zentrale Koordinationsstelle zum Thema Promotion an der LMU.", False),
    ("Sie koordinieren Netzwerke rund um die Promotion.", False), ("Wünschenswert * Promotion in einem der genannten Fachgebiete", False),
    ("Die Mitglieder der AGYA sind exzellente Wissenschaftler/innen (3-10 Jahre nach der Promotion) aus verschiedenen Disziplinen.", False),
    ("Hochschulstudium mit Promotion oder einschlägiger mehrjähriger Berufserfahrung", False), ("ein Masterabschluss, bevorzugt mit Promotion", False),
    ("Möglichkeiten zur beruflichen Weiterqualifikation, einschließlich Promotion", False),
    # weiterhin verlangt
    ("abgeschlossene Promotion im Fach Deutsch als Zweit- und Fremdsprache", True), ("Überdurchschnittliche Promotion im Fach Politikwissenschaft", True),
    ("Wissenschaftliches Hochschulstudium sowie eine Promotion in Linguistik", True), ("Your profile PhD in structural biology", True),
    ("Completed doctorate in the field of Theatre Studies", True), ("Sie sind promoviert und haben Lehrerfahrung.", True),
    ("mindestens zwei Jahre Forschungserfahrung nach der Promotion", True),
    ("Ihr Profil: Abgeschlossene Dissertation zum Zeitpunkt der Bewerbung", True),  # Koordination eines Graduiertenkollegs in Freiburg
])
def test_is_a_doctorate_really_required(text, needed):
    assert ("Promotion" in req.findings(text)) == needed


@pytest.mark.parametrize("title, text, expected", [
    # LINGUIST List nennt unter jeder Anzeige die "Netherlands Graduate School of Linguistics" als Förderer, die Leuphana ihre "Graduate School"
    ("Lehrkraft für besondere Aufgaben (unbefristet) im Bereich Didaktik der deutschen Sprache", "supported by Netherlands Graduate School of Linguistics", "Master"),
    ("Lektor*in Ost-/Südostasien", "Abgeschlossenes Masterstudium. Die Leuphana Graduate School ist deutschlandweit einmalig.", "Master"),
    ("Verwaltungsangestellte*r (m/w/d) am Graduiertenkolleg Fixing Futures", "", ""),
    ("wissenschaftliche*r Koordinator*in (w/m/d)", "Administrative Betreuung des Graduiertenkollegs, Abschluss: Bachelor", "Bachelor"),
    ("Research Communication and Coordination Specialist", "You may be appointed as technical staff or postdoctoral researcher. You have a master's degree.", "Master"),
    ("Research Assistant Position 20 – 40 %", "Bachelor's degree in Linguistics. Questions about the job: Cheryl Gilford, Doctoral Researcher", "Master"),
    ("Wissenschaftliche/r Referent/in für Inventarisation", "Studium (Master, Magister); Promotion erwünscht.", "Master"),
    ("Senior Lecturer mit Diplom/Master (w/m/d)", "Abgeschlossenes Masterstudium Anglistik", "Master"),
    # weiterhin Stellen zur Promotion oder danach
    ("Wissenschaftliche Mitarbeiterin (m/w/d)", "Wir bieten die Möglichkeit zur Promotion.", "Promotionsstelle"),
    ("Doctoral Researcher in Phonology", "", "Promotionsstelle"), ("Wissenschaftliche*r Mitarbeiter*in (m/w/d)", "Sie sind Doktorand*in im Projekt.", "Promotionsstelle"),
    ("Koordinator*in und Doktorand*in (m/w/d)", "", "Promotionsstelle"), ("Lecturer in German", "", "Postdoc/Promotion verlangt"),
])
def test_level_of_posts_near_a_graduate_school(title, text, expected):
    assert req.level(title, text, req.requirements(text)) == expected


def test_text_behind_the_ad_does_not_count():
    """hochschul-job.de zeigt unter der Anzeige andere Stellen, LINGUIST List seine Förderer. Beides wurde als Anzeige gelesen."""
    from hss_job_finder import details
    ad = "<h1>Strategic Research Development Coordinator</h1><p>Universität Wien, Verwaltung. " + "Wir suchen eine Person für die Koordination. " * 5 + "</p>"
    html = f"<main>{ad}<h2>Related Jobs</h2><div>PhD Position in Marketing Management, aim of scientific qualification (doctorate)</div></main>"
    text = details.page_text(Job(source="hochschul-job.de", title="x", url="u"), html)
    assert "Koordination" in text and "PhD" not in text and "Related" not in text
    html = f"<body>{ad}<p>Page Updated: 23-nov-2026</p><p>LINGUIST List is supported by the following publishers: Netherlands Graduate School of Linguistics (LOT)</p></body>"
    assert "Graduate School" not in details.page_text(Job(source="LINGUIST List", title="x", url="u"), html)
    # Steht das am Anfang, ist es eine Überschrift der Seite und nicht das Ende der Anzeige
    assert "Koordination" in details.page_text(Job(source="x", title="x", url="u"), f"<main><p>Related Jobs</p>{ad}</main>")


@pytest.mark.parametrize("text, day", [("Application Deadline: 08-Dec-2026 Web Address", "2026-12-08"), ("Application Deadline: 15-Jan-2027", "2027-01-15"),
                                       ("Closing date: 5-January-2027", "2027-01-05"), ("Bewerbungsfrist: 15-01-2027", "2027-01-15")])
def test_deadline_with_the_month_between_hyphens(text, day):
    assert req.deadline(text) == day


@pytest.mark.parametrize("text, expected", [
    # 28.12.2026: "Englisch (Muttersprache, Pflicht)" stand bei deutschen Redaktionen in Berlin, die Deutsch als Muttersprache verlangen
    ("Du sprichst Deutsch auf Muttersprachniveau und sehr gutes Englisch.", ["Englisch (Pflicht)"]),
    ("Muttersprachliche Deutschkenntnisse und verhandlungssicheres Englisch.", ["Englisch (Pflicht)"]),
    ("Sprachen: Deutsch (Muttersprache), Englisch (B1) erforderlich.", ["Englisch (B1, Pflicht)"]),
    ("Deutsch als Muttersprache sowie fließend Englisch.", ["Englisch (Pflicht)"]),
    ("You are a native German speaker with excellent English skills.", ["Englisch (Pflicht)"]),
    # weiterhin die Muttersprache
    ("Native level English and fluent German required.", ["Englisch (Muttersprache, Pflicht)"]), ("Rumänisch als Muttersprache erforderlich, gute Deutschkenntnisse.", ["Rumänisch (Muttersprache, Pflicht)"]),
    ("Native French speaker, fluent in German.", ["Französisch (Muttersprache, Pflicht)"]), ("We need native speakers of Spanish and Portuguese.", ["Spanisch (Muttersprache, Pflicht)", "Portugiesisch (Muttersprache, Pflicht)"]),
])
def test_whose_mother_tongue(text, expected):
    assert req.languages(text) == expected


@pytest.mark.parametrize("text, unpaid", [
    # United Internet Berlin und Crealogix Stuttgart (28.12.2026): Der Urlaub ist unbezahlt, nicht die Stelle
    ("30 Tage Urlaub und die Option auf zusätzlichen unbezahlten Urlaub", False), ("die Möglichkeit, jederzeit unbezahlte freie Tage zu nehmen", False),
    ("Unbezahlte Freistellung oder Sabbatical möglich", False), ("bis zu 10 Tage unbezahlten Sonderurlaub", False),
    # Ehrenamt der Bewerbenden, der Betreuten oder ausdrücklich keines (31.12.2026)
    ("Auch Nachweise über berufliche Qualifikationen oder ehrenamtliche Tätigkeiten sind von Interesse", False),
    ("Die Kurse sind weder eine abhängige Beschäftigung noch eine ehrenamtliche Tätigkeit.", False),
    ("Durchführung von Schulungen für ehrenamtliche Mitarbeitende", False), ("Erfahrung durch Praktika oder ehrenamtliche Tätigkeit", False),
    ("Es handelt sich um eine ehrenamtliche Tätigkeit mit Aufwandsentschädigung.", True), ("Wir vergeben eine ehrenamtliche Stelle", True),
    ("Das Praktikum ist unbezahlt.", True), ("Unbezahltes Praktikum im Bereich Redaktion", True), ("Die Tätigkeit ist unvergütet.", True), ("This position is unpaid.", True),
])
def test_unpaid_leave_is_a_benefit(text, unpaid):
    assert ("unbezahlt" in req.findings(text)) == unpaid


def test_the_swiss_teaching_diploma_is_a_licence():
    assert "Lehramt/Lehrbefähigung" in req.findings("Sie verfügen über ein EDK-anerkanntes Lehrdiplom für die Primar- oder Sekundarstufe I.")
    assert "Lehramt/Lehrbefähigung" not in req.findings("Ein Lehrdiplom ist von Vorteil.")


def test_a_misspelt_language_requirement_counts():
    # Uni Regensburg, 28.12.2026: "Spanischkennntnisse", und die Punkte der Liste stehen ohne Satzzeichen hintereinander
    text = ("Erfahrung mit UNIcert sowie der Entwicklung von Sprachprüfungen von Vorteil Spanischkennntnisse auf dem Niveau C2 "
            "Deutschkenntnisse mindestens auf Niveau C1 Weitere Informationen")
    assert req.languages(text) == ["Spanisch (Pflicht)"]


@pytest.mark.parametrize("text, found", [
    ("Spanischkenntnisse auf dem Niveau C2 von Vorteil.", ["Spanisch (C2, von Vorteil)"]),
    ("Von Vorteil sind Spanischkenntnisse auf Niveau B2.", ["Spanisch (B2, von Vorteil)"]),
    ("Deutschkenntnisse auf Niveau C1, weitere Sprachkenntnisse (Türkisch, Arabisch)", ["Arabisch (erwähnt)", "Türkisch (erwähnt)"]),
    ("Türkisch B2 oder Arabisch B2", ["Arabisch (B2, erwähnt)", "Türkisch (erwähnt)"]),
])
def test_a_level_makes_a_language_required_only_right_behind_it(text, found):
    assert sorted(req.languages(text)) == found


def test_austrian_assistants_without_a_doctorate_write_one():
    # Universität Graz, 28.12.2026. "Universitätsassistent:in ohne Doktorat" heißt anderswo Prae-Doc
    assert req.PHD_TITLE.search("Universitätsassistent:in ohne Doktorat (m/w/d)")
    assert not req.PHD_TITLE.search("Universitätsassistent:in mit Doktorat")


@pytest.mark.parametrize("text, day", [
    ("Dann senden Sie uns bitte Ihre kreative Bewerbung inklusive Arbeitsproben und ein Motivationsschreiben mit den üblichen Unterlagen und Angabe zum "
     "frühestmöglichen Eintrittstermin bis zum **15.01.2027**, idealerweise per Mail an", "2027-01-15"),
    ("Bitte reichen Sie Ihre Unterlagen in einer Datei unter Angabe der Kennziffer 12 bis spätestens 20.01.2027 ein.", "2027-01-20"),
    ("Bitte senden Sie Ihre Unterlagen an die Personalabteilung. Die Stelle ist bis zum 31.12.2028 befristet.", ""),
])
def test_deadline_at_the_end_of_a_long_sentence(text, day):
    from datetime import date
    assert req.deadline(text, date(2026, 12, 30)) == day


@pytest.mark.parametrize("text, kind", [
    # Seit jeder Listenpunkt für sich steht, muss er selbst sagen, dass die Sprache verlangt ist (Durchsicht am 30.12.2026)
    ("• Sehr sichere Deutsch- und Englischkenntnisse in Wort und Schrift", "Pflicht"), ("• Englisch in Wort und Schrift", "Pflicht"),
    ("• eine sichere Beherrschung der deutschen und englischen Sprache", "Pflicht"), ("• Exzellente Englischkenntnisse", "Pflicht"),
    ("• Sicherer Sprachgebrauch in Deutsch und Englisch", "Pflicht"), ("• Englischkenntnisse von Vorteil", "von Vorteil"), ("• Englischkenntnisse", "erwähnt"),
])
def test_a_language_in_its_own_list_item(text, kind):
    assert req.languages(text) == [f"Englisch ({kind})"]


@pytest.mark.parametrize("text, entry", [
    # Veröffentlichungsamt der EU, Flying Teachers und Lux-Airport, 30.12.2026
    ("an excellent command of the Montenegrin language (level C2) and a very good command of English (level C1)", "Montenegrinisch"),
    ("Luxemburgisch und Englisch beherrschen Sie sicher in Wort und Schrift", "Luxemburgisch"),
    ("Sehr gute Kenntnisse der Deutschen Gebärdensprache", "Gebärdensprache"),
    ("Fluent Macedonian and English required", "Mazedonisch"),
    ("Bosnisch auf muttersprachlichem Niveau", "Bosnisch"),
])
def test_languages_that_were_missing(text, entry):
    from hss_job_finder import requirements as req
    assert any(found.startswith(entry) and "Pflicht" in found for found in req.languages(text))


def test_a_country_is_no_language():
    from hss_job_finder import requirements as req
    assert req.languages("Cactus ist ein luxemburgisches Familienunternehmen mit guten Leistungen.") == []
    assert not any("Pflicht" in found for found in req.languages("Notruf 110, Leichte Sprache, Gebärdensprache, Dienststellenfinder"))


@pytest.mark.parametrize("text, asked", [
    # Universitäten beschreiben sich, 30.12.2026: Die Stellen standen deshalb unter "Passt eher nicht"
    ("Mittlerweile sind hier mehr als 900 Mitarbeitende beschäftigt und insgesamt 3.700 Studierende in den Fakultäten für Gesundheit sowie für Wirtschaft und Gesellschaft in Witten eingeschrieben.", False),
    ("Rund 17.000 Studierende sind an der Universität des Saarlandes in über hundert Studienfächern eingeschrieben.", False),
    ("Auch als Pflichtpraktikum möglich, dann mit dem kollektivvertraglichen Entgelt für Pflichtpraktika.", False),
    ("Wir suchen 2 Studierende, die an einer Hochschule eingeschrieben sind.", True),
    ("Es handelt sich um ein Pflichtpraktikum von mindestens drei Monaten.", True),
])
def test_enrollment_of_others(text, asked):
    assert ("Einschreibung nötig" in req.requirements(text)) is asked


@pytest.mark.parametrize("text", [
    "Universitätsinterne Stellenausschreibung\nAn der Universität ist folgende Stelle zu besetzen",  # Uni Bremen, 30.12.2026
    "Studentische Beschäftigte nur für HU-Mitarbeitende Studentische:r Beschäftigte:r im Fachgebiet Europarecht",  # HU Berlin, 31.12.2026
    "Diese Ausschreibung für studentische Beschäftigte richtet sich ausschließlich an universitätsinterne Bewerber:innen im Rahmen einer Arbeitszeiterhöhung.",
    "Die Ausschreibung richtet sich nur an Beschäftigte des Landes Berlin.",
    "Bewerben können sich ausschließlich Beschäftigte der Landesverwaltung.",
    "Die Stelle ist nur intern ausgeschrieben.",
    "This position is open to internal candidates only.",
])
def test_posts_for_the_own_staff_are_recognised(text):
    assert "nur für eigenes Personal" in req.requirements(text)


@pytest.mark.parametrize("text", [
    "Die Stelle wird intern und extern ausgeschrieben.", "Interne und externe Stellenausschreibung", "Wir bieten ein hausinternes Fortbildungsprogramm.",
    "Sie betreuen interne Stellenausschreibungen und das Bewerbungsmanagement.", "Parkplätze nur für Mitarbeitende sind vorhanden.",
    "Sind Sie bereits im öffentlichen Dienst beschäftigt, ist die Tätigkeit zunächst im Wege einer Abordnung möglich.",
    "Die Rabatte gelten ausschließlich für Beschäftigte der Klinik.", "Interne Bewerbungen sind ebenfalls willkommen.",
    "Das Angebot richtet sich nicht nur an Beschäftigte, sondern an alle Interessierten.",
])
def test_posts_open_to_everyone_stay(text):
    assert "nur für eigenes Personal" not in req.requirements(text)
