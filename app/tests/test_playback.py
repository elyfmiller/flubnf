"""Playback payload: structure from a synthetic mini season root, the
official-comparator join (reference_date = asof + 7, US label), stats
sourcing (scores.json vs on-the-fly), caching, and a real-file spot check
guarded by hub presence."""
import json
import os
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core import horizons as hz                      # noqa: E402
from app.core import playback                            # noqa: E402
from app.core import retro                               # noqa: E402
from flubnf.quantiles import FLUSIGHT_QUANTILES as QL    # noqa: E402

ASOF = "2026-01-03"
SEASON = "2025-26"
N2F = {"Ohio": "39", "Utah": "49"}
OFFICIAL_HEADER = ("reference_date,horizon,target,target_end_date,"
                   "location,output_type,output_type_id,value")


def _truth():
    """(fips, week-ending Timestamp) -> value; positive everywhere."""
    t = {}
    for fips, base in (("39", 100.0), ("49", 50.0), ("US", 1000.0)):
        for k in range(-8, 6):
            d = pd.Timestamp(ASOF) + pd.Timedelta(days=7 * k)
            t[(fips, d)] = base + k
    return t, dict(N2F)


def _q23(center, spread=10.0):
    return {str(L): center + (L - 0.5) * spread for L in QL}


def _write_official(hub, om, asof=ASOF):
    """One synthetic submitted hub file for an official model."""
    ref = (pd.Timestamp(asof) + pd.Timedelta(days=7)).date().isoformat()
    rows = [OFFICIAL_HEADER]
    for fips, base in (("39", 100.0), ("US", 1000.0)):
        for h in (-1, 0, 1):              # -1 must be dropped by the parser
            actual = base + h + 1
            ted = (pd.Timestamp(ref) + pd.Timedelta(days=7 * h)).date()
            for L in QL:
                rows.append(f"{ref},{h},wk inc flu hosp,{ted},{fips},"
                            f"quantile,{L},{actual + (L - 0.5) * 20}")
    d = hub / "model-output" / om
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{ref}-{om}.csv").write_text("\n".join(rows) + "\n")


def _mk_root(tmp_path, monkeypatch, with_pf2s=True, official_models=("FluSight-baseline",)):
    """A one-week synthetic season root plus a synthetic hub; truth and the
    baseline denominator are monkeypatched. samples.json is a FILE, so it
    uses the STORED convention ("0" is the anchor, "1".."4" the forecasts);
    retro.read_week_samples translates it at the boundary under test."""
    truth, n2f = _truth()
    monkeypatch.setattr(playback, "load_truth", lambda: (truth, n2f))
    # the baseline is keyed on the hub's horizons, as the scored rows are
    monkeypatch.setattr(playback, "_baseline_cells",
                        lambda asof, fips_set, tr: {(f, asof, int(h)): 2.0
                                                    for f in fips_set
                                                    for h in hz.HORIZONS})
    hub = tmp_path / "hub"
    monkeypatch.setattr(playback, "HUB", hub)
    for om in official_models:
        _write_official(hub, om)

    root = tmp_path / "seasonroot"
    wd = root / "weeks" / ASOF
    wd.mkdir(parents=True)
    pf, pf2s, an = {}, {}, {}
    for loc, fips in N2F.items():
        pf[loc] = {str(h): [truth[(fips, pd.Timestamp(ASOF)
                                   + pd.Timedelta(days=7 * h))] + d
                            for d in (-1.0, 0.0, 1.0)] for h in range(5)}
        pf2s[loc] = {h: [v + 2.0 for v in s] for h, s in pf[loc].items()}
        an[loc] = {str(h): _q23(truth[(fips, pd.Timestamp(ASOF)
                                       + pd.Timedelta(days=7 * h))] + 4.0)
                   for h in range(1, 5)}
    d = {"asof": ASOF, "pf": pf, "analogue": an}
    if with_pf2s:
        d["pf2s"] = pf2s
    (wd / "samples.json").write_text(json.dumps(d))
    return root


# ----------------------------------------------------------------- structure

def test_payload_structure_members_official_truth_stats(tmp_path, monkeypatch):
    root = _mk_root(tmp_path, monkeypatch)
    p = playback.build_week(root, SEASON, ASOF)
    assert set(p) == {"_v", "asof", "locations", "truth", "seen", "models", "official",
                      "stats", "us_step", "no_round"}
    assert p["asof"] == ASOF
    # the week's round is in the hub: it scores
    assert p["no_round"] is False
    # no oracle.json beside the week: it does not say what its US pf is
    assert p["us_step"] is None
    assert p["locations"] == ["Ohio", "Utah"]

    # the stored members and nothing computed (no blend)
    assert set(p["models"]) == {"pf", "pf2s", "analogue"}
    oh = p["models"]["pf"]["Ohio"]
    # the four canonical forecast horizons only: the anchor becomes
    # hz.ORIGIN at the boundary and is never served as a fan
    assert set(oh) == set(hz.HORIZONS)
    assert set(oh["0"]) == {str(float(L)) for L in QL}
    assert oh["0"]["0.5"] == pytest.approx(101.0)   # truth base 100, k=1
    # the members are served as stored: pf2s 103, the analogue 105
    assert p["models"]["pf2s"]["Ohio"]["0"]["0.5"] == pytest.approx(103.0)
    assert p["models"]["analogue"]["Ohio"]["0"]["0.5"] == pytest.approx(105.0)

    # truth: full-season settled series, US always included
    assert set(p["truth"]) == {"Ohio", "Utah", "US"}
    dates = [d for d, _ in p["truth"]["Ohio"]]
    assert dates == sorted(dates) and len(dates) == 14
    assert p["truth"]["Ohio"][-1][1] == pytest.approx(105.0)

    # official: our horizons are the hub's (identity join); US labelled; a
    # missing FluSight-ensemble file is omitted
    assert set(p["official"]) == {"FluSight-baseline"}
    ob = p["official"]["FluSight-baseline"]
    assert set(ob) == {"Ohio", "US"}
    assert set(ob["Ohio"]) == {"0", "1"}            # h -1 dropped, 0/1 kept
    assert ob["Ohio"]["0"]["0.5"] == pytest.approx(101.0)
    assert ob["US"]["0"]["0.5"] == pytest.approx(1001.0)

    # stats: every member plus covered officials; single week => cum == week
    assert set(p["stats"]) == {"pf", "pf2s", "analogue", "FluSight-baseline"}
    for m, s in p["stats"].items():
        assert s["week_rel"] is not None and s["week_rel"] > 0
        assert s["cum_rel"] == pytest.approx(s["week_rel"])


def test_vectorized_member_quantiles_match_reference():
    """playback._member_q (one np.quantile per horizon) stays bit-identical to
    ens.member_quantiles_from_samples, or served fans drift from scored ones."""
    import numpy as np
    from app.core import ensemble as ens
    rng = np.random.default_rng(7)
    s = {h: rng.gamma(2.0, 40.0, 999).tolist() for h in hz.HORIZONS}
    s["1"][0] = float("nan")                     # finite-filter path too
    s["3"] = []                                  # empty horizon dropped
    s[hz.ORIGIN] = rng.gamma(2.0, 40.0, 9).tolist()   # anchor: not a cell
    assert playback._member_q(s) == ens.member_quantiles_from_samples(s)


def test_unknown_week_raises(tmp_path, monkeypatch):
    root = _mk_root(tmp_path, monkeypatch)
    with pytest.raises(playback.UnknownWeek):
        playback.build_week(root, SEASON, "1900-01-01")


# ------------------------------------------------------------------- caching

def test_cache_written_served_and_invalidated(tmp_path, monkeypatch):
    root = _mk_root(tmp_path, monkeypatch)
    playback.build_week(root, SEASON, ASOF)
    cf = root / "playback_cache" / f"{ASOF}.json"
    assert cf.is_file()
    # a fresh cache is served verbatim (the sentinel has the full validity
    # shape)
    cf.write_text(json.dumps({"_v": playback.CACHE_V, "asof": "sentinel",
                              "models": {}, "truth": {"US": []},
                              "official": {"FluSight-baseline": {},
                                           "FluSight-ensemble": {}}}))
    future = cf.stat().st_mtime + 60
    os.utime(cf, (future, future))
    assert playback.build_week(root, SEASON, ASOF)["asof"] == "sentinel"
    # newer samples.json invalidates it
    sp = root / "weeks" / ASOF / "samples.json"
    os.utime(sp, (future + 60, future + 60))
    assert playback.build_week(root, SEASON, ASOF)["asof"] == ASOF


def test_the_payload_says_which_us_pf_the_week_stored(tmp_path, monkeypatch):
    """us_step, from the week's oracle.json: the Oracle step on the US cell
    since addendum A3, the Liu-West filter alone before it. A payload cached
    before the key existed (CACHE_V 6) is rebuilt."""
    root = _mk_root(tmp_path, monkeypatch)
    wd = root / "weeks" / ASOF
    cf = root / "playback_cache" / f"{ASOF}.json"
    for us, outside, want in ((("both", "0"), [], "stepped"),
                              (("outside", None), ["US"], "filter")):
        loc = {"fips": "US", "state": us[0]}
        if us[1]:
            loc["rng_key"] = us[1]
        (wd / "oracle.json").write_text(json.dumps({
            "applied": True, "cells": {"outside_member": outside},
            "locations": {"US": loc}}))
        cf.unlink(missing_ok=True)
        assert playback.build_week(root, SEASON, ASOF)["us_step"] == want
    old = json.loads(cf.read_text())
    old.pop("us_step")
    old["_v"] = 6
    cf.write_text(json.dumps(old))
    future = cf.stat().st_mtime + 60
    os.utime(cf, (future, future))
    assert playback.build_week(root, SEASON, ASOF)["us_step"] == "filter"


# ------------------------------------------------------------ stats sourcing

def test_stats_prefer_scores_json_for_covered_models(tmp_path, monkeypatch):
    """A current scores.json (retro.SCORES_V) is read for the members it
    covers; an older one is not (test_flusight_scoring)."""
    root = _mk_root(tmp_path, monkeypatch)
    pd.DataFrame([
        {"model": "pf", "location": "Ohio", "asof": ASOF,
         "horizon": 0, "wis": 4.0, "base_wis": 2.0},
        {"model": "pf", "location": "Ohio", "asof": "2025-12-27",
         "horizon": 0, "wis": 2.0, "base_wis": 2.0},
    ]).assign(**{retro.SCORES_V_COLUMN: retro.SCORES_V}
              ).to_json(root / "scores.json")
    p = playback.build_week(root, SEASON, ASOF)
    # covered model: week from this asof's rows, cum through asof
    assert p["stats"]["pf"]["week_rel"] == pytest.approx(2.0)
    assert p["stats"]["pf"]["cum_rel"] == pytest.approx(1.5)
    # uncovered models still get on-the-fly stats
    assert p["stats"]["analogue"]["week_rel"] is not None
    assert p["stats"]["FluSight-baseline"]["week_rel"] is not None


# ---------------------------------------------------- stats cache staleness

def test_stats_cache_refreshes_when_scores_json_arrives(tmp_path, monkeypatch):
    """A scores.json arriving after the caches were built refreshes the stats
    (the cache once checked sample mtimes only)."""
    root = _mk_root(tmp_path, monkeypatch)
    p1 = playback.build_week(root, SEASON, ASOF)     # no scores.json yet
    assert p1["stats"]["pf"]["week_rel"] is not None  # on-the-fly, cached
    sf = root / "scores.json"
    pd.DataFrame([
        {"model": "pf", "location": "Ohio", "asof": ASOF,
         "horizon": 0, "wis": 4.0, "base_wis": 2.0},
    ]).assign(**{retro.SCORES_V_COLUMN: retro.SCORES_V}).to_json(sf)
    p2 = playback.build_week(root, SEASON, ASOF)
    # stats now come from scores.json (wis/base = 4/2), not the stale cache
    assert p2["stats"]["pf"]["week_rel"] == pytest.approx(2.0)
    assert p2["stats"]["pf"]["cum_rel"] == pytest.approx(2.0)
    # and the cache entry was revalidated against the new scores.json
    cells = json.loads((root / "playback_cache"
                        / "stats_cells.json").read_text())
    assert cells["weeks"][ASOF]["scores_mtime"] == sf.stat().st_mtime


def test_stats_cache_gains_late_official_files(tmp_path, monkeypatch):
    """Official files arriving later (no samples mtime change) join the stats:
    the official-file set is part of cache validity."""
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    p1 = playback.build_week(root, SEASON, ASOF)
    assert "FluSight-baseline" not in p1["stats"]
    _write_official(tmp_path / "hub", "FluSight-baseline")
    p2 = playback.build_week(root, SEASON, ASOF)
    assert "FluSight-baseline" in p2["official"]
    st = p2["stats"]["FluSight-baseline"]
    assert st["week_rel"] is not None and st["cum_rel"] is not None


def test_us_truth_present_without_officials(tmp_path, monkeypatch):
    """US truth is served even with no official submission (the player
    offers US every week)."""
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    p = playback.build_week(root, SEASON, ASOF)
    assert p["official"] == {}
    assert "US" in p["truth"]
    assert p["truth"]["US"], "the settled national series must be served"
    assert p["truth"]["US"][-1][1] == pytest.approx(1005.0)


def test_cached_payload_without_us_truth_upgrades(tmp_path, monkeypatch):
    """A cached payload without US truth rebuilds on first serve."""
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    playback.build_week(root, SEASON, ASOF)
    cf = root / "playback_cache" / f"{ASOF}.json"
    stale = json.loads(cf.read_text())
    del stale["truth"]["US"]                      # the pre-fix cache shape
    cf.write_text(json.dumps(stale))
    future = cf.stat().st_mtime + 60
    os.utime(cf, (future, future))                # fresh by mtime alone
    p = playback.build_week(root, SEASON, ASOF)
    assert "US" in p["truth"]


def test_a_settled_week_without_a_flusight_round_says_it_never_scores(
        tmp_path, monkeypatch):
    """A stored week whose reference date had no FluSight-baseline round,
    its truth settled long ago, can never score: the payload says so
    (no_round) and the player reads "no FluSight round", not "pending"."""
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    hub = tmp_path / "hub"
    # the clone holds the baseline's rounds, another week's only
    _write_official(hub, "FluSight-baseline", asof="2026-01-10")
    p = playback.build_week(root, SEASON, ASOF)
    assert p["no_round"] is True
    # served again from the cache: still said, from the hub as it is now
    assert playback.build_week(root, SEASON, ASOF)["no_round"] is True
    # the round arrives (Update data): it scores
    _write_official(hub, "FluSight-baseline")
    assert playback.build_week(root, SEASON, ASOF)["no_round"] is False


def test_a_week_is_not_called_roundless_on_too_little_evidence(
        tmp_path, monkeypatch):
    # a clone with no baseline rounds at all (a sparse checkout): pending,
    # the Update-data hint says why
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    assert playback.build_week(root, SEASON, ASOF)["no_round"] is False
    # the week's truth has not settled: it may still score
    truth, n2f = _truth()
    truth.pop(("US", pd.Timestamp(ASOF) + pd.Timedelta(days=7)))
    assert playback._no_round(ASOF, truth) is False
    _write_official(tmp_path / "hub", "FluSight-baseline", asof="2026-01-10")
    assert playback._no_round(ASOF, truth) is False
    assert playback._no_round(ASOF, _truth()[0]) is True


def test_season_official_catalog(tmp_path, monkeypatch):
    root = _mk_root(tmp_path, monkeypatch)           # baseline only
    assert playback.season_official_catalog(root) == ["FluSight-baseline"]


def test_season_official_catalog_empty_hub(tmp_path, monkeypatch):
    root = _mk_root(tmp_path, monkeypatch, official_models=())
    assert playback.season_official_catalog(root) == []


def test_season_locations_is_every_weeks_locations(tmp_path, monkeypatch):
    """The player's location list is the union over the stored weeks,
    sorted as a payload's: a week that forecasts fewer locations (the
    earlier week here holds Ohio alone) leaves none out."""
    root = _mk_root(tmp_path, monkeypatch)
    early = "2025-12-27"
    d = json.loads((root / "weeks" / ASOF / "samples.json").read_text())
    d = {k: ({"Ohio": v["Ohio"]} if isinstance(v, dict) else early)
         for k, v in d.items()}
    (root / "weeks" / early).mkdir()
    (root / "weeks" / early / "samples.json").write_text(json.dumps(d))
    # no quantile sidecar yet: no week can be read cheaply, so none adds
    # anything (the player then builds from the payloads)
    assert playback.season_locations(root) == []
    pays = [playback.build_week(root, SEASON, w)
            for w in playback.season_weeks(root)]
    assert [p["locations"] for p in pays] == [["Ohio"], ["Ohio", "Utah"]]
    assert playback.season_locations(root) == ["Ohio", "Utah"]
    # a rewritten sidecar is read again; an unreadable one adds nothing
    side = root / "weeks" / early / retro.QUANTILES_NAME
    q = json.loads(side.read_text())
    q["pf"]["Iowa"] = q["pf"]["Ohio"]
    side.write_text(json.dumps(q))
    assert playback.season_locations(root) == ["Iowa", "Ohio", "Utah"]
    side.write_text("{not json")
    assert playback.season_locations(root) == ["Ohio", "Utah"]


# ---------------------------------------------------------------- route + real

def test_route_unknown_week_is_plain_404():
    from fastapi.testclient import TestClient
    from app.ui.server import app as srv
    r = TestClient(srv).get("/api/retro/2024-25/playback/1900-01-01")
    assert r.status_code == 404
    assert "1900-01-01" in r.text


def test_mapswap_route_refuses_unknown_and_unsafe_weeks():
    """/mapswap: an unknown week is a 404, and a non-date week never reaches
    the filesystem."""
    from fastapi.testclient import TestClient
    from app.ui.server import app as srv
    c = TestClient(srv)
    assert c.get("/api/retro/2024-25/mapswap/1900-01-01").status_code == 404
    assert c.get("/api/retro/2024-25/mapswap/..%2F..%2Fpasswd").status_code == 404


from flubnf.settings import HUB as _HUB                  # noqa: E402

_SEAL = Path(__file__).resolve().parents[1] / "state" / "retro_seal" / "2024-25"


def shadow_tree(src: Path, dst: Path) -> Path:
    """src's tree at dst: real folders, every file a link to the original
    (a copy where links are refused). Reading through it reads the record;
    every cache the readers write (playback_cache/, a week's quantiles.json,
    map_cards/) is written beside, then os.replace'd, so it replaces the link
    in dst and never touches the checkout's app/state."""
    # a leftover .tmp is never data, and a writer would write through its link
    skip = shutil.ignore_patterns("*.tmp")
    try:
        return Path(shutil.copytree(src, dst, copy_function=os.symlink,
                                    ignore=skip))
    except OSError:
        shutil.rmtree(dst, ignore_errors=True)
        return Path(shutil.copytree(src, dst, ignore=skip))


_real_ok = ((_SEAL / "weeks").is_dir()
            and (_HUB / "model-output" / "FluSight-baseline").is_dir()
            and (_HUB / "auxiliary-data" / "locations.csv").is_file())


@pytest.mark.skipif(not _real_ok, reason="seal root or hub files absent")
def test_real_first_seal_week_spot(tmp_path):
    seal = shadow_tree(_SEAL, tmp_path / "retro_seal" / "2024-25")
    weeks = playback.season_weeks(seal)
    asof = weeks[0]
    p = playback.build_week(seal, "2024-25", asof)
    assert p["asof"] == asof
    assert {"pf", "analogue", "ensemble"} <= set(p["models"])
    assert "FluSight-baseline" in p["official"]
    us = p["official"]["FluSight-baseline"].get("US")
    assert us and "1" in us and "0.5" in us["1"]
    assert p["stats"]["ensemble"]["cum_rel"] is not None
    # second call comes from the cache and agrees
    assert playback.build_week(seal, "2024-25", asof)["asof"] == asof


@pytest.mark.skipif(not _real_ok, reason="seal root or hub files absent")
def test_real_mapswap_covers_every_state_shape(tmp_path, monkeypatch):
    """The swap payload states fill, opacity and hover for EVERY map state, so
    no stale fill survives a frame."""
    from fastapi.testclient import TestClient
    from app.core.usmap import state_paths
    from app.ui import retro_seasons as ui_retro_seasons
    from app.ui.server import app as srv
    seal = shadow_tree(_SEAL, tmp_path / "retro_seal" / "2024-25")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", seal.parent)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "retro")
    asof = playback.season_weeks(seal)[0]
    r = TestClient(srv).get(f"/api/retro/2024-25/mapswap/{asof}")
    assert r.status_code == 200
    states = r.json()["states"]
    assert set(states) == set(state_paths())
    for s in states.values():
        assert set(s) == {"f", "o", "h"}


# ------------------------------------------------ what the models saw

def test_payload_carries_the_vintage_the_models_saw(tmp_path, monkeypatch):
    # "seen": the week's own vintage per location up to the as-of week,
    # beside the settled truth; the player draws both so a revision shows
    from app.core import data as core_data
    v = tmp_path / f"target-hospital-admissions_{ASOF}.csv"
    rows = ["date,location,location_name,value,weekly_rate"]
    for d, val in (("2025-12-20", 90), ("2025-12-27", 95), (ASOF, 8),
                   ("2026-01-10", 999)):          # a row past the as-of
        rows.append(f"{d},39,Ohio,{val},0")
    rows.append(f"{ASOF},US,US,1000,0")
    v.write_text("\n".join(rows) + "\n")
    monkeypatch.setattr(core_data, "vintage_path", lambda asof: v)
    root = _mk_root(tmp_path, monkeypatch)
    p = playback.build_week(root, SEASON, ASOF)
    assert p["seen"]["Ohio"] == [["2025-12-20", 90.0], ["2025-12-27", 95.0],
                                 [ASOF, 8.0]]
    assert p["seen"]["US"] == [[ASOF, 1000.0]]
    assert "Utah" not in p["seen"]                 # no rows in the vintage
    # the settled truth is untouched by it
    assert p["truth"]["Ohio"] != p["seen"]["Ohio"]


def test_payload_without_the_vintage_on_this_machine(tmp_path, monkeypatch):
    # an imported replay on a device without the archive: no "seen", the
    # settled truth alone, never a failure
    from app.core import data as core_data

    def _missing(asof):
        raise FileNotFoundError("no vintage")
    monkeypatch.setattr(core_data, "vintage_path", _missing)
    root = _mk_root(tmp_path, monkeypatch)
    p = playback.build_week(root, SEASON, ASOF)
    assert p["seen"] == {}
