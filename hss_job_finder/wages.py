"""Durchschnittlicher Monatslohn je Land, damit die Gehaltssortierung das lokale Lohnniveau berücksichtigt.

Quelle ist ILOSTAT, die Datenbank der Internationalen Arbeitsorganisation: "Average monthly earnings of employees by
sex and currency" (EAR_EMTA_SEX_CUR_NB_A), Bruttomonatslohn der Beschäftigten, alle Geschlechter, in US-Dollar zum
Wechselkurs. Die Werte stammen aus nationalen Erhebungen und sind nur grob vergleichbar. Je Land gilt das neueste Jahr,
bei mehreren Quellen im selben Jahr deren Mittel. Abgerufen wird höchstens alle 30 Tage, sonst gelten die Werte aus dem
Merkzettel.
"""
from __future__ import annotations

import csv
import io
import logging
from datetime import date

from .countries import COUNTRIES

log = logging.getLogger(__name__)
URL = "https://rplumber.ilo.org/data/indicator/?id=EAR_EMTA_SEX_CUR_NB_A&format=.csv"
REFRESH_DAYS = 30
# ISO-Alpha-3 (ILOSTAT) zu Alpha-2 (Seite): die Tabelle der Länder führt das Alpha-3-Kürzel unter den Schreibweisen
ALPHA2 = {n: cc for cc, _, names in COUNTRIES for n in names if len(n) == 3 and n.isupper()}


def parse(text: str) -> dict:
    found: dict[str, dict[int, list[float]]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        cc = ALPHA2.get(row.get("ref_area", ""))
        if not cc or row.get("sex") != "SEX_T" or row.get("classif1") != "CUR_TYPE_USD":
            continue
        try:
            year, value = int(row["time"][:4]), float(row["obs_value"])
        except (KeyError, ValueError):
            continue
        if value > 0:
            found.setdefault(cc, {}).setdefault(year, []).append(value)
    out = {}
    for cc, years in found.items():
        year = max(years)
        out[cc] = {"usd": round(sum(years[year]) / len(years[year]), 2), "year": year}
    return out


def fetch(net, state: dict, today: str | None = None) -> dict:
    today = today or date.today().isoformat()
    kept = state.get("wages") or {}
    if kept.get("fetched") and (date.fromisoformat(today) - date.fromisoformat(kept["fetched"])).days < REFRESH_DAYS:
        return kept
    try:
        values = parse(net.text(URL, timeout=120))
        if values:
            state["wages"] = {"fetched": today, "source": "ILOSTAT", "values": values}
            return state["wages"]
    except Exception as e:  # noqa: BLE001  ohne Löhne sortiert die Seite nach dem Betrag allein
        log.info("Durchschnittslöhne nicht abrufbar: %s", e)
    return kept
