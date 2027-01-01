"""Opening FluBNF again on Windows while a run is going.

The twin of tests/test_launcher_busy.py. The console that is open writes a
run marker beside app.pid while anything runs, and a second launch leaves
that console alone; FluBNF.bat asks the same before it refreshes .venv,
installs an engine or Perl, or makes a shortcut. Its code update comes
before it can ask (lines 1-65 are frozen), so the shortcuts open
scripts/windows/open_flubnf.bat, which asks first and turns the update off.

The text is checked everywhere. On Windows both files run whole, under
cmd.exe, on a real clone one commit behind its origin, with a real process
standing in for the open console and stand-in programs for the venv's, Perl
and PowerShell that record what they are asked.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flubnf import cli                                       # noqa: E402
from test_windows_launcher import (                          # noqa: E402
    BAT, BAT_BYTES, FROZEN_END, GIT_ENV, LINES, _after_label, _code, _exe,
    _git, _label_at, _said)

REPO = Path(__file__).resolve().parents[1]
OPENER = REPO / "scripts" / "windows" / "open_flubnf.bat"
OPEN = OPENER.read_bytes().decode("ascii").replace("\r\n", "\n").split("\n")
ASK = ["call :arungoes", "if defined RUNGOING goto :startconsole"]
SAYS = ("  FluBNF is open with a run going: nothing is updated or installed "
        "on this open")
SAYS_MORE = SAYS.replace("nothing is", "nothing more is")
UNSURE = "  could not check whether FluBNF is open with a run going"
STARTS = "FluBNF console starting"

windows_only = pytest.mark.skipif(
    os.name != "nt", reason="runs FluBNF.bat with cmd.exe")


def _check_line(lines: list) -> str:
    found = [ln for ln in lines if "_console_busy" in ln]
    assert len(found) == 1, found
    return found[0]


# ------------------------------------------------------------- as text
def test_both_files_ask_the_same_question():
    """One line, run by .venv's Python and only when a marker is there. 0
    is a run; 3 is none; anything else is a check that failed, which holds
    nothing back."""
    line = _check_line(LINES)
    assert line == _check_line(OPEN)
    assert line.startswith('".venv\\Scripts\\python.exe" -c "import sys; ')
    assert line.endswith('" <nul >nul 2>&1')
    for lines in (LINES, OPEN):
        at = lines.index(line)
        assert lines[at - 2].startswith(
            'if not exist "app\\state\\run_marker.*.json" goto :')
        assert lines[at - 1].startswith(
            'if not exist ".venv\\Scripts\\python.exe" goto :')
        assert lines[at + 1].startswith('if "%ERRORLEVEL%"=="0" ')


@pytest.fixture
def console(tmp_path):
    """A process whose command line is an open console's."""
    entry = tmp_path / "console" / "flubnf"
    entry.parent.mkdir()
    entry.write_text("import time\ntime.sleep(300)\n")
    proc = subprocess.Popen([sys.executable, str(entry), "app"])
    t0 = time.time()
    while "app" not in (cli._pid_cmdline(proc.pid) or "") \
            and time.time() - t0 < 10:
        time.sleep(0.02)
    yield proc
    if proc.poll() is None:
        proc.kill()
        proc.wait()


def _mark(folder: Path, proc, **over) -> Path:
    data = {"version": 1, "server": proc.pid, "owner": proc.pid,
            "owner_started": cli._process_started(proc.pid), "port": 8711,
            "runs": [{"kind": "forecast", "id": "a1b2c3", "label": "",
                      "started": time.time(), "paused": False}], **over}
    path = folder / "app" / "state" / f"run_marker.{proc.pid}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return path


def test_the_question_is_answered_from_the_marker(tmp_path, console):
    """The line's own program, run as it is written."""
    code = re.search(r' -c "([^"]+)" <nul', _check_line(LINES)).group(1)

    def asked() -> int:
        return subprocess.run(
            [sys.executable, "-c", code], cwd=tmp_path, timeout=60,
            env={**os.environ, "PYTHONPATH": str(REPO),
                 "PYTHONDONTWRITEBYTECODE": "1"}).returncode
    mark = _mark(tmp_path, console)
    assert asked() == 0
    console.kill()
    console.wait()
    assert asked() == 3
    mark.unlink()
    assert asked() == 3


def test_the_opener_turns_the_update_off_and_hands_over():
    """Nothing of it is read after FluBNF.bat starts: the update may have
    replaced it by then. The last line is that start, without `call`."""
    code = [ln for ln in _code(OPEN) if ln != "rem"]
    assert code[:3] == ["@echo off", "setlocal", 'cd /d "%~dp0..\\.."']
    assert code[-1] == '"%CD%\\FluBNF.bat"'
    assert OPEN[-1] == "" and OPEN[-2] == code[-1]
    at = code.index(_check_line(OPEN))
    assert code[at + 1:-1] == [
        'if "%ERRORLEVEL%"=="0" set "FLUBNF_UPDATE=off"', ":open"]
    assert not [ln for ln in code if ln.startswith("call ")]
    # and FluBNF.bat reads that where it always did
    assert LINES[42] == 'if /I "%FLUBNF_UPDATE%"=="off" goto :deps'


def test_every_step_that_changes_something_asks_first():
    """What each step is, and the last question before it."""
    deps = _code(LINES[_label_at("deps") + 1:_label_at("gitchecked")])
    at = deps.index("call :arungoes")
    first = deps[at - 2:at + 2]
    assert first == ['set "RUNGOING="', 'set "RUNUNSURE="', "call :arungoes",
                     "if defined RUNGOING goto :synced"]
    # "nothing more", but where this open has updated nothing yet
    assert deps[:at - 2] == [
        'set "RUNMORE= more"',
        'if /I "%FLUBNF_UPDATE%"=="off" set "RUNMORE="',
        'if "%CAME%"=="0" set "RUNMORE="']
    assert deps[at + 2] == 'set "RUNMORE= more"'
    # local edits are not set aside under a run
    blocked = _code(LINES[_label_at("updateblocked") + 1:_label_at("deps")])
    assert blocked[:5] == ['set "RUNMORE="', *first]
    assert "git stash push" in "\n".join(blocked[5:])
    # :synced is past the moved .venv, the first run and the refresh
    assert _label_at("venvmoved") < _label_at("firstrun") \
        < _label_at("syncpip") < _label_at("synced") < _label_at("data")
    assert _code(LINES[_label_at("synced") + 1:_label_at("data")]) == [
        'if not exist ".venv\\Scripts\\flubnf.exe" goto :fail']
    # the data offer runs setup.ps1, which refreshes .venv too
    data = _code(LINES[_label_at("hubresolved") + 1:_label_at("launch")])
    assert data[1:3] == ["call :arungoes", "if defined RUNGOING goto :launch"]
    # the engine: its update, a newer engine file, the installs
    launch = _code(LINES[_label_at("launch") + 1:_label_at("engineupdated")])
    assert launch[:2] == ASK and "engine-update" in launch[-1]
    files = _code(LINES[_label_at("bundleresolved") + 1:_label_at("archivestale")])
    at = files.index(ASK[0])
    assert files[at:at + 2] == ASK
    assert at < next(i for i, ln in enumerate(files) if ln.startswith("mkdir ")
                     or " mkdir " in ln or ln.startswith("tar "))
    for label, until in (("engineinstall", "enginevenv"),
                         ("publicengine", "publiclock")):
        code = _code(LINES[_label_at(label) + 1:_label_at(until)])
        perl = code.index("call :perlblock")
        assert code[perl + 1:perl + 3] == ASK, label
    # Perl: what is there is used, nothing is fetched
    perl = _code(LINES[_label_at("perlblock") + 1:_label_at("perlreminder")])
    at = perl.index("call :perlown")
    assert perl[at - 2:at] == ["call :arungoes", "if defined RUNGOING goto :eof"]
    # the shortcuts, and the line that says a console is starting
    start = _code(LINES[_label_at("startconsole") + 1:_label_at("shortcutsmake")])
    assert start[:2] == ["call :arungoes", "if defined RUNGOING goto :shortcutsdone"]
    done = _code(LINES[_label_at("shortcutsdone") + 1:])
    assert done[0].startswith(f"if not defined RUNGOING echo {STARTS}")
    assert done[1] == '".venv\\Scripts\\flubnf" app'


def test_once_found_a_run_is_not_asked_about_again():
    """The run may end while this open works; what it skipped stays skipped,
    and the line is said once."""
    code = _code(_after_label(BAT, "arungoes", "\r\n:recordengine\r\n")
                 .splitlines())
    assert code[0] == "if defined RUNGOING goto :eof"
    assert code[-1] == "goto :eof"
    said = [ln for ln in LINES if "open with a run going" in ln
            and not ln.startswith("rem ")]
    assert said == [f"if not defined RUNUNSURE echo {UNSURE}",
                    "echo " + SAYS.replace("nothing", "nothing%RUNMORE%")]
    cleared = [i for i, ln in enumerate(LINES) if ln == 'set "RUNGOING="']
    assert cleared == [i - 2 for i, ln in enumerate(LINES)
                       if ln == "call :arungoes"
                       and LINES[i - 1] == 'set "RUNUNSURE="']
    assert len(cleared) == 2


def test_every_label_called_or_jumped_to_exists():
    labels = {ln[1:] for ln in LINES if re.fullmatch(r":\w+", ln)}
    for ln in _code(LINES):
        if ln.lstrip().startswith("echo "):
            continue
        for target in re.findall(r"(?:goto|call) :(\w+)", ln):
            assert target == "eof" or target in labels, ln


# ------------------------------------------------ on Windows, for real
@pytest.fixture
def pc(tmp_path):
    """A clone with work waiting at every step: a commit upstream that also
    rewrites open_flubnf.bat, a pyproject.toml newer than .venv's stamp, a
    private engine checkout to bring up to date, a public engine to install
    and no Start menu entry."""
    work = tmp_path / "work"
    for name, body in {
            "FluBNF.bat": BAT_BYTES,
            "scripts/windows/open_flubnf.bat":
                OPENER.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"),
            "pyproject.toml": b'[project]\nname = "flubnf"\nversion = "2"\n',
            ".gitignore": b".venv/\napp/state/\n",
            "app.py": b"v1\n"}.items():
        f = work / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(body)
    _git(work, "-c", "init.defaultBranch=main", "init", "-q", ".")
    _git(work, "config", "core.autocrlf", "false")
    # v0: a FluBNF.bat from before, with the same frozen lines
    (work / "FluBNF.bat").write_bytes(
        BAT_BYTES[:FROZEN_END] + b"echo THE OLD COPY WENT ON\r\nexit /b 77\r\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "v0")
    (work / "FluBNF.bat").write_bytes(BAT_BYTES)
    _git(work, "commit", "-qam", "v1")
    origin = tmp_path / "origin.git"
    _git(tmp_path, "clone", "-q", "--bare", str(work), str(origin))
    folder = tmp_path / "Jane Doe" / "flubnf"
    folder.parent.mkdir()
    _git(tmp_path, "clone", "-q", "-c", "core.autocrlf=false", str(origin),
         str(folder))
    (work / "app.py").write_bytes(b"v2\n")
    (work / "scripts" / "windows" / "open_flubnf.bat").write_bytes(
        b"exit /b 99\r\n" * 400)
    _git(work, "commit", "-qam", "v2")
    _git(work, "push", "-q", str(origin), "main")

    pc = SimpleNamespace(folder=folder, calls=tmp_path / "calls.txt",
                         bin=tmp_path / "bin", home=tmp_path / "home",
                         hub=tmp_path / "hub", marker=tmp_path / "marker")
    pc.local, pc.roaming = pc.home / "Local", pc.home / "Roaming"
    pc.lnk = (pc.roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs"
              / "FluBNF.lnk")
    pc.lnk.parent.mkdir(parents=True)
    (pc.local / "FluBNF" / "PyBNF-pf" / ".git").mkdir(parents=True)
    (pc.hub / "auxiliary-data").mkdir(parents=True)
    (pc.hub / "auxiliary-data" / "locations.csv").write_bytes(b"")
    (folder / "app" / "state").mkdir(parents=True)
    bng = folder / ".venv" / "Lib" / "site-packages" / "bionetgen" / "bng-win"
    bng.mkdir(parents=True)
    (bng / "BNG2.pl").write_bytes(b"")

    def note(name: str, then: str = "") -> str:
        # `at` in the marker file's name: the stand-in that starts the run
        return f"""import os, shutil, subprocess, sys
a = sys.argv[1:]
said = {name!r} + " " + ("-c" if a[:1] == ["-c"] else " ".join(a))
with open({str(pc.calls)!r}, "a") as f:
    f.write(said + "\\n")
for at, to in [ln.split("|") for ln in (open({str(pc.marker)!r} + ".at").read()
               if os.path.exists({str(pc.marker)!r} + ".at") else "").splitlines()]:
    if said.startswith(at):
        shutil.copy({str(pc.marker)!r}, to)
{then}
"""
    scripts = folder / ".venv" / "Scripts"
    _exe(scripts, "python", note("python", """if a[:1] == ["-c"]:
    sys.exit(subprocess.run([sys.executable, *a]).returncode)
sys.exit(1)"""))
    _exe(scripts, "pip", note("pip"))
    _exe(scripts, "flubnf", note("flubnf"))
    _exe(pc.bin, "perl", "import sys\nsys.exit(0)\n")
    _exe(pc.bin, "setx", note("setx"))
    _exe(pc.bin, "powershell", note("powershell", f"""
if "shortcuts.ps1" in said:
    open({str(pc.lnk)!r}, "w").close()"""))
    return pc


def _open(pc, by: str = "shortcut", **env) -> subprocess.CompletedProcess:
    """Through open_flubnf.bat, as the shortcuts do, or FluBNF.bat itself."""
    bat = pc.folder / ("FluBNF.bat" if by == "itself" else
                       "scripts/windows/open_flubnf.bat")
    root = os.environ.get("SystemRoot", r"C:\Windows")
    # the folder Git for Windows puts on PATH; from Git Bash, `which` gives
    # an inner one, whose git finds no sh and cannot fetch from a folder
    git = next(p / "cmd" for p in Path(shutil.which("git")).parents
               if (p / "cmd" / "git.exe").is_file())
    base = {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("FLUBNF_", "CONDA"))}
    r = subprocess.run(
        ["cmd", "/d", "/c", str(bat)], cwd=root, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, errors="replace", timeout=180,
        env={**base, **GIT_ENV, "PATH": f"{pc.bin};{root}\\System32;{git}",
             "PYTHONPATH": str(REPO), "PYTHONDONTWRITEBYTECODE": "1",
             "USERPROFILE": str(pc.home), "LOCALAPPDATA": str(pc.local),
             "APPDATA": str(pc.roaming), "FLUBNF_HUB": str(pc.hub), **env})
    for crash in ("syntax of the command", "was unexpected",
                  "cannot find the batch label", "is not recognized"):
        assert crash not in r.stdout + r.stderr, _said(r)
    return r


def _calls(pc) -> list:
    return (pc.calls.read_text().splitlines() if pc.calls.exists() else [])


def _head(pc) -> str:
    return _git(pc.folder, "rev-parse", "HEAD").stdout.strip()


def _tree(pc) -> dict:
    """Every file of the clone but git's own."""
    return {str(p.relative_to(pc.folder)): p.read_bytes()
            for p in pc.folder.rglob("*") if p.is_file()
            and ".git" not in p.parts}


def _lines(r) -> list:
    return [ln.rstrip() for ln in r.stdout.splitlines() if ln.strip()]


@windows_only
@pytest.mark.parametrize("env", [
    {}, {"FLUBNF_UPDATE": "force"}, {"FLUBNF_ENGINE": "private"}],
    ids=["public", "forced", "private"])
def test_windows_a_run_going_is_left_its_code_and_its_venvs(pc, console, env):
    _mark(pc.folder, console)
    was, before = _head(pc), _tree(pc)
    r = _open(pc, **env)
    assert r.returncode == 0, _said(r)
    assert _lines(r) == [SAYS], _said(r)
    assert _head(pc) == was and _tree(pc) == before
    # asked by each file, then the start, which finds the run and stands down
    assert _calls(pc) == ["python -c", "python -c", "flubnf app"]
    assert not pc.lnk.exists() and console.poll() is None


@windows_only
def test_windows_flubnf_bat_by_itself_updates_the_code_and_nothing_else(
        pc, console):
    """The one step left: the update is in the frozen lines. What it
    brought is said, and the rest waits."""
    _mark(pc.folder, console)
    was = _head(pc)
    r = _open(pc, by="itself")
    assert r.returncode == 0, _said(r)
    assert _head(pc) != was
    said = _lines(r)
    assert said[0].startswith("  updated: 1 new commit(s)"), _said(r)
    assert said[1:] == [SAYS_MORE], _said(r)
    assert _calls(pc) == ["python -c", "flubnf app"]


@windows_only
def test_windows_an_older_copy_asks_once_it_has_updated(pc, console):
    """The first open after the update, from a shortcut made before it: the
    old file updates itself, and cmd goes on in this one."""
    _git(pc.folder, "reset", "-q", "--hard", "HEAD~1")
    assert (pc.folder / "FluBNF.bat").read_bytes() != BAT_BYTES
    _mark(pc.folder, console)
    r = _open(pc, by="itself")
    assert r.returncode == 0, _said(r)
    said = _lines(r)
    # not how many: a clone this young has no record of two minutes ago
    assert said[0].startswith("  updated: "), _said(r)
    assert said[1:] == [SAYS_MORE], _said(r)
    assert _calls(pc) == ["python -c", "flubnf app"]


@windows_only
def test_windows_a_forced_update_is_not_denied(pc, console):
    _mark(pc.folder, console)
    was = _head(pc)
    r = _open(pc, by="itself", FLUBNF_UPDATE="force")
    assert r.returncode == 0 and _head(pc) != was, _said(r)
    said = _lines(r)
    assert said[0].startswith("  forced to origin/main"), _said(r)
    assert said[1:] == [SAYS_MORE], _said(r)


@windows_only
def test_windows_an_edit_is_not_set_aside_under_a_run(pc, console):
    _mark(pc.folder, console)
    (pc.folder / "app.py").write_bytes(b"mine\n")
    was = _head(pc)
    r = _open(pc, by="itself")
    assert r.returncode == 0 and _lines(r) == [SAYS], _said(r)
    assert _head(pc) == was
    assert (pc.folder / "app.py").read_bytes() == b"mine\n"
    assert not _git(pc.folder, "stash", "list").stdout


def _went_on(pc, r, was: str) -> None:
    """Every step ran, as with no run going. The update replaced
    open_flubnf.bat with lines that exit 99: none of them was read."""
    assert r.returncode == 0, _said(r)
    assert "a run going: nothing" not in r.stdout, _said(r)
    assert STARTS in r.stdout and "updated: 1 new commit(s)" in r.stdout, _said(r)
    assert _head(pc) != was
    said = [c for c in _calls(pc) if c != "python -c"]
    for step in ("pip install -q -e", "flubnf engine-update --quiet",
                 "powershell "):
        assert sum(c.startswith(step) for c in said) == 1, said
    assert any("engine_lock.py wheel" in c for c in said), said
    assert said[-1] == "flubnf app", said


@windows_only
def test_windows_no_run_going_changes_nothing(pc, console):
    was = _head(pc)
    _went_on(pc, _open(pc), was)
    # the console is idle: no marker, and nothing is asked about one
    assert "python -c" not in _calls(pc)
    record = pc.local / "FluBNF" / "start-menu.txt"
    assert Path(record.read_text().strip()).resolve() \
        == (pc.folder / "scripts" / "windows").resolve()
    # the next open makes no shortcut; an entry made before open_flubnf.bat,
    # whose record is this folder, is made again once
    _git(pc.folder, "checkout", "-q", was, "--", "scripts")
    pc.calls.unlink()
    env = {"FLUBNF_UPDATE": "off"}
    _open(pc, **env)
    assert not [c for c in _calls(pc) if c.startswith("powershell")], _calls(pc)
    record.write_bytes(str(pc.folder).encode("ascii") + b"\r\n")
    for _ in range(2):
        _open(pc, **env)
    assert len([c for c in _calls(pc) if c.startswith("powershell")]) == 1


@windows_only
@pytest.mark.parametrize("stale", ["gone", "idle", "another", "garbage"])
def test_windows_a_marker_left_behind_holds_nothing_back(pc, console, stale):
    if stale == "idle":
        _mark(pc.folder, console, runs=[])
    elif stale == "another":                     # a later process, same pid
        _mark(pc.folder, console, owner_started="1")
    else:
        mark = _mark(pc.folder, console)
        if stale == "gone":
            console.kill()
            console.wait()
        else:
            mark.write_text("{")
    was = _head(pc)
    _went_on(pc, _open(pc), was)


@windows_only
def test_windows_a_venv_that_cannot_answer_is_repaired(pc, console):
    """The check needs .venv; one that is broken must reach its refresh."""
    _mark(pc.folder, console)
    scripts = pc.folder / ".venv" / "Scripts"
    (scripts / "python.exe").unlink()           # _exe keeps one that is there
    _exe(scripts, "python", f"""import sys
with open({str(pc.calls)!r}, "a") as f:
    f.write("python " + ("-c" if sys.argv[1] == "-c" else " ".join(sys.argv[1:]))
            + "\\n")
sys.exit(1)
""")
    was = _head(pc)
    r = _open(pc)
    _went_on(pc, r, was)
    assert r.stdout.count(UNSURE) == 1, _said(r)


@windows_only
@pytest.mark.parametrize("at, done, not_done", [
    ("pip install", ["pip install"],
     ["flubnf engine-update", "python ", "powershell"]),
    ("flubnf engine-update", ["pip install", "flubnf engine-update"],
     ["python ", "powershell"]),
    # the engine step's last question is behind it: the shortcuts ask again
    ("python ", ["pip install", "flubnf engine-update", "python "],
     ["powershell"])], ids=["refresh", "engine-update", "engine"])
def test_windows_a_run_started_while_the_launcher_works_stops_the_next_step(
        pc, console, at, done, not_done):
    mark = _mark(pc.folder, console)
    shutil.move(mark, pc.marker)
    Path(str(pc.marker) + ".at").write_text(f"{at}|{mark}\n")
    r = _open(pc)
    assert r.returncode == 0, _said(r)
    assert r.stdout.count(SAYS_MORE) == 1 and STARTS not in r.stdout, _said(r)
    said = [c for c in _calls(pc) if c != "python -c"]
    for step in done:
        assert any(c.startswith(step) for c in said), said
    for step in not_done:
        assert not any(c.startswith(step) for c in said), said
    assert said[-1] == "flubnf app", said
