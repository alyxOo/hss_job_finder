"""Stellen außerhalb von EU, EWR und Schweiz: nur DaF, Stellen mit Deutsch und solche, die Linguistik nennen (Freigabe
der Nutzerin vom 23.12.2026). Andere brauchen eine Arbeitserlaubnis und kamen nie infrage."""
import pytest
from hss_job_finder import facts, rules, terms
from hss_job_finder.model import Job
from hss_job_finder.sources import indeed


def job(title, text, areas, country):
    s = Job(source="Indeed", title=title, url="https://a.de/1", areas=list(areas), country=country)
    facts.from_text(s, text, True)
    return s


ENGLISH = "We are looking for a person who writes great content for our clients and works with the team in our office. "


@pytest.mark.parametrize("title, text, areas, country, dropped", [
    ("Social Media Manager", ENGLISH, ["marketing"], "India", True),
    ("Editor", ENGLISH, ["humanities", "editorial"], "USA", True),
    ("Communications Officer", ENGLISH, ["marketing"], "UK", True),
    ("Social Media Manager", ENGLISH, ["marketing"], "Netherlands", False),  # EU
    ("Content Manager", ENGLISH, ["marketing"], "Switzerland", False),
    ("Redakteur (m/w/d)", "Wir suchen eine Person für unsere Redaktion.", ["editorial"], "", False),  # Deutschland
    ("German Teacher", ENGLISH, ["daf"], "India", False),
    ("Content Specialist", ENGLISH + "Native German speaker required.", ["marketing"], "Philippines", False),
    ("German Annotator", ENGLISH, ["annotation"], "USA", False),
    ("Localization Coordinator", ENGLISH + "Bachelor's degree in Linguistics or Translation.", ["language_services"], "Egypt", False),
    ("Linguist", ENGLISH, ["linguistics"], "USA", False),
    ("LOT Winter School", ENGLISH, ["summer_schools"], "USA", False),
    ("Editor", ENGLISH, ["editorial"], "Ort offen", False),  # Land unbekannt: bleibt
])
def test_which_jobs_outside_the_eu_stay(title, text, areas, country, dropped):
    assert rules.out_of_reach(job(title, text, areas, country)) is dropped


def test_rule_hangs_on_a_switch():
    s = job("Social Media Manager", ENGLISH, ["marketing"], "India")
    hits = lambda cfg: [m for m, drops in rules.exclusions(cfg) if drops(s)]
    assert not hits({}) and any("Arbeitserlaubnis" in m for m in hits({"exclude_outside_eu": True}))


def test_indeed_asks_only_for_what_can_stay(monkeypatch):
    asked = []
    monkeypatch.setattr(indeed, "_jobspy", lambda: lambda **kw: asked.append((kw["country_indeed"], kw["search_term"])))
    monkeypatch.setattr(indeed, "_postings", lambda *a, **kw: [])
    q = {"indeed": {"germany": False, "remote_countries": ["USA", "Ireland"], "countries_abroad": ["India", "Netherlands", "Mexico"],
                    "search_terms": ["DaF Lehrkraft"], "search_terms_english": ["German teacher"],
                    "search_terms_english_marketing": ["copywriter"], "search_terms_english_annotation": ["German annotator"],
                    "search_terms_spanish_marketing": ["redactor de contenidos"], "areas_outside_eu": ["daf", "annotation"]}}
    indeed.search(terms.source_terms("indeed", q, ["daf", "annotation", "marketing"], []))
    terms_in = lambda country: {t for c, t in asked if c == country}
    assert "copywriter" in terms_in("Netherlands") and "copywriter" in terms_in("Ireland")
    assert terms_in("India") == {"German teacher", "German annotator"} and "copywriter" not in terms_in("USA")
    assert "profesor de alemán" in terms_in("Mexico") and "redactor de contenidos" not in terms_in("Mexico")
