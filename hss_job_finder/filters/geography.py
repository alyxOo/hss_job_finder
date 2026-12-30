"""Kulturgeographie (Humangeographie): eigenes Fachgebiet neben Linguistik und DaF, mit Schwerpunkt Berlin.

Recherche 18.12.2026, wohin Absolventinnen und Absolventen gehen:
- HU Berlin, Geographisches Institut, Veranstaltungsarchiv Berufspraxis: Senatsverwaltung für Stadtentwicklung,
  Bezirksämter (Klimaschutzbeauftragte, sozialraumorientierte Planungskoordination, Fußverkehrsplanung),
  Gemeinsame Landesplanung Berlin-Brandenburg, Quartiersmanagement (S.T.E.R.N., degewo), Regionalmanagement,
  Umweltbüros, Bildungs- und Migrationsvereine, Immobilien- und Geodatenfirmen.
- FAU Erlangen, M.A. Kulturgeographie: Politik- und Wirtschaftsberatung, Stadt- und Regionalentwicklung,
  Nachhaltigkeitsplanung, Wirtschaftsförderung, Bildungsarbeit, Geodatenanalyse und Marktforschung.
- Uni Göttingen und Uni Marburg (Career Service): Planung, Behörden, Umwelt und Klima, GIS, Tourismus,
  Entwicklungszusammenarbeit, Forschung. Branchen der Stellen für Geographen (Wissenschaftsladen Bonn 2011):
  Stadt-, Verkehrs- und Regionalplanung 46 %, Forschung 34 %, Klimaschutz 18 %, Umweltbildung 17 %, GIS 17 %.
- Arbeitsagentur Berlin (Suche vom 18.12.2026): so heißen die Stellen tatsächlich, etwa "Programmsteuerung
  Städtebauförderung", "Sachbearbeitung in der bezirklichen Klimaleitstelle", "Sachbearbeiter Regionalplanung",
  "Koordinator/in für Quartiersentwicklung". Als Beruf wählen die Arbeitgeber oft "Stadt- und Regionalplaner/in",
  "Geograf/in", "Geoinformatiker/in" oder "Klimaschutzmanager/in".

Bereiche: Stadt- und Regionalentwicklung, Mobilität, Geodaten, Klima, Migration, Entwicklungszusammenarbeit,
Tourismus und Geographie im engeren Sinn (Forschung, Stellen, die Geographie nennen).
"""
from __future__ import annotations

import re

from ..model import Job
from .base import I
from .degrees import BEFORE, AFTER, GEOGRAPHY, SENTENCE_END, asked_degrees

GEO_URBAN = re.compile(
    r"stadtplan\w*|stadtentwickl\w*|stadterneuer\w*|städtebau\w*|stadtumbau|stadtteilentwickl\w*|"
    r"stadt-\s+und\s+regional\w*|stadt-,\s+regional\w*|"
    r"quartiersmanag\w*|quartiersentwickl\w*|quartiersarbeit|quartierskoordin\w*|quartiersbüro|kiezmanag\w*|"
    r"regionalmanag\w*|regionalentwickl\w*|regionalplan\w*|regionalberat\w*|landesplan\w*|raumplan\w*|raumordnung\w*|"
    r"raumentwickl\w*|raumbeobacht\w*|bauleitplan\w*|flächennutzungsplan\w*|ortsentwickl\w*|dorfentwickl\w*|"
    r"gemeindeentwickl\w*|kommunalentwickl\w*|kommunalberat\w*|innenstadtentwickl\w*|zentrenentwickl\w*|lebendige\s+zentren|"
    r"wohnungsmarkt\w*|wohnungspolit\w*|wohnraumversorg\w*|mietenpolit\w*|wohnungsbauförder\w*|"
    r"sozialraum\w*|planungskoordin\w*|sanierungsgebiet\w*|"
    r"bürger\w*beteiligung|öffentlichkeitsbeteiligung|beteiligungsverfahren|beteiligungsprozess\w*|partizipationsprozess\w*|"
    r"wirtschaftsförder\w*|standortentwickl\w*|standortmarketing|stadtmarketing|regionalmarketing|"
    r"city\s*-?manag\w*|innenstadtmanag\w*|zentrenmanag\w*|business\s+improvement\s+district|"
    r"smart\s+city|stadtforsch\w*|urban\s+(?:planner|planning|development|regeneration|innovation|research|studies|"
    r"design(?:er)?|policy|data|transformation)|urbanist\w*|city\s+planner|town\s+planner|regional\s+planner|spatial\s+planner|"
    r"placemaking|immobilienresearch|research\s+analyst\s+real\s+estate|real\s+estate\s+research|wohnungsmarktanaly\w*", I)
GEO_MOBILITY = re.compile(
    r"verkehrsplan\w*|verkehrswegeplan\w*|mobilitätsplan\w*|mobilitätsmanag\w*|mobilitätskonzept\w*|mobilitätswende|"
    r"verkehrswende|verkehrspolit\w*|mobilitätsforsch\w*|verkehrsforsch\w*|radverkehr\w*|fußverkehr\w*|fahrradbeauftrag\w*|"
    r"nahverkehr\w*|\böpnv\b|angebotsplan\w*|"
    r"mobility\s+(?:planner|planning|manager|management|analyst|consultant|research\w*|policy)|transport\s+(?:planner|planning|policy|analyst)|"
    r"sustainable\s+mobility|(?:abteilung|referat\w*)\s+\w*\s*-?\s*mobilität|stadtentwicklung\s+und\s+mobilität", I)
GEO_DATA = re.compile(
    r"\bgis\b|geoinformation\w*|geodaten\w*|geoinformatik|räumliche\w*\s+informationssystem\w*|kartograph\w*|kartograf\w*|"
    r"geovisuali\w*|geoanaly\w*|geomarketing|standortanaly\w*|location\s+(?:intelligence|analyst)|geospatial|"
    r"spatial\s+(?:data|analyst|analysis|analytics)|fernerkund\w*|remote\s+sensing|raumbezogene\w*\s+daten|"
    r"expansion\s*-?\s*manag\w*|standortplan\w*|standortsuche|site\s+selection", I)
GEO_CLIMATE = re.compile(
    r"klimaschutz\w*|klimaanpass\w*|klimaleitstelle|klimaresilien\w*|klimafolgen\w*|hitzeschutz\w*|klimawerkstadt|"
    r"klimaneutral\w*\s+(?:kommune|stadt|quartier)|klimakoordin\w*|klimamanag\w*|"
    r"nachhaltigkeitsmanag\w*|nachhaltigkeitskoordin\w*|nachhaltigkeitsbeauftrag\w*|nachhaltigkeitsreferent\w*|"
    r"nachhaltigkeitsstrateg\w*|nachhaltige\w*\s+(?:stadt|stadtentwicklung|entwicklung)|"
    r"umweltbildung|bildung\s+für\s+nachhaltige\s+entwicklung|\bbne\b|globales\s+lernen|lokale\s+agenda|"
    r"wärmeplan\w*|energiewende\s+(?:in\s+der\s+)?kommun\w*|umweltpolit\w*|freiraumentwickl\w*|"
    # Verbände und Stiftungen in Berlin (GoodJobs, Durchsicht 30.12.2026)
    r"\bclimate\s+(?:days?|week|action)\b|klima-?allianz|(?:kohle|gas)ausstieg|(?:referent|projekt|koordinat)\w*[^.|]{0,40}\b(?:erneuerbare|energiewende)|"
    r"climate\s+(?:adaptation|policy|resilience|change\s+(?:officer|manager|analyst))|"
    r"sustainability\s+(?:manager|officer|consultant|analyst|coordinator|specialist)", I)
GEO_MIGRATION = re.compile(
    r"integrationsbeauftrag\w*|integrationsmanag\w*|integrationskoordin\w*|integrationsbüro|integrationsplan\w*|"
    r"migrationsforsch\w*|migrationspolit\w*|migration\s*(?:&|und)\s*(?:vielfalt|integration|teilhabe)|"
    r"referent\w*\s+(?:für\s+)?migration|teilhabekoordin\w*|flüchtlingskoordin\w*|geflüchtetenkoordin\w*|"
    r"stadtteilkoordin\w*|stadtteilarbeit|stadtteilmanag\w*|gemeinwesenarbeit|nachbarschaftsarbeit|"
    r"migration\s+(?:policy|research\w*|officer|analyst)|integration\s+(?:officer|manager)\s+(?:migra|refug)\w*", I)
GEO_DEVELOPMENT = re.compile(
    r"entwicklungszusammenarbeit|entwicklungspolit\w*|internationale\w*\s+zusammenarbeit|development\s+cooperation|"
    r"international\s+development|eine[-\s]welt|fairer?\s+handel", I)
GEO_TOURISM = re.compile(
    r"tourismus(?!kauf)\w*|touristi\w*\s+(?:entwickl|marketing|manag)\w*|destination\w*\s*manag\w*|destinationsentwickl\w*|"
    r"besucherlenkung|tourism\s+(?:manager|development|officer|planner)", I)
GEO_RESEARCH = re.compile(
    r"geograph\w*|geograf\w*|humangeograph\w*|kulturgeograph\w*|sozialgeograph\w*|wirtschaftsgeograph\w*|"
    r"raumforsch\w*|raumbezog\w*|regionalforsch\w*|demograph\w*|demograf\w*|bevölkerungsforsch\w*|"
    r"bevölkerungsentwickl\w*|sozialstrukturanaly\w*|human\s+geograph\w*|urban\s+geograph\w*|geography", I)

AREA_PATTERNS = (("geo_urban", GEO_URBAN), ("geo_mobility", GEO_MOBILITY), ("geo_data", GEO_DATA),
                 ("geo_climate", GEO_CLIMATE), ("geo_migration", GEO_MIGRATION), ("geo_development", GEO_DEVELOPMENT),
                 ("geo_tourism", GEO_TOURISM), ("geography", GEO_RESEARCH))

# Beruf, den der Arbeitgeber bei der Arbeitsagentur wählt (steht dort im Kontext). Diese Berufe sind eindeutig.
OCCUPATION = (
    # "Wirtschaftsförderer/-förderin" nicht: brachte im Lauf vom 18.12.2026 nur eine Botschaftsstelle für Wirtschaftspolitik
    ("geo_urban", re.compile(r"stadt-\s+und\s+regionalplaner/in|raumplaner/in|regionalmanager/in|quartiersmanager/in", I)),
    ("geo_mobility", re.compile(r"verkehrsplaner/in|mobilitätsmanager/in", I)),
    ("geo_data", re.compile(r"geoinformatiker/in(?!\s*-\s*(?:it|software))|kartograf/in|kartograph/in", I)),
    ("geo_climate", re.compile(r"klimaschutzmanager/in|nachhaltigkeitsmanager/in|umweltbildner/in", I)),
    ("geography", re.compile(r"\bgeograf/in|\bgeograph/in", I)),
)

# Immer ausgeschlossen, mit Begründung:
# - Lehrkräfte: Schuldienst verlangt Lehramt, auch für Erdkunde
# - Pflege, Erziehung und Sozialarbeit: verlangen eine staatliche Anerkennung (Soziale Arbeit, Erzieher)
# - Ausbildungsberufe und Handwerk, Fahrdienst, Gastronomie, Reisebüro, Hausverwaltung, Makler
# - Softwareentwicklung, IT-Betrieb und reine GIS-Technik (Entwickler, DevOps, Administratoren): Informatikstellen
# - Physische Geographie und Labor (Geologie, Hydrologie, Bodenkunde, Meteorologie): kein Feld der Kulturgeographie
# - Recht, Buchhaltung, Vertrieb, Callcenter; "GIS" als Schaltanlage (Gas Insulated Switchgear), Datenmigration in der IT
GEO_NOT = re.compile(
    r"lehrer\w*|lehrkr(?:aft|äfte)\w*|fachlehr\w*|referendar\w*|\bteacher\b|"
    r"erzieher\w*|sozialarbeiter\w*|sozialpädagog\w*|heilpädagog\w*|heilerzieh\w*|kita\b|pflege\w*|"
    r"auszubildend\w*|\bazubi\b|ausbildung\s+zu[mr]?\b|meister\w*|handwerk\w*|monteur\w*|elektriker\w*|mechatroniker\w*|"
    r"fahrer\w*|disponent\w*|lokführer\w*|zugbegleit\w*|fahrdienst\w*|busfahr\w*|"
    r"tourismuskauf\w*|reiseverkehrskauf\w*|reisebüro\w*|reiseberater\w*|rezeption\w*|hotelfach\w*|\bkoch\b|köchin|"
    r"servicekraft|kellner\w*|barkeeper|housekeeping|"
    r"hausmeister\w*|hauswart\w*|hausverwalt\w*|objektbetreu\w*|immobilienmakler\w*|immobilienkauf\w*|makler\w*|"
    r"betriebskosten\w*|"
    r"softwareentwickl\w*|software\s*-?\s*(?:engineer|developer|entwickler)|developer|entwickler(?:in|\*in|:in|/in)?\b|"
    r"programmier\w*|devops|devsecops|python\w*|\bjava\b|systemadministr\w*|administrator\w*|it-?administr\w*|"
    r"systemarchitekt\w*|system\s+architect|solution\s+architect|\bsap\b|data\s+migration|cloud|"
    r"geolog\w*|hydrogeolog\w*|hydrolog\w*|bodenkund\w*|meteorolog\w*|geophysi\w*|geochemi\w*|planetolog\w*|"
    r"limnolog\w*|glaziolog\w*|laborant\w*|laborleit\w*|"
    r"jurist\w*|volljurist\w*|rechtsanwalt\w*|rechtsreferendar\w*|justiziar\w*|buchhalt\w*|controller\w*|controlling|"
    r"steuerfach\w*|vertrieb\w*|\bsales\b|callcenter\w*|kundenberat\w*|kundenservice|"
    r"switchgear|insulated|it-?support|helpdesk|call\s*-?\s*cent(?:er|re)|kundendienst|mediaberat\w*|"
    r"geschäftszimmer|vorzimmer|sekretariat\w*|"
    # Abteilungs- und Bereichsleitungen, B-Besoldung: Führungsämter, keine Stellen für Absolventen (Lauf 18.12.2026)
    r"abteilungsleit\w*|leitung\s+der\s+abteilung|bereichsleit\w*|besgr\.?\s*b\s*\d|"
    # Qualitäts- und Prozessmanagement in Unternehmen (Dussmann, Lauf vom 18.12.2026): verlangt Technik oder BWL
    r"qualitäts\w*|geschäftsprozess\w*|"
    r"netzdokumentation|\bcad\b|bauzeichner\w*|"
    # Kontrolle und Auskunft im Nahverkehr (Durchsicht 30.12.2026)
    r"niederlassungsleit\w*|liegenschaftsmanag\w*|fahrausweis\w*|sicherheitsmitarbeit\w*|hundeführ\w*|kundenbetreu\w*", I)
# Technik- und Baustellen: verlangen meist ein Ingenieur- oder Architekturstudium. Sie bleiben, wenn der Titel
# zugleich Geographie oder Stadt-, Raum- oder Regionalplanung nennt ("Stadtplaner*in / Architekt*in").
GEO_TECHNICAL = re.compile(r"ingenieur\w*|engineer\w*|techniker\w*|architekt\w*|architect\w*|vermessung\w*|geomatiker\w*|"
                           r"kataster\w*|tiefbau\w*|hochbau\w*|straßenbau\w*|straßenentwurf\w*|bauleiter\w*|bauleitung\b|"
                           r"technische\w*\s+sachbearbeit\w*|bauaufsicht|bauüberwach\w*|landespfleg\w*|landschaftsarchitekt\w*|gartenbau\w*|\bbim\b", I)
GEO_PLANNING_WORD = re.compile(r"geograph\w*|geograf\w*|stadtplan\w*|raumplan\w*|regionalplan\w*|stadt-\s+und\s+regionalplan\w*", I)
# Titel, die ein anderes Fach verlangen: Stellen an geographischen Instituten oder bei Stadtforschern, die aber
# Volkswirtschaft, Jura, Informatik oder Betriebswirtschaft brauchen
OTHER_DISCIPLINE = re.compile(r"\(vwl\)|volkswirt\w*|finanzwissenschaft\w*|\(bwl\)|betriebswirt\w*|informatik(?!er)|"
                              r"wirtschaftsinformatik|rechtswissenschaft\w*|medizin\w*|chemie|physik|biologie|"
                              r"finanzen\s+und\s+controlling|personal\w*\s+(?:referent|sachbearbeit)\w*|hr\s+manag\w*", I)
# "Beteiligungsmanagement" bei Finanzbehörden meint Unternehmensbeteiligungen, "Integration" in der IT Schnittstellen
FALSE_FRIENDS = re.compile(r"beteiligungsmanag\w*|beteiligungscontroll\w*|systemintegration|integration\s+engineer|"
                           r"data\s+integration|\bgis\s*-?\s*(?:entwickl|engineer|develop)\w*|tourismusabgabe|national\s+geographic", I)

RESEARCH_TITLE = re.compile(r"wissenschaftlich|\bwiss\.|akademische\w*(?:[/*:_]\w*)?\s+mitarbeit|research|forschung|studentische\w*|"
                            r"hilfskraft|lecturer|professor|professur|postdoc|praedoc|prädoc|doktorand|promotion|"
                            r"projektmitarbeit|projektkoordin\w*|referent\w*", I)
# Fachwörter im Umfeld einer Forschungsstelle (Feed-Text, Institutsname): Stelle ist geographisch
FIELD_CONTEXT = re.compile(r"geograph\w*|geograf\w*|stadtforsch\w*|stadt-\s+und\s+regional\w*|raumplanung|raumforsch\w*|"
                           r"stadtentwickl\w*|regionalentwickl\w*|urban\s+(?:studies|research|planning|geograph\w*)|"
                           r"human\s+geograph\w*|humangeograph\w*|kulturgeograph\w*|migrationsforsch\w*|mobilitätsforsch\w*", I)
# Ein Studium der Geographie oder Stadtplanung im Anzeigentext (Indeed liefert ihn mit)
GEO_DEGREE = re.compile(r"(studium|abschluss|degree|master|bachelor|diplom)[^.\n]{0,80}\b(geograph\w*|geograf\w*|"
                        r"humangeograph\w*|kulturgeograph\w*|stadt-\s*(?:und\s+regional)?planung|raumplanung|urban\s+planning|"
                        r"human\s+geography|geography)", I)

GEO_AREAS = ("geo_urban", "geo_mobility", "geo_data", "geo_climate", "geo_migration", "geo_development", "geo_tourism",
             "geography", "geo_degree")

# Verwandte Stellen (Wunsch vom 18.12.2026): Stellen in Berlin und Umgebung, deren verlangtes Studium ein Abschluss
# in Kulturgeographie erfüllt, auch ohne Geo-Wort im Titel. An der FAU ist Kulturgeographie ein B.A./M.A., kombinierbar
# mit Politikwissenschaft, Soziologie und Geistes- und Sozialwissenschaften. Ein bloßes "vergleichbar" reicht nicht,
# die Anzeige muss ein passendes Fach oder "beliebige Fachrichtung" nennen. "Geisteswissenschaften" allein reicht nicht
# (meist Germanistik oder Literatur gemeint, Entscheidung vom 19.12.2026), "Geistes- oder Sozialwissenschaften" schon.
DEGREE_SUBJECT = re.compile(GEOGRAPHY + r"|sozialwiss\w*|social\s+science\w*|"
                            r"gesellschaftswiss\w*|kulturwiss\w*|cultural\s+studies|"
                            r"regionalwiss\w*|raumwiss\w*|politikwiss\w*|politologie|political\s+science|soziolog\w*|"
                            r"sociology|urban\s+studies|area\s+studies|beliebige\w*\s+fachrichtung\w*|"
                            r"alle\w*\s+fachrichtungen|jede\w*\s+fachrichtung|any\s+(?:discipline|field)", I)
# Titel, unter denen Akademikerinnen arbeiten: nur sie werden aus den Suchen nach Studienfächern vorläufig behalten
ACADEMIC_ROLE = re.compile(r"referent\w*|sachbearbeit\w*|sachgebiet\w*|koordinat\w*|projekt\w*|wiss\w*|"
                           r"mitarbeiter\w*|berater\w*|beratung|analyst\w*|manager\w*|management|planer\w*|planung|"
                           r"fachkraft|fachreferent\w*|beauftragte\w*|consultant|officer|researcher|assistent\w*|"
                           r"trainee|volont\w*|dozent\w*|bildungsreferent\w*|leitung|koordination", I)


def fitting_degree(text: str) -> str:
    """Satz der Anzeige, in dem ein Studium verlangt wird, das ein Abschluss in Kulturgeographie erfüllt."""
    for m in DEGREE_SENTENCE.finditer(text or ""):
        if DEGREE_SUBJECT.search(m.group(0)):
            return m.group(0).strip()[:200]
    return ""


# Ingenieurtitel bleiben immer draußen, auch mit Planungswort: "Ingenieur (m/w/d) Architektur / Städtebau oder
# Raumplanung" (Meldung vom 18.12.2026) nennt dort nur das verlangte Fach. Architektur zusammen mit Stadtplanung bleibt.
ENGINEER_TITLE = re.compile(r"ingenieur\w*|engineer\w*|techniker\w*|vermessung\w*|geomatiker\w*|bauleiter\w*|bauleitung\b", I)


def excluded(title: str) -> bool:
    """Titel, die nie in die Kulturgeographie gehören."""
    if GEO_NOT.search(title) or FALSE_FRIENDS.search(title) or ENGINEER_TITLE.search(title):
        return True
    return bool(GEO_TECHNICAL.search(title)) and not GEO_PLANNING_WORD.search(title)


def _geography(posting: Job, title: str) -> dict[str, int]:
    """Bereiche der Kulturgeographie mit Punkten. Leer, wenn die Stelle nicht dazugehört."""
    if not title or excluded(title):
        return {}
    found = {area: 6 for area, pattern in AREA_PATTERNS if pattern.search(title)}
    # "Geograph" im Titel einer Lehrstelle für Erdkunde ist schon ausgeschlossen. Ein Institut für Geographie im
    # Titel einer Forschungsstelle zählt, eine Professur für Geologie nicht (GEO_NOT).
    context = posting.context or ""
    if not found:
        for area, pattern in OCCUPATION:
            if pattern.search(context):
                found[area] = 3
                break
    if not found and OTHER_DISCIPLINE.search(title):
        return {}
    if not found and RESEARCH_TITLE.search(title) and FIELD_CONTEXT.search(context):
        found["geography"] = 3
    if not found and GEO_DEGREE.search(posting.description or ""):
        found["geography"] = 2
    # Seiten, die nur Stellen der Stadt- und Raumforschung zeigen (Difu, IRS, ARL): Forschungs- und Projektstellen
    if not found and posting.preset_area in GEO_AREAS and RESEARCH_TITLE.search(title):
        found[posting.preset_area] = 2
    # Verwandte Stellen in Berlin: passendes Studium laut Anzeigentext, oder vorläufig ein Treffer der Berlin-Suchen
    # nach Studienfächern mit einem Titel für Akademiker (rules.py streicht ihn, wenn die Anzeige es nicht bestätigt)
    if not found and near_berlin(posting):
        if fitting_degree(f"{posting.context}\n{posting.description}"):
            found["geo_degree"] = 2
        elif posting.field == "geo" and ACADEMIC_ROLE.search(title):
            found["geo_degree"] = 1
    return found


# Berlin und Umland für Stellen aus den Suchen für Linguistik und DaF: Ortsnamen im Umkreis von etwa 50 km,
# Postleitzahlen von Berlin und Brandenburg (10xxx bis 16xxx) und die Kürzel BE und BB bei Indeed
NEAR_BERLIN = re.compile(
    r"\bberlin\b|\bbrandenburg\b|\bpotsdam\b|,\s*(?:BE|BB)\b|\b1[0-6]\d{3}\b|"
    r"\b(?:teltow|kleinmachnow|stahnsdorf|erkner|falkensee|oranienburg|bernau|hennigsdorf|hoppegarten|schönefeld|"
    r"königs\s+wusterhausen|ludwigsfelde|blankenfelde|mahlow|zossen|strausberg|neuenhagen|eberswalde|fürstenwalde|"
    r"nauen|werder|luckenwalde|ketzin|brieselang|wildau|zeuthen|rüdersdorf|schöneiche|woltersdorf|panketal|wandlitz|"
    r"velten|hohen\s+neuendorf|birkenwerder|glienicke|dallgow|wustermark|michendorf|beelitz|trebbin|mittenwalde|"
    r"eichwalde|schulzendorf|großbeeren|rangsdorf|petershagen|fredersdorf|schwielowsee|nuthetal|kremmen|"
    r"leegebruch|mühlenbecker\s+land|ahrensfelde|werneuchen)\b", I)


def near_berlin(posting: Job) -> bool:
    return bool(NEAR_BERLIN.search(f"{posting.place} | {posting.address}")) and not posting.abroad


# Nach dem Lesen der Anzeige (rules.py): Stellen, die nur ein fremdes Fach verlangen. Prüfung aller 70 Treffer des
# Laufs vom 18.12.2026: "Sachbearbeiter:in Klimaschutz" verlangt Umweltingenieurwesen, "Gruppenleitung
# Städtebauförderung" einen Master in Stadt- und Regionalplanung oder Städtebau, bei der Arbeitsagentur sind
# Bau- und Juristenstellen am gewählten Beruf zu erkennen.
DEGREE_SENTENCE = re.compile(r"[^.\n*•]*(?:studium|hochschulabschluss|studienabschluss|masterabschluss|bachelorabschluss|"
                             r"diplom|degree|fachrichtung)[^.\n*•]*", I)
FOREIGN_DEGREE = re.compile(r"ingenieur\w*|engineering|architekt\w*|architecture|umwelttechnik|energietechnik|"
                            r"versorgungstechnik|gebäudetechnik|elektrotechnik|maschinenbau|informatik|computer\s+science|"
                            r"betriebswirt\w*|\bbwl\b|volkswirt\w*|\bvwl\b|wirtschaftswissenschaft\w*|rechtswissenschaft\w*|"
                            r"\bjura\b|\blaw\b|städtebau|stadt-\s+und\s+regionalplanung|raumplanung|bauwesen|landschaftsarchitekt\w*|"
                            r"vermessung\w*|geodäsie|technische\w*\s+dienst", I)
# Abschlusswörter, an denen die Regel über fremde Fächer ansetzt
DEGREE_KEY = re.compile(r"\w*(?:studium|hochschulabschluss|studienabschluss|masterabschluss|bachelorabschluss|diplom|degree|fachrichtung)\w*", I)
# Fächer und Formeln, unter die eine Kulturgeographin fällt, auch verkürzt aufgezählt ("Politik- oder Wirtschaftswissenschaften")
FITTING_DEGREE = re.compile(GEOGRAPHY + r"|\b(?:sozial|politik|kultur|geistes|gesellschafts|umwelt|verwaltungs|regional|raum)-\s*"
                            r"(?:(?:,|/|und|oder|bzw\.?|&|sowie)\s*(?:\w+-\s*|sozial\s+)?){1,4}\w*(?:wissenschaft|bezogen)\w*|sozialwiss\w*|social\s+science\w*|politikwiss\w*|"
                            r"political\s+science|soziolog\w*|umweltwiss\w*|environmental\s+(?:science|studies)|"
                            r"nachhaltigkeitswiss\w*|kulturwiss\w*|geisteswiss\w*|regionalwiss\w*|raumwiss\w*|"
                            r"verwaltungswiss\w*|urban\s+(?:studies|planning)|naturwissenschaft\w*|"
                            r"vergleichbar\w*|ähnlich\w*|verwandt\w*|einschlägig\w*|beliebig\w*|"
                            r"similar|related|equivalent|relevant\w*", I)
# Dieselben Fächer ohne die allgemeinen Wörter (vergleichbar, verwandt, einschlägig …)
FITTING_SUBJECT = re.compile(FITTING_DEGREE.pattern.split("|vergleichbar")[0], I)
FOREIGN_OCCUPATION = re.compile(r"ingenieur/in|bauingenieur|jurist/in|architekt/in|tiefbau|vermessung|bauzeichner|"
                                r"facility-manager|immobilienkauf|softwareentwickler|informatiker", I)


def geo_degree_mismatch(text: str, context: str = "") -> str:
    """Textstelle, an der die Anzeige nur ein fremdes Fach verlangt, oder der fremde Beruf bei der Arbeitsagentur.
    Leer, wenn die Stelle einer Kulturgeographin offensteht oder die Anzeige nichts dazu sagt."""
    text = text or ""
    # Ein passendes Fach genügt, auch in einem eigenen Satz ("Alternativ ... der Fachrichtung Geographie")
    if any(FITTING_SUBJECT.search(span) for _, _, span in asked_degrees(text)):
        return ""
    ends = [0, *(m.end() for m in SENTENCE_END.finditer(text)), len(text)]
    for m in DEGREE_KEY.finditer(text):
        start, end = max(e for e in ends if e <= m.start()), min(e for e in ends if e >= m.end())
        # Das fremde Fach muss beim Abschluss stehen: Viele Anzeigen haben keine Satzzeichen, und die Aufgaben nennen oft
        # Städtebau oder Architektur. Ein bloßes "oder vergleichbar" öffnet die Stelle nicht (Meldung vom 18.12.2026).
        beside = text[max(start, m.start() - BEFORE):min(end, m.end() + AFTER)]
        if FOREIGN_DEGREE.search(beside) and not FITTING_SUBJECT.search(text[start:end]):
            return beside.strip()[:200]
    occupation = FOREIGN_OCCUPATION.search(context or "")
    if occupation and not FITTING_DEGREE.search(text):
        return f"Beruf laut Arbeitsagentur: {occupation.group(0)}"
    return ""
