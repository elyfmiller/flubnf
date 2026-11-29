"""Submission files against the FluSight hub's own rules (app/core/hubcheck.py).

The hub validates a pull request with hubValidations (R) reading
hub-config/tasks.json. Here the same checks run in Python from a byte copy
of that file (app/core/assets/flusight-tasks.json), so CI checks every
file the writer produces for the first 2026-27 round (due Wednesday
2026-10-07, reference date Saturday 2026-10-10) without a hub clone.

With a clone named by FLUBNF_TEST_HUB (the suite itself reads no hub:
conftest.py), the vendored copy must equal the clone's tasks.json, and a
real console run (the Groundhog for real, the PF cells faked the way the
other run tests fake them) is checked against the clone's rules.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import hubcheck as HC                        # noqa: E402
from app.core import submit as SB                          # noqa: E402

ASOF = "2026-10-03"          # the data week the 2026-10-07 release ends on
REF = "2026-10-10"           # the Saturday after the Wednesday due date
PKG_LOCS = Path(__file__).resolve().parents[2] / "flubnf/data/locations.csv"


def _hub_clone():
    cand = os.environ.get("FLUBNF_TEST_HUB")
    if cand and (Path(cand) / "hub-config" / "tasks.json").is_file():
        return Path(cand)
    return None


HUB = _hub_clone()
needs_hub = pytest.mark.skipif(HUB is None, reason="no FluSight hub clone")


def _locations():
    return pd.read_csv(PKG_LOCS, dtype=str)


# ------------------------------------------------ the vendored rules

def test_the_vendored_rules_are_the_2026_27_hub_facts():
    """What the writer relies on, pinned from the vendored tasks.json."""
    r = HC.vendored_rules()
    assert REF in r["rounds"] and "2027-05-29" in r["rounds"]
    assert r["window"] == (-6, -3)                 # Sunday to Wednesday
    assert HC.submission_window(REF) == (
        pd.Timestamp("2026-10-04").date(), pd.Timestamp("2026-10-07").date())
    hosp = [t for t in r["tasks"] if t["target"] == "wk inc flu hosp"]
    assert len(hosp) == 1
    (t,) = hosp
    assert t["task_ids"]["horizon"] == ["-1", "0", "1", "2", "3"]
    assert set(t["task_ids"]["location"]) == set(_locations().location)
    assert len(t["task_ids"]["location"]) == 53
    q = t["output_types"]["quantile"]
    assert q["is_required"] and q["minimum"] == 0
    # the 23 levels, as text exactly as the writer prints them
    assert q["required_ids"] == [str(x) for x in SB.QUANTILES]
    assert {x["target"] for x in r["tasks"]} == {
        "wk inc flu hosp", "wk flu hosp rate change",
        "peak inc flu hosp", "peak week inc flu hosp",
        "wk inc flu prop ed visits"}


@needs_hub
def test_the_vendored_tasks_json_is_the_hubs():
    ours = HC.VENDORED_TASKS.read_bytes()
    theirs = (HUB / "hub-config" / "tasks.json").read_bytes()
    assert hashlib.sha256(ours).hexdigest() == \
        hashlib.sha256(theirs).hexdigest(), (
        "hub-config/tasks.json changed upstream: copy it to "
        "app/core/assets/flusight-tasks.json and rerun this suite")


@needs_hub
def test_the_vendored_validations_yml_is_the_hubs():
    ours = HC.VENDORED_VALIDATIONS.read_bytes()
    theirs = (HUB / "hub-config" / "validations.yml").read_bytes()
    assert hashlib.sha256(ours).hexdigest() == \
        hashlib.sha256(theirs).hexdigest(), (
        "hub-config/validations.yml changed upstream: copy it to "
        "app/core/assets/flusight-validations.yml and rerun this suite")


def test_the_vendored_population_share_is_the_hubs_rule():
    """cdcepi 2e59ad41 (2026-11-12): 'wk inc flu hosp' quantiles at most
    0.5% of the location's population."""
    assert HC.popn_share_rules(HC.VENDORED_VALIDATIONS.read_text()) == [
        {"check": "max_hosp_popn_frac", "targets": ["wk inc flu hosp"],
         "output_types": ["quantile"], "popn_frac": 0.005}]


_YML = """default:
    validate_model_data:
      counts_lt_popn:
        fn: "opt_check_tbl_counts_lt_popn"
        pkg: "hubValidations"
        args:
          targets: !expr list(target = 'wk inc flu hosp')
{check}
      max_prop_ed_visits:
        fn: "cstm_check_tbl_value_max"
        args:
          max_value: 0.25
"""


@pytest.mark.parametrize("check, want", [
    # the hub's own form
    ("""      max_hosp_popn_frac:
        fn: "cstm_check_tbl_value_max_popn_frac"
        source: "src/validations/R/cstm_check_tbl_value_max.R"
        args:
          targets: !expr list(target = 'wk inc flu hosp')
          output_types: !expr c('quantile')
          popn_frac: 0.005
          popn_file_path: "auxiliary-data/locations.csv\"""",
     [("max_hosp_popn_frac", ["wk inc flu hosp"], ["quantile"], 0.005)]),
    # single quotes, a comment, no output_types (the R default: quantile)
    ("""      share:
        fn: 'cstm_check_tbl_value_max_popn_frac'  # popn
        args:
          targets: !expr list(target = "wk inc flu hosp")
          popn_frac: 0.001   # tightened""",
     [("share", ["wk inc flu hosp"], ["quantile"], 0.001)]),
    # no targets: every target, as in the R function
    ("""      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          output_types: !expr c('quantile', 'sample')
          popn_frac: 0.3""",
     [("share", None, ["quantile", "sample"], 0.3)]),
    # a share of 0 is a share (the R function's lower bound)
    ("""      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          popn_frac: 0""", [("share", None, ["quantile"], 0.0)]),
    # a share outside 0 to 1, or not a number: no rule
    ("""      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          popn_frac: 1.5""", []),
    ("""      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          popn_frac: !expr 1/200""", []),
    # output types in a form the reader does not follow: no rule, so the
    # clone's file falls back to FluBNF's copy (share_rules)
    ("""      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          output_types: quantile
          popn_frac: 0.005""", []),
    # no such check
    ("", []),
], ids=["hub-form", "quotes-comments-default-type", "every-target",
        "share-zero", "share-over-one", "share-not-a-number",
        "output-types-unquoted", "no-check"])
def test_the_share_reader_follows_the_files_forms(check, want):
    got = HC.popn_share_rules(_YML.format(check=check))
    assert [(r["check"], r["targets"], r["output_types"], r["popn_frac"])
            for r in got] == want


def _hub_with(tmp_path, name, text):
    hub = tmp_path / name
    (hub / "hub-config").mkdir(parents=True)
    if text is not None:
        (hub / "hub-config" / "validations.yml").write_text(text)
    return hub


def test_the_share_comes_from_the_hub_clone_when_it_has_one(tmp_path,
                                                            monkeypatch):
    import flubnf.settings as ST
    rule = """      share:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          targets: !expr list(target = 'wk inc flu hosp')
          popn_frac: {frac}"""
    # the clone's own share
    monkeypatch.setattr(ST, "HUB", _hub_with(
        tmp_path, "a", _YML.format(check=rule.format(frac="0.002"))))
    r = HC.share_rules()
    assert r["source"] == "hub clone"
    assert [x["popn_frac"] for x in r["rules"]] == [0.002]
    # a hub update rewrites the same file: the new share is read
    a = ST.HUB / "hub-config" / "validations.yml"
    a.write_text(_YML.format(check=rule.format(frac="0.005")))
    st = a.stat()
    os.utime(a, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    assert [x["popn_frac"] for x in HC.share_rules()["rules"]] == [0.005]
    # the check commented out: the hub dropped it
    monkeypatch.setattr(ST, "HUB", _hub_with(tmp_path, "a2", _YML.format(
        check="\n".join("#" + ln for ln in
                        rule.format(frac="0.001").splitlines()))))
    r = HC.share_rules()
    assert r["source"] == "hub clone" and r["rules"] == []
    # an empty file (a hub pull rewriting it): FluBNF's copy, not "dropped"
    monkeypatch.setattr(ST, "HUB", _hub_with(tmp_path, "a3", ""))
    assert HC.share_rules()["source"] == "FluBNF's copy"
    # the hub dropped the check: no rule, not FluBNF's copy
    monkeypatch.setattr(ST, "HUB", _hub_with(tmp_path, "b",
                                             _YML.format(check="")))
    r = HC.share_rules()
    assert r["source"] == "hub clone" and r["rules"] == []
    # the check in a form this reader does not follow: FluBNF's copy
    monkeypatch.setattr(ST, "HUB", _hub_with(
        tmp_path, "c", _YML.format(check=rule.format(frac="!expr 1/200"))))
    r = HC.share_rules()
    assert r["source"] == "FluBNF's copy"
    assert [x["popn_frac"] for x in r["rules"]] == [0.005]
    # a sparse clone without hub-config: FluBNF's copy
    monkeypatch.setattr(ST, "HUB", _hub_with(tmp_path, "d", None))
    assert HC.hub_validations() is None
    assert HC.share_rules()["source"] == "FluBNF's copy"


def test_the_rules_digest_follows_both_validations_files(tmp_path,
                                                        monkeypatch):
    """Kept check results are dropped at start when either validations.yml
    differs from the one that made them."""
    import shutil
    import flubnf.settings as ST
    from app.ui.routes.output import _rules_digest
    hub = _hub_with(tmp_path, "h", _YML.format(check=""))
    monkeypatch.setattr(ST, "HUB", hub)
    a = _rules_digest()
    (hub / "hub-config" / "validations.yml").write_text(
        _YML.format(check="      share:\n        fn: \"x\""))
    b = _rules_digest()
    assert b != a
    copy = tmp_path / "copy.yml"
    shutil.copy(HC.VENDORED_VALIDATIONS, copy)
    monkeypatch.setattr(HC, "VENDORED_VALIDATIONS", copy)
    assert _rules_digest() == b
    copy.write_text(copy.read_text().replace("0.005", "0.004"))
    assert _rules_digest() != b
    monkeypatch.setattr(ST, "HUB", _hub_with(tmp_path, "none", None))
    assert _rules_digest() not in (a, b)


# ------------------------------------------------ the files the writer makes

def _samples(y: float, rng) -> dict:
    """PF-shaped canonical samples around a last observation `y`."""
    d = {"origin": list(y * np.exp(rng.normal(0, .05, 2000)))}
    for h in range(4):
        d[str(h)] = list(y * np.exp(rng.normal(.08 * (h + 1),
                                               .25 * np.sqrt(h + 1), 2000)))
    return d


def _build(tmp_path):
    """Both files for REF, every location, from both row builders: a range
    of sizes including the dead cells a summer vintage holds (0) and the
    national count."""
    from app.core.floor import floor_quantiles, floor_samples
    rng = np.random.default_rng(3)
    locs = _locations()
    sizes = [0, 0, 1, 3, 12, 40, 150, 900]
    pf_rows, an_rows = [], []
    for i, fips in enumerate(locs.location):
        y = 9000.0 if fips == "US" else float(sizes[i % len(sizes)])
        s = floor_samples(_samples(y, rng), fips, ASOF)
        pf_rows += SB.quantile_rows(s, fips, ASOF)
        q = {str(h): {float(L): (y + 1) * (0.5 + L) * (1 + .2 * h)
                      for L in SB.QUANTILES} for h in range(4)}
        an_rows += SB.rows_from_quantiles(floor_quantiles(q), fips, ASOF)
    return (SB.write_submission(pf_rows, "pf", ASOF, tmp_path),
            SB.write_submission(an_rows, "analogue", ASOF, tmp_path))


def _assert_all_pass(path, rules=None, populations=None):
    res = HC.check_file(path, rules=rules, populations=populations)
    failed = {k: v for k, v in res.items() if v}
    assert not failed, f"{path.name}: {failed}"
    return res


def test_the_first_round_files_pass_every_hub_check(tmp_path):
    for p in _build(tmp_path):
        assert p.name == f"{REF}-{p.parent.name}.csv"
        assert p.parent.name in (SB.hub_model_id("pf"),
                                 SB.hub_model_id("analogue"))
        _assert_all_pass(p)
        d = pd.read_csv(p, dtype=str, keep_default_na=False)
        assert list(d.columns) == list(HC.COLUMNS)
        assert set(d.reference_date) == {REF}
        assert d.location.nunique() == 53
        assert sorted(set(d.horizon)) == ["0", "1", "2", "3"]
        assert sorted(set(d.target_end_date)) == [
            "2026-10-10", "2026-10-17", "2026-10-24", "2026-10-31"]
        assert len(d) == 53 * 4 * 23
        assert d.value.str.fullmatch(r"\d+").all()      # whole, non-negative


@needs_hub
def test_the_first_round_files_pass_the_clones_rules(tmp_path):
    rules = HC.rules_from_tasks(HC.load_tasks(
        HUB / "hub-config" / "tasks.json"))
    pops = dict(zip(*pd.read_csv(HUB / "auxiliary-data" / "locations.csv",
                                 dtype=str)[["location", "population"]]
                    .T.values))
    pops = {k: float(v) for k, v in pops.items()}
    for p in _build(tmp_path):
        _assert_all_pass(p, rules=rules, populations=pops)


# ------------------------------------------------ the checker catches defects

@pytest.fixture(scope="module")
def good(tmp_path_factory):
    p, _ = _build(tmp_path_factory.mktemp("good"))
    return p, HC.read_text_frame(p)


def _run(p, d, name=None, dirname=None):
    return HC.check_frame(d, name or p.name, dirname or p.parent.name)


@pytest.mark.parametrize("check, mutate", [
    ("values_valid", lambda d: d.assign(location=d.location.str.lstrip("0"))),
    ("values_valid", lambda d: d.assign(target="wk inc flu hospitalizations")),
    ("values_valid", lambda d: d.assign(output_type_id=d.output_type_id
                                        .replace("0.1", "0.10"))),
    ("values_valid", lambda d: d.assign(horizon=d.horizon.replace("3", "4"))),
    ("value_integer", lambda d: d.assign(value=d.value + ".5")),
    ("value_col_valid", lambda d: d.assign(value="-" + d.value)),
    ("value_col_valid", lambda d: d.assign(value=d.value.where(
        d.index != 5, "NA"))),
    ("ascending", lambda d: d.assign(value=d.value.where(
        d.index != 0, "999999"))),
    ("values_required", lambda d: d[d.output_type_id != "0.975"]),
    ("rows_unique", lambda d: pd.concat([d, d.head(3)])),
    ("horizon_timediff", lambda d: d.assign(target_end_date=d
                                            .target_end_date.where(
        d.horizon != "2", "2026-10-31"))),
    ("match_round_id", lambda d: d.assign(reference_date=d.reference_date
                                          .where(d.index != 0,
                                                 "2026-10-17"))),
    ("colnames", lambda d: d.assign(model_id="x")),
    ("colnames", lambda d: d.drop(columns=["target_end_date"])),
    ("col_types", lambda d: d.assign(horizon=d.horizon + ".0")),
    ("counts_lt_popn", lambda d: d.assign(value=d.value.where(
        d.location != "56", "99999999"))),
])
def test_the_checker_catches(good, check, mutate):
    p, d = good
    assert not HC.failures(_run(p, d), allow_round=False)
    res = _run(p, mutate(d.copy()).reset_index(drop=True))
    assert res[check], f"{check} missed: {res}"


def test_the_checker_reads_the_name_and_the_folder(good):
    p, d = good
    assert _run(p, d, name="2026-10-10-NAU-PyBNF-OracleSIHRS.csv")["file_name"]
    assert _run(p, d, name="2026-10-10-NAU_PyBNF-OracleSIHRSxxxxxxx.csv"
                )["file_name"]                    # a model_abbr over 16
    assert _run(p, d, dirname="NAU_PyBNF-GroundHogCGR")["file_location"]
    off = HC.check_frame(d.assign(reference_date="2026-07-11"),
                         "2026-07-11-NAU_PyBNF-OracleSIHRS.csv",
                         "NAU_PyBNF-OracleSIHRS")
    assert off[HC.ROUND_CHECK]                    # the summer: not a round
    assert not [f for f in HC.failures(off) if "values_valid" in f]


def test_the_writer_refuses_what_the_hub_would_reject(tmp_path):
    """The gate runs on the written bytes: a location code the hub does
    not know never reaches its file name."""
    rows = SB.quantile_rows({"0": list(np.linspace(5, 50, 200))}, "6", ASOF)
    with pytest.raises(ValueError, match="hub's checks"):
        SB.write_submission(rows, "pf", ASOF, tmp_path)
    assert not list(tmp_path.rglob("*.csv"))
    assert not list(tmp_path.rglob("*.tmp"))


def test_an_off_season_replay_is_written_as_a_record(tmp_path):
    """A summer as-of is a correct file whose date is not a round: written
    (the run's record), and the Output page says it is not a round."""
    from app.ui.routes.output import _check_line, _date_window
    rows = SB.quantile_rows({str(h): list(np.linspace(5, 50, 200))
                             for h in range(4)}, "06", "2026-07-04")
    p = SB.write_submission(rows, "pf", "2026-07-04", tmp_path)
    st = _check_line(str(p))
    assert st["ok"] and st["text"] == "Passes the hub's checks"
    assert _date_window("2026-07-11") == (
        "2026-07-11 is not a FluSight round, so its files are a record.")


def test_the_output_page_names_the_due_date(tmp_path):
    import datetime as dt
    from app.ui.routes.output import _check_line, _date_window
    p, _ = _build(tmp_path)
    assert _check_line(str(p)) == {"ok": True, "warn": False,
                                   "text": "Passes the hub's checks"}
    assert _date_window(REF, dt.date(2026, 10, 6)) == (
        "Due Wed 2026-10-07, 11 PM ET.")
    assert "closed" in _date_window(REF, dt.date(2026, 10, 8))


# ------------------------------------------------ the hub's population share

def _share(frac=0.005):
    return {"rules": [{"check": "max_hosp_popn_frac",
                       "targets": ["wk inc flu hosp"],
                       "output_types": ["quantile"], "popn_frac": frac}],
            "source": "FluBNF's copy", "path": ""}


def _analogue_rows(high: dict) -> list:
    """Groundhog-shaped rows for every location, small values; for each
    location in `high`, its 0.99 level at horizon 3 is that value (still
    ascending: it is the top level)."""
    from app.core.floor import floor_quantiles
    rows = []
    for i, fips in enumerate(_locations().location):
        y = 9000.0 if fips == "US" else float([1, 3, 12, 40][i % 4])
        q = {str(h): {float(L): (y + 1) * (0.5 + L) * (1 + .2 * h)
                      for L in SB.QUANTILES} for h in range(4)}
        if fips in high:
            q["3"][0.99] = float(high[fips])
        rows += SB.rows_from_quantiles(floor_quantiles(q), fips, ASOF)
    return rows


def test_a_value_above_the_hubs_share_is_flagged_and_kept(tmp_path,
                                                          monkeypatch):
    """Decided 2026-11-11: FluBNF flags a location and keeps it. The writer
    never reads the share (it keeps Wyoming, the bytes as written), the
    hub check proper passes, and the pages say what the hub will refuse."""
    from app.ui.routes import output as OUT
    pops = HC._populations()
    assert pops["56"] == 587618
    lim = 0.005 * pops["56"]
    over = int(lim) + 1                  # above 0.5%, far below 30%
    rows = _analogue_rows({"56": over})
    calls: list = []
    real = HC.share_flags
    dropped: dict = {}
    with monkeypatch.context() as mp:
        # working share functions that record any call: a writer that read
        # the share, even inside a try or through summary, would show here
        mp.setattr(HC, "share_rules",
                   lambda: calls.append("share_rules") or _share(0.001))
        mp.setattr(HC, "share_flags", lambda *a, **k: calls.append(
            "share_flags") or real(*a, **k))
        p = SB.write_submission(rows, "analogue", ASOF, tmp_path,
                                dropped=dropped)
    assert calls == [] and dropped == {}
    d = pd.read_csv(p, dtype=str, keep_default_na=False)
    assert d.location.nunique() == 53 and str(over) in set(
        d[d.location == "56"].value)
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    assert not HC.failures(HC.check_file(p))
    monkeypatch.setattr(HC, "share_rules", lambda: _share())
    s = HC.summary(p)
    assert s["ok"] and s["round"] and len(s["flags"]) == 1
    assert s["problems"] == []                 # a flag is not a hub failure
    assert s["flags"][0] == (
        "Wyoming (56), 1 of 92 values above 2,938 "             # 2,938.09
        f"(0.5% of its population of {pops['56']:,.0f}); the largest is "
        f"{over:,} (horizon 3, quantile 0.99)")
    assert s["flag_rule"] == (
        "The hub's pull-request validation reports an error for a "
        "'wk inc flu hosp' quantile above 0.5% of the location's population "
        "(read from FluBNF's copy of the hub's hub-config/validations.yml, "
        f"{HC.VENDORED_VALIDATIONS_FROM}). FluBNF keeps these values in the "
        "file; the FluSight team may still accept the file after review.")
    assert s["share_basis"] == ["FluBNF's copy",
                                [[0.005, ["wk inc flu hosp"], ["quantile"]]]]
    OUT._CHECKED.pop(str(p), None)
    st = OUT._check_line(str(p))
    assert st == {"ok": True, "warn": True,
                  "text": "1 location, the furthest over " + s["flags"][0]}
    assert OUT._flag_lines(s) == s["flags"] + [s["flag_rule"]]
    assert hashlib.sha256(p.read_bytes()).hexdigest() == before
    # the same file within the share: no flag, the badge as before
    monkeypatch.setattr(HC, "share_rules", lambda: _share(0.3))
    s = HC.summary(p)
    assert s["ok"] and s["flags"] == [] and s["flag_rule"] == ""


def test_a_file_of_a_week_that_is_no_round_is_not_flagged(tmp_path,
                                                          monkeypatch):
    """The hub never validates a summer record: no flag, whatever its
    values."""
    rows = SB.quantile_rows({str(h): list(np.linspace(5, 9000, 200))
                             for h in range(4)}, "56", "2026-07-04")
    p = SB.write_submission(rows, "pf", "2026-07-04", tmp_path)
    monkeypatch.setattr(HC, "share_rules", lambda: _share(0.001))
    s = HC.summary(p)
    assert s["ok"] and not s["round"] and s["flags"] == []
    assert HC.share_flags(HC.read_text_frame(p), rules=_share(0.001))


def test_a_kept_result_is_checked_again_when_the_hubs_share_moves(
        tmp_path, monkeypatch):
    """A hub update moves the clone's share while the console runs: a file
    checked before is checked again, and a relaunch does not bring the old
    result back (it is kept with the share it was judged against)."""
    import flubnf.settings as ST
    import app.core.runs as runs_mod
    from app.ui.routes import output as OUT
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setattr(runs_mod, "APP_STATE", state)
    monkeypatch.setattr(OUT, "_CHECKED", {})
    monkeypatch.setattr(OUT, "_CHECKS_READ", set())
    rule = """      max_hosp_popn_frac:
        fn: "cstm_check_tbl_value_max_popn_frac"
        args:
          targets: !expr list(target = 'wk inc flu hosp')
          output_types: !expr c('quantile')
          popn_frac: {frac}"""
    hub = _hub_with(tmp_path, "hub", _YML.format(check=rule.format(
        frac="0.005")))
    monkeypatch.setattr(ST, "HUB", hub)
    # Wyoming at 1,000: under 0.5% of its population, over 0.1%
    a = SB.write_submission(_analogue_rows({"56": 1000}), "analogue", ASOF,
                            tmp_path / "a")
    b = SB.write_submission(_analogue_rows({}), "pf", ASOF, tmp_path / "b")
    assert OUT._check_line(str(a)) == {"ok": True, "warn": False,
                                       "text": "Passes the hub's checks"}
    v = hub / "hub-config" / "validations.yml"
    v.write_text(_YML.format(check=rule.format(frac="0.001")))
    st = v.stat()
    os.utime(v, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    assert OUT._check_line(str(a))["warn"]
    OUT._check_line(str(b))                 # another file: the kept results
    kept = json.loads((state / OUT.CHECKS_FILE).read_text())
    assert {r[3]["share_basis"][1][0][0] for r in kept["files"]} == {0.001}
    # a relaunch reads the kept results back
    OUT._CHECKED.clear()
    OUT._CHECKS_READ.clear()
    assert OUT._check_line(str(a))["warn"]
    # an older result read back from disk, judged by another share, is
    # checked again too
    kept["files"] = [[r[0], r[1], r[2], dict(r[3], flags=[],
                                             share_basis=["x", []])]
                     for r in kept["files"]]
    (state / OUT.CHECKS_FILE).write_text(json.dumps(kept))
    OUT._CHECKED.clear()
    OUT._CHECKS_READ.clear()
    assert OUT._check_line(str(a))["warn"]


def test_the_share_check_reads_as_the_hub_does():
    """Above the limit fails, equal passes; only the rule's target and
    output type count; a location with no population, and a cell with no
    value, are not checked."""
    pops = {"56": 600000.0, "39": 1000000.0}       # limits 3000 and 5000
    rows = []
    for loc, tgt, ot, h, oid, v in [
            ("56", "wk inc flu hosp", "quantile", "2", "0.99", "3000"),  # equal
            ("39", "wk inc flu hosp", "quantile", "2", "0.99", "5001"),  # above
            ("39", "wk inc flu hosp", "quantile", "2", "0.975", "5000"),  # equal
            ("39", "wk inc flu hosp", "quantile", "3", "0.99", "6000"),  # above
            ("56", "peak inc flu hosp", "quantile", "2", "0.99", "99999"),
            ("56", "wk inc flu hosp", "pmf", "2", "large_increase", "99999"),
            ("99", "wk inc flu hosp", "quantile", "2", "0.99", "99999"),
            ("56", "wk inc flu hosp", "quantile", "2", "0.5", "NA")]:
        rows.append({"reference_date": REF, "target": tgt, "horizon": h,
                     "target_end_date": "2026-10-24", "location": loc,
                     "output_type": ot, "output_type_id": oid, "value": v})
    d = pd.DataFrame(rows).astype(str)
    names = {"39": "Ohio", "56": "Wyoming"}
    got = HC.share_flags(d, populations=pops, rules=_share(), names=names)
    assert got == ["Ohio (39), 2 of 3 values above 5,000 (0.5% of its "
                   "population of 1,000,000); the largest is 6,000 "
                   "(horizon 3, quantile 0.99)"]
    d.loc[0, "value"] = "3000.5"
    got = HC.share_flags(d, populations=pops, rules=_share(), names=names)
    # Wyoming's NA cell is not checked: 1 of 1
    assert got == [got[0], "Wyoming (56), 1 of 1 values above 3,000 (0.5% "
                   "of its population of 600,000); the largest is 3,000.5 "
                   "(horizon 2, quantile 0.99)"]
    assert got[0].startswith("Ohio (39)")         # 6000/5000 over 3000.5/3000
    assert HC.share_flags(d, populations={}, rules=_share()) == []
    assert HC.share_flags(d, populations=pops,
                          rules={"rules": [], "source": ""}) == []
    # a share of 0: every positive value is above it
    assert len(HC.share_flags(d, populations=pops, rules=_share(0.0),
                              names=names)) == 2


def test_the_rule_sentence_reads_for_any_target():
    every = {"rules": [{"check": "s", "targets": None,
                        "output_types": ["quantile"], "popn_frac": 0.005}],
             "source": "hub clone", "path": ""}
    assert HC.share_rule_text(every).startswith(
        "The hub's pull-request validation reports an error for any "
        "target's quantile above 0.5% of the location's population (read "
        "from the hub clone's hub-config/validations.yml).")
    assert HC.share_rule_text(_share()).startswith(
        "The hub's pull-request validation reports an error for a "
        "'wk inc flu hosp' quantile above 0.5%")


def test_a_file_that_cannot_be_read_is_not_read_again_on_every_look(
        tmp_path, monkeypatch):
    """Only a round's file carries flags: an unreadable file's result does
    not depend on the share, and is kept like any other."""
    import app.core.runs as runs_mod
    from app.ui.routes import output as OUT
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    monkeypatch.setattr(OUT, "_CHECKED", {})
    monkeypatch.setattr(OUT, "_CHECKS_READ", set())
    bad = tmp_path / "NAU_PyBNF-OracleSIHRS" / f"{REF}-NAU_PyBNF-OracleSIHRS.csv"
    bad.mkdir(parents=True)                   # a folder: unreadable as a CSV
    calls, real = [], HC.summary
    monkeypatch.setattr(HC, "summary",
                        lambda p: calls.append(p) or real(p))
    for _ in range(3):
        s = OUT._check_summary(str(bad))
    assert not s["ok"] and s["problems"][0].startswith("unreadable:")
    assert len(calls) == 1


def test_the_limit_never_reads_as_the_value_it_flags():
    """Oklahoma's 0.5% is 20,476.965: a count of 20,477 is above it, and
    the line says so (not "above 20,477.0")."""
    d = pd.DataFrame([{"reference_date": REF, "target": "wk inc flu hosp",
                       "horizon": "2", "target_end_date": "2026-10-24",
                       "location": "40", "output_type": "quantile",
                       "output_type_id": "0.99", "value": "20477"}])
    got = HC.share_flags(d, populations={"40": 4095393.0}, rules=_share(),
                         names={"40": "Oklahoma"})
    assert got == ["Oklahoma (40), 1 of 1 values above 20,476.9 (0.5% of its "
                   "population of 4,095,393); the largest is 20,477 "
                   "(horizon 2, quantile 0.99)"]


def _flag_frame(values: dict) -> pd.DataFrame:
    return pd.DataFrame([{"reference_date": REF, "target": "wk inc flu hosp",
                          "horizon": "1", "target_end_date": "2026-10-17",
                          "location": loc, "output_type": "quantile",
                          "output_type_id": "0.99", "value": str(v)}
                         for loc, v in values.items()]).astype(str)


def test_the_worst_location_comes_first_and_the_rest_are_counted():
    # by how far over its own limit, not by size: 1,000 over 500 (2x)
    # before 6,000 over 5,000 (1.2x)
    got = HC.share_flags(_flag_frame({"01": 1000, "02": 6000}),
                         populations={"01": 100000.0, "02": 1000000.0},
                         rules=_share(), names={})
    assert [g.split(",")[0] for g in got] == ["01", "02"]
    pops = {f"{i:02d}": 100000.0 for i in range(15)}      # limits 500
    got = HC.share_flags(_flag_frame({f"{i:02d}": 501 + 10 * i
                                      for i in range(15)}),
                         populations=pops, rules=_share(), names={})
    assert len(got) == HC.SHARE_LINES + 1
    assert got[0].startswith("14, ") and got[1].startswith("13, ")
    assert got[-1] == "and 3 more locations"
    from app.ui.routes.output import _check_head, _flag_count
    s = {"ok": True, "problems": [], "flags": got}
    assert _flag_count(s) == 15
    assert _check_head(s) == "Above the hub's population limit in 15 locations"
    # exactly SHARE_LINES locations: no count line
    got = HC.share_flags(_flag_frame({f"{i:02d}": 501 for i in range(12)}),
                         populations=pops, rules=_share(), names={})
    assert len(got) == 12 and not got[-1].startswith("and ")
    assert _flag_count({"flags": got}) == 12


def test_the_file_badge_shows_the_flag_and_keeps_its_other_states():
    from app.ui import server as srv
    m = srv.templates.env.get_template("_filerow.html").make_module()
    ok = str(m.checks(True, "Passes the hub's checks", [], "c1"))
    assert "uk-badge--ok" in ok and "uk-tt-line" not in ok
    assert ok == str(m.checks(True, "Passes the hub's checks", [], "c1",
                              flags=[], name="f.csv"))
    lines = ["Wyoming (56), 1 of 92 values above 2,938",
             "The hub's pull-request validation reports an error"]
    warn = str(m.checks(True, "Above the hub's population limit in 1 "
                        "location", [], "c2", flags=lines, name="f.csv"))
    assert "uk-badge--warn" in warn and "uk-badge--error" not in warn
    assert warn.count("uk-tt-line") == 2 and "Wyoming (56)" in warn
    assert "More about the hub&#39;s population limit for f.csv" in warn
    closed = str(m.checks(True, "Above the hub's population limit in 1 "
                          "location", [], "c3", flags=lines,
                          flag_state="neutral", name="f.csv"))
    assert "uk-badge--neutral" in closed and "uk-badge--warn" not in closed
    bad = str(m.checks(False, "Fails 1 hub check", ["colnames: missing"],
                       "c4", flags=["Wyoming (56), above"], name="f.csv"))
    assert "uk-badge--error" in bad
    assert (bad.index("colnames: missing")
            < bad.index("Also above the hub's population limit, kept in "
                        "the file:")
            < bad.index("Wyoming (56), above"))


@pytest.mark.parametrize("utc, text", [
    # Wed 2026-10-07 22:59 EDT (UTC-4): still open
    ("2026-10-08T02:59", "Due Wed 2026-10-07, 11 PM ET."),
    # 23:00 EDT: closed, though it is still Wednesday in Arizona (20:00)
    ("2026-10-08T03:00", "The window closed Wed 2026-10-07."),
    # Wed 20:30 EDT is already Thursday in UTC: still open
    ("2026-10-08T00:30", "Due Wed 2026-10-07, 11 PM ET."),
    # Sat 2026-10-03 23:30 EDT is Sunday in UTC: the window opens Sunday ET
    ("2026-10-04T03:30", "Due Sun 2026-10-04 to Wed 2026-10-07, 11 PM ET."),
])
def test_the_due_line_reads_the_clock_in_eastern_time(tmp_path, utc, text):
    """The hub closes at 11 PM Eastern on the Wednesday: the line follows
    that clock, whatever the machine's own time zone."""
    import datetime as dt
    from app.ui.routes.output import _date_window
    now = dt.datetime.fromisoformat(utc).replace(tzinfo=dt.timezone.utc)
    assert _date_window(REF, now=now) == text


@pytest.mark.parametrize("utc, et", [
    ("2026-11-01T05:30", (2026, 11, 1, 1, 30)),    # 01:30 EDT, before the change
    ("2026-11-01T06:30", (2026, 11, 1, 1, 30)),    # 01:30 EST, after it
    ("2026-11-05T03:59", (2026, 11, 4, 22, 59)),   # the first EST deadline
    ("2027-03-14T07:30", (2027, 3, 14, 3, 30)),    # spring forward
])
@pytest.mark.parametrize("tzdb", [True, False], ids=["zoneinfo", "us-rule"])
def test_eastern_time_follows_daylight_saving(utc, et, tzdb, monkeypatch):
    """Both paths: zoneinfo, and the US rule for a machine without a tz
    database (a bare Windows Python)."""
    import datetime as dt
    import zoneinfo
    from app.ui.routes.output import _eastern
    if not tzdb:
        def _missing(key):
            raise zoneinfo.ZoneInfoNotFoundError(key)
        monkeypatch.setattr(zoneinfo, "ZoneInfo", _missing)
    now = dt.datetime.fromisoformat(utc).replace(tzinfo=dt.timezone.utc)
    got = _eastern(now)
    assert (got.year, got.month, got.day, got.hour, got.minute) == et


# ------------------------------------------------ a real console run

def _vintage_for(asof: str, tmp: Path) -> Path:
    """The clone's vintage for `asof`, or (before the season's first
    release lands) the newest real vintage with the weeks after it copied
    from the same weeks a year earlier (+364 days, same weekday)."""
    arch = HUB / "auxiliary-data" / "target-data-archive"
    name = f"target-hospital-admissions_{asof}.csv"
    out = tmp / "archive"
    out.mkdir()
    if (arch / name).is_file():
        (out / name).write_bytes((arch / name).read_bytes())
        return out
    newest = sorted(arch.glob("target-hospital-admissions_*.csv"))[-1]
    v = pd.read_csv(newest, dtype={"location": str})
    v["date"] = pd.to_datetime(v["date"])
    last, end, yr = v.date.max(), pd.Timestamp(asof), pd.Timedelta(days=364)
    fill = v[(v.date > last - yr) & (v.date <= end - yr)].copy()
    fill["date"] += yr
    full = pd.concat([v, fill]).sort_values(["date", "location"])
    full["date"] = full["date"].dt.strftime("%Y-%m-%d")
    full.to_csv(out / name, index=False)
    return out


@needs_hub
@pytest.mark.parametrize("optional", [False, True],
                         ids=["default", "optional-rows"])
def test_a_real_console_run_writes_files_the_hub_accepts(tmp_path,
                                                         monkeypatch,
                                                         optional):
    """pipeline._run_all for as-of 2026-10-03 on every location: the
    Groundhog (with its shipped donors) and the output floor run for real
    on the clone's data; the PF cells are faked; both files pass every
    check against the clone's tasks.json and locations. `optional`: with
    both optional-output knobs on (horizon -1, the rate-change pmf); the
    files keep the hub names."""
    import app.core.data as core_data
    import app.core.engines.analogue as an_engine
    import app.core.engines.pf as pf_engine
    import app.core.oracle as oracle_mod
    import app.core.runs as runs_mod
    import app.core.scoring as scoring_mod
    import flubnf.settings as fs
    from app.core.runs import Ledger, RunSpec
    from app.ui import pipeline as P
    from app.ui import versions as V
    from app.ui.routes import forecast as F

    arch = _vintage_for(ASOF, tmp_path)
    locs_csv = HUB / "auxiliary-data" / "locations.csv"
    monkeypatch.setattr(core_data, "ARCHIVE", arch)
    monkeypatch.setattr(fs, "LOCATIONS", locs_csv)
    monkeypatch.setattr(an_engine, "LOCATIONS", locs_csv)
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path / "state")
    locs = pd.read_csv(locs_csv, dtype=str)
    names = list(locs.location_name)
    vint = pd.read_csv(arch / f"target-hospital-admissions_{ASOF}.csv",
                       dtype={"location": str})
    last = {n: float(vint[vint.location.str.zfill(2) == f].sort_values(
        "date").value.dropna().iloc[-1])
        for n, f in zip(locs.location_name, locs.location.str.zfill(2))}
    rng = np.random.default_rng(11)

    def _prepare(spec, w):
        (Path(w) / "cells.json").write_text("[]")
        return []
    monkeypatch.setattr(P, "_pf_engine_state", lambda: "ready")
    monkeypatch.setattr(pf_engine, "prepare", _prepare)
    monkeypatch.setattr(pf_engine, "execute",
                        lambda w: {f"{n}_r0": "ok" for n in names})
    monkeypatch.setattr(pf_engine, "collect",
                        lambda w: {n: _samples(last[n], rng) for n in names})
    monkeypatch.setattr(oracle_mod, "apply_week",
                        lambda s, asof, wd, **kw: (s, {"applied": True,
                                                       "bank": {"label": "stub"}}))

    def _no_truth():
        raise RuntimeError("no truth for a future week")
    monkeypatch.setattr(scoring_mod, "load_truth", _no_truth)
    monkeypatch.setattr(P, "_sleep_guard", lambda: None)
    monkeypatch.setattr(P, "_harvest_params", lambda w: {})
    monkeypatch.setattr(P, "_write_weekly_report", lambda *a, **k: None)
    monkeypatch.setattr(V, "_engine_versions_for_ledger", lambda e: {})

    extra = F._run_extra(2, "realtime", None)
    if optional:
        from app.core import knobs as K
        K.write_extra({"output.horizon_minus1": True,
                       "output.rate_change_pmf": True}, extra)
    P._run_all(RunSpec(engine="all", forecast_date=ASOF, locations=names,
                       replicates=1, extra=extra))
    row = next(iter(Ledger().rows(1)))
    outcome = json.loads(row.get("outcome") or "{}")
    assert not outcome.get("submission_errors"), outcome
    subs = outcome["submissions"]
    assert set(subs) == {SB.hub_model_id("pf"), SB.hub_model_id("analogue")}
    rules = HC.rules_from_tasks(HC.load_tasks(
        HUB / "hub-config" / "tasks.json"))
    pops = {l: float(p) for l, p in zip(locs.location, locs.population)}
    for model_id, path in subs.items():
        p = Path(path)
        assert p.name == f"{REF}-{model_id}.csv"
        _assert_all_pass(p, rules=rules, populations=pops)
        d = pd.read_csv(p, dtype=str)
        # the Groundhog skips a location whose last count is 0 (a ratio
        # of nothing); the hub takes any subset of locations
        want = 53 if model_id == SB.hub_model_id("pf") else \
            sum(1 for v in last.values() if v > 0)
        assert d.location.nunique() == want
        pmf = d[d.target == "wk flu hosp rate change"]
        m1 = d[d.horizon.astype(str) == "-1"]
        if not optional:
            assert pmf.empty and m1.empty
            continue
        assert pmf.location.nunique() == want
        if model_id == SB.hub_model_id("pf"):
            assert m1.location.nunique() == 53
            assert set(m1.target_end_date) == {ASOF}
        else:
            assert m1.empty          # its anchor is the as-of week


# ------------------------------------------------ the optional rows

def _build_optional(tmp_path):
    """The Oracle SIHRS file for REF with both optional outputs: horizon
    -1 from the anchor draws, and the rate-change pmf at horizons 0..3."""
    from app.core import optional_outputs as OPT
    from app.core.floor import floor_samples
    rng = np.random.default_rng(5)
    locs = _locations()
    sizes = [0, 0, 1, 3, 12, 40, 150, 900]
    rows = []
    for i, (fips, pop) in enumerate(zip(locs.location,
                                        locs.population.astype(float))):
        y = 9000.0 if fips == "US" else float(sizes[i % len(sizes)])
        s = floor_samples(_samples(y, rng), fips, ASOF)
        rows += SB.quantile_rows(s, fips, ASOF,
                                 horizons=SB.HORIZONS_WITH_MINUS1)
        rows += SB.rate_change_rows(OPT.pf_rate_change(s, y, pop, 0),
                                    fips, ASOF)
    return SB.write_submission(rows, "pf", ASOF, tmp_path)


def test_the_optional_rows_pass_every_hub_check(tmp_path):
    p = _build_optional(tmp_path)
    _assert_all_pass(p)
    d = HC.read_text_frame(p)
    q = d[d.target == "wk inc flu hosp"]
    assert sorted(set(q.horizon)) == ["-1", "0", "1", "2", "3"]
    assert set(q[q.horizon == "-1"].target_end_date) == {ASOF}
    pmf = d[d.target == "wk flu hosp rate change"]
    assert set(pmf.output_type) == {"pmf"}
    assert sorted(set(pmf.horizon)) == ["0", "1", "2", "3"]
    assert len(pmf) == 53 * 4 * 5
    assert len(d) == 53 * 5 * 23 + 53 * 4 * 5


@pytest.fixture(scope="module")
def good_optional(tmp_path_factory):
    p = _build_optional(tmp_path_factory.mktemp("optional"))
    return p, HC.read_text_frame(p)


def _first_pmf_task(d):
    """Row positions of the first rate-change task (five categories)."""
    pmf = d.index[d.output_type == "pmf"]
    return list(pmf[:5])


def _set_values(d, vals):
    d = d.copy()
    d.loc[_first_pmf_task(d), "value"] = [str(v) for v in vals]
    return d


@pytest.mark.parametrize("check, mutate", [
    # a category the hub does not define
    ("values_valid", lambda d: d.assign(output_type_id=d.output_type_id
                                        .replace("stable", "flat"))),
    # a pmf task summing to 0.9
    ("sum1", lambda d: _set_values(d, [0.1, 0.2, 0.3, 0.2, 0.1])),
    # and one a hair past R's all.equal tolerance
    ("sum1", lambda d: _set_values(d, [0.2, 0.2, 0.2, 0.2, 0.2000001])),
    # a negative probability (the task still sums to 1)
    ("value_col_valid", lambda d: _set_values(d, [-0.1, 0.3, 0.3, 0.3, 0.2])),
    # a probability above 1
    ("value_col_valid", lambda d: _set_values(d, [1.2, -0.05, -0.05, -0.05,
                                                  -0.05])),
    # a horizon -1 row ending on the reference date, not the week before
    ("horizon_timediff", lambda d: d.assign(target_end_date=d.target_end_date
                                            .where(d.horizon != "-1", REF))),
    # a task missing a category
    ("values_required", lambda d: d.drop(index=_first_pmf_task(d)[2])),
    # a rate-change horizon the hub does not take
    ("values_valid", lambda d: d.assign(horizon=d.horizon.where(
        d.output_type != "pmf", d.horizon.replace("3", "4")))),
])
def test_the_checker_catches_bad_optional_rows(good_optional, check, mutate):
    p, d = good_optional
    assert not HC.failures(_run(p, d), allow_round=False)
    res = _run(p, mutate(d.copy()).reset_index(drop=True))
    assert res[check], f"{check} missed: {res}"


def test_the_sum_tolerance_is_rs_all_equal_default():
    assert HC.PMF_SUM_TOL == 1.5e-8


# ------------------------------------------------ the hub's own files

def _clone_rules_and_pops():
    rules = HC.rules_from_tasks(HC.load_tasks(
        HUB / "hub-config" / "tasks.json"))
    locs = pd.read_csv(HUB / "auxiliary-data" / "locations.csv", dtype=str)
    return rules, {l: float(p) for l, p in zip(locs.location,
                                               locs.population)}


@needs_hub
def test_real_ensemble_files_with_these_rows_pass_the_checker():
    """FluSight-ensemble files that carry the optional rows pass: a 2023-24
    file (horizon -1 quantiles, rate-change pmf at -1..3) on every check
    but the 2026-27 whole-number rule, which it predates; a 2025-26 file
    (rate-change pmf at 0..3, whole numbers) on every check once its
    peak-week rows, whose ids name the 2025-26 weeks, are set aside."""
    rules, pops = _clone_rules_and_pops()
    ens = HUB / "model-output" / "FluSight-ensemble"
    old = ens / "2024-01-06-FluSight-ensemble.csv"
    new = ens / "2026-01-24-FluSight-ensemble.csv"
    if not (old.is_file() and new.is_file()):
        pytest.skip("the clone lacks the two ensemble files")
    d = HC.read_text_frame(old)
    assert (d.horizon == "-1").any() and (d.output_type == "pmf").any()
    assert set(d[d.output_type == "pmf"].horizon) == {"-1", "0", "1", "2",
                                                      "3"}
    res = HC.check_frame(d, old.name, old.parent.name, rules=rules,
                         populations=pops)
    assert {k for k, v in res.items() if v} <= {"value_integer"}, res
    d = HC.read_text_frame(new)
    d = d[d.target != "peak week inc flu hosp"].reset_index(drop=True)
    assert (d.target == "wk flu hosp rate change").any()
    res = HC.check_frame(d, new.name, new.parent.name, rules=rules,
                         populations=pops)
    assert not {k: v for k, v in res.items() if v}, res
    # and the same file with one task's pmf off by 0.1 does not
    i = d.index[d.output_type == "pmf"][0]
    bad = d.copy()
    bad.loc[i, "value"] = str(float(bad.loc[i, "value"]) + 0.1)
    assert HC.check_frame(bad, rules=rules, populations=pops)["sum1"]


@needs_hub
def test_the_categories_are_the_hubs_oracle_output():
    """Every observed category in the hub's target-data/oracle-output.csv
    (its scoring truth) is what app.core.categorical.category gives for
    the finalized counts in target-hospital-admissions.csv."""
    from app.core import categorical as cat
    o = pd.read_csv(HUB / "target-data" / "oracle-output.csv", dtype=str)
    o = o[(o.target == "wk flu hosp rate change")
          & (o.oracle_value.astype(float) == 1)]
    t = pd.read_csv(HUB / "target-data" / "target-hospital-admissions.csv",
                    dtype={"location": str})
    y = {(l, d): v for l, d, v in zip(t.location, t.date, t.value)}
    _, pops = _clone_rules_and_pops()
    n = bad = 0
    for r in o.itertuples():
        base = (pd.Timestamp(r.target_end_date)
                - pd.Timedelta(weeks=int(r.horizon) + 1)).strftime("%Y-%m-%d")
        a, b = y.get((r.location, r.target_end_date)), y.get((r.location, base))
        if a is None or b is None:
            continue
        n += 1
        bad += cat.category(a - b, pops[r.location], int(r.horizon)) != \
            r.output_type_id
    assert n > 1000 and bad == 0, (n, bad)
