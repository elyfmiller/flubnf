"""The submitted record (app/core/submitted.py; lane 05 M1 (c), lane 01
C4, What's-next Now 7): which stored run each of NAU's files on the
FluSight hub came from, read from the hub clone after Update data's fetch,
and the archive and Output ranking that run first.

  * the lane's case (lanes/05-submission/work3/cmp_hub.out), cut to a few
    locations (app/tests/fixtures/submitted): round 2026-11-07's files
    match b8c42f, not the later e5c9d5; round 2026-11-28's match e27e6e,
    not the later f9f105, whose Groundhog file matches too;
  * a run matches a hub file block by block (location, target, horizon):
    a file cut to horizons 0 and 1, for every location or a few, matches
    its run and the record keeps the horizons sent; a hub row the run
    lacks, a row the run adds in a block sent, or a value that differs
    fails;
  * the record is read with git from a blobless, sparse clone that holds
    none of NAU's files on disk, and leaves the clone's working tree,
    index, HEAD and patterns as they were; a round no run matches, one
    whose files match different runs, and one several runs match are
    flagged;
  * the archive rule and Output's pick rank the record first: a later
    experiment never replaces the submitted run, Output shows the
    submitted run's files (an archived run's too, once its own folder is
    gone), and Update data puts the archive back on it, never on a
    research or one-model run or a run of another as-of, and warns when
    the hub listed NAU's files but they could not be read;
  * a run records its data file's git blob, and whether it is the hub
    clone's HEAD file (lane 01 C4).
"""
import gzip
import itertools
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.core.runs as runs_mod                               # noqa: E402
from app.core import archive_record as AR                      # noqa: E402
from app.core import data                                      # noqa: E402
from app.core import submitted as SUB                          # noqa: E402
from app.core.runs import Ledger, RunSpec                      # noqa: E402
from app.ui import pipeline as P                               # noqa: E402
from app.ui import shared as ui_shared                         # noqa: E402
from app.ui import state as ui_state                           # noqa: E402
from app.ui.routes import output as O                          # noqa: E402

from test_update_data_restore import (                         # noqa: E402
    _isolated, _press, _snapshot, _write, client, git, hub)    # noqa: F401
from test_week_run_rule import KINDS                           # noqa: E402
from test_week_run_rule import _rank as _rank9                 # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "submitted"
OR, GH = "NAU_PyBNF-OracleSIHRS", "NAU_PyBNF-GroundHogCGR"
B8, E5 = "20261104T112932-b8c42f", "20261104T115729-e5c9d5"
E27, F9 = "20261125T205457-e27e6e", "20261125T221251-f9f105"
R07, R28 = "2026-11-07", "2026-11-28"
A07, A28 = "2026-10-31", "2026-11-21"
MOD = "-modified"
Q = "wk inc flu hosp"


def _hubfile(rnd, mid) -> bytes:
    return gzip.decompress((FIX / "hub" / f"{rnd}-{mid}.csv.gz")
                           .read_bytes())


def _runfile(rid, rnd, mid) -> bytes:
    return gzip.decompress((FIX / "runs" / rid / f"{rnd}-{mid}{MOD}.csv.gz")
                           .read_bytes())


def _df(b: bytes):
    return SUB._frame(b)


def _csv(df) -> bytes:
    return df.to_csv(index=False, lineterminator="\n").encode()


# ------------------------------------------------------- the block rule

def test_the_lanes_case_matches_the_runs_it_named():
    """cmp_hub.out: b8c42f not e5c9d5; e27e6e not f9f105; the 11-28
    Groundhog file equals both runs'."""
    for mid in (OR, GH):
        hub7 = _df(_hubfile(R07, mid))
        assert SUB.matches(hub7, _df(_runfile(B8, R07, mid)))
        assert not SUB.matches(hub7, _df(_runfile(E5, R07, mid)))
    assert SUB.matches(_df(_hubfile(R28, OR)), _df(_runfile(E27, R28, OR)))
    assert not SUB.matches(_df(_hubfile(R28, OR)),
                           _df(_runfile(F9, R28, OR)))
    for rid in (E27, F9):
        assert SUB.matches(_df(_hubfile(R28, GH)),
                           _df(_runfile(rid, R28, GH)))
    # the hub left locations out by hand: the record keeps the list
    assert SUB.sent(_df(_hubfile(R07, OR)))["locations"] == ["01", "US"]
    assert SUB.sent(_df(_hubfile(R28, GH)))["locations"] == ["01", "US"]


def test_a_file_cut_to_horizons_0_and_1_matches_its_run():
    """Round 2026-12-05's Groundhog file went in with horizons 0 and 1
    only: a run's own file cut so matches that run, and the record keeps
    the horizons sent; the same with two locations kept at all four."""
    run = _df(_runfile(E27, R28, GH))
    cut = run[run.horizon.isin(["0", "1"])]
    assert SUB.matches(cut, run)
    hz = SUB.sent(cut)["horizons"][Q]
    assert hz == {loc: [0, 1] for loc in ("01", "12", "72", "US")}
    keep4 = run.location.isin(["01", "US"]) | run.horizon.isin(["0", "1"])
    mixed = run[keep4]
    assert SUB.matches(mixed, run)
    hz = SUB.sent(mixed)["horizons"][Q]
    assert hz["01"] == hz["US"] == [0, 1, 2, 3]
    assert hz["12"] == hz["72"] == [0, 1]
    # what the cut leaves out is not compared: another run that differs
    # only at horizon 3 matches the cut file too
    other = run.copy()
    other.loc[other.horizon == "3", "value"] = "999999"
    assert SUB.matches(cut, other)
    assert not SUB.matches(mixed, other)


def test_a_hub_row_the_run_lacks_or_a_row_it_adds_fails():
    hf = _df(_hubfile(R28, OR))
    run = _df(_runfile(E27, R28, OR))
    assert SUB.matches(hf, run)
    # a hub location the run lacks (cmp_hub skipped it)
    assert not SUB.matches(hf, run[run.location != "01"])
    # one row of a block sent
    one = (run.location == "01") & (run.horizon == "0") \
        & (run.output_type_id == "0.5")
    assert not SUB.matches(hf, run[~one])
    # a row the run adds in a block the hub file holds
    extra = run[one].assign(output_type_id="0.555")
    assert not SUB.matches(hf, pd.concat([run, extra]))
    # a run that differs only at horizon 0, in one value
    h0 = run.copy()
    h0.loc[one, "value"] = str(int(h0.loc[one, "value"].iloc[0]) + 1)
    assert not SUB.matches(hf, h0)
    # the same text, not the same number: "14" and "14.0" differ
    f = run.copy()
    f.loc[one, "value"] = f.loc[one, "value"] + ".0"
    assert not SUB.matches(hf, f)
    # another column set
    assert not SUB.matches(hf, run.drop(columns=["target_end_date"]))
    # a hub file with no row matches nothing
    assert not SUB.matches(hf.iloc[:0], run)
    # rows that share a key compare in any order
    two = pd.concat([hf, hf.iloc[:1].assign(value="7")])
    assert SUB.matches(two, pd.concat([run.iloc[:0], hf.iloc[:1]
                                       .assign(value="7"), run]))


# ------------------------------------------------- reading the hub clone

@pytest.fixture()
def root(tmp_path, monkeypatch):
    """A state folder of its own, no run on."""
    st = tmp_path / "state"
    st.mkdir()
    monkeypatch.setattr(runs_mod, "APP_STATE", st)
    ui_state._status["running"] = None
    ui_shared._invalidate_scans()
    yield st
    ui_shared._invalidate_scans()


def _names(codes) -> list:
    from flubnf.settings import load_locations
    t = load_locations()
    f2n = dict(zip(t.location.astype(str).str.zfill(2), t.location_name))
    return [f2n.get(c, c) for c in codes]


def _stored(root, rnd, files: dict, suffix=MOD, engine="all", status="ok",
            outcome=None, research=False, dataset=False,
            locations=None) -> Path:
    """A closed ledger row and its workroot for the round's as-of:
    `files` maps a hub model id to its CSV's bytes, written under that id
    plus `suffix`. Its locations are `locations` (names), else the
    files'."""
    time.sleep(1.05)                     # run ids sort by their start second
    asof = str((pd.Timestamp(rnd) - pd.Timedelta(days=7)).date())
    codes = sorted({c for b in files.values() for c in _df(b).location})
    spec = RunSpec(engine=engine, forecast_date=asof,
                   locations=list(locations or _names(codes)))
    led = Ledger()
    rid = led.open_run(spec, Path("pending"), {})
    w = root / "workroots" / rid
    for mid, b in files.items():
        d = w / "submission" / f"{mid}{suffix}"
        d.mkdir(parents=True)
        (d / f"{rnd}-{mid}{suffix}.csv").write_bytes(b)
    (w / "results.json").write_text(json.dumps(
        {"forecast_date": asof, "spec": spec.to_json(),
         **({"research": True} if research else {}),
         **({"dataset": {"name": "own"}} if dataset else {})}))
    (w / "report.html").write_text("")
    led.set_workroot(rid, w)
    led.close_run(rid, status, {"oracle": "flusurv@12345678",
                                **(outcome or {})})
    ui_shared._invalidate_scans()
    return w


def _case(root) -> dict:
    """The lane's four runs, in the order they ran: name -> workroot."""
    out = {}
    for key, rnd in ((B8, R07), (E5, R07), (E27, R28), (F9, R28)):
        out[key] = _stored(root, rnd, {m: _runfile(key, rnd, m)
                                       for m in (OR, GH)})
    return out


def _publish(src: Path, rnd: str, files: dict, clone: Path) -> None:
    """The hub merges NAU's files for a round (`files`: model id ->
    bytes), and the clone's fetch brings origin/main to it."""
    _write(src, {f"model-output/{m}/{rnd}-{m}.csv": b.decode()
                 for m, b in files.items()})
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", f"NAU {rnd}")
    git(clone, "fetch", "-q", "origin", "main")


def _held(asof) -> str:
    return str((AR.read_record(runs_mod.APP_STATE / "archive" / asof)
                or {}).get("run_id") or "")


def _shown(asof) -> dict:
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == asof]
    return {e["dir"]: e["run_id"] for e in d["files"] + d["modified"]}


def test_the_record_is_read_with_git_and_leaves_the_clone_as_it_was(
        hub, root, monkeypatch):  # noqa: F811
    src, clone = hub
    w = _case(root)
    for rnd in (R07, R28):
        _publish(src, rnd, {m: _hubfile(rnd, m) for m in (OR, GH)}, clone)
    before = _snapshot(clone)
    # none of NAU's files is on disk or in the clone's object store
    listed = git(clone, "ls-tree", "-r", "origin/main", "--",
                 f"model-output/{OR}/", f"model-output/{GH}/").split("\n")
    blobs = [ln.split()[2] for ln in listed if ln]
    assert len(blobs) == 4
    gone = subprocess.run(["git", "-C", str(clone), "cat-file",
                           "--batch-check"], input="\n".join(blobs) + "\n",
                          capture_output=True, text=True,
                          env=SUB._git_env()).stdout
    assert gone.count(" missing") == 4
    assert not (clone / "model-output" / OR).exists()
    got = SUB.refresh()
    assert got == {"ok": True, "rounds": 2, "flagged": [], "listed": True,
                   "error": ""}
    rec = SUB.read()
    r7, r28 = rec["rounds"][R07], rec["rounds"][R28]
    assert r7["asof"] == A07 and r28["asof"] == A28
    assert r7["runs"] == [w[B8].name] and r28["runs"] == [w[E27].name]
    assert r7["files"][OR]["runs"] == r7["files"][GH]["runs"] \
        == [w[B8].name]
    assert r28["files"][OR]["runs"] == [w[E27].name]
    assert r28["files"][GH]["runs"] == sorted([w[E27].name, w[F9].name])
    assert r7["files"][OR]["locations"] == ["01", "US"]
    assert r7["files"][GH]["locations"] == ["01", "10", "US"]
    assert r7["files"][OR]["horizons"][Q]["US"] == [0, 1, 2, 3]
    assert r7["files"][OR]["path"] == \
        f"model-output/{OR}/{R07}-{OR}.csv"
    assert r7["files"][OR]["blob"] in blobs
    assert r7["flag"] == r28["flag"] == ""
    assert rec["hub_commit"] == git(clone, "rev-parse",
                                    "origin/main").strip()
    # the clone: same HEAD, index, files, untracked files and patterns
    assert _snapshot(clone) == before
    assert not (clone / "model-output" / OR).exists()
    # the rank each reader takes
    assert SUB.rank(A28, w[E27].name) == 2
    assert SUB.rank(A28, w[F9].name) == 1
    assert SUB.rank(A28, w[F9].name, GH + MOD) == 1
    assert SUB.rank(A28, w[F9].name, OR + MOD) == 0
    assert SUB.rank(A28, "") == 0
    assert SUB.rank("2026-12-05", w[E27].name) is None   # no hub file
    assert SUB.matched(A28) == [w[E27].name, w[F9].name]


def test_a_rounds_files_are_read_as_the_hub_holds_them(hub, root):  # noqa: F811
    """What the public site draws: each file's own rows, from the clone's
    git (none of them is on disk), whichever run they came from."""
    src, clone = hub
    cut = _df(_hubfile(R28, GH))
    cut = cut[(cut.location == "01") & cut.horizon.isin(["0", "1"])]
    _publish(src, R28, {OR: _hubfile(R28, OR), GH: _csv(cut)}, clone)
    assert SUB.forecasts(A28) == {}               # no record yet
    assert SUB.behind(A28) and not SUB.behind(A07)
    SUB.refresh()
    assert not SUB.behind(A28)
    got = SUB.forecasts(A28)
    assert sorted(got) == ["analogue", "pf"]
    want = _df(_hubfile(R28, OR))
    want = want[(want.location == "US") & (want.horizon == "3")
                & (want.output_type == "quantile") & (want.target == Q)]
    assert sorted(got["pf"]["US"][want.target_end_date.iloc[0]].values()) \
        == sorted(want.value.astype(float)) and len(want) == 23
    assert list(got["analogue"]) == ["AL"]
    assert sorted(got["analogue"]["AL"]) == [R28, "2026-12-05"]
    # another round's, and a file the clone no longer holds
    assert SUB.forecasts(A07) == {}
    rec = SUB.read()
    rec["rounds"][R28]["files"][GH]["blob"] = "0" * 40
    SUB.record_path().write_text(json.dumps(rec))
    with pytest.raises(OSError, match="press Update data"):
        SUB.forecasts(A28)
    # a file sent again: the clone has it, the record not yet
    SUB.refresh()
    _publish(src, R28, {GH: _hubfile(R28, GH)}, clone)
    assert SUB.behind(A28)
    SUB.refresh()
    assert not SUB.behind(A28)
    assert "US" in SUB.forecasts(A28)["analogue"]


def test_a_second_read_compares_only_what_changed(hub, root, monkeypatch):  # noqa: F811
    src, clone = hub
    w = _case(root)
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    calls = []
    real = SUB.matches

    def counted(h, r):
        calls.append(1)
        return real(h, r)
    monkeypatch.setattr(SUB, "matches", counted)
    assert SUB.refresh()["ok"] and not calls
    # a run's file written again is compared again
    p = next((w[F9] / "submission" / f"{OR}{MOD}").glob("*.csv"))
    p.write_bytes(_hubfile(R28, OR))
    assert SUB.refresh()["ok"] and len(calls) == 1
    assert SUB.read()["rounds"][R28]["runs"] == sorted(
        [w[E27].name, w[F9].name])
    # a file that cannot be read matches nothing, and is read again next
    # time, its size and time unchanged
    q = next((w[E27] / "submission" / f"{OR}{MOD}").glob("*.csv"))
    q.write_bytes(q.read_bytes())       # written again: not in the cache
    frame = SUB._frame

    def locked(data):
        # the read fails as a locked file's does (chmod cannot lock a file
        # against its owner on Windows)
        if isinstance(data, Path) and data == q:
            raise PermissionError(13, "Permission denied", str(q))
        return frame(data)
    monkeypatch.setattr(SUB, "_frame", locked)
    assert SUB.refresh()["ok"]
    assert SUB.read()["rounds"][R28]["files"][OR]["runs"] == [w[F9].name]
    monkeypatch.setattr(SUB, "_frame", frame)
    assert SUB.refresh()["ok"]
    assert SUB.read()["rounds"][R28]["files"][OR]["runs"] == sorted(
        [w[E27].name, w[F9].name])


def test_a_folder_is_read_under_one_name(hub, root):  # noqa: F811
    """A run writes its file under one name: where a folder holds both,
    the hub name is read, and the -modified file is not compared."""
    src, clone = hub
    w = _stored(root, R28, {GH: _runfile(E27, R28, GH)})
    d = w / "submission" / GH
    d.mkdir()
    (d / f"{R28}-{GH}.csv").write_bytes(_runfile(E5, R07, GH))
    _publish(src, R28, {GH: _hubfile(R28, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert SUB.read()["rounds"][R28]["files"][GH]["runs"] == []
    assert SUB.rank(A28, w.name, GH + MOD) == 0


def test_rounds_no_one_run_matches_are_flagged(hub, root):  # noqa: F811
    """No run matches a file; the files match different runs; several
    runs match every file (a tie, which the archive's rule settles)."""
    src, clone = hub
    # 11-07: only e5c9d5 is stored, which matches neither file
    _stored(root, R07, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    # 11-28: e27e6e's Oracle file in one run, its Groundhog file paired
    # with f9f105's Oracle file in another
    a = _stored(root, R28, {OR: _runfile(E27, R28, OR),
                            GH: _runfile(E5, R07, GH)})
    b = _stored(root, R28, {OR: _runfile(F9, R28, OR),
                            GH: _runfile(E27, R28, GH)})
    for rnd in (R07, R28):
        _publish(src, rnd, {m: _hubfile(rnd, m) for m in (OR, GH)}, clone)
    got = SUB.refresh()
    assert got["flagged"] == [(R07, "none"), (R28, "split")]
    rec = SUB.read()["rounds"]
    assert rec[R07]["runs"] == [] and SUB.matched(A07) == []
    assert rec[R07]["note"] == ("no stored run's file matches the hub's "
                                "files for this round")
    assert rec[R28]["runs"] == []
    assert set(SUB.matched(A28)) == {a.name, b.name}
    assert rec[R28]["note"].startswith(
        "no one stored run matches every file the hub holds")
    assert f"{OR} matches {a.name}" in rec[R28]["note"]
    assert f"{GH} matches {b.name}" in rec[R28]["note"]
    # Output: each model's file from the run its hub file matches
    assert _shown(A28) == {OR + MOD: a.name, GH + MOD: b.name}
    d = [x for x in O.forecast_dates()[0] if x["asof"] == A28][0]
    assert d["hub"]["kind"] == "warn"
    html = " ".join(client.get("/output").text.split())
    assert "the hub&#39;s files match different runs" in html
    # a tie: a second run whose files equal a's and b's sent rows
    c = _stored(root, R28, {OR: _runfile(E27, R28, OR),
                            GH: _runfile(E27, R28, GH)})
    d2 = _stored(root, R28, {OR: _runfile(E27, R28, OR),
                             GH: _runfile(F9, R28, GH)})
    got = SUB.refresh()
    assert (R28, "tie") in got["flagged"]
    assert SUB.read()["rounds"][R28]["runs"] == sorted([c.name, d2.name])
    d = [x for x in O.forecast_dates()[0] if x["asof"] == A28][0]
    assert d["hub"] == {"kind": "neutral",
                        "badge": "several runs match the hub's files",
                        "note": SUB.read()["rounds"][R28]["note"]}
    html = " ".join(client.get("/output").text.split())
    assert "several runs match the hub&#39;s files" in html
    assert "the archive&#39;s rule picks among them" in html


def test_an_unreadable_hub_file_stops_only_its_own_round(hub, root):  # noqa: F811
    """A header-only file and a file without a location column match no
    run and say why; the other rounds are recorded as before."""
    src, clone = hub
    w = _case(root)
    head = _hubfile(R28, GH).split(b"\n", 1)[0] + b"\n"
    _publish(src, R07, {m: _hubfile(R07, m) for m in (OR, GH)}, clone)
    _publish(src, R28, {OR: _hubfile(R28, OR), GH: head}, clone)
    got = SUB.refresh()
    assert got["ok"] and got["flagged"] == [(R28, "unread")]
    rec = SUB.read()["rounds"]
    assert rec[R07]["runs"] == [w[B8].name]
    assert rec[R28]["files"][GH] == {
        "path": f"model-output/{GH}/{R28}-{GH}.csv",
        "blob": rec[R28]["files"][GH]["blob"], "runs": [],
        "unreadable": "it holds no row"}
    assert rec[R28]["files"][OR]["runs"] == [w[E27].name]
    assert rec[R28]["note"] == (
        "a hub file for this round could not be read: "
        f"{GH} could not be read: it holds no row; "
        f"{OR} matches {w[E27].name}")
    d = [x for x in O.forecast_dates()[0] if x["asof"] == A28][0]
    assert d["hub"]["badge"] == "a hub file could not be read"
    assert d["hub"]["kind"] == "warn"
    # no location column
    bad = _df(_hubfile(R28, GH)).drop(columns=["location"])
    _publish(src, R28, {GH: _csv(bad)}, clone)
    got = SUB.refresh()
    assert got["ok"]
    f = SUB.read()["rounds"][R28]["files"][GH]
    assert f["runs"] == [] and "location" in f["unreadable"]
    # every file of a round unreadable: both named
    _publish(src, R07, {m: b"" for m in (OR, GH)}, clone)
    assert (R07, "unread") in SUB.refresh()["flagged"]
    note = SUB.read()["rounds"][R07]["note"]
    assert f"{GH} could not be read" in note and \
        f"{OR} could not be read" in note


def test_a_round_only_a_hidden_run_matches_is_flagged(hub, root):  # noqa: F811
    """The hub holds one file for the round and only a one-model run
    matches it: Output can show no run that matches, so the round is
    flagged, and the note names the run Output never shows."""
    src, clone = hub
    one = _stored(root, R28, {GH: _runfile(E27, R28, GH)}, engine="analogue")
    _publish(src, R28, {GH: _hubfile(R28, GH)}, clone)
    got = SUB.refresh()
    assert got["flagged"] == [(R28, "none")]
    e = SUB.read()["rounds"][R28]
    assert e["runs"] == [one.name] and SUB.rank(A28, one.name) == 2
    assert e["note"] == (
        "no stored run Output can show matches the hub's files for this "
        f"round: {GH} matches no run Output shows ({one.name} does, a run "
        "Output never shows here)")
    # an own-data run too; a whole run that matches the Groundhog file
    # only, once the hub holds the Oracle file as well: each run is named
    # beside the file it matches
    own = _stored(root, R28, {GH: _runfile(E27, R28, GH)}, dataset=True)
    half = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    _publish(src, R28, {OR: _hubfile(R28, OR)}, clone)
    assert SUB.refresh()["flagged"] == [(R28, "split")]
    assert SUB.read()["rounds"][R28]["note"] == (
        "no one stored run matches every file the hub holds for this "
        f"round: {GH} matches {half.name} ({one.name}, {own.name} do, "
        f"runs Output never shows here); {OR} matches no run Output shows")


def test_a_clone_without_origin_main_or_nau_files_records_nothing(
        hub, root, monkeypatch):  # noqa: F811
    """A hub that holds none of NAU's files makes an empty record; a
    clone FluBNF cannot list them in says so, never raises, and leaves the
    last record as it was."""
    src, clone = hub
    got = SUB.refresh()
    assert got["ok"] and got["rounds"] == 0
    assert SUB.read()["rounds"] == {}
    _case(root)
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["rounds"] == 1
    kept = SUB.record_path().read_bytes()
    monkeypatch.setattr(data, "HUB", root / "no-clone")
    got = SUB.refresh()
    assert got["ok"] is False and got["listed"] is False and got["error"]
    assert SUB.record_path().read_bytes() == kept
    # listed, but a file could not be read
    monkeypatch.setattr(data, "HUB", clone)
    monkeypatch.setattr(SUB, "_contents", lambda blobs, timeout: {})
    got = SUB.refresh()
    assert got["ok"] is False and got["listed"] is True
    assert SUB.record_path().read_bytes() == kept


# ------------------------------------------------- the archive and Output

#: the record's ranks: none matched, a file matched, every file matched
RANKS = (0, 1, 2)


def _rank10(c) -> tuple:
    """Step 9's order with the record ahead of it."""
    return (c["submitted"],) + _rank9(c)


def test_every_pair_follows_the_order_with_the_record_first():
    for (held, hr), (new, nr) in itertools.product(
            itertools.product(KINDS, RANKS), repeat=2):
        h = dict(held, run_id="h", submitted=hr)
        n = dict(new, submitted=nr)
        why = AR.held_reason(h, new["complete"], new["full"],
                             new["realtime"], new["hub_names"],
                             submitted=nr)
        assert (why == "") == (_rank10(n) >= _rank10(h)), (h, n, why)
        if why and hr > nr:
            assert "FluSight hub" in why and why.endswith(" h")
    # the record silent on either side: step 9's order alone
    for held, new in itertools.product(KINDS, repeat=2):
        for hr, nr in ((None, 2), (2, None), (None, None)):
            why = AR.held_reason(dict(held, run_id="h", submitted=hr),
                                 new["complete"], new["full"],
                                 new["realtime"], new["hub_names"],
                                 submitted=nr)
            assert (why == "") == (_rank9(new) >= _rank9(held))


def test_the_order_the_runs_ran_in_still_does_not_change_the_answer():
    kinds = [dict(k, submitted=r) for k in KINDS[::3] for r in RANKS]
    for trio in itertools.product(kinds, repeat=3):
        runs = [{"run_id": f"20980103T1{i:05d}-x", **k}
                for i, k in enumerate(trio)]
        best = max(_rank10(r) for r in runs)
        want = [r for r in runs if _rank10(r) == best][-1]
        assert AR.held_after(runs) is want, trio
    # Output's pick in one folder is the archive's
    for names in (True, False):
        folder = [k for k in kinds if k["hub_names"] is names]
        for trio in itertools.product(folder, repeat=3):
            runs = [{"run_id": f"20980103T1{i:05d}-x", **k}
                    for i, k in enumerate(trio)]
            assert AR.choose(runs) is AR.held_after(runs), trio


def test_a_later_experiment_never_replaces_the_submitted_run(hub, root):  # noqa: F811
    """The hole step 9 left (item 26): e27e6e is archived, the later
    f9f105 is as complete and on the same set. Before the hub holds the
    files f9f105 replaces it, on Output and in the archive; once the
    record names e27e6e, neither, in either order, and Output shows
    e27e6e's files."""
    src, clone = hub
    w = _case(root)
    assert _shown(A28) == {OR + MOD: w[F9].name, GH + MOD: w[F9].name}
    assert _shown(A07) == {OR + MOD: w[E5].name, GH + MOD: w[E5].name}
    for rnd in (R07, R28):
        _publish(src, rnd, {m: _hubfile(rnd, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert _shown(A28) == {OR + MOD: w[E27].name, GH + MOD: w[E27].name}
    assert _shown(A07) == {OR + MOD: w[B8].name, GH + MOD: w[B8].name}
    arch = root / "archive" / A28
    assert P._archive_run(w[E27], A28) == str(arch)
    out = P._archive_run(w[F9], A28)
    assert out == ("kept: the FluSight hub's files for this round match "
                   f"the earlier run, so the archive kept it {w[E27].name}")
    assert _held(A28) == w[E27].name
    # the other order: f9f105 held, e27e6e replaces it
    shutil.rmtree(arch)
    assert P._archive_run(w[F9], A28) == str(arch)
    assert P._archive_run(w[E27], A28) == str(arch)
    assert _held(A28) == w[E27].name
    # a week with no archive folder stands by the record's run too
    shutil.rmtree(arch)
    ui_shared._invalidate_scans()
    assert O._week_runs()[A28][0] == w[E27]


def test_a_tie_follows_step_9_and_the_archive_stays_put(hub, root):  # noqa: F811
    """Two runs whose files equal the hub's: Output shows the one step
    9's rule picks (the later, all else equal); Update data never moves
    the archive between them, whichever it holds."""
    src, clone = hub
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    a = _stored(root, R28, files)
    b = _stored(root, R28, files)
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["flagged"] == [(R28, "tie")]
    assert _shown(A28) == {OR + MOD: b.name, GH + MOD: b.name}
    for first in (a, b):
        shutil.rmtree(root / "archive" / A28, ignore_errors=True)
        assert P._archive_run(first, A28)
        assert P.archive_submitted() == []
        assert _held(A28) == first.name


def _newer(asof) -> dict:
    (d,) = [x for x in O.forecast_dates()[0] if x["asof"] == asof]
    return d["newer"]


def _every() -> list:
    """Every location's name: a run on the whole hub set."""
    from flubnf.settings import load_locations
    return list(load_locations().location_name)


def _cut(b: bytes, few) -> bytes:
    """A file's rows for the locations `few`."""
    d = _df(b)
    return _csv(d[d.location.isin(few)])


def _vintage(w: Path) -> None:
    """Make a stored run a vintage backtest (archive_record.realtime_of)."""
    f = w / "results.json"
    r = json.loads(f.read_text())
    spec = json.loads(r["spec"]) if isinstance(r["spec"], str) \
        else dict(r["spec"])
    spec.setdefault("extra", {})["mode"] = "vintage"
    r["spec"] = json.dumps(spec)
    f.write_text(json.dumps(r))
    ui_shared._invalidate_scans()


def test_the_card_names_a_later_run_the_hubs_files_do_not_match(
        hub, root):  # noqa: F811
    """Decision CORRECTED (c): once the card shows the run the hub's
    files match, it names the newest real-time run made after it whose
    files the hub's do not all match, with a link to its run page; never
    a run that failed or one the card already shows."""
    src, clone = hub
    w = _case(root)
    # 11-07 again on the whole hub set, then a rerun of two states, which
    # step 9's rule never shows over it
    full = _stored(root, R07, {m: _runfile(E5, R07, m) for m in (OR, GH)},
                   locations=_every())
    _stored(root, R07, {m: _cut(_runfile(E5, R07, m), ["01", "12"])
                        for m in (OR, GH)})
    # the record is silent: the card shows step 9's run, names none
    assert _shown(A07) == {OR + MOD: full.name, GH + MOD: full.name}
    assert _newer(A28) == {} and _newer(A07) == {}
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert _shown(A28) == {OR + MOD: w[E27].name, GH + MOD: w[E27].name}
    assert _newer(A28) == {"run_id": w[F9].name, "count": 1,
                           "when": O._run_when(w[F9].name)}
    assert _newer(A07) == {}            # the hub holds no file for 11-07
    html = " ".join(client.get("/output").text.split())
    assert "newer run, not on the hub" in html
    assert (f'<a href="/runs/{w[F9].name}">Open run '
            f'{O._run_when(w[F9].name)}</a>') in html
    assert ("A run for this date was made after the one the hub's files "
            "match, and not every hub file matches it. This card stays on "
            "the run the hub's files match; the later run's files are on "
            "its run page. If the hub takes them, this card shows that run "
            "once Update data has read them.") in html
    # a later run that failed is not named; one that finished is, the
    # newest first
    _stored(root, R28, {m: _runfile(B8, R07, m) for m in (OR, GH)},
            status="failed")
    assert _newer(A28)["run_id"] == w[F9].name
    k = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    assert _newer(A28) == {"run_id": k.name, "count": 2,
                           "when": O._run_when(k.name)}
    html = " ".join(client.get("/output").text.split())
    assert ("2 runs for this date were made after the one the hub's "
            "files match, and not every hub file matches them. This card "
            "stays on the run the hub's files match; the newest one's "
            "files are on its run page.") in html
    assert f'href="/runs/{k.name}"' in html
    # a later copy of the hub's rows is the card's run: nothing after it
    t = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    assert SUB.refresh()["flagged"] == [(R28, "tie")]
    assert _shown(A28) == {OR + MOD: t.name, GH + MOD: t.name}
    assert _newer(A28) == {}
    html = " ".join(client.get("/output").text.split())
    assert "newer run, not on the hub" not in html


def test_a_split_rounds_card_counts_from_its_newest_hub_run(
        hub, root):  # noqa: F811
    """The hub's Oracle file matches x, its Groundhog file y, made later:
    the card shows each, and names only a run made after y (w, made
    between them, is older than a file the hub holds)."""
    src, clone = hub
    x = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)})
    w = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    y = _stored(root, R28, {OR: _runfile(F9, R28, OR),
                            GH: _runfile(B8, R07, GH)})
    _publish(src, R28, {OR: _runfile(E27, R28, OR),
                        GH: _runfile(B8, R07, GH)}, clone)
    assert SUB.refresh()["flagged"] == [(R28, "split")]
    assert SUB.rank(A28, w.name) == 0
    assert _shown(A28) == {OR + MOD: x.name, GH + MOD: y.name}
    assert _newer(A28) == {}
    z = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    assert _shown(A28) == {OR + MOD: x.name, GH + MOD: y.name}
    assert _newer(A28) == {"run_id": z.name, "count": 1,
                           "when": O._run_when(z.name)}


def test_a_later_run_only_an_archive_folder_holds_is_not_named(
        hub, root):  # noqa: F811
    """The archive held f9f105 before the hub's files came, and its
    workroot is gone: the card shows e27e6e and names no run, since
    f9f105's files live only in the archive folder, which Update data
    moves onto e27e6e."""
    src, clone = hub
    w = _case(root)
    arch = root / "archive" / A28
    assert P._archive_run(w[F9], A28) == str(arch)
    shutil.rmtree(w[F9])
    ui_shared._invalidate_scans()
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert _shown(A28) == {OR + MOD: w[E27].name, GH + MOD: w[E27].name}
    assert _newer(A28) == {}


def test_a_later_run_on_the_hub_or_on_the_card_is_not_named(
        hub, root):  # noqa: F811
    """The hub holds e27e6e's rows for two states. A later rerun of those
    states matches every file: it is on the hub, and not named; nor is a
    later vintage backtest, or a later run whose files the card already
    shows (under the hub's names, beside the -modified files the hub's
    match)."""
    src, clone = hub
    few = ["01", "12"]
    a = _stored(root, R28, {m: _runfile(E27, R28, m) for m in (OR, GH)},
                locations=_every())
    f = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)},
                locations=_every())
    s = _stored(root, R28, {m: _cut(_runfile(E27, R28, m), few)
                            for m in (OR, GH)})
    v = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)})
    _vintage(v)
    _publish(src, R28, {m: _cut(_runfile(E27, R28, m), few)
                        for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    assert SUB.rank(A28, s.name) == 2 and SUB.rank(A28, f.name) == 1
    assert SUB.rank(A28, v.name) == 0
    assert _shown(A28) == {OR + MOD: a.name, GH + MOD: a.name}
    assert _newer(A28) == {"run_id": f.name, "count": 1,
                           "when": O._run_when(f.name)}
    c = _stored(root, R28, {m: _runfile(E5, R07, m) for m in (OR, GH)},
                suffix="")
    assert _shown(A28) == {OR + MOD: a.name, GH + MOD: a.name,
                           OR: c.name, GH: c.name}
    assert _newer(A28)["run_id"] == f.name


def test_update_data_puts_the_archive_on_the_submitted_run(hub, root):  # noqa: F811
    """The archive held the later experiment before the hub held the
    files (the two wrong weeks of D13): Update data reads the files, puts
    the archive on the run they match, says so, and records it on that
    run's row; a second press changes nothing. While a console run is on
    the archive is left for the next press."""
    src, clone = hub
    w = _case(root)
    for k, asof in ((E5, A07), (F9, A28)):
        assert P._archive_run(w[B8 if k == E5 else E27], asof)
        assert P._archive_run(w[k], asof)           # the later one wins
        assert _held(asof) == w[k].name
    _write(src, {f"model-output/{m}/{rnd}-{m}.csv": _hubfile(rnd, m)
                 .decode() for rnd in (R07, R28) for m in (OR, GH)})
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "NAU files")
    ui_state._status["running"] = "run:someone"
    ui_state._status["phase"] = "fitting"
    flash, kind = _press()
    assert "archive" not in flash, flash
    assert _held(A07) == w[E5].name and _held(A28) == w[F9].name
    assert SUB.read()["rounds"][R28]["runs"] == [w[E27].name]
    ui_state._status["running"] = None
    # an earlier archive error on the run is cleared once it is archived
    Ledger().update_outcome(w[E27].name, {"archive_error": "disk full"})
    flash, kind = _press()
    assert (f"archive {A07} now holds {w[B8].name}, the run the hub's "
            f"files match (it held {w[E5].name})") in flash
    assert (f"archive {A28} now holds {w[E27].name}, the run the hub's "
            f"files match (it held {w[F9].name})") in flash
    assert kind == "ok"
    assert _held(A07) == w[B8].name and _held(A28) == w[E27].name
    row = json.loads(Ledger().row(w[E27].name)["outcome"])
    assert row["archived"] == str(root / "archive" / A28)
    assert row["archive_error"] == ""
    assert "archive_error" not in json.loads(
        Ledger().row(w[B8].name)["outcome"])
    flash, kind = _press()
    assert "now holds" not in flash
    # a week with no folder gets one; a held run whose own folder is gone
    # is named as the only copy the archive kept
    shutil.rmtree(root / "archive" / A28)
    P._archive_run(w[F9], A28)
    shutil.rmtree(w[F9])
    shutil.rmtree(root / "archive" / A07)
    ui_shared._invalidate_scans()
    assert P.archive_submitted() == [
        f"archive {A07} now holds {w[B8].name}, the run the hub's files "
        "match (it had no folder)",
        f"archive {A28} now holds {w[E27].name}, the run the hub's files "
        f"match (it held {w[F9].name}, whose files were kept only there)"]
    # an archive folder whose record names no run
    rec_p = root / "archive" / A28 / "archive.json"
    held = json.loads(rec_p.read_text())
    held.pop("run_id")
    rec_p.write_text(json.dumps(held))
    assert P.archive_submitted() == [
        f"archive {A28} now holds {w[E27].name}, the run the hub's files "
        "match (it held a run with no record)"]
    # a submitted run whose folder is gone is never archived from the
    # record: the archive keeps what it holds
    shutil.rmtree(root / "archive" / A07)
    P._archive_run(w[E5], A07)
    shutil.rmtree(w[B8])
    ui_shared._invalidate_scans()
    assert P.archive_submitted() == []
    assert _held(A07) == w[E5].name


def test_a_one_model_or_research_run_is_never_archived_from_the_record(
        hub, root):  # noqa: F811
    """Nor a run whose results name another as-of date."""
    src, clone = hub
    files = {m: _runfile(E27, R28, m) for m in (OR, GH)}
    one = _stored(root, R28, files, engine="analogue")
    res = _stored(root, R28, files, research=True)
    other = _stored(root, R28, files)
    r = json.loads((other / "results.json").read_text())
    (other / "results.json").write_text(json.dumps(
        dict(r, forecast_date="2026-11-14")))
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["rounds"] == 1
    assert SUB.read()["rounds"][R28]["runs"] == [one.name, res.name,
                                                 other.name]
    assert P.archive_submitted() == []
    assert not (root / "archive" / A28).exists()
    # a run that matches one file is archived when no run that matches
    # both can be
    half = _stored(root, R28, {m: _runfile(F9, R28, m) for m in (OR, GH)})
    assert SUB.refresh()["flagged"] == [(R28, "split")]
    assert SUB.rank(A28, half.name) == 1
    assert P.archive_submitted() == [
        f"archive {A28} now holds {half.name}, the run the hub's files "
        "match (it had no folder)"]


def test_an_archived_run_whose_folder_is_gone_still_counts(hub, root):  # noqa: F811
    """The record reads an archive folder's files when its run's folder is
    gone (the run id from archive.json), and Output shows them ahead of a
    later run's; the archive stays on that run."""
    src, clone = hub
    w = _case(root)
    arch = root / "archive" / A28
    assert P._archive_run(w[E27], A28) == str(arch)
    shutil.rmtree(w[E27])
    ui_shared._invalidate_scans()
    assert _shown(A28) == {OR + MOD: w[F9].name, GH + MOD: w[F9].name}
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["ok"]
    rec = SUB.read()["rounds"][R28]
    assert rec["runs"] == [w[E27].name]
    assert rec["files"][GH]["runs"] == sorted([w[E27].name, w[F9].name])
    ui_shared._invalidate_scans()
    assert _shown(A28) == {OR + MOD: w[E27].name, GH + MOD: w[E27].name}
    assert P.archive_submitted() == []
    assert _held(A28) == w[E27].name


def test_a_run_folder_without_its_results_reads_the_archives(hub, root):  # noqa: F811
    """The archive holds e27e6e; its own folder kept its files but lost
    its results.json: the archive folder's says what run it is, so the
    round is not flagged."""
    src, clone = hub
    w = _case(root)
    assert P._archive_run(w[E27], A28)
    (w[E27] / "results.json").unlink()
    _publish(src, R28, {m: _hubfile(R28, m) for m in (OR, GH)}, clone)
    assert SUB.refresh()["flagged"] == []
    assert SUB.read()["rounds"][R28]["runs"] == [w[E27].name]


def test_update_data_warns_when_the_hubs_files_cannot_be_read(
        hub, root, monkeypatch):  # noqa: F811
    """The hub listed NAU's files but they could not be read: Update data
    says so as a warning and leaves the archive alone; a clone FluBNF
    cannot list them in says nothing."""
    src, clone = hub
    w = _case(root)
    P._archive_run(w[F9], A28)
    _write(src, {f"model-output/{m}/{R28}-{m}.csv": _hubfile(R28, m)
                 .decode() for m in (OR, GH)})
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "NAU files")
    real = SUB._contents
    monkeypatch.setattr(SUB, "_contents", lambda blobs, timeout: {})
    flash, kind = _press()
    assert "NAU's files on the hub could not be read: the hub clone could " \
        "not give 2 of NAU's files" in flash, flash
    assert kind == "warn"
    assert _held(A28) == w[F9].name and not SUB.record_path().exists()
    monkeypatch.setattr(SUB, "_contents", real)
    monkeypatch.setattr(SUB, "hub_files", lambda timeout=60: (_ for _ in ())
                        .throw(OSError("the hub clone has no origin/main")))
    flash, kind = _press()
    assert "NAU" not in flash and "archive" not in flash, flash
    assert _held(A28) == w[F9].name


# ------------------------------------------------- the data file's blob

def test_a_run_records_its_data_files_git_blob(hub, tmp_path, monkeypatch):  # noqa: F811
    """Lane 01 C4: the pinned copy's blob id, git's own; whether it is
    the blob HEAD holds at the file's path, and HEAD's commit when it is;
    "" and False when the file on disk is not HEAD's; only the blob when
    git cannot answer or the file is not the hub clone's."""
    src, clone = hub
    live = clone / data.LIVE_TARGET
    copy = tmp_path / "copy.csv"
    shutil.copyfile(live, copy)
    rel = live.relative_to(clone).as_posix()
    # the bytes as they are (a checkout with core.autocrlf, as on Windows,
    # holds CRLF where git stores LF)
    assert data.git_blob(copy) == git(
        clone, "hash-object", "--no-filters", "--", str(copy)).strip()
    want = git(clone, "rev-parse", f"HEAD:{rel}").strip()
    rec = data.blob_record(copy, live)
    assert rec == {"git_blob": want, "matches_head": True,
                   "hub_commit": git(clone, "rev-parse", "HEAD").strip()}
    copy.write_text(live.read_text() + "2098-12-31,US,US,1,1.0\n")
    rec = data.blob_record(copy, live)
    assert rec["matches_head"] is False and rec["hub_commit"] == ""
    assert rec["git_blob"] == git(clone, "hash-object", f"--path={rel}",
                                  "--", str(copy)).strip() != want
    # a file outside the hub clone (a shipped snapshot)
    assert data.blob_record(copy, tmp_path / "shipped.csv") == {
        "git_blob": data.git_blob(copy)}

    def no_git(*a, **k):
        raise FileNotFoundError("git")
    monkeypatch.setattr(data, "_git", no_git)
    assert data.blob_record(copy, live) == {"git_blob": data.git_blob(copy)}
    assert data.git_blob(tmp_path / "none.csv") == ""
