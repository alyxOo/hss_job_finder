"""Gemeinsames zum Lesen von HTML-Seiten."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
UNFOLDS = re.compile(r"^accordion(?:-|__?)?(?:title|header|heading|toggle|trigger|button)$", re.I)  # Klasse eines Links, der Text aufklappt
LINK_TEXT = 10  # so lang ist der Text eines Links mindestens, der auf einen Inhalt zeigt und nicht zu einem Suchfeld gehört


def keep_content(soup: BeautifulSoup) -> BeautifulSoup:
    """Formulare, Seitenköpfe und Knöpfe fallen beim Lesen weg, dort stehen Suchfelder und Menüs. Manche Seiten packen aber Inhalt
    hinein: ASP.NET die ganze Seite in ein <form> (VHS Frankfurt, Caritasverbände), Joomla die Liste der Stellen (Komm-Aktiv), die VHS
    Stuttgart alles in ein <header>, viele Volkshochschulen den Titel zum Aufklappen in einen <button>. Dann geht nur die Hülle, der
    Inhalt bleibt. Ein <summary> oder ein Link, der nur den Text darunter aufklappt (TU Dresden), gilt als Überschrift."""
    for el in soup.find_all(["form", "header"]):
        if el.find("main") or (el.name == "form" and (len(el.get_text()) > 0.5 * len((soup.body or soup).get_text())
                                                      or any(len(a.get_text(strip=True)) >= LINK_TEXT for a in el.find_all("a", href=True)))):
            el.unwrap()
    for el in soup.find_all("button"):
        if el.find_parent(HEADINGS) or el.find(HEADINGS):
            el.unwrap()
    for el in soup.find_all("summary"):
        el.name = "div" if el.find(HEADINGS) else "h4"
    for el in soup.select('a[href^="#"]'):
        if any(UNFOLDS.match(name) for name in el.get("class") or []) and not el.find_parent(HEADINGS) and not el.find(HEADINGS):
            el.name, el.attrs = "h4", {}
    return soup
