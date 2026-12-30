"""The run page's "Things to check" (coverage.to_check, _to_check.html): the
locations a run marked in its own records, in one list. It reads the cap's
record (tailcap.cap_record), the ceiling's and the rescale's
(app/core/rescale.py); it changes nothing and recomputes nothing."""
import copy
import html
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import coverage, rescale, runs
from app.ui import server, shared

client = TestClient(server.app)
HERE = Path(__file__).parent
PF, GH = "pf", "analogue"


def _cap(level, k, horizon, **flags):
    return {"level": level, "limit": 10 * level, "k": k, "horizon": horizon,
            "flags": flags}


#: the cap's record (tailcap.cap_record) of the 2026-11-07 round's quantiles
#: as run 20261104T112932-b8c42f stored them, at five locations. The run
#: itself was made before the cap kept a record
B8C42F = {"tail_cap": {"n": 10.0, "mode": "shrink", "by_location": {
    PF: {"Delaware": _cap(23.0, 0.0123, 3, thin_upper=[2, 3]),
         "Hawaii": _cap(69.0, 1.0, None),
         "Idaho": _cap(29.3333, 0.2343, 3, thin_upper=[3]),
         "Oregon": _cap(68.6667, 0.9963, 3),
         "South Dakota": _cap(14.3333, 0.2198, 3, thin_upper=[3])},
    GH: {"Delaware": _cap(23.0, 0.2884, 3, thin_upper=[3]),
         "Hawaii": _cap(69.0, 0.888, 3),
         "Idaho": _cap(29.3333, 0.3246, 3),
         "Oregon": _cap(68.6667, 0.6797, 3),
         "South Dakota": _cap(14.3333, 0.4051, 3)}}}}


def _rescaled() -> dict:
    """The rescale a run of the week of 20261118T122436-8089f5 records."""
    stored = json.loads(
        (HERE / "fixtures" / "rescale_2026-11-14.json").read_text())
    return {"rescale": {"by_location": {PF: rescale.record(
        {loc: [(last, m, True, 0) for m in meds]
         for loc, (last, meds) in stored.items()})}}}


def _rows(got, key):
    return [(m, loc) for g in got["groups"] if g["key"] == key
            for m, loc, _ in g["rows"]]


@pytest.fixture
def page(tmp_path, monkeypatch):
    """The run page of a run with this outcome."""
    monkeypatch.setattr(runs, "APP_STATE", tmp_path / "state")

    def get(outcome, status="ok", results=None, **spec):
        led = runs.Ledger()
        spec = {"engine": "all", "locations": ["x"],
                "forecast_date": "2026-10-31", "extra": {}} | spec
        w = tmp_path / "w"
        rid = led.open_run(runs.RunSpec(**spec), w, {})
        w = runs.APP_STATE / "workroots" / rid
        w.mkdir(parents=True)
        if results:
            (w / "results.json").write_text(json.dumps(results))
        if status != "running":
            led.close_run(rid, status, outcome)
        shared._invalidate_scans()
        r = client.get(f"/runs/{rid}")
        assert r.status_code == 200
        return " ".join(html.unescape(r.text).split())
    return get


def _card(text) -> str:
    """The card's own words, tags dropped."""
    m = re.search(r'<div class="card" id="run-tocheck">(.*?)'
                  r'(?=<div class="card|<!-- end|</main>)', text)
    return " ".join(re.sub(r"<svg.*?</svg>|<[^>]+>", " ", m.group(1)).split()) \
        if m else ""


# ------------------------------------------------------------- the list

def test_the_farthest_cut_come_first_under_what_happened_to_them():
    got = coverage.to_check(B8C42F)
    assert [g["key"] for g in got["groups"]] == ["thin"]
    assert _rows(got, "thin") == [(PF, "Delaware"), (PF, "South Dakota"),
                                  (PF, "Idaho"), (GH, "Delaware")]
    assert got["n"] == 3, "Delaware is one location"
    assert got["groups"][0]["rows"][0][2] == (
        "the limit of 230 cuts most of the range above the medians of "
        "horizons 2 and 3; the exponent, 0.012, narrows every horizon")
    # every location the cap narrowed; one just under 1 is not said as 1
    assert got["pulled"] == [
        {"member": PF, "of": 5, "rows": [
            ("Delaware", "0.012"), ("South Dakota", "0.22"),
            ("Idaho", "0.23"), ("Oregon", "0.99")]},
        {"member": GH, "of": 5, "rows": [
            ("Delaware", "0.29"), ("Idaho", "0.32"), ("South Dakota", "0.41"),
            ("Oregon", "0.68"), ("Hawaii", "0.89")]}]


def test_a_run_of_one_model_lists_that_model():
    """The other is read for its pages only, and its record kept."""
    for m, other in ((PF, GH), (GH, PF)):
        got = coverage.to_check(B8C42F, m)
        assert {r[0] for r in _rows(got, "thin")} == {m}
        assert [p["member"] for p in got["pulled"]] == [m]
    assert coverage.to_check(_rescaled(), GH) is None


def test_each_location_is_under_one_kind_with_all_that_was_recorded():
    cap = {"tail_cap": {"mode": "shrink", "by_location": {PF: {
        "Alaska": _cap(3.0, 0.2, 3, thin_upper=[3], median_over_limit=[0]),
        "Guam": _cap(0.0, 1.0, None, no_level=[]),
        "Iowa": _cap(3.0, 0.5, 3, floor_bound=[3]),
        "Ohio": _cap(3.0, 1.0, None, median_over_limit=[1]),
        "Texas": _cap(3.0, 1.0, None, median_not_positive=[0]),
        "Utah": _cap(3.0, 1.0, None)}}},
        "tail_hist": {"unapplied": {PF: ["Guam", "Utah", "Maine"],
                                    GH: ["Utah"]}}}
    got = coverage.to_check(cap)
    assert [g["key"] for g in got["groups"]] == ["thin", "over", "no_limit"]
    assert _rows(got, "no_limit") == [(PF, "Guam"), (PF, "Utah"),
                                      (PF, "Maine"), (GH, "Utah")]
    assert _rows(got, "thin") == [(PF, "Alaska")]
    assert _rows(got, "over") == [(PF, "Iowa"), (PF, "Ohio"), (PF, "Texas")]
    assert got["n"] == 7
    why = {(m, loc): w for g in got["groups"] for m, loc, w in g["rows"]}
    assert why[PF, "Guam"] == (
        "its recent level is 0, so the cap has no limit for it; "
        + coverage.NO_CEILING)
    assert why[PF, "Utah"] == why[PF, "Maine"] == coverage.NO_CEILING
    assert "range above horizon 3" in why[PF, "Alaska"] \
        and "median is at or over" in why[PF, "Alaska"]
    # the file's own notes, on Output, say the same
    for loc in ("Alaska", "Guam", "Iowa", "Ohio", "Texas", "Utah", "Maine"):
        assert coverage.cap_notes(cap, PF)[loc] == why[PF, loc]


def test_the_clip_form_has_no_exponent_to_list():
    clip = copy.deepcopy(B8C42F)
    clip["tail_cap"]["mode"] = "clip"
    for d in clip["tail_cap"]["by_location"].values():
        for r in d.values():
            r["k"] = r["horizon"] = None
    got = coverage.to_check(clip)
    assert got["pulled"] == [] and got["n"] == 3
    assert "exponent" not in got["groups"][0]["rows"][0][2]


@pytest.mark.parametrize("outcome", [
    {}, {"tail_cap": None, "tail_hist": None, "rescale": None},
    # as 20261104T112932-b8c42f and 20261118T122436-8089f5 were stored
    {"tail_cap": {"n": 10.0, "mode": "shrink", "recent_weeks": 3,
                  "cells": {PF: 200}}},
    {"tail_hist": {"level": 0.99, "cells": {PF: 2}}},
    {"rescale": {"by_location": {PF: {}}}},
    # damaged: the page still opens
    {"tail_cap": {"mode": "shrink", "by_location": {
        PF: {"Ohio": {"k": 0.5, "flags": ["thin_upper"]}}}}}])
def test_a_run_without_the_records_has_no_list(outcome, page):
    assert "Things to check" not in page(outcome)


@pytest.mark.parametrize("damage, row", [
    ({"tail_cap": "x"}, None),
    ({"tail_cap": {"mode": "shrink", "by_location": [1]}}, "Upper-tail cap"),
    ({"tail_cap": {"mode": "shrink", "by_location": {PF: [1]}}},
     "Upper-tail cap"),
    ({"tail_cap": {"mode": "shrink", "by_location": {
        PF: {"Ohio": {"k": "x"}}}}}, "Upper-tail cap"),
    ({"rescale": {"by_location": {PF: {"Ohio": {"factor": 0.4}}}}},
     "Rescaled to the newest report"),
    ({"rescale": {"by_location": {PF: {"Ohio": {
        "factor": 0.4, "reported": None, "fitted": 3}}}}},
     "Rescaled to the newest report"),
    ({"data_source": "x"}, None), ({"data_source": [1]}, None)])
def test_a_record_damaged_by_hand_is_said_and_the_page_opens(damage, row,
                                                            page):
    text = page(damage)
    assert "Things to check" not in text
    assert text.count("its record cannot be read") == (row is not None)
    if row:
        assert (f'<th scope="row">{row}</th>'
                "<td>its record cannot be read</td>") in text


def test_every_mark_of_the_cap_has_a_kind():
    from flubnf.tailcap import FLAGS
    marks = [f for *_, fs in coverage.CHECKS for f in fs]
    assert sorted(marks) == sorted(FLAGS)


def test_an_exponent_is_never_said_as_all_or_nothing():
    """In its row and in the list of every one, in the same words."""
    ks = (0.9999, 0.4, 0.0999, 0.0123, 0.001, 0.0)
    got = coverage.to_check({"tail_cap": {"mode": "shrink", "by_location": {
        PF: {f"L{i}": _cap(3.0, k, 3, thin_upper=[3])
             for i, k in enumerate(ks)}}}})
    said = ["0.99", "0.40", "0.10", "0.012", "0.001", "under 0.001"]
    assert dict(got["pulled"][0]["rows"]) == {
        f"L{i}": w for i, w in enumerate(said)}
    why = {loc: w for _, loc, w in got["groups"][0]["rows"]}
    for i, w in enumerate(said):
        assert f"the exponent, {w}, narrows" in why[f"L{i}"]


def test_a_limit_that_was_not_applied_does_not_hide_one_that_was():
    """A cut by the cap, with no history for the ceiling: the cut is the
    mark, and its row says the other."""
    got = coverage.to_check({
        "tail_cap": {"mode": "shrink", "by_location": {
            PF: {"Ohio": _cap(3.0, 0.2, 3, thin_upper=[3])}}},
        "tail_hist": {"unapplied": {PF: ["Ohio"]}}})
    (g,) = got["groups"]
    assert g["key"] == "thin"
    assert g["rows"][0][2].endswith("narrows every horizon; "
                                    + coverage.NO_CEILING)


@pytest.mark.parametrize("flags, says", [
    ({"no_level": []}, "Limit not applied One of the limits on the high end "
     "had nothing to work from here, so it was not applied."),
    ({"floor_bound": [3]}, "Still at or over the cap's limit The cap could "
     "not bring the high end down to its limit; each row says why."),
    ({"median_over_limit": [0]}, "each row says why."),
    ({"median_not_positive": [0]}, "each row says why.")])
def test_a_limit_that_did_not_hold_is_a_warning(flags, says, page):
    o = {"tail_cap": {"mode": "shrink", "by_location": {
        PF: {"Ohio": _cap(3.0, 0.5, 3, **flags)}}}}
    assert coverage.to_check(o)["warn"]
    text = page(o)
    assert says in _card(text)
    assert "uk-badge--warn" in text.split('id="run-tocheck"')[1][:900]


def test_the_records_are_only_read():
    o = {**B8C42F, **_rescaled(),
         "tail_hist": {"unapplied": {PF: ["Delaware", "Guam"]}}}
    was = copy.deepcopy(o)
    coverage.to_check(o)
    assert o == was


# ------------------------------------------------------------- the page

def test_the_page_of_the_1107_round_lists_delaware(page):
    text = page(B8C42F)
    card = _card(text)
    assert card.startswith("Things to check 3 locations Look at these "
                           "forecasts before you use the files. Most of")
    assert ("may be too sure of itself. Delaware Oracle SIHRS: the limit "
            "of 230 cuts most of the range") in card
    assert "Most of the upper range cut The upper-tail cap left" in card
    assert "uk-badge--warn" in text.split('id="run-tocheck"')[1][:900]
    assert "Idaho Oracle SIHRS: the limit of 293" in card
    assert "Delaware Groundhog: the limit of 230" in card
    assert ("Narrowed by the upper-tail cap Oracle SIHRS: 4 of 5 Groundhog: "
            "5 of 5") in card
    assert "Delaware 0.012, South Dakota 0.22, Idaho 0.23, Oregon 0.99" in card


def test_the_page_of_the_1114_week_lists_idaho_and_folds_a_long_list(page):
    text = page(_rescaled())
    card = _card(text)
    far = [loc for loc, _ in rescale.outside(
        _rescaled()["rescale"]["by_location"][PF])]
    assert len(far) == 7 and f"{len(far)} locations" in card
    assert ("That report may be incomplete. Idaho Oracle SIHRS: "
            "multiplied by 0.47: the newest report is 17") in card
    # common where counts are small: said, and not as a warning
    assert "uk-badge--neutral" in text.split('id="run-tocheck"')[1][:900]
    first, rest = card.split("2 more")
    assert [x for x in far if f"{x} Oracle" in first] == far[:5]
    assert [x for x in far if f"{x} Oracle" in rest] == far[5:]
    assert '<details class="uk-fold" id="run-check-moved"><summary>' in text
    assert "Narrowed by" not in card


def test_a_list_of_six_is_shown_whole(page):
    """A fold that hides one location says no less than its row."""
    for n, folded in ((6, False), (7, True)):
        text = page({"rescale": {"by_location": {PF: rescale.record(
            {f"L{i}": [(10.0, 20.0 + i, True, 0)] for i in range(n)})}}})
        assert ('id="run-check-moved"' in text) == folded
        assert all(f"<b>L{i}</b>" in text for i in range(n))


def test_an_own_data_run_has_the_list_in_its_own_words(page):
    """Its files have no coverage line, so the page said nothing by name."""
    ds = {"id": "kids-1", "digest": "1", "name": "Kids"}
    text = page({"rescale": {"by_location": {PF: rescale.record({
        "Ward A": [(17.0, 36.0, True, 0)], "Ward B": [(9.0, 9.0, True, 0)]})}}},
        extra={"dataset": ds}, results={
            "forecast_date": "2026-10-31", "models": {},
            "dataset": {**ds, "vintage_true": True}})
    card = _card(text)
    assert "1 group" in card and "location" not in card
    assert "Ward A SIHRS (Liu-West filter): multiplied by 0.47" in card
    assert "Ward B" not in card
    assert text.index('id="run-tocheck"') < text.index('id="ds-exports"')


def test_nothing_marked_is_said_only_of_a_run_with_the_records(page):
    fine = {"tail_cap": {"mode": "shrink", "by_location": {
        PF: {"Hawaii": _cap(47.0, 1.0, None)}}}}
    card = _card(page(fine))
    assert "nothing marked" in card and "Look at these" not in card
    # nor of one that ended early, or lost a record
    for got, why in ((page(fine, status="error"), "is incomplete"),
                     (page({**fine, "rescale_error": "no fits"}),
                      "lost one of its records")):
        assert "nothing marked" not in _card(got)
        assert f"This run {why}, so there may be more to check" in _card(got)
    assert "there may be more" not in _card(page(fine))
    # one damaged by hand that its results row cannot read is lost as well
    text = page({**fine, "rescale": {"by_location": {PF: {"Ohio": "x"}}}})
    assert "its record cannot be read" in text
    assert "nothing marked" not in _card(text)
    assert "lost one of its records" in _card(text)


def test_a_run_of_one_model_shows_that_model_alone(page):
    assert "Groundhog:" not in _card(page(B8C42F, engine=PF))
    assert "Oracle SIHRS" not in _card(page(B8C42F, engine=GH))
