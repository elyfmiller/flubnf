"""A hub file with a column beside location, such as age_group
(app/core/datasets/parts.py): one of its values is chosen, as one target
is, and the files for the hub hold it."""
import csv
import io
import zipfile
from datetime import date, timedelta

import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core import runs as runs_mod
from app.core.datasets import parts as PT
from app.ui import datasets_ui as DU
from test_datasets_ui import client, isolated        # noqa: F401

LAST = date(2026, 12, 12)
AGES = ("0-4", "5-17", "18-49", "65+")


def _ages(ages=AGES, n=30, last=LAST, col="age_group", locs=("US", "AZ"),
          extra=()) -> bytes:
    """A hub's time series by location and age group; ``extra``: columns
    more, (header, f(age, k))."""
    rows = [",".join(["target_end_date", "location", col, "observation",
                      *(h for h, _ in extra)])]
    for a in ages:
        for loc in locs:
            for k in range(n):
                d = last - timedelta(weeks=k)
                rows.append(",".join([
                    str(d), loc, a,
                    str(100 * (1 + list(AGES + ("x",)).index(a)
                               if a in AGES else 9)
                        + (d.toordinal() // 7) ** 2 % 29),
                    *(str(f(a, k)) for _, f in extra)]))
    return ("\n".join(rows) + "\n").encode()


def test_the_values_of_the_column_are_a_choice():
    rep = D.validate(_ages())
    assert rep.codes == ["part_required"]
    assert rep.problems[0].message == (
        "The file holds 4 values of age_group (0-4, 5-17, 18-49, 65+) for a "
        "week and group; choose one.")
    assert rep.parts == list(AGES) and rep.part_column == "age_group"
    assert not any("Ignored" in w for w in rep.warnings)
    rep = D.validate(_ages(), part="5-17")
    assert rep.ok and rep.part == {"columns": ["age_group"],
                                   "values": ["5-17"], "label": "5-17"}
    assert rep.summary["rows"] == 60
    assert {200 <= r[4] < 230 for r in rep.records} == {True}
    rep = D.validate(_ages(), part="70+")
    assert rep.codes == ["part_unknown"]
    assert "age_group '70+' is not in the file" in rep.problems[0].message
    assert D.validate(_ages(("0-4",)), part="70+").codes == ["part_unknown"]
    assert D.validate(b"date,group,value\n2026-12-05,A,1\n2026-12-12,A,2\n",
                      part="x").codes == ["part_unknown"]


def test_each_value_is_a_dataset_of_its_own():
    got = [D.ingest(_ages(), None, filename="rsv.csv", part=a)
           for a in ("0-4", "65+")]
    assert [d.name for d in got] == ["rsv (0-4)", "rsv (65+)"]
    assert got[0].id != got[1].id and got[0].truth() != got[1].truth()
    assert DU.part_of(got[1]) == "65+"
    assert CR.part_cells(got[1]) == {"age_group": "65+"}
    # a file with nothing to choose has the id it had, and no such record
    ds = D.ingest(_ages(("0-4",)), "One", filename="one.csv")
    assert "part" not in ds.meta["options"] and DU.part_of(ds) == ""
    assert "Ignored column(s): age_group." in ds.meta["warnings"]


def test_two_columns_are_one_choice_and_labels_are_none():
    """sex beside age_group: pairs; an id beside its label: one of them."""
    head = "target_end_date,location,age_id,age_group,sex,note,observation"
    rows = [head]
    for i, a in enumerate(("0-4", "65+")):
        for s in ("female", "male"):
            for k in range(9):
                rows.append(f"{LAST - timedelta(weeks=k)},US,{i},{a},{s},"
                            f"n{k},{10 * i + k}")
    raw = ("\n".join(rows) + "\n").encode()
    rep = D.validate(raw)
    assert rep.part_column == "age_group and sex"
    assert rep.parts == ["0-4, female", "0-4, male", "65+, female",
                         "65+, male"]
    ds = D.ingest(raw, "Two", part="65+, male")
    assert CR.part_cells(ds) == {"age_group": "65+", "sex": "male"}
    assert "Ignored column(s): age_id, note." in ds.meta["warnings"]


def test_a_few_repeated_rows_are_duplicates_still():
    raw = _ages(("0-4",), extra=(("source", lambda a, k: "x"),))
    raw += raw.splitlines()[1].replace(b",x", b",y") + b"\n"
    rep = D.validate(raw)
    assert rep.codes == ["duplicate"] and not rep.parts
    assert ("source differs between them: if each value is a series of its "
            "own, keep the rows of one and remove the others from the file."
            ) in rep.problems[0].message
    # and rows no column tells apart are, however many
    raw = _ages(("0-4",))
    raw += b"\n".join(raw.splitlines()[1:]) + b"\n"
    assert D.validate(raw).codes == ["duplicate"]


def test_the_target_is_chosen_first():
    head, *rows = _ages(AGES[:2]).decode().split()
    raw = ("\n".join([f"{head},target"] + [f"{r},{t}" for t in ("a", "b")
                                           for r in rows]) + "\n").encode()
    assert D.validate(raw).codes == ["target_required"]
    assert D.validate(raw, target="a").codes == ["part_required"]
    ds = D.ingest(raw, None, filename="x.csv", target="a", part="0-4")
    assert ds.name == "x (a, 0-4)"


def test_a_location_table_s_populations_are_said_to_be_the_whole_location_s():
    table = D.read_places(b"location,population\nUS,9000\nAZ,700\n", "l.csv")
    rep = D.validate(_ages(), part="0-4", places=table)
    assert ("The populations from l.csv are whole locations', not those of "
            "age_group 0-4 alone.") in rep.warnings
    raw = _ages(("0-4", "All ages"))
    rep = D.validate(raw, part="All ages", places=table)
    assert rep.ok and not any("whole locations" in w for w in rep.warnings)


def test_snapshots_ask_once_and_a_file_of_one_value_is_that_value():
    files = [(f"{LAST - timedelta(weeks=k)}.csv",
              _ages(AGES if k < 2 else AGES[:1],
                    last=LAST - timedelta(weeks=k))) for k in (0, 1, 2)]
    rep = D.validate_snapshots(files)
    assert rep.codes == ["part_required"] and rep.parts == list(AGES)
    ds = D.ingest_snapshots(files, "Ages", part="0-4")
    assert len(ds.vintages()) == 3 and DU.part_of(ds) == "0-4"
    rep = D.validate_snapshots(files, part="65+")
    assert set(rep.codes) == {"part_unknown"}


def test_snapshots_that_spell_a_value_two_ways_offer_it_once():
    files = [(f"{LAST - timedelta(weeks=k)}.csv",
              _ages(("0-4", ("ALL", "All")[k]),
                    last=LAST - timedelta(weeks=k))) for k in (0, 1)]
    assert D.validate_snapshots(files).parts in (["0-4", "ALL"],
                                                 ["0-4", "All"])
    assert D.validate_snapshots(files, part="all").ok


# ------------------------------------------------------------- the console

def _post(raw, name="RSV", url="/data/datasets", **data):
    return client.post(url, files={"file": ("rsv.csv", raw)},
                       data={"name": name, **data})


def test_the_box_has_a_picker_named_as_the_column():
    got = _post(_ages(), url="/data/datasets/check").json()
    assert not got["ok"] and got["status"] == "Choose the age_group."
    assert '<select name="part"' in got["html"]
    assert ">age_group</label>" in got["html"]
    assert "choose one" not in got["html"]
    got = _post(_ages(), name="", url="/data/datasets/check",
                part="65+").json()
    assert got["ok"] and got["name"] == "rsv (65+)" and got["part"] == "65+"
    assert "<option selected>65+</option>" in got["html"]
    r = _post(_ages(), part="65+")
    assert r.status_code == 200
    (ds,) = D.list_datasets()
    assert DU.part_of(ds) == "65+"


def _two_targets() -> bytes:
    head, *rows = _ages(AGES[:2]).decode().split()
    return ("\n".join([f"{head},target"] + [
        f"{r},{t}" for t in ("wk inc a", "wk inc b") for r in rows])
        + "\n").encode()


def test_the_box_keeps_the_target_picked_while_the_column_is_chosen():
    """The script posts the pickers as drawn, so the first choice has to be
    drawn still picked when the second is asked for."""
    raw, url = _two_targets(), "/data/datasets/check"
    got = _post(raw, url=url).json()
    assert got["status"] == "Choose the target."
    got = _post(raw, url=url, target="wk inc a").json()
    assert got["status"] == "Choose the age_group."
    assert "<option selected>wk inc a</option>" in got["html"]
    got = _post(raw, url=url, target="wk inc a", part="0-4").json()
    assert got["ok"], got
    # a refused store redraws the form the same way
    r = _post(raw, target="wk inc b")
    assert r.status_code == 422
    assert "<option selected>wk inc b</option>" in r.text


def test_a_column_name_is_text_on_the_page():
    got = _post(_ages(col="<b>age"), url="/data/datasets/check").json()
    assert "<b>age" not in got["html"] and "&lt;b&gt;age" in got["html"]


def test_next_weeks_file_opens_on_the_value_before():
    _post(_ages(), part="5-17")
    (a,) = D.list_datasets()
    page = client.get(f"/data?update={a.id}").text
    assert 'name="part_before" value="5-17"' in page
    nxt = _ages(n=31, last=LAST + timedelta(weeks=1))
    got = _post(nxt, url="/data/datasets/check", part_before="5-17").json()
    assert got["ok"] and got["part"] == "5-17"
    _post(nxt, part_before="5-17")
    b = next(d for d in D.list_datasets() if d.id != a.id)
    assert DU.part_of(b) == "5-17"
    # a file without it: the choice is asked for
    got = _post(_ages(AGES[2:]), url="/data/datasets/check",
                part_before="5-17").json()
    assert not got["ok"] and got["status"] == "Choose the age_group."
    assert ("The file before was read for 5-17, which this file does not "
            "hold.") in got["html"]
    # one of another value alone is read, and said to be another
    got = _post(_ages(AGES[3:]), url="/data/datasets/check",
                part_before="5-17").json()
    assert got["ok"] and got["part"] == "" and "read for 5-17" in got["html"]
    w = D.ingest(_ages(AGES[3:]), "RSV")
    assert any("has no age_group to choose; the file before was read "
               "for 5-17" in x
               for x in DU.what_changed(b, w)[1])
    assert any("read for age_group 5-17; the file before had no "
               "age_group to choose" in x
               for x in DU.what_changed(w, b)[1])
    # another value under the same name is said to be another dataset
    c = D.ingest(_ages(), "RSV", part="0-4")
    assert any("read for 0-4; the file before was for 5-17" in w
               for w in DU.what_changed(b, c)[1])


def test_the_hub_files_hold_the_column():
    ds = D.ingest(_ages(n=230), "RSV", part="65+", kind="count")
    client.post("/run/dataset", data={
        "dataset": ds.id, "forecast_date": LAST.isoformat(),
        "locations": "all", "engine": "analogue"})
    row = runs_mod.Ledger().rows(1)[0]
    assert row["status"] == "ok", row
    page = f"/runs/{row['run_id']}"
    client.post(page + "/hub-names", data={
        "team": "Lab", "target": "wk inc rsv hosp",
        "model_id": next(iter(CR.EXPORT_IDS.values())), "model": "GH"})
    z = zipfile.ZipFile(io.BytesIO(client.get(page + "/hub-files").content))
    rows = list(csv.DictReader(io.StringIO(
        z.read(z.namelist()[0]).decode())))
    assert {r["age_group"] for r in rows} == {"65+"}
    assert {r["location"] for r in rows} == {"US", "AZ"}


def test_the_command_line_takes_the_value(tmp_path):
    from typer.testing import CliRunner
    from flubnf.cli_datasets import dataset_app
    p = tmp_path / "rsv.csv"
    p.write_bytes(_ages())
    run = CliRunner().invoke
    out = run(dataset_app, ["validate", str(p)])
    assert out.exit_code == 1 and "choose one" in out.output
    out = run(dataset_app, ["import", str(p), "--part", "18-49"])
    assert out.exit_code == 0 and "age_group   18-49" in out.output


@pytest.mark.parametrize("n", [61, 200])
def test_a_column_of_many_values_is_no_choice(n):
    """An id column: its rows are duplicates, not n choices."""
    rows = ["date,group,id,value"] + [
        f"{LAST - timedelta(weeks=k)},A,{i},{i}" for i in range(n)
        for k in range(2)]
    rep = D.validate(("\n".join(rows) + "\n").encode())
    assert rep.codes[0] == "duplicate" and not rep.parts


def test_a_stray_row_in_a_split_file_is_reported_after_the_choice():
    raw = _ages()
    raw += raw.splitlines()[1] + b"\n"
    assert D.validate(raw).codes == ["part_required"]
    rep = D.validate(raw, part="0-4")
    assert rep.codes == ["duplicate"]
    assert "for 1 date/group" in rep.problems[0].message
    assert D.validate(raw, part="65+").ok
    # a column that differs in the stray row alone is no part of the choice
    raw = _ages(extra=(("source", lambda a, k: "x"),))
    raw += raw.splitlines()[1].replace(b",x", b",y") + b"\n"
    assert D.validate(raw).part_column == "age_group"
    # so is a file pasted twice
    twice = _ages() + b"\n".join(_ages().splitlines()[1:]) + b"\n"
    assert D.validate(twice).codes == ["part_required"]
    assert D.validate(twice, part="65+").codes == ["duplicate"]


def test_a_file_split_for_one_location_only():
    """The other locations hold one row a week, for all ages."""
    states = [f"S{i}" for i in range(50)]
    raw = _ages(("all",), locs=("US", *states))
    raw += b"\n".join(_ages(locs=("US",)).splitlines()[1:]) + b"\n"
    assert D.validate(raw).parts == ["0-4", "5-17", "18-49", "65+", "all"]
    assert len(D.validate(raw, part="all").summary["groups"]) == 51
    rep = D.validate(raw, part="0-4")
    assert rep.ok and rep.summary["groups"] == ["US"]
    assert ("50 of the file's 51 groups have no rows for age_group 0-4 and "
            "are left out: S0, S1, S2 ...") in rep.warnings
    # a value begun three weeks ago is one to choose
    raw = _ages(("0-4",)) + b"\n".join(
        _ages(("65+",), n=3).splitlines()[1:]) + b"\n"
    assert D.validate(raw).parts == ["0-4", "65+"]


def test_the_newest_weeks_a_choice_lacks_are_said():
    new = f"{LAST}".encode()
    lines = _ages().splitlines()
    # blank in the newest week
    raw = b"\n".join(x.replace(b",0-4,", b",,") if x.startswith(new)
                     else x for x in lines) + b"\n"
    rep = D.validate(raw, part="0-4")
    assert rep.ok and "(blank)" in rep.parts
    assert ("age_group 0-4 ends before the file's newest week in 2 groups "
            "(e.g., US: 2026-12-05, where the file goes on to 2026-12-12)."
            ) in rep.warnings
    # one group without it
    raw = b"\n".join(x for x in lines
                     if not x.startswith(new + b",AZ,0-4")) + b"\n"
    rep = D.validate(raw, part="0-4")
    assert any("newest week in 1 group (e.g., AZ: 2026-12-05" in w
               for w in rep.warnings)
    assert not any("newest week" in w
                   for w in D.validate(raw, part="65+").warnings)


def test_the_next_file_may_spell_the_value_another_way():
    def store(value):
        return D.ingest(_ages((value, "65+")), "RSV", kind="count",
                        part=value)
    old, new = store("Adult"), store("adult")
    assert (DU.part_of(old), DU.part_of(new)) == ("Adult", "adult")
    assert not any("file before was" in w
                   for w in DU.what_changed(old, new)[1])


def test_a_choice_that_starts_late_is_said():
    raw = _ages(("0-4",)) + b"\n".join(
        _ages(("65+",), n=6).splitlines()[1:]) + b"\n"
    rep = D.validate(raw, part="65+")
    assert any(w.startswith("age_group 65+ starts after the file's oldest "
                            "week in 2 groups (e.g., US: 2026-11-07, where "
                            "the file goes back to ") for w in rep.warnings)
    assert not any("oldest week" in w
                   for w in D.validate(raw, part="0-4").warnings)
    # the example is the group that lacks the most
    raw += f"{LAST - timedelta(weeks=9)},AZ,65+,5\n".encode()
    rep = D.validate(raw, part="65+")
    assert any("(e.g., US: 2026-11-07" in w for w in rep.warnings)


def test_a_value_spelled_two_ways_is_one():
    raw = _ages(("Adult",)).replace(b"2026-11-", b"2026-11-")
    raw = b"\n".join(
        x.replace(b"Adult", b"adult") if x.startswith(b"2026-12") else x
        for x in raw.splitlines()) + b"\n"
    raw += b"\n".join(_ages(("65+",)).splitlines()[1:]) + b"\n"
    rep = D.validate(raw)
    assert rep.parts == ["65+", "adult"]
    assert D.validate(raw, part="adult").summary["rows"] == 60
    # and so is the choice of it, which is named as the file has it
    rep = D.validate(raw, part="Adult")
    assert rep.ok and rep.part["label"] == "adult"


@pytest.mark.parametrize("weeks", [8, 70])
def test_a_column_of_report_dates_is_said_to_be_as_of_s(weeks):
    """Each week as it stood on several dates, under a name that is not one
    of as_of's, few or past the most a column to choose from holds."""
    rows = ["target_end_date,location,report_date,observation"]
    for i in range(weeks):
        seen = LAST - timedelta(weeks=i)
        rows += [f"{seen - timedelta(weeks=k)},US,{seen},{i + k}"
                 for k in range(4)]
    raw = ("\n".join(rows) + "\n").encode()
    rep = D.validate(raw)
    assert rep.codes == ["as_of_unnamed"] and not rep.parts
    assert rep.problems[0].kind == "Columns"
    assert "differ in report_date, a date" in rep.problems[0].message
    # and the way out it names is one
    rep = D.validate(raw.replace(b"report_date", b"as_of"))
    assert rep.ok and len(rep.summary["as_of"]) == weeks


@pytest.mark.parametrize("weeks", [30, 80])
def test_a_second_date_that_tells_nothing_apart_is_not_blamed(weeks):
    """A file pasted twice, whose rows hold their week's first day too."""
    lines = _ages(("x",), n=weeks, col="week_start").splitlines()
    rows = [lines[0]] + [
        x.replace(b",x,", b",%s," % str(date.fromisoformat(
            x[:10].decode()) - timedelta(days=6)).encode())
        for x in lines[1:]]
    raw = b"\n".join(rows + rows[1:]) + b"\n"
    (p,) = D.validate(raw).problems
    assert p.code == "duplicate" and "week_start" not in p.message
    assert D.validate(b"\n".join(rows) + b"\n").ok


def test_a_column_of_more_dates_than_values_drops_a_word(monkeypatch):
    """Past 60 dates one that is no date makes it a column of notes."""
    monkeypatch.setattr(PT, "MAX_VALUES", 3)
    rest = PT.Rest(["d"], set())
    days = [f"2026-01-{i:02}" for i in range(1, 9)]
    assert [rest.of([d])[0] for d in days] == days and rest.dates(0)
    assert rest.of([""]) == ("",) and rest.dates(0)
    assert rest.of(["soon"]) == ("",) and rest.values == [None]
    assert rest.of([days[0]]) == ("",)
    monkeypatch.setattr(PT, "MAX_DATES", 5)
    rest = PT.Rest(["d"], set())
    assert [rest.of([d])[0] for d in days] == days[:5] + [""] * 3


def test_two_crossed_columns_past_the_cap_are_not_listed():
    rows = ["target_end_date,location,a,b,observation"] + [
        f"{LAST - timedelta(weeks=k)},US,a{i},b{j},{i + j + k}"
        for k in range(3) for i in range(20) for j in range(20)]
    rep = D.validate(("\n".join(rows) + "\n").encode())
    assert rep.codes == ["duplicate"] and not rep.parts
    assert ("a and b differ between them: if each value is a series"
            in rep.problems[0].message)
    # twelve of the choices are named
    raw = _ages([str(i) for i in range(20)])
    assert "10, 11 and 8 more)" in D.validate(raw).problems[0].message


def test_a_row_number_is_no_choice():
    """30 rows pasted twice, numbered 0 to 59."""
    rows = [f"{LAST - timedelta(weeks=k)},A,{k}" for k in range(30)] * 2
    raw = "\n".join(["date,group,value,row"] + [
        f"{x},{i}" for i, x in enumerate(rows)]) + "\n"
    rep = D.validate(raw.encode())
    assert rep.codes == ["duplicate"] and not rep.parts


def test_a_pair_is_kept_by_files_that_hold_less():
    """Read for "65+, male": the next file holds men alone, or that pair
    alone; its hub files still have both columns."""
    def raw(ages, sexes):
        return ("\n".join(["target_end_date,location,age,sex,observation"] + [
            f"{LAST - timedelta(weeks=k)},US,{a},{s},{k}"
            for a in ages for s in sexes for k in range(9)])
            + "\n").encode()
    for ages, sexes in ((("0-4", "65+"), ("female", "male")),
                        (("0-4", "65+"), ("male",)), (("65+",), ("male",))):
        rep = D.validate(raw(ages, sexes), part="65+, male")
        assert rep.ok, rep.problems
        assert rep.part == {"columns": ["age", "sex"],
                            "values": ["65+", "male"], "label": "65+, male"}


def test_a_column_named_as_a_hub_file_s_own_is_left_out_and_said():
    raw = _ages(col="Horizon", n=60)
    ds = D.ingest(raw, "H", part="65+", kind="count")
    assert any(w.startswith("Horizon is also a hub forecast file's own")
               for w in ds.meta["warnings"])
    q = {"US": {"0": {float(L): 5.0 for L in CR.SB.QUANTILES}}}
    rows = CR.export_rows(q, ds, str(LAST), integer=True)
    assert "Horizon" not in rows[0] and rows[0]["horizon"] == 0


def test_a_range_a_spreadsheet_made_a_date_is_said():
    rep = D.validate(_ages(("4-Jan", "17-May", "65+")))
    assert rep.codes == ["part_required"]
    assert any("holds 4-Jan, 17-May: a range such as 1-4" in w
               for w in rep.warnings)
