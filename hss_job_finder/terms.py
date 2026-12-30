"""Suchbegriffe je Quelle und Bereich und die Einstellungen, mit denen eine Quelle sucht.

Ausgelagert aus cli.py (19.12.2026), damit Begriffe an einer Stelle stehen. Die Werte in config.yaml
(search_terms_<bereich>) gehen vor, die Listen hier gelten, wenn dort nichts steht.
"""
from __future__ import annotations

from .sources import arbeitsagentur, indeed

SOURCE_AREAS = {
    "goethe": {"daf"}, "daad": {"daf"}, "eures": {"daf"}, "tes": {"daf"}, "lehrerweltweit": {"daf", "degree"}, "aatg": {"daf", "german_studies"},
    "linguistlist": {"linguistics", "forensic", "computational_linguistics", "german_studies"},
}
DEFAULT_TERMS = {
    "arbeitsagentur": {
        "linguistics": ["Linguistik", "Sprachwissenschaft", "Linguist", "Germanistik", "Korpuslinguistik",
                       "Phonetik", "Terminologie", "Lexikographie"],
        "computational_linguistics": ["Computerlinguistik", "Computerlinguist", "NLP"],
        "humanities": ["Geisteswissenschaftler", "Lektorat", "Redaktion Verlag", "Korrektorat",
                                  "Wissenschaftskommunikation", "Kulturmanagement", "Volontariat", "Kulturvermittlung",
                                  "Redenschreiber", "Digital Humanities", "Hochschulkommunikation"],
        "annotation": ["Data Labeler"],
        "forensic": ["forensische Linguistik", "Autorenerkennung", "Sprechererkennung", "Audioanalyse", "Kriminalanalyst",
                     "OSINT", "Verfassungsschutz", "Landeskriminalamt", "Desinformation"],
        "german_studies": ["Germanistik", "Germanist", "Deutsche Philologie", "Literaturwissenschaft"],
        "language_services": ["Terminologie", "Terminologiemanager", "Lokalisierungsmanager", "Localization Manager",
                              "Leichte Sprache", "UX Writer", "Lexikografie", "Wörterbuch"],
        "education": ["Bildungsreferent", "Erwachsenenbildung", "E-Learning Autor", "Learning Content", "Studiengangmanager",
                      "Erasmus", "International Office Hochschule", "Studienberatung", "Weiterbildung Referent",
                      "Wissenschaftsmanagement", "Studiengangsentwicklung", "Instructional Designer",
                      "Studiengangskoordination"],
        "marketing": ["Content Marketing", "Social Media Manager", "Marketing Junior", "Referent Kommunikation",
                      "Öffentlichkeitsarbeit", "Texter", "Trainee Marketing", "Public Relations", "Pressereferent",
                      "Copywriter", "Kommunikationsmanager"],
        "editorial": ["Redakteur", "Online-Redakteur", "Content Redakteur", "Volontariat Redaktion", "Lektor Verlag",
                      "Korrektor", "Reporter"],
        "techwriting": ["Technischer Redakteur", "Technische Redaktion", "Technical Writer",
                        "Technische Dokumentation Redakteur", "Technischer Autor", "Redakteur Dokumentation"],
        # Kulturgeographie: nur in Berlin und Umgebung gesucht (geo_locations), Begriffe geprüft 18.12.2026
        "geo_urban": ["Stadtplanung", "Stadtentwicklung", "Stadterneuerung", "Städtebauförderung", "Quartiersmanagement",
                      "Quartiersentwicklung", "Regionalmanagement", "Regionalentwicklung", "Regionalplanung", "Raumplanung",
                      "Bauleitplanung", "Bürgerbeteiligung", "Wirtschaftsförderung", "Stadtforschung", "Wohnungsmarkt"],
        "geo_mobility": ["Verkehrsplanung", "Mobilitätsmanagement", "Mobilitätsplanung", "Radverkehr", "Verkehrswende"],
        "geo_data": ["Geoinformation", "Geodaten", "GIS Analyst", "Kartographie", "Standortanalyse", "Geomarketing"],
        "geo_climate": ["Klimaschutzmanager", "Klimaanpassung", "Klimaschutzkoordination", "Nachhaltigkeitsmanagement",
                        "Wärmeplanung", "Umweltbildung"],
        "geo_migration": ["Integrationsbeauftragte", "Integrationsmanagement", "Stadtteilkoordination", "Migration Vielfalt"],
        "geo_development": ["Entwicklungszusammenarbeit", "Entwicklungspolitik"],
        "geo_tourism": ["Tourismusmanagement", "Destinationsmanagement", "Stadtmarketing", "Citymanagement"],
        "geography": ["Geographie", "Geograph", "Humangeographie", "Raumforschung", "Demografie"],
        "geo_degree": ["Kulturgeographie", "Sozialwissenschaften", "Geistes- und Sozialwissenschaften", "Kulturwissenschaften",
                       "Politikwissenschaft", "Gesellschaftswissenschaften"],
        "degree": ["Quereinsteiger Hochschulabschluss", "Hochschulabschluss beliebige Fachrichtung", "Bachelor of Arts",
                      "Trainee Geisteswissenschaften", "Quereinstieg Akademiker", "Absolvent Geisteswissenschaften",
                      "Seiteneinstieg Lehrkraft", "Quereinstieg Lehramt"],
    },
    "indeed": {
        "linguistics": ["Linguist", "Sprachwissenschaft"],
        "computational_linguistics": ["Computerlinguist"],
        "humanities": ["Geisteswissenschaftler", "Lektorat"],
        "german_studies": ["Germanistik"],
        "techwriting": ["Technischer Redakteur", "Technical Writer"],
        "annotation": ["German Annotator", "AI Trainer German", "German Data Annotation"],
        "forensic": ["forensische Linguistik", "OSINT", "Kriminalanalyst", "Trust and Safety", "Verfassungsschutz", "Desinformation"],
        "marketing": ["Content Marketing", "Social Media Manager", "Texter", "Copywriter"],
        "language_services": ["Terminologe", "UX Writer", "Leichte Sprache", "Conversation Designer", "Localization Specialist German",
                              "Translation Project Manager"],
        "education": ["Bildungsreferent", "E-Learning Autor", "Instructional Designer"],
        "editorial": ["Redakteur", "Online Redakteur", "Lektorat"],
        "degree": ["Quereinsteiger Hochschulabschluss", "Bachelor of Arts", "Trainee Geisteswissenschaften", "Seiteneinstieg Lehrkraft"],
        "geo_urban": ["Stadtplanung", "Stadtentwicklung", "Quartiersmanagement", "Regionalmanagement", "Bürgerbeteiligung",
                      "Wirtschaftsförderung"],
        "geo_mobility": ["Verkehrsplanung", "Mobilitätsmanagement"],
        "geo_data": ["GIS", "Geoinformation"],
        "geo_climate": ["Klimaschutzmanager", "Klimaanpassung", "Nachhaltigkeitsmanagement"],
        "geo_migration": ["Integrationsbeauftragte"],
        "geo_development": ["Entwicklungszusammenarbeit"],
        "geography": ["Geographie"],
        "geo_degree": ["Sozialwissenschaften", "Kulturwissenschaften"],
    },
    "indeed_english": {
        "linguistics": ["linguist", "linguistics"],
        "computational_linguistics": ["computational linguist"],
        "german_studies": ["German studies"],
        "forensic": ["forensic linguist", "OSINT analyst", "threat assessment analyst",
                     "trust and safety analyst German"],
        "geo_urban": ["urban planner", "urban development"],
        "geo_mobility": ["mobility analyst"],
        "geo_data": ["GIS analyst", "geospatial analyst"],
        "geo_climate": ["sustainability manager", "climate adaptation"],
        "geography": ["urban research"],
    },
    "jobsacuk": {
        "daf": ["German"],
        "linguistics": ["linguistics"],
        "computational_linguistics": ["computational linguistics"],
        "german_studies": ["German studies"],
        "forensic": ["forensic linguistics", "forensic speech science"],
    },
}
# Zusätzliche Suchbegriffe, wenn in der Konfiguration Teilbereiche der Linguistik gewählt sind
SUBFIELD_TERMS = {
    "phonetics": ("Phonetik", "phonetics"), "phonology": ("Phonologie", "phonology"), "syntax": ("Syntax", "syntax"),
    "semantics": ("Semantik", "semantics"), "pragmatics": ("Pragmatik", "pragmatics"), "typology": ("Typologie", "linguistic typology"),
}


def _with_skipped_terms(place: dict, c: dict, name: str, areas: list[str], needed: set[str]) -> dict:
    """Kopie eines Suchorts. Nennt er Bereiche unter "without", stehen deren Begriffe unter skip_terms, außer ein anderer
    Bereich braucht sie auch (needed: die Begriffe für DaF)."""
    if not place.get("without"):
        return place
    skipped = []
    for area in areas:
        found = [] if area == "daf" else c.get(f"search_terms_{area}", DEFAULT_TERMS[name].get(area, []))
        if area in place["without"]:
            skipped += found
        else:
            needed = needed | set(found)
    return {**place, "skip_terms": [w for w in dict.fromkeys(skipped) if w not in needed]}


def source_terms(name: str, q: dict, areas: list[str], subfields: list[str]) -> dict:
    """Kopie der Quell-Einstellungen mit den Suchbegriffen aller gewählten Bereiche."""
    c = dict(q.get(name, {}))
    if name in ("arbeitsagentur", "indeed"):
        daf = c.get("search_terms") if "daf" in areas else None
        if "daf" in areas and not daf:
            daf = (arbeitsagentur.DEFAULT_TERMS if name == "arbeitsagentur" else indeed.GERMAN_TERMS)
        others = [w for b in areas if b != "daf"
                   for w in c.get(f"search_terms_{b}", DEFAULT_TERMS[name].get(b, []))]
        if name == "arbeitsagentur" and "linguistics" in areas:
            others += [SUBFIELD_TERMS[subf][0] for subf in subfields if subf in SUBFIELD_TERMS]
        c["search_terms"] = list(dict.fromkeys((daf or []) + others))
        if name == "arbeitsagentur":
            # Fachbegriffe der Linguistik: Treffer mit einem Titel ohne Fach (WiMi) bekommen den Begriff in den Kontext
            field = c.get("search_terms_linguistics", DEFAULT_TERMS[name]["linguistics"]) if "linguistics" in areas else []
            field += [SUBFIELD_TERMS[subf][0] for subf in subfields if subf in SUBFIELD_TERMS and "linguistics" in areas]
            c["field_terms"] = list(dict.fromkeys(field))
        # Bereiche mit sehr vielen Stellen (Marketing, Redaktion): nur im Umkreis und bundesweit mit Homeoffice.
        # Ein Begriff, den auch ein bundesweit gesuchter Bereich braucht (Lektorat), bleibt bundesweit.
        local_areas = c.get("local_areas", [])
        nationwide = set(daf or []) | {w for b in areas if b != "daf" and b not in local_areas
                                       for w in c.get(f"search_terms_{b}", DEFAULT_TERMS[name].get(b, []))}
        c["local_terms"] = [w for b in areas if b in local_areas
                            for w in c.get(f"search_terms_{b}", DEFAULT_TERMS[name].get(b, [])) if w not in nationwide]
        # without: [marketing] an einem Ort: Begriffe, die nur diese Bereiche brauchen, sucht das Tool dort nicht
        for key in ("locations", "more_locations"):
            if c.get(key):
                c[key] = [_with_skipped_terms(p, c, name, areas, set(daf or [])) for p in c[key]]
    if name == "indeed":
        en_daf = (c.get("search_terms_english") or indeed.ENGLISH_TERMS) if "daf" in areas else []
        en_other = [w for b in areas if b != "daf"
                      for w in c.get(f"search_terms_english_{b}", DEFAULT_TERMS["indeed_english"].get(b, []))]
        c["search_terms_english"] = list(dict.fromkeys(en_daf + en_other))
        # areas_outside_eu: außerhalb von EU, EWR und Schweiz nur Begriffe dieser Bereiche suchen (siehe rules.out_of_reach)
        few = c.get("areas_outside_eu")
        if few is not None:
            c["terms_outside_eu"] = list(dict.fromkeys((en_daf if "daf" in few else []) + [
                w for b in areas if b != "daf" and b in few
                for w in c.get(f"search_terms_english_{b}", DEFAULT_TERMS["indeed_english"].get(b, []))]))
        # Im Ausland zusätzlich in der Landessprache: deutsche Begriffe in Österreich und der Schweiz, französische
        # und spanische aus search_terms_french_<bereich> bzw. search_terms_spanish_<bereich>
        c["terms_by_language"] = {"de": c["search_terms"]}
        for code, language in (("fr", "french"), ("es", "spanish"), ("nl", "dutch")):
            daf_terms = c.get(f"search_terms_{language}", []) if "daf" in areas else []
            c["terms_by_language"][code] = list(dict.fromkeys(
                daf_terms + [w for b in areas if b != "daf" for w in c.get(f"search_terms_{language}_{b}", [])]))
        c["germany"] = c.get("germany", True) and bool(c["search_terms"])
        c["daf"] = "daf" in areas
    if name == "jobsacuk":
        terms = [w for b in areas for w in c.get(f"search_terms_{b}", DEFAULT_TERMS["jobsacuk"].get(b, []))]
        if "linguistics" in areas:
            terms += [SUBFIELD_TERMS[subf][1] for subf in subfields if subf in SUBFIELD_TERMS]
        c["search_terms"] = list(dict.fromkeys(terms))
    return c


GEO_LOCATIONS = [{"where": "Berlin", "radius": 50}]  # Berlin mit Umland, Potsdam liegt rund 30 km vom Zentrum


def geo_terms(name: str, q: dict, geo_areas: list[str]) -> dict:
    """Einstellungen für die Suche der Kulturgeographie: nur ihre Begriffe, nur in Berlin und Umgebung
    (geo_locations in der config.yaml), nicht bundesweit, nicht im Ausland und nicht ortsunabhängig."""
    c = source_terms(name, q, geo_areas, [])
    places = q.get(name, {}).get("geo_locations") or GEO_LOCATIONS
    c["local_terms"], c["field_terms"], c["more_locations"], c["search_terms_home"] = [], [], [], []
    if name == "arbeitsagentur":
        c["locations"] = places
    if name == "indeed":
        # Indeed Deutschland versteht auch englische Titel ("Urban Planner"), sie laufen deshalb mit in Berlin
        c["search_terms"] = list(dict.fromkeys(c["search_terms"] + c.get("search_terms_english", [])))
        c.update(location=places[0]["where"], radius=places[0].get("radius", 50), nationwide=False, remote=False,
                 abroad=False, linkedin=False)
    return c
