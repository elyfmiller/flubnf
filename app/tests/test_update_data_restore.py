"""Update data on a real hub clone: blobless (--filter=blob:none), sparse
in non-cone mode with the patterns of the clone FluBNF's setup makes (the
hub's time series left out), cloned over file:// from a hub-shaped
repository. Decision D17(b): the clone is put back to HEAD before the
merge and after it, judging the working tree only.

The five states of plan step 8, each with its expected outcome:

1. HEAD moved, index and files old (many staged lines, most outside the
   folders FluBNF reads): restored, the pull succeeds, the notice says
   the hub files were restored, and "Data through" reads the new week.
2. A tracked file under those folders edited and not staged: discarded,
   and the notice names it.
3. A tracked file outside them edited and not staged: refused in words
   naming the file and the command; the clone untouched.
4. An untracked file in the way: refused naming the file; the clone
   untouched.
5. Clean: a plain fast-forward, with no word about a restore.

Before step 8, state 1 answered "Up to date" on last week's file until
the hub's next update, and from then on every press "Aborting".
"""
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import pytest                                       # noqa: E402
from fastapi.testclient import TestClient           # noqa: E402

from app.core import data                           # noqa: E402
from app.ui import server as srv                    # noqa: E402
from app.ui import shared as ui_shared              # noqa: E402
from app.ui import state as ui_state                # noqa: E402
from app.ui.routes import data as ui_data           # noqa: E402
from flubnf.settings import HUB_DIRS                # noqa: E402

client = TestClient(srv.app)

#: the hub's weeks in these tests (far from any shipped snapshot's)
W0, W1, W2 = "2098-09-06", "2098-09-13", "2098-09-20"
LIVE = data.LIVE_TARGET
ARCH = "auxiliary-data/target-data-archive"
#: the sparse patterns of the clone FluBNF's setup makes (non-cone)
PATTERNS = ("/*", "!/*/", "/auxiliary-data/", "/hub-config/",
            "/model-metadata/", "/model-output/", "!/model-output/*/",
            "/model-output/FluSight-baseline/",
            "/model-output/FluSight-ensemble/", "/src/", "/target-data/",
            "!/target-data/time-series.csv")
TEAMS = ("team-a", "team-b", "team-c", "team-d")


def git(repo, *args, check=True) -> str:
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c",
                        "user.email=t@example.com", *args],
                       capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"git {args}: {r.stderr}")
    return r.stdout


def _write(root: Path, files: dict) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")


def _rows(*weeks) -> str:
    return ("date,location,location_name,value,weekly_rate\n"
            + "".join(f"{w},US,US,{40 + i},1.0\n"
                      for i, w in enumerate(weeks)))


def _week(src: Path, *weeks, extra=None) -> None:
    """One hub week in `src`: the target file through weeks[-1], its
    archived copy, every team's and the comparators' forecasts, a line of
    the time series, and `extra` files."""
    w = weeks[-1]
    files = {LIVE: _rows(*weeks),
             f"{ARCH}/target-hospital-admissions_{w}.csv": _rows(*weeks),
             "target-data/time-series.csv": f"series through {w}\n"}
    for t in TEAMS + ("FluSight-baseline", "FluSight-ensemble"):
        files[f"model-output/{t}/{w}-{t}.csv"] = f"{t} {w}\n"
    files.update(extra or {})
    _write(src, files)
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", f"week {w}")


@pytest.fixture
def hub(tmp_path, monkeypatch):
    """(src, clone): the hub's first week in src, cloned blobless and
    sparse, and the data module pointed at the clone."""
    src, clone = tmp_path / "src", tmp_path / "hub"
    src.mkdir()
    git(src, "init", "-q")
    git(src, "symbolic-ref", "HEAD", "refs/heads/main")
    # what a partial clone's lazy fetches need from a file:// remote
    git(src, "config", "uploadpack.allowFilter", "true")
    git(src, "config", "uploadpack.allowAnySHA1InWant", "true")
    _write(src, {"README.md": "the hub\n", "LICENSE": "license\n",
                 "hub-config/tasks.json": "{}\n",
                 "model-metadata/NAU_PyBNF-X.yml": "team: NAU\n",
                 "src/check.R": "x\n", "model-output/README.md": "mo\n",
                 "auxiliary-data/locations.csv": "location,location_name\n"
                                                 "US,US\n"})
    _week(src, W0)
    subprocess.run(["git", "clone", "-q", "--filter=blob:none",
                    "--no-checkout", src.as_uri(), str(clone)],
                   check=True, capture_output=True)
    git(clone, "sparse-checkout", "set", "--no-cone", *PATTERNS)
    git(clone, "checkout", "-q", "main")
    assert git(clone, "config", "--get", "remote.origin.promisor").strip() \
        == "true"
    monkeypatch.setattr(data, "HUB", clone)
    monkeypatch.setattr(data, "ARCHIVE", clone / ARCH)
    monkeypatch.setattr(data, "SHIPPED", tmp_path / "no-shipped")
    # these files hold the US alone: which states reported is not the matter
    monkeypatch.setattr(ui_data, "_newest_report", lambda *a, **k: None)
    ui_shared._invalidate_scans()
    return src, clone


@pytest.fixture(autouse=True)
def _isolated():
    status, form = dict(ui_state._status), dict(ui_state._last_form)
    ui_state._status.update({"running": None, "phase": "", "run_label": ""})
    ui_state._status.pop("flash", None)
    yield
    ui_state._status.clear()
    ui_state._status.update(status)
    ui_state._last_form.clear()
    ui_state._last_form.update(form)
    ui_shared._invalidate_scans()


def _snapshot(clone: Path) -> dict:
    """What a refusal must leave as it was: HEAD, the index's entries, the
    files on disk and their bytes, the untracked files, the patterns."""
    files = {p.relative_to(clone).as_posix(): p.read_bytes()
             for p in clone.rglob("*")
             if p.is_file() and ".git" not in p.relative_to(clone).parts}
    return {"head": git(clone, "rev-parse", "HEAD"),
            "index": git(clone, "ls-files", "-s"),
            "files": files,
            "untracked": git(clone, "ls-files", "--others"),
            "patterns": (clone / ".git/info/sparse-checkout").read_text()}


def _missing(clone: Path) -> set:
    """Paths whose blobs the clone has not fetched, at FETCH_HEAD or HEAD."""
    out = git(clone, "rev-list", "--objects", "--missing=print", "--all")
    ids = {line[1:] for line in out.splitlines() if line.startswith("?")}
    tree = git(clone, "ls-tree", "-r", "HEAD")
    return {line.split("\t")[1] for line in tree.splitlines()
            if line.split()[2] in ids}


def _press() -> tuple:
    """Update data as the Data tab's button posts it: (the notice, its
    kind)."""
    ui_state._status.pop("flash", None)
    r = client.post("/data/pull", headers={"Accept": "application/json"})
    assert r.status_code == 200
    return (ui_state._status.get("flash") or "",
            ui_state._status.get("flash_kind"))


def _move_head(clone: Path) -> None:
    """The 01-F1 state: HEAD moves to origin's main, the index and the
    files stay (as a fetch into refs/heads/ that could not fast-forward
    the files left it, or git by hand)."""
    git(clone, "fetch", "-q", "origin", "main")
    git(clone, "update-ref", "refs/heads/main", "refs/remotes/origin/main")


def _outside(paths) -> list:
    return [p for p in paths
            if not any(p == d or p.startswith(d + "/") for d in HUB_DIRS)]


# --------------------------------------------------------------- state 1

def test_1_a_head_that_moved_is_restored_and_the_new_week_comes_in(hub):
    src, clone = hub
    _week(src, W0, W1, extra={"model-metadata/other-team.yml": "o\n",
                              "README.md": "the hub, revised\n"})
    _move_head(clone)
    staged = git(clone, "diff-index", "--cached", "--name-only", "HEAD",
                 "--").split()
    # many staged lines, most outside the folders FluBNF reads; none is
    # an unstaged edit
    assert len(staged) >= 8 and len(_outside(staged)) > len(staged) / 2
    assert git(clone, "diff-files", "--name-only") == ""
    _week(src, W0, W1, W2)
    # this is the state git's own fast-forward refuses ("Aborting")
    copy = clone.parent / "copy"
    shutil.copytree(clone, copy, symlinks=True)
    git(copy, "fetch", "-q", "origin", "main")
    r = subprocess.run(["git", "-C", str(copy), "merge", "--ff-only",
                        "--no-stat", "FETCH_HEAD"], capture_output=True,
                       text=True)
    assert r.returncode != 0 and "Aborting" in r.stderr
    patterns = (clone / ".git/info/sparse-checkout").read_text()
    assert data.live_newest_week() == W0
    notice, kind = _press()
    assert notice == (f"New data: through {W2} (was {W0[5:]}) · +2 weeks · "
                      "hub files restored to match the clone")
    assert kind == "ok"
    # "Data through" reads the new week; the clone is level with origin
    assert data.live_newest_week() == W2
    assert git(clone, "rev-parse", "HEAD") == git(clone, "rev-parse",
                                                  "origin/main")
    assert git(clone, "status", "--porcelain") == ""
    assert data.fresh_after_pull().is_fresh
    # the patterns as they were; files outside them never fetched or
    # written (the time series, the teams' forecasts)
    assert (clone / ".git/info/sparse-checkout").read_text() == patterns
    assert not (clone / "target-data/time-series.csv").exists()
    assert not (clone / "model-output/team-a").exists()
    missing = _missing(clone)
    assert "target-data/time-series.csv" in missing
    assert f"model-output/team-a/{W2}-team-a.csv" in missing
    # and the page reloaded after it says up to date, with the new week
    page = client.get("/data").text
    assert '<span class="uk-badge-t">up to date' in page


# --------------------------------------------------------------- state 2

def test_2_an_edit_under_the_read_folders_is_discarded_and_named(hub):
    src, clone = hub
    _week(src, W0, W1)
    edited = "auxiliary-data/locations.csv"
    (clone / edited).write_text("location,location_name\nUS,Edited\n")
    head_text = git(clone, "show", f"HEAD:{edited}")
    notice, kind = _press()
    assert notice == (f"New data: through {W1} (was {W0[5:]}) · +1 week · "
                      f"discarded an edit to {edited}")
    assert kind == "warn"
    assert (clone / edited).read_text() == head_text
    assert data.live_newest_week() == W1
    assert git(clone, "status", "--porcelain") == ""
    # several: named, the rest counted
    _week(src, W0, W1, W2)
    for p in (edited, LIVE, f"{ARCH}/target-hospital-admissions_{W0}.csv",
              f"model-output/FluSight-baseline/{W0}-FluSight-baseline.csv"):
        with open(clone / p, "a", encoding="utf-8") as fh:
            fh.write(f"{W0},US,US,99,1.0\n")
    notice, _kind = _press()
    assert notice.endswith(
        f" · discarded edits to auxiliary-data/locations.csv, {ARCH}/"
        f"target-hospital-admissions_{W0}.csv, model-output/FluSight-"
        f"baseline/{W0}-FluSight-baseline.csv and 1 more file")
    assert git(clone, "status", "--porcelain") == ""


def test_2c_a_discard_and_a_restore_are_both_said(hub):
    # state 1 with an edit under the read folders: the edit is named, and
    # the staged lines are said as restored
    src, clone = hub
    _week(src, W0, W1)
    _move_head(clone)
    _week(src, W0, W1, W2)
    edited = "auxiliary-data/locations.csv"
    (clone / edited).write_text("location,location_name\nUS,Edited\n")
    notice, kind = _press()
    assert notice == (f"New data: through {W2} (was {W0[5:]}) · +2 weeks · "
                      f"discarded an edit to {edited} · hub files restored "
                      "to match the clone")
    assert kind == "warn" and git(clone, "status", "--porcelain") == ""


def test_2b_staged_edits_never_refuse_and_are_restored(hub):
    src, clone = hub
    _week(src, W0, W1)
    (clone / "README.md").write_text("staged edit\n")
    git(clone, "add", "README.md")
    notice, kind = _press()
    assert notice.endswith(" · hub files restored to match the clone")
    assert git(clone, "status", "--porcelain") == ""
    assert data.live_newest_week() == W1


# --------------------------------------------------------------- state 3

@pytest.mark.parametrize("moved", [False, True], ids=["level", "head-moved"])
def test_3_an_edit_outside_the_read_folders_refuses_and_touches_nothing(
        hub, moved):
    src, clone = hub
    _week(src, W0, W1)
    if moved:
        # the staged lines of state 1 do not refuse; the edit does
        _move_head(clone)
        _week(src, W0, W1, W2)
    edited = "model-metadata/NAU_PyBNF-X.yml"
    (clone / edited).write_text("team: NAU\nmodel: draft\n")
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice == (
        f"Could not update the hub clone: {edited} has an edit outside the "
        "folders FluBNF reads, and Update data does not discard it. Copy "
        "what you want to keep out of the hub folder, then discard it in "
        f"a terminal with {data._cmd('checkout', '--', edited)} and Update "
        "data again.")
    assert kind == "error"
    assert _snapshot(clone) == before
    # a deleted file there is an edit too; four or more: the command
    # takes them all
    paths = ["README.md", "LICENSE", "src/check.R", "hub-config/tasks.json"]
    (clone / edited).write_text("team: NAU\n")
    git(clone, "checkout", "--", edited)
    (clone / "README.md").unlink()
    for p in paths[1:]:
        (clone / p).write_text("mine\n")
    before = _snapshot(clone)
    notice, _kind = _press()
    assert ("LICENSE, README.md, hub-config/tasks.json and 1 more file have "
            "edits outside the folders FluBNF reads") in notice
    assert data._cmd("checkout", "--", ".") in notice
    assert _snapshot(clone) == before


def test_3b_a_file_an_interrupted_restore_wrote_is_not_an_edit(hub):
    # HEAD moved, and a restore stopped part way had written HEAD's
    # README.md to disk before the index: the same bytes as HEAD's, so
    # nothing is lost and nothing refuses
    src, clone = hub
    _week(src, W0, W1, extra={"README.md": "the hub, revised\n"})
    _move_head(clone)
    (clone / "README.md").write_text(git(clone, "show", "HEAD:README.md"))
    assert git(clone, "diff-files", "--name-only").split() == ["README.md"]
    notice, kind = _press()
    assert (notice, kind) == (f"New data: through {W1} (was {W0[5:]}) · +1 "
                              "week · hub files restored to match the clone",
                              "ok")
    assert git(clone, "status", "--porcelain") == ""
    assert data.live_newest_week() == W1


@pytest.mark.parametrize("which", ["HEAD", "FETCH_HEAD"])
def test_3c_a_file_that_is_heads_or_the_hubs_newest_is_not_an_edit(
        hub, which):
    # outside the folders FluBNF reads, a file on disk that is HEAD's
    # version (a restore stopped part way) or FETCH_HEAD's (a merge
    # stopped part way), while the other differs: nothing is lost
    src, clone = hub
    _week(src, W0, W1, extra={"README.md": "the hub, revised\n"})
    if which == "HEAD":
        _move_head(clone)
        text = git(clone, "show", "HEAD:README.md")
    _week(src, W0, W1, W2, extra={"README.md": "the hub, revised again\n"})
    if which == "FETCH_HEAD":
        text = (src / "README.md").read_text()
    (clone / "README.md").write_text(text)
    assert "README.md" in git(clone, "diff-files", "--name-only").split()
    notice, kind = _press()
    assert kind == "ok" and notice.startswith(f"New data: through {W2}")
    assert git(clone, "status", "--porcelain") == ""
    assert (clone / "README.md").read_text() == "the hub, revised again\n"


def test_3d_a_file_the_hub_deletes_missing_on_disk_is_not_an_edit(hub):
    # a merge stopped part way had deleted LICENSE, which the hub deletes:
    # not the user's edit, so nothing refuses
    src, clone = hub
    (src / "LICENSE").unlink()
    _week(src, W0, W1)
    git(clone, "fetch", "-q", "origin", "main")
    (clone / "LICENSE").unlink()
    notice, kind = _press()
    assert kind == "ok" and notice.startswith(f"New data: through {W1}")
    assert git(clone, "status", "--porcelain") == ""
    assert not (clone / "LICENSE").exists()
    # one both still have, deleted, is an edit and refuses
    (clone / "README.md").unlink()
    _week(src, W0, W1, W2)
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice.startswith("Could not update the hub clone: README.md has "
                             "an edit outside the folders FluBNF reads")
    assert _snapshot(clone) == before


# --------------------------------------------------------------- state 4

def test_4_an_untracked_file_in_the_way_refuses_and_touches_nothing(hub):
    src, clone = hub
    _week(src, W0, W1)
    way = f"{ARCH}/target-hospital-admissions_{W1}.csv"
    (clone / way).write_text("my own copy\n")
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice == (
        f"Could not update the hub clone: {way} is in the way: the update "
        "writes a file there, and it is not part of the hub clone. Move it "
        "out of the hub folder, then Update data again. "
        f"{data._cmd('status', '--short')} lists untracked files after ??.")
    assert kind == "error"
    assert _snapshot(clone) == before
    # an untracked file nothing writes over is left alone
    (clone / way).unlink()
    (clone / "notes.txt").write_text("mine\n")
    notice, kind = _press()
    assert kind == "ok" and (clone / "notes.txt").read_text() == "mine\n"


def test_4b_an_untracked_file_the_restore_would_overwrite_refuses(hub):
    # HEAD moved onto a week whose archive file the index lacks: git reset
    # --hard would write over an untracked file there without a word
    src, clone = hub
    _week(src, W0, W1)
    _move_head(clone)
    way = f"{ARCH}/target-hospital-admissions_{W1}.csv"
    (clone / way).write_text("my own copy\n")
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice.startswith(f"Could not update the hub clone: {way} is in "
                             "the way")
    assert _snapshot(clone) == before
    # the same bytes as HEAD's: nothing to lose, so the update goes on
    (clone / way).write_text(git(clone, "show", f"HEAD:{way}"))
    notice, kind = _press()
    assert kind == "ok" and git(clone, "status", "--porcelain") == ""


def test_4c_a_folder_or_file_where_the_hub_writes_the_other_refuses(
        hub, monkeypatch):
    src, clone = hub
    # an untracked file where the hub adds a folder
    _week(src, W0, W1, extra={"hub-config/extra/x.json": "{}\n"})
    (clone / "hub-config/extra").write_text("mine\n")
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice.startswith("Could not update the hub clone: "
                             "hub-config/extra is in the way")
    assert kind == "error" and _snapshot(clone) == before
    (clone / "hub-config/extra").unlink()
    # an untracked folder where the hub adds a file, the untracked file
    # two levels below it: git would leave the hub's file unwritten and
    # say nothing
    (clone / "notes/sub").mkdir(parents=True)
    (clone / "notes/sub/mine.txt").write_text("mine\n")
    _week(src, W0, W1, W2, extra={"notes": "the hub's notes\n"})
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice.startswith("Could not update the hub clone: "
                             "notes/sub/mine.txt is in the way")
    assert kind == "error" and _snapshot(clone) == before
    # had the survey missed it, the files are checked after the restore,
    # and "restored" is never said of files that still differ
    real = data._file_paths
    monkeypatch.setattr(data, "_file_paths", lambda rev, paths: set())
    ui_state._status.pop("flash", None)
    r = client.post("/data/pull", headers={"Accept": "application/json"})
    notice = ui_state._status.get("flash")
    assert notice == (
        "Could not update the hub clone: it moved to the hub's newest "
        "commit, but its files still differ from that commit after FluBNF "
        "put them back. To see which: "
        f"{data._cmd('status', '--short')}.")
    assert ui_state._status.get("flash_kind") == "error"
    # the new week is in: not said to be unchanged
    assert r.json()["message"] == notice
    assert data.live_newest_week() == W2
    assert (clone / "notes/sub/mine.txt").read_text() == "mine\n"
    # the next press names the folder's file, not the hub's file it hides
    # (whose checkout would delete the folder)
    monkeypatch.setattr(data, "_file_paths", real)
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice.startswith("Could not update the hub clone: "
                             "notes/sub/mine.txt is in the way")
    assert _snapshot(clone) == before


def test_4d_untracked_files_in_the_hubs_folders_are_not_in_the_way(hub):
    # untracked files inside folders the hub tracks, and beside a file
    # whose name begins theirs, never refuse, and are kept
    src, clone = hub
    _week(src, W0, W1, extra={"notes": "the hub's notes\n"})
    mine = ["auxiliary-data/mine.txt", "hub-config/mine.txt",
            "hub-config/deep/er/mine.txt", "notes2/x", "notesx/y/z"]
    for p in mine:
        (clone / p).parent.mkdir(parents=True, exist_ok=True)
        (clone / p).write_text(f"{p}\n")
    notice, kind = _press()
    assert (notice, kind) == (f"New data: through {W1} (was {W0[5:]}) · +1 "
                              "week", "ok")
    assert all((clone / p).read_text() == f"{p}\n" for p in mine)
    assert (clone / "notes").read_text() == "the hub's notes\n"


# --------------------------------------------------------------- state 5

def test_5_a_clean_clone_fast_forwards_with_no_word_of_a_restore(hub):
    src, clone = hub
    _week(src, W0, W1)
    patterns = (clone / ".git/info/sparse-checkout").read_text()
    ok, msg = data.pull_hub()
    assert ok is True and " · " not in msg          # git's line, no note
    assert data.live_newest_week() == W1
    _week(src, W0, W1, W2)
    notice, kind = _press()
    assert (notice, kind) == (f"New data: through {W2} (was {W1[5:]}) · +1 "
                              "week", "ok")
    assert "restored" not in notice and "discarded" not in notice
    assert (clone / ".git/info/sparse-checkout").read_text() == patterns
    # nothing new: "Up to date", because git says the clone is level
    notice, kind = _press()
    assert (notice, kind) == (f"Up to date · data through {W2}", "ok")


# ------------------------------------------------- the clone's own commits

def test_commits_of_the_clones_own_refuse_and_touch_nothing(hub):
    src, clone = hub
    (clone / "README.md").write_text("a local commit\n")
    git(clone, "commit", "-q", "-am", "local")
    _week(src, W0, W1)
    # an edit a restore would discard survives the refusal too
    (clone / "auxiliary-data/locations.csv").write_text("mine\n")
    before = _snapshot(clone)
    notice, kind = _press()
    assert notice == (
        "Could not update the hub clone: the hub clone has commits of its "
        "own that the hub does not have, so it cannot move to the hub's "
        "newest files. To see them: "
        f"{data._cmd('log', '--oneline', 'origin/main..HEAD')}. FluBNF never "
        "removes commits.")
    assert kind == "error" and _snapshot(clone) == before


def test_a_clone_ahead_of_the_hub_is_said_as_such_after_the_update(
        hub, monkeypatch):
    from app.ui.routes.data import _hub_outcome
    src, clone = hub
    (clone / "README.md").write_text("a local commit\n")
    git(clone, "commit", "-q", "-am", "local")
    notice, kind = _press()
    assert (notice, kind) == (f"Updated · data through {W0} · the hub clone "
                              "is not on the hub's newest commit", "warn")
    # the card after it reads the same, not "Could not read the hub clone"
    f = data.fresh_after_pull()
    assert (f.behind, f.is_fresh) == (0, False)
    assert f.pill() == ("warn", "own commits")
    line = _hub_outcome(f)
    assert line["state"] == "warn" and line["text"].endswith(
        ", but the hub clone holds commits the hub does not have")
    # level, but git could not compare the file: not confirmed, said so
    git(clone, "reset", "-q", "--hard", "origin/main")
    monkeypatch.setattr(data, "_live_blob_stale", lambda: None)
    f = data.fresh_after_pull()
    assert (f.behind, f.is_fresh) == (0, False)
    line = _hub_outcome(f)
    assert line["state"] == "warn" and line["text"].endswith(
        ", but FluBNF could not confirm your copy of the flu data is the "
        "hub's")


# ------------------------------------------------- Check for new data

def test_the_check_says_up_to_date_only_when_the_file_is_origins(
        hub, monkeypatch):
    src, clone = hub
    f = data.check_freshness()
    assert f.is_fresh and f.detail == "up to date with origin"
    # state 1 after a commit that revises the week's values, no new week:
    # refs level, the file on disk last week's
    _write(src, {LIVE: _rows(W0).replace(",40,", ",41,")})
    git(src, "commit", "-q", "-am", "revised")
    _move_head(clone)
    f = data.check_freshness()
    assert (f.behind, f.is_fresh, f.tree_stale) == (0, False, True)
    assert f.detail == "the target file on disk is not origin's: Update data"
    assert f.pill() == ("warn", "stale files")
    # a read of origin's file that times out (01-F6) takes only its own
    # answer: the fetch did not fail, and the file check still says stale
    # (before, the one try skipped it and the check said "up to date")
    real = data._git

    def slow_show(args, timeout=60):
        if args[:1] == ["show"]:
            raise subprocess.TimeoutExpired(args, timeout)
        return real(args, timeout=timeout)
    monkeypatch.setattr(data, "_git", slow_show)
    f = data.check_freshness()
    assert (f.behind, f.is_fresh, f.tree_stale) == (0, False, True)
    assert f.detail == "the target file on disk is not origin's: Update data"
    monkeypatch.setattr(data, "_git", real)
    # Update data cures it, and the check then says up to date
    notice, kind = _press()
    assert (notice, kind) == (f"Up to date · data through {W0} · 1 revised "
                              "value · hub files restored to match the "
                              "clone", "ok")
    assert data.check_freshness().is_fresh


def test_the_checks_other_steps_keep_their_answers(hub, monkeypatch):
    src, clone = hub
    real = data._git
    # commits behind, origin's file not read: counted, and said unread
    _write(src, {f"model-output/team-a/{W0}-team-a.csv": "revised\n"})
    git(src, "commit", "-q", "-am", "a team's forecast")

    def slow_show(args, timeout=60):
        if args[:1] == ["show"]:
            raise subprocess.TimeoutExpired(args, timeout)
        return real(args, timeout=timeout)
    monkeypatch.setattr(data, "_git", slow_show)
    f = data.check_freshness()
    assert f.detail == ("1 commit behind origin; could not read the hub's "
                        "target file")
    # a fetch that fails: said, and the file on disk still checked
    (clone / LIVE).write_text(_rows(W0, W1))

    def no_fetch(args, timeout=60):
        if args[:1] == ["fetch"]:
            return subprocess.CompletedProcess(args, 128, "",
                                               "fatal: unable to access")
        return real(args, timeout=timeout)
    monkeypatch.setattr(data, "_git", no_fetch)
    f = data.check_freshness()
    assert f.detail.startswith("fetch failed") and f.tree_stale is True
    monkeypatch.setattr(data, "_git", real)
    # origin's main with no target file: git cannot say, never "fresh"
    (src / LIVE).unlink()
    git(src, "commit", "-q", "-am", "no target file")
    git(clone, "fetch", "-q", "origin")
    assert data._live_blob_stale() is None


def test_an_unreadable_target_file_is_said_not_taken_for_no_data(hub):
    src, clone = hub
    (clone / LIVE).write_text("when,location,value\n2098-09-06,US,1\n")
    assert data.live_newest_week() is None
    assert data.live_read_problem().startswith("ValueError: ")
    page = client.get("/data").text
    assert 'id="live-unreadable"' in page
    assert "The hub&#39;s target file could not be read: ValueError" in page
    (clone / LIVE).write_text("date,location,value\n")
    assert data.live_read_problem() == "it has no dated rows"
    (clone / LIVE).unlink()
    assert data.live_read_problem() == ""            # absent: no data yet
    assert 'id="live-unreadable"' not in client.get("/data").text
    # a real-time run on a week with no vintage says why
    (clone / LIVE).write_text("when,location,value\n")
    with pytest.raises(data.DataSourceError, match="could not be read"):
        data.observed_source(W1, "realtime")


@pytest.mark.parametrize("sparse", [True, False])
def test_a_new_file_an_interrupted_update_already_wrote_is_not_in_the_way(
        hub, sparse):
    """The hub's new file is on disk, untracked, with the hub's own bytes:
    a fast-forward stopped part way left it. Update data goes through, with
    and without an edit to discard; other bytes there still refuse. A
    full clone's git is the one that refuses such a file by itself."""
    src, clone = hub
    if not sparse:
        git(clone, "sparse-checkout", "disable")
    _week(src, W0, W1)
    new = f"{ARCH}/target-hospital-admissions_{W1}.csv"
    (clone / new).write_text(_rows(W0, W1))
    (clone / LIVE).write_text("edited\n")
    notice, kind = _press()
    assert kind != "error", notice
    assert (clone / new).read_text() == _rows(W0, W1)
    assert (clone / LIVE).read_text() == _rows(W0, W1)
    assert git(clone, "status", "--porcelain").strip() == ""
    assert git(clone, "rev-parse", "HEAD") == git(src, "rev-parse", "HEAD")
