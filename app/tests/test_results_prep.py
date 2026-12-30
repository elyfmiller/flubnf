"""Results preparation off the request path, and startup-freeze fixes.

  * the season worker finalizes (scores, US aggregate, warmed playback
    caches, timed into run_meta) BEFORE marking done;
  * a results visit finding stale caches starts ONE shared background job
    with a polled preparing state; small seasons finish inside the grace
    wait, and an unsettled-truth season never loops;
  * once the job is done it warms every other week's map cards, newest
    first, and stops for a newer job, a replay or a forecast run; one
    computation per week at a time;
  * the CLI's science imports are lazy and VERSIONS resolves on a
    background thread, so the window opens promptly;
  * the fluid type scale keeps growing past ~1800px; 900px is unchanged.
"""
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi.testclient import TestClient                  # noqa: E402

from app.core import playback, retro, scoring              # noqa: E402
from app.ui import server as srv                           # noqa: E402
from app.ui.routes import retro as ui_retro                # noqa: E402
from app.ui import retro_prep as ui_retro_prep             # noqa: E402
from app.ui import retro_seasons as ui_retro_seasons       # noqa: E402
from app.ui import shared as ui_shared                     # noqa: E402
from app.ui import versions as ui_versions                 # noqa: E402
from flubnf.quantiles import FLUSIGHT_QUANTILES as QL      # noqa: E402

client = TestClient(srv.app)

SEASON = "2098-99"
W1, W2 = "2098-01-03", "2098-01-10"
N2F = {"Ohio": "39", "Utah": "49"}


# ------------------------------------------------------------------ fixtures

@pytest.fixture(autouse=True)
def _no_map_card_warm(monkeypatch):
    """The map-card warm after a job stays off here, but in the tests of
    it, which turn it on and wait for it (no warm thread outlives its
    test)."""
    monkeypatch.setattr(ui_retro_prep, "_WARM_MAP_CARDS", False)


def _truth():
    t = {}
    for fips, base in (("39", 100.0), ("49", 50.0)):
        for k in range(-8, 8):
            d = pd.Timestamp(W1) + pd.Timedelta(days=7 * k)
            t[(fips, d)] = base + k
    for k in range(-8, 8):
        t[("US", pd.Timestamp(W1) + pd.Timedelta(days=7 * k))] = 150.0
    return t


def _mk_tree(tmp_path, weeks=(W1, W2)) -> Path:
    root = tmp_path / SEASON
    for asof in weeks:
        wd = root / "weeks" / asof
        wd.mkdir(parents=True, exist_ok=True)
        truth = _truth()
        pf, an = {}, {}
        for loc, fips in N2F.items():
            pf[loc] = {str(h): [truth[(fips, pd.Timestamp(asof)
                                       + pd.Timedelta(days=7 * h))] + d
                                for d in (-1.0, 0.0, 1.0)] for h in range(5)}
            an[loc] = {str(h): {str(L): truth[(fips, pd.Timestamp(asof)
                                               + pd.Timedelta(days=7 * h))]
                                + (L - 0.5) * 10 for L in QL}
                       for h in range(1, 5)}
        (wd / "samples.json").write_text(
            json.dumps({"asof": asof, "pf": pf, "analogue": an}))
    return root


@pytest.fixture
def _stubbed(monkeypatch, tmp_path):
    """Synthetic truth and baselines for BOTH scoring surfaces (score_season
    reads scoring.*, playback reads its own rebinds), no hub."""
    truth = _truth()
    monkeypatch.setattr(scoring, "load_truth", lambda: (truth, dict(N2F)))
    monkeypatch.setattr(scoring, "_baseline_cells",
                        lambda asof, fips_set, tr: {(f, asof, h): 2.0
                                                    for f in fips_set
                                                    for h in range(4)})
    monkeypatch.setattr(playback, "load_truth", lambda: (truth, dict(N2F)))
    monkeypatch.setattr(playback, "_baseline_cells",
                        lambda asof, fips_set, tr: {(f, asof, h): 2.0
                                                    for f in fips_set
                                                    for h in range(4)})
    monkeypatch.setattr(playback, "HUB", tmp_path / "hub")
    return truth


@pytest.fixture
def _routed(monkeypatch, tmp_path):
    """Point the app at a controlled retro root and forget every job."""
    rr = tmp_path / "retro"
    rr.mkdir(exist_ok=True)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", rr)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", tmp_path / "noseal")
    ui_retro_prep._results_jobs.clear()
    ui_shared._invalidate_scans()
    yield rr
    ui_retro_prep._results_jobs.clear()


# ------------------------------------------- finalize_season, the one job

def test_finalize_builds_every_cache_and_times_each_phase(tmp_path, _stubbed):
    root = _mk_tree(tmp_path)
    phases, counts = [], []
    sec = retro.finalize_season(root, SEASON,
                                phase_cb=phases.append,
                                count_cb=lambda i, n: counts.append((i, n)))
    assert phases == list(retro.FINALIZE_PHASES)
    # scoring, the national aggregate (worked out here, not cached) and
    # playback each count their weeks, 1 to n
    n = len(retro.season_sample_files(root))
    assert n and counts == [(i, n) for i in range(1, n + 1)] * 3
    for k in ("scoring", "national", "playback", "total"):
        assert k in sec and sec[k] >= 0.0, k
    # scores.json: real rows through the frozen formula
    df = pd.read_json(root / "scores.json")
    assert "model" in df.columns and len(df)
    # the national aggregate cache, valid for the tree as it stands
    assert (root / "playback_cache" / "us_aggregate.json").is_file()
    assert retro.national_aggregate_fresh(root)
    # every week's playback payload warmed
    for w in (W1, W2):
        assert (root / "playback_cache" / f"{w}.json").is_file(), w
    assert retro.scores_current(root) and retro.scores_scoreable(root)


def test_the_preparing_line_says_each_step_plainly_with_its_week():
    """Every phase has plain words (no "cells", "aggregate" or
    "intermediates" left bare), and a phase going week by week says the
    week it is on."""
    assert set(retro.FINALIZE_PHASES) < set(retro.FINALIZE_WORDS)
    for phase in retro.FINALIZE_PHASES:
        words = retro.finalize_words(phase)
        assert words != phase and words[0].isupper(), phase
    assert retro.finalize_words("preparing") == "Starting"
    assert (retro.finalize_words("warming playback", (3, 28))
            == "Preparing each week's playback: week 3 of 28")
    # no count, or a count of nothing, leaves the words alone
    assert (retro.finalize_words("scoring cells", None)
            == retro.finalize_words("scoring cells", (0, 0))
            == "Scoring each week's forecasts")
    assert retro.finalize_words("refused") == "refused"


def test_finalize_skips_scoring_when_current_unless_forced(tmp_path,
                                                           _stubbed,
                                                           monkeypatch):
    root = _mk_tree(tmp_path)
    retro.finalize_season(root, SEASON)
    calls = []
    real = retro.score_season
    monkeypatch.setattr(retro, "score_season",
                        lambda *a, **k: calls.append(1) or real(*a, **k))
    # current and scoreable: the aggregate-only path must not pay a rescore
    sec = retro.finalize_season(root, SEASON)
    assert not calls and "scoring" not in sec
    # the explicit-rescore path still forces it
    retro.finalize_season(root, SEASON, force=True)
    assert calls


def test_record_finalize_lands_in_run_meta(tmp_path):
    root = tmp_path / SEASON
    retro.write_meta(root, {"status": "done", "elapsed_s": 10.0})
    retro.record_finalize(root, {"scoring": 4.0, "national": 2.0,
                                 "playback": 1.0, "total": 7.0})
    m = retro.read_meta(root)
    assert m["finalize_seconds"]["total"] == 7.0
    assert m["elapsed_s"] == 10.0          # nothing else touched


def test_freshness_helpers_read_the_tree_honestly(tmp_path, _stubbed):
    root = _mk_tree(tmp_path)
    assert not retro.scores_current(root)              # never scored
    assert not retro.national_aggregate_fresh(root)
    retro.finalize_season(root, SEASON)
    assert retro.scores_current(root)
    # a new week staled everything
    import os
    sp = root / "weeks" / W1 / "samples.json"
    later = time.time() + 60
    os.utime(sp, (later, later))
    assert not retro.scores_current(root)
    assert not retro.national_aggregate_fresh(root)


# ------------------------------------------ the worker finalizes before done

def test_season_worker_finalizes_and_records_before_done(tmp_path, _stubbed,
                                                         _routed, monkeypatch):
    root = _routed / SEASON
    _mk_tree(_routed)
    monkeypatch.setattr(retro, "run_season", lambda *a, **k: [])
    ui_retro._retro_bg(SEASON, ["Ohio"], width=1)
    assert ui_retro_seasons._retro_status[SEASON] == "done"
    assert retro.scores_scoreable(root)
    assert retro.national_aggregate_fresh(root)
    m = retro.read_meta(root)
    assert "finalize_seconds" in m and m["finalize_seconds"]["total"] >= 0.0


# --------------------------------------- the page: grace, preparing, status

def test_small_season_first_visit_renders_complete_in_one_round_trip(
        tmp_path, _stubbed, _routed):
    _mk_tree(_routed)
    html = client.get(f"/retro/{SEASON}").text
    assert "preparing results" not in html
    assert "weeks scored" in html
    assert "Download report" in html


def test_slow_job_shows_the_preparing_state_and_status_endpoint(
        tmp_path, _stubbed, _routed, monkeypatch):
    _mk_tree(_routed)
    hold = threading.Event()

    def _slow(root, season, phase_cb=None,
              force=False, count_cb=None):
        if phase_cb:
            phase_cb("scoring cells")
        if count_cb:
            count_cb(3, 28)
        hold.wait(10)
        return {"total": 0.0}

    monkeypatch.setattr(retro, "finalize_season", _slow)
    monkeypatch.setattr(ui_retro, "_RESULTS_GRACE_S", 0.05)
    try:
        html = client.get(f"/retro/{SEASON}").text
        # the preparing card, its step in plain words with the week it is
        # on (no joke line), and the poll wiring
        assert "preparing results" in html
        step = "Scoring each week&#39;s forecasts: week 3 of 28"
        assert f'<span id="prep-step" aria-live="polite">{step}</span>' in html
        assert "quip" not in html
        assert f"/api/retro/{SEASON}/results_status" in html
        assert "location.reload()" in html
        # nothing heavy rendered behind it
        assert "Download report" not in html
        st = client.get(f"/api/retro/{SEASON}/results_status").json()
        assert st["pending"] is True and st["phase"] == "scoring cells"
        assert st["step"] == "Scoring each week's forecasts: week 3 of 28"
        # the words and the count come from one tuple the worker writes
        # whole, so a poll never pairs one phase's words with another's
        # count
        job = ui_retro_prep._results_jobs[str(_routed / SEASON)]
        assert job["step"] == ("scoring cells", (3, 28))
        assert "count" not in job
        assert st["elapsed_s"] >= 0.0
    finally:
        hold.set()
    job = ui_retro_prep._results_jobs[str(_routed / SEASON)]
    assert job["done"].wait(5)
    st = client.get(f"/api/retro/{SEASON}/results_status").json()
    assert st["pending"] is False


def test_one_job_per_root_even_under_concurrent_visits(tmp_path, _stubbed,
                                                       _routed, monkeypatch):
    _mk_tree(_routed)
    starts = []
    hold = threading.Event()

    def _slow(root, season, phase_cb=None,
              force=False, count_cb=None):
        starts.append(1)
        hold.wait(10)
        return {"total": 0.0}

    monkeypatch.setattr(retro, "finalize_season", _slow)
    monkeypatch.setattr(ui_retro, "_RESULTS_GRACE_S", 0.05)
    try:
        client.get(f"/retro/{SEASON}")
        client.get(f"/retro/{SEASON}")
        client.get(f"/retro/{SEASON}")
        assert len(starts) == 1
    finally:
        hold.set()
        ui_retro_prep._results_jobs[str(_routed / SEASON)]["done"].wait(5)


def test_unsettled_truth_never_loops(tmp_path, _routed, monkeypatch):
    """Zero scoreable cells: the job runs once and is then believed; later
    visits render the empty state without recomputing (no reload loop)."""
    _mk_tree(_routed)
    # truth that never overlaps the season: everything scores to nothing
    monkeypatch.setattr(scoring, "load_truth", lambda: ({}, dict(N2F)))
    monkeypatch.setattr(playback, "load_truth", lambda: ({}, dict(N2F)))
    monkeypatch.setattr(playback, "HUB", tmp_path / "hub")
    calls = []
    real = retro.finalize_season
    monkeypatch.setattr(retro, "finalize_season",
                        lambda *a, **k: calls.append(1) or real(*a, **k))
    client.get(f"/retro/{SEASON}")
    n_after_first = len(calls)
    assert n_after_first == 1
    html2 = client.get(f"/retro/{SEASON}").text
    assert len(calls) == n_after_first      # believed, not recomputed
    assert "preparing results" not in html2
    assert "No scoreable weeks yet" in html2 or "Scoring failed" in html2


# ------------------- zero cells: calm until truth AND a baseline round exist

def _groundhog_only(root: Path) -> Path:
    """The tree as a Groundhog-only replay stores it: no pf block."""
    for sp in (root / "weeks").glob("*/samples.json"):
        d = json.loads(sp.read_text())
        d.pop("pf")
        sp.write_text(json.dumps(d))
    return root


def _baseline_round(hub: Path, asof: str):
    """The hub's FluSight-baseline file for the round of `asof` (its
    existence is what the page checks)."""
    ref = (pd.Timestamp(asof) + pd.Timedelta(days=7)).date().isoformat()
    fp = hub / "model-output" / "FluSight-baseline" / f"{ref}-FluSight-baseline.csv"
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text("reference_date\n")


def _unscored(monkeypatch, tmp_path, truth):
    monkeypatch.setattr(scoring, "load_truth", lambda: (truth, dict(N2F)))
    monkeypatch.setattr(playback, "HUB", tmp_path / "hub")


def test_a_groundhog_only_replay_with_no_baseline_round_is_calm(
        tmp_path, monkeypatch):
    """A Groundhog-only replay of weeks with no FluSight-baseline round yet
    scores nothing: the page shows "No scoreable weeks yet", never a
    probe IndexError (the probe used to assume a pf block)."""
    root = _groundhog_only(_mk_tree(tmp_path))
    _unscored(monkeypatch, tmp_path, _truth())
    ctx = ui_retro.season_page_context(root, SEASON)
    assert ctx["score_error"] == ""
    assert ctx["unsettled"] is True


def test_a_filter_replay_with_truth_but_no_baseline_round_is_calm(
        tmp_path, monkeypatch):
    """Settled truth alone is not enough: a week whose round has no
    FluSight-baseline file cannot be scored either, so zero cells there is
    the calm state, not "Scoring failed"."""
    root = _mk_tree(tmp_path)
    _unscored(monkeypatch, tmp_path, _truth())
    ctx = ui_retro.season_page_context(root, SEASON)
    assert ctx["score_error"] == "" and ctx["unsettled"] is True


def test_a_groundhog_only_replay_with_truth_and_a_round_names_its_probe(
        tmp_path, monkeypatch):
    """Truth and a baseline round both there and still zero cells is a
    real failure: the alert carries the probe of the Groundhog's own cell."""
    root = _groundhog_only(_mk_tree(tmp_path))
    _unscored(monkeypatch, tmp_path, _truth())
    for asof in (W1, W2):
        _baseline_round(tmp_path / "hub", asof)
    ctx = ui_retro.season_page_context(root, SEASON)
    err = ctx["score_error"]
    assert err.startswith("scored zero cells with no exception.")
    assert "probe cell Ohio (analogue)" in err
    assert "probe failed" not in err and "IndexError" not in err
    assert ctx["unsettled"] is False


def test_every_stored_week_counts_toward_a_scoreable_season(
        tmp_path, monkeypatch):
    """The gate reads every stored week, not a sample: the first week has
    no baseline round and the middle week no settled truth, but the last
    could score. Zero cells there is a real failure, probed on that week."""
    W3 = "2098-01-17"
    root = _mk_tree(tmp_path, weeks=(W1, W2, W3))
    truth = _truth()
    for fips in N2F.values():        # the middle week's target is not in
        truth.pop((fips, pd.Timestamp(W2) + pd.Timedelta(days=7)))
    _unscored(monkeypatch, tmp_path, truth)
    for asof in (W2, W3):
        _baseline_round(tmp_path / "hub", asof)
    ctx = ui_retro.season_page_context(root, SEASON)
    err = ctx["score_error"]
    assert err.startswith("scored zero cells with no exception.")
    assert f"asof {W3}" in err and "scoreable cells 2" in err
    assert ctx["unsettled"] is False


def _odd_cells(root: Path) -> Path:
    """Filter cells the probe cannot read: each missing its first forecast
    week past the anchor (stored "2", canonical "1")."""
    for sp in (root / "weeks").glob("*/samples.json"):
        d = json.loads(sp.read_text())
        for cell in d["pf"].values():
            cell.pop("2")
        sp.write_text(json.dumps(d))
    return root


def test_an_odd_cell_never_turns_the_early_season_into_a_failure(
        tmp_path, monkeypatch):
    """The probe runs only once a cell could score: early in a season (no
    baseline round yet) a cell it would trip on (a horizon missing) leaves
    the calm empty state alone."""
    root = _odd_cells(_mk_tree(tmp_path))
    _unscored(monkeypatch, tmp_path, _truth())
    ctx = ui_retro.season_page_context(root, SEASON)
    assert ctx["score_error"] == "" and ctx["unsettled"] is True


def test_a_probe_that_trips_still_reports_the_failure(tmp_path, monkeypatch):
    """Once a cell could score, a probe that trips on an odd cell still
    says scoring failed, with how many cells could have scored."""
    root = _odd_cells(_mk_tree(tmp_path))
    _unscored(monkeypatch, tmp_path, _truth())
    for asof in (W1, W2):
        _baseline_round(tmp_path / "hub", asof)
    ctx = ui_retro.season_page_context(root, SEASON)
    err = ctx["score_error"]
    assert err.startswith("scored zero cells with no exception. 4 cells "
                          "could score; diagnostic probe failed: KeyError")
    assert ctx["unsettled"] is False


def test_the_season_page_says_why_no_weeks_score_yet(tmp_path, _routed,
                                                     monkeypatch):
    """The page itself, scored for real: the hub's baseline folder holds no
    round for these weeks (as early in a season), so the calm empty state
    shows, its title naming both inputs (no "?")."""
    import flubnf.settings as fs
    _groundhog_only(_mk_tree(_routed))
    _unscored(monkeypatch, tmp_path, _truth())
    monkeypatch.setattr(playback, "load_truth", lambda: (_truth(), dict(N2F)))
    hub = tmp_path / "hub"
    (hub / "model-output" / "FluSight-baseline").mkdir(parents=True)
    monkeypatch.setattr(fs, "HUB", hub)
    html = client.get(f"/retro/{SEASON}").text
    assert "No scoreable weeks yet" in html
    assert "Scoring failed" not in html
    assert ("No scoreable weeks yet: truth or the FluSight baseline is not "
            "in") in html
    assert 'id="tip-rs-unsettled"' not in html


def test_rescore_forces_a_fresh_job_over_current_scores(tmp_path, _stubbed,
                                                        _routed, monkeypatch):
    """A rescore is a POST that starts the forced job and opens the season
    page; opening the page, ?rescore=1 or not, never starts one (G-S1: a
    link or an image another site plants could otherwise start the work)."""
    _mk_tree(_routed)
    client.get(f"/retro/{SEASON}")          # scored and cached
    forces = []
    real = retro.finalize_season

    def _spy(root, season, phase_cb=None, force=False, count_cb=None):
        forces.append(force)
        return real(root, season,
                    phase_cb=phase_cb, force=force, count_cb=count_cb)

    monkeypatch.setattr(retro, "finalize_season", _spy)
    html = client.get(f"/retro/{SEASON}?rescore=1").text
    assert forces == []                     # a GET never rescores
    assert "weeks scored" in html and "preparing results" not in html
    r = client.post(f"/retro/{SEASON}/rescore", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/retro/{SEASON}"
    job = ui_retro_prep._results_jobs[str(_routed / SEASON)]
    assert job["done"].wait(10)
    assert forces == [True]
    html = client.get(r.headers["location"]).text
    assert "weeks scored" in html
    assert forces == [True]                 # the page did not score again


def _rescore_form(html: str) -> str:
    """The season page's Rescore form, from its tag to its end."""
    return html.split('class="rt-rescore"', 1)[1].split("</form>", 1)[0]


def test_the_season_page_offers_rescore_beside_its_scores(tmp_path, _stubbed,
                                                          _routed,
                                                          monkeypatch):
    """A quiet Rescore button by the Season scores heading posts to the
    rescore route, with one "?" saying what it does; it carries no run
    guard (the server refuses what would clash, and the guard's modal
    would offer to stop runs a rescore does not need stopped). Opening the
    page never rescores. An archived run follows the truth by itself: its
    button is off with the reason, and the POST refuses it. The exported
    report has no button."""
    from app.core import retro_archive
    _mk_tree(_routed)
    forces = []
    real = retro.finalize_season

    def _spy(root, season, phase_cb=None, force=False, count_cb=None):
        forces.append(force)
        return real(root, season, phase_cb=phase_cb, force=force,
                    count_cb=count_cb)

    monkeypatch.setattr(retro, "finalize_season", _spy)
    html = client.get(f"/retro/{SEASON}").text
    head = html.split('id="h-rs-scores"', 1)[1].split('<div class="rt-vgroups">', 1)[0]
    assert 'class="uk-heading-aside"' in head and 'class="rt-rescore"' in head
    form = _rescore_form(html)
    assert f'action="/retro/{SEASON}/rescore"' in html.split(
        'class="rt-rescore"', 1)[0][-80:]
    assert 'name="archive"' not in form               # the live season
    assert '<button type="submit" class="quiet">Rescore</button>' in form
    assert "data-guard" not in form and "retro-run" not in form
    assert "disabled" not in form
    assert ("Scores every week of this season again from its stored "
            "forecasts, against the newest truth data on this computer "
            "(Update data on the Data tab fetches it). No forecast is run "
            "again.") in form
    assert form.count('class="tipbtn"') == 1
    # the page scored its stale caches once (not forced); the button posts
    assert forces == [False]
    r = client.post(f"/retro/{SEASON}/rescore", follow_redirects=False)
    assert r.status_code == 303
    assert ui_retro_prep._results_jobs[str(_routed / SEASON)]["done"].wait(10)
    assert forces == [False, True]
    # the exported season report (the same template) has no button
    from app.core import report_season
    rep = report_season.build_season_report(_routed / SEASON, SEASON)
    rep = rep.read_text(encoding="utf-8")
    assert "Season scores" in rep and 'class="rt-rescore"' not in rep
    assert f'action="/retro/{SEASON}/rescore"' not in rep
    # an archived run: off with the reason, and refused
    from app.ui.state import _status as status
    retro_archive.archive_run(_routed, SEASON, stamp="20980101T000000Z")
    ui_shared._invalidate_scans()
    html = client.get(f"/retro/{SEASON}?archive=20980101T000000Z").text
    form = _rescore_form(html)
    assert "disabled" in form
    assert ("An archived run is scored again when its page is opened after "
            "the truth data moved.</span>") in form
    status["flash"] = ""
    r = client.post(f"/retro/{SEASON}/rescore",
                    data={"archive": "20980101T000000Z"},
                    follow_redirects=False)
    assert r.headers["location"] == \
        f"/retro/{SEASON}?archive=20980101T000000Z"
    assert ("Not rescored: an archived run is scored again when its page "
            "is opened after the truth data moved.") in status["flash"]
    status["flash"] = ""
    assert forces == [False, True]                 # nothing started


def test_rescore_is_off_with_the_reason_the_server_would_give(
        tmp_path, _stubbed, _routed, monkeypatch):
    """Rescore is never hidden: where the POST would refuse, the button is
    off (the kit's reason button) and its "?" gives that reason, from one
    rule (routes/retro._rescore_refusal) the route uses too."""
    from app.ui.state import _status as status
    root = _mk_tree(_routed)
    client.get(f"/retro/{SEASON}")                    # scored and cached
    # the season still replaying: the worker scores it at its end
    ui_retro_seasons._retro_status[SEASON] = "running"
    monkeypatch.setattr(ui_retro, "_replaying", lambda *a: True)
    form = _rescore_form(client.get(f"/retro/{SEASON}").text)
    assert "disabled" in form and 'data-guard' not in form
    assert f"{SEASON} is replaying; it is scored when the replay ends." in form
    r = client.post(f"/retro/{SEASON}/rescore", follow_redirects=False)
    assert r.headers["location"] == f"/retro/{SEASON}"
    assert f"Not rescored: {SEASON} is replaying" in status["flash"]
    status["flash"] = ""
    ui_retro_seasons._retro_status.pop(SEASON, None)
    monkeypatch.setattr(ui_retro, "_replaying", lambda *a: False)
    # the sealed validation record (no live tree): read only, its scores
    # stand
    seal = tmp_path / "seal"
    _mk_tree(seal)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", tmp_path / "nolive")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", seal)
    ui_retro_prep._results_jobs.clear()
    ui_shared._invalidate_scans()
    form = _rescore_form(client.get(f"/retro/{SEASON}").text)
    assert "disabled" in form and "data-guard" not in form
    assert ("The sealed validation record is read only; its scores "
            "stand.</span>") in form
    assert form.count('class="tipbtn"') == 1        # the reason's "?" alone
    assert ui_retro._rescore_refusal(seal / SEASON, SEASON) == (
        "the sealed validation record is read only; its scores stand", False)
    # every other refusal, from the same rule
    monkeypatch.setattr(ui_retro_prep, "_job_running", lambda r: True)
    assert ui_retro._rescore_refusal(root, SEASON) == (
        f"{SEASON} is being scored now; its page shows the progress", False)
    empty = tmp_path / "empty" / SEASON
    empty.mkdir(parents=True)
    assert ui_retro._rescore_refusal(empty, SEASON) == (
        f"{SEASON} has no completed weeks", True)
    # an archived run, by its archive id
    assert ui_retro._rescore_refusal(root, SEASON, "20980101T000000Z") == (
        "an archived run is scored again when its page is opened after the "
        "truth data moved", False)
    monkeypatch.setattr(ui_retro_prep, "_being_removed", lambda r: True)
    assert ui_retro._rescore_refusal(root, SEASON) == (
        "the run is being deleted or moved", True)


def test_the_page_joins_a_rescore_that_is_still_working(tmp_path, _stubbed,
                                                        _routed, monkeypatch):
    """Opened while a rescore runs, the page shows its progress rather than
    the scores it is replacing, and starts nothing of its own."""
    _mk_tree(_routed)
    client.get(f"/retro/{SEASON}")          # scored and cached
    hold, forces = threading.Event(), []

    def _slow(root, season, phase_cb=None, force=False, count_cb=None):
        forces.append(force)
        if phase_cb:
            phase_cb("scoring cells")
        hold.wait(10)
        return {"total": 0.0}

    monkeypatch.setattr(retro, "finalize_season", _slow)
    monkeypatch.setattr(ui_retro, "_RESULTS_GRACE_S", 0.05)
    try:
        r = client.post(f"/retro/{SEASON}/rescore")      # followed
        assert "preparing results" in r.text
        assert "Scoring each week&#39;s forecasts" in r.text
        assert forces == [True]
    finally:
        hold.set()


def test_a_rescore_refuses_what_it_may_not_score(tmp_path, _stubbed, _routed,
                                                 monkeypatch):
    """A malformed id, the read-only sealed record and a cross-site POST
    start nothing; each refusal says why."""
    from app.ui import state as ui_state
    started = []
    monkeypatch.setattr(ui_retro_prep, "_ensure_results_job",
                        lambda *a, **k: started.append(1) or {})
    ui_state._status["flash"] = ""
    r = client.post("/retro/not-a-season/rescore", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/retro"
    assert "Not rescored: unrecognized season" in ui_state._status["flash"]
    # the sealed validation record: read only, its scores stand
    seal = tmp_path / "seal"
    _mk_tree(seal)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", seal)
    ui_state._status["flash"] = ""
    r = client.post(f"/retro/{SEASON}/rescore", follow_redirects=False)
    assert r.headers["location"] == f"/retro/{SEASON}"
    assert "sealed validation record is read only" in ui_state._status["flash"]
    # another site's page: the same-host guard refuses the POST outright
    r = client.post(f"/retro/{SEASON}/rescore",
                    headers={"Origin": "https://elsewhere.example"},
                    follow_redirects=False)
    assert r.status_code == 403
    assert started == []
    ui_state._status["flash"] = ""


def test_week_map_cards_cache_on_disk_and_are_reused(tmp_path, _stubbed,
                                                     _routed):
    """Weekly map cards cache under playback_cache/map_cards/ keyed by the
    samples mtime (no ~140 MB re-parse per view), invisible to the report
    freshness glob (playback_cache/*.json)."""
    import os
    root = _mk_tree(_routed)
    cards = ui_retro_prep._week_map_cards(root, W1)
    assert cards["39"]["name"] == "Ohio" and cards["39"]["probs"]
    cf = root / "playback_cache" / "map_cards" / f"{W1}.json"
    assert cf.is_file()
    # served from the cache while the mtime stands: a re-parse would raise
    sp = root / "weeks" / W1 / "samples.json"
    st = sp.stat()
    sp.write_text("not json")
    os.utime(sp, (st.st_atime, st.st_mtime))
    again = ui_retro_prep._week_map_cards(root, W1)
    assert again["39"]["probs"] == cards["39"]["probs"]
    # a changed mtime invalidates; the corrupt file then raises (honest)
    os.utime(sp, (st.st_atime + 60, st.st_mtime + 60))
    with pytest.raises(Exception):
        ui_retro_prep._week_map_cards(root, W1)
    # warming map cards must not trigger a rebuild of the 25 MB export
    from app.core import report_season
    newest0 = report_season._newest_input(root)
    ui_retro_prep._week_map_cards(root, W2)
    assert report_season._newest_input(root) == newest0


# --------------------------------- the warm: every week's map cards, once

W3 = "2098-01-17"


def _warmed_job(root: Path, monkeypatch, settle=None):
    """The job for `root`, run to its end with the warm on."""
    monkeypatch.setattr(ui_retro_prep, "_WARM_MAP_CARDS", True)
    if settle is not None:
        monkeypatch.setattr(ui_retro_prep, "_WARM_SETTLE_S", settle)
    job = ui_retro_prep._ensure_results_job(root, SEASON)
    assert job["done"].wait(30)
    assert job["warm"].wait(30)
    assert not job["error"], job["error"]
    return job


def _cards_on_disk(root: Path) -> set:
    return {p.stem for p in (root / "playback_cache" / "map_cards")
            .glob("*.json")}


def test_the_job_warms_every_weeks_map_cards(tmp_path, _stubbed, _routed,
                                             monkeypatch):
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    order = []
    real = ui_retro_prep._compute_map_cards
    monkeypatch.setattr(ui_retro_prep, "_compute_map_cards",
                        lambda r, wk, *a: order.append(wk) or real(r, wk, *a))
    _warmed_job(root, monkeypatch)
    assert _cards_on_disk(root) == {W1, W2, W3}
    # the default view's week first (before done), then newest first
    assert order == [W3, W2, W1]
    # each cached payload equals a fresh computation
    for wk in (W1, W2, W3):
        cached = ui_retro_prep._week_map_cards_by_model(root, wk)
        cf = root / "playback_cache" / "map_cards" / f"{wk}.json"
        cf.unlink()
        fresh = ui_retro_prep._week_map_cards_by_model(root, wk)
        assert json.dumps(cached, sort_keys=True) == \
            json.dumps(fresh, sort_keys=True)
        assert fresh                       # a real map, not an empty one
    # the warm makes the export look no newer
    from app.core import report_season
    newest = report_season._newest_input(root)
    _warmed_job(root, monkeypatch)
    assert report_season._newest_input(root) == newest


def test_the_warm_skips_weeks_already_warm(tmp_path, _stubbed, _routed,
                                           monkeypatch):
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    _warmed_job(root, monkeypatch)
    computed = []
    monkeypatch.setattr(ui_retro_prep, "_compute_map_cards",
                        lambda *a: computed.append(a[1]) or {})
    job = _warmed_job(root, monkeypatch)
    assert computed == [] and job["warm"].is_set()


@pytest.mark.parametrize("busy", ["forecast", "sandbox fit",
                                  "sandbox experiment"])
def test_the_warm_stops_for_a_run(tmp_path, _stubbed, _routed, monkeypatch,
                                  busy):
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    st = ui_retro_prep.state
    status, key = {"forecast": (st._status, "running"),
                   "sandbox fit": (st._sandbox_status, "running"),
                   "sandbox experiment": (st._sandbox_status, "experiment"),
                   }[busy]
    monkeypatch.setitem(status, key, "busy")
    _warmed_job(root, monkeypatch)
    assert _cards_on_disk(root) == {W3}          # the default view's alone


def test_the_warm_stops_for_another_seasons_replay(tmp_path, _stubbed,
                                                   _routed, monkeypatch):
    """A replay of another season holds the engine: the warm leaves the
    machine to it (the default view's week is already cached)."""
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    monkeypatch.setitem(ui_retro_seasons._retro_status, "2097-98", "running")
    _warmed_job(root, monkeypatch)
    assert _cards_on_disk(root) == {W3}


def test_the_warm_waits_out_its_own_replay_and_stops_for_another(
        tmp_path, _stubbed, _routed, monkeypatch):
    """The season worker's own finalize: the season reads "running" until
    the worker records the job, then the warm goes on. A replay that keeps
    the season stops it."""
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    monkeypatch.setitem(ui_retro_seasons._retro_status, SEASON, "running")
    threading.Timer(0.3, ui_retro_seasons._retro_status.__setitem__,
                    (SEASON, "done")).start()
    _warmed_job(root, monkeypatch, settle=10.0)
    assert _cards_on_disk(root) == {W1, W2, W3}

    root2 = _mk_tree(tmp_path / "other", weeks=(W1, W2, W3))
    monkeypatch.setitem(ui_retro_seasons._retro_status, SEASON, "running")
    _warmed_job(root2, monkeypatch, settle=0.3)
    assert _cards_on_disk(root2) == {W3}


def test_the_warm_stops_when_a_newer_job_claims_the_root(
        tmp_path, _stubbed, _routed, monkeypatch):
    root = _mk_tree(_routed, weeks=(W1, W2, W3))
    newer = {"done": threading.Event(), "warm": threading.Event()}
    real = ui_retro_prep._compute_map_cards

    def claim_then_compute(r, wk, *a):
        out = real(r, wk, *a)
        if wk == W2:      # the warm's first week: a newer job takes over
            ui_retro_prep._results_jobs[str(root)] = newer
        return out
    monkeypatch.setattr(ui_retro_prep, "_compute_map_cards",
                        claim_then_compute)
    monkeypatch.setattr(ui_retro_prep, "_WARM_MAP_CARDS", True)
    job = ui_retro_prep._ensure_results_job(root, SEASON)
    assert job["done"].wait(30) and job["warm"].wait(30)
    assert _cards_on_disk(root) == {W2, W3}


def test_one_computation_per_week_at_a_time(tmp_path, _stubbed,
                                            monkeypatch):
    """The warm, a mapswap and the season export asking for one week at
    once read its samples once; the others wait and read the cache."""
    root = _mk_tree(tmp_path)
    reads = []
    real = retro.read_samples

    def slow(fp):
        reads.append(fp)
        time.sleep(0.3)
        return real(fp)
    monkeypatch.setattr(retro, "read_samples", slow)
    got, go = [], threading.Barrier(4)

    def ask():
        go.wait(5)
        got.append(ui_retro_prep._week_map_cards_by_model(root, W1))
    threads = [threading.Thread(target=ask) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert len(got) == 4 and all(g == got[0] for g in got) and got[0]
    assert len(reads) == 1
    assert ui_retro_prep._MAP_CARD_LOCKS == {}      # nothing left held


def test_map_cards_never_recreate_a_deleted_tree(tmp_path, _stubbed,
                                                 monkeypatch):
    import shutil
    root = _mk_tree(tmp_path)
    real = retro.read_samples

    def then_gone(fp):
        out = real(fp)
        shutil.rmtree(root)          # discarded while the week computed
        return out
    monkeypatch.setattr(retro, "read_samples", then_gone)
    assert ui_retro_prep._week_map_cards_by_model(root, W1)
    assert not root.exists()


# ----------------------------------------- the export carries the aggregate

def test_season_report_carries_the_us_aggregate_with_the_honest_label(
        tmp_path, _stubbed, monkeypatch):
    from app.core import report_season
    root = _mk_tree(tmp_path)
    retro.finalize_season(root, SEASON)
    html = report_season.build_season_report(root, SEASON).read_text()
    # the verdict tile, wearing the independence label
    assert "US (aggregated)" in html
    assert "aggregated from state forecasts" in html
    assert "states treated as independent" in html
    # the leading table row, in the console's own distinct class
    assert '<tr class="usagg" data-name="US (aggregated)"' in html
    # the construction stated in full in the row's tip
    assert "not a fitted national forecast" in html
    assert "vincentized" not in html               # no blend since 2026-09-22
    assert "aligned by draw index" in html
    # still self-contained
    assert "<script src" not in html


def test_unscored_report_states_the_aggregate_absence_never_invents_it(
        tmp_path, _stubbed, monkeypatch):
    """A season that cannot be scored (no settled truth): the export
    invents no aggregate, and says why there are no scores, as the page
    does."""
    from app.core import report_season, scoring
    root = _mk_tree(tmp_path)                # weeks, never scored
    monkeypatch.setattr(scoring, "load_truth", lambda: ({}, {}))
    monkeypatch.setattr(playback, "load_truth", lambda: ({}, {}))
    html = report_season.build_season_report(root, SEASON).read_text()
    assert "<h2>US (aggregated)" not in html
    assert '<tr class="usagg"' not in html
    assert "not a fitted national forecast" not in html
    assert "No scoreable weeks yet" in html or "Scoring failed" in html


def test_export_freshness_covers_the_aggregate_cache(tmp_path, _stubbed,
                                                     monkeypatch):
    """A report older than the aggregate cache rebuilds once the cache lands:
    playback_cache/*.json is part of _newest_input."""
    import os
    from app.core import report_season
    root = _mk_tree(tmp_path)
    p = report_season.build_season_report(root, SEASON)
    # the stand-in passes the builder's content test (its marker), so only
    # mtime matters
    sentinel = "sentinel " + report_season._report_marker(
        "", report_season.names_for_root(root))
    p.write_text(sentinel)
    future = p.stat().st_mtime + 60
    os.utime(p, (future, future))
    assert report_season.build_season_report(root, SEASON).read_text() \
        == sentinel                          # fresh: reused
    retro.finalize_season(root, SEASON)
    cf = root / "playback_cache" / "us_aggregate.json"
    os.utime(cf, (future + 60, future + 60))
    html = report_season.build_season_report(root, SEASON).read_text()
    assert html != sentinel and "US (aggregated)" in html


# --------------------------------------------------- startup: lazy and warm

def test_cli_import_stays_light():
    """Importing flubnf.cli loads neither pandas nor scipy."""
    code = ("import sys; import flubnf.cli; "
            "sys.exit(2 if 'pandas' in sys.modules else "
            "3 if 'scipy' in sys.modules else 0)")
    r = subprocess.run([sys.executable, "-c", code],
                       cwd=str(Path(__file__).resolve().parents[2]),
                       capture_output=True, timeout=120)
    assert r.returncode == 0, r.stderr.decode()[-400:]


def test_versions_resolve_off_the_import_path_and_fill_in():
    # the dict exists at import with every key, resolved or pending
    assert set(ui_versions._VERSION_KEYS) <= set(srv.VERSIONS)
    r = client.get("/api/versions").json()
    assert set(ui_versions._VERSION_KEYS) <= set(r["versions"])
    assert isinstance(r["resolved"], bool)
    # the shell carries the fill-in: spans on home, the poller in the base
    html = client.get("/").text
    assert 'data-vkey="pybnf"' in html
    assert "/api/versions" in html


def test_server_import_does_not_block_on_the_engine_probe(tmp_path):
    """Server import completes promptly even with the engine python hanging:
    the version probe runs on a background thread."""
    stub = tmp_path / "python"
    stub.write_text("#!/bin/sh\nsleep 30\n")
    stub.chmod(0o755)
    code = ("import time; t0=time.perf_counter(); import app.ui.server; "
            "print('%.1f' % (time.perf_counter()-t0))")
    r = subprocess.run([sys.executable, "-c", code],
                       cwd=str(Path(__file__).resolve().parents[2]),
                       capture_output=True, text=True, timeout=60,
                       env={**__import__('os').environ,
                            "FLUBNF_PY_ENGINE": str(stub)})
    assert r.returncode == 0, r.stderr[-400:]
    assert float(r.stdout.strip().splitlines()[-1]) < 15.0


# --------------------------------------------------- the fluid type ceilings

def _clamp_px(css_text, token, width_px, root_px=16.0):
    m = re.search(re.escape(token)
                  + r":clamp\(([\d.]+)rem,([\d.]+)rem \+ ([\d.]+)vw,"
                  r"([\d.]+)rem\)", css_text)
    assert m, token
    lo, anchor, slope, hi = (float(g) for g in m.groups())
    v = anchor * root_px + slope / 100.0 * width_px
    return max(lo * root_px, min(v, hi * root_px))


def test_type_keeps_growing_past_1800_and_900_is_unchanged():
    css = (Path(__file__).resolve().parents[1]
           / "ui" / "static" / "nau.css").read_text()
    for tok, at900 in (("--fs-body", 14.63), ("--fs-h2", 13.32),
                       ("--fs-hint", 13.64), ("--fs-table", 13.96),
                       ("--fs-sub", 15.8), ("--fs-h1", 23.0)):
        a = _clamp_px(css, tok, 1280)
        b = _clamp_px(css, tok, 1800)
        c = _clamp_px(css, tok, 2200)
        assert a < b < c, (tok, a, b, c)     # monotone growth, no dead cap
        # 900px identical to the pre-change scale (anchor and slope frozen)
        assert abs(_clamp_px(css, tok, 900) - at900) < 0.05, tok
    # the text-size slider still multiplies: the rem anchor scales with root
    assert _clamp_px(css, "--fs-body", 2200, root_px=18.4) > \
        _clamp_px(css, "--fs-body", 2200, root_px=16.0)
