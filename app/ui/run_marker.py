"""The console's run marker: app/state/run_marker.<pid>.json, beside
app.pid, one file per console (named for the pid app.pid records for it),
so two consoles of one checkout never replace or remove each other's.

While a run of this console is going (a forecast, an own-data run, a
dataset or season replay, a Sandbox fit or experiment) its file lists it,
and when the last one ends the file is removed. A second launch reads
every console's (flubnf/cli.py _console_busy; FluBNF.command before it
updates or installs anything) and leaves a busy console running instead of
taking it over; a marker whose console or server is gone is ignored.

Only a launched console writes it. The CLI tells the server it starts:
enable() for a server in its own process (the browser route, the thread
on Windows), FLUBNF_CONSOLE_PID (the pid app.pid records) and
FLUBNF_CONSOLE_PORT for flubnf.window_server, its child. A test client, a
gate or a script calling a worker has neither, and writes nothing. Stdlib
only, and nothing here raises into a run.

The file:
    {"version": 1, "server": <this process>, "owner": <the console's pid>,
     "owner_started": <when the owner started, or null>,
     "port": <the console's port or null>,
     "runs": [{"kind", "id", "label", "started", "paused"}, ...]}
one entry per live worker, oldest first (workers can overlap: a season
replay's scoring tail and a new forecast). "owner_started" lets a launch
tell the console from a later process given its pid.
"""
from __future__ import annotations

import contextlib
import functools
import json
import os
import threading
import time
from pathlib import Path

#: every console's file matches it; flubnf/cli.py RUN_MARKER_GLOB must
#: equal it
PATTERN = "run_marker.*.json"


def name(owner) -> str:
    """The file of console `owner` (its pid in app.pid)."""
    return f"run_marker.{int(owner)}.json"


#: the files' folder: beside app.pid in this checkout, whatever
#: FLUBNF_STATE_DIR says (the CLI knows only that folder, as for
#: pf.RUNNER_PIDS_FILE). Read at call time, so tests point it elsewhere.
STATE = Path(__file__).resolve().parents[2] / "app" / "state"

_lock = threading.Lock()
_run_entries: dict = {}           # key -> entry: this server's live runs
_seq = [0]
_mine = threading.local()         # the calling thread's open keys, last inner
_console_set = None               # (owner, port) from enable(), else the env
_owner_starts: dict = {}          # owner -> when it started (read once)
#: tries to replace or remove the file (Windows refuses both while another
#: process has it open, which a reading launch does for a moment)
_TRIES = 10
_PAUSE_S = 0.05
#: a write that still failed is tried again this often until it lands
_REFLUSH_S = 2.0
_reflush = [None]                 # the pending retry's timer
_replace = os.replace             # tests make these two refuse
_remove = os.unlink


def enable(owner: int, port=None) -> None:
    """This process serves the console `owner` (its pid in app.pid) on
    `port`: its runs are marked from now on. The CLI calls it before
    starting a server in its own process."""
    global _console_set
    _console_set = (int(owner), int(port) if port else None)


def path():
    """This server's file, or None when it writes none."""
    console = _console()
    return None if console is None else Path(STATE) / name(console[0])


def _console():
    """(owner pid, port or None) when this server belongs to a launched
    console, else None."""
    if _console_set is not None:
        return _console_set
    try:
        owner = int(os.environ.get("FLUBNF_CONSOLE_PID") or 0)
    except ValueError:
        return None
    if owner <= 0:
        return None
    try:
        port = int(os.environ.get("FLUBNF_CONSOLE_PORT") or 0) or None
    except ValueError:
        port = None
    return owner, port


def _owner_started(owner: int):
    """When `owner` started, as the CLI reads it (flubnf.cli
    _process_started), read once per owner; None when it cannot be read."""
    if owner not in _owner_starts:
        try:
            from flubnf.cli import _process_started
            _owner_starts[owner] = _process_started(owner)
        except Exception:
            _owner_starts[owner] = None
    return _owner_starts[owner]


def _retry(step) -> bool:
    for i in range(_TRIES):
        try:
            step()
            return True
        except FileNotFoundError:
            return True
        except OSError:
            if i + 1 < _TRIES:
                time.sleep(_PAUSE_S)
    return False


def _flush_locked() -> bool:
    """Write this server's live runs to the file, or remove it when there
    are none. Called with _lock held; never raises. False when the file
    could not be brought up to date: it is tried again later (_later), so
    an idle console never keeps a file that lists a run."""
    console = _console()
    if console is None:
        return True
    path = Path(STATE) / name(console[0])
    done = False
    try:
        if not _run_entries:
            done = _retry(lambda: _remove(path))
        else:
            data = {"version": 1, "server": os.getpid(),
                    "owner": console[0],
                    "owner_started": _owner_starts.get(console[0]),
                    "port": console[1],
                    "runs": sorted(_run_entries.values(),
                                   key=lambda e: e["started"])}
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            done = _retry(lambda: _replace(tmp, path))
            if not done:
                _retry(tmp.unlink)
    except Exception:
        done = False
    if not done:
        _later()
    return done


def _later() -> None:
    """Try the write again in _REFLUSH_S, once at a time. Called with _lock
    held."""
    if _reflush[0] is not None:
        return
    try:
        t = threading.Timer(_REFLUSH_S, _again)
        t.daemon = True
        _reflush[0] = t
        t.start()
    except Exception:
        _reflush[0] = None


def _again() -> None:
    try:
        with _lock:
            _reflush[0] = None
            _flush_locked()
    except Exception:
        pass


def begin(kind: str, ident: str = "", label: str = ""):
    """A run of `kind` starts on this thread: its entry is written. The key
    for end(), or None when this server writes no marker."""
    console = _console()
    if console is None:
        return None
    try:
        with _lock:
            _seq[0] += 1
            key = str(_seq[0])
            _run_entries[key] = {"kind": str(kind), "id": str(ident or ""),
                                 "label": str(label or "")[:200],
                                 "started": round(time.time(), 3),
                                 "paused": False}
            _flush_locked()
        keys = getattr(_mine, "keys", None)
        if keys is None:
            keys = _mine.keys = []
        keys.append(key)
        if console[0] not in _owner_starts:
            # this server's first run: its entry is written first, then the
            # owner's start is read (that may run ps) and written with it
            _owner_started(console[0])
            with _lock:
                if _run_entries:
                    _flush_locked()
        return key
    except Exception:
        return None


def note(**fields) -> None:
    """Fill in the calling thread's innermost run once it is known: its
    `id` (the ledger's run id) or its `label`; or say whether it is
    `paused`."""
    try:
        keys = getattr(_mine, "keys", None)
        if not keys:
            return
        with _lock:
            entry = _run_entries.get(keys[-1])
            if entry is None:
                return
            for k in ("id", "label"):
                if fields.get(k):
                    entry[k] = str(fields[k])[:200]
            if "paused" in fields:
                entry["paused"] = bool(fields["paused"])
            _flush_locked()
    except Exception:
        pass


def paused(held: bool) -> None:
    """The calling thread's run has stopped to wait for Resume (True) or
    goes on (False): app/core/retro.py ON_HOLD."""
    note(paused=held)


def end(key) -> None:
    """The run begin() returned `key` for has ended: its entry goes, and
    the file with the last one."""
    if key is None:
        return
    try:
        with _lock:
            _run_entries.pop(key, None)
            _flush_locked()
        keys = getattr(_mine, "keys", None)
        if keys and key in keys:
            keys.remove(key)
    except Exception:
        pass


@contextlib.contextmanager
def held(kind: str, ident: str = "", label: str = ""):
    """The marker lists a run of `kind` for the length of the block."""
    key = begin(kind, ident, label)
    try:
        yield key
    finally:
        end(key)


def marks(kind: str, ident=None, label=None):
    """Decorator for a run worker: the marker lists it from the call to its
    return, raised or not. `ident` and `label`, when given, are called with
    the worker's arguments for the entry's id and label (a failure leaves
    them empty)."""
    def wrap(fn):
        @functools.wraps(fn)
        def worker(*args, **kwargs):
            words = []
            for pick in (ident, label):
                try:
                    words.append(str(pick(*args, **kwargs) or "")
                                 if pick else "")
                except Exception:
                    words.append("")
            with held(kind, *words):
                return fn(*args, **kwargs)
        worker.run_marker_kind = kind
        return worker
    return wrap


def live() -> list:
    """This server's live runs, oldest first (copies)."""
    with _lock:
        return [dict(e) for e in sorted(_run_entries.values(),
                                        key=lambda e: e["started"])]
