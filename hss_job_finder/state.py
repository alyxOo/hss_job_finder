"""Merkt sich, welche Stellen schon gemeldet wurden."""
from __future__ import annotations

import json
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


def prune(state: dict, today: str | None = None, days: int = KEEP_DAYS) -> None:
    """Vergisst Stellen, die seit `days` Tagen in keinem Lauf mehr vorkamen, samt gelesenem Anzeigentext.
    Taucht so eine Stelle wieder auf, gilt sie als neu."""
    limit = date.fromisoformat(today or date.today().isoformat()).toordinal() - days
    seen = state.get("seen") or {}
    gone = [k for k, v in seen.items() if v.get("last") and date.fromisoformat(v["last"]).toordinal() < limit]
    for k in gone:
        del seen[k]
    details = state.get("details") or {}
    for k in [k for k in details if k not in seen]:
        del details[k]
