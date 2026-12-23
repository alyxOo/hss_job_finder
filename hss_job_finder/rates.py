"""Wechselkurse für die Umrechnung der Gehaltsangaben im Bericht.

Quelle sind die Referenzkurse der Europäischen Zentralbank, werktags gegen 16 Uhr
aktualisiert: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml
Die Kurse gelten je 1 Euro. Klappt der Abruf nicht, nimmt das Tool die zuletzt
gespeicherten Kurse aus dem Merkzettel.
"""
from __future__ import annotations

import logging
import re

from .net import Net

log = logging.getLogger(__name__)
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


def parse(xml: str) -> dict:
    date_text = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml)
    rates = {w: float(k) for w, k in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)['\"]", xml)}
    if not date_text or not rates:
        return {}
    rates["EUR"] = 1.0
    return {"date": date_text.group(1), "rates": rates, "source": "EZB"}


def fetch(net: Net, state: dict) -> dict:
    try:
        new = parse(net.text(ECB))
        if new:
            state["rates"] = new
            return new
    except Exception as e:  # noqa: BLE001  ohne Kurse gibt es nur keine Umrechnung
        log.info("Wechselkurse nicht abrufbar: %s", e)
    return state.get("rates", {})
