"""Liste als PDF: die obersten Stellen mit Links zu den Anzeigen (js/06c-pdf-file.js, js/06d-pdf-list.js)."""
import re
from pathlib import Path

import pytest
from pypdf import PdfReader
from hss_job_finder import report
from test_fit import job, open_page  # noqa: F401
from test_panel import OPEN, STUTTGART, stored

A4 = (595.28, 841.89)
MARGIN = 40  # näher an den Rand darf nichts
PIECE = re.compile(rb"/(F\d) ([\d.]+) Tf ([\d.]+ [\d.]+ [\d.]+) rg 1 0 0 1 ([\d.]+) ([\d.]+) Tm <([0-9A-F]+)> Tj")


def many(n, **kw):
    return [job(f"Lektor {i:03}", areas=["editorial"], country="Deutschland", employer=f"Verlag {i:03}", **kw) for i in range(n)]


def save_pdf(page, count=None):
    """Klickt auf "Liste als PDF" und liest die Datei, die der Browser herunterlädt."""
    page.evaluate("document.getElementById('filter-box').open = false; ui.menu.open = true")
    if count:
        page.select_option("#pdf-count", str(count))
    with page.expect_download() as got:
        page.click('[data-act="pdf"]')
    assert got.value.suggested_filename.endswith(".pdf")
    return PdfReader(got.value.path(), strict=True)


def pieces(reader):
    """Alle Textstücke der Datei: Seite, Text, Schriftgröße, linker und rechter Rand und Höhe über dem unteren Rand."""
    out = []
    for number, sheet in enumerate(reader.pages, 1):
        fonts = {}
        for name, font in sheet["/Resources"]["/Font"].items():
            letters = {int(a, 16): bytes.fromhex(b).decode("utf-16-be") for a, b in
                       re.findall(r"<([0-9A-F]{4})> <([0-9A-F]+)>", font["/ToUnicode"].get_data().decode("ascii").split("beginbfchar", 1)[1])}
            widths = font["/DescendantFonts"][0]["/W"]
            fonts[name[1:]] = letters, {int(widths[i]): float(widths[i + 1][0]) for i in range(0, len(widths), 2)}
        for name, size, color, x, y, text in PIECE.findall(sheet.get_contents().get_data()):
            letters, widths = fonts[name.decode()]
            glyphs = [int(text[i:i + 4], 16) for i in range(0, len(text), 4)]
            x, size = float(x), float(size)
            out.append({"page": number, "text": "".join(letters[g] for g in glyphs), "size": size, "color": color.decode(),
                        "x": x, "right": x + sum(widths[g] for g in glyphs) * size / 1000, "y": float(y)})
    return out


def text_of(reader):
    return " ".join(p["text"] for p in pieces(reader))


def links(reader):
    return [(number, a["/A"]["/URI"], [float(v) for v in a["/Rect"]]) for number, sheet in enumerate(reader.pages, 1)
            for a in (x.get_object() for x in sheet.get("/Annots", []))]


def names(reader, start="Lektor"):
    return [p["text"].strip() for p in pieces(reader) if p["text"].startswith(start)]


def test_the_list_becomes_a_pdf_with_working_links(open_page):
    """Jeder Titel und jede Adresse im PDF führt zur Anzeige, und der Link liegt genau dort, wo der Text steht."""
    jobs = many(3)
    jobs[0].deadline = "2099-02-01"
    page = open_page(jobs, before=OPEN)
    pdf = save_pdf(page)
    assert len(pdf.pages) == 1 and [float(v) for v in pdf.pages[0].mediabox[2:]] == list(A4)
    text = text_of(pdf)
    assert "Verlag 001" in text and "01.02.2099" in text and "Deutschland" in text
    for j in jobs:
        spots = [rect for _, url, rect in links(pdf) if url == j.url]
        assert len(spots) == 2, "Titel und Adresse"
        for words, rect in zip((j.title, j.url.removeprefix("https://")), spots):
            at = next(p for p in pieces(pdf) if p["text"] == words)
            assert rect[0] <= at["x"] and at["right"] <= rect[2] + .1 and rect[1] <= at["y"] and at["y"] + at["size"] * .7 <= rect[3]


def test_the_pdf_holds_a_readable_number_of_jobs(open_page):
    """Voreingestellt sind 50, wählbar 10 bis 100. Die Wahl bleibt im Browser, die Reihenfolge ist die der Seite."""
    page = open_page(many(120), before=OPEN)
    order = page.evaluate("listed.map(d => d.title)")
    pdf = save_pdf(page)
    assert names(pdf) == order[:50] and "50 von 120 Stellen" in text_of(pdf)
    assert page.locator("#pdf-count option").evaluate_all("list => list.map(o => +o.value)") == [10, 25, 50, 100]
    assert names(save_pdf(page, 10)) == order[:10]
    page.reload()
    assert page.input_value("#pdf-count") == "10"
    page.click('.sortbar [data-sort="title"]')
    page.click('.sortbar [data-sort="title"]')  # von Z nach A
    pdf = save_pdf(page, 100)
    assert names(pdf) == [f"Lektor {i:03}" for i in range(119, 19, -1)] and "Reihenfolge: nach Titel" in text_of(pdf)
    page.fill("#search", "003")
    assert names(save_pdf(page)) == ["Lektor 003"]


def test_folded_jobs_stay_out(open_page):
    """Was auf der Seite zugeklappt ist, steht nicht im PDF. Aufgeklappt kommt es mit eigener Überschrift dazu."""
    page = open_page([job("Lektor gut", "Studium der Linguistik. Berufseinsteiger willkommen.", areas=["linguistics"], country="Deutschland"),
                      job("Lektor fern", "Abgeschlossenes Hochschulstudium (Master) der Germanistik.", areas=["marketing"], country="Deutschland")])
    text = text_of(save_pdf(page))
    assert "Lektor gut" in text and "Passt gut" in text and "Lektor fern" not in text and "eher nicht" not in text
    page.evaluate("ui.menu.open = false")
    page.click('[data-act="poor"]')
    text = text_of(save_pdf(page))
    assert "Lektor fern" in text and "Passt eher nicht" in text and "fehlt: Master/Staatsexamen" in text


def test_saved_jobs_are_all_in_the_pdf(open_page):
    """"Meine Stellen" sind von Hand ausgesucht, dort zählt keine Höchstzahl. Stand und Notiz stehen nur in diesem PDF."""
    jobs = many(30)
    mine = {j.url: {"s": "gemerkt", "n": "", "t": j.title, "e": j.employer, "at": "2026-12-20"} for j in jobs}
    mine[jobs[4].url] |= {"s": "beworben", "n": "Mail an Frau Kern am 20.12."}
    mine["https://example.org/weg"] = {"s": "absage", "n": "", "t": "Lektor Kinderbuch", "e": "Verlag X", "at": "2026-12-20"}
    mine["ohne Adresse"] = {"s": "gemerkt", "n": "Tipp aus der Mensa", "t": "Lektor Zuruf", "e": "", "at": "2026-12-20"}
    page = open_page(jobs, before=OPEN + stored(mine=mine))
    assert "Frau Kern" not in text_of(save_pdf(page, 10))
    page.evaluate("ui.menu.open = false")
    page.click("#mine-button")
    pdf = save_pdf(page)
    text = text_of(pdf)
    assert page.locator("#pdf-count").is_hidden() and "Meine Stellen als PDF" in page.locator('[data-act="pdf"]').inner_text()
    assert sorted(names(pdf)) == sorted(mine[u]["t"] for u in mine)
    assert "beworben" in text and "Mail an Frau Kern am 20.12." in text and "nicht mehr in der Liste" in text
    assert "https://example.org/weg" in [url for _, url, _ in links(pdf)]


def test_a_very_long_note_runs_on(open_page):
    """Ein Eintrag bleibt sonst auf einer Seite. Ist er höher als eine Seite, geht er auf der nächsten weiter."""
    jobs = many(3)
    mine = {j.url: {"s": "gemerkt", "n": "Notiz mit vielen Wörtern. " * 400 if i == 1 else "", "t": j.title, "e": j.employer, "at": "2026-12-20"} for i, j in enumerate(jobs)}
    page = open_page(jobs, before=OPEN + stored(mine=mine))
    page.click("#mine-button")
    pdf = save_pdf(page)
    assert len(pdf.pages) > 2 and names(pdf) == [j.title for j in jobs]
    assert all(MARGIN / 2 <= p["y"] <= A4[1] - MARGIN for p in pieces(pdf))
    assert text_of(pdf).count("Notiz mit") >= 400 and "gemerkt " not in text_of(pdf).replace("gemerkte", "")


def test_the_heading_says_what_was_chosen(open_page):
    jobs = many(3) + [job("Dozent DaF", areas=["daf"], country="Deutschland")]
    page = open_page(jobs, before=OPEN + stored(filter={"v": 4, "without": ["DaF/DaZ"], "enough": True, "notemp": True}))
    page.fill("#search", "lektor")
    text = text_of(save_pdf(page))
    assert "Linguistik & DaF/DaZ 3 Stellen Reihenfolge: Fristen der nächsten 14 Tage zuerst, dann nach Passung" in text
    assert "Filter: ohne DaF/DaZ, nur Stellen, für die Abschluss und Nachweise reichen, Vertrag ohne Zeitarbeit, Suche „lektor“" in text
    page.evaluate("ui.menu.open = false")
    page.locator(".job .hide").first.click()
    page.click("#hidden-button")
    text = text_of(save_pdf(page))
    assert "Aussortierte Stellen 1 Stelle, Linguistik & DaF/DaZ" in text and "Passt gut" not in text


def test_every_ad_of_a_job_is_linked(open_page):
    """Dieselbe Stelle in mehreren Orten: vorn steht die Anzeige, die am nächsten liegt, die anderen folgen unter "Auch bei"."""
    j = job("Lektor", areas=["editorial"], country="Deutschland", place="Kiel", source="StepStone")
    j.geo, j.city_de = (54.32, 10.13), "Kiel"
    j.others = [{"source": "Indeed", "url": "https://example.org/esslingen", "place": "Esslingen, Deutschland", "geo": [48.74, 9.31]}]
    pdf = save_pdf(open_page([j], before=OPEN))
    assert [url for _, url, _ in links(pdf)] == [j.url, j.url, "https://example.org/esslingen"] and "Auch bei Indeed (Esslingen)" in text_of(pdf)
    pdf = save_pdf(open_page([j], before=OPEN + stored(filter={"v": 4, "where": [{**STUTTGART, "km": "first"}]})))
    assert [url for _, url, _ in links(pdf)] == ["https://example.org/esslingen"] * 2 + [j.url] and "Auch bei StepStone (Kiel)" in text_of(pdf)


def test_the_foot_leads_back_to_the_same_list(open_page):
    """Unten auf jeder Seite stehen Stand und Adresse. Der Link öffnet die Liste mit denselben Filtern."""
    page = open_page(many(12), before=OPEN)
    html, site = page.content(), "https://seite.example/hss_job_finder/"
    online = page.context.new_page()
    online.route("**/*", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.url.startswith(site) else r.abort())
    online.goto(site + "#field=ling&q=lektor")
    online.evaluate("showPoor = true; render()")
    pdf = save_pdf(online)
    assert len(pdf.pages) == 2 and [url for _, url, _ in links(pdf) if url.startswith(site)] == [site + "#field=ling&q=lektor"] * 2
    assert text_of(pdf).count("seite.example/hss_job_finder") == 2 and text_of(pdf).count("HSS Job Finder, Stand ") == 2


def test_pay_breaks_between_amount_and_unit(open_page):
    j = job("Lektor", areas=["editorial"], country="Deutschland", salary="3.500 - 4.900 € brutto pro Monat")
    pdf = save_pdf(open_page([j], before=OPEN))
    amount, unit = (next(p for p in pieces(pdf) if p["text"] == t) for t in ("3.500–4.900 €", "pro Monat"))
    assert amount["x"] == unit["x"] and amount["y"] > unit["y"]


def test_no_job_no_pdf(open_page):
    page = open_page(many(2), before=OPEN)
    page.fill("#search", "gibtesnicht")
    page.evaluate("ui.menu.open = true")
    assert page.locator('[data-act="pdf"]').is_disabled()


def test_the_own_place_stays_out_of_the_file(open_page):
    """Ein PDF gibt man weiter. Der eigene Ort steht dort so wenig wie im Link."""
    near = job("Lektor nah", areas=["editorial"], country="Deutschland", place="Esslingen")
    near.geo = (48.74, 9.31)
    for own in ({**STUTTGART, "km": "first"}, {**STUTTGART, "km": 25, "own": True}):
        page = open_page([near], before=OPEN + stored(filter={"v": 4, "where": [own]}))
        assert page.input_value("#where") == "Stuttgart"
        pdf = save_pdf(page)
        assert "Esslingen" in text_of(pdf) and "tuttgart" not in text_of(pdf) + str(links(pdf)) and " km" not in text_of(pdf).replace("25 km", "")
        assert ("Reihenfolge: nahe Stellen zuerst, dann Fristen der nächsten 14 Tage, dann nach Passung" in text_of(pdf)) == (own["km"] == "first")
    page = open_page([near], before=OPEN + stored(filter={"v": 4, "where": [{**STUTTGART, "km": 25}]}))
    assert "Stuttgart (DE) +25 km" in text_of(save_pdf(page))


def test_letters_beyond_german(open_page):
    """Polnisch, Rumänisch, Griechisch und Kyrillisch stehen richtig da, Emojis fallen weg."""
    titles = {"Lektor języka niemieckiego w Łodzi": "Lektor języka niemieckiego w Łodzi", "Lehrkraft in Brașov (Kronstadt)": "Lehrkraft in Brașov (Kronstadt)",
              "Deutschlehrer Αθήνα": "Deutschlehrer Αθήνα", "Учитель немецкого": "Учитель немецкого", "Giáo viên tiếng Đức": "Giáo viên tiếng Đức",
              "Lehrkraft fu\u0308r DaF \U0001F9D1\u200d\U0001F3EB": "Lehrkraft für DaF", "Ａssistent\u2011in": "Assistent‐in", "ドイツ語講師": "Titel siehe Anzeige"}
    page = open_page([job(t, areas=["daf"], country="Deutschland") for t in titles], before=OPEN)
    found = "|".join(p["text"] for p in pieces(save_pdf(page)))
    # Buchstaben, die eine Schrift nicht hat, kommen als eigenes Stück aus der anderen
    assert all(t in found.replace("|", "") for t in titles.values()), found


def test_odd_addresses_survive(open_page):
    """Klammern, Umlaute und Leerzeichen in der Adresse: Der Link im PDF ist derselbe, den der Browser öffnet."""
    urls = ["https://example.org/stelle_(m_w_d).html?a=\\b", "https://example.org/für lehrkräfte.pdf", "https://münchen.example/a?b=c&d=ä#oben"]
    jobs = many(3)
    for j, url in zip(jobs, urls):
        j.url = url
    page = open_page(jobs, before=OPEN)
    wanted = page.evaluate("urls => urls.map(u => new URL(u).href)", urls)
    found = {url for _, url, _ in links(save_pdf(page))}
    assert set(wanted) <= found and all(u.isascii() for u in found)


def test_long_entries_stay_whole_and_inside_the_page(open_page):
    """Lange Titel brechen um, kein Eintrag wird auf zwei Seiten verteilt, nichts ragt über den Rand oder liegt übereinander."""
    long = [job(f"Lektor {i:03} " + "Wissenschaftliche Mitarbeiterin oder wissenschaftlicher Mitarbeiter (m/w/d) im Sprachenzentrum " * (i % 3 + 1) + "Donaudampfschifffahrtsgesellschaftskapitänsausbildungsprogrammkoordination" * (i % 2),
                areas=["daf", "linguistics", "editorial"], country="Deutschland", employer="Zentrum für Schlüsselqualifikationen der Christian-Albrechts-Universität zu Kiel, Bereich Deutsch als Fremdsprache",
                requirements=["Hochschulabschluss", "BAMF-Zulassung", "DaF/DaZ-Qualifikation", "Unterrichtserfahrung", "Führungserfahrung"], salary="Entgeltgruppe 13 nach dem Tarifvertrag der Länder") for i in range(40)]
    for j in long:
        j.url += "/" + "sehr-lange-adresse-" * 12
        j.others = [{"source": f"Quelle {n}", "url": f"{j.url}?{n}", "place": "Frankfurt am Main"} for n in range(6)]
    pdf = save_pdf(open_page(long, before=OPEN))
    found = pieces(pdf)
    assert len(pdf.pages) > 4 and all(p["x"] >= MARGIN and p["right"] <= A4[0] - MARGIN and MARGIN / 2 <= p["y"] <= A4[1] - MARGIN / 2 for p in found)
    titles = [p for p in found if re.match(r"Lektor \d", p["text"])]
    assert len(titles) == 40
    for j in long:  # Titel und Adresse auf derselben Seite
        assert len({number for number, url, _ in links(pdf) if url.split("?")[0] == j.url}) == 1
    for number in range(1, len(pdf.pages) + 1):  # keine zwei Stücke übereinander
        here = [p for p in found if p["page"] == number]
        for i, a in enumerate(here):
            assert not [b["text"] for b in here[i + 1:] if abs(a["y"] - b["y"]) < min(a["size"], b["size"]) * .7 and a["x"] < b["right"] - .5 and b["x"] < a["right"] - .5], a["text"]
    assert f"Seite 1 von {len(pdf.pages)}" in text_of(pdf) and f"Seite {len(pdf.pages)} von {len(pdf.pages)}" in text_of(pdf)


def test_the_file_brings_its_fonts(open_page):
    """Die Schriften stecken in der Datei, damit sie überall gleich aussieht. Ihre Lizenz liegt daneben im Projekt."""
    pdf = save_pdf(open_page(many(1), before=OPEN))
    fonts = pdf.pages[0]["/Resources"]["/Font"]
    assert fonts and all(f["/DescendantFonts"][0]["/FontDescriptor"]["/FontFile2"].get_data()[:4] == b"\0\1\0\0" for f in fonts.values())
    assert pdf.metadata.title == "HSS Job Finder: Linguistik & DaF/DaZ, 1 Stelle" and pdf.trailer["/Root"]["/Lang"] == "de-DE"
    assert not re.search(rb"NaN|undefined|null", pdf.pages[0].get_contents().get_data())  # jede Farbe und jedes Maß ist eine Zahl
    folder = Path(report.__file__).with_name("page") / "fonts"
    assert "SIL OPEN FONT LICENSE" in (folder / "OFL.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("width", [390, 1000, 1400])
def test_the_pdf_button_fits_the_menu(open_page, width):
    page = open_page(many(2), width=width, before=OPEN)
    page.evaluate("document.getElementById('filter-box').open = false")
    page.click("#more-menu > summary")
    button, count, panel = (page.locator(x).bounding_box() for x in ('[data-act="pdf"]', "#pdf-count", ".menu-panel"))
    assert button["x"] + button["width"] <= count["x"] + 1 and count["x"] + count["width"] <= panel["x"] + panel["width"]
    assert abs(button["y"] + button["height"] / 2 - count["y"] - count["height"] / 2) < 2
