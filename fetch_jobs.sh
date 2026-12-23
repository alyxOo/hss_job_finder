#!/usr/bin/env bash
# Liest im eigenen Chrome die Seiten, die der Lauf auf GitHub nicht abrufen kann: Goethe und DAAD sowie alle
# Einträge mit browser_only in config.yaml (baito, Glassdoor, service.bund.de, stellenanzeigen.de, Hueber,
# Apotheker Verlag), dazu die gesperrten Seiten der Kulturgeographie in Berlin (Punkt 5). Das Hochladen erledigt hss_job_finder_browser selbst und nennt am Ende die Stellen je Seite.
# Starten: Doppelklick auf "HSS Job Finder abrufen" im Anwendungsmenü oder ./fetch_jobs.sh im Terminal.
# Einmal einrichten:  ./fetch_jobs.sh --install   (legt den Eintrag im Anwendungsmenü an)
set -u
DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
cd "$DIR"


finish() { echo; read -r -p "Fertig. Eingabetaste schließt das Fenster. " _; exit "${1:-0}"; }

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

# Ohne Optionen fragt das Skript, welche Quellen gelesen werden (Enter = alle). Mit Optionen (etwa --only daad) nicht.
if [ "$#" -eq 0 ] && [ -t 0 ]; then
  echo
  echo "Welche Quellen sollen gelesen werden?"
  echo "  1  Goethe-Institut (zentrale Seite, Länder, Institute; dauert etwa 40 Minuten)"
  echo "  2  DAAD"
  echo "  3  KULTweet"
  echo "  4  übrige Seiten (baito, Glassdoor, Hueber, Klett Sprachen, service.bund.de, stellenanzeigen.de ...)"
  echo "  5  Kulturgeographie Berlin (Berliner Karriereportal, Glassdoor, service.bund.de, stellenanzeigen.de, baito)"
  read -r -p "Nummern, z. B. 234 oder 2 3 4 5. Enter = alle: " choice
  only=""
  # Jede Ziffer zählt einzeln, Leerzeichen oder Kommas sind egal: "234", "2 3 4" und "2,3,4" sind dasselbe
  for n in $(printf '%s' "$choice" | grep -o '[^[:space:],]'); do
    case "$n" in
      1) name=goethe ;;
      2) name=daad ;;
      3) name=kultweet ;;
      4) name=pages ;;
      5) name=geo ;;
      *) echo "Unbekannte Nummer: $n (wird übergangen)"; continue ;;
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
LOG="$DIR/last_run.log"
echo "Lauf vom $(date '+%d.%m.%Y %H:%M'), Quellen: ${*:-alle}" > "$LOG"
PYTHONUNBUFFERED=1 hss_job_finder_browser --config config.yaml "$@" 2>&1 | tee -a "$LOG"
if [ "${PIPESTATUS[0]}" -ne 0 ]; then echo "Das Lesen ist abgebrochen. Die Ausgabe steht in last_run.log." | tee -a "$LOG"; finish 1; fi
echo "Lauf beendet $(date '+%H:%M')" >> "$LOG"

finish 0
