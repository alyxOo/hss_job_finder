"""Die Seite mit der Tabelle, Währungskurse."""
import re

from helpers import *  # noqa: F401,F403

# Diese Tests prüfen Filter und Anzeige, nicht die Passung: die Gruppe "Passt eher nicht" steht offen
def open_all(page, url):
    """Öffnet die Seite mit aufgeklappter Gruppe "Passt eher nicht". Bewusst nicht mit add_init_script: fasst ein solches
    Skript den Speicher an, bevor das neue Dokument steht, ist er nach dem Neuladen manchmal leer (13 von 40 Versuchen)."""
    page.goto(url)
    page.evaluate("store.set(POOR_KEY, '1'); showPoor = true; render()")


def only_area(page, name):
    """Nur einen Bereich zeigen: erst alle abwählen, dann diesen anhaken."""
    page.click('[data-areas="none"]')
    page.check(f'#f-area input[value="{name}"]')


def test_report(tmp_path):
    s = Job(source="Goethe", title="Lehrkraft <DaF> & mehr", url="https://x?a=1&b=2")
    F.score(s); s.new = True
    report.write_html([s], ["DAAD: HTTP 503"], tmp_path / "b.html")
    report.write_csv([s], tmp_path / "b.csv")
    html = (tmp_path / "b.html").read_text()
    assert '"title": "Lehrkraft <DaF> & mehr"' in html and "DAAD: HTTP 503" in html
    assert "Stand " in html and "@@" not in html and "ˈlɪŋ" not in html
    assert "</script><script>" not in html.split("window.JOBS")[1].split("</script>")[0]
    assert "Lehrkraft <DaF> & mehr" in (tmp_path / "b.csv").read_text()


def test_report_has_one_where_field_with_continents():
    from hss_job_finder import report
    src = report.PAGE
    assert 'id="where"' in src and 'id="f-region"' not in src and '"Ozeanien"' in src and '"Naher Osten"' in src
    assert 'id="f-area"' in src and "rechts im Feld den Umkreis" in src


def test_rates_parse():
    from hss_job_finder import rates
    k = rates.parse(ECB_XML)
    assert k["date"] == "2026-12-11" and k["rates"]["GBP"] == 0.83505 and k["rates"]["EUR"] == 1.0
    assert rates.parse("<html>Fehler</html>") == {}


def test_rates_fallback_auf_state():
    from hss_job_finder import rates
    class Broken:
        def text(self, url):
            raise OSError("offline")
    old = {"rates": {"date": "2026-12-10", "rates": {"EUR": 1.0, "USD": 1.08}, "source": "EZB"}}
    assert rates.fetch(Broken(), old)["date"] == "2026-12-10"
    class Good:
        def text(self, url):
            return ECB_XML
    z = {}
    assert rates.fetch(Good(), z)["date"] == "2026-12-11" and z["rates"]["rates"]["USD"] == 1.082


def test_goethe_menu_not_found_reports_and_uses_stored():
    from hss_job_finder.sources import goethe
    errors = []
    state = {"goethe": {"menu": {"mx": {"name": "Mexiko", "url": "https://www.goethe.de/ins/mx/de/ueb/kar.html"}}}}
    listing = goethe._page_list(None, {}, state, "<html><body>umgebaut</body></html>", False, errors)
    assert "mx" in listing and len(errors) == 1 and "nicht gefunden" in errors[0]


def test_page_names_missing_sources_and_the_last_local_read(tmp_path):
    from hss_job_finder import cli
    from hss_job_finder.sources import goethe
    assert len(goethe.default_menu()) == 83 and "mx" in goethe.default_menu() and "fr" in goethe.EXTRA_PAGES
    listing, file_path = tmp_path / "browser.yaml", tmp_path / "b.html"
    assert cli.last_local_read([str(listing)]) == ""
    listing.write_text("# von hss_job_finder_browser\nsource: Im Browser gelesen\nchecked: '2026-12-23'\njobs: []\n", encoding="utf-8")
    assert cli.last_local_read(["manual_jobs.yaml", str(listing)]) == "23.12.2026"
    report.write_html([], ["jobs.ch, Linguistik: www.jobs.ch sperrt Abrufe (HTTP 403)"], file_path, local_read="23.12.2026")
    html = file_path.read_text(encoding="utf-8")
    assert "1 Quelle nicht erreichbar" in html and "sperrt Abrufe" in html and "zuletzt geschah das am 23.12.2026" in html


def test_city_for_filter():
    assert report.city_of(Job(source="x", title="t", url="u", place="Padova, VEN, Italy", country="Italy")) == "Padova"
    assert report.city_of(Job(source="x", title="t", url="u", place="Herten, Westfalen")) == "Herten"
    assert report.city_of(Job(source="x", title="t", url="u", place="Desde casa", country="Mexico")) == "Ortsunabhängig"
    assert report.city_of(Job(source="x", title="t", url="u", place="Spain", country="Spain")) == ""


def test_page_is_slim():
    page = report.PAGE
    for gone in ("pro Stunde</button>", "Mehr Filter", 'id="map', "Working Holiday<", "Teilbereich der Linguistik", 'id="level"', "leaflet"):
        assert gone not in page, gone
    for kept in ("Bachelor", "Master", "nur für Berufseinsteiger", "Voraussetzungen", 'id="currency"', 'data-sort="pay"'):
        assert kept in page, kept


def test_every_sort_has_a_button():
    keys = re.findall(r'data-sort="(\w+)"', report.PAGE.split("<script")[0])
    assert keys == ["fit", "deadline", "online", "pay", "start", "place", "area", "title"]
    assert all(f"  {k}: (a, b) =>" in report.PAGE for k in keys)


def test_page_needs_no_icon_font_and_has_every_icon():
    """Die Zeichen stehen in der Seite selbst (icons.svg), jedes benutzte ist da."""
    page = report.PAGE
    used = set(re.findall(r'href="#i-([\w-]+)"', page)) | set(re.findall(r'icon\("([\w-]+)"\)', page)) | {"star", "star-fill", "x", "arrow-counter-clockwise"}
    assert "phosphor-icons/web" not in page and 'class="ph' not in page
    assert used and all(f'id="i-{name}"' in page for name in used)


def test_stuttgart_option_and_no_city_filter():
    page = report.PAGE
    assert 'id="city"' not in page and "Nur Ausland" not in page and "Ort A bis Z" not in page
    # Die Währung, die Zahl der Stellen im PDF und der Umkreis im Feld Wo?, dessen Stufen erst beim Eintragen entstehen
    assert page.split("<script")[0].count("<select") == 3
    assert "hss_job_finder-hidden" in page and "aussortiert" in page


def test_page_script_has_no_syntax_errors(tmp_path):
    """Die Bedienung der Seite liegt als eigene Datei vor, Node prüft sie auf Schreibfehler."""
    import shutil, subprocess
    if not shutil.which("node"):
        pytest.skip("node ist nicht installiert")
    script = tmp_path / "page.js"
    script.write_text(report.PAGE.split("<script>")[-1].split("</script>")[0], encoding="utf-8")
    done = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_page_is_one_self_contained_file(tmp_path):
    out = tmp_path / "seite.html"
    report.write_html([Job(source="Test", title="DaF-Lehrkraft", url="https://example.org/a")], [], out)
    html = out.read_text(encoding="utf-8")
    assert "@@" not in html and "<style>" in html and "const jobs = window.JOBS" in html and "DaF-Lehrkraft" in html


def test_page_contract_filters_in_a_browser(tmp_path):
    """Vertragsfilter auf der echten Seite: "Anstellung" statt "Festanstellung", Zeitarbeit lässt sich ausblenden."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = tmp_path / "seite.html"
    report.write_html([
        Job(source="Arbeitsagentur", title="Redakteur A (m/w/d)", url="https://example.org/a", work=["unbefristet", "Anstellung"]),
        Job(source="Arbeitsagentur", title="Redakteur B (m/w/d)", url="https://example.org/b", work=["Zeitarbeit", "Anstellung"]),
        Job(source="Indeed", title="Lehrkraft C", url="https://example.org/c", work=["Honorar"]),
    ], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1000, "height": 800})  # Filter als Knopf mit Fläche
            open_all(page, out.as_uri())
            rows = lambda: sorted(t.split("\n")[0] for t in page.locator(".job").all_inner_texts())
            contract = page.locator("#f-contract").inner_text()
            assert "Anstellung" in contract and "Festanstellung" not in contract
            assert len(rows()) == 3
            page.get_by_label("ohne Zeitarbeit").check()
            assert len(rows()) == 2 and not any("Redakteur B" in r for r in rows())
            page.get_by_label("Anstellung").check()
            assert len(rows()) == 1
            page.get_by_label("Honorar / freiberuflich").check()  # ein weiterer Haken der Gruppe ergänzt
            assert len(rows()) == 2
            page.get_by_label("Honorar / freiberuflich").uncheck()
        finally:
            browser.close()


def test_page_start_and_term_in_a_browser(tmp_path):
    """Beginn und Befristung: in der Zeile, im Filter mit Datum (TT.MM.JJJJ) und in der Sortierung."""
    import shutil
    from datetime import date, timedelta
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    today = date.today()
    soon, later = today + timedelta(days=20), today + timedelta(days=300)
    first = date(today.year + (today.month + 2) // 12, (today.month + 2) % 12 + 1, 1)  # Monatserster in drei Monaten
    first_end = date(first.year + 2, first.month, 1) - timedelta(days=1)                # zwei Jahre ab dem Beginn
    out = tmp_path / "seite.html"
    report.write_html([
        Job(source="KULTweet", title="Stelle A", url="https://example.org/a", work=["befristet", "Anstellung"],
            start=soon.isoformat(), term_end=(soon + timedelta(days=540)).isoformat()),
        Job(source="KULTweet", title="Stelle B", url="https://example.org/b", work=["befristet"], start="sofort", term_months=6),
        Job(source="KULTweet", title="Stelle C", url="https://example.org/c", work=["unbefristet"]),
        Job(source="KULTweet", title="Stelle D", url="https://example.org/d", start=later.isoformat()),
        Job(source="KULTweet", title="Stelle E", url="https://example.org/e", work=["befristet"], start=first.isoformat(), term_months=24),
    ], [], out)
    de = lambda d: d.strftime("%d.%m.%Y")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1000, "height": 800})  # Filter als Knopf mit Fläche
            open_all(page, out.as_uri())
            row = lambda name: page.locator(".job", has_text=name).inner_text()
            titles = lambda: page.locator(".job a.title").all_inner_texts()
            assert de(soon) in row("Stelle A") and f"befristet bis {de(soon + timedelta(days=540))}" in row("Stelle A")
            assert "sofort" in row("Stelle B") and "befristet, 6 Monate" in row("Stelle B")
            assert f"befristet bis {de(first_end)}" in row("Stelle E")  # Ende aus Beginn und Dauer
            page.fill("#startby", de(today + timedelta(days=100)))
            assert sorted(titles()) == ["Stelle A", "Stelle B", "Stelle C", "Stelle E"]
            page.fill("#startby", "")
            page.fill("#termto", de(today + timedelta(days=365)))
            assert sorted(titles()) == ["Stelle A", "Stelle C", "Stelle D", "Stelle E"]
            page.fill("#termto", "31.02.2027")  # kein Datum: der Filter greift nicht
            assert len(titles()) == 5
            page.fill("#termto", "")
            page.click("#show-results")  # die Filterfläche faltet sich in den Knopf, dann ist die Liste frei
            page.wait_for_function("!document.getElementById('filter-box').open")
            page.click('.sortbar [data-sort="start"]')
            assert titles() == ["Stelle B", "Stelle A", "Stelle E", "Stelle D", "Stelle C"]
        finally:
            browser.close()


def test_page_on_a_phone(tmp_path):
    """Handy (390 × 844 px): Kopf und feste Leiste bleiben schmal, der Filter öffnet sich als eigene Ebene, in der
    jedes Feld erreichbar ist, die Sortierknöpfe stehen in einer Zeile, und eine Anzeige ohne Datum der Quelle
    zeigt "gefunden" statt "online"."""
    import shutil
    from datetime import date, timedelta
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    today = date.today()
    out = tmp_path / "seite.html"
    report.write_html([
        Job(source="KULTweet", title="Stelle A", url="https://example.org/a", start=(today + timedelta(days=40)).isoformat(),
            date_text=today.isoformat()),
        Job(source="KULTweet", title="Stelle B", url="https://example.org/b", start="sofort", first_seen="2026-12-10"),
        Job(source="KULTweet", title="Stelle C", url="https://example.org/c", start=(today + timedelta(days=10)).isoformat(),
            date_text=today.isoformat()),
    ] + [Job(source="Test", title=f"Weitere Stelle {i}", url=f"https://example.org/w{i}", date_text=today.isoformat())
         for i in range(30)], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            open_all(page, out.as_uri())
            # Die Seite startet mit offener Filterebene, "Stellen zeigen" faltet sie in den Knopf
            assert page.evaluate("document.getElementById('filter-box').open")
            page.click("#show-results")
            page.wait_for_function("!document.getElementById('filter-box').open")
            assert page.locator("header").bounding_box()["height"] < 80
            assert page.locator(".toolbar").bounding_box()["height"] < 100
            assert page.locator(".sortbar").bounding_box()["height"] < 50  # eine Zeile
            # Filter: eigene Ebene über der Liste, auch das letzte Feld lässt sich in den Bildschirm holen
            page.click("#filter-box > summary")
            page.locator("#days").scroll_into_view_if_needed()
            field = page.locator("#days").bounding_box()
            assert field["y"] >= 0 and field["y"] + field["height"] <= 844
            show = page.locator("#show-results")
            assert show.is_visible() and show.inner_text() == "33 Stellen zeigen"
            show.click()
            page.wait_for_function("!document.getElementById('filter-box').open")
            # Sortieren
            page.click('.sortbar [data-sort="start"]')
            assert page.locator(".job a.title").all_inner_texts()[:3] == ["Stelle B", "Stelle C", "Stelle A"]
            # Tag, an dem das Tool die Anzeige gefunden hat
            assert page.locator(".job", has_text="Stelle B").locator(".c-online").inner_text().split() == ["gefunden", "10.12.2026"]
            assert page.locator(".job", has_text="Stelle A").locator(".c-online dt").inner_text() == "online"
        finally:
            browser.close()


def test_page_links_employer_reviews(tmp_path):
    """Details: Links zu Arbeitgeberbewertungen. Glassdoor über die eigene Suche, kununu über eine Websuche nur auf
    kununu.com. Rechtsformen und Klammerzusätze fallen aus dem Suchbegriff. Ohne Arbeitgeber keine Zeile."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = tmp_path / "seite.html"
    report.write_html([
        Job(source="KULTweet", title="Stelle A", url="https://example.org/a", employer="Dr. Josef Raabe Verlags-GmbH (Klett Gruppe)"),
        Job(source="KULTweet", title="Stelle B", url="https://example.org/b", employer="Institut für Berufspädagogik e. V."),
        Job(source="KULTweet", title="Stelle C", url="https://example.org/c"),
    ], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1000, "height": 800})  # Filter als Knopf mit Fläche
            open_all(page, out.as_uri())
            page.click("#show-results")
            page.wait_for_function("!document.getElementById('filter-box').open")

            def review_links(title):
                page.locator(".job", has_text=title).locator(".c-place").click()
                links = page.locator(".detail a.review").evaluate_all("els => els.map(e => [e.textContent, e.href])")
                page.locator(".job", has_text=title).locator(".c-place").click()  # wieder zu
                return links
            assert review_links("Stelle A") == [
                ["kununu", "https://duckduckgo.com/?q=site%3Akununu.com%20%22Dr.%20Josef%20Raabe%20Verlags%22"],
                ["Glassdoor", "https://www.glassdoor.de/Search/results.htm?keyword=Dr.%20Josef%20Raabe%20Verlags"]]
            assert review_links("Stelle B")[1] == [
                "Glassdoor", "https://www.glassdoor.de/Search/results.htm?keyword=Institut%20f%C3%BCr%20Berufsp%C3%A4dagogik"]
            assert review_links("Stelle C") == []
        finally:
            browser.close()


def test_page_starts_without_any_filter_in_a_browser(tmp_path):
    """Anfangs ist kein Filter angehakt, auch nicht Bachelor, und alle Stellen sind zu sehen (Entscheidung vom
    16.12.2026). Ein früher gespeicherter Haken bei Bachelor (die alte Voreinstellung) gilt nicht mehr."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = tmp_path / "seite.html"
    report.write_html([
        Job(source="Indeed", title="Lehrkraft A", url="https://example.org/a"),
        Job(source="Indeed", title="Lehrkraft B", url="https://example.org/b", hurdles=["Master/Staatsexamen"]),
        Job(source="Indeed", title="Lehrkraft C", url="https://example.org/c", hurdles=["Lehramt/Lehrbefähigung"]),
    ], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            rows = lambda: page.locator(".job").count()
            checked = lambda: page.locator("#filter-box input[data-f]:checked").count()
            assert rows() == 3 and checked() == 0
            page.locator('[data-f="enough"]').check()
            assert rows() == 1  # ohne Master und ohne Lehramt
            page.evaluate('localStorage.setItem("hss_job_finder-filter", JSON.stringify({deg: ["ba"], other: false}))')
            page.reload()
            assert rows() == 3 and checked() == 0
        finally:
            browser.close()


def test_page_radius_and_languages(tmp_path):
    """Umkreis: PLZ oder Ort aus places.json, Entfernung zu den Koordinaten der Stelle. Sprachen: Stellen, die eine
    andere verlangen, verschwinden mit "nur Stellen, für die das reicht", DaF-Stellen bleiben."""
    import functools, http.server, json, shutil, threading
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    stuttgart = Job(source="Test", title="Stelle Stuttgart", url="https://example.org/s", geo=(48.78, 9.18))
    berlin = Job(source="Test", title="Stelle Berlin", url="https://example.org/b", geo=(52.52, 13.4))
    remote = Job(source="Test", title="Stelle Remote", url="https://example.org/r", remote=True, country="Frankreich")
    madrid = Job(source="Indeed Spain", title="Marketing Madrid", url="https://example.org/m", country="Spain",
                 geo=(40.42, -3.7), ad_language="es")
    madrid.areas = ["marketing"]
    daf = Job(source="Indeed Spain", title="Profesor de alemán", url="https://example.org/d", country="Spain",
              geo=(40.42, -3.7), ad_language="es")
    daf.areas = ["daf"]
    report.write_html([stuttgart, berlin, remote, madrid, daf], [], tmp_path / "index.html")
    (tmp_path / "places.json").write_text(json.dumps({"p": {"DE": {"70173": [48.78, 9.18]}},
                                                      "c": [["berlin", "DE", 52.52, 13.4]]}), encoding="utf-8")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    titles = lambda page: sorted(page.locator(".job a.title").all_inner_texts())
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1000, "height": 800})  # Filter als Knopf mit Fläche
            open_all(page, f"http://127.0.0.1:{server.server_port}/index.html")
            assert page.evaluate("document.getElementById('filter-box').open")  # offen beim Öffnen der Seite
            def add(text, choice=0):
                page.fill("#where", text)
                page.wait_for_selector("#where-list li[data-i]")
                for _ in range(choice):
                    page.keyboard.press("ArrowDown")
                page.keyboard.press("Enter")
            add("70173")
            assert titles(page) == ["Stelle Stuttgart"]
            # Wie bei StepStone: der Ort steht als Text im Feld, der Umkreis am rechten Rand desselben Felds
            assert page.input_value("#where") == "70173" and page.locator("#where-chips").count() == 0
            assert page.evaluate("document.querySelector('#where-km').selectedOptions[0].text") == "+25 km"
            assert "70173 (DE) +25 km" in page.inner_text("#active")
            add("Remote")                                  # eine neue Wahl ersetzt die alte
            assert titles(page) == ["Stelle Remote"] and page.input_value("#where") == "Remote"
            assert page.locator("#where-km").is_hidden()
            page.click("#where-clear")                     # × leert das Feld
            assert page.input_value("#where") == "" and len(titles(page)) == 5
            add("Spanien")                                 # ganzes Land
            assert titles(page) == ["Marketing Madrid", "Profesor de alemán"]
            add("Europa")                                  # Kontinent
            assert {"Stelle Berlin", "Marketing Madrid"} <= set(titles(page))
            add("Berlin")
            page.select_option("#where-km", "0")           # nur der Ort
            assert titles(page) == ["Stelle Berlin"]
            page.fill("#where", "")                        # Text löschen hebt die Wahl auf
            page.locator("#where").blur()
            page.wait_for_function("document.querySelectorAll('.job').length === 5")
            # DaF-Stellen gelten als Deutsch: Wer nur Englisch angibt, hat für sie nicht genug, sobald der Schalter an ist
            page.locator('[data-f="enough"]').check()
            assert "Profesor de alemán" in titles(page) and "Marketing Madrid" not in titles(page)
            page.locator('[data-p="langs"][value="Deutsch"]').uncheck(force=True)
            assert "Marketing Madrid" not in titles(page) and "Profesor de alemán" not in titles(page)
        finally:
            browser.close()
            server.shutdown()


def test_page_settings_saved_in_browser(tmp_path):
    """Einstellungen speichert der Browser von selbst, ohne Knöpfe zum Speichern oder Laden. Zurücksetzen geht."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    a = Job(source="Test", title="Stelle DaF", url="https://example.org/a"); a.areas = ["daf"]
    b = Job(source="Test", title="Stelle Marketing", url="https://example.org/b"); b.areas = ["marketing"]
    report.write_html([a, b], [], tmp_path / "seite.html")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, (tmp_path / "seite.html").as_uri())
            assert page.locator("#settings-save, #settings-load").count() == 0
            page.locator('#f-area input[value="Marketing & Kommunikation"]').uncheck()
            assert page.locator(".job").count() == 1
            page.reload()
            assert not page.locator('#f-area input[value="Marketing & Kommunikation"]').is_checked() and page.locator(".job").count() == 1
            page.locator('.sheet-foot [data-act="reset"]').click()
            assert page.locator(".job").count() == 2
            page.reload()
            assert page.locator("#f-area input:not(:checked)").count() == 0
        finally:
            browser.close()


def test_page_sidebar_on_wide_screens(tmp_path):
    """Ab 1100 px stehen die Filter als Spalte neben der Liste. Gesetzte Filter stehen als Kärtchen über der Liste,
    ein Klick entfernt sie. Alle Gruppen stehen offen."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    a = Job(source="Test", title="Stelle DaF", url="https://example.org/a", work=["Honorar"]); a.areas = ["daf"]
    b = Job(source="Test", title="Stelle Marketing", url="https://example.org/b"); b.areas = ["marketing"]
    report.write_html([a, b], [], tmp_path / "seite.html")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 800})
            open_all(page, (tmp_path / "seite.html").as_uri())
            assert page.locator("#sidebar #where").is_visible() and page.locator("#filter-box").is_hidden()
            page.locator('#f-area input[value="Marketing & Kommunikation"]').uncheck()
            assert page.locator(".job").count() == 1
            chip = page.locator("#active [data-applied]")
            assert chip.inner_text().split() == ["ohne", "Marketing", "&", "Kommunikation"]
            chip.click()
            assert page.locator(".job").count() == 2 and page.locator('#f-area input[value="Marketing & Kommunikation"]').is_checked()
            # nichts ist eingeklappt und nichts lässt sich einklappen, auch die Sprachen stehen offen
            assert page.locator("#sidebar .fold, #sidebar .closed").count() == 0
            for box in ("#f-contract", "#f-work", "#f-enough", "#profile-body", "#startby", "#termto", "#days"):
                assert page.locator(box).is_visible(), box
            # Beginn und Befristung stehen nebeneinander in einer Zeile
            start, term = page.locator("#startby").bounding_box(), page.locator("#termto").bounding_box()
            assert abs(start["y"] - term["y"]) < 4 and term["x"] > start["x"]
            assert "Beginn am" in page.inner_text("#sidebar") and "Befristung bis" in page.inner_text("#sidebar")
            page.get_by_label("Honorar / freiberuflich").check()
            assert page.locator(".job").count() == 1
        finally:
            browser.close()


def test_page_box_numbers_fit_the_list():
    """Die Zahl am Haken sagt, wie viele Stellen es davon gibt, gemessen an den übrigen Filtern."""
    import shutil, tempfile, pathlib
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    a = Job(source="Test", title="DaF unbefristet", url="https://example.org/a", work=["unbefristet"]); a.areas = ["daf"]
    b = Job(source="Test", title="DaF Honorar", url="https://example.org/b", work=["Honorar"]); b.areas = ["daf"]
    c = Job(source="Test", title="Marketing unbefristet", url="https://example.org/c", work=["unbefristet"]); c.areas = ["marketing"]
    out = pathlib.Path(tempfile.mkdtemp()) / "seite.html"
    report.write_html([a, b, c], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            open_all(page, out.as_uri())
            n = lambda label: page.locator("label.check", has_text=label).locator(".n").inner_text()
            assert n("DaF/DaZ") == "2" and n("unbefristet") == "2"
            only_area(page, "DaF/DaZ")
            # Ein Haken zeigt danach genau so viele Stellen (18.12.2026: Homeoffice zeigte "+48", obwohl die Liste kürzer wird)
            assert n("DaF/DaZ") == "2" and n("Marketing") == "1" and n("unbefristet") == "1" and n("Honorar") == "1"
            page.locator('input[value="unbefristet"]').check()
            assert page.locator(".job").count() == 1 and n("Honorar") == "1"  # der andere Haken der Gruppe zählt nicht mit
            assert n("DaF/DaZ") == "1" and n("Marketing") == "1"
        finally:
            browser.close()


def test_page_pay_sort_uses_local_wage_level():
    """Gehaltssortierung nach dem Verhältnis zum Durchschnittslohn im Land: 2500 € in Polen liegen vor 4000 € in der Schweiz."""
    import shutil, tempfile, pathlib
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    pl = Job(source="Test", title="Stelle Polen", url="https://example.org/pl", country="Polen", salary="2.500 € pro Monat"); pl.areas = ["daf"]
    ch = Job(source="Test", title="Stelle Schweiz", url="https://example.org/ch", country="Schweiz", salary="4.000 € pro Monat"); ch.areas = ["daf"]
    out = pathlib.Path(tempfile.mkdtemp()) / "seite.html"
    wage = {"source": "ILOSTAT", "values": {"PL": {"usd": 2300, "year": 2025}, "CH": {"usd": 7800, "year": 2025}}}
    report.write_html([pl, ch], [], out, rates={"rates": {"EUR": 1.0, "USD": 1.1}}, wages=wage)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            open_all(page, out.as_uri())
            page.locator('.sortbar [data-sort="pay"]').dispatch_event("click")
            titles = page.locator(".job h3").all_inner_texts()
            if "Schweiz" in titles[0]:  # erster Klick sortiert aufsteigend
                page.locator('.sortbar [data-sort="pay"]').dispatch_event("click")
                titles = page.locator(".job h3").all_inner_texts()
            assert "Polen" in titles[0]
            assert "Durchschnittslohn" in page.locator(".job .c-pay .pay").first.get_attribute("title")
        finally:
            browser.close()


def test_page_pay_fixes_obvious_unit_and_range_slips():
    """32.000 € "pro Monat" in Frankreich ist ein Jahresgehalt, 30.000–350.000 £ ein Tippfehler: die Seite rechnet mit
    dem Jahr und dem unteren Betrag."""
    import shutil, tempfile, pathlib
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    fr = Job(source="Test", title="Stelle Frankreich", url="https://example.org/fr", country="Frankreich", salary="32.000–37.000 EUR/Monat"); fr.areas = ["daf"]
    us = Job(source="Test", title="Stelle USA", url="https://example.org/us", country="USA", salary="30.000–35.000 USD/Monat"); us.areas = ["daf"]
    gb = Job(source="Test", title="Stelle England", url="https://example.org/gb", country="Vereinigtes Königreich", salary="30.000–350.000 GBP/Jahr"); gb.areas = ["daf"]
    out = pathlib.Path(tempfile.mkdtemp()) / "seite.html"
    wage = {"values": {"FR": {"usd": 2550, "year": 2025}, "GB": {"usd": 4150, "year": 2025}, "US": {"usd": 6270, "year": 2025}}}
    report.write_html([fr, us, gb], [], out, rates={"rates": {"EUR": 1.0, "USD": 1.1, "GBP": 0.85}}, wages=wage)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            open_all(page, out.as_uri())
            shares = page.evaluate("JOBS.map(d => Math.round(wageShare(d) * 100))")
            assert all(30 < s < 200 for s in shares), shares
            assert "pro Jahr" in page.locator(".job", has_text="Frankreich").locator(".c-pay").inner_text()
        finally:
            browser.close()


def test_page_where_field_language_and_labels():
    """Standortknopf als Symbol, Hilfe hinter einem i-Knopf, Vorschläge schon vor dem Tippen, Deutsch als Sprache."""
    import shutil, tempfile, pathlib
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    de_ad = Job(source="Test", title="Redakteur", url="https://example.org/de", country="Deutschland", ad_language="de"); de_ad.areas = ["editorial"]
    en_ad = Job(source="Test", title="Editor", url="https://example.org/en", country="Vereinigtes Königreich", ad_language="en"); en_ad.areas = ["editorial"]
    daf = Job(source="Test", title="DaF-Lehrkraft", url="https://example.org/daf", country="Spanien", ad_language="es"); daf.areas = ["daf"]
    out = pathlib.Path(tempfile.mkdtemp()) / "seite.html"
    report.write_html([de_ad, en_ad, daf], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            open_all(page, out.as_uri())
            locate = page.locator("#locate")
            assert locate.get_attribute("title") == "Mein Standort" and locate.inner_text().strip() == ""
            assert page.locator("#where-help").is_hidden()
            page.locator("#where-info").click()
            assert page.locator("#where-help").is_visible() and "Liechtenstein" in page.inner_text("#where-help")
            page.locator("#where").focus()
            page.wait_for_selector("#where-list:not([hidden])")
            offered = page.inner_text("#where-list")
            assert "Remote" in offered and "Deutschland" in offered
            page.locator('[data-p="langs"][value="Englisch"]').uncheck(force=True)
            page.locator('[data-f="enough"]').check()
            titles = page.locator(".job h3").all_inner_texts()
            assert any("Redakteur" in t for t in titles) and any("DaF" in t for t in titles) and not any("Editor" == t.strip() for t in titles)
            assert "Anzeige online seit" in page.inner_text("#sidebar")
        finally:
            browser.close()


def test_page_languages_guess_german_from_title_and_amounts():
    from hss_job_finder.highlights import page_languages
    s = Job(source="Arbeitsagentur", title="Redakteur (m/w/d) für unsere Zeitschrift und den Online-Auftritt", url="u",
            context="Wir suchen ab sofort eine Redakteurin oder einen Redakteur für die Redaktion"); s.areas = ["editorial"]
    assert page_languages(s) == ["Deutsch"]


@pytest.mark.parametrize("title, german", [("Lektor*in Kinderbuch", True), ("Redakteur (m/w/d)", True), ("Deutschdozent:in", True), ("Junior I Marketing-Manager I m I w I d", True),
                                           ("Communication Manager (w/m/div.) - Interne Kommunikation", True),
                                           ("Social Media & Online Marketing Manager/-in", True), ("Field Marketing Manager m/w/d", True),
                                           ("Marketing Manager (m/f/d)", False), ("Content Writer Main Office", False)])
def test_german_title_guess(title, german):
    from hss_job_finder.highlights import page_languages
    s = Job(source="Indeed Canada", title=title, url="u", country="Kanada"); s.areas = ["editorial"]
    assert ("Deutsch" in page_languages(s)) == german


def test_page_locate_button_sits_in_field_and_names_the_place(tmp_path):
    """Das Fadenkreuz steht im Eingabefeld. Ein Klick nimmt den Standort und trägt den nächsten Ort ein."""
    import json, shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    a = Job(source="Test", title="Stelle", url="https://example.org/a", geo=(48.78, 9.18)); a.areas = ["daf"]
    report.write_html([a], [], tmp_path / "index.html")
    (tmp_path / "places.json").write_text(json.dumps({"p": {}, "c": [["ashtwtgart", "DE", 48.78, 9.18], ["stuttgart", "DE", 48.78, 9.18], ["ulm", "DE", 48.4, 9.99]],
                                                      "n": [["Stuttgart", "DE", 48.78, 9.18], ["Ulm", "DE", 48.4, 9.99]]}))
    import http.server, threading, functools
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            context = browser.new_context(viewport={"width": 1366, "height": 900}, geolocation={"latitude": 48.77, "longitude": 9.17},
                                          permissions=["geolocation"])
            page = context.new_page()
            open_all(page, f"http://127.0.0.1:{server.server_port}/index.html")
            field, button = page.locator("#where-field").bounding_box(), page.locator("#locate").bounding_box()
            assert field["x"] < button["x"] and button["x"] + button["width"] <= field["x"] + field["width"] + 1
            page.locator("#locate").click()
            page.wait_for_function("document.getElementById('where').value")
            assert page.input_value("#where") == "Stuttgart"   # der Name des Orts, kein anderer Name am selben Punkt
            # Ein Feld wie eine Suche: der Ort als Text, daneben im selben Rahmen der Umkreis
            box = page.locator("#where-field")
            assert box.locator("#where").count() == 1 and box.locator("#where-km").count() == 1 and box.locator("#locate").count() == 1
            assert page.evaluate("document.querySelector('#where-km').selectedOptions[0].text") == "+25 km"
            km, inp = page.locator("#where-km").bounding_box(), page.locator("#where").bounding_box()
            assert abs((km["y"] + km["height"] / 2) - (inp["y"] + inp["height"] / 2)) < 6  # in einer Zeile
            # Grobe Schätzung über die Internetverbindung (± 50 km): nichts eintragen, Hinweis zeigen
            rough = browser.new_context(geolocation={"latitude": 50.11, "longitude": 8.68, "accuracy": 50000}, permissions=["geolocation"])
            page = rough.new_page()
            open_all(page, f"http://127.0.0.1:{server.server_port}/index.html")
            page.locator("#locate").click()
            page.wait_for_function("document.getElementById('where').placeholder.includes('ungenau')")
            assert page.input_value("#where") == "" and "± 50 km" in page.get_attribute("#where", "placeholder")
        finally:
            browser.close()
            server.shutdown()


def test_row_uses_german_city_name():
    s = Job(source="Test", title="Stelle", url="u", place="Roma, Lazio", country="Italien"); s.areas = ["daf"]
    s.city_de = "Rom"
    assert report._row(s)["city"] == "Rom"


def test_stamp_is_european_time(tmp_path):
    """Der Stand steht immer in CET (UTC+1, ganzjährig), auch wenn der Rechner des Laufs UTC hat."""
    from datetime import datetime, timezone
    report.write_html([], [], tmp_path / "s.html", when=datetime(2026, 12, 16, 18, 28, tzinfo=timezone.utc))
    assert "Stand 16.12.2026 um 19:28 Uhr CET" in (tmp_path / "s.html").read_text(encoding="utf-8")
    report.write_html([], [], tmp_path / "s.html", when=datetime(2026, 7, 1, 10, 5, tzinfo=timezone.utc))
    assert "um 11:05 Uhr CET" in (tmp_path / "s.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("title, country, areas, expected", [
    ("DaF-Lehrkraft", "Spanien", ["daf"], ["Deutsch"]),                 # DaF ist Deutsch, auch im Ausland
    ("Texter (m/w)", "Deutschland", ["marketing"], ["Deutsch"]),       # zweiteilige Geschlechterangabe
    ("Content Writer", "Deutschland", ["marketing"], ["Deutsch"]),     # Stelle in Deutschland ohne erkannte Sprache
    ("Content Writer", "Kanada", ["marketing"], []),                   # im Ausland bleibt sie offen
])
def test_page_language_fallbacks(title, country, areas, expected):
    from hss_job_finder.highlights import page_languages
    s = Job(source="Indeed", title=title, url="u", country=country); s.areas = areas
    assert page_languages(s) == expected


def test_page_list_fits_without_side_scrolling(tmp_path):
    """Alle Angaben passen auf den Bildschirm, auch lange: kein Querscrollen, nichts überdeckt sich, kein Schlagwort bricht um."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    jobs = []
    for i in range(5):
        s = Job(source="Indeed", title="Wissenschaftliche Mitarbeiterin oder wissenschaftlicher Mitarbeiter (m/w/d) im Projekt "
                "Mehrsprachigkeit und Deutsch als Zweitsprache in der Erwachsenenbildung", url=f"https://example.org/{i}",
                place="Frankfurt am Main, Hessen", country="Deutschland", employer="Goethe-Universität Frankfurt am Main",
                salary="4.200–5.900 € pro Monat (TV-L E13, 100 %)", work=["befristet", "Anstellung", "Homeoffice", "Gleitzeit"],
                languages=["Englisch (C1, Pflicht)", "Französisch (von Vorteil)"])
        s.areas = ["daf", "linguistics", "education"]
        jobs.append(s)
    report.write_html(jobs, [], tmp_path / "seite.html")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            for width in (390, 800, 1024, 1100, 1280, 1366, 1920):
                page = browser.new_page(viewport={"width": width, "height": 900})
                open_all(page, (tmp_path / "seite.html").as_uri())
                page.evaluate("ui.filterBox.open = false")
                page.wait_for_timeout(200)
                assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 1, width
                bad = page.evaluate("""() => {
                    const box = e => e.getBoundingClientRect(), out = [], job = document.querySelector('.job')
                    const parts = ['.job-main', '.job-facts', '.job-act'].map(s => box(job.querySelector(s)))
                    parts.forEach((a, i) => parts.slice(i + 1).forEach(b => {
                      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) out.push('überdeckt') }))
                    job.querySelectorAll('*').forEach(e => { if (box(e).right > box(job).right + 1) out.push(e.className || e.tagName) })
                    job.querySelectorAll('.flag, .area').forEach(e => { if (box(e).height > 28) out.push('umgebrochen: ' + e.textContent) })
                    return out }""")
                assert bad == [], (width, bad)
                page.close()
        finally:
            browser.close()


def test_page_remote_jobs_count_for_places_in_their_country(tmp_path):
    """Ortsunabhängige Stellen verlangen meist einen Wohnsitz im Land: ein Ort zeigt die Remote-Stellen desselben Landes."""
    import functools, http.server, json, shutil, threading
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    jobs = [Job(source="Test", title="Stelle Stuttgart", url="https://example.org/s", geo=(48.78, 9.18)),
            Job(source="Test", title="Remote Deutschland", url="https://example.org/rd", remote=True, country="Deutschland"),
            Job(source="Test", title="Remote Spanien", url="https://example.org/rs", remote=True, country="Spanien")]
    for j in jobs:
        j.areas = ["daf"]
    report.write_html(jobs, [], tmp_path / "index.html")
    (tmp_path / "places.json").write_text(json.dumps({"p": {"DE": {"70173": [48.78, 9.18]}}, "c": []}), encoding="utf-8")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            open_all(page, f"http://127.0.0.1:{server.server_port}/index.html")
            page.fill("#where", "70173")
            page.wait_for_selector("#where-list li[data-i]")
            page.keyboard.press("Enter")
            assert sorted(page.locator(".job a.title").all_inner_texts()) == ["Remote Deutschland", "Stelle Stuttgart"]
            assert "Ortsunabhängig" in page.inner_text(".job:has-text('Remote Deutschland')")
        finally:
            browser.close()
            server.shutdown()


def test_rows_know_their_field_and_berlin_district(tmp_path):
    """Kulturgeographie (18.12.2026): jede Zeile nennt ihre Bereiche je Fachgebiet, Berliner Stellen ihren Bezirk."""
    s = Job(source="Arbeitsagentur", title="Referent*in Öffentlichkeitsarbeit Stadtentwicklung", url="https://x/1",
            place="Berlin", district="Berlin-Neukölln")
    F.score(s, areas=F.AREAS)
    row = report._row(s)
    assert row["fields"]["ling"] == ["Marketing & Kommunikation"]
    assert row["fields"]["geo"] == ["Stadt- & Regionalentwicklung"]
    assert row["district"] == "Berlin-Neukölln"
    only_ling = Job(source="Goethe", title="Lehrkraft DaF", url="https://x/2")
    F.score(only_ling)
    assert set(report._row(only_ling)["fields"]) == {"ling"}


def test_page_has_field_switch_and_geo_career_notes():
    page = report.PAGE
    assert 'id="field-switch"' in page and "Linguistik &amp; DaF/DaZ" in page and "Kulturgeographie" in page
    assert "hss_job_finder-field" in page and 'id="geo-info"' in page
    # Berufsaussichten mit Quellen, nur für die Kulturgeographie
    assert "geo-hu.pages.cms.hu-berlin.de" in page and "geographie.nat.fau.de" in page


def test_field_switch_shows_one_field_at_a_time(tmp_path):
    """Der Knopf im Kopf schaltet zwischen Linguistik & DaF/DaZ und Kulturgeographie. Liste, Bereichshaken und Zahlen zeigen
    nur das gewählte Fachgebiet, die Wahl und die Filter bleiben im Browser, die Berufsaussichten nur bei Geographie."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    jobs = []
    for i, (title, district) in enumerate([("Lehrkraft DaF", ""), ("Linguist (m/w/d)", ""),
                                            ("Quartiersmanager*in", "Berlin-Moabit (Mitte)"),
                                            ("Referent*in Öffentlichkeitsarbeit Stadtentwicklung", "Berlin-Neukölln")]):
        j = Job(source="Arbeitsagentur", title=title, url=f"https://example.org/{i}", place="Berlin", district=district)
        F.score(j, areas=F.AREAS)
        jobs.append(j)
    out = tmp_path / "seite.html"
    report.write_html(jobs, [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page(viewport={"width": 1300, "height": 900})
            open_all(page, out.as_uri())
            titles = lambda: sorted(page.locator(".job a.title").all_inner_texts())
            assert titles() == ["Lehrkraft DaF", "Linguist (m/w/d)", "Referent*in Öffentlichkeitsarbeit Stadtentwicklung"]
            assert page.locator("#geo-info").is_hidden()
            areas = page.locator("#f-area label").all_inner_texts()
            assert not any("Stadt-" in a for a in areas)
            only_area(page, "DaF/DaZ")
            page.click('#field-switch [data-field="geo"]')
            page.wait_for_load_state()
            assert titles() == ["Quartiersmanager*in", "Referent*in Öffentlichkeitsarbeit Stadtentwicklung"]
            assert page.locator("#geo-info").is_visible()
            assert page.locator('#field-switch [data-field="geo"]').get_attribute("aria-pressed") == "true"
            assert [a.split()[0] for a in page.locator("#f-area label").all_inner_texts()] == ["Stadt-"]
            assert "Berlin-Moabit (Mitte)" in page.locator(".job", has_text="Quartiersmanager").inner_text()
            assert "Marketing" not in page.locator(".job", has_text="Öffentlichkeitsarbeit").inner_text()
            page.reload()
            assert page.locator('#field-switch [data-field="geo"]').get_attribute("aria-pressed") == "true"
            page.click('#field-switch [data-field="ling"]')
            page.wait_for_load_state()
            # Die Filter der Linguistik sind noch da: nur DaF angehakt
            assert titles() == ["Lehrkraft DaF"]
        finally:
            browser.close()


def _page_tools(tmp_path):
    a = Job(source="Test", title="Stelle DaF", url="https://example.org/a", employer="Schule A", deadline="2027-01-20",
            first_seen="2026-12-10"); a.areas = ["daf"]
    b = Job(source="Test", title="Stelle Marketing", url="https://example.org/b", first_seen="2026-12-18"); b.areas = ["marketing"]
    out = tmp_path / "seite.html"
    report.write_html([a, b], [], out)
    return out


def test_page_mine_status_and_note(tmp_path):
    """Wunsch vom 18.12.2026: Stellen merken, mit Stand und Notiz, eigene Ansicht "Meine Stellen". Alles bleibt im
    Browser dieser Person und ist beim nächsten Aufruf wieder da."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = _page_tools(tmp_path)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            page.locator('.job:has-text("Stelle DaF") [data-star]').click()
            page.locator('[data-view="mine"]').click()
            assert page.locator(".job").count() == 1
            page.locator(".job").click()
            page.locator("select.mine-status").select_option("beworben")
            page.locator("textarea.mine-note").fill("Mail am 20.12.")
            page.locator("textarea.mine-note").blur()
            page.reload()
            page.locator('[data-view="mine"]').click()
            assert page.locator(".job").count() == 1
            assert "beworben" in page.locator(".job").inner_text()
            page.locator(".job").click()
            assert page.locator("textarea.mine-note").input_value() == "Mail am 20.12."
        finally:
            browser.close()


def test_page_filters_in_the_link_and_saved_searches(tmp_path):
    """Filter, Suche und Sortierung stehen in der Adresse. Wer sie öffnet, sieht dieselbe Liste. Gespeicherte Suchen
    zeigen, wie viele Stellen seit dem letzten Öffnen neu sind."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = _page_tools(tmp_path)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            only_area(page, "DaF/DaZ")
            link = page.url
            assert "#" in link
            other = browser.new_context().new_page()
            other.goto(link)
            assert other.locator("#f-area input:checked").count() == 1 and other.locator(".job").count() == 1
            page.locator("#more-menu > summary").click()
            page.locator("#search-name").fill("Nur DaF")
            page.locator("#search-save").click()
            assert page.locator("[data-saved]").count() == 1
            page.locator('.sheet-foot [data-act="reset"]').click()
            assert page.locator(".job").count() == 2
            page.locator("[data-saved]").first.click()
            assert page.locator(".job").count() == 1
            page.reload()
            assert page.locator("[data-saved]").count() == 1
        finally:
            browser.close()


def test_page_calendar_backup_and_table(tmp_path):
    """Frist als Kalendertermin (.ics), alle eigenen Daten sichern und laden, gefilterte Liste als Tabelle (CSV)."""
    import json as _json, shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = _page_tools(tmp_path)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            ics = page.evaluate("icsText(jobs.find(d => d.title === 'Stelle DaF'))")
            assert "BEGIN:VEVENT" in ics and "DTSTART;VALUE=DATE:20270120" in ics and "TRIGGER:-P3D" in ics
            assert "Stelle DaF" in ics
            page.locator('.job:has-text("Stelle DaF") [data-star]').click()
            backup = page.evaluate("backupText()")
            assert "hss_job_finder-mine" in _json.loads(backup)["data"]
            page.evaluate("localStorage.clear()")
            page.evaluate(f"restoreText({_json.dumps(backup)})")
            page.reload()
            page.locator('[data-view="mine"]').click()
            assert page.locator(".job").count() == 1
            page.locator('[data-view="mine"]').click()
            csv = page.evaluate("csvText()")
            assert csv.splitlines()[0].startswith("Passung;Stelle;") and "Stelle Marketing" in csv
        finally:
            browser.close()


def test_page_good_pay_rating_warning_and_apply_text(tmp_path):
    """Filter "gut bezahlt", Bewertung des Arbeitgebers, Warnung bei Crowdarbeit, Text für die Bewerbung (19.12.2026)."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    a = Job(source="Test", title="Technische Redakteurin", url="https://example.org/a", employer="Ernst Klett Sprachen GmbH",
            salary="TV-L E 13", requirements=["Studium Linguistik"]); a.areas = ["techwriting"]
    b = Job(source="Test", title="Online Data Analyst", url="https://example.org/b", context="task-based, pay per task")
    b.areas = ["annotation"]
    out = tmp_path / "seite.html"
    report.write_html([a, b], [], out, rates={"rates": {"EUR": 1.0}})
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            assert "kununu 4,1" in page.locator('.job:has-text("Technische Redakteurin")').inner_text()
            assert "Crowdarbeit" in page.locator('.job:has-text("Online Data Analyst")').inner_text()
            page.get_by_label("gut bezahlt").check()
            assert page.locator(".job").count() == 1
            text = page.evaluate("applyText(jobs.find(d => d.title === 'Technische Redakteurin'))")
            assert "Arbeitgeber: Ernst Klett Sprachen GmbH" in text and "Anforderungen: Studium Linguistik" in text
            assert "Link: https://example.org/a" in text
        finally:
            browser.close()


def test_page_moves_old_browser_keys_to_the_new_name(tmp_path):
    """Umbenennung in hss_job_finder (19.12.2026): Merkliste, Filter und Einstellungen unter "lingdafjobs-..." ziehen
    beim ersten Aufruf auf "hss_job_finder-..." um, die alten Schlüssel verschwinden."""
    import shutil
    sync_api = pytest.importorskip("playwright.sync_api")
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        pytest.skip("kein Chrome installiert")
    out = tmp_path / "seite.html"
    report.write_html([Job(source="Indeed", title="Lehrkraft A", url="https://example.org/a")], [], out)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, headless=True)
        try:
            page = browser.new_page()
            open_all(page, out.as_uri())
            page.evaluate('localStorage.clear(); localStorage.setItem("hss_job_finder-mine", "{\\"x\\":1}");'
                          'localStorage.setItem("hss_job_finder-field", "geo")')
            page.reload()
            keys = page.evaluate("Object.keys(localStorage)")
            assert "hss_job_finder-mine" in keys and not any(k.startswith("lingdafjobs-") for k in keys)
            assert page.evaluate('localStorage.getItem("hss_job_finder-field")') == "geo"
            assert page.evaluate("FIELD") == "geo"
        finally:
            browser.close()


def test_the_tab_icon_comes_from_its_own_file():
    """page/favicon.svg steht als Adresse in der Seite, damit sie eine einzige Datei bleibt."""
    import xml.etree.ElementTree as ET
    from pathlib import Path
    from urllib.parse import unquote
    address = re.search(r'<link rel="icon" type="image/svg\+xml" href="data:image/svg\+xml,([^"]+)">', report.PAGE)[1]
    assert not set("#<>") & set(address)  # ein rohes "#" beendet die Adresse, der Tab bliebe ohne Zeichen
    parts = lambda root: [(e.tag, e.attrib) for e in root.iter()]
    drawn = ET.fromstring(unquote(address))
    assert parts(drawn) == parts(ET.parse(Path(report.__file__).with_name("page") / "favicon.svg").getroot())
    assert drawn.get("viewBox") == "0 0 32 32" and len(address) < 1200
