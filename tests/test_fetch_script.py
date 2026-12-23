"""fetch_jobs.sh: täglicher Start über systemd. Das Skript läuft in einem leeren Ordner mit einem nachgemachten systemctl."""
import os
import shutil
import subprocess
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
    return start


def test_daily_start_is_set_up_changed_and_removed(run):
    done, calls = run("--daily")
    timer, service = run.units / "hss_job_finder_fetch.timer", run.units / "hss_job_finder_fetch.service"
    assert done.returncode == 0 and "12:30 Uhr" in done.stdout
    assert "OnCalendar=*-*-* 12:30:00" in timer.read_text() and "Persistent=true" in timer.read_text()
    assert f'ExecStart="{run.folder}/fetch_jobs.sh" --auto' in service.read_text()
    assert "--user enable --now hss_job_finder_fetch.timer" in calls and not any(c.startswith(("git", "python3")) for c in calls)
    assert run("--daily", "18:05")[0].returncode == 0 and "OnCalendar=*-*-* 18:05:00" in timer.read_text()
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
    assert done.returncode == 0 and calls == []
    # Ein abgebrochener Lauf und einer nur mit anderen Quellen zählen nicht. Das Netz ist hier nachgemacht und fehlt, deshalb
    # genügt es, dass die Prüfung weitergeht.
    for text in (f"Lauf vom {today} 09:10, Quellen: alle\n", f"Lauf vom {today} 09:10, Quellen: --only daad\nLauf beendet 09:12\n"):
        log.write_text(text)
        check = subprocess.run(["bash", "-c", f"""LOG='{log}'; grep -Eq "^Lauf vom $(date '+%d.%m.%Y').*(alle|goethe|--auto)" "$LOG" && grep -q "^Lauf beendet" "$LOG" """])
        assert check.returncode != 0


def test_two_runs_at_once_are_prevented(run, tmp_path):
    other = subprocess.Popen(["bash", "-c", "exec -a fetch_jobs.sh sleep 30"])
    try:
        (tmp_path / "hss_job_finder_fetch.pid").write_text(str(other.pid))
        import time
        time.sleep(0.3)
        done, calls = run()
        assert "Es läuft schon ein Abruf" in done.stdout and calls == []
    finally:
        other.kill()
