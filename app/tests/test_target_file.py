"""Is the hub's target file whole? (app/core/target_file.py)

A file that repeats a location and week, holds a date that is not a Saturday
or a value that is not a number, or cannot be read is refused: by Update
data's message, the Data and Forecast tabs, the run form and the run itself.
Values the hub had reported and its newest file lacks, and a check that
itself fails, ask for a confirmation the run records. A whole file changes
nothing. Hub-free: each test builds a tiny hub in tmp_path.
"""
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.data as data                                 # noqa: E402
import app.core.runs as runs_mod                             # noqa: E402
from app.core import missing as MS                           # noqa: E402
from app.core import reported, target_file as TF             # noqa: E402
from app.core.engines import analogue as AE                  # noqa: E402
from app.core.runs import Ledger, RunSpec                    # noqa: E402
from flubnf.settings import load_locations                   # noqa: E402
from app.ui import pipeline as ui_pipeline                   # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import shared as ui_shared                       # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import data as ui_data                    # noqa: E402
from app.ui.routes import forecast as ui_forecast            # noqa: E402

from test_newest_reported import LOCS, NEW, WEEKS, _hub      # noqa: E402
from test_oracle_step import ASOF, console, hubfiles   # noqa: E402,F401

client = TestClient(srv.app)
HEAD = "date,location,location_name,value,weekly_rate\n"


@pytest.fixture(autouse=True)
def _isolated():
    status_before, form_before = dict(ui_state._status), dict(ui_state._last_form)
    ui_state._last_form.clear()
    ui_state._last_form.update({"forecast_date": NEW, "locations": ["all"],
                                "engine": "all"})
    for k in ("flash", "flash_kind", "flash_detail"):
        ui_state._status.pop(k, None)
    ui_state._status["running"] = None
    yield
    for kept, was in ((ui_state._status, status_before),
                      (ui_state._last_form, form_before)):
        kept.clear()
        kept.update(was)
    ui_shared._invalidate_scans()


def _live(root) -> Path:
    return root / data.LIVE_TARGET


def _edit(root, fn) -> None:
    """The live file's lines through `fn`, as Update data would leave it."""
    p = _live(root)
    p.write_text("\n".join(fn(p.read_text().splitlines())) + "\n")
    ui_shared._invalidate_scans()


def _started(monkeypatch):
    monkeypatch.setattr(ui_state, "data_mod", data)
    started = []
    monkeypatch.setattr(ui_pipeline, "_run_all",
                        lambda spec: started.append(spec))
    return started


def _post(**extra):
    ui_state._status["running"] = None
    ui_state._status.pop("flash", None)
    client.post("/run", data={"forecast_date": NEW, "locations": ["all"],
                              "engine": "analogue", **extra},
                follow_redirects=False)
    return ui_state._status.get("flash") or ""


# --- the file alone ------------------------------------------------------------------

def _file(tmp_path, body, head=HEAD) -> Path:
    p = tmp_path / "t.csv"
    p.write_text(head + body)
    TF._read.cache_clear()
    return p


def test_a_whole_file_is_read(tmp_path):
    for body in ("2098-10-04,39,Ohio,40,1\n2098-10-11,39,Ohio,41,1\n",
                 # blank and NA are weeks not reported, not faults
                 "2098-10-04,39,Ohio,40,1\n2098-10-11,39,Ohio,,\n",
                 "2098-10-04,39,Ohio,40,1\n2098-10-11,39,Ohio,NA,NA\n",
                 "2098-10-04,US,US,40.5,1\n2098-10-04,1,Alabama,0,1\n"):
        assert TF.refusal(_file(tmp_path, body)) == "", body
    # some archived files carry a row-number column
    p = _file(tmp_path, "1,2098-10-04,39,Ohio,40,1\n2,2098-10-11,39,Ohio,,1\n",
              head="X," + HEAD)
    assert TF.refusal(p) == ""
    assert TF.read(p).reported == {("2098-10-04", "39"): 40.0}


@pytest.mark.parametrize("body, words", [
    ("2098-10-04,39,Ohio,40,1\n2098-10-04,39,Ohio,40,1\n",
     "1 row repeats a location and week"),
    # the same week and place, another value and another spelling
    ("2098-10-04,01,Alabama,40,1\n2098-10-04,1,Alabama,55,1\n"
     "2098-10-04,1,Alabama,56,1\n", "2 rows repeat a location and week"),
    ("2098-10-05,39,Ohio,40,1\n",
     "1 row is not dated on a Saturday (2098-10-05)"),
    ("2098-10-04,39,Ohio,40,1\n,39,Ohio,40,1\nsoon,39,Ohio,40,1\n",
     "2 rows are not dated on a Saturday (no date)"),
    ("2098-10-04,39,Ohio,<40,1\n", "1 value is not a number ('<40'"),
    ("2098-10-04,39,Ohio,inf,1\n", "1 value is not a number ('inf'"),
    ("", "it has no rows"),
])
def test_each_fault_is_refused_and_named(tmp_path, body, words):
    assert words in TF.refusal(_file(tmp_path, body))


def test_a_file_that_cannot_be_read_is_refused(tmp_path):
    assert TF.refusal(tmp_path / "none.csv").startswith(
        "it could not be read (")
    # cut off inside a quoted name, and an empty file
    for body in ('date,location,value\n2098-10-04,39,"40\n', ""):
        assert TF.refusal(_file(tmp_path, body, head="")).startswith(
            "it could not be read ("), body
    assert TF.refusal(_file(tmp_path, "1,2\n", head="date,value\n")) == \
        "it has no location column"


def test_a_file_is_judged_again_only_when_it_changes(tmp_path, monkeypatch):
    p = _file(tmp_path, "2098-10-04,39,Ohio,40,1\n")
    judged = []
    real = TF._judge
    monkeypatch.setattr(TF, "_judge", lambda q: judged.append(q) or real(q))
    assert TF.refusal(p) == TF.refusal(p) == "" and len(judged) == 1
    p.write_text(HEAD + "2098-10-04,39,Ohio,40,1\n2098-10-04,39,Ohio,40,1\n")
    assert TF.refusal(p) and len(judged) == 2


def test_values_an_earlier_file_held_are_counted(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-3], WEEKS[-2]])
    assert TF.lost(_live(root), NEW) == (0, "")
    # a revised value is no loss; a blanked one and a missing row are
    _edit(root, lambda ls: [
        r.replace(",40,", ",55,") if r.startswith(f"{WEEKS[0]},39") else
        f"{WEEKS[1]},39,Ohio,," if r.startswith(f"{WEEKS[1]},39") else r
        for r in ls if not r.startswith(f"{WEEKS[2]},49")])
    assert TF.lost(_live(root), NEW) == (
        2, f"2 values the hub reported by {WEEKS[-2]} are missing from its "
           "newest file (Ohio, Utah)")
    # the week the archive does not hold yet is not compared
    _edit(root, lambda ls: [r for r in ls if not r.startswith(NEW)
                            or ",39," not in r])
    assert TF.lost(_live(root), NEW)[0] == 2
    # nothing older to compare with
    assert TF.lost(_live(root), WEEKS[0]) == (0, "")


def test_the_newest_earlier_file_is_the_one_compared(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch,
                vintages=[WEEKS[-3], WEEKS[-2], NEW])
    # a week only the newest earlier file holds; the archive's own copy of
    # the newest week lacks it too, and is no evidence against itself
    for f in (_live(root), data.vintage_path(NEW)):
        f = Path(f)
        f.write_text("\n".join(
            r for r in f.read_text().splitlines()
            if not r.startswith(f"{WEEKS[-2]},39")) + "\n")
    ui_shared._invalidate_scans()
    n, words = TF.lost(_live(root), NEW)
    assert n == 1 and f"reported by {WEEKS[-2]}" in words
    assert reported.check().lost == 1
    # an older week is a replay: its archived file is what was known then
    old = Path(data.vintage_path(WEEKS[-2]))
    old.write_text("\n".join(r for r in old.read_text().splitlines()
                             if not r.startswith(f"{WEEKS[0]},39")) + "\n")
    ui_shared._invalidate_scans()
    assert TF.lost(old, WEEKS[-2])[0] == 1
    assert reported.check(week=WEEKS[-2]).lost == 0


def test_an_earlier_file_no_run_may_read_is_passed_over(tmp_path,
                                                        monkeypatch):
    """The newest whole one is compared: a bad week in the archive hides no
    loss from the week after it."""
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-3], WEEKS[-2]])
    bad = Path(data.vintage_path(WEEKS[-2]))
    bad.write_text(bad.read_text() + bad.read_text().splitlines()[1] + "\n")
    assert TF.refusal(bad)
    _edit(root, lambda ls: [r for r in ls if not r.startswith(f"{WEEKS[0]},39")])
    n, words = TF.lost(_live(root), NEW)
    assert n == 1 and f"reported by {WEEKS[-3]}" in words
    # with no whole one there is nothing to compare
    Path(data.vintage_path(WEEKS[-3])).write_bytes(bad.read_bytes())
    ui_shared._invalidate_scans()
    assert TF.lost(_live(root), NEW) == (0, "")


def test_a_file_that_could_not_be_opened_is_tried_again(tmp_path, monkeypatch):
    p = _file(tmp_path, "2098-10-04,39,Ohio,40,1\n")
    real, held = TF.pd.read_csv, [True]
    def read_csv(*a, **k):
        if held:
            held.pop()
            raise PermissionError("in use")
        return real(*a, **k)
    monkeypatch.setattr(TF.pd, "read_csv", read_csv)
    assert TF.refusal(p) == "it could not be read (PermissionError: in use)"
    assert TF.refusal(p) == ""


def test_a_file_gone_since_it_was_found_is_no_data(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    _live(root).unlink()
    monkeypatch.setattr(data, "newest_week", lambda: NEW)
    monkeypatch.setattr(data, "observed_source",
                        lambda *a, **k: (_live(root), "live"))
    assert reported.check() is None


def test_a_tick_is_for_one_file_and_one_reason():
    marks = {TF.mark(f, w) for f in ("a", "b") for w in ("x", "y")}
    assert len(marks) == 4 and TF.mark("a", "x") in marks


# --- a file like the hub's of 2026-11-04 ----------------------------------------------

@pytest.fixture
def half_replaced(tmp_path, monkeypatch):
    """53 locations with 90 weeks: 17 of them repeat their last 42 or 43
    weeks (724 rows) and 12 others have no row for the newest week."""
    root = _hub(tmp_path / "hub", monkeypatch)
    from datetime import date, timedelta
    end = date.fromisoformat(NEW)
    weeks = [str(end - timedelta(days=7 * k)) for k in range(89, -1, -1)]
    t = load_locations()
    locs = sorted(zip(t.location.astype(str).str.zfill(2), t.location_name))
    assert len(locs) == 53 and locs[0] == ("01", "Alabama")
    (root / "auxiliary-data" / "locations.csv").write_text(
        "location,location_name\n" + "".join(f"{f},{n}\n" for f, n in locs))
    late = {f for f, _ in locs[20:32]}
    rows = [f"{w},{f},{n},40,1.0" for w in weeks for f, n in locs
            if not (w == NEW and f in late)]
    again = [r for k, (f, n) in enumerate(locs[:17])
             for r in [f"{w},{f},{n},41,1.0"
                       for w in weeks[-(43 if k < 10 else 42):]]]
    assert len(again) == 724
    _live(root).write_text(HEAD + "\n".join(rows + again) + "\n")
    ui_shared._invalidate_scans()
    return root


def test_the_file_of_november_4_is_refused_everywhere(half_replaced,
                                                      monkeypatch):
    r = reported.check()
    assert r.refused and r.week == NEW and r.gaps == [] and not r.clean
    assert r.error == ("724 rows repeat a location and week (Alabama, "
                       "Alaska, Arizona and 14 more)")
    words = f"The hub's target file cannot be used: {r.error}"
    assert r.line() == r.short() == r.problem == words
    assert r.details() == [f"No run can read it. {TF.ADVICE}"]
    # nothing to confirm: no run may read it
    assert r.confirm == ""
    for page in ("/data", "/forecast"):
        t = client.get(page).text.replace("&#39;", "'")
        assert words in t and 'aria-label="Not checked"' in t, page
        assert 'id="data-confirm"' not in t
    # what to do about it is the page's primary button
    assert '<button class="gold" id="hub-pull"' in client.get("/data").text
    started = _started(monkeypatch)
    assert _post() == f"Not run: the hub's target file cannot be used: {r.error}."
    assert ui_state._status["flash_detail"] == TF.ADVICE
    assert _post(**{"gap._confirm": "anything"}).startswith("Not run: the hub")
    assert started == []


def _pull(monkeypatch, change):
    monkeypatch.setattr(data, "pull_hub", lambda: (change(), (True, "Fast-forward"))[1])
    monkeypatch.setattr(data, "_live_blob_stale", lambda: False)
    monkeypatch.setattr(data, "_head_is_origin", lambda: True)
    ui_state._status.pop("flash", None)
    client.post("/data/pull", follow_redirects=False)
    return ui_state._status.get("flash") or "", ui_state._status.get("flash_kind")


def test_update_data_says_a_refused_file(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    # the repeats hold other values, as the hub's did
    flash, kind = _pull(monkeypatch, lambda: _edit(root, lambda ls: ls + [
        r.replace(",40,", ",41,") for r in ls if r[11:14] == "39,"]))
    assert flash.endswith("the hub's target file cannot be used: 6 rows "
                          "repeat a location and week (Ohio). Update data "
                          "again in a few minutes.")
    # its rows are not counted as changes, nor is the week called reported
    assert "revised" not in flash and "gone" not in flash
    assert kind == "warn"


def test_update_data_counts_the_values_gone(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-2]])
    # one row removed, one value blanked: neither is a revised value
    flash, kind = _pull(monkeypatch, lambda: _edit(root, lambda ls: [
        r.replace(",40,", ",,") if r.startswith(f"{WEEKS[2]},39") else r
        for r in ls if not r.startswith(f"{WEEKS[1]},39")]))
    assert "revised" not in flash and kind == "warn"
    # named against the archived file, so not counted a second time
    assert flash.endswith(f"2 values the hub reported by {WEEKS[-2]} are "
                          "missing from its newest file (Ohio)")
    assert "gone" not in flash


def test_a_refused_file_leaves_the_comparators_named(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch)
    _edit(root, lambda ls: ls + ls[:1])
    rep = reported.check()
    assert rep.refused
    assert ui_data._pull_clause(rep, {"baseline": False}) == \
        "baseline comparator missing"
    assert ui_data._pull_clause(rep, {"baseline": True}) == ""


# --- what a run asks first --------------------------------------------------------------

def _box(page: str) -> str:
    return page[page.index('id="data-confirm"'):].split("</fieldset>")[0]


def _tick(page: str) -> str:
    return _box(page).split('name="gap._confirm" value="')[1].split('"')[0]


def _asks(root, monkeypatch, words):
    """A run on the newest week stops until Run anyway is ticked for these
    words and this file; returns the record the run then carries."""
    started = _started(monkeypatch)
    page = client.get("/forecast").text
    box = _box(page).replace("&#39;", "'")
    assert words + "." in box and "Run anyway" in box and "checked" not in box
    assert 'hidden' not in box.split(">")[0]
    flash = _post()
    assert started == [] and flash.startswith("Not run: ")
    assert words[1:] in flash and flash.endswith(
        "To go on, tick Run anyway on the Forecast tab.")
    assert _post(**{"gap._confirm": "0" * 16}) == flash and started == []
    _post(**{"gap._confirm": _tick(page)})
    assert len(started) == 1, ui_state._status.get("flash")
    # the tick is asked again: the form does not remember it
    assert "checked" not in _box(client.get("/forecast").text)
    got = started[0].extra[TF.KEY]
    assert got == {"week": NEW, "source_sha256": ui_forecast._source_sha(NEW),
                   "words": words, "mark": _tick(page)}
    return started[0], page


def test_values_gone_are_confirmed_once_per_file(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-2]])
    _edit(root, lambda ls: [r for r in ls if not r.startswith(f"{WEEKS[1]},39")])
    r = reported.check()
    assert r.complete and not r.clean and r.gaps == [] and r.lost == 1
    assert r.short() == f"All {len(LOCS)} reported · 1 earlier value gone"
    assert r.details() == [f"{r.lost_words}. A real-time run asks you to "
                           "confirm first."]
    words = (f"1 value the hub reported by {WEEKS[-2]} is missing from its "
             "newest file (Ohio)")
    spec, page = _asks(root, monkeypatch, words)
    # the same words about another file: the old tick does not stand
    tick = _tick(page)
    _edit(root, lambda ls: [r.replace(",40,", ",44,")
                            if r.startswith(f"{WEEKS[0]},31") else r
                            for r in ls])
    assert reported.check().lost_words == words
    assert "To go on, tick Run anyway" in _post(**{"gap._confirm": tick})
    # an older week reads its own archived file: nothing to confirm there
    started = _started(monkeypatch)
    _post(forecast_date=WEEKS[-2])
    assert len(started) == 1 and TF.KEY not in started[0].extra


def test_a_check_that_fails_asks_and_is_recorded(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    def broken(*a, **k):
        raise KeyError("location_name")
    monkeypatch.setattr(reported, "_classify", broken)
    r = reported.check()
    assert r.error and not r.refused and not r.clean and not r.complete
    words = ("Could not check which states reported: KeyError: "
             "'location_name'")
    assert r.line() == r.confirm == words
    row = client.get("/data").text.replace("&#39;", "'")
    assert words in row and 'aria-label="Not checked"' in row
    assert 'aria-label="More about the hub\'s target file"' in row
    assert "the jurisdictions to look at" not in row
    assert f"All {len(LOCS)} reported" not in row
    _asks(root, monkeypatch, words)
    # not kept: the next look checks again
    monkeypatch.undo()
    _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"})
    assert [g.location for g in reported.check().gaps] == ["Ohio"]


def test_a_failed_check_is_confirmed_whatever_reason_it_gives(tmp_path,
                                                             monkeypatch):
    """The reason may name an object or a counter: each try reads
    differently, and one tick still covers them."""
    root = _hub(tmp_path / "hub", monkeypatch)
    n = iter(range(10**6))
    def broken(*a, **k):
        raise TypeError(f"no such thing: <object at 0x{next(n):x}>")
    monkeypatch.setattr(reported, "_classify", broken)
    started = _started(monkeypatch)
    tick = _tick(client.get("/forecast").text)
    assert _post().startswith("Not run: could not check") and started == []
    _post(**{"gap._confirm": tick})
    assert len(started) == 1, ui_state._status.get("flash")
    assert "TypeError: no such thing" in started[0].extra[TF.KEY]["words"]
    # another file is another question
    _edit(root, lambda ls: [r.replace(",40,", ",41,") for r in ls])
    assert "To go on" in _post(**{"gap._confirm": tick}) and len(started) == 1
    # and a failed check, a failed comparison and values gone are three
    def about(**k):
        return reported.Report(NEW, "live", 1, **k).confirms
    assert about(error="x") == about(error="y") != about(lost_words="x")
    assert about(lost_words="x") == about(lost_words="y")
    assert about(lost=1, lost_words="x") != about(lost=1, lost_words="y")


def test_a_comparison_that_fails_keeps_the_states(tmp_path, monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, newest={"Ohio": "0"},
                vintages=[WEEKS[-2]])
    monkeypatch.setattr(TF, "lost", lambda *a: 1 / 0)
    r = reported.check()
    assert [g.location for g in r.gaps] == ["Ohio"] and not r.error
    words = ("Could not compare the hub's target file with its earlier one: "
             "ZeroDivisionError: division by zero")
    assert r.confirm == words and r.lost == 0
    assert not reported.replace(r, gaps=[]).clean
    assert r.short() == (f"All {len(LOCS)} reported · 1 reads 0 · not "
                         "compared with the earlier file")
    assert f"{words}. A real-time run asks you to confirm first." in r.details()
    _asks(root, monkeypatch, words)
    # the pull's own count stands when the files were not compared
    ui_state._status["running"] = None
    flash, kind = _pull(monkeypatch, lambda: _edit(root, lambda ls: [
        r for r in ls if not r.startswith(f"{WEEKS[1]},39")]))
    assert "1 value gone" in flash and flash.endswith(words) and kind == "warn"


def test_the_message_after_update_data_says_a_failed_check(tmp_path,
                                                           monkeypatch):
    _hub(tmp_path / "hub", monkeypatch)
    monkeypatch.setattr(reported, "_classify",
                        lambda *a, **k: 1 / 0)
    flash, kind = _pull(monkeypatch, lambda: None)
    assert "could not check which states reported: ZeroDivisionError" in flash
    assert kind == "warn"


def test_a_walk_that_fails_keeps_the_states_it_was_for(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch,
         newest={"Ohio": "0", "Nebraska": None, "Wyoming": "31"})
    def broken(*a, **k):
        raise AttributeError("no such field")
        yield
    monkeypatch.setattr(AE, "_walk", broken)
    r = reported.check()
    assert not r.error and r.confirm == ""
    assert {g.location: g.action for g in r.gaps} == {
        "Ohio": "unknown", "Nebraska": "unknown"}
    assert [g.action for g in r.fell] == ["forecast"]
    assert r.short() == f"4 of {len(LOCS)} reported · 1 not reported · 1 reads 0"
    assert r.details()[0] == ("Not reported: Nebraska. What a run does could "
                              "not be worked out: AttributeError: no such "
                              "field.")
    rows = {x["name"]: x for x in reported.box_rows(r)}
    # neither "skipped" nor a week it does not know
    assert rows["Nebraska"]["flag"] == "not reported"
    assert rows["Nebraska"]["options"][0] == ("carry", reported.CARRY_SKIP_TEXT)
    # the states' choices are still taken and recorded, the week left out
    started = _started(monkeypatch)
    _post(**{"gap.39": "level"})
    got = started[0].extra["data_choices"]["states"]
    assert got["Ohio"]["choice"] == "level"
    assert got["Nebraska"]["choice"] == "carry"
    assert "from_week" not in got["Nebraska"]
    assert reported.choice_text(got["Nebraska"]) != reported.SKIPPED_TEXT


def test_a_whole_file_asks_nothing(tmp_path, monkeypatch):
    _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-2]])
    page = client.get("/forecast").text
    assert 'id="data-confirm"' not in page
    started = _started(monkeypatch)
    _post()
    assert len(started) == 1 and TF.KEY not in started[0].extra
    assert "data check" not in dict(runs_mod.spec_settings(started[0]))


def test_a_rerun_keeps_what_was_confirmed_while_it_stands(tmp_path,
                                                          monkeypatch):
    root = _hub(tmp_path / "hub", monkeypatch, vintages=[WEEKS[-2]])
    _edit(root, lambda ls: [r for r in ls if not r.startswith(f"{WEEKS[1]},39")])
    spec, _ = _asks(root, monkeypatch, reported.check().lost_words)
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path)
    led = Ledger()
    rid = led.open_run(spec, Path("pending"), {})
    led.close_run(rid, "stopped", {})
    started = _started(monkeypatch)
    ui_state._status["running"] = None
    client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert len(started) == 1, ui_state._status.get("flash")
    assert started[0].extra[TF.KEY] == spec.extra[TF.KEY]
    # another file: asked again
    _edit(root, lambda ls: [r for r in ls if not r.startswith(f"{WEEKS[1]},49")])
    ui_state._status["running"] = None
    client.post(f"/runs/{rid}/rerun", follow_redirects=False)
    assert len(started) == 1
    assert "tick Run anyway" in ui_state._status.get("flash", "")


# --- the run itself ------------------------------------------------------------------

@pytest.fixture
def live(console, hubfiles, tmp_path, monkeypatch):    # noqa: F811
    """The console of test_oracle_step with a live target file ending at
    ASOF."""
    hub = tmp_path / "hub"
    (hub / "target-data").mkdir(parents=True)
    f = hub / data.LIVE_TARGET
    f.write_bytes(Path(hubfiles["vintage"]).read_bytes())
    monkeypatch.setattr(data, "HUB", hub)
    monkeypatch.setattr(data, "ARCHIVE", tmp_path / "no-archive")
    return f


def _ran(**extra):
    spec = RunSpec(engine="all", forecast_date=ASOF,
                   locations=["Ohio", "Utah"],
                   extra={"mode": "realtime", **extra})
    ui_pipeline._run_all(spec)
    row = Ledger().rows(1)[0]
    return spec, row, json.loads(row["outcome"])


def test_a_run_stops_on_a_copy_no_run_may_read(live):
    live.write_text(live.read_text() + live.read_text().splitlines()[-1] + "\n")
    _, row, outcome = _ran()
    assert row["status"] not in ("ok", "stopped")
    assert not outcome.get("submissions")
    assert outcome["error"].endswith(
        "The hub's target file cannot be used: 1 row repeats a location and "
        "week (US). Update data again in a few minutes.")
    # what it read is on record
    assert outcome["data_source"]["sha256"] == data.file_sha256(live)


def test_a_run_goes_on_when_the_check_itself_fails(live, monkeypatch):
    monkeypatch.setattr(TF, "refusal", lambda p: 1 / 0)
    spec, row, outcome = _ran()
    assert row["status"] == "ok"
    assert outcome["data_source"]["unchecked"] == "division by zero"
    # and its page says so, where a confirmed file's reasons are
    assert ("data check", "not checked: division by zero") in \
        runs_mod.spec_settings(spec, outcome)


def test_a_run_records_what_was_confirmed(live):
    said = "3 values the hub reported by 2098-01-04 are missing"
    spec, row, outcome = _ran(**{TF.KEY: {
        "week": ASOF, "source_sha256": data.file_sha256(live),
        "words": said}})
    assert row["status"] == "ok"
    assert outcome["data_source"]["confirmed"] == said
    assert "unchecked" not in outcome["data_source"]
    # the run page's settings say it, after the data the run read
    pairs = runs_mod.spec_settings(spec, outcome)
    at = [k for k, _ in pairs].index("data check")
    assert pairs[at] == ("data check", f"run anyway: {said}")
    assert pairs[at - 1][0] == "data"
    # and a run on a whole file says neither
    _, _, outcome = _ran()
    assert not {"confirmed", "unchecked"} & set(outcome["data_source"])


# --- the record's words ------------------------------------------------------------------

def test_an_old_record_beside_a_new_one_counts_no_change():
    assert MS.followed_line({"A": {"choice": "level", "followed": True},
                             "B": {"choice": "omit"}}) == \
        "2 states, 1 recommended, 0 changed"
