"""FluBNF command-line interface (`flubnf`): the root app and the console
launch. The other command groups live in sibling modules and are mounted at
the bottom of this file, so `flubnf.cli:app` (pyproject's entry point)
carries every command.

Sections, in file order:
  1. help panels, root app and options, _trace
  2. takeover: entry markers, ancestor walk, pid cmdline/liveness probes
     (POSIX and Windows), PF runner sweep, pidfile, console probe
     (_console_open)
  3. ports: candidates, reuse flags, pick/bind
  4. macOS window: activation retries, app naming, zoom API, watchdog,
     WebView2 probe, the Linux window toolkit probe
  5. the `app` and `window` commands and _exit_now; `runner` (the
     student experiment queue, app/core/runner.py)
  6. the mounted groups: cli_doctor (doctor, knobs), cli_retro (retro,
     groundhog), cli_verify (oracle, site), cli_bank, cli_datasets,
     cli_sandbox (model, experiment, storage)

Heavy imports (pandas, scipy, uvicorn) stay inside the commands so that
`flubnf app` opens its window without loading them
(test_cli_import_stays_light). Tests patch the helpers here by name on this
module, so every caller looks them up through the module globals at call
time; keep them in this file.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from typer.core import TyperGroup

#: `flubnf --help` panels and their top-level commands, in display order;
#: every top-level command must be listed (the group refuses to build
#: otherwise, so a new command cannot silently land in the wrong panel).
HELP_PANELS = {
    "Console": ("app", "window", "doctor", "engine-update", "knobs",
                "dataset", "model", "storage"),
    "Replay & verification": ("retro", "groundhog", "oracle", "site",
                              "experiment", "runner"),
    "Donor banks": ("bank",),
}


OTHER_PANEL = "Other"


class _PanelledGroup(TyperGroup):
    """The root group: files each command under its HELP_PANELS panel and
    lists them panel by panel (help order only; dispatch is by name)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, cmd in self.commands.items():
            panel = next(
                (p for p, names in HELP_PANELS.items() if name in names), None)
            # never refuse to build: `flubnf app` is what the launchers run.
            # tests/test_cli_panels.py fails when a command is unlisted.
            cmd.rich_help_panel = panel or OTHER_PANEL

    def list_commands(self, ctx):
        panels = list(HELP_PANELS) + [OTHER_PANEL]

        def rank(name):
            panel = self.commands[name].rich_help_panel
            names = HELP_PANELS.get(panel, ())
            return panels.index(panel), (names.index(name) if name in names
                                         else len(names))
        return sorted(super().list_commands(ctx), key=rank)


app = typer.Typer(
    cls=_PanelledGroup,
    add_completion=False,
    help="FluBNF: open the forecasting console, replay and verify seasons, "
         "and manage the committed donor banks.",
    no_args_is_help=True,
)
console = Console()


@app.callback()
def _root(verbose: bool = typer.Option(False, "--verbose", "-v")):
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )


def _trace(msg: str) -> None:
    """Startup trace: a timestamped line to stderr and to the file named by
    FLUBNF_STARTUP_TRACE. A no-op when that is unset, except under a Dock
    launch (FLUBNF_HOST_FALLBACK, set by flubnf-launch), whose stderr is
    app/state/logs/launch.log: there the trace is the only record of what
    macOS answered. The launch has four actors (this process, uvicorn, the
    warm thread, WKWebView) and their ordering is the diagnosis."""
    import os
    import sys as _sys
    import time as _time
    path = os.environ.get("FLUBNF_STARTUP_TRACE")
    if not path and not os.environ.get("FLUBNF_HOST_FALLBACK"):
        return
    t = _time.time()
    line = (f"{t:.3f} {_time.strftime('%H:%M:%S', _time.localtime(t))}"
            f".{int(t * 1000) % 1000:03d} [pid {os.getpid()} cli] {msg}")
    if path:
        try:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except Exception:
            pass
    print(line, file=_sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# Console launch
# ---------------------------------------------------------------------------
# Survival guards, so a relaunch never binds its window to a dying
# predecessor's server: pidfile takeover of the predecessor, a nearby free
# port when the preferred one stays bound, and a load watchdog that reloads a
# page that never arrived instead of showing it dead.

APP_PID_FILE = (Path(__file__).resolve().parents[1]
                / "app" / "state" / "app.pid")
# Entry shapes a takeover target's command line must contain (word match, see
# _cmdline_has_marker). Command-shaped on purpose: a bare "flubnf" matches any
# venv process, e.g. a recycled pid now running a PyBNF fit. The .exe forms are
# the Windows spellings (FluBNF.bat, pip's console-script launcher).
APP_ENTRY_MARKERS = ("flubnf app", "flubnf window",
                     "flubnf.exe app", "flubnf.exe window")


#: the root command's options (see _root): the only words that may come
#: between the program and its subcommand in a console command line
_ROOT_SWITCHES = frozenset({"-v", "--verbose"})


def _cmdline_has_marker(cmd: str, markers) -> bool:
    """Whether a process command line is one of our entry points.

    Word match, not substring: quotes stripped, split on whitespace; a
    marker's first word is compared by file name (after the last / or \\),
    the rest exactly. pip's Windows launcher puts a quote between exe and
    subcommand ('"...\\flubnf.exe" app'), which a substring test never
    matched; words also reject 'grep flubnf app.log' and 'notflubnf app'."""
    if not cmd:
        return False
    import os
    fold = os.name == "nt"           # NTFS file names ignore case
    words = cmd.replace('"', " ").split()
    for mk in markers:
        want = str(mk).split()
        if not want:
            continue
        first = want[0].casefold() if fold else want[0]
        for i, word in enumerate(words):
            head = word.replace("\\", "/").rsplit("/", 1)[-1]
            if (head.casefold() if fold else head) != first:
                continue
            j = i + 1
            if len(want) > 1:
                # only the root's value-less switches may sit between program
                # and subcommand; skipping any '-' word would let
                # `grep flubnf -r app` pass for the console
                while j < len(words) and words[j] in _ROOT_SWITCHES:
                    j += 1
            if words[j:j + len(want) - 1] == want[1:]:
                return True
    return False


def _posix_parent_pid(pid: int):
    """The parent of `pid` on Linux (/proc) or macOS (ps), or None."""
    import subprocess
    try:
        stat = Path(f"/proc/{int(pid)}/stat")
        if stat.exists():
            # comm is parenthesised and may hold spaces; then state, ppid
            return int(stat.read_text().rsplit(")", 1)[1].split()[1])
    except Exception:
        pass
    try:
        out = subprocess.run(["ps", "-o", "ppid=", "-p", str(int(pid))],
                             capture_output=True, text=True, timeout=5)
        return int(out.stdout.strip()) if out.returncode == 0 else None
    except Exception:
        return None


def _parent_pid(pid: int):
    """The parent of a live `pid`: Windows from one Toolhelp snapshot, else
    _posix_parent_pid. None when it cannot be read. Never raises."""
    import os
    try:
        if os.name == "nt":
            return _windows_parent_map().get(int(pid))
        return _posix_parent_pid(pid)
    except Exception:
        return None


def _windows_parent_map(kernel32=None) -> dict:
    """pid -> parent pid for every process, from one Toolhelp snapshot
    (CreateToolhelp32Snapshot / Process32FirstW / Process32NextW). {} when
    the snapshot cannot be taken. Never raises. `kernel32` is injectable
    for tests on other platforms."""
    try:
        import ctypes
        from ctypes import wintypes

        class _Entry(ctypes.Structure):          # PROCESSENTRY32W
            _fields_ = [("dwSize", wintypes.DWORD),
                        ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t),
                        ("th32ModuleID", wintypes.DWORD),
                        ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]

        if kernel32 is None:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD,
                                                          wintypes.DWORD)
            for fn in (kernel32.Process32FirstW, kernel32.Process32NextW):
                fn.restype = wintypes.BOOL
                fn.argtypes = (wintypes.HANDLE, ctypes.POINTER(_Entry))
            kernel32.CloseHandle.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        TH32CS_SNAPPROCESS = 0x2
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return {}
        try:
            entry = _Entry()
            entry.dwSize = ctypes.sizeof(_Entry)
            out = {}
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok and len(out) < 1_000_000:
                out[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
            return out
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return {}


#: GetExitCodeProcess's answer while a process is still running
_STILL_ACTIVE = 259


def _windows_create_time(pid: int, kernel32=None):
    """When the live process `pid` was created (FILETIME ticks), or None
    when it has exited or cannot be opened. Never raises. `kernel32` is
    injectable for tests on other platforms.

    Toolhelp and os.getppid() keep a parent's pid after the parent exits,
    and Windows gives that pid to new processes: a recorded parent is the
    parent only while it is alive and was created no later than its child
    (_ancestor_pids)."""
    try:
        import ctypes
        from ctypes import wintypes
        if kernel32 is None:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL,
                                             wintypes.DWORD)
            kernel32.GetExitCodeProcess.restype = wintypes.BOOL
            kernel32.GetExitCodeProcess.argtypes = (
                wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
            kernel32.GetProcessTimes.restype = wintypes.BOOL
            kernel32.GetProcessTimes.argtypes = (
                (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4)
            kernel32.CloseHandle.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False,
                                 int(pid))
        if not h:
            return None
        try:
            code = wintypes.DWORD(0)
            if (not kernel32.GetExitCodeProcess(h, ctypes.byref(code))
                    or code.value != _STILL_ACTIVE):
                return None
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel32.GetProcessTimes(
                    h, *(ctypes.byref(t) for t in times)):
                return None
            created = times[0]
            return ((int(created.dwHighDateTime) << 32)
                    | int(created.dwLowDateTime))
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        return None


def _ancestor_pids(start=None, parent_of=None, limit: int = 32,
                   born=None) -> set:
    """Ancestor pids of `start` (default: this process), nearest first,
    until the chain ends, loops, or `limit` is reached.

    The takeover never signals these: on Windows the launcher and redirector
    in the chain carry the server's entry shape, and a stale app.pid reused
    for one of them would take the new console down (kill-on-close job).
    Never raises; an unreadable parent ends the walk.

    `born(pid)` is a live process's creation time, or None. On Windows,
    with both `parent_of` and `born` omitted, it is _windows_create_time; a
    caller that passes `parent_of` gets no time check unless it passes
    `born` too. Windows keeps a dead parent's pid in the snapshot and in
    os.getppid() and reuses it, so with `born` a parent that has exited,
    cannot be opened, or was created after its child ends the walk: the
    process now holding that pid is no ancestor, and sparing it would
    refuse a real takeover. When `start`'s own time cannot be read the
    parents are taken as recorded, as without `born`. os.getppid() is
    included for this process when it passes the same test. (Creation
    times are wall-clock: a clock set back within the milliseconds between
    a launch and its child would hide that parent.)"""
    import os
    me = os.getpid()
    start = me if start is None else int(start)
    if parent_of is None:
        if os.name == "nt":
            parent_of = _windows_parent_map().get
            if born is None:
                born = _windows_create_time
        else:
            parent_of = _posix_parent_pid

    def _born(pid):
        try:
            return born(int(pid))
        except Exception:
            return None
    child_born = _born(start) if born is not None else None
    if child_born is None:
        born = None                     # no time to compare: as recorded
    start_born = child_born
    out = set()
    cur = start
    for _ in range(max(0, int(limit))):
        try:
            ppid = parent_of(cur)
        except Exception:
            ppid = None
        if not ppid or int(ppid) <= 0 or int(ppid) == start or ppid in out:
            break
        if born is not None:
            parent_born = _born(ppid)
            if parent_born is None or parent_born > child_born:
                break
            child_born = parent_born
        out.add(int(ppid))
        cur = int(ppid)
    if start == me:
        try:
            pp = os.getppid()
            if pp > 0 and pp not in out:
                if born is None:
                    out.add(pp)
                else:
                    pp_born = _born(pp)
                    if pp_born is not None and pp_born <= start_born:
                        out.add(pp)
        except Exception:
            pass
    return out

# Orphaned PF runner groups to sweep on takeover: runners are Popen children
# in their own process groups, so killing the server leaves them fitting.
# MUST match app/core/engines/pf.py RUNNER_PIDS_FILE.
PF_RUNNER_PIDS_FILE = APP_PID_FILE.parent / "pf_runners.json"
# The consoles' run markers, beside the pidfile: one per console,
# run_marker.<its pid>.json, listing the runs it is running, which a
# launch must not take over. MUST match app/ui/run_marker.py PATTERN.
RUN_MARKER_GLOB = "run_marker.*.json"

def _server_fail_page(platform: str | None = None) -> str:
    """The page the load watchdog shows when every reload fails, with where
    this machine's error output is: on Windows the FluBNF.bat window already
    holds it, and the console's own command is .venv\\Scripts\\flubnf.
    Loaded via load_html: pywebview 6.2.1 misroutes data: URLs as file
    paths. `platform` is sys.platform by default; tests pass one."""
    import sys
    if (platform or sys.platform) == "win32":
        where = ("look at the FluBNF.bat window for the error, or run "
                 "<code>.venv\\Scripts\\flubnf app</code> in a Command "
                 "Prompt in the FluBNF folder to see it.")
    else:
        where = ("start it from Terminal (<code>.venv/bin/flubnf app</code>) "
                 "to see the error output.")
    return f"""<!doctype html><html><head><title>FluBNF</title></head>
<body style="font-family:-apple-system,Helvetica,sans-serif;background:#101223;
color:#E9EAF4;padding:2.5rem;max-width:34rem">
<h2>The console server did not start</h2>
<p>The FluBNF window opened, but the local server behind it never answered.
Close this window and relaunch FluBNF. If it happens again, {where}</p>
</body></html>"""


_SERVER_FAIL_PAGE = _server_fail_page()


def _pip_hint(package: str, platform: str | None = None) -> str:
    """The console venv's pip command for `package`, as this machine
    spells it."""
    import sys
    if (platform or sys.platform) == "win32":
        return f".venv\\Scripts\\pip install {package}"
    return f".venv/bin/pip install {package}"


def _pid_cmdline_windows_native(pid: int, ntdll=None,
                                kernel32=None) -> str:
    """Windows: command line via NtQueryInformationProcess (class 60), in
    process, needing only PROCESS_QUERY_LIMITED_INFORMATION. Preferred over
    WMI, whose cold PowerShell can exceed the 10 s timeout (no wmic on Server
    2025). Decoded as UTF-16-LE by byte length (not wstring_at, whose wchar_t
    is 4 bytes off Windows) so stubbed tests read what Windows would. Answers
    only for a STILL_ACTIVE process. Never raises; '' means "could not
    inspect". `ntdll`/`kernel32` injectable for tests."""
    try:
        import ctypes
        from ctypes import wintypes
        if kernel32 is None:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL,
                                             wintypes.DWORD)
            kernel32.CloseHandle.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
            kernel32.GetExitCodeProcess.restype = wintypes.BOOL
            kernel32.GetExitCodeProcess.argtypes = (
                wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        if ntdll is None:
            ntdll = ctypes.WinDLL("ntdll")
            ntdll.NtQueryInformationProcess.restype = ctypes.c_long
            ntdll.NtQueryInformationProcess.argtypes = (
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                wintypes.ULONG, ctypes.POINTER(wintypes.ULONG))

        class _UnicodeString(ctypes.Structure):
            _fields_ = [("Length", ctypes.c_ushort),
                        ("MaximumLength", ctypes.c_ushort),
                        ("Buffer", ctypes.c_void_p)]

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        PROCESS_COMMAND_LINE_INFORMATION = 60
        STILL_ACTIVE = 259
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,
                                      False, int(pid))
        if not handle:
            return ""
        try:
            code = wintypes.DWORD(0)
            if not (kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
                    and code.value == STILL_ACTIVE):
                return ""                    # exited, or cannot tell
            need = wintypes.ULONG(0)
            # sizing call: fails with STATUS_INFO_LENGTH_MISMATCH, sets need
            ntdll.NtQueryInformationProcess(
                handle, PROCESS_COMMAND_LINE_INFORMATION, None, 0,
                ctypes.byref(need))
            size = int(need.value)
            if size < ctypes.sizeof(_UnicodeString) or size > (1 << 20):
                return ""
            buf = ctypes.create_string_buffer(size)
            status = ntdll.NtQueryInformationProcess(
                handle, PROCESS_COMMAND_LINE_INFORMATION, buf, size,
                ctypes.byref(need))
            if status != 0:
                return ""
            ustr = _UnicodeString.from_buffer(buf)
            if not ustr.Buffer or not ustr.Length:
                return ""
            base = ctypes.addressof(buf)
            if not (base <= ustr.Buffer
                    and ustr.Buffer + ustr.Length <= base + size):
                return ""                    # never read outside our buffer
            raw = ctypes.string_at(ustr.Buffer, ustr.Length)
            return raw.decode("utf-16-le", errors="replace").strip()
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return ""


def _pid_cmdline_windows(pid: int) -> str:
    """Windows: the command line, natively first, then via WMI (wmic where
    present, else PowerShell CIM). '' fails safe: the takeover signals only
    a marker match, so the relaunch falls back to a free port. A dead pid
    skips WMI (each PowerShell start can take seconds)."""
    import subprocess
    native = _pid_cmdline_windows_native(pid)
    if native:
        return native
    if not _pid_alive_windows(pid):
        return ""
    queries = (
        ["wmic", "process", "where", f"ProcessId={int(pid)}",
         "get", "CommandLine", "/format:list"],
        ["powershell", "-NoProfile", "-Command",
         f"(Get-CimInstance Win32_Process -Filter "
         f"'ProcessId={int(pid)}').CommandLine"],
    )
    for q in queries:
        try:
            out = subprocess.run(q, capture_output=True, text=True,
                                 timeout=10)
        except Exception:
            continue
        if out.returncode != 0:
            continue
        text = out.stdout.strip()
        if text.startswith("CommandLine="):     # wmic /format:list shape
            text = text.split("=", 1)[1]
        text = text.strip()
        if text:
            return text
    return ""


def _pid_cmdline(pid: int) -> str:
    """The command line of a live process, or '' if absent/uninspectable.
    Linux: /proc/<pid>/cmdline (immune to ps formatting and <defunct>
    rewriting); Windows: _pid_cmdline_windows; else ps. No psutil."""
    import os
    import subprocess
    if os.name == "nt":
        return _pid_cmdline_windows(pid)
    proc_path = Path(f"/proc/{int(pid)}/cmdline")
    try:
        if proc_path.exists():
            raw = proc_path.read_bytes()
            return raw.replace(b"\0", b" ").decode(errors="replace").strip()
    except Exception:
        pass
    try:
        out = subprocess.run(["ps", "-p", str(int(pid)), "-o", "command="],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


def _pid_alive_windows(pid: int, kernel32=None) -> bool:
    """Windows liveness via OpenProcess + GetExitCodeProcess: os.kill(pid, 0)
    on Windows calls TerminateProcess, so the POSIX probe would KILL it.
    `kernel32` injectable for tests."""
    try:
        import ctypes
        import ctypes.wintypes as wintypes
        if kernel32 is None:
            kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        ERROR_ACCESS_DENIED = 5
        handle = kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            # access denied: alive but someone else's (empty cmdline, so
            # the takeover leaves it alone)
            return kernel32.GetLastError() == ERROR_ACCESS_DENIED
        try:
            code = wintypes.DWORD()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


def _pid_alive(pid: int) -> bool:
    """Signal-0 liveness: true for running OR zombie, so callers pair it with
    the cmdline check. Windows uses _pid_alive_windows (see there)."""
    import os
    if os.name == "nt":
        return _pid_alive_windows(pid)
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False


def _sweep_runner_groups(registry: Optional[Path] = None,
                         wait: float = 5.0) -> int:
    """Terminate every PF runner process GROUP in the registry (the
    predecessor's orphans), then clear it. A pid whose live command line no
    longer names its recorded runner script is left alone (recycled pid).
    POSIX: SIGTERM the group, SIGKILL survivors after `wait`; Windows:
    taskkill /T /F. Never raises; returns how many groups were signalled."""
    import json
    import os
    import signal
    import subprocess
    import time
    registry = registry if registry is not None else PF_RUNNER_PIDS_FILE
    swept = 0
    try:
        entries = json.loads(Path(registry).read_text())
        if not isinstance(entries, dict):
            entries = {}
    except Exception:
        entries = {}
    targets = []
    for pid_s, meta in entries.items():
        try:
            pid = int(pid_s)
        except (TypeError, ValueError):
            continue
        runner = str((meta or {}).get("runner") or "")
        marker = os.path.basename(runner) if runner else ""
        cmd = _pid_cmdline(pid)
        if not cmd or not marker or marker not in cmd:
            continue          # dead, or not the process that was recorded
        try:
            pgid = int((meta or {}).get("pgid") or pid)
        except (TypeError, ValueError):
            pgid = pid
        targets.append((pid, pgid))
    for pid, pgid in targets:
        try:
            if os.name == "posix":
                os.killpg(pgid, signal.SIGTERM)
            else:
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, timeout=15)
            swept += 1
        except Exception:
            continue
    if targets and os.name == "posix":
        # the cmdline pairing skips unreaped zombies, same as the takeover
        t0 = time.time()
        while (time.time() - t0 < wait
               and any(_pid_alive(p) and _pid_cmdline(p)
                       for p, _ in targets)):
            time.sleep(0.1)
        for pid, pgid in targets:
            if _pid_alive(pid) and _pid_cmdline(pid):
                try:
                    os.killpg(pgid, getattr(signal, "SIGKILL",
                                            signal.SIGTERM))
                except Exception:
                    pass
    try:
        Path(registry).unlink(missing_ok=True)
    except Exception:
        pass
    return swept


def _terminate_predecessor(pidfile: Optional[Path] = None,
                           markers: tuple = APP_ENTRY_MARKERS,
                           wait: float = 5.0,
                           runner_pids: Optional[Path] = None) -> bool:
    """Single-instance takeover: if the pidfile names a live process with our
    entry point, SIGTERM it (SIGKILL after `wait`) so the relaunch owns the
    port. The stale pidfile is removed either way. PF runner groups are
    swept AFTER the server dies (so it cannot dispatch replacements), and
    even with no pidfile (a window close skips the finally blocks). True
    when a predecessor was signalled.

    While a console of this checkout is running something (a run marker
    beside the pidfile is live, _console_busy), nothing is taken over:
    this launch stands down (_stand_down) before anything is signalled,
    removed or swept, and exits with code 0. That SystemExit is the only
    exception this raises. The markers of consoles that are gone, and the
    taken-over console's own, are removed with the pidfile.

    An explicit `pidfile` with no `runner_pids` sweeps nothing, so a test
    probing a private pidfile never reclaims the real console's fits."""
    import os
    import signal
    import time
    if pidfile is None:
        pidfile = APP_PID_FILE
        if runner_pids is None:
            runner_pids = PF_RUNNER_PIDS_FILE
    busy = _console_busy(pidfile, markers)
    if busy:
        _stand_down(*busy)              # SystemExit(0)
    signalled = False
    named = None                        # the pid the pidfile names
    try:
        if pidfile.is_file():
            pid = named = int(pidfile.read_text().strip())
            if pid != os.getpid():
                cmd = _pid_cmdline(pid)
                if (_cmdline_has_marker(cmd, markers)
                        and pid not in _ancestor_pids()):
                    try:
                        os.kill(pid, signal.SIGTERM)
                        signalled = True
                        t0 = time.time()
                        while (time.time() - t0 < wait and _pid_alive(pid)
                               and _pid_cmdline(pid)):
                            time.sleep(0.1)
                        if _pid_alive(pid) and _pid_cmdline(pid):
                            # no SIGKILL on Windows, where SIGTERM is
                            # already TerminateProcess
                            os.kill(pid, getattr(signal, "SIGKILL",
                                                 signal.SIGTERM))
                    except (ProcessLookupError, PermissionError):
                        pass
    except Exception:
        pass
    try:
        pidfile.unlink(missing_ok=True)
    except Exception:
        pass
    _drop_stale_marker(pidfile, named, markers)
    if runner_pids is not None:
        _sweep_runner_groups(runner_pids, wait=wait)
    return signalled


def _marker_files(pidfile: Path) -> list:
    """The run markers beside `pidfile` (app/ui/run_marker.py writes one
    per console), in name order. Never raises."""
    try:
        return sorted(Path(pidfile).parent.glob(RUN_MARKER_GLOB))
    except Exception:
        return []


def _marker_name(owner) -> str:
    """Console `owner`'s run marker (app/ui/run_marker.py name())."""
    return f"run_marker.{int(owner)}.json"


def _read_marker(path: Path, tries: int = 10, pause: float = 0.1):
    """One run marker as {"owner", "server", "owner_started", "runs"}, or
    None when it is gone or not a marker (also a copy under another name,
    such as a Finder duplicate or a sync conflict: its console never
    removes it). A read Windows refuses for a moment (the server replacing
    the file) is tried again. Never raises."""
    import json
    import time
    text = None
    for i in range(max(1, tries)):
        try:
            text = Path(path).read_text(encoding="utf-8")
            break
        except PermissionError:
            if i + 1 < tries:
                time.sleep(pause)
        except Exception:
            return None
    try:
        data = json.loads(text)
        owner, server = data["owner"], data["server"]
        if not (type(owner) is int and type(server) is int
                and owner > 0 and server > 0):
            return None
        if Path(path).name != _marker_name(owner):
            return None
        started = data.get("owner_started")
        return {"owner": owner, "server": server,
                "owner_started": started if isinstance(started, str)
                and started else None,
                "runs": [r for r in (data.get("runs") or [])
                         if isinstance(r, dict)]}
    except Exception:
        return None


def _proc_stat(pid, proc_root=None):
    """The fields of /proc/<pid>/stat after the command name (the first is
    the state, field 3), or None without procfs (macOS) or the process.
    Never raises."""
    try:
        text = (Path(proc_root or "/proc") / str(int(pid)) / "stat") \
            .read_text()
        return text[text.rindex(")") + 2:].split()
    except Exception:
        return None


def _process_started(pid, proc_root=None):
    """When the live process `pid` started, as text that differs for a
    later process given the same pid and is the same at every reading:
      - Linux: its start in clock ticks since boot (/proc/<pid>/stat field
        22; ps's lstart is recomputed from the uptime at each call there,
        and can read a second apart);
      - macOS: ps's lstart, in UTC, to the second (kept by the kernel);
      - Windows: its creation time.
    None when it cannot be read. The run marker records its console's
    (app/ui/run_marker.py). Never raises."""
    import os
    import subprocess
    try:
        pid = int(pid)
        if os.name == "nt":
            born = _windows_create_time(pid)
            return None if born is None else str(born)
        stat = _proc_stat(pid, proc_root)
        if stat is not None:
            return f"boot+{stat[19]}" if len(stat) > 19 else None
        if (Path(proc_root or "/proc") / "self").exists():
            return None                  # procfs, and the process is gone
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                             capture_output=True, text=True, timeout=5,
                             env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
        return " ".join(out.stdout.split()) or None
    except Exception:
        return None


def _pid_zombie(pid, proc_root=None) -> bool:
    """`pid` has exited but its parent has not reaped it: alive to a
    signal-0 probe (_pid_alive), gone in fact. The window holds its server
    child unreaped until it closes, so a crashed server reads this way.
    POSIX only (False on Windows). Never raises."""
    import os
    import subprocess
    if os.name == "nt":
        return False
    try:
        stat = _proc_stat(pid, proc_root)
        if stat is not None:
            return stat[0].startswith("Z")
        if (Path(proc_root or "/proc") / "self").exists():
            return False
        out = subprocess.run(["ps", "-o", "stat=", "-p", str(int(pid))],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip().startswith("Z")
    except Exception:
        return False


def _starts_always_readable(platform=None, proc_root=None) -> bool:
    """This user can always read when its own live processes started, so a
    live pid whose start cannot be read is not its console: on Windows (a
    console of this user can always be opened) and with procfs (Linux;
    hidepid hides only other users' processes). Not with ps (macOS), which
    can time out under load. Never raises. `platform` and `proc_root`
    injectable for tests."""
    import os
    if (platform or os.name) == "nt":
        return True
    try:
        return (Path(proc_root or "/proc") / "self").exists()
    except Exception:
        return False


def _owner_verdict(pid, started=None, markers=APP_ENTRY_MARKERS,
                   platform=None) -> str:
    """What `pid` is now, for the takeover:
      - "console": a live console entry (APP_ENTRY_MARKERS), neither this
        process nor an ancestor, and, when `started` (a run marker's
        record) is given, the process that started then;
      - "gone": dead or a zombie, this process or an ancestor, another
        program, or a later process given the pid (its start differs from
        `started`, or cannot be read where this user can always read its
        own: _starts_always_readable);
      - "unknown": alive, but its command line cannot be read even on a
        second try (ps or WMI timing out under load).
    Never raises (a failure reads "gone", as the takeover always did).
    `platform` ("nt" or "posix") injectable for tests."""
    import os
    try:
        pid = int(pid)
        if pid <= 0 or pid == os.getpid() or not _pid_alive(pid):
            return "gone"
        if _pid_zombie(pid):
            return "gone"
        if started:
            now = _process_started(pid)
            if now and now != started:
                return "gone"
            if now is None and _starts_always_readable(platform):
                return "gone"
        cmd = _pid_cmdline(pid) or _pid_cmdline(pid)
        if not cmd:
            return "unknown"
        if not _cmdline_has_marker(cmd, markers):
            return "gone"
        return "gone" if pid in _ancestor_pids() else "console"
    except Exception:
        return "gone"


def _live_console(pid, markers=APP_ENTRY_MARKERS) -> bool:
    """`pid` is a live process, neither this one nor an ancestor, whose
    command line is a console entry: the takeover's own test. Never
    raises."""
    return _owner_verdict(pid, None, markers) == "console"


def _console_busy(pidfile: Path, markers=APP_ENTRY_MARKERS):
    """(owner pid, runs) when a live console of this checkout is running
    something, read from the run markers beside `pidfile` (one per
    console); None otherwise. Every console's marker counts, whatever the
    pidfile names: a console that lost its pidfile, or a second console of
    this checkout, is left running too, and its fits are not swept. A
    marker is live when all of these hold:
      - it lists runs;
      - its owner is still the console that wrote it (_owner_verdict:
        alive, a console entry, started when the marker says);
      - its server is the owner (the browser route, or the server's thread
        on Windows) or a live flubnf.window_server child of the owner
        (which leaves within a second of its window; a crashed one the
        window has not reaped yet is a zombie).
    A process that is alive but cannot be read counts as live: the launch
    stands down rather than stop a run it could not see. Any other marker
    is stale and changes nothing. Never raises."""
    for path in _marker_files(pidfile):
        busy = _marker_busy(_read_marker(path), markers)
        if busy:
            return busy
    return None


def _marker_busy(got, markers=APP_ENTRY_MARKERS):
    """(owner pid, runs) when the run marker `got` (_read_marker) is live
    (_console_busy), else None. Never raises."""
    try:
        if not got or not got["runs"]:
            return None
        owner, server = got["owner"], got["server"]
        if _owner_verdict(owner, got["owner_started"], markers) == "gone":
            return None
        if server != owner:
            if not _pid_alive(server) or _pid_zombie(server):
                return None
            parent = _parent_pid(server)
            if parent is not None and parent != owner:
                return None
            cmd = _pid_cmdline(server) or _pid_cmdline(server)
            if cmd and "window_server" not in cmd:
                return None
        return owner, got["runs"]
    except Exception:
        return None


def _drop_stale_marker(pidfile: Path, named=None,
                       markers=APP_ENTRY_MARKERS) -> None:
    """Remove the run markers beside `pidfile` once a takeover went ahead,
    except those that may belong to a live console other than `named`
    (the pidfile's pid, just taken over): a marker of a console that is
    gone must never make a later, idle console look busy. Never raises."""
    for path in _marker_files(pidfile):
        try:
            got = _read_marker(path)
            if (got is not None and got["owner"] != named
                    and _owner_verdict(got["owner"], got["owner_started"],
                                       markers) != "gone"):
                continue
            path.unlink(missing_ok=True)
        except Exception:
            pass


def _run_words(run: dict) -> str:
    """One run of the marker in words: 'a season replay (2024-25), started
    at 14:02', or 'a paused season replay (...)'."""
    import time
    kind = str(run.get("kind") or "run")
    if run.get("paused") is True:
        kind = f"paused {kind}"
    words = f"{'an' if kind[:1].lower() in 'aeiou' else 'a'} {kind}"
    said = []
    for part in (run.get("label"), run.get("id")):
        part = str(part or "").strip()
        if part and not any(part in s for s in said):
            said.append(part)
    if said:
        words += f" ({', '.join(said)})"
    try:
        at = time.strftime("%H:%M", time.localtime(float(run["started"])))
        words += f", started at {at}"
    except Exception:
        pass
    return words


def _bring_forward(pid, platform=None, appkit=None) -> bool:
    """macOS: ask the app of `pid` (the running console's window) to come
    to the front, so a launch that stands down shows the console it left
    running. Best effort: macOS may decline, and elsewhere nothing is
    done. Never raises. `appkit` injectable for tests."""
    import sys
    if (platform or sys.platform) != "darwin":
        return False
    try:
        if appkit is None:
            import AppKit as appkit      # pyobjc, with pywebview
        app = appkit.NSRunningApplication \
            .runningApplicationWithProcessIdentifier_(int(pid))
        if app is None:
            return False
        every = getattr(appkit, "NSApplicationActivateAllWindows", 1)
        # macOS 14+: ask on behalf of the focused app (the launching
        # Terminal), the form cooperative activation honours (as
        # _activate_once does for the window itself)
        try:
            front = appkit.NSWorkspace.sharedWorkspace() \
                .frontmostApplication()
            if (front is not None and app.respondsToSelector_(
                    "activateFromApplication:options:")
                    and app.activateFromApplication_options_(front, every)):
                return True
        except Exception:
            pass
        return bool(app.activateWithOptions_(every | getattr(
            appkit, "NSApplicationActivateIgnoringOtherApps", 2)))
    except Exception:
        return False


#: the refusal's title (_show_refusal)
REFUSAL_TITLE = "FluBNF is already open"


def _show_refusal(text: str, platform=None, popen=None, user32=None) -> bool:
    """Show a launch's refusal where a double-click can see it: its
    Terminal or cmd window closes as soon as the launch exits.
      - macOS: an alert from osascript, started on its own so this launch
        still exits at once (a Ctrl-C in its Terminal must not reach the
        console through FluBNF.command's trap); it gives up after two
        minutes.
      - Windows: a message box, for up to a minute.
      - elsewhere: nothing more (the stderr line stands).
    Never raises. `popen` and `user32` injectable for tests."""
    import sys
    platform = platform or sys.platform
    try:
        if platform == "darwin":
            import subprocess
            (popen or subprocess.Popen)(
                ["/usr/bin/osascript", "-e", "on run argv", "-e", "activate",
                 "-e", f'display alert "{REFUSAL_TITLE}" message '
                 "(item 1 of argv) giving up after 120", "-e", "end run",
                 text],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True)
            return True
        if platform == "win32":
            import threading
            if user32 is None:
                import ctypes
                user32 = ctypes.WinDLL("user32", use_last_error=True)
            # MB_ICONINFORMATION | MB_SETFOREGROUND | MB_TOPMOST
            box = threading.Thread(
                target=user32.MessageBoxW,
                args=(None, text, REFUSAL_TITLE, 0x40 | 0x10000 | 0x40000),
                daemon=True)
            box.start()
            box.join(60)
            return True
    except Exception:
        pass
    return False


def _stand_down(owner, runs) -> None:
    """A launch that finds its console running something leaves it alone:
    say so (stderr, and an alert: _show_refusal), release a Terminal
    waiting on this launch (FLUBNF_BOOT_STATUS, as _boot_started does),
    bring the console forward and exit with code 0, the code every
    launcher treats as clean (FluBNF.command, its run_here, FluBNF.bat,
    the app host's host_boot). Nothing is signalled, removed or swept.
    Raises SystemExit(0)."""
    import os
    import sys

    def _when(run):
        try:
            return float(run.get("started") or 0)
        except Exception:
            return 0.0
    runs = sorted(runs, key=_when)
    what = _run_words(runs[0])
    if len(runs) > 1:
        what += f", and {len(runs) - 1} more"
    doing = "holding" if runs[0].get("paused") is True else "running"
    text = (f"FluBNF is already open and {doing} {what}. This launch "
            "leaves it as it is. To restart FluBNF, quit it first (close "
            "its window, or press Ctrl-C in its Terminal), which stops the "
            "run, then open FluBNF again.")
    try:
        print(text, file=sys.stderr, flush=True)
    except Exception:
        pass
    _trace(f"takeover refused: console {owner} is running {len(runs)} "
           "run(s); standing down")
    path = os.environ.get("FLUBNF_BOOT_STATUS")
    if path:
        try:
            open(path, "w").close()
        except OSError:
            pass
    _bring_forward(owner)
    _show_refusal(text)
    raise SystemExit(0)


def _console_open(pidfile: Optional[Path] = None) -> bool:
    """Whether this clone's console is open: the pidfile (APP_PID_FILE,
    read at call time) names a live process, neither this one nor an
    ancestor, whose command line is a console entry (APP_ENTRY_MARKERS):
    the takeover's test, with nothing signalled. A terminal's experiment
    start asks it (flubnf/cli_sandbox.py). Never raises."""
    try:
        pidfile = pidfile if pidfile is not None else APP_PID_FILE
        return _live_console(int(pidfile.read_text().strip()))
    except Exception:
        return False


def _write_pidfile(pidfile: Optional[Path] = None):
    """Record this process for the next launch's takeover; atexit removes
    the pidfile if this process still owns it. Returns that cleanup (for
    tests). Never raises."""
    import atexit
    import os
    pidfile = pidfile if pidfile is not None else APP_PID_FILE
    me = str(os.getpid())

    def _cleanup():
        try:
            if pidfile.is_file() and pidfile.read_text().strip() == me:
                pidfile.unlink()
        except Exception:
            pass

    try:
        pidfile.parent.mkdir(parents=True, exist_ok=True)
        pidfile.write_text(me)
        atexit.register(_cleanup)
    except Exception:
        pass
    return _cleanup


# ---------------------------------------------------------------------------
# ports: a nearby free port when the preferred one stays bound
# ---------------------------------------------------------------------------
_MAX_PORT = 65535


def _port_candidates(preferred: int, tries: int) -> range:
    """Ports preferred..preferred+tries-1, CLAMPED at 65535; empty if
    `preferred` is out of range. bind() raises OverflowError (not OSError)
    above 65535, which would escape the callers' `except OSError` fallback
    (macOS ephemeral ports, as the tests use, reach 65535). A negative
    preferred is not slid to 0: 0 means a random ephemeral port."""
    if not 0 <= preferred <= _MAX_PORT:
        return range(0)
    return range(preferred, min(preferred + max(1, tries), _MAX_PORT + 1))


def _set_port_reuse(s) -> None:
    """Make a probe/bind mean 'a TIME_WAIT ghost passes, a live listener
    fails': SO_REUSEADDR on POSIX (as uvicorn binds); SO_EXCLUSIVEADDRUSE on
    Windows, where SO_REUSEADDR lets a socket steal a LISTENING port."""
    import socket
    import sys
    if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)


def _pick_port(preferred: int = 8710, tries: int = 10) -> int:
    """The first bindable port in _port_candidates, probed as uvicorn will
    bind (_set_port_reuse). If all are busy, `preferred`, so uvicorn
    reports the real conflict."""
    import socket
    for port in _port_candidates(preferred, tries):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                _set_port_reuse(s)
                s.bind(("127.0.0.1", port))
            return port
        except OSError:
            continue
    return preferred


def _bind_app_socket(preferred: int = 8710, tries: int = 10,
                     settle: float = 0.0, sleep=None, clock=None):
    """(listening socket, port) for the window path, bound and LISTENING
    before the window opens, then handed to the server. Holding it removes
    the probe-then-bind race, and WKWebView's first request waits in the
    backlog instead of being refused (the dead-first-window bug).
    (None, preferred) when all are busy so uvicorn reports the conflict.

    `settle`: seconds to keep retrying `preferred` first. A relaunch that
    just stopped its predecessor passes it, because the predecessor's
    server process exits up to a second after its window; binding the next
    port instead would change the page's origin, and with it the theme,
    contrast and font size the page keeps in localStorage."""
    import socket
    import time
    sleep = sleep or time.sleep
    clock = clock or time.monotonic
    t0 = clock()
    while settle > 0 and clock() - t0 < settle:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _set_port_reuse(s)
            s.bind(("127.0.0.1", preferred))
            s.listen(128)
            return s, s.getsockname()[1]
        except OSError:
            s.close()
            sleep(0.1)
    for port in _port_candidates(preferred, tries):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _set_port_reuse(s)
            s.bind(("127.0.0.1", port))
            s.listen(128)
            # the kernel's port: preferred=0 (tests) reports what was bound
            return s, s.getsockname()[1]
        except OSError:
            s.close()
            continue
    return None, preferred


def _server_answering(url: str, timeout: float = 1.0) -> bool:
    """True when the server behind `url` answers HTTP with any status. The
    watchdog reloads only then (server up, window showing a dead page)."""
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/versions",
                                    timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# macOS window: activation, app name, zoom, load watchdog, WebView2 probe
# ---------------------------------------------------------------------------
#: Seconds after show to ask macOS to activate the window. macOS 14+ may
#: decline a Terminal-launched process (clicks then ignored until the user
#: switches apps), so retry until active with a key window.
ACTIVATE_DELAYS = (0.0, 0.3, 1.0, 2.0, 4.0, 8.0)

#: Then watch (total, step) seconds, trace-only, for when activation lands.
ACTIVATE_WATCH = (120.0, 2.0)


def _activate_once(appkit) -> tuple:
    """One activation attempt on the Cocoa main thread. Returns (active,
    key). Each call is tried on its own: activate (macOS 14),
    activateIgnoringOtherApps_ (deprecated, often ignored), the
    running-application form, and ordering visible windows front and key
    (pywebview does that only once, before its run loop)."""
    app = appkit.NSApplication.sharedApplication()
    try:
        app.setActivationPolicy_(appkit.NSApplicationActivationPolicyRegular)
    except Exception:
        pass
    try:
        if app.respondsToSelector_("activate"):
            app.activate()
    except Exception:
        pass
    try:
        app.activateIgnoringOtherApps_(True)
    except Exception:
        pass
    try:
        appkit.NSRunningApplication.currentApplication().activateWithOptions_(
            appkit.NSApplicationActivateAllWindows
            | getattr(appkit, "NSApplicationActivateIgnoringOtherApps", 0))
    except Exception:
        pass
    # macOS 14+: ask on behalf of the focused app (the launching Terminal),
    # the form cooperative activation is designed around
    try:
        me = appkit.NSRunningApplication.currentApplication()
        front = appkit.NSWorkspace.sharedWorkspace().frontmostApplication()
        if (front is not None and me.respondsToSelector_(
                "activateFromApplication:options:")):
            me.activateFromApplication_options_(
                front, appkit.NSApplicationActivateAllWindows)
    except Exception:
        pass
    for w in (app.windows() or []):
        try:
            if w.isVisible():
                w.makeKeyAndOrderFront_(None)
                w.orderFrontRegardless()
        except Exception:
            pass
    return bool(app.isActive()), app.keyWindow() is not None


#: the window's title, and the app menu's name (About, Hide, Quit)
APP_NAME = "FluBNF"


def _name_mac_process(name: str = APP_NAME) -> bool:
    """Name the app menu's items for a window started outside FluBNF.app.

    This does not rename the Dock icon, and cannot. The Dock and Keep in
    Dock follow the app bundle that holds the running program: Python.app
    for a framework Python, a bare python3.x otherwise. Only FluBNF.app's
    host (scripts/macos/flubnf_host.c) makes the window FluBNF in the Dock.

    What this does do: pywebview builds "About/Hide/Quit <CFBundleName>"
    from this same in-memory dictionary (webview/platforms/cocoa.py), so a
    window run without the host reads "Quit FluBNF", not "Quit Python".
    Under the host the bundle already says FluBNF. Returns True when the
    dictionary took the name; never raises."""
    import sys
    if sys.platform != "darwin":
        return False
    try:
        from Foundation import NSBundle, NSProcessInfo
        ok = False
        bundle = NSBundle.mainBundle()
        for info in (bundle.localizedInfoDictionary(), bundle.infoDictionary()):
            if info is not None:
                info["CFBundleName"] = name
                ok = True
        NSProcessInfo.processInfo().setProcessName_(name)
        return ok
    except Exception:
        return False


#: page zoom steps, as browsers offer them (1.0 = 100%)
ZOOM_STEPS = (0.5, 0.67, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0,
              2.5, 3.0)


def _zoom_step(current: float, step: int) -> float:
    """The next zoom level from `current`: step +1 / -1 moves one notch
    (clamped to ZOOM_STEPS), 0 resets to 100%."""
    if step == 0:
        return 1.0
    if step > 0:
        return next((z for z in ZOOM_STEPS if z > current + 1e-6),
                    ZOOM_STEPS[-1])
    return next((z for z in reversed(ZOOM_STEPS) if z < current - 1e-6),
                ZOOM_STEPS[0])


class _WindowApi:
    """Exposed to the page as window.pywebview.api: whole-page zoom for the
    native macOS window (WKWebView has no zoom menu of its own). The page
    asks can_zoom() first, and only where it answers true shows the Display
    menu's Zoom row and takes Cmd+= / Cmd+- / Cmd+0 for zoom(+1 | -1 | 0);
    set_zoom(level) restores the stored level on load. Elsewhere (the
    Windows window, WebView2) the bridge cannot zoom, so the page leaves
    the keys alone and Ctrl+wheel zooms natively."""

    def __init__(self):
        self._window = None
        self._level = 1.0

    def can_zoom(self) -> bool:
        """Whether zoom() changes anything here: the macOS window only."""
        import sys
        return sys.platform == "darwin" and self._window is not None

    def _apply(self, level: float) -> float:
        level = min(ZOOM_STEPS[-1], max(ZOOM_STEPS[0], float(level)))
        if not self.can_zoom():
            return self._level
        try:
            from PyObjCTools import AppHelper
            from webview.platforms.cocoa import BrowserView
            view = BrowserView.instances[self._window.uid].webview

            def _set():
                try:
                    view.setPageZoom_(level)            # macOS 11+
                except Exception:
                    try:
                        view.setMagnification_(level)
                    except Exception:
                        pass
            AppHelper.callAfter(_set)
            self._level = level
        except Exception:
            pass
        return self._level

    def zoom(self, step: int = 0) -> float:
        return self._apply(_zoom_step(self._level, int(step)))

    def set_zoom(self, level: float = 1.0) -> float:
        try:
            return self._apply(float(level))
        except (TypeError, ValueError):
            return self._level


def _allow_pinch_zoom(window) -> None:
    """Trackpad pinch magnifies the native macOS window (WKWebView keeps it
    off unless asked). Call on the Cocoa main thread."""
    try:
        from webview.platforms.cocoa import BrowserView
        BrowserView.instances[window.uid].webview.setAllowsMagnification_(True)
    except Exception:
        pass


def _bring_window_forward(appkit, call_after, delays=ACTIVATE_DELAYS,
                          watch=ACTIVATE_WATCH, sleep=None,
                          clock=None, stop=None) -> bool:
    """Ask macOS at each of `delays` (on the main thread via `call_after`)
    to activate this app until it is active with a key window. Every
    outcome goes to the startup trace. Returns whether a request succeeded.

    `stop` (a threading.Event) ends the wait early: the window closed. Run
    this on a daemon thread only. pywebview runs the start callback on a
    non-daemon thread, and a wait left there (the declined-activation watch
    is up to ACTIVATE_WATCH[0] seconds) keeps the process alive after the
    window closes: a spinning cursor for up to two minutes, then exit."""
    import platform
    import threading as _th
    import time as _t
    sleep = sleep or _t.sleep
    clock = clock or _t.monotonic
    stop = stop or _th.Event()
    t0 = clock()
    _trace(f"window: macOS {platform.mac_ver()[0] or 'unknown'}, "
           f"{len(delays)} activation requests planned")

    def _on_main(fn):
        box, done = {}, _th.Event()

        def _run():
            try:
                box["r"] = fn()
            except Exception:
                box["r"] = None
            done.set()
        call_after(_run)
        for _ in range(20):
            if done.wait(0.1) or stop.is_set():
                break
        return box.get("r")

    def _stopped() -> bool:
        if stop.is_set():
            _trace(f"window: closed at +{clock() - t0:.1f}s; activation "
                   "watch ended")
            return True
        return False

    for i, d in enumerate(delays):
        wait = d - (clock() - t0)
        if wait > 0:
            sleep(wait)
        if _stopped():
            return False
        r = _on_main(lambda: _activate_once(appkit)) or (False, False)
        active, key = r
        _trace(f"window: activation request {i + 1} at "
               f"+{clock() - t0:.1f}s: active={active} key_window={key}")
        if active and key:
            return True
    _trace("window: macOS declined every activation request; clicks may be "
           "ignored until the user switches to another app and back")
    total, step = watch
    while clock() - t0 < total:
        sleep(step)
        if _stopped():
            return False
        app = appkit.NSApplication.sharedApplication()
        if _on_main(lambda: bool(app.isActive())):
            _trace(f"window: app became active at +{clock() - t0:.1f}s "
                   "(not by request)")
            return False
    _trace(f"window: still not active after +{total:.0f}s")
    return False


def _window_watchdog(window, url: str, wait: float = 4.0, retries: int = 3,
                     fail_page: str = _SERVER_FAIL_PAGE,
                     probe=None) -> str:
    """Wait for the window's `loaded` event (run on a thread from the start
    callback). If it never fires: reload only when the server answers HTTP
    (WKWebView cached a refused page); otherwise keep waiting, because
    load_url would cache another refused page and cancel the in-flight
    navigation (the reload storm). Show `fail_page` only after the whole
    budget. `probe` (injectable) defaults to a 1 s /api/versions request.

    Relies on pywebview 6.2.1: events.loaded fires only after a successful
    navigation; load_url clears it and dispatches to the Cocoa main loop, so
    calling it from this thread is safe.

    Returns 'loaded', 'recovered', or 'failed' (for tests)."""
    import threading
    if probe is None:
        probe = lambda: _server_answering(url)   # noqa: E731
    loaded = threading.Event()

    def _mark():
        _trace("watchdog: loaded event fired")
        loaded.set()

    try:
        window.events.loaded += _mark
        if window.events.loaded.is_set():   # fired before we attached
            loaded.set()
    except Exception:
        return "failed"
    _trace(f"watchdog: attached, waiting {wait}s for loaded")
    if loaded.wait(wait):
        _trace("watchdog: loaded within first wait")
        return "loaded"
    for attempt in range(max(1, retries)):
        if probe():
            # server up, page dead: the one case a reload fixes
            loaded.clear()
            _trace(f"watchdog: server answers but page dead, "
                   f"reload attempt {attempt + 1}")
            try:
                window.load_url(url)
            except Exception:
                pass
        else:
            _trace(f"watchdog: server not answering, waiting on "
                   f"(attempt {attempt + 1})")
        if loaded.wait(wait):
            _trace("watchdog: recovered within budget")
            return "recovered"
    _trace("watchdog: FAILED, showing failure page")
    try:
        window.load_html(fail_page)
    except Exception:
        pass
    return "failed"


def _windows_mshtml_only() -> bool:
    """True on Windows without the WebView2 runtime, where pywebview falls
    back to MSHTML (IE11): it renders pages but not the console JS, so forms
    silently misfire (a location pick ignored, a full-grid run launched).
    Probes Microsoft's documented EdgeUpdate client key `pv` (HKLM both
    views, HKCU); unreadable counts as missing, and the caller then opens
    the default browser instead.
    """
    import sys
    if sys.platform != "win32":
        return False
    try:
        import winreg
    except ImportError:
        return True
    key_id = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    probes = (
        (winreg.HKEY_LOCAL_MACHINE,
         "SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\" + key_id),
        (winreg.HKEY_LOCAL_MACHINE,
         "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\" + key_id),
        (winreg.HKEY_CURRENT_USER,
         "Software\\Microsoft\\EdgeUpdate\\Clients\\" + key_id),
    )
    for hive, path in probes:
        try:
            with winreg.OpenKey(hive, path) as k:
                pv = winreg.QueryValueEx(k, "pv")[0]
            if pv and pv != "0.0.0.0":
                return False
        except OSError:
            continue
    return True


def _no_window_toolkit(platform: str | None = None) -> bool:
    """True on Linux (and the other systems that are neither macOS nor
    Windows) when neither GTK's Python bindings (gi) nor Qt's (qtpy) can be
    imported. pywebview installs there as plain Python and only fails when
    it makes the window, and a setup.sh venv cannot see the system's
    python3-gi; the caller opens the default browser instead. macOS and
    Windows bring their own toolkit."""
    import importlib.util
    import sys
    platform = platform or sys.platform
    if platform == "darwin" or platform.startswith(("win", "cygwin")):
        return False
    for name in ("gi", "qtpy"):
        try:
            if importlib.util.find_spec(name) is not None:
                return False
        except (ImportError, ValueError):
            continue
    return True


# ---------------------------------------------------------------------------
# The `app` and `window` commands
# ---------------------------------------------------------------------------
@app.command("app")
def app_serve(port: int = 8710):
    """Launch the operations console. Prefers a native desktop window
    (pywebview) and falls back to the browser without it, or on Linux
    without GTK or Qt for it. The browser route prints its address."""
    _trace("app: command entered")
    try:
        import webview  # noqa: F401
        if _windows_mshtml_only():
            print("WebView2 runtime not found: the native window would "
                  "render on MSHTML (IE11), which cannot run the console's "
                  "pages. Opening your default browser instead.")
        elif _no_window_toolkit():
            print("No GTK or Qt for a native window here: opening the "
                  "console in your browser.")
        else:
            return app_window(port=port)
    except ImportError:
        pass
    import socket
    import threading
    import time
    import webbrowser

    import uvicorn

    # the same takeover and free-port guards as the window path
    _terminate_predecessor()
    _write_pidfile()
    port = _pick_port(port)
    _mark_runs_here(port)
    url = f"http://localhost:{port}"

    def _wait_ready(timeout=30.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                with socket.create_connection(("127.0.0.1", port), 0.5):
                    return True
            except OSError:
                time.sleep(0.3)
        return False

    def _open():
        if _wait_ready():
            _boot_started()
            webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()
    # the address, for a terminal with no browser to open (SSH, WSL, a
    # headless machine): uvicorn below logs nothing at warning level
    print(f"FluBNF console: {url}  (Ctrl-C stops it)", flush=True)
    # warning level, no colors: cmd shows ANSI escapes as garbage and the
    # progress poll would log a line a second; matches the window path
    uvicorn.run("app.ui.server:app", port=port, host="127.0.0.1",
                log_level="warning", use_colors=False)


def _boot_started() -> None:
    """Tell the Terminal that opened this launch (FluBNF.command, through
    `open`) that the console is up (its window shown, or its page served):
    empty the status file it named in FLUBNF_BOOT_STATUS, which says the
    app quit early until then. A later failure can still write its reason
    there. No variable, no-op."""
    import os
    path = os.environ.get("FLUBNF_BOOT_STATUS")
    if not path:
        return
    try:
        open(path, "w").close()
    except OSError:
        pass
    _trace("boot: console up, status file emptied")


def _console_env(port) -> dict:
    """What tells the console's flubnf.window_server child it belongs to
    this launch, so it keeps the run marker (app/ui/run_marker.py): the pid
    app.pid records (this process) and the port."""
    import os
    return {"FLUBNF_CONSOLE_PID": str(os.getpid()),
            "FLUBNF_CONSOLE_PORT": str(int(port))}


def _mark_runs_here(port) -> None:
    """The same for a server in this process (the browser route, the
    thread on Windows), told directly so nothing this process starts
    inherits it. Never raises."""
    import os
    try:
        from app.ui import run_marker
        run_marker.enable(os.getpid(), port)
    except Exception:
        pass


def _start_window_server(sock, port: int, popen=None, platform=None):
    """Start the console server for the window and return a callable that
    stops it.

    POSIX: a child process (python -m flubnf.window_server) that inherits
    the held listening socket, so the window's main thread never shares an
    interpreter lock with the server: a long step of a forecast can no
    longer freeze hover and resizing. The child leaves when this process
    does. Windows, or no held socket (every port busy, so uvicorn reports
    the conflict): a daemon thread, as before."""
    import os
    import sys
    import threading
    platform = platform or os.name
    if platform == "posix" and sock is not None:
        import subprocess
        popen = popen or subprocess.Popen
        repo = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            p for p in (repo, env.get("PYTHONPATH", "")) if p)
        env.update(_console_env(port))
        fd = sock.fileno()
        proc = popen([sys.executable, "-m", "flubnf.window_server",
                      str(fd), str(os.getpid())],
                     pass_fds=(fd,), cwd=repo, env=env)
        sock.close()            # the child holds its own copy
        _trace(f"window: server process {proc.pid} started on port {port}")

        def _stop():
            # the window is closing: give the server a moment, then end it
            # (a running fit is lost either way, as with the old thread)
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        return _stop

    import uvicorn
    _mark_runs_here(port)

    def _serve():
        config = uvicorn.Config("app.ui.server:app", port=port,
                                host="127.0.0.1", log_level="warning")
        uvicorn.Server(config).run(sockets=[sock] if sock else None)

    threading.Thread(target=_serve, daemon=True).start()
    return lambda: None


@app.command("window")
def app_window(port: int = 8710):
    """The console in its own native window (no browser). Needs pywebview
    in the console venv (.venv/bin/pip, or .venv\\Scripts\\pip on Windows:
    pip install pywebview)."""
    import threading
    try:
        import webview
    except ImportError:
        print(f"pywebview not installed: {_pip_hint('pywebview')}")
        raise SystemExit(1)
    # pywebview refuses downloads unless ALLOW_DOWNLOADS is set (6.2.1
    # default False); without it "Download season report" is a dead end.
    if _windows_mshtml_only():
        print("WebView2 runtime not found: this window would render on "
              "MSHTML (IE11), which cannot run the console's pages. "
              "Serving to your default browser instead; install the "
              "Evergreen WebView2 Runtime from Microsoft to get the "
              "native window back.")
        return app_serve(port=port)
    webview.settings['ALLOW_DOWNLOADS'] = True
    _name_mac_process()
    _trace("window: webview imported, settings applied")
    # single instance: take over from a predecessor, then bind AND HOLD a
    # free port (otherwise the window can end up bound to nothing)
    signalled = _terminate_predecessor()
    _trace(f"window: predecessor takeover done (signalled={signalled})")
    drop_pidfile = _write_pidfile()
    sock, port = _bind_app_socket(port, settle=3.0 if signalled else 0.0)
    url = f"http://localhost:{port}"
    _trace(f"window: port {port} bound and listening "
           f"(held={sock is not None}), starting server thread")

    stop_server = _start_window_server(sock, port)
    # Open the window now: the held socket queues WKWebView's first request
    # until the server finishes importing, so it is never refused.
    _trace("window: creating window (server import in flight)")
    api = _WindowApi()
    # zoomable: pinch and Ctrl+wheel zoom (pywebview blocks both otherwise)
    window = webview.create_window(APP_NAME, url,
                                   width=1120, height=800,
                                   min_size=(760, 520),
                                   zoomable=True, js_api=api)
    api._window = window
    closed = threading.Event()
    try:
        window.events.closed += closed.set
    except Exception:
        pass
    # The console is up once its window is on screen. Not the start
    # callback: pywebview starts that before it creates the window.
    try:
        window.events.shown += _boot_started
    except Exception:
        _boot_started()

    def _activate():
        # Runs on a secondary, NON-daemon thread of pywebview's: everything
        # that waits goes to a daemon thread of its own, and stops when the
        # window closes, or the process outlives the window (a spinning
        # cursor until the wait ends). Cocoa calls go through callAfter to
        # the main loop. A non-bundled process may start deactivated, hence
        # _bring_window_forward; the watchdog recovers a page that never
        # loaded.
        _trace("window: start callback fired")
        threading.Thread(target=_window_watchdog, args=(window, url),
                         daemon=True).start()
        try:
            # pyobjc ships with pywebview
            import AppKit
            from AppKit import NSApplication, NSImage
            from PyObjCTools import AppHelper

            # Dock icon: a plain interpreter shows the Python icon; NSImage
            # cannot load the SVG, so use the 512px PNG. Under FluBNF.app's
            # host the Dock already shows the bundle's FluBNF.icns, which
            # the PNG would replace at launch.
            icon_png = (Path(__file__).resolve().parents[1]
                        / "app" / "ui" / "static" / "brand"
                        / "pybnf_icon_512.png")

            def _icon():
                try:
                    bid = AppKit.NSBundle.mainBundle().bundleIdentifier()
                    _trace(f"window: main bundle {bid}")
                    if bid == "edu.nau.flubnf":
                        return
                    if icon_png.is_file():
                        img = NSImage.alloc().initWithContentsOfFile_(
                            str(icon_png))
                        if img:
                            NSApplication.sharedApplication() \
                                .setApplicationIconImage_(img)
                except Exception:
                    pass
            AppHelper.callAfter(_icon)
            AppHelper.callAfter(_allow_pinch_zoom, window)
            threading.Thread(target=_bring_window_forward,
                             args=(AppKit, AppHelper.callAfter),
                             kwargs={"stop": closed}, daemon=True).start()
        except Exception:
            pass
    # macOS: a download saved over an existing file replaces it (the save
    # panel's Replace deletes nothing, and WebKit then drops the download:
    # flubnf/window_downloads.py). Done here rather than beside
    # ALLOW_DOWNLOADS: it imports pywebview's Cocoa module, which creates
    # the NSApplication, and so waits, as webview.start would, until the
    # predecessor is gone and the port is held.
    from flubnf import window_downloads
    _trace("window: save over an existing file: "
           + window_downloads.install(webview, trace=_trace))
    _trace("window: entering webview.start (main loop)")
    webview.start(_activate)
    # The window is gone: leave now. Every helper thread is a daemon, but
    # the interpreter's exit also waits on any thread a library left
    # running, and the user has closed the app, so nothing here is worth
    # a wait (a running fit is already lost with the server).
    _trace("window: closed; exiting")
    _exit_now(drop_pidfile, stop_server)


def _exit_now(*cleanups) -> None:
    """Run `cleanups`, flush the standard streams and end the process
    without waiting for other threads (os._exit): the exit after the
    window closes, which must be immediate."""
    import os
    import sys as _sys
    for fn in cleanups:
        try:
            fn()
        except Exception:
            pass
    for stream in (_sys.stdout, _sys.stderr):
        try:
            stream.flush()
        except Exception:
            pass
    os._exit(0)


@app.command("runner")
def runner_serve():
    """Work the student experiment queue on this computer, one job at a
    time, until stopped (the students' Mac Studio)."""
    from app.core import runner
    raise typer.Exit(runner.serve())


# ---------------------------------------------------------------------------
# The other command groups, one module each. Imported here, after `app`
# exists, so `flubnf.cli:app` carries them; the modules import only typer
# and rich at module level (the import-light rule above).
# ---------------------------------------------------------------------------
from .cli_bank import (  # noqa: F401
    bank_app,
    bank_build_cmd,
    bank_show_cmd,
    bank_verify_cmd,
)
from .cli_datasets import (  # noqa: F401
    dataset_app,
    dataset_delete_cmd,
    dataset_import_cmd,
    dataset_list_cmd,
    dataset_validate_cmd,
)
from .cli_doctor import doctor, engine_update, knobs
from .cli_retro import (  # noqa: F401
    GROUNDHOG_SEASONS,
    groundhog_app,
    groundhog_retro_cmd,
    retro_app,
    retro_cmd,
    retro_export_cmd,
    retro_import_cmd,
)
from .cli_sandbox import experiment_app, model_app, storage_cmd  # noqa: F401
from .cli_verify import (  # noqa: F401
    oracle_app,
    oracle_backfill_cmd,
    oracle_reproduce_cmd,
    site_app,
    site_build_cmd,
)

app.command()(doctor)
app.command("engine-update")(engine_update)
app.command()(knobs)
app.add_typer(retro_app, name="retro")
app.add_typer(groundhog_app, name="groundhog")
app.add_typer(bank_app, name="bank")
app.add_typer(oracle_app, name="oracle")
app.add_typer(site_app, name="site")
app.add_typer(dataset_app, name="dataset")
app.add_typer(model_app, name="model")
app.add_typer(experiment_app, name="experiment")
app.command("storage")(storage_cmd)


if __name__ == "__main__":
    app()
