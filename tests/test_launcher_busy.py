"""Opening FluBNF.command again while a run is going.

The console that is open writes a run marker beside app.pid while anything
runs, and a second launch leaves that console alone. The launcher's own
steps come first, though: they fast-forwarded the clone, refreshed the venv
and installed the engine the run was fitting with. FluBNF.command now reads
the marker before any of them.

The whole launcher runs here, on a real clone one commit behind its origin,
with a real process standing in for the open console and stand-ins for the
venv, setup_engine.sh and move_home.sh that record what they are asked.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flubnf import cli                                       # noqa: E402
from test_launcher_update import _git, _origin_and_clone     # noqa: E402

REPO = Path(__file__).resolve().parents[1]
LAUNCHER = REPO / "FluBNF.command"
SAYS = "· FluBNF is open with a run going: nothing is updated or installed on this open"

pytestmark = pytest.mark.skipif(
    sys.platform.startswith("win"),
    reason="FluBNF.command is the macOS and Linux launcher; Windows has the .bat")


def _script(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(0o755)


@pytest.fixture
def clone(tmp_path):
    """A clone with work waiting at every step: a commit upstream, a
    pyproject.toml newer than the venv, a public engine to install."""
    _, clone = _origin_and_clone(tmp_path, {
        "FluBNF.command": LAUNCHER.read_text(encoding="utf-8"),
        ".gitignore": ".venv/\napp/state/\ncalls\n",
        "pyproject.toml": '[project]\nname = "flubnf"\nversion = "2"\n',
        "engine-requirements.txt": "bngsim==0.15.1\n",
        "scripts/engine_lock.py": "", "scripts/macos/move_home.sh": "",
        "setup_engine.sh": ""})
    calls = clone / "calls"
    _script(clone / "setup_engine.sh",
            f'echo "setup_engine FLUBNF_ENGINE=$FLUBNF_ENGINE $*" >> "{calls}"\n')
    _script(clone / "scripts" / "macos" / "move_home.sh",
            f'echo "move_home $*" >> "{calls}"\n[ "$1" != --check ]\n')
    _git(clone, "update-index", "--assume-unchanged", "setup_engine.sh",
         "scripts/macos/move_home.sh")
    # the venv's python: records what it is asked, and answers -c for real
    _script(clone / ".venv" / "bin" / "python",
            f'[ "$1" = -c ] && {{ echo "python -c" >> "{calls}"; '
            f'exec "{sys.executable}" "$@"; }}\n'
            f'echo "python $*" >> "{calls}"\n')
    _script(clone / ".venv" / "bin" / "flubnf", f'echo "flubnf $*" >> "{calls}"\n')
    (clone / "app" / "state").mkdir(parents=True)
    return clone


@pytest.fixture
def console(tmp_path):
    """A process whose command line is an open console's."""
    entry = tmp_path / "console" / "flubnf"
    entry.parent.mkdir()
    entry.write_text("import time\ntime.sleep(120)\n")
    proc = subprocess.Popen([sys.executable, str(entry), "app"])
    t0 = time.time()
    while "app" not in (cli._pid_cmdline(proc.pid) or "") \
            and time.time() - t0 < 10:
        time.sleep(0.02)
    yield proc
    if proc.poll() is None:
        proc.kill()
        proc.wait()


def _mark(clone: Path, proc, **over) -> Path:
    data = {"version": 1, "server": proc.pid, "owner": proc.pid,
            "owner_started": cli._process_started(proc.pid), "port": 8711,
            "runs": [{"kind": "forecast", "id": "a1b2c3", "label": "",
                      "started": time.time(), "paused": False}], **over}
    path = clone / "app" / "state" / f"run_marker.{proc.pid}.json"
    path.write_text(json.dumps(data))
    return path


def _open(clone: Path, **env) -> subprocess.CompletedProcess:
    base = {k: v for k, v in os.environ.items()
            if not k.startswith("FLUBNF_")}
    out = subprocess.run(
        ["/bin/bash", str(clone / "FluBNF.command")], text=True,
        env={**base, "PYTHONPATH": str(REPO), "PYTHONDONTWRITEBYTECODE": "1",
             "HOME": str(clone.parent / "home"), "TERM_PROGRAM": "",
             "FLUBNF_HOME_DIR": str(clone.parent / "home"), **env},
        stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    return out


def _calls(clone: Path) -> list:
    f = clone / "calls"
    return f.read_text().splitlines() if f.exists() else []


def _head(clone: Path) -> str:
    return _git(clone, "rev-parse", "HEAD").stdout.strip()


def _tree(clone: Path) -> dict:
    """Every file of the clone but git's own, the calls and Python's."""
    return {str(p.relative_to(clone)): p.read_bytes()
            for p in clone.rglob("*") if p.is_file()
            and ".git" not in p.parts and p.name != "calls"}


@pytest.mark.parametrize("env", [
    {}, {"FLUBNF_UPDATE": "force"}, {"FLUBNF_ENGINE": "private"}],
    ids=["public", "forced", "private"])
def test_a_run_going_is_left_its_code_and_its_venvs(clone, console, env):
    _mark(clone, console)
    was, before = _head(clone), _tree(clone)
    out = _open(clone, **env)
    assert out.returncode == 0, out.stdout + out.stderr
    assert SAYS in out.stdout.splitlines()
    assert _head(clone) == was
    assert _tree(clone) == before               # no stamp moved either
    # the check, then the start, which finds the run and stands down
    assert _calls(clone) == ["python -c", "flubnf app"]
    assert console.poll() is None


def test_the_dock_is_handed_no_work_while_a_run_goes(clone, console):
    """Headless, the refresh and the engine install hand over to Terminal
    (exit 75); with a run going the app starts, and stands down itself."""
    _mark(clone, console)
    out = _open(clone, FLUBNF_PREPARE_ONLY="1")
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.splitlines() == [SAYS, "· ready"]
    (clone / "app" / "state" / f"run_marker.{console.pid}.json").unlink()
    assert _open(clone, FLUBNF_PREPARE_ONLY="1").returncode == 75


def _went_on(clone: Path, out, was: str) -> None:
    """Every step ran, as with no run going."""
    assert out.returncode == 0, out.stdout + out.stderr
    assert SAYS not in out.stdout
    assert "· updated: 1 new commit(s)" in out.stdout
    assert _head(clone) != was
    said = _calls(clone)
    assert "move_home --relink" in said
    assert any(c.startswith("python -m pip install") for c in said), said
    assert "setup_engine FLUBNF_ENGINE=public " in said
    assert said[-2:] == ["flubnf engine-update --quiet", "flubnf app"]


def test_no_run_going_changes_nothing(clone, console):
    was = _head(clone)
    _went_on(clone, _open(clone), was)
    # the console is idle: no marker, and nothing is asked about one
    assert "python -c" not in _calls(clone)


@pytest.mark.parametrize("stale", ["gone", "idle", "another", "garbage"])
def test_a_marker_left_behind_holds_nothing_back(clone, console, stale):
    if stale == "idle":
        _mark(clone, console, runs=[])
    elif stale == "another":                     # a later process, same pid
        _mark(clone, console, owner_started="Thu Jan 1 00:00:00 1970")
    else:
        mark = _mark(clone, console)
        if stale == "gone":
            console.kill()
            console.wait()
        else:
            mark.write_text("{")
    was = _head(clone)
    _went_on(clone, _open(clone), was)


def test_a_venv_that_cannot_answer_is_repaired(clone, console):
    """The check needs the venv; one that is broken must reach its refresh."""
    _mark(clone, console)
    py = clone / ".venv" / "bin" / "python"
    py.write_text(py.read_text().replace(f'exec "{sys.executable}" "$@"',
                                         "exit 1"))
    was = _head(clone)
    _went_on(clone, _open(clone), was)


def test_every_console_of_the_checkout_counts(clone, console, tmp_path):
    """The live marker need not sort first."""
    (clone / "app" / "state" / "run_marker.1.json").write_text("{}")
    _mark(clone, console)
    assert SAYS in _open(clone).stdout
