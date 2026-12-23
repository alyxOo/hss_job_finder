"""Durchsicht vom 19.12.2026: verlangte Muttersprache und Notruf-Leitstellen ("Communications Officer")."""
import pytest

from hss_job_finder import requirements as req, rules
from hss_job_finder.model import Job


@pytest.mark.parametrize("text, entry", [
    ("* Native or near-native written Spanish, with advanced grammar, spelling, and punctuation skills;", "Spanisch (Muttersprache, Pflicht)"),
    ("* + Français langue maternelle indispensable", "Französisch (Muttersprache, Pflicht)"),
    ("You have a native-level grasp of English, including its idiomatic and regional nuances.", "Englisch (Muttersprache, Pflicht)"),
    ("Englisch auf muttersprachlichem Niveau ist Voraussetzung.", "Englisch (Muttersprache, Pflicht)"),
    ("Native or fluent English is required.", "Englisch (Pflicht)"),
    ("Native Spanish is a plus.", "Spanisch (von Vorteil)"),
    ("Wizeline is a global AI-native company. Excellent English is required.", "Englisch (Pflicht)"),
])
def test_native_language(text, entry):
    assert entry in req.languages(text), req.languages(text)


def _drop(message_part):
    return next(f for m, f in rules.exclusions({"native_languages": ["Deutsch"], "allowed_required_languages": ["Deutsch", "Englisch", "Französisch", "Spanisch"]}) if message_part in m)


def test_jobs_asking_for_another_mother_tongue_are_dropped():
    drop = _drop("Muttersprache")
    s = Job(source="x", title="Spanish Copy Editor", url="u"); s.areas = ["media"]
    s.languages = ["Spanisch (Muttersprache, Pflicht)"]
    de = Job(source="x", title="Lektorin", url="u"); de.areas = ["media"]
    de.languages = ["Deutsch (Muttersprache, Pflicht)", "Englisch (Pflicht)"]
    daf = Job(source="x", title="DaF-Lehrkraft", url="u"); daf.areas = ["daf"]
    daf.languages = ["Englisch (Muttersprache, Pflicht)"]
    assert drop(s) and not drop(de) and not drop(daf)


@pytest.mark.parametrize("text, dispatch", [
    ("Their main responsibilities are to answer 911 calls and initiate emergency services.", True),
    ("Operation of internal and external data systems including computer aided dispatching.", True),
    ("Receives, monitors, and dispatches radio communication traffic for emergency situations.", True),
    ("Consider becoming a 911 / Communications Officer!", True),
    ("Telefon: +49 (0) 911 975670 – 122", False),
    ("writing up a new wheel for the Porsche 911.", False),
    ("Enviar CV para 911 856 868", False),
])
def test_emergency_dispatch(text, dispatch):
    assert ("Notruf-Leitstelle" in req.requirements(text)) is dispatch


def test_dispatch_jobs_are_dropped():
    drop = _drop("Leitstelle")
    s = Job(source="x", title="Communications Officer 4", url="u"); s.areas = ["marketing"]
    s.requirements = ["Notruf-Leitstelle"]
    assert drop(s)
