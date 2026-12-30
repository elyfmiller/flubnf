"""CONSOLE (`flubnf doctor`): environment diagnostics; network checks only with --online.

`flubnf doctor` runs cheap, never-destructive checks (which engine runs:
public, the default, or private, the fallback; Python, the console's
packages, the engine venv and PyBNF fork, the NumPy 2.0 / pybnf patch, the
FluSight hub clone, BNG2.pl and the Perl that runs it, disk space) and
prints a pass/warn/fail report,
so a broken install shows before a long run can blow up midway. It reads no
config: every path comes from flubnf.settings (the FLUBNF_* variables, then
the install's record, .flubnf.env or .flubnf.env.cmd), and the paths row says
where each came from.
"""

from __future__ import annotations

import importlib
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Status(Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class CheckResult:
    name: str
    status: Status
    detail: str = ""
    hint: str = ""

    def short(self) -> str:
        return f"[{self.status.value}] {self.name}: {self.detail}"


@dataclass
class DoctorReport:
    checks: list[CheckResult] = field(default_factory=list)

    def add(self, c: CheckResult) -> None:
        self.checks.append(c)

    @property
    def n_fail(self) -> int:
        return sum(1 for c in self.checks if c.status is Status.FAIL)

    @property
    def n_warn(self) -> int:
        return sum(1 for c in self.checks if c.status is Status.WARN)

    @property
    def healthy(self) -> bool:
        return self.n_fail == 0


# ---------------------------------------------------------------------------
# Check primitives — each returns CheckResult
# ---------------------------------------------------------------------------
def _check_python() -> CheckResult:
    major, minor = sys.version_info[:2]
    ver = sys.version.split()[0]
    if (major, minor) < (3, 10):
        return CheckResult("python", Status.FAIL, f"{ver} — requires 3.10+",
                           "Install Python 3.10 or newer and recreate the venv.")
    if (major, minor) >= (3, 13):
        return CheckResult("python", Status.WARN, f"{ver} — untested above 3.12",
                           "CI runs 3.11 and 3.12; newer is unverified.")
    return CheckResult("python", Status.OK, ver)


def _check_platform() -> CheckResult:
    return CheckResult("platform", Status.OK, f"{platform.system()} "
                       f"{platform.release()} ({platform.machine()})")


_REQUIRED_PACKAGES: tuple[tuple[str, str], ...] = (
    # (import_name, friendly_name): pyproject's runtime dependencies
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("typer", "typer"),
    ("rich", "rich"),
)

# pybnf/bngsim live in the ENGINE venv (two-venv architecture), so they are
# probed there, with the engine's python, never imported in this (console)
# venv. The engine is optional: without it the console runs Groundhog-only,
# so an ABSENT engine is a WARN; a present engine that cannot import is a
# FAIL.

#: The console's own readiness probe (setup.ps1 / FluBNF.bat): pybnf is
#: loaded off the fork checkout, as the fit runners load it.
ENGINE_PROBE = ("import sys; sys.path.insert(0, {pybnf!r}); import bngsim; "
                "from pybnf.pf import ParticleFilter; print(bngsim.__version__)")

# Every private engine remedy below names this machine's installer through
# app.core.engine_build (archive_step, setup_step): Windows has FluBNF.bat
# and no setup_engine.sh. `platform` is sys.platform unless a test passes one.
def _engine_absent_hint(platform: str | None = None) -> str:
    from app.core import engine_build as _eb
    return ("Optional: without the engine the console runs Groundhog-only. "
            f"To add the particle filter, {_eb.archive_step(platform)} (or "
            "set FLUBNF_PY_ENGINE and FLUBNF_PYBNF), then re-run doctor.")


def _engine_venv_hint(platform: str | None = None) -> str:
    from app.core import engine_build as _eb
    return (f"To reinstall the engine venv, {_eb.setup_step(platform)}, "
            "then re-run doctor.")


def _check_engine_choice() -> "CheckResult":
    """Which engine runs, and where the choice comes from
    (settings.engine_source): the environment, the install's record or
    the default. A value that names no engine is a WARN (the public
    engine runs), and so is an environment that names the other engine
    than the record (runner._engine_record_problem)."""
    from flubnf import settings
    name = "engine"
    where, raw = settings.engine_source()
    problems, hint = [], ""
    if settings.engine_value_unknown(raw):
        from app.core import engine_build as _eb
        shown = str(raw).replace('"', "").strip()
        problems.append(f'FLUBNF_ENGINE is "{shown}", which names no engine: '
                        "the public engine, the default, runs")
        hint = ("To choose one for this copy, run "
                f"{_eb.switch_step('public', short=True)} (the default) or "
                f"{_eb.switch_step('private', short=True)} (the fallback)"
                + (", and unset FLUBNF_ENGINE in this Terminal."
                   if where == "environment" else "."))
    try:
        from app.core import runner
        mismatch = runner._engine_record_problem()
    except Exception:  # noqa: BLE001
        mismatch = ""
    if mismatch:
        problems.append(mismatch)
    if problems:
        return CheckResult(name, Status.WARN, "; ".join(problems), hint)
    if settings.engine_choice() == "private":
        src = "the environment" if where == "environment" else where
        return CheckResult(name, Status.OK,
                           f"private (the fallback, FLUBNF_ENGINE=private "
                           f"from {src}): the lab's PyBNF fork, fit_type = pf")
    return CheckResult(name, Status.OK,
                       "public (the default): lanl/PyBNF's job_type = lwf")


def _check_paths() -> "CheckResult":
    """The folders and programs this process uses, one a line, each with
    where it came from (settings.path_source): the environment, the
    install's record or the default place. A record that names another path
    than the environment is said. WARN when a path named by either is not
    there, and when a line of the record can only be followed by a shell:
    an open from the launcher uses it, a Terminal start does not."""
    from flubnf import settings
    record = settings.record_file(settings.INSTALL_ROOT).name
    rows = [("FluSight data", "FLUBNF_HUB", settings.HUB),
            ("BNG2.pl", "FLUBNF_BNG", settings.BNG)]
    if settings.engine_public():
        rows.append(("engine Python", "FLUBNF_PY_ENGINE_PUBLIC",
                     settings.py_engine_public()))
    else:
        rows += [("engine Python", "FLUBNF_PY_ENGINE", settings.PY_ENGINE),
                 ("PyBNF fork", "FLUBNF_PYBNF", settings.PYBNF)]
    lines, hints, unread = [], [], []
    for words, var, used in rows:
        src, recorded = settings.path_source(var), settings.recorded_path(var)
        where = {"environment": f"{var} in the environment",
                 "default": "the usual place"}.get(src, f"{var} in {src}")
        named = Path(settings.named_path(var)).expanduser()
        if src == "default":
            if var in settings.record_unread():
                unread.append(var)
        elif var == "FLUBNF_PYBNF" and Path(used) != named:
            # settings._first_checkout passes over a folder with no engine
            where = f"found here; {where} names {named}, which holds no engine"
        elif not Path(used).exists():
            where += "; not there"
            hints.append(f"Correct {where.split(';')[0]}, remove it to use "
                         "the usual place, or run setup again.")
        if src == "environment" and recorded and Path(recorded) != Path(used):
            where += f"; {record} names {recorded}"
        lines.append(f"{words}: {used} ({where})")
    if unread:
        load = (f"call {record}" if record.endswith(".cmd")
                else f". ./{record}")
        names = ", ".join(unread)
        lines.append(f"{record} sets {names} in a way only the launcher can "
                     "follow, so this Terminal does not use it")
        hints.append(f"Write {names} in {record} as one whole path on a line "
                     f"of its own, or run `{load}` in the FluBNF folder first.")
    return CheckResult("paths", Status.WARN if hints else Status.OK,
                       "\n".join(lines), " ".join(hints))


def _check_public_venv() -> "CheckResult":
    """The public engine (the default): whether its venv holds what
    engine-requirements.txt names, checked as the fit preflight checks it
    (scripts/engine_lock.py check, in that venv's Python)."""
    from app.core.engines import lwf
    name = "public engine venv"
    if not lwf.engine_available():
        return CheckResult(name, Status.WARN, f"{lwf.python()} missing",
                           lwf.engine_missing_message())
    ok, line = lwf.lock_check(force=True)
    if not ok:
        return CheckResult(name, Status.FAIL, line,
                           f"To bring it up to {lwf.LOCK_NAME}, "
                           f"{lwf._setup_step()}, then re-run doctor.")
    return CheckResult(name, Status.OK, line)


def _check_engine_venv() -> "CheckResult":
    """Whether the engine venv can import what a fit needs, probed exactly
    as the console probes it: the engine python, the fork on sys.path,
    `import bngsim; from pybnf.pf import ParticleFilter`. The public
    engine's venv when the public engine runs (the default)."""
    from flubnf.settings import PY_ENGINE, PYBNF, engine_public
    if engine_public():
        return _check_public_venv()
    if not Path(PY_ENGINE).exists():
        return CheckResult("engine venv", Status.WARN,
                           f"{PY_ENGINE} missing (set FLUBNF_PY_ENGINE)",
                           _engine_absent_hint())
    try:
        r = subprocess.run([str(PY_ENGINE), "-c",
                            ENGINE_PROBE.format(pybnf=str(PYBNF))],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return CheckResult("engine venv", Status.FAIL,
                           f"could not run {PY_ENGINE}: {e}")
    if r.returncode != 0:
        return CheckResult("engine venv", Status.FAIL,
                           "bngsim / pybnf.pf not importable in the engine "
                           f"venv: {(r.stderr or '')[-120:]}",
                           _engine_venv_hint())
    return CheckResult("engine venv", Status.OK,
                       f"bngsim {r.stdout.strip()}")


def _check_pf_engine() -> "CheckResult":
    """The PyBNF fork, tested by the file that carries fit_type = pf.

    Not by importing pybnf: stock PyBNF imports fine and cannot filter.
    Under the public engine (the default) the fork is the private engine,
    the fallback: said, never a WARN or a FAIL.
    """
    from app.core.engines import pf as _pf
    from flubnf.settings import PYBNF, engine_public, private_engine_installed
    if engine_public():
        if private_engine_installed():
            said = f"installed at {PYBNF}"
        else:
            from app.core import engine_build as _eb
            said = ("not installed (needed only after "
                    f"{_eb.switch_step('private', short=True)})")
        return CheckResult("PyBNF fork (fit_type=pf)", Status.OK,
                           "the private engine (the fallback), not used "
                           f"here: {said}")
    if not _pf.engine_available():
        # no checkout at all: the engine is simply not installed (WARN);
        # a checkout without pf.py is a broken install (FAIL)
        if not Path(_pf.PYBNF_PF).exists():
            return CheckResult("PyBNF fork (fit_type=pf)", Status.WARN,
                               _pf.engine_missing_message(),
                               _engine_absent_hint())
        return CheckResult("PyBNF fork (fit_type=pf)", Status.FAIL,
                           _pf.engine_missing_message(),
                           f"{_pf.engine_fix()} Then re-run doctor.")
    if not _pf.engine_current():
        return CheckResult("PyBNF fork (fit_type=pf)", Status.FAIL,
                           _pf.engine_stale_message(),
                           f"{_pf.engine_update_hint()} Then re-run doctor.")
    return CheckResult("PyBNF fork (fit_type=pf)", Status.OK, str(PYBNF))


def _check_engine_build() -> "CheckResult":
    """Which engine build the fork checkout is (branch and commit, from git
    or an archive's VERSION stamp) and whether it is the production build.
    Another build is a WARN, never a FAIL: research runs may use one. So is
    a checkout git will not read (git missing, a folder another account
    owns): its build cannot be named, and git's own reason is the detail."""
    from app.core import engine_build as _eb
    b = _eb.engine_build()
    name = "PyBNF engine build"
    if b.get("engine") == "public":
        if _eb.is_production(b):
            return CheckResult(name, Status.OK,
                               f"{_eb.label(b)}, the pinned public build "
                               "(read from pip's record of its wheel)")
        return CheckResult(name, Status.WARN,
                           _eb.warning(b) or "the public engine's build is "
                           "not the pinned one", _eb.fix(b))
    where = b.get("path") or "the engine folder"
    if b.get("source") == "unreadable":
        return CheckResult(name, Status.WARN, _eb.warning(b), _eb.fix(b))
    if not _eb.known(b):
        if not Path(where).is_dir():
            return CheckResult(name, Status.WARN, f"no engine at {where}",
                               _engine_absent_hint())
        return CheckResult(name, Status.WARN,
                           f"unknown: {where} has no .git and no VERSION "
                           "stamp",
                           "To re-install the engine from its archive, "
                           f"which carries the stamp, {_eb.archive_step()}.")
    how = "git" if b["source"] == "git" else "the archive's VERSION file"
    if _eb.is_production(b):
        return CheckResult(name, Status.OK,
                           f"{_eb.label(b)}, the production build "
                           f"(read from {how})")
    from app.core import engine_update as _eu
    return CheckResult(name, Status.WARN,
                       f"{_eb.warning(b).rstrip('.')} (read from {how}).",
                       " ".join(x for x in (_eu.last_note(b), _eb.fix(b))
                                if x))


#: what a hub clone must hold to forecast at all: truth and its vintages
#: (a sparse checkout can lack either)
HUB_DATA_DIRS = ("target-data", "auxiliary-data/target-data-archive")


def _hub_setup_step(platform: str | None = None) -> str:
    """The setup step that makes or widens the sparse hub clone on this
    machine (the script app.ui.templating._hub_setup_words names):
    setup.ps1 on Windows, ./setup.sh elsewhere."""
    script = "setup.ps1" if (platform or sys.platform) == "win32" else "./setup.sh"
    return f"Run {script}: it makes or widens the sparse clone, about 150 MB."


def _is_clone(hub: Path) -> bool:
    """Whether the hub folder is a git clone of its own: git takes it as
    its top level. Its .git can be a file (a worktree or a submodule); an
    empty or broken .git folder is no clone, and git then answers for any
    repository around the folder. When git cannot be asked, a .git there
    counts, as setup.sh counts it."""
    if not (hub / ".git").exists():
        return False
    r = _git_toplevel(hub)
    if r is None:
        return True
    top = r.stdout.strip()
    if r.returncode != 0 or not top:
        return False
    try:
        return Path(top).samefile(hub)
    except OSError:
        return False


def _git_toplevel(hub: Path):
    """git's answer to `git -C <hub> rev-parse --show-toplevel` (the
    CompletedProcess), or None when git cannot be asked."""
    try:
        return subprocess.run(["git", "-C", str(hub), "rev-parse",
                               "--show-toplevel"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=15, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None


def _git_refuses_owner(hub: Path) -> tuple[str, str]:
    """(git's first line, the folder git asks to mark safe) when git will
    not read the clone at the hub folder because another account owns it
    (git's "dubious ownership": a folder another account or an
    administrator made, or one on some external drives), else ("", "").

    git's refusal ends with its own fix, `git config --global --add
    safe.directory <folder>`, in every language git speaks. It counts
    only when that folder is the hub itself: a folder inside another
    account's clone is no clone of its own."""
    if not (hub / ".git").exists():
        return "", ""
    r = _git_toplevel(hub)
    if r is None or r.returncode == 0:
        return "", ""
    lines = [ln.strip() for ln in (r.stderr or "").splitlines()
             if ln.strip()]
    safe = next((ln.split("safe.directory", 1)[1].strip() for ln in lines
                 if ln.startswith("git config")
                 and "safe.directory" in ln), "")
    if len(safe) > 1 and safe[0] == safe[-1] == "'":
        safe = safe[1:-1].replace("'\\''", "'")   # git's shell quoting
    if not safe:
        return "", ""
    try:
        if not Path(safe.removeprefix("%(prefix)/")).samefile(hub):
            return "", ""
    except OSError:
        return "", ""
    said = lines[0]
    return (said[len("fatal: "):] if said.startswith("fatal: ") else said,
            safe)


def _check_hub(platform: str | None = None) -> CheckResult:
    """The FluSight hub clone (settings.HUB, FLUBNF_HUB), tested by its
    folders, not by the clone existing. Without truth and its vintages
    nothing runs (FAIL). Without the comparators' forecasts
    (settings.HUB_DIRS, model-output/) forecasts run but scoring and
    retrospectives cannot (WARN)."""
    from flubnf.settings import HUB, HUB_DIRS
    hub = Path(HUB)
    step = _hub_setup_step(platform)
    if not hub.is_dir():
        return CheckResult(
            "FluSight hub", Status.FAIL, f"no clone at {hub}",
            f"{step} Or set FLUBNF_HUB to an existing clone.")
    missing = [d for d in HUB_DATA_DIRS if not (hub / d).is_dir()]
    if missing:
        lacks = f"{hub} lacks {', '.join(missing)}"
        if _is_clone(hub):
            # git's own step as well: it widens a sparse clone on any
            # system, whatever the setup script there looks for. Alone on
            # the last line: a pasted "target-data," names another folder.
            return CheckResult(
                "FluSight hub", Status.FAIL, lacks,
                f"{step} Or set FLUBNF_HUB to an existing clone. Or widen "
                "this clone with git:\n"
                f"    git -C \"{hub}\" sparse-checkout add auxiliary-data "
                "target-data")
        said, safe = _git_refuses_owner(hub)
        if said:
            # a clone git will not read: not "not a git clone", and
            # moving it aside is no fix. git's own step, alone on the last
            # line, as above
            return CheckResult(
                "FluSight hub", Status.FAIL, lacks,
                f"git will not read this clone ({said}): the folder is not "
                "owned by your account, as with a folder another account "
                "or an administrator made, or one on some external drives. "
                "If you trust it, let git read it with the line below, "
                f"then {step[:1].lower()}{step[1:]} Or set FLUBNF_HUB to "
                "an existing clone.\n"
                f"    git config --global --add safe.directory \"{safe}\"")
        # Not a clone: git -C would walk up to any repository around it.
        # setup.sh clones into an empty folder; setup.ps1 into none.
        try:
            empty = not any(hub.iterdir())
        except OSError:
            empty = False
        if (platform or sys.platform) == "win32" or not empty:
            return CheckResult(
                "FluSight hub", Status.FAIL, lacks,
                "The folder is there but is not a git clone, so setup "
                "cannot fetch the data into it. Move or rename it first. "
                f"{step} Or set FLUBNF_HUB to an existing clone.")
        return CheckResult(
            "FluSight hub", Status.FAIL, lacks,
            f"{step} Or set FLUBNF_HUB to an existing clone.")
    comparators = [d for d in HUB_DIRS if d.startswith("model-output/")
                   and not (hub / d).is_dir()]
    if comparators:
        return CheckResult(
            "FluSight hub", Status.WARN,
            f"{hub} lacks {', '.join(comparators)}: forecasts run, but "
            "scoring and retrospectives need these comparators",
            f"{step} Or press Update data on the console's Data tab, "
            "which adds them.")
    return CheckResult("FluSight hub", Status.OK, str(hub))


def _check_imports() -> list[CheckResult]:
    out: list[CheckResult] = []
    for mod, friendly in _REQUIRED_PACKAGES:
        try:
            ver = getattr(importlib.import_module(mod), "__version__", "?")
            out.append(CheckResult(f"import {friendly}", Status.OK, ver))
        except Exception as e:  # noqa: BLE001
            out.append(CheckResult(f"import {friendly}", Status.FAIL, str(e),
                                   f"pip install {friendly}"))
    return out


def _check_numpy2_pybnf() -> CheckResult:
    """The NumPy 2.0 / pybnf incompat patches: np.Inf -> np.inf, and
    `nbinom.rvs(...)` -> `float(nbinom.rvs(..., size=1)[0])` to coerce
    the 0-d / array returns the new SciPy emits.
    """
    # The engine's pybnf, read as a file: the fork checkout the runners put
    # first on sys.path, else a pybnf this venv happens to carry. pybnf is
    # an engine-venv package, so neither being present means the engine is
    # absent (WARN; the console runs Groundhog-only), not a broken install.
    # On the public engine the fork is not used, as _check_pf_engine says.
    from flubnf.settings import PYBNF, engine_public
    if engine_public():
        return CheckResult("pybnf NumPy 2.0 patch", Status.OK,
                           "not used: the public engine runs lanl/PyBNF's "
                           "job_type = lwf")
    alg_path = Path(PYBNF) / "pybnf" / "algorithms.py"
    if not alg_path.is_file():
        try:
            from pybnf import algorithms as _alg
            alg_path = Path(_alg.__file__)
        except Exception:
            return CheckResult(
                "pybnf NumPy 2.0 patch", Status.WARN,
                f"no engine pybnf (no {alg_path}); cannot verify patch",
                _engine_absent_hint(),
            )
    try:
        import numpy as _np
        if int(_np.__version__.split(".")[0]) < 2:
            return CheckResult(
                "pybnf NumPy 2.0 patch", Status.OK,
                "numpy<2 — patch unnecessary",
            )
    except Exception:
        pass
    # Grep the engine's pybnf/algorithms.py for np.Inf occurrences.
    try:
        src = alg_path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:  # noqa: BLE001
        return CheckResult(
            "pybnf NumPy 2.0 patch", Status.WARN,
            f"could not read pybnf/algorithms.py: {e}",
        )
    if "np.Inf" in src:
        return CheckResult(
            "pybnf NumPy 2.0 patch", Status.FAIL,
            "pybnf/algorithms.py still contains `np.Inf` (broken under "
            "NumPy 2.0)",
            "Run the CI patch script or manually replace np.Inf with np.inf",
        )
    # nbinom patch check
    if "nbinom.rvs(n=self.r, p=self.prob)" in src:
        return CheckResult(
            "pybnf NumPy 2.0 patch", Status.FAIL,
            "pybnf/algorithms.py uses scalar nbinom.rvs (returns 0-d "
            "array under SciPy 1.11+, breaks float assignment)",
            "Wrap with: float(stats.nbinom.rvs(n=..., p=..., size=1)[0])",
        )
    return CheckResult("pybnf NumPy 2.0 patch", Status.OK, "patches applied")


def _check_bng() -> CheckResult:
    """BNG2.pl at settings.BNG (FLUBNF_BNG, else the conventional places)."""
    from flubnf.settings import BNG as _BNG
    bng_cmd = Path(_BNG)
    if bng_cmd.exists():
        return CheckResult(
            "BNG2.pl", Status.OK, str(bng_cmd),
        )
    # Try fallback discovery via bionetgen package.
    # (this platform's bundle first: bng-mac's binaries do not run on Linux)
    try:
        import bionetgen
        from flubnf.settings import bng_platform_dirs
        for plat in bng_platform_dirs():
            candidate = Path(bionetgen.__file__).parent / plat / "BNG2.pl"
            if candidate.exists():
                return CheckResult(
                    "BNG2.pl", Status.WARN,
                    f"configured path missing; found at {candidate}",
                    f"Set FLUBNF_BNG to {candidate}.",
                )
    except Exception:
        pass
    return CheckResult(
        "BNG2.pl", Status.FAIL,
        f"not found at {bng_cmd}",
        "Install bionetgen (`pip install bionetgen`) and set FLUBNF_BNG "
        "to its BNG2.pl.",
    )


def _check_perl() -> CheckResult:
    """Perl for BNG2.pl, found as the fit preflight finds it
    (pf.perl_available; on Windows a native perl, also off this window's
    PATH). Every fit runs BNG2.pl at preparation, so a missing Perl is a
    FAIL when an engine is installed. With none it is a WARN: the console
    still runs and forecasts with Groundhog, but the Sandbox's Check runs
    BNG2.pl too, engine or not, to build the network and set the counts."""
    from app.core.engines import pf as _pf
    perl = _pf.resolve_perl()
    if perl:
        return CheckResult("Perl", Status.OK, perl)
    unusable = _pf.perl_unusable()
    detail = (f"{unusable[0]} is not a Windows perl" if unusable
              else "not found on PATH")
    if not _pf.engine_available():
        return CheckResult("Perl", Status.WARN,
                           f"{detail} (fits and the Sandbox's Check need "
                           "it; no engine here)",
                           _pf.perl_missing_message())
    return CheckResult("Perl", Status.FAIL, f"{detail}: every fit is refused",
                       _pf.perl_missing_message())


def _check_disk_space(path: Path) -> CheckResult:
    try:
        usage = shutil.disk_usage(path)
    except Exception as e:  # noqa: BLE001
        return CheckResult("disk space", Status.WARN, str(e))
    free_gb = usage.free / (1024 ** 3)
    if free_gb < 2.0:
        return CheckResult("disk space", Status.FAIL,
                           f"{free_gb:.1f} GB free at {path}",
                           "PyBNF runs need a few GB scratch; free up disk.")
    if free_gb < 10.0:
        return CheckResult("disk space", Status.WARN,
                           f"{free_gb:.1f} GB free at {path}",
                           "Plenty for a single week; the console's Storage "
                           "page (/storage) shows what can be cleared.")
    return CheckResult("disk space", Status.OK, f"{free_gb:.0f} GB free")


#: The network services the product reads, probed with --online: the Delphi
#: Epidata API (NREVSS, ILINet and FluSurv, for donor-bank builds and
#: verification) and GitHub (where setup clones the FluSight hub and the
#: console pulls it).
ONLINE_ENDPOINTS: tuple[tuple[str, str], ...] = (
    ("Delphi Epidata reachable", "https://api.delphi.cmu.edu/epidata/"),
    ("GitHub reachable", "https://github.com/cdcepi/FluSight-forecast-hub"),
)


def _check_reachable(name: str, url: str) -> CheckResult:
    """Optional network check — only runs in --online mode. Any HTTP answer
    below 500 means the host is reachable; 5xx is a WARN (the service is
    having trouble), no answer at all a FAIL."""
    import urllib.error
    import urllib.parse
    import urllib.request
    host = urllib.parse.urlsplit(url).netloc
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "flubnf-doctor"})
    try:
        with urllib.request.urlopen(req, timeout=10.0) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # noqa: BLE001
        return CheckResult(name, Status.FAIL, f"{type(e).__name__}: {e}",
                           "Check the network connection.")
    if code >= 500:
        return CheckResult(name, Status.WARN, f"HTTP {code} from {host}",
                           f"{host} may be having issues; retry later.")
    return CheckResult(name, Status.OK, f"HEAD {host}: {code}")


# ---------------------------------------------------------------------------
# Top-level orchestration
# ---------------------------------------------------------------------------
def _disk_path() -> Path:
    """Where the console writes: app/state when it exists, else the repo."""
    repo = Path(__file__).resolve().parents[1]
    state = repo / "app" / "state"
    return state if state.is_dir() else repo


def run_doctor(*, online: bool = False) -> DoctorReport:
    """Run all checks and return a DoctorReport.

    Every check runs even after a failure, so all problems show in one pass.
    `online=True` adds the network checks (ONLINE_ENDPOINTS).
    """
    rep = DoctorReport()
    rep.add(_check_engine_choice())      # which engine runs, and from where
    rep.add(_check_paths())              # which folders, and from where
    rep.add(_check_python())
    rep.add(_check_platform())
    for c in _check_imports():
        rep.add(c)
    rep.add(_check_numpy2_pybnf())
    rep.add(_check_engine_venv())        # can the engine venv import at all
    rep.add(_check_pf_engine())          # and does the fork carry pf.py
    rep.add(_check_engine_build())       # which build, and is it production
    rep.add(_check_hub())                # truth + vintages for scoring
    rep.add(_check_bng())
    rep.add(_check_perl())               # what runs BNG2.pl
    rep.add(_check_disk_space(_disk_path()))
    if online:
        for name, url in ONLINE_ENDPOINTS:
            rep.add(_check_reachable(name, url))
    return rep
