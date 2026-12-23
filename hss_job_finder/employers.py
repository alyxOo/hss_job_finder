"""Arbeitgeberbewertungen aus employers.yaml (von Hand gepflegt, Werte von kununu mit Abrufdatum)."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml


@lru_cache(maxsize=1)
def _table() -> list[tuple[re.Pattern, dict]]:
    data = yaml.safe_load(Path(__file__).with_name("employers.yaml").read_text(encoding="utf-8")) or {}
    return [(re.compile(e["match"], re.IGNORECASE), {k: v for k, v in e.items() if k != "match"})
            for e in data.get("employers", [])]


def rating(employer: str) -> dict | None:
    """Bewertung des Arbeitgebers, wenn er in der Liste steht."""
    if not employer:
        return None
    return next((info for pattern, info in _table() if pattern.search(employer)), None)
