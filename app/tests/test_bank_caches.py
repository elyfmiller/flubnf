"""`flubnf bank verify` and `build` compare with what Delphi says now.

Both read the stream caches under app/state, which are reused whatever their
age, so verify compared the committed bank with the replies it was built from
and said "identical", and build would have committed the same old data under
a new date. A Delphi here answers from this file: no test uses the network.
"""
import json
import re
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from flubnf import bank as B, flusurv, iliplus, nrevss    # noqa: E402
from flubnf.cli import app                                # noqa: E402

WEEKS = [202340, 202341, 202342]
NO_RESULTS = {"result": -2, "message": "no results"}
CUT = {"result": 2, "message": "too many results, data truncated"}


class Delphi:
    """The endpoints as they answer: rows for the places it has, "no
    results" when it has none, `reply` in place of everything."""

    def __init__(self):
        self.asked, self.weeks, self.value = [], list(WEEKS), 2.0
        self.places = {"ca", "co"}
        self.reply = None
        self.out = None                 # the issues published; None: all

    def __call__(self, url, timeout=None):
        self.asked.append(url)
        if self.reply is not None:
            return self.reply(url) if callable(self.reply) else self.reply
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        surv = "/flusurv/" in url
        if self.out is not None and int(q["issues"][0]) not in self.out:
            return dict(NO_RESULTS)
        names = q["locations" if surv else "regions"][0].split(",")
        rows = []
        for n in names:
            for w in (self.weeks if n in self.places else []):
                r = {"location": n} if surv else {"region": n}
                r |= {"epiweek": w, "issue": int(q.get("issues", [w])[0])}
                r |= ({"rate_overall": self.value} if surv else
                      {"wili": self.value, "ili": self.value}
                      if "/fluview/" in url else
                      {"total_a": 30, "total_b": 10, "total_specimens": 100})
                rows.append(r)
        return {"result": 1, "message": "success", "epidata": rows} \
            if rows else dict(NO_RESULTS)


@pytest.fixture
def delphi(tmp_path, monkeypatch):
    """Delphi, and the stream caches of this machine, each holding an old
    answer to the very questions a build asks."""
    d = Delphi()
    for mod, name in ((flusurv, "flusurv"), (iliplus, "iliplus"),
                      (nrevss, "nrevss")):
        monkeypatch.setattr(mod, "CACHE_DIR", tmp_path / "kept" / name)
        monkeypatch.setattr(mod, "_http_json", d)
    d.slept = []
    monkeypatch.setattr(iliplus.time, "sleep", d.slept.append)
    monkeypatch.setattr(nrevss, "_failed", {"at": None})
    monkeypatch.setattr(iliplus, "state_regions", lambda csv=None: ["ca", "co"])

    def sites(cache_dir=None):
        d.asked.append(f"sites into {cache_dir}")
        return ["ca", "co"]
    monkeypatch.setattr(flusurv, "catchment", sites)
    return d


def _commit(stream, tmp_path) -> Path:
    """A committed bank, built through this machine's own caches as an
    earlier build did, so those caches now hold the replies it came from."""
    banks = tmp_path / "banks"
    bank, url = B.build_from_source(stream)
    B.write(stream, bank, source_url=url, built_utc="2026-09-21T00:00:00",
            banks_dir=banks)
    return banks


def _run(*args):
    r = CliRunner().invoke(app, ["bank", *map(str, args)])
    return r.exit_code, re.sub(r"\s+", " ", r.output)


def _files(folder: Path) -> dict:
    return {str(p.relative_to(folder)): p.read_bytes()
            for p in sorted(folder.rglob("*")) if p.is_file()}


STREAMS = pytest.mark.parametrize("stream", B.STREAMS)


@STREAMS
def test_verify_sees_what_changed_since_the_bank_was_built(
        delphi, tmp_path, stream):
    banks = _commit(stream, tmp_path)
    kept = _files(tmp_path / "kept")
    assert kept, "the caches hold the replies the bank came from"
    delphi.weeks.append(202343)                     # Delphi has a new week
    code, out = _run("verify", stream, "--banks", banks)
    assert code == 1 and "DRIFT" in out and "identical" not in out
    assert "added 2" in out                         # a cell for each place
    assert "epiweeks 202340 to 202343" in out
    assert _files(tmp_path / "kept") == kept, "this machine's caches moved"


@STREAMS
def test_identical_is_said_of_data_just_received(delphi, tmp_path, stream):
    banks = _commit(stream, tmp_path)
    delphi.asked.clear()
    code, out = _run("verify", stream, "--banks", banks)
    assert code == 0 and ("identical: the committed bank matches what "
                          "Delphi Epidata serves now") in out
    assert any(a.startswith("https") for a in delphi.asked)
    weeks = (date.today() - date(2023, 10, 21)).days // 7
    assert ("epiweeks 202340 to 202342: the newest week ended 2023-10-21, "
            f"{weeks} weeks ago") in out
    assert "cells, 2023-10-07 to 2023-10-21, built 2026-09-21" in out
    for name in {"flusurv": ["FluSurv-NET"],
                 "iliplus": ["ILINet", "clinical labs"]}[stream]:
        assert f"received 6 {name} rows" in out


@STREAMS
@pytest.mark.parametrize("reply", [
    dict(NO_RESULTS), CUT | {"epidata": []},
    {"result": 1, "message": "success", "epidata": []},
    {"result": -1, "message": "database error"}, {}],
    ids=["none", "cut", "empty", "error", "nothing"])
def test_no_rows_is_never_identical(delphi, tmp_path, stream, reply):
    banks = _commit(stream, tmp_path)
    before = _files(banks)
    delphi.reply = reply
    code, out = _run("verify", stream, "--banks", banks)
    assert code == 1 and "identical" not in out and "DRIFT" not in out
    assert "could not rebuild from source" in out
    code, out = _run("build", stream, "--out", banks)
    assert code == 1 and "build failed" in out and "commit both" not in out
    assert _files(banks) == before, "a failed build touched the bank"


def test_one_source_without_rows_is_said(delphi, tmp_path):
    """The bank is a product of two sources, so a silent one empties it."""
    banks = _commit("iliplus", tmp_path)
    full = Delphi()
    delphi.reply = lambda url: (dict(NO_RESULTS) if "fluview_clinical" in url
                                else full(url))
    code, out = _run("verify", "iliplus", "--banks", banks)
    assert code == 1 and "sent no clinical labs rows" in out


@STREAMS
def test_an_answer_cut_short_is_refused(delphi, tmp_path, stream):
    banks = _commit(stream, tmp_path)
    full = Delphi()
    delphi.reply = lambda url: full(url) | CUT
    code, out = _run("verify", stream, "--banks", banks)
    assert code == 1 and "too many results, data truncated" in out
    assert "DRIFT" not in out


@STREAMS
def test_build_writes_what_delphi_says_now(delphi, tmp_path, stream):
    banks = _commit(stream, tmp_path)
    kept = _files(tmp_path / "kept")
    delphi.weeks.append(202343)
    code, out = _run("build", stream, "--out", banks)
    assert code == 0, out
    assert "changed: +2 cells, -0, 0 revised" in out
    assert "A forecast that takes donors from this bank changes with it." \
        in out
    assert "epiweeks 202340 to 202343" in out
    bank, man = B.read(stream, banks)
    assert man["span"] == ["2023-10-07", "2023-10-28"] and len(bank) == 8
    assert _files(tmp_path / "kept") == kept
    # and again, with nothing new
    code, out = _run("build", stream, "--out", banks)
    assert code == 0 and "unchanged from the committed bank" in out
    assert "changes with it" not in out


@STREAMS
def test_a_bank_that_lost_a_location_is_not_written_unasked(
        delphi, tmp_path, stream):
    banks = _commit(stream, tmp_path)
    before = _files(banks)
    delphi.places = {"ca"}
    code, out = _run("build", stream, "--out", banks)
    assert code == 1 and "nothing written" in out and "rows for co," in out
    assert "--fewer-locations" in out and _files(banks) == before
    code, out = _run("build", stream, "--out", banks, "--fewer-locations")
    assert code == 0 and "-3, 0 revised" in out
    assert {r for r, _ in B.read(stream, banks)[0]} == {"ca"}


def test_rows_that_make_no_cell_are_said_to_be_that(delphi):
    full = Delphi()

    def reply(url):
        env = full(url)
        for r in env["epidata"]:
            if "total_a" in r:
                r["total_a"] = r["total_b"] = 0
        return env
    delphi.reply = reply
    with pytest.raises(ValueError, match="no week of what Delphi"):
        B.build_fresh("iliplus")


def test_a_build_stopped_by_the_user_leaves_no_folder(
        delphi, tmp_path, monkeypatch):
    monkeypatch.setattr(B.tempfile, "tempdir", str(tmp_path / "t"))
    (tmp_path / "t").mkdir()

    def stop(url):
        raise KeyboardInterrupt
    delphi.reply = stop
    with pytest.raises(KeyboardInterrupt):
        B.build_fresh("iliplus")
    assert list((tmp_path / "t").iterdir()) == []


def test_a_long_build_says_where_it_is(delphi, tmp_path, monkeypatch):
    names = [f"r{i:02d}" for i in range(iliplus.BATCH + 3)]
    delphi.places = set(names)
    monkeypatch.setattr(iliplus, "state_regions", lambda csv=None: names)
    said = []
    B.build_fresh("iliplus", say=said.append)
    assert said == [f"{s}: asked for {n} of 15 locations"
                    for s in ("ILINet", "clinical labs") for n in (12, 15)]


def test_the_replies_are_not_left_behind(delphi, tmp_path, monkeypatch):
    monkeypatch.setattr(B.tempfile, "tempdir", str(tmp_path / "t"))
    (tmp_path / "t").mkdir()
    B.build_fresh("iliplus")
    assert list((tmp_path / "t").iterdir()) == []
    with pytest.raises(ValueError, match="unknown stream"):
        B.build_fresh("nonsense")


def test_an_empty_bank_leaves_the_committed_one(delphi, tmp_path):
    banks = _commit("flusurv", tmp_path)
    before = _files(banks)
    with pytest.raises(ValueError, match="empty"):
        B.write("flusurv", {}, source_url="x", built_utc="y", banks_dir=banks)
    assert _files(banks) == before


# ------------------------------------------------- which replies are kept

def _issue(weeks_ago: int) -> int:
    """By the caches' clock, which is UTC's day and not always this one."""
    return nrevss._ew(datetime.now(timezone.utc).date()
                      - timedelta(weeks=weeks_ago))


def _at(monkeypatch, **ago):
    """The clock of the caches, so long before now."""
    t = datetime.now(timezone.utc) - timedelta(**ago)
    monkeypatch.setattr(nrevss, "_now", lambda: t)


READERS = pytest.mark.parametrize("mod, read", [
    (nrevss, lambda i: nrevss._snapshot("ca", i, 202340, i)),
    (iliplus, lambda i: iliplus._snapshot("ca", i, 202340, i))],
    ids=["clinical", "ILINet"])


@READERS
def test_an_issue_not_out_yet_is_asked_for_again(
        delphi, monkeypatch, mod, read):
    """Delphi says "no results" of an issue it has not published, as of one
    it never will. Only the second is final."""
    delphi.reply = dict(NO_RESULTS)
    for weeks_ago, final in ((0, False), (nrevss.SETTLED_WEEKS - 1, False),
                             (nrevss.SETTLED_WEEKS, True)):
        issue, n = _issue(weeks_ago), len(delphi.asked)
        _at(monkeypatch, hours=0)
        assert read(issue) == [] and read(issue) == []
        assert len(delphi.asked) - n == 1, "asked twice within the hour"
        _at(monkeypatch, hours=-nrevss.RECHECK_HOURS - 1)     # later that day
        assert read(issue) == []
        assert len(delphi.asked) - n == (1 if final else 2), weeks_ago
    # once it is out, the next read has it, and keeps it
    delphi.reply, delphi.weeks = None, [_issue(0)]
    _at(monkeypatch, hours=-3 * nrevss.RECHECK_HOURS)
    n = len(delphi.asked)
    for _ in range(2):
        assert [r["epiweek"] for r in read(_issue(0))] == [_issue(0)]
    assert len(delphi.asked) - n == 1


@READERS
def test_an_empty_file_from_before_is_not_believed(delphi, mod, read):
    """Files kept before the time was: "no results" for an issue that has
    come out since. Offline there is nothing better."""
    issue = 202410
    path = mod.CACHE_DIR / f"ca_{issue}.json"
    path.parent.mkdir(parents=True)
    old = json.dumps({"region": "ca", "issue": issue,
                      "epiweeks": [202340, issue], "response": NO_RESULTS})
    path.write_text(old)

    def dead(url):
        raise RuntimeError("network error")
    delphi.reply = dead
    assert read(issue) == [] and path.read_text() == old
    assert read(issue) == [] and len(delphi.asked) == 1, "one timeout each"
    nrevss._failed["at"] -= nrevss.RETRY_AFTER_S
    delphi.reply = None
    assert [r["epiweek"] for r in read(issue)] == WEEKS


@pytest.mark.parametrize("text", [
    "", "{", "[]", '{"epiweeks": [202340, 202410]}',
    json.dumps({"issue": 202410, "epiweeks": [202340, 202410], "asked": "?",
                "response": NO_RESULTS}),
    json.dumps({"issue": 202410, "epiweeks": 3, "response": NO_RESULTS}),
    json.dumps({"issue": 202410, "epiweeks": [202340, 202410],
                "asked": "2026-12-30T00:00:00", "response": NO_RESULTS})],
    ids=["empty", "cut", "list", "no answer", "no time", "no weeks", "no zone"])
@READERS
def test_a_file_that_cannot_be_read_is_asked_for_again(
        delphi, mod, read, text):
    path = mod.CACHE_DIR / "ca_202410.json"
    path.parent.mkdir(parents=True)
    path.write_text(text)
    assert len(read(202410)) == 3 and len(read(202410)) == 3
    assert len(delphi.asked) == 1
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_an_error_from_delphi_leaves_the_kept_answer(delphi, monkeypatch):
    """As offline: what is kept stands for a minute, then it is asked for."""
    issue = _issue(0)
    delphi.reply = dict(NO_RESULTS)
    assert nrevss._snapshot("ca", issue, 202340, issue) == []
    _at(monkeypatch, days=-1)
    delphi.reply = {"result": -1, "message": "database error"}
    for _ in range(3):
        assert nrevss._snapshot("ca", issue, 202340, issue) == []
    assert len(delphi.asked) == 2
    with pytest.raises(RuntimeError, match="database error"):
        nrevss._snapshot("co", issue, 202340, issue)
    nrevss._failed["at"] -= nrevss.RETRY_AFTER_S
    delphi.reply = None
    assert len(nrevss._snapshot("ca", issue, 202340, issue)) == 3


@pytest.mark.parametrize("asked, issue, final", [
    ("2026-01-07", 202550, True), ("2026-01-07", 202551, True),
    ("2026-01-07", 202552, False), ("2026-01-21", 202553, True),
    ("2026-01-21", 202601, False), ("2027-01-06", 202650, True),
    ("2027-01-06", 202651, False), ("2027-01-06", None, False)])
def test_when_no_rows_is_final_over_a_new_year(
        tmp_path, monkeypatch, asked, issue, final):
    p = tmp_path / "ca.json"
    p.write_text(json.dumps({
        "region": "ca", "issue": issue, "epiweeks": [202340, 202652],
        "asked": f"{asked}T12:00:00+00:00", "response": NO_RESULTS}))
    t = datetime.fromisoformat(f"{asked}T12:00:00+00:00")
    monkeypatch.setattr(nrevss, "_now", lambda: t + timedelta(days=400))
    assert nrevss.kept(p, 202340, 202652) == ([], final)


LOCATIONS = Path(nrevss.__file__).parent / "data" / "locations.csv"


def test_a_run_offline_reads_what_it_read_online(delphi, monkeypatch):
    """This week's issue is not out and last week's is. The run's typed
    channel comes from last week's, with or without the network."""
    delphi.out = {_issue(1)}
    delphi.weeks = [nrevss._ew_shift(_issue(0), -k) for k in (5, 4, 3)]
    asof = datetime.now(timezone.utc).date()

    def series():
        return nrevss.a_share_series("California",
                                     asof - timedelta(weeks=20), asof,
                                     locations_csv=LOCATIONS)
    online = series()
    assert len(online) == 3 and set(online["source"]) == {"ca"}

    def dead(url):
        raise RuntimeError("network error")
    delphi.reply = dead
    _at(monkeypatch, days=-1)
    assert series().equals(online)
    assert nrevss.a0_share("California", asof - timedelta(weeks=20), asof,
                           locations_csv=LOCATIONS) == 0.75


def test_a_vintage_build_asks_in_batches_and_then_not_at_all(
        delphi, monkeypatch):
    names = [f"r{i:02d}" for i in range(2 * iliplus.BATCH)]
    delphi.places = set(names) - {"r03"}
    delphi.out = {_issue(1)}
    delphi.weeks = [nrevss._ew_shift(_issue(0), -k) for k in (5, 4, 3)]
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(weeks=20)

    def build():
        n = len(delphi.asked)
        bank = iliplus.build_bank(start, today, regions=names, pause_s=0)
        return bank, len(delphi.asked) - n
    bank, asked = build()
    assert {r for r, _ in bank} == set(names) - {"r03"} and len(bank) == 69
    # two sources: two batches for this week's issue and two for last
    # week's, then one request for the location that is in neither
    assert asked == 2 * (2 + 2 + 1)
    assert build() == (bank, 0)
    # a day later the empty answers are asked for again, in batches
    _at(monkeypatch, days=-1)
    assert build() == (bank, 2 * (2 + 1 + 1))
    # and offline what was kept stands, after one failed request
    _at(monkeypatch, days=-2)

    def dead(url):
        raise RuntimeError("network error")
    delphi.reply = dead
    assert build() == (bank, 1)


def test_a_first_build_offline_says_so(delphi):
    def dead(url):
        raise RuntimeError("network error")
    delphi.reply = dead
    with pytest.raises(RuntimeError, match="network error"):
        iliplus.build_bank("2023-10-01", "2024-01-06")


def test_only_a_429_is_waited_for(delphi):
    """The address of issue 202429 holds a 429 too."""
    delphi.reply = {"result": -1, "message": "database error"}

    def read():
        return iliplus._retry_429(nrevss._snapshot, "ca", 202429, 202340,
                                  202429)
    with pytest.raises(RuntimeError, match="database error"):
        read()
    assert delphi.slept == [] and len(delphi.asked) == 1

    def busy(url):
        raise RuntimeError(f"NREVSS fetch failed ({url}: HTTP Error 429: "
                           "Too Many Requests)")
    delphi.reply = busy
    with pytest.raises(RuntimeError, match="429"):
        read()
    assert len(delphi.slept) == iliplus.RETRY_ON_429 - 1


def test_an_empty_flusurv_file_is_not_believed(delphi):
    path = flusurv.CACHE_DIR / "snapshot.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"locations": ["ca"], "epiweeks": [202340] * 2,
                                "response": NO_RESULTS}))
    assert len(flusurv._snapshot(["ca"], 202340, 999999)) == 3
    path.unlink()
    delphi.reply = dict(NO_RESULTS)
    assert flusurv._snapshot(["ca"], 202340, 999999) == []
    assert not path.exists()


@READERS
def test_a_file_answers_only_for_the_weeks_it_was_asked_for(delphi, mod, read):
    issue = 202410
    assert len(read(issue)) == 3 and len(delphi.asked) == 1
    assert len(read(issue)) == 3 and len(delphi.asked) == 1
    delphi.weeks = [202335, *WEEKS]
    assert len(mod._snapshot("ca", issue, 202335, issue)) == 4
    assert [r["epiweek"] for r in mod._snapshot("ca", issue, 202341, 202341)] \
        == [202341]
    assert len(delphi.asked) == 2


def test_an_error_or_a_cut_answer_is_not_kept(delphi, tmp_path):
    for reply in ({"result": -1, "message": "database error"},
                  CUT | {"epidata": [{"epiweek": 202340}]}):
        delphi.reply = reply
        for read in (lambda: nrevss._snapshot("ca", 202401, 202340, 202401),
                     lambda: iliplus._snapshot("ca", 202401, 202340, 202401),
                     lambda: iliplus._latest_typed("ca", "2023-10-01", None),
                     lambda: flusurv._snapshot(["ca"], 202340, 999999)):
            with pytest.raises(RuntimeError, match=re.escape(reply["message"])):
                read()
    assert not (tmp_path / "kept").exists()


def test_a_cut_batch_is_asked_for_place_by_place(delphi, tmp_path):
    """Twelve locations in one request can be more rows than Delphi sends.
    The places missing from the cut answer used to be kept as empty."""
    full = Delphi()

    def reply(url):
        env = full(url)
        return (env | CUT | {"epidata": env["epidata"][:3]}
                if "%2C" in url else env)
    delphi.reply = reply
    said = []
    bank = iliplus.build_bank("2023-10-01", None, say=said.append)
    assert said[0].endswith("no full answer, so each is asked for on its own")
    assert {k[0] for k in bank} == {"ca", "co"} and len(bank) == 6


def test_a_batch_keeps_delphis_own_words(delphi, tmp_path):
    delphi.places = {"ca"}
    iliplus.warm_caches(["ca", "co"], "2023-10-01", pause_s=0)
    for region, rows in (("ca", 3), ("co", 0)):
        blob = json.loads((iliplus.CACHE_DIR / f"{region}_latest.json")
                          .read_text())
        assert blob["response"]["message"] == "success"
        assert len(blob["response"]["epidata"]) == rows


def test_the_typed_share_still_never_raises(delphi):
    delphi.reply = {"result": -1, "message": "database error"}
    assert nrevss.a0_share("California", "2023-10-01", "2024-01-06",
                           locations_csv=LOCATIONS) == nrevss.DEFAULT_A_SHARE
