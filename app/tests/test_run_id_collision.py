"""Two runs opened in the same second that draw the same suffix both open.

A run id is its start second plus six hex digits of a uuid4
(Ledger.open_run). Two runs opened in one second can draw the same six
digits; the ledger's key (run_id) then refused the second run with
sqlite3.IntegrityError, which failed test_run_results.py's 207-run test at
random. open_run now draws a fresh suffix, a bounded number of times. The
collision is forced here: the clock holds one second and uuid4 repeats.
"""
import sqlite3
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import runs as R                                  # noqa: E402

SECOND = "20980103T120000"


def _draws(monkeypatch, hexes):
    """Hold the clock on SECOND; uuid4 gives `hexes` in order (popped, so
    the caller sees how many were drawn, and one draw too many fails)."""
    left = list(hexes)
    monkeypatch.setattr(R.uuid, "uuid4",
                        lambda: types.SimpleNamespace(hex=left.pop(0) + "00"))
    monkeypatch.setattr(R.time, "strftime", lambda fmt, *a: SECOND)
    return left


def _open(ledger):
    spec = R.RunSpec(engine="analogue", forecast_date="2098-01-03",
                     locations=["Ohio"])
    return ledger.open_run(spec, Path("pending"), {})


def test_a_repeated_suffix_in_the_same_second_draws_a_fresh_one(
        tmp_path, monkeypatch):
    led = R.Ledger(tmp_path / "ledger.sqlite")
    left = _draws(monkeypatch, ["abcdef", "abcdef", "123456"])
    first = _open(led)
    second = _open(led)       # draws abcdef (taken), then 123456
    assert left == []
    assert first == SECOND + "-abcdef"
    assert second == SECOND + "-123456"
    # the id format is unchanged: its readers still take it
    assert R.is_run_id(second)
    assert R.run_id_time(second) == "2098-01-03 12:00"
    # both runs are in the ledger, each its own row
    ids = [r[0] for r in led._db.execute(
        "SELECT run_id FROM runs ORDER BY rowid")]
    assert ids == [first, second]
    led.close_run(second, "ok", {})
    assert led.row(second)["status"] == "ok"
    assert led.row(first)["status"] == "running"


def test_a_suffix_that_never_changes_raises_after_the_last_try(
        tmp_path, monkeypatch):
    """The retry is bounded: a uuid4 that keeps giving a taken suffix
    raises the ledger's error after RUN_ID_TRIES draws, not a loop."""
    led = R.Ledger(tmp_path / "ledger.sqlite")
    left = _draws(monkeypatch, ["abcdef"] * (1 + R.Ledger.RUN_ID_TRIES))
    _open(led)
    with pytest.raises(sqlite3.IntegrityError, match="runs.run_id"):
        _open(led)
    assert left == []
    # the ledger still takes a run once a free suffix comes
    left.append("654321")
    assert _open(led) == SECOND + "-654321"
