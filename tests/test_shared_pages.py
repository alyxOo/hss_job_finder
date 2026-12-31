"""Anzeigen auf Karriereseiten und in PDFs behalten ihre Zeilen.

Am 30.12.2026 kamen 135 von 2531 Texten ohne Zeilen an, darunter die meisten Seiten von Sprachschulen. Ohne Listenpunkte machte ein
"wünschenswert" aus einem anderen Punkt aus einer Pflicht einen Wunsch (WIPA Essen).
"""
from datetime import date

import pytest
import yaml

from hss_job_finder import details, facts, rules
from hss_job_finder.model import Job
from hss_job_finder.sources import career_pages, pages

BSK = "Zulassung Berufssprachkurse"
WIPA = """<main><h2>Stellenangebote</h2><h3>Deutschdozenten (m/w/d) als Honorarkraft</h3><p><strong>Sie bringen mit:</strong></p>
  <ul><li>DaF/DaZ-Erfahrungen</li><li>ZQ Berufssprachkurse</li><li>wünschenswert sind Alpha-Erfahrungen</li></ul>
  <p>Abrechnung der BAMF-Kurse nach BAMF-Satz</p><!-- alt --><script>x()</script><h3>Jobcoach (m/w/d)</h3><p>Coaching nach AVGS</p></main>"""


def read(tmp_path, html, name="X"):
    path = tmp_path / "eine.yaml"
    path.write_text(yaml.safe_dump({"gruppe": {"country": "Deutschland", "pages": [{"name": name, "url": "https://x.de/jobs"}]}}, allow_unicode=True), encoding="utf-8")

    class Net:
        def text(self, url, **kw):
            return html
    return career_pages.search(Net(), {"file": path}, {}, ["daf", "linguistics"], today=date(2026, 12, 30))[0]


def test_a_job_on_a_shared_page_keeps_its_lines(tmp_path):
    job = next(s for s in read(tmp_path, WIPA) if s.title.startswith("Deutschdozenten"))
    assert job.description == ("Deutschdozenten (m/w/d) als Honorarkraft\n\nSie bringen mit:\n\n• DaF/DaZ-Erfahrungen\n• ZQ Berufssprachkurse\n"
                               "• wünschenswert sind Alpha-Erfahrungen\n\nAbrechnung der BAMF-Kurse nach BAMF-Satz")
    facts.from_text(job, job.description, True)
    assert BSK in job.requirements and "Zulassung Alphabetisierung" not in job.requirements


def test_a_search_for_teachers_in_the_running_text_keeps_its_lines():
    html = """<main><p>Unsere Schule besteht seit 1988.</p><p>Wir suchen Lehrkräfte für Integrationskurse.</p><p>Voraussetzungen:</p>
      <ul><li>BAMF-Zulassung</li><li>gerne mit Zulassung für Berufssprachkurse</li></ul><p>Bewerbung bis 15.01.2027</p></main>"""
    wanted = career_pages.wanted_in_text(html, "https://x.de/jobs", "X")
    assert wanted.title == "Lehrkräfte für Integrationskurse"
    assert wanted.description.endswith("Wir suchen Lehrkräfte für Integrationskurse.\n\nVoraussetzungen:\n\n• BAMF-Zulassung\n"
                                       "• gerne mit Zulassung für Berufssprachkurse\n\nBewerbung bis 15.01.2027")
    facts.from_text(wanted, wanted.description, True)
    assert "BAMF-Zulassung" in wanted.requirements and BSK not in wanted.requirements and wanted.deadline == "2027-01-15"


def test_the_excerpt_starts_and_ends_with_whole_lines():
    html = "<main>" + "".join(f"<p>Absatz {i} über unsere Schule und ihre Kurse.</p>" for i in range(40)) + \
           "<p>Wir suchen Lehrkräfte für Integrationskurse.</p>" + "".join(f"<p>Nachher {i} steht noch mehr Text auf dieser Seite.</p>" for i in range(200)) + "</main>"
    text = career_pages.wanted_in_text(html, "https://x.de/jobs", "X").description
    assert text.startswith("Absatz ") and "Absatz 10 " not in text and "Nachher 50 " in text and "Nachher 150 " not in text


def test_a_date_below_its_label_is_still_found():
    job = Job(source="Schule", title="Lehrkraft DaF", url="https://x.de/jobs#lehrkraft-daf", areas=["daf"])
    job.description = "Lehrkraft DaF\n\nBewerbungsfrist:\n\n15.01.2027"
    facts.from_text(job, job.description, True)
    assert job.deadline == "2027-01-15"


PDF = """Lehrkräfte auf Honorarbasis für Berufssprachkurse
Das Bildungswerk ist ein lebendiger Ort der Erwachsenenbildung und zählt mit rund 200 Mitarbei-
tenden zu den größten Trägern. Wir suchen ab sofort Verstärkung für Sprach-
und Integrationskurse.
Ihr Profil
• Abgeschlossenes Studium der Germanistik oder
eines verwandten Fachs
\uf0b7 idealerweise Erfahrung mit
Lernplattformen
•
Zulassung für Berufssprachkurse
Wir bieten Ihnen
- ein Honorar von 45 Euro
- Fortbildungen
Arbeitszeit: 20 Stunden
Bewerbungsfrist:
15.01.2027"""


def test_a_pdf_keeps_its_headings_and_lists():
    assert details.lines_of_pdf(PDF).split("\n") == [
        "Lehrkräfte auf Honorarbasis für Berufssprachkurse Das Bildungswerk ist ein lebendiger Ort der Erwachsenenbildung und zählt mit rund 200 Mitarbeitenden "
        "zu den größten Trägern. Wir suchen ab sofort Verstärkung für Sprach- und Integrationskurse.", "",
        "Ihr Profil", "", "• Abgeschlossenes Studium der Germanistik oder eines verwandten Fachs", "• idealerweise Erfahrung mit Lernplattformen",
        "• Zulassung für Berufssprachkurse", "", "Wir bieten Ihnen", "", "• ein Honorar von 45 Euro", "• Fortbildungen", "", "Arbeitszeit: 20 Stunden", "", "Bewerbungsfrist:", "", "15.01.2027"]


@pytest.mark.parametrize("text, lines", [
    # Das Ende eines Satzes ist keine Überschrift, auch wenn es kurz ist und "Profil" enthält
    ("Wir suchen eine Lehrkraft und freuen uns auf Ihr\naussagekräftiges Profil und Ihre Unterlagen\nper E-Mail.", 1),
    ("Sie haben ein Studium der Sprachwissenschaft,\nQualifikation in DaF und Freude am Unterricht.", 1),
    # ohne Aufzählungszeichen und Überschriften bleibt der Text in einem Stück
    ("Eine Zeile ohne Ende\nund ihre Fortsetzung\nund noch eine", 1),
    ("", 1),
])
def test_wrapped_lines_of_a_pdf_belong_together(text, lines):
    assert len(details.lines_of_pdf(text).split("\n")) == lines


def test_a_section_without_text_does_not_take_the_next_job(tmp_path):
    """Deuko Hannover, 30.12.2026: Unter der DaF-Stelle stand nichts, gleich dahinter fett gedruckt eine andere. Ihre Anforderungen galten für beide."""
    html = """<main><h2>Daf-/ DaZ-Lehrkraft mit BAMF-Zulassung</h2><p><strong>Jobcoach (m/w/d) für AVGS-Maßnahmen</strong></p>
      <p>Wir erwarten ein Studium der Psychologie mit Ausbildereignung (AEVO) und fundierte Erfahrung im Coaching.</p></main>"""
    job = next(s for s in read(tmp_path, html) if "DaZ-Lehrkraft" in s.title)
    assert job.description == ""


def test_a_search_in_the_running_text_ends_before_the_next_job():
    """Lernstudio Wattenscheid, 30.12.2026"""
    html = """<main><p>Für unsere Integrationskurse suchen wir Dozenten/innen (m/d/w) mit BAMF-Zulassung.</p><ul><li>Freude am Unterrichten</li></ul>
      <h3>Nachhilfelehrer (m/d/w) für alle Fächer</h3><p>Wer ein abgeschlossenes Lehramtsstudium hat, ist bei uns richtig.</p></main>"""
    wanted = career_pages.wanted_in_text(html, "https://x.de/jobs", "X")
    assert "Freude am Unterrichten" in wanted.description and "Lehramtsstudium" not in wanted.description


def test_the_own_title_repeated_in_the_text_is_no_next_job():
    text = "Lehrkraft Deutsch als Fremdsprache (m/w/d) - Festanstellung\n\nFür unsere Kurse\n\n• eine Kollegin (m/w/d) mit Humor\n\nBuchhalter (m/w/d)\n\nZahlen"
    assert pages.until_next_job(text, "Lehrkraft Deutsch als Fremdsprache (DaF) (m/w/d)") == (
        "Lehrkraft Deutsch als Fremdsprache (m/w/d) - Festanstellung\n\nFür unsere Kurse\n\n• eine Kollegin (m/w/d) mit Humor")


def test_a_search_in_the_running_text_ends_before_the_next_course():
    """VHS Ludwigsburg, 30.12.2026: Unter dem Kurs für Deutsch folgten Kursleitungen für Erzieherinnen, deren Nachweise galten für beide."""
    html = """<main><p>Aktuell suchen wir Kursleitungen für:</p><h3>Deutsch als Fremdsprache: Abendkurs ab Mitte September</h3>
      <p>Wir suchen engagierte Lehrkräfte für Integrationskurse.</p><h3>Wir erwarten:</h3><ul><li>Lehrerfahrung in der Erwachsenenbildung</li></ul>
      <h3>Kursleitungen auf Honorarbasis für Sozialpädagogische Assistenz und staatlich anerkannte Erzieher*innen gesucht</h3><p>Ausbildung als Erzieher*in</p></main>"""
    text = career_pages.wanted_in_text(html, "https://x.de/jobs", "X").description
    assert "Wir erwarten:\n\n• Lehrerfahrung in der Erwachsenenbildung" in text and "Erzieher" not in text and "\x02" not in text


def test_the_next_job_may_have_the_same_role():
    """VHS Witten, 30.12.2026"""
    text = "Honorarkräften (w/m/d) für die berufsbezogene Sprachförderung\n\nSie bringen mit\n\nHonorarkräfte (m/w/d) ausbildungsbegleitende Nachhilfe\n\nBerufsausbildung"
    assert pages.until_next_job(text, "Honorarkräften (w/m/d) für die berufsbezogene Sprachförderung").endswith("Sie bringen mit")
    assert pages.until_next_job("Lehrkräfte (m/w/d) gesucht\n\nText", "Lehrkräfte gesucht!") == "Lehrkräfte (m/w/d) gesucht\n\nText"


HU_CARD = """<div class="job-list-item py-5"> <a class="text-dark" title="Stellenausschreibung öffnen: {title} - ab 01.04.2027 - Studentische Beschäftigte bei Institut für Anglistik und Amerikanistik" aria-label="Stellenausschreibung öffnen: {title}" href="/universitaet/arbeiten-an-der-hu/stellenangebote/details/{n}">
<div><span class="badge text-bg-info">Studentische Beschäftigte</span>{badge}</div> <h3 class="headline-scala mb-0"> {title} </h3> <p class="list-item-subtitle"> <strong>ab 01.04.2027</strong> </p>
<div><div>Sprach- und literaturwissenschaftliche Fakultät</div> Institut für Anglistik und Amerikanistik</div> <div><strong class="deadline-text">Bewerbungsfrist:</strong> 13.01.2027 </div> </a> </div>"""


def test_the_heading_of_a_card_names_the_job_without_date_and_institute():
    """HU Berlin (31.12.2026): Das title-Attribut nennt hinter dem Titel noch Beginn, Rubrik und Institut, die Überschrift nur den Titel."""
    titles = ["Studentische:r Beschäftigte:r im Fachgebiet Englische Sprachwissenschaft (Empirie)", "Lektorat Deutsch als Fremdsprache (m/w/d)"]
    badge = '<span class="badge text-bg-warning">nur für HU-Mitarbeitende</span>'
    html = "<html><body>" + "".join(HU_CARD.format(title=t, n=i, badge=badge if i else "") for i, t in enumerate(titles)) + "</body></html>"
    found = pages.jobs_from_links(html, "https://www.hu-berlin.de/universitaet/arbeiten-an-der-hu/stellenangebote", "HU Berlin", "/stellenangebote/details/")
    assert [s.title for s in found] == titles
    assert "13.01.2027" in found[0].context and "Institut für Anglistik" in found[0].context
    for s in found:  # der Vermerk auf der Karte reicht, die Anzeige selbst wiederholt ihn nicht immer
        facts.from_text(s, "Ihre Aufgaben: Unterricht. Ihr Profil: abgeschlossenes Studium.", True)
    assert [s.title for s in found if any(drops(s) for _, drops in rules.exclusions({}))] == titles[1:]


def test_a_title_without_heading_is_found_beside_the_link():
    """Kolping Akademie (31.12.2026): Der Titel steht in einem span mit der Klasse "...-title", der Link heißt nur "Mehr erfahren"."""
    card = ('<div class="ce-job-teaser"><div class="ce-job-teaser-badge"> Neu </div><div class="ce-job-teaser-locations"><div class="ce-job-teaser-location">{place}</div></div>'
            '<span class="ce-job-teaser-title">{title}</span><a href="/stellenangebote/detail/{slug}/" class="ce-job-teaser-link">Mehr erfahren </a></div>')
    html = "<html><body><main><h1>Stellenangebote im Überblick</h1>" + "".join(card.format(place=p, title=t, slug=s) for p, t, s in (
        ("Donauwörth", "Lehrkraft (m/w/d) in Berufsintegrationsklassen", "bic-donauwoerth"), ("Kaufering", "Psychologe/in (m/w/d) im Wohnheim", "psychologe-kaufering"))) + "</main></body></html>"
    found = pages.jobs_from_links(html, "https://www.die-kolping-akademie.de/karriere/stellenangebote/", "Kolping", "/stellenangebote/detail/")
    assert [s.title for s in found] == ["Lehrkraft (m/w/d) in Berufsintegrationsklassen", "Psychologe/in (m/w/d) im Wohnheim"]
