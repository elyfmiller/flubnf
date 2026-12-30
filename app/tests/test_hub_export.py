"""An own-data run's forecasts as a hub's files (app/core/hub_export.py):
the names, the zip's layout, the cells copied as text, and the run page's
and Output's ways to it."""
import csv
import io
import json
import zipfile
from datetime import date, timedelta

import pytest

from app.core import custom_run as CR
from app.core import datasets as D
from app.core import hub_export as HX
from app.core import hubcheck
from app.core import runs as runs_mod
from test_datasets_ui import client, isolated        # noqa: F401

FD = "2026-12-19"                 # its reference date, 2026-12-26, is a round


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(runs_mod, "APP_STATE", tmp_path / "state")


def _file(header, groups, target="", n=230) -> bytes:
    """n weeks of counts to FD for each group, under a hub's or plain names."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header + (["target"] if target else []))
    end = date.fromisoformat(FD)
    for k, g in enumerate(groups):
        for i in range(n):
            d = end - timedelta(weeks=n - 1 - i)
            w.writerow([d, g, 40 + (i * 7 + k) % 30]
                       + ([target] if target else []))
    return out.getvalue().encode()


HUB = ["target_end_date", "location", "observation"]
PLAIN = ["date", "target_group", "value"]


def _run(raw, name="Kids") -> tuple:
    """(run id, workroot) of a Groundhog run posted through the console."""
    ds = D.ingest(raw, name, kind="count")
    client.post("/run/dataset", data={"dataset": ds.id, "forecast_date": FD,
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
    from app.core import knobs as K
    for m in CR.EXPORT_IDS:
        for modified in (False, True):
            abbr = HX.model_abbr(CR.export_id(m, modified))
            assert hubcheck._ABBR.match(abbr), abbr
            assert abbr.endswith("_mod") == modified
    assert HX.MODELS == {"FluBNF-Groundhog": "Groundhog",
                         "FluBNF-SIHRS-PF": "SIHRS"}
    assert K.MODIFIED_SUFFIX.startswith("-")       # why it is not kept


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
        "team": "", "target": "wk inc flu hosp"}     # the file's own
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
    assert HX.names("Two", w2) == {"team": "Lab", "target": ""}
    page = client.get(f"/runs/{two}").text
    assert 'name="team" value="Lab"' in page and "/hub-files" not in page
    client.post(f"/runs/{two}/hub-names", data={"team": "Lab", "target": "t2"})
    assert HX.names("One", w)["target"] == "t1"
    assert HX.names("Two", w2)["target"] == "t2"
    # next week's upload under the same name: a new dataset, the same names
    later, _ = _run(_file(PLAIN, ["A", "B"], n=231), "One")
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
                 '{"team": "My Lab", "targets": {"d": 3}}'):
        HX._path().write_text(text)
        got = HX.names("d", runs_mod.APP_STATE / "none")
        assert got == {"team": "", "target": ""}, text
    assert HX.remember("Lab", "t", "d") == {"team": "Lab", "target": "t"}
    assert json.loads(HX._path().read_text())["targets"] == {"d": "t"}


def test_the_download_is_logged():
    from app.ui import downloadlog
    rid, _ = _run(_file(PLAIN, ["A", "B"]))
    client.post(f"/runs/{rid}/hub-names", data={"team": "Lab", "target": "t"})
    client.get(f"/runs/{rid}/hub-files")
    line = downloadlog.log_file().read_text().splitlines()[-1]
    assert f"run {rid}" in line and line.endswith("2026-12-26-Lab.zip")
