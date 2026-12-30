"""Welcher Suchbegriff bringt welche Stelle? Merken je Stelle, Datei für die Durchsicht und das Ausprobieren neuer Begriffe."""
import gzip
import json

import pandas as pd

from hss_job_finder import check_pages, cli, duplicates, terms
from hss_job_finder.model import Job
from hss_job_finder.sources import arbeitsagentur, indeed


class Answers:
    """Antwortet jeder Suche der Arbeitsagentur mit denselben Anzeigen und merkt sich die Abfragen."""
    def __init__(self, *refs):
        self.refs, self.asked = refs, []

    def get(self, url, params=None, headers=None):
        self.asked.append(params)
        found = [{"stellenangebotsTitel": f"Redakteur {r}", "referenznummer": r, "firma": "Verlag"} for r in self.refs]
        return type("R", (), {"json": staticmethod(lambda: {"ergebnisliste": found})})()


def test_a_job_knows_every_term_that_found_it():
    jobs = arbeitsagentur.search(Answers("1"), {"search_terms": ["Redakteur", "Lektorat"], "offer_types": [1, 34],
                                                "locations": [{"where": "Berlin", "radius": 50}]})
    assert [j.found_by for j in jobs] == [["Arbeitsagentur: Redakteur (Berlin)", "Arbeitsagentur: Lektorat (Berlin)"]]


def test_indeed_notes_term_and_place(monkeypatch):
    table = pd.DataFrame([{"job_url": "https://de.indeed.com/viewjob?jk=1", "title": "Texter", "company": "A", "location": "Berlin"}])
    monkeypatch.setattr(indeed, "_jobspy", lambda: lambda **_: table)
    jobs, _ = indeed.search({"location": "Berlin", "nationwide": False, "search_terms": ["Texter"], "remote_countries": ["Germany"],
                             "search_terms_remote": ["Copywriter"], "countries_abroad": ["Austria"], "search_terms_english": ["writer"], "daf": False})
    assert jobs[0].found_by == ["Indeed: Texter (Berlin)", "Indeed: Copywriter (Germany, remote)", "Indeed: writer (Austria)"]


def test_bundled_ads_share_their_terms():
    a = Job(source="Arbeitsagentur", title="Redakteur (m/w/d)", url="https://a", employer="Verlag", place="Berlin", found_by=["A"])
    b = Job(source="Indeed", title="Redakteur (m/w/d)", url="https://b", employer="Verlag", place="Berlin", found_by=["B", "A"])
    [job] = duplicates.bundle([a, b])
    assert sorted(job.found_by) == ["A", "B"]


def test_the_review_lists_all_hits_and_whether_they_made_it(tmp_path):
    kept = Job(source="Indeed", title="Redakteur", url="https://a", areas=["editorial"], found_by=["Indeed: Redakteur (Berlin)"])
    twin = Job(source="Arbeitsagentur", title="Redakteur", url="https://b", areas=["editorial"], found_by=["Arbeitsagentur: Redakteur (Berlin)"])
    lost = Job(source="Indeed", title="Pflegekraft", url="https://c", found_by=["Indeed: Redakteur (Berlin)"])
    page = Job(source="Indeed", title="Redakteur", url="https://a", areas=["editorial"], others=[{"url": "https://b"}], found_by=["x"])
    cli.write_hits([kept, twin, lost], [page], tmp_path / "hits.jsonl.gz")
    rows = [json.loads(line) for line in gzip.open(tmp_path / "hits.jsonl.gz", "rt", encoding="utf-8")]
    assert [(r["title"], r["on_page"], r["areas"]) for r in rows] == [("Redakteur", True, ["editorial"]), ("Redakteur", True, ["editorial"]), ("Pflegekraft", False, [])]
    assert rows[2]["found_by"] == ["Indeed: Redakteur (Berlin)"]
    cli.write_review([page], tmp_path / "review.jsonl.gz")
    assert json.loads(gzip.open(tmp_path / "review.jsonl.gz", "rt", encoding="utf-8").readline())["found_by"] == ["x"]


def test_the_review_says_why_a_fitting_job_is_missing(tmp_path, monkeypatch, caplog):
    """Am 30.12.2026 fehlte eine Stelle der Museen Hanau, ohne dass Protokoll oder Durchsicht den Grund nannten."""
    text = "Ihr Profil: Abgeschlossenes Studium der Archäologie. Wir bieten einen sicheren Arbeitsplatz im Museum und viel Freude an der Arbeit mit Gästen."
    art = Job(source="Indeed", title="Museumspädagoge (m/w/d)", url="https://a", employer="Museum", place="Hanau", country="Deutschland", description=text)
    phd = Job(source="Indeed", title="Doktorand/in Linguistik", url="https://b", employer="Uni", place="Bonn", country="Deutschland", description="Promotionsstelle " + text)
    monkeypatch.setattr(cli, "source_steps", lambda *a, **k: [("Test", lambda: [art, phd])])
    hits = []
    with caplog.at_level("INFO"):
        jobs, _ = cli.run({"areas": ["humanities", "linguistics"], "sources": {}, "exclude_doctoral": True}, set(), {}, None, hits=hits)
    assert not jobs and "Geisteswissenschaften: 1 Stelle" in caplog.text
    cli.write_hits(hits, jobs, tmp_path / "hits.jsonl.gz")
    rows = {r["url"]: r for r in map(json.loads, gzip.open(tmp_path / "hits.jsonl.gz", "rt", encoding="utf-8"))}
    assert rows["https://a"]["dropped"] == "Fach passt nicht" and "Archäologie" in rows["https://a"]["degree"]
    assert rows["https://b"]["dropped"].startswith("Promotion")


def test_general_words_are_only_searched_at_home(monkeypatch):
    """ "Bildung" oder "Referent" bringen bundesweit tausende Anzeigen, rund um den eigenen Ort lohnen sie sich (search_terms_home)."""
    words = {"search_terms": ["Redakteur"], "search_terms_home": ["Bildung"]}
    net = Answers(*map(str, range(100)))  # volle Seite: die bundesweite Suche ist nicht vollständig, die Orte kommen noch einmal dran
    arbeitsagentur.search(net, {**words, "offer_types": [1], "max_pages": 1, "locations": [{"where": "Stuttgart", "radius": 50}, {"where": "Berlin", "radius": 50}, {}]})
    places = lambda term: sorted(p.get("wo", "") for p in net.asked if p["was"] == term)
    assert places("Bildung") == ["Stuttgart"] and places("Redakteur") == ["", "Berlin", "Stuttgart"]
    asked = []
    monkeypatch.setattr(indeed, "_jobspy", lambda: lambda **q: asked.append((q["search_term"], q.get("location") or q["country_indeed"])) or pd.DataFrame())
    indeed.search({**words, "location": "Stuttgart", "more_locations": [{"where": "Berlin"}], "remote": False, "daf": False,
                   "countries_abroad": ["Austria"], "search_terms_english": [], "terms_by_language": {"de": ["Redakteur"]}})
    assert [where for term, where in asked if term == "Bildung"] == ["Stuttgart"]
    assert {where for term, where in asked if term == "Redakteur"} == {"Stuttgart", "Berlin", "Deutschland", "Austria"}


def test_the_search_for_the_other_field_leaves_them_out():
    q = {name: {"search_terms_home": ["Bildung"], "search_terms_geo_urban": ["Stadtplanung"]} for name in ("arbeitsagentur", "indeed")}
    for name in q:
        c = terms.geo_terms(name, q, ["geo_urban"])
        assert c["search_terms_home"] == [] and "Stadtplanung" in c["search_terms"]
        assert terms.source_terms(name, q, ["education"], [])["search_terms_home"] == ["Bildung"]


def test_new_terms_can_be_tried_out(monkeypatch):
    seen = []
    monkeypatch.setattr(arbeitsagentur, "search", lambda net, c: seen.append(("AA", c["search_terms"] + c["search_terms_home"], c["locations"])) or [
        Job(source="Arbeitsagentur", title="Kursleitung Deutsch als Fremdsprache", url="https://a", place="Bonn"),
        Job(source="Arbeitsagentur", title="Kursleitung Yoga", url="https://b", place="Bonn")])
    monkeypatch.setattr(indeed, "search", lambda c: seen.append(("Indeed", c["search_terms"] + c["search_terms_home"], c["location"], c["abroad"] and c["countries_abroad"])) or ([], []))
    cfg = {"areas": ["daf"], "sources": {"arbeitsagentur": {"days": 30, "search_terms_home": ["Bildung"]}, "indeed": {"search_terms_home": ["Bildung"]}}}
    lines = list(check_pages.try_terms("Kursleitung; Trainer @Berlin; docent Duits @Netherlands", None, cfg))
    assert seen[:4] == [("AA", ["Kursleitung"], [{}]), ("Indeed", ["Kursleitung"], "", False),
                        ("AA", ["Trainer"], [{"where": "Berlin", "radius": 50}]), ("Indeed", ["Trainer"], "Berlin", False)]
    assert seen[4:] == [("Indeed", ["docent Duits"], "", ["Netherlands"])]  # im Ausland nur Indeed
    text = "\n".join(lines)
    assert "== Kursleitung" in text and "Arbeitsagentur: 2 Treffer, 1 passt" in text
    assert "+ Kursleitung Deutsch als Fremdsprache" in text and "- Kursleitung Yoga" in text
