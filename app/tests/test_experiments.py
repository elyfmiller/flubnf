"""The experiment file (app/core/experiments.py): its fields and defaults,
the derived id, the fingerprint, the size presets and their week rules,
the shipped replay an experiment is compared with, the plan, the replay
itself (run_week faked, and once the real prepare on
test_prepare_golden.py's hub) and the call after every week, run and its
summary at every segment end, preflight (a replay under way in another
process and an engine older than the console refused, a complete
experiment never refused for its engine), status and the queue flag,
find (in root() or another experiments folder), the list, delete, the
summary as a page shows it, the season offered, and stale kept to the
retro root it is given.

The calendar is the literal 2024-25 one and the shipped replays are
synthetic trees: the suite reads no hub (the truth a run scores against
is test_experiment_summary.py's synthetic one).
"""
import dataclasses
import json
import os
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd                                      # noqa: E402
import pytest                                            # noqa: E402

from app.core import contactmap as cm                    # noqa: E402
from app.core import experiments as X                    # noqa: E402
from app.core import library as L                        # noqa: E402
from app.core import retro                               # noqa: E402
from app.core import retro_store as RS                   # noqa: E402
from app.core import sandbox as sb                       # noqa: E402
from app.core.problem_codes import Refusal               # noqa: E402
from app.core.runs import RunSpec                        # noqa: E402
from flubnf import settings as hub_settings              # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SIHRS_FP = "5edca88e28ad6dbdeb97bf1aafd4f236bb89ee0b58dbb45e09c2f9179003fb7b"
#: sihrs / 2024-25 / smoke with the Oracle step: measured at 0e9e90b and
#: again at 53f1acf
SMOKE_FP = "f71935447872c098bd9908082d2fab064b3e76fd0887910225e132f5ff9180e0"
#: the 30 vintages of 2024-25 (2025-01-18 has none)
VINTAGES = ["2024-11-16", "2024-11-23", "2024-11-30", "2024-12-07",
            "2024-12-14", "2024-12-21", "2024-12-28", "2025-01-04",
            "2025-01-11", "2025-01-25", "2025-02-01", "2025-02-08",
            "2025-02-15", "2025-02-22", "2025-03-01", "2025-03-08",
            "2025-03-15", "2025-03-22", "2025-03-29", "2025-04-05",
            "2025-04-12", "2025-04-19", "2025-04-26", "2025-05-03",
            "2025-05-10", "2025-05-17", "2025-05-24", "2025-05-31",
            "2025-06-07", "2025-06-14"]
#: the weeks with no FluSight round
NO_ROUND = {"2025-05-31", "2025-06-07", "2025-06-14"}
PILOT_WEEKS = ["2024-11-16", "2024-11-30", "2024-12-14", "2024-12-28",
               "2025-01-11", "2025-01-25", "2025-02-08", "2025-02-22",
               "2025-03-08", "2025-03-22", "2025-04-05", "2025-04-19",
               "2025-05-03", "2025-05-17"]
SMOKE_WEEKS = ["2024-12-28", "2025-01-11"]
BOUNDS = ("2024-08-01", "2025-06-15")


def _has_round(w: str) -> bool:
    return w not in NO_ROUND


def _weeks(size: str, vintages=VINTAGES) -> list:
    return X.size_weeks(size, vintages, BOUNDS, _has_round)


def _refused(code: str, fn, *a, **k):
    with pytest.raises(Refusal) as e:
        fn(*a, **k)
    assert e.value.code == code, e.value.findings
    return str(e.value)


# ----------------------------------------------------------------- the file


def test_a_two_key_file_takes_the_defaults(tmp_path):
    p = tmp_path / X.SETTINGS
    p.write_text('{"model": "beta2@3", "season": "2024-25"}', encoding="utf-8")
    assert X.read(p) == {"model": "beta2@3", "season": "2024-25",
                         "size": "smoke", "oracle": False}
    assert X.read({"model": "sihrs", "season": "2024-25"}) == {
        "model": "sihrs", "season": "2024-25", "size": "smoke",
        "oracle": True}
    # a byte order mark, as Windows Notepad saves one
    p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())
    assert X.read(p)["model"] == "beta2@3"


def test_settings_text_says_the_oracle_step_and_round_trips():
    for s, kept in (
            ({"model": "sihrs", "season": "2024-25", "size": "smoke",
              "oracle": True}, {"model", "season", "oracle"}),
            ({"model": "sihrs", "season": "2024-25", "oracle": False},
             {"model", "season", "oracle"}),
            ({"model": "beta2@3", "season": "2024-25", "size": "pilot",
              "oracle": False}, {"model", "season", "size", "oracle"}),
            ({"model": "beta2@3", "season": "2024-25", "oracle": True},
             {"model", "season", "oracle"})):
        text = X.settings_text(s)
        assert set(json.loads(text)) == kept
        assert text == json.dumps(json.loads(text), indent=1,
                                  sort_keys=True) + "\n"
        assert X.read(json.loads(text)) == X.read(s)


@pytest.mark.parametrize("raw, code", [
    ({"model": "sihrs", "season": "2024-25", "format_version": 1},
     "FIELD_UNKNOWN"),
    ({"model": "sihrs", "season": "2024-25", "particles": 200},
     "FIELD_UNKNOWN"),
    ({"model": "sihrs"}, "FIELD_MISSING"),
    ({"season": "2024-25"}, "FIELD_MISSING"),
    ({"model": "sihrs", "season": "2024-25", "oracle": "yes"}, "FIELD_TYPE"),
    ({"model": "sihrs", "season": 2024}, "FIELD_TYPE"),
    ({"model": "sihrs", "season": "2024-25", "size": "huge"}, "SIZE_UNKNOWN"),
    ({"model": "beta2", "season": "2024-25"}, "MODEL_REF"),
    ({"model": "sihrs\n", "season": "2024-25"}, "MODEL_REF"),
    # the id puts the season in a folder name
    ({"model": "sihrs", "season": "../../x"}, "SEASON_NO_WEEKS"),
    ({"model": "sihrs", "season": "2024-25/../y"}, "SEASON_NO_WEEKS"),
    (["model", "sihrs"], "EXPERIMENT_UNREADABLE"),
])
def test_each_settings_problem(raw, code):
    assert code in [f["code"] for f in X.validate(raw)]
    if isinstance(raw, dict):
        _refused(code, X.read, raw)


def test_an_unreadable_file(tmp_path):
    p = tmp_path / X.SETTINGS
    _refused("EXPERIMENT_UNREADABLE", X.read, p)              # missing
    p.write_text("{model: sihrs}", encoding="utf-8")
    _refused("EXPERIMENT_UNREADABLE", X.read, p)              # not JSON
    p.write_text("[]", encoding="utf-8")
    _refused("EXPERIMENT_UNREADABLE", X.read, p)              # not an object
    p.write_text("[" * 10_000 + "]" * 10_000, encoding="utf-8")
    _refused("EXPERIMENT_UNREADABLE", X.read, p)              # too deep


# ------------------------------------------------------------------- ids


def test_the_id_is_derived():
    assert X.experiment_id({"model": "beta2@3", "season": "2024-25",
                            "size": "pilot"}) == "beta2-v3_2024-25_pilot"
    assert X.experiment_id({"model": "beta2@3", "season": "2024-25",
                            "oracle": True}) == "beta2-v3_2024-25_smoke_oracle"
    assert X.experiment_id({"model": "sihrs", "season": "2024-25"}
                           ) == "sihrs_2024-25_smoke_oracle"
    assert X.experiment_id({"model": "sihrs-natg", "season": "2023-24",
                            "size": "full"}) == "sihrs-natg_2023-24_full"
    assert X.experiment_id({"model": "sihrs", "season": "2024-25",
                            "oracle": False}) == "sihrs_2024-25_smoke"


# ------------------------------------------------------------ fingerprint


def test_the_fingerprint():
    base = {"model": "beta2@3", "season": "2024-25"}
    fp = X.fingerprint(base, SIHRS_FP)
    written = {"oracle": False, "size": "smoke", "season": "2024-25",
               "model": "beta2@3"}
    assert X.fingerprint(written, SIHRS_FP) == fp       # defaults, key order
    assert X.fingerprint(dict(base, model="other@9"), SIHRS_FP) == fp
    for other in (X.fingerprint(base, "0" * 64),
                  X.fingerprint(dict(base, season="2023-24"), SIHRS_FP),
                  X.fingerprint(dict(base, size="pilot"), SIHRS_FP),
                  X.fingerprint(dict(base, oracle=True), SIHRS_FP)):
        assert other != fp
    assert X.fingerprint({"model": "sihrs", "season": "2024-25"},
                         L.resolve("sihrs")["fingerprint"]) == SMOKE_FP


def test_a_changed_preset_changes_the_fingerprint(monkeypatch):
    base = {"model": "beta2@3", "season": "2024-25"}
    fp = X.fingerprint(base, SIHRS_FP)
    monkeypatch.setitem(X.SIZES, "smoke",
                        dataclasses.replace(X.SIZES["smoke"], particles=200))
    assert X.fingerprint(base, SIHRS_FP) != fp


# ---------------------------------------------------------------- presets


#: the HHS region of each state, for the pilot's one-per-region rule
HHS = {1: ("CT", "ME", "MA", "NH", "RI", "VT"),
       2: ("NJ", "NY", "PR"),
       3: ("DE", "DC", "MD", "PA", "VA", "WV"),
       4: ("AL", "FL", "GA", "KY", "MS", "NC", "SC", "TN"),
       5: ("IL", "IN", "MI", "MN", "OH", "WI"),
       6: ("AR", "LA", "NM", "OK", "TX"),
       7: ("IA", "KS", "MO", "NE"),
       8: ("CO", "MT", "ND", "SD", "UT", "WY"),
       9: ("AZ", "CA", "HI", "NV"),
       10: ("AK", "ID", "OR", "WA")}


def test_the_presets_are_pinned():
    assert X.SMOKE_LOCATIONS == ("California", "Vermont")
    assert X.PILOT_LOCATIONS == ("Alaska", "California", "Georgia",
                                 "Illinois", "Missouri", "New York",
                                 "Pennsylvania", "Texas", "Vermont",
                                 "Wyoming")
    assert str(X.WEEK_EPOCH) == "2000-01-01" and X.WEEK_EPOCH.weekday() == 5
    assert {k: dataclasses.astuple(v) for k, v in X.SIZES.items()} == {
        "smoke": (X.SMOKE_LOCATIONS, "even_middle_2", 1, 10_000),
        "pilot": (X.PILOT_LOCATIONS, "even", 1, 10_000),
        "full": ("all", "all", 3, 10_000)}
    assert (X.SIZES["full"].replicates, X.SIZES["full"].particles) == (
        RunSpec.replicates, RunSpec.particles)
    assert X.DEFAULT_SIZE == "smoke" and X.ORACLE_ON_BY_DEFAULT == ("sihrs",)


def test_every_preset_location_is_in_the_table_and_the_pilot_spans_hhs():
    t = pd.read_csv(REPO / "flubnf/data/locations.csv", dtype=str)
    abbr = dict(zip(t.location_name, t.abbreviation))
    assert set(X.SMOKE_LOCATIONS) <= set(X.PILOT_LOCATIONS) <= set(abbr)
    region = {a: r for r, states in HHS.items() for a in states}
    assert sorted(region[abbr[n]] for n in X.PILOT_LOCATIONS) == list(range(1, 11))
    every = X._all_locations()
    assert len(every) == 53 and every[-1] == "US"
    assert X.size_locations("full", every) == every
    assert X.size_locations("pilot", every) == list(X.PILOT_LOCATIONS)


# ------------------------------------------------------------- week rules


def test_the_week_rules_on_2024_25():
    assert _weeks("full") == VINTAGES
    assert _weeks("pilot") == PILOT_WEEKS
    assert _weeks("smoke") == SMOKE_WEEKS
    assert set(_weeks("smoke")) <= set(_weeks("pilot")) <= set(_weeks("full"))
    # a vintage added on an odd week moves no pick
    more = sorted(VINTAGES + ["2025-01-18"])
    assert _weeks("pilot", more) == PILOT_WEEKS
    assert _weeks("smoke", more) == SMOKE_WEEKS
    assert _weeks("full", more) == more
    # the middle on an even week, its two neighbours tied: the earlier
    assert X.size_weeks("smoke", ["2024-12-14", "2024-12-28", "2025-01-11"],
                        ("2024-12-21", "2025-01-04"), lambda w: True) == [
        "2024-12-14", "2024-12-28"]


def test_a_round_is_the_baseline_file_of_the_week_after(tmp_path,
                                                        monkeypatch):
    monkeypatch.setattr(hub_settings, "HUB", tmp_path)
    d = tmp_path / "model-output" / "FluSight-baseline"
    d.mkdir(parents=True)
    (d / "2025-01-18-FluSight-baseline.csv").write_text("", encoding="utf-8")
    assert X._has_round("2025-01-11") and not X._has_round("2025-01-18")


def test_smoke_in_a_season_under_way_is_its_latest_two():
    v = ["2026-09-26", "2026-10-03", "2026-10-10", "2026-10-17"]
    assert X.size_weeks("smoke", v, ("2026-08-01", "2027-06-15"),
                        lambda w: w != "2026-09-26") == ["2026-10-03",
                                                         "2026-10-17"]


# ---------------------------------------------------- the shipped replay


SHIPPED = {"engine": "pf", "oracle": "applied", "particles": 10_000,
           "replicates": 3, "scope": "all", "national": True,
           "season": "2024-25"}


def _replay(root: Path, *, weeks=("2024-12-28",), filter_=True,
            started=1_790_000_000.0, **settings) -> Path:
    """A stored replay: its run record and, per week, a samples file, the
    quantile sidecar (stored horizons) and, with filter_, oracle.json."""
    retro.write_meta(root, {"started_utc": started,
                            "settings": {**SHIPPED, **settings}})
    for w in weeks:
        wd = root / "weeks" / w
        wd.mkdir(parents=True)
        (wd / RS.SAMPLES_JSON).write_text("{}", encoding="utf-8")
        RS.write_week_quantiles(wd, {"pf": {"Vermont": {"0": {0.5: 3.0}}}})
        if filter_:
            (wd / RS.ORACLE_NAME).write_text(json.dumps(
                {"applied": True, "quantiles": {"levels": [0.5], "null": {
                    "Vermont": {"0": {"unrounded": [2.0]}}}}}),
                encoding="utf-8")
    return root


def test_the_reference_is_the_live_shipped_root_then_the_newest_archive(tmp_path):
    rr = tmp_path / "retro"
    _replay(rr / "2024-25", engine="analogue")          # the Groundhog alone
    old = _replay(rr / "2024-25__archived_20260101T000000Z")
    new = _replay(rr / "2024-25__archived_20260201T000000Z", filter_=False,
                  started=1_790_100_000.0)
    r = X.reference(rr, "2024-25", True, SMOKE_WEEKS)
    assert (r["root"], r["member"]) == (new, "pf")
    assert r["started_utc"] == "2026-09-22T18:00:00Z"
    assert (r["replicates"], r["particles"], r["engine_build"]) == (3, 10_000, {})
    # the step off needs oracle.json: the newer root has none
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS)
    assert (r["root"], r["member"]) == (old, "pf_filter")
    # a root that carries knobs is not the shipped replay
    retro.write_meta(new, {"settings": {**SHIPPED, "knobs": {"pf.jitter": 0.2}}})
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["root"] == old
    # nor is one on other settings
    for k, v in (("oracle", "none"), ("particles", 200), ("replicates", 1),
                 ("scope", "panel"), ("national", False)):
        retro.write_meta(new, {"settings": {**SHIPPED, k: v}})
        assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["root"] == old, k
    # no planned week stored: no reference
    assert X.reference(rr, "2024-25", True, ["2025-03-08"]) is None


def test_no_root_holding_the_filter_gives_none(tmp_path):
    rr = tmp_path / "retro"
    _replay(rr / "2024-25", filter_=False)
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["member"] == "pf"
    assert X.reference(rr, "2024-25", False, SMOKE_WEEKS) is None
    assert X.reference(tmp_path / "none", "2024-25", True, SMOKE_WEEKS) is None


NO_STEP = retro.ORACLE_STEP_WORDS["none"]


def test_with_the_step_off_a_replay_without_the_step_comes_first(tmp_path):
    rr = tmp_path / "retro"
    live = _replay(rr / "2024-25")
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS)
    assert (r["root"], r["member"]) == (live, "pf_filter")
    old = _replay(rr / "2024-25__archived_20260101T000000Z", oracle=NO_STEP,
                  output_floor="applied", filter_=False,
                  started=1_790_100_000.0)
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS)
    assert (r["root"], r["member"], r["output_floor"]) == (old, "pf",
                                                           "applied")
    # never the reference of an experiment with the step on
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["root"] == live
    # the replay a summary compared with is kept
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS,
                    started_utc=X._utc(1_790_000_000.0))
    assert (r["root"], r["member"], r["output_floor"]) == (live, "pf_filter",
                                                           None)
    # knobs, or other settings, and it is no shipped replay
    for k, v in (("knobs", {"pf.narrow": 0.8}), ("particles", 200),
                 ("scope", "panel")):
        retro.write_meta(old, {"settings": {
            **SHIPPED, "oracle": NO_STEP, k: v}})
        r = X.reference(rr, "2024-25", False, SMOKE_WEEKS)
        assert (r["root"], r["member"]) == (live, "pf_filter"), k


def test_a_replay_without_the_step_that_holds_fewer_weeks_comes_second(
        tmp_path):
    rr = tmp_path / "retro"
    live = _replay(rr / "2024-25", weeks=SMOKE_WEEKS)
    off = _replay(rr / "2024-25__archived_20260101T000000Z", oracle=NO_STEP,
                  weeks=SMOKE_WEEKS[:1], started=1_790_100_000.0)
    assert X.reference(rr, "2024-25", False, SMOKE_WEEKS)["root"] == live
    assert X.reference(rr, "2024-25", False, SMOKE_WEEKS[:1])["root"] == off


def test_the_replay_without_the_step_that_holds_the_most_weeks_is_taken(
        tmp_path):
    """A newer one cut short does not hide a whole older one."""
    rr = tmp_path / "retro"
    _replay(rr / "2024-25", oracle=NO_STEP, weeks=SMOKE_WEEKS[:1])
    whole = _replay(rr / "2024-25__archived_20260201T000000Z", oracle=NO_STEP,
                    weeks=SMOKE_WEEKS, started=1_790_100_000.0)
    _replay(rr / "2024-25__archived_20260101T000000Z", weeks=SMOKE_WEEKS,
            started=1_790_200_000.0)
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS)
    assert (r["root"], r["member"]) == (whole, "pf")
    # both hold it: the live one, as before
    r = X.reference(rr, "2024-25", False, SMOKE_WEEKS[:1])
    assert r["root"] == rr / "2024-25"


def test_with_the_step_on_a_replay_without_it_is_never_the_reference(
        tmp_path):
    rr = tmp_path / "retro"
    _replay(rr / "2024-25", oracle=NO_STEP, weeks=SMOKE_WEEKS)
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS) is None
    # by the record's first word: the rest of it has changed before
    for said in ("none", "none (the plain filter)"):
        retro.write_meta(rr / "2024-25", {"settings": {
            **SHIPPED, "oracle": said}})
        assert X.reference(rr, "2024-25", False, SMOKE_WEEKS)["member"] == "pf"
        assert X.reference(rr, "2024-25", True, SMOKE_WEEKS) is None
    for said in (None, "", "nonesuch", ["none"], True):
        retro.write_meta(rr / "2024-25", {"settings": {
            **SHIPPED, "oracle": said}})
        assert X.reference(rr, "2024-25", False, SMOKE_WEEKS) is None, said


def test_the_shipped_side_in_words():
    assert X.shipped_words(True, "pf") == "the Oracle SIHRS"
    assert X.shipped_words(False, "pf") == (
        "the Liu-West filter alone, replayed without the Oracle step")
    assert X.shipped_words(False, "pf_filter") == (
        "the Liu-West filter alone, from a replay with the Oracle step")


def test_the_floors_are_said_only_where_they_differ():
    resumed = "applied to the weeks stored from a resume on"

    def note(member, ran="applied", shipped="applied"):
        return X.floor_note({"ran": {"output_floor": ran}, "shipped": {
            "member": member, "output_floor": shipped}})
    assert note("pf") == ""
    assert "the shipped filter's stored quantiles" in note("pf_filter")
    assert "not on the shipped replay's" in note("pf", shipped=None)
    assert "only some of the shipped replay's weeks" in note("pf",
                                                             shipped=resumed)
    # a hand-edited record: empty is not applied, no words are no claim
    assert "not on the shipped replay's" in note("pf", shipped="")
    for odd in (3, ["applied"], {"a": 1}):
        assert note("pf", shipped=odd) == ""
    # a summary that does not say, or that compared with nothing
    assert note("pf", ran=None, shipped=None) == ""
    assert X.floor_note({"ran": {}, "shipped": {"member": "pf"}}) == ""
    assert X.floor_note({"ran": {"output_floor": "applied"},
                         "shipped": None}) == ""


# ------------------------------------------------------------------ plan


@pytest.fixture
def season(sandbox_root, monkeypatch, tmp_path):
    """2024-25's calendar, its rounds, and BNG2.pl faked for register."""
    monkeypatch.setattr(retro, "available_seasons", lambda: ["2024-25"])
    monkeypatch.setattr(retro, "season_vintages",
                        lambda s: list(VINTAGES) if s == "2024-25" else [])
    monkeypatch.setattr(X, "_has_round", _has_round)
    bng = tmp_path / "BNG2.pl"
    bng.write_text("# stub\n")
    monkeypatch.setattr(sb, "BNG", str(bng))

    def fake_bng(cmd, **kw):
        cwd = Path(kw.get("cwd", "."))
        if (cwd / "cm.bngl").is_file():
            (cwd / "cm.net").write_text("# net\n")
        return types.SimpleNamespace(stdout="BioNetGen version 2.9.3\n",
                                     stderr="", returncode=0)
    monkeypatch.setattr(cm.subprocess, "run", fake_bng)
    return tmp_path / "retro"


def _register(name: str, edit=lambda t: t) -> str:
    files = L.shipped_files("sihrs")
    d = sb.MODELS / name
    d.mkdir(parents=True)
    (d / "model.bngl").write_text(edit(files["model.bngl"]), encoding="utf-8")
    (d / "priors.conf").write_text(files["priors.conf"], encoding="utf-8")
    (d / "data.exp").write_text(L.SAMPLE_EXP, encoding="utf-8")
    return L.register(name)["ref"]


def test_the_plan(season):
    _replay(season / "2024-25", weeks=SMOKE_WEEKS)
    p = X.plan({"model": "sihrs", "season": "2024-25"}, retro_root=season)
    assert p["id"] == "sihrs_2024-25_smoke_oracle"
    assert (p["experiment"], p["model_fingerprint"]) == (SMOKE_FP, SIHRS_FP)
    assert (p["model"], p["model_folder"], p["oracle"]) == ("sihrs", None, True)
    assert p["locations"] == ["California", "Vermont"]
    assert p["weeks"] == SMOKE_WEEKS
    assert (p["replicates"], p["particles"]) == (1, 10_000)
    assert p["reference"]["member"] == "pf" and p["findings"] == []
    ref = _register("beta")
    p = X.plan({"model": ref, "season": "2024-25", "size": "pilot"},
               retro_root=season)
    assert p["id"] == "beta-v1_2024-25_pilot" and p["oracle"] is False
    assert p["model_folder"] == L.root() / "beta" / "1"
    assert p["weeks"] == PILOT_WEEKS and len(p["locations"]) == 10
    # the step off: the shipped Liu-West filter is the reference
    assert p["reference"]["member"] == "pf_filter" and p["findings"] == []
    p = X.plan({"model": ref, "season": "2024-25", "size": "full"},
               retro_root=season / "none")
    assert [f["code"] for f in p["findings"]] == ["NO_REFERENCE"]
    assert len(p["locations"]) == 53 and p["replicates"] == 3


def test_the_plan_says_the_oracle_step_assumes_gamma(season):
    ref = _register("fixed", lambda t: t.replace("{{GAMMA}}", "2.1875"))
    p = X.plan({"model": ref, "season": "2024-25", "oracle": True},
               retro_root=season)
    assert [f["code"] for f in p["findings"]] == ["GAMMA_ASSUMED",
                                                  "NO_REFERENCE"]
    # the step off assumes nothing
    p = X.plan({"model": ref, "season": "2024-25"}, retro_root=season)
    assert [f["code"] for f in p["findings"]] == ["NO_REFERENCE"]


def test_the_plan_refuses(season):
    _refused("SEASON_NO_WEEKS", X.plan, {"model": "sihrs", "season": "1999-00"},
             retro_root=season)
    _refused("MODEL_NOT_FOUND", X.plan, {"model": "beta@9",
                                         "season": "2024-25"},
             retro_root=season)
    _refused("FIELD_UNKNOWN", X.plan, {"model": "sihrs", "season": "2024-25",
                                       "weeks": 3}, retro_root=season)
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    retro.write_meta(folder, {"settings": {"experiment": "0" * 64}})
    _refused("EXPERIMENT_CHANGED", X.plan, {"model": "sihrs",
                                            "season": "2024-25"},
             retro_root=season)
    retro.write_meta(folder, {"settings": {"experiment": SMOKE_FP}})
    assert X.plan({"model": "sihrs", "season": "2024-25"},
                  retro_root=season)["experiment"] == SMOKE_FP


# ---------------------------------------------------------------- replay


def _weeks_run(monkeypatch, after=lambda root, asof: None) -> list:
    """retro.run_week faked: each call's (asof, locations, replicates,
    particles, extra) recorded and its samples file written, then
    after(root, asof)."""
    calls = []

    def fake_week(root, season, asof, locations, replicates, particles,
                  width, drop_same_day=False, extra=None, engine="pf"):
        calls.append({"asof": asof, "locations": list(locations),
                      "replicates": replicates, "particles": particles,
                      "extra": extra})
        wd = Path(root) / "weeks" / asof
        wd.mkdir(parents=True, exist_ok=True)
        (wd / RS.SAMPLES_JSON).write_text("{}", encoding="utf-8")
        after(Path(root), asof)
        return {"asof": asof}
    monkeypatch.setattr(retro, "run_week", fake_week)
    return calls


def test_replay_writes_the_settings_then_runs_the_plan(season, monkeypatch):
    from app.core.engines import analogue as an
    calls = _weeks_run(monkeypatch)
    s = {"model": "sihrs", "season": "2024-25"}
    got = X.replay(s, retro_root=season)
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    assert ((folder / X.SETTINGS).read_text(encoding="utf-8")
            == X.settings_text(s))
    assert [c["asof"] for c in calls] == SMOKE_WEEKS
    base = an.aux_preset(an.SHIPPED_AUX)
    for i, c in enumerate(calls):
        assert (c["locations"], c["replicates"], c["particles"]) == (
            ["California", "Vermont"], 1, 10_000)
        assert c["extra"] == {**base(c["asof"], i, SMOKE_WEEKS),
                              "model": "sihrs"}
    st = retro.read_meta(folder)["settings"]
    assert (st["model"], st["model_fingerprint"], st["experiment"]) == (
        "sihrs", SIHRS_FP, SMOKE_FP)
    assert (st["weeks"], st["oracle"]) == (SMOKE_WEEKS, "applied")
    assert st["week_extra"].startswith("aux_preset:flusurv")
    assert st["groundhog_local_pools"] == an.effective_local_pools(
        {"local_pools": an.shipped_local_pools()})
    assert got == X.plan(s, retro_root=season)


def test_the_oracle_switch_reaches_every_week(season, monkeypatch, tmp_path):
    calls = _weeks_run(monkeypatch)
    ref = _register("beta")
    X.replay({"model": ref, "season": "2024-25"}, retro_root=season)
    off = retro.read_meta(X.root() / "beta-v1_2024-25_smoke")["settings"]
    assert [c["extra"]["oracle"] for c in calls] == ["none", "none"]
    assert [c["extra"]["model"] for c in calls] == [ref, ref]
    assert off["week_extra"].endswith("+oracle:none")
    # the words a replay records on its own with the step off
    retro.run_season(tmp_path / "plain", "2024-25", ["Vermont"],
                     week_extra=lambda asof, i, v: {"oracle": "none"})
    plain = retro.read_meta(tmp_path / "plain")["settings"]["oracle"]
    assert off["oracle"] == plain
    calls.clear()
    on = {"model": ref, "season": "2024-25", "oracle": True}
    X.replay(on, retro_root=season)
    assert [("oracle" in c["extra"]) for c in calls] == [False, False]
    folder = X.root() / "beta-v1_2024-25_smoke_oracle"
    assert retro.read_meta(folder)["settings"]["oracle"] == "applied"
    # a finished experiment run again keeps what it recorded
    calls.clear()
    X.replay(on, retro_root=season)
    assert calls == []
    assert retro.read_meta(folder)["settings"]["oracle"] == "applied"


def test_a_refused_experiment_writes_nothing(season, monkeypatch):
    from flubnf import bank
    calls = _weeks_run(monkeypatch)
    _refused("MODEL_NOT_FOUND", X.replay, {"model": "beta@9",
                                           "season": "2024-25"},
             retro_root=season)
    assert not X.root().exists()
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    retro.write_meta(folder, {"settings": {"experiment": "0" * 64}})
    _refused("EXPERIMENT_CHANGED", X.replay, {"model": "sihrs",
                                              "season": "2024-25"},
             retro_root=season)
    assert sorted(p.name for p in folder.iterdir()) == [retro.META_NAME]

    def no_bank(stream):
        raise FileNotFoundError(f"no {stream} bank")
    monkeypatch.setattr(bank, "read", no_bank)
    with pytest.raises(FileNotFoundError, match="no flusurv bank"):
        X.replay({"model": "sihrs", "season": "2024-25", "oracle": False},
                 retro_root=season)
    assert not (X.root() / "sihrs_2024-25_smoke").exists()
    assert calls == []


def test_stop_pause_and_resume(season, monkeypatch):
    held = [w for w in VINTAGES if w != "2025-03-08"]
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(held))
    folder = X.root() / "sihrs_2024-25_pilot_oracle"
    slept = []

    def sleep(seconds):                 # the person presses Resume
        slept.append(seconds)
        retro.clear_pause(folder)
    monkeypatch.setattr(retro, "_sleep", sleep)
    first, second = PILOT_WEEKS[:2]

    def after(root, asof):
        if asof == first:
            retro.request_pause(root)
        if asof == second:
            retro.request_stop(root)
    calls = _weeks_run(monkeypatch, after)
    s = {"model": "sihrs", "season": "2024-25", "size": "pilot"}
    with pytest.raises(retro.SeasonStopped):
        X.replay(s, retro_root=season)
    planned = [w for w in PILOT_WEEKS if w != "2025-03-08"]
    assert [c["asof"] for c in calls] == [first, second] and slept
    m = retro.read_meta(folder)
    assert m["status"] == "stopped" and m["settings"]["weeks"] == planned
    # a week added since: the plan picks it, the replay keeps its own
    held.append("2025-03-08")
    assert X.plan(s, retro_root=season)["weeks"] == PILOT_WEEKS
    calls.clear()
    got = X.replay(s, retro_root=season)
    assert [c["asof"] for c in calls] == planned[2:]
    assert got["weeks"] == planned
    assert retro.read_meta(folder)["status"] == "done"


def test_a_week_whose_model_changed_is_not_fitted(season, monkeypatch):
    from app.tests.test_library import _by_hand
    import shutil
    ref = _register("beta")
    other = {f: L.replay_text(f, t)
             for f, t in L.shipped_files("sihrs").items()}
    other["model.bngl"] = other["model.bngl"].replace("# FluBNF SIHRS",
                                                      "# My SIHRS")

    def rewrite(root, asof):
        if asof == SMOKE_WEEKS[0]:
            shutil.rmtree(L.root() / "beta" / "1")
            _by_hand("beta", other)
    calls = _weeks_run(monkeypatch, rewrite)
    X.replay({"model": ref, "season": "2024-25"}, retro_root=season)
    folder = X.root() / "beta-v1_2024-25_smoke"
    new = L.resolve(ref)["fingerprint"]
    assert new != SIHRS_FP
    assert [c["asof"] for c in calls] == SMOKE_WEEKS[:1]
    log = (folder / "failures.log").read_text(encoding="utf-8")
    assert log == (f"{SMOKE_WEEKS[1]}: {ref} is {new[:8]} now, and this "
                   f"experiment started with {SIHRS_FP[:8]}: "
                   f"{SMOKE_WEEKS[1]} is not fitted\n")
    assert retro.read_meta(folder)["status"] == "done"
    # a shipped template changed by an update reads the same
    real = L.resolve

    def updated(root, asof):
        if asof == SMOKE_WEEKS[0]:
            monkeypatch.setattr(L, "resolve", lambda r: {
                **real(r), "fingerprint": "0" * 64})
    calls = _weeks_run(monkeypatch, updated)
    X.replay({"model": "sihrs", "season": "2024-25"}, retro_root=season)
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    assert [c["asof"] for c in calls] == SMOKE_WEEKS[:1]
    assert "sihrs is 00000000 now" in (folder / "failures.log").read_text(
        encoding="utf-8")


def test_a_library_experiment_prepares_its_model(season, monkeypatch,
                                                 tmp_path):
    """The whole week path with the real prepare, on test_prepare_golden's
    hub: the runners, the collected draws, the Groundhog and the pruning
    faked."""
    from app.core import horizons as hz
    from app.core import reclaim
    from app.core.engines import pf as PF
    from app.core.runs import derive_seed
    from app.tests.test_pf_named_model import _filled
    from app.tests.test_prepare_golden import VINTAGES as HUB_WEEKS, _env
    from flubnf.quantiles import FLUSIGHT_QUANTILES as QL
    from flubnf.settings import BNG
    ref = _register("beta")            # before the hub's BNG2.pl fake
    _env(monkeypatch, tmp_path / "hub")
    locs = ("Vermont", "New York")
    monkeypatch.setitem(X.SIZES, "smoke", dataclasses.replace(
        X.SIZES["smoke"], locations=locs))
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(HUB_WEEKS))

    class Runner:
        """Every cell of its shard fitted at once."""
        def __init__(self, wd, shard):
            self.wd, self.shard = Path(wd), list(shard)

        def poll(self):
            for c in self.shard:
                retro.mark_cell_done(self.wd, c["key"], "ok")
            return 0

        def kill(self):
            pass
    monkeypatch.setattr(retro, "_launch_runners",
                        lambda wd, shards, halt: [Runner(wd, s)
                                                  for s in shards])
    draws = {hz.ORIGIN: [3.0] * 50, **{h: [4.0] * 50 for h in hz.HORIZONS}}
    monkeypatch.setattr(retro.pf_engine, "collect",
                        lambda wd: {n: dict(draws) for n in locs})
    monkeypatch.setattr(retro.an_engine, "run", lambda spec: {
        n: {h: {float(q): 2.0 for q in QL} for h in hz.HORIZONS}
        for n in spec.locations})
    monkeypatch.setattr(reclaim, "prune_week", lambda wd: 0)
    got = X.replay({"model": ref, "season": "2024-25"}, retro_root=season)
    assert got["weeks"] == ["2024-12-14", "2024-12-28"]
    folder = X.root() / got["id"]
    stored = L.resolve(ref)["files"]
    for asof in got["weeks"]:
        wd = folder / "weeks" / asof
        cells = json.loads((wd / "cells.json").read_text(encoding="utf-8"))
        assert [c["key"] for c in cells] == ["Vermont_r0", "New_York_r0"]
        for c in cells:
            d, at = wd / c["key"], PF.conf_safe_path(c["dir"])
            assert (d / "m.bngl").read_text(encoding="utf-8") == _filled(
                stored["model.bngl"], c)
            conf = (d / "pf.conf").read_text().splitlines()
            sfx = c["key"][:-3] + "_flu"
            assert conf[:15] == [
                f"bng_command = {PF.conf_safe_path(PF.bng_file(BNG))}",
                f"model = {at}/m.bngl : {at}/{sfx}.exp",
                f"output_dir = {at}/out",
                "fit_type = pf", "objfunc = neg_bin_dynamic",
                "pf_particles = 10000", "pf_jitter = 0.15",
                "pf_bounds = reflect", "pf_start_time = -1",
                "pf_cumulative_observable = Hobs",
                "pf_forecast_intervals = 4", "population_size = 1",
                "max_iterations = 1",
                f"pf_seed = {derive_seed(c['location'], asof, 0)}",
                "initialization = rand"]
            assert "\n".join(conf[15:]) + "\n" == PF.VARS_1S
        prov = json.loads((wd / RS.ORACLE_NAME).read_text(encoding="utf-8"))
        assert prov["applied"] is False
        week = retro.read_week_samples(folder, asof)
        assert {"pf", "analogue"} <= set(week)
        assert set(week["pf"]) == set(week["analogue"]) == set(locs)


# ------------------------------------------------- run and the summary


def _sidecar(root: Path, asof: str) -> None:
    """The fake week's quantile sidecar, after its samples as
    write_week_samples writes it: a pf for every pilot state."""
    from app.tests.test_experiment_summary import _q
    RS.write_week_quantiles(Path(root) / "weeks" / asof,
                            {"pf": _q(10.0, list(X.PILOT_LOCATIONS))})


@pytest.fixture
def truth(season, tmp_path, monkeypatch):
    """The season's truth on a synthetic hub, the baseline faked
    (test_experiment_summary._hub): a run's summary can be scored."""
    from app.tests.test_experiment_summary import _hub
    return _hub(tmp_path, monkeypatch, weeks=VINTAGES)


def _summary(eid: str) -> dict:
    return X.read_summary(X.root() / eid / X.SUMMARY)


def test_run_writes_the_summary_at_every_segment_end(season, truth,
                                                     monkeypatch):
    from app.core import engine_build as EB
    _weeks_run(monkeypatch, _sidecar)
    got = X.run({"model": "sihrs", "season": "2024-25"}, retro_root=season,
                flubnf_build="53f1acf")
    assert got["id"] == "sihrs_2024-25_smoke_oracle"
    done = _summary(got["id"])
    assert done["complete"] is True and done["ran"]["weeks"] == SMOKE_WEEKS
    assert done["ran"]["flubnf_build"] == "53f1acf"
    assert done["cells"]["compared"] == 2 * 2 * 4 and done["shipped"] is None

    # a stop after the first week: scored, and the stop still raised
    def stop(root, asof):
        _sidecar(root, asof)
        retro.request_stop(root)
    _weeks_run(monkeypatch, stop)
    with pytest.raises(retro.SeasonStopped):
        X.run({"model": "sihrs", "season": "2024-25", "oracle": False},
              retro_root=season)
    stopped = _summary("sihrs_2024-25_smoke")
    assert stopped["complete"] is False
    assert sorted(stopped["by_week"]) == SMOKE_WEEKS[:1]

    # the engine changed during the replay: scored, and still raised
    builds = [{"branch": "main", "commit": "aaaaaaaa", "dirty": False,
               "source": "git", "path": ""}]
    monkeypatch.setattr(EB, "engine_build", lambda path=None: dict(builds[-1]))

    def moved(root, asof):
        _sidecar(root, asof)
        builds.append({**builds[0], "commit": "bbbbbbbb"})
    _weeks_run(monkeypatch, moved)
    with pytest.raises(retro.EngineBuildChanged):
        X.run({"model": "sihrs", "season": "2024-25", "size": "pilot"},
              retro_root=season)
    changed = _summary("sihrs_2024-25_pilot_oracle")
    assert changed["complete"] is False
    assert changed["ran"]["engine_build"] == EB.record(builds[0])
    # a plan refused: nothing written
    _refused("MODEL_NOT_FOUND", X.run, {"model": "beta@9",
                                        "season": "2024-25"},
             retro_root=season)
    assert not (X.root() / "beta-v9_2024-25_smoke").exists()


def test_run_never_hides_the_replays_outcome(season, monkeypatch, capsys):
    def no_baseline(folder, **kw):
        raise RuntimeError("no FluSight-baseline here")
    monkeypatch.setattr(X, "score", no_baseline)
    calls = _weeks_run(monkeypatch)
    got = X.run({"model": "sihrs", "season": "2024-25"}, retro_root=season)
    assert got["weeks"] == SMOKE_WEEKS and len(calls) == 2
    assert ("experiments: sihrs_2024-25_smoke_oracle not scored: no "
            "FluSight-baseline here") in capsys.readouterr().err
    _weeks_run(monkeypatch, lambda root, asof: retro.request_stop(root))
    with pytest.raises(retro.SeasonStopped):
        X.run({"model": "sihrs", "season": "2024-25", "oracle": False},
              retro_root=season)
    assert "sihrs_2024-25_smoke not scored" in capsys.readouterr().err

    # an interrupt is not scored: the next view's stale() names it
    def interrupt(root, asof):
        raise KeyboardInterrupt
    _weeks_run(monkeypatch, interrupt)
    with pytest.raises(KeyboardInterrupt):
        X.run({"model": "sihrs", "season": "2024-25", "size": "pilot"},
              retro_root=season)
    assert "not scored" not in capsys.readouterr().err


def test_a_call_refused_before_its_record_scores_nothing(season, truth,
                                                         monkeypatch):
    s = {"model": "sihrs", "season": "2024-25"}
    p = X.plan(s, retro_root=season)
    folder = X.root() / p["id"]
    # another experiment's finished record, met only by run_season (the
    # plan was made before it was written)
    retro.write_meta(folder, {"status": "done", "finished_utc": 1.0e9,
                              "settings": {"experiment": "0" * 64}})
    wd = folder / "weeks" / SMOKE_WEEKS[0]
    wd.mkdir(parents=True)
    (wd / RS.SAMPLES_JSON).write_text("{}", encoding="utf-8", newline="\n")
    _sidecar(folder, SMOKE_WEEKS[0])
    monkeypatch.setattr(X, "plan", lambda settings, retro_root: p)
    calls = _weeks_run(monkeypatch)
    before = X.finished_mark(folder)
    with pytest.raises(retro.ResumeMismatch):
        X.run(s, retro_root=season)
    assert calls == [] and not (folder / X.SUMMARY).exists()
    assert X.finished_mark(folder) == before == 1.0e9
    assert X.segment_ended(folder, before) is False
    assert X.segment_ended(X.root() / "none", None) is False


def test_a_cancelled_start_fits_nothing(season, truth, monkeypatch):
    calls = _weeks_run(monkeypatch)
    with pytest.raises(retro.SeasonStopped):
        X.run({"model": "sihrs", "season": "2024-25"}, retro_root=season,
              cancelled=lambda: True)
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    assert calls == []
    assert X.status(folder)["status"] == "stopped"
    assert not (folder / X.SUMMARY).exists()
    # asked after the first week: the second is never fitted
    asked = []
    calls = _weeks_run(monkeypatch, lambda root, asof: asked.append(asof))
    with pytest.raises(retro.SeasonStopped):
        X.replay({"model": "sihrs", "season": "2024-25", "oracle": False},
                 retro_root=season, cancelled=lambda: bool(asked))
    assert [c["asof"] for c in calls] == SMOKE_WEEKS[:1]


def test_after_week_is_called_after_every_week(season, truth, monkeypatch):
    seen = []
    calls = _weeks_run(monkeypatch, _sidecar)
    X.run({"model": "sihrs", "season": "2024-25"}, retro_root=season,
          after_week=seen.append)
    assert [c["asof"] for c in calls] == seen == SMOKE_WEEKS
    # a resume skips the stored weeks, and each is still passed to it
    seen.clear()
    calls = _weeks_run(monkeypatch)
    X.replay({"model": "sihrs", "season": "2024-25"}, retro_root=season,
             after_week=seen.append)
    assert calls == [] and seen == SMOKE_WEEKS
    # a week that fails is passed to it too

    def fails(root, season, asof, *a, **k):
        raise RuntimeError("no fit")
    monkeypatch.setattr(retro, "run_week", fails)
    seen.clear()
    X.replay({"model": "sihrs", "season": "2024-25", "oracle": False},
             retro_root=season, after_week=seen.append)
    assert seen == SMOKE_WEEKS
    # none given: run_season is called as step 4 called it
    given = {}
    real = retro.run_season

    def run_season(*a, **k):
        given.update(k)
        return real(*a, **k)
    monkeypatch.setattr(retro, "run_season", run_season)
    _weeks_run(monkeypatch)
    X.run({"model": "sihrs", "season": "2024-25", "size": "pilot"},
          retro_root=season)
    assert given["progress"] is None


def test_a_model_changed_mid_season_is_a_failure_of_the_later_weeks(
        season, truth, monkeypatch):
    from app.tests.test_library import _by_hand
    import shutil
    ref = _register("beta")
    other = {f: L.replay_text(f, t)
             for f, t in L.shipped_files("sihrs").items()}
    other["model.bngl"] = other["model.bngl"].replace("# FluBNF SIHRS",
                                                      "# My SIHRS")

    def rewrite(root, asof):
        _sidecar(root, asof)
        if asof == SMOKE_WEEKS[0]:
            shutil.rmtree(L.root() / "beta" / "1")
            _by_hand("beta", other)
    _weeks_run(monkeypatch, rewrite)
    X.run({"model": ref, "season": "2024-25"}, retro_root=season)
    new = L.resolve(ref)["fingerprint"]
    got = _summary("beta-v1_2024-25_smoke")
    assert got["complete"] is False
    assert got["ran"]["failed_fits"] == 2
    assert got["failures"] == [{
        "week": SMOKE_WEEKS[1],
        "text": f"{ref} is {new[:8]} now, and this experiment started with "
                f"{SIHRS_FP[:8]}: {SMOKE_WEEKS[1]} is not fitted"}]
    assert sorted(got["by_week"]) == SMOKE_WEEKS[:1]


# ------------------------------------------------------------ preflight


def _tree(root: Path) -> dict:
    """Every path under a folder: (size, mtime_ns)."""
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(Path(root).rglob("*"))}


def test_preflight_refuses_before_anything_is_written(season, monkeypatch,
                                                      tmp_path):
    from app.core import engine_build as EB
    from flubnf import bank
    s = {"model": "sihrs", "season": "2024-25"}
    before = _tree(tmp_path)
    p = X.preflight(s, retro_root=season)
    assert (p["id"], p["experiment"]) == ("sihrs_2024-25_smoke_oracle",
                                          SMOKE_FP)
    assert (p["weeks"], p["resume"], p["weeks_done"], p["complete"]) == (
        SMOKE_WEEKS, False, 0, False)
    _refused("MODEL_NOT_FOUND", X.preflight,
             {"model": "beta@9", "season": "2024-25"}, retro_root=season)
    real = bank.read

    def no_bank(stream):
        raise FileNotFoundError(f"no {stream} bank")
    monkeypatch.setattr(bank, "read", no_bank)
    assert "no flusurv bank" in _refused("MACHINE", X.preflight, s,
                                         retro_root=season)
    monkeypatch.setattr(bank, "read", real)
    assert _tree(tmp_path) == before
    # weeks stored by one engine build, a resume on another
    build = {"branch": "main", "commit": "aaaaaaaa", "dirty": False,
             "source": "git", "path": ""}
    monkeypatch.setattr(EB, "engine_build", lambda path=None: dict(build))
    _weeks_run(monkeypatch, lambda root, asof: retro.request_stop(root))
    with pytest.raises(retro.SeasonStopped):
        X.replay(s, retro_root=season)
    p = X.preflight(s, retro_root=season)
    assert (p["resume"], p["weeks_done"], p["complete"]) == (True, 1, False)
    build["commit"] = "bbbbbbbb"
    before = _tree(tmp_path)
    said = _refused("MACHINE", X.preflight, s, retro_root=season)
    assert said.startswith("sihrs_2024-25_smoke_oracle has weeks that were "
                           "fitted by engine")
    assert "resuming would mix two engine builds" in said
    assert _tree(tmp_path) == before
    build["commit"] = "aaaaaaaa"
    _weeks_run(monkeypatch)
    X.replay(s, retro_root=season)
    p = X.preflight(s, retro_root=season)
    assert (p["resume"], p["weeks_done"], p["complete"]) == (True, 2, True)


def _stale_fork(tmp_path) -> Path:
    """An engine older than this console: pybnf/pf.py there, and a parser
    that accepts none of the keys the console writes."""
    root = tmp_path / "fork_stale"
    (root / "pybnf").mkdir(parents=True)
    (root / "pybnf" / "pf.py").write_text("# stub\n")
    (root / "pybnf" / "parse.py").write_text("numkeys_int = []\n")
    return root


def test_preflight_refuses_an_engine_older_than_the_console(season,
                                                            monkeypatch,
                                                            tmp_path):
    from app.core.engines import pf
    s = {"model": "sihrs", "season": "2024-25"}
    monkeypatch.setattr(pf, "PYBNF_PF", _stale_fork(tmp_path))
    before = _tree(tmp_path)
    said = _refused("MACHINE", X.preflight, s, retro_root=season)
    assert said == pf.engine_stale_message()
    assert "does not accept pf_particles" in said
    assert _tree(tmp_path) == before
    # no engine at all: left to the callers, which say so in their words
    monkeypatch.setattr(pf, "PYBNF_PF", tmp_path / "no-fork")
    p = X.preflight(s, retro_root=season)
    assert (p["resume"], p["weeks_done"], p["complete"]) == (False, 0, False)
    assert _tree(tmp_path) == before


def test_a_complete_experiment_reads_complete_on_another_engine(
        season, monkeypatch, tmp_path):
    from app.core import engine_build as EB
    from app.core.engines import pf
    s = {"model": "sihrs", "season": "2024-25"}
    build = {"branch": "main", "commit": "aaaaaaaa", "dirty": False,
             "source": "git", "path": ""}
    monkeypatch.setattr(EB, "engine_build", lambda path=None: dict(build))
    _weeks_run(monkeypatch, lambda root, asof: retro.request_stop(root))
    with pytest.raises(retro.SeasonStopped):
        X.replay(s, retro_root=season)
    # one week of two stored: a resume on another build is still refused
    build["commit"] = "bbbbbbbb"
    assert "resuming would mix two engine builds" in _refused(
        "MACHINE", X.preflight, s, retro_root=season)
    build["commit"] = "aaaaaaaa"
    _weeks_run(monkeypatch)
    X.replay(s, retro_root=season)
    # every week stored: nothing is left to fit, so neither another build
    # nor an engine older than the console refuses it
    build["commit"] = "bbbbbbbb"
    stale = _stale_fork(tmp_path)
    before = _tree(tmp_path)
    for fork in (pf.PYBNF_PF, stale):
        monkeypatch.setattr(pf, "PYBNF_PF", fork)
        p = X.preflight(s, retro_root=season)
        assert (p["resume"], p["weeks_done"], p["complete"]) == (True, 2,
                                                                 True)
    assert _tree(tmp_path) == before


def _on(monkeypatch, tmp_path, engine: str) -> None:
    """FLUBNF_ENGINE naming engine, the public one's venv a Python that is
    not there: nothing is probed, and preflight's engine check passes."""
    from app.core.engines import lwf
    monkeypatch.setenv("FLUBNF_ENGINE", engine)
    monkeypatch.setenv("FLUBNF_PY_ENGINE_PUBLIC",
                       str(tmp_path / "nopy" / "python"))
    monkeypatch.setattr(lwf, "_CHECK", {})
    monkeypatch.setattr(lwf, "_BUILD", {})


def test_preflight_refuses_a_week_begun_on_the_other_engine(
        season, monkeypatch, tmp_path):
    s = {"model": "sihrs", "season": "2024-25"}
    eid = "sihrs_2024-25_smoke_oracle"
    folder = X.root() / eid
    # stopped in its first week on the private engine, no week stored
    retro.write_meta(folder, {"status": "stopped", "settings": {
        "experiment": SMOKE_FP, "weeks": SMOKE_WEEKS}})
    wd = RS._week_dir(folder, SMOKE_WEEKS[0])
    retro._week_engine(wd, "private")       # as the runners record it
    # no fit finished there yet, or only failed ones (run_week tries them
    # again): either engine may take the week
    _on(monkeypatch, tmp_path, "public")
    assert X.preflight(s, retro_root=season)["weeks_done"] == 0
    retro.mark_cell_done(wd, "Vermont_r0", "FAIL: boom")
    assert X.preflight(s, retro_root=season)["weeks_done"] == 0
    retro.mark_cell_done(wd, "California_r0")
    before = _tree(tmp_path)
    assert _refused("MACHINE", X.preflight, s, retro_root=season) == (
        f"week 2024-12-28 of {eid} began on the private engine, and "
        "resuming it on the public one would pool fits from two engines in "
        "one week: switch this install to the private engine "
        f"({X._switch_step('private')}) to finish it, or delete the "
        "experiment to replay it on this one")
    assert _tree(tmp_path) == before
    # on the engine it began on, it resumes
    _on(monkeypatch, tmp_path, "private")
    p = X.preflight(s, retro_root=season)
    assert (p["resume"], p["weeks_done"], p["complete"]) == (False, 0, False)
    # and the other way round
    (wd / retro.WEEK_ENGINE_NAME).write_text(json.dumps({"engine": "public"}),
                                             encoding="utf-8")
    assert f"({X._switch_step('public')}) to finish it" in _refused(
        "MACHINE", X.preflight, s, retro_root=season)
    # each platform's launcher step: a set variable is overruled there
    assert X._switch_step("public") in ("./setup_engine.sh --public",
                                        "setup.ps1 -Engine public")
    from flubnf import settings
    monkeypatch.setattr(settings, "_windows", lambda: True)
    assert "(setup.ps1 -Engine public) to finish it" in _refused(
        "MACHINE", X.preflight, s, retro_root=season)


def test_the_two_strain_model_is_refused_up_front_on_the_public_engine(
        season, monkeypatch, tmp_path):
    from app.core.engines import lwf
    s = {"model": "sihrs-2strain", "season": "2024-25"}
    p = X.preflight(s, retro_root=season)
    assert (p["id"], p["complete"]) == ("sihrs-2strain_2024-25_smoke", False)
    _on(monkeypatch, tmp_path, "public")
    before = _tree(tmp_path)
    said = _refused("MACHINE", X.preflight, s, retro_root=season)
    assert said == (
        "sihrs-2strain runs on the private engine only: its cells set "
        f"pf_binom_neff_cap ({lwf._NO_COUNTERPART['pf_binom_neff_cap']}), "
        "which has no counterpart in the public engine, so every cell "
        "would be refused. Switch this install to the private engine "
        f"({X._switch_step('private')}) to run it.")
    assert _tree(tmp_path) == before                    # no cell prepared
    # the one-strain model starts there
    p = X.preflight({"model": "sihrs", "season": "2024-25"},
                    retro_root=season)
    assert p["complete"] is False


def test_start_says_when_the_shipped_replay_ran_on_the_other_engine(
        season, monkeypatch, tmp_path):
    s = {"model": "sihrs", "season": "2024-25"}
    _replay(season / "2024-25", weeks=SMOKE_WEEKS)   # no engine: private
    compared = ("Compared with the shipped replay of 2024-25 (the Oracle "
                "SIHRS) on the cells both score.")
    a = X.started(X.preflight(s, retro_root=season))
    assert (a["detail"], a["kind"]) == (compared, "ok")
    off = X.started(X.preflight({**s, "oracle": False}, retro_root=season))
    assert off["detail"] == compared.replace(
        "the Oracle SIHRS", X.shipped_words(False, "pf_filter"))
    _on(monkeypatch, tmp_path, "public")
    a = X.started(X.preflight(s, retro_root=season))
    assert (a["detail"], a["kind"]) == (
        compared + " Compared across engines: this experiment runs on the "
        "public engine, the shipped replay ran on the private one.", "ok")
    # a shipped replay made on the public engine
    retro.write_meta(season / "2024-25", {
        "started_utc": 1_790_000_000.0, "settings": {
            **SHIPPED, "engine_build": {"engine": "public",
                                        "commit": "8410f794"}}})
    assert X.started(X.preflight(s, retro_root=season))["detail"] == compared
    _on(monkeypatch, tmp_path, "private")
    assert X.started(X.preflight(s, retro_root=season))["detail"] == (
        compared + " Compared across engines: this experiment runs on the "
        "private engine, the shipped replay ran on the public one.")


def test_on_the_default_engine_start_says_the_replay_ran_on_the_other(
        season, monkeypatch, tmp_path):
    # nothing names an engine (no FLUBNF_ENGINE, no record): the public
    # engine, the default, and the shipped replays recorded none (private)
    from app.core.engines import lwf
    s = {"model": "sihrs", "season": "2024-25"}
    _replay(season / "2024-25", weeks=SMOKE_WEEKS)
    monkeypatch.delenv("FLUBNF_ENGINE")
    monkeypatch.setenv("FLUBNF_PY_ENGINE_PUBLIC",
                       str(tmp_path / "nopy" / "python"))
    monkeypatch.setattr(lwf, "_CHECK", {})
    monkeypatch.setattr(lwf, "_BUILD", {})
    a = X.started(X.preflight(s, retro_root=season))
    assert a["detail"].endswith(
        " Compared across engines: this experiment runs on the public "
        "engine, the shipped replay ran on the private one."), a


def test_a_resume_on_the_other_engines_build_names_the_step_back(
        season, monkeypatch, tmp_path):
    from app.core import engine_build as EB
    from flubnf import settings
    s = {"model": "sihrs", "season": "2024-25"}
    eid = "sihrs_2024-25_smoke_oracle"
    # weeks stored on the private engine's build (a record of it names no
    # engine), a resume on the public engine's
    build = {"branch": "feature/particle-filter", "commit": "2fdadee0",
             "dirty": False, "source": "git", "path": ""}
    monkeypatch.setattr(EB, "engine_build", lambda path=None: dict(build))
    _weeks_run(monkeypatch, lambda root, asof: retro.request_stop(root))
    with pytest.raises(retro.SeasonStopped):
        X.replay(s, retro_root=season)
    build.clear()
    build.update({"engine": "public", "commit": "8410f794", "dirty": False,
                  "source": "lock", "path": ""})
    monkeypatch.setattr(settings, "_windows", lambda: False)
    before = _tree(tmp_path)
    said = _refused("MACHINE", X.preflight, s, retro_root=season)
    assert said.startswith(f"{eid} has weeks that ")
    assert said.endswith(
        "Resuming would mix two engine builds in one season. To finish it "
        "on the private engine it began on: ./setup_engine.sh --private in "
        "the FluBNF folder; or delete the experiment to replay it on this "
        "one."), said
    assert _tree(tmp_path) == before
    monkeypatch.setattr(settings, "_windows", lambda: True)
    assert ("it began on: powershell -NoProfile -ExecutionPolicy Bypass "
            "-File setup.ps1 -Engine private in the FluBNF folder, then open "
            "FluBNF.bat again;") in _refused("MACHINE", X.preflight, s,
                                             retro_root=season)


def test_a_resume_names_the_replay_its_summary_was_compared_with(
        season, truth, monkeypatch):
    s = {"model": "sihrs", "season": "2024-25"}
    _replay(season / "2024-25", weeks=SMOKE_WEEKS)

    def stop(root, asof):
        _sidecar(root, asof)
        retro.request_stop(root)
    _weeks_run(monkeypatch, stop)
    with pytest.raises(retro.SeasonStopped):
        X.run(s, retro_root=season)
    first = _summary("sihrs_2024-25_smoke_oracle")["shipped"]
    assert first["started_utc"] == "2026-09-21T14:13:20Z"
    # that replay archived, and a new one started on the shipped settings
    archived = retro.archive_run(season, "2024-25")
    _replay(season / "2024-25", weeks=SMOKE_WEEKS, started=1_790_400_000.0)
    p = X.preflight(s, retro_root=season)
    assert p["resume"] is True
    assert (p["reference"]["root"], p["reference"]["started_utc"]) == (
        archived, first["started_utc"])
    _weeks_run(monkeypatch, _sidecar)
    X.run(s, retro_root=season)
    kept = _summary("sihrs_2024-25_smoke_oracle")["shipped"]
    assert (kept["root"], kept["started_utc"]) == (str(archived),
                                                   first["started_utc"])
    # once it is gone, the season's reference now (as score falls back)
    retro.delete_tree(archived)
    p = X.preflight(s, retro_root=season)
    assert (p["reference"]["root"], p["reference"]["started_utc"]) == (
        season / "2024-25", "2026-09-26T05:20:00Z")


def test_preflight_refuses_a_replay_under_way_in_another_process(
        season, tmp_path):
    s = {"model": "sihrs", "season": "2024-25"}
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    # a terminal's start or the runner's job: a fresh heartbeat, its
    # worker another live process
    meta = {"status": "running", "heartbeat_utc": time.time(),
            "pid": os.getppid(), "settings": {"experiment": SMOKE_FP}}
    retro.write_meta(folder, meta)
    before = _tree(tmp_path)
    assert _refused("MACHINE", X.preflight, s, retro_root=season) == (
        "sihrs_2024-25_smoke_oracle is replaying in another process; stop "
        "it first")
    assert _tree(tmp_path) == before
    # once it has stopped, or its worker is gone, a start resumes it
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    for record in ({**meta, "status": "interrupted"},
                   {**meta, "status": "stopped"},
                   {**meta, "pid": gone.pid}):
        retro.write_meta(folder, record)
        p = X.preflight(s, retro_root=season)
        assert (p["id"], p["complete"]) == (folder.name, False), record


@pytest.mark.parametrize("record", ["text", [1, 2], {}, "not JSON", None])
def test_plan_refuses_a_damaged_run_record(season, record):
    folder = X.root() / "sihrs_2024-25_smoke_oracle"
    if record is None:                     # weeks without a record
        wd = folder / "weeks" / SMOKE_WEEKS[0]
        wd.mkdir(parents=True)
        (wd / RS.SAMPLES_JSON).write_text("{}", encoding="utf-8", newline="\n")
    elif record == "not JSON":
        folder.mkdir(parents=True)
        retro.meta_path(folder).write_text("{", encoding="utf-8",
                                           newline="\n")
    else:
        retro.write_meta(folder, {"settings": record})
    said = _refused("EXPERIMENT_CHANGED", X.plan,
                    {"model": "sihrs", "season": "2024-25"},
                    retro_root=season)
    assert "a run record FluBNF cannot read as an experiment's" in said


# --------------------------------------------------------------- status


def test_status_counts_weeks_fits_and_eta(sandbox_root):
    folder = X.root() / "sihrs_2024-25_pilot_oracle"
    weeks = PILOT_WEEKS[:3]
    now = time.time()
    meta = {"status": "running", "pid": os.getpid(), "heartbeat_utc": now,
            "started_utc": now - 300.0, "segment_start_utc": now - 100.0,
            "elapsed_s": 200.0, "finished_utc": None,
            "settings": {"weeks": weeks, "locations": ["California",
                                                       "Vermont"],
                         "replicates": 2}}
    retro.write_meta(folder, meta)
    wd = folder / "weeks" / weeks[0]
    wd.mkdir(parents=True)
    (wd / RS.SAMPLES_JSON).write_text("{}", encoding="utf-8", newline="\n")
    wd = folder / "weeks" / weeks[1]
    for key, st in (("California_r0", "ok"), ("California_r1", "ok"),
                    ("Vermont_r0", "FAIL: x")):
        retro.mark_cell_done(wd, key, st)
    st = X.status(folder)
    assert {k: st[k] for k in ("status", "error", "stop_reason",
                               "weeks_total", "weeks_done", "complete",
                               "week", "fits_done", "fits_total", "eta_s",
                               "started_utc", "finished_utc")} == {
        "status": "running", "error": "", "stop_reason": "",
        "weeks_total": 3, "weeks_done": 1, "complete": False,
        "week": weeks[1], "fits_done": 3, "fits_total": 4, "eta_s": None,
        "started_utc": X._utc(now - 300.0), "finished_utc": None}
    assert 290 <= st["elapsed_s"] <= 400
    # once a week is timed: the mean week times the weeks left
    meta["week_seconds"] = {weeks[0]: 100.0}
    retro.write_meta(folder, meta)
    assert X.status(folder)["eta_s"] == 100.0 * (3 - 1 - 3 / 4)
    retro.mark_cell_done(wd, "Extra_r9", "ok")          # never above the total
    st = X.status(folder)
    assert (st["fits_done"], st["eta_s"]) == (4, 100.0)
    # STOP written while it runs
    retro.request_stop(folder)
    assert X.status(folder)["status"] == "stopping"
    retro.clear_flags(folder)
    # interrupted: a heartbeat gone quiet, or the worker's process ended
    retro.write_meta(folder, {**meta, "heartbeat_utc": now - 10_000.0})
    st = X.status(folder)
    assert (st["status"], st["week"], st["fits_done"], st["eta_s"]) == (
        "interrupted", None, 0, None)
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    retro.write_meta(folder, {**meta, "pid": gone.pid})
    assert X.status(folder)["status"] == "interrupted"
    # every week failed
    retro.write_meta(folder, {**meta, "status": "error: all 4 PF fits "
                              "failed (first: x); the week is not stored",
                              "finished_utc": now})
    st = X.status(folder)
    assert (st["status"], st["error"]) == (
        "error", "all 4 PF fits failed (first: x); the week is not stored")
    assert st["finished_utc"] == X._utc(now)
    # no record yet
    assert X.status(X.root() / "none") == {
        "status": "", "error": "", "stop_reason": "", "weeks_total": 0,
        "weeks_done": 0, "complete": False, "queued": False, "week": None,
        "fits_done": 0, "fits_total": 0, "elapsed_s": 0.0, "eta_s": None,
        "started_utc": None, "finished_utc": None}


def test_status_says_queued_while_the_flag_stands(sandbox_root):
    folder = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    assert X.status(folder)["queued"] is False
    (folder / X.QUEUED).write_bytes(b"")
    st = X.status(folder)
    assert (st["queued"], st["status"]) == (True, "done")
    # a record under way is the runner's: claimed, no longer waiting
    meta = retro.read_meta(folder)
    retro.write_meta(folder, {**meta, "status": "running",
                              "heartbeat_utc": time.time(),
                              "pid": os.getpid()})
    assert X.status(folder)["queued"] is False
    # queued before any record
    fresh = _folder({"model": "sihrs", "season": "2024-25", "size": "pilot"})
    (fresh / X.QUEUED).write_bytes(b"")
    st = X.status(fresh)
    assert (st["queued"], st["status"]) == (True, "")
    # a folder in the flag's place is no flag
    (fresh / X.QUEUED).unlink()
    (fresh / X.QUEUED).mkdir()
    assert X.status(fresh)["queued"] is False


# ------------------------------------------- find, the list and delete


def _folder(settings: dict, started: float | None = None) -> Path:
    """An experiment's folder as replay leaves it: experiment.json and,
    once started, a finished run record."""
    folder = X.root() / X.experiment_id(settings)
    folder.mkdir(parents=True)
    L.write_json(folder / X.SETTINGS, json.loads(X.settings_text(settings)))
    if started is not None:
        retro.write_meta(folder, {"status": "done", "started_utc": started,
                                  "finished_utc": started + 60.0,
                                  "settings": {}})
    return folder


def test_find_and_the_list_read_only_valid_folders(sandbox_root):
    assert X.list_experiments() == [] and not X.root().exists()
    assert X.find("sihrs_2024-25_smoke_oracle") is None
    assert not X.root().exists()
    a = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    b = _folder({"model": "sihrs", "season": "2024-25", "size": "pilot"},
                1_790_100_000.0)
    c = _folder({"model": "beta2@3", "season": "2024-25"})   # never started
    os.utime(c / X.SETTINGS, (1_790_050_000.0, 1_790_050_000.0))
    (X.root() / "no-settings").mkdir()
    wrong = X.root() / "sihrs_2024-25_full"                  # not its id
    wrong.mkdir()
    L.write_json(wrong / X.SETTINGS, {"model": "sihrs", "season": "2024-25"})
    bad = X.root() / "beta2-v3_2023-24_smoke"
    bad.mkdir()
    (bad / X.SETTINGS).write_text("{", encoding="utf-8", newline="\n")
    rows = X.list_experiments()
    assert [r["id"] for r in rows] == [b.name, c.name, a.name]
    assert rows[0]["settings"] == X.read(b / X.SETTINGS)
    assert rows[0]["status"]["status"] == "done"
    assert rows[1]["status"]["status"] == ""
    assert all(r["summary"] is None for r in rows)
    X.write_summary(a, {"complete": True})
    assert X.list_experiments()[2]["summary"] == {"complete": True,
                                                  "format_version": 1}
    (a / X.SUMMARY).write_text("{", encoding="utf-8", newline="\n")
    assert X.list_experiments()[2]["summary"] is None
    assert X.find(a.name) == a and X.find(c.name) == c
    for eid in ("no-settings", wrong.name, bad.name, "../x", "a/b", "",
                ".hidden", a.name.upper(), "x" * 202, None):
        assert X.find(eid) is None, eid


def test_find_looks_in_another_experiments_folder(sandbox_root, tmp_path):
    import shutil
    a = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    under = tmp_path / "Students" / "alice" / "sandbox" / "experiments"
    b = under / a.name
    shutil.copytree(a, b)
    assert X.find(a.name) == X.find(a.name, under=X.root()) == a
    assert X.find(a.name, under=under) == b
    assert X.find(a.name, under=tmp_path / "none") is None
    # the same tests as in root()
    (under / "no-settings").mkdir()
    wrong = under / "sihrs_2024-25_full"
    wrong.mkdir()
    L.write_json(wrong / X.SETTINGS, {"model": "sihrs", "season": "2024-25"})
    for eid in ("no-settings", wrong.name, "../alice", "a/b", "", ".x",
                a.name.upper(), "x" * 300, None):
        assert X.find(eid, under=under) is None, eid
    assert not (tmp_path / "none").exists()


@pytest.mark.skipif(not hasattr(os, "mkfifo"),
                    reason="no named pipes here (and links need rights)")
def test_a_pipe_or_a_link_is_never_an_experiment(sandbox_root, tmp_path):
    """A pipe where experiment.json should be would wait for a writer on
    every read, and a linked folder points out of the root: find, the
    list and delete pass both by."""
    a = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    pipe = X.root() / "beta2-v3_2024-25_smoke"
    pipe.mkdir()
    os.mkfifo(pipe / X.SETTINGS)
    elsewhere = tmp_path / "elsewhere" / "beta2-v3_2023-24_smoke"
    elsewhere.mkdir(parents=True)
    L.write_json(elsewhere / X.SETTINGS, {"model": "beta2@3",
                                          "season": "2023-24"})
    link = X.root() / elsewhere.name
    os.symlink(elsewhere, link)
    out = {}

    def go():
        out["ids"] = [r["id"] for r in X.list_experiments()]
        out["found"] = [X.find(pipe.name), X.find(link.name),
                        X.find(link.name, under=X.root())]
        for eid in (pipe.name, link.name):
            try:
                X.delete(eid)
            except sb.SandboxError as e:
                out.setdefault("refused", []).append(str(e))
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(10)
    assert not t.is_alive(), "a pipe for experiment.json hung the read"
    assert out == {"ids": [a.name], "found": [None, None, None], "refused": [
        f"no experiment is named '{pipe.name}'",
        f"no experiment is named '{link.name}'"]}
    assert (elsewhere / X.SETTINGS).is_file() and link.is_symlink()


def test_delete_stays_inside_the_root_and_refuses_a_live_one(sandbox_root):
    a = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    b = _folder({"model": "sihrs", "season": "2024-25", "size": "pilot"},
                1_790_100_000.0)
    wd = a / "weeks" / SMOKE_WEEKS[0]
    wd.mkdir(parents=True)
    (wd / RS.SAMPLES_JSON).write_text("x" * 1000, encoding="utf-8",
                                      newline="\n")
    sb.MODELS.mkdir(parents=True)
    (sb.MODELS / "keep.txt").write_text("kept\n", encoding="utf-8",
                                        newline="\n")
    for eid, live, words in (("../x", "", "no experiment is named"),
                             (a.name, a.name, "is replaying; stop it first")):
        with pytest.raises(sb.SandboxError, match=words):
            X.delete(eid, live=live)
    # its files say a replay is under way: another process runs it
    retro.write_meta(b, {"status": "running", "heartbeat_utc": time.time(),
                         "pid": os.getpid(), "settings": {}})
    with pytest.raises(sb.SandboxError, match="another process"):
        X.delete(b.name)
    size = retro.dir_size(a)
    assert X.delete(a.name, live=b.name) == size > 1000
    assert not a.exists() and b.is_dir() and X.root().is_dir()
    assert (sb.MODELS / "keep.txt").is_file()
    with pytest.raises(sb.SandboxError, match="no experiment is named"):
        X.delete(a.name)


def test_summary_or_problem_reads_the_summary_or_says_why_not(sandbox_root):
    folder = _folder({"model": "sihrs", "season": "2024-25"}, 1_790_000_000.0)
    assert X.summary_or_problem(folder) == (None, "")         # none yet
    path = X.write_summary(folder, {"id": folder.name, "n": 3})
    assert X.summary_or_problem(folder) == (
        {"id": folder.name, "n": 3, "format_version": 1}, "")
    L.write_json(path, {"id": folder.name, "format_version": 2})
    assert X.summary_or_problem(folder) == (
        None, "summary.json was written by a newer FluBNF (format_version "
        "2); this one reads 1 only.")
    for text in ("{", "[]", '{"format_version": "1"}',
                 '{"format_version": true}', '{"format_version": 0}'):
        path.write_text(text, encoding="utf-8", newline="\n")
        assert X.summary_or_problem(folder) == (
            None, "summary.json cannot be read"), text


# --------------------------------------- the reference and the season


def test_the_reference_by_start_time(tmp_path):
    rr = tmp_path / "retro"
    live = _replay(rr / "2024-25", started=1_790_200_000.0)
    old = _replay(rr / "2024-25__archived_20260101T000000Z")
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["root"] == live
    got = X.reference(rr, "2024-25", True, SMOKE_WEEKS,
                      started_utc=X._utc(1_790_000_000.0))
    assert (got["root"], got["started_utc"]) == (old, X._utc(1_790_000_000.0))
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS,
                       started_utc=X._utc(1_790_200_000.0))["root"] == live
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS,
                       started_utc="2020-01-01T00:00:00Z") is None
    # a run record whose settings are not an object is passed by
    retro.write_meta(live, {"started_utc": 1_790_200_000.0, "settings": "pf"})
    assert X.reference(rr, "2024-25", True, SMOKE_WEEKS)["root"] == old


def test_stale_keeps_the_shipped_replay_inside_the_retro_root(
        sandbox_root, tmp_path, monkeypatch):
    from app.tests.test_experiment_summary import (WEEKS, _age, _experiment,
                                                   _hub, _q, _shipped_root)
    _hub(tmp_path, monkeypatch)
    rr = tmp_path / "retro"
    _shipped_root(rr, null={w: _q(12.0) for w in WEEKS})
    folder = _experiment({w: _q(10.0) for w in WEEKS})
    _age(folder, rr)
    X.score(folder, retro_root=rr)
    assert X.stale(folder) == X.stale(folder, retro_root=rr) == ""
    assert X.stale(folder, retro_root=str(rr)) == ""
    moved = "the shipped replay it was compared with moved"
    assert X.stale(folder, retro_root=tmp_path / "elsewhere") == moved
    # a summary naming a root through "..", or outside the retro root: it
    # reads as moved, and nothing under it is read
    summary = folder / X.SUMMARY
    obj = json.loads(summary.read_text(encoding="utf-8"))
    read = []
    real_meta, real_newest = X._meta, X._newest
    monkeypatch.setattr(X, "_meta", lambda f: read.append(Path(f))
                        or real_meta(f))
    monkeypatch.setattr(X, "_newest", lambda f: read.append(Path(f))
                        or real_newest(f))
    for bad in (str(rr / "x" / ".." / "2024-25"), str(rr / ".."),
                str(tmp_path / "2024-25"), "../../retro/2024-25", str(rr)):
        L.write_json(summary, {**obj, "shipped": {**obj["shipped"],
                                                  "root": bad}})
        read.clear()
        assert X.stale(folder, retro_root=rr) == moved, bad
        assert set(read) == {folder}, bad
    # without the retro root, as step 4 read it
    L.write_json(summary, {**obj, "shipped": {**obj["shipped"],
                                              "root": str(tmp_path / "x")}})
    read.clear()
    assert X.stale(folder) == moved and tmp_path / "x" in read


def test_default_season_is_the_newest_live_shipped_replay(tmp_path,
                                                          monkeypatch):
    rr = tmp_path / "retro"
    monkeypatch.setattr(retro, "available_seasons",
                        lambda: ["2023-24", "2024-25", "2025-26"])
    assert X.default_season(rr) == "2025-26"          # no replay: the newest
    _replay(rr / "2025-26", engine="analogue", season="2025-26")
    _replay(rr / "2025-26__archived_20260101T000000Z", season="2025-26")
    _replay(rr / "2024-25")
    assert X.default_season(rr) == "2024-25"
    retro.write_meta(rr / "2024-25", {"settings": {
        **SHIPPED, "knobs": {"pf.jitter": 0.2}}})
    assert X.default_season(rr) == "2025-26"
    _replay(rr / "2023-24", season="2023-24")
    assert X.default_season(rr) == "2023-24"
    monkeypatch.setattr(retro, "available_seasons", lambda: [])
    assert X.default_season(rr) is None
