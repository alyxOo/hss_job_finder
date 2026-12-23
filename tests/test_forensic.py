"""Forensische Linguistik: Fachstellen und Behörden, die solche Stellen ausschreiben (Durchsicht vom 23.12.2026)."""
import re
import time

import pytest

from hss_job_finder import filters as F, rules
from hss_job_finder.model import Job


def forensic(title, employer="", source="Indeed", context=""):
    return "forensic" in F.areas_of(Job(source=source, title=title, url="u", employer=employer, context=context))


@pytest.mark.parametrize("title", [
    "Referent/in (m/w/d) Sprach- und Textanalysen", "Sachverständige/r Textforensik (m/w/d)", "Sachverständige/r Stimmenvergleich",
    "Phonetikerin/Phonetiker (w/m/d) im Fachbereich Sprache und Audio", "Wissenschaftliche/r Mitarbeiter/in Audioforensik",
    "Medewerker taalanalyse TOELT", "Forensisch linguïst", "Forensisch onderzoeker spraak- en audio-onderzoek"])
def test_core_roles(title):
    assert forensic(title)


# Titel allein sagen bei Behörden wenig ("Auswerter", "Analist"). Mit der Behörde als Arbeitgeber sind sie eindeutig.
@pytest.mark.parametrize("title, employer", [
    ("AWV-2026-143 Experte (m/w/d) für die Informationsgewinnung mittels OSINT", "Bundesverwaltungsamt"),
    ("Auswerterin/Auswerter (m/w/d) im Bereich Rechtsextremismus", "Landesamt für Verfassungsschutz Baden-Württemberg"),
    ("Referent (m/w/d) für den Bereich islamistischer Terrorismus", "Bundesamt für Verfassungsschutz"),
    ("mehrere Entscheiderinnen bzw. Entscheider (w/m/d) Stuttgart-Weilimdorf BAMF-2026-311",
     "Bundesamt für Migration und Flüchtlinge"),
    ("Sachbearbeiter/in Operative Analyse (VeRA BW)", "Polizei Baden-Württemberg"),
    ("Internetauswertung und Recherche (w/m/d)", "Landeskriminalamt Niedersachsen"),
    ("Sprachauswerterin/Sprachauswerter (w/m/d) Französisch", "Bundesnachrichtendienst"),
    ("Mitarbeiterinnen/Mitarbeiter (w/m/d) für die Sprachauswertung", "Bundesnachrichtendienst"),
    ("Sachbearbeitung Sprachmittlung (m/w/d)", "Bundesamt für Migration und Flüchtlinge"),
    ("Hoor en beslismedewerker asiel ter apel", "Immigratie- en Naturalisatiedienst"),
    ("Analist contraterrorisme", "AIVD"), ("Audiobewerker", "MIVD"),
    ("intelligence specialist – liaison", "Politie Nederland")])
def test_roles_at_security_and_asylum_authorities(title, employer):
    assert forensic(title, employer)
    assert not forensic(title.replace("OSINT", "Recherche"), "Muster GmbH") or "Terrorismus" in title


@pytest.mark.parametrize("title, employer", [
    ("senior informatieanalist", "Politie Nederland"), ("data-analist - Team Intelligence", "Politie Nederland"),
    ("operationeel analist financiële criminaliteit", "Politie Nederland"),
    ("technisch informatieanalist", "Politie Nederland"), ("forensisch specialist verkeer - DRR Oost-Brabant", "Politie Nederland"),
    ("Datenanalyst / Datenanalystin in Vollzeit gesucht", "Polizei Baden-Württemberg"),
    ("Analist luchtoptreden", "Koninklijke Luchtmacht"), ("Business Analyst (m/w/d)", "Generalzolldirektion"),
    ("Volljuristin/Volljurist (m/w/d) als Referatsleitung für IT-Haushalt und IT-Vergabe", "Bundesamt für Verfassungsschutz"),
    ("Fachinformatiker/-in (m/w/d) für die Anwendungsentwicklung", "Bundesamt für Verfassungsschutz"),
    ("Dozent/-in (m/w/d) für Recht am ZNAF", "Bundesamt für Verfassungsschutz"),
    ("Beschäftigte/r in der Datenstation, Kriminalinspektion 7", "Polizei Baden-Württemberg"),
    ("Entscheider (m/w/d) im strategischen Einkauf", "Muster GmbH"), ("Auswertung von Versuchsdaten (m/w/d)", "Fraunhofer-Institut"),
    ("Bürosachbearbeiterinnen bzw. Bürosachbearbeiter (w/m/d) für die Bereiche Asyl und Integration",
     "Bundesamt für Migration und Flüchtlinge")])
def test_other_roles_at_the_same_authorities_stay_out(title, employer):
    assert not forensic(title, employer)


def test_eu_agencies_only_have_their_name_as_source():
    """EU Careers nennt in der Liste keinen Arbeitgeber. Abgeordnete nationale Sachverständige müssen Beamte sein."""
    assert forensic("Operational Analyst", source="EU Careers")
    assert not forensic("Operational Analyst", "Handelshaus AG")
    assert not forensic("Seconded national expert (SNE) - Seconded National Expert - Intelligence Analyst", source="EU Careers")


@pytest.mark.parametrize("title, wanted", [
    ("Referent*in Hate Speech und digitale Gewalt (m/w/d)", True), ("Projektmitarbeiter*in Monitoring Desinformation", True),
    ("Researcher, Online Radicalisation and Extremism", True), ("Wissenschaftliche Mitarbeit Extremismusforschung (w/m/d)", True),
    ("Information Officer", False), ("Bildungsreferent*in Demokratiebildung", False), ("Monitoring specialist", False)])
def test_research_on_hate_speech_and_disinformation(title, wanted):
    """Verbände und Institute in Berlin (CeMAS, ISD, HateAid, Amadeu Antonio Stiftung) werten Sprache im Netz aus."""
    assert forensic(title) is wanted


def test_a_foreign_language_in_the_title_is_required():
    """"OSINT mit sehr guten Kenntnissen in Arabisch" (Verfassungsschutz, 15.12.2026) verlangt Arabisch, "in Englisch" ist erlaubt."""
    allowed = {"deutsch", "englisch", "französisch"}

    def dropped(title):
        return rules.other_required_language(Job(source="Indeed", title=title, url="u", areas=["forensic"]), allowed)
    assert dropped("Experte/Expertin (m/w/d) für die Informationsgewinnung mittels OSINT mit sehr guten Kenntnissen in Arabisch")
    assert dropped("Language Analyst (Russian)")
    for language in ("Arabisch", "Dari", "Paschto", "Kurdisch (Sorani)", "Tigrinya", "Somali", "Tschetschenisch", "Aserbaidschanisch", "Tadschikisch"):
        assert dropped(f"Sprachauswerterin/Sprachauswerter (w/m/d) {language}"), language
    assert not dropped("Sprachauswerterin/Sprachauswerter (w/m/d) Französisch")
    assert not dropped("Mitarbeiterinnen/Mitarbeiter (w/m/d) für die Sprachauswertung")
    assert not dropped("Experte/Expertin (m/w/d) für die Informationsgewinnung mittels OSINT mit sehr guten Kenntnissen in Englisch")
    assert not dropped("Sachbearbeiter/in Operative Analyse (VeRA BW)")


def test_patterns_stay_fast():
    from hss_job_finder.filters import forensic as patterns
    text = ("analyst polizei-" * 300 + " sprach- und " * 300 + "ex(tr)emis " * 300)[:9000]
    start = time.perf_counter()
    for value in vars(patterns).values():
        if isinstance(value, re.Pattern):
            value.search(text)
    assert time.perf_counter() - start < 0.5
