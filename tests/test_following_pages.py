"""Listen über mehrere Seiten: Am 28.12.2026 endeten rund 20 Quellen nach der ersten (Universität Wien, Maastricht, Börsenverein ...)."""
from helpers import *  # noqa: F401,F403


class ListNet:
    """Eine Liste mit Seitenzahlen darunter. address(n) ist die Adresse der Seite n."""

    def __init__(self, address, sizes, link=lambda n, href: f'<a href="{href}">{n}</a>'):
        self.address, self.sizes, self.link, self.asked = address, sizes, link, []

    def allowed(self, url):
        return True

    def text(self, url, **kw):
        self.asked.append(url)
        numbers = range(1, len(self.sizes) + 1)
        n = next((n for n in numbers if self.address(n) == url), None)
        if n is None:
            raise requests.HTTPError(f"HTTP 404 bei {url}")
        first = sum(self.sizes[:n - 1])
        ads = "".join(f'<li><a href="/job/{i}/">Lehrkraft DaF Nummer {i} (m/w/d)</a></li>' for i in range(first, first + self.sizes[n - 1]))
        return f"<html><body><main><ul>{ads}</ul>{''.join(self.link(k, self.address(k)) for k in numbers)}</main></body></html>"


VIENNA = "https://jobs.univie.ac.at/go/All-Vacancies/8879701/"


@pytest.mark.parametrize("url, address", [
    (VIENNA, lambda n: VIENNA + (f"{25 * (n - 1)}/?q=&sortColumn=referencedate" if n > 1 else "")),                 # Zahl im Pfad
    ("https://www.srl.de/service/jobs.html", lambda n: "https://www.srl.de/service/jobs.html" + (f"?start={15 * (n - 1)}" if n > 1 else "")),
    ("https://www.kirchentalente.de/stellenmarkt", lambda n: "https://www.kirchentalente.de/stellenmarkt" + (f"/seite-{n}" if n > 1 else "")),
])
@pytest.mark.parametrize("pattern", ["/job/", ""])
def test_the_pages_of_a_list_are_followed(url, address, pattern):
    net = ListNet(address, [5, 5, 3])
    jobs = pages.watch(net, {"name": "x", "url": url, "link_contains": pattern}, {})
    assert len(jobs) == 13 and net.asked == [address(1), address(2), address(3)]


@pytest.mark.parametrize("link", [
    lambda n, href: f'<a href="{href}">Pagina {n}</a>',                    # Rotterdam
    lambda n, href: f'<a href="{href}" aria-label="Seite {n}"></a>',
    lambda n, href: f'<link rel="next" href="{href}">' if n == 2 else "",  # jobs.ch
])
def test_page_numbers_come_in_several_forms(link):
    url = "https://x.example/jobs/"
    net = ListNet(lambda n: url + (f"?page={n}" if n > 1 else ""), [5, 5], link)
    assert len(pages.watch(net, {"name": "x", "url": url, "link_contains": "/job/"}, {})) == 10


def test_following_ends():
    url = "https://x.example/jobs/"
    many = ListNet(lambda n: url + (f"?page={n}" if n > 1 else ""), [5] * 30)
    assert len(pages.watch(many, {"name": "x", "url": url, "link_contains": "/job/"}, {})) == 5 * pages.MAX_PAGES
    # Mit more_pages bestimmt der Eintrag, wie weit es geht. 1 heißt: nur diese Seite.
    once = ListNet(many.address, [5] * 30)
    assert len(pages.watch(once, {"name": "x", "url": url, "link_contains": "/job/", "more_pages": 1}, {})) == 5 and once.asked == [url]


def test_a_list_longer_than_the_limit_is_noticed(caplog):
    """31.12.2026: Von der Universität Tübingen kamen nur die 40 neuesten Stellen an, vom Bistum Münster 50 von 364."""
    url = "https://x.example/jobs/"
    entry = {"name": "Uni Tübingen", "url": url, "link_contains": "/job/"}
    with caplog.at_level("INFO"):
        pages.watch(ListNet(lambda n: url + (f"?page={n}" if n > 1 else ""), [5] * 30), entry, {})
    assert "Uni Tübingen: Die Liste geht nach 15 Seiten weiter" in caplog.text
    caplog.clear()
    with caplog.at_level("INFO"):  # max_pages im Eintrag: weiter lesen, die Adressen nennt die Liste selbst
        assert len(pages.watch(ListNet(lambda n: url + (f"?page={n}" if n > 1 else ""), [5] * 30), {**entry, "max_pages": 40}, {})) == 150
        pages.watch(ListNet(lambda n: url + (f"?page={n}" if n > 1 else ""), [5] * 15), entry, {})  # genau am Ende
    assert "geht nach" not in caplog.text


@pytest.mark.parametrize("href", ["https://x.example/kalender?tag=2", "https://anderswo.example/jobs/?page=2", "javascript:void(0)", "#2"])
def test_other_numbers_are_no_pages(href):
    url = "https://x.example/jobs/"
    net = ListNet(lambda n: url if n == 1 else f"unbekannt{n}", [5, 5], lambda n, _: f'<a href="{href}">{n}</a>')
    assert len(pages.watch(net, {"name": "x", "url": url}, {})) == 5 and net.asked == [url]


def test_a_missing_second_page_does_not_lose_the_first():
    url = "https://x.example/jobs/"
    net = ListNet(lambda n: url if n == 1 else f"unbekannt{n}", [5, 5], lambda n, _: f'<a href="{url}?page={n}">{n}</a>')
    assert len(pages.watch(net, {"name": "x", "url": url}, {})) == 5 and net.asked == [url, url + "?page=2"]


def test_a_page_with_two_lists_is_followed_in_both():
    """HU Berlin: Stellen der Wissenschaft und der Unternehmen haben je eigene Seitenzahlen."""
    url = "https://hu-berlin.stellenticket.de/de/offers/"
    html = {url: '<a href="/offers/1/">Lehrkraft A (m/w/d)</a><a href="?firmen=2">2</a><a href="/offers/2/">Lehrkraft B (m/w/d)</a><a href="?wiss=2">2</a><a href="?wiss=2">2</a>',
            url + "?firmen=2": '<a href="/offers/3/">Lehrkraft C (m/w/d)</a>', url + "?wiss=2": '<a href="/offers/4/">Lehrkraft D (m/w/d)</a>'}
    asked = []

    class Net:
        allowed = staticmethod(lambda u: True)
        text = staticmethod(lambda u, **kw: asked.append(u) or html[u])
    assert len(pages.watch(Net(), {"name": "HU", "url": url, "link_contains": "/offers/"}, {})) == 4 and len(asked) == 3


def test_robots_txt_counts_for_pages_the_tool_finds_itself(monkeypatch):
    """Die Seiten der Listen sind geprüft, ihre Folgeseiten findet das Tool selbst. Für sie fragt es vorher die robots.txt."""
    from hss_job_finder.net import Net
    asked = []

    def get(self, url, **kw):
        asked.append(url)
        r = requests.Response(); r.status_code, r.url, r.encoding = 200, url, "utf-8"
        r._content = {"https://a.example/robots.txt": b"User-agent: *\nDisallow: /jobs?page="}.get(
            url, b'<html><body><a href="/job/1">Lehrkraft DaF (m/w/d)</a><a href="/jobs?page=2">2</a><p>Offene Stellen</p></body></html>')
        if url == "https://b.example/robots.txt":
            r.status_code = 404
            raise requests.HTTPError("HTTP 404", response=r)
        return r
    monkeypatch.setattr(Net, "get", get)
    net = Net()
    for host, following in (("a", False), ("b", True)):
        asked.clear()
        pages.watch(net, {"name": "x", "url": f"https://{host}.example/jobs", "link_contains": "/job/"}, {})
        pages.watch(net, {"name": "x", "url": f"https://{host}.example/jobs", "link_contains": "/job/"}, {})
        assert (f"https://{host}.example/jobs?page=2" in asked) is following and asked.count(f"https://{host}.example/robots.txt") == 1


@pytest.mark.parametrize("url, second", [
    ("https://tertia.onlyfy.jobs/de", "https://tertia.onlyfy.jobs/de?page=2"),
    ("https://www.jobware.de/jobsuche?jw_jobname=Germanistik", "https://www.jobware.de/jobsuche?jw_jobname=Germanistik&page=2")])
def test_portals_that_only_have_buttons_for_their_pages(url, second):
    net = ListNet(lambda n: url if n == 1 else second.replace("page=2", f"page={n}"), [5, 5, 2], lambda n, href: f"<button>{n}</button>")
    assert len(pages.watch(net, {"name": "x", "url": url, "link_contains": "/job/"}, {})) == 12


def test_lists_in_the_page_data_have_further_pages():
    url = "https://www.werkenbijhogescholen.nl/vacatures?search=taal"
    asked = []

    class Net:
        allowed = staticmethod(lambda u: True)

        def text(self, u, **kw):
            asked.append(u)
            n = int(u.split("page=")[1]) if "page=" in u else 1
            ads = "" if n > 2 else "".join(f'"href":"/vacatures/{n}{i}","aria-label":"Docent taal {n}{i}, Hogeschool Leiden"' for i in range(3))
            data = ads.replace('"', '\\"')  # Next.js legt die Daten als Zeichenkette in ein Skript
            return f'<html><script>self.__next_f.push([1,"{data}"])</script></html>'
    entry = {"name": "Hogescholen", "url": url, "card_data": "/vacatures/", "employer": ""}
    assert len(pages.watch(Net(), entry, {})) == 6 and asked == [url, url + "&page=2", url + "&page=3"]
