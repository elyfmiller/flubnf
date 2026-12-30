"""A hub's own files in the upload box: its target data is read as it is,
and its other tables are refused by name.

  * Locations given as codes alone ("04", "NA") reach both models: the
    location table was read with its names as numbers, so the Liu-West
    filter found none of them.
  * oracle-output, model-output and Parquet files are named, with the file
    to upload instead, not offered a column mapping.
  * The upload box says it reads the hubverse format, with a template in
    it, and the check says when a file was read as one.
"""
import csv
import io
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.core import datasets as D
from test_datasets_ui import client, isolated        # noqa: F401

STATIC = Path(__file__).resolve().parents[1] / "ui" / "static"
HUB = STATIC / "dataset-template-hubverse.csv"
PLAIN = STATIC / "dataset-template.csv"


def _weeks(n, start="2023-08-05"):
    d0 = date.fromisoformat(start)
    return [d0 + timedelta(weeks=i) for i in range(n)]


def _codes(codes, n=120) -> bytes:
    rows = ["target_end_date,location,observation,population"]
    for k, c in enumerate(codes):
        rows += [f"{d},{c},{20 + (i * 7 + k) % 30},{(k + 1) * 1_000_000}"
                 for i, d in enumerate(_weeks(n))]
    return ("\n".join(rows) + "\n").encode()


def test_the_filter_finds_locations_named_by_a_code_alone():
    from flubnf.sihrs_fit import resolve_state
    ds = D.ingest(_codes(["04", "06", "NA", "1e5"]), "codes")
    assert sorted(ds.groups) == ["04", "06", "1e5", "NA"]
    last = ds.vintages()[-1]
    for k, code in enumerate(["04", "06", "NA", "1e5"]):
        s = resolve_state(code, truth_csv=ds.vintage_path(last),
                          locations_csv=ds.locations_csv,
                          season_start="2025-08-02", as_of=last)
        assert s.population == (k + 1) * 1_000_000, code


def test_the_groundhog_forecasts_locations_named_by_a_code_alone():
    from app.core.engines import analogue
    from app.core.runs import RunSpec
    ds = D.ingest(_codes(["04", "NA"], n=170), "codes")
    spec = RunSpec(engine="analogue", locations=["04", "NA"],
                   forecast_date=ds.vintages()[-1],
                   extra={"dataset": ds.ref()})
    out = analogue.run(spec)
    assert set(out) == {"04", "NA"}


@pytest.mark.parametrize("header,row,code,says", [
    ("as_of,target,target_end_date,location,horizon,output_type,"
     "output_type_id,oracle_value",
     "2026-12-23,wk inc flu hosp,2026-12-19,04,0,quantile,NA,12",
     "hub_oracle_output", "a hub's oracle output"),
    ("reference_date,target,horizon,target_end_date,location,output_type,"
     "output_type_id,value",
     "2026-12-19,wk inc flu hosp,0,2026-12-19,04,quantile,0.5,12",
     "hub_model_output", "forecasts, not observed data")])
def test_a_hubs_other_tables_are_refused_by_name(header, row, code, says):
    rep = D.validate(f"{header}\n{row}\n".encode())
    assert rep.codes == [code] or set(rep.codes) == {code}
    assert says in rep.problems[0].message
    assert "target-data folder" in rep.problems[0].message
    assert not rep.needs_mapping
    j = client.post("/data/datasets/check",
                    files={"file": ("x.csv", f"{header}\n{row}\n".encode(),
                                    "text/csv")}, data={"kind": ""}).json()
    assert not j["ok"] and "Which column is which?" not in j["html"]


def test_a_parquet_file_is_named_with_the_way_to_a_csv():
    rep = D.validate(b"PAR1" + bytes(range(256)) * 40 + b"PAR1")
    assert rep.codes and set(rep.codes) == {"encoding"}
    assert rep.problems[0].message.startswith("This is a Parquet file")
    assert "arrow::read_parquet" in rep.problems[0].message


def test_a_hubs_target_data_is_read_as_it_is():
    """The columns of a hub's time series in the order hubs write them,
    quoted as R writes them, several as_of and two targets."""
    rows = ['"as_of","target","target_end_date","location","observation"']
    for a in ("2025-01-08", "2025-01-15"):
        for t in ("wk inc covid hosp", "wk inc covid prop ed visits"):
            for d in _weeks(6, "2024-11-23"):
                if d.isoformat() < a:
                    rows += [f'{a},"{t}",{d},"{c}",7' for c in ("04", "US")]
    raw = ("\n".join(rows) + "\n").encode()
    assert D.validate(raw).targets == ["wk inc covid hosp",
                                       "wk inc covid prop ed visits"]
    ds = D.ingest(raw, "covid", target="wk inc covid hosp")
    assert ds.groups == ["04", "US"] and ds.national_group == "US"
    assert ds.meta["format"] == "hubverse" and len(ds.vintages()) == 2
    assert ds.meta["target"] == "wk inc covid hosp"


def test_the_hubverse_template_holds_the_plain_templates_weeks():
    hub = list(csv.DictReader(io.StringIO(HUB.read_text())))
    plain = list(csv.DictReader(io.StringIO(PLAIN.read_text())))
    assert [(r["observation"], r["population"]) for r in hub] == [
        (r["value"], r["population"]) for r in plain]
    ds = D.ingest(HUB.read_bytes(), "hub template")
    assert ds.meta["format"] == "hubverse" and ds.pf_eligible
    assert ds.groups == ["North region", "South region", "US"]
    assert ds.national_group == "US"


def test_the_upload_box_says_it_reads_the_hubverse_format():
    page = client.get("/data?tab=own").text
    box = page[page.index('id="dsup-data"'):]
    box = box[:box.index("</form>")]
    head = box[:box.index('data-drop="one"')]
    assert "hubverse or plain" in head
    assert ("A hub's target data as CSV (target_end_date, location, "
            "observation)") \
        in head.replace("&#39;", "'")
    assert ('<a href="/static/dataset-template-hubverse.csv" '
            'download="dataset-template-hubverse.csv">') in box
    assert client.get("/static/dataset-template-hubverse.csv"
                      ).content == HUB.read_bytes()


def test_the_check_says_when_a_file_was_read_as_hubverse(tmp_path):
    def read_as(p):
        j = client.post("/data/datasets/check",
                        files={"file": (p.name, p.read_bytes(), "text/csv")},
                        data={"kind": ""}).json()
        assert j["ok"], j
        return "hubverse target data, comma-separated, UTF-8" in j["html"]
    assert read_as(HUB) and not read_as(PLAIN)
    ward = tmp_path / "wards.csv"            # a location column alone
    ward.write_text("date,location,value\n" + "".join(
        f"{d},{w},{i + 3}\n" for w in ("Ward 1", "Ward 2")
        for i, d in enumerate(_weeks(8))))
    assert not read_as(ward)


@pytest.mark.parametrize("extra", ["oracle_value", "output_type,output_type_id",
                                   "Oracle Value"])
def test_a_plain_file_with_one_of_those_columns_is_read(extra):
    n = extra.count(",") + 1
    raw = (f"date,group,value,{extra}\n" + "".join(
        f"{d},A,{i + 3}{',x' * n}\n" for i, d in enumerate(_weeks(8)))).encode()
    rep = D.validate(raw)
    assert rep.ok and rep.summary["groups"] == ["A"]


def test_columns_chosen_by_hand_outrank_the_refusal():
    raw = ("reference_date,target_end_date,location,output_type,"
           "output_type_id,value\n" + "".join(
               f"2023-01-07,{d},04,mean,NA,{i + 3}\n"
               for i, d in enumerate(_weeks(8)))).encode()
    assert D.validate(raw).codes == ["hub_model_output"]
    assert D.validate(raw, columns={"date": "target_end_date",
                                    "group": "location",
                                    "value": "value"}).ok


def test_the_way_out_of_a_parquet_file_fits_the_size_limit():
    """FluSight's time series as one CSV passes the limit; one target of it
    does not. Both messages say so, and the file chooser offers the file."""
    from app.core.datasets import Limits
    said = D.validate(b"PAR1" + bytes(range(256)) * 40).problems[0].message
    assert "save one target of it" in said and "d$target ==" in said
    rep = D.validate(_codes(["04"]), limits=Limits(max_bytes=200))
    assert rep.codes == ["limit_bytes"]
    assert "Keep one target" in rep.problems[0].message
    page = client.get("/data").text
    assert page.count(".parquet,") == page.count('accept=".csv')


NAMES = ["Washington, D.C.", "Côte d'Ivoire", "Bronx/Queens", "NA", "04"]


def test_punctuated_and_code_like_names_reach_the_export(tmp_path):
    """Past the upload: a Groundhog forecast, its scores and its export hold
    every name as the file wrote it."""
    from app.core import custom_run
    from app.core.runs import RunSpec
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["target_end_date", "location", "observation"])
    for k, name in enumerate(NAMES):
        w.writerows([d, name, 20 + (i * 7 + k) % 30]
                    for i, d in enumerate(_weeks(170)))
    ds = D.ingest(buf.getvalue().encode(), "names")
    assert sorted(ds.groups) == sorted(NAMES)
    spec = RunSpec(engine="analogue", locations=NAMES,
                   forecast_date=ds.vintages()[-1],
                   extra={"dataset": ds.ref()})
    outcome, fails = custom_run.run(spec, ds, tmp_path)
    assert fails == {}
    with open(outcome["exports"]["FluBNF-Groundhog"], encoding="utf-8",
              newline="") as f:
        rows = list(csv.DictReader(f))
    assert {r["location"] for r in rows} == set(NAMES)


def test_every_flusight_location_resolves_as_it_did(tmp_path):
    """The filter's reader of the location table takes every cell as text;
    each of FluSight's locations has the code and population a plain read
    of the packaged table gives."""
    import pandas as pd
    from flubnf.sihrs_fit import resolve_state
    table = Path(__file__).resolve().parents[2] / "flubnf" / "data" \
        / "locations.csv"
    plain = pd.read_csv(table, dtype={"location": str})
    assert len(plain) == 53
    truth = tmp_path / "truth.csv"
    days = _weeks(12)
    pd.DataFrame([{"date": d, "location": x, "value": 40 + i}
                  for x in plain.location for i, d in enumerate(days)]
                 ).to_csv(truth, index=False)
    for r in plain.itertuples():
        got = resolve_state(r.location_name, truth_csv=truth,
                            locations_csv=table, season_start="2023-08-01",
                            as_of=str(days[-1]))
        assert (got.fips, got.population) == (r.location, int(r.population))


def test_a_replay_is_read_back_with_its_codes_as_they_were(tmp_path):
    """A location called 04 or NA: a number or a blank would leave the
    replay's scores matching no group."""
    import pandas as pd

    from app.core import custom_retro as CRT
    pd.DataFrame({"location": ["04", "NA", "US"],
                  "wis": [1.0, float("nan"), 3.0]}
                 ).to_csv(tmp_path / "cells.csv.gz", index=False)
    _, _, cells, _ = CRT.load(tmp_path)
    assert list(cells["location"]) == ["04", "NA", "US"]
    assert cells["wis"].dtype == float
    assert cells["wis"].dropna().tolist() == [1.0, 3.0]
