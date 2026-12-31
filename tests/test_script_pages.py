"""Listen, die ihre Stellen erst im Browser laden (Universitäten Frankfurt, Mainz, Hamburg, Graz ..., 28.12.2026)."""
from datetime import date
from pathlib import Path

import yaml

from helpers import *  # noqa: F401,F403

from hss_job_finder import browser
from hss_job_finder.net import Net
from hss_job_finder.sources import career_pages

ROOT = Path(__file__).resolve().parents[1]
# Uni Graz: Jede Tabellenzeile ist ein Link um ihre Zellen herum. So steht es im HTML nicht, die Zellen fallen aus dem Link.
GRAZ = """<html><body><table><thead><tr><th>Stellenbezeichnung</th><th>Einheit</th></tr></thead><tbody>
<a class="job-posting-link" href="/de/jobs/c1cf7a32"><td> Universitätsassistent:in ohne Doktorat (m/w/d) <span class="subtitle mobile"> Institut für Sprachwissenschaft </span></td>
<td>Institut für Sprachwissenschaft</td><td>Wissenschaftliches Personal</td><td> 30 <span>Std./Woche</span></td><td> 12.01.2027 </td></a>
<a class="job-posting-link" href="/de/jobs/05a57b91"><td> (Senior) Scientist (m/w/d) <span class="subtitle mobile"> Institut für Chemie </span></td>
<td>Institut für Chemie</td><td>Entwicklungsstelle</td><td> 20 <span>Std./Woche</span></td><td> 28.12.2026 </td></a></tbody></table></body></html>"""


def test_links_around_table_cells_keep_their_title_and_row():
    jobs = pages.jobs_from_links(GRAZ, "https://jobs.uni-graz.at/de/jobs", "Universität Graz", "/de/jobs/")
    assert [(j.title, j.url) for j in jobs] == [
        ("Universitätsassistent:in ohne Doktorat (m/w/d)", "https://jobs.uni-graz.at/de/jobs/c1cf7a32"),
        ("(Senior) Scientist (m/w/d)", "https://jobs.uni-graz.at/de/jobs/05a57b91")]
    assert "Institut für Sprachwissenschaft" in jobs[0].context and "Chemie" not in jobs[0].context


class FakeChrome(Net):
    def __init__(self, hosts, **kwargs):
        super().__init__(kwargs.pop("pause", 1.0), blocked_earlier=kwargs.pop("blocked_earlier", ()))
        self.hosts, self.options = hosts, kwargs

    def uses_browser(self, url):
        return browser.on_hosts(url, self.hosts)


def _config(tmp_path):
    listed = tmp_path / "career_pages.yaml"
    listed.write_text("hochschulen:\n  pages:\n"
                      "    - {name: Uni Mainz, url: 'https://stellenboerse.uni-mainz.de/jgu/jobs', places: [Mainz], javascript: true}\n"
                      "    - {name: Uni Kassel, url: 'https://www.uni-kassel.de/stellen', places: [Kassel]}\n", encoding="utf-8")
    return {"sources": {"career_pages": {"enabled": True, "file": listed}, "pages": {"enabled": True, "list": [
        {"name": "Uni Bern", "url": "https://ohws.prospective.ch/public/v2/careercenter/1/", "javascript": ["jobs.unibe.ch"]},
        {"name": "Leiden", "url": "https://careers.universiteitleiden.nl/go/1/", "browser_only": True}, {"name": "HU", "url": "https://hu.de/"}]}}}


def test_a_run_uses_chrome_only_for_pages_that_need_it(tmp_path, monkeypatch):
    monkeypatch.setattr(browser, "BrowserNet", FakeChrome)
    net = cli.open_net(_config(tmp_path), {"gesperrt.example"})
    assert set(net.hosts) == {"stellenboerse.uni-mainz.de", "ohws.prospective.ch", "jobs.unibe.ch"}
    assert net.options["headless"] and net.options["own_chrome"] and net.options["identify"] and "gesperrt.example" in net.blocked
    assert type(cli.open_net({"sources": {}}, set())) is Net  # ohne solche Seiten kein Chrome


def test_a_run_without_chrome_reads_everything_else(tmp_path, monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("kein installiertes Chrome oder Chromium gefunden")
    monkeypatch.setattr(browser, "BrowserNet", broken)
    cfg = _config(tmp_path)
    net = cli.open_net(cfg, set())
    assert type(net) is Net
    # Die Liste ohne Skript wäre leer. Das zählt als Ausfall, nicht als Seite ohne Stellen, und die letzten Stellen gelten weiter.
    seen = []
    monkeypatch.setattr(net, "text", lambda url, **kw: seen.append(url) or "<html></html>")
    old = {"source": "Uni Mainz", "title": "Lehrkraft für DaF (m/w/d)", "url": "https://stellenboerse.uni-mainz.de/jgu/job/1"}
    state = {"last_results": {"Uni Mainz": {"date": date.today().isoformat(), "jobs": [old]}}}
    jobs, _ = career_pages.search(net, cfg["sources"]["career_pages"], state, ["daf"])
    assert seen == ["https://www.uni-kassel.de/stellen"] and [j.title for j in jobs] == ["Lehrkraft für DaF (m/w/d)"]
    assert "Chrome" in state["sources"]["Uni Mainz"]["error"] and not state["sources"]["Uni Kassel"].get("error")


@pytest.fixture
def chrome():
    """Ein echter Browser und ein kleiner Server. chrome(html) liefert die Adresse einer Seite, chrome.agents die User-Agents."""
    pytest.importorskip("playwright")
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            serve.agents.append(self.headers["User-Agent"])
            body = serve.html.encode()
            self.send_response(404 if self.path == "/robots.txt" else 200)
            self.send_header("Content-Type", "application/rss+xml" if serve.html.startswith("<?xml") else "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_port}"
    try:
        net = browser.BrowserNet(hosts=(host,), browser_pause=0.0, headless=True, identify=True)
    except RuntimeError as e:
        server.shutdown()
        pytest.skip(str(e))

    def serve(html):
        serve.html = html
        return f"http://{host}/jobs"
    serve.net, serve.agents = net, []
    yield serve
    net.close(); server.shutdown()


def test_chrome_says_who_is_asking(chrome):
    """Auf GitHub nennt auch Chrome den Namen des Tools, wie der einfache Abruf."""
    assert "Stellen" in chrome.net.text(chrome("<html><body>Stellen</body></html>"))
    assert chrome.agents and all("hss_job_finder" in a and "Chrome" in a for a in chrome.agents)


# Drei Seiten zu fünf Stellen, die ein Skript nachlädt. Die Adresse bleibt beim Blättern gleich.
SCRIPT_LIST = """<html><body><ul id="list"></ul><nav>%s</nav><script>
let page = 0;
function show() {
  document.getElementById("list").innerHTML = [0, 1, 2, 3, 4].map(i => `<li><a href="/job/${page * 5 + i}">Lehrkraft DaF Nummer ${page * 5 + i} (m/w/d)</a></li>`).join("");
  const next = document.getElementById("next");
  if (page === 2) { next.disabled = true; next.setAttribute("aria-disabled", "true"); }
}
function turn() { if (page < 2) { page += 1; setTimeout(show, 150); } }
show();
</script></body></html>"""


@pytest.mark.parametrize("pager", [
    '<ul class="pagination"><li><a id="next" href="javascript:void(0)" onclick="turn()" title="Nächste Seite"><span class="sr-only">Nächste Seite</span>›</a></li></ul>',  # Düsseldorf
    '<button aria-label="vorherige Seite" disabled>‹</button><button id="next" aria-label="nächste Seite" onclick="turn()"><svg width="9" height="9"></svg></button>',     # Bern
    '<div class="pagination__actions"><button disabled><i>&nbsp;</i></button><button id="next" onclick="turn()"><i>&nbsp;</i></button></div>',                         # Salzburg
    '<nav><button aria-label="Page 1">1</button><button aria-label="Go to page 2">2</button><button id="next" aria-label="Go to next page" onclick="turn()">Next</button></nav>',  # Leiden
    '<nav><button id="next" aria-label="Ga naar volgende pagina" onclick="turn()">Volgende</button></nav>',                                                          # Leiden, niederländisch
    """<ul class="pagination"><li class="page-item active"><a><span class="sr-only">1</span>1</a></li><li class="page-item"><a onclick="go(1)">2</a></li>
       <li class="page-item"><a onclick="go(2)">3</a></li></ul><i id="next"></i><script>function go(n) { page = n; setTimeout(show, 150);
       document.querySelectorAll(".page-item").forEach((li, i) => li.classList.toggle("active", i === n)); }</script>""",                                               # Bielefeld
])
def test_lists_without_addresses_for_their_pages_are_turned(chrome, pager):
    entry = {"name": "Uni", "url": chrome(SCRIPT_LIST % pager), "link_contains": "/job/", "javascript": True}
    assert len(pages.watch(chrome.net, entry, {})) == 15
    assert len(pages.watch(chrome.net, {**entry, "more_pages": 2}, {})) == 10


def test_a_script_list_of_one_page_is_not_turned(chrome):
    entry = {"name": "Uni", "url": chrome(SCRIPT_LIST % '<button id="next" onclick="turn()">Jetzt bewerben</button>'), "link_contains": "/job/", "javascript": True}
    assert len(pages.watch(chrome.net, entry, {})) == 5


def test_a_label_without_content_is_no_title():
    """Uni Bayreuth: Jeder Link heißt "Gehe zu:", der Titel steht als Überschrift darin."""
    html = '<a title="Gehe zu: " href="/stelle-kennwort-didaktik-1"><h3>W3-Professur für Didaktik der deutschen Sprache</h3><span>Fakultät</span></a>'
    assert [j.title for j in pages.jobs_from_links(html, "https://uni.de/", "Uni", "/stelle-kennwort-")] == ["W3-Professur für Didaktik der deutschen Sprache"]


def test_reference_numbers_before_the_title_fall_away():
    html = '<a href="/job/1"><h3>T546-2026 — Projektmitarbeiter:in (w/m/d) Digital Humanities</h3></a><a href="/job/2">G427-2026 - Lehrkraft für DaF</a>'
    assert [j.title for j in pages.jobs_from_links(html, "https://uni.de/", "Uni", "/job/")] == ["Projektmitarbeiter:in (w/m/d) Digital Humanities", "Lehrkraft für DaF"]


def test_the_daily_run_brings_what_these_pages_need():
    workflow = (ROOT / ".github/workflows/hss_job_finder.yml").read_text(encoding="utf-8")
    assert ".[abroad,browser]" in workflow and "HSS_JOB_FINDER_CHROME_ARGS: --no-sandbox" in workflow


FACULTY = "Kennziffer (502/2) Fakultät für Geisteswissenschaften EGR. 6 TV-L 01.01.2027"


@pytest.mark.parametrize("title, context, fits", [
    ("Koordination der Forschungsgruppe „Praktiken der Personenreferenz“", FACULTY, True),
    ("Referent:in für Studium und Lehre (m/w/d)", "FB 05 Philosophie und Philologie / Romanisches Seminar EG 13 TV-L", True),
    ("Projektmitarbeiter*in (m/w/d)", "Philologisch-Kulturwissenschaftliche Fakultät", True),
    ("Koordination der Forschungsgruppe „Datenstrukturen“", "Fakultät für Mathematik, Informatik und Naturwissenschaften", False),
    ("Teamassistenz für den Arbeitsbereich Mittelalterliche Geschichte", FACULTY, False),
    ("IT-Systemadministrator:in (m/w/d)", FACULTY, False),
    ("Mitarbeiter (m/w/d) im Hausdienst", FACULTY, False),
    ("Technische Assistenz", FACULTY, False)])
def test_jobs_at_a_humanities_faculty_count_as_humanities(title, context, fits):
    """Hochschulen nennen das Fach oft nur in der Spalte daneben."""
    job = Job(source="Universität Hamburg", title=title, url="u", context=context)
    assert F.score(job, [], ["humanities"]) is fits


def test_predoc_and_student_assistants_in_vienna():
    from hss_job_finder.highlights import STUDENT_JOB
    from hss_job_finder.rules import doctoral
    assert doctoral(Job(source="x", title="Two University Assistants Predoc at the Department of Communication", url="u"))
    assert doctoral(Job(source="x", title="Scientific project assistant (predoctoral) in Theoretical Linguistics", url="u"))
    assert STUDENT_JOB.search("Studienassistent*in am Institut für Publizistik") and not STUDENT_JOB.search("Studienassistenz-Koordination")


def test_links_that_open_a_window_lead_to_the_ad():
    """hr4you (Uni Bielefeld, TH Köln): Die Adresse der Anzeige steht nur im Skript des Links."""
    html = """<table><tr><td><a onclick="window.open('https://jobs.uni-bielefeld.de/job/view/5289?page_lang=de', 'Lehrkraft (m/w/d) für DaF' ,'width=800')"
        href="#">Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache</a></td><td>Wissenschaftliches Personal</td><td>Bielefeld</td></tr></table>"""
    for found in (pages.jobs_from_links(html, "https://jobs.uni-bielefeld.de/job/listing/external", "Uni", "/job/view/"),
                  pages.jobs_from_page(html, "https://jobs.uni-bielefeld.de/job/listing/external", "Uni")):
        assert [(j.title, j.url.split("?")[0]) for j in found] == [
            ("Lehrkraft (m/w/d) für besondere Aufgaben für Deutsch als Fremd- und Zweitsprache", "https://jobs.uni-bielefeld.de/job/view/5289")]


def test_softgarden_lists_name_the_place():
    """Die Liste /de/vacancies besteht aus Blöcken ohne Tabelle, der Ort steht neben dem Link."""
    row = ('<div class="matchElement"><div class="matchValue date">22.12.26</div><div class="matchValue title"><a href="../job/{0}/x">{1}</a></div>'
           '<div class="matchValue audience">Berufserfahrene</div><div class="matchValue ProjectGeoLocationCity"><div class="location-container">'
           '<span class="location-view-item">{2}</span></div></div></div>')
    html = "<html><body><div>" + row.format(1, "Dozent:in (m/w/d) DAF", "Günzburg") + row.format(2, "Lehrkraft (m/w/d) Deutsch", "Augsburg") + "</div></body></html>"
    found = pages.jobs_from_links(html, "https://lehmbau.softgarden.io/de/vacancies", "Lehmbaugruppe", "/job/")
    assert [(j.title, j.place) for j in found] == [("Dozent:in (m/w/d) DAF", "Günzburg"), ("Lehrkraft (m/w/d) Deutsch", "Augsburg")]


def test_a_feed_in_chrome_stays_a_feed(chrome):
    """Chrome zeigt einen Feed als Baum an. Gelesen wird, was der Server geschickt hat (THE unijobs)."""
    feed = '<?xml version="1.0"?><rss version="2.0"><channel><title>Jobs</title><item><title>Lecturer in German</title><link>https://x.example/1</link></item></channel></rss>'
    assert pages.is_feed(chrome.net.text(chrome(feed)))


def test_lists_that_github_can_read_do_not_wait_for_the_local_script():
    """Geprüft am 31.12.2026: Im Chrome von GitHub erscheinen die Listen von Hueber, dem Apotheker Verlag, Leiden und der KNAW. Klett
    Sprachen und die HU Berlin stehen im HTML. Sperrt eine Seite GitHub wieder, übernimmt das Skript auf dem eigenen Rechner."""
    cfg = yaml.safe_load(open("config.yaml", encoding="utf-8"))
    by_name = {e["name"]: e for e in cfg["sources"]["pages"]["list"]}
    in_chrome = ["Hueber-Jobbörse für Lehrende (DaF/DaZ)", "Mediengruppe Deutscher Apotheker Verlag (Stuttgart)",
                 "Universität Leiden, englische Stellen", "Universität Leiden, niederländische Stellen",
                 "KNAW (Niederländische Akademie der Wissenschaften), Stellen"]
    assert all(by_name[n].get("javascript") and not by_name[n].get("browser_only") for n in in_chrome)
    hosts = cli.script_hosts(cfg)
    assert {"hueber.de", "dav-medien.softgarden.io", "careers.universiteitleiden.nl", "vacatures.knaw.nl"} <= set(hosts)
    for name in ("Klett Sprachen (Stuttgart), Stellen", "HU Berlin, Stellenausschreibungen"):
        assert not by_name[name].get("browser_only") and not by_name[name].get("javascript")
    only, wanted = browser.take_over({"pages"}, ("goethe.de",), {"hueber.de"})
    assert "pages" in only and browser.on_hosts("https://www.hueber.de/jobs/x", wanted)
