"""Gehalt einordnen (pay.py): Filter "gut bezahlt" und Warnungen bei zu niedriger Bezahlung (Wunsch vom 19.12.2026)."""
from datetime import date

from hss_job_finder import pay
from hss_job_finder.requirements import salary_numbers

RATES = {"rates": {"EUR": 1.0, "CHF": 0.93, "GBP": 0.84}}


def good(salary, country="Deutschland"):
    return pay.good_pay(salary, salary_numbers(salary, country), RATES)


def test_tariff_from_e11_counts():
    assert good("TV-L E 13")
    assert good("Entgeltgruppe 11 TVöD")
    assert good("EG 12 TV-L")
    assert not good("TV-L E 9b")
    assert not good("TVöD E 10")


def test_amounts_count_from_about_4000_a_month():
    assert good("4.200 € pro Monat")
    assert good("52.000 € pro Jahr")
    assert good("60.000 CHF pro Jahr", "Schweiz")
    assert not good("3.100 € pro Monat")
    assert not good("40.000 € pro Jahr")
    assert not good("")


def test_low_fee_for_integration_courses_is_flagged():
    text = "Wir suchen Lehrkräfte für Integrationskurse (BAMF). Honorar 38 € pro UE."
    w = pay.warnings("38 € pro UE", salary_numbers("38 € pro UE"), text, date(2026, 12, 19))
    assert any("42,23" in x for x in w)
    assert not pay.warnings("45 € pro UE", salary_numbers("45 € pro UE"), text, date(2026, 12, 19))
    # Andere Kurse: die Untergrenze des BAMF gilt dort nicht
    assert not pay.warnings("30 € pro UE", salary_numbers("30 € pro UE"), "Sprachschule, Englischkurse", date(2026, 12, 19))


def test_hourly_pay_below_minimum_wage_is_flagged():
    assert any("Mindestlohn" in x for x in pay.warnings("12,50 € pro Stunde", salary_numbers("12,50 € pro Stunde"), "", date(2026, 12, 19)))
    assert not pay.warnings("14 € pro Stunde", salary_numbers("14 € pro Stunde"), "", date(2026, 12, 19))
    # Ab 2027 gilt 14,60 €
    assert pay.warnings("14 € pro Stunde", salary_numbers("14 € pro Stunde"), "", date(2027, 1, 5))


def test_crowd_work_is_flagged():
    w = pay.warnings("", None, "Online Data Analyst (German), task-based, pay per task, freelance", date(2026, 12, 19))
    assert any("Crowd" in x for x in w)


def test_employer_rating_from_the_file():
    from hss_job_finder import employers
    r = employers.rating("Ernst Klett Sprachen GmbH")
    assert r["name"] == "Ernst Klett" and r["score"] == 4.1 and r["reviews"] == 176 and r["url"].startswith("https://www.kununu.com/")
    assert employers.rating("Dürr Dental SE")["score"] == 4.1
    assert employers.rating("Irgendeine GmbH") is None
    assert employers.rating("") is None


def test_rows_carry_pay_class_rating_and_warnings():
    from hss_job_finder import report
    from hss_job_finder.model import Job
    j = Job(source="x", title="Technische Redakteurin", url="u", employer="Robert Bosch GmbH", salary="TV-L E 13",
            place="Stuttgart", country="Deutschland")
    row = report._row(j, {"rates": {"EUR": 1.0}})
    assert row["goodpay"] is True and row["rating"]["name"] == "Robert Bosch" and row["warn"] == []
    k = Job(source="x", title="Online Data Analyst", url="v", context="task-based, pay per task")
    assert report._row(k, {})["warn"]


def test_minimum_wage_only_in_germany_and_not_for_internships():
    """Lauf vom 19.12.2026: französische Stellen und Praktika bekamen die Warnung zum deutschen Mindestlohn."""
    n = salary_numbers("4,35 € pro Stunde")
    assert not pay.warnings("4,35 € pro Stunde", n, "Community Manager H/F", date(2026, 12, 19), country="Frankreich")
    assert not pay.warnings("12 € pro Stunde", salary_numbers("12 € pro Stunde"), "Pflichtpraktikum Marketing", date(2026, 12, 19))
    assert pay.warnings("12 € pro Stunde", salary_numbers("12 € pro Stunde"), "Aushilfe Büro", date(2026, 12, 19), country="Deutschland")


def test_per_task_alone_is_not_crowd_work():
    assert not pay.warnings("", None, "You will own the roadmap per task force and lead the team.", date(2026, 12, 19))
