"""Stand jeder Quelle: seit wann sie nicht antwortet oder leer ist, und verständliche Meldungen (27.12.2026)."""
from datetime import date

import pytest
import requests

from hss_job_finder import browser, cli, report, state as state_store
from hss_job_finder.model import Job
from hss_job_finder.net import Blocked, reason


def response(status):
    r = requests.Response()
    r.status_code = status
    return r


@pytest.mark.parametrize("error, text", [
    (requests.ConnectTimeout("HTTPSConnectionPool(host='x.de', port=443): Max retries exceeded"), "antwortet nicht"),
    (requests.ReadTimeout("Read timed out"), "antwortet nicht"),
    (requests.exceptions.SSLError("certificate verify failed"), "Das Zertifikat der Seite ist ungültig"),
    (requests.ConnectionError("Failed to resolve 'x.de' ([Errno -2] Name or service not known)"), "Die Adresse gibt es nicht mehr"),
    (requests.ConnectionError("Connection aborted"), "keine Verbindung"),
    (requests.HTTPError("404 Client Error: Not Found for url: https://x.de/jobs", response=response(404)), "Die Seite gibt es nicht mehr (HTTP 404)"),
    (requests.HTTPError("HTTP 503", response=response(503)), "Fehler auf dem Server (HTTP 503)"),
    (requests.HTTPError("400 Client Error", response=response(400)), "lehnt die Abfrage ab (HTTP 400)"),
    (Blocked("x.de sperrt Abrufe (HTTP 403), später erneut versuchen"), "x.de sperrt Abrufe (HTTP 403), später erneut versuchen"),
    (ValueError("Expecting value: line 1 column 1 (char 0)"), "Die Antwort ist nicht lesbar"),
])
def test_errors_are_readable(error, text):
    assert reason(error) == text


def test_state_remembers_since_when_a_source_fails_or_is_empty():
    state = {}
    state_store.note_source(state, "Tes", 12, "", date(2026, 12, 20))
    state_store.note_source(state, "Tes", 0, "antwortet nicht", date(2026, 12, 25))
    state_store.note_source(state, "Tes", 0, "antwortet nicht", date(2026, 12, 27))
    assert state["sources"]["Tes"] == {"tried": "2026-12-27", "read": "2026-12-20", "jobs": 12, "since": "2026-12-25",
                                       "error": "antwortet nicht"}
    state_store.note_source(state, "Tes", 0, "", date(2026, 12, 28))
    assert state["sources"]["Tes"] == {"tried": "2026-12-28", "read": "2026-12-28", "jobs": 0, "empty": "2026-12-28"}
    state_store.note_source(state, "Tes", 3, "", date(2026, 12, 30))
    assert state["sources"]["Tes"] == {"tried": "2026-12-30", "read": "2026-12-30", "jobs": 3}


def test_overview_names_what_needs_a_look():
    state = {"sources": {
        "Gut": {"read": "2026-12-27", "jobs": 5},
        "Heute": {"read": "2026-12-26", "jobs": 5, "since": "2026-12-27", "error": "antwortet nicht"},
        "Lange weg": {"read": "2026-12-10", "jobs": 5, "since": "2026-12-11", "error": "Die Seite gibt es nicht mehr (HTTP 404)"},
        "Leer": {"read": "2026-12-27", "jobs": 0, "empty": "2026-11-01"},
        "Kurz leer": {"read": "2026-12-27", "jobs": 0, "empty": "2026-12-20"},
        # Diese Quelle fragt seit einer Woche niemand mehr ab. Ihr alter Fehler ist kein Ausfall
        "Umbenannt": {"tried": "2026-12-20", "since": "2026-12-20", "error": "Datei fehlt"},
        "Gestrichen": {"tried": "2026-09-01", "read": "2026-09-01", "jobs": 3}}}
    for name, entry in state["sources"].items():
        entry.setdefault("tried", "2026-12-27")
    lines = state_store.source_overview(state, date(2026, 12, 27))
    assert lines[0] == "Quellen: 5 abgefragt, 2 nicht erreichbar"
    assert lines[1:] == ["seit 11.12.2026 nicht erreichbar: Lange weg, Die Seite gibt es nicht mehr (HTTP 404)", "seit 01.11.2026 leer: Leer"]
    assert "Gestrichen" not in state["sources"] and "Umbenannt" in state["sources"]


def test_a_run_notes_every_source_and_says_since_when_it_fails():
    state = {"sources": {"Aus": {"read": "2026-12-01", "jobs": 2, "since": "2026-12-02", "error": "antwortet nicht"}}}

    def fail():
        raise requests.ConnectTimeout("Max retries exceeded")
    job = Job(source="An", title="DaF-Lehrkraft (m/w/d)", url="https://x.de/1")
    _, errors = cli.collect([("An", lambda: [job]), ("Aus", fail), ("Neu aus", fail)], {}, state)
    assert errors == ["Aus: antwortet nicht, seit 02.12.2026", "Neu aus: antwortet nicht"]
    assert state["sources"]["An"]["jobs"] == 1 and state["sources"]["Aus"]["since"] == "2026-12-02"


def test_career_pages_are_not_stored_twice():
    # Jede Karriereseite merkt sich ihre Stellen selbst, die ganze Gruppe nicht noch einmal
    state = {}
    job = Job(source="VHS X", title="DaF-Lehrkraft (m/w/d)", url="https://x.de/1")
    raw, _ = cli.collect([(cli.CAREER_PAGES, lambda: ([job], []))], {}, state)
    assert raw == [job] and cli.CAREER_PAGES not in state.get("last_results", {})


def test_the_local_script_keeps_the_state_of_its_sources():
    state = {"details": {}, "sources": {"HU Berlin": {"since": "2026-12-20", "error": "sperrt"}}}
    assert browser.load_memory(browser.memory_text(state), False)["sources"] == state["sources"]


def test_page_names_sources_that_fail_on_the_own_computer_too(tmp_path):
    path = tmp_path / "x.html"
    report.write_html([], ["Tes: Fehler auf dem Server (HTTP 503), seit 25.12.2026"], path)
    assert "1 Quelle nicht erreichbar" in path.read_text(encoding="utf-8") and "seit 25.12.2026" in path.read_text(encoding="utf-8")


INTERIM = "https://www.daad-interim.de/de/"


def _redirecting_net(monkeypatch):
    """Alle Adressen des DAAD leiten seit dem Cyberangriff vom 17.12.2026 auf eine Ersatzseite."""
    from hss_job_finder.net import Net
    net = Net(pause=0)
    asked = []

    def answer(url, **kwargs):
        asked.append(url)
        r = response(200)
        r.url = INTERIM if "daad.de" in url else url
        r.headers["Content-Type"] = "text/html; charset=utf-8"
        r._content = "<main><h1>Informationen über einen Cyberangriff</h1><p>Die Systeme bleiben abgeschaltet.</p></main>".encode()
        return r
    monkeypatch.setattr(net.session, "get", answer)
    monkeypatch.setattr(net, "_wait", lambda url: None)
    return net, asked


def test_a_stand_in_page_is_no_empty_list(monkeypatch):
    from hss_job_finder.sources import daad, pages
    net, asked = _redirecting_net(monkeypatch)
    with pytest.raises(Blocked) as error:
        daad.search(net, {})
    assert reason(error.value) == "Die Seite ist abgeschaltet und leitet auf eine Ersatzseite (www.daad-interim.de)"
    # Beobachtete Seiten merken sich die Ersatzseite nicht, sonst gälte jede Änderung dort als neue Ausschreibung
    state = {"page_hashes": {"https://www.daad.de/x/": "alt"}}
    with pytest.raises(Blocked):
        pages.watch(net, {"name": "DAAD Lektorenprogramm", "url": "https://www.daad.de/x/", "mode": "change"}, state)
    assert state == {"page_hashes": {"https://www.daad.de/x/": "alt"}} and len(asked) == 1  # nach der ersten Antwort kein Abruf mehr


def test_an_ad_behind_a_stand_in_page_stays_unread(monkeypatch):
    from hss_job_finder import details
    net, _ = _redirecting_net(monkeypatch)
    s = Job(source="TU Dresden, DaZ/DaF", title="Lehrassistenz-Stipendien", url="https://www2.daad.de/ausland/?detail=56391741")
    with pytest.raises(Blocked):  # Blocked heißt für details: weder gelesen noch gelöscht
        details.fetch_text(net, s)


def test_other_redirects_still_work(monkeypatch):
    net, _ = _redirecting_net(monkeypatch)
    assert "Cyberangriff" in net.text("https://karriere.example/interimsleitung")


def test_the_local_script_recognises_stand_in_pages(monkeypatch):
    net = browser.BrowserNet.__new__(browser.BrowserNet)
    net.hosts, net.limits, net.blocked, net.read, net.partial, net.pages_read = ("daad.de",), {}, set(), {}, set(), 0
    net.robots_exceptions, net._robots = ("daad.de",), {}
    monkeypatch.setattr(net, "_fetch", lambda url, turns=0: browser.Page(INTERIM, 200, {}, b"x" * 100))
    with pytest.raises(Blocked, match="abgeschaltet"):
        net._get("https://www.daad.de/x")
    assert "www.daad.de" in net.blocked


def test_github_asks_the_daad_again():
    """Bis 28.12.2026 galt daad.de als gesperrt für GitHub. Der Grund für HTTP 403 war die Abschaltung nach dem Angriff."""
    import yaml
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    assert "DAAD" in [n for n, _ in cli.source_steps(cfg, set(), {}, None, ["daf"], False)]
    assert not any(e.get("browser_only") for e in cfg["sources"]["pages"]["list"] if "daad.de" in e["url"])
