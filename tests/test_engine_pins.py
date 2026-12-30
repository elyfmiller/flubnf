"""What an engine venv must hold, and what a run records of it.

scripts/engine_lock.py check compares every package the lock pins with what
pip installed, so a lock that moves numpy reaches a machine that already has
the public engine (it used to pass on pybnf and bngsim alone, and the venv
was then stamped as holding the new lock). setup_engine.sh's private route
runs on one bngsim and installs it over another. A run's row names the lock,
the packages and the console's own Python, numpy and pandas, and a season
does not resume over another bngsim.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import app.core.engine_build as EB                           # noqa: E402
from app.core.runs import version_pairs                      # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "engine_lock_under_test", REPO / "scripts" / "engine_lock.py")
EL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(EL)

posix_only = pytest.mark.skipif(sys.platform.startswith("win"),
                                reason="setup_engine.sh is the POSIX route")
HASH = " --hash=sha256:" + "a" * 64


# --- the lock's pins ---------------------------------------------------------------------

def test_every_line_of_the_lock_is_compared():
    lines = EL.read_lock(REPO / "engine-requirements.txt")
    pins = EL.pins(lines)
    assert [p[0] for p in pins] == [EL._name(ln) for ln in EL.deps(lines)]
    assert len(pins) > 30
    assert {p[0]: p[1] for p in pins}["bngsim"] == EL.pinned(lines, "bngsim")
    # one marker of each pair holds on every machine the engine runs on
    both = [p for p in pins if p[2]]
    assert both and len({p[0] for p in both}) * 2 == len(both)
    assert sum(EL._applies(p[2]) for p in both) * 2 == len(both)


def test_a_pin_is_read_past_its_extras_marker_and_hashes():
    assert EL.pins([
        "bngsim[antimony]==0.15.1" + HASH,
        'crypto_graphy==48.0.1 ; sys_platform == "darwin" and '
        'platform_machine == "x86_64"' + HASH + HASH,
        "Typing.Extensions == 4.16.0",
        "pybnf @ https://x/pybnf.whl" + HASH, "--index-url https://x"]) == [
        ("bngsim", "0.15.1", ""),
        ("crypto-graphy", "48.0.1",
         'sys_platform == "darwin" and platform_machine == "x86_64"'),
        ("typing-extensions", "4.16.0", "")]


@pytest.fixture
def held(monkeypatch):
    """What this Python holds, as pip would record it."""
    import importlib.metadata as md
    have = {}

    def version(name):
        if name not in have:
            raise md.PackageNotFoundError(name)
        return have[name]
    monkeypatch.setattr(md, "version", version)
    return have


def test_what_moved_is_named_and_what_is_missing(held):
    lines = ["numpy==2.5.4" + HASH, "scipy==1.18.1" + HASH, "toolz==1.2.0"]
    held.update(numpy="2.5.4", scipy="1.18.1", toolz="1.2.0", pip="1.0")
    assert EL.moved(lines) == []
    held.update(numpy="2.5.3")
    del held["toolz"]
    assert EL.moved(lines) == [
        "numpy here is 2.5.3; the lock pins 2.5.4",
        "toolz is not installed here; the lock pins 1.2.0"]


def test_one_version_written_two_ways_is_one(held):
    held.update(numpy="2.5.0", scipy="1.18rc1")
    assert EL.moved(["numpy==2.5", "scipy==1.18.0rc1"]) == []
    assert EL.moved(["numpy==2.5.0.1"]) != []


def test_only_this_machines_pin_counts(held):
    here, other = f'sys_platform == "{sys.platform}"', 'sys_platform == "none"'
    lines = [f"cryptography==48.0.1 ; {other}" + HASH,
             f"cryptography==50.0.2 ; {here}" + HASH,
             f"winonly==1.0 ; {other}"]
    held.update(cryptography="50.0.2")
    assert EL.moved(lines) == []
    held.update(cryptography="48.0.1")
    assert EL.moved(lines) == [
        "cryptography here is 48.0.1; the lock pins 50.0.2"]


def test_a_venv_that_cannot_read_markers_takes_either_pin(held, monkeypatch):
    monkeypatch.setattr(EL, "_packaging", lambda module: None)
    lines = ['cryptography==48.0.1 ; sys_platform == "none"',
             'cryptography==50.0.2 ; sys_platform != "none"']
    for v, ok in (("48.0.1", True), ("50.0.2", True), ("49.0.0", False)):
        held.update(cryptography=v)
        assert (EL.moved(lines) == []) is ok, v


def test_pips_own_packaging_stands_in(monkeypatch):
    real = importlib.import_module
    asked = []

    def imported(name, *a):
        asked.append(name)
        if name.startswith("packaging."):
            raise ImportError(name)
        return real(name, *a)
    monkeypatch.setattr(importlib, "import_module", imported)
    assert EL._applies(f'sys_platform == "{sys.platform}"') is True
    assert asked == ["packaging.markers", "pip._vendor.packaging.markers"]


def _site(tmp_path: Path, **versions) -> Path:
    """A stand-in for the public venv: the filter, the wheel's record, and
    what pip recorded of the rest."""
    site = tmp_path / "site"
    filters = site / "pybnf" / "algorithms" / "filters"
    filters.mkdir(parents=True)
    for d in (site / "pybnf", site / "pybnf" / "algorithms", filters):
        (d / "__init__.py").write_text("")
    (filters / "liu_west.py").write_text("class LiuWestFilter: pass\n")
    (site / "bngsim.py").write_text("__version__ = '0.15.1'\n")
    for name, ver in {"pybnf": "1.8.1", "bngsim": "0.15.1", **versions}.items():
        info = site / f"{name}-{ver}.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {ver}\n")
    (site / "pybnf-1.8.1.dist-info" / "direct_url.json").write_text(json.dumps(
        {"url": "https://x/pybnf-1.8.1-py3-none-any.whl", "archive_info": {}}))
    return site


@pytest.mark.parametrize("numpy, scipy, rc, says", [
    ("2.5.4", "1.18.1", 0, "public engine ready"),
    ("2.6.0", "1.18.1", 1, "! numpy here is 2.5.4; the lock pins 2.6.0\n"),
    ("2.6.0", "1.19.0", 1,
     "! numpy here is 2.5.4; the lock pins 2.6.0 (and 1 more)\n")])
def test_a_lock_that_moves_a_package_fails_the_check(
        tmp_path, numpy, scipy, rc, says):
    """The installers reinstall on exit 1, and stamp the lock on exit 0."""
    lock = tmp_path / "engine-requirements.txt"
    lock.write_text(f"bngsim==0.15.1 \\\n   {HASH}\nnumpy=={numpy} \\\n"
                    f"   {HASH}\nscipy=={scipy} \\\n   {HASH}\n"
                    f"pybnf @ https://x/pybnf-1.8.1-py3-none-any.whl \\\n"
                    f"   {HASH}\n")
    site = _site(tmp_path, numpy="2.5.4", scipy="1.18.1")
    r = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "engine_lock.py"), "check",
         str(lock)], capture_output=True, text=True, timeout=60,
        env={"PYTHONPATH": str(site), "PATH": "", "SYSTEMROOT": "C:\\Windows"})
    assert r.returncode == rc, r.stdout + r.stderr
    assert says in r.stdout + r.stderr


def test_the_launchers_ask_the_venv_alone(tmp_path):
    """A PYTHONPATH (a shell profile's, an open console venv's) is searched
    before the venv, so another numpy there read as the engine's and a venv
    that holds the lock was installed again on every open."""
    lock = tmp_path / "engine-requirements.txt"
    lock.write_text(f"bngsim==0.15.1 \\\n   {HASH}\nnumpy==2.5.4 \\\n"
                    f"   {HASH}\npybnf @ https://x/pybnf-1.8.1-py3-none-any."
                    f"whl \\\n   {HASH}\n")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip",
                    str(tmp_path / "venv")], check=True, timeout=120)
    win = sys.platform.startswith("win")
    py = tmp_path / "venv" / ("Scripts/python.exe" if win else "bin/python")
    home = subprocess.run(
        [str(py), "-I", "-c", "import sysconfig as s; print(s.get_path('purelib'))"],
        capture_output=True, text=True, check=True).stdout.strip()
    import shutil
    shutil.copytree(_site(tmp_path, numpy="2.5.4"), home, dirs_exist_ok=True)
    other = tmp_path / "other" / "numpy-1.0.dist-info"
    other.mkdir(parents=True)
    (other / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: numpy\nVersion: 1.0\n")
    import os

    def check(*flags):
        return subprocess.run(
            [str(py), *flags, str(REPO / "scripts" / "engine_lock.py"),
             "check", str(lock)], capture_output=True, text=True, timeout=60,
            env={**os.environ, "PYTHONPATH": str(other.parent)})
    assert check("-I").returncode == 0, check("-I").stderr
    assert "numpy here is 1.0" in check().stderr


@pytest.mark.parametrize("name, calls", [
    ("setup_engine.sh", 3), ("setup.sh", 1), ("reinstall.sh", 1),
    ("FluBNF.bat", 2), ("setup.ps1", 2)])
def test_every_launchers_check_is_isolated(name, calls):
    text = (REPO / name).read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines()
             if re.search(r'(engine_lock\.py|LockTool)[`"]*,? "?check\b', ln)
             and not ln.lstrip().startswith(("#", "rem "))]
    assert len(lines) == calls, lines
    assert all(re.search(r'"?-I"?,? [`"$]', ln) for ln in lines), lines


# --- the private engine's bngsim -----------------------------------------------------------

SH = (REPO / "setup_engine.sh").read_text(encoding="utf-8")


def _bash(tmp_path: Path, body: str) -> subprocess.CompletedProcess:
    """`body` with setup_engine.sh's verify_private and its messages."""
    start = SH.index('PRIVATE_BNGSIM="')
    fn = SH[start:SH.index("\n}\n", start) + 3]
    script = tmp_path / "part.sh"
    script.write_text('say() { echo "== $*"; }\nok() { echo "  + $*"; }\n'
                      'warn() { echo "  ! $*" >&2; }\n' + fn + body)
    return subprocess.run(["bash", str(script)], capture_output=True,
                          text=True, timeout=60)


def _checkout(tmp_path: Path, bngsim: str) -> Path:
    d = tmp_path / "PyBNF-pf"
    (d / "pybnf").mkdir(parents=True)
    (d / "pybnf" / "__init__.py").write_text("")
    (d / "pybnf" / "pf.py").write_text("class ParticleFilter: pass\n")
    (d / "bngsim.py").write_text(f"__version__ = '{bngsim}'\n")
    return d


@posix_only
def test_the_private_engine_is_ready_on_its_bngsim_alone(tmp_path):
    ok = _bash(tmp_path, f'verify_private "{sys.executable}" '
                         f'"{_checkout(tmp_path / "a", "0.15.1")}"\n')
    assert ok.returncode == 0, ok.stderr
    first, second = ok.stdout.splitlines()
    assert first == "  + pybnf with fit_type=pf, bngsim 0.15.1 -- engine ready"
    import numpy
    assert second.startswith(f"  + with numpy {numpy.__version__}, scipy ")
    assert "python-libsbml" in second
    no = _bash(tmp_path, f'verify_private "{sys.executable}" '
                         f'"{_checkout(tmp_path / "b", "0.13.0")}"\n')
    assert no.returncode == 1 and no.stdout == ""
    assert no.stderr == ("  ! bngsim here is 0.13.0; the private engine runs "
                         "on 0.15.1\n")


PLAIN = "install -q bngsim==0.15.1\n"


@posix_only
@pytest.mark.parametrize("have, record, ran", [
    ("0.15.1", "0.15.1", ""),
    ("0.13.0", "0.13.0", PLAIN),            # with whatever the pin needs
    ("", "", PLAIN),
    # pip thinks the pin is there: the plain install changes nothing
    ("0.13.0", "0.15.1", PLAIN + PLAIN.replace(
        "-q", "-q --force-reinstall --no-deps"))])
def test_another_bngsim_is_replaced_by_the_pin(tmp_path, have, record, ran):
    venv = tmp_path / "venv" / "bin"
    venv.mkdir(parents=True)
    held, known = tmp_path / "bngsim-version", tmp_path / "pip-record"
    held.write_text(have)
    known.write_text(record)
    (venv / "python").write_text(f'#!/bin/sh\n[ -s "{held}" ] || exit 1\n'
                                 f'cat "{held}"\n')
    (venv / "pip").write_text(
        f'#!/bin/sh\necho "$*" >> "{tmp_path}/pip"\n'
        f'case "$*" in *--force-reinstall*) : > "{known}" ;; esac\n'
        f'[ "$(cat "{known}")" = 0.15.1 ] || printf 0.15.1 > "{held}"\n')
    for f in venv.iterdir():
        f.chmod(0o755)
    step = SH[SH.index('say "bngsim"\n'):SH.index('say "PyBNF install"')]
    r = _bash(tmp_path, f'ENGINE_VENV="{venv.parent}"\n' + step)
    assert r.returncode == 0, r.stderr
    log = tmp_path / "pip"
    assert (log.read_text() if log.exists() else "") == ran
    assert held.read_text() == "0.15.1"
    assert r.stdout.splitlines()[-1] == (
        "  + bngsim installed: 0.15.1" if ran else
        "  + bngsim 0.15.1 already installed")
    assert ("bngsim here is 0.13.0: installing 0.15.1" in r.stdout) is (
        have == "0.13.0")


def test_one_bngsim_pin_everywhere():
    from app.ui.versions import BNGSIM_PIN
    lock = EL.pinned(EL.read_lock(REPO / "engine-requirements.txt"), "bngsim")
    sh = re.search(r'PRIVATE_BNGSIM="([^"]+)"', SH).group(1)
    bat = (REPO / "FluBNF.bat").read_text(encoding="utf-8")
    assert lock == sh == BNGSIM_PIN and f'"bngsim=={sh}"' in bat


# --- a season over another bngsim ------------------------------------------------------------

PUBLIC = {"engine": "public", "branch": "lanl/PyBNF", "commit": "8410f794",
          "dirty": False, "source": "wheel", "bngsim": "0.15.1",
          "bngsim_build": "11112222aaaa"}


def test_another_bngsim_is_another_engine():
    assert EB.change(EB.record(PUBLIC), dict(PUBLIC)) is None
    assert EB.change(EB.record(PUBLIC), {**PUBLIC, "bngsim": "0.16.0",
                                         "bngsim_build": "33334444"}) == (
        "were fitted by engine 8410f794 (lanl/PyBNF, bngsim 0.15.1); this "
        "machine's engine is 8410f794 (lanl/PyBNF, bngsim 0.16.0)")
    # the same version built from other code: the labels would read the same
    assert EB.change(EB.record(PUBLIC),
                     {**PUBLIC, "bngsim_build": "33334444bbbb"}) == (
        "were fitted by engine 8410f794 (lanl/PyBNF, bngsim 0.15.1), bngsim "
        "build 11112222; this machine's engine is 8410f794 (lanl/PyBNF, "
        "bngsim 0.15.1), bngsim build 33334444")
    # one build, its commit cut at two lengths
    assert EB.change(EB.record(PUBLIC),
                     {**PUBLIC, "bngsim_build": "11112222aaaabbbb"}) is None
    assert EB.change({**PUBLIC, "bngsim_build": "11112222aaaabbbb"},
                     dict(PUBLIC)) is None


@pytest.mark.parametrize("gone", ["bngsim", "bngsim_build"])
def test_a_bngsim_one_record_lacks_is_no_difference(gone):
    """Seasons from before it was recorded, and a build that names none."""
    less = {k: v for k, v in PUBLIC.items() if k != gone}
    assert EB.change(EB.record(less), dict(PUBLIC)) is None
    assert EB.change(EB.record(PUBLIC), less) is None
    assert EB.change(EB.record(PUBLIC), {**PUBLIC, gone: ""}) is None


# --- what a run records -------------------------------------------------------------------------

@pytest.mark.parametrize("public", [True, False])
def test_a_run_records_what_it_computed_on(monkeypatch, public):
    import platform

    import flubnf.settings as settings
    from app.core import runs
    from app.core.engines import lwf
    from app.ui import versions as V
    kept = dict(V.VERSIONS)
    monkeypatch.setattr(settings, "engine_public", lambda: public)
    monkeypatch.setattr(V, "refresh_engine_build", lambda: {})
    monkeypatch.setattr(runs, "app_build", lambda running: {"edited": 0})
    monkeypatch.setattr(lwf, "lock_sha256", lambda: "ab" * 32)
    monkeypatch.setattr(V, "_engine_component_versions", lambda: {
        "pybnf": "1.8.1", "bngsim": "0.15.1",
        "engine_runtime": {"numpy": "1.26.4", "scipy": "1.17.1"}})
    try:
        # the last launch's, until the warm probe has read them again
        V.VERSIONS.update(numpy="1.0", pandas="1.0")
        got = V._engine_versions_for_ledger("pf")
        # the page's own rows stay one version each
        assert "engine_runtime" not in V.VERSIONS
        assert "engine_runtime" not in V._component_versions()
    finally:
        V.VERSIONS.clear()
        V.VERSIONS.update(kept)
    import numpy
    import pandas
    py = platform.python_version()
    assert got["console"] == {"python": py, "numpy": numpy.__version__,
                              "pandas": pandas.__version__}
    assert got["engine_runtime"] == {"numpy": "1.26.4", "scipy": "1.17.1"}
    assert got.get("engine_lock") == ("ab" * 32 if public else None)
    json.dumps(got)
    assert version_pairs("", got)[2:] == [
        ("engine lock (sha256)", "abababababab") if public else
        ("engine packages", "numpy 1.26.4, scipy 1.17.1"),
        ("app runs on", f"Python {py}, numpy {numpy.__version__}, "
                        f"pandas {pandas.__version__}")]


def test_the_probe_reads_the_packages_under_the_filter():
    from app.ui import versions as V
    r = subprocess.run([sys.executable, "-c", V._VERSION_PROBE % ("",)],
                       capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout)["engine_runtime"]
    import numpy
    import pandas
    assert (got["numpy"], got["pandas"]) == (numpy.__version__,
                                             pandas.__version__)


def test_the_locks_hash_is_the_files(tmp_path, monkeypatch):
    import hashlib

    from app.core.engines import lwf
    assert lwf.lock_sha256() == hashlib.sha256(
        lwf.lock_path().read_bytes()).hexdigest()
    monkeypatch.setattr(lwf, "lock_path", lambda: tmp_path / "none")
    assert lwf.lock_sha256() == ""


def test_an_older_row_shows_what_it_has():
    assert version_pairs("", {"engines": "pf", "pybnf": "1.2"}) == [
        ("pybnf", "1.2")]
    assert version_pairs("", {"engine_lock": "", "console": "x",
                              "engine_runtime": None}) == []
