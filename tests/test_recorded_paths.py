"""A Terminal start reads the paths the install records.

FluBNF.command sources .flubnf.env, so an open from the launcher used the
recorded FluSight clone and engines while `flubnf retro` or `flubnf doctor`
in a Terminal looked in the default places. settings now reads the record's
paths as it reads its engine: the environment first, then the record, then
the default.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from flubnf import doctor, settings

REPO = Path(__file__).resolve().parents[1]
posix_only = pytest.mark.skipif(sys.platform.startswith("win"),
                                reason="sh sources .flubnf.env")
SHOW = ("from flubnf import settings as s; "
        "print(*[getattr(s, k) for k in {names}], sep='\\n')")


@pytest.fixture
def install(tmp_path, monkeypatch):
    """An install folder whose record this process reads."""
    root = tmp_path / "flubnf copy"
    root.mkdir()
    for k in settings.PATH_VARIABLES:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(settings, "INSTALL_ROOT", root)
    settings.forget_record()
    yield root
    settings.forget_record()


def _record(root: Path, *lines: str) -> None:
    (root / ".flubnf.env").write_text("\n".join(lines) + "\n",
                                      encoding="utf-8")
    settings.forget_record()


# ------------------------------------------------- a process of its own

@pytest.fixture
def clone(tmp_path):
    """flubnf/settings.py in a folder of its own, whose record it reads at
    import, and a home."""
    root = tmp_path / "clone"
    (root / "flubnf").mkdir(parents=True)
    (root / "flubnf" / "__init__.py").write_text("")
    shutil.copy(REPO / "flubnf" / "settings.py", root / "flubnf")
    (tmp_path / "home").mkdir()
    return root


def _env(clone: Path, **over) -> dict:
    return {"PATH": os.environ["PATH"], "HOME": str(clone.parent / "home"),
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(clone), **over}


def _start(clone: Path, names, sourced: bool = False, **env) -> list:
    """The module's paths in a new process: a Terminal start, or one whose
    shell sourced the record first, as the launcher does."""
    code = SHOW.format(names=list(names))
    cmd = [sys.executable, "-c", code]
    if sourced:
        cmd = ["/bin/bash", "-c", '. ./.flubnf.env; exec "$@"', "-", *cmd]
    out = subprocess.run(cmd, env=_env(clone, **env), text=True,
                         capture_output=True, timeout=60,
                         cwd=clone if sourced else clone.parent)
    assert out.returncode == 0, out.stderr
    return out.stdout.splitlines()


@posix_only
def test_a_terminal_start_takes_every_recorded_path(clone):
    fork = clone.parent / "a fork"
    (fork / "pybnf").mkdir(parents=True)
    (fork / "pybnf" / "pf.py").write_text("")
    _record(clone, 'export FLUBNF_HUB="/x/my hub"',
            'export FLUBNF_PY_ENGINE="/x/private/bin/python"',
            f'export FLUBNF_PYBNF="{fork}"',
            'export FLUBNF_PY_ENGINE_PUBLIC="/x/public/bin/python"',
            "export FLUBNF_BNG=/x/BNG2.pl")
    names = ("HUB", "ARCHIVE", "LOCATIONS", "PY_ENGINE", "PYBNF",
             "PY_ENGINE_PUBLIC", "BNG")
    want = ["/x/my hub", "/x/my hub/auxiliary-data/target-data-archive",
            "/x/my hub/auxiliary-data/locations.csv",
            "/x/private/bin/python", str(fork), "/x/public/bin/python",
            "/x/BNG2.pl"]
    assert _start(clone, names) == want
    # an open from the launcher is as it was
    assert _start(clone, names, sourced=True) == want


@posix_only
def test_an_environment_variable_still_wins(clone):
    _record(clone, 'export FLUBNF_HUB="/x/recorded"',
            'export FLUBNF_PY_ENGINE="/x/recorded/bin/python"')
    assert _start(clone, ("HUB", "PY_ENGINE"), FLUBNF_HUB="/x/shell") == [
        "/x/shell", "/x/recorded/bin/python"]


@posix_only
@pytest.mark.parametrize("line", [
    'export FLUBNF_HUB="/x/h"', "export FLUBNF_HUB=/x/h",
    "export FLUBNF_HUB='/x/h'", "export FLUBNF_HUB='/x/$HOME'",
    'export FLUBNF_HUB="$HOME/a hub"', "export FLUBNF_HUB=${HOME}/h",
    "export FLUBNF_HUB=~/h", 'export FLUBNF_HUB="../beside"',
    'export FLUBNF_HUB="/x/h"   # FLUBNF_HUB', "export FLUBNF_HUB=/x/h;",
    "export FLUBNF_HUB=/x/h#1", "export FLUBNF_HUB='/x/José é'",
    'export FLUBNF_HUB="/x/h"\nexport FLUBNF_HUB="/x/later"',
    'export FLUBNF_HUB="/x/h"\n  # not FLUBNF_HUB=/x/old',
    'export FLUBNF_HUB="$(echo /x)"\nexport FLUBNF_HUB="/x/later"',
    'export FLUBNF_HUB="/x/h"\nexport PATH="$FLUBNF_HUB/bin:${PATH}"',
    'export FLUBNF_HUB=""', "export FLUBNF_HUB=", "# export FLUBNF_HUB=/x/h",
    'export FLUBNF_HUB_NOTE="/x/h"', "ulimit -n 4096", ""])
def test_a_line_reads_as_the_launchers_shell_reads_it(clone, line):
    """Whatever the line's form, the Terminal start and the launcher's are
    in the same folder. The launcher reads the record in the clone's
    folder, so a relative path is from there."""
    _record(clone, line)
    (mine,), (shells,) = (_start(clone, ("HUB",)),
                          _start(clone, ("HUB",), sourced=True))
    if shells.startswith(".."):
        shells = str(clone / shells)
    assert mine == shells


# --------------------------------------------------- what is not a path

@posix_only
@pytest.mark.parametrize("line", [
    'export FLUBNF_HUB="$(pwd)/hub"', "export FLUBNF_HUB=`pwd`/hub",
    'export FLUBNF_HUB="$NOT_SET_HERE/hub"', r"export FLUBNF_HUB=/x/my\ hub",
    'export FLUBNF_HUB="${HOME:-/x}/hub"',
    # a value in pieces, which was read as its first piece
    'export FLUBNF_HUB="$HOME"/hub', "export FLUBNF_HUB='/a b'/c",
    'export FLUBNF_HUB=/a/"b c"/d', 'export FLUBNF_HUB="/x/a"b',
    "export FLUBNF_HUB=/x/{a,b}", "export FLUBNF_HUB=/x/h | cat",
    # more than one command, or a command that may not run
    "export FLUBNF_HUB=/x/h; FLUBNF_HUB=/x/other",
    "export FLUBNF_NOTE=/p FLUBNF_HUB=/x/h",
    "export FLUBNF_HUB=/x/h\nunset FLUBNF_HUB",
    "declare -x FLUBNF_HUB=/x/h",
    "if [ -d /nowhere ]; then\n  export FLUBNF_HUB=/x/h\nfi",
    "[ -d /nowhere ] && export FLUBNF_HUB=/x/h",
    "export FLUBNF_HUB=\\\n/x/h"])
def test_a_line_only_a_shell_can_follow_is_left_and_said(install, monkeypatch,
                                                         line):
    monkeypatch.delenv("NOT_SET_HERE", raising=False)
    _record(install, line)
    assert settings.recorded_path("FLUBNF_HUB") == ""
    assert settings.path_source("FLUBNF_HUB") == "default"
    assert settings.record_unread() == ["FLUBNF_HUB"]
    c = doctor._check_paths()
    assert c.status is doctor.Status.WARN
    assert (".flubnf.env sets FLUBNF_HUB in a way only the launcher can "
            "follow, so this Terminal does not use it") in c.detail
    assert "`. ./.flubnf.env`" in c.hint
    # a value the shell gives stands, and there is nothing to say
    monkeypatch.setenv("FLUBNF_HUB", str(install))
    monkeypatch.setattr(settings, "HUB", install)
    assert doctor._check_paths().status is doctor.Status.OK


@posix_only
def test_an_odd_line_costs_no_time(install):
    t = time.monotonic()
    for tail in (" " * 200_000 + "x", " " * 200_000 + "#", ";" * 50_000):
        _record(install, "export FLUBNF_HUB=/x" + tail)
        settings.recorded_path("FLUBNF_HUB")
    assert time.monotonic() - t < 5


@posix_only
def test_the_record_is_read_once_per_process(install):
    _record(install, "export FLUBNF_PY_ENGINE_PUBLIC=/x/one")
    assert settings.py_engine_public() == Path("/x/one")
    (install / ".flubnf.env").write_text(
        "export FLUBNF_PY_ENGINE_PUBLIC=/x/two\n")
    assert settings.py_engine_public() == Path("/x/one")
    settings.forget_record()
    assert settings.py_engine_public() == Path("/x/two")


@posix_only
def test_the_engine_line_still_reads(install, monkeypatch):
    monkeypatch.delenv("FLUBNF_ENGINE", raising=False)
    _record(install, 'export FLUBNF_HUB="/x/h"', "export FLUBNF_ENGINE=private")
    assert settings.engine_source() == (".flubnf.env", "private")
    assert settings.recorded_engine(install) == "private"


# ------------------------------------------------------------- Windows

@pytest.mark.parametrize("line, want", [
    ('set "FLUBNF_HUB=/x/my hub"', "/x/my hub"),
    ("set FLUBNF_HUB=/x/h", "/x/h"),
    ("@set flubnf_hub=/x/h& rem mine", "/x/h"),
    ('set "FLUBNF_HUB=/x/wow!"', "/x/wow!"),
    ('set "FLUBNF_HUB=/x/h"\r\n@rem not FLUBNF_HUB=/x/old', "/x/h"),
    ('set "FLUBNF_HUB=%USERPROFILE%/h"', "/users/jane/h"),
    ('set "FLUBNF_HUB=/x/100%%"', "/x/100%"),
    ('set "FLUBNF_HUB="', ""),
    ('rem set "FLUBNF_HUB=/x/h"', "")])
def test_the_windows_record(install, monkeypatch, line, want):
    monkeypatch.setattr(settings, "_windows", lambda: True)
    monkeypatch.setenv("USERPROFILE", "/users/jane")
    monkeypatch.delenv("NOT_SET_HERE", raising=False)
    (install / ".flubnf.env").write_text("export FLUBNF_HUB=/x/sh\n")
    (install / ".flubnf.env.cmd").write_bytes(
        b"@echo off\r\n" + line.encode() + b"\r\n")
    settings.forget_record()
    assert settings.recorded_path("FLUBNF_HUB") == (
        str(install / want) if want else "")
    assert settings.path_source("FLUBNF_HUB") == (
        ".flubnf.env.cmd" if want else "default")


@pytest.mark.parametrize("line", [
    'set "FLUBNF_HUB=%NOT_SET_HERE%/h"',
    'set "NOT_SET_HERE=/x"\r\nset "FLUBNF_HUB=%NOT_SET_HERE%/h"',
    'set "FLUBNF_HUB=%~dp0hub"', 'set "FLUBNF_HUB=/x/100%"',
    "set FLUBNF_HUB=/x/a^&b",
    'set "FLUBNF_NOTE=/p"& set "FLUBNF_HUB=/x/h"',
    'if exist C:\\nowhere (\r\n  set "FLUBNF_HUB=/x/h"\r\n)',
    "set /p FLUBNF_HUB=<hub.txt"])
def test_a_line_only_cmd_can_follow_is_left_and_said(install, monkeypatch,
                                                     line):
    monkeypatch.setattr(settings, "_windows", lambda: True)
    monkeypatch.delenv("NOT_SET_HERE", raising=False)
    (install / ".flubnf.env.cmd").write_bytes(line.encode() + b"\r\n")
    settings.forget_record()
    assert settings.recorded_path("FLUBNF_HUB") == ""
    assert settings.record_unread() == ["FLUBNF_HUB"]
    c = doctor._check_paths()
    assert c.status is doctor.Status.WARN
    assert "`call .flubnf.env.cmd`" in c.hint


def test_a_windows_path_is_read_in_cmds_code_page(install, monkeypatch):
    """setup.ps1 writes the record in the OEM code page, so a profile
    folder with an accent is not UTF-8 there."""
    monkeypatch.setattr(settings, "_windows", lambda: True)
    f = install / ".flubnf.env.cmd"
    f.write_bytes('set "FLUBNF_HUB=/x/José"\r\n'.encode("cp850"))
    real = bytes.decode

    class Data(bytes):
        def decode(self, encoding="utf-8", errors="strict"):
            return real(self, "cp850" if encoding == "oem" else encoding,
                        errors)
    monkeypatch.setattr(Path, "read_bytes", lambda self: Data(
        open(self, "rb").read()))
    settings.forget_record()
    # (from the install's folder: on Windows that adds the drive)
    assert settings.recorded_path("FLUBNF_HUB") == str(install / "/x/José")


def test_windows_blames_its_own_record(install, monkeypatch):
    """Doctor and the BioNetGen message name .flubnf.env.cmd there."""
    from app.core.engines import pf
    monkeypatch.setattr(settings, "_windows", lambda: True)
    monkeypatch.setenv("FLUBNF_ENGINE", "public")
    hub, bng = install / "hub", install / "BNG2.pl"
    hub.mkdir()
    (install / ".flubnf.env.cmd").write_bytes(
        f'set "FLUBNF_HUB={hub}"\r\nset "FLUBNF_BNG={bng}"\r\n'.encode())
    settings.forget_record()
    monkeypatch.setattr(settings, "HUB", hub)
    assert "FLUBNF_BNG in .flubnf.env.cmd names" in \
        pf.bng_missing_message(str(bng))
    assert _lines(doctor._check_paths())["FluSight data"] == (
        f"{hub} (FLUBNF_HUB in .flubnf.env.cmd)")


@pytest.mark.skipif(sys.platform.startswith("win"),
                    reason="Windows has the code page")
def test_a_path_that_cannot_be_read_is_no_path(install, monkeypatch):
    monkeypatch.setattr(settings, "_windows", lambda: True)
    (install / ".flubnf.env.cmd").write_bytes(
        'set "FLUBNF_HUB=/x/José"\r\n'.encode("cp850"))
    settings.forget_record()
    assert settings.recorded_path("FLUBNF_HUB") == ""
    assert settings.record_unread() == ["FLUBNF_HUB"]


# -------------------------------------------------------------- doctor

@posix_only
def test_doctor_names_the_recorded_hub(tmp_path):
    """The whole command, in a copy with a record and no variable set."""
    root = tmp_path / "clone"
    skip = shutil.ignore_patterns("tests", "state", "static", "__pycache__")
    shutil.copytree(REPO / "flubnf", root / "flubnf", ignore=skip)
    shutil.copytree(REPO / "app", root / "app", ignore=skip)
    (tmp_path / "home").mkdir()
    hub = tmp_path / "another hub"
    _record(root, f'export FLUBNF_HUB="{hub}"')
    out = subprocess.run(
        [sys.executable, "-c", "from flubnf.cli import app; app(['doctor'])"],
        env=_env(root, COLUMNS="400"), cwd=tmp_path, text=True,
        capture_output=True, timeout=120)
    assert f"FluSight data: {hub} (FLUBNF_HUB in .flubnf.env;" in out.stdout, (
        out.stdout + out.stderr)
    assert f"no clone at {hub}" in out.stdout


def _lines(c) -> dict:
    return dict(ln.split(": ", 1) for ln in c.detail.splitlines())


@posix_only
def test_doctor_says_where_each_path_came_from(install, monkeypatch):
    monkeypatch.setenv("FLUBNF_ENGINE", "public")
    hub, shell, py = (install / n for n in ("hub", "shell hub", "py"))
    for p in (hub, shell, py):
        p.mkdir()
    _record(install, f'export FLUBNF_HUB="{hub}"',
            f'export FLUBNF_PY_ENGINE_PUBLIC="{py}"')
    monkeypatch.setattr(settings, "HUB", hub)
    monkeypatch.setattr(settings, "BNG", "/x/BNG2.pl")
    c = doctor._check_paths()
    assert c.status is doctor.Status.OK and c.hint == ""
    assert _lines(c) == {
        "FluSight data": f"{hub} (FLUBNF_HUB in .flubnf.env)",
        # not there either, which the BioNetGen row says
        "BNG2.pl": "/x/BNG2.pl (the usual place)",
        "engine Python": f"{py} (FLUBNF_PY_ENGINE_PUBLIC in .flubnf.env)"}
    # this Terminal's own value, with the record's beside it
    monkeypatch.setenv("FLUBNF_HUB", str(shell))
    monkeypatch.setattr(settings, "HUB", shell)
    c = doctor._check_paths()
    assert c.status is doctor.Status.OK
    assert _lines(c)["FluSight data"] == (
        f"{shell} (FLUBNF_HUB in the environment; .flubnf.env names {hub})")
    monkeypatch.setenv("FLUBNF_HUB", str(hub))
    monkeypatch.setattr(settings, "HUB", hub)
    assert _lines(doctor._check_paths())["FluSight data"] == (
        f"{hub} (FLUBNF_HUB in the environment)")


@posix_only
def test_doctor_warns_of_a_named_path_that_is_not_there(install, monkeypatch):
    """A recorded folder that moved is used all the same: the default place
    could hold another clone, and forecasting from it would say nothing."""
    monkeypatch.setenv("FLUBNF_ENGINE", "public")
    gone = install / "gone"
    _record(install, f'export FLUBNF_HUB="{gone}"')
    monkeypatch.setattr(settings, "HUB", settings._checkout("FLUBNF_HUB", "h"))
    assert settings.HUB == gone
    c = doctor._check_paths()
    assert c.status is doctor.Status.WARN
    assert _lines(c)["FluSight data"] == (
        f"{gone} (FLUBNF_HUB in .flubnf.env; not there)")
    assert c.hint == ("Correct FLUBNF_HUB in .flubnf.env, remove it to use "
                      "the usual place, or run setup again.")
    # a ~ in the environment is the home folder, not a missing one
    monkeypatch.setenv("HOME", str(install))
    (install / "h").mkdir()
    monkeypatch.setenv("FLUBNF_HUB", "~/h")
    monkeypatch.setattr(settings, "HUB", settings._checkout("FLUBNF_HUB", "h"))
    c = doctor._check_paths()
    assert c.status is doctor.Status.OK, c.detail
    assert _lines(c)["FluSight data"] == (
        f"{install / 'h'} (FLUBNF_HUB in the environment; .flubnf.env names "
        f"{gone})")


@posix_only
def test_doctor_says_when_a_recorded_fork_is_passed_over(install, monkeypatch):
    """A folder with no engine in it is passed over (settings'
    _first_checkout), so the fork in use is not the one the record names."""
    monkeypatch.setenv("FLUBNF_ENGINE", "private")
    _record(install, "export FLUBNF_PYBNF=/x/empty")
    monkeypatch.setattr(settings, "PYBNF", Path("/x/PyBNF-Private"))
    assert _lines(doctor._check_paths())["PyBNF fork"] == (
        "/x/PyBNF-Private (found here; FLUBNF_PYBNF in .flubnf.env names "
        "/x/empty, which holds no engine)")
    monkeypatch.setattr(settings, "PYBNF", Path("/x/empty"))
    assert _lines(doctor._check_paths())["PyBNF fork"] == (
        "/x/empty (FLUBNF_PYBNF in .flubnf.env; not there)")
    monkeypatch.setenv("FLUBNF_PYBNF", "~")
    monkeypatch.setattr(settings, "PYBNF", Path("~").expanduser())
    assert _lines(doctor._check_paths())["PyBNF fork"] == (
        f"{Path('~').expanduser()} (FLUBNF_PYBNF in the environment; "
        ".flubnf.env names /x/empty)")


@posix_only
def test_a_bng2_the_record_names_is_blamed_on_the_record(install, monkeypatch):
    from app.core.engines import pf
    assert "FLUBNF_BNG names" not in pf.bng_missing_message("/x/BNG2.pl")
    _record(install, "export FLUBNF_BNG=/x/BNG2.pl")
    for said in (pf.bng_missing_message("/x/BNG2.pl"),
                 pf.bng_broken_message("no such module")):
        assert "FLUBNF_BNG in .flubnf.env names" in said, said
        assert "or delete that line to use" in said, said
        assert "variable" not in said, said
    monkeypatch.setenv("FLUBNF_BNG", "/x/BNG2.pl")
    said = pf.bng_missing_message("/x/BNG2.pl")
    assert "To fix it, FLUBNF_BNG names that path" in said
    assert "or remove the variable to use" in said
