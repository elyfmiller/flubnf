"""Did every jurisdiction report the newest week? (app/core/reported.py)

The check reads the file a real-time run reads (observed_source), sorts
each gap as no row, blank value, a newest week reading 0 or a collapsed
one, and says what a run does with an unreported week by running the
Groundhog's own walk. Shown on the Data tab's hub card, in the Update data
message, and under the Forecast tab's anchor line, where the zeros and
collapses get the Data issues box. Hub-free: each test builds a tiny hub
in tmp_path.
"""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.data as data                                 # noqa: E402
from app.core import reported                                # noqa: E402
from app.core.engines import analogue as AE                  # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import shared as ui_shared                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import data as ui_data                    # noqa: E402

client = TestClient(srv.app)

#: Saturdays, oldest first; the last is the newest week
WEEKS = ["2098-09-06", "2098-09-13", "2098-09-20", "2098-09-27",
         "2098-10-04", "2098-10-11"]
NEW = WEEKS[-1]
LOCS = [("US", "US"), ("31", "Nebraska"), ("39", "Ohio"), ("49", "Utah"),
        ("56", "Wyoming")]


def _hub(root: Path, monkeypatch, newest=None, drop_weeks=None,
         vintages=()):
    """A hub whose live file holds WEEKS for LOCS at 40 admissions a week;
    `newest` overrides a location's newest-week cell ({name: "" | "0" |
    None (no row)}) and `drop_weeks` removes a location's older rows."""
    newest = newest or {}
    drop_weeks = drop_weeks or {}
    (root / "target-data").mkdir(parents=True, exist_ok=True)
    arch = root / "auxiliary-data" / "target-data-archive"
    arch.mkdir(parents=True, exist_ok=True)
    (root / "auxiliary-data" / "locations.csv").write_text(
        "location,location_name\n"
        + "".join(f"{f},{n}\n" for f, n in LOCS))
    rows = ["date,location,location_name,value,weekly_rate"]
    for w in WEEKS:
        for f, n in LOCS:
            if w in drop_weeks.get(n, ()):
                continue
            v = "40"
            if w == NEW and n in newest:
                if newest[n] is None:
                    continue
                v = newest[n]
            rows.append(f"{w},{f},{n},{v},1.0")
    (root / data.LIVE_TARGET).write_text("\n".join(rows) + "\n")
    for v in vintages:
        (arch / f"target-hospital-admissions_{v}.csv").write_text(
            "\n".join(r for r in rows if r[:10] <= v or r[0] == "d") + "\n")
    monkeypatch.setattr(data, "HUB", root)
    monkeypatch.setattr(data, "ARCHIVE", arch)
    monkeypatch.setattr(AE, "LOCATIONS", root / "auxiliary-data" / "locations.csv")
    ui_shared._invalidate_scans()
    return root


@pytest.fixture(autouse=True)
def _isolated():
    status_before, form_before = dict(ui_state._status), dict(ui_state._last_form)
    yield
    ui_state._status.clear(); ui_state._status.update(status_before)
    ui_state._last_form.clear(); ui_state._last_form.update(form_before)
    ui_shared._invalidate_scans()


# --- the completeness function ------------------------------------------------

def test_every_location_reported(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch)
    r = reported.check()
    assert r.complete and r.kind == "live" and r.week == NEW
    assert r.expected == len(LOCS)
    # the hub's locations, US among them: "locations", never
    # "jurisdictions" (52 of those; bug hunt G35, UI-15, review of #97)
    assert r.line() == f"All {len(LOCS)} locations reported for week {NEW}"
    assert "jurisdiction" not in r.line()
    assert r.short() == f"All {len(LOCS)} reported"


def test_no_row_and_blank_are_told_apart_and_forecast_from_the_week_before(
        tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Nebraska": None, "Utah": ""})
    r = reported.check()
    got = {g.location: (g.reason, g.action, g.from_week) for g in r.gaps}
    assert got == {"Nebraska": ("no row", "forecast", WEEKS[-2]),
                   "Utah": ("blank", "forecast", WEEKS[-2])}
    # the line counts; the names are in the tip (details)
    assert r.line() == f"3 of {len(LOCS)} reported · 2 not reported"
    assert r.short() == f"3 of {len(LOCS)} reported · 2 not reported"
    assert r.details()[:2] == [
        f"Not reported: Nebraska. Forecast from {WEEKS[-2]}.",
        f"Blank value: Utah. Forecast from {WEEKS[-2]}."]
    assert r.details()[2].startswith("Each is chosen per state in Data issues")


def test_a_location_beyond_the_anchor_lag_is_skipped(tmp_path, monkeypatch):
    # Wyoming's newest reported week is MAX_ANCHOR_LAG + 1 weeks unreported
    gone = WEEKS[-(AE.MAX_ANCHOR_LAG + 1):]
    _hub(tmp_path / "hub", monkeypatch, drop_weeks={"Wyoming": gone})
    r = reported.check()
    (g,) = r.gaps
    assert (g.location, g.reason, g.action) == ("Wyoming", "no row", "skip")
    last = WEEKS[-(AE.MAX_ANCHOR_LAG + 2)]
    assert last in g.why and f"more than {AE.MAX_ANCHOR_LAG} unreported" in g.why
    assert r.line() == f"4 of {len(LOCS)} reported · 1 not reported"
    assert r.details()[0].startswith("Not reported: Wyoming. Skipped: its newest")
    assert reported.recommend(g) == ("carry", g.why)
    # at exactly MAX_ANCHOR_LAG unreported weeks it still forecasts
    _hub(tmp_path / "hub2", monkeypatch,
         drop_weeks={"Wyoming": WEEKS[-AE.MAX_ANCHOR_LAG:]})
    (g,) = reported.check().gaps
    assert (g.action, g.from_week) == ("forecast",
                                       WEEKS[-(AE.MAX_ANCHOR_LAG + 1)])


def test_a_zero_is_flagged_and_worded_by_consequence(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    r = reported.check()
    (g,) = r.gaps
    assert (g.location, g.reason, g.prev) == ("Ohio", "zero", 40.0)
    assert g.action == "no_groundhog"
    # the week is complete (every jurisdiction has a value), not clean
    assert r.complete and not r.clean
    assert g.what() == "reads 0 after 40, 40, 40"
    assert g.flag() == "0 after 40, 40, 40"
    assert r.line() == f"All {len(LOCS)} reported · 1 reads 0"
    assert r.short() == f"All {len(LOCS)} reported · 1 reads 0"
    # the choice by the Forecast tab's name for it (G27, DA-15)
    assert r.details()[0] == ("0 after 40, 40, 40: Ohio. Recommended: both "
                              "from the week before (looks like a missed "
                              "report).")
    assert reported.ZERO_FACT in r.details()
    # the setting treats it as missing: the run forecasts from the week before
    (g,) = reported.check("missing").gaps
    assert (g.action, g.from_week) == ("forecast", WEEKS[-2])


def test_a_zero_after_small_weeks_is_flagged_too_and_worded_so(
        tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    live = root / data.LIVE_TARGET
    text = live.read_text()
    for w, v in zip(WEEKS[-4:-1], ("1", "4", "2")):
        text = text.replace(f"{w},39,Ohio,40", f"{w},39,Ohio,{v}")
    live.write_text(text)
    r = reported.check()
    (g,) = r.gaps
    assert g.reason == "zero" and g.what() == "reads 0, recent weeks 1-4"
    assert g.flag() == "0 after 2, 4, 1"
    assert g.zeros == 1 and g.can_set_aside
    assert g.aside == [(NEW, 0.0)] and g.last_positive == (WEEKS[-2], 2.0)
    assert reported.recommend(g) == ("level", "small counts; level scored best on such weeks")
    # a longer run of zeros names the last positive week; no set-aside
    text = text.replace(f"{WEEKS[-2]},39,Ohio,2", f"{WEEKS[-2]},39,Ohio,0")
    text = text.replace(f"{WEEKS[-3]},39,Ohio,4", f"{WEEKS[-3]},39,Ohio,0")
    live.write_text(text)
    (g,) = reported.check().gaps
    assert g.what() == f"reads 0 for 3 weeks (last 1 on {WEEKS[-4]})"
    assert g.flag() == "0 for 3 wk"
    assert g.zeros == 3 and not g.can_set_aside
    assert reported.recommend(g) == ("level", "0 for 3 weeks; level falls back to a Poisson floor")


def test_a_collapsed_week_is_flagged(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "5"})
    r = reported.check()
    (g,) = r.gaps
    assert (g.location, g.reason, g.prev) == ("Ohio", "collapsed", 40.0)
    assert g.what() == "reads 5 after 40" and g.can_set_aside
    assert g.flag() == "5 after 40"
    assert r.complete and not r.clean
    assert r.line() == f"All {len(LOCS)} reported · 1 collapsed"
    assert r.short() == f"All {len(LOCS)} reported · 1 collapsed"
    assert r.details()[0] == ("5 after 40: Ohio. Recommended: both from "
                              "the week before (looks like a partial "
                              "report).")
    assert reported.COLLAPSED_FACT in r.details()
    # a moderate drop is not a collapse (a fifth of the week before)
    _hub(tmp_path / "hub2", monkeypatch, newest={"Ohio": "8"})
    assert reported.check().clean and not reported.check().collapsed


def test_a_fall_is_listed_apart_and_leaves_the_week_clean(
        tmp_path, monkeypatch):
    """A newest week under 0.8 of the one before, not collapsed: a row of
    its own, kept by default, and no gap."""
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Ohio": "31", "Utah": "32", "Wyoming": "8"})
    r = reported.check()
    assert r.clean and r.line() == \
        f"All {len(LOCS)} locations reported for week {NEW}"
    # 32 is 0.8 of 40 and 8 a fifth: neither end is a fall below the line
    # or a collapse
    assert [(g.location, g.reason, g.flag()) for g in r.fell] == [
        ("Ohio", "fell", "31 after 40"), ("Wyoming", "fell", "8 after 40")]
    rows = reported.box_rows(r)
    assert [x["issue"] for x in rows] == ["fell", "fell"]
    md = WEEKS[-2][5:]
    # the steepest fall first
    assert [x["name"] for x in rows] == ["Wyoming", "Ohio"]
    assert rows[1]["options"] == [("keep", "Keep 31"),
                                  ("set_aside", f"Both from {md}"),
                                  ("omit", "Leave out")]
    assert rows[1]["rec"] == "keep" and rows[1]["rules"] == []
    assert rows[1]["aside"] == [[NEW, 31.0]]


def test_a_fall_from_a_small_week_is_not_listed(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    live = root / data.LIVE_TARGET
    text = live.read_text()
    for before, new, listed in (("10", "7", ["Ohio"]), ("9", "4", [])):
        live.write_text(text.replace(f"{WEEKS[-2]},39,Ohio,40",
                                     f"{WEEKS[-2]},39,Ohio,{before}")
                        .replace(f"{NEW},39,Ohio,40", f"{NEW},39,Ohio,{new}"))
        ui_shared._invalidate_scans()
        reported._check_cached.cache_clear()
        assert [g.location for g in reported.check().fell] == listed


def test_a_newest_week_is_compared_with_the_last_reported_one(
        tmp_path, monkeypatch):
    """The engines' "Collapsed newest week" setting compares two reported
    weeks, whatever lies between them; so does the box."""
    from app.core import missing as MS
    _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "5"},
         drop_weeks={"Ohio": (WEEKS[-2],)})
    (g,) = reported.check().gaps
    assert (g.reason, g.prev, g.flag()) == ("collapsed", 40.0, "5 after 40")
    assert MS.tail_flags([v for _, v in g.reported],
                         {"data.partial_week": "missing"})
    assert reported.covering_rules(g) == ["data.partial_week"]


def test_the_box_judges_the_weeks_the_run_uses(tmp_path, monkeypatch):
    """The run's trims drop a state's newest weeks before anything is
    judged, and the walk names the week it then forecasts from."""
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Ohio": "0", "Utah": "5", "Nebraska": None, "Wyoming": "31"})
    r = reported.check()
    assert {g.location: g.reason for g in r.gaps + r.fell} == {
        "Nebraska": "no row", "Ohio": "zero", "Utah": "collapsed",
        "Wyoming": "fell"}
    assert {g.location: g.from_week for g in r.gaps}["Nebraska"] == WEEKS[-2]
    # one week dropped: the newest reported weeks of the others go, and
    # Nebraska's walk starts a week earlier
    r = reported.check(weeks_to_drop=1)
    (g,) = r.gaps
    assert (g.location, g.from_week) == ("Nebraska", WEEKS[-3])
    assert r.fell == []
    # the same-day rule drops only a week that is there
    r = reported.check(drop_same_day=True)
    (g,) = r.gaps
    assert (g.location, g.from_week) == ("Nebraska", WEEKS[-2])
    assert g.reported[-1][0] == WEEKS[-2]
    # every reported week dropped: no week to judge, and no fault
    assert [g.location for g in reported.check(weeks_to_drop=6).gaps] == [
        "Nebraska"]


def test_a_zero_left_after_the_trims_is_judged_there(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    live = root / data.LIVE_TARGET
    live.write_text(live.read_text().replace(f"{WEEKS[-2]},39,Ohio,40",
                                             f"{WEEKS[-2]},39,Ohio,0"))
    (g,) = reported.check().gaps
    assert (g.flag(), g.from_week) == ("0, 0 after 40, 40", NEW)
    for trim in ({"drop_same_day": True}, {"weeks_to_drop": 1}):
        (g,) = reported.check(**trim).gaps
        assert (g.flag(), g.from_week) == ("0 after 40, 40, 40", WEEKS[-2])


def test_the_walk_takes_the_collapsed_week_setting_too(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": None})
    live = root / data.LIVE_TARGET
    live.write_text(live.read_text().replace(f"{WEEKS[-2]},39,Ohio,40",
                                             f"{WEEKS[-2]},39,Ohio,5"))
    (g,) = reported.check().gaps
    assert g.from_week == WEEKS[-2]
    (g,) = reported.check(partial_rule="missing").gaps
    assert g.from_week == WEEKS[-3]


def test_the_box_rows_offer_each_state_its_choices(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Ohio": "0", "Utah": "5", "Nebraska": None})
    rows = {r["name"]: r for r in reported.box_rows(reported.check())}
    ohio = rows["Ohio"]
    assert ohio["issue"] == "zero" and ohio["default"] == ""
    assert [v for v, _ in ohio["options"]] == list(reported.MS.ZERO_CHOICES)
    labels = dict(ohio["options"])
    md = WEEKS[-2][5:]                              # MM-DD
    assert labels == {"abstain": "No forecast", "level": "Level",
                      "extend": f"Extend 40 from {md}", "blend": "Blend",
                      "set_aside": f"Both from {md}", "omit": "Leave out"}
    assert ohio["aside"] == [[NEW, 0.0]]
    assert ohio["flag"] == "0 after 40, 40, 40"
    assert (ohio["rec"], ohio["why"]) == (
        "set_aside", "0 after 40, 40, 40 looks like a missed report")
    assert ohio["hint"] == ohio["why"]
    utah = rows["Utah"]
    assert utah["issue"] == "collapsed" and utah["default"] == "keep"
    assert utah["options"] == [("keep", "Keep 5"), ("set_aside", f"Both from {md}"),
                               ("omit", "Leave out")]
    assert utah["rec"] == "set_aside" and utah["flag"] == "5 after 40"
    neb = rows["Nebraska"]
    assert neb["issue"] == "no row" and neb["default"] == "carry"
    assert neb["options"] == [("carry", f"From {md}"), ("omit", "Leave out")]
    assert neb["rec"] == "carry" and neb["flag"] == "not reported"
    assert neb["hint"] == f"forecast from {WEEKS[-2]}"


def test_a_state_too_old_for_both_models_is_said_to_be_skipped(
        tmp_path, monkeypatch):
    """FC-26: Wyoming's newest reported week is past the walk's lag, so
    both models skip it; its Data issues row says so, and the run page
    names no week the record does not have. Display only: what the run
    records is unchanged."""
    import app.core.runs as runs_mod
    from test_data_issues import _capture_run, _post
    gone = WEEKS[-(AE.MAX_ANCHOR_LAG + 1):]
    _hub(tmp_path / "hub", monkeypatch, newest={"Nebraska": None},
         drop_weeks={"Wyoming": gone})
    rep = reported.check()
    rows = {r["name"]: r for r in reported.box_rows(rep)}
    wy, neb = rows["Wyoming"], rows["Nebraska"]
    assert wy["flag"] == "not reported, skipped"
    assert wy["options"] == [("carry", reported.CARRY_SKIP_TEXT),
                             ("omit", "Leave out")]
    assert neb["flag"] == "not reported"          # forecast from the week before
    gap = {g.location: g for g in rep.gaps}["Wyoming"]
    assert (gap.what(), gap.flag()) == ("not reported", "not reported")
    # the Forecast tab's row
    ui_state._last_form.clear()
    ui_state._last_form.update({"forecast_date": NEW, "locations": ["all"],
                                "engine": "all"})
    page = client.get("/forecast").text
    box = page[page.index('id="data-issues"'):page.index("</fieldset>")]
    assert '<span class="di-flag" id="di-flag-56">not reported, skipped</span>' in box
    assert '<span class="di-flag" id="di-flag-31">not reported</span>' in box
    # the record a run keeps, then the run page's words for it
    started = _capture_run(monkeypatch)
    _post({"gap.56": "carry", "gap.31": "carry"})
    st = started[-1].extra["data_choices"]["states"]
    assert {k: st["Wyoming"][k] for k in ("what", "choice", "from_week")} == {
        "what": "not reported", "choice": "carry", "from_week": ""}
    assert reported.choice_text(st["Wyoming"]) == "skipped"
    assert reported.choice_text(st["Nebraska"]) == f"from {WEEKS[-2][5:]}"
    tip = runs_mod.data_issues_row({}, started[-1].extra, {})[1]
    assert "Wyoming: not reported; skipped." in tip
    assert "last reported week" not in tip
    # a record from before the week was recorded keeps its general words
    assert reported.choice_text({"choice": "carry"}) == \
        "from the last reported week"


def _gap(reason, values, **kw):
    weeks = WEEKS[-len(values):]
    prev = values[-2] if len(values) >= 2 else None
    return reported.Gap("Ohio", reason, "39", prev=prev,
                        reported=list(zip(weeks, map(float, values))), **kw)


def test_the_recommendation_rule_branch_by_branch():
    rec = reported.recommend
    # a 0 after a week of ZERO_FLOOR or more: a missed report is likely
    assert rec(_gap("zero", [3, 24, 19, 0])) == (
        "set_aside", "0 after 19, 24, 3 looks like a missed report")
    assert rec(_gap("zero", [3, 24, 19, 0, 0])) == (
        "set_aside", "0, 0 after 19, 24 looks like a missed report")
    assert rec(_gap("zero", [1, 10, 0]))[0] == "set_aside"     # at the floor
    assert rec(_gap("zero", [1, 9, 0]))[0] == "level"          # under it
    # small counts: level scored best
    assert rec(_gap("zero", [1, 4, 2, 0])) == (
        "level", "small counts; level scored best on such weeks")
    assert rec(_gap("zero", [40, 1, 4, 2, 0])) == (      # only the 3 prior weeks count
        "level", "small counts; level scored best on such weeks")
    # a run of 3 or more (past MAX_CARRY): level, its Poisson floor
    assert rec(_gap("zero", [5, 6, 0, 0, 0])) == (
        "level", "0 for 3 weeks; level falls back to a Poisson floor")
    assert rec(_gap("zero", [0, 0])) == (
        "level", "0 for 2 weeks; level falls back to a Poisson floor")
    # a collapse: a partial report, unless the two weeks before already
    # fell by more than half each (a real drop)
    assert rec(_gap("collapsed", [190, 200, 194, 8])) == (
        "set_aside", "8 after 194 looks like a partial report")
    assert rec(_gap("collapsed", [100, 49, 24, 4])) == (
        "keep", "falling for 2 weeks; the drop may be real")
    assert rec(_gap("collapsed", [100, 80, 52, 9]))[0] == "set_aside"
    assert rec(_gap("collapsed", [49, 24, 4]))[0] == "set_aside"   # one fall known
    # not reported: the engines' own walk
    assert rec(_gap("no row", [40, 40], action="forecast", from_week=WEEKS[-2])) == (
        "carry", f"forecast from {WEEKS[-2]}")
    assert rec(_gap("blank", [40, 40], action="skip", why="no reported week in the data")) == (
        "carry", "no reported week in the data")


def test_the_check_reads_the_file_a_real_time_run_reads(tmp_path, monkeypatch):
    # the archive holds the newest week complete; the live file lacks Utah:
    # a real-time run reads the live file, so the check does too
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[NEW])
    live = root / data.LIVE_TARGET
    live.write_text("\n".join(l for l in live.read_text().splitlines()
                              if not l.startswith(f"{NEW},49,")) + "\n")
    assert data.observed_source(NEW, "realtime")[1] == "live"
    r = reported.check()
    assert r.kind == "live" and [g.location for g in r.gaps] == ["Utah"]


def test_no_hub_data_gives_no_report(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "HUB", tmp_path / "none")
    monkeypatch.setattr(data, "ARCHIVE", tmp_path / "none" / "a")
    assert reported.check() is None


def test_the_line_counts_and_the_tip_names_every_location(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Nebraska": None, "Ohio": None, "Utah": "0", "Wyoming": "5"})
    r = reported.check()
    assert r.line() == (f"3 of {len(LOCS)} reported · 2 not reported "
                        "· 1 reads 0 · 1 collapsed")
    assert r.details()[0] == f"Not reported: Nebraska, Ohio. Forecast from {WEEKS[-2]}."
    assert "Ohio" not in r.line() and "Nebraska" not in r.line()


# --- the three places ---------------------------------------------------------

def test_data_tab_card_shows_the_check(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch)
    page = client.get("/data").text
    assert 'id="newest-check"' in page
    # clean, the head says it all, beside the Data through week (no check
    # mark and no "?" repeating the line)
    assert (f'<span class="dt-newest-head">All {len(LOCS)} reported</span>'
            in page)
    assert 'data-complete="yes"' in page
    assert 'class="ncmark' not in page and 'aria-label="Complete"' not in page
    assert 'id="tip-newest-gaps"' not in page
    _hub(tmp_path / "hub2", monkeypatch, newest={"Nebraska": None})
    page = client.get("/data").text
    assert 'aria-label="Incomplete"' in page
    # the row: the mark is its one warning, the count follows the head in
    # quiet words, and the toggletip names each state and links to Data
    # issues on the Forecast tab (a tooltip could not hold the link)
    row = page.split('id="newest-check"')[1].split('id="tt-newest-gaps"')[0]
    assert row.count('class="ncmark warn"') == 1
    assert "uk-badge--warn" not in row
    assert ('· <span class="uk-badge uk-badge--neutral" data-state="neutral">'
            in row)
    assert '<span class="uk-badge-t">1 not reported</span>' in row
    assert f"4 of {len(LOCS)} reported" in row
    assert f"Not reported: Nebraska. Forecast from {WEEKS[-2]}." in page
    assert ('<a href="/forecast#data-issues">Data issues on the Forecast '
            'tab</a>') in page


def test_update_data_message_carries_the_check(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)

    def pull():                          # the new week arrives without Utah
        live = root / data.LIVE_TARGET
        live.write_text("\n".join(
            l for l in live.read_text().splitlines()
            if not l.startswith(f"{NEW},49,")) + "\n")
        return True, "Fast-forward"
    monkeypatch.setattr(data, "pull_hub", pull)
    # git confirms the clone is level: the file on disk is origin's and
    # HEAD is origin/main's commit (data.fresh_after_pull)
    monkeypatch.setattr(data, "_live_blob_stale", lambda: False)
    monkeypatch.setattr(data, "_head_is_origin", lambda: True)
    ui_state._status.pop("flash", None)
    client.post("/data/pull", follow_redirects=False)
    flash = ui_state._status.get("flash") or ""
    # counts in short clauses: the Data tab's card names the states
    assert flash == (f"Up to date · data through {NEW} · 1 value gone · "
                     "1 state not reported")
    assert "Utah" not in flash
    # a newest week reading 0 is one clause too, again a count
    ui_state._status.pop("flash", None)
    root = _hub(tmp_path / "hub2", monkeypatch, newest={"Ohio": "0"})
    for _n, sub in data.COMPARATORS:         # a missing comparator would lead
        (root / sub).mkdir(parents=True)
    monkeypatch.setattr(data, "pull_hub", lambda: (True, "Already up to date."))
    client.post("/data/pull", follow_redirects=False)
    flash = ui_state._status.get("flash") or ""
    assert flash == f"Up to date · data through {NEW} · 1 state reads 0"
    # the card still names them, with the pointer
    page = client.get("/data").text
    assert '<span class="uk-badge-t">1 reads 0</span>' in page
    assert "Ohio" in page


def test_forecast_tab_line_under_the_anchor(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch, newest={"Utah": ""})
    ui_state._last_form.clear()
    ui_state._last_form.update({"forecast_date": NEW, "locations": ["all"],
                                "engine": "all"})
    page = client.get("/forecast").text
    anchor = page.index('id="anchor-line"')
    check = page.index('id="newest-check"')
    assert anchor < check and page.index('id="vintage-pick"') > check
    tag = page[page.rindex("<p", 0, check):page.index(">", check)]
    assert "hidden" not in tag and f'data-week="{NEW}"' in tag
    assert f"{len(LOCS) - 1} of {len(LOCS)} reported" in page
    assert 'aria-label="Incomplete"' in page
    # an older anchor week: the line is there for the script, hidden
    ui_state._last_form.update({"forecast_date": WEEKS[-3]})
    page = client.get("/forecast").text
    check = page.index('id="newest-check"')
    assert " hidden" in page[page.rindex("<p", 0, check):page.index(">", check)]
    # the script follows the date
    assert "nc.hidden = a !== nc.dataset.week" in page


def test_forecast_tab_says_all_reported_in_words(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch)
    ui_state._last_form.clear()
    ui_state._last_form.update({"forecast_date": NEW, "locations": ["all"],
                                "engine": "all"})
    page = client.get("/forecast").text
    # a clean week is the head's words: no check mark repeats them, and
    # nothing follows them
    line = page.split('id="newest-check"')[1].split("</p>")[0]
    assert f'<span class="nc-head">All {len(LOCS)} reported</span>' in line
    assert 'data-complete="yes"' in line
    assert 'class="ncmark' not in line and "<svg" not in line
    assert "uk-badge" not in line


def test_forecast_setting_reaches_the_check(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    ui_state._last_form.clear()
    ui_state._last_form.update({"forecast_date": NEW, "locations": ["all"],
                                "engine": "all",
                                "knobs": {"data.trailing_zero": "missing"}})
    (g,) = ui_data._newest_report().gaps
    assert (g.action, g.from_week) == ("forecast", WEEKS[-2])
    page = client.get("/forecast").text
    # the mark, the head, then each count in quiet words (as the Data
    # tab's row): the mark is the line's one warning
    line = page.split('id="newest-check"')[1].split("</p>")[0]
    assert f'<span class="nc-head">All {len(LOCS)} reported</span>' in line
    assert '<span class="uk-badge-t">1 reads 0</span>' in line
    assert 'data-state="neutral"' in line and "uk-badge--warn" not in line
    assert line.count('class="ncmark warn"') == 1
    assert 'aria-label="Complete, with issues"' in line
    # the Data issues box under the line names Ohio: the line has no "?"
    # of its own (FC-26)
    assert 'id="tip-newest-gaps"' not in page
    assert '<label for="gap-39">Ohio</label>' in page
