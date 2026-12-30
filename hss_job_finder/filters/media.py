"""Marketing und Kommunikation, Redaktion und Lektorat."""
from __future__ import annotations

import re

from .base import I
from .techwriting import QUALIFICATION, TECHWRITING_TITLE
from .linguistics import OTHER_MARKET
from .annotation import ANNOTATION_GERMAN

# Marketing und Kommunikation: Einstiegs- und Fachstellen, keine Leitung, kein Vertrieb, keine Entwicklung
MARKETING_TITLE = re.compile(
    r"marketing|content[-\s]?(?:manager|creator|creation|specialist|spezialist|strateg|marketing|writer|producer|referent|coordinator|koordinat|assistan|expert|develop|author)\w*|"
    r"campaign\s+manag\w*|kampagnen\w*|"
    r"social[-\s]?media|community[-\s]?manag\w*|kommunikation|communications?\b|(?-i:\bPR\b)|public[\s-]+relations?|"
    r"media\s+relations|presse(?!n\b)\w*|"
    r"öffentlichkeitsarbeit|texter\w*|copywrit\w*|kommunikator\w*|\bseo\b|brand\s+(?:manager|specialist)|markenkommunikation|"
    # Französisch, Spanisch, Italienisch
    r"comunicaci[oó]n|comunicazione|chargée?\s+de\s+(?:communication|relations\s+presse)|relations\s+presse|"
    r"relations\s+publiques|r[ée]seaux\s+sociaux|brand\s+content|cr[ée]ation\s+de\s+contenus?", I)
# Redaktion und Lektorat: Redaktion, Lektorat, Korrektorat, Volontariat, Journalismus
EDITORIAL_TITLE = re.compile(
    r"redakt(?:eur|euer|ion|ions)\w*|\bredakteur\w*|volontär\w*|volontariat\w*|\blektor(?:at|in|innen|:in|\*in|\b)\w*|"
    r"korrektor\w*|korrektorat|schlussredakt\w*|journalist\w*|reporter\w*|\beditor\b|copy\s?editor|proofread\w*|content\s+editor|"
    r"lehrwerk(?:e|en|es|s)?\b|lehrwerks?(?:redakt|entwickl|autor)\w*|lehrmaterial\w*|lernmaterial\w*|schulbuchautor\w*|"
    # Reden schreiben (Recherche 16.12.2026: Landesministerien und Geschäftsführungen suchen dafür Textleute)
    r"redenschreib\w*|speech\s?writ\w*|"
    # Französisch, Spanisch, Italienisch
    r"r[ée]dact(?:eur|rice)\w*|redactor\w*|redattor\w*|correct(?:eur|rice)\w*|corrector\w*|correttor\w*|"
    r"journaliste\w*|periodista\w*|giornalista\w*|secrétaire\s+de\s+rédaction|assistante?\s+(?:d['’]\s?[ée]dition|[ée]ditoriale?)", I)
MEDIA_NOT = re.compile(r"\bsenior\b|\bhead\s+of|\bglobal\s+head\b|\bvp\b|vice\s+president|\bchief\b|"
                       r"security\s+officer|dispatch\w*|leitung|leiter\b|leiter(?:in|:in|\*in)|director|direktor|chefredakt\w*|teamlead|team\s+lead|"
                       r"vertrieb\w*|\bsales\b|key\s+account|au(?:ß|ss)endienst|verkäufer|kundenservice|kundendienst|"
                       r"developer|entwickler|engineer|unified\s+communications|"
                       r"lehrkr\w*|lehrer\w*|dozent\w*|"
                       r"ingenieur|programmier\w*|azubi|auszubildende|ausbildung\s+zu|duales?\s+studium|"
                       r"abschlussarbeit|masterand\w*|thesis|pflege\w*|medizinische|monteur\w*|elektroni|kommunikationstechn\w*|"
                       r"marktkommunikation|telekommunikation|kommunikationsbetriebs\w*|lagezentrum|einsatzassisten\w*|kommunikationsnetz\w*|kommunikationssystem\w*|energiewirtschaft|"
                       r"abrechnung|technische\w*\s+kommunikation|clinical|fellow\w*|\bverkauf\b|anzeigenverkauf|"
                       r"produkttrainer\w*|promoter\w*|customer\s+success|"
                       # Durchsicht 16.12.2026: Leitung und Senior-Stellen, Notruf und Leitstellen, Funk- und Netztechnik,
                       # Vertrieb, Gestaltung, Stellen nur für Staatsangehörige, Behördengänge ("PRO" am Golf), Medizin
                       r"\bsr\b\.?|\bprincipal\b|\blead\b(?!\s*gen)|\bleader\b|\bhead\b|directeur|directrice|hoofd|kierowni\w*|"
                       r"managing\s+editor|executive\s+editor|deputy\s+editor|editor[-\s]+in[-\s]+chief|r[ée]dact\w*(?:\.\w+)?\s+en\s+chef|"
                       r"emergency|\b(?:e-)?911\b|ambulance|police|despacho|telecomunicac\w*|telecommunications?\b|technician|"
                       r"redes\s+y\s+comunicaciones|en\s+comunicaciones|comisionamiento|communications?\s+cent(?:er|re)|"
                       r"\bit\s*(?:&|and|/)\s*communications?|elektro\w*|"
                       r"vendedor\w*|telemarketing|business\s+development|co-?founder|"
                       r"\b\w+i\s+nationals?\b|nationals?\s+only|\(PRO\)|"
                       r"designer\w*|diseñador\w*|mediengestalt\w*|grafikdesign\w*|\bgrafiker\w*|"
                       r"med\.\s+advisor|medical\s+advisor|\barzt\b|ärztin|interventionist|"
                       r"chargée?\s+de\s+cours|(?:school|faculty)\s+of\b|expert\s+métier|\btesis\b|dubbing|bibliothekar\w*|"
                       r"cizích\s+jazyk\w*|"
                       # Durchsicht 27.12.2026: Netztechnik, Unterstützte Kommunikation in der Therapie, Informatik in Luxemburg
                       r"systemadministrat\w*|therapeut\w*|unterstützte[rn]?\s+kommunikation|technologies?\s+de\s+l['’]information|"
                       r"communications?\s+systems?|"
                       # Durchsicht 30.12.2026: Technik, Druck und Lager mit "Kommunikation" oder "Presse" im Titel
                       r"techniker\w*|technische[nr]?\s+mitarbeit\w*|lagerlogistik|sicherheitssystem\w*|kommunikationslösung\w*|remarketing|"
                       r"op[ée]rateur\w*|anlagenführ\w*|\bnipt\b|\blector\b|quantitative|servicedesk|system\s+architect|"
                       r"sommerakademie|b(?:ü|ue)rokommunikation|kauf(?:frau|mann|leute)\w*|telefonmarketing|call-?\s?center\w*|kommunikationsdesign\w*|"
                       # Frankreich: Vertrieb, "confirmé" heißt mit mehreren Jahren Erfahrung
                       r"\b(?:assistante?|attachée?|chargée?)\s+commerciale?\b|responsable\s+e-?commerce|\bsetter\b|\bconfirmée?s?\b", I)
# Andere Berufe mit "Marketing" oder "Social Media" im Titel (Durchsicht 30.12.2026, 1381 Stellen gelesen): Werbebudgets und Wachstum,
# Produkte, Kundendaten und Vertrieb, Influencer, Messen und Events. Wer daneben Inhalte, Texte oder Pressearbeit nennt, bleibt.
OTHER_MARKETING = re.compile(
    r"performance[\s-]*(?:&\s*\w+\s+)?market\w*|performance\s+(?:manager|specialist)|\bpaid\b|media[\s-]*buy\w*|advertising\s+(?:manager|expert|specialist)|"
    r"\bsea\s+manager|\bsea\s*/|\bgrowth\s+(?:&\s*\w+\s+)?(?:market|manager)\w*|market\w*\s+(?:&\s*)?growth|digital\s+growth|product[\s-]*marketing|produktmarketing\w*|\bchefs?\s+de\s+produits?|\bcrm\b|loyalty|"
    r"\bfield\b[^|]{0,14}\bmarketing|\bpartner(?:ship)?s?\b[^|]{0,16}\bmarketing|demand\s+gen\w*|lead\s+gen\w*|e-?commerce[\s-]*manager|"
    r"vendite|segreteria\s+commerciale|influence[rn]?\b|creator\s+management|live\s+shopping|tiktok\s+live|brand\s+face|"
    r"event\s+marketing|marketing\s+(?:product\s+)?events?|marketing\w*[^|]{0,18}[-–]\s*events?\b|virtual\s+events|marketing\s+intelligence", I)
# Video, Foto und Grafik als Beruf
VISUAL_WORK = re.compile(r"video\s?(?:maker|graf|graaf|graph)\w*|vid[ée]ast\w*|\bcutter\w*|video\s+(?:editor|content)|montage\s+vid\w*|"
                         r"content\s+creat\w*\W+(?:foto|photo|video)|fotograf\w*|photograph\w*|graphist\w*|graphisme|\bgrafico\b|design\s+gr[áa]fico|"
                         r"diseño\s+gráfico|\bgrafik\b", I)
PRESS_WORK = r"redakt|\btext\w*|copy|presse(?!n\b)|öffentlichkeitsarbeit|kommunikation|\bcommunications?\b|public\s+relations|(?-i:\bPR\b)"
NAMES_TEXT_WORK = re.compile(r"\bcontent\b(?!\s*creat)|" + PRESS_WORK, I)
NAMES_PRESS_WORK = re.compile(PRESS_WORK, I)


def other_marketing(title: str) -> bool:
    """Marketingtitel, hinter dem ein anderer Beruf steckt als Kommunikation und Text."""
    return bool(OTHER_MARKETING.search(title) and not NAMES_TEXT_WORK.search(title)
                or VISUAL_WORK.search(title) and not NAMES_PRESS_WORK.search(title))


BUSINESS_FIELD = re.compile(
    r"betriebswirtschaft\w*|\bbwl\b|wirtschaftswissenschaft\w*|wirtschaftsinformatik|\bvwl\b|volkswirtschaft\w*|"
    r"(?:studium|studiengang|abschluss|ausbildung|hochschulstudium)\w*\s+(?:im\s+bereich\s+|der\s+|in\s+|mit\s+schwerpunkt\s+)?"
    r"(?:marketing|wirtschaft|ökonomie|e-?commerce|business)\w*|marketingstudium|kaufm(?:ann|frau|ännische\w*)|"
    r"business\s+administration|\bmba\b|economics|(?:degree|bachelor|master)\w*\s+in\s+(?:marketing|business)|"
    # Gestaltung (Durchsicht 19.12.2026): ein Linguistikabschluss erfüllt ein verlangtes Designstudium ebenso wenig
    r"\b\w{0,25}design(?:s|studium)?\b|mediengestalt\w*|\bmode\b|fashion|graphic\s+design", I)
# Fächer, die eine Tür für Geisteswissenschaften offenlassen
OPEN_FIELD = re.compile(r"geisteswissenschaft\w*|germanistik|sprachwissenschaft\w*|linguistik|philolog\w*|kulturwissenschaft\w*|"
                        r"kommunikation(?!sdesign)\w*|medien(?!design|gestalt)\w*|journalis\w*|publizistik|humanities|communications?|languages?|"
                        r"quereinst\w*|fachrichtung\s+(?:egal|beliebig)|beliebige[rn]?\s+fachrichtung|jede[rn]?\s+fachrichtung", I)


def business_degree_required(text: str) -> str:
    """Textstelle, an der eine Marketinganzeige nur ein Wirtschaftsfach (BWL, Marketing, Wirtschaftswissenschaften) als
    Studium oder Ausbildung verlangt, sonst "". Nennt derselbe Satz auch Kommunikation, Medien, Geisteswissenschaften
    oder Quereinstieg, zählt es nicht. Ein bloßer Wunsch ("von Vorteil", "idealerweise") zählt ebenfalls nicht."""
    for sentence in re.split(r"(?<=[.!?;•])\s+|\n+|\s[-*•]\s", text or ""):
        if not QUALIFICATION.search(sentence) or not BUSINESS_FIELD.search(sentence) or OPEN_FIELD.search(sentence):
            continue
        if re.search(r"von\s+vorteil|wünschenswert|idealerweise|gerne\s+gesehen|ein\s+plus|vorteilhaft|nice\s+to\s+have|"
                     r"\bplus\b|desirable|preferred", sentence, I):
            continue
        return re.sub(r"\s+", " ", sentence.strip())[:220]
    return ""


# "Rédacteur" und "Redactor" heißen auch Sachbearbeitung in Recht und Verwaltung und das Schreiben von Bauunterlagen, "Lektor" und
# "Redaktion" gibt es für Juristen
LEGAL_WRITER = re.compile(r"contentieux|juridique|juriste|notarial|cabinet\s+de\b|m[ée]moires?\s+techniques?|diagnostic|\ben\s+chimie\b|arquitect\w*|"
                          r"volljurist\w*|wahlstation|"
                          # Durchsicht 30.12.2026: Außenministerium, Vergabestellen, Gerichtsvollzieher
                          r"r[ée]dacteur\s+(?:zone\b|«\s*relations)|march[ée]s\s+publics|\bconstats?\b|appels?\s+d['’]offres", I)
# Video- und Bildbearbeitung ("Video Editor", "Animatic Editor") ist keine Textredaktion
VIDEO_EDITING = re.compile(r"v[ií]d[eé]o|vedio|film|audiovisu\w*|multimedia(?!-?\s?(?:reporter|redakt|journalis))|animat\w*|photo|foto|cutter|motion|youtube|tiktok|reels|"
                           r"autocad|draft\w*|\bgis\b|\bads?\b|\bugc\b|data\s+editor|\bavid\b|picture|visual|\barte\b|camera|kamera|clips?\b|"
                           r"střih\w*|montador\w*|monteur\w*\s+vid|audio[-\s]?editor|promo[-\s]?editor|post-?produ\w*", I)
# "Redakteur:in im Video-Ressort", "Videojournalist:in" schreiben und recherchieren
WRITES_FOR_VIDEO = re.compile(r"redakteur|redaktion|journalist|reporter|volont", I)


def video_editing(title: str) -> bool:
    return bool(VIDEO_EDITING.search(title)) and not WRITES_FOR_VIDEO.search(title)


# In der Forschung ist "Kommunikation" oder "Marketing" das Fach und nicht die Aufgabe, außer es geht um die Kommunikation der
# Hochschule selbst (Durchsicht der Karriereseiten 27.12.2026)
RESEARCH_STAFF = re.compile(r"\bwiss(?:enschaftliche\w*|\.)[^\s]*\s*(?:mitarbeit|hilfskr)|research\s+(?:assistant|associate|fellow)|doktorand|\bphd\b|"
                            r"post-?doc|professur|promotionsstelle|\bam\s+fachgebiet\b|\blehrstuhl", I)
OWN_COMMUNICATION = re.compile(r"wissenschaftskommunikation|öffentlichkeitsarbeit|pressearbeit|social[-\s]?media|content", I)
# An Hochschulen unterrichten Lektorinnen und Lektoren ein Fach
UNIVERSITY = re.compile(r"universit|hochschule|\b(?:TU|TH|FH|PH|HAW|LMU|RWTH|BTU)\b", I)
# Zeitungen, Sender und Verlage schreiben oft nur "Volontäre (m/w/d)" (30.12.2026)
MEDIA_HOUSE = re.compile(r"verlag|zeitung|nachrichten|presse|rundfunk|\bradio\b|\btv\b|fernseh|medien(?!kunst)|\bmedia\b|"
                         r"\b(?:bote|anzeiger|kurier|tagblatt|tageblatt|rundschau)\b", I)
LECTOR = re.compile(r"\blektor(?!at)", I)
PUBLISHING = re.compile(r"verlag|redakt|publikation", I)


def _media(title: str, employer: str = "") -> dict[str, int]:
    """Bereiche Marketing und Redaktion nach dem Titel. Technische Redaktion und DaF-Lektorate gehören woandershin."""
    if MEDIA_NOT.search(title):
        return {}
    # "Account Manager" ist Vertrieb, in einer PR-Agentur aber die Einstiegsstelle der Kundenberatung
    if re.search(r"account\s+manag", title, I) and not re.search(r"\bpr\b|public[\s-]+relations?|presse", title, I):
        return {}
    # Texte für einen anderen Sprachmarkt ("Italian Market Copywriter") verlangen diese Sprache als Muttersprache
    if OTHER_MARKET.search(title) and not ANNOTATION_GERMAN.search(title):
        return {}
    found = {}
    if MARKETING_TITLE.search(title) and not other_marketing(title) and not re.search(r"marketing\s*(?:automation|technolog|cloud|analyst)", title, I) \
            and not (RESEARCH_STAFF.search(title) and not OWN_COMMUNICATION.search(title)):
        found["marketing"] = 3
    # Technik und Daten ("Redakteur Materialdaten", "IPL", "CE-Koordinator") ist keine Redaktion in diesem Sinn.
    # Ein Volontariat zählt nur, wenn es um Redaktion, Presse, Verlag oder Medien geht (Museumsvolontariate nicht).
    technical = re.search(r"materialdaten|stammdaten|\bipl\b|ersatzteil\w*|\bce[-\s]|technische\w*\s+dokumentation|"
                          r"dokumentation\s+(?:&|und)\s+compliance", title, I)
    museum_trainee = re.search(r"volontär\w*|volontariat", title, I) and not re.search(
        r"redakt\w*|presse|verlag|journal\w*|medien|online|zeitung|rundfunk|tv\b|radio|content|kommunikation|lektor|"
        r"programmbereich\w*|kinderbuch\w*|\bbuch\b|bücher", title, I) and not MEDIA_HOUSE.search(employer)
    lecturer = LECTOR.search(title) and UNIVERSITY.search(employer) and not PUBLISHING.search(title)
    if EDITORIAL_TITLE.search(title) and not lecturer and not technical and not museum_trainee and not TECHWRITING_TITLE.search(title) \
            and not video_editing(title) and not LEGAL_WRITER.search(title) and not re.search(
            r"lektor\w*\b[^.]{0,40}\b(deutsch|daf|daad|sprach\w*|englisch|französisch|spanisch|italienisch|russisch|"
            r"portugiesisch|polnisch|tschechisch|chinesisch|japanisch|koreanisch|arabisch|türkisch|niederländisch|schwedisch)|\b(daad|deutsch|sprach)[- ]?lektor|"
            r"(?:spanisch|italienisch|französisch|englisch|russisch|portugiesisch|polnisch|tschechisch|chinesisch|japanisch|"
            r"koreanisch|arabisch|türkisch|niederländisch|schwedisch|anglistik|romanistik|slavistik|fachdidaktik)\w*[^.]{0,25}\blektor|"
            r"lektor\w*[^.]{0,60}\b(?:universität(?!s-?verlag)|hochschule|fachbereich|fb\s?\d+|sprachenzentrum|tv-?l)", title, I):
        found["editorial"] = 3
    return found
