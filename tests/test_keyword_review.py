"""Durchsicht aller Treffer vom 30.12.2026: Titel, die fehlten, und Titel, die nicht auf die Seite gehören. Alle stammen aus echten Anzeigen."""
import pytest

from hss_job_finder import filters as F
from hss_job_finder.model import Job

ALL = [a for a in F.AREAS if a not in ("computational_linguistics", "german_studies", "degree")]


def areas(title, **job):
    s = Job(source=job.pop("source", "Test"), title=title, url="https://example.org/1", **job)
    return set(s.areas) if F.score(s, [], ALL) else set()


@pytest.mark.parametrize("title", [
    "Lehrkraft Deutsch (m/w/d) für Fachschule für Sozialpädagogik", "Berufsschullehrkraft (w/m/d) für Deutsch an der CJD Fachschule Sozialpädagogik",
    "Fachlehrkraft (m/w/d) Deutsch, Standort UBO", "Integrationslehrkraft auf Honorar für allgemeine IK", "Lehrkraft (m/w/d) in Berufsintegrationsklassen",
    "Aktiver Sprachcoach für B1-Prüfungsvorbereitung und Vermittlung in Arbeit", "German B2 Telc Tutor", "Part-Time German Language Facilitator",
    "German Adjunct Faculty", "Part Time Faculty Interest Pool - German", "Looking For A German Or Spanish Foreign Language Tutor In Vancouver.",
    "Online Language Tutor (Part-time) | German, Spanish, French & more", "Professeur à domicile H/F - ALLEMAND",
    "Instructores de Idiomas en Inglés, Francés, Alemán, Japonés", "Online-Lehrauftrag für TestDaF-Vorbereitungskurs an der PH Ludwigsburg",
    "Pädagogische Fachkraft für die Umsetzung von SprachFit in städtischen KiTas (m/w/d)", "Nebenjob für Studierende: Deutsch unterrichten in Kindergruppen"])
def test_missing_daf_titles_are_found(title):
    assert "daf" in areas(title)


@pytest.mark.parametrize("title", ["Sozialpädagoge (m/w/d) für Integrationskurse", "Softwareentwickler (m/w/d) am TestDaF-Institut", "German School Bus Driver",
                                   "Integrationslehrer:in für die Volksschule", "Career Coach B2B Sales"])
def test_other_roles_stay_out_of_daf(title):
    assert "daf" not in areas(title)


def test_the_main_occupation_of_the_job_agency_counts_for_teaching_titles():
    daf = "Lehrer/in - Deutsch als Fremdsprache"
    assert "daf" in areas("Lehrer-/in gesucht!", source="Arbeitsagentur", context=daf)
    assert "daf" in areas("Dozent:in (m/w/d) für die berufliche Integration im medizinischen Bereich", source="Arbeitsagentur", context=daf)
    assert "daf" not in areas("Sprach- und Kulturmittler*in", source="Arbeitsagentur", context=daf)
    assert "daf" not in areas("Lehrer für Mathematik (m/w/d)", source="Arbeitsagentur", context=daf)


@pytest.mark.parametrize("title", [
    "Werkstudent (m/w/d) Social Media", "Praktikum PR & Kommunikation", "Content Coordinator", "Web Content Author", "Content Development Specialist",
    "Chef de Projet Réseaux Sociaux", "Assistant Brand Content", "Création de contenu & réseaux sociaux", "Chargé(e) de relations publiques",
    # bleiben, obwohl Teilaufgaben anders klingen
    "PR & Event Manager (m/w/d)", "Content & Performance Marketing Manager (m/w/d)", "Social Media Manager (m/w/d) - Instagram, TikTok & Food Content",
    "SEO Content Writer", "Webmaster, SEO & SEA - 80%", "Social Media Growth Intern (Part-time)", "Pressereferent (m/w/d)", "Referent für Unternehmenskommunikation (m/w/d)", "Marketing Manager (m/w/d)"])
def test_communication_titles_are_marketing(title):
    assert "marketing" in areas(title)


@pytest.mark.parametrize("title", [
    "Performance Marketing Manager (m/w/d)", "Paid Social Media Specialist (K/M)", "Media Buyer / Performance Marketing Manager (m/w/d)",
    "Growth Marketing Manager:in", "Marketing Growth Manager (m/w/d) 60%", "Social Media Advertising Manager", "Product Marketing Manager (m/f/x)",
    "Referent (m/w/d) Produktmarketing", "Produktmarketingmanager (m/w/d)", "Chef de Produits Marketing – CDD F/H", "CRM & Retention Marketing Manager (m/w/d)",
    "Field & Partner Marketing Specialist - EMEA", "Marketing Manager, Demand Generation & Events", "E-Commerce Manager (m/w/d) – Shopware 6.5, Online-Shop & Social Media",
    "Influencer Marketing Manager (m/w/d)", "Social Media & Influence Manager", "Videomaker & Content Creator (Genova)", "Vidéaste Social Media F/H",
    "Grafico e social media manager", "Event Marketing Manager EMEA", "Marketing intelligence analist", "Opérateur presse (F/H)",
    "Maschinen- und Anlagenführer automatische Pressen (m/w/d)", "Programmamedewerker nipt seo", "Techniker Satellitenkommunikation (m/w/d)",
    "Fachkraft für Lagerlogistik (m/w/d) Kommunikations- und Sicherheitssysteme", "Technischen Mitarbeiter IT-Remarketing (m/w/d)",
    "Produktmanager Kommunikationslösungen (all genders)", "Lector Digital Marketing", "Community Manager (H/F) – Alternance",
    "Assistant(e) Commercial(e) et Communication – Antiquités & Objets d'Art", "Attaché/e commercial/e et chargé/e de communication",
    "Responsable E-commerce & Marketing Digital – Multimarques (H/F)", "Setter Instagram / Community Manager confirmé (H/F)",
    # bringen die neuen Suchbegriffe "Kommunikation" und "Medienwissenschaft" mit
    "Bueroangestellte/r (Buerokommunikation), Teilzeit", "Kauffrau/-mann für Bürokommunikation", "Fachkraft für Bürokommunikation (m|w|d) - Teil- Vollzeit", "Kaufmann/-frau für Marketingkommunikation",
    "Personen m/w/d mit Kenntnissen in Bürokommunikation / Dateneingabe", "Mitarbeiter/in im Telefonmarketing in Voll- oder Teilzeit (m/w/d) (Callcenteragent/in)",
    "PreMaster Programm - Kommunikationsdesign", "DHBW - BWL - Marketing Management (m/w/d) 2027", "System Architect Sichere Kommunikation (m/w/d)"])
def test_other_professions_are_not_marketing(title):
    assert "marketing" not in areas(title)


@pytest.mark.parametrize("title", ["Redakteur*in Serie im Video-Ressort (d/w/m)", "Crossmedia-Redakteur:in (w/m/d) mit Schwerpunkt Video", "Videojournalist:in in freier Mitarbeit",
                                   "Werkstudent:in Online-Redaktion (m/w/d)", "ASSISTANT.E ÉDITORIAL.E", "Stage - Assistant.e d’édition - H/F"])
def test_editorial_titles_are_found(title):
    assert "editorial" in areas(title)


@pytest.mark.parametrize("title", ["Video Editor (m/w/d)", "Stagiair Promo editor", "Stage Audio Editor - 6 mesi", "Rédacteur zone Afrique et Océan Indien (F/H)",
                                   "Assistant marchés publics/rédacteur - Cellule des marchés F/H", "CLERC RÉDACTEUR DE CONSTATS (H/F)",
                                   "Rédacteur de réponses aux appels d'offres publics F/H", "Maschinenbautechniker, Techniker - Redaktion (m/w/d)",
                                   "33. Sommerakademie für Deutsch sprechende Journalistinnen und Journalisten aus Mittel- und Osteuropa"])
def test_other_writers_are_not_editorial(title):
    assert "editorial" not in areas(title)


def test_museum_and_publishing_titles():
    assert "humanities" in areas("Praktikum im Buchverlag")
    for title in ("Reinigungskraft im Museum - als Teamleitung (m/w/d)", "Sicherheitsmitarbeiter (m/w/d) §34a GewO, Museum, Berlin", "Aufsichtspersonal für das Stadtmuseum (m/w/d)",
                  "Juristisches Volontariat 100 %", "Technische*r Mitarbeiter*in Facility Management (m/w/d), Stiftung Deutsches Technikmuseum",
                  "Bundesfreiwillige/n (m/w/d) für das Ludwigsburg Museum 2027", "B.A. Bibliothek und digitale Information 2027"):
        assert areas(title) == set(), title


@pytest.mark.parametrize("title", [
    "Ingénieur.e pédagogique F/H", "2 Ingénieurs pédagogiques spécialisés en IA (f/h)", "Ingénieur-e pédagogique – IA et pratiques d’enseignement H/F",
    "Ingénieur·e pour l’enseignement numérique H/F", "INGENIEUR PEDAGOGIQUE", "Concepteur(trice) Pédagogique", "Concepteur·ice pédagogique - stage",
    "Chargé / Chargée d’ingénierie pédagogique – Pix Junior", "Conseiller en ingénierie pédagogique et digitale (H/F)",
    "Sachbearbeiter*in (m/w/d) im Prüfungsamt", "Mitarbeiter:in im Bereich Prüfungsangelegenheiten (m/w/d)", "Referent:in für Studien- und Prüfungsangelegenheiten (m/w/d)",
    "Examinations Office Specialist (m, w, d) Teilzeit", "Praktikum im Bereich E-Learning Content Creator", "Werkstudent E-Learning & KI-gestützte Content-Produktion (m/w/d)",
    "Sachbearbeiter im Bereich Verwaltung und Büromanagement (m/w/d) für die Volkshochschule", "Stellenausschreibung: Mitarbeitende/r (m/w/d) in der vhs-Geschäftsstelle",
    "Sachbearbeitung (m/w/d) – Kursorganisation", "Verwaltungsmitarbeiter/in für BAMF-Kurse und die Betreuung internationaler Ärzte",
    "Koordinator:in Bildung für Nachhaltige Entwicklung (BNE)", "Referent:in (m/w/d) Bildungsinnovation & KI", "Project Manager - Digital Learning",
    "Chef.fe de projet digital learning F/H/N - CDI", "Learning Technologist", "Mitarbeiter*in (m/w/d) für Studiengangs- und Praxiskoordination",
    "Projektmitarbeiter/in (w/m/d) im DAAD-Projekt A-LaBIn"])
def test_missing_education_titles_are_found(title):
    assert "education" in areas(title)


@pytest.mark.parametrize("title", ["Ausbildungskoordinator/in", "English Teacher (Cambridge Curriculum Grade 1-8)", "Curriculum Manager - Microsoft Power Platform & Copilot",
                                   "Griffier Universiteitsraad / Secretaris Erasmus Labour Council (tijdelijk)", "Global Retail Training Content & Learning Design Lead",
                                   "Bildungsreferent*in (m/w/d) Naturwissenschaften/Pädagogik", "Bildungsreferent:in als Experte/in für das Sozialrecht (m/w/d)"])
def test_other_training_jobs_are_not_education(title):
    assert "education" not in areas(title)


@pytest.mark.parametrize("title", [
    "Technische Dokumentation", "Mitarbeiter (m/w/d) für die „Technische Dokumentation“", "Sachbearbeiter*in - Technischen Dokumentation (m/w/d)",
    "Projektkoordinator in der Technischen Dokumentation (m/w/d)", "Koordinator technische Dokumentation (m/w/d)", "Technische Dokumentationsfachkraft (m/w/d)",
    "Technischer Dokumentationsspezialist (m/w/d)", "Technik-RedaktorIn mit Projektleitungserfahrung (m/w/d)", "Stage Documentation Technique (H/F)",
    "Working Student (m/f/d) - Simpack User Assistance Tech Writer", "Rédacteur(trice) technique anglais (CCMS / DITA) – Instruments & Software",
    "Praktikum als Technischer Redakteur", "Werkstudent (w/m/d) Technische Redaktion"])
def test_missing_technical_writing_titles_are_found(title):
    assert areas(title) == {"techwriting"}


def test_engineers_are_not_technical_writers():
    assert "techwriting" not in areas("Stagiaire Ingénieur Procédés - Rédacteur Technique H/F")


def test_analysis_jobs_at_ministries_and_platforms():
    extremism = "Sachbearbeitung / Auswertung (Phänomenbereich Linksextremismus) (w/m/d)"
    assert "forensic" in areas(extremism, employer="Senatsverwaltung für Inneres und Sport")
    assert "forensic" in areas("Sachbearbeiterin/Sachbearbeiter (w/m/d) in der Auswertung / Analyse", employer="Die Senatorin für Inneres und Sport")
    assert "forensic" in areas("Internetsachbearbeiterin / Internetsachbearbeiter (w/m/d)", employer="Landesamt für Verfassungsschutz Baden-Württemberg")
    assert "forensic" in areas("Behavioral Threat Assessment Manager, EMEA (Dublin) Remote") and "forensic" in areas("Hybrid Influence Operations Analyst")
    for title in ("OSINT Tools Specialist", "Mitarbeiter Rechtsabteilung - Trust & Safety (m/w/d)", "Analyst, Domain Analytics, Trust & Safety 5B"):
        assert "forensic" not in areas(title), title


def test_language_service_and_annotation_titles():
    for title in ("Praktikum im Bereich Übersetzung & Projektmanagement", "Praktikum im Bereich Translation Engineering", "Localization Producer - Apple Music", "Specialist, Content Editing and Localization",
                  "Associate Project Manager - Languages Services"):
        assert "language_services" in areas(title), title
    assert "annotation" in areas("AI Translation Quality Reviewer - German & French (Independent Contractor)")
    assert "annotation" in areas("German Linguistic Projects (Remote) | Sigma AI", description="Sigma is a leading global")


@pytest.mark.parametrize("title", ["Global Wealth Management - Linguistic Services Internship/Co-op - Summer 2027", "Linguistic Supervisor", "Hausa Language Tutor",
                                   "Academic Program Specialist (Modern Languages & Linguistics)", "English / TESL / Education / Applied Linguistics Intern",
                                   "Spanish Linguistic Projects - Macos (Remote) -- Sigma Ai"])
def test_other_language_jobs_are_not_linguistics(title):
    assert "linguistics" not in areas(title)


def test_geography_titles_in_berlin():
    berlin = {"place": "Berlin", "country": "Deutschland"}
    for title in ("Projektkoordinator*in Berlin Climate Days", "Referent*in Gasausstieg und Wasserstoff", "Referent (m/w/d) Erneuerbare Stromerzeugung, Berlin"):
        assert "geo_climate" in areas(title, **berlin), title
    assert "geo_data" in areas("Standortplaner (m/w/d) Stadtmedien", **berlin)
    for title in ("Fahrausweisprüfer im ÖPNV M/W/D", "Sicherheitsmitarbeiter im ÖPNV M/W/D", "Hundeführer im ÖPNV M/W/D", "Kundenbetreuer im Nahverkehr Berlin-Lichtenberg (Mensch)"):
        assert areas(title, **berlin) == set(), title


def test_mandatory_internships_need_an_enrollment():
    from hss_job_finder import highlights
    for title in ("Pflichtpraktikum im Bereich Interne Kommunikation", "Praktikant*in Global Social Media (Pflicht-Praktikum)", "(Pflicht-) Praktikum / Praxissemester Marketing",
                  "Praxisjahr für Studierende (m/w/d) im Masterstudium", "Praktikum für Studierende der Germanistik"):
        assert highlights.ENROLLMENT in highlights.hurdles(Job(source="Test", title=title, url="https://example.org/1"), {}), title


def test_french_internships_need_an_enrollment():
    """In Frankreich gibt es ein "stage" nur mit einer Vereinbarung der Hochschule (convention de stage). In Italien und der Schweiz auch danach."""
    from hss_job_finder import highlights
    hurdles = lambda title, country: highlights.hurdles(Job(source="Indeed", title=title, url="https://example.org/1", country=country), {})
    for title in ("Stage - Assistant(e) d'édition H/F", "Stagiaire communication", "Assistant d'édition - Stage de 6 mois"):
        assert highlights.ENROLLMENT in hurdles(title, "France"), title
        assert highlights.ENROLLMENT not in hurdles(title, "Italy"), title
    assert highlights.ENROLLMENT not in hurdles("Rédacteur web H/F", "France")


def test_coordinators_of_medical_studies_are_not_education():
    for title, employer in [("Studienkoordinator (m/w/d)", "Herzzentrum Leipzig GmbH"), ("Studienkoordinator*in 60–80%", "Arud Zentrum für Suchtmedizin"),
                            ("Studienkoordinator/-in Kinder- und Neurokognitive Forschung (m/w/d)", "Technische Universität Nürnberg"),
                            ("Studienkoordinator in der pädiatrischen Studieneinheit", "Füreinanderdasein GmbH"), ("Studienkoordinator/-in (m/w/d)", "Neumüller Personalberatung")]:
        assert "education" not in areas(title, employer=employer), title
    for title, employer in [("Studienkoordinator:in Überbetriebliche Kurse, 30%", "Vantage Education"), ("Studienkoordinator/in Germanistik (m/w/d)", "Universität Stuttgart")]:
        assert "education" in areas(title, employer=employer), title


def test_designers_are_not_editors_or_teachers():
    for title in ("Grafik- & Editorial Designer/in (80–100 %)", "Mediengestalter/in Digital und Print (m/w/d) – Sport-Bildredaktion", "Editorial Designer – Fokus Magazin & Print (m/w/d)"):
        assert "humanities" not in areas(title), title
    assert "education" not in areas("Grafikdesigner (w/m/d) für digitale Lernmedien und E-Learning mit Schwerpunkt KI-Workflows")
    assert "education" in areas("Medienpädagoge / Digital Learning Designer (m/w/d)")


def test_education_jobs_for_another_subject_are_not_humanities_either():
    for title in ("Bildungsreferent*in (m/w/d) Naturwissenschaften/Pädagogik", "Bildungsreferent:in als Experte/in für das Sozialrecht (m/w/d)", "ELD Curriculum Reviewer"):
        assert not areas(title), title


def test_titles_from_the_first_run_with_the_new_terms():
    assert "annotation" not in areas("Senior Data Scientist (Senior Prozess- und Qualitätsmanager:in) m/w/d – AI Evaluation")
    assert "humanities" not in areas("Teamleiter (m/w/d) - Abrechnungsprüfung Hilfsmittel", description="Abgeschlossenes Studium der Geisteswissenschaften")
    assert not areas("Assistenz (m/w/d) Planung und Budget & Ausbildungsreferent")
    for title in ("Niederlassungsleiter Berlin Standortentwicklung (m/w/d)", "Leiter Liegenschaftsmanagement & Standortentwicklung (m/w/d)"):
        assert not areas(title, place="Berlin", field="geo"), title


def test_gender_forms_do_not_hide_a_title():
    assert F.plain_title("Referent:in (m/w/d) Bildung") == "Referentin (m/w/d) Bildung"
    assert F.plain_title("Koordinator/-in, Mitarbeiter(in), Kolleg*innen") == "Koordinatorin, Mitarbeiterin, Kolleginnen"
    assert F.plain_title("Chargé(e) de projet, Concepteur(trice), Ingénieur.e, Rédacteur·rice") == "Chargé de projet, Concepteur, Ingénieur, Rédacteur"
    assert F.plain_title("Content-E-Learning, Team Berlin/Internet, B.A.") == "Content-E-Learning, Team Berlin/Internet, B.A."
