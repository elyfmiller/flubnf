"""A run's files held against a hub's own rules, its hub-config/tasks.json
(app/core/hub_rules.py): what the hub would refuse, what is left out of the
zip because the hub does not take it, and the run page's word on both."""
import csv
import html
import io
import json

import pytest

from app.core import hub_export as HX
from app.core import hub_rules as R
from app.core.submit import QUANTILES
from test_datasets_ui import client, isolated        # noqa: F401
from test_hub_export import HUB, _file, _rows, _run, _state, _zip  # noqa: F401

ALL = list(QUANTILES)
WEEKS = ["2026-12-26", "2027-01-02", "2027-01-09", "2027-01-16"]


def _task(target="wk inc x", rounds=("2026-12-19", "2026-12-26"),
          date="reference_date", locations=("01", "02", "US"),
          horizons=(-1, 0, 1, 2, 3), levels=ALL, value=None, ids=None,
          types=None, meta=None) -> dict:
    """A model task as hubs write it; ``ids`` adds task ids or, as None,
    takes one away."""
    got = {date: {"required": None, "optional": list(rounds)},
           "target": {"required": None, "optional": [target]},
           "horizon": {"required": None, "optional": list(horizons)},
           "location": {"required": None, "optional": list(locations)},
           "target_end_date": {"required": None, "optional": WEEKS}}
    got.update(ids or {})
    return {
        "task_ids": {k: v for k, v in got.items() if v is not None},
        "output_type": types if types is not None else {"quantile": {
            "output_type_id": {"required": list(levels)},
            "is_required": False,
            "value": value or {"type": "double", "minimum": 0}}},
        "target_metadata": [meta or {
            "target_id": target, "target_keys": {"target": target},
            "is_step_ahead": True, "time_unit": "week"}]}


def _rules(*tasks, date="reference_date") -> bytes:
    return json.dumps({"schema_version": "x", "rounds": [
        {"round_id_from_variable": True, "round_id": date,
         "model_tasks": list(tasks)}]}).encode()


def _data(target="wk inc x", date="reference_date", day="2026-12-26",
          locations=("01", "02"), first=0, value="5", **also) -> bytes:
    """A file as hub_export.hub_csv writes it."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([date, "target", "horizon", "target_end_date", "location",
                *also, "output_type", "output_type_id", "value"])
    for loc in locations:
        for h, end in enumerate(WEEKS):
            for q in QUANTILES:
                w.writerow([day, target, h + first, end, loc, *also.values(),
                            "quantile", q, value])
    return out.getvalue().encode()


def _check(data=None, *tasks, **kw) -> dict:
    return R.check(R.tasks(_rules(*(tasks or [_task()]), **kw)),
                   data or _data())


ALL_KEPT = {"levels": None, "locations": None, "spare": ""}


def test_a_file_that_fits_has_nothing_said_of_it():
    assert _check() == {"problems": [], "notes": [], **ALL_KEPT}


@pytest.mark.parametrize("task,data,says", [
    ({}, dict(target="wk inc y"),
     "The hub has no target named wk inc y. It has wk inc x."),
    ({}, dict(day="2026-12-23"),
     "2026-12-23 is not one of the hub's rounds: the nearest is 2026-12-19 "
     "or 2026-12-26."),
    ({}, dict(day="2027-02-06"),
     "2027-02-06 is not one of the hub's rounds: the nearest is "
     "2026-12-26."),
    ({}, dict(date="origin_date"),
     "The hub calls the round's date reference_date."),
    ({"horizons": (-1, 0, 1, 2)}, {},
     "The hub does not take horizon 3: its horizons are -1, 0, 1, 2."),
    ({"ids": {"horizon": {"required": [0, 1, 2, 3, 4], "optional": None}}},
     {}, "The hub also needs horizon 4, which FluBNF does not forecast."),
    ({"locations": ("AT", "BE")}, {},
     "The hub lists none of your locations. It writes them as AT, BE."),
    ({"ids": {"location": {"required": ["US"], "optional": ["01", "02"]}}},
     {}, "The hub also needs forecasts for US."),
    ({"ids": {"target_end_date": {"required": None,
                                  "optional": WEEKS[:3]}}}, {},
     "The hub does not list weeks ending 2027-01-16: the nearest is "
     "2027-01-09."),
    ({"ids": {"target_end_date": {"required": None, "optional": None}}}, {},
     "The hub leaves target_end_date empty for wk inc x."),
    ({"ids": {"age_group": {"required": None, "optional": ["0-130"]}}}, {},
     "The hub also has the column age_group, which your files do not."),
    ({"ids": {"age_group": {"required": ["0-130"], "optional": None},
              "scenario_id": {"required": ["A"], "optional": None}}}, {},
     "The hub also has the columns age_group, scenario_id, which your files "
     "do not."),
    ({}, dict(age_group="0-4"), "The hub has no column age_group."),
    ({"ids": {"age_group": {"required": None, "optional": ["0-130"]}}},
     dict(age_group="0-4"),
     "The hub does not list 0-4 under age_group: it has 0-130."),
    ({"levels": [0.123, 0.5]}, {},
     "The hub needs quantile levels FluBNF does not make: 0.123."),
    ({"value": {"type": "double", "maximum": 1}}, {},
     "184 values are above 1, the largest the hub takes."),
    ({"value": {"type": "integer"}}, dict(value="5.5"),
     "The hub takes whole numbers only."),
    ({"types": {"sample": {"is_required": True}}}, {},
     "The hub takes no quantiles for wk inc x, only sample rows, which "
     "FluBNF does not write."),
    ({"types": {"mean": {"is_required": False}}}, {},
     "The hub takes no quantiles for wk inc x."),
    ({"meta": {"target_keys": {"target": "wk inc x"}, "is_step_ahead": True,
               "time_unit": "day"}}, {},
     "The hub counts the horizons of wk inc x in days, and FluBNF forecasts "
     "weeks."),
    ({"meta": {"target_keys": {"target": "wk inc x"},
               "is_step_ahead": False}}, {},
     "wk inc x is not a week-by-week forecast, which is all FluBNF makes."),
])
def test_what_a_hub_would_refuse_is_said(task, data, says):
    assert _check(_data(**data), _task(**task))["problems"] == [says]


def test_a_wrong_target_does_not_hide_a_wrong_round():
    got = _check(_data(target="wk inc y", day="2026-12-23"))
    assert [p.split(" ")[-1] for p in got["problems"]] == ["x.",
                                                           "2026-12-26."]
    got = _check(_data(target="wk inc y", date="origin_date"))
    assert "calls the round's date reference_date" in got["problems"][1]
    assert len(got["problems"]) == 2


def test_samples_a_hub_needs_beside_the_quantiles_are_said():
    both = {**_task()["output_type"], "sample": {
        "output_type_id_params": {"is_required": True}, "is_required": True}}
    assert _check(None, _task(types=both))["problems"] == [
        "The hub also needs sample rows, which FluBNF does not write."]
    # schemas before is_required name the ids they need instead
    old = {"quantile": both["quantile"], "mean": {
        "output_type_id": {"required": ["NA"], "optional": None}}}
    assert "needs mean rows" in _check(None, _task(types=old))["problems"][0]
    old["mean"]["output_type_id"] = {"required": None, "optional": ["NA"]}
    assert _check(None, _task(types=old))["problems"] == []


def test_a_season_that_takes_samples_only_is_not_the_one_before():
    """As flu-metrocast's: quantiles until 2025-26, samples from then on."""
    tasks = [_task(rounds=("2025-12-27",)),
             _task(rounds=("2026-12-26",),
                   types={"sample": {"is_required": True}})]
    assert "only sample rows" in _check(None, *tasks)["problems"][0]
    assert _check(_data(day="2025-12-27"), *tasks)["problems"] == []


def test_what_the_hub_does_not_take_is_left_out_and_said():
    some = [0.025, 0.25, 0.5, 0.75, 0.975]
    data = _data(locations=("01", "02", "72", "78"))
    got = _check(data, _task(levels=some))
    assert got["problems"] == []
    assert got["notes"] == [
        "2 locations the hub does not list are left out: 72, 78.",
        "5 of 23 quantile levels are kept, the ones the hub takes."]
    cut = R.cut(data, got["levels"], got["locations"], got["spare"])
    want = [r for r in _rows(data) if float(r["output_type_id"]) in some
            and r["location"] in ("01", "02")]
    assert _rows(cut) == want and len(want) == 2 * 4 * 5
    assert R.cut(data) is data
    assert _check(cut, _task(levels=some))["notes"] == []


@pytest.mark.parametrize("gone", ["horizon", "target_end_date"])
def test_a_hub_with_one_of_the_two_week_columns_gets_that_one(gone):
    got = _check(None, _task(ids={gone: None}))
    assert got["problems"] == [] and got["spare"] == gone
    assert got["notes"] == [
        f"The column {gone}, which the hub does not have, is left out."]
    cut = _rows(R.cut(_data(), spare=gone))
    assert cut == [{k: v for k, v in r.items() if k != gone}
                   for r in _rows(_data())]
    # with neither, nothing would say which week a row is
    got = _check(None, _task(ids={"horizon": None, "target_end_date": None}))
    assert got["spare"] == "" and got["problems"] == [
        "The hub has no column horizon, target_end_date."]


def test_columns_are_held_to_the_targets_tasks_together():
    """Two tasks of one target, as a hub that lists states and counties
    apart; another target's lists do not count."""
    got = _check(None, _task(locations=("01",)), _task(locations=("02",)),
                 _task(target="other", locations=("72",)))
    assert got == {"problems": [], "notes": [], **ALL_KEPT}
    got = _check(_data(locations=("01", "72")), _task(locations=("01",)),
                 _task(target="other", locations=("72",)))
    assert got["locations"] == {"01"}


@pytest.mark.parametrize("raw,says", [
    (b"\xff\xfe\x00", "not JSON"), (b"name,value\n1,2\n", "not JSON"),
    (b"[" * 100000, "not JSON"), (b"[]", "lists no rounds"),
    (b"{}", "lists no rounds"), (b'{"rounds": 3}', "lists no rounds"),
    (b'{"rounds": [1, {"model_tasks": 5}, {"model_tasks": [1, {}, '
     b'{"task_ids": [], "output_type": {}}]}]}', "lists no rounds"),
    (b" " * (R.MAX_BYTES + 1), "5 MB at most")])
def test_another_file_is_refused_and_the_rules_before_stay(raw, says):
    R.keep("Kids", _rules(_task()))
    with pytest.raises(R.HubRulesError, match=says):
        R.keep("Kids", raw)
    assert R.kept("Kids")["tasks"] == R.tasks(_rules(_task()))


def test_odd_values_in_the_rules_are_no_error():
    task = _task(ids={"horizon": "?", "location": {"required": 5},
                      "target": {"required": [None, {"a": 1}, "wk inc x"]}},
                 value={"maximum": "many"}, meta={"target_keys": 3})
    task["output_type"]["quantile"]["output_type_id"] = {
        "required": ["x", 0.5, 1e999, 10 ** 400], "optional": None}
    raw = _rules(task, {**_task(), "target_metadata": 7})
    assert R.check(R.tasks(raw), _data())["levels"] is None
    R.keep("Kids", b"\xef\xbb\xbf" + raw)            # a byte-order mark
    assert R.kept("kids")                            # as names are matched
    R._file("Kids").write_text("{", encoding="utf-8")
    assert R.kept("Kids") is None


def _page(rid) -> str:
    return html.unescape(client.get(f"/runs/{rid}").text)


def _post(rid, rules=None, **form):
    return client.post(f"/runs/{rid}/hub-names", data={
        "team": "Lab", "target": "wk inc x", **form},
        files={"rules": rules or ("", b"")}, follow_redirects=False)


def test_the_page_says_what_the_hub_would_refuse_and_the_zip_follows():
    rid, w = _run(_file(HUB, ["01", "02", "72"]))
    page = _page(rid)
    assert 'name="rules"' in page and "Hub's rules (optional)" in page
    assert "Remove rules" not in page
    assert _post(rid).status_code == 303             # no file chosen
    page = _page(rid)
    assert "hub-fits" not in page and "hub-refuses" not in page
    whole = _zip(client.get(f"/runs/{rid}/hub-files"))

    _post(rid, ("tasks.json", _rules(_task(levels=[0.25, 0.5, 0.75]))))
    page = _page(rid)
    assert "These files fit the hub's rules given 20" in page
    assert "1 location the hub does not list is left out: 72." in page
    ((name, data),) = _zip(client.get(f"/runs/{rid}/hub-files")).items()
    ((same, was),) = whole.items()
    assert name == same
    assert _rows(data) == [r for r in _rows(was) if r["location"] != "72"
                           and float(r["output_type_id"]) in (.25, .5, .75)]
    assert _rows(data) and R.check(R.tasks(_rules(_task(
        levels=[0.25, 0.5, 0.75]))), data)["notes"] == []

    # names the hub does not know: said, and the download stays
    _post(rid, target="wk inc y")
    page = _page(rid)
    assert "The hub would refuse these files," in page
    assert "The hub has no target named wk inc y." in page
    assert _zip(client.get(f"/runs/{rid}/hub-files"))

    # a file that is not one leaves the rules and the names as they were
    r = _post(rid, ("notes.txt", b"hello"), target="z")
    page = client.get(r.headers["location"]).text
    assert "This file is not JSON." in page and "wk inc y" in page
    assert R.kept("Kids")

    _post(rid, drop_rules="1")
    page = _page(rid)
    assert R.kept("Kids") is None and "Remove rules" not in page
    assert _zip(client.get(f"/runs/{rid}/hub-files")) == whole


def test_the_rules_are_removed_whatever_the_names():
    rid, _ = _run(_file(HUB, ["01", "02"]))
    _post(rid, ("tasks.json", _rules(_task())))
    _post(rid, drop_rules="1", team="no good")
    assert R.kept("Kids") is None


def test_rules_given_before_the_names_wait_for_them():
    rid, w = _run(_file(HUB, ["01", "02"]))
    _post(rid, ("tasks.json", _rules(_task())), team="")
    page = _page(rid)
    assert "Remove rules" in page and "hub-fits" not in page
    assert HX.why_not(w, HX.names("Kids", w))
    _post(rid)
    assert "hub-fits" in _page(rid)


def test_both_models_files_are_held_to_the_rules_as_one():
    got = R.check_all(R.tasks(_rules(_task())), [
        _data(locations=("01", "72")), _data(), _data(target="?")])
    assert got["problems"] == ["The hub has no target named ?. It has "
                               "wk inc x."]
    assert len(got["notes"]) == 1
    assert [k["locations"] for k in got["keep"]] == [{"01"}, None, None]
