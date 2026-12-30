"""SHIPPED: the PF-SIHRS engine; writes pf.conf and runs the filter: PyBNF
`fit_type=pf` (the fork, the fallback) or, by default, lanl/PyBNF's
job_type = lwf through lwf.py.

Two-venv dispatch (rule 8): materialization and scoring run here, in the
analysis venv; the filter runs in the pybnf/bngsim venv (Python 3.11/3.12,
the engine's numpy ceiling) via runner script FILES in the workroot, never
stdin (macOS spawn kills stdin-launched pools, rule 4). The prepared cells
are sharded across several runners, as the retrospective path does.

Sections, in file order:
  constants       REPO, TEMPLATE / TEMPLATE_2S / TEMPLATE_NATG, DEFAULTS_BLOCK,
                  VARS_1S, VARS_2S
  runner          replace_file, RUNNER_COMMON (what both runners share),
                  _RUNNER (the shard script), _publish, runner_cmd
  preflight       conf_safe_path, perl_missing_message, perl_available,
                  bng_run_kwargs, bng_failure_text, engine_fix,
                  engine_available, engine_accepts,
                  engine_current, engine_update_hint, engine_stale_message,
                  read_anchor_notes, read_prepare_failures
  research knobs  continuation_for, seed_date_for, PF_KEYS_ALLOWED,
                  pf_key_lines, priors_for, initialization_for
  prepare         DATASET_REFUSED, LIBRARY_REFUSED, _named_model,
                  dataset_tag, _cell_files, _netgen_added, _copy_added,
                  _drop_copies, prepare
  execution       RunStopped, shard width and cost constants, resolve_width,
                  codegen_cache_dir, codegen_cache_problem,
                  codegen_cache_warning, codegen_holders_file,
                  runner_popen_kwargs, record_runner_pids,
                  shard_cells, cell_seconds, budget_seconds,
                  ceiling_seconds, stall_seconds, BudgetWatch,
                  budget_words, _stop_all,
                  TIMING_NAME, _write_timing, execute
  collect         _cell_statuses, _record_collect_failure, _save_cloud,
                  _read_trajectory, collect, _pool

The public engine, the default (flubnf.settings.engine_choice), runs the
same cells on lanl/PyBNF's job_type = lwf (app/core/engines/lwf.py): the
engine checks, runner_cmd, execute() and collect() hand over to it;
prepare() is the same for both engines. The fork's fit_type = pf runs them
with FLUBNF_ENGINE=private, the fallback.
"""
from __future__ import annotations

import errno
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

# --- constants: templates, defaults, fitted-variable boxes ------------------

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from app.core import horizons as hz
from flubnf.settings import PY_ENGINE as PY310, PYBNF as PYBNF_PF
# the one Perl resolver (pf.resolve_perl), kept beside the paths it finds;
# _short_path_win and perl_path (preflight) live there too: bng_env needs them
from flubnf.settings import (_short_path_win, bng_env, perl_path,
                             perl_unusable, resolve_perl)
TEMPLATE = REPO / "flubnf/templates/SIHRS_pop_min.bngl"   # H stays: verdict 2026-08-17
DEFAULTS_BLOCK = ("begin parameters\nReff__FREE 1.20\neps1__FREE 0.15\n"
                  "phi1__FREE 22.0\nmult__FREE 0.05\nr__FREE 8.0\n")
# RESEARCH spec.extra["variant"] == "2strain": A/B circuits + the NREVSS
# typed-positives binomial channel.
TEMPLATE_2S = REPO / "flubnf/templates/SIHRS_pop_2strain_min.bngl"
# RESEARCH spec.extra["variant"] == "natg": `min` plus exp(iota*(g_nat^-s - g_s))
# on beta(t), iota frozen a priori; no new dimension, so DEFAULTS_BLOCK and
# VARS_1S are reused verbatim. See flubnf/natgrowth.py.
TEMPLATE_NATG = REPO / "flubnf/templates/SIHRS_pop_natg.bngl"
DEFAULTS_2S = ("begin parameters\nReffA__FREE 1.20\nReffB__FREE 0.95\n"
               "eps1__FREE 0.15\nphi1A__FREE 22.0\nphi1B__FREE 30.0\n"
               "mult__FREE 0.05\nr__FREE 8.0\n")
VARS_1S = """uniform_var = Reff__FREE 0.6 2.5
uniform_var = eps1__FREE 0.0 1.0
uniform_var = phi1__FREE 0.0 52.0
loguniform_var = mult__FREE 0.002 1.0
loguniform_var = r__FREE 0.1 40.0
"""
VARS_2S = """loguniform_var = ReffA__FREE 0.6 2.5
loguniform_var = ReffB__FREE 0.3 2.5
uniform_var = eps1__FREE 0.0 1.0
uniform_var = phi1A__FREE 0.0 52.0
uniform_var = phi1B__FREE 0.0 52.0
loguniform_var = mult__FREE 0.002 1.0
loguniform_var = r__FREE 0.1 40.0
"""

# --- runner -----------------------------------------------------------------

#: How a replace that Windows refuses is tried again: replace_file here,
#: and the runners' own copy in RUNNER_COMMON.
REPLACE_TRIES, REPLACE_WAIT_S = 10, 0.05


def replace_file(tmp, path, tries: int = REPLACE_TRIES) -> None:
    """os.replace(tmp, path), tried again on PermissionError. On Windows
    MoveFileEx will not replace a file another process has open (a page's
    poll reading it, a virus scanner looking at the new file), and the
    holder lets go within milliseconds. The last refusal is raised, any
    other error at once; elsewhere the first try succeeds."""
    for left in range(tries - 1, -1, -1):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if not left:
                raise
            time.sleep(REPLACE_WAIT_S)


#: What both runners (_RUNNER below and retro.py's _RETRO_RUNNER) share,
#: pasted into each as {common}: replace_file's retry, and the status a
#: failed cell records. Plain text, not a format template: its braces are
#: single, and it is raw so the runner gets its backslashes as written.
RUNNER_COMMON = r'''
import os, sys, time


def _replace(tmp, path, tries=10):
    """os.replace, tried again while Windows refuses it (10 tries 50 ms
    apart, as the console's pf.replace_file): MoveFileEx will not replace
    a file another process has open, such as the Forecast page's progress
    poll reading it or a virus scanner looking at the new one."""
    for left in range(tries - 1, -1, -1):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if not left:
                raise
            time.sleep(0.05)


def _netgen_tail(d, chars=450):
    """(name, its last lines) of the engine's network-generation log in
    cell folder d, at most `chars` of it, or None when it wrote none."""
    for log in sorted((d / "out" / "Initialize").glob("*_gen_net.log")):
        try:
            lines = log.read_text(errors="replace").strip().splitlines()[-15:]
        except OSError:
            continue
        while len(lines) > 1 and len("\n".join(lines)) > chars:
            del lines[0]
        return str(log.relative_to(d)), "\n".join(lines)[-chars:]
    return None


def _failed(key, e, d):
    """The status a failed cell records, "FAIL: <reason>" cut at 600
    characters; the whole reason goes to stderr, the Sandbox's Engine
    messages fold. PybnfError keeps its sentence for people in .message
    (str() of it is a tuple of both messages). The engine's exit(1) after
    a failed network generation says only "1", and the path of the log
    that holds the reason went to stdout, which nobody reads, so the end
    of that log goes with it."""
    if isinstance(e, SystemExit):
        msg = (f"the engine stopped: {e.code}" if isinstance(e.code, str)
               else f"the engine stopped (exit code {e.code})")
        tail = _netgen_tail(d)
        if tail:
            msg += "; the end of {}:\n{}".format(*tail)
    else:
        msg = str(getattr(e, "message", None) or e) or type(e).__name__
    sys.stderr.write(f"{key} failed: {msg}\n")
    sys.stderr.flush()
    return ("FAIL: " + msg)[:600]
'''

#: One shard's runner (cf. retro.py::_RETRO_RUNNER), a FILE not stdin (rule 4).
#: It checks the halt flag BETWEEN cells and rewrites its status after EVERY
#: cell, so a shard that dies still reports what it finished. A cell that
#: fails, the engine's exit(1) included, is recorded and the next one runs.
_RUNNER = '''"""Auto-generated PF runner. Executes one shard's cells sequentially."""
import json, os, shutil, sys
import time as _t
sys.path.insert(0, {pybnf_path!r})
from pathlib import Path
{common}
cells = json.load(open({cells_json!r}))
out = {out_json!r}
halt = Path({halt_path!r})
results = {{}}
secs = {{}}                  # seconds per finished cell (execute's pf_timing.json)
_t0 = _t.time()


def _write(path, payload, tries=10):
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(payload, fh)
    _replace(tmp, path, tries)


def _publish(done):
    """Status and progress, written beside-then-replaced so a reader never
    sees half a file; True when the status was written. Neither write ends
    the runner: progress is best effort, and a status missed now is carried
    by the next one, since results only grows. The cells' seconds are best
    effort too."""
    try:
        _write(out + ".secs.prog", secs)
    except OSError:
        pass
    try:
        _write(out, results)
    except OSError as e:
        sys.stderr.write(f"status not written after {{done}} cell(s): "
                         f"{{e}}\\n")
        return False
    try:
        _write(out + ".prog", {{"done": done, "total": len(cells),
                               "t0": _t0, "now": _t.time()}})
    except OSError:
        pass
    return True


published = _publish(0)
for _i, c in enumerate(cells, 1):
    if halt.exists():
        break                     # stopped: this shard dispatches nothing more
    _tc = _t.monotonic()
    d = Path(c["dir"])
    shutil.rmtree(d / "out", ignore_errors=True)
    (d / "out" / "Results").mkdir(parents=True)
    cwd = os.getcwd(); os.chdir(d)
    try:
        from pybnf.parse import load_config
        from pybnf.pf import ParticleFilter
        ParticleFilter(load_config(str(d / "pf.conf"))).run(None)
        results[c["key"]] = "ok"
    except (Exception, SystemExit) as e:
        results[c["key"]] = _failed(c["key"], e, Path(cwd) / d)
    finally:
        os.chdir(cwd)
    secs[c["key"]] = round(_t.monotonic() - _tc, 3)
    published = _publish(_i)
if not published:
    # the status execute() merges must exist: tried for longer (2 s), then
    # written in place, which a reader's open handle does not block (a
    # reader that catches it half written skips it, as it skips a missing one)
    try:
        _write(out, results, tries=40)
    except OSError:
        with open(out, "w") as fh:
            json.dump(results, fh)
'''


def runner_cmd(runner) -> list:
    """The command that starts a runner script (retro's too) in the
    engine's Python. -W ignore::SyntaxWarning: the engine's source holds
    invalid escape sequences in its regular expressions, which Python 3.12
    and later report one by one as it compiles them. The first fit after
    an install compiles config.py and parse.py inside the runner, whose
    stderr is the Sandbox's Engine messages fold (every fit does where
    __pycache__ cannot be written). A runner compiles no student input as
    Python, so the warnings tell nobody anything. On the public engine,
    that venv's Python (lwf.runner_cmd)."""
    if _public():
        from app.core.engines import lwf
        return lwf.runner_cmd(runner)
    return [str(PY310), "-W", "ignore::SyntaxWarning", str(runner)]


# --- preflight: conf-safe paths, Perl, engine checks -------------------------
# PyBNF's conf grammar stops bng_command/output_dir at whitespace, so a path
# with a space (e.g. a Windows username) cannot be written at all: use the
# Windows 8.3 short form (_short_path_win, from settings), or refuse legibly
# at prepare().

def conf_safe_path(p, _platform: str | None = None) -> str:
    """`p` as pf.conf may carry it: unchanged when space-free, else the
    Windows 8.3 short form, else a RuntimeError (instead of a ParseException
    inside the engine venv mid-run). `_platform` is injectable for tests."""
    s = str(p)
    if " " not in s:
        return s
    if (_platform or sys.platform) == "win32":
        short = _short_path_win(s)
        if short and " " not in short:
            return short
    raise RuntimeError(
        f"PF configuration cannot express a path containing a space: {s!r}. "
        "PyBNF's conf grammar splits on whitespace, and no space-free (8.3) "
        "short form of this path is available. Move the FluBNF folder (and "
        "its workroot) to a path without spaces and rerun.")


def perl_missing_message(_platform: str | None = None) -> str:
    """Operator message for a machine with no Perl that can run BNG2.pl:
    BNG2.pl runs once per location at prepare, and without Perl Windows only
    says '[WinError 2]'. On Windows it names a perl that was found and
    passed over (settings.perl_unusable), and promises no restart, since
    resolve_perl looks again at every fit. `_platform` is injectable for
    tests and for Home's Setup card."""
    if (_platform or sys.platform) != 'win32':
        how = ("perl ships with macOS and every Linux distribution; add its "
               "directory to PATH or reinstall it")
        return ("Perl was not found on PATH. BioNetGen's BNG2.pl is a Perl "
                "program that generates each cell's reaction network at run "
                f"preparation, so no fit can start without it: {how}.")
    unusable = perl_unusable()
    if unusable:
        path, said = unusable
        what = (f"a Unix-style perl ($^O is {said}, as for the perl in "
                "Git's Unix tools, MSYS2 and Cygwin)" if said
                else "a perl that did not start when asked which system it "
                "runs on")
        return (f"The perl found here cannot run BNG2.pl. It is {path}, "
                f"{what}, and BioNetGen's BNG2.pl needs a Windows perl to "
                f"load its own modules, so no fit can start: {_WIN_PERL}; "
                "the next fit uses it ahead of that one, with no restart.")
    return ("Perl was not found on PATH. BioNetGen's BNG2.pl is a Perl "
            "program that generates each cell's reaction network at run "
            "preparation, so no fit can start without it: "
            f"{_WIN_PERL}; the next fit finds it, with no restart.")


#: how a Windows PC gets a Perl that runs BNG2.pl, first the way with no
#: administrator (FluBNF.bat's own Perl, under %LOCALAPPDATA%)
_WIN_PERL = ("close FluBNF and open FluBNF.bat again, which installs Perl "
             "for FluBNF (a 31 MB download, no administrator needed), or "
             "install Strawberry Perl (https://strawberryperl.com), which "
             "needs an administrator")


def perl_available() -> bool:
    """Whether a perl that can run BNG2.pl is here (resolve_perl: on
    Windows a native one, found off this process's PATH too)."""
    return resolve_perl() is not None


def bng_run_kwargs(env: dict | None = None,
                   _os_name: str | None = None) -> dict:
    """subprocess.run keywords for one of FluBNF's own BNG2.pl runs: its
    output as text, plus `env` when one is given.

    On Windows the text is read in the ANSI code page with any undecodable
    byte replaced: Perl prints the paths it holds (BNG2.pl's 'full command:
    <BNG root>\\bin\\run_network.exe' line) in that code page, and under
    FluBNF.bat's PYTHONUTF8=1 a strict UTF-8 read of a letter such as é
    fails inside subprocess's reader thread, leaving stdout None. macOS and
    Linux: text=True, as always. `_os_name` is injectable for tests."""
    if (_os_name or os.name) == "nt":
        import locale
        # the ANSI code page even under UTF-8 mode (Python 3.11+)
        enc = getattr(locale, "getencoding", lambda: "mbcs")()
        kw = {"encoding": enc, "errors": "replace"}
    else:
        kw = {"text": True}
    if env is not None:
        kw["env"] = env
    return kw


#: how much of a failed BNG2.pl run's output a message keeps
BNG_ERR_HEAD, BNG_ERR_TAIL, BNG_OUT_TAIL = 300, 800, 400

#: BNG2.pl's first line of output, printed once Perl has compiled it and
#: before it reads a model: a failed run without it never reached the
#: model, so the computer failed, not the model (bng_started)
BNG_BANNER = "BioNetGen version"


def bng_failure_text(r, sep: str = "\n") -> str:
    """What a failed BNG2.pl run said, for a person: stderr's first line,
    then the end of stderr, then the end of stdout, joined by `sep`.

    Perl names the cause on stderr's first line ("Can't locate BNGUtils.pm
    in @INC (... <a stale BNGPATH>/Perl2 ...)", "Can't open perl script"),
    BNG2.pl's ABORT and Perl's "BEGIN failed" end it, and stdout says how
    far BNG2.pl read the model. The head comes first because every later
    cut keeps the start: a prepare failure keeps 200 characters. When the
    end of stdout leaves out its banner line, the banner is kept before it:
    it says which BioNetGen ran, and that it reached the model."""
    err = str(getattr(r, "stderr", None) or "").strip()
    out = str(getattr(r, "stdout", None) or "").strip()
    parts = []
    if err:
        first, _, rest = err.partition("\n")
        parts.append(first.strip()[:BNG_ERR_HEAD])
        rest = rest.strip()
        if rest:
            parts.append(("... " if len(rest) > BNG_ERR_TAIL else "")
                         + rest[-BNG_ERR_TAIL:])
    if out:
        if len(out) > BNG_OUT_TAIL:
            banner = out.partition("\n")[0].strip()
            if banner.startswith(BNG_BANNER):
                parts.append(banner)
        parts.append(("... " if len(out) > BNG_OUT_TAIL else "")
                     + out[-BNG_OUT_TAIL:])
    return sep.join(parts) or "BNG2.pl printed nothing"


def bng_said_why(said: str) -> str:
    """BNG2.pl's own account of what stopped it, from `said` (its output,
    or bng_failure_text of the run): the ERROR line, else the ABORT line,
    each with the "at line N" that follows it as "(line N)"; else the last
    line. '' when it said nothing."""
    lines = [l.strip() for l in str(said or "").splitlines() if l.strip()]

    def with_line(i: int, tag: str) -> str:
        why = lines[i][len(tag):].strip()
        at = (re.match(r"at line (\d+)\b", lines[i + 1])
              if i + 1 < len(lines) else None)
        return why + (f" (line {at.group(1)})" if at else "")

    for tag in ("ERROR:", "ABORT:"):
        for i, line in enumerate(lines):
            if line.startswith(tag):
                return with_line(i, tag)
    return lines[-1] if lines else ""


def bng_could_not(what: str, r) -> str:
    """The refusal for a BNG2.pl run that did not `what` ("generate the
    network"): its own reason on the first line, which a notice shows,
    then everything it said (bng_failure_text), which the notice's tip
    holds (sandbox.split_reason)."""
    said = bng_failure_text(r)
    why = bng_said_why(said)
    head = f"BNG2.pl could not {what}" + (f": {why}" if why else ".")
    return f"{head}\n{said}"


def bng_started(said) -> bool:
    """Whether a BNG2.pl run got as far as the model: its banner is in
    `said` (its stdout, or bng_failure_text of the run). Without it Perl
    stopped first (a module it cannot find, a script it cannot open, a
    perl that cannot run), which no edit of the model fixes."""
    return BNG_BANNER in str(said or "")


def _bng_named_by() -> tuple:
    """What names the BNG2.pl in use, and how to stop it: this process's
    FLUBNF_BNG, or its line in the install's record; ("", "") for the one
    FluBNF found."""
    from flubnf import settings
    src = settings.path_source("FLUBNF_BNG")
    return {"default": ("", ""),
            "environment": ("FLUBNF_BNG", "remove the variable")}.get(
        src, (f"FLUBNF_BNG in {src}", "delete that line"))


def bng_missing_message(bng, _platform: str | None = None) -> str:
    """Operator message for a BNG2.pl that is not where FluBNF looks: every
    run generates its network with it, so no fit can start. FLUBNF_BNG,
    when set (_bng_named_by), decides the path, so it is named instead of
    the install. The
    console's own Python installs BioNetGen (sys.executable: its .venv on
    a student's machine). `_platform` is injectable for tests."""
    named, drop = _bng_named_by()
    if named:
        how = (f"{named} names that path: point it at BioNetGen's "
               f"BNG2.pl, or {drop} to use the BioNetGen in FluBNF's .venv")
    elif (_platform or sys.platform) == "win32":
        how = ("open FluBNF.bat again, which installs BioNetGen when BNG2.pl "
               "is missing, or run "
               f'"{sys.executable}" -m pip install bionetgen in Command Prompt')
    else:
        how = (f"install it with {sys.executable} -m pip install bionetgen "
               "(the console's own Python), or point FLUBNF_BNG at a BNG2.pl")
    return (f"BioNetGen's BNG2.pl is not at {bng}, so no fit can start: "
            f"every run generates its network with it. To fix it, {how}.")


def bng_broken_message(said: str, _platform: str | None = None) -> str:
    """Operator message for a BNG2.pl that is there but does not start
    (`perl BNG2.pl -v`, or a run that never printed its banner): `said` is
    what Perl said, its first line first. Not the model: no edit of it
    helps. FluBNF already runs it with a Windows perl and BNGPATH pinned to
    its own folder (settings.resolve_perl, bng_env), so what is left is a
    damaged BioNetGen, reinstalled by the console's own Python, or the
    FLUBNF_BNG that names it. The reinstall is --no-deps: BNG2.pl's start
    needs only bionetgen's own files and Perl, and without it pip
    reinstalls numpy, pandas and the rest, which on Windows stops at
    "Access is denied" on a .pyd the running console has loaded.
    `_platform` is injectable for tests."""
    first = (str(said or "").strip().partition("\n")[0].strip()
             [:BNG_ERR_HEAD].rstrip("."))
    named, drop = _bng_named_by()
    if named:
        how = (f"{named} names this BNG2.pl: point it at a working "
               f"BioNetGen, or {drop} to use the one in FluBNF's .venv")
    elif (_platform or sys.platform) == "win32":
        how = ("reinstall BioNetGen: in Command Prompt run "
               f'"{sys.executable}" -m pip install --force-reinstall '
               "--no-deps bionetgen, then try again")
    else:
        how = (f"reinstall BioNetGen with {sys.executable} -m pip install "
               "--force-reinstall --no-deps bionetgen, then try again")
    return ("BioNetGen's BNG2.pl does not start on this computer, so no "
            "network can be generated and no fit can start. This is the "
            f"computer, not the model. Perl said: {first or 'nothing'}. "
            f"To fix it, {how}.")


#: The file that provides fit_type = pf (stock PyBNF from PyPI lacks it).
PF_MODULE = "pybnf/pf.py"

def engine_fix(_platform: str | None = None) -> str:
    """The remedy for a missing or half-installed engine, shared by the
    console message and the doctor's hint: this machine's archive route
    (engine_build.archive_step; Windows has no setup_engine.sh), or
    FLUBNF_PYBNF."""
    from app.core import engine_build as _eb
    try:
        checkout = (Path(PYBNF_PF) / ".git").exists()
    except OSError:
        checkout = False
    if checkout:
        # no launcher unpacks an archive over a git checkout
        return _eb.checkout_steps(PYBNF_PF, platform=_platform)
    return (f"To install it, {_eb.archive_step(_platform)}, or point "
            "FLUBNF_PYBNF at the unpacked engine.")


def _public() -> bool:
    """Whether the public engine runs (lwf.py; settings.engine_choice: the
    default, unless FLUBNF_ENGINE=private)."""
    from flubnf.settings import engine_public
    return engine_public()


def engine_missing_message(_platform: str | None = None) -> str:
    """Operator message for a fork path without pybnf/pf.py. The runner would
    silently import the engine venv's stock PyBNF (no filter) and every cell
    would fail late with an opaque config error. The remedy comes before the
    reason because the ledger's error field keeps only a prefix. On the
    public engine: its venv is missing (lwf.engine_missing_message)."""
    if _public():
        from app.core.engines import lwf
        return lwf.engine_missing_message(_platform)
    p = Path(PYBNF_PF)
    if not p.is_dir():
        found = ("there is no such directory" if not p.exists()
                 else "that path is a file, not a directory")
    elif not os.access(p, os.R_OK | os.X_OK):
        found = "the directory cannot be read"
    else:
        found = f"the directory is there but holds no {PF_MODULE}"
    return (f"The PyBNF fork at {p} does not provide fit_type = pf: "
            f"{found}. {engine_fix(_platform)} Without {PF_MODULE} the fit "
            "runner imports the stock PyBNF in the engine venv instead, which "
            "has no particle filter, so every fit fails.")


def engine_available() -> bool:
    """Whether the fork path holds PF_MODULE (the directory merely existing
    proves nothing: half-unpacked archive, wrong FLUBNF_PYBNF, ...). On the
    public engine: whether its venv's Python is there."""
    if _public():
        from app.core.engines import lwf
        return lwf.engine_available()
    return (Path(PYBNF_PF) / PF_MODULE).is_file()


#: Keys this console writes that older engines' parsers refuse (an unknown
#: key fails every cell late). The engine's parser source is the contract.
CONF_KEYS_REQUIRED = ("pf_particles", "pf_forecast_intervals", "pf_start_time",
                      "pf_bounds", "pf_seed")
PARSE_MODULE = "pybnf/parse.py"


def engine_accepts(key: str) -> bool:
    """Whether the fork's parser lists a configuration key."""
    try:
        text = (Path(PYBNF_PF) / PARSE_MODULE).read_text(encoding="utf-8")
    except OSError:
        return False
    return ("'%s'" % key) in text


def engine_missing_keys() -> tuple:
    """The keys this console writes that the fork does not accept."""
    return tuple(k for k in CONF_KEYS_REQUIRED if not engine_accepts(k))


def engine_current() -> bool:
    """Whether the fork accepts every key this console writes. On the
    public engine: whether its venv holds engine-requirements.txt's build
    (lwf.lock_check)."""
    if _public():
        from app.core.engines import lwf
        return lwf.engine_current()
    return not engine_missing_keys()


#: The engine's per-algorithm key sets (Configuration.check_unused_params):
#: what the filter READS, where the parser's lists say what it accepts.
CONFIG_MODULE = "pybnf/config.py"

#: `pf_sampling_interval = 1` lets an engine fit a ONE-ROW .exp (a season's
#: first week). Only the upstream PR trees (a827e2f8 on) know the key; the
#: production engine (feature/particle-filter, 2fdadee0) refuses it, so it is
#: written only when the installed source accepts it; the cell records whether.
SAMPLING_INTERVAL_KEY = "pf_sampling_interval"


def engine_accepts_pf_key(key: str) -> bool:
    """Whether the fork both parses `key` (pybnf/parse.py) and lists it among
    the pf keys (pybnf/config.py); engine_accepts asks the grammar alone."""
    if not engine_accepts(key):
        return False
    try:
        text = (Path(PYBNF_PF) / CONFIG_MODULE).read_text(encoding="utf-8")
    except OSError:
        return False
    return ("'%s'" % key) in text


def sampling_interval_line() -> str:
    """The conf line `pf_sampling_interval = 1`, or nothing, by the
    installed private engine's own source. Nothing on the public engine:
    its translation writes one data row per week whatever the fork on disk
    accepts (lwf.translate_cell), so pf.conf does not depend on whether a
    private checkout sits on disk."""
    if _public():
        return ""
    return (f"{SAMPLING_INTERVAL_KEY} = 1\n"
            if engine_accepts_pf_key(SAMPLING_INTERVAL_KEY) else "")


def engine_update_hint(_platform: str | None = None) -> str:
    """How to bring an older engine up to the production build, in this
    machine's words: a git checkout by git (a newer archive does not replace
    one), an unpacked copy by the newer archive. Shared by the stale-engine
    message and the doctor's hint."""
    from app.core import engine_build as _eb
    p = Path(PYBNF_PF)
    try:
        checkout = (p / ".git").exists()
    except OSError:
        checkout = False
    if checkout:
        return _eb.checkout_steps(p, platform=_platform)
    return (f"To replace it, {_eb.archive_step(_platform)}: a newer archive "
            "replaces the older copy.")


def engine_stale_message(_platform: str | None = None) -> str:
    """Operator message for an engine older than the console, named once at
    prepare instead of once per cell. On the public engine: its venv does
    not match the lock."""
    if _public():
        from app.core.engines import lwf
        return lwf.engine_stale_message(_platform)
    p = Path(PYBNF_PF)
    missing = ", ".join(engine_missing_keys())
    stamp = ""
    try:
        v = (p / "VERSION").read_text(encoding="utf-8").strip().splitlines()[0]
        stamp = f" Its version stamp is '{v}'."
    except (OSError, IndexError, UnicodeDecodeError):
        pass
    return (f"The PyBNF fork at {p} is older than this console: its parser "
            f"does not accept {missing}, which every fit configuration the "
            f"console writes carries, so every fit would fail.{stamp} "
            f"{engine_update_hint(_platform)}")


#: Prepare-stage failures keyed by location tag (no _r suffix, so never a
#: cell key). execute() and retro.run_week fold them in, so a state the
#: vintage cannot resolve costs that state, not the run.
PREPARE_FAILURES_NAME = "pf_prepare_failures.json"


#: location -> note, written by prepare() only for a location whose fit
#: origin unreported newest weeks moved back (or that abstained for it)
ANCHOR_NOTES_NAME = "pf_anchor_notes.json"


def _read_dict(path: Path) -> dict:
    """A JSON object file; {} if absent, unreadable or not an object."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def read_anchor_notes(workroot: Path) -> dict:
    """prepare()'s anchor notes for a workroot; {} if absent/unreadable."""
    return _read_dict(Path(workroot) / ANCHOR_NOTES_NAME)


def read_prepare_failures(workroot: Path) -> dict:
    """The prepare-stage failures for a workroot; {} if absent/unreadable."""
    return _read_dict(Path(workroot) / PREPARE_FAILURES_NAME)


# --- research knobs (spec.extra; none set on the shipped path) ---------------
# model (a library reference, _named_model), variant (2strain|natg), iota,
# fit_i0, seed_denominator, anchor_asof, reporting, neff_cap, pf_keys,
# prior_ranges, initialization, seed_anchor, seed_salt, continue_states,
# save_states. All are read by prepare() or the helpers below.

#: A cell's saved/continued particle cloud; outside out/, which runners clear.
CLOUD_NAME = "cloud.npz"
#: collect() records here a cell asked to save a cloud that had none.
STATE_MISSING_NAME = "pf_state_missing.json"


def continuation_for(spec, cell_dir: Path, key: str) -> dict | None:
    """The cell's cloud paths under the swarm-carry keys; None when neither
    is set (an ordinary pf.conf is unchanged).

      continue_states  dir of <key>.npz clouds. Present: pf_continue = 1;
                       absent: fresh start, recorded as continued_from None
                       in cells.json (never a silent fallback).
      save_states      dir collect() copies the ending cloud into.

    The engine overwrites its one pf_state_file, so the source cloud is
    copied into the cell first and the ledger's copy is never touched.
    """
    ex = spec.extra or {}
    if not ex.get("continue_states") and not ex.get("save_states"):
        return None
    state = Path(cell_dir) / CLOUD_NAME
    src = None
    if ex.get("continue_states"):
        cand = Path(ex["continue_states"]) / f"{key}.npz"
        if cand.is_file():
            shutil.copy2(cand, state)
            src = str(cand)
    dest = (str(Path(ex["save_states"]) / f"{key}.npz")
            if ex.get("save_states") else None)
    return {"state_file": str(state), "continued_from": src,
            "save_state_to": dest}


def seed_date_for(spec) -> str:
    """The date the cell seed is keyed on. forecast_date (the sealed default)
    makes every as-of week its own draw. season_start (swarm-carry research)
    shares draws across a season's weeks under the engine's per-week streams
    (PyBNF-pf f09eeb9b), so a continued run is bit-identical to the refit."""
    anchor = str((spec.extra or {}).get("seed_anchor", "forecast_date"))
    # seed_salt: extra draws for a seed-spread measurement, folded into the
    # date key (recorded in cells.json via seed_date).
    salt = str((spec.extra or {}).get("seed_salt", "") or "")
    if anchor == "forecast_date":
        return spec.forecast_date + (f"#{salt}" if salt else "")
    if anchor == "season_start":
        return spec.season_start + (f"#{salt}" if salt else "")
    raise ValueError("seed_anchor must be forecast_date or season_start, "
                     f"not {anchor!r}")


#: Engine keys spec.extra["pf_keys"] may set, with the engine's own ranges;
#: anything else is refused so a typo cannot become an ignored conf line.
PF_KEYS_ALLOWED = {"pf_shrink": lambda v: float(v) in (0.0, 1.0),
                   "pf_forecast_jitter": lambda v: 0.0 <= float(v) < 1.0,
                   "pf_resample_threshold": lambda v: 0.0 < float(v) <= 1.0}


def pf_key_lines(spec) -> str:
    """Validated conf lines from spec.extra["pf_keys"]; empty normally."""
    keys = (spec.extra or {}).get("pf_keys") or {}
    out = []
    for k, v in keys.items():
        if k not in PF_KEYS_ALLOWED:
            raise ValueError(f"pf_keys: {k!r} is not a key the console may set "
                             f"(allowed: {', '.join(sorted(PF_KEYS_ALLOWED))})")
        if not PF_KEYS_ALLOWED[k](v):
            raise ValueError(f"pf_keys: {k} = {v!r} is out of the engine's range")
        out.append(f"{k} = {float(v):g}")
    return ("\n".join(out) + "\n") if out else ""


def priors_for(spec, two_strain: bool = False) -> str:
    """The prior block, with any ranges spec.extra["prior_ranges"] widens or
    narrows: {"r__FREE": [0.1, 200]} rewrites that parameter's line and
    keeps its distribution type. A name not in the block is refused."""
    block = VARS_2S if two_strain else VARS_1S
    ranges = (spec.extra or {}).get("prior_ranges") or {}
    if not ranges:
        return block
    lines = block.splitlines()
    for name, (lo, hi) in ranges.items():
        hit = [i for i, l in enumerate(lines) if l.split("=")[-1].split()[0] == name]
        if len(hit) != 1:
            raise ValueError(f"prior_ranges: {name!r} is not a fitted parameter "
                             "of this template")
        kind = lines[hit[0]].split("=")[0].strip()
        if not (0 <= float(lo) < float(hi)) or (kind == "loguniform_var" and float(lo) <= 0):
            raise ValueError(f"prior_ranges: {name} [{lo}, {hi}] is not a valid "
                             f"{kind} range")
        lines[hit[0]] = f"{kind} = {name} {float(lo):g} {float(hi):g}"
    return "\n".join(lines) + "\n"


def initialization_for(spec) -> str:
    """The engine's initialization key: rand (every recorded number) unless
    spec.extra names lh (PyBNF's own default, Latin hypercube)."""
    init = str((spec.extra or {}).get("initialization", "rand") or "rand")
    if init not in ("rand", "lh"):
        raise ValueError(f"initialization must be rand or lh, not {init!r}")
    return init


# --- prepare ------------------------------------------------------------------

#: spec.extra keys refused on a custom dataset: each reads hub-only data
#: (national growth, NREVSS typing, FluSight completeness, a hub vintage)
DATASET_REFUSED = ("variant", "reporting", "anchor_asof")

#: research keys refused beside a library model (spec.extra["model"] =
#: name@version): each edits the shipped template or its prior block, or
#: feeds a shipped variant, and a library model has none of them
LIBRARY_REFUSED = ("fit_i0", "prior_ranges", "iota", "neff_cap")


def _named_model(extra: dict) -> tuple:
    """(variant, library model) for a run that names its model by
    reference (spec.extra["model"], app/core/library.py), resolved here
    once per prepare, so hashed and checked again. A shipped name gives
    its variant, read from its placeholders ({{A0SHARE}} the two-strain
    model, {{GAPEXPR}} natg, neither the shipped SIHRS), and None: the
    code below writes its cells as for extra["variant"]. A library version
    gives None and {"model.bngl": its verified stored text, "cum": its
    cumulative output, "priors": its prior lines}, the last two re-parsed
    and written again by library.replay_conf; its folder is not read
    again. Refusal for what resolve refuses; ValueError beside a variant,
    for a shipped feed model on a custom dataset, or for a LIBRARY_REFUSED
    key."""
    from app.core import library          # library imports pf at its top
    ref = extra["model"]
    if extra.get("variant"):
        raise ValueError(f"model {ref!r} and variant {extra['variant']!r} "
                         "both name the model; give the model only")
    r = library.resolve(ref)
    if r["shipped"]:
        t = library.tokens(r["files"]["model.bngl"])
        variant = ("2strain" if "{{A0SHARE}}" in t
                   else "natg" if "{{GAPEXPR}}" in t else None)
        if variant and extra.get("dataset"):
            raise ValueError(f"{r['ref']} reads NREVSS or the national growth "
                             "gap, hub data, and cannot run on a custom "
                             "dataset; sihrs can")
        return variant, None
    bad = [k for k in LIBRARY_REFUSED if extra.get(k)]
    if bad:
        raise ValueError(f"{', '.join(bad)}: these change the shipped "
                         f"template or its priors, and {r['ref']} is a library "
                         "model; write the change into the model instead")
    cum, priors = library.replay_conf(r["files"])
    return None, {"model.bngl": r["files"]["model.bngl"], "cum": cum,
                  "priors": priors}


def _hub_tag(loc: str) -> str:
    """A hub location's cell-directory and BNGL-suffix stem (unchanged)."""
    return loc.replace(' ', '_')


def dataset_tag(loc: str) -> str:
    """A dataset group's stem (datasets.pf_stem): letters, digits and '_'
    only (a national group may be spelled 'US (national)'), plus a short
    digest for a name with non-ASCII letters. A dataset's group names are
    unique after that stem and casefold (datasets._norm_name), so stems
    are."""
    from app.core.datasets import pf_stem
    return pf_stem(loc)


def _cell_files(d: Path) -> dict | None:
    """{name: bytes} of every entry in cell folder d, before its BNG2.pl
    check; None when one is not a plain file, or when the folder or a file
    in it cannot be read (an OSError: BNG2.pl then runs, as it always did
    before the copy). Two replicates of a location write the same model
    and data, so these match."""
    out = {}
    try:
        for p in d.iterdir():
            if p.is_symlink() or not p.is_file():
                return None
            out[p.name] = p.read_bytes()
    except OSError:
        return None
    return out


def _netgen_added(d: Path, before: dict | None) -> tuple | None:
    """(before, the names BNG2.pl added, d) for replicate 0's folder d, so
    a later replicate with the same files can copy what BNG2.pl wrote;
    None when that cannot be done safely: a folder that held more than
    plain files, or one whose files BNG2.pl changed."""
    after = _cell_files(d)
    if before is None or after is None:
        return None
    if any(after.get(n) != b for n, b in before.items()):
        return None
    return before, sorted(set(after) - set(before)), d


#: the suffix of a copy on its way into a later replicate's folder
_COPY_PART = ".netgen-part"


def _copy_added(r0: tuple, d: Path) -> bool:
    """Copy what BNG2.pl added to replicate 0's folder (r0, _netgen_added's)
    into the later replicate's folder d. True when every file arrived
    whole. On any OSError (a file held open by a virus scanner, a full
    disk, replicate 0's folder gone) False, with every copy made here
    removed again as far as it can be, so the caller runs BNG2.pl in d,
    as it always did before the copy.

    m.net goes last, through a temporary name and one rename, so d holds an
    m.net only when every copy is whole: a BNG2.pl that then fails is still
    seen to fail (prepare's check is that m.net exists)."""
    names = sorted(r0[1], key=lambda n: n == "m.net")     # m.net last
    made = []
    try:
        for name in names:
            if name == "m.net":
                part = d / (name + _COPY_PART)
                made.append(part)
                shutil.copy2(r0[2] / name, part)
                made.append(d / name)
                os.replace(part, d / name)
            else:
                made.append(d / name)
                shutil.copy2(r0[2] / name, d / name)
        return True
    except OSError:
        for p in made:
            try:
                p.unlink()
            except OSError:
                pass
        return False


def _drop_copies(r0: tuple, d: Path, mine: dict, part_only: bool = False
                 ) -> None:
    """Remove from the later replicate's folder d what a _copy_added that
    returned False may have left when its own removal failed too (a file
    the scanner still held): the names BNG2.pl added to replicate 0's
    folder, which d did not hold before the copy (`mine`, d's files then,
    equal replicate 0's before its BNG2.pl), and m.net's part file. So
    BNG2.pl runs in the folder it ran in before the copy existed, and the
    run's folder holds the files a BNG2.pl-everywhere run gives (review 3
    of #93, re-check R7). `part_only`: the part file alone, once BNG2.pl
    has written its own files under the other names. As far as it can:
    an OSError leaves that file where it is (nothing reads either)."""
    part = "m.net" + _COPY_PART
    names = [part] if part_only else list(r0[1]) + [part]
    for name in names:
        if name in mine:
            continue
        try:
            (d / name).unlink()
        except OSError:
            pass


def bng_file(path) -> str:
    """BNG2.pl as the engine's conf names it: the file itself where `path` is
    a link to it with no modules beside it (conda puts one on PATH), since
    PyBNF looks for BioNetGen's Perl2 folder beside the path it is given;
    else `path` as it is."""
    linked = os.path.islink(path) and not (Path(path).parent / "Perl2").is_dir()
    return os.path.realpath(path) if linked else str(path)


def prepare(spec, workroot: Path) -> list:
    """Materialize model+net+exp+conf for every (location, replicate) cell.

    BNG2.pl's network check runs once per location, for replicate 0; the
    other replicates hold the same model and data, so they get copies of
    the files it wrote there (a replicate whose files differ runs it too).

    Failures are contained PER LOCATION (e.g. resolve_state refusing an
    all-NaN tail during a reporting pause) and recorded in
    pf_prepare_failures.json in execute()'s FAIL-string shape. A run where
    every location fails still raises; a single-location run re-raises its
    one error verbatim."""
    from flubnf.sihrs_fit import (materialize_model, pin_from, resolve_state,
                                  seed_stage,
                                  write_exp)
    from flubnf.settings import BNG
    from app.core.data import (LOCATIONS, spec_locations, spec_source,
                               vintage_path)
    from app.core.runs import derive_seed

    # Run-level preflight, once, before any location. The workroot is
    # resolved (the engine subprocess has another cwd) and created first
    # because the Windows 8.3 lookup needs an existing path.
    workroot = Path(workroot).resolve()
    workroot.mkdir(parents=True, exist_ok=True)
    conf_safe_path(workroot)
    bng_conf = conf_safe_path(bng_file(BNG))
    if not perl_available():
        raise RuntimeError(perl_missing_message())
    # Here, not only in the console, so retro, the CLI and research runs
    # are covered too.
    if not engine_available():
        raise RuntimeError(engine_missing_message())
    if not engine_current():
        raise RuntimeError(engine_stale_message())
    # read once: the line goes into every cell's conf or into none
    si_line = sampling_interval_line()

    # the data source: the hub's vintage and locations table, or a custom
    # dataset's (extra["dataset"]); the hub branch is today's expression
    from app.core import datasets as _ds
    ds = _ds.from_spec(spec)
    if ds is None:
        # the dated vintage, or the live target file for a real-time run
        # (app.core.data.observed_source, the one resolver)
        vintage = spec_source(spec, archive=vintage_path)[0]
        loc_csv = spec_locations(spec, LOCATIONS)
        tag_of = _hub_tag
    else:
        bad = [k for k in DATASET_REFUSED
               if (spec.extra or {}).get(k)]
        if bad:
            raise ValueError(
                f"{', '.join(bad)}: these read FluSight, NREVSS or hub "
                f"completeness data and cannot run on the custom dataset "
                f"{ds.name!r}; SIHRS (Liu-West filter) can")
        from app.core import missing as _ms_ds
        _ms_ds.refuse_on_dataset(spec.extra, ds.name)
        vintage = ds.truth_path(spec.forecast_date)
        loc_csv = ds.locations_csv
        tag_of = dataset_tag
    variant = (spec.extra or {}).get("variant")
    reg = None              # a library model's verified files (_named_model)
    if (spec.extra or {}).get("model") is not None:
        variant, reg = _named_model(spec.extra)
    if variant and variant not in ("2strain", "natg"):
        raise ValueError(f"variant must be 2strain or natg (or left out for "
                         f"the shipped SIHRS), not {variant!r}")
    # attack_rate and s0 (research knobs pf.attack_rate and pf.s0): the
    # attack rate the seed's pin divides by and the starting susceptible
    # fraction; absent, the shipped values (sihrs_fit.seeding_inputs).
    from flubnf.sihrs_fit import seeding_inputs
    ar_knob = (spec.extra or {}).get("attack_rate")
    s0_knob = (spec.extra or {}).get("s0")
    _, s0_run = seeding_inputs(ar_knob, s0_knob)
    # fit_i0 = [lo, hi]: fit i0 (loguniform) instead of deriving it.
    fit_i0 = (spec.extra or {}).get("fit_i0")
    if fit_i0 is not None:
        fit_i0 = (float(fit_i0[0]), float(fit_i0[1]))
        if not (0 < fit_i0[0] < fit_i0[1] < 1):
            raise ValueError(f"fit_i0 must be [lo, hi] with 0 < lo < hi < 1, "
                             f"not {fit_i0}")
        # the model starts R() at N*(1 - s0 - i0): an i0 at or above 1 - s0
        # is a negative (or no) recovered population, never a valid start
        if fit_i0[1] >= 1 - s0_run:
            raise ValueError(
                f"fit_i0 upper bound {fit_i0[1]:g} is too large: it must be "
                f"below 1 - s0 = {1 - s0_run:g} (s0, the susceptible "
                f"fraction, is {s0_run:g}), or the model would start "
                "with a negative recovered count")
        if ar_knob is not None:
            raise ValueError("fit_i0 and attack_rate cannot be combined: the "
                             "attack rate acts only through the derived i0")
    # seed_denominator: what pins rho*mult and i0 (research knob
    # pf.seed_denominator): the shipped to-date rule, the expected season
    # total floored at it, or that expectation only early in the season
    # (season_total_early; flubnf.sihrs_priors.SEED_DENOMINATORS).
    from flubnf.sihrs_priors import SEED_DENOMINATOR, SEED_DENOMINATORS
    seed_den = str((spec.extra or {}).get("seed_denominator")
                   or SEED_DENOMINATOR)
    if seed_den not in SEED_DENOMINATORS:
        raise ValueError(f"seed_denominator must be one of {SEED_DENOMINATORS}, "
                         f"not {seed_den!r}")
    if seed_den != SEED_DENOMINATOR and fit_i0 is not None:
        raise ValueError(f"fit_i0 and seed_denominator = {seed_den} cannot be "
                         "combined: both set the seed")
    two_strain = variant == "2strain"
    natg = variant == "natg"
    if natg:
        from flubnf.natgrowth import IOTA_FROZEN, growth_gap_series, natg_tokens
        # The frozen value travels in spec.extra (the ledger's record); never
        # derived or fitted here.
        iota = float((spec.extra or {}).get("iota", IOTA_FROZEN))
    if two_strain:
        from datetime import date as _d, timedelta as _td

        import pandas as _pd

        from flubnf import nrevss
        # NREVSS week D publishes the following Friday, after the FluSight
        # deadline, so honest as-of uses typed data through D-7.
        nrevss_asof = (_d.fromisoformat(spec.forecast_date)
                       - _td(days=7)).isoformat()

    from app.core import missing as _missing
    from datetime import date as _date_fl, timedelta as _td_fl
    anchor_notes: dict = {}     # location -> why its origin is not the trims'
    _fd_fl = _date_fl.fromisoformat(spec.forecast_date)
    _asof_fl = (_fd_fl - _date_fl.fromisoformat(spec.season_start)).days // 7

    def _week_of(t) -> str:
        """The data week (the as-of date's weekday) of week offset t; the
        season start need not share that weekday."""
        return (_fd_fl - _td_fl(weeks=_asof_fl - int(t))).isoformat()

    def _one_location(loc: str) -> list:
        """Every prepared cell for one location; the caller contains raises."""
        s = resolve_state(loc, truth_csv=vintage, locations_csv=loc_csv,
                          season_start=spec.season_start,
                          as_of=spec.forecast_date, seed_denominator=seed_den,
                          attack_rate=ar_knob, s0=s0_knob)
        # i0/rhomult derive from the season-to-date count, so they drift
        # weekly even with no revision; spec.extra["anchor_asof"] pins them
        # to one as-of week's vintage (needed when a cloud is carried).
        anchor = (spec.extra or {}).get("anchor_asof")
        if anchor:
            sa = resolve_state(loc, truth_csv=(
                                   vintage if anchor == spec.forecast_date
                                   else spec_source(spec, anchor,
                                                    archive=vintage_path)[0]),
                               locations_csv=loc_csv,
                               season_start=spec.season_start, as_of=anchor,
                               seed_denominator=seed_den,
                               attack_rate=ar_knob, s0=s0_knob)
            s.i0, s.rhomult = sa.i0, sa.rhomult   # a fresh object per call
            for k in ("expected_total_pc", "seed_factor", "seed_record"):
                if hasattr(sa, k):
                    setattr(s, k, getattr(sa, k))
        # Optional nowcast rule (RunSpec.drop_same_day, off by default): trim
        # the same-day row on top of weeks_to_drop; weeks_dropped and
        # pf_forecast_intervals keep horizon labels as-of-relative.
        auto_drop = 0
        if getattr(spec, "drop_same_day", False) and len(s.times):
            from datetime import date as _date
            asof_off = (_date.fromisoformat(spec.forecast_date)
                        - _date.fromisoformat(spec.season_start)).days // 7
            if int(s.times[-1]) == int(asof_off):
                auto_drop = 1
        k_total = int(spec.weeks_to_drop or 0) + auto_drop
        # optional missing-data rules (app/core/missing.py, off by default)
        # and this state's own set-aside from the Forecast tab (rules_for):
        # flagged newest weeks are trimmed with the rest, labels
        # as-of-relative. A set-aside is matched by date and value against
        # the data read; when the data moved since, nothing is trimmed and
        # the anchor note says so
        rules = _missing.rules_for(spec.extra, loc, "pf")   # {} shipped
        fl = []
        if rules:
            kept = max(len(s.observed) - k_total, 0)
            wk = [_week_of(t) for t in s.times[:kept]]
            got, na = _missing.trim_flags(wk, s.observed[:kept], rules)
            fl = [(int(s.times[i]), why, float(s.observed[i]))
                  for i, why in got]
            if na:
                anchor_notes[loc] = na
            k_total += len(fl)
        _off = _asof_fl       # the as-of week: horizons are counted from it
        n_trim = k_total                  # reported rows trimmed on request
        if n_trim:
            if len(s.observed) <= n_trim:
                raise ValueError(
                    f"{loc}: trimming {n_trim} week(s) "
                    f"(weeks_to_drop={int(spec.weeks_to_drop or 0)}, "
                    f"same-day {auto_drop}) leaves no observations at "
                    f"{spec.forecast_date}; lower weeks_to_drop or pick a "
                    "later forecast date")
            s.observed = s.observed[:-n_trim]
            s.times = s.times[:-n_trim]
            s.n_obs = len(s.observed)
        # The fit origin's distance from the as-of week. resolve_state drops
        # NaN (unreported) weeks as rows, so a trailing unreported week moves
        # the origin back further than the trims asked for; it counts like a
        # dropped week (the forecast intervals and collect()'s horizon shift
        # both use `lag`), as the Groundhog's anchor does
        # (app/core/engines/analogue.py _walk). Beyond MAX_ANCHOR_LAG
        # unreported weeks the location abstains.
        from app.core.engines.analogue import MAX_ANCHOR_LAG as _max_lag
        lag = _off - int(s.times[-1])
        if lag < n_trim:
            raise ValueError(
                f"{loc}: after trimming {n_trim} week(s) the fit "
                f"origin sits {lag} weeks before "
                f"{spec.forecast_date}, not {n_trim}: the series tail "
                "is not calendar-consecutive, so "
                "horizon labels cannot be kept as-of-relative. "
                "Refusing rather than mislabelling.")
        anchor_note = None
        if lag > n_trim:
            _last = _week_of(s.times[-1])
            if lag - n_trim > _max_lag:
                anchor_notes[loc] = (f"abstained: newest reported week "
                                     f"{_last} is {lag} weeks before the "
                                     f"as-of")
                raise ValueError(
                    f"{loc}: abstained: newest reported week {_last} is "
                    f"{lag} weeks before {spec.forecast_date}, "
                    f"{lag - n_trim} unreported beyond the {n_trim} "
                    f"trimmed (at most {_max_lag}); the series tail is "
                    "not calendar-consecutive")
            anchor_note = (f"anchored on {_last}: {lag - n_trim} newer "
                           f"week(s) unreported")
            if not str(anchor_notes.get(loc, "")).startswith(
                    _missing.NOT_APPLIED_NOTE):
                anchor_notes[loc] = anchor_note
        k_total = lag

        def _repin(series):
            """Re-derive rhomult/i0 from `series` under the cell's rule;
            season_total_early's recorded stage follows the new pin."""
            rule = getattr(s, "seed_denominator", SEED_DENOMINATOR)
            expected = getattr(s, "expected_total_pc", None)
            s.rhomult, s.i0, s.seed_factor = pin_from(
                series, s.population, s.attack_rate, expected, s.gamma, rule)
            if rule == "season_total_early":
                s.seed_record["stage"] = seed_stage(series, s.population,
                                                    expected, rule)
        if n_trim:
            # Re-derive rhomult/i0 from the trimmed series (resolve_state
            # used the untrimmed one) unless anchor_asof pins them.
            if not (spec.extra or {}).get("anchor_asof"):
                _repin(s.observed)
        # RESEARCH reporting model, spec.extra["reporting"]["mode"]: edge rows
        # are corrected by app.core.completeness' per-lag factors. anchor:
        # only rhomult/i0 see the corrected rows; lik: also
        # pf_mean_scale_column in the likelihood; both: the analogue divides
        # its anchor too. The forecast is never scaled. Single-strain only.
        rep = (spec.extra or {}).get("reporting")
        rep_rec = None
        if rep:
            import numpy as _np
            from app.core import completeness as _comp
            mode = str(rep.get("mode") or "")
            if mode not in ("anchor", "lik", "both"):
                raise ValueError("reporting mode must be anchor, lik or both, "
                                 f"not {mode!r}")
            if two_strain or natg:
                raise ValueError("the reporting model is defined for the "
                                 "single-strain route only")
            if anchor:
                raise ValueError("reporting and anchor_asof cannot be "
                                 "combined: both set the anchor")
            fac = _comp.factors_cached(spec.forecast_date, spec.season_start)
            from datetime import date as _date3
            _asof_off = (_date3.fromisoformat(spec.forecast_date)
                         - _date3.fromisoformat(spec.season_start)).days // 7
            scales = _comp.row_scales(s.times, _asof_off, fac)
            corrected = (_np.asarray(s.observed, dtype=float)
                         / _np.asarray(scales, dtype=float))
            _repin(corrected)
            rep_rec = {"mode": mode,
                       "factors": {str(k): float(v) for k, v in fac["factors"].items()},
                       "pairs": {str(k): int(v) for k, v in fac["pairs"].items()},
                       "row_scales": [float(x) for x in scales]}
        gg = None
        if natg:
            # Same vintage as the likelihood; truncated to the filter's last
            # week so "hold the last gap" starts where the forecast does.
            gg = growth_gap_series(
                loc, truth_csv=vintage, locations_csv=loc_csv,
                season_start=spec.season_start, as_of=spec.forecast_date
            ).truncate(int(s.last_week_offset))
        typed_by_t, a0 = {}, 0.85
        if two_strain:
            try:
                ser = nrevss.a_share_series(loc, spec.season_start, nrevss_asof)
                for row in ser.itertuples():
                    t_off = int((_pd.Timestamp(row.date)
                                 - _pd.Timestamp(spec.season_start)).days // 7)
                    typed_by_t[t_off] = (int(row.total_a),
                                         int(row.total_a) + int(row.total_b))
                a0 = nrevss.a0_share(loc, spec.season_start, nrevss_asof)
            except Exception:
                typed_by_t, a0 = {}, 0.85   # typed feed down: channel 2 just
                                            # has no rows; the fit still runs
        loc_cells = []
        # replicate 0's network check, for its later replicates (_netgen)
        r0 = None
        for rep in range(spec.replicates):
            tag = f"{tag_of(loc)}_r{rep}"
            d = workroot / tag
            d.mkdir(parents=True)
            sfx = f"{tag_of(loc)}_flu"
            if two_strain:
                tmpl, tok = TEMPLATE_2S, {"{{A0SHARE}}": f"{a0:.4f}"}
            elif natg:
                tmpl, tok = TEMPLATE_NATG, natg_tokens(gg, iota)
            elif reg:
                # the library model's verified text, from memory, as the
                # cell's own template; its folder is never read again
                tmpl, tok = d / "m.bngl", None
                tmpl.write_text(reg["model.bngl"], newline="\n",
                                encoding="utf-8")
            else:
                tmpl, tok = TEMPLATE, None
            m = materialize_model(s, tmpl, d / "m.bngl", sfx, extra_tokens=tok)
            # newline="\n" on the write below: it is the last write of the
            # model, and Windows text mode would hand BNG2.pl a CRLF file.
            # (Universal-newline read_text needs no such care.)
            txt = m.read_text(encoding="utf-8")
            if not reg:         # a library model holds its own starting values
                txt = txt.replace("begin parameters\n",
                                  DEFAULTS_2S if two_strain
                                  else DEFAULTS_BLOCK, 1)
            if fit_i0:
                # i0 becomes a sixth fitted parameter (per-particle initial
                # state), defaulting to this week's data-derived value. The
                # derived anchor is 20-700x too large early in a season.
                txt = txt.replace("begin parameters\n",
                                  f"begin parameters\ni0__FREE {s.i0:.8e}\n", 1)
                txt, n_sub = re.subn(r"(?m)^i0\s+\S+", "i0      i0__FREE", txt)
                if n_sub != 1:
                    raise RuntimeError(f"{loc}: expected one i0 line in the "
                                       f"model, found {n_sub}")
            m.write_text(txt, newline="\n", encoding="utf-8")
            if two_strain:
                lines = ["# time H_weekly A_share_bin A_share_n"]
                for t_off, v in zip(s.times, s.observed):
                    a_k, n_k = typed_by_t.get(int(t_off), (-1, -1))
                    lines.append(f"{int(t_off)} {v:.6f} {a_k} {n_k}")
                # newline pinned: PyBNF splits the .exp line-wise.
                (d / f"{sfx}.exp").write_text("\n".join(lines) + "\n",
                                              newline="\n", encoding="utf-8")
            elif rep_rec and rep_rec["mode"] in ("lik", "both"):
                lines = [f"# time H_weekly {_comp.COLUMN}"]
                for t_off, v, c in zip(s.times, s.observed, rep_rec["row_scales"]):
                    lines.append(f"{int(t_off)} {v:.6f} {c:.6f}")
                (d / f"{sfx}.exp").write_text("\n".join(lines) + "\n",
                                              newline="\n", encoding="utf-8")
            else:
                write_exp(s, d / f"{sfx}.exp")
            # BNG2.pl runs for replicate 0. A later replicate whose files
            # equal replicate 0's, byte for byte, gets copies of the files
            # BNG2.pl added there: the same bytes it would write again.
            # Any difference runs BNG2.pl, as for replicate 0, and so does
            # an OSError while reading or copying (_cell_files, _copy_added).
            mine = _cell_files(d)
            tried = (rep > 0 and r0 is not None and mine is not None
                     and mine == r0[0])
            reused = tried and _copy_added(r0, d)
            if not (reused and (d / "m.net").is_file()):
                if tried:
                    # what a failed copy could not remove then: again now
                    _drop_copies(r0, d, mine)
                # Windows only until the conf decision for production:
                # bng_env (BNGPATH pinned) and the ANSI read. The bare perl
                # is the native one there: the preflight's resolve_perl put
                # its folder first on this process's PATH. macOS and Linux
                # run BNG2.pl exactly as before.
                nt = os.name == "nt"
                try:
                    r = subprocess.run(
                        ["perl", BNG, "m.bngl"], capture_output=True,
                        cwd=str(d), timeout=300,
                        **bng_run_kwargs(bng_env(BNG) if nt else None))
                except FileNotFoundError:
                    # perl vanished since preflight, or which() disagreed
                    raise RuntimeError(perl_missing_message())
                if not (d / "m.net").is_file():
                    # stderr's head first: the record keeps 200 characters
                    raise RuntimeError(f"netgen failed for {loc}: "
                                       f"{bng_failure_text(r, sep=' | ')}")
                if tried:
                    # a part file still held before BNG2.pl: once more
                    _drop_copies(r0, d, mine, part_only=True)
                if rep == 0:
                    r0 = _netgen_added(d, mine)
            seed = derive_seed(loc, seed_date_for(spec), rep)
            cont = continuation_for(spec, d, tag)
            # conf: newline="\n" (line-based reader); every path via
            # conf_safe_path. Left in the locale's encoding: PyBNF opens its
            # conf without naming one, so the two agree on a path that holds
            # a letter outside ASCII.
            d_conf = conf_safe_path(d)
            # Pinned to the records' conventions, not engine defaults:
            # pf_bounds = reflect (engine default: logit-scale moves, a
            # pre-registered comparison not yet run) and pf_start_time = -1
            # (initial state one week before the .exp's t = 0 row).
            (d / "pf.conf").write_text(f"""bng_command = {bng_conf}
model = {d_conf}/m.bngl : {d_conf}/{sfx}.exp
output_dir = {d_conf}/out
fit_type = pf
objfunc = neg_bin_dynamic
pf_particles = {spec.particles}
pf_jitter = {spec.jitter}
pf_bounds = reflect
pf_start_time = -1
pf_cumulative_observable = {reg['cum'] if reg else 'Hobs'}
pf_forecast_intervals = {4 + k_total}
population_size = 1
max_iterations = 1
pf_seed = {seed}
initialization = {initialization_for(spec)}
{si_line}{pf_key_lines(spec)}{reg['priors'] if reg else priors_for(spec, two_strain)}"""
+ (f"loguniform_var = i0__FREE {fit_i0[0]:g} {fit_i0[1]:g}\n" if fit_i0 else "")
+ (f"pf_binom_neff_cap = {(spec.extra or {}).get('neff_cap', 300)}\n"
   if two_strain else "")
+ (f"pf_mean_scale_column = {_comp.COLUMN}\n"
   if rep_rec and rep_rec["mode"] in ("lik", "both") else "")
# initialization is always written: PyBNF's default is lh (honoured since
# PyBNF-pf f09eeb9b), but every recorded number used rand.
+ (f"pf_state_file = {conf_safe_path(cont['state_file'])}\n"
   f"pf_continue = {1 if cont['continued_from'] else 0}\n"
   if cont else ""), newline="\n")
            loc_cells.append({
                "key": tag, "dir": str(d), "location": loc,
                "replicate": rep, "seed": seed,
                # collect() shifts forecast columns by this (incl. the
                # same-day trim) so horizon labels stay as-of-relative.
                "weeks_dropped": k_total,
                # only when unreported newest weeks moved the origin back
                **({"anchor_note": anchor_note} if anchor_note else {}),
                # only when a missing-data rule fired: shipped cells unchanged
                **({"data_flags": [
                    {"week": _week_of(t),
                     "rule": why, "value": val} for t, why, val in fl]}
                   if fl else {}),
                "variant": ("2strain" if two_strain
                            else "natg" if natg else "1strain"),
                "a0": a0 if two_strain else None,
                "typed_weeks": len(typed_by_t) if two_strain else None,
                "iota": iota if natg else None,
                "natg_last_gap": gg.last_gap if natg else None,
                "natg_active_weeks": gg.n_active if natg else None,
                "natg_clipped_weeks": gg.n_clipped if natg else None,
                "n_obs": int(s.n_obs),
                "last_week_offset": int(s.last_week_offset),
                "seed_date": seed_date_for(spec),
                "initialization": initialization_for(spec),
                # 1 if the conf carries the line, else None
                SAMPLING_INTERVAL_KEY: (1 if si_line else None),
                "pf_keys": dict((spec.extra or {}).get("pf_keys") or {}),
                "prior_ranges": {k: list(v) for k, v in
                                 ((spec.extra or {}).get("prior_ranges") or {}).items()},
                "anchor_asof": anchor or spec.forecast_date,
                "i0": float(s.i0),
                # only off the shipped denominator: shipped cells unchanged
                **({"seed_pin": {
                    "denominator": seed_den,
                    "rhomult": float(s.rhomult),
                    "factor": float(getattr(s, "seed_factor", 1.0)),
                    "expected_total_pc": getattr(s, "expected_total_pc", None),
                    # season_total_early's "stage" is the one after any trim
                    # or reporting re-derivation (_repin keeps it current)
                    **dict(getattr(s, "seed_record", {}) or {})}}
                   if seed_den != SEED_DENOMINATOR else {}),
                # only when set: shipped cells unchanged
                **({"attack_rate": float(s.attack_rate)}
                   if ar_knob is not None else {}),
                **({"s0": float(s.s0)} if s0_knob is not None else {}),
                "fit_i0": list(fit_i0) if fit_i0 else None,
                "reporting": rep_rec,
                **(cont or {"state_file": None, "continued_from": None,
                            "save_state_to": None}),
                # read back by the cost model to size the time budget
                "particles": int(spec.particles),
                "last_observed": float(s.observed[-1])})
        return loc_cells

    cells, failures, errors = [], {}, []
    for loc in spec.locations:
        try:
            cells.extend(_one_location(loc))
        except Exception as e:
            failures[tag_of(loc)] = f"FAIL: prepare: {e}"[:200]
            errors.append(e)
    (workroot / PREPARE_FAILURES_NAME).write_text(json.dumps(failures),
                                                  encoding="utf-8")
    if anchor_notes:
        # absent when every origin is where the trims put it (shipped runs)
        (workroot / ANCHOR_NOTES_NAME).write_text(json.dumps(anchor_notes),
                                                  encoding="utf-8")
    (workroot / "cells.json").write_text(json.dumps(cells), encoding="utf-8")
    if failures and not cells:
        if len(errors) == 1:
            # a single location's error is clearer verbatim
            raise errors[0]
        raise RuntimeError(
            f"prepare failed for all {len(failures)} location(s) "
            f"(first: {next(iter(failures.values()))})")
    return cells


# --- execution: sharded runners, time budget, stop/reap ----------------------
# Cells (location x replicate, each with its own model, conf and seed) are
# independent, so they are dealt across runner subprocesses as
# retro._run_round does: wall clock changes, no number does.

class RunStopped(Exception):
    pass


#: Cores left for the console and OS (fits are also nice-d, app/core/proc.py).
SHARD_CORES_RESERVED = 2

#: Upper bound: the measured speed-up is flat past this; each runner costs memory.
SHARD_WIDTH_CAP = 16


def default_shard_width(cpus: int | None = None) -> int:
    """Runners for this machine: cores minus SHARD_CORES_RESERVED, clamped to
    [2, SHARD_WIDTH_CAP]. Measured near-linear to ~8 runners, flat by 16; a
    fixed width would idle a workstation or oversubscribe a laptop."""
    n = cpus if cpus is not None else (os.cpu_count() or 4)
    return max(2, min(SHARD_WIDTH_CAP, n - SHARD_CORES_RESERVED))


#: Resolved once at import; retro.py's default width is this too.
DEFAULT_SHARD_WIDTH = default_shard_width()

#: Per-machine override (never scientific); =1 runs a single process.
WIDTH_ENV = "FLUBNF_PF_WIDTH"


def resolve_width(width) -> int:
    """A requested shard width; 0, None or garbage means DEFAULT_SHARD_WIDTH.
    Used by the CLI; execute() resolves its own via shard_width()."""
    try:
        w = int(width)
    except (TypeError, ValueError):
        w = 0
    return w if w > 0 else DEFAULT_SHARD_WIDTH

#: Seconds per cell, fitted on 680 shard-weeks of the sealed record (R^2 0.988):
#:     seconds = 1.194 + 0.6365 * (n_obs + 4)      (+4 = the forecast weeks)
#: at 10,000 particles; linear in particles. Prediction only.
COST_INTERCEPT_S = 1.194
COST_PER_WEEK_S = 0.6365
COST_FORECAST_WEEKS = 4
COST_REFERENCE_PARTICLES = 10_000

#: The grid's time budget, in active time (ActiveTime: a computer asleep
#: counts as one poll, at most ACTIVE_STEP_S, on every platform):
#:   * the budget (budget_seconds): TIMEOUT_SAFETY times the predicted
#:     SLOWEST shard, never below TIMEOUT_FLOOR_S. Every grid has it in
#:     full, so a run that finishes inside it is never ended;
#:   * past it the grid goes on while cells keep finishing: the stall test
#:     (stall_seconds) ends it once no cell has finished for STALL_CELLS
#:     times the slowest cell the cost model predicts;
#:   * the ceiling (ceiling_seconds): CEILING_SAFETY times the predicted
#:     slowest shard, never below the floor, a far bound on the whole.
#: Laptops run 2.9 to 3.3 times the model (estimates.py) and a 10-core Mac
#: ran 3.15 times it on 2026-11-18 (run 8089f5): a grid that slow is still
#: finishing cells when the budget runs out, and goes on to the ceiling.
#: A hung cell still holds its shard for the budget, as before: the stall
#: test acts only past it (inside it, it could end a run the old budget
#: let finish). When the stall test or the ceiling ends the grid, the
#: runners are stopped and every cell they had not finished is "FAIL: time
#: budget: ..." (execute). Dead runners end the poll at once, so the budget
#: only governs a run still alive; STOP works at any time.
TIMEOUT_SAFETY = 3.0

#: Floor under the budget and the ceiling: the old fixed hour, so a budget
#: is never shorter than before. The multiple assumes the width's
#: concurrency is real; on an oversubscribed box it is not (full grid at
#: n_obs 23: 2922 s serial vs 2206 s = 3x slowest shard), and tiny grids
#: need slack for cold starts.
TIMEOUT_FLOOR_S = 3600.0

#: The ceiling: this multiple of the predicted slowest shard (the ruling
#: asks for at least 4), never below TIMEOUT_FLOOR_S.
CEILING_SAFETY = 6.0

#: The stall test, past the budget: this many times the slowest cell's
#: predicted seconds (cell_seconds) with no cell finished. Healthy whole-set
#: runs on the public engine left at most 5.1 times that with no cell
#: finishing (8089f5, 2026-11-18, the slowest cell 5.2 times its
#: prediction; e27e6e 1.4, f9f105 3.3): 30 leaves room for a laptop's
#: slower cells.
STALL_CELLS = 30.0

#: Floor under the stall test: a grid of small cells has this long to
#: finish its next one.
STALL_FLOOR_S = 900.0

#: How often the supervisor looks at its runners and at the STOP flag.
POLL_S = 1.0

#: Active time: each poll adds the seconds since the last one, never more
#: than this, so a computer asleep (a closed lid, Sleep from the menu)
#: counts as one poll whatever the platform's clock does while it sleeps.
ACTIVE_STEP_S = 5 * POLL_S

#: Cancel signals; SIGKILL is POSIX-only (Windows: both mean terminate).
_SIGTERM = signal.SIGTERM
_SIGKILL = getattr(signal, "SIGKILL", signal.SIGTERM)

_sleep = time.sleep          # indirection so tests can drive the poll loop
_clock = time.monotonic      # the budget's clock; tests freeze or jump it

#: subprocess.CREATE_NEW_PROCESS_GROUP by value (the name is Windows-only).
_CREATE_NEW_PROCESS_GROUP = 0x00000200

#: Launched-runner registry ({pid: {pgid, runner}}), beside app.pid. A
#: takeover kills the server without the supervisors' finally blocks, so the
#: next launch sweeps orphaned runners from here (flubnf/cli.py::
#: _sweep_runner_groups reads this format and must agree with it). It stays
#: with this checkout's app.pid, not in the state folder: a launch sweeps
#: every runner it lists, so one registry shared by two checkouts on one
#: FLUBNF_STATE_DIR would let one console's launch end the other's live
#: fits. Which runners use the state folder's cache is codegen_holders_file.
RUNNER_PIDS_FILE = REPO / "app" / "state" / "pf_runners.json"

#: where bngsim keeps the right-hand sides it compiles (bngsim/_codegen.py
#: reads it once, at import)
CODEGEN_CACHE_ENV = "BNGSIM_CODEGEN_CACHE_DIR"
#: any non-empty value turns bngsim's code generation off ("0" included)
NO_CODEGEN_ENV = "BNGSIM_NO_CODEGEN"
#: bngsim's own cache folder, used when CODEGEN_CACHE_ENV is unset or blank;
#: named in words only: FluBNF never sizes, clears or moves it
BNGSIM_OWN_CACHE = "~/.cache/bngsim/codegen"
#: the runners' cache folder could not be written at a launch: {"folder",
#: "why", "utc"}, in the state folder, removed by the next launch that can
#: write it (_note_codegen_problem); Storage says it (codegen_cache_warning)
CODEGEN_PROBLEM_NAME = "engine-cache-problem.json"
#: the runners using the state folder's cache, beside it (codegen_holders_file)
CODEGEN_HOLDERS_NAME = "runners.json"


def codegen_cache_dir() -> Path:
    """The runners' bngsim compiled-model cache: <state folder>/engine-cache/
    bngsim-codegen, the state folder being app.core.runs.APP_STATE (which
    FLUBNF_STATE_DIR moves), read at call time. Absolute, since a public
    engine's cell runs in its own folder. Left to bngsim, the cache sits
    in ~/.cache/bngsim/codegen and grows without bound: a library for every
    .net it fits, and every location-week's .net differs (its N and i0).
    Here, Storage shows it and Reclaim clears it (app/core/reclaim.py). The
    same .net gives the same library, so the cache decides compile time
    only, never a number."""
    from app.core import runs
    return Path(os.path.abspath(runs.APP_STATE)) / "engine-cache" / "bngsim-codegen"


def codegen_holders_file() -> Path:
    """Every engine runner launched with the state folder's cache, whichever
    checkout or process launched it: <state folder>/engine-cache/runners.json,
    RUNNER_PIDS_FILE's form, written beside every runner registry by
    record_runner_pids. Two checkouts on one FLUBNF_STATE_DIR share it, so
    reclaim sees the other's runners before it clears the cache they
    compile into. Never swept: a launch sweeps only its own registry."""
    return codegen_cache_dir().parent / CODEGEN_HOLDERS_NAME


def codegen_cache_problem(folder: Path | None = None) -> str:
    """Why the runners' cache folder (codegen_cache_dir by default) cannot
    be written, "" when it can. The folder is made with its parents, then a
    file is written in it and removed: a folder of another account, a
    read-only one, a full disk or a link to nowhere each answer here in
    their own words. Left to bngsim, each would turn every fit to its
    interpreted right-hand side (about 1e-12 from the compiled one) with no
    word."""
    d = Path(folder) if folder is not None else codegen_cache_dir()
    try:
        d.mkdir(parents=True, exist_ok=True)
        fd, probe = tempfile.mkstemp(prefix=".flubnf-write-test-", dir=str(d))
        try:
            os.write(fd, b"0")
        finally:
            os.close(fd)
            os.unlink(probe)
    except OSError as e:
        return f"{type(e).__name__}: {e.strerror or e}"
    return ""


def codegen_problem_words(folder, why: str) -> str:
    """The plain sentence for a cache folder the runners could not write."""
    return (f"FluBNF could not write the engine cache folder {folder} "
            f"({why}), so the engine keeps its compiled models in bngsim's "
            f"own folder, {BNGSIM_OWN_CACHE}, which Storage does not list or "
            "clear. Make the folder writable, or free space on its disk, and "
            "the next fit uses it again.")


def _codegen_problem_file() -> Path:
    from app.core import runs
    return Path(os.path.abspath(runs.APP_STATE)) / CODEGEN_PROBLEM_NAME


#: the word this process last said on its error output (_note_codegen_problem):
#: once per word, also where the state folder takes no file to remember it by
_CODEGEN_SAID: dict = {}


def _note_codegen_problem(folder: Path, why: str) -> None:
    """Keep the runners' word on their cache folder for Storage (`why`; ""
    drops it): CODEGEN_PROBLEM_NAME in the state folder, written when it
    changes, and said then on this process's error output, the console's
    own window. Said first, then written: a state folder that takes no file
    (read-only, full) still has it said, once in this process
    (_CODEGEN_SAID). Never fatal."""
    f = _codegen_problem_file()
    if not why:
        _CODEGEN_SAID.clear()
        try:
            if f.is_file():
                f.unlink()
        except Exception:
            pass
        return
    word = {"folder": str(folder), "why": why}
    try:
        old = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        old = {}
    if (isinstance(old, dict) and old.get("folder") == word["folder"]
            and old.get("why") == why):
        return                                    # said and kept already
    if _CODEGEN_SAID != word:
        try:
            print(codegen_problem_words(folder, why), file=sys.stderr,
                  flush=True)
        except Exception:
            pass
        _CODEGEN_SAID.clear()
        _CODEGEN_SAID.update(word)
    try:
        _write_registry(f, {**word,
                            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                 time.gmtime())})
    except Exception:
        pass


def codegen_cache_warning() -> str:
    """What Storage says when a runner's launch could not write the cache
    folder (the word _note_codegen_problem kept), "" otherwise, and ""
    while this process's environment names a folder of its own in
    BNGSIM_CODEGEN_CACHE_DIR: its runners never use the cache folder then
    (runner_popen_kwargs), so a word kept from before is not theirs."""
    if str(os.environ.get(CODEGEN_CACHE_ENV) or "").strip():
        return ""
    try:
        rec = json.loads(_codegen_problem_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(rec, dict) or not rec.get("why"):
        return ""
    return codegen_problem_words(rec.get("folder") or codegen_cache_dir(),
                                 str(rec["why"]))


def runner_popen_kwargs(base: dict | None = None,
                        _os_name: str | None = None,
                        env: dict | None = None) -> dict:
    """`base` plus the keywords that put a runner in its own process group
    (session on POSIX): the address a takeover sweep can still signal once
    the supervisor died. The live cancel path uses _signal_tree instead.

    And the runner's environment, always a copy: of `env` when given (the
    Sandbox passes settings.bng_env()); else, on Windows, of bng_env(),
    since the engine runs a bare `perl` and BNG2.pl itself (retro's runners
    come through here too); else of this process's. On every platform it
    points bngsim's compiled-model cache at codegen_cache_dir(), unless
    BNGSIM_CODEGEN_CACHE_DIR already holds a folder (then nothing is said
    or kept for this launch, and a word kept on ours from an earlier launch
    stays, for the launches that still use it). While bngsim compiles
    (BNGSIM_NO_CODEGEN empty), that folder is made and written to first
    (codegen_cache_problem); one that cannot be written leaves the runner
    to bngsim's own folder, and the reason is kept for Storage and said on
    this process's error output (_note_codegen_problem). On Windows it also
    turns bngsim's code generation off (BNGSIM_NO_CODEGEN=1, unless already
    set). `_os_name` is injectable for tests."""
    kw = dict(base or {})
    nt = (_os_name or os.name) != "posix"
    if not nt:
        kw["start_new_session"] = True
    else:
        kw["creationflags"] = (int(kw.get("creationflags", 0))
                               | _CREATE_NEW_PROCESS_GROUP)
        if env is None:
            from flubnf.settings import BNG
            env = bng_env(BNG)
    env = dict(os.environ if env is None else env)      # the caller's untouched
    if nt:
        # bngsim compiles each model's right-hand side with a C compiler it
        # finds on PATH. A student's PC has none, and bngsim's fallback then
        # warns "No C compiler found. Install Visual Studio Build Tools",
        # sending people to install it for nothing; or a gcc nobody tested
        # (Strawberry's own, MSYS2, Rtools), whose library can compile and
        # then not load, which fails every fit of that model from bngsim's
        # cache. The interpreted right-hand side gives the same fit to about
        # 1e-12, about 15% slower on a full fit. Any non-empty value turns
        # code generation off, "0" included.
        env.setdefault("BNGSIM_NO_CODEGEN", "1")
    # bngsim reads a blank value as unset (its ~/.cache), so a blank one is
    # filled too; a folder someone chose stays theirs. Ours must take a
    # write while bngsim compiles: one that cannot would turn every fit to
    # the interpreted right-hand side with no word, so the runner keeps
    # bngsim's own folder (compiled, as before the cache moved) and the
    # reason is said instead.
    d = codegen_cache_dir()
    if not str(env.get(CODEGEN_CACHE_ENV) or "").strip():
        why = "" if env.get(NO_CODEGEN_ENV) else codegen_cache_problem(d)
        if why:
            env.pop(CODEGEN_CACHE_ENV, None)
        else:
            env[CODEGEN_CACHE_ENV] = str(d)
        _note_codegen_problem(d, why)
    # else a folder someone set: neither made nor tested, and nothing said
    # or kept for this launch. A word kept on ours stays: it is one per
    # state folder, and the console beside it (a terminal replay exported
    # the variable, say) still launches with ours (review of #93 at
    # d5a7eb16, finding 4); codegen_cache_warning leaves it out where the
    # environment names a folder of its own
    kw["env"] = env
    return kw


def _write_registry(path: Path, reg: dict) -> None:
    tmp = path.parent / (path.name + ".tmp")
    tmp.write_text(json.dumps(reg), encoding="utf-8")
    replace_file(tmp, path)


#: one registry read-and-rewrite at a time in this process (_registry_lock)
_REGISTRY_LOCK = threading.Lock()
#: how long an update waits for another process's (each holds it for
#: milliseconds), before it goes ahead unlocked
REGISTRY_LOCK_WAIT_S = 5.0
#: what a lock another process holds is answered with: flock's EWOULDBLOCK
#: (EAGAIN on some systems), msvcrt.locking's EACCES. Any other error is the
#: volume refusing locks (ENOLCK or ENOTSUP on some network mounts), which
#: no wait cures
_LOCK_HELD_ERRNOS = frozenset({errno.EWOULDBLOCK, errno.EAGAIN,
                               errno.EACCES})


def _lock_file(fd: int, wait: float) -> bool:
    """An exclusive advisory lock on an open file, waiting up to `wait`
    seconds while another process holds it: flock on POSIX, msvcrt.locking
    on Windows. False when it could not be had in that time, at once when
    the volume refuses locks (an error other than _LOCK_HELD_ERRNOS), or
    when this system has neither."""
    try:
        import fcntl

        def take():
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        try:
            import msvcrt
        except ImportError:
            return False

        def take():
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    deadline = time.monotonic() + wait
    while True:
        try:
            take()
            return True
        except OSError as e:
            if e.errno not in _LOCK_HELD_ERRNOS:
                return False                 # refused, not held: no wait
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)


def _unlock_file(fd: int) -> None:
    try:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)
    except ImportError:
        try:
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except (ImportError, OSError):
            pass
    except OSError:
        pass


@contextmanager
def _registry_lock(path: Path):
    """One runner registry held while it is read and written back, so two
    updates never interleave and lose one: this process's threads through
    _REGISTRY_LOCK, other processes (a second console, a terminal replay,
    the students' runner, another checkout) through an advisory lock on
    <registry>.lock beside it, which the system drops if its holder dies.
    A lock file that cannot be opened, a volume that refuses the lock (at
    once), or a wait past REGISTRY_LOCK_WAIT_S goes ahead unlocked:
    recording a runner never fails or holds a run."""
    with _REGISTRY_LOCK:
        try:
            fd = os.open(str(path) + ".lock", os.O_RDWR | os.O_CREAT, 0o644)
        except OSError:
            fd = None
        held = fd is not None and _lock_file(fd, REGISTRY_LOCK_WAIT_S)
        try:
            yield
        finally:
            if fd is not None:
                if held:
                    _unlock_file(fd)
                os.close(fd)


def _update_registry(path: Path, change, create: bool = True) -> None:
    """Read one registry, change(reg) it and write it back, all under its
    lock. With create=False a registry that is missing or unreadable is
    left as it is."""
    path = Path(path)
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    with _registry_lock(path):
        try:
            reg = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            if not create:
                return
            reg = {}
        if not isinstance(reg, dict):
            if not create:
                return
            reg = {}
        change(reg)
        _write_registry(path, reg)


def _drop_dead(reg: dict) -> None:
    """Remove entries whose process is gone: a holder left by a run killed
    before it unrecorded (a takeover, a closed window)."""
    try:
        from flubnf.cli import _pid_alive
    except Exception:
        return
    for pid_s in list(reg):
        try:
            alive = _pid_alive(int(pid_s))
        except (TypeError, ValueError):
            alive = False
        if not alive:
            reg.pop(pid_s, None)


def record_runner_pids(procs, path: Path | None = None) -> None:
    """Add runners to the takeover registry: pid, pgid (== pid on POSIX,
    None on Windows) and the runner script, which the sweep matches against
    the live command line so a recycled pid is never signalled. Merged with
    concurrent runs' entries, under the registry's lock (_registry_lock).
    And the same entries to the cache's holders (codegen_holders_file),
    whose dead entries go first. Never fatal."""
    entries = {}
    try:
        for p in procs:
            pid = getattr(p, "pid", None)
            if not pid:
                continue
            runner = ""
            try:
                args = (p.args if isinstance(p.args, (list, tuple))
                        else [p.args])
                runner = next((str(a) for a in args
                               if str(a).endswith(".py")), "")
            except Exception:
                pass
            entries[str(pid)] = {"pgid": pid if os.name == "posix" else None,
                                 "runner": runner}
    except Exception:
        return
    try:
        _update_registry(Path(path) if path else RUNNER_PIDS_FILE,
                         lambda reg: reg.update(entries))
    except Exception:
        pass
    if entries:
        try:
            _update_registry(codegen_holders_file(),
                             lambda reg: (_drop_dead(reg),
                                          reg.update(entries)))
        except Exception:
            pass


def unrecord_runner_pids(procs, path: Path | None = None) -> None:
    """Drop finished runners from the registry and from the cache's holders
    (their pids may be recycled); other runs' entries stay. Never fatal."""
    try:
        pids = [str(getattr(p, "pid", "")) for p in procs]
    except Exception:
        return

    def drop(reg):
        for pid in pids:
            reg.pop(pid, None)
    for reg_path in ((Path(path) if path else RUNNER_PIDS_FILE),
                     codegen_holders_file()):
        try:
            _update_registry(reg_path, drop, create=False)
        except Exception:
            pass


def shard_width(width: int | None = None) -> int:
    """The parallel width to use: the caller's, else the environment's, else
    the default. Never below 1."""
    if width is None:
        raw = (os.environ.get(WIDTH_ENV) or "").strip()
        try:
            width = int(raw) if raw else DEFAULT_SHARD_WIDTH
        except ValueError:
            width = DEFAULT_SHARD_WIDTH
    return max(1, int(width))


def shard_cells(cells: list, width: int | None = None) -> list:
    """Deal the cells across runners exactly as retro.py does: a stride
    partition, empty shards dropped."""
    w = shard_width(width)
    return [cells[i::w] for i in range(w) if cells[i::w]]


#: the public engine's cost per cell over the private engine's model above:
#: 2.07 at the median and 2.21 at most on the 144-cell replay (lab Mac, six
#: cells at once, 2026-10-29). Kept above both until the model is refitted
#: on public runs; budget_seconds keeps its own margin on top.
PUBLIC_COST_RATIO = 2.4


def cell_seconds(cell: dict, engine: str | None = None) -> float:
    """Predicted seconds for one cell (no particle count: the reference
    10,000), on `engine` ("public" or "private"; by default the one this
    process runs, settings.engine_choice): the public engine's cost is
    PUBLIC_COST_RATIO times the private engine's."""
    n_obs = int(cell.get("n_obs") or 0)
    particles = float(cell.get("particles") or COST_REFERENCE_PARTICLES)
    s = ((COST_INTERCEPT_S + COST_PER_WEEK_S * (n_obs + COST_FORECAST_WEEKS))
         * max(particles, 1.0) / COST_REFERENCE_PARTICLES)
    public = _public() if engine is None else engine == "public"
    return s * PUBLIC_COST_RATIO if public else s


def expected_seconds(shards: list) -> float:
    """Predicted wall clock: the slowest shard (shards run concurrently)."""
    return max((sum(cell_seconds(c) for c in s) for s in shards), default=0.0)


def budget_seconds(shards: list) -> float:
    """The time a sharded run has in full, in active seconds: TIMEOUT_SAFETY
    times the prediction, never below the floor. Past it the stall test
    applies, up to ceiling_seconds()."""
    return max(TIMEOUT_FLOOR_S, TIMEOUT_SAFETY * expected_seconds(shards))


def ceiling_seconds(shards: list) -> float:
    """The far bound on a sharded run, in active seconds: CEILING_SAFETY
    times the prediction, never below the floor."""
    return max(TIMEOUT_FLOOR_S, CEILING_SAFETY * expected_seconds(shards))


def slowest_cell_seconds(cells) -> float:
    """The slowest cell's predicted seconds (cell_seconds); 0 for none."""
    return max((cell_seconds(c) for c in cells), default=0.0)


def stall_seconds(cells) -> float:
    """The stall test's window, in active seconds: STALL_CELLS times the
    slowest cell's prediction, never below STALL_FLOOR_S."""
    return max(STALL_FLOOR_S, STALL_CELLS * slowest_cell_seconds(cells))


class ActiveTime:
    """Seconds a supervisor has been awake since it started: each tick()
    adds the time since the last tick, never more than ACTIVE_STEP_S, so
    a computer asleep for an hour counts as one poll on any platform
    (macOS's monotonic clock stops in sleep; Windows' does not). Reads
    _clock at each tick, so a test can freeze or jump it."""

    def __init__(self) -> None:
        self.last = _clock()
        self.total = 0.0

    def tick(self) -> float:
        now = _clock()
        self.total += min(max(now - self.last, 0.0), ACTIVE_STEP_S)
        self.last = now
        return self.total


class BudgetWatch:
    """A running grid's time budget, in active time. check(progress) is
    called once per poll with anything that changes when a cell finishes
    (the shard status files' stamps, a count of markers); it returns None,
    "stall" (past the budget, no cell finished for the stall window) or
    "ceiling". Inside the budget nothing ends the grid."""

    def __init__(self, cells, budget: float, ceiling: float) -> None:
        self.stall = stall_seconds(cells)
        self.slowest = slowest_cell_seconds(cells)
        self.budget = float(budget)
        self.ceiling = max(float(ceiling), self.budget)
        self.clock = ActiveTime()
        self.progress = object()          # no reading yet: the first counts
        self.since = 0.0                  # active time of the last change

    def check(self, progress):
        now = self.clock.tick()
        if progress != self.progress:
            self.progress, self.since = progress, now
        if now >= self.ceiling:
            return "ceiling"
        if now >= self.budget and now - self.since >= self.stall:
            return "stall"
        return None


def _span(seconds: float) -> str:
    """A time in words: seconds under two minutes, else minutes."""
    return (f"{seconds:.0f} s" if seconds < 120
            else f"{seconds / 60:.0f} min")


def budget_words(watch: BudgetWatch, why: str, shards: list,
                 sized: bool = True) -> str:
    """Which test ended the grid, and what set its limit. The stall test
    names its window, the term that set it (the slowest cell's prediction
    or the floor), when the grid stopped and its budget: the window may
    have begun inside the budget, so "past the budget" alone would say the
    grid ran longer than it did. The ceiling names the term that bound (a
    floor: the hour, a replay week's two hours; "60 min = 6 x 8 min" would
    be false) or the caller's value."""
    if why == "stall":
        k = (f"{STALL_CELLS:g} x the {watch.slowest:.0f} s predicted for "
             "the slowest cell")
        how = (f"the floor, above {k}"
               if watch.stall > STALL_CELLS * watch.slowest else k)
        return (f"no cell had finished for {_span(watch.stall)} ({how}) "
                f"when the grid stopped at {_span(watch.clock.total)} "
                f"(budget {_span(watch.budget)})")
    predicted = expected_seconds(shards)
    model = (f"the {_span(predicted)} the cost model predicts for the "
             f"slowest of {len(shards)} shard(s)")
    if not sized:
        how = "set by the caller"
    elif watch.ceiling > CEILING_SAFETY * predicted:     # a floor bound
        how = f"the floor, above {CEILING_SAFETY:g} x {model}"
    else:
        how = f"{CEILING_SAFETY:g} x {model}"
    return f"the grid reached its ceiling of {_span(watch.ceiling)} ({how})"


def _stderr_tail(err_files: list, n: int = 400) -> str:
    """The tail of the first runner stderr that has anything to say."""
    for p in err_files:
        try:
            txt = Path(p).read_text(errors="replace", encoding="utf-8").strip()
        except Exception:
            continue
        if txt:
            return txt[-n:]
    return ""


def _finished(status_files: list) -> int:
    """Cells reported finished so far, across every shard."""
    n = 0
    for p in status_files:
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict):
            n += len(d)
    return n


def _descendants(pid: int) -> list:
    """Every process below `pid`, deepest last; [] where the tree cannot be
    read (non-POSIX, ps failure)."""
    if os.name != "posix":
        return []
    try:
        r = subprocess.run(["ps", "-Ao", "pid=,ppid="], capture_output=True,
                           text=True, timeout=10)
    except Exception:
        return []
    kids: dict = {}
    for line in r.stdout.splitlines():
        try:
            child, parent = (int(x) for x in line.split())
        except ValueError:
            continue                      # a header or a torn line: skip it
        kids.setdefault(parent, []).append(child)
    out, frontier = [], [pid]
    while frontier:                       # breadth-first, parents before kids
        nxt = []
        for q in frontier:
            for child in kids.get(q, ()):
                if child not in out and child != pid:
                    out.append(child)
                    nxt.append(child)
        frontier = nxt
    return out


def _signal_tree(p, sig) -> None:
    """Signal a runner AND its engine processes (PyBNF's pool would
    otherwise keep its cores).

    The tree is READ before signalling (a dead runner's children are
    reparented and unidentifiable) and the runner goes first, so a pool it
    was growing cannot outlive the sweep. `ps` rather than the runner's
    session: Windows has no killpg and a pool member may change group.
    Terminal Ctrl-C no longer reaches runners (own session): _stop_all reaps
    them, or the next launch's takeover sweep.
    """
    kids = _descendants(p.pid)
    try:
        p.kill() if sig == _SIGKILL else p.terminate()
    except Exception:
        pass
    if os.name == "posix" and _public():
        # the public runner starts a PyBNF process per cell, one that may
        # start between the ps above and the signal; the runner leads its
        # own session (runner_popen_kwargs), so its group reaches it too
        try:
            os.killpg(p.pid, sig)
        except Exception:
            pass
    for child in kids:
        try:
            os.kill(child, sig)
        except Exception:
            pass                          # already gone, or not ours to signal


def _stop_all(procs: list) -> None:
    """Stop every live runner with its engine processes and WAIT for each;
    no exception may skip this."""
    for p in procs:
        try:
            if p.poll() is None:
                _signal_tree(p, _SIGTERM)
        except Exception:
            pass
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            try:
                _signal_tree(p, _SIGKILL)
                p.wait(5)
            except Exception:
                pass
        except Exception:
            pass


def _over_budget(status_files: list, n_cells: int, shards: list,
                 watch: BudgetWatch, why: str, sized: bool) -> str:
    """The reason each cell the time budget ended gets: how far the grid
    got, then which test ended it and what set its limit. Counts lead and
    the whole is cut at 200 characters, as every cell's reason is."""
    done = _finished(status_files)
    return (f"FAIL: time budget: {done} of {n_cells} cells finished; "
            f"{budget_words(watch, why, shards, sized)}")[:200]


def _progress(status_files: list) -> tuple:
    """What changes when a runner finishes a cell: each shard status
    file's stamp (a runner replaces the whole file after every cell, and
    the file only grows). On Windows a stat holds the file open for a
    moment; a runner's replace that meets it is tried again (_replace in
    RUNNER_COMMON, 10 tries 50 ms apart)."""
    out = []
    for p in status_files:
        try:
            st = os.stat(p)
            out.append((st.st_mtime_ns, st.st_size, st.st_ino))
        except OSError:
            out.append(None)
    return tuple(out)


#: what execute() writes beside pf_status.json: how long each cell took in
#: its runner, with what the cost model reads, so cell_seconds can be
#: refitted on each machine and engine. A record of time only: nothing
#: reads it back.
TIMING_NAME = "pf_timing.json"


def _write_timing(workroot: Path, shards: list, status_files: list,
                  public: bool, width, wall: float) -> None:
    """Write TIMING_NAME from the runners' per-cell seconds (each shard's
    <status>.secs.prog): every cell a runner finished, with its shard, its
    n_obs, weeks_dropped and particles, and the grid's engine, width
    (shard_width of the caller's), cores, wall clock and predicted seconds.
    Never fatal: a run never fails here."""
    try:
        engine = "public" if public else "private"
        width = shard_width(width)
        cells = {}
        for i, (shard, sf) in enumerate(zip(shards, status_files)):
            try:
                got = json.loads(Path(str(sf) + ".secs.prog")
                                 .read_text(encoding="utf-8"))
            except (OSError, ValueError):
                got = {}
            if not isinstance(got, dict):
                got = {}
            for c in shard:
                s = got.get(c["key"])
                if isinstance(s, bool) or not isinstance(s, (int, float)):
                    continue
                cells[c["key"]] = {
                    "seconds": float(s), "shard": i,
                    "n_obs": int(c.get("n_obs") or 0),
                    "weeks_dropped": int(c.get("weeks_dropped") or 0),
                    "particles": int(c.get("particles")
                                     or COST_REFERENCE_PARTICLES)}
        predicted = max((sum(cell_seconds(c, engine) for c in s)
                         for s in shards), default=0.0)
        rec = {"engine": engine, "width": int(width), "shards": len(shards),
               "cpus": os.cpu_count(), "platform": sys.platform,
               "cells_planned": sum(len(s) for s in shards),
               "seconds": round(float(wall), 3),
               "predicted_seconds": round(predicted, 3),
               "cells": cells}
        out = Path(workroot) / TIMING_NAME
        tmp = out.parent / (out.name + ".tmp")
        tmp.write_text(json.dumps(rec), encoding="utf-8")
        replace_file(tmp, out)
    except Exception:
        pass


def execute(workroot: Path, timeout: float | None = None,
            width: int | None = None, env: dict | None = None) -> dict:
    """Run the prepared cells sharded across low-priority runner
    subprocesses; return (and write to pf_status.json) the merged
    {cell key: "ok" | "FAIL: ..."}.

    <workroot>/STOP halts runners between cells; every runner is reaped
    before RunStopped is raised. A cell no shard reported becomes a FAIL
    quoting that shard's stderr; no status at all raises with the stderr.
    The time budget (BudgetWatch, in active time): every grid has
    budget_seconds() in full; past it the grid ends once no cell has
    finished for stall_seconds(), and at ceiling_seconds() in any case.
    The runners are then stopped, the cells that finished keep their
    status, every cell of a runner the budget stopped is "FAIL: time
    budget: ..." (how far the grid got and which test ended it), and a
    runner that had already died keeps its own reason. The status is
    returned, so collect pools what finished. When no cell is "ok" it
    raises, after writing pf_status.json (before, every budget end raised
    and wrote no status). `timeout` sets the budget and the ceiling both
    (default: budget_seconds() and ceiling_seconds()); `width` defaults to
    shard_width() (env override, else DEFAULT_SHARD_WIDTH); `env` is the
    runners' environment (runner_popen_kwargs says what None means). Once
    every runner is reaped, the seconds each finished cell took go to
    pf_timing.json (_write_timing), however the grid ended. A runner
    writes a cell's seconds just after the cell ends, and once STOP is
    seen here the runners are ended where they are: a cell that finished
    just before the STOP, before its runner wrote its seconds, has no
    seconds there.
    """
    workroot = Path(workroot)
    out_json = workroot / "pf_status.json"
    cells = json.loads((workroot / "cells.json").read_text(encoding="utf-8"))
    # prepare-stage failures belong to this run's status (-> pf_failures)
    prep_failures = read_prepare_failures(workroot)
    if not cells:
        # nothing to fit is not a failure; prepare's refusals still surface
        out_json.write_text(json.dumps(prep_failures), encoding="utf-8")
        return dict(prep_failures)
    public = _public()
    if public:
        # the public engine's files, from what prepare wrote; a cell it
        # cannot run is a failed cell with its reason, never dropped
        from app.core.engines import lwf
        untranslated = lwf.translate_cells(cells)
        prep_failures = {**prep_failures, **untranslated}
        cells = [c for c in cells if c["key"] not in untranslated]
        if not cells:
            out_json.write_text(json.dumps(prep_failures), encoding="utf-8")
            return dict(prep_failures)
    shards = shard_cells(cells, width)
    sized = not timeout
    if sized:
        budget, ceiling = budget_seconds(shards), ceiling_seconds(shards)
    else:
        budget = ceiling = float(timeout)
    stop = workroot / "STOP"            # the user's flag AND the runners' halt

    # Fits yield to the interactive server; `nice` execs the interpreter, so
    # each Popen is still the real runner. See app/core/proc.py.
    from app.core.proc import low_priority_cmd, low_priority_popen_kwargs
    procs, status_files, err_files, handles = [], [], [], []
    over = None                         # "stall" or "ceiling" once ended
    cut = []                            # per shard: was it stopped by it
    t_wall = time.monotonic()
    try:
        for i, shard in enumerate(shards):
            sj = workroot / f"pf_cells_{i}.json"
            sj.write_text(json.dumps(shard), encoding="utf-8")
            sf = workroot / f"pf_status_{i}.json"
            ef = workroot / f"pf_runner_{i}.err"
            runner = workroot / f"pf_runner_{i}.py"
            # utf-8, which Python reads a script in whatever the locale:
            # the paths in it may hold letters outside ASCII
            runner.write_text(
                lwf.runner_text(lwf.RUNNER, RUNNER_COMMON,
                                cells_json=str(sj), out_json=str(sf),
                                halt_path=str(stop)) if public
                else _RUNNER.format(pybnf_path=str(PYBNF_PF),
                                    common=RUNNER_COMMON,
                                    cells_json=str(sj),
                                    out_json=str(sf),
                                    halt_path=str(stop)),
                encoding="utf-8")
            # stderr to a FILE: an undrained pipe would fill and hang the runner
            fh = open(ef, "w", encoding="utf-8")
            handles.append(fh)
            # own session/process group: see runner_popen_kwargs
            procs.append(subprocess.Popen(
                low_priority_cmd(runner_cmd(runner)),
                stdout=subprocess.DEVNULL, stderr=fh,
                **runner_popen_kwargs(low_priority_popen_kwargs(), env=env)))
            status_files.append(sf)
            err_files.append(ef)
        record_runner_pids(procs)
        watch = BudgetWatch(cells, budget, ceiling)
        while any(p.poll() is None for p in procs):
            if stop.exists():
                raise RunStopped("stopped by user")
            over = watch.check(_progress(status_files))
            if over:
                # ended by the time budget: the finally stops the runners
                # still alive (cut), what finished is kept, the rest of
                # theirs marked below; a runner already dead keeps its own
                # reason
                cut = [p.poll() is None for p in procs]
                break
            _sleep(POLL_S)
    finally:
        _stop_all(procs)                # no orphans, on any exit path
        unrecord_runner_pids(procs)     # stopped: nothing left to sweep
        for fh in handles:
            try:
                fh.close()
            except Exception:
                pass
        if procs:
            _write_timing(workroot, shards, status_files, public, width,
                          time.monotonic() - t_wall)
    if stop.exists():
        # STOP landed before the first poll or after the last runner exited:
        # still a stop, never a status that reads like a finished grid
        raise RunStopped("stopped by user")
    if over:
        # every cell the budget cut off gets one reason: how far the grid
        # got and which test ended it (a run with no status at all too)
        budget_fail = _over_budget(status_files, len(cells), shards, watch,
                                   over, sized)
    elif not any(sf.is_file() for sf in status_files):
        raise RuntimeError(f"PF runner produced no status: "
                           f"{_stderr_tail(err_files)}")
    merged = dict(prep_failures)
    for i, shard in enumerate(shards):
        try:
            part = json.loads(status_files[i].read_text(encoding="utf-8"))
        except Exception:
            part = {}
        if not isinstance(part, dict):
            part = {}
        merged.update(part)
        for c in shard:
            if c["key"] not in part:
                merged[c["key"]] = budget_fail if over and cut[i] else (
                    f"FAIL: shard {i} reported no result for this cell "
                    f"({_stderr_tail([err_files[i]], 120) or 'no stderr'})"
                )[:200]
    out_json.write_text(json.dumps(merged), encoding="utf-8")
    if over and not any(v == "ok" for v in merged.values()):
        # nothing finished to pool: the filter failed as a whole, as a
        # budget end always did, with every cell's reason already written
        raise RuntimeError(budget_fail.removeprefix("FAIL: "))
    return merged


# --- collect ------------------------------------------------------------------

def _cell_statuses(workroot: Path) -> dict:
    """Per-cell fit statuses: pf_status.json (forecast path) over cells_done/
    markers (retro.py's CELL_DONE_DIRNAME, mirrored: retro imports this
    module, not the reverse). {} when neither exists (read every cell)."""
    workroot = Path(workroot)
    out: dict = {}
    done = workroot / "cells_done"
    if done.is_dir():
        for p in done.glob("*.json"):
            try:
                out[p.stem] = str(json.loads(p.read_text(encoding="utf-8"))
                                  .get("status", ""))
            except Exception:
                out[p.stem] = "unreadable marker"
    try:
        merged = json.loads(
            (workroot / "pf_status.json").read_text(encoding="utf-8"))
        if isinstance(merged, dict):
            out.update({k: str(v) for k, v in merged.items()})
    except Exception:
        pass
    return out


def _record_collect_failure(workroot: Path, key: str, msg: str) -> None:
    """Record an assembly-time failure in pf_status.json. Never fatal."""
    try:
        out = Path(workroot) / "pf_status.json"
        try:
            merged = json.loads(out.read_text(encoding="utf-8"))
        except Exception:
            merged = {}
        if not isinstance(merged, dict):
            merged = {}
        merged[key] = msg[:200]
        tmp = out.parent / (out.name + ".tmp")
        tmp.write_text(json.dumps(merged), encoding="utf-8")
        replace_file(tmp, out)
    except Exception:
        pass


def collect_failures(workroot: Path) -> dict:
    """The cells pf_status.json records as not "ok" ({key: reason}), for a
    caller that took its failures from execute's status before collect
    recorded the cells it could not read. {} when there is no readable
    status file. Never fatal."""
    try:
        st = json.loads(
            (Path(workroot) / "pf_status.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(st, dict):
        return {}
    return {str(k): str(v) for k, v in st.items() if v != "ok"}


def record_stage_failure(workroot: Path, stage: str, err,
                         locations=(), tag_of=None) -> dict:
    """Record a raise in one step of the filter (prepare, execute or
    collect) that a caller contains, so the run goes on without the
    filter's samples. Every cell of cells.json not already recorded as
    failed gets "FAIL: <stage>: <err>" in pf_status.json, the prepare
    failures (pf_prepare_failures.json) are folded in as execute folds
    them, and each of `locations` that no cell or prepare failure names
    (prepare refused the run before any location) gets the same reason
    under its cell stem: `tag_of(name)`, the hub's stem by default; a
    custom dataset's caller passes dataset_tag, as prepare names its
    groups. With cells.json unreadable,
    every cell the status records as "ok" gets it too: the filter's
    samples are lost for all of them. The merged pf_status.json then keeps
    the run's fit trees as evidence (reclaim.workroot_failures) and the
    pages name each cell or location with the reason. Returns the entries
    that are not "ok"; never fatal."""
    workroot = Path(workroot)
    why = f"FAIL: {stage}: {str(err) or type(err).__name__}"[:200]
    try:
        status = {**read_prepare_failures(workroot)}
    except Exception:
        status = {}
    try:
        cur = json.loads(
            (workroot / "pf_status.json").read_text(encoding="utf-8"))
        if isinstance(cur, dict):
            status.update({str(k): str(v) for k, v in cur.items()})
    except Exception:
        pass
    try:
        cells = json.loads((workroot / "cells.json").read_text(encoding="utf-8"))
        keys = [str(c["key"]) for c in cells]
    except Exception:
        keys = None
    if keys is None:
        keys = [k for k, v in status.items() if v == "ok"]
    for key in keys:
        if status.get(key, "ok") == "ok":
            status[key] = why
    stem = tag_of or _hub_tag
    tags = [stem(str(loc)) for loc in locations or ()]
    for tag in tags:
        # recorded already: the location itself or one of its cells
        # (<tag>_r<rep>); not a location whose stem only begins so
        # ("Adult" vs "Adult rural"), nor another location's own stem
        # that reads like a cell ("Adult" vs "Adult r1")
        cell = re.compile(re.escape(tag) + r"_r\d+")
        if not any(k == tag or (cell.fullmatch(k) and k not in tags)
                   for k in status):
            status[tag] = why
    try:
        out = workroot / "pf_status.json"
        tmp = out.parent / (out.name + ".tmp")
        tmp.write_text(json.dumps(status), encoding="utf-8")
        replace_file(tmp, out)
    except Exception:
        pass
    return {k: v for k, v in status.items() if v != "ok"}


def _save_cloud(workroot: Path, c: dict) -> None:
    """Copy the cell's ending cloud to save_state_to (it outlives the prune).
    A missing cloud is recorded in STATE_MISSING_NAME; the cell is still
    pooled, only the carry is lost."""
    src = Path(c.get("state_file") or "")
    dest = Path(c["save_state_to"])
    if src.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return
    rec = Path(workroot) / STATE_MISSING_NAME
    try:
        cur = json.loads(rec.read_text(encoding="utf-8")) if rec.is_file() else {}
    except Exception:
        cur = {}
    cur[c["key"]] = f"no cloud file at {src}"
    rec.write_text(json.dumps(cur, sort_keys=True), encoding="utf-8")


def _read_trajectory(path: Path):
    """One private-engine trajectory as np.genfromtxt reads it. np.loadtxt
    reads a well-formed file to the same array, bit for bit, in about half
    the time; anything it refuses (a token that is not a number, a ragged
    row) goes to np.genfromtxt, whose array or error stands as before."""
    import numpy as np
    try:
        return np.loadtxt(path)
    except Exception:
        return np.genfromtxt(path)


class Draws(dict):
    """collect's samples per location. `rescale` holds, per location, one
    (newest report, the fit's own median for that week, whether the draws
    were rescaled) per fit read (app/core/rescale.py record)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.rescale: dict = {}


def collect(workroot: Path) -> Draws:
    """Forecast samples per location: replicate-pooled, anchored at origin.

    Only cells whose status is ok (or unrecorded) are read. A cell that
    cannot be read is recorded as a failure in pf_status.json and skipped,
    so one dead cell cannot cost the others their samples: a torn
    trajectory (empty, one row, ragged), a cell that left no forecast
    output, and a trajectory too short for its recorded trim.

    Each cell is read by what it holds: the public engine's Results/LWF
    tables (lwf.cell_blocks) or the private engine's trajectory, anchored
    alike (_pool)."""
    from app.core.engines import lwf
    cells = json.loads((workroot / "cells.json").read_text(encoding="utf-8"))
    status = _cell_statuses(workroot)
    by_loc = Draws()
    for c in cells:
        st = status.get(c["key"])
        if st is not None and st != "ok":
            continue              # a recorded failure has nothing to pool
        if lwf.has_outputs(c):
            try:
                origin, as_of, horizons = lwf.cell_blocks(c)
            except lwf.Unreadable as e:
                _record_collect_failure(
                    workroot, c["key"],
                    f"FAIL: {e}; the cell is excluded from assembly")
                continue
            _pool(by_loc, c, origin, as_of, horizons)
            continue
        runs = Path(c["dir"]) / "out" / "Results" / "PF" / "Runs"
        tr_files = sorted(runs.glob("*traj_noise*"))
        if not tr_files:
            _record_collect_failure(
                workroot, c["key"],
                "FAIL: no forecast output (no *traj_noise* trajectory under "
                "out/Results/PF/Runs, no Results/LWF tables); the cell is "
                "excluded from assembly")
            continue
        try:
            tr = _read_trajectory(tr_files[0])
        except Exception as e:
            _record_collect_failure(
                workroot, c["key"],
                f"FAIL: trajectory {tr_files[0].name} unreadable ({e}); "
                "the cell is excluded from assembly")
            continue
        if tr.ndim < 2:
            # empty -> shape (0,), one row -> 1-D; a real one is particles x weeks
            _record_collect_failure(
                workroot, c["key"],
                f"FAIL: trajectory {tr_files[0].name} is torn "
                f"({'empty' if tr.size == 0 else 'a single row'}); "
                "the cell is excluded from assembly")
            continue
        if c.get("save_state_to"):
            _save_cloud(workroot, c)
        n = c["n_obs"]
        k = int(c.get("weeks_dropped", 0) or 0)
        # The fit origin's column. With no interior gap it is n-1 whichever
        # way the engine lays columns out. With a gap (a week missing inside
        # the fit window, so the .exp offsets skip) one column per WEEK puts
        # it at the last week offset, one per .exp ROW at n-1: the width
        # tells them apart, and a width that is neither is refused rather
        # than read at a guessed week.
        lwo = int(c.get("last_week_offset", n - 1))
        col = n - 1
        if lwo != n - 1:
            if tr.shape[1] == lwo + k + 5:
                col = lwo
            elif tr.shape[1] != n + k + 4:
                _record_collect_failure(
                    workroot, c["key"],
                    f"FAIL: trajectory {tr_files[0].name} has "
                    f"{tr.shape[1]} columns; a gapped series needs "
                    f"{lwo + k + 5} (one per week) or {n + k + 4} (one "
                    "per data row); the cell is excluded from assembly")
                continue
        # Horizons are AS-OF-relative: with k trimmed weeks the conf asked for
        # pf_forecast_intervals = 4 + k, so horizon h is column col+k+h and
        # the as-of week is col+k. The anchor pair (last_observed, median of
        # the origin column) is still the fit origin's.
        need = col + 1 + k + 4
        if tr.shape[1] < need:
            # a recorded trim the engine did not extend the forecast for
            _record_collect_failure(
                workroot, c["key"],
                f"FAIL: trajectory {tr_files[0].name} has {tr.shape[1]} "
                f"columns, {need} needed for weeks_dropped={k}: the engine "
                "did not extend the forecast for the trim; the cell is "
                "excluded from assembly")
            continue
        _pool(by_loc, c, tr[:, col], tr[:, col + k],
              [tr[:, col + k + h] for h in (1, 2, 3, 4)])
    return by_loc


def _pool(by_loc: Draws, c: dict, origin, as_of, horizons) -> None:
    """Anchor one cell's draws at its fit origin and add them to its
    location's pool. origin: the fit origin's column; as_of: the as-of
    week's; horizons: as-of-relative weeks 1 to 4. Either engine's cells
    come through here, so both are anchored by the one rule, and both
    fits' factors are kept on by_loc (Draws.rescale)."""
    import numpy as np
    med = float(np.median(origin[np.isfinite(origin)]))
    last = float(c["last_observed"])
    # The anchor ratio needs a positive count at both ends: a newest week
    # that reads 0 would make the scale 0 and every sample at every
    # horizon 0. The filter has already conditioned on that 0 through its
    # likelihood, so its forecast draws are kept as they are. The as-of
    # block is still pinned to the report (0): the Oracle step's m_0, the
    # horizon -1 row and the retro map baseline all read it as y_T. Not
    # when weeks were trimmed: the as-of week is then a forecast, and the
    # 0 is an earlier week's report.
    applied = last > 0 and med > 0
    scale = last / med if applied else 1.0
    back = int(c.get("weeks_dropped", 0) or 0)
    origin_scale = scale if (last > 0 or back > 0) else 0.0
    by_loc.rescale.setdefault(c["location"], []).append(
        (last, med, applied, back))
    # Canonical keys (app.core.horizons): anchor under hz.ORIGIN, physical
    # week h under hub label h-1 (an anchor keyed "0" would shift every
    # submitted row a week early).
    d = by_loc.setdefault(c["location"],
                          {hz.ORIGIN: [], **{h: [] for h in hz.HORIZONS}})
    d[hz.ORIGIN].extend((as_of * origin_scale).tolist())
    for h in (1, 2, 3, 4):
        d[str(h - 1)].extend((horizons[h - 1] * scale).tolist())
