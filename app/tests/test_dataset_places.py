"""A locations file beside the data (app/core/datasets/places.py): a hub
keeps its names and populations in auxiliary-data/locations.csv, apart from
the values, and the filter needs the populations."""
from datetime import date, timedelta

import pytest

from app.core import datasets as D
from app.ui import datasets_ui as DU
from test_datasets_ui import client, isolated        # noqa: F401

LAST = date(2026, 12, 12)
LOCATIONS = (b'abbreviation,location,location_name,population\n'
             b'US,US,US,"331,000,000"\nAL,01,Alabama,5024279\n'
             b'CA,06,California,39538223\nWY,56,Wyoming,576851\n')


def _hub(codes=("01", "06"), n=30, last=LAST, extra=None) -> bytes:
    """A hub's time series: codes, and no name and no population; or with
    ``extra``, (header, {code: cell})."""
    head = "target_end_date,location,observation"
    rows = []
    for c in codes:
        for k in range(n):
            d = last - timedelta(weeks=k)
            row = f"{d},{c},{40 + (d.toordinal() // 7 + len(c)) % 30}"
            rows.append(row + (f",{extra[1][c]}" if extra else ""))
    return ("\n".join([head + (f",{extra[0]}" if extra else "")] + rows)
            + "\n").encode()


def _places(raw=LOCATIONS, name="locations.csv"):
    return D.read_places(raw, name)


def _codes(raw, places=LOCATIONS, **kw):
    rep = D.validate(raw, places=D.read_places(places, "locations.csv"), **kw)
    return rep.codes


def test_a_hub_file_and_its_locations_make_a_dataset_the_filter_can_fit():
    plain = D.ingest(_hub(), "Hub", filename="h.csv")
    assert not plain.has_population and plain.groups == ["01", "06"]
    ds = D.ingest(_hub(), "Hub", filename="h.csv", places=_places())
    assert ds.id != plain.id and ds.pf_eligible
    assert ds.populations == {"Alabama": 5024279, "California": 39538223}
    assert ds.meta["warnings"][0] == (
        "Populations and names from locations.csv.")
    # the codes are the hub's still, for the files that go back to it
    assert [g["source_key"] for g in ds.meta["groups"]] == ["01", "06"]
    # the same bytes and table: the one stored; another table, another
    assert D.ingest(_hub(), "Hub", filename="h.csv",
                    places=_places(name="other.csv")).id == ds.id
    more = LOCATIONS.replace(b"5024279", b"5100000")
    assert D.ingest(_hub(), "Hub", filename="h.csv",
                    places=_places(more)).id != ds.id


def test_an_id_from_before_locations_files_is_the_same():
    """The id flubnf-2.0 gave this file before there were any."""
    ds = D.ingest(_hub(), "Hub", filename="h.csv")
    assert ds.id == "hub-f825c5c2ae3e"
    assert "places" not in ds.meta["options"]


@pytest.mark.parametrize("key,codes", [
    ("location", ("01", "06")), ("abbreviation", ("AL", "ca")),
    ("location_name", ("Alabama", "california"))])
def test_a_location_is_found_by_code_abbreviation_or_name(key, codes):
    rep = D.validate(_hub(codes), places=_places())
    assert rep.ok, rep.problems
    assert {r[5] for r in rep.records} == {5024279, 39538223}
    assert rep.summary["groups"] == ["Alabama", "California"]


def test_a_code_that_lost_its_leading_zero_is_found():
    rep = D.validate(_hub(("1", "6")), places=_places())
    assert rep.summary["groups"] == ["Alabama", "California"]
    # not where two codes are that number
    two = LOCATIONS + b"X,001,Elsewhere,10\n"
    assert _codes(_hub(("1", "6")), two) == ["places_missing"]


def test_a_plain_file_of_groups_takes_populations_too():
    raw = b"date,group,value\n" + b"\n".join(
        f"{LAST - timedelta(weeks=k)},{g},{30 + k}".encode()
        for g in ("Alabama", "Wyoming") for k in range(9)) + b"\n"
    rep = D.validate(raw, places=_places())
    assert rep.summary["has_population"]
    assert rep.warnings[0] == "Populations from locations.csv."


def test_what_the_data_file_holds_is_never_replaced():
    raw = _hub(extra=("population", {"01": 7, "06": 8}))
    rep = D.validate(raw, places=_places())
    assert {r[5] for r in rep.records} == {7, 8}
    assert ("The data file holds its own populations: those of "
            "locations.csv were not used.") in rep.warnings
    assert rep.summary["groups"] == ["Alabama", "California"]
    rep = D.validate(_hub(extra=("location_name", {"01": "A", "06": "C"})),
                     places=_places())
    assert rep.summary["groups"] == ["A", "C"]
    assert rep.summary["has_population"]


def test_a_location_without_a_population_is_named():
    rep = D.validate(_hub(("01", "72")), places=_places())
    assert rep.codes == ["places_missing"]
    assert rep.problems[0].message == (
        "locations.csv gives no population for 1 of the 2 locations (e.g., "
        "72). Add them to it, or leave it out.")
    assert D.problem_groups(rep.problems)[0][0] == "Locations file"
    na = LOCATIONS.replace(b"5024279", b"NA")
    assert _codes(_hub(), na) == ["places_missing"]
    assert _codes(_hub(("72", "78"))) == ["places_none"]
    # a table of names alone gives the names, and says so
    names = b"location,location_name\n01,Alabama\n06,California\n"
    rep = D.validate(_hub(), places=_places(names))
    assert rep.ok and not rep.summary["has_population"]
    assert rep.summary["groups"] == ["Alabama", "California"]
    assert ("locations.csv has no population column, so it gives names "
            "alone.") in rep.warnings


@pytest.mark.parametrize("said", ["250.000", "1.000", "0.5", "0", "-5",
                                  "5 024 279", "5\u00a0024\u00a0279",
                                  "5'024'279", "about 5 million",
                                  "3.95E+07", "5e6"])
def test_a_population_that_is_no_whole_number_is_never_guessed_at(said):
    for sep in ",;\t":
        rows = [f"location{sep}population", f"01{sep}{said}", f"06{sep}900"]
        raw = "\n".join(rows).encode()
        if sep != "," and said.endswith("000"):
            with pytest.raises(D.DatasetError, match="reads two ways"):
                _places(raw)
            continue
        rep = D.validate(_hub(), places=_places(raw))
        assert rep.codes == ["places_population"], (sep, rep.problems)
        assert f"{said} for 01" in rep.problems[0].message.replace(
            "\\xa0", "\u00a0")
    # of a location the data does not hold, it is nobody's
    rows = ["location,population", "01,5", "06,900", f'72,"{said}"']
    assert D.validate(_hub(), places=_places("\n".join(rows).encode())).ok


@pytest.mark.parametrize("raw", [
    b"location,population\n01,5,024,279\n06,39,538,223\n",
    b"location,population,note\n01,5,024,279\n06,900,\n"])
def test_a_population_split_by_its_own_comma_is_refused(raw):
    with pytest.raises(D.DatasetError) as e:
        _places(raw)
    assert "a comma inside a number or a name splits" in str(e.value)
    assert '"5,024,279" or 5024279' in str(e.value)


def test_two_numbers_that_could_be_one_are_refused_where_nothing_tells():
    for raw in (b"location,population,note\n01,24,279\n06,900,\n",
                b"location,population,a,b\n01,5,024,279\n06,39,538,223\n",
                b"location,population,beds\n01,850,120\n06,640,200\n"):
        with pytest.raises(D.DatasetError, match="could be one population or"):
            _places(raw)
    with pytest.raises(D.DatasetError) as e:
        _places(b"location,population,beds\n01,850,120\n06,640,200\n")
    assert str(e.value).endswith(
        "reads two ways: 850,120 could be one population or 850 and the beds "
        "120. Write populations without separators, 850120, or put "
        "population last if they are two columns.")
    # a column with something of its own is one
    for raw in (b"location,population,beds\n01,850,120\n06,12000,n/a\n",
                b"location,population,beds\n01,850,120\n06,12000,75\n",
                b"location,population,area\n01,850,120\n06,640,20.5\n",
                b"location,beds,population\n01,120,850\n06,200,640\n",
                b"location;population;beds\n01;850;120\n06;640;200\n"):
        rep = D.validate(_hub(), places=_places(raw))
        assert rep.ok and 850 in {x[5] for x in rep.records}, rep.problems


def test_dots_that_separate_thousands_need_one_that_says_so():
    # 1.234.567 has one reading, so 250.000 beside it does too
    rep = D.validate(_hub(), places=_places(
        b"location;population\n01;1.234.567\n06;250.000\n"))
    assert {x[5] for x in rep.records} == {1234567, 250000}
    with pytest.raises(D.DatasetError) as e:
        _places(b"location;population\n01;250,000\n06;120,000\n")
    assert "reads two ways" in str(e.value)


def test_a_name_no_group_may_have_or_two_would_share_leaves_the_code():
    raw = (b"location,location_name,population\n01,all,5\n06,Same,6\n"
           b"56,same,7\n72,06,8\n78,Guam <x>,9\n66,Guam,10\n")
    rep = D.validate(_hub(("01", "06", "56", "72", "78", "66")),
                     places=_places(raw))
    assert rep.ok, rep.problems
    assert rep.summary["groups"] == ["01", "06", "56", "72", "78", "Guam"]


@pytest.mark.parametrize("raw,says", [
    (b"PK\x03\x04\x00\x00", "is not text"),
    (b"", "holds no rows"), (b"location,population\n", "holds no rows"),
    (b"place,people\nx,1\n", "needs a location column"),
    (b"location,pop,population\n01,5,6\n", "could be the same one: pop, "),
    (b"location,population,population\n01,5,6\n", "2 columns that could"),
    (b"x" * (D.PLACES_BYTES + 1), "is larger than 5 MB")],
    ids=["zip", "empty", "header", "columns", "two", "same", "big"])
def test_a_table_that_is_not_one_is_refused_in_words(raw, says):
    with pytest.raises(D.DatasetError) as e:
        _places(raw)
    assert str(e.value).startswith("The locations file (locations.csv) ")
    assert says in str(e.value)
    assert e.value.report.codes == ["places_file"]


@pytest.mark.parametrize("raw,code", [
    (b"location,population\n01,5\n01,6\n06,7\n", "01"),
    (b"location,year,population\n01,2020,5\n01,2021,6\n06,2020,7\n", "01"),
    (b"fips,location_name,population\n1,Washington,5\n2,Washington,6\n",
     "Washington"),
    (b"location,abbreviation,population\n1,WA,5\n2,WA,6\n", "WA"),
    (b"location,abbreviation,population\n,WA,5\n,WA,6\n", "WA")])
def test_a_location_on_two_rows_that_differ_is_refused(raw, code):
    rep = D.validate(_hub((code,)), places=_places(raw))
    assert rep.codes == ["places_twice"]
    assert "on more than one row" in rep.problems[0].message
    # two rows that say the same are one; one no data row names is nobody's
    same = raw.replace(b",6\n", b",5\n")
    assert D.validate(_hub((code,)), places=_places(same)).ok
    assert D.validate(_hub(("X",)), places=_places(
        raw + b"X" + b"," * (raw.split(b"\n")[0].count(b",") - 1)
        + b",9\n")).ok


@pytest.mark.parametrize("head", ["Population 2023", "Total population",
                                  "population_estimate", "POP"])
def test_a_population_column_is_known_by_its_usual_names(head):
    rep = D.validate(_hub(), places=_places(
        f"location,{head}\n01,5\n06,7\n".encode()))
    assert rep.summary["has_population"], rep.warnings


def test_other_encodings_and_separators_are_read():
    semi = "location;location_name;population\n01;Córdoba;1.234.567\n" \
           "06;Jaén;627.190\n"
    for raw in (semi.encode("cp1252"), semi.encode("utf-16"),
                b"\xef\xbb\xbf" + semi.encode()):
        rep = D.validate(_hub(), places=_places(raw))
        assert rep.summary["groups"] == ["Córdoba", "Jaén"]
        assert {r[5] for r in rep.records} == {1234567, 627190}


def test_a_file_of_one_series_reads_as_it_did():
    raw = b"date,cases\n" + b"\n".join(
        f"{LAST - timedelta(weeks=k)},{30 + k}".encode()
        for k in range(9)) + b"\n"
    rep = D.validate(raw, places=_places())
    assert rep.ok and not rep.places and not rep.summary["has_population"]


def test_snapshots_take_one_table():
    files = [(f"{LAST - timedelta(weeks=k)}.csv",
              _hub(last=LAST - timedelta(weeks=k))) for k in (0, 1, 2)]
    ds = D.ingest_snapshots(files, "Hub", places=_places())
    assert ds.vintage_true and ds.pf_eligible
    assert ds.populations["Alabama"] == 5024279
    assert ds.meta["options"]["places"]["filename"] == "locations.csv"
    # one file's own populations beside the table's in the others: refused
    own = _hub(last=LAST - timedelta(weeks=3),
               extra=("population", {"01": 7, "06": 8}))
    rep = D.validate_snapshots(
        [*files, (f"{LAST - timedelta(weeks=3)}.csv", own)], places=_places())
    assert rep.codes == ["snapshot_columns"]
    # names in one file: the id still says what the table gave the others
    named = _hub(last=LAST - timedelta(weeks=3), extra=(
        "location_name", {"01": "Alabama", "06": "California"}))
    files.append((f"{LAST - timedelta(weeks=3)}.csv", named))
    a = D.ingest_snapshots(files, "Hub", places=_places())
    more = LOCATIONS.replace(b"5024279", b"5100000")
    b = D.ingest_snapshots(files, "Hub", places=_places(more))
    assert a.id != b.id and b.populations["Alabama"] == 5100000


def test_two_targets_ask_for_one_first():
    head, *rows = _hub().decode().split()
    raw = ("\n".join([f"{head},target"] + [f"{r},{t}" for t in ("a", "b")
                                           for r in rows]) + "\n").encode()
    assert _codes(raw) == ["target_required"]
    assert _codes(raw, target="a") == []


# ------------------------------------------------------------- the console

def _post(raw, name="Hub", url="/data/datasets", loc=None, **data):
    files = {"file": ("hub.csv", raw)}
    if loc is not None:
        files["locations"] = ("locations.csv", loc)
    return client.post(url, files=files, data={"name": name, **data})


def test_the_box_checks_and_stores_with_the_table():
    page = client.get("/data?tab=own").text
    assert 'type="file" name="locations" id="dsup-data-loc"' in page
    got = _post(_hub(), url="/data/datasets/check").json()
    assert "Add a population column or a locations file" in got["html"]
    got = _post(_hub(), url="/data/datasets/check", loc=LOCATIONS).json()
    assert got["ok"] and "Populations and names from locations.csv." \
        in got["html"]
    assert "needs a population" not in got["html"]
    r = _post(_hub(), loc=LOCATIONS)
    assert r.status_code == 200
    (ds,) = D.list_datasets()
    assert ds.populations == {"Alabama": 5024279, "California": 39538223}


def test_a_table_fits_beside_the_largest_file():
    assert DU.FORM_SLACK > D.PLACES_BYTES


def test_a_refused_table_is_said_by_the_check_and_the_store():
    got = _post(_hub(), url="/data/datasets/check", loc=b"a,b\n1,2\n").json()
    assert not got["ok"] and "needs a location column" in got["html"]
    r = _post(_hub(), loc=b"a,b\n1,2\n")
    assert r.status_code == 422 and "needs a location column" in r.text
    assert D.list_datasets() == []


def test_next_weeks_file_keeps_the_table_of_the_one_before():
    _post(_hub(), loc=LOCATIONS)
    (a,) = D.list_datasets()
    nxt = _hub(n=31, last=LAST + timedelta(weeks=1))
    got = _post(nxt, name=" hub", url="/data/datasets/check").json()
    assert ("Populations and names from locations.csv, kept from the file "
            "stored before under this name.") in got["html"]
    _post(nxt, name="hub")
    b = next(d for d in D.list_datasets() if d.id != a.id)
    assert b.populations == a.populations and b.groups == a.groups
    # and the one after it, from that one
    _post(_hub(n=32, last=LAST + timedelta(weeks=2)))
    c = next(d for d in D.list_datasets() if d.id not in (a.id, b.id))
    assert c.populations == a.populations
    # a location the table never held: no population is kept, and said
    new = _hub(("01", "06", "56"), n=33, last=LAST + timedelta(weeks=3))
    got = _post(new, url="/data/datasets/check").json()
    assert got["ok"] and ("gives no population for 1 of the 3 locations "
                          "(e.g., 56), so none is used: give a locations "
                          "file that holds them all.") in got["html"]
    # another name: nothing of it
    got = _post(nxt, name="Else", url="/data/datasets/check").json()
    assert "locations.csv" not in got["html"]


def test_a_kept_table_is_for_its_own_codes():
    """Codes 01 and 02 under a name whose stored codes are 1 and 2."""
    table = b"location,location_name,population\n1,Clinic A,5\n2,B,6\n"
    _post(_hub(("1", "2")), name="Sites", loc=table)
    got = _post(_hub(("01", "02")), name="sites",
                url="/data/datasets/check").json()
    assert got["ok"] and "Clinic A" not in got["html"]
    assert "is in the locations file" in got["html"]


def test_the_table_is_kept_with_no_name_typed():
    def two(n, last=LAST):
        head, *rows = _hub(n=n, last=last).decode().split()
        return ("\n".join([f"{head},target"] + [
            f"{r},{t}" for t in ("a", "b") for r in rows]) + "\n").encode()
    assert _post(two(30), name="", loc=LOCATIONS, target="a").status_code == 200
    _post(two(31, LAST + timedelta(weeks=1)), name="", target="a")
    assert [(d.name, d.has_population) for d in D.list_datasets()] == [
        ("hub (a)", True)] * 2


def test_only_what_the_table_gave_is_kept():
    _post(_hub(extra=("population", {"01": 7, "06": 8})), loc=LOCATIONS)
    (a,) = D.list_datasets()
    assert a.meta["options"]["places"]["gave"] == ["location_name"]
    got = D.places_of(a)
    assert got.find("01") == ("Alabama", None, "")
    assert D.places_of(D.ingest(_hub(), "Other")) is None


def test_the_command_line_takes_the_table(tmp_path):
    from typer.testing import CliRunner
    from flubnf.cli_datasets import dataset_app
    data, loc = tmp_path / "hub.csv", tmp_path / "locations.csv"
    data.write_bytes(_hub())
    loc.write_bytes(LOCATIONS)
    run = CliRunner().invoke
    out = run(dataset_app, ["import", str(data), "--locations", str(loc)])
    assert out.exit_code == 0 and "population  yes" in out.output
    loc.write_text("a,b\n1,2\n")
    for cmd in ("validate", "import"):
        out = run(dataset_app, [cmd, str(data), "--locations", str(loc)])
        assert out.exit_code == 1
        assert "needs a location column" in out.output


def test_the_hint_names_the_table_where_the_file_names_its_locations():
    fix = DU.model_view(D.validate(_hub()), {}, "count")["groundhog_fix"]
    assert "Add a population column or a locations file" in fix
    one = b"\n".join(b",".join(r.split(b",")[::2]) for r in
                     _hub(("01",)).split(b"\n") if r)
    fix = DU.model_view(D.validate(one), {}, "count")["groundhog_fix"]
    assert "Add a population column" in fix and "locations" not in fix
