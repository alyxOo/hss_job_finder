"""Gehalt einordnen: Filter "gut bezahlt" und Warnungen bei zu niedriger Bezahlung (Wunsch vom 19.12.2026).

Grenzen aus der Recherche vom 18.12.2026 (/home/claude/research/careers.md):
- gut bezahlt: Tarif ab E 11 (TV-L, TVöD, TV-H) oder Besoldung ab A 11, sonst rund 4.000 € brutto im Monat
  (48.000 € im Jahr, 25 € in der Stunde). Andere Währungen werden mit den Kursen der EZB umgerechnet.
- Integrations- und Berufssprachkurse: Honoraruntergrenze des BAMF 42,23 € je Unterrichtseinheit (VHS-Factsheet
  03/2026, https://www.volkshochschule.de/themen/integration/index.php.media/51893/2026-03-Factsheet-Finanzierungsluecken-bei-Integrations-und-Berufssprachkursen.pdf).
- Mindestlohn: 13,90 € im Jahr 2026, 14,60 € ab 2027 (https://www.bundesregierung.de/breg-de/aktuelles/mindestlohn-steigt-2391010).
- Crowdarbeit (Bezahlung je Aufgabe): dort gilt kein Mindestlohn, TELUS nennt 1 bis 16,02 € je Stunde.
"""
from __future__ import annotations

import re
from datetime import date

I = re.IGNORECASE

TARIFF_GOOD = re.compile(r"(?:\b(?:E|EG|Entgeltgruppe|Entgeltstufe)\s*[-:.]?\s*(1[1-5])(?!\d))|"
                         r"(?:\b(?:TV-?L|TVöD|TV-?H|TV\s*ÖD)\W{0,3}(?:E\s*)?(1[1-5])(?!\d))|"
                         r"(?:\bA\s?(1[1-6])\b[^\n]{0,20}besoldung|besoldung[^\n]{0,20}\bA\s?(1[1-6])\b)", I)
MONTHLY_GOOD, YEARLY_GOOD, HOURLY_GOOD = 4000, 48000, 25
INTEGRATION_FLOOR = 42.23
INTEGRATION_COURSE = re.compile(r"integrationskurs\w*|berufssprachkurs\w*|\bdeuföv\b|\bbamf\b", I)
CROWD_WORK = re.compile(r"task[- ]based|pay\s+per\s+task|paid\s+per\s+task|crowd\s?work\w*|crowd\s?worker\w*|"
                        r"freier\s+dienstvertrag|bezahlung\s+(?:je|pro)\s+aufgabe", I)


def minimum_wage(day: date) -> float:
    return 14.60 if day.year >= 2027 else 13.90


def _eur(pay: dict | None, rates: dict | None) -> float | None:
    if not pay or not pay.get("von"):
        return None
    table = (rates or {}).get("rates") or {}
    if pay.get("w") == "EUR":
        return pay["von"]
    if pay.get("w") in table and table[pay["w"]]:
        return pay["von"] / table[pay["w"]]
    return None


def good_pay(salary: str, pay: dict | None, rates: dict | None) -> bool:
    """Tarif ab E 11 oder Betrag ab rund 4.000 € im Monat (umgerechnet in Euro)."""
    if salary and TARIFF_GOOD.search(salary):
        return True
    value = _eur(pay, rates)
    if value is None:
        return False
    unit = (pay or {}).get("e")
    if unit == "monat":
        return value >= MONTHLY_GOOD and value < 15000  # 15.000 und mehr ist ein falsch markiertes Jahresgehalt
    if unit == "jahr":
        return value >= YEARLY_GOOD
    if unit == "std":
        return value >= HOURLY_GOOD
    return False


INTERNSHIP = re.compile(r"praktik\w*|intern\b|internship|stage\b|werkstudent\w*|studentische\w*", I)
GERMANY = re.compile(r"^\s*(?:deutschland|germany|de)?\s*$", I)


def warnings(salary: str, pay: dict | None, text: str, today: date | None = None, country: str = "") -> list[str]:
    """Warnungen zur Bezahlung, die auf der Seite bei der Stelle stehen. Der Mindestlohn gilt nur in Deutschland
    und nicht für Praktika und Studentenjobs (Pflichtpraktika sind ausgenommen, Lauf vom 19.12.2026)."""
    today = today or date.today()
    out = []
    value = _eur(pay, {"rates": {"EUR": 1.0}}) if pay and pay.get("w") == "EUR" else None
    unit = (pay or {}).get("e")
    if value is not None and unit == "ue" and value < INTEGRATION_FLOOR and INTEGRATION_COURSE.search(f"{salary}\n{text}"):
        out.append(f"Honorar unter der Untergrenze des BAMF für Integrationskurse (42,23 € je UE)")
    wage = minimum_wage(today)
    if value is not None and unit == "std" and value < wage and GERMANY.match(country or "") \
            and not INTERNSHIP.search(f"{salary}\n{text}"):
        out.append(f"unter dem Mindestlohn ({wage:.2f} € je Stunde)".replace(".", ","))
    if CROWD_WORK.search(f"{salary}\n{text}"):
        out.append("Crowdarbeit mit Bezahlung je Aufgabe, dort gilt kein Mindestlohn")
    return out
