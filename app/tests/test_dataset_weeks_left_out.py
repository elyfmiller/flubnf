"""A hub's file may leave out the weeks a location did not report (whole
summers, in Europe's sentinel systems): read as a blank value is, and said
(app/core/datasets/checks._check_structure)."""
import re
from datetime import date, timedelta

import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core.runs import RunSpec, default_season_start
from app.ui.dataset_upload import SPARK_W
from test_datasets_ui import client, isolated        # noqa: F401
from test_week_ticks import TEMPLATES, _node, needs_node

LAST = date(2026, 12, 20)                             # a Sunday
HEAD = "target,location,truth_date,year_week,value,data_source"


def _summer(d) -> bool:
    return 18 <= d.isocalendar()[1] <= 39


def _europe(blank=False, n=235, head=HEAD, step=1) -> bytes:
    """Rates by country, weeks ending on Sundays, as the RespiCast hubs'
    target-data/latest-ILI_incidence.csv: AT and BE without their summers
    (or with them ``blank``), FR whole."""
    rows = [head]
    for k, loc in enumerate(("AT", "BE", "FR")):
        for i in range(0, n, step):
            d = LAST - timedelta(weeks=i)
            v = 100 + (d.toordinal() // 7 * 7 + 31 * k) % 90 + 0.5
            if loc != "FR" and _summer(d):
                if not blank:
                    continue
                v = ""
            rows.append(f"ILI incidence,{loc},{d},w,{v},ERVISS")
    return ("\n".join(rows) + "\n").encode()


def _note(raw) -> str:
    """The one notice on weeks with no row, "" for none; the file is read."""
    rep = D.validate(raw)
    assert rep.ok, rep.problems
    (w,) = [w for w in rep.warnings if "no row" in w] or [""]
    return w


def _without(raw, *rows) -> bytes:
    """A file without the rows that start so, group and date."""
    return b"\n".join(x for x in raw.splitlines() if not any(
        f",{g},{d}," in x.decode() for g, d in rows)) + b"\n"


def test_a_summer_left_out_is_not_reported():
    # 2022's summer is before the first row, so it is not left out
    gone = sum(_summer(d) and d.year > 2022 for d in (
        LAST - timedelta(weeks=i) for i in range(235)))
    assert _note(_europe()) == (
        f"{2 * gone} weeks have no row, in 2 of 3 groups. AT has the most, "
        f"{gone}: most in a row 2023-05-07 to 2023-10-01. They are read as "
        "not reported, and nothing is filled in.")
    # the group with the most is named, not the first, with its longest run
    assert (f"BE has the most, {gone + 1}: most in a row 2023-05-07 to"
            ) in _note(_without(_europe(), ("BE", "2023-01-15")))
    # what is there is still checked
    twice = _europe() + _europe().splitlines()[1] + b"\n"
    assert D.validate(twice).codes == ["duplicate"]


def test_one_group_with_weeks_left_out_is_named():
    raw = b"\n".join(x for x in _europe().splitlines()
                     if b",FR," in x or x.startswith(b"target")) + b"\n"
    assert _note(raw) == ""
    one = ("FR", LAST - timedelta(weeks=40))
    assert _note(_without(raw, one)) == (
        f"1 week has no row, in FR: {one[1]}. It is read as not reported, "
        "and nothing is filled in.")
    two = [("FR", LAST - timedelta(weeks=k)) for k in (40, 41)]
    assert _note(_without(raw, *two)).startswith(
        f"2 weeks have no row, in FR: {two[1][1]} to {two[0][1]}. They are")
    assert _note(_without(raw, one, ("FR", LAST - timedelta(weeks=9)))
                 ).startswith("2 weeks have no row, in FR, most in a row ")


def _stored(ds) -> dict:
    """A stored dataset's data files, by name, but for the upload itself."""
    return {str(p.relative_to(ds.path)): p.read_bytes()
            for p in sorted(ds.path.rglob("*.csv")) if p.name != "source.csv"}


def test_it_is_stored_as_the_same_file_with_blanks():
    """So everything that reads a dataset sees no difference: the models,
    replays, the next file's notice and the charts. In snapshots too, where
    a week each leaves out is counted once."""
    none = ("AT", "BE", "FR")
    week = LAST - timedelta(weeks=30)            # no group reports it
    left = _without(_europe(n=60), *((g, week) for g in none))
    blank = b"\n".join(
        (x.rsplit(b",", 2)[0] + b",,ERVISS" if f",{week},".encode() in x
         else x) for x in _europe(True, n=60).splitlines()) + b"\n"
    a, b = (D.ingest(x, n, kind="rate") for x, n in ((left, "a"),
                                                     (blank, "b")))
    assert _stored(a) == _stored(b) and len(_stored(a)) == 3
    assert week - timedelta(days=1) not in map(
        date.fromisoformat, a.forecast_dates())

    def vintages(raw):
        head, *rows = raw.decode().splitlines()
        return "\n".join([head + ",as_of"] + [
            f"{r},{asof}" for asof in ("2026-12-20", "2026-12-27")
            for r in rows]).encode() + b"\n"
    a, b = (D.ingest(vintages(x), n, kind="rate")
            for x, n in ((left, "c"), (blank, "d")))
    assert _stored(a) == _stored(b) and len(_stored(a)) == 4
    assert _note(vintages(left)) == _note(left)
    # a snapshot short of weeks the one before holds
    last = vintages(_europe(n=60)).splitlines()
    short = b"\n".join(x for x in last if not (
        b",FR," in x and x.endswith(b"2026-12-27")
        and b",2026-11-" in x)) + b"\n"
    assert _note(short).endswith("Another snapshot holds 5 of them.")
    assert "snapshot" not in _note(left)


def test_it_forecasts_as_the_same_file_with_blanks(tmp_path):
    week = str(LAST - timedelta(days=1))
    got = []
    for blank in (False, True):
        ds = D.ingest(_europe(blank), "ILI", kind="rate")
        spec = RunSpec(engine="analogue", locations=list(ds.groups),
                       forecast_date=week,
                       season_start=default_season_start(week),
                       extra={"dataset": ds.ref(), "oracle": "none"})
        o, _ = CR.run(spec, ds, tmp_path / str(blank))
        assert not o.get("abstained")
        (path,) = o["exports"].values()
        got.append(open(path, "rb").read())
    assert got[0] == got[1] and got[0].count(b"\n") > 200


def test_its_dates_are_the_ends_of_iso_weeks():
    """truth_date: "the last day of the truth week (Sunday)". Under a plain
    date a Sunday is read as a week's first day, a week later."""
    rep = D.validate(_europe())
    assert rep.guess["date"] and rep.summary["last"] == "2026-12-19"
    assert rep.summary["date_shift_days"] == -1
    plain = _europe(head=HEAD.replace("truth_date", "date"))
    assert D.validate(plain).summary["last"] == "2026-12-26"


def _every(raw, group, step) -> bytes:
    """A file with only every step-th row of a group."""
    seen, out = 0, []
    for x in raw.splitlines():
        if f",{group},".encode() in x:
            seen += 1
            if seen % step != 1:
                continue
        out.append(x)
    return b"\n".join(out) + b"\n"


@pytest.mark.parametrize("step", [2, 4])
def test_a_location_that_is_not_weekly_is_refused_and_named(step):
    rep = D.validate(_every(_europe(), "BE", step))
    assert rep.codes == ["gap"]
    assert ("BE never has two weeks in a row: FluBNF reads weekly data."
            in rep.problems[0].message)
    rep = D.validate(_europe(step=step))
    assert rep.codes == ["gap"]
    assert "AT, BE, FR never have two weeks" in rep.problems[0].message


def test_a_location_that_has_just_begun_may_skip_its_first_weeks():
    """As Croatia and Switzerland did in RespiCast's file of 2022 and 2023,
    whose first four rows are 3 to 5 weeks apart."""
    def begun(*weeks):
        rows = [x for x in _europe().splitlines() if b",BE," not in x]
        return b"\n".join(rows + [
            f"ILI incidence,BE,{LAST - timedelta(weeks=w)},w,1.5,ERVISS"
            .encode() for w in weeks]) + b"\n"
    assert "in 2 of 3 groups" in _note(begun(0, 3, 5, 8))
    assert "in 2 of 3 groups" in _note(begun(0, 3, 5, 8, 10, 12))
    assert D.validate(begun(0, 3, 5, 8, 10, 12, 14)).codes == ["gap"]


def test_a_file_most_of_whose_weeks_are_missing_is_refused():
    """More steps over a gap than of one week, though no location is
    without two weeks in a row."""
    def file(days):
        return ("target_end_date,location,observation\n" + "".join(
            f"{date(2025, 12, 27) + timedelta(weeks=w)},US,{w}\n"
            for w in days)).encode()
    assert _note(file([0, 1, 3, 4, 6]))              # 2 gaps in 4 steps
    rep = D.validate(file([0, 1, 3, 5, 6, 8]))       # 3 in 5
    assert rep.codes == ["gap"]
    assert ("More than half of the steps from one row to the next skip a "
            "week") in rep.problems[0].message


def test_a_file_of_dates_groups_and_values_holds_every_week():
    raw = _europe(head=HEAD.replace("location", "target_group"))
    rep = D.validate(raw)
    assert rep.codes == ["gap"]
    assert ("If those weeks were not reported, give the file in the hubverse "
            "format (target_end_date, location, observation)"
            ) in rep.problems[0].message


def test_a_truth_date_beside_the_weeks_own_date_is_not_it():
    """It was ignored before it was known, and the day a value was
    published is one thing it may be."""
    for name in ("date", "target_end_date"):
        raw = _europe(head=HEAD.replace("truth_date", name).replace(
            "year_week", "truth_date"))
        rep = D.validate(raw.replace(b",w,", b",2026-12-24,"))
        assert rep.ok, rep.problems


def test_dates_that_read_both_ways_leave_out_no_week():
    """The first days of three months, as day/month/year: read month first
    they are weeks of January and later with weeks between them missing."""
    days = ["01/02/2025", "01/09/2025", "02/06/2025", "02/13/2025"]
    good = "target_end_date,location,observation\n" + "".join(
        f"{d},US,{i}\n" for i, d in enumerate(days))
    assert D.validate(good.encode()).ok            # a day past 12: month first
    days = ["01/02/2025", "01/09/2025", "02/06/2025"]
    raw = "target_end_date,location,observation\n" + "".join(
        f"{d},US,{i}\n" for i, d in enumerate(days))
    rep = D.validate(raw.encode())
    (p,) = [p for p in rep.problems if p.code == "gap"]
    assert "can be read day first too" in p.message


def _lines(raw, group) -> list:
    """The preview's lines for one group, each as its (x, y) points."""
    page = client.post("/data/datasets/check", files={
        "file": ("f.csv", raw)}, data={"name": "x"}).json()["html"]
    (fig,) = [f for f in page.split('<figure class="dsspark">')[1:]
              if f"<title>{group}:" in f]
    return [[tuple(map(float, xy.split(","))) for xy in x.split('"')[0].split()]
            for x in fig.split("</svg>")[0].split('points="')[1:]]


def test_the_preview_does_not_draw_across_weeks_left_out():
    raw = _europe()
    assert len(_lines(raw, "FR")) == 1
    at = _lines(raw, "AT")
    assert len(at) == 5                      # four summers after 2022's
    assert all(a[-1][0] < b[0][0] for a, b in zip(at, at[1:]))
    # a week reported alone is drawn
    rows = raw.decode().splitlines()
    near = [str(LAST - timedelta(weeks=i)) for i in (1, 3)]
    rows = [r for r in rows if not (",FR," in r and any(d in r
                                                       for d in near))]
    fr = _lines("\n".join(rows + [""]).encode(), "FR")
    assert len(fr) == 3
    assert fr[1][0][0] < fr[1][1][0] and fr[1][0][1] == fr[1][1][1]


def test_a_long_series_is_thinned_and_keeps_its_ends():
    raw = _europe(n=1200)
    (fr,) = _lines(raw, "FR")
    assert 300 < len(fr) <= 401
    assert fr[0][0] == 2.0 and fr[-1][0] == SPARK_W - 2.0
    assert len(_lines(raw, "AT")) > 20


@needs_node
def test_a_chart_breaks_where_weeks_were_not_reported():
    got = _node('F.broken({x:["2026-05-02","2026-05-09","2026-10-03",'
                '"2026-11-07","2026-11-14"],y:[1,2,3,4,5],mode:"lines",'
                'name:"AT",customdata:["a","b","c","d","e"],'
                'line:{color:"#123456"}})')
    assert got["y"] == [1, 2, None, 3, None, 4, 5] and got["name"] == "AT"
    assert len(got["x"]) == len(got["customdata"]) == 7
    # the week alone has no line, so it is marked
    assert got["mode"] == "lines+markers"
    assert got["marker"] == {"size": [0, 0, 0, 5, 0, 0, 0],
                             "color": "#123456"}
    # weeks of a season, by number; a whole series is left as it is
    got = _node('F.broken({x:[1,2,6,7],y:[1,2,3,4],mode:"lines"})')
    assert got["y"] == [1, 2, None, 3, 4] and got["mode"] == "lines"
    assert "marker" not in got
    got = _node('F.broken({x:["2026-05-02","2026-05-09"],y:[1,2]})')
    assert got["y"] == [1, 2]


@pytest.mark.parametrize("page,call,traces", [
    ("_dataset_run.html", "FluCharts.broken(",
     ["name:'observed (as of ", "name:'later data'"]),
    ("retro_dataset.html", "FluCharts.broken(", ["name:'the dataset'"]),
    ("data.html", "brk(", ["name:VLOC,", "name:k,"]),
    ("forecast.html", "brk(", ["name:loc}", "name:k,",
                               "name:'observed (as of ",
                               "name:'settled outcome'"])])
def test_every_chart_of_a_datasets_weeks_breaks_there(page, call, traces):
    text = (TEMPLATES / page).read_text(encoding="utf-8")
    for name in traces:
        (at,) = [m.start() for m in re.finditer(re.escape(name), text)]
        # the trace's own opening brace, wrapped
        assert text[:text.rindex("{x:", 0, at)].endswith(call), name
    if call == "brk(":          # the hub's own charts are drawn as they were
        assert "?FluCharts.broken(t):t;" in text
