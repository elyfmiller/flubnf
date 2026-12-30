"""SHIPPED (used by the FluBNF console, app/).

Machine-specific paths, resolved once: from the environment, else from the
install's record (.flubnf.env, or .flubnf.env.cmd on Windows, as the setup
scripts write it), else a conventional place.

Everything external that flubnf needs to run lives here so a new machine
configures the system by exporting a handful of variables (or editing a
`.env`-style shell profile) instead of patching source:

    FLUBNF_HUB        path to a clone of cdcepi/FluSight-forecast-hub
    FLUBNF_BNG        path to BioNetGen's BNG2.pl
    FLUBNF_ENGINE     which engine runs the fits: public (lanl/PyBNF's
                      job_type = lwf) is the default; private (the lab's
                      PyBNF fork, fit_type = pf) is the fallback, named
                      explicitly
    FLUBNF_PY_ENGINE_PUBLIC  python of the public engine's venv, kept apart
                      from the private one (engine-requirements.txt)
    FLUBNF_PY_ENGINE  python of the private engine's venv (pybnf + bngsim)
    FLUBNF_PYBNF      the private engine's checkout of the PyBNF fork,
                      which provides fit_type=pf

Defaults are conventional locations (~/GitHub on POSIX; see _checkout),
so a conventionally laid-out machine needs none.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def _windows() -> bool:
    """Is this Windows? A seam for tests: faking os.name would turn every
    later pathlib.Path into a WindowsPath."""
    return sys.platform.startswith("win")


def _home() -> Path:
    """Profile root for checkout defaults (%USERPROFILE% / $HOME), the root
    FluBNF.bat and setup.ps1 ($ProfileRoot) default to. setup.ps1 also
    searches both $HOME and %USERPROFILE%; a checkout under the other one is
    reached here only through the variable setup.ps1 records.

    A seam for tests: ntpath.expanduser ignores $HOME, so faking $HOME does
    not redirect this on Windows.
    """
    return Path("~").expanduser()


# --- the install's record -----------------------------------------------------
# setup.sh and setup_engine.sh write `export FLUBNF_HUB="..."`, the engines'
# paths and `export FLUBNF_ENGINE=<engine>` to .flubnf.env (FluBNF.command
# sources it on every open); setup.ps1 and FluBNF.bat write `set "NAME=..."`
# to .flubnf.env.cmd (FluBNF.bat calls it). Read here so a Terminal start
# (flubnf app, retro, doctor, experiment, runner) uses the engine and the
# folders the install records, as an open from the launcher does. A variable
# this process was started with comes first.

#: the record's file in the install's folder: sh's, then cmd's
ENV_FILE, ENV_FILE_WIN = ".flubnf.env", ".flubnf.env.cmd"
#: the paths a record may name (its engine is FLUBNF_ENGINE)
PATH_VARIABLES = ("FLUBNF_HUB", "FLUBNF_BNG", "FLUBNF_PY_ENGINE",
                  "FLUBNF_PY_ENGINE_PUBLIC", "FLUBNF_PYBNF")
_LINE = re.compile(r"\s*(?:export\s+)?(FLUBNF_[A-Z_]+)=(.*)")
#: cmd's line: `set "NAME=value"` as setup.ps1 writes it, `set NAME=value`
#: by hand, and either after a @ (cmd sets it all the same); group 1 is
#: the opening quote of the quoted form, group 3 the rest (_cmd_value)
_LINE_WIN = re.compile(r'\s*@?\s*set\s+("?)(FLUBNF_[A-Z_]+)=(.*)',
                       re.IGNORECASE)
#: A path's line, read more strictly than the engine's: one whole quoted
#: string or one bare word, from the line's start, with nothing after it but
#: a comment. Groups 2 to 4: in single quotes, in double quotes, bare.
_PATH_LINE = re.compile(
    r"""(?:export\s+)?(FLUBNF_[A-Z_]+)=
        (?: '([^']*)' | "([^"`\\]*)"
          | ((?:\$\{\w+\} | [^\s'"`\\;&|<>(){}*?\[\]])*) )
        (?:\s*;)?\s*(?:(?<=\s)\#.*)?""", re.VERBOSE)
#: the same for cmd: from the line's start (inside an `if (` it is indented)
_PATH_LINE_WIN = re.compile(r'@?set\s+("?)(FLUBNF_[A-Z_]+)=(.*)',
                            re.IGNORECASE)
#: a name a line may set or unset; $NAME, ${NAME} and %NAME% only read one
_NAME = re.compile(r"(?<![\w${%])FLUBNF_[A-Z_]+\b", re.IGNORECASE)
_COMMENT, _COMMENT_WIN = re.compile(r"\s*#"), re.compile(
    r"\s*@?\s*(?:rem\b|::)", re.IGNORECASE)
#: the install this module belongs to, whose record is read
INSTALL_ROOT = Path(__file__).resolve().parents[1]
#: (root, windows) -> (_record_lines, _record_paths), read once per process
_RECORD: dict = {}


def _sh_value(value: str) -> str:
    """What sh assigns from the text after `NAME=`: a quoted value whole,
    else up to a blank or a ; (a comment after it dropped)."""
    if value[:1] in ("'", '"'):
        end = value.find(value[0], 1)
        if end > 0:
            return value[1:end]
    return re.split(r"[\s;]", value, maxsplit=1)[0].strip("\"'")


def _cmd_value(quoted: bool, rest: str) -> str:
    """What cmd's set assigns from the text after `NAME=`: the line ends at
    an &, |, < or > outside double quotes (another command, or a
    redirection); in the quoted form the value runs to the last quote
    before that. The whole value, spaces inside it too: `private now` is
    no engine to FluBNF.bat, nor to setup.ps1, so none here either."""
    inq, cut = quoted, len(rest)
    for i, ch in enumerate(rest):
        if ch == '"':
            inq = not inq
        elif ch in "&|<>" and not inq:
            cut = i
            break
    seg = rest[:cut]
    if quoted:
        end = seg.rfind('"')
        if end >= 0:
            seg = seg[:end]
    return seg


def record_file(root) -> Path:
    """The record's file in `root`: .flubnf.env, or .flubnf.env.cmd on
    Windows."""
    return Path(root) / (ENV_FILE_WIN if _windows() else ENV_FILE)


def _record_text(f: Path, win: bool) -> str | None:
    """The record's text; None when it is not a regular file
    (FluBNF.command's `[ -f ]` skips one) or cannot be read. cmd's is in the
    OEM code page (setup.ps1's Get-OemEncoding), the other in UTF-8."""
    if not os.path.isfile(f):             # never a pipe's endless wait
        return None
    try:
        data = f.read_bytes()
    except OSError:
        return None
    if win:
        try:
            return data.decode("oem", errors="replace")
        except LookupError:               # no such codec off Windows (tests)
            pass
    return data.decode("utf-8", errors="replace")


def _record_lines(root) -> dict:
    """{name: the text its last line assigns}, the quotes still on it for
    sh. For cmd its value, double quotes dropped and the spaces around it
    trimmed, as FluBNF.bat compares it. Read from disk on every call."""
    win, out = _windows(), {}
    for ln in (_record_text(record_file(root), win) or "").splitlines():
        m = (_LINE_WIN if win else _LINE).fullmatch(ln)
        if m and win:
            out[m.group(2).upper()] = (_cmd_value(bool(m.group(1)), m.group(3))
                                       .replace('"', "").strip())
        elif m:
            out[m.group(1)] = m.group(2)
    return out


def _sh_path(m) -> str | None:
    """The path sh assigns in a _PATH_LINE match; None when it holds a
    variable that is not set here, or a $ of any other kind."""
    if m.group(2) is not None:                    # '...': as it stands
        return m.group(2)
    value = os.path.expandvars(m.group(3) or m.group(4) or "")
    return None if "$" in value else value


def _cmd_path(m) -> str | None:
    """The path cmd assigns in a _PATH_LINE_WIN match; None when it holds a
    %NAME% that is not set here, a %~dp0 or an escape. %% is one %."""
    text = _cmd_value(bool(m.group(1)), m.group(3)).replace('"', "").strip()
    if "^" in text or not re.fullmatch(r"(?:[^%]|%%|%[^%~]+%)*", text):
        return None
    names = [n for n in re.findall(r"%([^%]*)%", text) if n]
    if any(n not in os.environ for n in names):
        return None
    return re.sub(r"%([^%]*)%", lambda v: os.environ[v.group(1)]
                  if v.group(1) else "%", text)


def _record_paths(root) -> dict:
    """{path variable: the path its last line assigns}, None in place of one
    this process cannot be sure of: the line is not a _PATH_LINE (another
    command on it, a value in pieces, an `unset`), or its value needs a
    shell, or bytes of it did not decode."""
    win, out = _windows(), {}
    comment = _COMMENT_WIN if win else _COMMENT
    for ln in (_record_text(record_file(root), win) or "").splitlines():
        if comment.match(ln):
            continue
        m = (_PATH_LINE_WIN if win else _PATH_LINE).fullmatch(ln)
        if m is None:
            out.update((n.upper(), None) for n in _NAME.findall(ln))
            continue
        if win:                           # a second command may set another
            out.update((n.upper(), None) for n in _NAME.findall(m.group(3)))
        name = m.group(2 if win else 1).upper()
        value = _cmd_path(m) if win else _sh_path(m)
        out[name] = None if "\ufffd" in (value or "") else value
    return {k: v for k, v in out.items() if k in PATH_VARIABLES}


def recorded_engine_raw(root) -> str | None:
    """The value the last FLUBNF_ENGINE line of `root`'s record assigns,
    as sh (or cmd on Windows) assigns it; None when the record sets none or
    cannot be read."""
    value = _record_lines(root).get("FLUBNF_ENGINE")
    return value if value is None or _windows() else _sh_value(value)


def recorded_engine(root) -> str | None:
    """The engine `root`'s record selects (engine_name), or None when it
    records none. Read from disk on every call."""
    raw = recorded_engine_raw(root)
    return None if raw is None else engine_name(raw)


def _install_record() -> tuple:
    """INSTALL_ROOT's record (_record_lines, _record_paths), read once per
    process: a running console or retro never changes engine or folder
    because someone edited the record."""
    key = (str(INSTALL_ROOT), _windows())
    if key not in _RECORD:
        _RECORD[key] = _record_lines(INSTALL_ROOT), _record_paths(INSTALL_ROOT)
    return _RECORD[key]


def _install_record_raw() -> str | None:
    """The engine line's value in the install's record
    (recorded_engine_raw), read once per process."""
    value = _install_record()[0].get("FLUBNF_ENGINE")
    return value if value is None or _windows() else _sh_value(value)


def forget_record() -> None:
    """Drop the cached record, so the next read takes it from disk again
    (a seam for tests)."""
    _RECORD.clear()


def recorded_path(name: str) -> str:
    """The path the install's record gives `name`, as an open from the
    launcher would hold it; "" when it gives none, or none this process can
    be sure of (record_unread). $HOME, ${HOME} and %USERPROFILE% are filled
    in; a relative path is from the install's folder, where the launcher
    reads the record."""
    value = _install_record()[1].get(name)
    return str(INSTALL_ROOT / os.path.expanduser(value)) if value else ""


def record_unread() -> list:
    """The path variables the install's record sets in a way only its own
    shell can follow (_record_paths): the launcher uses them, this process
    does not. For doctor."""
    paths = _install_record()[1]
    return [k for k in PATH_VARIABLES if k in paths and paths[k] is None]


def named_path(env: str) -> str:
    """The path `env` names: this process's variable, else the install's
    record, else "" (the default place)."""
    return os.environ.get(env) or recorded_path(env)


def path_source(env: str) -> str:
    """Where named_path takes `env` from: "environment", the record's file
    name or "default"."""
    if os.environ.get(env):
        return "environment"
    return record_file(INSTALL_ROOT).name if recorded_path(env) else "default"


def _path(env: str, *fallbacks: str) -> Path:
    v = named_path(env)
    if v:
        return Path(v).expanduser()
    for f in fallbacks:
        p = Path(f).expanduser()
        if p.exists():
            return p
    return Path(fallbacks[0]).expanduser()


def _checkout(env: str, name: str) -> Path:
    """The folder `env` names (named_path), else where the checkout lives
    by default (_default_checkout)."""
    v = named_path(env)
    if v:
        return Path(v).expanduser()
    return _default_checkout(name)


def _default_checkout(name: str) -> Path:
    """Where a git checkout lives when neither a variable nor the install's
    record names it.

    POSIX: ~/GitHub/<name>, because macOS keeps FluBNF.app out of
    Documents (FluBNF.command moves an older checkout there). Windows:
    %LOCALAPPDATA%\\FluBNF\\<name>, because Controlled Folder Access
    (Defender), where enabled, blocks git.exe and python.exe from writing
    under Documents. Microsoft ships it off; %LOCALAPPDATA% works either
    way (never protected, does not roam). An existing checkout at the old
    Documents path still wins when the new one does not exist; nothing here
    moves a directory (docs/WINDOWS.md).
    """
    legacy = _home() / "Documents" / "GitHub" / name
    if not _windows():
        home = _home() / "GitHub" / name
        return legacy if legacy.exists() and not home.exists() else home
    if legacy.exists():
        return legacy
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else _home() / "AppData" / "Local"
    return base / "FluBNF" / name


HUB = _checkout("FLUBNF_HUB", "FluSight-forecast-hub")
ARCHIVE = HUB / "auxiliary-data/target-data-archive"
LOCATIONS = HUB / "auxiliary-data/locations.csv"
#: The hub folders FluBNF reads, in git's path form: the sparse clone that
#: setup.sh and setup.ps1 make holds these four (about 150 MB). Forecasts
#: read the first two; scoring and retrospectives also read the two
#: comparators' forecasts. setup.sh and setup.ps1 name the same list
#: (tests/test_first_run_sparse_hub.py).
HUB_DIRS = ("auxiliary-data", "target-data",
            "model-output/FluSight-baseline", "model-output/FluSight-ensemble")

def bng_platform_dirs(platform: str | None = None) -> tuple:
    """bionetgen's per-platform bundle folders, this platform's first (its
    run_network binary is the one that runs here); the others follow only
    as a last resort."""
    platform = sys.platform if platform is None else platform
    own = ("bng-mac" if platform == "darwin"
           else "bng-win" if platform.startswith(("win", "cygwin"))
           else "bng-linux")
    return (own,) + tuple(d for d in ("bng-mac", "bng-linux", "bng-win")
                          if d != own)


def _bng_candidates(platform: str | None = None):
    """BNG2.pl from `pip install bionetgen` in this app's .venv, this
    platform's layout first (Lib on Windows, lib/python3.N elsewhere), then
    the development host's anaconda. First existing path wins, so this
    platform's bundle leads; with none there, the first candidate is the
    path a message names, so it is one that can exist here."""
    minor = sys.version_info[1]
    here = Path(__file__).resolve().parents[1]
    dirs = bng_platform_dirs(platform)
    win = (sys.platform if platform is None else platform).startswith("win")
    for venv in (here / ".venv",):
        posix = venv / "lib" / f"python3.{minor}" / "site-packages"
        nt = venv / "Lib" / "site-packages"
        for sp in ((nt, posix) if win else (posix, nt)):
            for plat in dirs:
                yield str(sp / "bionetgen" / plat / "BNG2.pl")
    for plat in dirs:
        if plat != "bng-win":
            yield ("/opt/anaconda3/lib/python3.12/site-packages/bionetgen/"
                   f"{plat}/BNG2.pl")


BNG = _path(
    "FLUBNF_BNG",
    *_bng_candidates(),
    shutil.which("BNG2.pl") or "BNG2.pl",
)


def _engine_python_candidates(windows: bool | None = None) -> tuple:
    """Where the private engine venv's Python is looked for when
    FLUBNF_PY_ENGINE names none (named_path); the first that exists wins,
    and with none the first is the path messages name.

    macOS and Linux, as always: ~/.venvs/flubnf (the development host,
    where sealed results were made), then setup_engine.sh --private's
    ~/.venvs/flubnf-engine (the Scripts forms never exist there).

    Windows: the venv FluBNF.bat and setup.ps1 build first,
    %FLUBNF_ENGINE_VENV% when set, else ~/.venvs/flubnf-engine, then
    ~/.venvs/flubnf; the Scripts layout only, the one Windows has, so a
    message never names a bin/python there. `windows` is injectable for
    tests."""
    if not (_windows() if windows is None else windows):
        return ("~/.venvs/flubnf/bin/python",
                "~/.venvs/flubnf-engine/bin/python",
                "~/.venvs/flubnf/Scripts/python.exe",
                "~/.venvs/flubnf-engine/Scripts/python.exe")
    own = os.environ.get("FLUBNF_ENGINE_VENV", "").strip().rstrip("\\/")
    venvs = ([own] if own else []) + ["~/.venvs/flubnf-engine",
                                      "~/.venvs/flubnf"]
    return tuple(f"{v}/Scripts/python.exe" for v in venvs)


PY_ENGINE = _path("FLUBNF_PY_ENGINE", *_engine_python_candidates())


#: The two engines FLUBNF_ENGINE may name. Exactly private selects the
#: fallback; empty, public and any other value select the public engine
#: (engine_name).
ENGINES = ("private", "public")
#: the engine that runs when nothing names one: lanl/PyBNF's job_type = lwf
DEFAULT_ENGINE = "public"


def _engine_text(raw) -> str:
    """A FLUBNF_ENGINE value as every reader compares it: double quotes
    removed, surrounding whitespace trimmed, lowercased."""
    return str(raw or "").replace('"', "").strip().lower()


def engine_name(raw) -> str:
    """The engine a FLUBNF_ENGINE value selects: private for exactly
    `private` (after _engine_text), else public. Empty, public and any
    other value select the public engine; the launchers, setup.ps1 and
    doctor apply the same rule (an unknown value is reported, see
    engine_value_unknown)."""
    return "private" if _engine_text(raw) == "private" else "public"


def engine_value_unknown(raw) -> bool:
    """Whether a FLUBNF_ENGINE value names no engine: not empty, not
    public and not private. It selects the public engine all the same."""
    v = _engine_text(raw)
    return bool(v) and v not in ENGINES


def engine_choice() -> str:
    """Which engine runs the fits: "public" (lanl/PyBNF's job_type = lwf,
    from the venv engine-requirements.txt pins), the default, or "private"
    (the lab's PyBNF fork, fit_type = pf), the fallback.

    FLUBNF_ENGINE decides when it is set and not empty (read on every call,
    so a test or a launcher's export takes effect without a reload); else
    this install's record (.flubnf.env, or .flubnf.env.cmd on Windows),
    read once per process; else the public engine. Each value is read by
    engine_name: exactly private selects the fallback, anything else the
    public engine."""
    env = os.environ.get("FLUBNF_ENGINE", "")
    if _engine_text(env):
        return engine_name(env)
    raw = _install_record_raw()
    return DEFAULT_ENGINE if raw is None else engine_name(raw)


def engine_source() -> tuple:
    """(where, raw): where engine_choice took the engine from, and the
    value it read there. where is "environment", the record's file name
    (.flubnf.env or .flubnf.env.cmd) or "default" (raw None then). For
    doctor."""
    env = os.environ.get("FLUBNF_ENGINE", "")
    if _engine_text(env):
        return "environment", env
    raw = _install_record_raw()
    if raw is not None:
        return record_file(INSTALL_ROOT).name, raw
    return "default", None


def engine_public() -> bool:
    """Whether the public engine runs (engine_choice)."""
    return engine_choice() == "public"


def private_engine_installed() -> bool:
    """Whether the private engine, the fallback, is installed here: its
    venv's Python and the fork's pybnf/pf.py are files. Files only, no
    import, so it costs two stat calls."""
    try:
        return (Path(PY_ENGINE).is_file()
                and (Path(PYBNF) / "pybnf" / "pf.py").is_file())
    except OSError:
        return False


def _public_python_candidates(windows: bool | None = None) -> tuple:
    """Where the public engine's Python (the default engine's) is looked
    for when FLUBNF_PY_ENGINE_PUBLIC names none (named_path):
    setup_engine.sh's ~/.venvs/flubnf-public (its default route, or
    --public), FluBNF.bat's
    %LOCALAPPDATA%\\FluBNF\\venv-public. Never the private engine's venv,
    the fallback's: the two need different numpy, dask and Python.
    `windows` is injectable for tests."""
    if not (_windows() if windows is None else windows):
        return ("~/.venvs/flubnf-public/bin/python",)
    local = os.environ.get("LOCALAPPDATA")
    base = Path(local) if local else _home() / "AppData" / "Local"
    return (str(base / "FluBNF" / "venv-public" / "Scripts" / "python.exe"),)


def py_engine_public() -> Path:
    """The public engine venv's Python, FLUBNF_PY_ENGINE_PUBLIC first, then
    the install's record; read on every call, as engine_choice is."""
    return _path("FLUBNF_PY_ENGINE_PUBLIC", *_public_python_candidates())


PY_ENGINE_PUBLIC = py_engine_public()


def _holds_engine(p: Path) -> bool:
    """A git checkout or an unpacked archive: the test both launchers apply
    (FluBNF.bat, FluBNF.command), never the bare folder."""
    try:
        return (p / ".git").exists() or (p / "pybnf" / "pf.py").is_file()
    except OSError:
        return False


def _engine_search(names) -> list:
    """Every place a launcher looks for the engine, in its order:
    FluBNF.bat tries each name under Documents\\GitHub, then under
    %LOCALAPPDATA%\\FluBNF; FluBNF.command tries every name under ~/GitHub,
    then under ~/Documents/GitHub."""
    docs = _home() / "Documents" / "GitHub"
    if _windows():
        local = os.environ.get("LOCALAPPDATA")
        base = (Path(local) if local else _home() / "AppData" / "Local") \
            / "FluBNF"
        return [root / n for n in names for root in (docs, base)]
    return [root / n for root in (_home() / "GitHub", docs) for n in names]


def _first_checkout(env: str, *names: str) -> Path:
    """The engine folder: the one `env` names (named_path) when it holds an
    engine, else the first of several checkout names that holds one (roots
    as in _checkout), else `env`'s or the first name's default. The PyBNF
    fork is PyBNF-pf on the development host and PyBNF-Private (its repo
    name) elsewhere.

    A pin to a folder with no engine is passed over as the launchers pass
    it over: an older Windows setup recorded its default before anything
    was installed, and FluBNF.bat unpacks the lab's archive elsewhere, so
    `flubnf doctor` in a new window looked in an empty folder while fits
    ran from the real one."""
    pinned = _checkout(env, names[0]) if named_path(env) else None
    if pinned is not None and _holds_engine(pinned):
        return pinned
    for c in _engine_search(names):
        if _holds_engine(c):
            return c
    if pinned is not None:
        return pinned
    cands = [_default_checkout(n) for n in names]
    for c in cands:
        if c.exists():
            return c
    return cands[0]


PYBNF = _first_checkout("FLUBNF_PYBNF", "PyBNF-pf", "PyBNF-Private")


# --- Perl, and the environment BNG2.pl runs in -------------------------------
# BNG2.pl is a Perl program. On Windows the first perl on PATH can be one
# that cannot run it: the Unix-style perl of Git's optional Unix tools,
# MSYS2 or Cygwin splits paths on '/' only, so BNG2.pl's own modules are
# not found. And a Strawberry Perl installed after this process started
# (or after the Command Prompt it came from was opened) is not on its PATH.

#: perl path (normcase) -> what `perl -e "print $^O"` printed ('' when it
#: would not run): one subprocess per perl for the life of the process.
#: "unusable" is the first perl the last Windows search passed over, as
#: (path, $^O), or None: what perl_missing_message names.
_PERL = {"os": {}, "unusable": None}

#: the $^O probe's own subprocess.run, bound at import: a test that fakes
#: subprocess.run for BNG2.pl must not answer for perl as well (its
#: answer would be remembered for the session)
_probe = subprocess.run


def _registry_path_dirs() -> list:
    """The machine Path, then the user Path, as the registry holds them
    now, expanded: a process keeps the PATH it started with, and an
    installer writes the registry. [] off Windows or on any failure. A seam
    for tests."""
    try:
        import winreg
    except ImportError:
        return []
    out = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet"
                       r"\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                value, _ = winreg.QueryValueEx(k, "Path")
        except OSError:
            continue
        out += [os.path.expandvars(d) for d in str(value).split(";")]
    return out


#: FluBNF's own Perl on Windows: conda-forge's repack of Strawberry Perl,
#: which FluBNF.bat unpacks under %LOCALAPPDATA%\FluBNF\perl with no
#: administrator (scripts/windows/get_perl.py pins the same file)
OWN_PERL_PACKAGE = "perl-5.32.1.1-2_h57928b3_strawberry.tar.bz2"


def own_perl_dir() -> str | None:
    """The folder of FluBNF's own perl.exe, or None: complete only when
    FluBNF.bat's marker, written after every file was checked, names the
    pinned package."""
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        return None
    root = os.path.join(base, "FluBNF", "perl")
    try:
        with open(os.path.join(root, "flubnf-perl.ok"), encoding="ascii",
                  errors="replace") as f:
            ok = f.readline().strip() == OWN_PERL_PACKAGE
    except OSError:
        return None
    folder = os.path.join(root, "Library", "bin")
    return folder if ok and os.path.isfile(os.path.join(folder, "perl.exe")) \
        else None


def _perl_candidates():
    """Every perl.exe a Windows search may try, in order, each once:
    FluBNF's own (own_perl_dir), as FluBNF.bat checks it first; one per
    folder of this process's PATH, then of the registry's machine and
    user Path, then Strawberry Perl's default folders (the ones setup.ps1
    probes). A generator: the search stops at the first Windows perl, and
    the registry is read only when PATH has none."""
    def folders():
        own = own_perl_dir()
        if own:
            yield own
        for d in os.environ.get("PATH", "").split(os.pathsep):
            yield d
        yield from _registry_path_dirs()
        for base in (os.environ.get("SystemDrive"),
                     os.environ.get("ProgramFiles")):
            if base:
                yield os.path.join(base.rstrip("\\/") + os.sep, "Strawberry",
                                   "perl", "bin")
    seen = set()
    for d in folders():
        d = d.strip().strip('"')
        if not d:
            continue
        f = os.path.join(d, "perl.exe")
        key = os.path.normcase(os.path.abspath(f))
        if key not in seen and os.path.isfile(f):
            seen.add(key)
            yield f


def _perl_os(exe: str) -> str:
    """What `exe -e "print $^O"` prints: MSWin32 for a Windows perl,
    cygwin or msys for the Unix-style ones, '' when it does not run. Asked
    once per perl; a timeout (a first start under a virus scan) is not
    remembered, so the next search asks again."""
    key = os.path.normcase(os.path.abspath(exe))
    if key not in _PERL["os"]:
        try:
            r = _probe([exe, "-e", "print $^O"], capture_output=True,
                       text=True, errors="replace", timeout=30)
            said = r.stdout.strip() if r.returncode == 0 else ""
        except subprocess.TimeoutExpired:
            return ""
        except (OSError, subprocess.SubprocessError, ValueError):
            said = ""
        _PERL["os"][key] = said
    return _PERL["os"][key]


def _first_on(path_value: str, folder: str) -> str:
    """A PATH value with `folder` first (unchanged when it already is)."""
    parts = path_value.split(os.pathsep) if path_value else []
    if parts and (os.path.normcase(parts[0].strip().strip('"'))
                  == os.path.normcase(folder)):
        return path_value
    return os.pathsep.join([folder] + parts)


def resolve_perl(_platform: str | None = None) -> str | None:
    """The perl that runs BNG2.pl, or None.

    macOS and Linux: the first perl on PATH (shutil.which), as always.
    Windows: the first perl.exe whose $^O is MSWin32, looked for in
    FluBNF's own Perl (own_perl_dir), on this process's PATH, then on the
    machine and user Path the registry holds now, then in Strawberry
    Perl's default folders. Its folder is put first
    on this process's PATH, so a bare `perl` (the engine runs one, and
    every child inherits the PATH) is the same perl. The search runs at
    every call and costs one subprocess per perl ever seen, so a Perl
    installed while the console runs is found by the next fit with no
    restart. `_platform` is injectable for tests ("win32": the Windows
    search on any machine)."""
    if not (_platform == "win32" if _platform else _windows()):
        return shutil.which("perl")
    unusable = None
    for exe in _perl_candidates():
        said = _perl_os(exe)
        if said == "MSWin32":
            _PERL["unusable"] = None
            os.environ["PATH"] = _first_on(os.environ.get("PATH", ""),
                                           os.path.dirname(exe))
            return exe
        if unusable is None:
            unusable = (exe, said)
    _PERL["unusable"] = unusable
    return None


def perl_unusable() -> tuple | None:
    """(path, $^O) of the perl the last Windows search found and passed
    over because it is not a Windows perl, when that search found none
    that is; else None."""
    return _PERL["unusable"]


# Here, not in app/core/engines/pf.py (which re-exports both): bng_env needs
# them, and pf imports bng_env from this module.

def _short_path_win(path: str, _api=None):
    """The 8.3 short form of an EXISTING path via GetShortPathNameW (first
    call sizes the buffer), or None on any failure. `_api` is injectable so
    this is testable off Windows."""
    try:
        import ctypes
        if _api is None:
            _api = ctypes.windll.kernel32.GetShortPathNameW   # type: ignore[attr-defined]
        n = _api(path, None, 0)
        if not n:
            return None
        buf = ctypes.create_unicode_buffer(int(n))
        # ret >= n means the path changed between calls: buffer undefined
        ret = _api(path, buf, int(n))
        if not (0 < ret < int(n)):
            return None
        return buf.value or None
    except Exception:
        return None


def perl_path(p, _platform: str | None = None, _api=None,
              _codec: str = "mbcs") -> str | None:
    """`p` as Windows Perl can read it on its command line, or None.

    Strawberry perl.exe takes its arguments in the ANSI code page, so a
    path with letters outside it (Łukasz or 李明 on an English Windows)
    reaches Perl as other letters or '?' and BNG2.pl is never opened. The
    long form when it encodes (Python's mbcs codec refuses an unmappable
    letter), else its 8.3 short form when that encodes, else None. Other
    platforms: str(p). `_platform`, `_api` (GetShortPathNameW) and
    `_codec` are injectable for tests."""
    s = str(p)
    if (_platform or sys.platform) != "win32":
        return s
    try:
        s.encode(_codec)
        return s
    except UnicodeError:
        pass
    short = _short_path_win(s, _api)
    try:
        if short:
            short.encode(_codec)
            return short
    except UnicodeError:
        pass
    return None


def bng_env(bng=None, cwd=None, _platform: str | None = None, _api=None,
            _codec: str = "mbcs") -> dict | None:
    """The environment for a BNG2.pl run, and for an engine runner, which
    runs BNG2.pl itself: this process's, with BNGPATH set to the folder
    BNG2.pl really is in, and on Windows the resolved perl's folder first
    on PATH. None (inherit unchanged) when there is nothing to set.

    BNG2.pl takes its modules (Perl2) and run_network from $BNGPATH
    whenever the variable exists, with no fallback to its own folder, so a
    BNGPATH left by an earlier BioNetGen or PyBNF install (PyBNF's Windows
    docs say `setx BNGPATH ...`) kills every run at compile time once that
    folder is gone. BNGPATH outranks BioNetGenRoot in BNG2.pl and BNGUtils,
    so pinning it is enough. `bng` defaults to BNG; only an existing file
    is pinned (the bare "BNG2.pl" fallback names no folder). On macOS and
    Linux the resolved perl is PATH's own first one, so PATH is left as is.

    `cwd` is the folder BNG2.pl runs in. On Windows a pinned folder holding
    an apostrophe (C:\\Users\\O'Brien) is given relative to it when that
    path is free of quotes: BNG2.pl starts run_network.exe by its path
    under BNGPATH, unquoted when it has no space, and Cygwin's command-line
    parser reads the ' as an opening quote, so run_network gets no
    arguments.

    Windows Perl builds %ENV in the ANSI code page, as it reads its
    arguments, so a BNGPATH with letters outside it (Łukasz or 李明 on an
    English Windows) names a folder that does not exist and BNG2.pl dies
    before its banner, on a path no reinstall changes. Such a BNGPATH is
    given in its 8.3 short form when that fits (perl_path's rule); with
    none, the long one stays pinned, since the preflight refuses that
    folder anyway (perl_path is None) and a BNGPATH left by an earlier
    install must not decide instead. `_platform`, `_api` and `_codec` are
    injectable for tests, as for perl_path."""
    windows = _platform == "win32" if _platform else _windows()
    perl = resolve_perl(_platform) if windows else None   # may update PATH first
    b = str(BNG if bng is None else bng)
    env = None
    if os.path.isfile(b):
        real = os.path.dirname(os.path.realpath(b))
        root = real
        if cwd is not None and "'" in root and windows:
            try:
                rel = os.path.relpath(root, os.path.realpath(str(cwd)))
            except ValueError:                 # another drive: keep it whole
                rel = root
            if "'" not in rel and '"' not in rel:
                root = rel
        if windows and not root.isascii():
            try:
                root.encode(_codec)
            except UnicodeError:
                # the folder itself, as realpath gave it: a short form of
                # the relative one would be read from this process's cwd
                root = perl_path(real, "win32", _api, _codec) or root
        env = dict(os.environ, BNGPATH=root)
    if perl:
        env = dict(os.environ) if env is None else env
        env["PATH"] = _first_on(env.get("PATH", ""), os.path.dirname(perl))
        own = own_perl_dir()
        if own and (os.path.normcase(os.path.dirname(perl))
                    == os.path.normcase(own)):
            # another Perl's module folders or options would go in front
            for var in ("PERL5LIB", "PERLLIB", "PERL5OPT"):
                env.pop(var, None)
    return env


def check(verbose: bool = True) -> list:
    """Return missing externals (empty: this machine can run everything).
    Called by the console and setup.sh.

    The hub is tested by its DATA: a hand-made `git clone --sparse` is a
    valid checkout holding no vintages, and HUB.exists() then reported
    "ready". `auxiliary-data` holds both the archive and locations.csv.
    """
    hub_why = "FluSight hub clone (truth vintages, locations)"
    if HUB.exists():
        hub_why = ("FluSight hub data (truth vintages, locations): the clone "
                   "is present but its sparse checkout does not include the "
                   "data directories")
    # The fork is tested by its pf.py: without it the runner silently
    # imports the engine venv's stock PyBNF and every fit fails.
    pybnf_why = "PyBNF fork with fit_type=pf"
    if PYBNF.exists():
        pybnf_why = ("PyBNF fork with fit_type=pf: the checkout is present "
                     "but holds no pybnf/pf.py, so the fit runner would "
                     "import the stock PyBNF from the engine venv, which "
                     "has no particle filter, and every fit would fail")
    # not a variable: BNG2.pl needs perl, as the fit preflight finds it
    # (resolve_perl; on Windows a native one, such as Strawberry Perl)
    perl = resolve_perl()
    perl_why = "Perl interpreter on PATH (runs BNG2.pl at run preparation)"
    passed = perl_unusable() if perl is None else None
    if passed:
        perl_why = (f"a Windows Perl, FluBNF's own or Strawberry Perl (runs "
                    f"BNG2.pl at run preparation): {passed[0]} is not one")
    if engine_public():
        # the public engine is one venv; it needs no fork checkout
        engine_rows = (("FLUBNF_PY_ENGINE_PUBLIC", py_engine_public(),
                        "public engine venv python (lanl/PyBNF lwf + bngsim,"
                        " from engine-requirements.txt)"),)
    else:
        engine_rows = (
            ("FLUBNF_PY_ENGINE", PY_ENGINE, "engine venv python (pybnf + bngsim)"),
            ("FLUBNF_PYBNF", PYBNF / "pybnf" / "pf.py", pybnf_why))
    missing = []
    for name, p, why in (
        ("FLUBNF_HUB", HUB / "auxiliary-data", hub_why),
        ("FLUBNF_BNG", Path(BNG), "BioNetGen BNG2.pl (network generation)"),
        ("perl", Path(perl or "perl"), perl_why),
        *engine_rows,
    ):
        if not p.exists():
            missing.append((name, str(p), why))
            if verbose:
                print(f"  MISSING {name}: {p}  ({why})")
    return missing


def load_locations(path=None):
    """The locations table from the hub (or `path`, a run's copy of it), else
    the packaged copy, so UI pages do not 500 while the hub clone is missing
    or still fetching."""
    import pandas as pd
    packaged = Path(__file__).resolve().parent / "data/locations.csv"
    last = None
    for src in (path or LOCATIONS, packaged):
        try:
            return pd.read_csv(src, dtype=str)
        except Exception as e:
            last = e
    raise FileNotFoundError(
        f"no locations table: neither {path or LOCATIONS} nor {packaged} "
        "is readable"
    ) from last
