"""Export files are dated the day the upload's own weeks end
(app/core/custom_run.week_end_offset).

Every week is stored under a Saturday, the end of an MMWR week. A hub whose
weeks end on Sundays (ISO weeks) takes files dated Sundays: a column named
for week ends keeps its own day, a column of week starts ends six days after
its dates, and any other column gives Saturdays, which the run page says.
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date, timedelta

import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core import runs as runs_mod
from app.core import submit as SB
from app.ui import datasets_ui as DU

from test_datasets_ui import client, isolated          # noqa: F401

LAST = date(2024, 3, 2)                                # a Saturday


def hub_file(header: str, days: int, weeks: int = 30) -> bytes:
    """A hub's time series, two locations, its dates `days` from the
    Saturday each week is stored under."""
    rows = [f"wk inc flu hosp,{LAST - timedelta(days=7 * w - days)},{loc},"
            f"{40 + (w * 7) % 30}" for loc in ("DE", "FR") for w in range(weeks)]
    return ("\n".join([f"target,{header},location,observation", *rows])
            + "\n").encode()


@pytest.mark.parametrize("header,days,ends", [
    ("target_end_date", 0, 0), ("target_end_date", 1, 1),    # Sat, Sunday
    ("target_end_date", 2, 2), ("target_end_date", 3, 3),    # Mon, Tuesday
    ("week_ending", -3, -3), ("target_end_date", -1, -1),    # Wed, Friday
    ("week_start", -6, 0), ("week_start", -5, 1),            # Sun, Monday
    ("week_start", -4, 2), ("week_start", -3, 3),            # Tue, Wednesday
    ("date", -5, 1),                      # Mondays: ISO weeks, to Sunday
    ("date", -6, 0), ("date", -1, 0), ("date", 0, 0)])
def test_an_export_is_dated_the_day_the_files_weeks_end(header, days, ends,
                                                        tmp_path):
    ds = D.ingest(hub_file(header, days), "Hub", kind="count",
                  columns={"date": header})
    assert ds.meta["date_range"][-1] == LAST.isoformat()
    q = {h: {float(L): 10.0 + i for i, L in enumerate(SB.QUANTILES)}
         for h in ("0", "3")}
    rows = CR.export_rows({"DE": q}, ds, LAST.isoformat(), integer=True)
    ref = LAST + timedelta(days=7 + ends)
    assert {r["reference_date"] for r in rows} == {ref.isoformat()}
    assert {(r["horizon"], r["target_end_date"]) for r in rows} == {
        (0, ref.isoformat()), (3, (ref + timedelta(days=21)).isoformat())}
    p = CR.write_export(rows, "FluBNF-Groundhog", tmp_path, "location")
    assert p.name == f"{ref.isoformat()}-FluBNF-Groundhog.csv"
    said = DU._export_days([{"name": p.name}], ds)
    if ends:
        day = f"{ref:%A}"
        assert said == f"Dated by week-ending {day}s, as your file's weeks end."
        assert DU._export_days([{"name": p.name}], None) == said
    elif days:
        assert said == ("Dated by week-ending Saturdays; your file's dates "
                        f"are {LAST + timedelta(days=days):%A}s.")
    else:
        assert said == ""


def test_a_sunday_week_after_its_as_of_is_said_by_the_day_it_is_written():
    raw = ("as_of,target_end_date,location,observation\n" + "".join(
        f"2024-03-02,{date(2024, 3, 3) - timedelta(weeks=w)},DE,{40 + w}\n"
        for w in range(6))).encode()
    rep = D.validate(raw)
    assert rep.codes == ["as_of_before_date"]
    assert "2024-03-03 in as_of 2024-03-02 (DE)" in rep.problems[0].message
    assert "week ending 2024-03-02" not in rep.problems[0].message
    # on its own Sunday the week has ended
    assert D.validate(raw.replace(b"2024-03-02,", b"2024-03-03,")).ok


def test_a_hub_with_sunday_weeks_gets_its_own_days_back():
    """Upload to zip: the dates that come out are Sundays, the week after
    the file's newest and the three after it."""
    ds = D.ingest(hub_file("target_end_date", 1, 230), "ISO", kind="count")
    client.post("/run/dataset", data={
        "dataset": ds.id, "forecast_date": LAST.isoformat(),
        "locations": "all", "engine": "analogue"})
    row = runs_mod.Ledger().rows(1)[0]
    assert row["status"] == "ok", row
    page = f"/runs/{row['run_id']}"
    assert "Dated by week-ending Sundays, as your file&#39;s weeks end." \
        in client.get(page).text
    client.post(page + "/hub-names", data={
        "team": "Lab", "target": "wk inc flu hosp",
        "model_id": "FluBNF-Groundhog", "model": "GH"})
    r = client.get(page + "/hub-files")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    assert z.namelist() == ["Lab-GH/2024-03-10-Lab-GH.csv"]
    rows = list(csv.DictReader(io.StringIO(
        z.read(z.namelist()[0]).decode())))
    assert {x["reference_date"] for x in rows} == {"2024-03-10"}
    assert sorted({x["target_end_date"] for x in rows}) == [
        "2024-03-10", "2024-03-17", "2024-03-24", "2024-03-31"]
