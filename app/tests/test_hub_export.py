"""An own-data run's forecasts as a hub's files (app/core/hub_export.py):
the names, the zip's layout, the cells copied as text, and the run page's
and Output's ways to it."""
import csv
import html
import io
import json
import zipfile
from datetime import date, timedelta

import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core import hub_export as HX
from app.core import hub_rules as R
from app.core import hubcheck
from app.core import runs as runs_mod
from test_datasets_ui import client, isolated, upload        # noqa: F401

FD = "2026-12-19"                 # its reference date, 2026-12-26, is a round


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path / "state")


def _file(header, groups, target="", n=230, last=FD) -> bytes:
    """n weeks of counts to ``last`` for each group, under a hub's or plain
    names."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header + (["target"] if target else []))
    end = date.fromisoformat(last)
    for k, g in enumerate(groups):
        for i in range(n):
            d = end - timedelta(weeks=n - 1 - i)
            w.writerow([d, g, 40 + (i * 7 + k) % 30]
                       + ([target] if target else []))
    return out.getvalue().encode()


HUB = ["target_end_date", "location", "observation"]
PLAIN = ["date", "target_group", "value"]


def _run(raw, name="Kids", week=FD) -> tuple:
    """(run id, workroot) of a Groundhog run posted through the console."""
    ds = D.ingest(raw, name, kind="count")
    HX.follow(ds)                                   # as each upload does
    client.post("/run/dataset", data={"dataset": ds.id, "forecast_date": week,
                                      "locations": "all",
                                      "engine": "analogue"})
    row = runs_mod.Ledger().rows(1)[0]
    assert row["status"] == "ok", row
    return row["run_id"], runs_mod.APP_STATE / "workroots" / row["run_id"]


def _zip(r) -> dict:
    assert r.status_code == 200, r.text[:300]
    z = zipfile.ZipFile(io.BytesIO(r.content))
    return {n: z.read(n) for n in z.namelist()}


@pytest.mark.parametrize("team,target,says", [
    ("", "wk inc flu hosp", "Type your team's name"),
    ("My Lab", "t", "no spaces or hyphens"), ("My-Lab", "t", "hyphens"),
    ("A" * 17, "t", "1 to 16"), ("../x", "t", "1 to 16"),
    ("Lab", "", "Type the target"), ("Lab", "a\nb", "one line"),
    ("Lab", "x" * 101, "at most 100"), ("Lab_1+2", "wk inc flu hosp", "")])
def test_names_a_hub_refuses_are_refused_here(team, target, says):
    got = HX.check(team, target)
    assert says in got and bool(got) == bool(says)


def test_every_export_name_has_a_legal_hub_name():
    for m in CR.EXPORT_IDS:
        for modified in (False, True):
            mid = CR.export_id(m, modified)
            abbr = HX.model_abbr(mid)
            assert hubcheck._ABBR.match(abbr), abbr
            assert abbr.endswith("_mod") == modified
            # and so is the export's own: a team, one hyphen, a model
            assert all(map(hubcheck._ABBR.match, mid.split("-"))), mid
            assert len(mid.split("-")) == 2
    assert HX.MODELS == {"FluBNF-Groundhog": "Groundhog",
                         "FluBNF-SIHRS": "SIHRS"}


def test_the_zip_is_a_hubs_model_output_folder_with_the_same_numbers():
    rid, w = _run(_file(PLAIN, ["Adult", "Kids, 5-17"]))
    (e,) = CR.export_files(w)
    page = client.get(f"/runs/{rid}").text
    assert "Files for a hub" in page and "/hub-files" not in page
    r = client.post(f"/runs/{rid}/hub-names", follow_redirects=False,
                    data={"team": " NAU ", "target": "wk inc rsv hosp"})
    assert r.headers["location"] == f"/runs/{rid}#ds-hub"
    page = client.get(f"/runs/{rid}").text
    assert f'href="/runs/{rid}/hub-files" download' in page
    r = client.get(f"/runs/{rid}/hub-files")
    assert 'filename="2026-12-26-NAU.zip"' in r.headers["content-disposition"]
    got = _zip(r)
    assert list(got) == ["NAU-Groundhog/2026-12-26-NAU-Groundhog.csv"]
    hub = list(csv.DictReader(io.StringIO(next(iter(got.values())).decode())))
    own = list(csv.DictReader(open(e["path"], encoding="utf-8")))
    assert list(hub[0]) == list(hubcheck.COLUMNS)
    assert {r["target"] for r in hub} == {"wk inc rsv hosp"}
    assert [r["location"] for r in hub] == [r["target_group"] for r in own]
    for k in set(hub[0]) - {"location", "target"}:
        assert [r[k] for r in hub] == [r[k] for r in own], k
    # the run's own files are as they were
    assert own[0]["target"] == "custom"


def test_a_flusight_file_made_this_way_passes_the_hubs_checks(tmp_path):
    """The strictest reader at hand: the FluSight hub's own rules, on a
    dataset keyed by its location codes."""
    rid, w = _run(_file(HUB, ["04", "06", "US"], target="wk inc flu hosp"))
    assert HX.names("Kids", w) == {
        "team": "", "target": "wk inc flu hosp",     # the file's own
        "models": {"FluBNF-Groundhog": "Groundhog"},
        "first": 0, "days": 0, "date": "reference_date", "held": False}
    client.post(f"/runs/{rid}/hub-names", data={
        "team": "Some_Lab", "target": "wk inc flu hosp"})
    ((name, data),) = _zip(client.get(f"/runs/{rid}/hub-files")).items()
    p = tmp_path / name
    p.parent.mkdir(parents=True)
    p.write_bytes(data)
    assert hubcheck.failures(hubcheck.check_file(p)) == []


def test_the_team_is_typed_once_and_the_target_once_per_dataset():
    rid, w = _run(_file(PLAIN, ["A", "B"]), "One")
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "t1"})
    two, w2 = _run(_file(PLAIN, ["C", "D"]), "Two")
    assert HX.names("Two", w2)["team"] == "Lab"
    assert HX.names("Two", w2)["target"] == ""
    page = client.get(f"/runs/{two}").text
    assert 'name="team" value="Lab"' in page and "/hub-files" not in page
    client.post(f"/runs/{two}/hub-names", data={"team": "Lab", "target": "t2"})
    assert HX.names("One", w)["target"] == "t1"
    assert HX.names("Two", w2)["target"] == "t2"
    # next week's upload under the same name: a new dataset, the same names
    later, _ = _run(_file(PLAIN, ["A", "B"], n=231, last="2026-12-26"),
                    "One", week="2026-12-26")
    assert len([d for d in D.list_datasets() if d.name == "One"]) == 2
    assert f'href="/runs/{later}/hub-files"' in client.get(
        f"/runs/{later}").text
    # Output: the zip where it is ready, else the way to the names
    out = client.get("/output?tab=own").text
    assert out.count("/hub-files") == 3
    HX._path().unlink()
    out = client.get("/output?tab=own").text
    assert "/hub-files" not in out and f'href="/runs/{rid}#ds-hub"' in out


def test_bad_names_and_missing_runs_say_so():
    rid, _ = _run(_file(PLAIN, ["A", "B"]))
    r = client.post(f"/runs/{rid}/hub-names",
                    data={"team": "My Lab", "target": "t"})
    assert "no spaces or hyphens" in r.text and not HX._path().exists()
    r = client.get(f"/runs/{rid}/hub-files")
    assert r.status_code == 409 and "Type your team" in r.text.replace(
        "&#39;", "'")
    for bad in ("nope", "..", "a.b"):
        assert client.get(f"/runs/{bad}/hub-files").status_code == 404
        r = client.post(f"/runs/{bad}/hub-names", follow_redirects=False,
                        data={"team": "Lab", "target": "t"})
        assert r.status_code in (303, 404, 405) and not HX._path().exists()


def test_a_damaged_memory_asks_again():
    HX._path().parent.mkdir(parents=True)
    for text in ("[]", "{", '{"team": 4, "targets": "x"}',
                 '{"team": "My Lab", "targets": {"d": 3}}',
                 '{"shapes": 3}', '{"shapes": {"d": 1}}',
                 '{"for": 3}', '{"for": {"d": 3}}', '{"for": {"d": [3]}}',
                 '{"shapes": {"d": {"first": 1, "date": "origin_date"}}}',
                 *('{"shapes": {"d": {"first": %s, "days": %s, "date": "%s"}}}'
                   % x for x in ((2, 0, "day"), ("true", 0, "day"),
                                 (1, 15, "day"), (1, 0.5, "day"),
                                 (1, 3, "value")))):
        HX._path().write_text(text)
        got = HX.names("d", runs_mod.APP_STATE / "none")
        assert got == {"team": "", "target": "", "models": {}, "first": 0,
                       "days": 0, "date": "reference_date",
                       "held": False}, text
    assert HX.remember("Lab", " wk\u00a0inc\t rsv  hosp ", "d") == {
        "team": "Lab", "target": "wk inc rsv hosp", "models": {},
        "first": 0, "days": 0, "date": "reference_date"}
    assert json.loads(HX._path().read_text())["targets"] == {
        "d": "wk inc rsv hosp"}


def test_a_model_goes_by_the_name_typed_for_it():
    """A team's model is registered under its own name: typed once, kept for
    every later run, and a run with changed settings has its own."""
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    GH = "FluBNF-Groundhog"
    page = client.get(f"/runs/{rid}").text
    assert f'name="model_id" value="{GH}"' in page
    assert 'name="model" value="Groundhog"' in page
    form = {"team": "Lab", "target": "t", "model_id": [GH, "Other"],
            "model": ["analog_v2", "x"]}
    client.post(f"/runs/{rid}/hub-names", data=form)
    r = client.get(f"/runs/{rid}/hub-files")
    assert list(_zip(r)) == ["Lab-analog_v2/2026-12-26-Lab-analog_v2.csv"]
    assert json.loads(HX._path().read_text())["models"] == {GH: "analog_v2"}
    # the same bytes at any later download
    assert client.get(f"/runs/{rid}/hub-files").content == r.content
    # a name no hub takes: the ones kept stay
    for bad in ("My model", "a-b", "", "m" * 17, "v2\nx"):
        r = client.post(f"/runs/{rid}/hub-names",
                        data={**form, "model_id": GH, "model": bad})
        assert "A model name is 1 to 16" in r.text, bad
        assert HX.names("Kids", w)["models"] == {GH: "analog_v2"}
    # changed settings: another export, so another name
    (e,) = CR.export_files(w)
    both = w / "export" / f"{GH}_mod"
    both.mkdir()
    (both / f"2026-12-26-{GH}_mod.csv").write_bytes(
        open(e["path"], "rb").read())
    assert HX.names("Kids", w)["models"] == {
        GH: "analog_v2", f"{GH}_mod": "Groundhog_mod"}
    r = client.post(f"/runs/{rid}/hub-names", data={
        **form, "model_id": [GH, f"{GH}_mod"], "model": ["a", "a"]})
    assert "Two models cannot have one name" in r.text


def test_the_target_is_kept_for_the_next_file_of_the_name(tmp_path):
    """Files are matched under a name whatever its case and spaces, and so
    is the target typed for them."""
    HX.remember("Lab", "wk inc flu hosp", "State  Flu")
    assert HX.names("state flu ", tmp_path)["target"] == "wk inc flu hosp"
    assert HX.names("State Flu 2", tmp_path)["target"] == ""


def test_a_target_typed_here_is_the_one_written():
    rid, w = _run(_file(HUB, ["04", "06"], target="wk inc flu hosp"))
    client.post(f"/runs/{rid}/hub-names", data={
        "team": "Lab", "target": "wk inc covid hosp"})
    assert HX.names("Kids", w)["target"] == "wk inc covid hosp"
    ((_, data),) = _zip(client.get(f"/runs/{rid}/hub-files")).items()
    rows = csv.DictReader(io.StringIO(data.decode()))
    assert {r["target"] for r in rows} == {"wk inc covid hosp"}


def test_odd_ids_and_folders_are_no_error_page():
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "t"})
    # a folder this console never writes
    (w / "export" / "Other-Model").mkdir()
    (w / "export" / "Other-Model" / "2026-12-26-x.csv").write_text("a\n1\n")
    assert client.get(f"/runs/{rid}").status_code == 200
    assert len(_zip(client.get(f"/runs/{rid}/hub-files"))) == 1
    assert client.get(f"/runs/{'x' * 300}/hub-files").status_code == 404
    # a team edited by hand to end in a line break
    HX._path().write_text(json.dumps({"team": "Lab\n",
                                      "targets": {"Kids": "t"}}))
    assert client.get(f"/runs/{rid}/hub-files").status_code == 409


def test_the_download_is_logged():
    from app.ui import downloadlog
    rid, _ = _run(_file(PLAIN, ["A", "B"]))
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "t"})
    client.get(f"/runs/{rid}/hub-files")
    line = downloadlog.log_file().read_text().splitlines()[-1]
    assert f"run {rid}" in line and line.endswith("2026-12-26-Lab.zip")


def test_two_models_never_share_a_name_across_runs():
    pf, gh = CR.EXPORT_IDS["pf"], CR.EXPORT_IDS["analogue"]
    # the filter's own default, typed for the Groundhog of a run without it
    with pytest.raises(HX.HubNameError, match=f"SIHRS is {pf}'s"):
        HX.remember("Lab", "t", "Kids", {gh: "SIHRS"})
    HX.remember("Lab", "t", "Kids", {gh: "Ours"})
    with pytest.raises(HX.HubNameError, match="cannot have one name"):
        HX.remember("Lab", "t", "Kids", {pf: "OURS"})       # one folder
    assert "one name" in HX.check("Lab", "t", {gh: "abc", pf: "ABC"})
    # a tuned model may go by its plain one's name: no run writes both
    HX.remember("Lab", "t", "Kids", {gh + HX.MODIFIED: "Ours"})
    assert HX._load()["models"] == {gh: "Ours",
                                    gh + HX.MODIFIED: "Ours"}


def test_files_an_earlier_version_named_are_read_as_todays():
    """FluBNF-SIHRS-PF and a "-modified" at the end were no hubverse names.
    A run that has them makes the same zip as today's, and a name typed for
    one is kept for its successor."""
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    (e,) = CR.export_files(w)
    now = {"FluBNF-Groundhog-modified": "FluBNF-Groundhog_mod",
           "FluBNF-SIHRS-PF": "FluBNF-SIHRS",
           "FluBNF-SIHRS-PF-modified": "FluBNF-SIHRS_mod"}
    for old, new in now.items():
        assert CR.current_id(old) == new == CR.current_id(new)
        d = w / "export" / old
        d.mkdir()
        (d / f"2026-12-26-{old}.csv").write_bytes(
            open(e["path"], "rb").read())
    for other in ("FluBNF-Other", "FluBNF-SIHRS-PF-PF", "NAU_PyBNF-x", ""):
        assert CR.current_id(other) == ""
    assert [x["model"] for x in HX.exports(w)] == [
        "FluBNF-Groundhog", *now.values()]
    p = HX._path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"team": "Lab", "targets": {"kids": "t"},
                             "for": {"kids": [HX.dataset_id(w)]},
                             "models": {"FluBNF-SIHRS-PF": "Ours",
                                        "FluBNF-SIHRS-PF-modified": "Late",
                                        "FluBNF-SIHRS_mod": "Tuned"}}))
    hub = HX.names("Kids", w)
    assert hub["models"] == {
        "FluBNF-Groundhog": "Groundhog",
        "FluBNF-Groundhog_mod": "Groundhog_mod",
        "FluBNF-SIHRS": "Ours", "FluBNF-SIHRS_mod": "Tuned"}
    _, data = HX.bundle(w, **hub)
    assert "Lab-Ours/2026-12-26-Lab-Ours.csv" in \
        zipfile.ZipFile(io.BytesIO(data)).namelist()


def test_a_name_kept_from_before_that_a_hub_refuses_says_so():
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    (m,) = HX.names("Kids", w)["models"]
    p = HX._path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"team": "Lab", "models": {m: "Ours"},
                             "targets": {"kids": "x" * 101}}))
    html = client.get(f"/runs/{rid}").text
    assert "one line of at most 100 characters" in html
    p.write_text("{}")
    assert "Type your team" not in client.get(f"/runs/{rid}").text


def test_the_zip_is_the_same_bytes_at_any_time_and_for_any_year(monkeypatch):
    import time as _time
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    names = {"team": "Lab", "target": "t"}
    a = HX.bundle(w, **names)
    then = _time.localtime(86400 * 9000)
    monkeypatch.setattr(HX.zipfile.time, "localtime", lambda *a: then)
    assert HX.bundle(w, **names) == a
    # weeks before 1980: a zip's own dates begin there
    (old,) = HX.exports(w)
    (w / "export" / old["model"] / ("1975-06-14" + old["name"][10:])
     ).write_bytes((w / "export" / old["model"] / old["name"]).read_bytes())
    (w / "export" / old["model"] / old["name"]).unlink()
    name, data = HX.bundle(w, **names)
    assert name == "1975-06-14-Lab.zip"
    (entry,) = zipfile.ZipFile(io.BytesIO(data)).infolist()
    assert entry.date_time == (1980, 1, 1, 0, 0, 0)
    assert entry.filename.startswith("Lab-Groundhog/1975-06-14-")


def _rows(data: bytes) -> list:
    return list(csv.DictReader(io.StringIO(data.decode())))


def test_a_hub_that_dates_and_numbers_its_rounds_another_way():
    """RespiCast's round of 2026-12-30, a Wednesday: horizon 1 is the week
    that ended on Sunday 2026-12-27, and the file is named by the round
    (its hub-config/tasks.json, and the files in its model-output)."""
    rid, w = _run(_file(HUB, ["AT", "BE"], target="ILI incidence",
                        last="2026-12-20"))
    url = f"/runs/{rid}/hub-names"
    names = {"team": "Lab", "target": "ILI incidence"}
    client.post(url, data=names)
    page = client.get(f"/runs/{rid}").text
    assert 'name="round_date" value="2026-12-27"' in page
    assert "The first ends 2026-12-27." in page
    was = next(iter(_zip(client.get(f"/runs/{rid}/hub-files")).values()))
    client.post(url, data={**names, "first": "1", "date": " origin_date ",
                           "round_date": "2026-12-30"})
    page = client.get(f"/runs/{rid}").text
    assert '<option value="1" selected>1 to 4</option>' in page
    assert 'name="date" value="origin_date"' in page
    assert 'name="round_date" value="2026-12-30"' in page
    r = client.get(f"/runs/{rid}/hub-files")
    assert 'filename="2026-12-30-Lab.zip"' in r.headers["content-disposition"]
    ((name, data),) = _zip(r).items()
    assert name == "Lab-Groundhog/2026-12-30-Lab-Groundhog.csv"
    assert name.split("/")[1] in page.replace("<wbr>", "")
    new, old = _rows(data), _rows(was)
    assert "reference_date" not in new[0] and len(new) == len(old)
    assert {(a["origin_date"], a["horizon"], a["target_end_date"])
            for a in new} == {
        ("2026-12-30", "1", "2026-12-27"), ("2026-12-30", "2", "2027-01-03"),
        ("2026-12-30", "3", "2027-01-10"), ("2026-12-30", "4", "2027-01-17")}
    for a, b in zip(new, old):
        assert int(a["horizon"]) == int(b["horizon"]) + 1
        for k in ("location", "target", "target_end_date", "output_type",
                  "output_type_id", "value"):
            assert a[k] == b[k]


def test_the_rounds_ways_are_kept_for_the_next_file_of_the_name():
    rid, w = _run(_file(HUB, ["AT", "BE"], last="2026-12-20"))
    form = {"team": "Lab", "target": "t", "first": "1", "date": "origin_date",
            "round_date": "2026-12-30"}
    client.post(f"/runs/{rid}/hub-names", data=form)
    # a page open since before these fields, and one blank in them
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "u",
                                                "round_date": " "})
    want = {"first": 1, "days": 3, "date": "origin_date"}
    assert want.items() <= HX.names("Kids", w).items()
    # a week later: its round is a week later
    later, _ = _run(_file(HUB, ["AT", "BE"], n=231, last="2026-12-27"),
                    week="2026-12-26")
    ((name, data),) = _zip(client.get(f"/runs/{later}/hub-files")).items()
    assert name == "Lab-Groundhog/2027-01-06-Lab-Groundhog.csv"
    assert _rows(data)[0]["target_end_date"] == "2027-01-03"
    # a hub is a dataset name's: another name starts as FluSight's
    assert HX.names("Other", w)["days"] == HX.names("Other", w)["first"] == 0


@pytest.mark.parametrize("field,typed,says", [
    ("round_date", "30.12.2026", "Type the round's date as 2026-12-30"),
    ("round_date", "2026-11-30", "26 days from the first week forecast"),
    ("first", "2", "start at 0 or 1"), ("first", "x", "start at 0 or 1"),
    ("date", "round date", "letters, digits or _"), ("date", "1st", "a letter"),
    ("date", "x" * 41, "40 at most"), ("date", "Horizon", "has one already"),
    ("date", "location", "has one already")])
def test_a_round_no_hub_has_is_refused_in_words(field, typed, says):
    rid, w = _run(_file(PLAIN, ["A", "B"]))
    good = {"team": "Lab", "target": "t"}
    client.post(f"/runs/{rid}/hub-names", data={**good, "first": "1"})
    kept = HX._path().read_text()
    r = client.post(f"/runs/{rid}/hub-names", data={**good, field: typed})
    assert says in r.text.replace("&#39;", "'")
    assert HX._path().read_text() == kept


def test_a_run_without_files_has_no_round(tmp_path):
    with pytest.raises(HX.HubNameError, match="wrote no export files"):
        HX.days_after(tmp_path, "2026-12-30")


def test_a_round_two_weeks_off_is_the_furthest():
    for days in (-14, 14):
        assert HX.check("Lab", "t", days=days) == ""
        assert "within 14 days" in HX.check("Lab", "t",
                                            days=days + (1 if days > 0
                                                         else -1))


def test_a_date_column_named_as_one_of_the_data_is_said():
    raw = _file(HUB, ["04", "US"]).decode().splitlines()
    raw = "\n".join([raw[0] + ",origin_date"] + [
        f"{x},{a}" for a in ("p", "q") for x in raw[1:]]) + "\n"
    ds = D.ingest(raw.encode(), "Kids", kind="count", part="p")
    client.post("/run/dataset", data={"dataset": ds.id, "forecast_date": FD,
                                      "locations": "all",
                                      "engine": "analogue"})
    rid = runs_mod.Ledger().rows(1)[0]["run_id"]
    form = {"team": "Lab", "target": "t", "date": "Origin_Date"}
    said = "your data has a column of that name"
    assert said in client.post(f"/runs/{rid}/hub-names", data=form).text
    assert not HX._path().exists()
    # kept by an earlier file that had no such column
    HX.remember("Lab", "t", "Kids", date="Origin_Date", ds_id=ds.id)
    page = client.get(f"/runs/{rid}").text
    assert said in page and "/hub-files" not in page
    assert "/hub-files" not in client.get("/output?tab=own").text
    r = client.get(f"/runs/{rid}/hub-files")
    assert r.status_code == 409 and said in r.text


FLU, COVID = "wk inc flu hosp", "wk inc covid hosp"


def test_another_targets_file_under_the_same_name_starts_afresh():
    """Two hubs name their files alike: the second's forecasts never go out
    as the first's target, by its round's date or past its rules."""
    a, wa = _run(_file(HUB, ["04", "06"], target=FLU), "time-series")
    form = {"team": "Lab", "target": FLU, "first": "1", "date": "origin_date",
            "round_date": "2026-12-30"}
    client.post(f"/runs/{a}/hub-names", data=form,
                files={"rules": ("tasks.json", _tasks(FLU))})
    assert "hub-refuses" in client.get(f"/runs/{a}").text     # read at all
    b, wb = _run(_file(HUB, ["04", "06"], target=COVID), "Time-Series")
    got = HX.names("Time-Series", wb)
    assert got["target"] == COVID and got["team"] == "Lab"
    assert (got["first"], got["days"], got["date"]) == (0, 0, HX.DATE)
    page = client.get(f"/runs/{b}").text
    assert "hub-fits" not in page and "hub-refuses" not in page
    ((name, data),) = _zip(client.get(f"/runs/{b}/hub-files")).items()
    assert name.endswith("2026-12-26-Lab-Groundhog.csv")
    assert {r["target"] for r in _rows(data)} == {COVID}
    # each keeps its own, whichever was saved last, and so does next week's
    client.post(f"/runs/{b}/hub-names", data={"team": "Lab", "target": "c2"})
    assert HX.names("time-series", wa)["target"] == FLU
    assert HX.names("time-series", wa)["date"] == "origin_date"
    assert HX.rules("time-series", FLU) and not HX.rules("time-series", COVID)
    later, wl = _run(_file(HUB, ["04", "06"], target=COVID, n=231,
                           last="2026-12-26"), "time-series",
                     week="2026-12-26")
    assert HX.names("time-series", wl)["target"] == "c2"
    assert not HX.names("time-series", wl)["held"]
    client.post(f"/runs/{b}/hub-names", data={"team": "Lab", "target": "c2",
                                              "drop_rules": "1"})
    assert HX.rules("time-series", FLU)


@pytest.mark.parametrize("target", [FLU, COVID])
def test_names_an_earlier_version_kept_are_shown_and_held(target):
    """It kept them by the dataset's name alone, for no dataset it said: they
    are shown for whatever target the file names, and none goes out under
    them before a save."""
    rid, w = _run(_file(HUB, ["04", "06"], target=target))
    shape = {"first": 1, "days": 4, "date": "origin_date"}
    HX._path().write_text(json.dumps({
        "team": "Lab", "targets": {"kids": FLU}, "shapes": {"kids": shape}}))
    R.keep("kids", _tasks(FLU))
    got = HX.names("Kids", w)
    assert got["held"] and got["target"] == FLU and shape.items() <= got.items()
    assert HX.rules("Kids", target)
    assert client.get(f"/runs/{rid}/hub-files").status_code == 409
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "t2"})
    got = HX.names("Kids", w)
    assert not got["held"] and got["target"] == "t2" and got["first"] == 1
    # the rules shown with them are this target's now
    R.drop("kids")
    assert HX.rules("Kids", target)
    # and what a file with no target column saves is no other target's
    _, plain = _run(_file(HUB, ["04", "06"]))
    assert HX.names("Kids", plain)["held"]
    HX.remember("Lab", "t3", "Kids", ds_id=HX.dataset_id(plain))
    _, third = _run(_file(HUB, ["04", "06"], target="third"))
    assert HX.names("Kids", third)["target"] == "third"
    assert not HX.names("Kids", third)["held"]


def test_rules_removed_do_not_come_back_from_an_earlier_version():
    rid, w = _run(_file(HUB, ["04", "06"], target=FLU))
    HX._path().write_text(json.dumps({
        "team": "Lab", "targets": {"kids": FLU}}))
    R.keep("kids", _tasks(FLU))
    client.post(f"/runs/{rid}/hub-names", data={
        "team": "Lab", "target": FLU, "drop_rules": "1"})
    assert HX.rules("Kids", FLU) is None and not HX.names("Kids", w)["held"]


@pytest.mark.parametrize("target", ["", FLU])
def test_a_file_that_reads_as_another_dataset_waits_for_a_save(target):
    """No column says so, the values do: the names are shown, and no file
    goes out under them until they are saved on it. The first dataset's runs
    keep theirs until a save changes them."""
    raw = _file(HUB, ["04", "06"], target=target)
    a, _ = _run(raw)
    form = {"team": "Lab", "target": FLU}
    client.post(f"/runs/{a}/hub-names", data=form)
    # next week's file, one value revised: nothing to ask
    a2 = _post_file(raw.replace(b",40", b",41", 1))
    b = _post_file(_other_values(raw))
    assert _held(b) and not _held(a) and not _held(a2)
    page = html.unescape(client.get(f"/runs/{b}").text)
    assert HX.HELD in page and f'value="{FLU}"' in page
    listed = client.get("/output?tab=own").text
    assert f"/runs/{a}/hub-files" in listed
    assert f"/runs/{b}/hub-files" not in listed
    # the same names saved again on the first say nothing of the second
    client.post(f"/runs/{a}/hub-names", data=form)
    assert _held(b)
    client.post(f"/runs/{b}/hub-names", data=form)
    assert not _held(b) and not _held(a)
    # each one's next file takes them over, whichever came last
    assert not _held(_post_file(raw.replace(b",40", b",42", 1)))
    assert not _held(_post_file(_other_values(raw).replace(b"400", b"401", 1)))
    # other names are for the dataset they are saved on, and its files
    client.post(f"/runs/{b}/hub-names", data={**form, "target": "t2"})
    assert not _held(b) and _held(a) and _held(a2)


def test_names_saved_this_week_are_last_weeks_too():
    raw = _file(HUB, ["04", "06"])
    a, a2 = (_run(raw)[0], _post_file(raw.replace(b",40", b",41", 1)))
    b = _post_file(_other_values(raw))
    client.post(f"/runs/{a2}/hub-names", data={"team": "Lab", "target": FLU})
    assert not _held(a) and not _held(a2) and _held(b)


def test_a_deleted_datasets_names_wait_for_a_save():
    """The next file of the name has none before it to be read beside."""
    raw = _file(HUB, ["04", "06"], target=FLU)
    a, w = _run(raw)
    client.post(f"/runs/{a}/hub-names", data={"team": "Lab", "target": FLU},
                files={"rules": ("tasks.json", _tasks(FLU))})
    D.delete(HX.dataset_id(w))
    b = _post_file(_other_values(raw))
    assert _held(b) and "hub-refuses" not in client.get(f"/runs/{b}").text
    # the same file again is the same dataset
    D.delete(D.list_datasets()[0].id)
    assert not _held(_post_file(raw))


@pytest.mark.parametrize("later,held", [(False, True), (True, False)])
def test_a_file_imported_in_a_terminal_is_read_beside_the_ones_before(
        later, held, tmp_path):
    from typer.testing import CliRunner

    from flubnf.cli import app
    raw = _file(HUB, ["04", "06"], target=FLU)
    a, _ = _run(raw)
    client.post(f"/runs/{a}/hub-names", data={"team": "Lab", "target": FLU})
    csv_file = tmp_path / "k.csv"
    csv_file.write_bytes(raw.replace(b",40", b",41", 1) if later
                         else _other_values(raw))
    had = {d.id for d in D.list_datasets()}
    r = CliRunner().invoke(app, ["dataset", "import", str(csv_file),
                                 "--name", "kids"])
    assert r.exit_code == 0, r.output
    (new,) = [d for d in D.list_datasets() if d.id not in had]
    assert _held(_forecast(new)) is held


def test_a_file_with_too_little_in_common_waits_for_a_save():
    """Ten weeks and groups shared tell two datasets apart; fewer cannot."""
    raw = _file(HUB, ["04", "06"])
    a, _ = _run(raw)
    client.post(f"/runs/{a}/hub-names", data={"team": "Lab", "target": FLU})
    assert _held(_post_file(_file(HUB, ["08", "09"])))


def test_rules_changed_from_another_datasets_run_hold_the_first():
    """A tasks.json saved with names the form refuses is kept: it is no
    other dataset's rules unseen."""
    raw = _file(HUB, ["04", "06"])
    a, _ = _run(raw)
    client.post(f"/runs/{a}/hub-names", data={"team": "Lab", "target": FLU})
    b = _post_file(_other_values(raw))
    client.post(f"/runs/{b}/hub-names", data={"team": "no good", "target": "t"},
                files={"rules": ("tasks.json", _tasks("t"))})
    assert HX.rules("Kids") and _held(a) and _held(b)
    # nor are rules kept before any names were
    HX._path().unlink()
    HX.remember("Lab", FLU, "Another name")
    assert _held(a)


def test_a_zip_is_cut_by_its_own_targets_rules():
    """The download reads the rules of the run's target, not the name's."""
    a, _ = _run(_file(HUB, ["04", "06"], target=FLU))
    form = {"team": "Lab", "target": FLU, "first": "1", "date": "origin_date",
            "round_date": "2026-12-30"}
    client.post(f"/runs/{a}/hub-names", data=form,
                files={"rules": ("tasks.json", _tasks(FLU))})
    ((_, data),) = _zip(client.get(f"/runs/{a}/hub-files")).items()
    assert {r["location"] for r in _rows(data)} == {"04"}
    assert {r["output_type_id"] for r in _rows(data)} == {"0.5"}


def test_a_file_back_to_its_own_target_is_not_held():
    """Two hubs' files stored in turn under one name: each is compared with
    its own target's."""
    flu = _file(HUB, ["04", "06"], target=FLU)
    a, w = _run(flu)
    client.post(f"/runs/{a}/hub-names", data={"team": "Lab", "target": FLU})
    _post_file(_other_values(flu).replace(FLU.encode(), COVID.encode()))
    assert not _held(_post_file(flu.replace(b",40", b",41", 1)))
    assert not HX.names("Kids", w)["held"]


def test_nothing_is_held_for_a_name_with_no_hub():
    raw = _file(HUB, ["04", "06"])
    _post_file(raw)
    b = _post_file(_other_values(raw))
    assert not HX._path().exists()
    assert not HX.names("Kids", runs_mod.APP_STATE / "workroots" / b)["held"]


def _tasks(target) -> bytes:
    """A hub's tasks.json that takes one location at the median."""
    return json.dumps({"rounds": [{
        "round_id_from_variable": True, "round_id": "origin_date",
        "model_tasks": [{
            "task_ids": {
                "origin_date": {"required": None, "optional": ["2026-12-30"]},
                "target": {"required": [target], "optional": None},
                "horizon": {"required": None, "optional": [1, 2]},
                "location": {"required": None, "optional": ["04"]}},
            "output_type": {"quantile": {
                "output_type_id": {"required": [0.5], "optional": None},
                "value": {"type": "double", "minimum": 0}}},
            "target_metadata": [{
                "target_id": target, "target_keys": {"target": target},
                "time_unit": "week"}]}]}]}).encode()


def _other_values(raw) -> bytes:
    """The file with every count ten times as large."""
    head, *rows = raw.decode().splitlines()
    cells = [r.split(",") for r in rows]
    return "\n".join([head, *(",".join([*c[:2], c[2] + "0", *c[3:]])
                              for c in cells), ""]).encode()


def _post_file(raw) -> str:
    """The run id of a file uploaded through the console, then forecast."""
    had = {d.id for d in D.list_datasets()}
    upload(raw)
    (ds,) = [d for d in D.list_datasets() if d.id not in had]
    return _forecast(ds)


def _forecast(ds) -> str:
    client.post("/run/dataset", data={
        "dataset": ds.id, "forecast_date": FD, "locations": "all",
        "engine": "analogue"})
    row = runs_mod.Ledger().rows(1)[0]
    assert row["status"] == "ok", row
    return row["run_id"]


def _held(rid) -> bool:
    """Whether a run's names wait for a save; its zip says the same."""
    r = client.get(f"/runs/{rid}/hub-files")
    assert r.status_code in (200, 409), r.status_code
    held = HX.names("Kids", runs_mod.APP_STATE / "workroots" / rid)["held"]
    assert held is (r.status_code == 409)
    return held
