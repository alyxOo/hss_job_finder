"""robots.txt nach dem Standard (RFC 9309): Von allen passenden Regeln zählt die längste, * steht für beliebige Zeichen, $ für das Ende.

Das Modul der Standardbibliothek nimmt die erste passende Regel und kennt weder * noch $. Bei den Bewerbungsportalen von hr4you
("Disallow: /", dahinter "Allow: /job/view") hielt es alles für verboten, bei "Disallow: /*?page=" alles für erlaubt.
"""
from __future__ import annotations

import re
from urllib.parse import unquote, urlsplit

NAME = "hss_job_finder"
NOTHING_ALLOWED = "User-agent: *\nDisallow: /"


class Robots:
    def __init__(self, text: str):
        self.unknown = text == NOTHING_ALLOWED  # die robots.txt ließ sich nicht abrufen
        groups: dict[str, list[tuple[bool, str]]] = {}
        agents: list[str] = []
        in_rules = False
        for line in text.splitlines():
            key, _, value = line.split("#")[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                agents = [value.lower()] if in_rules else [*agents, value.lower()]
                in_rules = False
            elif key in ("allow", "disallow"):
                in_rules = True
                for agent in agents if value else ():  # "Disallow:" ohne Adresse verbietet nichts
                    groups.setdefault(agent, []).append((key == "allow", unquote(value)))
        self.rules = groups.get(NAME, groups.get("*", []))

    def allows(self, url: str) -> bool:
        parts = urlsplit(url)
        path = unquote((parts.path or "/") + (f"?{parts.query}" if parts.query else ""))
        fitting = [(len(rule), allow) for allow, rule in self.rules if re.match(_pattern(rule), path)]
        return max(fitting)[1] if fitting else True  # bei gleicher Länge gilt die Erlaubnis


def _pattern(rule: str) -> str:
    end = "$" if rule.endswith("$") else ""
    return ".*".join(map(re.escape, rule.removesuffix("$").split("*"))) + end
