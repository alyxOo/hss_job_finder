"""Vorgabe vom 20.12.2026: keine Stellen, die ein Lehramt (Lehrbefähigung) verlangen."""
import pytest
from helpers import *  # noqa: F401,F403

from hss_job_finder import highlights, rules


def _drop():
    return next(f for m, f in rules.exclusions({"exclude_teaching_license": True}) if "Lehramt" in m)


def job(title, description="", requirements=(), country="", source="x", areas=("daf",)):
    s = Job(source=source, title=title, url="u", country=country, description=description)
    s.requirements = list(requirements)
    s.areas = list(areas)
    return s


@pytest.mark.parametrize("s", [
    job("Docent Duits", requirements=["Lehramt/Lehrbefähigung"]),
    job("Lehrer/in für Deutsch (m/w/d) (Lehrer/in - Gymnasien)"),
    job("Docent Duits 2e graads", country="Niederlande"),
    job("Docent Duits", "Voor onze school voor vmbo, havo en vwo zoeken wij een docent Duits.", country="Niederlande"),
    job("Leraar Duits schooljaar 2026-2027", "Secundair onderwijs, tweede graad.", country="Belgien"),
    # EURES, 20.12.2026
    job("Docent Duits", "Ben jij klaar om jouw enthousiasme over te brengen op scholieren? Je neemt leerlingen mee.",
        country="Niederlande"),
    job("Leraar Duits (4u - vervanging tot 30/6)", "Onze school vindt het belangrijk.", country="Belgien"),
    # Durchsicht 21.12.2026: allgemeinbildende Schulen, die das Muster noch nicht kannte
    job("Lehrkraft (m/w/d) Deutsch oder Englisch mit geisteswissenschaftlichem Beifach"),
    job("Lehrkraft für Deutsch und/oder Gesellschaftslehre (m/w/d) -5500-"),
    job("Lehrer/-in Deutsch und Englisch, 30-83%"),
    job("Lehrkraft für Deutsch - Stadtteilschule"),
])
def test_dropped(s):
    assert _drop()(s)


def test_school_employer_or_authority():
    a = job("Lehrkraft (m/w/d) Deutsch oder Englisch")
    a.employer = "Annette von Rantzau Gemeinschaftsschule"
    b = job("Lehrkraft (m, w, d) Deutsch, Sport, Arbeitslehre")
    b.employer = "Staatliches Schulamt Cottbus"
    c = job("Lehrkraft (m/w/d) für das Fach Deutsch")
    c.employer = "Schloss-Schule Kirchberg gGmbH"
    assert _drop()(a) and _drop()(b) and _drop()(c)
    for employer in ("Volkshochschule Mannheim", "Sprachschule Aktiv Düsseldorf", "Stiftung Universität Hildesheim"):
        d = job("Lehrkraft für Deutsch (m/w/d)")
        d.employer = employer
        assert not _drop()(d), employer


@pytest.mark.parametrize("s", [
    # DaF bleibt, auch wenn die Anzeige ein Lehramt nennt (Vorgabe 21.12.2026)
    job("Lehrkraft (m/w/d) in Integrationskursen mit BAMF-Zulassung", requirements=["Lehramt/Lehrbefähigung"]),
    job("Lehrer-in für Deutsch als Fremdsprache (DaF - DaZ) (7. - 12. Klasse)", requirements=["Lehramt/Lehrbefähigung"]),
    job("DaZ/DaF-Lehrkraft zum 1.Aug 2027", requirements=["Lehramt/Lehrbefähigung"]),
    # Berufliche Schulen und Assistenzstellen setzen kein Lehramt voraus, außer die Anzeige sagt es
    job("Deutschlehrkraft (m/w/d) für die Berufsfachschule Pflege"),
    job("Lehrkraft / Dozent (m/w/d) für Deutsch - Fachschule Sozialwesen (6 Std./Woche)"),
    job("Teaching Assistant / Educator for Secondary School in Germany"),
    job("Deutschassistent*in an thailändischen Sekundarschulen"),
    job("Lehrkraft (m/w/d) Deutsch, auch Quereinsteiger"),
    job("Redakteur (m/w/d) für die Fächer Politik, Wirtschaft, Gesellschaftslehre", areas=("media",)),
])
def test_kept_daf_vocational_assistants(s):
    assert not _drop()(s)


@pytest.mark.parametrize("s", [
    job("Deutschtrainer / Docent Duits (Den Haag, Rotterdam, Amsterdam)", country="Niederlande", source="Berlitz Niederlande"),
    job("DaF-Lehrkraft Integrationskurs"),
    job("Deutschlehrer*in (DaF/DaZ) für die Schulstufen 7-9", country="Österreich"),
    job("Docent Duits", "Taalinstituut voor volwassenen, zakelijke cursussen.", country="Niederlande"),
])
def test_kept(s):
    assert not _drop()(s)


def test_school_as_employer():
    s = job("Leraar Duits (4u)", country="Belgien")
    s.employer = "Scholen Da Vinci"
    assert _drop()(s)
    b = job("Docent Duits (ZZP) - Den Haag", country="Niederlande")
    b.employer = "Berlitz Schools of Languages B.V."
    assert not _drop()(b)


def test_switch_is_on_in_config():
    import yaml
    from pathlib import Path
    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.yaml").read_text(encoding="utf-8"))
    assert cfg.get("exclude_teaching_license") is True


def test_school_in_ad_text_is_remembered_as_requirement():
    """Aus dem Anzeigentext erkannt, damit es auch in Läufen ohne Text (Merkzettel) gilt."""
    from hss_job_finder import facts
    s = job("Docent Duits", country="Niederlande")
    facts.from_text(s, "Onze scholengemeenschap voor havo en vwo zoekt een docent Duits.", True)
    assert "Lehramt/Lehrbefähigung" in s.requirements


def test_classes_for_newcomers_depend_on_the_ad():
    """Willkommens- und Vorbereitungsklassen suchen oft auch Lehrkräfte ohne Lehramt. Hier zählt nur, was die Anzeige verlangt, nicht
    dass eine Schule oder ein Schulamt sucht (23.12.2026)."""
    for title, employer in (("Lehrkräfte für Willkommensklassen (berlinweit)", "Senatsverwaltung für Bildung, Jugend und Familie"),
                            ("Lehrkraft für die Vorbereitungsklasse (VKL)", "Staatliches Schulamt Stuttgart"), ("Lehrkraft (m/w/d) VABO", "Freie Schule Esslingen")):
        open_to_all, strict = job(title), job(title, requirements=["Lehramt/Lehrbefähigung"])
        open_to_all.employer = strict.employer = employer
        assert not _drop()(open_to_all), title
        assert _drop()(strict), title


@pytest.mark.parametrize("title, employer, needed", [
    # EURES in den übrigen EU-Ländern (28.12.2026): allgemeinbildende Schulen und private Sprachschulen nebeneinander
    ("Učitel/ka němčiny", "Gymnázium Jana Keplera, Praha 6", True), ("Učiteľ nemeckého jazyka", "Základná škola s materskou školou", True),
    ("Nauczyciel języka niemieckiego", "Szkoła Podstawowa nr 5 w Opolu", True), ("Német nyelvtanár", "Petőfi Sándor Általános Iskola", True),
    ("Profesor limba germană", "Liceul Teoretic German", True),
    ("LEKTOR/-KA NĚMČINY", "ABECEDA s.r.o.", False), ("NAUCZYCIEL JĘZYKA NIEMIECKIEGO (K,M)", "SZKOŁA ESPERO Magdalena SZYKUŁA", False),
    ("Lektor języka niemieckiego (K/M)", "Centrum Języków Obcych", False), ("PROFESOR DE ALEMAN EN ACADEMIA", "", False),
    # In Frankreich vertreten auch Lehrkräfte ohne Staatsprüfung an Schulen
    ("Professeur d'allemand", "Lycée Saint-Joseph", False),
])
def test_schools_and_language_schools_abroad(title, employer, needed):
    assert highlights.needs_teaching_license(Job(source="EURES", title=title, url="u", employer=employer, areas=["daf"])) == needed


@pytest.mark.parametrize("title, employer, requirements, needed", [
    # Durchsicht aller 105 gestrichenen Stellen am 28.12.2026. Schulbuchverlage suchen Redaktionen, keine Lehrkräfte
    ("Redakteur (m/w/d) Grundschule", "Dr. Josef Raabe Verlags-GmbH", (), False), ("Werkstudent*in (m/w/d) Redaktion Mathematik Grundschule", "Cornelsen", (), False),
    ("Autor:in Lehrwerke Deutsch Sekundarstufe I", "Klett", (), False), ("Volontariat Redaktion Gymnasium (m/w/d)", "Westermann", (), False),
    ("Redakteur (m/w/d) Grundschule", "Verlag", ("Lehramt/Lehrbefähigung",), True),  # die Anzeige verlangt es selbst
    ("Lehrkraft Grundschule und Redaktion Schülerzeitung", "", (), True),
    # Deutschkurse für Erwachsene sind DaF, auch ohne das Wort
    ("Deutsch-Trainer_innen", "ZIB Training", ("Lehramt/Lehrbefähigung",), False), ("Deutschtrainer (m/w/d)", "", ("Lehramt/Lehrbefähigung",), False),
    ("Kursleitung Deutsch A1 bis B1", "", ("Lehramt/Lehrbefähigung",), False), ("Sprachtrainer/in Deutsch", "", ("Lehramt/Lehrbefähigung",), False),
    ("Deutschlehrer 5. -12. Klasse", "", ("Lehramt/Lehrbefähigung",), True), ("Lehrkraft für Deutsch", "Akademie für Kommunikation", ("Lehramt/Lehrbefähigung",), True),
])
def test_publishers_and_courses_for_adults(title, employer, requirements, needed):
    s = Job(source="x", title=title, url="u", employer=employer, areas=["daf"], requirements=list(requirements))
    assert highlights.needs_teaching_license(s) == needed


ZIB = ("Ihr Anforderungsprofil * abgeschlossenes Universitätsstudium aus den Bereichen: * Deutsche Philologie (Germanistik) oder lebende Fremdsprache mit Mutter- bzw. "
       "Erstsprache Deutsch * Lehramtsstudium für Deutsch oder Lehramtsstudium lebende Fremdsprache (z.B. Englisch, Französisch) mit Mutter- bzw. Erstsprache Deutsch "
       "* Studium Translationswissenschaft bzw. Übersetzen und Dolmetschen * Deutsch als Fremdsprache bzw. Deutsch als Zweitsprache * Sprachwissenschaft oder "
       "* Sprachtrainer_innenausbildung (mind. 150 Gesamtstunden)")


@pytest.mark.parametrize("text, needed", [
    (ZIB, False),  # Trainings für Deutsch in Wien (EURES, 28.12.2026): Eine Sprachwissenschaft genügt
    (ZIB.replace(" * ", "\n\n• "), False),  # EURES liefert jeden Punkt als eigene Liste (30.12.2026)
    ("Abgeschlossenes Studium aus den Bereichen:\n\n• Germanistik\n\noder\n\n• Lehramtsstudium Deutsch", False),
    ("Abgeschlossenes Studium aus den Bereichen:\n\n• Germanistik\n\nAußerdem:\n\n• Lehramtsstudium Deutsch", True),
    ("• abgeschlossenes Hochschulstudium und die Lehrberechtigung für die Sekundarstufe II", True),  # Kanton Thurgau
    ("• Studium der deutschen Sprachwissenschaft und vorzugsweise in Ausbildung für das Lehrdiplom für Maturitätsschulen", False),  # Kanton Zürich
    # Lernstudio Wattenscheid, für die Nachhilfe auf derselben Seite
    ("Egal ob du dich im Lehramtsstudium bzw. im Studium der Erziehungswissenschaften befindest oder dein Studium gerade abgeschlossen hast", False),
    # Flying Teachers, Unterricht in einer Haftanstalt
    ("• Abgeschlossenes Lehramtsstudium oder Masterabschluss bevorzugt; Bewerbungen mit Bachelorabschluss sind ebenfalls willkommen", False),
    ("Ihr Profil: abgeschlossenes Studium in einem der folgenden Bereiche: • Germanistik • Lehramtsstudium Deutsch • Linguistik", False),
    ("Ihr Profil: ein Abschluss aus den Bereichen Germanistik oder DaF und • Lehramtsstudium Deutsch • Unterrichtserfahrung", True),
    ("Voraussetzung: abgeschlossenes Lehramtsstudium mit dem Fach Deutsch", True),
    ("Das Bibliotheksreferendariat dauert zwei Jahre.", False), ("Abgeschlossenes Referendariat", True),
])
def test_one_of_several_degrees_is_no_requirement(text, needed):
    from hss_job_finder import requirements as req
    assert ("Lehramt/Lehrbefähigung" in req.findings(text)) == needed


@pytest.mark.parametrize("text, needed", [
    # Italien und Spanien, 30.12.2026
    ("Docente di tedesco in possesso dell’idoneità all’insegnamento per le classi di concorso seguenti: Tedesco (A24)", True),
    ("Si richiede abilitazione all'insegnamento", True),
    ("Imprescindible: Máster de Profesorado", True),
    ("Esperienza nell'insegnamento della lingua tedesca", False),
])
def test_teaching_license_in_italy_and_spain(text, needed):
    from hss_job_finder import requirements as req
    assert ("Lehramt/Lehrbefähigung" in req.findings(text)) == needed


def test_student_help_with_a_short_word_needs_enrollment():
    from hss_job_finder import highlights
    assert highlights.ENROLLMENT in highlights.hurdles(job("Stud. Aushilfe (w/m/d) zur Unterstützung im Referat Verbandskommunikation"), {})


@pytest.mark.parametrize("text, needed", [
    # Schulen im Ausland, 30.12.2026: "or equivalent" meint eine andere Lehrbefähigung, keinen anderen Weg
    ("• Hold a BEd or Bachelors degree with PGCE / PGDE or equivalent", True),
    ("• A recognised teaching qualification (e.g., Bachelor of Education, PGCE, Master's in Education, or Swiss equivalent) with specialisation in German.", True),
    ("• Valid teaching qualification and license (German state teaching qualification, or PGCE/QTS equivalent)", True),
    ("A relevant academic degree and a PGCE or equivalent recognised teaching qualification.", True),
    ("• CELTA, PGCE or an equivalent certificate in German as a foreign language", False),
    ("• A PGCE would be an advantage", False),
])
def test_british_teaching_qualification(text, needed):
    from hss_job_finder import requirements as req
    assert ("Lehramt/Lehrbefähigung" in req.findings(text)) == needed
