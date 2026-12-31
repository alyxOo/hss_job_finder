"""Merkt sich, welche Stellen schon gemeldet wurden."""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from .model import Job


STATE_FILE = "state.json"


def default_data_dir() -> Path:
    """~/.local/share/hss_job_finder"""
    base = Path(os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share"))
    return base / "hss_job_finder"


def load(file_path: Path) -> dict:
    if file_path.exists():
        return json.loads(file_path.read_text(encoding="utf-8"))
    return {}


def save(file_path: Path, state: dict) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = file_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(file_path)


def mark(postings: list[Job], state: dict, today: str | None = None) -> None:
    """Setzt neu und zuerst_gesehen und trägt die Stellen als gesehen ein."""
    today = today or date.today().isoformat()
    seen = state.setdefault("seen", {})
    for s in postings:
        # Gebündelte Stellen: neu nur, wenn keine der Fundstellen schon bekannt war
        key = [s.key] + [w["key"] for w in s.others if w.get("key")]
        known = [seen[k]["first"] for k in key if k in seen]
        s.new = not known
        s.first_seen = min(known) if known else today
        for k in key:
            if k in seen:
                seen[k]["last"] = today
            else:
                seen[k] = {"first": s.first_seen, "last": today, "title": s.title, "source": s.source}


def blocked_today(state: dict, today: date) -> set[str]:
    """Seiten, die heute schon einen Abruf mit HTTP 403 oder 429 abgelehnt haben."""
    entry = state.get("blocked_hosts") or {}
    return set(entry.get("hosts", [])) if entry.get("date") == today.isoformat() else set()


def remember_blocked(state: dict, hosts: Iterable[str], today: date) -> None:
    """Merkt gesperrte Seiten bis zum Ende des Tages. Weitere Läufe am selben Tag fragen sie nicht mehr ab,
    erst der Lauf am nächsten Tag versucht es wieder. So bekommt eine Seite, die nein gesagt hat, nicht bei
    jedem von Hand gestarteten Lauf erneut eine Anfrage."""
    hosts = blocked_today(state, today) | set(hosts)
    if hosts:
        state["blocked_hosts"] = {"date": today.isoformat(), "hosts": sorted(hosts)}
    else:
        state.pop("blocked_hosts", None)


def remember_unreachable(state: dict, hosts: Iterable[str], today: date) -> None:
    """Seiten, zu denen der Lauf keine Verbindung bekam. Das Skript auf dem eigenen Rechner versucht sie (browser.py)."""
    state["unreachable_hosts"] = {"date": today.isoformat(), "hosts": sorted(hosts)}


KEEP_DAYS = 180


KEEP_SORTED_OUT = 30  # Tage, die das Gelesene einer Anzeige bleibt, die nicht auf die Seite kam


def prune(state: dict, today: str | None = None, days: int = KEEP_DAYS) -> None:
    """Vergisst Stellen, die seit `days` Tagen in keinem Lauf mehr vorkamen, samt gelesenem Anzeigentext.
    Taucht so eine Stelle wieder auf, gilt sie als neu.

    Was in Anzeigen stand, die ein Ausschluss gestrichen hat, bleibt KEEP_SORTED_OUT Tage gemerkt. Sonst liest jeder Lauf Hunderte
    davon noch einmal, nur um sie wieder zu streichen."""
    now = date.fromisoformat(today or date.today().isoformat()).toordinal()
    limit = now - days
    seen = state.get("seen") or {}
    gone = [k for k, v in seen.items() if v.get("last") and date.fromisoformat(v["last"]).toordinal() < limit]
    for k in gone:
        del seen[k]
    details = state.get("details") or {}
    for k in [k for k, v in details.items() if k not in seen and now - _ordinal(v.get("date")) > KEEP_SORTED_OUT]:
        del details[k]


def _ordinal(day: str | None) -> int:
    try:
        return date.fromisoformat(day or "").toordinal()
    except ValueError:
        return 0


# ---------- Ersatz, wenn eine Quelle ausfällt ----------
FALLBACK_DAYS = 7
STORED_FIELDS = ("source", "title", "url", "employer", "place", "country", "date_text", "context", "trusted", "require_job_word",
                 "preset_area", "ad_language", "salary", "work", "remote", "start", "term_end", "term_months", "field", "still_listed", "sites",
                 "reused_url")


def remember_or_replace(state: dict, name: str, postings: list[Job], failed: bool,
                         days: int = FALLBACK_DAYS, today: date | None = None) -> list[Job]:
    """Speichert die Stellen einer Quelle nach einem erfolgreichen Abruf. Ist die Quelle ausgefallen,
    kommen die Stellen vom letzten erfolgreichen Lauf zurück, höchstens `tage` alt."""
    today = today or date.today()
    store = state.setdefault("last_results", {})
    # Einträge gestrichener Quellen (oder zu alte) aufräumen, sie würden nie mehr genutzt
    for old_name in [k for k, v in store.items()
                     if k != name and (today - date.fromisoformat(v.get("date", "1970-01-01"))).days > days]:
        del store[old_name]
    if postings and not failed:
        store[name] = {"date": today.isoformat(),
                          "jobs": [{f: getattr(s, f) for f in STORED_FIELDS} for s in postings[:400]
                                      if not s.always_show]}
        return postings
    old = store.get(name)
    if not failed or not old or (today - date.fromisoformat(old["date"])).days > days:
        return postings
    fallback = [Job(**entry_cfg) for entry_cfg in old["jobs"]]
    for s in fallback:
        s.from_run = old["date"]
    logging.info("%s ausgefallen, nutze %d Stellen vom %s", name, len(fallback), old["date"])
    return postings + fallback


def had_jobs(state: dict, name: str, days: int, at_least: int = 5) -> bool:
    """Lieferte die Quelle vor Kurzem noch mehrere Stellen? Dass alle auf einmal verschwinden, ist dann ein Fehler."""
    old = (state.get("last_results") or {}).get(name)
    return bool(old) and len(old["jobs"]) >= at_least and (date.today() - date.fromisoformat(old["date"])).days <= days


LONG_LIST = 30  # ab so vielen Einträgen fällt auf, wenn nur noch ein Drittel kommt
SHORT_DAYS = 3  # so viele Tage lang gilt eine plötzlich kurze Liste als Störung, danach gilt sie


def fell_short(state: dict, name: str, number: int, today: date | None = None) -> str:
    """Eine lange Liste, von der plötzlich weniger als ein Drittel kommt, hat nur ihre erste Seite gezeigt (GoodJobs am 31.12.2026: 20 statt
    75, eine Viertelstunde später wieder alle). Gibt den Hinweis für das Log zurück, leer, wenn die Zahl stimmen kann."""
    entry = (state.get("sources") or {}).get(name, {})
    before = entry.get("jobs", 0)
    if before < LONG_LIST or number * 3 >= before or ((today or date.today()) - date.fromisoformat(entry["read"])).days > SHORT_DAYS:
        return ""
    return f"nur {number} statt zuletzt {before} Einträge"


# ---------- Stand jeder Quelle ----------
FAILING_DAYS = 3  # ab so vielen Tagen ohne Antwort nennt der Überblick eine Quelle
EMPTY_DAYS = 30  # ab so vielen Tagen ohne einen einzigen Eintrag: Vielleicht hat sich der Aufbau der Seite geändert
FORGET_DAYS = 60  # gestrichene Quellen


def note_source(state: dict, name: str, jobs: int, error: str, today: date | None = None) -> None:
    """Merkt je Quelle, wann sie zuletzt gelesen wurde und wie viele Einträge kamen, seit wann sie nicht erreichbar (since)
    oder leer (empty) ist."""
    day = (today or date.today()).isoformat()
    entry = state.setdefault("sources", {}).setdefault(name, {})
    entry["tried"] = day
    if error:
        entry.setdefault("since", day)
        entry["error"] = error
        return
    for key in ("since", "error"):
        entry.pop(key, None)
    entry.update(read=day, jobs=jobs)
    if jobs:
        entry.pop("empty", None)
    else:
        entry.setdefault("empty", day)


def failing_since(state: dict, name: str, today: date | None = None) -> str:
    """", seit 02.12.2026" für eine Quelle, die nicht erst seit heute ausfällt, sonst leer."""
    since = (state.get("sources") or {}).get(name, {}).get("since", "")
    return f", seit {german_day(since)}" if since and since != (today or date.today()).isoformat() else ""


def german_day(iso: str) -> str:
    return ".".join(reversed(iso.split("-")))


def source_overview(state: dict, today: date | None = None) -> list[str]:
    """Zeilen für das Log: wie viele Quellen antworten und welche seit Tagen ausfallen oder seit Wochen leer sind. Vergisst
    nebenbei Quellen, die niemand mehr abfragt."""
    today = today or date.today()

    def age(day: str) -> int:
        return (today - date.fromisoformat(day)).days
    store = state["sources"] = {n: e for n, e in (state.get("sources") or {}).items() if age(e["tried"]) <= FORGET_DAYS}
    # Umbenannte und gestrichene Quellen bleiben bis FORGET_DAYS gemerkt, zählen aber nicht mehr
    latest = max((e["tried"] for e in store.values()), default="")
    asked = {n: e for n, e in store.items() if e["tried"] == latest}
    failing = {n: e for n, e in asked.items() if e.get("since")}
    lines = [f"Quellen: {len(asked)} abgefragt, {len(failing)} nicht erreichbar"]
    lines += [f"seit {german_day(e['since'])} nicht erreichbar: {n}, {e.get('error', '')}" for n, e in sorted(failing.items(), key=lambda x: x[1]["since"])
              if age(e["since"]) >= FAILING_DAYS]
    lines += [f"seit {german_day(e['empty'])} leer: {n}" for n, e in sorted(asked.items(), key=lambda x: x[1].get("empty", ""))
              if e.get("empty") and not e.get("since") and age(e["empty"]) >= EMPTY_DAYS]
    return lines
