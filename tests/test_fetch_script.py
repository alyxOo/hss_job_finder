"""fetch_jobs.sh: täglicher Start über systemd und das Menü. Das Skript läuft in einem leeren Ordner mit einem nachgemachten
systemctl, das Menü in einem echten Terminal (pty)."""
import os
import pty
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "fetch_jobs.sh"
pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="bash ist nicht installiert")


@pytest.fixture
def run(tmp_path):
    folder, home, tools = tmp_path / "mein projekt", tmp_path / "home", tmp_path / "bin"
    for d in (folder, home, tools):
        d.mkdir()
    shutil.copy(SCRIPT, folder / "fetch_jobs.sh")
    calls = tmp_path / "calls.txt"
    (tools / "systemctl").write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n')
    # Nichts im Test darf ins Netz oder etwas einrichten
    for name in ("git", "python3"):
        (tools / name).write_text(f'#!/bin/sh\necho "{name} $*" >> "{calls}"\nexit 1\n')
    for f in tools.iterdir():
        f.chmod(0o755)
    env = {**os.environ, "HOME": str(home), "PATH": f"{tools}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(tmp_path)}
    for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "HSS_JOB_FINDER_UPDATED"):
        env.pop(k, None)

    def start(*args):
        calls.unlink(missing_ok=True)
        done = subprocess.run(["bash", str(folder / "fetch_jobs.sh"), *args], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return done, calls.read_text().splitlines() if calls.exists() else []
    start.units, start.folder, start.tools = home / ".config" / "systemd" / "user", folder, tools
    start.env, start.calls, start.lock = env, calls, tmp_path / "hss_job_finder_fetch.pid"
    return start


@pytest.fixture
def menu(run):
    """Startet das Skript im Terminal. Python-Umgebung, pip und der Browser sind nachgemacht, der Browser schreibt mit, was er lesen soll."""
    venv = Path(run.env["HOME"]) / ".cache" / "hss_job_finder" / "venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "activate").write_text("")
    for path, text in ((venv / "python", "exit 0"), (run.tools / "pip", "exit 0"),
                       (run.tools / "hss_job_finder_browser", f'echo "browser $*, Sperre: $(cat "{run.lock}")" >> "{run.calls}"')):
        path.write_text(f"#!/bin/sh\n{text}\n")
        path.chmod(0o755)

    class Session:
        def __init__(self):
            run.calls.unlink(missing_ok=True)
            self.keys, inside = pty.openpty()
            self.log = run.folder / "screen.txt"
            self.process = subprocess.Popen(["bash", str(run.folder / "fetch_jobs.sh")], env=run.env, stdin=inside,
                                            stdout=self.log.open("w"), stderr=subprocess.STDOUT)
            os.close(inside)

        def wait_for(self, text, times=1):
            for _ in range(200):
                if self.screen().count(text) >= times:
                    return
                time.sleep(0.05)
            raise AssertionError(f"{text!r} fehlt in:\n{self.screen()}")

        def screen(self):
            return self.log.read_text()

        def type(self, *answers):
            for answer in answers:
                os.write(self.keys, f"{answer}\n".encode())

        def close(self):
            self.type("")
            self.process.wait(timeout=20)
            os.close(self.keys)

        def read(self):
            """Was der Browser lesen sollte."""
            return [c for c in run.calls.read_text().splitlines() if c.startswith("browser")] if run.calls.exists() else []
    return Session


def test_daily_start_is_set_up_changed_and_removed(run):
    done, calls = run("--daily")
    timer, service = run.units / "hss_job_finder_fetch.timer", run.units / "hss_job_finder_fetch.service"
    assert done.returncode == 0 and "12:30 Uhr" in done.stdout
    assert "OnCalendar=*-*-* 12:30:00" in timer.read_text() and "Persistent=true" in timer.read_text()
    assert f'ExecStart="{run.folder}/fetch_jobs.sh" --auto' in service.read_text()
    assert "--user enable hss_job_finder_fetch.timer" in calls and not any(c.startswith(("git", "python3")) for c in calls)
    done, calls = run("--daily", "18:05")
    assert done.returncode == 0 and "OnCalendar=*-*-* 18:05:00" in timer.read_text()
    assert "--user restart hss_job_finder_fetch.timer" in calls  # auch ein laufender Timer nimmt die neue Uhrzeit
    if shutil.which("systemd-analyze"):
        checked = subprocess.run(["systemd-analyze", "verify", "--user", str(timer)], capture_output=True, text=True)
        assert "hss_job_finder_fetch" not in checked.stderr, checked.stderr
    done, calls = run("--daily", "off")
    assert done.returncode == 0 and not timer.exists() and not service.exists() and "--user disable --now hss_job_finder_fetch.timer" in calls


@pytest.mark.parametrize("wrong", ["25:00", "abends", "12.30", "12:30; rm -rf x"])
def test_a_wrong_time_sets_up_nothing(run, wrong):
    done, calls = run("--daily", wrong)
    assert done.returncode == 1 and "Uhrzeit bitte so" in done.stdout and not run.units.exists()


def test_without_systemd_the_script_says_so(run):
    (run.tools / "systemctl").write_text("#!/bin/sh\nexit 1\n")
    done, _ = run("--daily")
    assert done.returncode == 1 and "von Hand" in done.stdout and not run.units.exists()


def test_the_daily_run_does_not_read_twice_a_day(run):
    log = run.folder / "last_run.log"
    today = datetime.now().strftime("%d.%m.%Y")
    log.write_text(f"Lauf vom {today} 09:10, Quellen: alle\nLauf beendet 09:55\n")
    done, calls = run("--auto")
    assert done.returncode == 0 and calls == [] and "heute schon gelesen" in log.read_text()
    # Ein abgebrochener Lauf und einer nur mit anderen Quellen zählen nicht. Das Netz ist hier nachgemacht und fehlt, deshalb
    # genügt es, dass die Prüfung weitergeht.
    for text in (f"Lauf vom {today} 09:10, Quellen: alle\n", f"Lauf vom {today} 09:10, Quellen: --only daad\nLauf beendet 09:12\n"):
        log.write_text(text)
        check = subprocess.run(["bash", "-c", f"""LOG='{log}'; grep -Eq "^Lauf vom $(date '+%d.%m.%Y').*(alle|goethe|--auto)" "$LOG" && grep -q "^Lauf beendet" "$LOG" """])
        assert check.returncode != 0


def test_two_runs_at_once_are_prevented(run):
    other = subprocess.Popen(["bash", "-c", "exec -a fetch_jobs.sh sleep 30"])
    try:
        run.lock.write_text(str(other.pid))
        time.sleep(0.3)
        done, calls = run()
        assert "Es läuft schon ein Abruf" in done.stdout and calls == []
    finally:
        other.kill()


# ---------- Auswahl am Anfang ----------
def test_the_menu_offers_the_daily_start(run, menu):
    """t am Anfang des Skripts: Uhrzeit nennen oder mit der Eingabetaste 12:30 nehmen, danach geht es im Menü weiter."""
    s = menu()
    s.type("t", "", "2")
    s.wait_for("Fertig.")
    s.close()
    first, second = s.screen().split("Welche Quellen sollen gelesen werden?")[1:]
    assert "  t  täglich von selbst lesen (zurzeit aus)" in first and "zurzeit um 12:30 Uhr" in second
    assert "OnCalendar=*-*-* 12:30:00" in (run.units / "hss_job_finder_fetch.timer").read_text()
    assert len(s.read()) == 1 and "--only daad" in s.read()[0]  # das t selbst ist keine Quelle


def test_the_menu_changes_and_stops_the_daily_start(run, menu):
    timer = run.units / "hss_job_finder_fetch.timer"
    run("--daily", "07:15")
    s = menu()
    s.type("T", "", "t", "18:05", "t", "aus", "3")
    s.wait_for("Fertig.")
    s.close()
    shown = [part.split("(zurzeit ")[1].split(")")[0] for part in s.screen().split("Welche Quellen sollen gelesen werden?")[1:]]
    assert shown == ["um 07:15 Uhr", "um 07:15 Uhr", "um 18:05 Uhr", "aus"], s.screen()
    assert not timer.exists() and "--only kultweet" in s.read()[0]


@pytest.mark.parametrize("choice, sources", [
    ("12345t", "goethe,daad,kultweet,pages,geo"), ("t 2", "daad"), ("3,T", "kultweet"), ("2t3", "daad,kultweet")])
def test_the_daily_start_and_sources_in_one_go(run, menu, choice, sources):
    """"12345t" (23.12.2026): täglichen Start einrichten und danach gleich lesen, ohne das Menü noch einmal zu zeigen."""
    s = menu()
    s.type(choice, "18:05")
    s.wait_for("Fertig.")
    s.close()
    assert "OnCalendar=*-*-* 18:05:00" in (run.units / "hss_job_finder_fetch.timer").read_text()
    assert s.screen().count("Welche Quellen sollen gelesen werden?") == 1 and "Unbekannt" not in s.screen()
    assert len(s.read()) == 1 and f"--only {sources}," in s.read()[0]


def test_with_numbers_t_only_switches_the_daily_start_on(run, menu):
    """"12345t sollte es nicht ausstellen, nur anstellen" (23.12.2026): Ist er schon an, bleibt er, wie er ist, ohne Frage.
    Ändern und ausschalten geht mit t allein."""
    run("--daily", "07:15")
    s = menu()
    s.type("12345t")
    s.wait_for("Fertig.")
    s.close()
    assert "OnCalendar=*-*-* 07:15:00" in (run.units / "hss_job_finder_fetch.timer").read_text()
    assert "Der tägliche Start ist schon an, um 07:15 Uhr." in s.screen() and "Neue Uhrzeit" not in s.screen()
    assert len(s.read()) == 1 and "--only goethe,daad,kultweet,pages,geo," in s.read()[0]


def test_a_wrong_time_is_asked_again(run, menu):
    """Sonst liefe bei "2t" das Lesen los, und der tägliche Start fehlte unbemerkt."""
    s = menu()
    s.type("2t", "abends", "25:00", "18:05")
    s.wait_for("Fertig.")
    s.close()
    assert s.screen().count("Uhrzeit bitte so: 18:00") == 2 and s.screen().count("Um wie viel Uhr?") == 3
    assert "18:05:00" in (run.units / "hss_job_finder_fetch.timer").read_text() and "--only daad" in s.read()[0]


def test_a_failed_setup_is_not_asked_again(run, menu):
    (run.tools / "systemctl").write_text('#!/bin/sh\n[ "$2" = show-environment ]\n')
    s = menu()
    s.type("2t", "")
    s.wait_for("Fertig.")
    s.close()
    assert s.screen().count("Einrichten fehlgeschlagen") == 1 and "--only daad" in s.read()[0]


@pytest.mark.parametrize("wrong", ["26", "x", "exit", "2 x"])
def test_an_unknown_choice_is_asked_again(run, menu, wrong):
    """Ein Tippfehler startet keinen Lauf über alle oder über andere Quellen als gewollt."""
    s = menu()
    s.type(wrong, "2")
    s.wait_for("Fertig.")
    s.close()
    assert s.screen().count("Welche Quellen sollen gelesen werden?") == 2 and "Bitte nur 1 bis 5 und t" in s.screen()
    assert len(s.read()) == 1 and "--only daad," in s.read()[0] and not run.units.exists()


def test_enter_reads_everything(run, menu):
    s = menu()
    s.type("")
    s.wait_for("Fertig.")
    s.close()
    assert len(s.read()) == 1 and "--only" not in s.read()[0]


def test_without_systemd_the_menu_does_not_offer_the_daily_start(run, menu):
    (run.tools / "systemctl").write_text("#!/bin/sh\nexit 1\n")
    s = menu()
    s.type("2t", "2")
    s.wait_for("Fertig.")
    s.close()
    assert "täglich von selbst" not in s.screen() and "Bitte nur 1 bis 5." in s.screen() and "--only daad" in s.read()[0]


def test_an_open_window_does_not_stop_the_daily_run(run, menu):
    """Wer den täglichen Start im Menü einschaltet und das Fenster offen lässt, soll ihn trotzdem bekommen: Die Sperre gegen zwei
    Läufe gilt nur, solange wirklich gelesen wird, nicht im Menü und nicht vor "Eingabetaste schließt das Fenster"."""
    s = menu()
    s.wait_for("Enter = alle")
    assert not run.lock.exists()
    s.type("2")
    s.wait_for("Fertig.")
    assert not run.lock.exists()
    assert s.read()[0].endswith(f"Sperre: {s.process.pid}")
    s.close()


def test_the_menu_does_not_start_a_second_run(run, menu):
    """Der tägliche Lauf hat begonnen, während das Menü offen stand."""
    s = menu()
    s.wait_for("Enter = alle")
    other = subprocess.Popen(["bash", "-c", "exec -a fetch_jobs.sh sleep 30"])
    try:
        run.lock.write_text(str(other.pid))
        time.sleep(0.3)
        s.type("2")
        s.wait_for("Es läuft schon ein Abruf")
        s.close()
        assert s.read() == [] and run.lock.read_text() == str(other.pid)  # die Sperre des anderen Laufs bleibt
    finally:
        other.kill()
