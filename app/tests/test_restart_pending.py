"""The build a run records, and no start while an update waits for a restart.

After a pull the running app holds the old code and loads the rest from the
new, so a run started then is made by neither build. Every route that starts
or resumes a run, a replay or an experiment asks
app/ui/shared._refuse_if_restart_pending first; the first test walks the POST
routes, so a new one that starts work without asking fails here. A run's row
records the build it was started on, the one checked out, edited files, and a
build that moved while it ran (app/core/runs.app_build).
"""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import app.core.runs as runs                                 # noqa: E402
from app.core import retro                                   # noqa: E402
from app.core.runs import Ledger, RunSpec                    # noqa: E402
from app.ui import datasets_ui, pipeline, retro_seasons      # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import shared, state, versions                   # noqa: E402
from app.ui.routes import retro as retro_routes              # noqa: E402
from app.ui.routes import sandbox as sandbox_routes          # noqa: E402

from test_datasets_ui import stored                          # noqa: E402
from test_oracle_step import ASOF, console, hubfiles         # noqa: E402,F401
from test_retro_archive import (SEASON, _roots,              # noqa: E402
                                _season_tree, _tree_snapshot)
from test_ui_layout import route_contexts                    # noqa: E402

client = TestClient(srv.app)


# --- every route that starts work asks first ------------------------------------------

HELPER = "app.ui.shared:_refuse_if_restart_pending"

#: what a route calls, itself or through app/ui, when it starts or resumes
#: work: a ledger row opened, the replay drivers, a held replay let go, the
#: Sandbox's fit and Oracle step, an experiment's replay
STARTS = {"open_run", "app.core.retro:run_season", "app.core.retro:clear_pause",
          "app.core.custom_retro:run", "app.core.experiments:replay",
          "app.core.experiments:run", "app.core.sandbox:run",
          "app.core.sandbox:oracle_step"}

#: the routes the walk finds today: one it stops finding means the walk went
#: blind, not that the route needs no question
KNOWN = {"/run", "/runs/{run_id}/rerun", "/run/dataset", "/retro/run",
         "/retro/{season}/resume", "/retro/dataset/run", "/sandbox/run",
         "/sandbox/models/{name}/run", "/sandbox/runs/{run_id}/oracle",
         "/sandbox/experiments"}

_FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def _module(p: Path) -> str:
    return ".".join(p.relative_to(REPO).with_suffix("").parts)


def _imports(nodes, modules) -> dict:
    """The names imports bind: a module's dotted path, or "module:name"."""
    out = {}
    for n in nodes:
        if isinstance(n, ast.Import):
            for a in n.names:
                out[a.asname or a.name.split(".")[0]] = (
                    a.name if a.asname else a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom) and n.module:
            for a in n.names:
                full = f"{n.module}.{a.name}"
                out[a.asname or a.name] = (
                    full if full in modules else f"{n.module}:{a.name}")
    return out


def _calls(source=None) -> tuple:
    """({"module:function": what it names}, {POST path: its handler}) of
    app/ui; `source` adds a module's text under a made-up name."""
    modules = {_module(p) for d in ("app", "flubnf")
               for p in (REPO / d).rglob("*.py")}
    trees = {_module(p): ast.parse(p.read_text(encoding="utf-8"))
             for p in (REPO / "app" / "ui").rglob("*.py")}
    if source:
        trees["app.ui.routes.made_up"] = ast.parse(source)
    graph, posts = {}, {}
    for mod, tree in trees.items():
        top = _imports((n for n in ast.walk(tree)
                        if isinstance(n, (ast.Import, ast.ImportFrom))
                        and n.col_offset == 0), modules)
        funcs = {n.name for n in tree.body if isinstance(n, _FUNC)}
        for f in (n for n in tree.body if isinstance(n, _FUNC)):
            names = {**top, **_imports(ast.walk(f), modules)}
            refs = set()
            for n in ast.walk(f):
                if isinstance(n, ast.Name):
                    if n.id in funcs:
                        refs.add(f"{mod}:{n.id}")
                    elif ":" in names.get(n.id, ""):
                        refs.add(names[n.id])
                elif isinstance(n, ast.Attribute):
                    if n.attr == "open_run":
                        refs.add("open_run")
                    at = names.get(getattr(n.value, "id", ""), ":")
                    if ":" not in at:
                        refs.add(f"{at}:{n.attr}")
            graph[f"{mod}:{f.name}"] = refs
            for d in f.decorator_list:
                if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                        and d.func.attr == "post"):
                    posts[d.args[0].value] = f"{mod}:{f.name}"
    return graph, posts


def _starting(source=None) -> dict:
    """{POST path that starts work: whether it asks the helper}."""
    graph, posts = _calls(source)

    def reached(at):
        seen, todo = set(), [at]
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += graph.get(x, ())
        return seen
    got = {path: reached(h) for path, h in posts.items()}
    return {p: HELPER in r for p, r in got.items() if r & STARTS}


def test_every_route_that_starts_work_asks_about_a_restart_first():
    _, posts = _calls()
    assert set(posts) == {r.path for r in route_contexts(srv.app)
                          if "POST" in (getattr(r, "methods", None) or ())}, (
        "a POST route the walk does not see")
    got = _starting()
    assert set(got) >= KNOWN, "the walk no longer finds these starting work"
    assert [p for p, asks in got.items() if not asks] == [], (
        "these start or resume work and never call "
        "shared._refuse_if_restart_pending")


def test_the_walk_finds_a_new_route_that_does_not_ask():
    new = '''
from app.core import retro
from app.ui import pipeline
@router.post("/again")
def again(background):
    def go():
        retro.run_season("r", "s", [])
    background.add_task(go)
@router.post("/through")
def through():
    return _then()
def _then():
    pipeline._run_all(None)
@router.post("/harmless")
def harmless():
    retro.available_seasons()
'''
    got = _starting(new)
    assert {p: got[p] for p in ("/again", "/through")} == {
        "/again": False, "/through": False}
    assert "/harmless" not in got


# --- what each of them answers ----------------------------------------------------------

WHY = "FluBNF was updated after it was opened"


@pytest.fixture
def pending(monkeypatch):
    """An update landed under the running app; whatever would start is
    recorded instead."""
    monkeypatch.delenv("FLUBNF_STALE_RUNS", raising=False)
    monkeypatch.setattr(versions, "_restart_needed", lambda fresh=False: fresh)
    before, seasons = dict(state._status), dict(retro_seasons._retro_status)
    claims = dict(retro_seasons._retro_claim_at)
    for k in ("flash", "flash_kind", "flash_detail"):
        state._status.pop(k, None)
    state._status["running"] = None
    started = []

    def record(name):
        return lambda *a, **k: started.append(name)
    monkeypatch.setattr(pipeline, "_run_all", record("run"))
    monkeypatch.setattr(datasets_ui, "run_worker", record("dataset run"))
    monkeypatch.setattr(datasets_ui, "replay_worker", record("dataset replay"))
    monkeypatch.setattr(retro, "run_season", record("replay"))
    monkeypatch.setattr(retro, "clear_pause", record("resume"))
    monkeypatch.setattr(sandbox_routes.sandbox_mod, "prepare",
                        record("sandbox"))
    monkeypatch.setattr(sandbox_routes.sandbox_mod, "oracle_step",
                        record("oracle"))
    yield started
    state._status.clear()
    state._status.update(before)
    # a replay let start holds its season, which refuses the next module's
    retro_seasons._retro_status.clear()
    retro_seasons._retro_status.update(seasons)
    retro_seasons._retro_claim_at.clear()
    retro_seasons._retro_claim_at.update(claims)
    shared._invalidate_scans()


def _refused(started, prefix, path, detail=None, **form):
    r = client.post(path, data=form, follow_redirects=False)
    assert r.status_code == 303, r.text[:300]
    assert state._status.get("flash") == f"{prefix}: {WHY}.", path
    assert state._status["flash_kind"] == "warn"
    assert state._status["flash_detail"] == (detail or shared.RESTART_FIRST)
    assert started == [] and state._status["running"] is None
    return r


def test_a_run_is_not_started_and_the_form_is_kept(pending):
    _refused(pending, "Not run", "/run", forecast_date="2098-01-04",
             locations="Ohio", replicates="2")
    # the reopened app shows what was asked for
    assert state._last_form["replicates"] == "2"
    from app.ui import forecast_aids
    assert str(forecast_aids.load_last_form().get("replicates")) == "2"


def test_a_rerun_is_not_started(pending):
    _refused(pending, "Not re-run", "/runs/20980104T000000-abcdef/rerun")


@pytest.mark.parametrize("mode", ["archive", "discard"])
@pytest.mark.parametrize("stale", [True, False])
def test_a_replay_is_not_started_and_its_weeks_stay(
        pending, tmp_path, monkeypatch, pf_engine_ready, mode, stale):
    """The same form moves or deletes the season's results once nothing
    stands in the way (stale False), so what keeps them is the refusal."""
    roots = _roots(tmp_path, monkeypatch)
    root = _season_tree(roots, SEASON)
    before = _tree_snapshot(root)
    monkeypatch.setattr(retro_routes, "_retro_bg",
                        lambda *a, **k: pending.append("replay"))
    form = {"season": SEASON, "mode": mode, "confirm": SEASON,
            "knob.groundhog.zero_anchor": "abstain"}
    if stale:
        _refused(pending, "Not started", "/retro/run", **form)
        assert _tree_snapshot(root) == before
        assert [p.name for p in roots.iterdir()] == [SEASON]
    else:
        monkeypatch.setenv("FLUBNF_STALE_RUNS", "1")
        client.post("/retro/run", data=form, follow_redirects=False)
        assert pending == ["replay"] and not (root / "weeks").exists()


def test_a_paused_replay_is_not_let_go(pending):
    _refused(pending, "Not resumed", "/retro/2024-25/resume",
             detail=shared.RESTART_FIRST + " The replay's finished weeks are "
             "kept, and the reopened app resumes it from them.")


def test_own_data_is_not_started(pending, tmp_path, monkeypatch):
    from app.core import datasets as D
    monkeypatch.setattr(D, "ROOT", tmp_path / "datasets")
    ds = stored()
    state._status.pop("flash")
    _refused(pending, "Not run", "/run/dataset", dataset=ds.id,
             forecast_date=ds.forecast_dates()[-1], locations="all",
             engine="analogue")
    state._status.pop("flash")
    _refused(pending, "Not started", "/retro/dataset/run", dataset=ds.id)


def test_a_sandbox_fit_or_step_is_not_started(pending, monkeypatch):
    _refused(pending, "Not started", "/sandbox/run", model="mine")
    state._status.pop("flash")
    monkeypatch.setattr(sandbox_routes, "_sandbox_save_posted",
                        lambda *a, **k: True)
    r = client.post("/sandbox/models/mine/run", data={"model_bngl": "x"},
                    follow_redirects=False)
    # the edits are saved first, as for any refused run
    assert r.status_code == 303 and pending == []
    assert state._status["flash"] == (
        f"Saved mine.  Not started: {WHY}.")
    state._status.pop("flash")
    monkeypatch.setattr(sandbox_routes.sandbox_mod, "run_dir", lambda r: r)
    monkeypatch.setattr(sandbox_routes.sandbox_mod, "results",
                        lambda d: {"meta": {"model": "mine"}})
    _refused(pending, "Oracle step not applied", "/sandbox/runs/r1/oracle")


def test_an_experiment_is_not_started(pending, monkeypatch):
    from app.core import experiments as X
    monkeypatch.setattr(X, "read", lambda raw: {"model": "mine"})
    monkeypatch.setattr(X, "experiment_id", lambda s: "mine-2024-25")
    monkeypatch.setattr(X, "find", lambda eid: None)
    monkeypatch.setattr(X, "preflight",
                        lambda *a, **k: pytest.fail("it was checked"))
    monkeypatch.setattr(sandbox_routes, "_student", lambda: None)
    said = f"{WHY}: quit the app fully and reopen it first (MACHINE)"
    r = client.post("/sandbox/experiments", data={"model": "mine"},
                    headers={"accept": "application/json"})
    assert r.json()["ok"] is False and said in r.json()["text"]
    assert state._sandbox_status.get("experiment") is None
    # a student's queued one is the runner's to make, in its own process
    queued = []
    monkeypatch.setattr(sandbox_routes, "_student", lambda: "ada")
    monkeypatch.setattr(sandbox_routes, "_experiment_queue",
                        lambda *a: queued.append(a) or {"ok": True})
    client.post("/sandbox/experiments", data={"model": "mine"},
                headers={"accept": "application/json"})
    assert len(queued) == 1


def test_work_on_the_app_itself_may_start_anyway(pending, monkeypatch):
    assert shared._refuse_if_restart_pending(flash=False) == WHY
    monkeypatch.setenv("FLUBNF_STALE_RUNS", "1")
    assert shared._refuse_if_restart_pending() == ""
    assert "flash" not in state._status


@pytest.mark.parametrize("disk, running, needed", [
    ("aaaaaaa", "aaaaaaa", False),
    ("bbbbbbb", "aaaaaaa", True),
    ("aaaaaaaa1", "aaaaaaa", False),     # git's short ids grow with a clone
    ("aaaaaaa", "aaaaaaaa1", False),
    ("", "aaaaaaa", False),              # no git to ask
    ("bbbbbbb", "", False)])
def test_an_update_is_another_commit(disk, running, needed, monkeypatch):
    monkeypatch.setattr(versions, "_repo_sha_on_disk", lambda: disk)
    assert versions._restart_needed(running=running) is needed


def test_a_start_reads_the_commit_now(monkeypatch):
    """Not the page's answer of up to 10 seconds ago."""
    disk = ["aaaaaaa"]
    monkeypatch.setattr(versions, "_repo_sha", lambda: disk[0])
    versions._repo_sha_on_disk.cache_clear()
    try:
        assert not versions._restart_needed(running="aaaaaaa")
        disk[0] = "bbbbbbb"
        assert not versions._restart_needed(running="aaaaaaa")    # the page's
        assert versions._restart_needed(fresh=True, running="aaaaaaa")
    finally:
        versions._repo_sha_on_disk.cache_clear()


# --- the record ---------------------------------------------------------------------------

def _git(cwd, *args) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid",
         *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def clone(tmp_path):
    d = tmp_path / "clone"
    d.mkdir()
    _git(d, "init", "-q", ".")
    (d / "a.py").write_text("1\n")
    (d / "é b.py").write_text("1\n")
    _git(d, "add", ".")
    _git(d, "commit", "-qm", "one")
    return d


def test_the_record_names_both_builds_and_the_edits(clone):
    head = _git(clone, "rev-parse", "--short", "HEAD")
    (clone / "new.txt").write_text("not tracked\n")
    assert runs.app_build("1234567", clone) == {
        "running": "1234567", "disk": head, "edited": 0}
    (clone / "a.py").write_text("2\n")
    (clone / "é b.py").write_text("2\n")
    got = runs.app_build(head, clone)
    assert got["edited"] == 2 and got["running"] == got["disk"] == head
    assert got["files"] == ["a.py", "é b.py"]


def test_a_renamed_file_is_one_edit_under_its_new_name(clone):
    _git(clone, "mv", "a.py", "c.py")
    (clone / "é b.py").write_text("2\n")
    got = runs.app_build("", clone)
    assert (got["edited"], got["files"]) == (2, ["c.py", "é b.py"])


def test_the_edits_are_read_without_gits_lock(clone):
    (clone / ".git" / "index.lock").write_text("")
    (clone / "a.py").write_text("2\n")
    assert runs.app_build("", clone)["edited"] == 1
    assert (clone / ".git" / "index.lock").exists()


def test_a_folder_without_git_records_no_edits(tmp_path):
    got = runs.app_build("", tmp_path)
    assert got["edited"] is None and "files" not in got


@pytest.mark.parametrize("rec, words", [
    (None, "abc1234"),
    ({}, "abc1234"),
    ({"running": "abc1234", "disk": "abc1234", "edited": 0}, "abc1234"),
    ({"running": "abc12345", "disk": "abc1234", "edited": None}, "abc1234"),
    ({"running": "unknown", "ended": "unknown", "edited": "x"}, "abc1234"),
    ({"edited": 1, "files": ["a.py"]}, "abc1234 with local edits to a.py"),
    ({"edited": 5, "files": ["a", "b", "c", "d", "e"]},
     "abc1234 with local edits to a, b, c and 2 more"),
    ({"edited": 1}, "abc1234 with 1 local edit"),
    ({"edited": 2}, "abc1234 with 2 local edits"),
    ({"running": "fff0000"}, "abc1234; the app was started on fff0000"),
    ({"running": "abc1234", "ended": "ddd1111"},
     "abc1234; the code moved to ddd1111 while the run was going"),
])
def test_the_build_in_words(rec, words):
    assert runs.app_build_words("abc1234", rec) == words
    assert runs.version_pairs("abc1234", {"app_build": rec})[0] == (
        "app build", words)


def _open(ev, at="abc1234", monkeypatch=None):
    monkeypatch.setattr(runs, "_git_sha", lambda repo: at)
    led = Ledger()
    return led, led.open_run(RunSpec(engine="all", forecast_date="2098-01-04"),
                             Path("pending"), ev)


def test_a_build_that_moves_under_a_run_is_recorded(monkeypatch):
    ev = {"engines": "pf", "app_build": {"running": "abc1234",
                                         "disk": "abc1234", "edited": 0}}
    led, rid = _open(ev, monkeypatch=monkeypatch)
    led.note_build(rid)
    assert json.loads(led.row(rid)["engine_versions"]) == ev
    monkeypatch.setattr(runs, "_git_sha", lambda repo: "ddd1111")
    led.close_run(rid, "ok", {})
    got = json.loads(led.row(rid)["engine_versions"])
    assert got == {**ev, "app_build": {**ev["app_build"], "ended": "ddd1111"}}
    said = "abc1234; the code moved to ddd1111 while the run was going"
    # the weekly report and the run's page both read the row
    assert ("app build", said) in pipeline._build_pairs(led.row(rid))
    assert f"<dd>{said}</dd>" in client.get(f"/runs/{rid}").text


def test_the_weekly_report_names_a_build_that_moved(
        console, monkeypatch):                               # noqa: F811
    """The report is written before the run closes."""
    import app.core.engines.pf as pf_engine
    at, seen = ["abc1234"], []
    monkeypatch.setattr(runs, "_git_sha", lambda repo: at[0])
    monkeypatch.setattr(versions, "_engine_versions_for_ledger",
                        lambda e: {"app_build": {"running": "abc1234"}})

    def fit(w):
        at[0] = "ddd1111"                    # a pull, while the filter runs
        return {"Ohio_r0": "ok", "Utah_r0": "ok"}
    monkeypatch.setattr(pf_engine, "execute", fit)
    monkeypatch.setattr(pipeline, "_write_weekly_report", lambda *a, **k:
                        seen.append(pipeline._build_pairs(Ledger().rows(1)[0])))
    pipeline._run_all(RunSpec(engine="all", forecast_date=ASOF,
                              locations=["Ohio", "Utah"],
                              extra={"mode": "realtime"}))
    assert Ledger().rows(1)[0]["status"] == "ok"
    assert [p[0] for p in seen] == [(
        "app build",
        "abc1234; the code moved to ddd1111 while the run was going")]


def test_a_row_without_the_record_is_left_alone(monkeypatch):
    led, rid = _open({"engines": "pf"}, monkeypatch=monkeypatch)
    monkeypatch.setattr(runs, "_git_sha", lambda repo: "ddd1111")
    led.close_run(rid, "ok", {})
    assert json.loads(led.row(rid)["engine_versions"]) == {"engines": "pf"}
    assert led.row(rid)["status"] == "ok"
    led.note_build("no such run")


def test_a_runs_versions_are_read_as_it_starts(monkeypatch):
    """Not what the app found when it was opened: the engine may have been
    updated since, and one that cannot be read now is not recorded."""
    kept = dict(versions.VERSIONS)
    monkeypatch.setattr(versions, "refresh_engine_build", lambda: {})
    monkeypatch.setattr(runs, "app_build", lambda running: {"running": running})
    try:
        versions.VERSIONS.update(pybnf="1.0", bngsim="0.1", bionetgen="2.0")
        monkeypatch.setattr(versions, "_engine_component_versions",
                            lambda: {"pybnf": "1.1", "bngsim": "not installed"})
        got = versions._engine_versions_for_ledger("pf,analogue")
        assert got["pybnf"] == versions.VERSIONS["pybnf"] == "1.1"
        assert "bngsim" not in got and "bionetgen" not in got
        assert got["app_build"] == {"running": versions.RUNNING_SHA}
    finally:
        versions.VERSIONS.clear()
        versions.VERSIONS.update(kept)


# --- an update is said once -----------------------------------------------------------------

def test_the_build_of_the_last_launch(tmp_path, monkeypatch):
    f = tmp_path / "component_versions.json"
    monkeypatch.setattr(versions, "_VERSIONS_SNAPSHOT", f)
    assert versions._updated_from("abc1234") == ""       # a first launch
    for was, said in (("abc1234", ""), ("abc12345", ""), ("ddd1111", "ddd1111")):
        f.write_text(json.dumps({"app_build": was}))
        assert versions._updated_from("abc1234") == said
    f.write_text("[")
    assert versions._updated_from("abc1234") == ""


#: a process of its own, on a commit it is told: the notice is queued as the
#: server loads, and the warm thread then keeps this launch's build
_LAUNCH = """
import subprocess, sys
real = subprocess.run
def run(cmd, *a, **k):
    if cmd[:2] == ["git", "rev-parse"]:
        return subprocess.CompletedProcess(cmd, 0, sys.argv[1] + "\\n", "")
    return real(cmd, *a, **k)
subprocess.run = run
import threading
threading.Thread.start = lambda self: None
from app.ui import server, state, versions
print("FLASH", state._status.get("flash"))
versions._component_versions = lambda: {}
versions.refresh_engine_build = lambda: {}
versions._warm_versions()
"""


def test_the_first_page_after_an_update_says_so(tmp_path):
    def launch(sha):
        out = subprocess.run(
            [sys.executable, "-c", _LAUNCH, sha], cwd=REPO, timeout=120,
            capture_output=True, text=True,
            env={**os.environ, "FLUBNF_STATE_DIR": str(tmp_path),
                 "PYTHONPATH": str(REPO)})
        assert "FLASH" in out.stdout, out.stderr
        return out.stdout[out.stdout.index("FLASH"):].strip()
    assert launch("ddd1111") == "FLASH None"             # a first launch
    assert launch("ddd1111") == "FLASH None"
    assert launch("abc1234") == (
        "FLASH FluBNF now runs build abc1234; the last launch ran ddd1111.")
    assert launch("abc1234") == "FLASH None"             # said once
