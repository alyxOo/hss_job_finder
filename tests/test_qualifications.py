"""Nachweise über das Studium hinaus: Ausbildung, Volontariat, Zulassungen, Berufserfahrung (qualifications.py).

Die Sätze stammen aus Anzeigen vom 30.12.2026. Anlass: "ich bin nicht zufrieden mit den treffern, manche benötigen zusätzliche
qualifikationen"."""
import pytest

from hss_job_finder import facts, requirements as req
from hss_job_finder.model import Job
from hss_job_finder.qualifications import asked


def names(text, title=""):
    return sorted(asked(text, title))


# ---------- Berufsausbildung ----------

@pytest.mark.parametrize("text", [
    "Eine abgeschlossene Berufsausbildung (Verwaltung, Kauffrau/-Kaufmann oder in verwandten Bereichen) sowie gute MS-Office-Kenntnisse",
    "Eine abgeschlossene kaufmännische oder IT-nahe Berufsausbildung, ausgeprägte Service- und Kundenorientierung.",
    "* Sie verfügen über eine abgeschlossene kaufmännische Berufsausbildung und fundierte Erfahrung im Bereich der selbstständigen Büroorganisation.",
    "* Abgeschlossene technische oder kaufmännische Ausbildung mit gutem technischem Grundverständnis\n* Studierende sind willkommen, uns zu besuchen",
])
def test_vocational_training_that_only_a_training_fulfils(text):
    assert "Berufsausbildung" in names(text)


def test_practice_can_replace_a_traineeship():
    text = "* Du hast ein abgeschlossenes Hochschulstudium sowie eine journalistische Ausbildung und/oder journalistische Berufspraxis"
    assert "Volontariat oder Vergleichbares" in names(text) and "Volontariat" not in names(text)


@pytest.mark.parametrize("text", [
    "* eine erfolgreich abgeschlossene kaufmännische, verwaltungsbezogene Ausbildung oder eine vergleichbare Qualifikation,",
    "* Abgeschlossene Berufsausbildung im Bereich Büromanagement, als Verwaltungsfachangestellte (m/w/d), oder gleichwertige Kenntnisse und Erfahrungen",
    "* Eine kaufmännische oder verwaltungsbezogene Ausbildung oder vergleichbare Berufserfahrung",
    "* Abgeschlossene Ausbildung im Bereich Medien, Kommunikation oder Marketing beziehungsweise vergleichbare Qualifikation",
    # Eine "Ausbildung in Marketing" meint auch ein Studium, eine "Berufsausbildung" oder "kaufmännische Ausbildung" nicht
    "* Abgeschlossene Ausbildung in Marketing, Kommunikation, Mediamatik",
    "* Du hast eine abgeschlossene Ausbildung im Bereich Marketing, Kommunikation, Journalismus, Medien oder einem vergleichbaren Bereich",
    "* Abgeschlossene kaufmännische Ausbildung oder mehrere Jahre Erfahrung im Büro",
])
def test_training_with_an_equivalent_is_marked_as_open(text):
    assert "Berufsausbildung oder Vergleichbares" in names(text)
    assert "Berufsausbildung" not in names(text)


@pytest.mark.parametrize("text", [
    # Das Studium ist eine Alternative
    "* Abgeschlossene kaufmännische Ausbildung, ein Studium oder eine vergleichbare Qualifikation",
    "* Abgeschlossene Ausbildung oder Studium im Bereich Marketing, Kommunikation, Medienmanagement oder eine vergleichbare Qualifikation",
    "* Abgeschlossene einschlägige Berufsausbildung, beispielsweise als Verwaltungsfachangestellte/r, oder ein für die Tätigkeit geeigneter Hochschulabschluss",
    "* Ausbildung im redaktionellen Bereich, Studium der Sprach- oder Kommunikationswissenschaften oder eine vergleichbare Qualifikation",
    "* ein abgeschlossenes Studium in Kulturwissenschaften\n* alternativ eine abgeschlossene Ausbildung in einem fachlich passenden Bereich wie Gestaltung oder Drucktechnik.",
    "* Du hast ein Studium der Medienwissenschaften abgeschlossen\n* oder verfügst über eine vergleichbare Ausbildung im Bereich Medien",
    "* Abgeschlossene 3-jährige Berufsausbildung im pflegerischen Bereich oder\n* ein Hochschulstudium der Geisteswissenschaften",
    # Ausbildung im eigenen Fach
    "* Abgeschlossene Ausbildung in DaF/DaZ, Germanistik, Lehramt oder eine vergleichbare Qualifikation",
    "* Ausbildung in Deutsch als Fremdsprache, z. B. Studium DaF/DaZ oder Sprachwissenschaft, und Unterrichtserfahrung",
    # Ausbildung als Thema, als Angebot oder als Zusatz
    "Du recherchierst eigenständig aktuelle Themen und Trends im Bereich Ausbildung und Beruf.",
    "Wir bieten eine umfassende Ausbildung, die sich am Ausbildungsplan orientiert.",
    "Berufserfahrung in der Ausbildung oder Weiterbildung",
    "* Eine abgeschlossene Ausbildung im Bereich Veranstaltungen ist von Vorteil, aber nicht Voraussetzung",
    "* Idealerweise eine abgeschlossene kaufmännische Ausbildung",
    "Abhängig von Ausbildung, Qualifikation und Erfahrung ist eine Überzahlung möglich.",
    "* Matura oder abgeschlossene Berufsausbildung",
])
def test_no_training_needed(text):
    assert not [n for n in names(text) if n.startswith("Berufsausbildung")]


# ---------- Volontariat, journalistische Ausbildung ----------

@pytest.mark.parametrize("text", [
    "* Ein abgeschlossenes Volontariat\n* Praktische Erfahrung in einer Nachrichtenredaktion",
    "* Du hast ein abgeschlossenes Hochschulstudium und eine journalistische Ausbildung",
    "* Du hast eine fundierte journalistische Ausbildung, idealerweise in einer Online-Nachrichtenredaktion",
    "* Du verfügst über eine journalistische Ausbildung und mehrere Jahre Berufserfahrung in einer Online-Redaktion",
    "* ein abgeschlossenes Fachhochschulstudium (Diplom (FH) oder Bachelor of Arts) der Fachrichtung Medien-, Kommunikations-, Geisteswissenschaften sowie eine Ausbildung (Volontariat) im Bereich Journalismus oder Presse- und Öffentlichkeitsarbeit",
    "* Du hast mindestens ein Volontariat oder eine Journalistenschule abgeschlossen und hast möglichst erste Berufserfahrung im genannten Bereich",
    "* Du punktest durch ein abgeschlossenes Volontariat und bringst idealerweise mehrjährige journalistische Erfahrung mit",
])
def test_completed_traineeship_is_needed(text):
    assert "Volontariat" in names(text, "Redakteur (m/w/d)")


@pytest.mark.parametrize("text", [
    "* Ein journalistisches Volontariat oder eine vergleichbare Ausbildung.",
    "* Eine abgeschlossene journalistische Ausbildung (Volontariat oder Journalistenschule) und/oder entsprechende Berufserfahrung",
    "* Volontariat, Abschluss an einer Journalistenschule oder eine vergleichbare journalistische Ausbildung",
    "* Abgeschlossenes Volontariat bei einer Tageszeitung oder vergleichbare Ausbildung",
])
def test_traineeship_or_something_similar(text):
    assert "Volontariat oder Vergleichbares" in names(text, "Redakteur (m/w/d)")


@pytest.mark.parametrize("text, title", [
    ("* Abgeschlossenes Volontariat, Studium oder Ausbildung im Medienbereich", "Multimediareporter/ Redakteur (m/w/d) in Ulm"),
    ("* abgeschlossenes Studium und/oder abgeschlossenes Volontariat", "Redakteur/in für die Redaktion Coburg"),
    ("* Du hast ein abgeschlossenes Volontariat, eine journalistische Ausbildung oder abgeschlossenes Studium", "Social Media CvD (m/w/d)"),
    ("* Abgeschlossenes Studium, journalistische Ausbildung oder eine vergleichbare Qualifikation", "Junior-Redakteur (m/w/d)"),
    ("* Erste redaktionelle Erfahrung, etwa durch Volontariat, Praktika oder freie Mitarbeit", "Junior-Redakteur (m/w/d)"),
    ("* Du hast optimalerweise ein abgeschlossenes journalistisches Volontariat", "Redakteur"),
    ("* Journalistische Ausbildung oder ein PR-Volontariat sind von Vorteil", "Communications Manager (m/w/d)"),
    ("* gerne auch aus Werkstudium, Praktika oder Volontariat im Fashion-, Beauty- oder Lifestyle-Umfeld", "SEO Content Manager:in"),
    ("Bei uns bekommst du mit dem Volontariat eine professionelle journalistische Ausbildung", "Programmvolontär*innen"),
    ("* Ein abgeschlossenes Volontariat ist nicht nötig", "Redaktionsvolontariat (m/w/d)"),
])
def test_no_traineeship_needed(text, title):
    assert not [n for n in names(text, title) if n.startswith("Volontariat")]


# ---------- pädagogische Ausbildung ----------

@pytest.mark.parametrize("text", [
    "* Qualifikation: Abschluss als staatlich anerkannter Erzieher, pädagogische Fachkraft, Kindheitspädagoge, Heilpädagoge oder einen gleichwertigen pädagogischen Abschluss (m/w/d)",
    "* Abgeschlossene pädagogische Ausbildung, z.B. als staatlich anerkannte Erzieher*in oder ein Studium im Bereich Kindheitspädagogik/Erziehungswissenschaften, o.ä.",
    "* Du hast Deine Ausbildung als staatlich anerkannte:r Erzieher:in oder eine vergleichbare Qualifikation, zum Beispiel ein Studium mit Haupt- oder Nebenfach Pädagogik, erfolgreich abgeschlossen",
    "* Sie sind pädagogische Fachkraft nach § 7 KiTaG",
])
def test_training_for_childcare(text):
    assert [n for n in names(text, "Sprachförderkraft (m/w/d)") if n.startswith("pädagogische Ausbildung")]


@pytest.mark.parametrize("text", [
    "* Zusammenarbeit und regelmäßige Abstimmung mit den Lehrkräften der Berufsschule sowie den sozialpädagogischen Fachkräften",
    "* (junge) Erwachsene auf dem Weg zum/zur staatlich anerkannten sozialpädagogischen Assistenz unterstützen",
    "* Themen: Deutsch für Jugend- und Heimerzieher (Bericht, Protokoll, Stellungnahme)",
    "Für die Vorbereitung auf die Schulfremdenprüfung zum/zur staatlich anerkannten Erzieher*in suchen wir qualifizierte Kursleitungen",
    "Die Hochschule Fresenius ist seit 1971 staatlich anerkannt",
    "* Ein abgeschlossenes Hochschulstudium im sprachbezogenen Bereich, zum Beispiel Deutsch als Fremd- oder Zweitsprache, Sprachwissenschaften, Germanistik oder Pädagogik.",
    "* Du hast einen pädagogischen Hintergrund, durch z.B. ein pädagogisches Studium, ein DaZ- oder Lehramtsstudium (Abschluss nicht erforderlich)",
])
def test_no_childcare_training(text):
    assert not [n for n in names(text, "Lehrkraft Deutsch") if n.startswith("pädagogische Ausbildung")]


# ---------- Kurse des BAMF ----------

@pytest.mark.parametrize("text, title", [
    ("* Gültige BAMF-Zulassung für Berufssprachkurse (BSK).", "Trainer:in DaF/DaZ in Ilmenau"),
    ("BAMF-Zulassung für Lehrtätigkeit in Berufssprachkursen auf den Niveaus B1, B2 und C1", "Dozent (m/w/d)"),
    ("Sie bringen mit: DaF/DaZ-Erfahrungen ZQ Berufssprachkurse die Bereitschaft zu Vertretungen", "Deutschdozenten (m/w/d)"),
    ("Wir suchen Verstärkung.", "Lehrkraft (m/w/d) für Azubi-BSK Pflege gesucht"),
    ("Wir suchen Verstärkung.", "Lehrkräfte mit Zulassung für Berufssprachkurse"),
])
def test_permit_for_vocational_language_courses(text, title):
    assert "Zulassung Berufssprachkurse" in names(text, title)


@pytest.mark.parametrize("text, title", [
    # Integrationskurse gehen auch
    ("* Zulassung zur Lehrtätigkeit in Integrationskursen", "Dozent*innen für Integrations- und Berufssprachkurse gesucht!"),
    ("* Die BAMF-Zulassung als Lehrkraft für Integrationskurse oder DeuFöV-Kurse ist wünschenswert.", "Deutschlehrer (m/w/d)"),
    ("Auch Lehrkräfte, die sich gerade im Zulassungsprozess oder in einer Zusatzqualifizierung befinden, können sich bewerben", "Fachdozent/-dozentin BSK (DaF/DaZ)"),
    ("Als Bildungsträger führen wir Integrationskurse und Berufssprachkurse durch", "DaF-Lehrkraft"),
    ("* Eine kaufmännische Ausbildung", "Sachbearbeitung Kursverwaltung (m/w/d) – Schwerpunkt BAMF-Berufssprachkurse"),
    ("* idealerweise eine Zusatzqualifizierung für Alphabetisierungskurse und/oder Berufssprachkurse", "Deutschdozenten BAMF"),
    ("Deutsch als Fremdsprache, vorzugsweise mit Zulassung für Integrationskurse, Alpha-Qualifizierung und/oder Zusatzqualifizierung für Lehrkräfte in Berufssprachkursen", "Dozenten"),
    ("Als vom BAMF zugelassener Bildungsträger führen wir Integrationskurse und Berufssprachkurse durch", "Lehrkraft"),
])
def test_no_permit_for_vocational_language_courses(text, title):
    assert "Zulassung Berufssprachkurse" not in names(text, title)


@pytest.mark.parametrize("text, title", [
    ("Zwingend erforderlich: BAMF-Zulassung für Alphabetisierungs kurse", "Freiberufliche Lehrkraft (w/m/d)"),
    ("* Alpha-Zulassung und bestenfalls auch eine BAMF-Zulassung als Lehrkraft in Integrationskursen gem. § 15 IntV", "BAMF Lehrkraft (m/w/d) mit Alpha-Zulassung Integrationskurs"),
    ("* Zulassung des BAMF zur Erteilung von Unterricht in Alphabetisierungskursen", "Deutschlehrkraft (m/w/d)"),
    ("* Sie haben eine DaZ-Aus- oder Weiterbildung und verfügen über eine Alpha-Zulassung des BAMF.", "DaZ-Lehrkraft (m/w/d)"),
    ("Wir suchen Verstärkung.", "Honorar-Lehrkraft für Alphabetisierungskurse"),
])
def test_permit_for_literacy_courses(text, title):
    assert "Zulassung Alphabetisierung" in names(text, title)


@pytest.mark.parametrize("text, title", [
    ("Ihr Profil BAMF-Zulassung für Integrationskurse Zulassung für Alphabetisierungskurse wünschenswert, ggf. Bereitschaft zum Erwerb der Zulassung", "DaF-/DaZ-Dozent*in (m/w/d) für Integrations- und Alphabetisierungskurse"),
    ("* Zusatzqualifizierung: Du hast die Erweiterung der Zulassung auf Alphabetisierungskurse oder DTZ-Prüfendenqualifizierung. (bevorzugt)", "Lehrkraft für Integrationskurse"),
    ("* Die Zulassung für Alphabetisierungskurse ist ausdrücklich erwünscht", "DaF-Dozent"),
    ("* Alphabetisierungszulassung (Wünschenswert)", "Deutschdozenten BAMF"),
    ("BAMF-Zulassung für Integrations- bzw. Alphabetisierungskurse ist von Vorteil, aber keine Voraussetzung", "Fachlehrkraft Deutsch"),
    ("* Erfahrung in der Sprachförderung, Alphabetisierung oder pädagogischen Arbeit", "Sprachförderkraft"),
])
def test_no_permit_for_literacy_courses(text, title):
    assert "Zulassung Alphabetisierung" not in names(text, title)


def test_examiner_licence_also_from_the_title():
    assert "Prüferlizenz" in names("Wir suchen Verstärkung.", "ÖSD-Prüfer (m/w/d) auf freiberuflicher Basis")
    assert "Prüferlizenz" in names("ÖIF Prüfer_innenberechtigungen im Bereich von A1 bis C1", "ÖIF Prüfer:in")
    assert "Prüferlizenz" not in names("Vorbereitung auf Prüfungen", "Lehrkraft für Prüfungsvorbereitung")
    assert "Prüferlizenz" not in names("* insbesondere BAMF-Lizenzen und, falls vorhanden, Prüferlizenzen")


# ---------- Verwaltungslaufbahn und andere Nachweise ----------

def test_civil_service_career():
    assert "Verwaltungslaufbahn" in names("* die Laufbahnbefähigung sowie die laufbahnrechtlichen Voraussetzungen für das zweite Einstiegsamt der Laufbahngruppe 1")
    assert "Verwaltungslaufbahn" in names("* Abgeschlossene Berufsausbildung als Verwaltungsfachangestellte/-r und einen abgeschlossenen Verwaltungslehrgang II")
    # eines von beidem genügt
    assert "Verwaltungslaufbahn" not in names("* Laufbahnbefähigung für die Laufbahngruppe 2 oder ein abgeschlossenes Studium der Kulturwissenschaften (Bachelor)")
    assert "Verwaltungslaufbahn" not in names("auch wenn Sie am Anfang Ihrer journalistischen Laufbahn stehen")


def test_certificates_for_a_trade():
    assert "Sachkundeprüfung § 34a" in names("* Erfolgreich abgelegte IHK-Sachkundeprüfung nach § 34a GewO oder eine anerkannte höherwertige Qualifikation")
    assert "Sachkundeprüfung § 34a" not in names("* Gezielte Vorbereitung der Teilnehmenden auf die IHK-Sachkundeprüfung nach § 34a GewO")
    assert "Ausbildereignung (AEVO)" in names("* Mehrjährige Erfahrung in der Ausbildungsbetreuung mit Nachweis der Ausbildereignung nach AEVO")
    assert "Ausbildereignung (AEVO)" not in names("* Ausbilderschein der IHK (AEVO) wünschenswert")
    assert "Ausbildereignung (AEVO)" not in names("* Nachlass beim Erwerb der pädagogischen Eignung (AEVO)")
    assert "Ausbildereignung (AEVO)" not in names("* pädagogische Eignung (Pädagogisches Studium, AEVO, Train the Trainer oder vergleichbares).")
    assert "DBS-Zertifikat" in names("* Must have enhanced DBS certificate")


def test_leadership_experience():
    assert "Führungserfahrung" in names("* mindestens dreijährige fachliche und disziplinarische Führungserfahrung von mindestens zehn Personen erforderlich")
    assert "Führungserfahrung" in names("* Team Leadership: Proven experience managing and developing a team of digital or e-learning designers.")
    assert "Führungserfahrung" not in names("* Eigene Führungserfahrung ist von Vorteil")


# ---------- Programme ----------

def test_graphics_and_advertising_tools():
    assert "Grafikprogramme" in names("* Sehr gute Kenntnisse in Adobe InDesign, Photoshop und Illustrator")
    assert "Grafikprogramme" in names("* You are proficient in Adobe Creative Suite")
    assert "Grafikprogramme" not in names("* Kenntnisse in Adobe Photoshop oder InDesign sind wünschenswert")
    assert "Grafikprogramme" not in names("* Grundkenntnisse in Adobe CC und Content-Management-Systemen (z. B. Typo3, AEM) von Vorteil")
    assert "Grafikprogramme" not in names("* Grundkenntnisse in Photoshop")
    assert "Grafikprogramme" not in names("Unser Designteam arbeitet mit Adobe Photoshop.")
    assert "Anzeigenprogramme" in names("* Du hast praktische Erfahrung mit den Ads Managern von Meta, TikTok und Snapchat")
    assert "Anzeigenprogramme" in names("* Fundierte Kenntnisse in Google Ads und Performance Marketing")
    assert "Anzeigenprogramme" not in names("* Erste Erfahrung mit Google Ads ist ein Plus")
    assert "Anzeigenprogramme" not in names("* Ervaring met Meta Ads, influencer marketing en socialmedia-analyses is mooi meegenomen")
    assert "Grafikprogramme" not in names("* Das Volontariat vermittelt Kenntnisse in den gängigen Bildbearbeitungsprogrammen (Photoshop, InDesign)")


# ---------- Berufserfahrung ----------

@pytest.mark.parametrize("text, found", [
    ("* mind. 3-jährige Berufserfahrung in einem Museum und/oder Ausstellungshaus", "3 Jahre Erfahrung"),
    ("* Berufserfahrung von mindestens zwei Jahren in redaktioneller Arbeit", "2 Jahre Erfahrung"),
    ("* mindestens drei Jahre Berufserfahrung in einer verantwortungsvollen Position", "3 Jahre Erfahrung"),
    ("* Mehrjährige Berufserfahrung (mindestens drei bis fünf Jahre) in der Unternehmenskommunikation", "3 Jahre Erfahrung"),
    ("* Au minimum 2 ans d’expérience en création de contenus de formation", "2 Jahre Erfahrung"),
    ("* Vous justifiez d'une expérience de 5 ans minimum en marketing", "5 Jahre Erfahrung"),
    ("* Experiencia mínima de 3 años en marketing digital", "3 Jahre Erfahrung"),
    ("* Al menos 2 años de experiencia en redes sociales", "2 Jahre Erfahrung"),
    ("* Almeno 3 anni di esperienza nel ruolo", "3 Jahre Erfahrung"),
    ("* Esperienza di almeno 2 anni nella comunicazione", "2 Jahre Erfahrung"),
    ("* Minimaal 3 jaar relevante werkervaring in marketing", "3 Jahre Erfahrung"),
    ("* You bring 5+ years of experience in marketing", "5 Jahre Erfahrung"),
    ("* mehrjährige redaktionelle Erfahrung in Online-Redaktionen", "mehrjährige Erfahrung"),
    ("* mehrere Jahre Berufserfahrung in einer Online-Redaktion", "mehrjährige Erfahrung"),
    ("* Vous avez une expérience confirmée en conception de formations digitales", "mehrjährige Erfahrung"),
    ("* Einschlägige Berufserfahrung sowie Erfahrung mit Integrationskursen", "Berufserfahrung"),
    ("* Berufserfahrung im Bildungsmanagement, Bewerbungsmanagement oder in einer vergleichbaren Tätigkeit", "Berufserfahrung"),
    ("* Ausgewiesene Erfahrung als Projektmanager/in in der Sprachendienstleistungsbranche", "Berufserfahrung"),
    ("* Proven experience in technical writing, copy editing or instructional design", "Berufserfahrung"),
    ("* Erste Berufserfahrung in einer Redaktion", "erste Erfahrung"),
    ("* Berufserfahrung ist nicht erforderlich", "keine Erfahrung nötig"),
    ("* No previous professional or automotive experience required", "keine Erfahrung nötig"),
    ("* You have a real interest in marketing and acquisition, even without prior experience", "keine Erfahrung nötig"),
    ("* Minimum 5 plus years’ relevant work experience", "5 Jahre Erfahrung"),
    ("* Experiencia demostrable de al menos 2 años (preferiblemente más) gestionando redes sociales", "2 Jahre Erfahrung"),
    ("* Une première expérience réussie en communication", "erste Erfahrung"),
    ("* Abgeschlossene Ausbildung in Journalismus oder Kommunikation mit erster Berufserfahrung", "erste Erfahrung"),
    ("* Min. 3 years as German Teacher from any reputed school", "3 Jahre Erfahrung"),
    ("* Abgeschlossenes Studium in Kommunikation, Sprachwissenschaften oder einem vergleichbaren Fachgebiet mit relevanter Berufserfahrung alternativ eine abgeschlossene Ausbildung", "Berufserfahrung"),
    # Erfahrung in einem Gebiet, ohne "Berufs-" und ohne Dauer. Sie lässt sich auch im Praktikum sammeln
    ("* Erfahrung in der Erstellung von Handlungskonzepten", "Erfahrung im Arbeitsgebiet"),
    ("* Du verfügst über Erfahrung in der Sprachförderung", "Erfahrung im Arbeitsgebiet"),
    ("* Erfahrungen im Lektorat eines Buchverlages", "Erfahrung im Arbeitsgebiet"),
    ("* Experience in corporate communications", "Erfahrung im Arbeitsgebiet"),
    # anders formuliert (30.12.2026)
    ("Special Qualifications: No prior experience with EEG analysis or programming is required.", "keine Erfahrung nötig"),
    ("* Berufserfahrene mit mindestens 2-jähriger praktischer Tätigkeit", "2 Jahre Erfahrung"),
    ("* Mehrjährige Unterrichtstätigkeit im Lehramt", "mehrjährige Erfahrung"),
    ("* Mehrjährige eigenständige Lehrtätigkeit im Bereich Englisch als Fremdsprache", "mehrjährige Erfahrung"),
    ("Als Berufserfahrene:r unterstützt du deine Kolleg:innen mit deinem langjährigen Know-how und deiner Expertise.", "mehrjährige Erfahrung"),
    ("* Sie haben bereits redaktionelle Erfahrungen bei der Erstellung von Print- und Digitalmaterialien in einem Verlag für Bildungsmedien sammeln können.", "Erfahrung im Arbeitsgebiet"),
    ("Non serve esperienza pregressa nel settore: ti formiamo sul campo!", "keine Erfahrung nötig"),
    ("* Erfahrung in Integrationskursen nach IntV (Berufseinsteiger sind auch herzlich willkommen)", "keine Erfahrung nötig"),
    # Fragenliste bei Indeed
    ("Berufserfahrung:\n\n* Lehrer: 2 Jahre (Erforderlich)\n* Pädagogik: 1 Jahr (Wünschenswert)", "2 Jahre Erfahrung"),
    ("Expérience:\n\n* Enseignement: 1 an (Requis)", "1 Jahr Erfahrung"),
    ("* Berufserfahrung\n* Interkulturelle Kompetenz", "Berufserfahrung"),
    ("einschlägige Qualifikation (DaF/DaZ oder Germanistik) Unterrichtserfahrung im DaF/DaZ-Bereich Freude an der Arbeit mit heterogenen Lerngruppen", "Unterrichtserfahrung"),
    ("* Einschlägige Qualifikation und praktische Berufserfahrung im Bereich Deutsch als Zweitsprache", "Berufserfahrung"),
    ("* Sie können eine mindestens dreijährige, einschlägige berufliche Praxis vorweisen", "3 Jahre Erfahrung"),
    ("* Sie haben neben einer pädagogischen Grundqualifikation bereits Erfahrung in der Anleitung von Auszubildenden gesammelt", "Erfahrung im Arbeitsgebiet"),
])
def test_experience_asked(text, found):
    assert req.experience(text) == found


@pytest.mark.parametrize("text", [
    # gewünscht, nicht verlangt
    "* Idealerweise verfügen Sie über mehrjährige Berufserfahrung im Finanz- und Rechnungswesen",
    "* mehrjährige Berufserfahrung im Medienbereich und/oder einer Pressestelle von Vorteil",
    "* Mehrjährige Berufserfahrung wünschenswert",
    "* 3 à 5 ans d'expérience professionnelle recommandés",
    "* At least one year of teaching experience is preferred",
    # Das Studium genügt
    "* erfolgreich abgeschlossene kaufmännische Berufsausbildung oder ein erfolgreich abgeschlossenes Studium oder mehrjährige einschlägige Berufserfahrung",
    "* abgeschlossenes Hochschulstudium oder ein abgeschlossenes Volontariat oder mindestens 2jährige einschlägige Berufserfahrung",
    "* College degree or equivalent industry experience",
    # über das Unternehmen, das Gehalt oder das Praktikum
    "Wir verbinden langjährige Erfahrung im Künstlermanagement mit einem ausgeprägten Verständnis für Social Media",
    "Überbrückungsrente für langjährige Mitarbeitende",
    "Das Gehalt richtet sich nach Ihrer Qualifikation und Berufserfahrung",
    "Abhängig von Ihrer Berufserfahrung bieten wir ein attraktives Gehalt",
    "* Die Chance, praktische Erfahrungen zu sammeln und dich kreativ weiterzuentwickeln",
    "* gain hands-on experience in a collaborative environment",
    "Von mehr als 30 Jahren Erfahrung in der Branche profitieren",
    "* Je hebt maximaal 3 jaar werkervaring en mbo+/hbo-werk- en denkniveau",
    "* Je hebt bij voorkeur 5 jaar relevante ervaring in bedrijfscommunicatie",
    "Vous vivrez une expérience professionnelle unique, au cœur de la fabrication de nos hélicoptères",
    "Sie möchten Ihr Wissen und Ihre Erfahrung als Lehrkraft weitergeben?",
    "* Prior experience in German language training will be an added advantage",
    "* L'esperienza pregressa a contatto con il pubblico è un vantaggio",
    "* nachgewiesene Auslandserfahrung im Studium oder Beruf",
    "* Vous avez une formation supérieure (Bac+3 minimum) en communication, ou une expérience professionnelle équivalente",
    "* Erfahrungen im Umgang mit KI-basierten Anwendungen",
    "* Sie bringen Ihre Ideen und Erfahrungen in die Weiterentwicklung unserer Beratungsprozesse ein",
    "* Erfahrung mit Content-Management-Systemen",
    "Als Berufseinsteiger:in oder Berufserfahrene:r unterstützt du deine Kolleg:innen mit deinem Know-how und deiner Expertise.",
    "Ein eigenständiger Engineering-Dienstleister mit langjähriger Expertise",
    "Berufserfahrung:\n\n* Lehrer: 1 Jahr (Wünschenswert)\n* Unterrichten: 1 Jahr (Wünschenswert)",
    # ein anderer Weg, den ein Studium oder ein DaF-Zertifikat eröffnet
    "* Auch Personen ohne sprachwissenschaftliches Studium, jedoch mit fundierter Unterrichtserfahrung in der Alphabetisierung, sind willkommen",
    "* bei einem nicht einschlägig sprachverwandten Fach ist zusätzlich mehrjährige Lehrerfahrung im DaF-Bereich notwendig",
    "* Qualifikation oder Unterrichtserfahrung in Deutsch als Fremdsprache (DaF) oder Deutsch als Zweitsprache (DaZ)",
    "* mit philologischem Hochschulstudium und mit einer Fortbildung im DaF/DaZ-Bereich mind. 80 UE oder mit nachgewiesener Sprachlehrererfahrung über mind. 200 UE",
    # Frage, Unterlagen, Wunsch
    "Schreib uns gerne kurz, welche Klassenstufen für dich infrage kommen und ob du bereits Unterrichtserfahrung hast.",
    "How many years of language teaching experience do you have?",
    "Interested candidates are requested to submit their updated CV, mentioning their German language proficiency, teaching experience, and availability.",
    "* Previous experience teaching children is not mandatory",
    "* Ein großes Plus: eigene Unterrichtserfahrung in DaF/DaZ und Kenntnis der BAMF-Berufssprachkurse",
    "* Lehrerfahrung: Du hast bereits Erfahrung in Integrationskursen, Berufssprachkursen oder anderen Deutschkursen (bevorzugt)",
    # über den Träger, das Team, die Schülerschaft oder die Einstufung (30.12.2026)
    "Die tatsächliche Einstufung erfolgt gemäß der Qualifikation und Berufserfahrung",
    "Unser Miteinander ist geprägt von der Vielfalt in Qualifikation, Berufserfahrung und kultureller Herkunft unserer Mitarbeiter/-innen",
    "Das Bildungswerk Handel e. V. in Mühlhausen ist ein anerkannter Bildungsträger mit langjähriger Erfahrung in der beruflichen Qualifizierung junger Menschen",
    "Flying Teachers ist eine international tätige Sprachschule mit langjähriger Erfahrung in der Durchführung von Sprachtrainings",
    "* ein engagiertes Team aus hochqualifizierten Mitarbeitern, Dozenten und Coaches mit umfassender Praxiserfahrung",
    "Our school offers three bilingual programs along with an acquisition program for students with no prior immersion experience",
    "* attraktives Gehalt inklusive Anerkennung deiner Berufserfahrung",
    "Die Sprachschule ist seit über 20 Jahren in der Unterrichtstätigkeit zu Hause",
    "* Idealerweise hast du bereits Unterrichtserfahrung im Bereich DaF/DaZ gesammelt",
    "* Du hast Freude an Sprachvermittlung oder bereits Erfahrung in der Sprachbildung",
])
def test_experience_not_asked(text):
    assert req.experience(text) == ""


def test_open_forms_do_not_hide_a_closed_demand():
    """Zwei verschiedene Nachweise in einer Anzeige stehen beide da."""
    found = names("* Abgeschlossene kaufmännische Ausbildung\n* Alpha-Zulassung des BAMF", "Lehrkraft")
    assert found == ["Berufsausbildung", "Zulassung Alphabetisierung"]


def test_the_ad_text_is_the_proof():
    proof = asked("* Teamgeist\n* Eine abgeschlossene kaufmännische Ausbildung sowie Freude am Umgang mit Menschen\n* Humor")
    assert proof["Berufsausbildung"].startswith("Eine abgeschlossene kaufmännische Ausbildung")
    assert "Humor" not in proof["Berufsausbildung"]


@pytest.mark.parametrize("title, asked", [("Erfahrene Verwaltungskraft für Sprachkurse (m/w/d)", True), ("Experienced German Teacher", True), ("Verwaltungskraft für Sprachkurse (m/w/d)", False)])
def test_a_title_can_ask_for_experience(title, asked):
    s = Job(source="Seiten", title=title, url="https://example.org/1", areas=["daf"])
    facts.from_text(s, "Wir freuen uns auf Ihre Bewerbung.", True)
    assert ("Berufserfahrung" in s.requirements) is asked


def test_swiss_german_is_a_language_of_its_own():
    from hss_job_finder import highlights
    assert req.languages("* Du sprichst Schweizerdeutsch") == ["Schweizerdeutsch (Pflicht)"]
    assert req.languages("* Deutsch fließend, Schweizerdeutsch von Vorteil") == ["Schweizerdeutsch (von Vorteil)"]
    teacher = Job(source="Indeed", title="DOCENTE TEDESCO SVIZZERO Schweizerdeutsch", url="https://example.org/1", areas=["daf"])
    assert "Schweizerdeutsch" in highlights.page_languages(teacher)
    signing = Job(source="Flying Teachers", title="Lehrperson für Deutsch als Fremdsprache (DaF) mit Gebärdensprachkenntnissen (DSGS oder IS)", url="https://example.org/2", areas=["daf"])
    assert highlights.page_languages(signing) == ["Deutsch", "Gebärdensprache"]


def test_the_career_of_civil_servants_is_only_one_way():
    """Berliner Ausschreibungen nennen je einen Weg für Beamte und für Tarifbeschäftigte, und den Verwaltungslehrgang oft statt des Studiums."""
    both = ("**Für Beamt*innen:**\n* Erfüllung der laufbahnrechtlichen Voraussetzungen für die Laufbahngruppe 2\n**Für Tarifbeschäftigte:**\n"
            "* Abgeschlossenes Hochschulstudium der Kulturwissenschaften")
    assert "Verwaltungslaufbahn" not in names(both)
    instead_of_a_degree = ("* Abgeschlossenes Hochschulstudium und praktische Erfahrungen bezogen auf das Aufgabengebiet oder\n"
                           "* Abgeschlossene Berufsausbildung als Verwaltungsfachangestellte/-r und einen abgeschlossenen Verwaltungslehrgang II")
    assert not {"Verwaltungslaufbahn", "Berufsausbildung"} & set(names(instead_of_a_degree))
    assert "Verwaltungslaufbahn" in names("Bewerben können sich Beamtinnen und Beamte, die über die Laufbahnbefähigung für das erste Einstiegsamt verfügen.")
    assert "Verwaltungslaufbahn" in names("* Abgeschlossener Verwaltungslehrgang II")


@pytest.mark.parametrize("text", [
    # Prüferlizenz: gewünscht, erst zu erwerben oder als Anlage zur Bewerbung (30.12.2026)
    "* gerne Prüferlizenzen / Bewerterlizenzen g.a.s.t oder telc",
    "* Reflexionsfähigkeit und Bereitschaft zur Weiterbildung, etwa zum Erwerb von ÖSD-Prüferlizenzen",
    "Bei Interesse lassen Sie uns Ihren kurzen Lebenslauf mit Anhängen (Zulassungen, Zusatzqualifizierung, Prüferlizenz etc.) zukommen.",
    "Wir freuen uns auf Ihre aussagekräftige Bewerbung (Anschreiben, Lebenslauf, Zulassung durch BAMF, Zusatzqualifizierung BSK, Arbeitszeugnisse / Zertifikate).",
    # Ausbildung statt eines Studiums
    "* Erfolgreich abgeschlossenes Hochschul- oder Fachhochschulstudium im Bereich Technische Redaktion, Technische Kommunikation oder vergleichbare Ausbildung mit entsprechender Weiterbildung",
    "* Abgeschlossene Berufsausbildung im kaufmännischen oder verwaltungsbezogenen Bereich oder ein erster berufsqualifizierender Abschluss und mindestens 3-jährige nachgewiesene Berufserfahrung",
    # Volontariat als Beispiel und ein Studiengang, der ausbildet
    "* Praktische Erfahrungen in der Museumsarbeit (z. B. im Rahmen eines mehrjährigen wissenschaftlichen Volontariats, einer Ausstellungsgestaltung oder Sammlungsdigitalisierung)",
    "Der Studiengang startete im Wintersemester 2023/24 und verbindet journalistische Ausbildung mit der unmittelbaren Nähe zu den künstlerischen Studiengängen.",
])
def test_nothing_beyond_the_degree(text):
    from hss_job_finder import facts
    s = Job(source="Seiten", title="Stelle", url="https://example.org/x", areas=["humanities"])
    facts.from_text(s, text, True)
    proofs = {"Prüferlizenz", "Zulassung Berufssprachkurse", "Zulassung Alphabetisierung", "Berufsausbildung", "Berufsausbildung oder Vergleichbares", "Volontariat", "Volontariat oder Vergleichbares"}
    assert not proofs & set(s.requirements)


def test_an_abbreviation_does_not_end_the_sentence():
    from hss_job_finder.clauses import parts
    assert parts("Ausbildung als päd. Fachkraft oder kaufm. Angestellte, Diplom (univ.) oder II. Staatsexamen. Humor") == [
        "Ausbildung als päd. Fachkraft oder kaufm. Angestellte, Diplom (univ.) oder II. Staatsexamen", "Humor"]


@pytest.mark.parametrize("text, asked", [
    # Landessportbund Nordrhein-Westfalen und spp direkt, 30.12.2026: Mit Studium braucht es die Erfahrung nicht
    ("• Ein abgeschlossenes Studium im Bereich der Medienwissenschaften, Medienpädagogik bzw. eine vergleichbare Qualifikation mit relevanter Berufserfahrung", ""),
    ("• Abgeschlossenes Studium im Bereich Technische Redaktion oder eine vergleichbare Qualifikation mit einschlägiger Berufserfahrung", ""),
    ("• Studium der Germanistik, alternativ eine journalistische Ausbildung mit entsprechender Berufserfahrung", ""),
    ("• Studium oder Ausbildung in Medien, alternativ Quereinstieg mit nachweisbarer Erfahrung", ""),
    # "sowie" und "und" gelten für beide Wege, "bringst eine Ausbildung mit und verfügst über" ebenso
    ("• Studium oder vergleichbare Qualifikation sowie einschlägige Berufserfahrung", "Berufserfahrung"),
    ("• Du bringst ein Studium der Technischen Kommunikation oder eine ähnliche Ausbildung mit und verfügst über Erfahrung in der technischen Dokumentation", "Erfahrung im Arbeitsgebiet"),
    ("• Studium der Germanistik oder Linguistik mit einschlägiger Berufserfahrung", "Berufserfahrung"),
    ("• Hochschulstudium in Versorgungs- bzw. Gebäudetechnik oder Verwaltungswissenschaften mit einschlägiger Berufserfahrung oder eine vergleichbare Qualifikation", "Berufserfahrung"),
])
def test_experience_that_belongs_to_the_other_way(text, asked):
    from hss_job_finder.experience import experience
    assert experience(text) == asked


@pytest.mark.parametrize("text, asked", [
    # Kein Einstieg ohne Erfahrung, 30.12.2026
    ("• Mehrjährige Berufserfahrung in Verbänden\n\nWenn deine bisherigen Erfahrungen nicht perfekt mit jeder Qualifikation in der Stellenbeschreibung übereinstimmen, möchten wir dich ermutigen", "mehrjährige Erfahrung"),
    ("• Studium in Kommunikation, alternativ Quereinstieg mit nachweisbarer Erfahrung\n• Berufserfahrung im Social-Media-Management", "Berufserfahrung"),
    ("Ihr Profil:\n• Berufserfahrung im Lektorat\n\nAuch Bewerbungen von Quereinsteigerinnen und Quereinsteigern mit entsprechender Berufserfahrung sind willkommen.", "Berufserfahrung"),
    ("• Beratung von Studieninteressierten (Studienanfänger*innen, Hochschulwechsler*innen und Quereinsteiger*innen)", ""),
    ("• Freude daran, Menschen auf ihrem beruflichen Weg (im Quereinstieg) zu begleiten", ""),
    ("Das Praktikum richtet sich nicht an komplette Quereinsteiger:innen.", ""),
    # Einstieg möglich
    ("• Quereinsteiger*innen sind bei uns herzlich willkommen", "keine Erfahrung nötig"),
    ("• Unterrichtserfahrung nicht zwingend erforderlich", "keine Erfahrung nötig"),
    ("• Unterrichtserfahrung ist keine Voraussetzung", "keine Erfahrung nötig"),
    ("• Berufserfahrung ist nicht nötig", "keine Erfahrung nötig"),
    ("• Sie sind Lehrkraft oder Quereinsteiger mit sehr guten Deutschkenntnissen", "keine Erfahrung nötig"),
    # "Berufs- oder Praxiserfahrung" ist Berufserfahrung
    ("• Sie bringen bereits Berufs- oder Praxiserfahrung im GIS-Bereich mit", "Berufserfahrung"),
])
def test_when_no_experience_is_needed(text, asked):
    from hss_job_finder.experience import experience
    assert experience(text) == asked


def test_german_studies_replace_a_training_in_education():
    """ibu Neubrandenburg, 30.12.2026: Neben der Sprachpädagogik genügt auch ein Studium der Germanistik."""
    from hss_job_finder import qualifications
    assert not qualifications.asked("• Abgeschlossene pädagogische Ausbildung oder Studium (z. B. Erwachsenenbildung, Sprachpädagogik, Germanistik, Lehramt oder vergleichbar)", "Dozent:in DaF")
    assert "pädagogische Ausbildung" in qualifications.asked("• Abgeschlossene pädagogische Ausbildung oder ein Studium im Bereich Kindheitspädagogik/Erziehungswissenschaften", "Sprachförderkraft")


@pytest.mark.parametrize("text", [
    # Museen, 30.12.2026: Die Ausbildung ist nur einer der Wege
    "• Hochschulabschluss in Kultur- oder Kunstwissenschaften oder\n• Sonstige Beschäftigte, die gleichwertige Fähigkeiten nachweisen. Hierunter fallen insbesondere Bewerber:innen mit einer abgeschlossenen mindestens dreijährigen Berufsausbildung im Handwerk",
    "• Studierende einer sozialwissenschaftlichen Fachrichtung (z.B. Lehramt, Soziologie) und/oder abgeschlossene Berufsausbildung im Kulturbereich",
])
def test_a_training_as_one_of_the_ways(text):
    from hss_job_finder import qualifications
    assert not qualifications.asked(text, "Kulturvermittler:in")


@pytest.mark.parametrize("text, name", [
    # Volkshochschulen und eine Akademie, 30.12.2026: Etwas Vergleichbares genügt, die Stelle gehört nicht unter "Passt eher nicht"
    ("• Kaufmännische Ausbildung oder vergleichbar", "Berufsausbildung oder Vergleichbares"),
    ("• Abgeschlossene Berufsausbildung zum/zur Verwaltungsfachangestellte/n oder ähnlich", "Berufsausbildung oder Vergleichbares"),
    ("• Abgeschlossene kaufmännische oder vergleichbare Ausbildung", "Berufsausbildung oder Vergleichbares"),
    ("• Du hast mindestens eine kaufmännische Ausbildung (z. B. als Kauffrau für Veranstaltungen)", "Berufsausbildung oder Vergleichbares"),
    ("• Eine abgeschlossene kaufmännische Ausbildung\n• Quereinsteiger*innen sind bei uns auch herzlich willkommen", "Berufsausbildung oder Vergleichbares"),
    ("• abgeschlossene Berufsausbildung (ab 3 Jahre) und mehrjährige Berufserfahrung", "Berufsausbildung oder Vergleichbares"),  # Stadt Ketzin
    ("Eine abgeschlossene Berufsausbildung (Verwaltung, Kauffrau/-Kaufmann oder in verwandten Bereichen) sowie gute MS-Office-Kenntnisse.", "Berufsausbildung"),
    ("Das wünschen wir uns (im Idealfall):\n\n• Kaufmännische Ausbildung", None),
    ("Das wünschen wir uns:\n\n• Kaufmännische Ausbildung", "Berufsausbildung"),
    ("• Eine abgeschlossene kaufmännische Berufsausbildung", "Berufsausbildung"),
    ("• Abgeschlossene kaufmännische Berufsausbildung und Erfahrung in einer ähnlichen Einrichtung", "Berufsausbildung"),
])
def test_a_training_or_something_similar(text, name):
    from hss_job_finder import qualifications
    assert [x for x in qualifications.asked(text, "Mitarbeit im Büro") if "usbildung" in x] == ([name] if name else [])


@pytest.mark.parametrize("text", [
    # Durchlauf vom 30.12.2026
    "• Du musst keine abgeschlossene Ausbildung als Mediengestalter haben oder bereits jahrelang in der Videoproduktion arbeiten",
    "Darüber hinaus unterstützen wir die Personalentwicklung in der technischen Ausbildung unserer Service-Ingenieure.",
    "### Was Dich – außer einem facettenreichen Job – noch bei uns erwartet:\n\n**• eine fundierte zweijährige Ausbildung zum Redakteur (m/w/d) in einem Fachverlag**",
    "Beispielsweise haben Sie eine kaufmännische Ausbildung (Kauffrau für Büromanagement o.ä.) gemacht. Ebenso freuen wir uns über Bewerbungen von Allroundern mit Hochschulabschluss.",
])
def test_trainings_that_nobody_asks_for(text):
    from hss_job_finder import qualifications
    assert not qualifications.asked(text, "Volontariat Technische Dokumentation")


def test_a_wish_reaches_over_the_line_break():
    """ESZ Emden, 30.12.2026"""
    from hss_job_finder import qualifications
    text = ("• Deutsch als Fremdsprache, vorzugsweise mit Zulassung für Integrationskurse, Alpha-Qualifizierung\n\n"
            "und/oder Zusatzqualifizierung für Lehrkräfte in Berufssprachkursen.")
    assert not qualifications.asked(text, "Dozenten gesucht: Deutsch als Fremdsprache", True)


def test_projects_across_teams_are_no_leadership():
    from hss_job_finder import qualifications
    assert not qualifications.asked("• Experience managing projects across teams and regions, with strong facilitation skills", "Learning Expert")
    assert "Führungserfahrung" in qualifications.asked("• Experience managing a team of editors", "Editor")


def test_the_length_of_a_contract_is_no_experience():
    from hss_job_finder.experience import experience
    assert experience("AI Enablement & Learning Experience Expert (f/m/d) is a two-year fixed-term specialist role within the global team.") == ""
    assert experience("Teaching experience: at least two years") == "2 Jahre Erfahrung"


@pytest.mark.parametrize("text, asked", [
    # BFI Tirol, 31.12.2026: In Österreich heißen Lehrkräfte in Kursen Trainer/in
    ("• Mindestens halbjährige Lehrgangsleitungserfahrung oder mindestens einjährige Trainingserfahrung in Deutsch als Fremdsprache", "1 Jahr Erfahrung"),
    ("• Trainingserfahrung in der Erwachsenenbildung", "Unterrichtserfahrung"),
    ("• Trainererfahrung im Bereich Deutsch als Zweitsprache", "Unterrichtserfahrung"),
    ("• Trainingserfahrung in Deutsch als Fremdsprache (mindestens 500 UE) oder eine Ausbildung als Trainer_in (mindestens 110 UE)", ""),  # ein Weg von zweien
    ("Bei uns sammeln Sie Trainingserfahrung in einem jungen Team.", ""),
])
def test_trainers_are_teachers_in_austria(text, asked):
    from hss_job_finder.experience import experience
    assert experience(text) == asked


@pytest.mark.parametrize("text, wanted", [
    ("• Abgeschlossenes Sprachstudium Deutsch bzw. eine gleichwertige Sprachausbildung im Bereich Deutsch", True),
    ("• Abgeschlossenes Germanistikstudium", True), ("• Abgeschlossenes geisteswissenschaftliches Studium", True), ("• ein abgeschlossenes DaF-Studium", True),
    ("• Lehramtsstudium wird nicht verlangt, Freude am Unterrichten schon", False), ("• abgeschlossenes Selbststudium der Unterlagen", False),
])
def test_a_degree_in_a_named_subject_is_a_degree(text, wanted):
    from hss_job_finder import requirements
    from hss_job_finder.filters.degrees import degree_asked
    assert ("Hochschulabschluss" in requirements.requirements(text)) is wanted
    if "Sprachstudium" in text:
        assert degree_asked(text, "ling")[0] == "near"


@pytest.mark.parametrize("text, asked", [
    ("• Mindestens einjährige Trainingserfahrung in Deutsch als Fremdsprache (vorzugsweise in AMS-Maßnahmen)", "1 Jahr Erfahrung"),  # BFI Tirol
    ("• Mehrjährige Berufserfahrung (idealerweise im Verlagswesen)", "mehrjährige Erfahrung"),
    ("• 2 Jahre Berufserfahrung (wünschenswert)", ""), ("• Berufserfahrung (von Vorteil)", ""), ("• Berufserfahrung (idealerweise)", ""),
    ("• Mehrjährige Berufserfahrung (idealerweise vorhanden)", ""),
])
def test_a_wish_in_brackets_about_a_detail_leaves_the_demand(text, asked):
    from hss_job_finder.experience import experience
    assert experience(text) == asked
