"""Fachgebiet Kulturgeographie (filters/geography.py). Titel aus der Arbeitsagentur-Suche in Berlin vom 18.12.2026."""
import pytest

from hss_job_finder import filters as F
from hss_job_finder.model import Job


def areas(title, context="", source="Arbeitsagentur", **kw):
    return set(F.areas_of(Job(source=source, title=title, url="u", place="Berlin", context=context, **kw)))


@pytest.mark.parametrize("title, area", [
    ("Programmsteuerung Städtebauförderung Lebendige Zentren", "geo_urban"),
    ("Strategische Stadtentwicklungsplanung und Projektmanagement", "geo_urban"),
    ("Sachbearbeiter Regionalplanung (m/w/d) mit der Wahrnehmung der Stellevertretung", "geo_urban"),
    ("Sachgebiet Stadterneuerung (m/w/d)", "geo_urban"),
    ("Koordinator/in (m/w/d) für Quartiersentwicklung", "geo_urban"),
    ("Sachbearbeiter (m/w/d) für Bauleitplanung", "geo_urban"),
    ("Netzwerkkoordinator (m/w/d) Business Improvement Districts", "geo_urban"),
    ("Sachbearbeitung in der Wirtschaftsförderung", "geo_urban"),
    ("Leitung Regionalentwicklung", "geo_urban"),
    ("Quartiersmanager*in (m/w/d) für das QM Soldiner Straße", "geo_urban"),
    ("Projektkoordinator Urban Innovation (m/w/d)", "geo_urban"),
    ("Urban Planner (f/m/d)", "geo_urban"),
    ("Sozialraumorientierte Planungskoordination (m/w/d)", "geo_urban"),
    ("Referent*in Bürgerbeteiligung", "geo_urban"),
    ("Stadtplaner*in / Architekt*in (m/w/d)", "geo_urban"),
    ("Koordination Mobilität und Fußverkehr im Referat IV", "geo_mobility"),
    ("Fußverkehrsplaner*in (m/w/d)", "geo_mobility"),
    ("Referent*in Radverkehr", "geo_mobility"),
    ("Mobility Analyst (m/w/d)", "geo_mobility"),
    ("Consultant Geoinformationssysteme (GIS) (m/w/x)", "geo_data"),
    ("Mitarbeiter operative Kartografie und Geovisualisierung (m/w/d)", "geo_data"),
    ("Sachbearbeiter:in Räumliche Informationssysteme", "geo_data"),
    ("GIS Analyst (m/w/d)", "geo_data"),
    ("Sachbearbeitung in der bezirklichen Klimaleitstelle (m/w/d)", "geo_climate"),
    ("Klimaschutzmanager*in (m/w/d)", "geo_climate"),
    ("Fachplanung Klimaresilienz und Freiraumentwicklung (m/w/d) KlimaWerkStadt Charlottenburg-Wilmersdorf", "geo_climate"),
    ("Projektleitung Kommunale Wärmeplanung", "geo_climate"),
    ("Referent*in Bildung für nachhaltige Entwicklung", "geo_climate"),
    ("Referent_in für Migration & Vielfalt (w/m/d)", "geo_migration"),
    ("Integrationsbeauftragte*r des Bezirks", "geo_migration"),
    ("Stadtteilkoordination Gropiusstadt", "geo_migration"),
    ("Referent*in Entwicklungszusammenarbeit", "geo_development"),
    ("Projektmanager*in Tourismusentwicklung", "geo_tourism"),
    ("Destination Manager (m/w/d)", "geo_tourism"),
    ("Wissenschaftliche*r Mitarbeiter*in (m/w/d) E 13 TV-L, 100%, Stadt- und Regionalforschung", "geo_urban"),
    ("Wissenschaftliche Mitarbeiterin, Institut für Geographie, Humangeographie", "geography"),
    ("Referent*in Demografie und Bevölkerungsentwicklung", "geography"),
])
def test_geo_titles(title, area):
    assert area in areas(title)


@pytest.mark.parametrize("title", [
    "Fachlehrer Geographie für die Sekundarstufe II (m/w/d) - Petershagen",       # Lehramt
    "Tourismuskauffrau / Reiseverkehrskauffrau (m/w/d) für unser DERPART Reisebüro",
    "Pythonentwickler:in (Schwerpunkt Api- und GIS-Entwicklung)",
    "Senior GIS Engineer - Enterprise GIS, Architektur & DevOps",
    "CAD/GIS Bearbeiter (m/w/d) Netzdokumentation",
    "GIS-Fachkraft (m/w/d) Netzdokumentation im Bereich Strom",
    "Sekundärtechniker (w/m/d) Gas Insulated Switchgears (GIS) & Air Insulated Switchgears (AIS)",
    "Bauingenieur:in Planung von Verkehrsanlagen, Schwerpunkt Investitionsprojekte (m/w/d)",
    "Verkehrsingenieur (m/w/d) Strategische Verkehrs- und Mobilitätsplanung",
    "Sachbearbeitung in der Arbeitsgruppe Kommunale Vermessung - Außendienst (m/w/d)",
    "Volljuristin / Volljurist als Referent/in (w/m/d) für Beteiligungsmanagement (Referat 43)",
    "Sozialarbeiter/in bzw. Sozialpädagoge/ Sozialpädagogin als Präventions- und Interventionsbegleiter/in",
    "Koordinator Partizipation und Kinderschutz (m/w/d) | Berlin - Lankwitz",
    "SAP Data Migration Architect (w/m/d)",
    "Immobilienkaufmann (m/w/d) Wohnungswirtschaft",
    "Disponent Güterverkehr (m/w/d)",
    "Wissenschaftliche:r Mitarbeiter:in Finanzwissenschaften (VWL) mit quantitativ empirischem Schwerpunkt",
    "Hydrogeologe (m/w/d) Wissenschaftliche Mitarbeit",
])
def test_not_geo(title):
    assert not areas(title) & set(F.GEO_AREAS)


def test_occupation_from_arbeitsagentur_counts():
    """Titel ohne Fachwort, aber der Arbeitgeber hat bei der Arbeitsagentur einen Planungsberuf gewählt."""
    assert "geo_mobility" in areas("Referent Betriebsplanung (m/w/d)", context="Verkehrsplaner/in")
    assert "geo_urban" in areas("Stadt- und Regionalplaner/-in", context="Stadt- und Regionalplaner/in")
    assert "geography" in areas("Referentin/Referent für Investitionspolitik im Referat G 11 (m/w/d)", context="Geograf/in")
    assert not areas("Senior GIS Engineer - DevOps", context="Geoinformatiker/in") & set(F.GEO_AREAS)


def test_research_jobs_need_a_geographic_context():
    tu = "Wiss. Mitarbeiter*in (d/m/w) - 50 % Arbeitszeit"
    assert "geography" in areas(tu, context="Fachgebiet Stadt- und Regionalökonomie am Institut für Stadt- und Regionalplanung",
                                source="TU Berlin")
    assert not areas(tu, context="Algorithmen zur GNSS-Positionsbestimmung", source="TU Berlin") & set(F.GEO_AREAS)


def test_degree_in_ad_text_counts():
    j = Job(source="Indeed", title="Projektreferent*in (m/w/d)", url="u", place="Berlin",
            description="Sie haben ein abgeschlossenes Studium der Geographie, Stadtplanung oder Sozialwissenschaften.")
    assert "geography" in F.areas_of(j)


def test_geo_search_results_stay_out_of_linguistics():
    """Eine Stelle aus der Suche für die Kulturgeographie bekommt keine Bereiche der Linguistik und DaF."""
    j = Job(source="Arbeitsagentur", title="Referent*in Öffentlichkeitsarbeit Stadtentwicklung", url="u", place="Berlin",
            field="geo")
    assert F.score(j, areas=F.AREAS)
    assert set(j.areas) <= set(F.GEO_AREAS) and "geo_urban" in j.areas
    j = Job(source="Arbeitsagentur", title="Referent*in Öffentlichkeitsarbeit Stadtentwicklung", url="u2", place="Berlin")
    assert F.score(j, areas=F.AREAS) and "marketing" in j.areas and "geo_urban" in j.areas


def test_every_area_has_a_field():
    assert {F.field_of(a) for a in F.AREAS} == {"ling", "geo"}
    assert all(F.field_of(a) == "geo" for a in F.GEO_AREAS)
    assert F.field_of("daf") == "ling" and F.field_of("forensic") == "ling"
    assert set(F.GEO_AREAS) <= set(F.AREA_NAMES)


@pytest.mark.parametrize("title", [
    "Junior IT-Support / Technischer Kundendienst (Französisch/Englisch) – Tourismus & Reisen",
    "Call Center Agent Junior – Tourismus & Freizeit (m/w/d), Saarbrücken",
    "Mediaberater (m/w/d) für Special Interest Magazine, Tourismus- und Outdoorbereich",
    "Photo Editor (National Geographic)",
    "Mitarbeiterin/Mitarbeiter (m/w/d) für das Geschäftszimmer der Abteilungsleitung IV – Wohnen und Stadtentwicklung",
    "Teamleitung BIM Infrastruktur (m/w/d)",
])
def test_not_geo_round_two(title):
    """Fehltreffer aus dem ersten Lauf (18.12.2026)."""
    assert not areas(title, description="Studium der Geographie") & set(F.GEO_AREAS)


@pytest.mark.parametrize("place, country, want", [
    ("Berlin", "", True), ("Berlin, BE, Germany", "", True), ("Potsdam", "", True), ("Teltow", "", True),
    ("14513 Teltow", "", True), ("Erkner", "", True), ("Brandenburg an der Havel", "", True),
    ("Stuttgart", "", False), ("Augsburg, Bayern · Hof", "", False), ("Sydney, NSW, Australia", "Australien", False),
    ("", "", False),
])
def test_ling_search_results_only_count_for_geo_near_berlin(place, country, want):
    """Stellen aus den Suchen für Linguistik und DaF zählen nur in Berlin und Brandenburg zur Kulturgeographie.
    Die eigenen Suchen und Seiten der Kulturgeographie gelten überall (ARL und SRL zeigen Stellen bundesweit)."""
    j = Job(source="Indeed", title="Klimaschutzmanager*in (m/w/d)", url="u", place=place, country=country)
    assert F.score(j, areas=F.AREAS) is want
    j = Job(source="Indeed", title="Klimaschutzmanager*in (m/w/d)", url="u", place=place, country=country, field="geo")
    assert F.score(j, areas=F.AREAS)


def test_round_two_additions():
    """Aus der Arbeitsagentur-Suche vom 18.12.2026: Nahverkehr und Expansion (Standortsuche) zählen, Wirtschaftspolitik
    einer Botschaft und Qualitätsmanagement nicht."""
    assert "geo_mobility" in areas("Leitung des Referates ÖPNV-Infrastrukturfinanzierung und -planung")
    assert "geo_data" in areas("Intern Expansion Management (d/m/w)")
    assert not areas("Referent*in (m/w/d) für Wirtschaftspolitik mit Schwerpunkt Start-ups",
                     context="Wirtschaftsförderer/-förderin") & set(F.GEO_AREAS)
    assert not areas("(Senior) Manager (m/w/d) Qualitäts-, Geschäftsprozesse- und operatives Nachhaltigkeitsmanagement") \
        & set(F.GEO_AREAS)


@pytest.mark.parametrize("text, context, mismatch", [
    # Lauf vom 18.12.2026: Klimaschutz im Bezirksamt verlangt ein Ingenieurstudium
    ("Sie bringen ein erfolgreich abgeschlossenes Hochschulstudium (Bachelor) mit den Schwerpunkten Umweltingenieurwesen, "
     "Energie- und Umwelttechnik, Versorgungs- bzw. Gebäudetechnik mit.", "", True),
    ("Masterabschluss der Fachrichtung Stadt- und Regionalplanung oder Städtebau, sowie Berufserfahrung", "", True),
    ("Abgeschlossenes Studium mit technischem, naturwissenschaftlichem oder betriebswirtschaftlichem Schwerpunkt", "", False),
    ("Hochschulstudium der Fachrichtungen Städtebau, Stadt- und Regionalplanung / Raumplanung, Geographie mit Schwerpunkt Städtebau", "", False),
    ("Abgeschlossenes Studium Klimaschutz / Umweltwissenschaften / Energie- oder Umwelttechnik oder einer vergleichbaren Fachrichtung", "", False),
    ("Du verfügst über ein erfolgreich abgeschlossenes Studium.", "", False),
    ("", "Ingenieur/in - Bau", True),          # Beruf bei der Arbeitsagentur, Anzeige nicht gelesen
    ("", "Jurist/in - öffentliches Recht", True),
    ("Studium der Geographie oder Bauingenieurwesen", "Ingenieur/in - Bau", False),
    ("", "Stadt- und Regionalplaner/in", False),
])
def test_geo_degree_mismatch(text, context, mismatch):
    from hss_job_finder.filters.geography import geo_degree_mismatch
    assert bool(geo_degree_mismatch(text, context)) is mismatch


@pytest.mark.parametrize("text", [
    # Fünf Stellen der Städte und Kreise vom 28.12.2026: Hinter "bzw." und "Dipl." hörte die Regel auf zu lesen, die Geographie stand dahinter
    "ein abgeschlossenes Studium der Fachrichtung Stadtplanung, Raumplanung bzw. Architektur oder Geografie mit entsprechender Vertiefung (mindestens Dipl. (FH) oder Bachelor)",
    "Die Stadt sucht einen Stadtplaner (m/w/d) Der Aufgabenbereich umfasst insbesondere Erarbeitung und Fortschreibung städtebaulicher Konzepte Erwartet wird Ein abgeschlossenes "
    "Hochschulstudium (Dipl. Ing. (TU oder FH), Bachelor oder Master) in der Fachrichtung Stadtplanung, Städtebau, Landschaftsplanung, Geographie oder eines vergleichbaren Studiums",
    "abgeschlossenes Studium (Diplom bzw. Bachelor oder Master) in den Fachrichtungen Geographie, Raumplanung oder Bau- bzw. Umweltingenieurwesen, jeweils mit der Vertiefung "
    "Verkehrswesen mindestens dreijährige Berufserfahrung nach Abschluss des Studiums",
    # Das passende Fach steht in einem eigenen Satz
    "Sie haben ein Studium der Stadtplanung, des Städtebaus oder der Architektur. Alternativ verfügen Sie über den Abschluss eines Studiengangs der Fachrichtung Geographie mit dem "
    "Schwerpunkt Städtebau",
    "Abgeschlossenes Hochschulstudium im Bereich Rechtswissenschaften, ggf. Sozialwissenschaften oder eine vergleichbare Qualifikation",
    # Verkürzt aufgezählte Fächer
    "Hochschulstudium (Bachelor oder vergleichbar) der Fachrichtung Öffentliche Verwaltung, Politik-oder Wirtschaftswissenschaften",
    "Abgeschlossenes Studium im Bereich Verwaltungs-, Rechts-, Geo- oder Wirtschaftswissenschaften",
    "abgeschlossenes Hochschulstudium in Öffentlicher Verwaltungswirtschaft bzw. Betriebswirtschaft, Volkswirtschaft oder einem anderen geeigneten wirtschafts-, verwaltungs-, sozial "
    "oder managementbezogenen Studiengang",  # Bezirksamt Mitte von Berlin
    # Fremde Fächer nur in den Aufgaben, verlangt ist irgendein Studium
    "Ihre Aufgaben Abschluss städtebaulicher Verträge und Zusammenarbeit mit Architekturbüros in allen Phasen der Planung bis zur Übergabe an die Gremien Das bringen Sie mit "
    "abgeschlossenes Hochschulstudium und Freude an der Arbeit im Team",
])
def test_a_named_fitting_degree_keeps_the_job(text):
    from hss_job_finder.filters.geography import geo_degree_mismatch
    assert geo_degree_mismatch(text) == ""


@pytest.mark.parametrize("text", [
    "Ihr Profil: Fachhochschulbildung/Bachelor in der Fachrichtung Stadtplanung, Stadt- und Regionalplanung alternativ Architektur oder Raumplanung, jeweils mit dem Schwerpunkt Städtebau",
    "einen Hochschulabschluss (Diplom (FH) oder Bachelor) in einer ingenieurtechnischen Fachrichtung, beispielsweise Geomatik oder Vermessungswesen",
    "Fachhochschulstudium (Bachelor, Dipl. (FH)) in den Fachrichtungen Bauingenieurwesen, Architektur, Kunstgeschichte oder ähnlicher Fachrichtungen",
    "Studium der Raum- und Umweltplanung, Rechtswissenschaft oder Architektur",
    "Sachbearbeitung in der Laufbahnordnungsbehörde für die Laufbahnfachrichtung technische Dienste im Land Berlin",
    # Geographische Informationssysteme sind eine Aufgabe, kein Studienfach (Kartograph/in in Landshut, 28.12.2026)
    "Diplom-Ingenieur/in (FH) Kartographie oder vergleichbarer Studiengang Ihre Aufgaben sind die Pflege des Geographischen Informationssystems",
])
def test_only_foreign_degrees_still_drop_the_job(text):
    from hss_job_finder.filters.geography import geo_degree_mismatch
    assert geo_degree_mismatch(text)


def test_geographic_data_is_no_degree_in_geography():
    from hss_job_finder.filters.degrees import degree_match
    assert degree_match("Bachelor der Fachrichtungen Geomatik oder Kartographie Ihre Aufgaben: Pflege geographischer Daten", "geo")[0] != "own"
    assert degree_match("Abgeschlossenes Studium mit geographischem Schwerpunkt", "geo")[0] == "own"
    assert degree_match("Hochschulstudium (Dipl. Ing. (FH) oder Bachelor) der Fachrichtung Raumplanung oder Geographie", "geo")[0] == "own"


def test_ads_judged_by_the_old_rule_are_read_again():
    from hss_job_finder import details
    s = Job(source="Test", title="Stadtplaner*in (m/w/d)", url="https://x.example/stadtplaner")
    s.areas = ["geo_urban"]
    entry = {"v": details.CACHE_VERSION, "read": True, "date": "2026-12-28", "gm": "", "sm": {"geo": ["own", "Studium der Geographie"]}, "on": 1, "ph": 1, "nl": 1, "gp": 1, "dg": 2}
    assert details._usable(s, entry)
    assert not details._usable(s, {**entry, "gm": "Studium der Fachrichtung Stadtplanung, Raumplanung bzw"})
    assert details._usable(s, {**entry, "gm": "Studium der Elektrotechnik", "dg": 3})


@pytest.mark.parametrize("title", ["Leitung der Abteilung IV - Mobilität",
                                   "Leitung des Referates ÖPNV-Infrastrukturfinanzierung und -planung - BesGr. B 2 bzw. AT",
                                   "Bereichsleiter:in (m/w/d) für den Forschungsbereich Infrastruktur, Wirtschaft und Finanzen"])
def test_top_management_is_not_for_graduates(title):
    assert not areas(title) & set(F.GEO_AREAS)


# Wunsch vom 18.12.2026: auch verwandte Stellen in Berlin, deren verlangtes Studium ein Abschluss in Kulturgeographie
# erfüllt (Sozial-, Geistes-, Kulturwissenschaften, Geographie), auch wenn der Titel kein Geo-Wort enthält.
def test_fitting_degree_in_berlin_counts():
    text = "Voraussetzung: abgeschlossenes Hochschulstudium der Sozial- oder Kulturwissenschaften oder vergleichbar."
    assert "geo_degree" in areas("Referent*in für Grundsatzangelegenheiten (m/w/d)", description=text)
    # Nennt die Anzeige Geographie selbst, zählt die Stelle schon zu "Geographie & Raumforschung"
    text = "Voraussetzung: abgeschlossenes Hochschulstudium der Geographie oder vergleichbar."
    assert "geography" in areas("Referent*in für Grundsatzangelegenheiten (m/w/d)", description=text)


def test_fitting_degree_needs_a_fitting_subject():
    text = "Voraussetzung: abgeschlossenes Studium der Rechtswissenschaften (Zweites Staatsexamen)."
    assert "geo_degree" not in areas("Referent*in für Grundsatzangelegenheiten (m/w/d)", description=text)


def test_fitting_degree_only_in_berlin():
    text = "Abgeschlossenes Hochschulstudium der Sozialwissenschaften."
    job = Job(source="Arbeitsagentur", title="Referent*in Grundsatzfragen", url="u", place="München", description=text)
    assert "geo_degree" not in F.areas_of(job)


def test_degree_search_hit_is_kept_until_the_ad_is_read():
    """Treffer der Berlin-Suchen nach Studienfächern (field geo) mit einem Titel für Akademiker: vorläufig dabei,
    damit die Anzeige gelesen wird. Nach dem Lesen entscheidet der Text (rules.py)."""
    assert "geo_degree" in areas("Projektkoordinator*in (m/w/d)", field="geo")
    assert "geo_degree" not in areas("Projektkoordinator*in (m/w/d)")
    assert "geo_degree" not in areas("Busfahrer (m/w/d)", field="geo")


def test_degree_only_jobs_need_the_degree_in_the_ad():
    from hss_job_finder import rules
    drop = dict((m, f) for m, f in rules.exclusions({}))
    rule = next(f for m, f in drop.items() if "passender Abschluss" in m.lower() or "passenden abschluss" in m.lower())
    unread = Job(source="Arbeitsagentur", title="Projektkoordinator*in", url="u", place="Berlin")
    unread.areas = ["geo_degree"]
    read = Job(source="Arbeitsagentur", title="Projektkoordinator*in", url="u", place="Berlin",
               description="Sie haben ein abgeschlossenes Studium der Kulturwissenschaften oder Geographie.")
    read.areas = ["geo_degree"]
    assert rule(unread) and not rule(read)


def test_engineer_titles_stay_out_even_with_planning_words():
    """Meldung vom 18.12.2026: "Ingenieur (m/w/d) Architektur / Städtebau oder Raumplanung" (stellenanzeigen.de) ist
    eine Ingenieurstelle. Planungswörter im Titel nennen dort nur das verlangte Fach."""
    assert not areas("Ingenieur (m/w/d) Architektur / Städtebau oder Raumplanung") & set(F.GEO_AREAS)
    assert "geo_urban" in areas("Stadtplaner*in / Architekt*in (m/w/d)")


def test_comparable_alone_does_not_open_a_foreign_degree():
    from hss_job_finder.filters.geography import geo_degree_mismatch
    assert geo_degree_mismatch("Sie haben ein Studium der Architektur, des Städtebaus oder einen vergleichbaren Abschluss.")
    assert not geo_degree_mismatch("Studium der Stadtplanung, Geographie oder vergleichbar.")


def test_engineer_title_from_the_browser_script_stays_out():
    """Der Eintrag kam über das Browser-Skript (stellenanzeigen.de) mit gemerktem Bereich geo_urban."""
    j = Job(source="stellenanzeigen.de, Stadtplanung", title="Ingenieur (m/w/d) Architektur / Städtebau oder Raumplanung",
            url="u", place="Regensburg", manual=True, preset_area="geo_urban", field="geo")
    assert not F.score(j, areas=F.AREAS)


# Wunsch vom 19.12.2026: der Bereich bekommt einen Namen nach Inhalt, und in der Kulturgeographie stehen nur Stellen,
# deren Voraussetzungen ein Abschluss in Kulturgeographie erfüllt.
def test_related_area_has_a_topical_name():
    from hss_job_finder.filters.base import AREA_NAMES
    assert AREA_NAMES["geo_degree"] == "Gesellschaft, Kultur & Politik"


def _geo_rule(job):
    from hss_job_finder import rules
    return any(f(job) for m, f in rules.exclusions({}) if "Kulturgeographie" in m)


def test_geo_only_student_jobs_are_dropped():
    j = Job(source="x", title="Studentische Hilfskraft (m/w/x) Stadtentwicklung", url="u", place="Berlin",
            description="Sie sind an einer Hochschule eingeschrieben.", ad_read=True)
    j.areas = ["geo_urban"]
    assert _geo_rule(j)


def test_geo_only_jobs_wait_for_the_ad():
    j = Job(source="Arbeitsagentur", title="Sachbearbeitung Stadtentwicklung", url="u", place="Berlin")
    j.areas = ["geo_urban"]
    assert _geo_rule(j)
    j.description, j.ad_read = "Abgeschlossenes Studium der Geographie oder Stadtplanung.", True
    assert not _geo_rule(j)


def test_humanities_alone_is_not_enough():
    from hss_job_finder.filters.geography import fitting_degree
    assert not fitting_degree("Abgeschlossenes Studium der Geisteswissenschaften, bevorzugt Germanistik.")
    assert fitting_degree("Abgeschlossenes Studium der Geistes- oder Sozialwissenschaften.")


def test_degree_verdicts_survive_the_cache():
    """Durchsicht 19.12.2026: "Projektmanager Bau & Standortentwicklung" (Architektur, Bauingenieurwesen) und
    "Verkehrsplaner/in" (Diplom-Ingenieur) waren beim ersten Lesen draußen, in späteren Läufen ohne Anzeigentext
    (Angaben aus dem Merkzettel) aber wieder dabei. Das Urteil über das verlangte Fach wird deshalb gemerkt."""
    from hss_job_finder import facts, rules
    drop = dict((m, f) for m, f in rules.exclusions({}))
    foreign = next(f for m, f in drop.items() if "fremdem Fach" in m)
    fitting = next(f for m, f in drop.items() if "passenden Abschluss" in m)
    bau = Job(source="StepStone", title="Projektmanager Bau & Standortentwicklung (m/w/d)", url="u", place="Berlin")
    bau.areas = ["geo_urban"]
    facts.from_text(bau, "Erfolgreich abgeschlossenes Studium der Architektur, des Bauingenieurwesens oder einer "
                         "vergleichbaren Fachrichtung.", True)
    later = Job(source="StepStone", title=bau.title, url="u", place="Berlin")
    later.areas = ["geo_urban"]
    facts.from_cache(later, facts.to_cache(bau, "", True, 7, "2026-12-19"))
    assert foreign(later)
    koord = Job(source="Indeed", title="Projektkoordinator*in", url="u", place="Berlin")
    koord.areas = ["geo_degree"]
    facts.from_text(koord, "Sie haben ein abgeschlossenes Studium der Sozialwissenschaften.", True)
    again = Job(source="Indeed", title=koord.title, url="u", place="Berlin")
    again.areas = ["geo_degree"]
    facts.from_cache(again, facts.to_cache(koord, "", True, 7, "2026-12-19"))
    assert not fitting(again)


def test_the_read_ad_decides_not_the_occupation_of_the_job_centre():
    """28.12.2026: Potsdam und das Landesamt für Bauen und Verkehr nehmen ausdrücklich Geographie. Beim ersten Lesen blieben die Stellen, im nächsten
    Lauf stand vom Text nur noch das Urteil im Merkzettel, und der Beruf der Arbeitsagentur ("Ingenieur/in") strich sie."""
    from hss_job_finder import rules
    drop = next(f for m, f in rules.exclusions({}) if "fremdem Fach" in m)
    s = Job(source="Arbeitsagentur (Kulturgeographie)", title="Sachbearbeiter:in Räumliche Informationssysteme", url="u", context="Beruf laut Arbeitsagentur: Ingenieur/in - Vermessungstechnik")
    s.areas = ["geo_data"]
    assert drop(s)  # noch nicht gelesen: nur der Beruf ist bekannt
    s.ad_read = True
    assert not drop(s)
    s.geo_mis = "Studium der Elektrotechnik"
    assert drop(s)


def test_related_jobs_count_with_the_degree_the_ad_names():
    """Raum für Beteiligung in Charlottenburg (28.12.2026): "Abgeschlossenes Hochschulstudium (z.B. in ..., Geographie, Stadtplanung" endete für die Regel hinter "z.B.".
    Die genauere Prüfung der Passung hatte das Fach erkannt, zählte dort aber nicht."""
    from hss_job_finder import facts, rules
    drop = next(f for m, f in rules.exclusions({}) if "ohne passenden Abschluss" in m)

    def kept(text):
        s = Job(source="Arbeitsagentur (Kulturgeographie)", title="Projektmitarbeit (w/m/d) im Raum für Beteiligung", url="u")
        s.areas = ["geo_degree"]
        facts.from_text(s, text, True)
        return not drop(s)
    assert kept("Ihr Profil: Abgeschlossenes Hochschulstudium (z.B. in Sozialer Arbeit, Sozialwissenschaften, Public Design and Management, Geographie, Stadtplanung, oder vergleichbar)")
    assert kept("Abgeschlossenes Hochschulstudium, z. B. in Sozial-, Politik- oder Verwaltungswissenschaften oder einem vergleichbaren Studiengang")
    assert kept("Du verfügst über ein abgeschlossenes Hochschulstudium (Bachelor oder FH-Diplom) im Bereich Kulturmanagement, Kultur- oder Medienwissenschaft")
    assert not kept("Abgeschlossenes Studium der Informatik oder Wirtschaftsinformatik") and not kept("Wir suchen Verstärkung für unser Team.")
