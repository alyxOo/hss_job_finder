"""Welches Studium eine Anzeige verlangt, gemessen am eigenen Abschluss (filters/degrees.py)."""
import pytest
from hss_job_finder.filters.degrees import degree_match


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
