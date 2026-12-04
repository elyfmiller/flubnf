"""A second launch does not stop a run (plan step 3, L13-01).

The console keeps a run marker beside app.pid while any run goes
(app/ui/run_marker.py), and the launch takeover (flubnf/cli.py
_terminate_predecessor) leaves a console whose marker is live running:
it says so and exits with code 0, before anything is signalled, removed
or swept. A dead console, a dead server or any other stale marker is
taken over exactly as before, and the stale marker removed.

Server half: the marker's file, written only for a launched console, one
entry per worker, gone with the last; every run worker is marked. CLI
half: against a stubbed process table, then against real processes."""
import ast
import fnmatch
import json
import os
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.ui import run_marker                             # noqa: E402
from flubnf import cli                                    # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MARK = "flubnf-test-entry"
CONSOLE = "/x/.venv/bin/python /x/.venv/bin/flubnf window"
SERVER = "/x/.venv/bin/python -m flubnf.window_server 7 4242"
BORN = "Fri Dec 4 14:00:00 2026"           # when console 4242 started


def _until(ok, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if ok():
            return True
        time.sleep(0.02)
    return ok()


@pytest.fixture
def console(monkeypatch):
    """This test process plays a launched console: the variables the CLI
    gives its server, and no run left over from another test."""
    monkeypatch.setenv("FLUBNF_CONSOLE_PID", "4242")
    monkeypatch.setenv("FLUBNF_CONSOLE_PORT", "8711")
    monkeypatch.setattr(run_marker, "_run_entries", {})
    monkeypatch.setattr(run_marker, "_owner_starts", {4242: BORN})
    yield run_marker.path()
    _until(lambda: run_marker._reflush[0] is None)  # no retry left behind


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


#: the server's default folder, read before conftest points it at tmp_path
_STATE = run_marker.STATE


# ------------------------------------------------------------ server half

def test_names_and_folder_agree_with_the_cli():
    assert run_marker.PATTERN == cli.RUN_MARKER_GLOB == "run_marker.*.json"
    assert run_marker.name(4242) == cli._marker_name(4242)
    assert fnmatch.fnmatch(run_marker.name(4242), cli.RUN_MARKER_GLOB)
    # the server's default folder holds the CLI's app.pid
    here = Path(run_marker.__file__).resolve().parents[2]
    assert here == Path(cli.__file__).resolve().parents[1]
    assert cli.APP_PID_FILE.parent == here / "app" / "state"
    assert _STATE == cli.APP_PID_FILE.parent


def test_the_servers_temp_file_is_never_read_as_a_marker(console,
                                                         monkeypatch):
    seen = []

    def replace(src, dst):
        seen.append((Path(src).exists(),
                     cli._marker_files(Path(src).parent / "app.pid")))
        os.replace(src, dst)
    monkeypatch.setattr(run_marker, "_replace", replace)
    with run_marker.held("forecast", "r1"):
        assert cli._marker_files(console.parent / "app.pid") == [console]
    assert seen == [(True, [])]           # written, not yet in place


def test_a_server_that_no_launch_started_writes_nothing(tmp_path):
    # the suite's own state: no FLUBNF_CONSOLE_PID (conftest empties it)
    assert run_marker.begin("forecast", "r1") is None
    with run_marker.held("season replay", "2024-25"):
        assert run_marker.path() is None
    assert run_marker.live() == []
    assert list(tmp_path.iterdir()) == []


def test_a_run_is_listed_while_it_runs_and_the_file_goes_with_it(console):
    with run_marker.held("forecast", "", "2026-12-06"):
        got = _read(console)
        assert got["version"] == 1
        assert got["owner"] == 4242 and got["port"] == 8711
        assert got["owner_started"] == BORN
        assert got["server"] == os.getpid()
        (run,) = got["runs"]
        assert (run["kind"], run["id"], run["label"], run["paused"]) == (
            "forecast", "", "2026-12-06", False)
        assert abs(run["started"] - time.time()) < 60
    assert not console.exists()
    assert [p.name for p in console.parent.iterdir()] == []   # no temp file


def test_a_server_told_directly_marks_its_runs(monkeypatch):
    """enable(): the browser route and Windows tell their in-process server
    so, with nothing in the environment."""
    monkeypatch.setattr(run_marker, "_run_entries", {})
    monkeypatch.setattr(run_marker, "_owner_starts", {4242: BORN})
    run_marker.enable(4242, 8712)
    assert os.environ["FLUBNF_CONSOLE_PID"] == ""
    with run_marker.held("forecast", "r1"):
        got = _read(run_marker.path())
        assert (got["owner"], got["port"], got["owner_started"]) == (
            4242, 8712, BORN)
    assert not run_marker.path().exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX process probes")
def test_the_server_records_its_console_as_the_launch_reads_it(monkeypatch,
                                                               tmp_path):
    """The owner's start as the server writes it (through
    flubnf.cli._process_started) is what a launch compares."""
    console_proc = _spawn("import time; time.sleep(60)", MARK)
    try:
        monkeypatch.setattr(run_marker, "_run_entries", {})
        monkeypatch.setattr(run_marker, "_owner_starts", {})
        run_marker.enable(console_proc.pid, 8712)
        with run_marker.held("forecast", "r1"):
            got = cli._read_marker(run_marker.path())
            assert got["owner_started"] is not None
            assert got["owner_started"] == cli._process_started(
                console_proc.pid)
            assert cli._owner_verdict(console_proc.pid, got["owner_started"],
                                      markers=(MARK,)) == "console"
    finally:
        _stop(console_proc)


def test_the_first_run_is_written_before_the_owners_start_is_read(
        monkeypatch):
    """Reading the owner's start may run ps (seconds under load): the run's
    entry is on disk first, then written again with the start."""
    monkeypatch.setenv("FLUBNF_CONSOLE_PID", "4242")
    monkeypatch.setattr(run_marker, "_run_entries", {})
    monkeypatch.setattr(run_marker, "_owner_starts", {})
    seen = []

    def started(pid):
        got = _read(run_marker.path())
        seen.append((pid, got["owner_started"],
                     [r["kind"] for r in got["runs"]]))
        return BORN
    monkeypatch.setattr(cli, "_process_started", started)
    with run_marker.held("forecast", "r1"):
        assert seen == [(4242, None, ["forecast"])]
        assert _read(run_marker.path())["owner_started"] == BORN


def test_two_consoles_of_one_checkout_keep_their_own_markers(console):
    """A second console (a launch that could not read the first took a
    free port) has its own file: its runs never replace or remove the
    first's, so a later launch still sees the first one busy."""
    other = console.with_name(run_marker.name(5151))
    other.write_text(json.dumps({
        "version": 1, "server": 5152, "owner": 5151, "owner_started": BORN,
        "port": 8712, "runs": [{"kind": "season replay", "id": "2024-25",
                                "label": "", "started": time.time(),
                                "paused": False}]}), encoding="utf-8")
    before = other.read_text(encoding="utf-8")
    with run_marker.held("forecast", "r2"):
        assert _read(console)["owner"] == 4242
        assert other.read_text(encoding="utf-8") == before
    assert not console.exists()
    assert other.read_text(encoding="utf-8") == before


def test_overlapping_runs_each_have_an_entry(console):
    a = run_marker.begin("season replay", "2024-25")
    b = run_marker.begin("forecast", "r2")
    assert [r["kind"] for r in _read(console)["runs"]] == [
        "season replay", "forecast"]                 # oldest first
    run_marker.end(a)
    assert [r["id"] for r in _read(console)["runs"]] == ["r2"]
    run_marker.end(b)
    assert not console.exists()
    run_marker.end(b)                                # twice: nothing
    run_marker.end(None)


def test_note_fills_in_the_calling_threads_run(console):
    with run_marker.held("forecast", "", "2026-12-06"):
        other = []
        t = threading.Thread(target=lambda: other.append(
            run_marker.note(id="not-mine")))
        t.start()
        t.join()
        assert _read(console)["runs"][0]["id"] == ""  # another thread's
        run_marker.note(id="20261204T140210-ab12cd",
                        label="2026-12-06 · 53 locations")
        run = _read(console)["runs"][0]
        assert run["id"] == "20261204T140210-ab12cd"
        assert run["label"] == "2026-12-06 · 53 locations"
    run_marker.note(id="after")                      # no run: nothing
    assert not console.exists()


def test_naming_the_workroot_gives_the_marker_the_run_id(console, tmp_path):
    from app.ui import shared, state
    saved = {k: state._status.get(k)
             for k in ("running", "workroot", "run_label")}
    try:
        state._status["run_label"] = "2026-12-06 · Everywhere"
        with run_marker.held("forecast", "", "2026-12-06"):
            assert shared._name_workroot(
                tmp_path, "all:20261204T140210-ab12cd") is False
            run = _read(console)["runs"][0]
            assert run["id"] == "20261204T140210-ab12cd"
            assert run["label"] == "2026-12-06 · Everywhere"
    finally:
        state._status.update(saved)


def test_a_marked_worker_that_raises_still_removes_its_entry(console):
    seen = []

    @run_marker.marks("dataset replay",
                      ident=lambda ds, stamp, *a, **k: stamp,
                      label=lambda *a, **k: 1 / 0)    # a failing label
    def worker(ds, stamp, weeks=0):
        seen.append(_read(console)["runs"])
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        worker("ds1", "20261204-0101", weeks=3)
    (run,) = seen[0]
    assert (run["kind"], run["id"], run["label"]) == (
        "dataset replay", "20261204-0101", "")
    assert not console.exists()
    assert worker.run_marker_kind == "dataset replay"
    assert worker.__name__ == "worker"               # functools.wraps


def _refusing(monkeypatch, name, real, every=0.05):
    """run_marker.<name> refuses (Windows: another process has the file
    open) until the returned switch is cleared; the retry comes `every`
    seconds."""
    blocked = [True]

    def step(*args):
        if blocked[0]:
            raise PermissionError("held open by a reader")
        return real(*args)
    monkeypatch.setattr(run_marker, "_PAUSE_S", 0.0)
    monkeypatch.setattr(run_marker, "_REFLUSH_S", every)
    monkeypatch.setattr(run_marker, name, step)
    return blocked


def _retry_now():
    """Run the pending retry here, now (its timer cancelled)."""
    timer = run_marker._reflush[0]
    assert timer is not None                         # one was set
    timer.cancel()
    run_marker._again()


def test_a_write_that_is_refused_is_made_later(console, monkeypatch):
    blocked = _refusing(monkeypatch, "_replace", os.replace, every=3600)
    with run_marker.held("forecast"):
        assert not console.exists()
        assert [p.name for p in console.parent.iterdir()] == []  # temp gone
        _retry_now()                                 # still refused
        assert not console.exists()
        blocked[0] = False
        _retry_now()                                 # the retry lands it
        assert _read(console)["runs"][0]["kind"] == "forecast"
        assert run_marker._reflush[0] is None        # and stops
    assert not console.exists()


def test_a_removal_that_is_refused_is_made_later(console, monkeypatch):
    """The case that matters: a run ends while a reader holds the file. An
    idle console must not keep a file listing a run."""
    blocked = _refusing(monkeypatch, "_remove", os.unlink)
    with run_marker.held("forecast"):
        assert console.exists()
    assert _read(console)["runs"][0]["kind"] == "forecast"   # not yet
    blocked[0] = False
    assert _until(lambda: not console.exists())


def test_a_paused_season_replay_says_so_in_the_marker(
        console, monkeypatch, tmp_path):
    from app.core import retro
    monkeypatch.setattr(retro, "ON_HOLD", run_marker.paused)
    root = tmp_path / "2097-98"
    root.mkdir()
    retro.pause_path(root).write_text("")
    seen = []

    def wait(_s):
        seen.append(_read(console)["runs"][0]["paused"])
        retro.pause_path(root).unlink()              # Resume
    monkeypatch.setattr(retro, "_sleep", wait)
    with run_marker.held("season replay", "2097-98"):
        assert retro.hold_while_paused(root, poll_s=0) is True
        assert _read(console)["runs"][0]["paused"] is False
    assert seen == [True]


def test_a_stop_while_paused_still_ends_the_pause(console, monkeypatch,
                                                  tmp_path):
    from app.core import retro
    told = []
    monkeypatch.setattr(retro, "ON_HOLD", told.append)
    root = tmp_path / "2097-98"
    root.mkdir()
    retro.pause_path(root).write_text("")
    retro.stop_path(root).write_text("")
    with pytest.raises(retro.SeasonStopped):
        retro.hold_while_paused(root, poll_s=0)
    assert told == [True, False]


def test_the_season_worker_wires_the_pause_to_the_marker():
    src = (REPO / "app/ui/routes/retro.py").read_text(encoding="utf-8")
    body = src[src.index("def _retro_bg("):]
    assert body.index("retro.ON_HOLD = run_marker.paused") < body.index(
        "retro.run_season(")


# Every run kind, end to end through its real worker: the worker's first
# step that can be made to fail (its sleep guard) shows the marker listing
# it, and the raise shows the entry still goes.
def _workers():
    from app.ui import datasets_ui, pipeline
    from app.ui.routes import retro as retro_routes
    from app.ui.routes import sandbox as sandbox_routes
    return [
        ("forecast", "", pipeline._run_all, ("SPEC",)),
        ("own-data run", "", datasets_ui.run_worker, ("SPEC",)),
        ("dataset replay", "20261204-0101", datasets_ui.replay_worker,
         ("ds1", "20261204-0101", [], [], "all", 0, {})),
        ("season replay", "2097-98", retro_routes._retro_bg,
         ("2097-98", [], 1)),
        ("Sandbox experiment", "exp-1", sandbox_routes._experiment_go,
         ("exp-1", {}, {"cancel": False})),
    ]


@pytest.mark.parametrize("kind,ident,worker,args", _workers(),
                         ids=lambda v: v if isinstance(v, str) else "")
def test_every_run_worker_lists_its_run_while_it_runs(
        console, monkeypatch, kind, ident, worker, args):
    from app.core.runs import RunSpec
    from app.ui import pipeline
    from app.ui.retro_seasons import _retro_status
    seen = []

    # outside Exception: the forecast and own-data workers contain any
    # Exception raised in their setup (they release the claim and log it)
    class Guard(BaseException):
        pass

    def guard():
        seen.append(_read(console)["runs"])
        raise Guard()
    monkeypatch.setattr(pipeline, "_sleep_guard", guard)
    from app.core import retro
    monkeypatch.setattr(retro, "ON_HOLD", None)   # the season worker sets it
    spec = RunSpec(engine="all", forecast_date="2026-12-06", locations=["US"])
    args = tuple(spec if a == "SPEC" else a for a in args)
    try:
        with pytest.raises(Guard):
            worker(*args)
    finally:
        _retro_status.pop("2097-98", None)
    (run,) = seen[0]
    assert (run["kind"], run["id"]) == (kind, ident)
    assert worker.run_marker_kind == kind
    assert not console.exists()


def test_a_sandbox_fit_is_listed_while_prepared_and_while_it_runs(
        console, monkeypatch, tmp_path):
    from app.ui.routes import sandbox as sb
    seen = {}
    workroot = tmp_path / "sbx-20261204T010101"
    workroot.mkdir()

    def prepare(name, **kw):
        seen["prepare"] = _read(console)["runs"]
        return workroot

    def run(wr):
        seen["run"] = _read(console)["runs"]
    monkeypatch.setattr(sb.sandbox_mod, "prepare", prepare)
    monkeypatch.setattr(sb.sandbox_mod, "run", run)
    monkeypatch.setattr(sb.pipeline, "_sleep_guard", lambda: None)
    from app.ui import state
    saved = dict(state._status)                      # its notice, if any
    try:
        sb._sandbox_start("toy", particles=100, jitter=0.0,
                          forecast_weeks=1, seed=1)
        for t in threading.enumerate():
            if t.name == f"sandbox-{workroot.name}":
                t.join(10)
    finally:
        state._status.clear()
        state._status.update(saved)
    assert [(r["kind"], r["label"]) for r in seen["prepare"]] == [
        ("Sandbox fit", "toy")]
    assert [(r["kind"], r["id"], r["label"]) for r in seen["run"]] == [
        ("Sandbox fit", workroot.name, "toy")]
    assert not console.exists()
    assert sb._sandbox_status["running"] is None
    assert sb._sandbox_status["claim"] is None


def test_every_function_that_starts_a_run_is_marked():
    """Every run kind holds the sleep guard (pipeline._sleep_guard) from its
    start: each function under app/ that takes it is a marked worker, so a
    new kind cannot be added without the marker."""
    funcs = (ast.FunctionDef, ast.AsyncFunctionDef)

    def own_calls(fn):
        # the calls in `fn` itself, not in a function defined inside it
        todo, out = list(ast.iter_child_nodes(fn)), []
        while todo:
            n = todo.pop()
            if isinstance(n, funcs):
                continue
            if isinstance(n, ast.Call):
                out.append(n)
            todo.extend(ast.iter_child_nodes(n))
        return out

    def is_marks(d):
        f = getattr(d, "func", None)
        return (getattr(f, "attr", None) == "marks"
                and getattr(getattr(f, "value", None), "id", None)
                == "run_marker")

    takers = []
    for path in sorted((REPO / "app").rglob("*.py")):
        if "tests" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (not isinstance(node, funcs)
                    or node.name in ("_sleep_guard", "_windows_sleep_guard")):
                continue
            if not any(getattr(c.func, "attr", getattr(c.func, "id", None))
                       == "_sleep_guard" for c in own_calls(node)):
                continue
            marked = any(is_marks(d) for d in node.decorator_list)
            takers.append((f"{path.relative_to(REPO)}:{node.name}", marked))
    names = {n.split(":")[1] for n, _ in takers}
    assert {"_run_all", "run_worker", "replay_worker", "_retro_bg", "_go",
            "_experiment_go"} <= names, takers
    assert [n for n, marked in takers if not marked] == []


def test_the_sandbox_checks_before_a_thread_are_listed_too():
    """The Sandbox fit's preparation and the experiment's preflight run in
    the request, before their worker threads: each sits inside
    run_marker.held."""
    src = (REPO / "app/ui/routes/sandbox.py").read_text(encoding="utf-8")
    fit = src.index('with run_marker.held("Sandbox fit"')
    assert fit < src.index("sandbox_mod.prepare(name") < fit + 200
    exp = src.index('with run_marker.held("Sandbox experiment", eid)')
    assert exp < src.index("X.preflight(s, retro_root") < exp + 200


# ---------------------------------------------- the CLI half, stubbed

class _Table:
    """A process table for the takeover: pid -> (command line, parent)."""

    def __init__(self, monkeypatch, procs, ancestors=(), zombies=()):
        self.procs = dict(procs)
        self.killed = []
        self.swept = []
        self.forward = []
        self.shown = []
        monkeypatch.setattr(cli, "_pid_alive", lambda p: int(p) in self.procs)
        monkeypatch.setattr(cli, "_pid_zombie", lambda p: int(p) in zombies)
        monkeypatch.setattr(cli, "_process_started", lambda p: (
            self.procs.get(int(p), ()) + (None, None, None))[2])
        monkeypatch.setattr(cli, "_pid_cmdline",
                            lambda p: self.procs.get(int(p), ("", 0))[0])
        monkeypatch.setattr(cli, "_parent_pid",
                            lambda p: self.procs.get(int(p), ("", None))[1])
        monkeypatch.setattr(cli, "_ancestor_pids", lambda: set(ancestors))
        monkeypatch.setattr(cli, "_sweep_runner_groups",
                            lambda reg, wait=5.0: self.swept.append(reg))
        monkeypatch.setattr(cli, "_bring_forward",
                            lambda pid, *a, **k: self.forward.append(pid))
        monkeypatch.setattr(cli, "_show_refusal",
                            lambda text, *a, **k: self.shown.append(text))

        def kill(pid, sig):
            self.killed.append((pid, sig))
            self.procs.pop(int(pid), None)
        monkeypatch.setattr(os, "kill", kill)


def _state(tmp_path, pid=4242, owner=4242, server=4243, runs=None,
           raw=None, started=BORN):
    pf = tmp_path / "app.pid"
    if pid is not None:
        pf.write_text(str(pid))
    mk = tmp_path / run_marker.name(owner)
    if raw is not None:
        mk.write_text(raw)
    elif runs is not False:
        mk.write_text(json.dumps({
            "version": 1, "server": server, "owner": owner,
            "owner_started": started, "port": 8710,
            "runs": runs if runs is not None else [
                {"kind": "forecast", "id": "20261204T140210-ab12cd",
                 "label": "2026-12-06 · Everywhere",
                 "started": time.time()}]}))
    return pf, mk, tmp_path / "pf_runners.json"


LIVE = {4242: (CONSOLE, 1, BORN), 4243: (SERVER, 4242)}


def test_a_live_marker_refuses_the_takeover(tmp_path, monkeypatch, capsys):
    t = _Table(monkeypatch, LIVE)
    boot = tmp_path / "boot.txt"
    boot.write_text("FluBNF.app quit before the console started\n")
    monkeypatch.setenv("FLUBNF_BOOT_STATUS", str(boot))
    pf, mk, reg = _state(tmp_path)
    with pytest.raises(SystemExit) as e:
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert e.value.code == 0                 # clean for every launcher
    assert t.killed == [] and t.swept == []  # nothing signalled or swept
    assert pf.read_text() == "4242" and mk.exists()   # nothing removed
    assert boot.read_text() == ""            # the waiting Terminal stands down
    assert t.forward == [4242]               # the window is brought forward
    said = capsys.readouterr().err
    assert t.shown == [said.strip()]         # and an alert says the same
    assert "FluBNF is already open and running a forecast" in said
    assert "2026-12-06 · Everywhere, 20261204T140210-ab12cd" in said
    assert ("quit it first (close its window, or press Ctrl-C in its "
            "Terminal)") in said


def test_the_terminal_line_comes_before_the_alert(tmp_path, monkeypatch,
                                                  capsys):
    """On Windows the message box holds the launch for up to a minute: its
    cmd window already shows the line."""
    _Table(monkeypatch, LIVE)
    printed = []
    monkeypatch.setattr(cli, "_show_refusal", lambda text, *a, **k:
                        printed.append(capsys.readouterr().err))
    pf, mk, reg = _state(tmp_path)
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert "FluBNF is already open and running a forecast" in printed[0]


def test_a_console_serving_from_its_own_process_is_refused_too(
        tmp_path, monkeypatch):
    # the browser route, and every console on Windows: server == owner
    t = _Table(monkeypatch, {4242: (CONSOLE, 1, BORN)})
    pf, mk, reg = _state(tmp_path, server=4242)
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert t.killed == [] and t.swept == []


def test_a_busy_console_the_pidfile_does_not_name_is_not_swept(
        tmp_path, monkeypatch):
    """Two consoles of one checkout (a launch that could not read the first
    took a free port): the busy one is left running whatever app.pid says,
    since the sweep would stop its fits."""
    t = _Table(monkeypatch, {**LIVE, 5555: (CONSOLE, 1)})
    pf, mk, reg = _state(tmp_path, pid=5555)
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert t.killed == [] and t.swept == [] and mk.exists()


def test_every_consoles_marker_is_read(tmp_path, monkeypatch):
    """Two consoles of one checkout, and the marker of one that died
    mid-run: the busy console stops the launch even after a stale marker
    and though app.pid names the other; once its run ends, the launch
    takes over the one app.pid names and removes only the stale marker."""
    t = _Table(monkeypatch, {**LIVE, 5151: (CONSOLE, 1, BORN),
                             5152: (SERVER, 5151)})
    _, gone, _ = _state(tmp_path, owner=3131, server=3132)   # read first
    pf, mk, reg = _state(tmp_path, pid=5151)                 # 4242 is busy
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert t.killed == [] and t.swept == [] and mk.exists() and gone.exists()
    mk.unlink()                                   # 4242's run ended
    assert cli._terminate_predecessor(pf, runner_pids=reg, wait=0) is True
    assert t.killed[0] == (5151, signal.SIGTERM) and t.swept == [reg]
    assert not gone.exists()


def test_a_copy_of_a_marker_under_another_name_is_not_a_marker(
        tmp_path, monkeypatch):
    """A Finder duplicate or a sync-conflict copy of a live console's
    marker: its console never removes it, so it must not hold launches
    off after the run ends. The takeover removes it."""
    t = _Table(monkeypatch, LIVE)
    pf, mk, reg = _state(tmp_path)
    copy = mk.with_name("run_marker.4242 2.json")
    mk.rename(copy)
    assert cli._marker_files(pf) == [copy]
    assert cli._read_marker(copy) is None
    assert cli._terminate_predecessor(pf, runner_pids=reg, wait=0) is True
    assert t.killed[0] == (4242, signal.SIGTERM) and not copy.exists()


def test_a_takeover_removes_only_markers_of_consoles_that_are_gone(
        tmp_path, monkeypatch):
    _Table(monkeypatch, {**LIVE, 5151: (CONSOLE, 1, BORN)})
    _, kept, _ = _state(tmp_path, owner=4242, runs=[])   # live, between runs
    _, taken, _ = _state(tmp_path, owner=5151, server=5151)
    pf, gone, _ = _state(tmp_path, pid=5151, owner=3131, server=3131)
    cli._drop_stale_marker(pf, named=5151)
    assert kept.exists() and not taken.exists() and not gone.exists()


def test_the_launch_itself_reads_the_real_files(tmp_path, monkeypatch):
    """The call every launch makes, with no arguments: app.pid and the
    runner registry at their defaults (here moved to tmp_path)."""
    t = _Table(monkeypatch, LIVE)
    pf, mk, reg = _state(tmp_path)
    monkeypatch.setattr(cli, "APP_PID_FILE", pf)
    monkeypatch.setattr(cli, "PF_RUNNER_PIDS_FILE", reg)
    with pytest.raises(SystemExit) as e:
        cli._terminate_predecessor()
    assert e.value.code == 0
    assert t.killed == [] and t.swept == [] and mk.exists() and pf.exists()


def test_a_console_that_lost_its_pidfile_is_not_swept(tmp_path, monkeypatch):
    t = _Table(monkeypatch, LIVE)
    pf, mk, reg = _state(tmp_path, pid=None)
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert t.killed == [] and t.swept == []


@pytest.mark.parametrize("why,procs,kw", [
    ("no marker", LIVE, {"runs": False}),
    ("no runs listed", LIVE, {"runs": []}),
    ("garbage", LIVE, {"raw": "{not json"}),
    ("a list, not a record", LIVE, {"raw": "[1, 2]"}),
    ("an owner that is no pid", LIVE, {"raw": json.dumps(
        {"owner": True, "server": 4243, "runs": [{"kind": "forecast"}]})}),
    ("the server is gone", {4242: (CONSOLE, 1, BORN)}, {}),
    ("the server is not the console's child",
     {4242: (CONSOLE, 1, BORN), 4243: (SERVER, 999)}, {}),
    # a crashed server the window has not reaped yet: ps still lists it
    ("the server is a zombie",
     {4242: (CONSOLE, 1, BORN), 4243: ("<defunct>", 4242)}, {}),
    ("the server's pid is another program",
     {4242: (CONSOLE, 1, BORN), 4243: ("/usr/bin/vim notes.txt", 4242)}, {}),
    # the console died mid-run and a later console got its pid
    ("the owner's pid went to a later process",
     {4242: (CONSOLE, 1, "Fri Dec 4 16:30:00 2026"), 4243: (SERVER, 4242)},
     {}),
])
def test_a_stale_marker_does_not_stop_the_takeover(
        tmp_path, monkeypatch, why, procs, kw):
    t = _Table(monkeypatch, procs)
    pf, mk, reg = _state(tmp_path, **kw)
    victim = kw.get("pid", 4242)
    assert cli._terminate_predecessor(pf, runner_pids=reg, wait=0) is True
    assert t.killed[0] == (victim, signal.SIGTERM)   # taken over as today
    assert not pf.exists() and t.swept == [reg]
    assert not mk.exists()                           # stale: removed


@pytest.mark.parametrize("why,procs", [
    ("the console is gone", {4243: (SERVER, 4242)}),
    ("the pid is no console", {4242: ("/usr/bin/vim notes.txt", 1),
                               4243: (SERVER, 4242)}),
])
def test_a_dead_console_is_cleared_without_a_refusal(
        tmp_path, monkeypatch, why, procs):
    t = _Table(monkeypatch, procs)
    pf, mk, reg = _state(tmp_path)
    assert cli._terminate_predecessor(pf, runner_pids=reg, wait=0) is False
    assert t.killed == []
    assert not pf.exists() and not mk.exists() and t.swept == [reg]


@pytest.mark.parametrize("why,procs,kw", [
    ("the owner cannot be read", {4242: ("", 1), 4243: (SERVER, 4242)},
     {"started": None}),
    ("neither its start nor its command line can be read",
     {4242: ("", 1), 4243: (SERVER, 4242)}, {}),
    ("the server cannot be read", {4242: (CONSOLE, 1, BORN),
                                   4243: ("", None)}, {}),
])
def test_a_live_process_that_cannot_be_read_is_left_running(
        tmp_path, monkeypatch, why, procs, kw):
    """ps or WMI timing out under load: the launch stands down rather than
    stop a run it could not see. (A start that cannot be read counts so
    only where starts come from ps, as on macOS.)"""
    t = _Table(monkeypatch, procs)
    monkeypatch.setattr(cli, "_starts_always_readable",
                        lambda platform=None: False)
    pf, mk, reg = _state(tmp_path, **kw)
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert t.killed == [] and t.swept == [] and mk.exists()


@pytest.mark.parametrize("who", ["server", "owner"])
def test_a_zombie_is_gone_even_when_it_reads_as_nothing(tmp_path, monkeypatch,
                                                        who):
    """Linux: an unreaped process's /proc command line is empty, which would
    read as "cannot be read"; its state says it is gone."""
    pid = 4243 if who == "server" else 4242
    procs = {**LIVE, pid: ("", LIVE[pid][1])}
    t = _Table(monkeypatch, procs, zombies={pid})
    pf, mk, reg = _state(tmp_path, started=None)
    cli._terminate_predecessor(pf, runner_pids=reg, wait=0)
    assert not mk.exists() and t.swept == [reg]


def test_a_pid_whose_start_this_user_cannot_read_is_not_the_console(
        monkeypatch):
    """Windows and procfs: this user can always read its own processes'
    starts, so a pid reused by a service or another account's process (or
    hidden by /proc's hidepid) leaves its start and command line unread,
    and is not the console."""
    _Table(monkeypatch, {4242: ("", 1)})
    monkeypatch.setattr(cli, "_starts_always_readable",
                        lambda platform=None: True)
    assert cli._owner_verdict(4242, BORN) == "gone"
    assert cli._owner_verdict(4242, None) == "unknown"   # no start to read
    # macOS: ps timing out under load reads the same way, and is not gone
    monkeypatch.setattr(cli, "_starts_always_readable",
                        lambda platform=None: False)
    assert cli._owner_verdict(4242, BORN) == "unknown"


def test_where_a_start_can_always_be_read(tmp_path):
    root = tmp_path / "proc"
    assert cli._starts_always_readable("nt", proc_root=root) is True
    assert cli._starts_always_readable("posix", proc_root=root) is False
    (root / "self").mkdir(parents=True)              # procfs
    assert cli._starts_always_readable("posix", proc_root=root) is True


def test_a_reused_pid_hidden_from_this_user_is_taken_over(tmp_path,
                                                          monkeypatch):
    """Linux with /proc mounted hidepid (shared machines): a console killed
    mid-run left its marker, and its pid went to another account's
    process, alive to a probe but unreadable. Not a console: the launch
    goes ahead and removes the marker."""
    t = _Table(monkeypatch, {4242: ("", 1)})
    monkeypatch.setattr(cli, "_starts_always_readable",
                        lambda platform=None: True)
    pf, mk, reg = _state(tmp_path, server=4242)
    cli._terminate_predecessor(pf, runner_pids=reg, wait=0)
    assert t.killed == [] and not mk.exists() and t.swept == [reg]


def _proc(tmp_path, pid, state, start, comm="python3 (x) y"):
    root = tmp_path / "proc"
    (root / "self").mkdir(parents=True, exist_ok=True)
    (root / str(pid)).mkdir()
    rest = [state, "1", str(pid), str(pid), "0", "-1", "4194560", "100", "0",
            "0", "0", "1", "2", "0", "0", "20", "0", "1", "0", str(start),
            "1234", "56"]
    (root / str(pid) / "stat").write_text(
        f"{pid} ({comm}) {' '.join(rest)}\n")
    return root


@pytest.mark.skipif(os.name == "nt", reason="procfs reads are POSIX paths")
def test_linux_reads_a_start_and_a_zombie_from_procfs(tmp_path):
    root = _proc(tmp_path, 123, "S", 98765)
    _proc(tmp_path, 124, "Z", 98766)
    assert cli._process_started(123, proc_root=root) == "boot+98765"
    assert cli._process_started(123, proc_root=root) == "boot+98765"
    assert cli._pid_zombie(123, proc_root=root) is False
    assert cli._pid_zombie(124, proc_root=root) is True
    # gone from procfs: no start, not a zombie (and no ps)
    assert cli._process_started(999, proc_root=root) is None
    assert cli._pid_zombie(999, proc_root=root) is False


def test_a_command_line_that_times_out_once_is_read_again(tmp_path,
                                                          monkeypatch):
    t = _Table(monkeypatch, LIVE)
    reads = []

    def cmdline(pid):
        reads.append(pid)
        return "" if len(reads) == 1 else t.procs[int(pid)][0]
    monkeypatch.setattr(cli, "_pid_cmdline", cmdline)
    assert cli._owner_verdict(4242, None) == "console"
    assert reads == [4242, 4242]


def test_a_marker_read_that_is_refused_for_a_moment_is_tried_again(
        tmp_path, monkeypatch):
    pf, mk, reg = _state(tmp_path)
    real, refused = Path.read_text, []

    def read_text(self, *a, **k):
        if self == mk and not refused:
            refused.append(self)
            raise PermissionError("being replaced")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)
    got = cli._read_marker(mk, pause=0)
    assert refused and got["owner"] == 4242 and got["owner_started"] == BORN


def test_a_marker_naming_this_process_is_stale(tmp_path, monkeypatch):
    # Windows reuses pids: the new console can get its dead predecessor's
    me = os.getpid()
    t = _Table(monkeypatch, {me: (CONSOLE, 1, BORN)})
    pf, mk, reg = _state(tmp_path, pid=me, owner=me, server=me)
    assert cli._terminate_predecessor(pf, runner_pids=reg) is False
    assert t.killed == [] and not mk.exists()


def test_an_ancestor_is_never_a_busy_console(tmp_path, monkeypatch):
    t = _Table(monkeypatch, LIVE, ancestors={4242})
    pf, mk, reg = _state(tmp_path)
    assert cli._terminate_predecessor(pf, runner_pids=reg) is False
    assert t.killed == []


def test_an_idle_console_is_taken_over_as_before(tmp_path, monkeypatch):
    t = _Table(monkeypatch, LIVE)
    pf, mk, reg = _state(tmp_path, runs=False)
    assert cli._terminate_predecessor(pf, runner_pids=reg, wait=0) is True
    assert t.killed == [(4242, signal.SIGTERM)]
    assert not pf.exists() and t.swept == [reg]


def test_several_runs_are_named_by_the_oldest(tmp_path, monkeypatch, capsys):
    _Table(monkeypatch, LIVE)
    t0 = time.mktime((2026, 12, 4, 14, 2, 0, 0, 0, -1))
    pf, mk, reg = _state(tmp_path, runs=[
        {"kind": "forecast", "id": "r2", "label": "", "started": t0 + 60},
        {"kind": "season replay", "id": "2024-25", "label": "",
         "started": t0}])
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    said = capsys.readouterr().err
    assert ("running a season replay (2024-25), started at 14:02, and 1 more"
            in said)


def test_a_paused_replay_is_named_as_paused(tmp_path, monkeypatch, capsys):
    _Table(monkeypatch, LIVE)
    pf, mk, reg = _state(tmp_path, runs=[
        {"kind": "season replay", "id": "2024-25", "label": "",
         "started": time.time(), "paused": True}])
    with pytest.raises(SystemExit):
        cli._terminate_predecessor(pf, runner_pids=reg)
    assert ("FluBNF is already open and holding a paused season replay "
            "(2024-25)") in capsys.readouterr().err


@pytest.mark.parametrize("run,words", [
    ({"kind": "own-data run", "id": "r1", "label": "Clinic A"},
     "an own-data run (Clinic A, r1)"),
    ({"kind": "Sandbox fit", "id": "", "label": "toy"}, "a Sandbox fit (toy)"),
    ({"kind": "forecast", "id": "r1", "label": "r1"}, "a forecast (r1)"),
    ({}, "a run"),
    ({"kind": "season replay", "id": "2024-25", "paused": True},
     "a paused season replay (2024-25)"),
])
def test_run_words(run, words):
    assert cli._run_words(run) == words


def _appkit(seen, from_front=True, front=True):
    class App:
        def respondsToSelector_(self, name):
            return name == "activateFromApplication:options:"

        def activateFromApplication_options_(self, app, opts):
            seen.append(("from", app, opts))
            return from_front

        def activateWithOptions_(self, opts):
            seen.append(("with", opts))
            return True

    class Running:
        @staticmethod
        def runningApplicationWithProcessIdentifier_(pid):
            seen.append(pid)
            return App()

    class Workspace:
        @staticmethod
        def sharedWorkspace():
            return types.SimpleNamespace(
                frontmostApplication=lambda: "Terminal" if front else None)

    return types.SimpleNamespace(
        NSRunningApplication=Running, NSWorkspace=Workspace,
        NSApplicationActivateAllWindows=1,
        NSApplicationActivateIgnoringOtherApps=2)


# the real ones: conftest replaces them for every other test
_FORWARD = cli._bring_forward
_SHOW = cli._show_refusal


def test_bring_forward_asks_macos_and_never_raises():
    seen = []
    # macOS 14+: on behalf of the focused app (the launching Terminal)
    assert _FORWARD(4242, platform="darwin", appkit=_appkit(seen)) is True
    assert seen == [4242, ("from", "Terminal", 1)]
    seen.clear()                     # declined: the older request
    assert _FORWARD(4242, platform="darwin",
                    appkit=_appkit(seen, from_front=False)) is True
    assert seen == [4242, ("from", "Terminal", 1), ("with", 3)]
    seen.clear()
    assert _FORWARD(4242, platform="darwin",
                    appkit=_appkit(seen, front=False)) is True
    assert seen == [4242, ("with", 3)]
    assert _FORWARD(4242, platform="win32", appkit=_appkit(seen)) is False

    class Gone:
        NSRunningApplication = type("R", (), {
            "runningApplicationWithProcessIdentifier_":
                staticmethod(lambda pid: None)})
    assert _FORWARD(1, platform="darwin", appkit=Gone) is False
    assert _FORWARD(1, platform="darwin", appkit=object()) is False


def test_the_refusal_is_an_alert_on_macos_that_does_not_hold_the_launch():
    seen = []

    def popen(cmd, **kw):
        seen.append((cmd, kw))
    assert _SHOW("busy words", platform="darwin", popen=popen) is True
    ((cmd, kw),) = seen
    assert cmd[0] == "/usr/bin/osascript" and cmd[-1] == "busy words"
    assert any("display alert" in c and "giving up after" in c for c in cmd)
    assert kw["start_new_session"] is True       # not tied to the Terminal

    def broken(cmd, **kw):
        raise OSError("no osascript")
    assert _SHOW("busy words", platform="darwin", popen=broken) is False


def test_the_refusal_is_a_message_box_on_windows():
    seen = []
    user32 = types.SimpleNamespace(MessageBoxW=lambda *a: seen.append(a))
    assert _SHOW("busy words", platform="win32", user32=user32) is True
    assert seen == [(None, "busy words", cli.REFUSAL_TITLE, 0x50040)]
    assert _SHOW("busy words", platform="linux") is False


# ------------------------------------------------ the launch commands

def test_the_window_server_is_told_its_console(monkeypatch):
    import socket
    seen = {}

    class Proc:
        pid = 1

        def terminate(self):
            pass

        def wait(self, timeout=None):
            pass

    def popen(cmd, **kw):
        seen.update(kw)
        return Proc()
    sock = socket.socket()
    try:
        cli._start_window_server(sock, 8713, popen=popen, platform="posix")
    finally:
        sock.close()
    assert seen["env"]["FLUBNF_CONSOLE_PID"] == str(os.getpid())
    assert seen["env"]["FLUBNF_CONSOLE_PORT"] == "8713"
    assert os.environ["FLUBNF_CONSOLE_PID"] == ""    # not this process
    assert run_marker._console_set is None


def test_a_server_on_a_thread_is_told_its_console(monkeypatch):
    import uvicorn
    ran = threading.Event()

    class Server:
        def __init__(self, config):
            pass

        def run(self, sockets=None):
            ran.set()
    monkeypatch.setattr(uvicorn, "Server", Server)
    cli._start_window_server(None, 8714, platform="nt")
    assert ran.wait(5)
    assert run_marker._console_set == (os.getpid(), 8714)
    # told directly: nothing this process starts inherits it
    assert os.environ["FLUBNF_CONSOLE_PID"] == ""


def test_a_refused_launch_never_writes_the_pidfile(monkeypatch):
    """The browser route: the refusal (a SystemExit from the takeover) ends
    the launch before the pidfile, the port and the server."""
    import uvicorn
    done = []
    monkeypatch.setitem(sys.modules, "webview", None)   # no pywebview
    monkeypatch.setattr(cli, "_no_window_toolkit", lambda platform=None: False)

    def refused(*a, **k):
        raise SystemExit(0)
    for name, stand_in in {
            "_trace": lambda msg: None,
            "_terminate_predecessor": refused,
            "_write_pidfile": lambda *a, **k: done.append("pidfile"),
            "_pick_port": lambda *a, **k: done.append("port")}.items():
        monkeypatch.setattr(cli, name, stand_in)
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: done.append("run"))
    with pytest.raises(SystemExit) as e:
        cli.app_serve(port=8710)
    assert e.value.code == 0 and done == []


def test_a_refused_window_launch_writes_nothing(monkeypatch):
    """The native window (macOS, Windows): the refusal ends the launch
    before the pidfile, the port and the server."""
    done = []
    webview = types.ModuleType("webview")
    webview.settings = {}
    monkeypatch.setitem(sys.modules, "webview", webview)

    def refused(*a, **k):
        raise SystemExit(0)
    for name, stand_in in {
            "_trace": lambda msg: None,
            "_windows_mshtml_only": lambda: False,
            "_name_mac_process": lambda *a, **k: None,
            "_terminate_predecessor": refused,
            "_write_pidfile": lambda *a, **k: done.append("pidfile"),
            "_bind_app_socket": lambda *a, **k: done.append("port"),
            "_start_window_server": lambda *a, **k: done.append("server"),
    }.items():
        monkeypatch.setattr(cli, name, stand_in)
    with pytest.raises(SystemExit) as e:
        cli.app_window(port=8710)
    assert e.value.code == 0 and done == []


# ------------------------------------------------- real processes (POSIX)

def _spawn(code, *extra):
    proc = subprocess.Popen([sys.executable, "-c", code, *extra],
                            stdout=subprocess.PIPE, text=True)
    t0 = time.time()
    while time.time() - t0 < 10 and extra and not all(
            m in cli._pid_cmdline(proc.pid) for m in extra):
        time.sleep(0.02)
    return proc


def _stop(*procs):
    for p in procs:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()


@pytest.mark.skipif(os.name != "posix", reason="a child server is POSIX only")
def test_real_processes_a_busy_console_survives_a_second_launch(tmp_path):
    """A console (marked command line) whose server is its child: while the
    marker lists a run, a launch leaves both alive; once the marker is gone
    the same launch takes the console over."""
    parent = _spawn(
        "import subprocess, sys, time\n"
        "c = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(60)', 'flubnf.window_server'])\n"
        "print(c.pid, flush=True)\n"
        "time.sleep(60)\n", MARK)
    child = None
    try:
        child = int(parent.stdout.readline())
        assert _until(lambda: "window_server" in cli._pid_cmdline(child))
        born = cli._process_started(parent.pid)
        assert born and born == cli._process_started(parent.pid)
        pf, mk, reg = _state(tmp_path, pid=parent.pid, owner=parent.pid,
                             server=child, started=born)
        with pytest.raises(SystemExit) as e:
            cli._terminate_predecessor(pf, markers=(MARK,), wait=0.5)
        assert e.value.code == 0
        assert parent.poll() is None and cli._pid_alive(child)
        assert pf.exists() and mk.exists()
        mk.unlink()                                  # the run ended
        assert cli._terminate_predecessor(pf, markers=(MARK,),
                                          wait=0.5) is True
        assert parent.wait(timeout=10) != 0
    finally:
        _stop(parent)
        if child:
            try:
                os.kill(child, signal.SIGKILL)
            except OSError:
                pass


@pytest.mark.skipif(os.name != "posix", reason="POSIX process probes")
def test_real_processes_a_crashed_server_the_window_holds_is_stale(tmp_path):
    """The server child died mid-run and the window has not reaped it: ps
    still lists the pid, as a zombie, with the console as its parent."""
    parent = _spawn(
        "import subprocess, sys, time\n"
        "c = subprocess.Popen([sys.executable, '-c', 'pass', "
        "'flubnf.window_server'])\n"
        "print(c.pid, flush=True)\n"
        "time.sleep(60)\n", MARK)
    try:
        child = int(parent.stdout.readline())
        assert _until(lambda: cli._pid_zombie(child))
        assert cli._pid_alive(child)                 # unreaped
        pf, mk, reg = _state(tmp_path, pid=parent.pid, owner=parent.pid,
                             server=child,
                             started=cli._process_started(parent.pid))
        assert cli._terminate_predecessor(pf, markers=(MARK,),
                                          wait=0.5) is True
        assert parent.wait(timeout=10) != 0
        assert not mk.exists()
    finally:
        _stop(parent)


@pytest.mark.skipif(os.name != "posix", reason="POSIX process probes")
def test_real_processes_a_later_process_with_the_pid_is_not_the_console(
        tmp_path):
    """A marker whose recorded start is not its owner's: the pid went to
    another process. The takeover goes ahead (as it always did for a pid
    in app.pid)."""
    console_proc = _spawn("import time; time.sleep(60)", MARK)
    try:
        assert cli._process_started(console_proc.pid)
        pf, mk, reg = _state(tmp_path, pid=console_proc.pid,
                             owner=console_proc.pid, server=console_proc.pid,
                             started="Thu Jan 1 00:00:00 1970")
        assert cli._terminate_predecessor(pf, markers=(MARK,),
                                          wait=0.5) is True
        assert console_proc.wait(timeout=10) != 0
        assert not mk.exists()
    finally:
        _stop(console_proc)


def test_the_start_of_a_process_that_is_gone_is_unknown():
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    assert cli._process_started(gone.pid) is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX process probes")
def test_real_processes_a_dead_server_leaves_a_stale_marker(tmp_path):
    console_proc = _spawn("import time; time.sleep(60)", MARK)
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    try:
        # the owner's own start: only the dead server makes it stale
        pf, mk, reg = _state(tmp_path, pid=console_proc.pid,
                             owner=console_proc.pid, server=gone.pid,
                             started=cli._process_started(console_proc.pid))
        assert cli._terminate_predecessor(pf, markers=(MARK,),
                                          wait=0.5) is True
        assert console_proc.wait(timeout=10) != 0
        assert not mk.exists() and not pf.exists()
    finally:
        _stop(console_proc)
