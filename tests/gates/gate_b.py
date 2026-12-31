"""Gate B: rerun everything after the fit from a run's stored forecasting
sample, and compare the two files it writes with the run's own.

The run's ledger spec goes through this checkout's own
`app.ui.pipeline._run_all`; only the fit is replaced. `prepare` copies the
run's cells.json and prepare records into the new workroot, `execute`
returns the run's recorded cell statuses, and `collect` returns the run's
stored forecasting sample (pf_filter.json.gz, the filter's own sample kept
before the Oracle step). The Oracle step, the floor, the Groundhog, the
output stage and the writer are the checkout's code. The gate passes when
the rerun ends with the run's status and both submission files match the
run's by name and by sha256.

What it does not see:
  * the fit itself and what `prepare`, `execute` and `collect` do in
    app/core/engines/pf.py and lwf.py (anchoring in `_pool`,
    `lwf.cell_blocks`, the torn-trajectory rules, the shapes of cells.json
    and pf_status.json): they are replaced, so a change there needs a fit
    (Gate F);
  * the form: the spec is the run's own, replayed from its ledger row (the
    form's spec is Gate S's);
  * files other than the two CSVs: the run's other records (results.json,
    oracle.json, knobs.json, the outcome, the workroot's file list) are
    compared and reported, with paths and times taken out, but do not
    decide the verdict;
  * branches the run never took: the fixture run is a whole-set, real-time
    week with the Oracle step on, -modified names, no fit failure, no
    trimmed week, no set-aside state and no optional rows.

It never writes the state or hub it is given. It builds its own state
folder and hub folder under --work: a copy of the state (other runs'
workroots left out), and the hub's auxiliary-data and target-data folders
with the live target file replaced by the copy the run pinned
(workroot/observed). locations.csv and the vintage archive are the given
hub's as they are today; their sha256 is printed. On macOS the copies are
clones (cp -c). If a change makes the run reach the real engine, the
harness stops it before any runner starts.

Run it from the top of the checkout under test, with the console's Python
and the import path pinned to that checkout:

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /path/to/console/.venv/bin/python \\
        -m tests.gates.gate_b --state /path/to/app/state \\
        --hub /path/to/FluSight-forecast-hub \\
        --run 20261125T205457-e27e6e --work /tmp/gate-b-dev

Exit status: 0 pass, 1 a file differs or is missing or the rerun did not
end as the run did, 2 the gate could not be set up.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

#: the hub folders the run reads (flubnf.settings: LOCATIONS, the live
#: target file, the vintage archive)
HUB_DIRS = ("auxiliary-data", "target-data")
LIVE_TARGET = Path("target-data") / "target-hospital-admissions.csv"
LOCATIONS = Path("auxiliary-data") / "locations.csv"
#: state entries left out of the copy: other runs' workroots are copied one
#: by one (the fixture's only), and lock files belong to the live console
SKIP_STATE = {"workroots", "pf_runners.json.lock", ".DS_Store"}
#: what prepare() and execute() leave at the top of a workroot, copied from
#: the fixture by the stand-in prepare
FIT_RECORDS = ("cells.json", "pf_status.json", "pf_prepare_failures.json",
               "pf_anchor_notes.json", "pf_timing.json")
#: outcome keys that differ between any two runs of the same week (where
#: the files were archived, the report's size) and are not compared
OUTCOME_SKIP = {"archived", "archive_error", "oracle_wanted", "report",
                "report_inputs_bytes"}


class SetupError(Exception):
    """The gate could not be set up (exit 2)."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def clone(src: Path, dst: Path) -> None:
    """Copy a file or folder: an APFS clone where cp -c works, else a copy."""
    if sys.platform == "darwin":
        r = subprocess.run(["cp", "-cR" if src.is_dir() else "-c",
                            str(src), str(dst)], capture_output=True)
        if r.returncode == 0:
            return
    if src.is_dir():
        shutil.copytree(src, dst, symlinks=True)
    else:
        shutil.copy2(src, dst)


def _identity(path: Path):
    st = os.stat(path)
    return st.st_dev, st.st_ino


def check_work(work: Path, protected: dict) -> None:
    """Refuse a --work folder that exists, or that lies inside one of the
    protected folders. Folders are compared by identity (device, inode),
    not by spelling: on macOS another capitalisation or the
    /System/Volumes/Data path names the same folder."""
    if os.path.lexists(work):
        raise SetupError(f"--work {work} exists; give a new folder")
    ids = {}
    for name, p in protected.items():
        try:
            ids[_identity(p)] = name
        except OSError:
            continue
    parent = work.parent
    while True:
        if parent.exists():
            hit = ids.get(_identity(parent))
            if hit:
                raise SetupError(f"--work lies inside the {hit} ({parent}); "
                                 "give a folder outside it")
        if parent == parent.parent:
            break
        parent = parent.parent


def ro_connect(path: Path) -> sqlite3.Connection:
    """A read-only connection (a URI built from the encoded path, so a '#'
    or '?' in it cannot cut it short)."""
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro",
                           uri=True)


def submission_files(workroot: Path) -> dict:
    """{file name: path} for the CSVs under workroot/submission."""
    sub = workroot / "submission"
    return ({p.name: p for p in sorted(sub.glob("*/*.csv"))}
            if sub.is_dir() else {})


def build_work(state: Path, hub: Path, run_id: str, work: Path) -> tuple:
    """The gate's own state and hub folders under work; returns them."""
    src_root = state / "workroots" / run_id
    if not src_root.is_dir():
        raise SetupError(f"no workroot {src_root}")
    if not (src_root / "pf_filter.json.gz").is_file():
        raise SetupError(f"{run_id} kept no forecasting sample "
                         "(pf_filter.json.gz)")
    observed = src_root / "observed" / LIVE_TARGET.name
    if not observed.is_file():
        raise SetupError(f"{run_id} pinned no observed file")
    for d in HUB_DIRS:
        if not (hub / d).is_dir():
            raise SetupError(f"the hub {hub} has no {d} folder")
    work.mkdir(parents=True)
    wstate = work / "state"
    wstate.mkdir()
    for p in sorted(state.iterdir()):
        if p.name not in SKIP_STATE:
            clone(p, wstate / p.name)
    (wstate / "workroots").mkdir()
    clone(src_root, wstate / "workroots" / run_id)
    whub = work / "hub"
    whub.mkdir()
    for d in HUB_DIRS:
        clone(hub / d, whub / d)
    # the live file as this run read it (the copy it pinned)
    (whub / LIVE_TARGET).unlink()
    clone(observed, whub / LIVE_TARGET)
    return wstate, whub


def ledger_rows(ledger: Path) -> dict:
    con = ro_connect(ledger)
    try:
        con.row_factory = sqlite3.Row
        return {r["run_id"]: dict(r)
                for r in con.execute("select * from runs")}
    finally:
        con.close()


def _normalized(obj, swaps: dict):
    """A record with machine paths replaced by their role and times
    (keys ending in utc) taken out, so two runs of one week compare."""
    if isinstance(obj, dict):
        return {k: _normalized(v, swaps) for k, v in obj.items()
                if not str(k).endswith("utc")}
    if isinstance(obj, list):
        return [_normalized(v, swaps) for v in obj]
    if isinstance(obj, str):
        for old, new in swaps.items():
            obj = obj.replace(old, new)
        return obj
    return obj


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _gained(old, new) -> tuple:
    """(`new` without the fields its record gained since `old` was written,
    their names): since 2026-12-30 the settings table in a run's spec
    (knobs.complete_record), which results.json holds as text, and
    knobs.json's own "oracle"; since 2026-12-31 results.json's "on_preset"
    (preset.mark). A field both hold is compared."""
    names = []
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return new, names
    new = dict(new)
    if "oracle" in new and "oracle" not in old and "digest" in new:
        names.append("oracle")
        del new["oracle"]
    if "on_preset" in new and "on_preset" not in old:
        names.append("on_preset")
        del new["on_preset"]
    try:
        was, now = json.loads(old["spec"]), json.loads(new["spec"])
        if ("settings_table" in now["extra"]
                and "settings_table" not in was["extra"]):
            names.append("spec.settings_table")
            del now["extra"]["settings_table"]
            new["spec"] = json.dumps(now, sort_keys=True)
    except (KeyError, TypeError, ValueError):
        pass
    return new, names


def compare_records(old_root: Path, new_root: Path, old_out: dict,
                    new_out: dict, swaps: dict) -> list:
    """Lines comparing the run's other records with the rerun's."""
    lines = []
    old_files = {p.name for p in old_root.iterdir()}
    new_files = {p.name for p in new_root.iterdir()}
    lines.append("files    " + ("same names" if old_files == new_files else
                 f"DIFFER: only the run {sorted(old_files - new_files)}, "
                 f"only the rerun {sorted(new_files - old_files)}"))
    for name, drop in (("results.json", {"params"}), ("oracle.json", set()),
                       ("pf_status.json", set()), ("cells.json", set())):
        a, b = _read_json(old_root / name), _read_json(new_root / name)
        if a is None and b is None:
            continue
        if isinstance(a, dict) and isinstance(b, dict):
            a = {k: v for k, v in a.items() if k not in drop}
            b = {k: v for k, v in b.items() if k not in drop}
        b, gained = _gained(a, b)
        same = _normalized(a, swaps) == _normalized(b, swaps)
        note = f" (left out: {', '.join(sorted(drop))})" if drop else ""
        note += f" (added: {', '.join(gained)})" if gained else ""
        lines.append(f"record   {name}: {'same' if same else 'DIFFERS'}"
                     + note)
    a, b = _read_json(old_root / "knobs.json"), _read_json(new_root / "knobs.json")
    if a is not None or b is not None:
        ea = {e["key"]: e for e in (a or {}).get("effective", [])}
        eb = {e["key"]: e for e in (b or {}).get("effective", [])}
        changed = sorted(k for k in set(ea) & set(eb) if ea[k] != eb[k])
        rest_a = {k: v for k, v in (a or {}).items() if k != "effective"}
        rest_b = {k: v for k, v in (b or {}).items() if k != "effective"}
        rest_b, gained = _gained(rest_a, rest_b)
        if ea == eb and rest_a == rest_b and not gained:
            lines.append("record   knobs.json: same")
        else:
            lines.append(
                "record   knobs.json: "
                + ("same record and digest" if rest_a == rest_b
                   else "record or digest DIFFERS")
                + f"; effective table: added {sorted(set(eb) - set(ea))},"
                f" removed {sorted(set(ea) - set(eb))}, changed {changed}"
                + (f"; added: {', '.join(gained)}" if gained else ""))
    oa = {k: v for k, v in old_out.items() if k not in OUTCOME_SKIP}
    ob = {k: v for k, v in new_out.items() if k not in OUTCOME_SKIP}
    na, nb = _normalized(oa, swaps), _normalized(ob, swaps)
    diff = sorted(k for k in set(na) | set(nb) if na.get(k) != nb.get(k))
    lines.append("outcome  " + ("same" if not diff else f"DIFFERS in {diff}")
                 + f" (left out: {', '.join(sorted(OUTCOME_SKIP))})")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--state", required=True, type=Path,
                    help="a state folder holding the run (read only)")
    ap.add_argument("--hub", required=True, type=Path,
                    help="a FluSight hub clone (read only)")
    ap.add_argument("--run", required=True, help="the run id, e.g. "
                    "20261125T205457-e27e6e")
    ap.add_argument("--work", required=True, type=Path,
                    help="a new folder for the gate's state and hub copies")
    a = ap.parse_args(argv)
    try:
        return _gate(a)
    except SetupError as e:
        print(f"gate B: {e}", file=sys.stderr)
        return 2


def _gate(a) -> int:
    state, hub = a.state.resolve(), a.hub.resolve()
    here = Path.cwd().resolve()
    work = Path(os.path.abspath(a.work))
    check_work(work, {"state folder": state, "hub": hub,
                      "checkout under test": here})
    wstate, whub = build_work(state, hub, a.run, work)
    src_root = wstate / "workroots" / a.run
    before = ledger_rows(wstate / "ledger.sqlite")
    row = before.get(a.run)
    if row is None:
        raise SetupError(f"{a.run} is not in the state's ledger")
    outcome = json.loads(row["outcome_json"] or "{}")
    pinned_sha = (outcome.get("data_source") or {}).get("sha256")
    if pinned_sha and sha256(whub / LIVE_TARGET) != pinned_sha:
        raise SetupError("the observed copy's sha256 is not the one the run "
                         "recorded")

    # the environment the console reads at import: the gate's folders only
    os.environ["FLUBNF_STATE_DIR"] = str(wstate)
    os.environ["FLUBNF_HUB"] = str(whub)
    engine = json.loads(row["engine_versions"] or "{}")
    os.environ["FLUBNF_ENGINE"] = (
        (engine.get("pybnf_build") or {}).get("engine") or "public")

    import app
    import flubnf
    from app.core import horizons as hz
    from app.core import oracle as oracle_mod
    from app.core import runs
    from app.core.engines import pf as pf_engine
    from app.ui import pipeline
    for mod in (app, flubnf):
        if here not in Path(mod.__file__).resolve().parents:
            raise SetupError(f"{mod.__name__} imports from {mod.__file__}, "
                             f"not this checkout ({here}); set PYTHONPATH=.")
    if Path(runs.APP_STATE).resolve() != wstate.resolve():
        raise SetupError(f"the console's state is {runs.APP_STATE}, not the "
                         "gate's copy")

    spec = runs.RunSpec(**json.loads(row["spec_json"]))
    with gzip.open(src_root / oracle_mod.FILTER_RECORD_NAME, "rt",
                   encoding="utf-8") as fh:
        record = hz.record_to_canonical(json.load(fh))
    sample = record[oracle_mod.FILTER_KEY]
    if record.get("asof") != spec.forecast_date:
        raise SetupError(f"the stored sample is as of {record.get('asof')}, "
                         f"the spec {spec.forecast_date}")
    statuses = json.loads((src_root / "pf_status.json")
                          .read_text(encoding="utf-8"))
    old_root = str(Path(row["workroot"]))

    def prepare(_spec, workroot):
        """The fit's records as the run left them, every path in them
        moved from the run's workroot to the new one."""
        workroot = Path(workroot)
        for name in FIT_RECORDS:
            src = src_root / name
            if src.is_file():
                text = src.read_text(encoding="utf-8")
                if name == "cells.json":
                    cells = json.loads(text)
                    for c in cells:
                        for k, v in c.items():
                            if isinstance(v, str) and v.startswith(old_root):
                                c[k] = str(workroot) + v[len(old_root):]
                    text = json.dumps(cells, indent=1)
                (workroot / name).write_text(text, encoding="utf-8")
        return json.loads((workroot / "cells.json").read_text(encoding="utf-8"))

    def execute(workroot, *_a, **_k):
        return dict(statuses)

    def collect(workroot):
        # a fresh copy each call: the pipeline owns what it is handed
        return json.loads(json.dumps(sample))

    def engine_reached(*_a, **_k):
        raise RuntimeError("gate B: the run reached the real engine; the "
                           "harness replaces the fit and starts no runner")

    pipeline._pf_engine_state = lambda: "ready"
    pf_engine.prepare = prepare
    pf_engine.execute = execute
    pf_engine.collect = collect
    # a tripwire: should a change route the fit around the stand-ins, no
    # runner starts and none is recorded outside the gate's folder
    pf_engine.RUNNER_PIDS_FILE = wstate / "pf_runners.json"
    pf_engine.runner_popen_kwargs = engine_reached
    pf_engine.record_runner_pids = engine_reached

    try:
        pipeline._run_all(spec)
    except Exception as e:                  # _run_all contains its own
        raise SetupError(f"the rerun raised {type(e).__name__}: {e}")

    after = ledger_rows(wstate / "ledger.sqlite")
    new_ids = sorted(set(after) - set(before))
    if len(new_ids) != 1:
        log = "\n  ".join(str(x) for x in pipeline._status.get("log", [])[-5:])
        raise SetupError(f"the rerun opened {len(new_ids)} ledger rows, not "
                         f"one; the console's log:\n  {log}")
    new = after[new_ids[0]]
    new_root = Path(new["workroot"])
    if wstate.resolve() not in new_root.resolve().parents:
        raise SetupError(f"the rerun's workroot {new_root} is outside the "
                         "gate's state")
    new_outcome = json.loads(new["outcome_json"] or "{}")
    swaps = {old_root: "<workroot>", str(new_root): "<workroot>",
             str(hub): "<hub>", str(whub): "<hub>"}

    print(f"tree     {here}")
    print(f"fixture  {a.run} (status {row['status']}, flubnf "
          f"{row['flubnf_sha']}, engine {os.environ['FLUBNF_ENGINE']})")
    print(f"rerun    {new['run_id']} (status {new['status']})")
    print(f"inputs   live target {sha256(whub / LIVE_TARGET)} (the run's "
          f"pinned copy); locations.csv {sha256(whub / LOCATIONS)} "
          "(the given hub's)")
    ok = new["status"] == row["status"] and "error" not in new_outcome
    if not ok:
        print(f"STATUS   the rerun ended {new['status']!r}"
              + (f" ({new_outcome['error']})" if "error" in new_outcome
                 else "") + f", the run {row['status']!r}")
    want = submission_files(src_root)
    got = submission_files(new_root)
    ok = ok and bool(want) and set(want) == set(got)
    for name in sorted(set(want) | set(got)):
        w = sha256(want[name]) if name in want else None
        g = sha256(got[name]) if name in got else None
        same = w is not None and w == g
        ok = ok and same
        print(f"{'same' if same else 'DIFF'}     {name}\n"
              f"         run   {w}\n         rerun {g}")
    for line in compare_records(src_root, new_root, outcome, new_outcome,
                                swaps):
        print(line)
    print("GATE B PASS" if ok else "GATE B FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
