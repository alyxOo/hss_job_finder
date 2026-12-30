"""Gemerkte Angaben aus gelesenen Anzeigen: wann sie gelten und wann das Tool eine Anzeige noch einmal liest (details.py)."""
from datetime import date

from hss_job_finder import details, net as net_module
from hss_job_finder.model import Job

TODAY = date(2026, 12, 30)


def ad(name="1", areas=("daf",), **kw):
    s = Job(source="Test", title=kw.pop("title", f"Lehrkraft DaF {name}"), url=kw.pop("url", f"https://a.example/{name}"), **kw)
    s.areas = list(areas)
    return s


def stored(**kw):
    return {"v": details.CACHE_VERSION, "read": True, "date": TODAY.isoformat(), "a": ["Hochschulabschluss"], "s": [], "g": "", "hq": "", "sm": {"ling": ["", "", ""]}, **kw}


class NoNet:
    blocked: set = set()


def test_ads_read_with_older_rules_are_read_again():
    old = stored(v=details.CACHE_VERSION - 1)
    assert not details._usable(ad(), old) and details._usable(ad(), stored())
    assert not details._usable(ad(), None) and details._usable(ad(), {"dead": True, "date": "2026-12-01"})
    # Was sich nicht lesen ließ, wird nicht in jedem Lauf wieder versucht
    assert details._usable(ad(), {**old, "read": False})


def test_older_facts_count_until_the_ad_is_read_again(monkeypatch):
    """Kommt eine neue Angabe dazu, werden Anzeigen neu gelesen, höchstens 200 je Seite und Lauf. 142 Stellen der Technischen
    Redaktion verschwanden am 23.12.2026 so lange, bis sie an der Reihe waren."""
    s = ad(areas=["techwriting"], title="Technischer Redakteur (m/w/d)", country="Deutschland")
    state = {"details": {s.key: stored(v=details.CACHE_VERSION - 1)}}
    monkeypatch.setattr(details, "_fetch_parallel", lambda net, postings, threads, minutes: {})
    details.enrich([s], net_module.Net(pause=0), state, max_new=0)
    assert s.ad_read and s.requirements == ["Hochschulabschluss"]
    assert state["details"][s.key]["v"] == details.CACHE_VERSION - 1  # bleibt vorgemerkt


def test_new_ads_come_before_those_read_again():
    """Nach einer neuen Regel stehen Tausende Anzeigen zum Nachlesen an. Was heute dazukam, soll trotzdem sofort gelesen sein."""
    again, fresh_other, fresh_daf, current = ad("alt"), ad("neu", areas=["marketing"]), ad("neu-daf"), ad("aktuell")
    store = {again.key: stored(v=details.CACHE_VERSION - 1), current.key: stored()}
    picked, new = details._choose([again, current, fresh_other, fresh_daf], NoNet(), store, TODAY, max_new=10, max_per_host=10)
    assert picked == [fresh_daf, fresh_other, again] and new == 3
    picked, _ = details._choose([again, current, fresh_other, fresh_daf], NoNet(), store, TODAY, max_new=10, max_per_host=2)
    assert picked == [fresh_daf, fresh_other]


def test_known_ads_are_checked_once_a_week_the_oldest_first():
    ads = {name: ad(name) for name in ("frisch", "älter", "alt", "vergeblich", "heute vergeblich")}
    store = {ads["frisch"].key: stored(date="2026-12-29"), ads["älter"].key: stored(date="2026-12-20"), ads["alt"].key: stored(date="2026-12-10"),
             ads["vergeblich"].key: stored(date="2026-12-01", tried="2026-12-29"), ads["heute vergeblich"].key: stored(date="2026-12-01", tried="2026-12-30")}
    picked, new = details._choose(list(ads.values()), NoNet(), store, TODAY, max_new=10, max_per_host=10)
    assert [s.url.rsplit("/", 1)[-1] for s in picked] == ["alt", "älter", "vergeblich"] and new == 0


def test_the_text_read_in_a_run_is_only_for_the_review(monkeypatch, tmp_path):
    """Zum Prüfen der Regeln steht der gelesene Text in der Durchsicht (--review). Gemerkt werden nur die Angaben daraus."""
    import gzip
    import json
    from hss_job_finder import cli
    s, state = ad(), {}
    text = "Ihr Profil:\n• Abgeschlossenes Studium DaF\n• Zulassung für Alphabetisierungskurse\n\nDas bieten wir:\n• Obst und ein Dienstrad"
    monkeypatch.setattr(details, "_fetch_parallel", lambda net, postings, threads, minutes: {id(s): text})
    details.enrich([s], net_module.Net(pause=0), state)
    cli.write_review([s], tmp_path / "review.jsonl.gz")
    row = json.loads(gzip.open(tmp_path / "review.jsonl.gz", "rt", encoding="utf-8").readline())
    assert row["text"] == text and "Zulassung Alphabetisierung" in row["requirements"]
    assert "Dienstrad" not in json.dumps(state, ensure_ascii=False)


def test_the_review_holds_long_ads_to_the_end(tmp_path):
    import gzip
    import json
    from hss_job_finder import cli
    from hss_job_finder.model import Job
    ad = Job(source="Indeed", title="Redaktion", url="https://example.org/lang", description="Aufgaben. " * 800 + "Ihr Profil: Volontariat")
    cli.write_review([ad], tmp_path / "review.jsonl.gz")
    with gzip.open(tmp_path / "review.jsonl.gz", "rt", encoding="utf-8") as f:
        assert json.loads(f.readline())["text"].endswith("Volontariat")


def test_the_oldest_readings_are_renewed_first():
    """Nach einer neuen Regel las jeder Lauf dieselben 600 Anzeigen der Arbeitsagentur noch einmal, und 400 blieben auf dem alten Stand (30.12.2026)."""
    ads = [ad(url=f"https://example.org/{n}", areas=["humanities"]) for n in range(4)]
    versions = [details.CACHE_VERSION - 1, details.CACHE_VERSION - 1, details.USABLE_SINCE, details.CACHE_VERSION - 1]
    store = {s.key: stored(v=v) for s, v in zip(ads, versions)}
    never_read, teaching = ad(url="https://example.org/neu", areas=["humanities"]), ad(url="https://example.org/daf", areas=["daf"])
    store[teaching.key] = stored(v=details.CACHE_VERSION - 1)
    picked, _ = details._choose([*ads, teaching, never_read], NoNet(), store, TODAY, max_new=3, max_per_host=10)
    assert [s.url.rsplit("/", 1)[-1] for s in picked] == ["neu", "2", "daf"]
