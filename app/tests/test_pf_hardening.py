"""Field hardening of the PF paths. Four failure modes:

  * Paths with a space cannot be written in pf.conf (PyBNF's grammar splits
    bng_command/output_dir on whitespace); prepare() substitutes the Windows
    8.3 short form and refuses legibly elsewhere.
  * collect() skips cells whose status is a failure, and downgrades torn
    trajectory files to recorded failures instead of crashing the assembly.
  * prepare() contains failures per location (e.g. the MA/MN/WV reporting
    pause) instead of aborting the whole grid.
  * Runners lead their own process groups and are recorded for the relaunch
    sweep (flubnf/cli.py::_sweep_runner_groups); a failed week keeps its
    evidence instead of being pruned.
"""
import json
import os
import subprocess
import sys
import time
import types
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                            # noqa: E402

from app.core import horizons as hz                      # noqa: E402
from app.core import reclaim, retro                      # noqa: E402
from app.core.engines import pf                          # noqa: E402


# ------------------------------------------------------- conf-safe paths

def test_conf_safe_path_passes_space_free_paths_unchanged():
    assert pf.conf_safe_path("/a/b/c") == "/a/b/c"
    assert pf.conf_safe_path(Path("/a/b/c")) == str(Path("/a/b/c"))
    assert pf.conf_safe_path("C:\\x\\y", _platform="win32") == "C:\\x\\y"


def test_a_spaced_path_is_refused_legibly_where_no_short_form_exists(
        monkeypatch):
    """POSIX refuses too (the grammar limit is platform-independent), naming
    the path and the remedy instead of an engine ParseException."""
    with pytest.raises(RuntimeError) as e:
        pf.conf_safe_path("/Users/John Smith/flubnf", _platform="linux")
    msg = str(e.value)
    assert "John Smith" in msg and "space" in msg
    assert "Move the FluBNF folder" in msg
    # Windows with 8.3 short-name creation disabled is the same dead end
    monkeypatch.setattr(pf, "_short_path_win", lambda s: None)
    with pytest.raises(RuntimeError, match="8.3"):
        pf.conf_safe_path("C:\\Users\\John Smith\\f", _platform="win32")


def test_windows_substitutes_the_8dot3_short_form(monkeypatch):
    monkeypatch.setattr(pf, "_short_path_win",
                        lambda s: "C:\\Users\\JOHNSM~1\\flubnf")
    assert pf.conf_safe_path("C:\\Users\\John Smith\\flubnf",
                             _platform="win32") == "C:\\Users\\JOHNSM~1\\flubnf"
    # a short form that still carries a space is no rescue
    monkeypatch.setattr(pf, "_short_path_win", lambda s: "C:\\st ill\\x")
    with pytest.raises(RuntimeError):
        pf.conf_safe_path("C:\\Users\\John Smith\\f", _platform="win32")


def test_short_path_win_sizes_its_buffer_through_the_wide_api():
    """GetShortPathNameW: sizing call with no buffer, then a fill of exactly
    that size; a zero from either means no short form."""
    short = "C:\\USERS\\JOHNSM~1"
    sizes = []

    def api(s, buf, n):
        sizes.append(n)
        if buf is None:
            return len(short) + 1
        buf.value = short
        return len(short)

    assert pf._short_path_win("C:\\Users\\John Smith", _api=api) == short
    assert sizes == [0, len(short) + 1]
    assert pf._short_path_win("x", _api=lambda *a: 0) is None
    assert pf._short_path_win(
        "x", _api=lambda s, buf, n: 5 if buf is None else 0) is None


@pytest.mark.skipif(os.name == "nt", reason="Windows substitutes the 8.3 "
                    "short form instead of refusing; covered by the unit "
                    "tests above")
def test_prepare_refuses_a_spaced_workroot_before_any_state_is_touched(
        tmp_path):
    spec = type("S", (), {"forecast_date": "2098-11-07"})()
    with pytest.raises(RuntimeError) as e:
        pf.prepare(spec, tmp_path / "has space" / "wr")
    assert "has space" in str(e.value)


# ------------------------------------------- per-location prepare containment

class _State:
    """The bits of StateSetup that prepare() actually touches."""

    def __init__(self):
        self.times = [12, 13, 14]   # true offsets: newest = the as-of week
        self.observed = [4.0, 5.0, 6.0]
        self.n_obs = 3
        self.last_week_offset = 14
        self.i0 = 5e-3          # prepare() records the anchor it used
        self.rhomult = 0.05


def _spec(locations, replicates=2):
    return type("S", (), {
        "forecast_date": "2098-11-07", "season_start": "2098-08-01",
        "weeks_to_drop": 0, "drop_same_day": False,
        "locations": list(locations), "replicates": replicates,
        "particles": 100, "jitter": 0.3,
        "observable_mode": "integrated", "extra": None})()


def _prep_env(monkeypatch, tmp_path, resolve, netgen_fails_for=()):
    """Hub-free prepare(): fakes for resolve_state, the materializer, the
    exp writer, the vintage path, and the netgen subprocess (which writes
    m.net unless the cell directory is on the fail list)."""
    import app.core.data as data
    import flubnf.sihrs_fit as sf

    def fake_materialize(s, template, out_path, suffix, extra_tokens=None,
                         **kw):
        p = Path(out_path)
        p.write_text("begin parameters\nend parameters\n")
        return p

    real_run = pf.subprocess.run

    def fake_netgen(cmd, *a, **kw):
        # only prepare's BNG2.pl call: the patch is the subprocess module's
        # own, so a thread of the console's (its version probe) would
        # otherwise land here and write m.net into the checkout
        if not (cmd and cmd[0] == "perl"):
            return real_run(cmd, *a, **kw)
        cwd = Path(kw.get("cwd", "."))
        if cwd.name not in netgen_fails_for:
            (cwd / "m.net").write_text("# net\n")
        return types.SimpleNamespace(stdout="", returncode=0)

    monkeypatch.setattr(sf, "resolve_state", resolve)
    monkeypatch.setattr(sf, "materialize_model", fake_materialize)
    monkeypatch.setattr(sf, "write_exp",
                        lambda s, p: Path(p).write_text("# t v\n"))
    vfile = tmp_path / "vintage.csv"
    vfile.write_text("date,location,location_name,value\n")
    monkeypatch.setattr(data, "vintage_path", lambda d: str(vfile))
    monkeypatch.setattr(pf.subprocess, "run", fake_netgen)


def test_one_unresolvable_state_costs_itself_not_the_run(monkeypatch,
                                                         tmp_path):
    """One state resolve_state refuses (the MA/MN/WV pattern) costs only its
    own cells, and the failure is recorded under its tag."""
    def resolve(loc, **kw):
        if loc == "Bad State":
            raise ValueError(f"no observations for {loc} in window")
        return _State()

    _prep_env(monkeypatch, tmp_path, resolve)
    w = tmp_path / "wr"
    cells = pf.prepare(_spec(["Ohio", "Bad State"]), w)

    assert [c["key"] for c in cells] == ["Ohio_r0", "Ohio_r1"]
    assert json.loads((w / "cells.json").read_text()) == cells
    failures = pf.read_prepare_failures(w)
    assert set(failures) == {"Bad_State"}
    assert failures["Bad_State"].startswith("FAIL: prepare: ")
    assert "no observations for Bad State" in failures["Bad_State"]


def test_a_location_that_fails_mid_replicate_leaves_no_partial_cells(
        monkeypatch, tmp_path):
    """Containment is per LOCATION: a netgen failure on replicate 2 leaves
    no replicate-1 cell beside the recorded failure. Replicate 2 runs
    BNG2.pl only when its model differs from replicate 1's (an identical
    one gets copies of replicate 1's network files), so its model differs
    here."""
    import flubnf.sihrs_fit as sf
    _prep_env(monkeypatch, tmp_path, lambda loc, **kw: _State(),
              netgen_fails_for=("Flaky_r1",))
    same = sf.materialize_model

    def materialize(s, template, out_path, suffix, extra_tokens=None, **kw):
        p = same(s, template, out_path, suffix, extra_tokens, **kw)
        if Path(out_path).parent.name == "Flaky_r1":
            p.write_text(p.read_text() + "# replicate 2\n")
        return p
    monkeypatch.setattr(sf, "materialize_model", materialize)
    w = tmp_path / "wr"
    cells = pf.prepare(_spec(["Ohio", "Flaky"]), w)

    assert [c["key"] for c in cells] == ["Ohio_r0", "Ohio_r1"]
    failures = pf.read_prepare_failures(w)
    assert set(failures) == {"Flaky"}
    assert "netgen failed" in failures["Flaky"]


def _bng_command(root: Path) -> str:
    """The bng_command line of the one pf.conf under ``root``."""
    (conf,) = root.glob("*/pf.conf")
    (line,) = [ln for ln in conf.read_text().splitlines()
               if ln.startswith("bng_command")]
    return line.split("=", 1)[1].strip()


@pytest.mark.skipif(os.name == "nt", reason="making a link needs a right "
                    "Windows does not give by default")
def test_the_engine_gets_the_file_a_linked_bng2_points_at(monkeypatch,
                                                          tmp_path):
    """conda puts a link to BNG2.pl in its bin folder. PyBNF sets BNGPATH
    to the folder of the path in the conf, so the link's own folder, which
    holds no Perl2, failed every fit."""
    real = tmp_path / "share" / "bionetgen" / "BNG2.pl"
    real.parent.mkdir(parents=True)
    real.write_text("#!/usr/bin/perl\n")
    (tmp_path / "bin").mkdir()
    link = tmp_path / "bin" / "BNG2.pl"
    link.symlink_to(Path("..") / "share" / "bionetgen" / "BNG2.pl")
    _prep_env(monkeypatch, tmp_path, lambda loc, *a, **kw: _State())
    # a whole BioNetGen folder whose BNG2.pl is a link works as it is
    whole = tmp_path / "whole" / "BNG2.pl"
    (whole.parent / "Perl2").mkdir(parents=True)
    whole.symlink_to(real)
    for given, where, want in ((link, "linked", os.path.realpath(real)),
                               (real, "plain", str(real)),
                               (whole, "beside", str(whole))):
        monkeypatch.setattr("flubnf.settings.BNG", given)
        pf.prepare(_spec(["Alaska"], replicates=1), tmp_path / where)
        assert _bng_command(tmp_path / where) == want
    # Home's "Component versions" reads the version beside the file too
    from app.ui import versions
    (real.parent / "VERSION").write_text("2.5.1\n")
    monkeypatch.setattr("flubnf.settings.BNG", link)
    assert versions._component_versions()["bionetgen"] == "2.5.1"


def test_every_location_failing_prepare_still_raises_loudly(monkeypatch,
                                                            tmp_path):
    def resolve(loc, **kw):
        raise ValueError(f"{loc}: all weeks are NaN (reporting pause?)")

    _prep_env(monkeypatch, tmp_path, resolve)
    w = tmp_path / "wr"
    with pytest.raises(RuntimeError, match=r"all 2 location\(s\)"):
        pf.prepare(_spec(["A State", "B State"]), w)
    assert set(pf.read_prepare_failures(w)) == {"A_State", "B_State"}


def test_a_single_location_run_reraises_its_one_error_verbatim(monkeypatch,
                                                               tmp_path):
    """One location has nothing to continue with: its error is re-raised
    verbatim (callers pin type and text)."""
    def resolve(loc, **kw):
        raise ValueError(f"no observations for {loc} in window")

    _prep_env(monkeypatch, tmp_path, resolve)
    with pytest.raises(ValueError, match="no observations for Ohio"):
        pf.prepare(_spec(["Ohio"]), tmp_path / "wr")


# --------------------------------------------------- the execute-level fold

def _fake_pybnf(root: Path, body: str) -> Path:
    """A pybnf whose ParticleFilter.run does whatever the test needs."""
    pkg = root / "fake_pybnf" / "pybnf"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "parse.py").write_text("def load_config(p):\n    return p\n")
    (pkg / "pf.py").write_text(
        "import os, time\n"
        "class ParticleFilter:\n"
        "    def __init__(self, cfg):\n"
        "        self.cfg = cfg\n"
        "    def run(self, _):\n" + body)
    return root / "fake_pybnf"


@pytest.fixture
def engine(tmp_path, monkeypatch):
    """The engine venv, faked: this interpreter and a stub pybnf."""
    monkeypatch.delenv(pf.WIDTH_ENV, raising=False)
    monkeypatch.setattr(pf, "PY310", Path(sys.executable))
    monkeypatch.setattr(pf, "_sleep", lambda _s: time.sleep(0.02))

    def install(body):
        monkeypatch.setattr(pf, "PYBNF_PF", _fake_pybnf(tmp_path, body))
    return install


def _grid(w: Path, n: int) -> list:
    cells = []
    for i in range(n):
        d = w / f"cell_{i}"
        d.mkdir(parents=True)
        (d / "pf.conf").write_text("")
        cells.append({"key": f"cell_{i}", "dir": str(d), "n_obs": 1,
                      "particles": 100})
    (w / "cells.json").write_text(json.dumps(cells))
    return cells


def test_prepare_failures_flow_into_the_merged_status(engine, tmp_path):
    """Prepare-stage failures ride in execute()'s merged status beside the
    fit statuses (keys cannot collide: cell keys carry _r<rep>)."""
    engine("        pass\n")
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 2)
    (w / pf.PREPARE_FAILURES_NAME).write_text(json.dumps(
        {"Bad_State": "FAIL: prepare: no observations"}))
    out = pf.execute(w, width=2)
    assert out["Bad_State"] == "FAIL: prepare: no observations"
    assert out["cell_0"] == out["cell_1"] == "ok"
    assert json.loads((w / "pf_status.json").read_text()) == out


def test_a_grid_of_only_prepare_failures_still_surfaces_them(engine,
                                                             tmp_path):
    engine("        pass\n")
    w = tmp_path / "wr"
    w.mkdir()
    (w / "cells.json").write_text("[]")
    (w / pf.PREPARE_FAILURES_NAME).write_text(json.dumps(
        {"Bad_State": "FAIL: prepare: no observations"}))
    out = pf.execute(w)
    assert out == {"Bad_State": "FAIL: prepare: no observations"}
    assert json.loads((w / "pf_status.json").read_text()) == out


# ------------------------------------------------- collect() torn-file guard

def _traj_cell(w: Path, key: str, loc: str, content) -> dict:
    """One cell directory shaped the way collect() reads it. `content` is
    the trajectory file's text, or None for no file at all."""
    d = w / key
    runs = d / "out" / "Results" / "PF" / "Runs"
    runs.mkdir(parents=True)
    if content is not None:
        (runs / "sim_traj_noise.txt").write_text(content)
    return {"key": key, "dir": str(d), "location": loc, "n_obs": 3,
            "particles": 100, "last_observed": 10.0}


#: two particles over 7 columns; the fit origin is column 2 (value 2), so the
#: anchor scale is 10/2 = 5 and h PHYSICAL weeks ahead pools to (2+h)*5. In
#: canonical keys the anchor is hz.ORIGIN and that week is str(h-1), so "0"
#: is the first forecast (15.0).
_GOOD_TRAJ = "0 1 2 3 4 5 6\n0 1 2 3 4 5 6\n"


def test_collect_skips_cells_whose_recorded_status_is_a_failure(tmp_path):
    """A failed cell's leftover empty trajectory crashed assembly for every
    cell; the recorded status is consulted first, so it is not read."""
    w = tmp_path / "wr"
    w.mkdir()
    cells = [_traj_cell(w, "Ohio_r0", "Ohio", _GOOD_TRAJ),
             _traj_cell(w, "Ohio_r1", "Ohio", "")]
    (w / "cells.json").write_text(json.dumps(cells))
    status = {"Ohio_r0": "ok", "Ohio_r1": "FAIL: synthetic engine crash"}
    (w / "pf_status.json").write_text(json.dumps(status))

    out = pf.collect(w)
    assert sorted(out) == ["Ohio"]
    assert out["Ohio"][hz.ORIGIN] == [10.0, 10.0]   # only the ok replicate
    assert out["Ohio"]["3"] == [30.0, 30.0]         # and its last horizon
    # the failed cell keeps its own FAIL reason (not re-recorded)
    assert json.loads((w / "pf_status.json").read_text()) == status


def test_a_torn_trajectory_downgrades_to_a_recorded_failure(tmp_path):
    """Empty, single-row (1-D to genfromtxt) and ragged files under an ok
    status become recorded per-cell failures, not crashes."""
    w = tmp_path / "wr"
    w.mkdir()
    cells = [_traj_cell(w, "Ohio_r0", "Ohio", _GOOD_TRAJ),
             _traj_cell(w, "Ohio_r1", "Ohio", ""),
             _traj_cell(w, "Ohio_r2", "Ohio", "0 1 2 3 4 5 6\n"),
             _traj_cell(w, "Ohio_r3", "Ohio", "0 1 2 3 4 5 6\n0 1\n")]
    (w / "cells.json").write_text(json.dumps(cells))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")      # genfromtxt's empty-file warning
        out = pf.collect(w)
    assert out["Ohio"][hz.ORIGIN] == [10.0, 10.0]   # the healthy cell survives
    recorded = json.loads((w / "pf_status.json").read_text())
    assert set(recorded) == {"Ohio_r1", "Ohio_r2", "Ohio_r3"}
    for v in recorded.values():
        assert v.startswith("FAIL:")
        assert "excluded from assembly" in v


def test_collect_reads_the_retrospective_markers_too(tmp_path):
    """The replay path's cells_done/<key>.json markers are honoured too, and
    the skip records nothing new."""
    w = tmp_path / "wr"
    w.mkdir()
    cells = [_traj_cell(w, "Ohio_r0", "Ohio", _GOOD_TRAJ),
             _traj_cell(w, "Ohio_r1", "Ohio", "")]
    (w / "cells.json").write_text(json.dumps(cells))
    retro.mark_cell_done(w, "Ohio_r0", "ok")
    retro.mark_cell_done(w, "Ohio_r1", "FAIL: synthetic engine crash")

    out = pf.collect(w)
    assert out["Ohio"][hz.ORIGIN] == [10.0, 10.0]
    assert not (w / "pf_status.json").exists()


def test_a_newest_week_of_zero_keeps_the_filters_draws(tmp_path):
    """A newest reported week of 0 made the anchor scale 0, so every sample
    at every horizon became 0: a point mass at 0 whatever the filter
    forecast (every zero-anchor location-week of the 2023-26 replays). The
    forecast scale is now 1 there; the origin block stays pinned to the
    reported 0, so the Oracle step reads m_0 = y_T = 0 and stays identity.
    A positive anchor is scaled exactly as before."""
    from flubnf import oracle as fo
    w = tmp_path / "wr"
    w.mkdir()
    zero = _traj_cell(w, "Hawaii_r0", "Hawaii", _GOOD_TRAJ)
    zero["last_observed"] = 0.0
    cells = [zero, _traj_cell(w, "Ohio_r0", "Ohio", _GOOD_TRAJ)]
    (w / "cells.json").write_text(json.dumps(cells))
    out = pf.collect(w)
    # the origin is the report; the horizons are unscaled (h physical
    # weeks ahead of the anchor column's 2 read 2+h)
    assert out["Hawaii"][hz.ORIGIN] == [0.0, 0.0]
    for h in hz.HORIZONS:
        assert out["Hawaii"][h] == [float(3 + int(h))] * 2
    cq = fo.cell_quantities(out["Hawaii"][hz.ORIGIN],
                            [out["Hawaii"][h] for h in hz.HORIZONS])
    assert cq["m0"] == 0.0 and not cq["eligible"]
    assert out["Ohio"][hz.ORIGIN] == [10.0, 10.0]
    assert out["Ohio"]["3"] == [30.0, 30.0]


def test_a_statusless_workroot_reads_every_cell_as_before(tmp_path):
    """An older workroot with no statuses reads every healthy cell."""
    w = tmp_path / "wr"
    w.mkdir()
    cells = [_traj_cell(w, "Ohio_r0", "Ohio", _GOOD_TRAJ),
             _traj_cell(w, "Ohio_r1", "Ohio", _GOOD_TRAJ)]
    (w / "cells.json").write_text(json.dumps(cells))
    out = pf.collect(w)
    assert out["Ohio"][hz.ORIGIN] == [10.0] * 4     # both replicates pooled


# --------------------------------------------- runner process-group plumbing

def test_runner_popen_kwargs_puts_a_runner_in_its_own_group():
    # `env` aside (every runner gets one: test_perl_bng_env, test_codegen_cache)
    def _no_env(kw):
        return {k: v for k, v in kw.items() if k != "env"}
    posix = pf.runner_popen_kwargs({}, _os_name="posix")
    assert _no_env(posix) == {"start_new_session": True}
    nt = pf.runner_popen_kwargs({"creationflags": 0x4000}, _os_name="nt")
    assert nt["creationflags"] == 0x4000 | pf._CREATE_NEW_PROCESS_GROUP
    # the base kwargs ride along untouched
    both = pf.runner_popen_kwargs({"close_fds": True}, _os_name="posix")
    assert _no_env(both) == {"close_fds": True, "start_new_session": True}


def test_record_and_unrecord_runner_pids_round_trip(tmp_path):
    reg = tmp_path / "reg.json"
    a = types.SimpleNamespace(pid=111111, args=["nice", "-n", "5", "py",
                                                "/w/pf_runner_0.py"])
    b = types.SimpleNamespace(pid=222222, args=["py", "/w/runner_1.py"])
    pf.record_runner_pids([a, b], path=reg)
    rec = json.loads(reg.read_text())
    assert rec["111111"]["runner"].endswith("pf_runner_0.py")
    assert rec["222222"]["runner"].endswith("runner_1.py")
    if os.name == "posix":
        assert rec["111111"]["pgid"] == 111111
    pf.unrecord_runner_pids([a], path=reg)
    assert set(json.loads(reg.read_text())) == {"222222"}
    # never fatal, even against a registry that is not there
    pf.unrecord_runner_pids([b], path=tmp_path / "absent.json")


def _spy_popen(monkeypatch, needle: str):
    """Every runner subprocess started, with its kwargs."""
    made = []
    real = subprocess.Popen

    def spy(*a, **k):
        p = real(*a, **k)
        cmd = [str(c) for c in a[0]]
        if any(needle in c and c.endswith(".py") for c in cmd):
            made.append({"cmd": cmd, "kwargs": k, "proc": p})
        return p

    monkeypatch.setattr(pf.subprocess, "Popen", spy)
    return made


@pytest.mark.skipif(os.name != "posix",
                    reason="start_new_session is the POSIX spelling; the "
                           "Windows creationflags branch is unit-tested "
                           "above")
def test_execute_runners_lead_their_own_sessions_and_are_registered(
        engine, tmp_path, monkeypatch):
    """During a run the registry names every runner (pid, pgid, script);
    afterwards it is empty, so a sweep never chases recycled pids."""
    engine("        time.sleep(30)\n")
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 4)
    made = _spy_popen(monkeypatch, "pf_runner")
    seen = {}

    def press(_s):
        if not seen:
            seen["reg"] = json.loads(pf.RUNNER_PIDS_FILE.read_text())
            (w / "STOP").touch()
        time.sleep(0.02)

    monkeypatch.setattr(pf, "_sleep", press)
    with pytest.raises(pf.RunStopped):
        pf.execute(w, width=2)

    assert len(made) == 2
    for m in made:
        assert m["kwargs"].get("start_new_session") is True
    live = seen["reg"]
    assert set(live) == {str(m["proc"].pid) for m in made}
    for pid_s, meta in live.items():
        assert meta["pgid"] == int(pid_s)
        assert meta["runner"].endswith(".py")
        assert "pf_runner_" in meta["runner"]
    # the finally unrecorded them
    assert json.loads(pf.RUNNER_PIDS_FILE.read_text()) == {}


@pytest.mark.skipif(os.name != "posix",
                    reason="start_new_session is the POSIX spelling")
def test_retro_runners_lead_their_own_sessions_and_are_registered(
        tmp_path, monkeypatch):
    """retro._launch_runners starts and registers runners exactly as the
    forecast path does."""
    monkeypatch.setattr(pf, "PY310", Path(sys.executable))
    wd = tmp_path / "wk"
    wd.mkdir()
    halt = wd / "HALT"
    halt.touch()                    # the launched runner exits immediately
    made = _spy_popen(monkeypatch, "runner_")
    shards = [[{"key": "c0", "dir": str(tmp_path)}]]
    procs = retro._launch_runners(wd, shards, halt)
    try:
        assert len(made) == 1
        assert made[0]["kwargs"].get("start_new_session") is True
        rec = json.loads(pf.RUNNER_PIDS_FILE.read_text())
        assert set(rec) == {str(procs[0].pid)}
        assert rec[str(procs[0].pid)]["runner"].endswith("runner_0.py")
        for p in procs:
            p.wait(20)
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait()


# ------------------------------------- a failed week keeps its evidence

SEASON = "2098-99"
W1 = "2098-11-07"


def _stub_week(monkeypatch, statuses, prepare_failures=None):
    """run_week with stubbed engines, runners that mark the given statuses,
    and optionally a prepare-failures file."""
    def fake_prepare(spec, wd):
        wd = Path(wd)
        cells = [{"key": k, "dir": str(wd / k)} for k in statuses]
        (wd / "cells.json").write_text(json.dumps(cells))
        if prepare_failures:
            (wd / pf.PREPARE_FAILURES_NAME).write_text(
                json.dumps(prepare_failures))
        return cells

    class Runner:
        def __init__(self, wd, shard):
            self.wd, self.shard = Path(wd), list(shard)

        def poll(self):
            for c in self.shard:
                retro.mark_cell_done(self.wd, c["key"], statuses[c["key"]])
            return 0

        def kill(self):
            pass

    monkeypatch.setattr(retro.pf_engine, "prepare", fake_prepare)
    monkeypatch.setattr(retro.pf_engine, "collect",
                        lambda wd: {"Ohio": {"0": [1.0]}})
    # the Oracle step needs a vintage this hub-free test lacks: stub it
    monkeypatch.setattr(retro.oracle_mod, "apply_week",
                        lambda s, asof, wd, **kw: (s, {"applied": True,
                                                       "bank": {"label": "stub"}}))
    monkeypatch.setattr(retro.an_engine, "run",
                        lambda spec: {"Ohio": {"1": {0.5: 2.0}}})
    monkeypatch.setattr(retro, "_launch_runners",
                        lambda wd, shards, halt: [Runner(wd, s)
                                                  for s in shards])
    monkeypatch.setattr(retro, "_sleep", lambda s: None)
    pruned = []
    monkeypatch.setattr(reclaim, "prune_week",
                        lambda wd: pruned.append(Path(wd)) or 0)
    return pruned


def test_a_week_with_failed_cells_keeps_its_evidence(tmp_path, monkeypatch):
    """A week with failures keeps everything (inputs a rerun or autopsy
    needs); nothing is pruned."""
    pruned = _stub_week(monkeypatch, {"cell_0": "ok",
                                      "cell_1": "FAIL: synthetic crash"})
    root = tmp_path / SEASON
    out = retro.run_week(root, SEASON, W1, ["Ohio"], width=1)

    assert out["pf_failures"] == {"cell_1": "FAIL: synthetic crash"}
    assert pruned == []                          # nothing was reclaimed
    wd = root / "weeks" / W1
    assert (wd / "cells.json").is_file()         # the evidence survives
    assert (wd / retro.CELL_DONE_DIRNAME).is_dir()
    assert "cell_1" in (root / "failures.log").read_text()


def test_a_clean_week_is_still_pruned(tmp_path, monkeypatch):
    """A clean week is still pruned (pins the guard's polarity)."""
    pruned = _stub_week(monkeypatch, {"cell_0": "ok", "cell_1": "ok"})
    root = tmp_path / SEASON
    out = retro.run_week(root, SEASON, W1, ["Ohio"], width=1)
    assert "pf_failures" not in out
    assert pruned == [root / "weeks" / W1]


def test_prepare_stage_failures_reach_the_weeks_failure_record(tmp_path,
                                                               monkeypatch):
    """A prepare-stage failure (no cell, no marker) reaches the week's
    failure record and blocks pruning."""
    pruned = _stub_week(monkeypatch, {"cell_0": "ok"},
                        prepare_failures={"Bad_State":
                                          "FAIL: prepare: no observations"})
    root = tmp_path / SEASON
    out = retro.run_week(root, SEASON, W1, ["Ohio"], width=1)
    assert out["pf_failures"] == {"Bad_State":
                                  "FAIL: prepare: no observations"}
    assert pruned == []


def test_a_cell_collect_could_not_read_reaches_the_weeks_failure_record(
        tmp_path, monkeypatch):
    """A cell whose fit marker says ok but that collect could not read
    (recorded in pf_status.json, its location left out of the samples) is
    named with its reason in the week's failure record and in failures.log,
    and the week is not pruned. An ok entry in pf_status.json is not a
    failure."""
    why = "FAIL: no forecast output (test)"
    pruned = _stub_week(monkeypatch, {"Ohio_r0": "ok", "Utah_r0": "ok"})

    def fake_collect(wd):
        # what collect leaves behind: Utah_r0 recorded as it skips the cell
        (Path(wd) / "pf_status.json").write_text(
            json.dumps({"Ohio_r0": "ok"}), encoding="utf-8")
        pf._record_collect_failure(Path(wd), "Utah_r0", why)
        return {"Ohio": {"0": [1.0]}}

    monkeypatch.setattr(retro.pf_engine, "collect", fake_collect)
    root = tmp_path / SEASON
    out = retro.run_week(root, SEASON, W1, ["Ohio", "Utah"], width=1)
    assert out["pf_failures"] == {"Utah_r0": why}
    assert retro.read_week_samples(root, W1)["pf_failures"] == {
        "Utah_r0": why}
    assert "Utah_r0" in (root / "failures.log").read_text()
    assert pruned == []


def test_a_week_of_only_torn_trajectories_is_refused_not_stored_empty():
    """Markers can say ok while collect() downgrades every trajectory, so the
    storage refusal must trigger on empty pf_samples alone, with both
    branches refusing. Source pin: the guard sits mid-run_week."""
    import inspect
    from app.core import retro
    src = inspect.getsource(retro.run_week)
    guard = src.split("pf_samples = pf_engine.collect(wd)")[1]
    head = guard.split("raise RuntimeError")[0]
    assert "if not pf_samples:" in head, (
        "the storage refusal is again conditioned on recorded failures, "
        "so a week of collect-downgraded cells stores empty and silent")
    assert guard.count("the week is not stored") >= 2, (
        "one of the two refusal branches lost its refusal")
