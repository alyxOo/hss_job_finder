"""Welches Studium eine Anzeige verlangt, gemessen am eigenen Abschluss (filters/degrees.py)."""
import pytest
from hss_job_finder.filters.degrees import degree_asked, degree_match


@pytest.mark.parametrize("text, kind", [
    # eigenes Fach: Linguistik, Sprachwissenschaft, DaF, DaZ
    ("Abgeschlossenes Studium oder eine Ausbildung im Bereich Sprachwissenschaft, Germanistik, Deutsch als Fremd- bzw. Zweitsprache", "own"),
    ("Studium der Sprach- oder Kommunikationswissenschaften oder eine vergleichbare Qualifikation", "own"),
    ("* Bachelor's degree in Translation, Localization, Linguistics, or a related field.", "own"),
    ("erfolgreich abgeschlossenes Studium in „Deutsch als Fremdsprache“, „Deutsch als Zweitsprache“", "own"),
    ("Abgeschlossenes Hochschulstudium (B. A. / M.A. / Diplom) mit Fachbezug DaF", "own"),
    ("Hochschulstudium (Germanistik, DaF, DaZ Lehramt – 1. und 2. Staatsexamen oder Literaturwissenschaften)", "own"),
    ("Licenciatura en Lingüística, Filología o carreras afines", "own"),
    # nahe Fächer
    ("* Ein abgeschlossenes geisteswissenschaftliches Studium", "near"),
    ("Hochschulabschluss in Germanistik", "near"),
    ("* Bachelor’s degree in German, Education, or a related field", "near"),
    ("Abschluss als Übersetzer:in oder Dolmetscher:in, Studium der Übersetzungswissenschaft", "near"),
    ("Diplôme en langues étrangères ou traduction", "near"),
    ("Sie haben ein abgeschlossenes Studium im Bereich Lektorat, idealerweise Literaturwissenschaft", "near"),
    # angrenzend
    ("Studium im Bereich Marketing, Kommunikation, Journalismus oder Medien", "soft"),
    ("Bachelor's degree in English, Journalism, Communications, or a related field", "soft"),
    ("(Fach-)Hochschulstudium der Religionspädagogik, Pädagogik oder Sozialpädagogik", "soft"),
    # Abschluss ohne Fach
    ("* Du hast ein abgeschlossenes Studium oder eine vergleichbare Qualifikation.", "any"),
    ("Any Bachelor's Degree is welcome", "any"),
    ("abgeschlossenes Hochschulstudium beliebiger Fachrichtung", "any"),
    ("* Bachelor's degree or equivalent", "any"),
    # nur fremde Fächer
    ("Erfolgreich abgeschlossenes Hochschulstudium in Biologie, idealerweise auf Lehramt", "other"),
    ("Bachelor's degree in Medicine, Pharmacy, Life Sciences or a related scientific field.", "other"),
    ("Abgeschlossenes Studium der Betriebswirtschaftslehre mit Schwerpunkt Marketing", "other"),
    ("An engineering or science degree, or experience in the power or utilities sector", "other"),
    # nichts verlangt
    ("Wir suchen eine Lehrkraft für Deutsch als Fremdsprache in Teilzeit.", ""),
    ("Our linguists work with a high degree of autonomy.", ""),
    ("", ""),
])
def test_degree_match_for_linguistics(text, kind):
    assert degree_match(text, "ling")[0] == kind


@pytest.mark.parametrize("text, kind", [
    ("Studium der Geographie, Stadt- und Regionalplanung oder vergleichbar", "own"),
    ("Abschluss in Humangeographie, Soziologie oder Kulturwissenschaften", "own"),
    ("Hochschulabschluss der Fachrichtung Stadtplanung oder Raumplanung", "near"),
    ("abgeschlossenes Studium der Sozialwissenschaften", "near"),
    ("abgeschlossenes Hochschulstudium beliebiger Fachrichtung", "any"),
    ("abgeschlossenes Studium des Bauingenieurwesens", "other"),
])
def test_degree_match_for_geography(text, kind):
    assert degree_match(text, "geo")[0] == kind


def test_best_subject_wins_and_the_sentence_is_kept_as_evidence():
    text = ("Wir sind ein Verlag. Ihr Profil: Abgeschlossenes Studium der Betriebswirtschaft oder Kommunikation. "
            "Alternativ ein Studium der Linguistik oder Germanistik mit Erfahrung im Lektorat. Wir bieten Gleitzeit.")
    kind, evidence = degree_match(text, "ling")
    assert kind == "own"
    assert "Studium der Linguistik oder Germanistik" in evidence and "Gleitzeit" not in evidence


def test_running_text_without_line_breaks_is_read_too():
    text = "Ihr Profil Abgeschlossenes Studium der Germanistik oder der Sprachwissenschaft Erste Erfahrung im Unterrichten Freude am Umgang mit Menschen"
    assert degree_match(text, "ling")[0] == "own"


def test_languages_as_a_skill_are_not_a_degree_subject():
    assert degree_match("Bachelor's degree. Languages: English and French.", "ling")[0] == "any"


def test_studienkolleg_and_students_are_not_a_required_degree():
    assert degree_match("Das Studienkolleg bereitet Studierende auf ein Studium der Medizin vor.", "ling")[0] == ""


@pytest.mark.parametrize("text, want", [
    # Hochschule der Medien (22.12.2026): Der erste Treffer beschrieb die Hochschule, nicht die Voraussetzung
    ("Die HdM öffnet den derzeit 5.500 Studierenden in 30 Bachelor- und Masterstudiengängen die Türen in die Medienbranche. "
     "Das sollten Sie mitbringen: Einschlägiger Hochschulabschluss in einem kommunikationswissenschaftlichen Bereich.", "Einschlägiger"),
    ("Unsere Hochschule bietet 12 Bachelorstudiengänge in Kommunikation und Medien an. Dein Profil: Abgeschlossenes Studium.", "Abgeschlossenes"),
])
def test_a_university_describing_itself_asks_for_nothing(text, want):
    kind, proof = degree_match(text, "ling")
    assert want in proof and kind in ("soft", "any")


def test_students_of_a_university_are_no_requirement():
    assert degree_match("Rund 25.000 Studierende in 120 Bachelor- und Masterstudiengängen der Geisteswissenschaften.", "ling")[0] == ""
    assert degree_match("You will support students in our bachelor and master programmes in linguistics.", "ling")[0] == ""
    # hier ist es eine Voraussetzung
    assert degree_match("Abgeschlossenes Bachelorstudium in einem unserer Studiengänge der Linguistik.", "ling")[0] == "own"


def test_the_quoted_passage_starts_with_a_whole_word():
    text = "Wir suchen für unser großartiges und außergewöhnlich freundliches Redaktionsteam in Leinfelden Menschen mit Studium der Germanistik"
    kind, proof = degree_match(text, "ling")
    assert kind == "near" and proof.split()[0] in text.split()


@pytest.mark.parametrize("text, kind", [
    # Anzeigen vom 23.12.2026, die falsch oder gar nicht eingeordnet waren
    ("abgeschlossenes Hochschulstudium in einem relevanten Fachgebiet", "any"),
    ("This is a 360-degree marketing role where you will have exposure to all channels of marketing", ""),
    ("Eine Ausbildung oder ein Studium im Marketing ist kein Muss", ""),
    ("Erste Erfahrung mit Dreh und Schnitt, egal ob im Job, Studium oder am eigenen Kanal", ""),
    ("Profil: Master in Germanistik", "near"),
    ("Master 1 ou 2 en droit social, droit du travail ou relations sociales", "other"),
    ("Titulaire à minima d'une Licence d'Allemand, vous aurez comme mission de mettre en œuvre les apprentissages en allemand", "near"),
    ("Formación: Grado Universitario en Periodismo y Comunicación Audiovisual o áreas afines", "soft"),
    ("Je hebt een masterdiploma, idealiter met een economische achtergrond", "any"),
    ("Studium der Kulturwissenschaften oder eines verwandten Fachs von Vorteil, aber keine Voraussetzung", "near"),
    ("ein Studium für das Lehramt oder ein vergleichbares Studium im Fach Spanisch bestenfalls in Kombination mit Französisch erfolgreich absolviert", "near"),
    ("Master the codes, native features and formats of TikTok and Instagram", ""),
    ("Full clean driving licence is an advantage", ""),
])
def test_degree_phrases_from_december(text, kind):
    assert degree_match(text)[0] == kind


BAMF_AD = ("Ihr Profil Wir suchen Bewerbende mit einem abgeschlossenen (Fach-) Hochschulstudium auf mindestens Bachelorniveau. "
           "Als förderlich werden die Fachrichtungen Verwaltungs- und Rechtswissenschaften (u.a. Diplom-Juristinnen sowie -Juristen, "
           "Juristinnen und Juristen mit 1. Staatsexamen, Bachelor of Laws) betrachtet sowie optional die Fachrichtungen Politik-, "
           "Sozial- oder Wirtschaftswissenschaften. Sie verfügen über sehr gute Deutschkenntnisse.")


def test_bachelor_in_any_subject_is_enough():
    """BAMF, Entscheiderinnen und Entscheider in Stuttgart-Weilimdorf (23.12.2026): Die Stelle stand mit "Master" und
    "anderes Studium" da, obwohl jeder Bachelor reicht. Jura wird nur als förderlich genannt."""
    from hss_job_finder import requirements as req
    found = req.requirements(BAMF_AD)
    assert "Hochschulabschluss" in found and "Master/Staatsexamen" not in found
    assert degree_match(BAMF_AD)[0] == "any"


@pytest.mark.parametrize("text", [
    "Ihr Profil: abgeschlossenes Hochschulstudium (Master oder Diplom) der Germanistik.",
    "Voraussetzung ist ein Master oder das 1. Staatsexamen.",
])
def test_master_stays_required(text):
    from hss_job_finder import requirements as req
    assert "Master/Staatsexamen" in req.requirements(text)


def test_end_of_a_procedure_is_no_degree():
    """CeMAS (23.12.2026): "Abschluss des Bewerbungsverfahrens" im Datenschutzhinweis galt als fremdes Studium."""
    text = ("Abgeschlossenes Studium in einem relevanten Studiengang oder eine vergleichbare Ausbildung. Spätestens sechs Monate nach "
            "Abschluss des Bewerbungsverfahrens werden die von Ihnen übersendeten personenbezogenen Daten gelöscht.")
    assert degree_match(text)[0] == "any"
    assert degree_match("Mit Abschluss des Dienstvertrages beginnt die Probezeit.") == ("", "")
    assert degree_match("Abschluss des Studiums der Informatik")[0] == "other"


HANAU = ("Sie haben ein Hochschulstudium in einer relevanten Fachrichtung wie Museologie, Museumspädagogik oder Kunstpädagogik oder in einer Fachrichtung mit "
         "fachpädagogischem Schwerpunkt in Fächern wie Kunstgeschichte, Geschichte, Sprachwissenschaften, Kulturwissenschaften, Biologie, Physik, Informatik oder "
         "einer vergleichbaren Fachrichtung erfolgreich abgeschlossen. Sie verfügen über Praxiserfahrungen im Bereich Museumspädagogik.")


def test_long_lists_of_subjects_are_read_to_the_end():
    """Museen Hanau, 30.12.2026: "Sprachwissenschaften" stand hinter dem 190. Zeichen, deshalb fehlte die Stelle auf der Seite."""
    kind, evidence = degree_match(HANAU, "ling")
    assert kind == "own" and "Sprachwissenschaften" in evidence and len(evidence) <= 200
    assert degree_match(HANAU, "geo")[0] == "near"  # Kulturwissenschaften
    germanist = HANAU.replace("Sprachwissenschaften, Kulturwissenschaften", "Germanistik")
    assert degree_match(germanist, "ling")[0] == "near"


def test_the_list_ends_where_the_other_requirements_begin():
    text = ("Abgeschlossenes Studium der Betriebswirtschaft, des Marketings, der Wirtschaftsinformatik, des Handelsmanagements, der Volkswirtschaft, des "
            "Wirtschaftsrechts oder einer vergleichbaren Fachrichtung sowie mehrjährige Berufserfahrung in einer Agentur für Germanistik und Sprachwissenschaft")
    assert degree_match(text, "ling")[0] == "other"


@pytest.mark.parametrize("text, kind, firm", [
    # nur diese Fächer
    ("* Einschlägiger Hochschulabschluss in einem kommunikationswissenschaftlichen Bereich", "soft", ""),
    ("* Formation supérieure Bac+3 en communication, vous justifiez idéalement d'une première expérience", "soft", ""),
    ("* Sie verfügen über ein abgeschlossenes Hochschulstudium in Biologie, idealerweise auf Lehramt", "other", ""),
    ("* Du hast ein abgeschlossenes Studium der Medizin oder einer naturwissenschaftlichen Fachrichtung, idealerweise mit Promotion", "other", ""),
    # auch etwas Vergleichbares oder das Fach nur als Beispiel
    ("* Abgeschlossenes Studium im Bereich Marketing, Kommunikation, Medienmanagement oder eine vergleichbare Qualifikation", "soft", "similar"),
    ("* Bachelor's degree in Marketing, Business, or a related field", "other", "similar"),
    ("* Du hast ein abgeschlossenes Studium (z. B. Marketing, Medien oder BWL)", "soft", "similar"),
    ("* Titulación universitaria en Marketing, Publicidad, Comunicación, Periodismo, ADE o disciplinas afines", "soft", "similar"),
    ("* Hbo-opleiding in marketing, communicatie of een vergelijkbare richting", "soft", "similar"),
    # das Fach ist nur gewünscht
    ("* Abgeschlossenes Studium, idealerweise in Kommunikationswissenschaften, PR, Marketing oder einem vergleichbaren Bereich", "soft", "wish"),
    ("* Hochschulabschluss, vorzugsweise in den Bereichen Verwaltungswissenschaften oder Betriebswirtschaft", "other", "wish"),
    ("* Idealerweise ein Studium im Bereich Marketing, Medien, Kommunikation, Design", "soft", "wish"),
    ("* Master's degree, preferably in Business or Marketing", "other", "wish"),
    ("* Hbo werk- en denkniveau, bij voorkeur in marketing, communicatie of commerciële economie", "soft", "wish"),
    ("* Een opleiding in journalistiek, communicatie of marketing is mooi meegenomen, maar geen vereiste", "soft", "wish"),
    ("* Une formation en sciences de l'éducation, ingénierie pédagogique ou communication est un plus", "soft", "wish"),
    ("* Ein abgeschlossenes Hochschulstudium, am besten in Politik-, Wirtschafts- oder Kommunikationswissenschaften", "soft", "wish"),
    # Es geht auch ohne Studium
    ("* Abitur / abgeschlossene Ausbildung in einem Medienberuf / Studium im Bereich Medien", "soft", "similar"),
    ("* Sie haben ein Studium im Bereich Kommunikation/Medien abgeschlossen oder haben einschlägige redaktionelle Erfahrung", "soft", "similar"),
    # Das Volontariat dahinter ist ein anderer Punkt
    ("* Du hast ein medizinisches Studium abgeschlossen und verfügst optimalerweise über ein abgeschlossenes journalistisches Volontariat", "other", ""),
])
def test_how_firmly_a_subject_is_asked(text, kind, firm):
    found = degree_asked(text, "ling")
    assert (found[0], found[2]) == (kind, firm)
    assert degree_match(text, "ling") == found[:2]


@pytest.mark.parametrize("text", [
    "(Fach-)Hochschulstudium der Religionspädagogik oder Sozialpädagogik",
    "Studium der Sozialen Arbeit, Sozialpädagogik oder Heilpädagogik",
])
def test_social_pedagogy_is_a_foreign_subject(text):
    assert degree_match(text, "ling")[0] == "other"


@pytest.mark.parametrize("text", [
    "Je hebt hbo- of wo-werk- en denkniveau",
    "Je beschikt over een bachelordiploma (of gelijkwaardig) en 3 jaar relevante ervaring",
])
def test_dutch_and_is_no_subject(text):
    assert degree_match(text, "ling")[0] == "any"


def test_teaching_and_research_is_what_the_university_does():
    assert degree_match("Wir unterstützen die Universität in Forschung, Studium und Lehre sowie beim Transfer in Wirtschaft und Gesellschaft.", "ling")[0] == ""


@pytest.mark.parametrize("text", [
    "Abgeschlossenes Hochschulstudium in einem für die Tätigkeit relevanten Bereich",
    "abgeschlossenes Hochschulstudium (Master oder Uni-Diplom) in einer für die Tätigkeiten relevanten Studienrichtung",
])
def test_a_relevant_subject_is_no_certain_subject(text):
    assert degree_match(text, "ling")[0] == "any"


def test_what_a_university_offers_is_not_asked():
    assert degree_match("Das HPI bietet ein deutschlandweit einmaliges ingenieurwissenschaftliches Informatikstudium an.", "ling")[0] == ""
    assert degree_match("Das Bildungsangebot umfasst derzeit einen Bachelor- sowie zwei Masterstudiengänge im Bereich Psychologie.", "ling")[0] == ""


@pytest.mark.parametrize("text", [
    # International Office der FOM und der Universität zu Lübeck, 30.12.2026
    "Alle Bachelor- und Master-Abschlüsse der FOM sind sowohl staatlich als auch international anerkannt.",
    "Abschluss, Evaluation und Pflege von Kooperationsverträgen sowie fachkundige Beratung von Hochschullehrenden",
    "oder einen Abschluss des Verwaltungslehrganges I",
])
def test_degrees_of_the_school_and_contracts_are_not_a_demand(text):
    assert degree_match(text, "ling") == ("", "")


@pytest.mark.parametrize("text, kind", [
    # Auswertung Wehrtechnik, Bundesverwaltungsamt
    ("• ein abgeschlossenes Hochschulstudium (Bachelor/Dipl. FH) aus den Studienfächern:\n• Chemie-Ingenieurwesen/Chemieverfahrenstechnik\n• Chemie\n• Biochemie\n"
     "• nachgewiesene gute Englischkenntnisse", "other"),
    # OSINT-Recherche, Verfassungsschutz Niedersachsen: Der Einschub zwischen den Strichen beendet den Satz nicht
    ("Bewerben können sich Personen, mit einem erfolgreich abgeschlossenen Studiengang – Bachelorgrad oder Diplom (FH) – in\n\n* Verwaltungswissenschaften,\n* Politikwissenschaften oder\n"
     "* Sozialwissenschaften.\n\n**Darüber hinaus erfüllen Sie folgende Voraussetzungen:**", "soft"),
    # Volontariate in Museen
    ("Einen Master, Magister oder ein Universitätsdiplom in\n\n* Sprachwissenschaften\n* Germanistik und germanische Gegenwartssprachen\n\nWorauf es uns noch ankommt", "own"),
    ("ein abgeschlossener wissenschaftlicher Hochschulabschluss (Master oder Diplom) der\nKonservierung/\nRestaurierung, der nicht wesentlich länger", "other"),
    ("Erfolgreich abgeschlossenes Studium (Bachelor) der Fachrichtungen\n* Romanistik\n* Anglistik", "near"),
    # Die Punkte darunter sind keine Fächer
    ("abgeschlossenes Hochschulstudium\n* Chemische Grundkenntnisse\n* Führerschein", "any"),
    ("Studium im jeweiligen Fachbereich\n* Erfahrung mit Software\n* Teamfähigkeit", "any"),
])
def test_subjects_listed_below_the_sentence(text, kind):
    assert degree_match(text, "ling")[0] == kind


def test_the_proof_names_the_subjects_from_the_list():
    kind, proof = degree_match("• ein abgeschlossenes Hochschulstudium (Bachelor/Dipl. FH) aus den Studienfächern:\n• Chemie-Ingenieurwesen\n• Chemie\n• nachgewiesene gute Englischkenntnisse", "ling")
    assert "Chemie-Ingenieurwesen, Chemie" in proof


@pytest.mark.parametrize("text", [
    "Vous diffusez les contenus sur l'intranet et la plateforme de formation en ligne.",
    "Veille et coordination des plannings de formation en lien avec les formateurs",
    "Déploiement de la formation en alternance et de la formation en présentiel",
])
def test_french_courses_are_no_degree(text):
    assert degree_match(text, "ling")[0] == ""


def test_french_degrees_stay():
    assert degree_match("Vous avez une formation en linguistique ou en FLE", "ling")[0] == "own"
    assert degree_match("Formation en communication", "ling")[0] == "soft"


@pytest.mark.parametrize("text, kind", [
    # Volontariat im Kultusministerium Baden-Württemberg, 30.12.2026: Das Fach ist offen, journalistisch ist nur die Erfahrung
    ("Wir erwarten ein abgeschlossenes Hochschulstudium, journalistische Erfahrungen durch Praktika oder die Mitarbeit in Redaktionen", "any"),
    ("* Abgeschlossenes Studium und erste Erfahrung im Marketing", "any"),
    ("* Abgeschlossenes Hochschulstudium sowie sehr gute Kenntnisse der Medienlandschaft", "any"),
    ("* Bachelor's degree or equivalent experience in marketing", "any"),
    ("* Studium im Bereich Kommunikation, Journalismus oder Erfahrung im Marketing", "soft"),
    ("* Abgeschlossenes Studium der Betriebswirtschaft und Erfahrung in der Kommunikation", "other"),
    ("* Studium der Germanistik mit guten Kenntnissen in der Linguistik", "near"),
    ("* Hochschulabschluss und Zusatzqualifikation Deutsch als Fremdsprache", "own"),
])
def test_what_follows_as_experience_is_no_subject(text, kind):
    assert degree_match(text, "ling")[0] == kind


@pytest.mark.parametrize("text, kind", [
    # Fettdruck in der Anzeige, 30.12.2026
    ("De formation **BTS, DUT, BUT ou Licence professionnelle** en **mécanique, électronique, ou pyrotechnie**, vous avez une expérience", "other"),
    ("Ausbildung zum technischen Redakteur oder ein entsprechendes Studium (Universität/FH)- alternativ mehrjährige Erfahrung", "soft"),
    ("Issu(e) d’une formation supérieure type école de commerce, vous avez une première expérience", "other"),
    ("Titulación en Periodismo o experiencia similar", "soft"),
])
def test_subjects_in_other_forms(text, kind):
    assert degree_match(text, "ling")[0] == kind


def test_running_text_ends_the_subject_at_the_next_demand():
    """Fließtext ohne Satzzeichen: Die Fremdsprache weit hinten ist kein Studienfach (Volontariat beim ifa, 30.12.2026)."""
    text = ("Was Sie mitbringen Abgeschlossenes Hochschulstudium Lust auf zeitgenössische journalistische Formate und Kommunikationsformen im internationalen Kontext Journalistische Erfahrungen "
            "durch Praktika oder eigene Kanäle Sehr gute Deutschkenntnisse sowie mindestens eine weitere Fremdsprache Auslandserfahrung")
    assert degree_match(text, "ling")[0] != "near"


@pytest.mark.parametrize("text, kind", [
    ("Marketing strategies targeting international degree students and dual degree programmes", ""),
    ("Teilzeit nach Abschluss der Ausbildung möglich", ""),
    ("* Sie haben ein Studium / eine Ausbildung mit kaufmännischem, sprachlichem oder touristischem Hintergrund", "near"),
    ("* Relevanter Hochschulabschluss mit sprachlichem und/oder didaktischem Anteil", "near"),
    ("* Abgeschlossenes Studium und sprachliches Geschick", "any"),
])
def test_more_readings_from_december(text, kind):
    assert degree_match(text, "ling")[0] == kind


def test_the_proof_ends_with_a_whole_word():
    text = ("* Abgeschlossenes Studium im Bereich Marketing, Wirtschaftskommunikation, Unternehmenskommunikation, Medienwirtschaft, Betriebswirtschaftslehre, Veranstaltungsmanagement, "
            "Tourismusmanagement, Eventmanagement, Kommunikationsdesign und Mediengestaltung")
    proof = degree_match(text, "ling")[1]
    assert len(proof) <= 200 and proof.split()[-1].strip(",") in text.replace(",", " ").split()


@pytest.mark.parametrize("text, kind", [
    # Prüfungsämter und Studienbüros, 30.12.2026: Bachelor und Master sind dort der Gegenstand der Arbeit
    ("• Betreuung und Pflege der Homepage sowie der Social-Media-Kanäle der Studienrichtung", ""),
    ("• Unterstützung der Lehrenden in Zusammenarbeit mit dem International Office, sowie bei Bachelor- und Masterangelegenheiten (z. B. Zulassungen und Abgabe von Abschlussarbeiten)", ""),
    ("Sie bearbeiten Bachelor- und Masterprüfungsangelegenheiten, indem Sie Bescheide und Abschlussunterlagen erstellen", ""),
    ("• Beratung der Studierenden bis zum erfolgreichen Studienabschluss", ""),
    # Hinweis zu ausländischen Zeugnissen
    ("Sollten Sie Hochschulabschlüsse außerhalb der EU absolviert haben, reichen Sie bitte die deutsche Übersetzung und die Bewertung der Zentralstelle für ausländisches Bildungswesen (ZAB) ein.", ""),
    ("Bei ausländischem Hochschulabschluss bitten wir um Vorlage der Feststellung der Vergleichbarkeit durch die ZAB.", ""),
    # verlangt
    ("• abgeschlossenes Studium (bei ausländischen Abschlüssen mit Anerkennung durch die ZAB) der Germanistik", "near"),
    ("• Abgeschlossenes Bachelor- oder Masterstudium der Linguistik", "own"),
    ("Sie betreuen gern Studierende. Sie haben ein Studium der Betriebswirtschaft abgeschlossen", "other"),
    # Bibliothekswesen ist ein eigener Beruf
    ("• Abgeschlossenes Hochschulstudium (Bachelor) im Bereich der Bibliotheks- oder Informationswissenschaften, oder vergleichbare Qualifikation", "other"),
])
def test_the_work_itself_is_no_degree_asked(text, kind):
    assert degree_match(text, "ling")[0] == kind


@pytest.mark.parametrize("text, kind", [
    # ibis acam und ein Verlag, 30.12.2026
    ("Du bist: Studienabsolvent*in oder Student*in im Bereich Lehramt Deutsch/ Germanistik /Deutsch als Fremdsprache, oder eines neuphilologischen Studiums", "own"),
    ("* Absolvent:in eines Studiums, zum Beispiel in Kommunikationswissenschaften, Publizistik oder Geisteswissenschaften", "near"),
    ("* Hochschulabsolvent/in der Betriebswirtschaft", "other"),
    ("* Du nimmst Testimonials von Schülern, Absolventen und Dozenten auf", ""),
])
def test_graduates_have_a_degree(text, kind):
    assert degree_match(text, "ling")[0] == kind


def test_technical_understanding_instead_of_a_degree():
    """Volontariat zum technischen Redakteur, 30.12.2026: Ein gutes technisches Verständnis genügt."""
    from hss_job_finder import requirements
    text = "• Du bist Diplom-Ingenieur (m/w/d), Naturwissenschaftler (m/w/d) oder Techniker (m/w/d) oder bringst ein gutes technisches Verständnis mit"
    assert degree_match(text, "ling")[0] != "other" or degree_asked(text, "ling")[2] in ("similar", "wish")
    assert "Master/Staatsexamen" not in requirements.requirements(text)
    assert "Master/Staatsexamen" in requirements.requirements("• Diplom oder Master in Germanistik und ein gutes technisches Verständnis")


def test_a_short_bachelor_and_a_list_of_services():
    from hss_job_finder import requirements
    # Heidelberger Pädagogium, 30.12.2026
    assert degree_match("Voraussetzungen:\n\n• Unterrichtserfahrung\n• Mindestens BA", "ling")[0] == "any"
    assert "Hochschulabschluss" in requirements.requirements("• Mindestens BA")
    assert "Hochschulabschluss" not in requirements.requirements("Die BA vermittelt mindestens 200 Stellen")
    # Ein Institut beschreibt seine Verwaltung
    assert degree_match("Die Geschäftsstelle bietet Dienstleistungen wie Finanzen, Personal, Hausangelegenheiten, EDV, Studium, Bibliothek, Öffentlichkeitsarbeit "
                        "und Internationales des Geographischen Instituts", "ling")[0] == ""
