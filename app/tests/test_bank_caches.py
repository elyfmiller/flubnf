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
from datetime import date, timedelta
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

    def __call__(self, url, timeout=None):
        self.asked.append(url)
        if self.reply is not None:
            return self.reply(url) if callable(self.reply) else self.reply
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        surv = "/flusurv/" in url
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
    monkeypatch.setattr(iliplus.time, "sleep", lambda s: None)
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
    assert code == 0 and "identical: the committed bank is current" in out
    assert any(a.startswith("https") for a in delphi.asked)
    assert "epiweeks 202340 to 202342" in out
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
    return nrevss._ew(date.today() - timedelta(weeks=weeks_ago))


@pytest.mark.parametrize("mod, read", [
    (nrevss, lambda i: nrevss._snapshot("ca", i, 202340, i)),
    (iliplus, lambda i: iliplus._snapshot("ca", i, 202340, i))],
    ids=["clinical", "ILINet"])
def test_an_issue_not_out_yet_is_asked_for_again(delphi, mod, read):
    """Delphi says "no results" of an issue it has not published, as of one
    it never will. Only the second may be kept."""
    delphi.reply = dict(NO_RESULTS)
    for weeks_ago, kept in ((0, False), (nrevss.SETTLED_WEEKS - 1, False),
                            (nrevss.SETTLED_WEEKS, True)):
        issue, n = _issue(weeks_ago), len(delphi.asked)
        assert read(issue) == [] and read(issue) == []
        assert len(delphi.asked) - n == (1 if kept else 2), weeks_ago
        assert (mod.CACHE_DIR / f"ca_{issue}.json").exists() == kept
    # once it is out, the next read has it
    delphi.reply, delphi.weeks = None, [_issue(0)]
    assert [r["epiweek"] for r in read(_issue(0))] == [_issue(0)]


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
    bank = iliplus.build_bank("2023-10-01", None)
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
    csv = Path(nrevss.__file__).parent / "data" / "locations.csv"
    assert nrevss.a0_share("California", "2023-10-01", "2024-01-06",
                           locations_csv=csv) == nrevss.DEFAULT_A_SHARE
