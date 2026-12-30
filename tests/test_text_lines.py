"""Anzeigentexte behalten ihre Zeilen und Listenpunkte. Ohne sie verschmelzen die Anforderungen einer Liste zu einem Satz, und ein
"wünschenswert" gilt für den falschen Punkt."""
from bs4 import BeautifulSoup

from hss_job_finder import details, facts, qualifications, requirements as req
from hss_job_finder.markup import block_text
from hss_job_finder.model import Job, normalize_lines

AD = """<html><body><main><h1>Lehrkraft <b>DaF</b></h1><h2>Ihr Profil</h2>
<ul><li>Abgeschlossenes Studium der
   Germanistik</li><li><p>Zulassung für <strong>Alphabetisierungskurse</strong></p></li><li>BSK-Zulassung wünschenswert</li></ul>
<p>Bewerbungsfrist:<br>15.01.2027</p><table><tr><td>Beginn</td><td>01.02.2027</td></tr><tr><td>Ort</td><td>Köln</td></tr></table>
<dl><dt>Umfang</dt><dd>20 Stunden</dd></dl><!-- weg --></main></body></html>"""


def test_blocks_and_list_items_become_lines():
    text = block_text(BeautifulSoup(AD, "lxml").main)
    assert text.split("\n") == [
        "Lehrkraft DaF", "", "Ihr Profil", "", "• Abgeschlossenes Studium der Germanistik", "• Zulassung für Alphabetisierungskurse",
        "• BSK-Zulassung wünschenswert", "", "Bewerbungsfrist:", "15.01.2027", "", "Beginn 01.02.2027", "", "Ort Köln", "", "Umfang 20 Stunden"]


def test_plain_text_keeps_its_lines_and_gets_one_kind_of_bullet():
    assert normalize_lines("Ihr Profil:\r\n- Studium  der Germanistik\n– Erfahrung\n * Teamgeist\n\n\n\nWir bieten:\n·  Obst\n➢ Kaffee") == (
        "Ihr Profil:\n• Studium der Germanistik\n• Erfahrung\n• Teamgeist\n\nWir bieten:\n• Obst\n• Kaffee")
    assert normalize_lines("  ") == ""


def test_the_page_text_has_lines_but_the_dates_are_read_from_the_whole_text():
    s = Job(source="Seiten", title="Lehrkraft DaF", url="https://example.org/1", areas=["daf"])
    text = details.page_text(s, AD)
    assert "• Zulassung für Alphabetisierungskurse\n" in text
    facts.from_text(s, text, True)
    assert "Zulassung Alphabetisierung" in s.requirements
    assert "Zulassung Berufssprachkurse" not in s.requirements
    assert s.deadline == "2027-01-15"


def test_job_posting_data_keeps_the_lines():
    item = {"@type": "JobPosting", "description": "&lt;p&gt;Profil&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Studium&lt;/li&gt;&lt;li&gt;Humor&lt;/li&gt;&lt;/ul&gt;"}
    assert details.page_facts(item)["text"] == "Profil\n\n• Studium\n• Humor"
    assert details.page_facts({"@type": "JobPosting", "description": "Profil\n- Studium\n- Humor"})["text"] == "Profil\n• Studium\n• Humor"


def test_employment_agency_text_keeps_the_lines():
    class Answer:
        def json(self):
            return {"stellenangebotsBeschreibung": "Ihr Profil:\n- BAMF-Zulassung für Berufssprachkurse\n- Alpha-Zulassung wünschenswert"}

    class Net:
        def get(self, *a, **k):
            return Answer()
    text = details.ba_text(Net(), "https://www.arbeitsagentur.de/jobsuche/jobdetail/1-2-S")
    assert text == "Ihr Profil:\n• BAMF-Zulassung für Berufssprachkurse\n• Alpha-Zulassung wünschenswert"
    assert list(qualifications.asked(text)) == ["Zulassung Berufssprachkurse"]


def test_a_broken_line_goes_on():
    assert list(qualifications.asked("Sie haben eine abgeschlossene\nkaufmännische Ausbildung oder\nein Studium der Germanistik.")) == []


def page_with(**fields):
    description = "<p>Wir suchen Verstärkung für unser Team in Stuttgart.</p><ul><li>Texte schreiben</li><li>Texte prüfen</li></ul>"
    return details.page_facts({"@type": "JobPosting", "description": fields.pop("description", description), **fields})["text"]


def test_requirements_in_the_page_data_are_read():
    """schema.org nennt Abschluss und Erfahrung auch in eigenen Feldern. Manche Seiten haben das Profil nur dort."""
    own_field = page_with(qualifications="<ul><li>Abgeschlossenes Studium der Germanistik</li><li>Mindestens 3 Jahre Berufserfahrung</li></ul>")
    assert "• Abgeschlossenes Studium der Germanistik" in own_field and own_field.startswith("Wir suchen Verstärkung")
    text = page_with(educationRequirements={"@type": "EducationalOccupationalCredential", "credentialCategory": "postgraduate degree"},
                     experienceRequirements={"@type": "OccupationalExperienceRequirements", "monthsOfExperience": "36"})
    asked = req.requirements(text)
    assert "Master/Staatsexamen" in asked and "3 Jahre Erfahrung" in asked
    assert "Hochschulabschluss" in req.requirements(page_with(educationRequirements={"credentialCategory": ["postgraduate degree", "bachelor degree"]}))
    assert "Master/Staatsexamen" not in req.requirements(page_with(educationRequirements={"credentialCategory": ["postgraduate degree", "bachelor degree"]}))


def test_the_ad_text_wins_over_the_page_data():
    ad = "<p>Abgeschlossenes Studium (Bachelor).</p><p>Berufseinsteiger ohne Erfahrung sind willkommen.</p>"
    text = page_with(description=ad, educationRequirements={"credentialCategory": "postgraduate degree"}, experienceRequirements={"monthsOfExperience": 60},
                     qualifications="Abgeschlossenes Studium (Bachelor).")
    assert "Master" not in text and "5 Jahre" not in text and text.count("Bachelor") == 1
    # leere und unbrauchbare Angaben ändern nichts
    assert page_with(experienceRequirements={"monthsOfExperience": 0}, educationRequirements="no requirements") == page_with()


def test_the_proof_is_the_sentence_that_asks_for_it():
    """Die Textstelle steht auf der Seite neben dem, was fehlt. Bis zum 30.12.2026 waren es je 60 Zeichen davor und danach, quer durch die Liste."""
    text = "Ihr Profil\n\n• Abgeschlossenes Masterstudium der Linguistik\n• Führerschein der Klasse B\n• " + "Sehr lange Aufzählung, " * 15 + "gültige Prüferlizenz telc, " + "und noch mehr, " * 15
    found = req.findings(text)
    assert found["Master/Staatsexamen"] == "Abgeschlossenes Masterstudium der Linguistik" and found["Führerschein"] == "Führerschein der Klasse B"
    licence = qualifications.asked(text)["Prüferlizenz"]
    assert "gültige Prüferlizenz telc" in licence and len(licence) <= 200


def test_items_with_empty_lines_between_them_are_one_list():
    """EURES liefert jeden Listenpunkt als eigene Liste (30.12.2026)."""
    from hss_job_finder.model import normalize_lines
    assert normalize_lines("Profil:\n\n• a\n\n\n• b\n\n- c\n\nWir bieten:\n\n• d") == "Profil:\n\n• a\n• b\n• c\n\nWir bieten:\n\n• d"
