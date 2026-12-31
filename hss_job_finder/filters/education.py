"""Bildung und Hochschule: Erwachsenenbildung, E-Learning, Programmplanung."""
from __future__ import annotations

import re

from .base import I

# Bildung und Hochschule: Erwachsenenbildung und Bildungsreferate, E-Learning, Testentwicklung, Austausch und
# Studienorganisation an Hochschulen. Lehrerstellen an Schulen, Vertrieb und Pflege gehören nicht dazu.
# Fachbereichs- und Programmbereichsleitung für Sprachen an der Volkshochschule: Studium im Sprachbereich, oft TVöD 11
LANGUAGE_DEPARTMENT = (r"(?:fachbereichs|programmbereichs|fachgebiets)leit\w*[^.]{0,60}\b(?:(?:fremd)?sprachen?|deutsch|daf|daz|englisch|"
                       r"integration(?:skurse\w*)?|romanische\w*)\b")
# An französischen Hochschulen heißt, wer Lernangebote entwickelt, "ingénieur pédagogique" (Durchsicht 30.12.2026)
LEARNING_ENGINEER = (r"(?:ing[ée]nieure?|concept(?:eur|rice))s?\s+p[ée]dagogiques?|ing[ée]nierie\s+p[ée]dagogique|"
                     r"ing[ée]nieure?s?\s+(?:pour\s+l['’]enseignement\s+num[ée]rique|en\s+p[ée]dagogie)")
EDUCATION_TITLE = re.compile(
    r"(?<!aus)bildungsreferent\w*|referent\w*\s+(?:\(\S+\)\s+)?(?:für\s+(?:die\s+)?)?(?:berufs|erwachsenen|weiter|fort|"
    r"politische[rn]?\s+|jugend|kulturelle[rn]?\s+)?bildung\w*|erwachsenenbildung|weiterbildungs(?:referent|manag|koordinat)\w*|"
    r"(?<!aus)bildungs(?:koordinat|manag|projekt)\w*|dozent\w*\s+(?:\(\S+\)\s+)?(?:in\s+der\s+)?erwachsenenbildung|"
    r"\be-?learning\b|instructional\s+design\w*|" + LEARNING_ENGINEER + r"|learning\s+technologist|educationalist|"
    r"dise[ñn]ador\w*\s+instruccional|progettista\s+didattic\w*|"
    r"learning\s+(?:content|experience|design|architect)\w*|\bdigital\s+learning\b|teaching\s*(?:&|and)\s*learning\s+coordinator|"
    r"lerninhalte|kursentwickl\w*|curriculum\w*|testentwickl\w*(?=[^.]*\b(?:sprach|deutsch|prüfung|test\s*daf|telc))|"
    r"redakt\w*[^.]{0,40}testentwickl\w*|"
    r"lehren\s+und\s+lernen|hochschuldidakti\w*|lehrentwickl\w*|lehrkooperation\w*|school\s+of\s+education|bildungspraxis|"
    r"p[äa]dagogische\w*\s+koordinat\w*|koordinat\w*\s+(?:\(\S+\)\s+)?(?:für\s+(?:die\s+)?)?(?:berufliche\s+)?bildung\b|"
    r"studiengangs?entwickl\w*|studienorganisation\w*|studiengangs?assistenz|akkreditierung\w*\s+(?:und|von)\s+studien\w*|"
    r"wissenschafts(?:koordinat|manag)\w*|wissenschaftliche\w*\s+koordinat\w*|forschungs(?:manag|koordinat|förder|referent)\w*|"
    r"postdoc[-\s]?koordinat\w*|"
    r"graduiertenschul\w*|graduiertenkolleg\w*|academic\s+(?:operations|affairs)|"
    r"prüfungsentwickl\w*|aufgabenentwickl\w*|item\s+writ\w*|"
    r"international(?:es|e)?\s+(?:office|büro|relations)|auslandsamt|studierendenmobilität|erasmus(?!\s+(?:enterprise|initiatives?|universit\w*|mc|trustfonds|school)\b)\w*|incoming[-\s]?koordinat\w*|"
    r"outgoing[-\s]?koordinat\w*|mobilitätskoordinat\w*|internationale[rn]?\s+studierende\w*|studienberat\w*|"
    r"studiengang(?:s)?(?:manag|koordinat)\w*|studienkoordinat\w*|studienganggestalt\w*|graduiertenförder\w*|"
    r"integrationskoordinat\w*|integration\s+durch\s+(?:ausbildung|arbeit|bildung|qualifizierung|sprache)\b|kümmerer-?\s?projekt\w*|bildungsberat\w*|(?:politische|kulturelle|historische)[rn]?\s+bildung|demokratiebildung|"
    r"studienbüro|studierendensekretariat\w*|studierendenservice|studierendenberat\w*|seminarreferent\w*|"
    r"studienrichtungsmanag\w*|internationale[rn]?\s+(?:hochschul)?(?:programme|kooperation\w*|partnerschaft\w*)|"
    r"programmverantwortlich\w*|(?:mitarbeit|referent|koordinat|sachbearbeit|verwaltung|assisten)\w*[^.]{0,80}\b(?:vhs|volkshochschul\w*)\b|"
    # Prüfungsämter und Kursorganisation (Durchsicht 30.12.2026), aber kein Rechnungsprüfungsamt
    r"\bprüfungs(?:amt|angelegenheit|sekretariat)\w*|(?:studien|studierenden)-\s*(?:und|&)\s*prüfungs\w*|examinations?\s+office|"
    r"studiengangs?-\s*und\s+\w*koordinat\w*|(?:sachbearbeit|mitarbeit|assisten)\w*[^.]{0,20}\bkurs(?:organisation|verwalt|koordinat)\w*|"
    r"(?:schulungs|seminar)organisat\w*|\bbamf-?\s?kurs\w*|projekt\w*[^.|]{0,30}\bDAAD\b|\bDAAD-?\s?projekt\w*|"
    r"(?:projekt|bildungs|seminar|landes)\w*[^.]{0,50}(?:freiwilligendienst|begegnungsarbeit|jugendaustausch|schüleraustausch)\w*|"
    r"international\s+(?:partnership|programme?s?\b)|(?:outgoing|incoming)\s+(?:students?|studierende)|"
    # Organisation an Sprachschulen, Volkshochschulen und bei Kursträgern (Durchsicht 23.12.2026): gute Einstiegsstellen
    r"(?:sprach)?kurs(?:organisation|koordinat|manag|verwalt|planung|beratung)\w*(?=[^.]*\b(?:sprach|deutsch|integration|daf|vhs|volkshoch|bildung))|"
    r"(?:mitarbeit|assisten|sachbearbeit|verwaltung|koordinat|organisation|beratung|advis|büro)\w*[^.]{0,60}\b(?:sprachschule|sprachinstitut|sprachenzentrum|"
    r"sprachenschule|integrationskurs\w*|berufssprachkurs\w*|sprachkurs\w*|sprachförder(?:maßnahme|kurs|programm|angebot)\w*)|"
    r"(?:pädagogische\w*\s+mitarbeit|fachbereichsassist|programmbereichsassist|\bhpm\b)\w*[^.]{0,60}\b(?:sprachen?|deutsch|fremdsprachen)\b|"
    r"prüfungs(?:organisation|koordinat|manag|verwalt|zentrum)\w*[^.]{0,40}\b(?:sprach\w*|deutsch|telc|testdaf|daf|goethe)\b|"
    r"prüfungsverarbeitung|\bkursbüro\w*|" + LANGUAGE_DEPARTMENT, I)
EDUCATION_NOT = re.compile(r"azubi|\bsenior\b|\bsr\b\.?|\bhead\b|leitung|leiter\b|direktor|director|vertrieb\w*|"
                           r"ausbilder\w*|elektro\w*|metall\w*|mechatron\w*|handwerk\w*|sozialpädagog\w*|sozialarbeit\w*|ärztlich\w*|"
                           r"\barzt\b|full\s*stack|account\s+manag\w*|grafikdesign\w*|"
                           r"\bsales\b|akquise|akquisit\w*|pflege\w*|kita|erzieh\w*|lehrer\w*|lehrkraft|lehrkräfte|"
                           r"schulleit\w*|telefonisch|sicherheit\w*|(?<!mutter)schutz\w*|reinigung\w*|machine\s+learning|deep\s+learning|software|ingenieur|engineer|"
                           r"klinisch\w*|clinical|study\s+nurse|kinderwunsch|hausmeister|"
                           # Betreuung und Vertrieb bei Bildungsträgern, Unterricht für Umschulungen und in fremden Fächern
                           r"kundenbetreu\w*|au(?:ß|ss)endienst\w*|umschulung\w*|\bedv\b|\bdatev\b|\blager\w*|\bbahn(?:betrieb|verkehr)?\b|"
                           # Lehrpläne für ein fremdes Fach verlangen dieses Fach
                           r"cyber\w*|\bdr(?:one|ohne)\w*|data\s+science|\blaw\b|legal|nursing|accounting|finance|mathemat\w*|physics|chemistry|"
                           r"naturwissenschaft\w*|sozialrecht\w*|lab\s+management|power\s+platform|copilot|\bretail\b|\bgrades?\s+\d|\beld\b|labour\s+council", I)


# Programmplanung an Volkshochschulen, bei Bildungsträgern und in Kulturhäusern, nicht in der Produktion. Ohne
# solche Wörter im Titel zählt sie nur bei Stellenbörsen für Kultur und Bildung.
PROGRAMME_PLANNING = re.compile(r"programmplan(?:er|ung)\w*", I)
PROGRAMME_CONTEXT = re.compile(r"\b(?:vhs|volkshochschul|bildung|weiterbildung|kurs|seminar|sprach|fachbereich|kultur|pädagog)", I)
CULTURE_BOARDS = ("KULTweet",)


# Diese Leitung ist gemeint, sonst schließt "Leitung" im Titel eine Stelle aus
LEADS_LANGUAGES = re.compile(LANGUAGE_DEPARTMENT + r"|\bkursbüroleit\w*|" + LEARNING_ENGINEER, I)


# Studienkoordination an einer Klinik begleitet klinische Studien, nicht Studierende
CLINICAL_STUDIES = re.compile(r"studienkoordinat\w*", re.I)
CLINIC = re.compile(r"klinik|medizin|krankenhaus|charité|hospital|\bspital|herzzentrum|diakoni|personalberatung|pharma|"
                    r"pädiatr|neuro|onkolog|kardiolog|studieneinheit", re.I)


def _education(title: str, source: str = "", employer: str = "") -> bool:
    if EDUCATION_NOT.search(LEADS_LANGUAGES.sub(" ", title)):
        return False
    if CLINICAL_STUDIES.search(title) and CLINIC.search(f"{title} {employer}"):
        return False
    if EDUCATION_TITLE.search(title):
        return True
    return bool(PROGRAMME_PLANNING.search(title)) and (bool(PROGRAMME_CONTEXT.search(title)) or source.startswith(CULTURE_BOARDS))
