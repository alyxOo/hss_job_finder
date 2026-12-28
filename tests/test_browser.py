"""Browser-Skript: Seiten im Chrome lesen, Handliste schreiben und hochladen."""
from helpers import *  # noqa: F401,F403


def test_browser_net_reads_pages_in_a_real_browser(tmp_path):
    pytest.importorskip("playwright")
    import requests as rq
    from hss_job_finder import browser, details
    from hss_job_finder.net import Blocked
    server = _site(tmp_path); host = f"127.0.0.1:{server.server_port}"; base = f"http://{host}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.1, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    try:
        assert net.uses_browser(base + "/jobs") and not net.uses_browser("https://example.org/")
        assert "DaF-Lehrkraft (m/w/d) in Lissabon" in net.text(base + "/jobs")
        # der Browser führt Skripte aus: nachgeladener Text ist da
        job = Job(source="Test", title="DaF-Lehrkraft", url=base + "/ad1")
        text = details.fetch_text(net, job)
        assert "Nachgeladen per Skript" in text and "Unbefristete Festanstellung" in text
        # Dateien kommen aus dem Fenster selbst, nicht über einen zweiten Abrufweg
        pdf = net.get(base + "/datei.pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-1.4") and "pdf" in pdf.headers["Content-Type"]
        # robots.txt gilt, und bei HTTP 403 ist für den Host Schluss
        with pytest.raises(rq.HTTPError):
            net.get(base + "/intern/x")
        with pytest.raises(Blocked):
            net.get(base + "/zu")
        with pytest.raises(Blocked):
            net.get(base + "/jobs")
    finally:
        net.close(); server.shutdown()


def test_browser_results_round_trip_through_manual_list(tmp_path):
    import yaml
    from datetime import date
    from hss_job_finder import browser, cli
    s = Job(source="Goethe-Institut Portugal", title="DaF-Lehrkraft", url="https://www.goethe.de/x", country="Portugal", place="Lissabon")
    s.areas, s.ad_read, s.requirements, s.work = ["daf"], True, ["Hochschulabschluss"], ["unbefristet"]
    s.evidence = {"Hochschulabschluss": "Abgeschlossenes Hochschulstudium"}
    f = tmp_path / "browser.yaml"
    f.write_text(yaml.safe_dump(browser.to_manual([s], date(2026, 12, 14)), allow_unicode=True), encoding="utf-8")
    jobs = cli.manual_jobs([str(f)], date(2026, 12, 15))
    cli.apply_manual_details(jobs)
    j = jobs[0]
    assert (j.source, j.place, j.preset_area, j.ad_read) == ("Goethe-Institut Portugal", "Lissabon", "daf", True)
    assert j.requirements == ["Hochschulabschluss"] and j.work == ["unbefristet"] and j.evidence
    assert cli.manual_jobs([str(f)], date(2027, 2, 1)) == []  # nach keep_days verfallen


def test_browser_net_can_drive_an_installed_chrome(tmp_path, monkeypatch):
    pw = pytest.importorskip("playwright.sync_api")
    from hss_job_finder import browser
    with pw.sync_playwright() as p:
        binary = p.chromium.executable_path
    monkeypatch.setenv("HOME", str(tmp_path))
    server = _site(tmp_path); host = f"127.0.0.1:{server.server_port}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.1, headless=True, own_chrome=True, chrome_path=binary,
                                 chrome_args=("--no-sandbox",))
    except RuntimeError as e:
        pytest.skip(str(e))
    try:
        assert "DaF-Lehrkraft (m/w/d) in Lissabon" in net.text(f"http://{host}/jobs")
    finally:
        net.close(); server.shutdown()


def test_results_go_to_the_data_branch_and_nothing_stays_local(tmp_path):
    import subprocess
    from hss_job_finder import browser
    git = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, capture_output=True, text=True, check=True)
    remote = tmp_path / "remote.git"; git(tmp_path, "init", "-q", "--bare", str(remote))
    work = tmp_path / "work"; git(tmp_path, "clone", "-q", str(remote), str(work))
    git(work, "config", "user.name", "t"); git(work, "config", "user.email", "t@t")
    (work / "start.txt").write_text("x\n"); git(work, "add", "-A"); git(work, "commit", "-q", "-m", "start"); git(work, "push", "-q", "origin", "HEAD:main")
    # der tägliche Lauf hat schon seinen Merkzettel im Branch data
    other = tmp_path / "other"; git(tmp_path, "clone", "-q", str(remote), str(other))
    git(other, "checkout", "-q", "--orphan", "data"); subprocess.run(["git", "rm", "-rq", "--cached", "."], cwd=other, capture_output=True); (other / "start.txt").unlink(missing_ok=True); (other / "state.json").write_text("{}\n")
    git(other, "add", "-A"); git(other, "commit", "-q", "-m", "Merkzettel"); git(other, "push", "-q", "origin", "data")

    assert browser.remote_read(work, browser.LIST_FILE) is None
    assert browser.remote_write(work, {browser.LIST_FILE: "jobs: []\n", browser.MEMORY_FILE: "{}"}) == "Hochgeladen."
    files = git(remote, "ls-tree", "--name-only", "data").stdout.split()
    assert sorted(files) == ["browser.yaml", "browser_state.json", "state.json"]      # Merkzettel bleibt erhalten
    assert browser.remote_read(work, browser.LIST_FILE) == "jobs: []\n"
    assert git(work, "status", "--porcelain").stdout == "" and not (work / "browser.yaml").exists()  # lokal liegt nichts
    assert git(remote, "log", "--format=%s", "main").stdout.strip() == "start"  # main bekommt keinen Commit
    assert "nichts hochzuladen" in browser.remote_write(work, {browser.LIST_FILE: "jobs: []\n", browser.MEMORY_FILE: "{}"})
    # der tägliche Lauf schreibt dazwischen: beim nächsten Hochladen bleibt sein Stand erhalten
    git(other, "fetch", "-q", "origin", "data"); git(other, "reset", "-q", "--hard", "FETCH_HEAD")
    (other / "state.json").write_text('{"neu": 1}\n')
    git(other, "add", "-A"); git(other, "commit", "-q", "-m", "Merkzettel 2"); git(other, "push", "-q", "origin", "data")
    assert browser.remote_write(work, {browser.LIST_FILE: "jobs: [1]\n"}) == "Hochgeladen."
    assert git(remote, "show", "data:state.json").stdout == '{"neu": 1}\n' and git(remote, "show", "data:browser.yaml").stdout == "jobs: [1]\n"
    assert git(remote, "rev-list", "--count", "data").stdout.strip() == "1"  # der Branch wächst nicht


def test_blocked_site_keeps_its_earlier_entries(tmp_path):
    import yaml
    from datetime import date
    from hss_job_finder import browser, cli
    out = tmp_path / "browser.yaml"
    old = {"source": "Im Browser gelesen", "checked": "2026-12-14", "keep_days": 21, "jobs": [
        {"title": "Lehrkraft Lissabon", "url": "https://www.goethe.de/ins/pt/a.html", "source": "Goethe-Institut Portugal"},
        {"title": "Lehrkraft Rom", "url": "https://www.goethe.de/ins/it/b.html", "source": "Goethe-Institut Italien"},
        {"title": "Lektorat", "url": "https://www.daad.de/x", "source": "DAAD"}]}
    old_text = yaml.safe_dump(old, allow_unicode=True)
    new = [{"title": "Lehrkraft Lissabon", "url": "https://www.goethe.de/ins/pt/a.html", "source": "Goethe-Institut Portugal"}]
    # Goethe hat mitten im Lauf gesperrt: Rom bleibt, das nicht gesperrte DAAD wird nicht aufgefüllt
    assert browser.keep_blocked(new, old_text, {"www.goethe.de"}, date(2026, 12, 20)) == 1
    assert [j["title"] for j in new] == ["Lehrkraft Lissabon", "Lehrkraft Rom"] and new[1]["seen"] == "2026-12-14"
    # ohne Sperre gilt die neue Liste allein
    fresh = [dict(new[0])]
    assert browser.keep_blocked(fresh, old_text, set(), date(2026, 12, 20)) == 0 and len(fresh) == 1
    # behaltene Einträge verfallen nach ihrem eigenen Datum, auch wenn die Datei neu ist
    out.write_text(yaml.safe_dump({**old, "checked": "2027-01-10", "jobs": new}, allow_unicode=True), encoding="utf-8")
    titles = [j.title for j in cli.manual_jobs([str(out)], date(2027, 1, 10))]
    assert titles == ["Lehrkraft Lissabon"]


def test_start_run_without_gh_says_what_to_do(monkeypatch, tmp_path):
    import shutil
    from hss_job_finder import browser
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert "gh auth login" in browser.start_run(tmp_path)


def test_browser_only_pages_are_skipped_in_the_daily_run():
    asked = []
    class N(FixtureNet):
        def text(self, url, **kw):
            asked.append(url)
            return "<main><a href='/a'>Lehrkraft Deutsch als Fremdsprache (m/w/d)</a></main>"
    pages_cfg = {"pages": {"list": [{"name": "Nur Browser", "url": "https://www.daad.de/x", "browser_only": True},
                                    {"name": "Immer", "url": "https://example.org/jobs"}]}}
    cli.run({"areas": ["daf"], "ad_texts": {"enabled": False}, "sources": pages_cfg}, {"pages"}, {}, N())
    assert asked == ["https://example.org/jobs"]
    asked.clear()
    cli.run({"areas": ["daf"], "ad_texts": {"enabled": False}, "browser_run": True, "sources": pages_cfg}, {"pages"}, {}, N())
    assert sorted(asked) == ["https://example.org/jobs", "https://www.daad.de/x"]


def test_browser_script_takes_hosts_and_pages_of_browser_only_entries(monkeypatch, tmp_path):
    from hss_job_finder import browser
    seen = {}

    class Fake:
        def __init__(self, hosts=(), **kw):
            seen["hosts"] = hosts
            raise RuntimeError("stop")  # nur die Auswahl prüfen, keinen Browser starten

    def fake_run(cfg, only, state, net):  # wird nicht erreicht
        raise AssertionError
    cfg = tmp_path / "config.yaml"
    cfg.write_text("""areas: [daf]
sources:
  pages:
    list:
      - {name: Baito, url: "https://www.getbaito.com/de/jobs?q=x", browser_only: true}
      - {name: Normal, url: "https://example.org/jobs"}
""", encoding="utf-8")
    monkeypatch.setattr(browser, "BrowserNet", Fake)
    assert browser.main(["--config", str(cfg), "--out", str(tmp_path / "out.yaml"), "--no-run"]) == 1
    assert "getbaito.com" in seen["hosts"] and "goethe.de" in seen["hosts"]


def test_browser_net_reads_listed_pages_despite_robots(tmp_path):
    # Seiten, die in der config.yaml mit ignore_robots stehen, liest das Skript trotz robots.txt (Entscheidung
    # vom 16.12.2026). Bei 403, 429 und Sicherheitsabfragen hört es weiterhin auf.
    pytest.importorskip("playwright")
    from hss_job_finder import browser
    from hss_job_finder.net import Blocked
    server = _site(tmp_path); host = f"127.0.0.1:{server.server_port}"; base = f"http://{host}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.1, headless=True, robots_exceptions=(host,))
    except RuntimeError as e:
        pytest.skip(str(e))
    try:
        assert "geheim" in net.text(base + "/intern/x")
        with pytest.raises(Blocked):
            net.get(base + "/zu")
    finally:
        net.close(); server.shutdown()


def test_browser_script_passes_robots_exceptions(monkeypatch, tmp_path):
    from hss_job_finder import browser
    seen = {}

    class Fake:
        def __init__(self, hosts=(), robots_exceptions=(), **kw):
            seen["hosts"], seen["robots"] = hosts, robots_exceptions
            raise RuntimeError("stop")
    cfg = tmp_path / "config.yaml"
    cfg.write_text("""areas: [daf]
sources:
  pages:
    list:
      - {name: Glassdoor, url: "https://www.glassdoor.de/Job/x-jobs-SRCH_KO0,1.htm", browser_only: true, ignore_robots: true}
      - {name: Apotheker Verlag, url: "https://dav-medien.softgarden.io/de/vacancies", browser_only: true}
""", encoding="utf-8")
    monkeypatch.setattr(browser, "BrowserNet", Fake)
    assert browser.main(["--config", str(cfg), "--out", str(tmp_path / "out.yaml"), "--no-run"]) == 1
    assert "glassdoor.de" in seen["hosts"] and "dav-medien.softgarden.io" in seen["hosts"]
    assert seen["robots"] == ("glassdoor.de",)


def test_browser_script_names_every_site_and_keeps_goethe_order(monkeypatch, tmp_path, capsys):
    # Die Ausgabe nennt alle Seiten des Skripts, nicht nur Goethe (gewünscht am 16.12.2026), auch solche ohne
    # Treffer. Die Reihenfolge der Goethe-Länderseiten bleibt über die Läufe erhalten (browser_state.json).
    import json as json_module
    import re
    from hss_job_finder import browser, cli
    from hss_job_finder.model import Job
    seen = {}

    class FakeNet:
        blocked = {"www.goethe.de"}
        problems = {"www.goethe.de": ["Blocked: www.goethe.de sperrt bei https://www.goethe.de/ins/pl/x.html (HTTP 403)"]}
        pages_read = 7
        def __init__(self, hosts=(), **kw):
            self.hosts = hosts
        def uses_browser(self, url):
            return browser.on_hosts(url, self.hosts)
        def close(self):
            pass

    def fake_run(cfg, only, state, net):
        seen["goethe"] = json_module.loads(json_module.dumps(state.get("goethe")))
        state.setdefault("goethe", {}).setdefault("read_run", {})["pl"] = 2
        return [Job(source="Glassdoor, Linguistik", title="Wissenschaftliche Mitarbeiterin Linguistik",
                    url="https://www.glassdoor.de/job-listing/x.htm?jl=1"),
                Job(source="Glassdoor, Lektorat", title="Lektor (m/w/d)", url="https://www.glassdoor.de/job-listing/y.htm?jl=2"),
                Job(source="baito, Deutsch als Fremdsprache", title="DaF-Lehrkraft", url="https://www.getbaito.com/de/job/z"),
                Job(source="Goethe-Institut Polen", title="Lehrkraft DaF", url="https://www.goethe.de/ins/pl/de/sta/war/ueb/kar.html#a")], []
    cfg = tmp_path / "config.yaml"
    cfg.write_text("""areas: [daf]
sources:
  pages:
    list:
      - {name: "Glassdoor, Linguistik", url: "https://www.glassdoor.de/Job/linguistik-jobs-SRCH_KO0,10.htm", browser_only: true, ignore_robots: true}
      - {name: "Glassdoor, Lektorat", url: "https://www.glassdoor.de/Job/lektorat-jobs-SRCH_KO0,8.htm", browser_only: true, ignore_robots: true}
      - {name: "baito, Deutsch als Fremdsprache", url: "https://www.getbaito.com/de/jobs?q=DaF", browser_only: true}
      - {name: "Mediengruppe Deutscher Apotheker Verlag (Stuttgart)", url: "https://dav-medien.softgarden.io/de/vacancies", browser_only: true}
""", encoding="utf-8")
    out = tmp_path / "out.yaml"
    (tmp_path / ".browser_state.json").write_text(json_module.dumps({"details": {}, "page_hashes": {}, "goethe": {"read_run": {"ar": 1}}}))
    monkeypatch.setattr(browser, "BrowserNet", FakeNet)
    monkeypatch.setattr(cli, "run", fake_run)
    assert browser.main(["--config", str(cfg), "--out", str(out), "--no-run"]) == 0
    captured = capsys.readouterr()
    printed = captured.out
    assert "www.goethe.de: 1 Seite nicht gelesen" in captured.err
    # Anzeigen ohne Text stehen gesammelt unter einer Überschrift, bei gesperrten Seiten mit dem Grund
    assert re.search(r"Ohne Anzeigentext \(4\):\n", captured.err)
    assert re.search(r"Lehrkraft DaF .*goethe\.de.*\(gesperrt\)", captured.err)
    first = printed.splitlines()[1]
    assert all(site in first for site in ("Goethe-Institut", "DAAD", "Glassdoor", "baito", "Apotheker Verlag"))
    table = printed.split("Stellen je Seite:")[1]
    assert re.search(r"2\s+Glassdoor\n", table) and re.search(r"1\s+baito\n", table)
    assert re.search(r"0\s+DAAD\n", table) and re.search(r"0\s+Mediengruppe Deutscher Apotheker Verlag \(Stuttgart\)\n", table)
    assert re.search(r"1\s+Goethe-Institut \(gesperrt", table)
    assert "Dauer:" in printed
    assert seen["goethe"] == {"read_run": {"ar": 1}}
    saved = json_module.loads((tmp_path / ".browser_state.json").read_text())
    assert saved["goethe"]["read_run"] == {"ar": 1, "pl": 2}


def test_german_cloudflare_check_counts_as_challenge():
    # Glassdoor zeigte am 16.12.2026 auf einer Anzeigenseite "Nur einen Moment…" (Cloudflare, HTTP 403). Kommt die
    # Seite mit einem anderen Status, soll das Skript sie trotzdem als Sicherheitsabfrage erkennen und aufhören.
    from hss_job_finder import browser
    assert browser.CHALLENGE.search("<title>Nur einen Moment…</title>")
    assert not browser.CHALLENGE.search("<title>Lehrkraft DaF</title><p>Einen Moment bitte, wir laden die Stellen.</p>")


def test_data_branch_commit_uses_the_account_from_the_config(tmp_path):
    # Die Commits im Branch data sollen unter dem eigenen GitHub-Konto mit der noreply-Adresse laufen, nicht unter der
    # E-Mail-Adresse aus der lokalen Git-Einstellung (die wäre im öffentlichen Repository sichtbar).
    import subprocess
    from hss_job_finder import browser
    git = lambda cwd, *a: subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True)
    remote = tmp_path / "remote.git"; git(tmp_path, "init", "-q", "--bare", str(remote))
    work = tmp_path / "work"; git(tmp_path, "clone", "-q", str(remote), str(work))
    git(work, "config", "user.name", "privat"); git(work, "config", "user.email", "privat@example.org")
    identity = {"name": "konto", "email": "1+konto@users.noreply.github.com"}
    assert browser.remote_write(work, {browser.LIST_FILE: "jobs: []\n"}, identity=identity) == "Hochgeladen."
    author = git(remote, "log", "-1", "--format=%an <%ae>|%cn <%ce>", "data").stdout.strip()
    assert author == "konto <1+konto@users.noreply.github.com>|konto <1+konto@users.noreply.github.com>"


def test_browser_script_passes_the_commit_identity(monkeypatch, tmp_path):
    from hss_job_finder import browser, cli
    seen = {}

    class FakeNet:
        blocked: set = set(); problems: dict = {}; pages_read = 0
        def __init__(self, hosts=(), **kw): self.hosts = hosts
        def uses_browser(self, url): return True
        def close(self): pass
    cfg = tmp_path / "config.yaml"
    cfg.write_text("areas: [daf]\ncommit_identity: {name: konto, email: 1+konto@users.noreply.github.com}\n", encoding="utf-8")
    monkeypatch.setattr(browser, "BrowserNet", FakeNet)
    monkeypatch.setattr(cli, "run", lambda cfg, only, state, net: ([Job(source="DAAD", title="Lektorat", url="https://www.daad.de/x")], []))
    monkeypatch.setattr(browser, "remote_read", lambda folder, name: None)
    monkeypatch.setattr(browser, "remote_write", lambda folder, files, identity=None: seen.setdefault("identity", identity) and "Hochgeladen.")
    assert browser.main(["--config", str(cfg), "--no-run"]) == 0
    assert seen["identity"] == {"name": "konto", "email": "1+konto@users.noreply.github.com"}


def test_goethe_gets_a_long_pause():
    """goethe.de sperrte bei 1,5 und 3 Sekunden Abstand nach 47 bzw. 60 Seiten. Erlaubt sind 5 Abrufe pro Minute."""
    from hss_job_finder import browser
    assert browser.host_pause("www.goethe.de", 3.0) == 12.0
    assert browser.host_pause("www.daad.de", 3.0) == 3.0
    for site in ("www.karriereportal-stellen.berlin.de", "service.bund.de"):
        assert browser.host_pause(site, 3.0) == 5.0  # die robots.txt schließt den Abruf aus, deshalb besonders langsam


def test_browser_only_sources_skip_the_daily_run():
    """Goethe, KULTweet und Klett Sprachen sperren GitHub bei jedem Lauf (Läufe bis 18.12.2026). Sie laufen nur im Skript."""
    import argparse
    import yaml
    from hss_job_finder import browser, cli
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    names = [n for n, _ in cli.source_steps(cfg, set(), {}, None, ["daf", "humanities"], False)]
    assert "Goethe-Institut" not in names and "KULTweet" not in names
    klett = next(e for e in cfg["sources"]["pages"]["list"] if "umantis" in e["url"])
    assert klett.get("browser_only")
    only = {x for x in browser.BROWSER_SOURCES.split(",")}
    assert {"goethe", "kultweet"} <= only and "kultweet.de" in browser.BROWSER_HOSTS
    run = browser.browser_config(cfg, only, browser.BROWSER_HOSTS, argparse.Namespace(max_ads=40, list_pages=1))
    names = [n for n, _ in cli.source_steps(run, set(), {}, None, ["daf", "humanities"], False)]
    assert "Goethe-Institut" in names and "KULTweet" in names


def test_sources_not_chosen_keep_their_entries():
    """Wer beim Start nur 2 3 4 wählt, verliert die Goethe-Stellen der letzten Liste nicht (Auswahlmenü, 18.12.2026)."""
    import yaml
    from datetime import date
    from hss_job_finder import browser
    old = {"checked": "2026-12-16", "jobs": [
        {"title": "Lehrkraft Rom", "url": "https://www.goethe.de/ins/it/b.html", "source": "Goethe-Institut Italien"},
        {"title": "Lektorat", "url": "https://www.daad.de/x", "source": "DAAD"}]}
    new = [{"title": "Lektorat neu", "url": "https://www.daad.de/y", "source": "DAAD"}]
    kept = browser.keep_blocked(new, yaml.safe_dump(old), set(), date(2026, 12, 18), read_hosts={"daad.de"})
    assert kept == 1 and [j["title"] for j in new] == ["Lektorat neu", "Lehrkraft Rom"]


def test_geo_pages_have_their_own_menu_entry():
    """Kulturgeographie (18.12.2026): "geo" liest nur die gesperrten Seiten der Kulturgeographie, "pages" die übrigen."""
    import argparse
    from hss_job_finder import browser
    cfg = {"sources": {"pages": {"list": [
        {"name": "Ling", "url": "https://a.example/x", "browser_only": True},
        {"name": "Geo", "url": "https://b.example/x", "browser_only": True, "field": "geo"},
        {"name": "Geo2", "url": "https://c.example/x", "browser_only": True, "area": "geo_urban"},
        {"name": "GitHub", "url": "https://d.example/x"}]}}}
    a = argparse.Namespace(max_ads=40, list_pages=1)
    names = lambda only: [e["name"] for e in browser.browser_config(cfg, only, (), a)["sources"]["pages"]["list"]]
    assert names({"pages"}) == ["Ling"]
    assert names({"geo"}) == ["Geo", "Geo2"]
    assert names({"pages", "geo"}) == ["Ling", "Geo", "Geo2"]
    assert browser.run_sources({"geo", "daad"}) == {"pages", "daad"}
    assert "geo" in browser.BROWSER_SOURCES.split(",")


def test_check_page_is_not_waited_out():
    """Wunsch vom 18.12.2026: Seiten mit Bot-Check probeweise ins Skript. Das Skript wartet eine Prüfseite aber nicht
    ab (Anubis und Cloudflare lösen sich sonst von selbst im Browser), es meldet sie sofort als Sperre."""
    from hss_job_finder import browser
    waited = []

    class Resp:
        status, headers = 200, {"content-type": "text/html"}

    class FakePage:
        url = "https://x.example/jobs"
        def goto(self, url, **kw): return Resp()
        def content(self): return "<html><title>Making sure you're not a bot!</title><p>Anubis</p></html>"
        def wait_for_load_state(self, *a, **kw): waited.append(1)

    net = object.__new__(browser.BrowserNet)
    net.browser_pause, net.timeout, net._last = 0.0, 5, {}
    got = net._load(None, FakePage(), "https://x.example/jobs")
    assert not waited and browser.CHALLENGE.search(got._html)
    assert browser.CHALLENGE.search("Dein Browser wird geprüft!")  # HU Berlin, 18.12.2026


def test_check_page_after_redirect_blocks_the_target_not_the_board():
    """KULTweet leitet jede Anzeige auf die Seite des Arbeitgebers weiter (stelle-oeffnen.php, 18.12.2026). Zeigt diese
    Seite eine Prüfung, gilt die Sperre für den Arbeitgeber, nicht für KULTweet."""
    from hss_job_finder import browser

    net = object.__new__(browser.BrowserNet)
    net.blocked, net.pages_read, net.problems, net.limits = set(), 0, {}, {}
    net.allowed = lambda url: True
    html = "<html><title>Just a moment...</title></html>"
    net._fetch = lambda url: browser.Page("https://www.arbeitgeber.example/stelle", 200, {}, html.encode(), html)
    try:
        net._get("https://www.kultweet.de/stelle-oeffnen.php?anzeige=1")
    except Exception:
        pass
    assert "www.kultweet.de" not in net.blocked and "www.arbeitgeber.example" in net.blocked


def _quiet_net(limits):
    """BrowserNet ohne Browser: jede Adresse liefert dieselbe kleine Seite."""
    from collections import Counter
    from hss_job_finder import browser
    net = object.__new__(browser.BrowserNet)
    net.hosts, net.limits, net.read = ("goethe.de", "daad.de"), limits, Counter()
    net.blocked, net.partial, net.done, net.pages_read, net.problems = set(), set(), set(), 0, {}
    net.allowed = lambda url: True
    net._fetch = lambda url: browser.Page(url, 200, {}, b"<html>ok</html>", "<html>ok</html>")
    return net


def test_script_stops_before_a_site_blocks_it():
    """goethe.de sperrte bisher nach 47 bis 60 Seiten. Das Skript hört vorher auf und liest am nächsten Tag weiter."""
    from hss_job_finder import browser
    from hss_job_finder.net import Blocked
    net = _quiet_net({"goethe.de": 2})
    for i in range(2):
        net.get(f"https://www.goethe.de/ins/{i}")
    with pytest.raises(Blocked, match="im nächsten Lauf"):
        net.get("https://www.goethe.de/ins/3")
    assert net.partial == net.blocked == {"www.goethe.de"} and net.read["goethe.de"] == 2
    net.get("https://www.daad.de/x")  # andere Seiten gehen weiter
    lines = browser.site_table([], {"Goethe-Institut": {"goethe.de"}, "DAAD": {"daad.de"}}, net.blocked, net.partial)
    assert lines == ["     0  Goethe-Institut (der Rest kommt im nächsten Lauf)", "     0  DAAD"]
    assert browser.GOETHE_LIST_PAGES < browser.HOST_LIMIT["goethe.de"] < 47


def test_goethe_leaves_requests_for_the_ads_and_continues_next_time():
    from datetime import date
    import yaml
    from hss_job_finder import browser
    from hss_job_finder.sources import goethe
    net, state = _quiet_net({"goethe.de": 40}), {}
    cfg = {"list_pages": 3, "institutes": False, "subpages": False, "countries": ["pl", "fr", "it", "es"]}
    goethe.search(net, cfg, state)
    assert net.read["goethe.de"] == 3 and net.partial == {"www.goethe.de"} and not net.blocked  # die Zentrale und zwei Länder
    first = {s for s in net.done if s != "Goethe-Institut (Zentrale)"}
    assert len(first) == 2
    # Alte Einträge der gelesenen Länder sind weg, wenn sie dort nicht mehr stehen. Die der übrigen bleiben.
    old = yaml.safe_dump({"checked": "2026-12-20", "jobs": [
        {"title": c, "url": f"https://www.goethe.de/ins/{c}", "source": f"Goethe-Institut {c}"} for c in ("Polen", "Frankreich", "Italien", "Spanien")]})
    jobs = []
    browser.keep_blocked(jobs, old, net.partial, date(2026, 12, 23), read_hosts={"goethe.de"}, done=net.done)
    assert {j["source"] for j in jobs} == {f"Goethe-Institut {c}" for c in ("Polen", "Frankreich", "Italien", "Spanien")} - first
    net = _quiet_net({"goethe.de": 40})
    goethe.search(net, cfg, state)
    assert {s for s in net.done if s != "Goethe-Institut (Zentrale)"} == {j["source"] for j in jobs}  # jetzt die anderen beiden


def test_script_also_reads_what_github_could_not():
    from datetime import date
    import json
    from hss_job_finder import browser, state as state_store
    state = {}
    state_store.remember_blocked(state, {"www.jobs.ch", "eu-careers.europa.eu"}, date(2026, 12, 22))
    state_store.remember_unreachable(state, {"www.uni-x.de"}, date(2026, 12, 22))
    text = json.dumps(state)
    assert browser.missed_on_github(text, date(2026, 12, 23)) == {"jobs.ch", "eu-careers.europa.eu", "uni-x.de"}
    assert browser.missed_on_github(text, date(2026, 12, 30)) == set() == browser.missed_on_github(None, date(2026, 12, 23)) == browser.missed_on_github("kaputt", date(2026, 12, 23))
    import argparse
    cfg = {"sources": {"pages": {"list": [{"name": "jobs.ch, Linguistik", "url": "https://www.jobs.ch/de/x"}, {"name": "Andere", "url": "https://a.example/"}]}}}
    chosen = browser.browser_config(cfg, {"pages"}, ("jobs.ch",), argparse.Namespace(max_ads=40, list_pages=1))
    assert [e["name"] for e in chosen["sources"]["pages"]["list"]] == ["jobs.ch, Linguistik"]


def _eures_run(monkeypatch, tmp_path, missed, only="pages"):
    """Ein Lauf des Skripts, bei dem GitHub die Hosts in missed zuletzt nicht abrufen konnte."""
    import yaml
    from datetime import date
    from hss_job_finder import browser, state as state_store
    from test_eures import DETAIL, HIT
    seen = {"posts": 0, "details": 0, "files": {}}

    class FakeNet:
        blocked: set = set(); problems: dict = {}; pages_read = 0
        def __init__(self, hosts=(), **kw): seen["hosts"] = self.hosts = hosts
        def uses_browser(self, url): return browser.on_hosts(url, self.hosts)
        def close(self): pass
        def text(self, url, **kw): return "<main><a href='https://eu-careers.europa.eu/job/1'>Computational Linguist</a></main>"
        def post_json(self, url, payload):
            seen["posts"] += 1
            return {"jvs": [HIT]}
        def json(self, url, **kw):
            seen["details"] += 1
            return DETAIL
    cfg = tmp_path / "config.yaml"
    cfg.write_text("""areas: [daf, computational_linguistics]
ad_texts: {enabled: false}
sources:
  eures: {enabled: true, max_pages: 1, searches: [{countries: [nl], title: [Duits]}]}
  pages:
    list:
      - {name: EU Careers, url: "https://eu-careers.europa.eu/en/jobs", link_contains: /job/}
""", encoding="utf-8")
    state = {}
    state_store.remember_blocked(state, missed, date.today())
    remote = {browser.GITHUB_FILE: json.dumps(state)}
    monkeypatch.setattr(browser, "BrowserNet", FakeNet)
    monkeypatch.setattr(browser, "remote_read", lambda folder, name: remote.get(name) or seen["files"].get(name))
    monkeypatch.setattr(browser, "remote_write", lambda folder, files, identity=None: seen["files"].update(files) or "Hochgeladen.")
    assert browser.main(["--config", str(cfg), "--only", only, "--no-run"]) == 0
    seen["sources"] = sorted(j["source"] for j in yaml.safe_load(seen["files"].get(browser.LIST_FILE, "jobs: []"))["jobs"])
    return seen


def test_script_takes_over_eures_when_it_refused_github(monkeypatch, tmp_path, capsys):
    """EURES ist eine Schnittstelle. Hat sie GitHub abgelehnt, fragt das Skript sie vom eigenen Rechner aus, aber nicht über das
    Browserfenster: Dort käme statt der Daten eine Anzeige der Daten an."""
    seen = _eures_run(monkeypatch, tmp_path, {"europa.eu", "eu-careers.europa.eu"})
    assert seen["sources"] == ["EU Careers", "EURES"] and seen["posts"] == 1
    assert "europa.eu" not in seen["hosts"] and "eu-careers.europa.eu" in seen["hosts"]
    assert "   1  EURES" in capsys.readouterr().out
    # Ort und Gehalt stehen im Merkzettel des Skripts, der nächste Lauf holt sie nicht noch einmal
    again = _eures_run(monkeypatch, tmp_path, {"europa.eu"})
    assert again["details"] == 1  # neuer Merkzettel, zum Vergleich
    from hss_job_finder import browser
    memory = json.loads(seen["files"][browser.MEMORY_FILE])
    assert memory["eures"]["ABC123"]["city"] == "Leiden" and browser.load_memory(json.dumps(memory), False)["eures"] == memory["eures"]


def test_script_leaves_eures_to_github_otherwise(monkeypatch, tmp_path):
    assert _eures_run(monkeypatch, tmp_path, {"eu-careers.europa.eu"})["posts"] == 0  # GitHub hat EURES selbst gelesen
    assert _eures_run(monkeypatch, tmp_path, {"europa.eu"}, only="daad")["posts"] == 0  # nur DAAD gewählt


def test_what_github_read_itself_replaces_the_local_list(tmp_path):
    """Das Skript springt ein, solange eine Seite GitHub sperrt. Liest GitHub sie wieder selbst, zählt nur noch dessen Liste, sonst
    blieben vergebene Stellen bis zu drei Wochen stehen."""
    import yaml
    from datetime import date
    local = tmp_path / "browser.yaml"
    local.write_text(yaml.safe_dump({"checked": date.today().isoformat(), "keep_days": 21, "jobs": [
        {"title": "Linguist (m/w/d) alt", "url": "https://www.jobs.ch/1", "source": "jobs.ch, Linguistik"},
        {"title": "Lektor für Deutsch", "url": "https://www.daad.de/2", "source": "DAAD"},
        {"title": "Computerlinguist (m/w/d)", "url": "https://zu.example/3", "source": "Gesperrte Seite"}]}), encoding="utf-8")
    hand = tmp_path / "manual_jobs.yaml"
    hand.write_text(yaml.safe_dump({"checked": date.today().isoformat(), "jobs": [
        {"title": "Linguistin (m/w/d) von Hand", "url": "https://www.jobs.ch/9", "source": "jobs.ch, Linguistik"}]}), encoding="utf-8")

    class N(FixtureNet):
        def text(self, url, **kw):
            if "zu.example" in url:
                raise requests.HTTPError("403")
            return "<main><a href='/stelle/7'>Lektorin Sprachwissenschaft (m/w/d)</a></main>"
    cfg = {"areas": ["linguistics", "daf"], "ad_texts": {"enabled": False}, "manual_files": [str(local), str(hand)],
           "sources": {"pages": {"list": [{"name": "jobs.ch, Linguistik", "url": "https://www.jobs.ch/liste", "link_contains": "/stelle/"},
                                          {"name": "Gesperrte Seite", "url": "https://zu.example/liste", "link_contains": "/stelle/"}]}}}
    jobs, _ = cli.run(cfg, {"pages"}, {}, N())
    assert sorted(j.url for j in jobs) == ["https://www.daad.de/2", "https://www.jobs.ch/9", "https://www.jobs.ch/stelle/7", "https://zu.example/3"]


def test_browser_leaves_out_pictures_and_fonts(tmp_path):
    """Ohne Bilder und Schriften ruft eine Seite statt Dutzenden nur wenige Dateien ab. Auch verkleinert liest das Skript sie ganz."""
    pytest.importorskip("playwright")
    import http.server, threading
    from hss_job_finder import browser
    asked = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            body = b"<html><style>@font-face{font-family:x;src:url(/x.woff2)} body{font-family:x}</style><body>Text<img src=/bild.png?v=1><script>document.body.append(' nachgeladen')</script></body></html>"
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_port}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.1, headless=True, minimized=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    try:
        assert "nachgeladen" in net.text(f"http://{host}/seite")
        assert "/seite" in asked and not [p for p in asked if "bild" in p or "woff" in p]
    finally:
        net.close(); server.shutdown()


def test_career_pages_that_github_missed_are_read_locally(tmp_path):
    """career_pages.yaml, 27.12.2026: Der CJD lehnt GitHub zeitweise ab (HTTP 403), das Skript auf dem eigenen Rechner liest ihn dann mit."""
    import argparse
    from hss_job_finder import browser
    path = tmp_path / "career_pages.yaml"
    path.write_text("kurstraeger:\n  country: Deutschland\n  pages:\n    - {name: CJD, url: 'https://www.cjd.de/de/jobs'}\n"
                    "    - {name: VHS X, url: 'https://vhs-x.de/jobs'}\n", encoding="utf-8")
    cfg = {"sources": {"career_pages": {"enabled": True, "file": str(path)}, "pages": {"list": []}}}
    a = argparse.Namespace(max_ads=40, list_pages=1)
    chosen = browser.browser_config(cfg, {"pages"}, ("cjd.de",), a)["sources"]["career_pages"]
    assert (chosen["enabled"], chosen["names"]) == (True, ["CJD"])
    assert "career_pages" in browser.run_sources({"pages"}) and "career_pages" not in browser.run_sources({"goethe"})
    assert browser.site_hosts({"pages"}, browser.career_entries(cfg, ("cjd.de",))) == {"CJD": {"cjd.de"}}
    # Nichts verpasst oder andere Auswahl im Menü: Die Karriereseiten bleiben aus, GitHub liest sie
    for only, hosts in (({"pages"}, ("goethe.de",)), ({"goethe"}, ("cjd.de",))):
        assert browser.browser_config(cfg, only, hosts, a)["sources"]["career_pages"]["enabled"] is False


def test_a_page_that_keeps_navigating_does_not_stop_the_others(tmp_path):
    """jobs.babbel.com (28.12.2026) lädt sich nach dem Öffnen selbst noch einmal, der Abruf brach ab, und danach scheiterten alle
    weiteren Seiten in Chrome."""
    pytest.importorskip("playwright")
    import http.server, threading
    import requests as rq
    from hss_job_finder import browser
    pages = {"/einmal": b"<html><body>erst<script>if (!location.search) location.replace('/einmal?size=3'); else document.body.append(' Lektorat')</script></body></html>",
             "/immer": b"<html><body>immer<script>setInterval(() => location.replace('/immer?n=' + Math.random()), 5)</script></body></html>",
             "/jobs": b"<html><body>Stellen</body></html>"}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = pages.get(self.path.split("?")[0])
            self.send_response(200 if body else 404); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body or b"")
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_port}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.05, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    try:
        for _ in range(3):
            assert "Lektorat" in net.text(f"http://{host}/einmal")
            try:
                net.text(f"http://{host}/immer")
            except rq.RequestException:
                pass  # diese Seite ist nicht lesbar, die nächste muss es wieder sein
            assert "Stellen" in net.text(f"http://{host}/jobs")
    finally:
        net.close(); server.shutdown()
