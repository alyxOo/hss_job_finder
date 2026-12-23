#!/usr/bin/env bash
# Liest im eigenen Chrome die Seiten, die der Lauf auf GitHub nicht abrufen kann: Goethe und DAAD sowie alle
# Einträge mit browser_only in config.yaml (baito, Glassdoor, service.bund.de, stellenanzeigen.de, Hueber,
# Apotheker Verlag, Bundesnachrichtendienst, LKA NRW), dazu die gesperrten Seiten der Kulturgeographie in Berlin (Punkt 5) und
# alles, was GitHub zuletzt nicht abrufen konnte (etwa EURES, EU Careers, jobs.ch). Das Hochladen erledigt
# hss_job_finder_browser selbst und nennt am Ende die Stellen je Seite.
#
#   ./fetch_jobs.sh                  von Hand starten, fragt nach den Quellen und bietet den täglichen Start an (t)
#   ./fetch_jobs.sh --daily          ab jetzt jeden Tag um 12:30 Uhr von selbst, ohne Fragen
#   ./fetch_jobs.sh --daily 18:00    dasselbe zu einer anderen Uhrzeit
#   ./fetch_jobs.sh --daily off      wieder ausschalten
#   ./fetch_jobs.sh --install        legt einen Eintrag im Anwendungsmenü an
set -u
DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
cd "$DIR"

# --auto: der tägliche Start von selbst. Niemand sieht zu, deshalb keine Fragen und am Ende kein Warten auf eine Taste.
AUTO=""
if [ "${1:-}" = "--auto" ]; then AUTO=1; fi
finish() {
  release  # wer das Fenster offen lässt, hält den täglichen Start nicht auf
  if [ -z "$AUTO" ]; then echo; read -r -p "Fertig. Eingabetaste schließt das Fenster. " _; fi
  exit "${1:-0}"
}

# Nur ein Lauf zur Zeit, sonst lesen der tägliche und ein von Hand gestarteter dieselben Seiten doppelt
RUNNING="${XDG_RUNTIME_DIR:-/tmp}/hss_job_finder_fetch.pid"
claim() {
  local other
  other="$(cat "$RUNNING" 2>/dev/null)"
  if [ -n "$other" ] && [ "$other" != "$$" ] && grep -qa fetch_jobs "/proc/$other/cmdline" 2>/dev/null; then
    echo "Es läuft schon ein Abruf."
    finish 0
  fi
  echo "$$" > "$RUNNING"
}
release() { if [ "$(cat "$RUNNING" 2>/dev/null)" = "$$" ]; then rm -f "$RUNNING"; fi; }

# Täglicher Start über systemd. War der Rechner um die Uhrzeit aus, startet der Lauf nach dem nächsten Anmelden.
UNIT="hss_job_finder_fetch"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
has_systemd() { systemctl --user show-environment >/dev/null 2>&1; }
daily_time() {  # die eingestellte Uhrzeit, leer ohne täglichen Start
  if [ -f "$UNITS/$UNIT.timer" ] && systemctl --user is-enabled --quiet "$UNIT.timer" 2>/dev/null; then
    sed -n 's/^OnCalendar=\*-\*-\* \(.*\):00$/\1/p' "$UNITS/$UNIT.timer"
  fi
}
daily_off() {
  systemctl --user disable --now "$UNIT.timer" >/dev/null 2>&1
  rm -f "$UNITS/$UNIT.timer" "$UNITS/$UNIT.service"
  systemctl --user daemon-reload
  echo "Der tägliche Start ist ausgeschaltet."
}
daily_on() {  # 1: Einrichten fehlgeschlagen, 2: keine Uhrzeit
  local at="$1"
  if ! printf '%s' "$at" | grep -Eq '^([01]?[0-9]|2[0-3]):[0-5][0-9]$'; then
    echo "Uhrzeit bitte so: 18:00. Ausschalten mit: aus"
    return 2
  fi
  mkdir -p "$UNITS"
  cat > "$UNITS/$UNIT.service" <<SERVICE
[Unit]
Description=HSS Job Finder: Stellenseiten lesen, die GitHub nicht abrufen kann

[Service]
Type=oneshot
ExecStart="$DIR/fetch_jobs.sh" --auto
TimeoutStartSec=4h
SERVICE
  cat > "$UNITS/$UNIT.timer" <<TIMER
[Unit]
Description=HSS Job Finder jeden Tag um $at Uhr

[Timer]
OnCalendar=*-*-* $at:00
Persistent=true

[Install]
WantedBy=timers.target
TIMER
  # restart statt enable --now: startet auch einen schon laufenden Timer neu, damit eine geänderte Uhrzeit gleich gilt
  { systemctl --user daemon-reload && systemctl --user enable "$UNIT.timer" && systemctl --user restart "$UNIT.timer"; } >/dev/null 2>&1 \
    || { echo "Einrichten fehlgeschlagen."; return 1; }
  echo "Eingerichtet: Der HSS Job Finder liest ab jetzt jeden Tag um $at Uhr die gesperrten Seiten und lädt die Stellen hoch."
  echo "Dabei öffnet sich ein verkleinertes Chrome-Fenster, das du offen lässt. Was gelesen wurde, steht in last_run.log."
  echo "Hast du an einem Tag schon alles von Hand gelesen, fällt er aus."
  echo "Ändern oder ausschalten: ./fetch_jobs.sh starten und t wählen, oder ./fetch_jobs.sh --daily off"
}
if [ "${1:-}" = "--daily" ]; then
  if ! has_systemd; then
    echo "Der tägliche Start braucht Linux mit systemd. Hier geht nur der Start von Hand: ./fetch_jobs.sh"
    exit 1
  fi
  case "${2:-12:30}" in
    off|aus) daily_off ;;
    *) daily_on "${2:-12:30}" || exit 1 ;;
  esac
  exit 0
fi

LOG="$DIR/last_run.log"
if [ -n "$AUTO" ] && [ -z "${HSS_JOB_FINDER_UPDATED:-}" ]; then
  # Heute schon gelesen, etwa von Hand: Ein zweiter Lauf brächte nur eine Sperre bei Goethe
  if grep -Eq "^Lauf vom $(date '+%d.%m.%Y').*(alle|goethe|--auto)" "$LOG" 2>/dev/null && grep -q "^Lauf beendet" "$LOG"; then
    echo "Täglicher Start um $(date '+%H:%M'): heute schon gelesen, nichts zu tun" >> "$LOG"
    exit 0
  fi
  # Gleich nach dem Anmelden fehlen dem Dienst noch Bildschirm und Netz, bis zu fünf Minuten darauf warten
  for _ in $(seq 60); do
    eval "$(systemctl --user show-environment | grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_SESSION_TYPE|DBUS_SESSION_BUS_ADDRESS|SSH_AUTH_SOCK)=' | sed 's/^/export /')"
    [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && GIT_TERMINAL_PROMPT=0 git ls-remote --quiet origin main >/dev/null 2>&1 && break
    sleep 5
  done
  export GIT_TERMINAL_PROMPT=0  # fehlt die Anmeldung bei GitHub, abbrechen statt auf eine Eingabe warten
fi

claim

# Umbenennung von LingDaFJobs in hss_job_finder (19.12.2026): Merkzettel, Einstellungen und Browserprofil
# an den neuen Ort verschieben, die Adresse von GitHub anpassen. Gelöscht wird dabei nichts.
for pair in "${XDG_DATA_HOME:-$HOME/.local/share}/lingdafjobs:${XDG_DATA_HOME:-$HOME/.local/share}/hss_job_finder" \
            "$HOME/.config/lingdafjobs:$HOME/.config/hss_job_finder" \
            "$HOME/.cache/lingdafjobs-chrome:$HOME/.cache/hss_job_finder_chrome"; do
  old="${pair%%:*}"; new="${pair#*:}"
  if [ -d "$old" ] && [ ! -e "$new" ]; then mv "$old" "$new" && echo "Verschoben: $old -> $new"; fi
done
# Erst umstellen, wenn es das Repository unter dem neuen Namen gibt
if git remote get-url origin 2>/dev/null | grep -qi "lingdafjobs\|lingdaf_jobs" \
   && git ls-remote --quiet https://github.com/alyxOo/hss_job_finder.git main >/dev/null 2>&1; then
  git remote set-url origin https://github.com/alyxOo/hss_job_finder.git
fi

# Ubuntu lässt pip nicht ins System-Python installieren, deshalb eine eigene Python-Umgebung. Sie liegt außerhalb
# des Projektordners im Cache-Ordner des Benutzers (~/.cache/hss_job_finder/venv) und bleibt über Neustarts erhalten.
VENV="${XDG_CACHE_HOME:-$HOME/.cache}/hss_job_finder/venv"
export PYTHONDONTWRITEBYTECODE=1  # keine __pycache__-Ordner im Projekt
if [ ! -x "$VENV/bin/python" ]; then
  echo "Richte die Python-Umgebung ein (nur beim ersten Mal) ..."
  mkdir -p "$(dirname "$VENV")"
  python3 -m venv "$VENV" || { echo "Das Paket python3-venv fehlt: sudo apt install python3-venv"; finish 1; }
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"
# Frühere Fassungen legten die Umgebung im Projektordner an. Die wird nicht mehr gebraucht.
if [ -d "$DIR/.venv" ] && [ -f "$DIR/.venv/pyvenv.cfg" ]; then
  rm -rf "$DIR/.venv" && echo "Den alten Ordner .venv im Projekt gelöscht, die Umgebung liegt jetzt unter $VENV."
fi

# Neuester Stand von GitHub. Die Historie dort wird neu geschrieben, deshalb kein git pull, sondern holen und
# auf den Stand von GitHub setzen. Eigene Änderungen an Projektdateien landen vorher im Git-Stash (git stash list).
# Danach startet das Skript sich einmal neu, damit es nicht mit einer halb ersetzten Fassung von sich selbst weiterläuft.
if [ -z "${HSS_JOB_FINDER_UPDATED:-}" ]; then
  echo "Hole den aktuellen Stand ..."
  if git fetch --quiet origin main; then
    if ! git diff --quiet || ! git diff --cached --quiet; then
      git stash push --quiet -m "lokale Änderungen vor dem Update $(date '+%d.%m.%Y %H:%M')" \
        && echo "Eigene Änderungen an Projektdateien liegen im Git-Stash (git stash list)."
    fi
    git reset --quiet --hard origin/main
    export HSS_JOB_FINDER_UPDATED=1
    exec "$DIR/fetch_jobs.sh" "$@"
  else
    echo "Abruf von GitHub fehlgeschlagen, weiter mit dem vorhandenen Stand."
  fi
fi
# Einrichten erst nach dem Update, damit der Menüeintrag den aktuellen Namen bekommt
if [ "${1:-}" = "--install" ]; then
  APPS="$HOME/.local/share/applications"
  mkdir -p "$APPS"
  # Einträge unter früheren Namen (lingdafjobs-abrufen, lingdafjobs-fetch)
  rm -f "$APPS/lingdafjobs-abrufen.desktop" "$APPS/lingdafjobs-fetch.desktop"
  cat > "$APPS/hss_job_finder_fetch.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=HSS Job Finder abrufen
Comment=Gesperrte Stellenseiten im Browser lesen und die Liste hochladen
Exec="$DIR/fetch_jobs.sh"
Path=$DIR
Terminal=true
Icon=system-search
Categories=Utility;
DESKTOP
  chmod +x "$APPS/hss_job_finder_fetch.desktop"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "Eingerichtet. Im Anwendungsmenü nach \"HSS Job Finder abrufen\" suchen."
  exit 0
fi

pip install --quiet -e ".[browser]" || { echo "Installation fehlgeschlagen."; finish 1; }

# t im Menü: den täglichen Start einschalten, seine Uhrzeit ändern oder ihn ausschalten
ask_daily() {
  local now at
  now="$(daily_time)"
  while :; do
    if [ -n "$now" ]; then
      read -r -p "Neue Uhrzeit, \"aus\" schaltet ihn ab, Enter = $now Uhr bleibt: " at || return
      if [ -z "$at" ]; then return; fi
    else
      read -r -p "Um wie viel Uhr? Enter = 12:30: " at || return
    fi
    case "$at" in
      off|aus) daily_off; return ;;
    esac
    daily_on "${at:-12:30}"
    if [ "$?" -ne 2 ]; then return; fi  # nur nach einer falsch getippten Uhrzeit noch einmal fragen
  done
}

# Ohne Optionen fragt das Skript, welche Quellen gelesen werden (Enter = alle). Mit Optionen (--only daad, --auto) nicht.
if [ "$#" -eq 0 ] && [ -t 0 ]; then
  release  # solange das Menü offen steht, darf der tägliche Start laufen
  only=""
  while :; do
    echo
    echo "Welche Quellen sollen gelesen werden?"
    echo "  1  Goethe-Institut (je Lauf ein Teil der Länder, dauert etwa 10 Minuten)"
    echo "  2  DAAD"
    echo "  3  KULTweet"
    echo "  4  übrige Seiten (baito, Glassdoor, Hueber, Klett Sprachen, BND, LKA NRW, service.bund.de ... und was GitHub nicht abrufen konnte)"
    echo "  5  Kulturgeographie Berlin (Berliner Karriereportal, Glassdoor, service.bund.de, stellenanzeigen.de, baito)"
    keys="Nummern, z. B. 234 oder 2 3 4 5. Enter = alle: "; known="1-5"; help="Bitte nur 1 bis 5."
    if has_systemd; then
      daily="$(daily_time)"
      if [ -n "$daily" ]; then daily="um $daily Uhr"; fi
      echo "  t  täglich von selbst lesen (zurzeit ${daily:-aus})"
      keys="Nummern, z. B. 234 oder 2 3 4 5, mit täglichem Start 12345t. Enter = alle: "; known="1-5tT"; help="Bitte nur 1 bis 5 und t."
    fi
    read -r -p "$keys" choice || { echo; exit 0; }
    # Leerzeichen und Kommas sind egal: "234", "2 3 4" und "2,3,4" sind dasselbe
    choice="$(printf '%s' "$choice" | tr -d '[:space:],')"
    if [ -n "$(printf '%s' "$choice" | tr -d "$known")" ]; then echo "$help"; continue; fi
    numbers="$(printf '%s' "$choice" | tr -d 'tT')"
    if [ "$numbers" != "$choice" ]; then
      # t allein ändert oder beendet den täglichen Start und zeigt danach wieder das Menü. Zusammen mit Nummern stellt es ihn nur
      # an, dann geht es gleich mit dem Lesen weiter
      if [ -z "$numbers" ]; then ask_daily; continue; fi
      if [ -n "$daily" ]; then echo "Der tägliche Start ist schon an, $daily."; else ask_daily; fi
    fi
    break
  done
  claim
  for n in $(printf '%s' "$numbers" | grep -o .); do
    case "$n" in
      1) name=goethe ;;
      2) name=daad ;;
      3) name=kultweet ;;
      4) name=pages ;;
      5) name=geo ;;
    esac
    case ",$only," in *",$name,"*) ;; *) only="$only,$name" ;; esac
  done
  if [ -n "$only" ]; then
    set -- --only "${only#,}"
    echo "Gewählt: ${only#,}"
  fi
fi

echo "Lese die Seiten im Browser ..."
# Die Ausgabe steht zusätzlich in last_run.log im Projektordner, auch wenn das Fenster schon zu ist.
echo "Lauf vom $(date '+%d.%m.%Y %H:%M'), Quellen: ${*:-alle}" > "$LOG"
PYTHONUNBUFFERED=1 hss_job_finder_browser --config config.yaml "$@" 2>&1 | tee -a "$LOG"
if [ "${PIPESTATUS[0]}" -ne 0 ]; then echo "Das Lesen ist abgebrochen. Die Ausgabe steht in last_run.log." | tee -a "$LOG"; finish 1; fi
echo "Lauf beendet $(date '+%H:%M')" >> "$LOG"

finish 0
