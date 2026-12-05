"""The particle filter grid's time budget: active time, the budget in full,
the stall test past it, the ceiling, and what a grid the budget ends
leaves behind.

The budget counts active time: each poll adds the seconds since the last
one, never more than ACTIVE_STEP_S, so a computer asleep for an hour counts
as one poll. Every grid has its budget (budget_seconds) in full; past it
the grid goes on while cells keep finishing, and the stall test ends it
once none has for a multiple of the slowest cell the cost model predicts;
the ceiling (ceiling_seconds) bounds the whole. A forecast's grid ends with
what finished (execute returns the status; it raises only when no cell is
"ok"); a replay week's round raises, and every finished fit keeps its
marker for the resumed week.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                                 # noqa: E402

from app.core import retro                                    # noqa: E402
from app.core.engines import pf                               # noqa: E402
from app.tests.test_pf_shards import _fake_pybnf, _grid       # noqa: E402


@pytest.fixture
def engine(tmp_path, monkeypatch):
    """The engine venv, faked as test_pf_shards fakes it: this interpreter
    and a stub pybnf whose fit runs the test's body."""
    monkeypatch.delenv(pf.WIDTH_ENV, raising=False)
    monkeypatch.setattr(pf, "PY310", Path(sys.executable))
    monkeypatch.setattr(pf, "_sleep", lambda _s: time.sleep(0.02))

    def install(body):
        monkeypatch.setattr(pf, "PYBNF_PF", _fake_pybnf(tmp_path, body))
    return install


class FakeClock:
    """The budget's clock (pf._clock), moved only by the test."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


@pytest.fixture
def clock(monkeypatch):
    c = FakeClock()
    monkeypatch.setattr(pf, "_clock", c)
    return c


#: two cells whose predictions differ, so "the slowest" means something
CELLS = [{"key": "a", "n_obs": 20}, {"key": "b", "n_obs": 30}]


def _poll(watch, clock, progress=lambda i: 0, limit=100_000):
    """Poll as the supervisors do, one check per POLL_S, until the watch
    ends the grid: (why, the active seconds it had counted)."""
    for i in range(limit):
        clock.advance(pf.POLL_S)
        why = watch.check(progress(i))
        if why:
            return why, watch.clock.total
    return None, watch.clock.total


# ---------------------------------------------------------------- active time

def test_an_hour_asleep_costs_one_poll(clock):
    """One poll, counted at most ACTIVE_STEP_S (5 polls' seconds), however
    long the computer slept."""
    assert pf.ACTIVE_STEP_S == 5 * pf.POLL_S
    a = pf.ActiveTime()
    clock.advance(pf.POLL_S)
    assert a.tick() == pytest.approx(pf.POLL_S)
    clock.advance(3600.0)                      # the lid closed for an hour
    assert a.tick() == pytest.approx(pf.POLL_S + pf.ACTIVE_STEP_S)
    clock.advance(pf.POLL_S)                   # and counting goes on as before
    assert a.tick() == pytest.approx(2 * pf.POLL_S + pf.ACTIVE_STEP_S)


def test_a_frozen_clock_adds_nothing_and_one_set_back_never_subtracts(clock):
    a = pf.ActiveTime()
    assert a.tick() == 0.0
    assert a.tick() == 0.0
    clock.advance(-600.0)
    assert a.tick() == 0.0
    clock.advance(2.0)
    assert a.tick() == pytest.approx(2.0)


# ---------------------------------------------------------- the three limits

def test_the_stall_window_is_a_multiple_of_the_slowest_predicted_cell(
        monkeypatch):
    slowest = max(pf.cell_seconds(c) for c in CELLS)
    assert pf.slowest_cell_seconds(CELLS) == slowest
    assert pf.slowest_cell_seconds([]) == 0.0
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 0.0)
    assert pf.stall_seconds(CELLS) == pytest.approx(pf.STALL_CELLS * slowest)
    # small cells, or none, get the floor
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 1e6)
    assert pf.stall_seconds(CELLS) == 1e6
    assert pf.stall_seconds([]) == 1e6


def test_the_shipped_stall_window():
    """30 times the slowest cell's prediction, never under 15 minutes: the
    longest wait for a cell on a stored whole-set run was 5.1 times that
    prediction (8089f5, 2026-11-18)."""
    assert (pf.STALL_CELLS, pf.STALL_FLOOR_S) == (30.0, 900.0)


def test_the_ceiling_is_at_least_4x_and_never_below_the_budget():
    """The ruling's far ceiling: at least 4x the predicted slowest shard,
    the hour at least, and never under the budget every grid has."""
    assert pf.CEILING_SAFETY >= 4.0
    for n_obs in (0, 17, 48):
        for n in (1, 12, 159):
            for width in (1, 4, 8):
                cells = [{"key": f"c{i}", "n_obs": n_obs} for i in range(n)]
                shards = pf.shard_cells(cells, width)
                ceiling = pf.ceiling_seconds(shards)
                assert ceiling >= 4.0 * pf.expected_seconds(shards)
                assert ceiling >= pf.budget_seconds(shards) >= 3600.0


def test_nothing_ends_a_grid_inside_its_budget(clock):
    """With no cell ever finishing, the grid still has its budget in full:
    the stall test applies only past it, and then at once (the last cell
    finished long ago)."""
    w = pf.BudgetWatch(CELLS, budget=5000.0, ceiling=1e9)
    assert pf.stall_seconds(CELLS) < 5000.0
    why, t = _poll(w, clock)
    assert why == "stall"
    assert t == pytest.approx(5000.0)


def test_past_the_budget_no_cell_finished_for_the_stall_window_ends_it(clock):
    w = pf.BudgetWatch(CELLS, budget=0.0, ceiling=1e9)
    why, t = _poll(w, clock)
    assert why == "stall"
    # the first reading counts as progress, at the first poll
    assert t == pytest.approx(pf.POLL_S + pf.stall_seconds(CELLS))


def test_a_finished_cell_restarts_the_stall_window(clock):
    stall = pf.stall_seconds(CELLS)
    finish = int(stall // pf.POLL_S) - 5      # a cell finishes just in time
    w = pf.BudgetWatch(CELLS, budget=0.0, ceiling=1e9)
    why, t = _poll(w, clock, progress=lambda i: int(i >= finish))
    assert why == "stall"
    assert t == pytest.approx((finish + 1) * pf.POLL_S + stall)


def test_past_the_budget_a_grid_still_finishing_cells_runs_to_the_ceiling(
        clock):
    w = pf.BudgetWatch(CELLS, budget=100.0, ceiling=3000.0)
    why, t = _poll(w, clock, progress=lambda i: i)     # a cell every poll
    assert why == "ceiling"
    assert t == pytest.approx(3000.0)


def test_a_ceiling_below_the_budget_is_raised_to_it(clock):
    w = pf.BudgetWatch(CELLS, budget=200.0, ceiling=50.0)
    assert w.ceiling == 200.0
    why, t = _poll(w, clock, progress=lambda i: i)
    assert why == "ceiling"
    assert t == pytest.approx(200.0)


def test_an_hour_asleep_mid_grid_ends_nothing(clock):
    w = pf.BudgetWatch(CELLS, budget=60.0, ceiling=60.0)
    clock.advance(pf.POLL_S)
    assert w.check(0) is None
    clock.advance(3600.0)
    assert w.check(0) is None                  # an hour, every limit a minute
    assert w.clock.total == pytest.approx(pf.POLL_S + pf.ACTIVE_STEP_S)


def test_a_run_inside_the_old_budget_is_never_ended_by_the_stall_test(clock):
    """The peak grid at width 4, where the budget (3 x the slowest shard)
    is over the hour: an hour and more with no cell finishing, inside the
    budget, ends nothing, as before this test existed."""
    cells = [{"key": f"c{i}", "n_obs": 48} for i in range(159)]
    shards = pf.shard_cells(cells, 4)
    budget = pf.budget_seconds(shards)
    assert budget - 11 * pf.POLL_S > 3600.0     # a quiet hour and more in it
    w = pf.BudgetWatch(cells, budget, pf.ceiling_seconds(shards))
    why, t = _poll(w, clock, progress=lambda i: int(i >= 10))
    assert why == "stall"
    assert budget <= t < budget + pf.POLL_S    # the first poll past it


# ----------------------------------------------------------------- the words

def test_the_stall_words_name_the_window_the_stop_and_the_budget(
        monkeypatch):
    """The window, what set it (the slowest cell or the floor), when the
    grid stopped and its budget: the window may have begun inside the
    budget, so the words never say it ran past it."""
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 0.0)
    w = pf.BudgetWatch(CELLS, budget=3600.0, ceiling=1e9)
    w.clock.total = 4620.0                     # stopped 17 min past it
    words = pf.budget_words(w, "stall", [CELLS])
    assert words.startswith("no cell had finished for ")
    assert f"({pf.STALL_CELLS:g} x the " in words
    assert "slowest cell" in words and "the floor" not in words
    assert words.endswith(" when the grid stopped at 77 min (budget 60 min)")

    monkeypatch.setattr(pf, "STALL_FLOOR_S", 1e6)
    w = pf.BudgetWatch(CELLS, budget=3600.0, ceiling=1e9)
    words = pf.budget_words(w, "stall", [CELLS])
    assert words.startswith(f"no cell had finished for {1e6 / 60:.0f} min ")
    assert f"(the floor, above {pf.STALL_CELLS:g} x the " in words


def test_the_replay_ceiling_names_its_two_hour_floor():
    """A replay week's ceiling is max(WEEK_TIMEOUT_S, ceiling_seconds): for
    a small week the two hours bind, and the words say so."""
    shards = pf.shard_cells([{"key": "a", "n_obs": 1}], 2)
    ceiling = max(retro.WEEK_TIMEOUT_S, pf.ceiling_seconds(shards))
    assert ceiling == retro.WEEK_TIMEOUT_S
    words = pf.budget_words(pf.BudgetWatch(shards[0], ceiling, ceiling),
                            "ceiling", shards)
    assert words.startswith("the grid reached its ceiling of 120 min ")
    assert f"(the floor, above {pf.CEILING_SAFETY:g} x the " in words


def test_the_longest_reason_fits_the_200_characters():
    """Counts lead and the reason is cut at 200; the realistic worst case
    (thousands of cells, the floor wording) fits whole."""
    cells = [{"key": "a", "n_obs": 1}]
    w = pf.BudgetWatch(cells, budget=12345.0, ceiling=99999.0)
    w.clock.total = 99999.0
    for why in ("stall", "ceiling"):
        reason = (f"FAIL: time budget: 9999 of 9999 cells finished; "
                  f"{pf.budget_words(w, why, [cells] * 16)}")
        assert len(reason) <= 200, reason


# ------------------------------------------------------- a forecast's grid

def _quick_budget(monkeypatch, stall: float) -> None:
    """A budget that is spent at once, a stall window of `stall` seconds,
    and a far ceiling."""
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 0.0)
    monkeypatch.setattr(pf, "TIMEOUT_SAFETY", 0.0)
    monkeypatch.setattr(pf, "CEILING_SAFETY", 1e6)
    monkeypatch.setattr(pf, "STALL_FLOOR_S", stall)
    monkeypatch.setattr(pf, "STALL_CELLS", 0.0)


def _statuses(w: Path) -> dict:
    """What the runners have reported so far, from their shard files."""
    out = {}
    for f in sorted(w.glob("pf_status_*.json")):
        try:
            out.update(json.loads(f.read_text()))
        except Exception:
            pass
    return out


def _hold_clock_until(monkeypatch, clock, ready) -> None:
    """pf._sleep for a real grid: the budget's clock (the clock fixture)
    stands still until ready() holds, then moves ACTIVE_STEP_S a poll. So
    however slowly the runners start, nothing ends the grid before the
    test has what it needs."""
    def sleep(_s):
        time.sleep(0.02)
        if ready():
            clock.advance(pf.ACTIVE_STEP_S)
    monkeypatch.setattr(pf, "_sleep", sleep)


def test_a_stalled_grid_returns_what_finished_and_marks_the_rest(
        engine, tmp_path, monkeypatch, clock):
    """The stall ends the grid: execute returns, the cells that finished
    keep their runners' status and the rest are "FAIL: time budget"; the
    status collect reads says the same."""
    engine("        if os.getcwd().endswith(('cell_2', 'cell_3')):\n"
           "            time.sleep(30)\n")
    _quick_budget(monkeypatch, 3.0)
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 4)
    _hold_clock_until(monkeypatch, clock, lambda: all(
        _statuses(w).get(k) == "ok" for k in ("cell_0", "cell_1")))
    t0 = time.monotonic()
    st = pf.execute(w, width=2)          # a stride: cell_0 and cell_1 first
    assert time.monotonic() - t0 < 25    # the stall ended it, not the sleeps
    assert st["cell_0"] == "ok" and st["cell_1"] == "ok"
    cut = {k: st[k] for k in ("cell_2", "cell_3")}
    for msg in cut.values():
        assert msg.startswith("FAIL: time budget: 2 of 4 cells finished; "
                              "no cell had finished for 3 s ")
        assert pf.WIDTH_ENV not in msg and len(msg) <= 200
    assert json.loads((w / "pf_status.json").read_text()) == st
    assert pf.collect_failures(w) == cut


def test_a_runner_that_died_keeps_its_own_reason(engine, tmp_path,
                                                 monkeypatch, clock):
    """A budget end marks only the cells of runners it stopped: a shard
    whose runner had already died says so, with its stderr."""
    engine("        d = os.getcwd()\n"
           "        if d.endswith('cell_1'):\n"
           "            import sys\n"
           "            sys.stderr.write('engine crashed here\\n')\n"
           "            sys.stderr.flush()\n"
           "            os._exit(3)\n"
           "        if d.endswith('cell_2'):\n"
           "            time.sleep(30)\n")
    _quick_budget(monkeypatch, 3.0)
    runners = []
    record = pf.record_runner_pids

    def seen(procs):
        runners.extend(procs)
        return record(procs)
    monkeypatch.setattr(pf, "record_runner_pids", seen)
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 6)                  # shard 0: cells 0 2 4; shard 1: cells 1 3 5
    _hold_clock_until(monkeypatch, clock, lambda: (
        _statuses(w).get("cell_0") == "ok" and len(runners) == 2
        and runners[1].poll() is not None))        # shard 1's runner died
    st = pf.execute(w, width=2)
    assert st["cell_0"] == "ok"
    for k in ("cell_2", "cell_4"):                 # stopped by the budget
        assert st[k].startswith("FAIL: time budget: 1 of 6 cells finished")
    for k in ("cell_1", "cell_3", "cell_5"):       # their runner died first
        assert st[k].startswith("FAIL: shard 1 reported no result")
        assert "engine crashed here" in st[k]


def test_a_grid_with_no_cell_ok_raises_after_writing_every_reason(
        engine, tmp_path, monkeypatch):
    """Nothing finished to pool: the budget end raises, as every budget
    end did before, and pf_status.json already names every cell with the
    reason."""
    engine("        time.sleep(30)\n")
    _quick_budget(monkeypatch, 2.0)
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 4)
    with pytest.raises(RuntimeError) as e:
        pf.execute(w, width=2)
    msg = str(e.value)
    assert msg.startswith("time budget: 0 of 4 cells finished; "
                          "no cell had finished for 2 s ")
    assert json.loads((w / "pf_status.json").read_text()) == {
        f"cell_{i}": "FAIL: " + msg for i in range(4)}


def test_a_grid_still_finishing_cells_is_never_stalled(engine, tmp_path,
                                                       monkeypatch, clock):
    """Each finished cell restarts the window: six cells one after another,
    1.5 s of the budget's clock apart against a 2 s window, all finish,
    though the grid outlasts the window."""
    engine("        time.sleep(0.3)\n")
    _quick_budget(monkeypatch, 2.0)
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 6)
    done = {"n": 0}

    def sleep(_s):
        time.sleep(0.02)
        n = sum(v == "ok" for v in _statuses(w).values())
        if n > done["n"]:                  # a cell finished: 1.5 s pass
            done["n"] = n
            clock.advance(1.5)
    monkeypatch.setattr(pf, "_sleep", sleep)
    st = pf.execute(w, width=1)
    assert st == {f"cell_{i}": "ok" for i in range(6)}
    assert clock.t - 1000.0 > 2.0          # longer than the window


def test_execute_gives_a_sized_grid_its_budget_in_full(engine, tmp_path,
                                                       monkeypatch, clock):
    """The budget execute hands the watch is budget_seconds(shards), in
    full: a grid whose cells come many stall windows apart, all inside
    that budget, finishes every cell."""
    engine("        time.sleep(0.1)\n")
    # a budget no slow start can use up at 5 s a poll
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 1e5)
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 2.0)
    monkeypatch.setattr(pf, "STALL_CELLS", 0.0)
    w = tmp_path / "wr"
    w.mkdir()
    cells = _grid(w, 4)
    assert pf.budget_seconds(pf.shard_cells(cells, 2)) == 1e5
    _hold_clock_until(monkeypatch, clock, lambda: True)    # 5 s a poll
    st = pf.execute(w, width=2)
    assert st == {f"cell_{i}": "ok" for i in range(4)}
    assert 2 * pf.ACTIVE_STEP_S <= clock.t - 1000.0 < 1e5


def test_past_its_sized_budget_a_quiet_grid_ends_at_the_first_poll(
        engine, tmp_path, monkeypatch, clock):
    """The same grid hung after cell_0, its budget set by the cost model
    (TIMEOUT_SAFETY x the predicted slowest shard): it ends at the first
    poll past that budget, and the reason names it."""
    engine("        if not os.getcwd().endswith('cell_0'):\n"
           "            time.sleep(30)\n")
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 0.0)
    monkeypatch.setattr(pf, "CEILING_SAFETY", 1e6)
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 2.0)
    monkeypatch.setattr(pf, "STALL_CELLS", 0.0)
    w = tmp_path / "wr"
    w.mkdir()
    cells = _grid(w, 4)
    shards = pf.shard_cells(cells, 2)
    budget = pf.budget_seconds(shards)
    assert budget == pf.TIMEOUT_SAFETY * pf.expected_seconds(shards) > 10.0
    _hold_clock_until(monkeypatch, clock,
                      lambda: _statuses(w).get("cell_0") == "ok")
    st = pf.execute(w, width=2)
    assert st["cell_0"] == "ok"
    assert budget <= clock.t - 1000.0 < budget + pf.ACTIVE_STEP_S
    for k in ("cell_1", "cell_2", "cell_3"):
        assert st[k].startswith("FAIL: time budget: 1 of 4 cells finished; "
                                "no cell had finished for 2 s ")
        assert st[k].endswith(f" (budget {pf._span(budget)})")


def test_an_hour_asleep_mid_grid_does_not_end_it(engine, tmp_path,
                                                 monkeypatch, clock):
    """The budget's clock frozen but for one hour-long jump mid-grid: a
    grid whose budget and ceiling are a minute finishes every cell."""
    engine("        time.sleep(0.2)\n")
    polls = {"n": 0}

    def sleep(_s):
        polls["n"] += 1
        if polls["n"] == 3:
            clock.advance(3600.0)        # the lid closes for an hour
        time.sleep(0.02)

    monkeypatch.setattr(pf, "_sleep", sleep)
    w = tmp_path / "wr"
    w.mkdir()
    _grid(w, 4)
    st = pf.execute(w, width=2, timeout=60.0)
    assert polls["n"] > 3                # the jump came while cells ran
    assert st == {f"cell_{i}": "ok" for i in range(4)}


# -------------------------------------------------------- a replay's round

class _HangingRunner:
    """A replay runner hung in a fit: it never exits until killed."""

    def __init__(self):
        self.killed = False

    def poll(self):
        return -9 if self.killed else None

    def kill(self):
        self.killed = True


def _replay_week(tmp_path):
    root = tmp_path / "2098-99"
    wd = root / "weeks" / "2098-11-07"
    wd.mkdir(parents=True)
    cells = [{"key": f"cell_{i}", "dir": str(wd / f"cell_{i}"), "n_obs": 20}
             for i in range(4)]
    return root, wd, cells


def _hang_after_first_fits(monkeypatch, clock, wd):
    """Each shard's first fit finishes at the first poll and its next one
    hangs until killed; returns the runners."""
    runners, dealt, polls = [], [], {"n": 0}

    def launch(wd, shards, halt):
        dealt.extend(shards)
        runners.extend(_HangingRunner() for _ in shards)
        return runners

    def sleep(_s):
        clock.advance(retro.FIT_POLL_S)
        polls["n"] += 1
        if polls["n"] == 1:
            for shard in dealt:
                retro.mark_cell_done(wd, shard[0]["key"])

    monkeypatch.setattr(retro, "_launch_runners", launch)
    monkeypatch.setattr(retro, "_sleep", sleep)
    return runners


def test_a_hung_replay_round_has_its_old_two_hour_deadline_in_full(
        tmp_path, monkeypatch, clock):
    """A small week's budget and ceiling are both the replay's two hours:
    a hung round ends there, as before, in active time, and the finished
    fits keep their markers for the resumed week."""
    root, wd, cells = _replay_week(tmp_path)
    runners = _hang_after_first_fits(monkeypatch, clock, wd)
    with pytest.raises(RuntimeError) as e:
        retro._run_round(root, wd, cells, width=2)
    assert str(e.value).startswith(
        "PF runners timed out: the grid reached its ceiling of 120 min ")
    assert retro.cells_done(wd) == {"cell_0", "cell_1"}    # kept to resume
    assert len(runners) == 2 and all(r.killed for r in runners)
    assert clock.t - 1000.0 == pytest.approx(retro.WEEK_TIMEOUT_S)


def test_a_stalled_replay_round_raises_and_keeps_every_finished_fit(
        tmp_path, monkeypatch, clock):
    """Past the round's budget, with the ceiling far off, the stall test
    ends a hung round: it raises, and the finished fits keep their
    markers."""
    monkeypatch.setattr(retro, "WEEK_TIMEOUT_S", 50.0)
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 0.0)
    monkeypatch.setattr(pf, "CEILING_SAFETY", 1e4)
    root, wd, cells = _replay_week(tmp_path)
    budget = pf.budget_seconds(pf.shard_cells(cells, 2))
    assert 50.0 < budget < pf.stall_seconds(cells)
    runners = _hang_after_first_fits(monkeypatch, clock, wd)
    with pytest.raises(RuntimeError) as e:
        retro._run_round(root, wd, cells, width=2)
    msg = str(e.value)
    assert msg.startswith(
        "PF runners timed out: no cell had finished for 15 min ")
    assert msg.endswith(f" (budget {pf._span(budget)})")
    assert retro.cells_done(wd) == {"cell_0", "cell_1"}
    assert all(r.killed for r in runners)
    # counted from the fits seen at the second poll
    assert clock.t - 1000.0 == pytest.approx(
        retro.FIT_POLL_S + pf.stall_seconds(cells))


def test_a_replay_round_still_finishing_fits_stops_at_its_ceiling(
        tmp_path, monkeypatch, clock):
    """The replay's ceiling is max(WEEK_TIMEOUT_S, ceiling_seconds): a round
    that keeps finishing fits ends there, and the words name the floor."""
    monkeypatch.setattr(retro, "WEEK_TIMEOUT_S", 300.0)
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 10.0)
    root, wd, cells = _replay_week(tmp_path)
    shards = pf.shard_cells(cells, 2)
    assert pf.ceiling_seconds(shards) < 300.0      # the replay's floor binds
    polls = {"n": 0}

    def sleep(_s):
        clock.advance(retro.FIT_POLL_S)
        polls["n"] += 1
        retro.mark_cell_done(wd, f"fit_{polls['n']}")    # a fit every poll

    monkeypatch.setattr(retro, "_launch_runners",
                        lambda wd, shards, halt: [_HangingRunner()])
    monkeypatch.setattr(retro, "_sleep", sleep)
    with pytest.raises(RuntimeError) as e:
        retro._run_round(root, wd, cells, width=2)
    assert str(e.value).startswith(
        "PF runners timed out: the grid reached its ceiling of 5 min "
        f"(the floor, above {pf.CEILING_SAFETY:g} x the ")
    assert clock.t - 1000.0 == pytest.approx(300.0)


def test_a_replay_round_past_its_deadline_goes_on_while_fits_finish(
        tmp_path, monkeypatch, clock):
    """Past the old deadline a round that keeps finishing fits is not ended
    (it used to raise there): with a 60 s stall window, a round with no fit
    would stop at its 100 s deadline; a fit every 50 s keeps it going until
    it drains, and returns."""
    monkeypatch.setattr(retro, "WEEK_TIMEOUT_S", 100.0)
    monkeypatch.setattr(pf, "TIMEOUT_FLOOR_S", 0.0)
    monkeypatch.setattr(pf, "TIMEOUT_SAFETY", 0.0)
    monkeypatch.setattr(pf, "STALL_FLOOR_S", 60.0)
    monkeypatch.setattr(pf, "STALL_CELLS", 0.0)
    root, wd, cells = _replay_week(tmp_path)
    runner = _HangingRunner()
    polls = {"n": 0}

    def sleep(_s):
        clock.advance(retro.FIT_POLL_S)
        polls["n"] += 1
        if polls["n"] % 50 == 0:                         # a fit every 50 s
            retro.mark_cell_done(wd, cells[polls["n"] // 50 - 1]["key"])
        if polls["n"] == 200:
            runner.killed = True                         # the shard drained

    monkeypatch.setattr(retro, "_launch_runners",
                        lambda wd, shards, halt: [runner])
    monkeypatch.setattr(retro, "_sleep", sleep)
    retro._run_round(root, wd, cells, width=1)
    assert retro.cells_done(wd) == {c["key"] for c in cells}
    assert clock.t - 1000.0 == pytest.approx(200.0)      # past the 100 s
