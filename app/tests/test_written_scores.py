"""A run's score of each forecast as its file holds it, beside the score of
the forecast the model made: after the ceiling, the cap and the rounding to
whole admissions. Both are recorded for a member whether or not its file was
written; the pages name the two where the figure they print differs."""
import csv
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core import runs as R                               # noqa: E402
from app.core import scoring                                 # noqa: E402
from app.core.submit import hub_model_id, quantile_rows      # noqa: E402
from app.ui import pipeline, shared                          # noqa: E402
from flubnf.tailcap import TARGET                            # noqa: E402

from test_cap_level_fitted_weeks import (                    # noqa: E402,F401
    CAP, FIPS, SET_ASIDE, _run, console, engines, hubfiles)
from test_flusight_scoring import _stub_baselines            # noqa: E402
from test_oracle_step import ASOF                            # noqa: E402

#: what each member's file is named by
MEMBERS = {m: hub_model_id(m).partition("-")[2] for m in ("pf", "analogue")}
TWO = {loc: FIPS[loc] for loc in ("Ohio", "Utah")}
BASE = 20.0


@pytest.fixture
def truth(monkeypatch):
    """Counts far under both forecasts' upper tails, so the cap helps."""
    t = {(f, pd.Timestamp(ASOF) + pd.Timedelta(days=7 * k)): 30.0 + k
         for f in FIPS.values() for k in range(1, 5)}
    monkeypatch.setattr(scoring, "load_truth", lambda: (t, dict(FIPS)))
    _stub_baselines(monkeypatch, wis=BASE)
    return t


def _by_hand(rows, truth) -> float:
    """The relWIS of a file's rows, summed here from the WIS of each cell."""
    cells = {}
    for r in rows:
        if (r["output_type"], r["target"]) == ("quantile", TARGET) \
                and int(r["horizon"]) >= 0:
            cells.setdefault((r["location"], int(r["horizon"])), {})[
                float(r["output_type_id"])] = float(r["value"])
    total = 0.0
    for (fips, h), q in cells.items():
        y = truth[(fips, pd.Timestamp(ASOF) + pd.Timedelta(days=7 * (h + 1)))]
        total += scoring.cell_metrics(q, y)["wis"]
    assert len(cells) == 8
    return round(total / (BASE * len(cells)), 3)


def test_the_written_score_is_the_score_of_the_file(engines, truth):  # noqa: F811
    engines["set_ohio"](5.0)
    _, out = _run()
    _, free = _run(knobs={"output.tail_cap": 0.0})
    for m, name in MEMBERS.items():
        f, = (Path(p) for k, p in out["submissions"].items() if name in k)
        with open(f, newline="") as fh:
            want = _by_hand(csv.DictReader(fh), truth)
        assert out[f"{m}_relwis_written"] == want
        assert out[f"{m}_relwis_written_cells"] == out[f"{m}_relwis_cells"] == 8
        # the model's own score is the one it had, cap or no cap
        assert out[f"{m}_relwis"] == free[f"{m}_relwis"] > want + 0.01
        assert free[f"{m}_relwis_written"] == pytest.approx(
            free[f"{m}_relwis"], abs=0.01)
        # and is its stored cells' ratio of sums, summed here
        cells = json.loads((f.parents[2] / f"scores_{m}.json").read_text())
        assert out[f"{m}_relwis"] == round(
            sum(cells["wis"].values()) / sum(cells["base_wis"].values()), 3)
        assert len(cells["wis"]) == 8
    log = pipeline._status["log"][-2]                     # the capped run's
    for m, word in (("pf", "pf"), ("analogue", "groundhog")):
        assert (f"{word} relWIS {out[f'{m}_relwis']} (before the upper-tail "
                "cap and rounding, "
                f"{out[f'{m}_relwis_written']:.3f} after)") in log


def test_a_member_whose_file_is_not_written_has_both_too(engines, truth):  # noqa: F811
    engines["set_ohio"](5.0)
    _, out = _run(engine="pf")
    assert not any(MEMBERS["analogue"] in k for k in out["submissions"])
    assert out["analogue_relwis_written"] < out["analogue_relwis"]
    # no page says a file was written
    assert "written" not in R.score_note(out, "analogue")
    assert "written" not in "".join(
        str(i["chip"]) for i in shared._outcome_items(out) if "relWIS" in
        str(i["chip"]))


def test_a_week_with_no_truth_yet_has_no_score_of_either_kind(
        engines, monkeypatch, truth):  # noqa: F811
    engines["set_ohio"](5.0)
    truth.clear()
    _, out = _run()
    assert not [k for k in out if "relwis" in k or "score_error" in k]


def test_a_written_score_that_fails_costs_nothing_else(
        engines, truth, monkeypatch):  # noqa: F811
    engines["set_ohio"](5.0)

    def boom(*a):
        raise RuntimeError("no rows")
    monkeypatch.setattr(scoring, "score_rows", boom)
    _, out = _run()
    assert out["pf_relwis"] and out["analogue_relwis"]
    assert out["pf_written_score_error"] == "no rows"
    assert "score_error" not in out and "pf_relwis_written" not in out


def test_only_the_scored_rows_are_read_and_the_us_row_stays_out(truth):
    s = {h: [40.0, 50.0, 60.0] for h in ("ORIGIN", "0", "1", "2", "3")}
    rows = [r for f in TWO.values() for r in quantile_rows(s, f, ASOF)]
    names = {**TWO, "US": "US"}
    for k in range(1, 5):
        truth[("US", pd.Timestamp(ASOF) + pd.Timedelta(days=7 * k))] = 60.0
    df = scoring.score_rows(rows, ASOF, names, truth)
    assert sorted(set(df.horizon)) == [0, 1, 2, 3] and len(df) == 8
    more = [*rows, *quantile_rows(s, "US", ASOF),
            {**rows[0], "horizon": -1},
            {**rows[0], "target": "peak inc flu hosp", "value": 9e9},
            {**rows[0], "output_type": "sample", "value": 9e9},
            {**rows[0], "location": "99"}]
    got = scoring.score_rows(more, ASOF, names, truth)
    assert len(got) == 12
    assert scoring.pooled_relwis(got) == scoring.pooled_relwis(df)
    assert scoring.pooled_relwis(got[got.location == "US"]) is None
    assert scoring.pooled_relwis(scoring.score_rows([], ASOF, names,
                                                    truth)) is None


# --------------------------------------------------------------- the pages

CAPPED = {"pf_relwis": 0.95, "pf_relwis_cells": 8, "analogue_relwis": 1.2,
          "analogue_relwis_cells": 8, "tail_cap": {"n": 10.0}}


@pytest.mark.parametrize("more, says", [
    ({"pf_relwis_written": 0.912},
     "before the upper-tail cap and rounding, 0.912 after"),
    ({"pf_relwis_written": 0.912, "tail_hist": {"level": 0.95}},
     "before the historical ceiling and the upper-tail cap and rounding, "
     "0.912 after"),
    ({}, "before the upper-tail cap"),         # scored before 2026-12-30
    ({"tail_cap": None, "tail_hist": {"level": 0.95}},
     "before the historical ceiling"),
    ({"pf_written_score_error": "no rows"},
     "before the upper-tail cap, not scored after"),
    ({"pf_written_score_error": "no rows", "tail_cap": None}, ""),
    ({"pf_relwis_written": 0.95}, ""),         # moved nothing that shows
    ({"pf_relwis_written": 0.949},
     "before the upper-tail cap and rounding, 0.949 after"),
    ({"pf_relwis_written": 0.945, "tail_cap": None},
     "before rounding, 0.945 after"),
    ({"pf_relwis_written": 0.955, "tail_cap": None},
     "before rounding, 0.955 after"),
    ({"pf_relwis_written": 0.946, "tail_cap": None}, ""),
    ({"pf_relwis_written": 0.9, "pf_relwis": None}, "")])
def test_the_pages_name_the_two(more, says):
    o = {**CAPPED, **more}
    assert R.score_note(o, "pf") == says
    page = R.results_html(o, {"engine": "all"})
    chips = "".join(str(i["chip"]) for i in shared._outcome_items(o))
    for text in (page, chips):
        assert "as written" not in text
        assert (says in text) if says else True
        if o["pf_relwis"]:
            # what follows the figure, up to the next member's
            tail = text.split(">0.950</span>")[1].split('"relwis ')[0]
            assert says or "before " not in tail
    # the report's table is the model's own forecast, and says so
    df = pd.DataFrame([{"location": "Ohio", "wis": 1.9, "base_wis": 2.0}])
    card = scoring.summary_table_html(df, model="pf", note=says)
    assert (f"0.950</b>, {says}</summary>" if says
            else "0.950</b></summary>") in card


def test_the_weekly_report_says_its_table_is_before_the_cap(tmp_path):
    from app.core import horizons as hz
    from app.core import report_v2
    from flubnf.settings import load_locations
    locs = load_locations()
    n2f = dict(zip(locs.location_name, locs.location.str.zfill(2)))
    spec = R.RunSpec(engine="pf", forecast_date=ASOF, locations=["Ohio"])
    draws = {"Ohio": {h: [40.0, 50.0, 60.0]
                      for h in (hz.ORIGIN, *hz.HORIZONS)}}
    df = pd.DataFrame([{"location": "Ohio", "fips": "39", "horizon": 1,
                        "wis": 1.9, "base_wis": 2.0}])
    (tmp_path / "cells.json").write_text(
        '[{"location": "Ohio", "last_observed": 50.0}]')
    pipeline._write_weekly_report(
        spec, tmp_path, draws, {"Ohio": [[ASOF, 50.0]]}, df, locs, n2f, 1.0,
        {**CAPPED, "pf_relwis_written": 0.912})
    kept = (tmp_path / report_v2.BUNDLE_NAME).read_text(encoding="utf-8")
    assert "before the upper-tail cap and rounding, 0.912 after" in kept
