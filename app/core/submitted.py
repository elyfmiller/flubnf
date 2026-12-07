"""PRODUCTION: the submitted record, what the FluSight hub holds of NAU's
files and which stored run each came from (app/ui/routes/data._pull, the
archive rule in archive_record, the Output page).

Update data reads, after its fetch, every file the hub's main branch holds
under the two hub model ids, model-output/<model id>/<round>-<model
id>.csv, from git itself (`git ls-tree` and `git cat-file` on origin/main).
The sparse clone leaves those folders out and is never widened: the files
a partial clone lacks are fetched by their ids in one request, which
writes no file of the clone's working tree. Each hub file is compared,
block by block, with every stored run's file for its round, under the hub
name or the -modified one (a run's own folder, or an archive folder whose
run's folder is gone):

  a block is one location, target and horizon. A run matches a hub file
  when every hub row equals the run's row with the same reference date,
  target, horizon, location, target end date, output type and level (all
  columns, as text), and the run's file holds no other row in the blocks
  the hub file holds. Blocks the hub file lacks are not compared (a
  location or horizon left out by hand); a hub row the run lacks is a
  mismatch.

app/state/submitted.json holds, per round: per hub file its path, git
blob, row count, locations, the horizons it holds per target and location
("horizons"), and the runs that match it; "runs", the runs that match
every file the hub holds for the round; "flag" ("none": no run matches a
file; "split": no one run matches every file; "tie": more than one does)
with its "note". rank() reads it for the archive and Output: ahead of
names, completeness and recency, a run that matches every file the hub
holds for its round ranks 2, one that matches a file 1, any other 0; None
when the hub holds no file for the round. Among runs of one rank the
archive's rule decides (archive_record), so a tie goes by decision D12.
"""
from __future__ import annotations

import functools
import io
import json
import os
import re
import subprocess
import time
from pathlib import Path

RECORD = "submitted.json"
VERSION = 1
#: the branch the hub's merged files are read from (Update data's fetch
#: moves it; data.GOOD_REFSPEC)
REF = "origin/main"
#: a row's identity; every other column (the value) must be equal too
KEY = ["reference_date", "target", "horizon", "location", "target_end_date",
       "output_type", "output_type_id"]
#: a block: what a hub file sends or leaves out as a whole
BLOCK = ["location", "target", "horizon"]
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def record_path() -> Path:
    from app.core.runs import APP_STATE
    return Path(APP_STATE) / RECORD


def model_ids() -> list:
    """The hub model ids whose files the record reads (knobs.MEMBERS)."""
    from app.core.knobs import MEMBERS
    from app.core.submit import hub_model_id
    return [hub_model_id(m) for m in MEMBERS]


def round_of(asof) -> str:
    """The FluSight round (reference date) of an as-of date, "" when
    unreadable (submit.hub_reference_date, the frozen join)."""
    from app.core.submit import hub_reference_date
    try:
        return str(hub_reference_date(str(asof)[:10]).date())
    except (ValueError, TypeError):
        return ""


def read(path=None) -> dict:
    """The record ({} when absent, unreadable or of another version). The
    dict is shared between callers: read it, never change it."""
    p = Path(path) if path is not None else record_path()
    try:
        st = p.stat()
    except OSError:
        return {}
    return _read(str(p), st.st_size, st.st_mtime_ns)


@functools.lru_cache(maxsize=8)
def _read(p: str, _size: int, _mtime_ns: int) -> dict:
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) and d.get("version") == VERSION else {}


def week(asof) -> dict | None:
    """The record's round for an as-of date; None when the hub holds no
    file for it (or no record was made)."""
    e = (read().get("rounds") or {}).get(round_of(asof))
    return e if isinstance(e, dict) and e.get("files") else None


def _base(model_dir: str) -> str:
    """A submission folder's hub model id, its -modified suffix dropped."""
    from app.core.knobs import MODIFIED_SUFFIX
    return (model_dir[:-len(MODIFIED_SUFFIX)]
            if model_dir.endswith(MODIFIED_SUFFIX) else model_dir)


def rank(asof, run_id, model_dir: str | None = None) -> int | None:
    """How the record ranks a run for its as-of date: 2 when it matches
    every file the hub holds for the round, 1 when it matches one (with
    `model_dir`, a submission folder: that model's file), 0 otherwise;
    None when the hub holds no file for the round. A run with no id ranks
    0."""
    e = week(asof)
    if e is None:
        return None
    rid = str(run_id or "")
    if not rid:
        return 0
    if rid in (e.get("runs") or []):
        return 2
    files = e.get("files") or {}
    if model_dir is None:
        return int(any(rid in (f.get("runs") or []) for f in files.values()))
    return int(rid in ((files.get(_base(model_dir)) or {}).get("runs") or []))


def named(asof) -> list:
    """The runs the record names for an as-of date, best first: those that
    match every file the hub holds, else those that match one; [] for
    none."""
    e = week(asof) or {}
    if e.get("runs"):
        return list(e["runs"])
    out = []
    for f in (e.get("files") or {}).values():
        out += [r for r in (f.get("runs") or []) if r not in out]
    return out


# === reading the hub ===
def _git_env() -> dict:
    """git never fetches a missing object by itself here (git 2.44+; an
    older git fetches it, each on its own)."""
    env = dict(os.environ)
    env["GIT_NO_LAZY_FETCH"] = "1"
    env.setdefault("GIT_TERMINAL_PROMPT", "0")
    return env


def _git_in(args, data: bytes, timeout: float) -> bytes:
    """One local git command in the hub clone with `data` on its input;
    its output as bytes. Raises on a nonzero exit."""
    from app.core import data as _data
    r = subprocess.run(["git", "-C", str(_data.HUB)] + list(args),
                       input=data, capture_output=True, timeout=timeout,
                       env=_git_env())
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise OSError(err[-1] if err else f"git {args[0]} failed")
    return r.stdout


def hub_files(timeout: float = 60) -> tuple:
    """(commit, {(round, model id): (path, blob)}): the files the hub's main
    branch holds under the hub model ids, read from the clone's own record
    of origin/main (no network)."""
    from app.core import data as _data
    ids = model_ids()
    head = _data._git(["rev-parse", "--verify", "-q", REF + "^{commit}"],
                      timeout=timeout)
    if head.returncode != 0:
        raise OSError(f"the hub clone has no {REF}")
    r = _data._git(["ls-tree", "-z", REF, "--"]
                   + [f"model-output/{m}/" for m in ids], timeout=timeout)
    if r.returncode != 0:
        raise OSError(_data._git_last_line(r) or "git ls-tree failed")
    out = {}
    for entry in (r.stdout or "").split("\0"):
        meta, _tab, path = entry.partition("\t")
        parts = meta.split()
        if len(parts) != 3 or parts[1] != "blob":
            continue
        folder, _slash, name = path.rpartition("/")
        mid = folder.rpartition("/")[2]
        if mid in ids and name == f"{name[:10]}-{mid}.csv" \
                and _DATE.match(name[:10]):
            out[(name[:10], mid)] = (path, parts[2])
    return head.stdout.strip(), out


def _missing(blobs, timeout: float) -> list:
    """The blobs the clone does not hold (a partial clone's)."""
    text = _git_in(["cat-file", "--batch-check"],
                   "".join(b + "\n" for b in blobs).encode(), timeout)
    return [ln.split()[0] for ln in text.decode().splitlines()
            if ln.endswith(" missing")]


def _fetch(blobs, timeout: float) -> None:
    """Fetch the named blobs in one request: objects only, no ref, no
    FETCH_HEAD, no file of the working tree."""
    from app.core import data as _data
    r = _data._git(["-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q",
                    "origin", "--no-tags", "--no-write-fetch-head",
                    "--recurse-submodules=no", "--filter=blob:none"]
                   + list(blobs), timeout=timeout)
    if r.returncode != 0:
        raise OSError(_data._git_last_line(r) or "git fetch failed")


def _contents(blobs, timeout: float) -> dict:
    """blob -> its bytes, read in one `git cat-file --batch`."""
    raw = _git_in(["cat-file", "--batch"],
                  "".join(b + "\n" for b in blobs).encode(), timeout)
    out, i = {}, 0
    while i < len(raw):
        j = raw.index(b"\n", i)
        head = raw[i:j].decode().split()
        if len(head) < 3 or head[1] != "blob":
            i = j + 1           # "<oid> missing": nothing follows
            continue
        n = int(head[2])
        out[head[0]] = raw[j + 1:j + 1 + n]
        i = j + 1 + n + 1
    return out


def _frame(data):
    """A hub-format CSV as text cells (no value read as missing)."""
    import pandas as pd
    return pd.read_csv(data if not isinstance(data, bytes)
                       else io.BytesIO(data), dtype=str,
                       keep_default_na=False)


def matches(hub, run) -> bool:
    """Whether a run's file (a frame) matches a hub file (a frame): the
    block rule in the module docstring."""
    cols = list(hub.columns)
    if set(cols) != set(run.columns) or not set(BLOCK) <= set(cols) \
            or not set(KEY) <= set(cols):
        return False
    blocks = hub[BLOCK].drop_duplicates()
    mine = run.merge(blocks, on=BLOCK, how="inner")[cols]
    if len(mine) != len(hub):
        return False
    a = hub.sort_values(KEY, kind="stable").reset_index(drop=True)
    b = mine.sort_values(KEY, kind="stable").reset_index(drop=True)
    return a.equals(b)


def sent(hub) -> dict:
    """What a hub file holds: its locations, and per target and location
    the horizons (as numbers where they read as numbers)."""
    def _h(x):
        try:
            return int(x)
        except ValueError:
            return x
    hz = {}
    for (t, loc), g in hub.groupby(["target", "location"], sort=True):
        hz.setdefault(str(t), {})[str(loc)] = sorted(
            {_h(x) for x in g["horizon"]}, key=lambda v: (str(type(v)), v))
    return {"rows": int(len(hub)),
            "locations": sorted({str(x) for x in hub["location"]}),
            "horizons": hz}


def _run_files(app_state: Path, rounds_ids) -> dict:
    """(round, model id) -> [(run id, path)]: every stored run's file for a
    hub file, under the hub name or the -modified one; a run's own folder
    first, an archive folder's copy only when its run's folder lacks it
    (its run id from archive.json; a folder without one is left out)."""
    from app.core import archive_record as _ar
    from app.core.knobs import MODIFIED_SUFFIX
    want = set(rounds_ids)
    out: dict = {}
    seen = set()

    def _add(rid, folder: Path):
        for rnd, mid in want:
            for name in (mid, mid + MODIFIED_SUFFIX):
                p = folder / "submission" / name / f"{rnd}-{name}.csv"
                if (rid, rnd, mid) not in seen and p.is_file():
                    seen.add((rid, rnd, mid))
                    out.setdefault((rnd, mid), []).append((rid, p))
    wr = Path(app_state) / "workroots"
    for folder in sorted(wr.iterdir()) if wr.is_dir() else []:
        if folder.is_dir():
            _add(folder.name, folder)
    ar = Path(app_state) / "archive"
    for folder in sorted(ar.iterdir()) if ar.is_dir() else []:
        if folder.is_dir() and _DATE.match(folder.name):
            rid = str((_ar.read_record(folder) or {}).get("run_id") or "")
            if rid:
                _add(rid, folder)
    return out


def _flag(files: dict, both: list) -> tuple:
    """(flag, note) for a round: "none", "split" or "tie" (module
    docstring), ("", "") when one run matches every file."""
    if len(both) == 1:
        return "", ""
    if len(both) > 1:
        return "tie", (f"{len(both)} stored runs match every file the hub "
                       f"holds for this round ({', '.join(both)}); the "
                       "archive's rule picks among them")
    if not any(f["runs"] for f in files.values()):
        return "none", ("no stored run's file matches the hub's files for "
                        "this round")
    parts = [f"{mid} matches {', '.join(f['runs']) or 'no stored run'}"
             for mid, f in sorted(files.items())]
    return "split", ("no one stored run matches every file the hub holds "
                     "for this round: " + "; ".join(parts))


def refresh(timeout: float = 120) -> dict:
    """Read the hub's NAU files and write the record (module docstring).
    {"ok", "rounds" (how many the hub holds), "flagged" ([(round, flag)]),
    "listed" (whether the hub's list of files was read, so the failure was
    in reading or matching them), "error" (why it could not, "" when it
    could)}. Never raises: a record that cannot be made leaves the last
    one as it was."""
    state = {"listed": False}
    try:
        return _refresh(timeout, state)
    except Exception as e:      # git, the clone or a file: never Update data's
        return {"ok": False, "rounds": 0, "flagged": [],
                "listed": state["listed"],
                "error": (str(e) or type(e).__name__)[:300]}


def _refresh(timeout: float, state: dict) -> dict:
    import pandas as pd
    from app.core.runs import APP_STATE
    commit, listed = hub_files(timeout)
    state["listed"] = True
    blobs = sorted({b for _p, b in listed.values()})
    if blobs:
        gone = _missing(blobs, timeout)
        if gone:
            _fetch(gone, timeout)
    raw = _contents(blobs, timeout) if blobs else {}
    lost = [b for b in blobs if b not in raw]
    if lost:
        raise OSError(f"the hub clone could not give {len(lost)} of NAU's "
                      "files")
    prev = read()
    old_cache = prev.get("cache") if isinstance(prev.get("cache"), dict) \
        else {}
    cache: dict = {}
    runs = _run_files(Path(APP_STATE), listed)
    rounds: dict = {}
    for (rnd, mid), (path, blob) in sorted(listed.items()):
        hub = _frame(raw[blob])
        hit = []
        was = old_cache.get(blob) or {}
        now = cache.setdefault(blob, {})
        for rid, p in runs.get((rnd, mid), []):
            try:
                st = p.stat()
            except OSError:
                continue            # removed since it was listed
            k = (f"{rid}|{p.relative_to(APP_STATE).as_posix()}|"
                 f"{st.st_size}|{st.st_mtime_ns}")
            ok = was.get(k)
            if ok is None:
                try:
                    ok = matches(hub, _frame(p))
                except Exception:
                    ok = False      # an unreadable file matches nothing
            now[k] = bool(ok)
            if ok and rid not in hit:
                hit.append(rid)
        e = rounds.setdefault(rnd, {"asof": "", "files": {}})
        e["files"][mid] = {"path": path, "blob": blob, **sent(hub),
                           "runs": sorted(hit)}
    for rnd, e in rounds.items():
        # the as-of the round's runs were made from (the frozen join)
        e["asof"] = str((pd.Timestamp(rnd) - pd.Timedelta(days=7)).date())
        sets = [set(f["runs"]) for f in e["files"].values()]
        both = sorted(set.intersection(*sets)) if sets else []
        e["runs"] = both
        e["flag"], e["note"] = _flag(e["files"], both)
    rec = {"version": VERSION, "hub_commit": commit, "ref": REF,
           "made_utc": time.time(), "rounds": rounds, "cache": cache}
    p = record_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rec, indent=1, sort_keys=True),
                   encoding="utf-8")
    os.replace(tmp, p)
    return {"ok": True, "rounds": len(rounds),
            "flagged": [(r, e["flag"]) for r, e in sorted(rounds.items())
                        if e["flag"]], "listed": True, "error": ""}
