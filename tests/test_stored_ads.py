"""Gemerkte Angaben aus gelesenen Anzeigen: wann sie gelten und wann das Tool eine Anzeige noch einmal liest (details.py)."""
from datetime import date

from hss_job_finder import details, facts, net as net_module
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


BSK = "Zulassung Berufssprachkurse"


def test_older_facts_learn_from_their_quotes_and_the_title(monkeypatch):
    """200 Stellen kamen am 30.12.2026 aus der Liste des Skripts und 419 aus dem Merkzettel, gelesen nach Regeln, die Nachweise noch nicht kannten.
    Drei davon standen weit oben, obwohl schon die gemerkte Textstelle eine Zulassung für Berufssprachkurse verlangte."""
    quoted = ad("a", title="Trainer:in für Jugendliche (m/w/d)")
    named = ad("b", title="DAZ-Dozent*innen mit BSK-Zulassung (m/w/d)")
    experienced = ad("c", title="Erfahrene Verwaltungskraft für Sprachkurse", areas=["education"])
    years = ad("d", title="Dozent Erwachsenenbildung", areas=["education"], hints=["Einstieg möglich"])
    state = {"details": {
        quoted.key: stored(v=6, a=["BAMF-Zulassung"], bel={"BAMF-Zulassung": "Gültige BAMF-Zulassung für Berufssprachkurse (BSK)"}),
        named.key: stored(v=6, read=False, a=["BAMF-Zulassung"]),
        experienced.key: stored(v=6),
        years.key: stored(v=6, bel={"Hochschulabschluss": "Berufs- oder Studienabschluss und eine mindestens 2-jährige Berufserfahrung zwingend erforderlich"})}}
    monkeypatch.setattr(details, "_fetch_parallel", lambda net, postings, threads, minutes: {})
    details.enrich([quoted, named, experienced, years], net_module.Net(pause=0), state, max_new=0)
    assert BSK in quoted.requirements and "Berufssprachkurse (BSK)" in quoted.evidence[BSK]
    assert BSK in named.requirements and named.evidence[BSK] == named.title
    assert experienced.requirements == ["Hochschulabschluss", "Berufserfahrung"]
    assert "2 Jahre Erfahrung" in years.requirements and "Einstieg möglich" not in years.hints
    assert state["details"][quoted.key]["a"] == ["BAMF-Zulassung"]  # im Merkzettel bleibt, was gelesen wurde


def test_facts_read_with_the_present_rules_stay_as_they_are(monkeypatch):
    """"Möglichst die Zusatzqualifikation für Berufssprachkurse" ist ein Wunsch, auch wenn der Titel nur solche Kurse nennt (vhs Oberes Nagoldtal)."""
    s = ad(title="Lehrkräfte (m/w/d) für Berufssprachkurse (DeuFöV)")
    state = {"details": {s.key: stored(a=["BAMF-Zulassung"])}}
    monkeypatch.setattr(details, "_fetch_parallel", lambda net, postings, threads, minutes: {})
    details.enrich([s], net_module.Net(pause=0), state, max_new=0)
    assert s.requirements == ["BAMF-Zulassung"]


def test_the_list_of_the_script_says_by_which_rules_it_was_read():
    from hss_job_finder import facts
    title = "Lehrkraft in einem Azubi-BSK"
    old = ad(title=title)
    facts.from_details(old, {"requirements": ["BAMF-Zulassung"]})
    assert old.requirements == ["BAMF-Zulassung", BSK]
    read = ad(title=title)
    details._from_ad(read, "Ihr Profil:\n• Zulassung für Integrationskurse\n• idealerweise auch die Zulassung für Berufssprachkurse", {}, TODAY)
    assert BSK not in read.requirements
    again = ad(title=title)
    facts.from_details(again, facts.to_details(read))
    assert again.requirements == read.requirements


def test_older_facts_learn_from_the_quote_about_the_degree():
    """Goethe-Institut Jordanien (30.12.2026): Die Textstelle zum Studium enthält ohne Zeilenumbruch auch die verlangten Jahre."""
    from hss_job_finder import facts
    s = ad(title="Honorarlehrkräfte für Deutsch als Fremdsprache")
    facts.from_details(s, {"requirements": ["Hochschulabschluss", "Unterrichtserfahrung"], "degree_fit": {"ling": [
        "own", "Abgeschlossenes Hochschulstudium im Fach Deutsch als Fremdsprache oder das Grüne Diplom Lehrerfahrung: Mindestens 2 Jahre oder 1.500 Unter"]}})
    assert s.requirements == ["Hochschulabschluss", "2 Jahre Erfahrung"]
    beginner = ad(title="Lehrkraft DaF")
    facts.from_details(beginner, {"requirements": ["keine Erfahrung nötig"], "evidence": {"Hochschulabschluss": "Studium oder Ausbildung. Unterrichtserfahrung in Integrationskursen"}})
    assert beginner.requirements == ["keine Erfahrung nötig"]


def test_older_facts_learn_of_a_teaching_licence_and_a_master():
    """Kantonsschulen auf jobs.ch und KULTweet, 31.12.2026: Die Liste des Skripts war dort noch nach alten Regeln gelesen."""
    from hss_job_finder import facts
    school = ad(title="Lehrperson Deutsch")
    facts.from_details(school, {"requirements": ["Hochschulabschluss"], "level": "Bachelor", "degree_fit": {"ling": [
        "any", "Sie bringen ein abgeschlossenes Hochschulstudium und die Lehrberechtigung für die Sekundarstufe II mit"]}})
    assert "Lehramt/Lehrbefähigung" in school.requirements and "Lehrberechtigung" in school.evidence["Lehramt/Lehrbefähigung"]
    university = ad(title="Lehrkraft für besondere Aufgaben, Deutsch als Fremdsprache (m/w/d) in Teilzeit")
    facts.from_details(university, {"salary": "TV-L E11"})
    assert university.level == "Master"


def test_an_ad_that_could_not_be_read_is_tried_again_the_next_day():
    """HU Berlin (31.12.2026): Am 28.12. war keine Anzeige lesbar. Danach fragte erst nach einer Woche wieder jemand."""
    unread, known, today = ad("ungelesen"), ad("gelesen"), ad("heute")
    store = {unread.key: stored(read=False, date="2026-12-29"), known.key: stored(date="2026-12-29"), today.key: stored(read=False)}
    picked, _ = details._choose([unread, known, today], NoNet(), store, TODAY, max_new=10, max_per_host=10)
    assert picked == [unread]
    store[unread.key]["tried"] = TODAY.isoformat()  # heute schon vergeblich versucht
    assert details._choose([unread, known, today], NoNet(), store, TODAY, max_new=10, max_per_host=10)[0] == []


def test_a_stored_unpaid_job_is_checked_against_todays_rule():
    """Eine Honorarstelle galt als unbezahlt, weil in der Anzeige "noch eine ehrenamtliche Tätigkeit" stand (31.12.2026)."""
    def stored(quote):
        s = Job(source="x", title="Lehrkraft für Deutsch als Fremdsprache (m/w/d)", url="https://example.org/1")
        facts.from_cache(s, {"read": True, "v": 10, "a": ["Hochschulabschluss", "unbezahlt"], "bel": {"unbezahlt": quote}})
        return s.requirements
    assert stored("Lehreinsätze sind weder eine abhängige Beschäftigung noch eine ehrenamtliche Tätigkeit.") == ["Hochschulabschluss"]
    assert stored("Please note that this is an unpaid internship.") == ["Hochschulabschluss", "unbezahlt"]
