"""scripts/sense_check.py, the pre-submission tail gate: the 97.5% quantile
at each horizon over the recent level (mean of the last three reported
weeks to the file's as-of), FAIL when any horizon-3 ratio exceeds the
threshold; a location without horizon 3 is judged at the highest horizon it
holds, and what was not checked is named."""
from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "sense_check.py"

LEVELS = [0.01, 0.025, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5,
          0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 0.975, 0.99]


@pytest.fixture(scope="module")
def sc():
    spec = importlib.util.spec_from_file_location("sense_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def truth_frame() -> pd.DataFrame:
    # four reported weeks; the recent level is the mean of the last three:
    # Ohio (10, 20, 30) -> 20; Wyoming (0, 0, 0) -> 0; US (100, 200, 300) -> 200
    rows = []
    for d, oh, wy, us in [("2026-09-26", 99, 5, 999), ("2026-10-03", 10, 0, 100),
                          ("2026-10-10", 20, 0, 200), ("2026-10-17", 30, 0, 300)]:
        rows += [(d, "39", "Ohio", oh), (d, "56", "Wyoming", wy), (d, "US", "US", us)]
    return pd.DataFrame(rows, columns=["date", "location", "location_name", "value"])


def submission(upper_h3_ohio: float, upper_h3_wy: float = 50.0) -> pd.DataFrame:
    """Quantile rows for Ohio, Wyoming and US at horizons 0-3; every level
    below 0.975 sits at the median, the 0.975 and 0.99 levels at the given
    upper. Plus one pmf-style row and one other-target row the gate must
    ignore."""
    rows = []
    for loc, med, up3 in [("39", 40.0, upper_h3_ohio), ("56", 2.0, upper_h3_wy), ("US", 400.0, 2000.0)]:
        for h in range(4):
            up = up3 if h == 3 else med * 1.5
            for lv in LEVELS:
                v = up if lv >= 0.975 else (med * 0.5 if lv <= 0.025 else med)
                rows.append(("2026-10-24", "wk inc flu hosp", h, "2026-10-24", loc, "quantile", str(lv), v))
    rows.append(("2026-10-24", "wk flu hosp rate change", 3, "2026-11-14", "39", "pmf", "large_increase", 1.0))
    rows.append(("2026-10-24", "peak inc flu hosp", 3, "2026-11-14", "39", "quantile", "0.975", 99999.0))
    return pd.DataFrame(rows, columns=["reference_date", "target", "horizon", "target_end_date",
                                       "location", "output_type", "output_type_id", "value"]).astype(str)


def test_the_recent_level_is_the_mean_of_the_last_three_reported_weeks(sc):
    recent, last, dates = sc.recent_levels(truth_frame())
    assert dates == ["2026-10-03", "2026-10-10", "2026-10-17"]
    assert recent["39"] == 20 and recent["56"] == 0 and recent["US"] == 200
    assert last["39"] == 30


def test_a_horizon_3_ratio_over_the_threshold_fails_the_file(sc):
    recent, _, _ = sc.recent_levels(truth_frame())
    passed, over, by_h = sc.gate(submission(upper_h3_ohio=620.0), recent)       # 620 / 20 = 31x
    assert not passed and list(over.index) == ["39"]
    assert over.loc["39", "ratio"] == pytest.approx(31.0)
    assert by_h[3].loc["39", "band"] == pytest.approx((620 - 20) / 40)
    passed, over, _ = sc.gate(submission(upper_h3_ohio=580.0), recent)          # 29x
    assert passed and over.empty


def test_the_threshold_is_a_parameter_and_only_horizon_3_gates(sc):
    recent, _, _ = sc.recent_levels(truth_frame())
    sub = submission(upper_h3_ohio=580.0)                                        # h3 29x; h0-h2 are 3x
    assert sc.gate(sub, recent, threshold=20.0)[0] is False
    assert sc.gate(sub, recent, threshold=29.5)[0] is True
    # a wide horizon 2 alone does not fail the file
    sub2 = sub.copy()
    wide = (sub2["location"] == "39") & (sub2["horizon"] == "2") & (pd.to_numeric(sub2["output_type_id"], errors="coerce") >= 0.975)
    sub2.loc[wide, "value"] = "9000"
    passed, _, by_h = sc.gate(sub2, recent)
    assert passed and by_h[2].loc["39", "ratio"] == pytest.approx(450.0)


def test_a_zero_recent_level_never_fails_and_other_targets_are_ignored(sc):
    recent, _, _ = sc.recent_levels(truth_frame())
    passed, over, by_h = sc.gate(submission(upper_h3_ohio=100.0, upper_h3_wy=5000.0), recent)
    assert passed and over.empty
    assert pd.isna(by_h[3].loc["56", "ratio"])          # Wyoming's recent level is 0
    assert by_h[3].loc["39", "upper"] == 100.0          # the 99999 peak row did not leak in


def _report(sc, tmp_path, sub, truth=None, name="2026-10-24-NAU_PyBNF-OracleSIHRS.csv", threshold=30.0):
    """(passed, the report's lines) for one file."""
    p = tmp_path / name
    sub.to_csv(p, index=False)
    out = io.StringIO()
    passed = sc.report(p, truth_frame() if truth is None else truth, threshold, out)
    return passed, [x.strip() for x in out.getvalue().splitlines()]


def _set(sub, loc, h, value):
    """The rows with one location's 97.5% and 99% levels at a horizon set."""
    at = (sub["location"] == loc) & (sub["horizon"] == str(h)) \
        & (pd.to_numeric(sub["output_type_id"], errors="coerce") >= 0.975)
    assert at.sum() == 2 or at.sum() == 3       # Ohio's horizon 3 has the peak row too
    return sub.assign(value=sub["value"].mask(at, str(value)))


def _without(sub, horizons, loc=None):
    gone = sub["horizon"].isin([str(h) for h in horizons])
    return sub[~(gone if loc is None else gone & (sub["location"] == loc))]


def test_a_file_without_horizon_3_is_judged_at_horizon_2(sc, tmp_path):
    """3,755x at horizon 2 and no horizon 3 read PASS before."""
    sub = _set(_without(submission(upper_h3_ohio=100.0), [3]), "39", 2, 75100.0)
    passed, said = _report(sc, tmp_path, sub)
    assert not passed
    assert "horizon 3 left out for 2 locations; gated at horizon 2, where 30x is looser" in said
    assert ("FAIL (1 at horizon 2): Ohio 3755x (97.5% 75100, median 40, recent 20.0, last 30) "
            "at horizon 2") in said


def test_horizons_0_and_1_alone_pass_and_say_where_they_were_judged(sc, tmp_path):
    passed, said = _report(sc, tmp_path, _without(submission(upper_h3_ohio=9e9), [2, 3]))
    assert passed and "PASS" in said
    assert "horizon 3 left out for 2 locations; gated at horizon 1, where 30x is looser" in said


def test_one_location_without_horizon_3_is_judged_beside_the_others(sc, tmp_path):
    sub = submission(upper_h3_ohio=100.0)
    short = _without(sub, [2, 3], "39")
    passed, said = _report(sc, tmp_path, short)
    assert passed
    assert "horizon 3 left out for 1 location; gated at horizon 1, where 30x is looser" in said
    passed, said = _report(sc, tmp_path, _set(short, "39", 1, 620.0))
    assert not passed
    assert ("FAIL (1 at horizon 1): Ohio 31x (97.5% 620, median 40, recent 20.0, last 30) "
            "at horizon 1") in said
    # with one over at horizon 3 too, the worst first
    both = _set(_set(short, "39", 1, 620.0), "US", 3, 8000.0)
    passed, said = _report(sc, tmp_path, both)
    assert not passed and said[-2].startswith(
        "FAIL (1 at horizon 3, 1 at horizon 1): US 40x (97.5% 8000, median 400, recent 200.0, last 300); Ohio 31x")
    # a horizon 3 whose 97.5% quantile is blank is not one it holds
    blank = _set(_set(sub, "39", 3, ""), "39", 2, 620.0)
    passed, said = _report(sc, tmp_path, blank)
    assert not passed and any(x.startswith("FAIL (1 at horizon 2): Ohio 31x") for x in said)


def test_what_was_not_checked_is_counted_and_named(sc, tmp_path):
    truth = pd.concat([truth_frame(), pd.DataFrame(
        [("2026-10-17", "04", "Arizona", 9), ("2026-10-17", "02", "Alaska", 9)],
        columns=["date", "location", "location_name", "value"])])
    passed, said = _report(sc, tmp_path, submission(upper_h3_ohio=100.0, upper_h3_wy=5000.0), truth)
    assert passed
    i = said.index("checked 2 of 5 locations in the target data")
    assert said[i + 1:i + 4] == [
        "not checked, a recent level of 0 or none reported: Wyoming (97.5% 5000 at horizon 3)",
        "not checked, not in the file: Alaska, Arizona", "PASS"]
    # every location checked: no count
    whole = submission(upper_h3_ohio=100.0)
    passed, said = _report(sc, tmp_path, whole[whole["location"] != "56"],
                           truth_frame()[lambda t: t["location"] != "56"])
    assert passed and not any("checked" in x for x in said if not x.startswith("hub"))


@pytest.mark.parametrize("case", ["no rows", "other target", "zero level", "no week"])
def test_a_file_with_nothing_checked_fails(sc, tmp_path, case):
    sub, truth = submission(upper_h3_ohio=100.0), None
    if case == "no rows":
        sub = sub[sub["output_type"] == "pmf"]
    elif case == "other target":
        sub = sub[sub["target"] != "wk inc flu hosp"]
    elif case == "zero level":
        sub = sub[sub["location"] == "56"]
    else:
        truth = truth_frame()[lambda t: t["date"] > "2026-10-17"]
    passed, said = _report(sc, tmp_path, sub, truth)
    assert not passed and "FAIL (no location checked)" in said and "PASS" not in said
    assert "checked 0 of 3 locations in the target data" in said or case == "no week"
    assert not any("not in the file" in x for x in said) or case == "zero level"
    if case == "no week":
        assert "no recent level: the target data has no week to 2026-10-17" in said[0]


def test_a_later_target_file_reads_the_same(sc, tmp_path):
    """The level is the file's own as-of's (its name's reference date minus
    7 days), not the target data's newest."""
    later = pd.concat([truth_frame(), pd.DataFrame(
        [("2026-10-24", "39", "Ohio", 3000), ("2026-10-24", "56", "Wyoming", 3000),
         ("2026-10-24", "US", "US", 30000)],
        columns=["date", "location", "location_name", "value"])])
    sub = submission(upper_h3_ohio=620.0)
    assert _report(sc, tmp_path, sub, later) == _report(sc, tmp_path, sub)
    assert not _report(sc, tmp_path, sub, later)[0]
    # another name has no as-of: the newest weeks, and the report says so
    passed, said = _report(sc, tmp_path, sub, later, name="mine.csv")
    assert passed and "mean of 2026-10-10..2026-10-24" in said[0]
    assert "the file's name starts with no reference date" in said[1]


def test_unread_populations_are_not_within_the_limit(sc, tmp_path, monkeypatch):
    from app.core import hubcheck
    monkeypatch.setattr(hubcheck, "_safe_populations", lambda: {})
    _, said = _report(sc, tmp_path, submission(upper_h3_ohio=100.0))
    assert "hub population limit: not checked (no populations could be read)" in said
    assert not any("within it" in x for x in said)


def test_the_script_reports_and_exits_1_on_a_failing_file(tmp_path: Path):
    truth = tmp_path / "target-hospital-admissions.csv"
    truth_frame().to_csv(truth, index=False)
    bad = tmp_path / "2026-10-24-NAU_PyBNF-OracleSIHRS.csv"
    good = tmp_path / "2026-10-24-NAU_PyBNF-GroundHogCGR.csv"
    submission(upper_h3_ohio=620.0).to_csv(bad, index=False)
    submission(upper_h3_ohio=100.0).to_csv(good, index=False)
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(truth), str(bad), str(good)],
                       capture_output=True, text=True, cwd=str(REPO))
    assert r.returncode == 1, r.stderr
    assert "FAIL (1 at horizon 3): Ohio 31x (97.5% 620, median 40, recent 20.0, last 30)" in r.stdout
    assert r.stdout.count("PASS") == 1 and "GroundHogCGR" in r.stdout
    assert "recent level = mean of 2026-10-03..2026-10-17; threshold 30x" in r.stdout
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(truth), str(good), "--threshold", "2"],
                       capture_output=True, text=True, cwd=str(REPO))
    assert r.returncode == 1 and "over 2x" in r.stdout
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(truth), str(tmp_path / "missing.csv")],
                       capture_output=True, text=True, cwd=str(REPO))
    assert r.returncode == 2 and "not found" in r.stderr


def test_the_report_flags_the_hubs_population_share_and_keeps_the_exit_status(tmp_path: Path):
    """The hub's share (FluBNF's copy of validations.yml here: the hub path
    has no hub-config) is a flag: named per location, the exit status the
    tail gate's alone."""
    import os
    truth = tmp_path / "target-hospital-admissions.csv"
    truth_frame().to_csv(truth, index=False)
    high = tmp_path / "2026-10-24-NAU_PyBNF-GroundHogCGR.csv"
    low = tmp_path / "2026-10-24-NAU_PyBNF-OracleSIHRS.csv"
    # Wyoming's 0.975 and 0.99 at horizon 3: 3,000, above 0.5% of 587,618
    submission(upper_h3_ohio=100.0, upper_h3_wy=3000.0).to_csv(high, index=False)
    submission(upper_h3_ohio=100.0).to_csv(low, index=False)
    before = high.read_bytes()
    env = {**os.environ, "FLUBNF_HUB": str(tmp_path / "no-hub")}
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(truth), str(high), str(low)],
                       capture_output=True, text=True, cwd=str(REPO), env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("PASS") == 2
    assert ("FLAG hub population limit (0.5% of the population, FluBNF's copy): "
            "the hub's validation reports an error for these values; the file keeps them") in r.stdout
    assert ("Wyoming (56), 2 of 92 values above 2,938 (0.5% of its population of "
            "587,618); the largest is 3,000 (horizon 3, quantile 0.975)") in r.stdout
    assert r.stdout.count("FLAG") == 1
    assert "hub population limit (0.5% of the population, FluBNF's copy): within it" in r.stdout
    assert high.read_bytes() == before
    # a hub clone with its own hub-config: its share is the one in force
    hub = tmp_path / "hub"
    (hub / "hub-config").mkdir(parents=True)
    shipped = (REPO / "app/core/assets/flusight-validations.yml").read_text()
    (hub / "hub-config" / "validations.yml").write_text(
        shipped.replace("popn_frac: 0.005", "popn_frac: 0.001"))
    env["FLUBNF_HUB"] = str(hub)
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(truth), str(high)],
                       capture_output=True, text=True, cwd=str(REPO), env=env)
    assert r.returncode == 0, r.stderr
    assert "FLAG hub population limit (0.1% of the population, hub clone)" in r.stdout
    assert "Wyoming (56), 2 of 92 values above 587.6 (0.1% of its population" in r.stdout
    # a week that is not a FluSight round: the hub never validates it
    record = tmp_path / "2026-07-11-NAU_PyBNF-GroundHogCGR.csv"
    submission(upper_h3_ohio=100.0, upper_h3_wy=3000.0).assign(
        reference_date="2026-07-11").to_csv(record, index=False)
    summer = tmp_path / "summer.csv"                    # weeks to its as-of, 2026-07-04
    truth_frame().assign(date=lambda t: (pd.to_datetime(t["date"]) - pd.Timedelta(days=105))
                         .dt.strftime("%Y-%m-%d")).to_csv(summer, index=False)
    r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(summer), str(record)],
                       capture_output=True, text=True, cwd=str(REPO), env=env)
    assert r.returncode == 0, r.stderr
    assert "hub population limit: not checked (not a FluSight round" in r.stdout
    assert "FLAG" not in r.stdout
