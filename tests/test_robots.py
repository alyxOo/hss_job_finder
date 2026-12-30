"""robots.txt: Die längste passende Regel zählt, * steht für beliebige Zeichen (RFC 9309)."""
from helpers import *  # noqa: F401,F403

from hss_job_finder import browser
from hss_job_finder.net import Net
from hss_job_finder.robots import NOTHING_ALLOWED, Robots

HR4YOU = "User-agent: *\nDisallow: /\nAllow: /job/listing/external\nAllow: /job/view\n"  # Uni Bielefeld, TH Köln


@pytest.mark.parametrize("text, path, allowed", [
    (HR4YOU, "/job/view/4040/lehrkraft", True), (HR4YOU, "/job/listing/external", True), (HR4YOU, "/", False), (HR4YOU, "/job", False),
    ("User-agent: *\nDisallow: /*?page=\nDisallow: /*.pdf$", "/jobs?page=2", False),
    ("User-agent: *\nDisallow: /*?page=\nDisallow: /*.pdf$", "/jobs", True),
    ("User-agent: *\nDisallow: /*?page=\nDisallow: /*.pdf$", "/a/stelle.pdf", False),
    ("User-agent: *\nDisallow: /*?page=\nDisallow: /*.pdf$", "/a/stelle.pdf?x=1", True),
    ("User-agent: *\nDisallow:\n", "/jobs", True), ("", "/jobs", True), ("<html>keine robots.txt</html>", "/jobs", True),
    ("User-agent: Googlebot\nUser-agent: bingbot\nAllow: /\n\nUser-agent: *\nDisallow: /  # alle übrigen", "/jobs", False),  # ÖIF, Uni Kiel
    ("User-agent: BadBot\nDisallow: /\n", "/jobs", True), ("User-agent: job\nDisallow: /\n", "/jobs", True),
    ("user-agent: HSS_Job_Finder\r\ndisallow: /jobs\r\n\r\nuser-agent: *\r\ndisallow: /x\r\n", "/jobs", False),
    ("User-agent: *\nDisallow: /a\n\nUser-agent: Andere\nDisallow: /\n\nUser-agent: *\nDisallow: /b", "/b", False),
    ("User-agent: *\nDisallow: /stellen%C3%BCbersicht", "/stellenübersicht/1", False),
    ("User-agent: *\nDisallow: /jobs\nAllow: /jobs", "/jobs", True)])
def test_the_longest_rule_counts(text, path, allowed):
    assert Robots(text).allows("https://uni.example" + path) is allowed


@pytest.mark.parametrize("answer, allowed", [(404, True), (403, True), (503, False), (None, False)])
def test_a_file_that_does_not_arrive(monkeypatch, answer, allowed):
    """Gibt es keine robots.txt, gibt es keine Vorgabe. Antwortet der Server gerade nicht (Uni Konstanz), ist sie nur unbekannt."""
    def get(self, url, **kw):
        if answer is None:
            raise requests.ReadTimeout("antwortet nicht")
        r = requests.Response(); r.status_code = answer
        raise requests.HTTPError(f"HTTP {answer}", response=r)
    monkeypatch.setattr(Net, "get", get)
    net = Net()
    assert net.allowed("https://uni.example/jobs?page=2") is allowed

    chrome = object.__new__(browser.BrowserNet)
    chrome.hosts, chrome.robots_exceptions, chrome._robots = ("uni.example",), (), {}

    def fetch(url):
        if answer is None:
            raise requests.ConnectionError("antwortet nicht")
        return browser.Page(url, answer, {}, b"")
    chrome._fetch = fetch
    assert chrome.allowed("https://www.uni.example/jobs") is allowed


def test_the_local_script_keeps_to_the_same_rules():
    chrome = object.__new__(browser.BrowserNet)
    chrome.hosts, chrome.robots_exceptions, chrome._robots = ("uni.example", "ausnahme.example"), ("ausnahme.example",), {}
    chrome._fetch = lambda url: browser.Page(url, 200, {}, HR4YOU.encode())
    assert chrome.allowed("https://uni.example/job/view/1") and not chrome.allowed("https://uni.example/intern")
    assert chrome.allowed("https://ausnahme.example/intern")  # ignore_robots in der config.yaml


def test_a_silent_server_is_not_said_to_forbid_reading(monkeypatch):
    """jobs.polizei.nrw hat keine robots.txt und antwortete am 30.12.2026 kurz nicht. Gemeldet wurde ein Verbot."""
    chrome = browser.BrowserNet.__new__(browser.BrowserNet)
    chrome.hosts, chrome.robots_exceptions, chrome._robots, chrome.blocked = ("jobs.example",), (), {}, set()
    monkeypatch.setattr(chrome, "_robots_text", lambda address: NOTHING_ALLOWED)
    with pytest.raises(requests.ConnectionError, match="antwortet nicht"):
        chrome._get("https://jobs.example/liste")
    chrome._robots = {}
    monkeypatch.setattr(chrome, "_robots_text", lambda address: "User-agent: *\nDisallow: /liste")
    with pytest.raises(requests.HTTPError, match="schließt"):
        chrome._get("https://jobs.example/liste")
