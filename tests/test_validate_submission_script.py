"""scripts/validate_submission.R: the hub's own checks on one file.

The script is run for real against a small hub made here, with a stand-in
for the hubValidations package (built once, in a temporary R library that
FLUBNF_RLIB names) that records what it was given and returns one check.
What the real package says of a real file is not tested here: it takes
about 20 seconds a run and the hub's files. Skipped without R.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_submission.R"
WRAPPER = ROOT / "scripts" / "validate_submission.py"
RSCRIPT = shutil.which("Rscript")
HUB_NAME = "2026-11-28-NAU_PyBNF-OracleSIHRS.csv"
MODIFIED = "2026-11-28-NAU_PyBNF-OracleSIHRS-modified.csv"
RULES = {"hub-config/tasks.json": b'{"rounds": []}\n',
         "hub-config/admin.json": b'{"name": "a hub"}\r\n',
         "src/validations/R/cstm.R": "f <- function() 'é'\n".encode(),
         "auxiliary-data/locations.csv": b"abbreviation,location\nUS,US\n",
         "model-metadata/NAU_PyBNF-OracleSIHRS.yml": b"team_name: hub's card\n"}
OTHER = {"target-data/time-series.csv": b"date\n",
         "model-metadata/Other-model.yml": b"team_name: other\n",
         "README.md": b"a hub\n"}
STUB = '''validate_submission <- function(hub_path, file_path,
                                skip_submit_window_check) {
  out <- Sys.getenv("STUB_OUT")
  dir.create(out)
  file.copy(list.files(hub_path, full.names = TRUE, all.files = TRUE,
                       no.. = TRUE), out, recursive = TRUE)
  writeLines(c(file_path, as.character(skip_submit_window_check)),
             file.path(out, "called.txt"))
  cls <- Sys.getenv("STUB_FAIL")
  if (!nzchar(cls)) cls <- "check_success"
  chk <- structure(class = c(cls, "message", "condition"),
                   list(message = "a check"))
  if (nzchar(Sys.getenv("STUB_EMPTY"))) return(list())
  list(one = list(the_check = chk))
}
'''


def _has_r() -> bool:
    if not RSCRIPT or not shutil.which("git"):
        return False
    r = subprocess.run([RSCRIPT, "-e", 'q(status = !requireNamespace("cli"))'],
                       capture_output=True)
    return r.returncode == 0


needs_r = pytest.mark.skipif(not _has_r(), reason="needs R with cli")


def _git(hub: Path, *args) -> str:
    return subprocess.run(
        ["git", "-C", str(hub), "-c", "user.name=t", "-c",
         "user.email=t@example.org", *args],
        check=True, capture_output=True, text=True).stdout


@pytest.fixture(scope="module")
def rlib(tmp_path_factory) -> Path:
    """An R library holding the stand-in hubValidations."""
    d = tmp_path_factory.mktemp("r")
    pkg, lib = d / "hubValidations", d / "lib"
    (pkg / "R").mkdir(parents=True)
    lib.mkdir()
    (pkg / "DESCRIPTION").write_text(
        "Package: hubValidations\nVersion: 0.0.1\nTitle: Stand-in\n"
        "Description: Stand-in.\nLicense: MIT\nAuthor: t\n"
        "Maintainer: t <t@example.org>\n")
    (pkg / "NAMESPACE").write_text("export(validate_submission)\n")
    (pkg / "R" / "v.R").write_text(STUB)
    subprocess.run([RSCRIPT, "-e",
                    f"install.packages('{pkg.as_posix()}', repos = NULL, "
                    f"type = 'source', lib = '{lib.as_posix()}')"],
                   check=True, capture_output=True)
    return lib


@pytest.fixture
def hub(tmp_path) -> Path:
    h = tmp_path / "a hub"
    for name, body in {**RULES, **OTHER}.items():
        p = h / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
    _git(h.parent, "init", "-q", str(h))
    _git(h, "config", "core.autocrlf", "false")
    _git(h, "add", "-A")
    _git(h, "commit", "-q", "-m", "a hub")
    return h


def _sparse(hub: Path) -> None:
    """The clone setup.sh makes: the rules and the cards not on disk."""
    _git(hub, "sparse-checkout", "set", "--cone", "auxiliary-data",
         "target-data")
    assert not (hub / "hub-config").exists()


def _state(hub: Path) -> tuple:
    files = {p.relative_to(hub).as_posix(): p.read_bytes()
             for p in sorted(hub.rglob("*"))
             if p.is_file() and ".git" not in p.relative_to(hub).parts}
    left = hub / ".git" / "worktrees"
    return (files, _git(hub, "rev-parse", "HEAD"),
            _git(hub, "symbolic-ref", "HEAD"),
            _git(hub, "status", "--porcelain"), _git(hub, "ls-files", "-s"),
            _git(hub, "worktree", "list"),
            sorted(left.iterdir()) if left.exists() else [],
            (hub / ".git" / "info" / "sparse-checkout").read_text()
            if (hub / ".git" / "info" / "sparse-checkout").exists() else "")


def _run(tmp_path, rlib, name, hub, *flags, fail="", cmd=None, empty=""):
    """(exit code, printed text, the hub folder the check was given)."""
    f = tmp_path / "file" / name
    f.parent.mkdir(exist_ok=True)
    f.write_text("reference_date\n2026-11-28\n")
    out = tmp_path / "given"
    shutil.rmtree(out, ignore_errors=True)
    r = subprocess.run([*(cmd or [RSCRIPT, str(SCRIPT)]), str(f), str(hub),
                        *flags], capture_output=True, text=True,
                       env={**os.environ, "FLUBNF_RLIB": str(rlib),
                            "STUB_OUT": str(out), "STUB_FAIL": fail,
                            "STUB_EMPTY": empty})
    assert f.exists(), "the submission file itself is never renamed"
    return r.returncode, r.stdout, out


def test_the_scripts_suffix_is_the_apps():
    from app.core.knobs import MODIFIED_SUFFIX
    assert f'sub("{MODIFIED_SUFFIX}\\\\.csv$", ".csv", fname)' in \
        SCRIPT.read_text(encoding="utf-8")


@needs_r
@pytest.mark.parametrize("name", [
    "notes.csv", "2026-11-28-NAU_PyBNF-OracleSIHRS.parquet",
    "2026-11-28.csv", "x-2026-11-28-NAU_PyBNF-OracleSIHRS.csv",
    "2026-11-28-NAU_PyBNF-OracleSIHRS.csv.txt"])
def test_a_name_that_is_not_a_submissions_is_refused(tmp_path, rlib, hub,
                                                     name):
    code, text, given = _run(tmp_path, rlib, name, hub)
    assert code == 2 and "RED: file name does not look like" in text
    assert not given.exists()


@needs_r
@pytest.mark.parametrize("clone", ["full", "sparse", "left on disk"])
def test_the_rules_reach_the_check_and_the_clone_is_left_as_it_was(
        tmp_path, rlib, hub, clone):
    if clone == "sparse":
        _sparse(hub)
    elif clone == "left on disk":
        # the patterns leave the rules out, their files are still there (git
        # keeps a file it finds changed): a worktree comes without them
        _git(hub, "config", "core.sparseCheckout", "true")
        (hub / ".git" / "info" / "sparse-checkout").write_text(
            "/*\n!/*/\n/auxiliary-data/\n/target-data/\n")
        assert (hub / "hub-config" / "tasks.json").exists()
    before = _state(hub)
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub)
    assert code == 0 and f"GREEN: {HUB_NAME} passed all 1" in text
    for name, body in RULES.items():
        assert (given / name).read_bytes() == body, name
    assert (given / "model-output" / "NAU_PyBNF-OracleSIHRS"
            / HUB_NAME).exists()
    assert "metadata card was not in the hub yet" not in text
    assert _state(hub) == before


@needs_r
def test_a_card_the_hub_does_not_hold_yet_is_this_repositorys(
        tmp_path, rlib, hub):
    _git(hub, "rm", "-q", "model-metadata/NAU_PyBNF-OracleSIHRS.yml")
    _git(hub, "commit", "-q", "-m", "no card")
    _sparse(hub)
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub)
    assert code == 0 and "metadata card was not in the hub yet" in text
    card = "model-metadata/NAU_PyBNF-OracleSIHRS.yml"
    assert (given / card).read_bytes() == (ROOT / card).read_bytes()


@needs_r
def test_a_modified_file_is_checked_under_its_hub_name(tmp_path, rlib, hub):
    _sparse(hub)
    code, text, given = _run(tmp_path, rlib, MODIFIED, hub, "--as-hub-name")
    assert code == 0
    assert f"GREEN: {MODIFIED}, checked as {HUB_NAME}, passed all 1" in text
    assert "Rename the file before uploading it" in text
    assert (given / "called.txt").read_text().splitlines() == [
        f"NAU_PyBNF-OracleSIHRS/{HUB_NAME}", "TRUE"]
    held = [p.name for p in (given / "model-output").rglob("*.csv")]
    assert held == [HUB_NAME]
    # without the flag the file keeps the name it has
    code, text, given = _run(tmp_path, rlib, MODIFIED, hub)
    assert (given / "called.txt").read_text().splitlines()[0] == \
        f"NAU_PyBNF-OracleSIHRS-modified/{MODIFIED}"
    assert "checked as" not in text and "Rename the file" not in text


@needs_r
def test_as_hub_name_on_a_hub_name_changes_nothing(tmp_path, rlib, hub):
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub, "--as-hub-name",
                             "--window")
    assert code == 0 and "--as-hub-name changes nothing" in text
    assert f"GREEN: {HUB_NAME} passed" in text
    assert (given / "called.txt").read_text().splitlines() == [
        f"NAU_PyBNF-OracleSIHRS/{HUB_NAME}", "FALSE"]


@needs_r
@pytest.mark.parametrize("cls", ["check_failure", "check_error",
                                 "check_exec_error", "check_exec_warn"])
def test_a_failed_check_is_red_and_leaves_no_worktree(tmp_path, rlib, hub,
                                                      cls):
    """Anything but a pass or an info is a failure, as on the hub: a check
    that could not run is not a check that passed."""
    _sparse(hub)
    before = _state(hub)
    code, text, _ = _run(tmp_path, rlib, MODIFIED, hub, "--as-hub-name",
                         fail=cls)
    assert code == 1 and "failed 1 of 1 hubValidations checks" in text
    assert "Rename the file" not in text
    assert _state(hub) == before


@needs_r
@pytest.mark.parametrize("name", ["2026-11-28-modified.csv",
                                  "2026-11-28--modified.csv"])
def test_a_name_with_no_model_under_its_hub_name_is_refused(
        tmp_path, rlib, hub, name):
    code, text, given = _run(tmp_path, rlib, name, hub, "--as-hub-name")
    assert code == 2 and "RED: file name does not look like" in text
    assert not given.exists()


@needs_r
def test_a_rule_the_clone_cannot_read_stops_it_with_gits_words(
        tmp_path, rlib, hub):
    _sparse(hub)
    before = _state(hub)
    blob = _git(hub, "rev-parse", "HEAD:hub-config/tasks.json").strip()
    lost = hub / ".git" / "objects" / blob[:2] / blob[2:]
    lost.chmod(0o644)
    lost.unlink()
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub)
    assert code == 2 and "RED: could not read hub-config/tasks.json" in text
    assert "git says: " in text and "HEAD:hub-config/tasks.json" in text
    assert not given.exists() and _state(hub) == before


@needs_r
def test_a_rule_file_with_an_accent_in_its_name_is_read(tmp_path, rlib, hub):
    name = "src/validations/R/v\u00e9rif.R"
    (hub / name).write_bytes(b"g <- 1\n")
    _git(hub, "add", "-A")
    _git(hub, "commit", "-q", "-m", "an accent")
    _sparse(hub)
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub)
    assert code == 0, text
    assert len(list((given / "src/validations/R").iterdir())) == 2


@needs_r
@pytest.mark.skipif(os.name == "nt", reason="a PATH of links")
def test_a_computer_without_git_is_told_so(tmp_path, rlib, hub, monkeypatch):
    tools = tmp_path / "bin"
    tools.mkdir()
    for d in os.environ["PATH"].split(os.pathsep):
        for p in Path(d).iterdir() if Path(d).is_dir() else ():
            to = tools / p.name
            if not p.name.startswith("git") and not to.is_symlink():
                to.symlink_to(p)
    monkeypatch.setenv("PATH", str(tools))
    code, text, given = _run(tmp_path, rlib, HUB_NAME, hub)
    assert code == 2 and "RED: git was not found" in text
    assert not given.exists()


@needs_r
def test_a_folder_that_is_no_hub_clone_is_refused(tmp_path, rlib, hub):
    plain = tmp_path / "plain"
    (plain / "hub-config").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(tmp_path / "other"))
    _git(tmp_path / "other", "commit", "-q", "--allow-empty", "-m", "x")
    # a hub's files kept in a folder of another repository
    within = tmp_path / "parent" / "vend"
    shutil.copytree(hub, within, ignore=shutil.ignore_patterns(".git"))
    _git(tmp_path, "init", "-q", str(within.parent))
    _git(within.parent, "add", "-A")
    _git(within.parent, "commit", "-q", "-m", "x")
    for d in (plain, tmp_path / "other", tmp_path / "missing", within):
        code, text, given = _run(tmp_path, rlib, HUB_NAME, d)
        assert code == 2 and "RED: not a hub clone" in text, d
        assert not given.exists()


@needs_r
def test_an_unknown_option_stops_the_script(tmp_path, rlib, hub):
    code, text, given = _run(tmp_path, rlib, MODIFIED, hub, "--as-hubname")
    assert code == 2 and "unknown option: --as-hubname" in text
    assert "--as-hub-name" in text and not given.exists()


@needs_r
def test_the_python_wrapper_passes_the_options_on(tmp_path, rlib, hub):
    code, text, _ = _run(tmp_path, rlib, MODIFIED, hub, "--as-hub-name",
                         cmd=[sys.executable, str(WRAPPER)])
    assert code == 0 and f"checked as {HUB_NAME}" in text


@needs_r
def test_no_checks_at_all_is_red(tmp_path, rlib, hub):
    code, text, _ = _run(tmp_path, rlib, HUB_NAME, hub, empty="1")
    assert code == 1 and "RED: hubValidations returned no checks" in text
    assert "GREEN" not in text
