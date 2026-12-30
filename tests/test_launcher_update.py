"""The launcher's self-update block, exercised on real clones.

The old single message ("offline or local changes, running as-is") named
two causes with opposite remedies; these tests pin the four outcomes apart.
The block is sliced out of FluBNF.command, not reimplemented.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
LAUNCHER = REPO / "FluBNF.command"
START = "# Stay current (lab-share mode)."
END = "# Dependency refresh policy"

posix_only = pytest.mark.skipif(
    sys.platform.startswith("win"),
    reason="FluBNF.command is the macOS and Linux launcher; Windows has the .bat")


def _update_block() -> str:
    text = LAUNCHER.read_text()
    assert START in text and END in text, (
        "the self-update block moved or was renamed in FluBNF.command; this "
        "test slices it out by those two comments")
    body = text.split(START, 1)[1].split(END, 1)[0]
    # with the check for a run going, which the block asks (its own tests:
    # test_launcher_busy.py)
    check = text[text.index('BUSY=""\n'):text.index(START)]
    return "set -u\n" + check + START + body


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_TERMINAL_PROMPT": "0",
    }
    return subprocess.run(["git", *args], cwd=cwd, env=env, text=True,
                          capture_output=True, check=True)


def _origin_and_clone(tmp_path: Path,
                      also: dict[str, str] | None = None) -> tuple[Path, Path]:
    """A bare origin one commit ahead of a clone, both on main. `also` adds
    files to the first commit that the second leaves alone."""
    work = tmp_path / "work"
    work.mkdir()
    _git(work, "-c", "init.defaultBranch=main", "init", "-q", ".")
    (work / "app.py").write_text("v1\n")
    for name, text in (also or {}).items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)
    _git(work, "add", ".")
    _git(work, "commit", "-qm", "v1")
    origin = tmp_path / "origin.git"
    _git(tmp_path, "clone", "-q", "--bare", str(work), str(origin))
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    (work / "app.py").write_text("v2\n")            # origin moves ahead
    _git(work, "commit", "-qam", "v2")
    _git(work, "push", "-q", str(origin), "main")
    return origin, clone


def _commands(out: str) -> list[tuple[Path, str]]:
    """The printed `git -C "<folder>" ...` commands, folder resolved: $PWD
    can be the physical path (/private/var on macOS) of tmp_path."""
    return [(Path(m.group(1)).resolve(), m.group(2).strip())
            for m in re.finditer(r'git -C "([^"]+)" ([^\n&]+)', out)]


def _run_block(clone: Path, **env_extra) -> subprocess.CompletedProcess:
    script = clone.parent / "update-block.sh"
    script.write_text(_update_block())
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_TERMINAL_PROMPT": "0",
    }
    env.pop("FLUBNF_UPDATE", None)
    env.update({k: str(v) for k, v in env_extra.items()})
    return subprocess.run(["bash", str(script)], cwd=clone, env=env,
                          text=True, capture_output=True, timeout=120)


@posix_only
def test_a_clean_clone_fast_forwards(tmp_path):
    _, clone = _origin_and_clone(tmp_path)
    was = _git(clone, "rev-parse", "--short", "HEAD").stdout.strip()
    out = _run_block(clone)
    now = _git(clone, "rev-parse", "--short", "HEAD").stdout.strip()
    # what arrived is said, never "up to date" for a copy that just moved
    assert out.stdout == f"· updated: 1 new commit(s), build {was} to {now}\n", (
        out.stdout + out.stderr)
    assert (clone / "app.py").read_text() == "v2\n"
    assert _run_block(clone).stdout == "· up to date with origin\n"


@posix_only
def test_a_stray_edit_is_stashed_and_the_update_goes_through(tmp_path):
    """The lab case: someone saved over a tracked file by accident and the
    machine has been running an old console ever since. The edit is not this
    script's to destroy, so it goes to the stash and the update proceeds."""
    _, clone = _origin_and_clone(tmp_path)
    (clone / "app.py").write_text("someone edited this\n")

    out = _run_block(clone)

    assert (clone / "app.py").read_text() == "v2\n", (
        "the update did not go through\n" + out.stdout + out.stderr)
    assert "local edits are blocking the update" in out.stdout
    assert "app.py" in out.stdout, "the reader is not told which file"
    stashed = subprocess.run(["git", "stash", "list"], cwd=clone, text=True,
                             capture_output=True).stdout
    assert "FluBNF update" in stashed, "the edit was destroyed, not set aside"


@posix_only
def test_local_commits_are_never_discarded(tmp_path):
    """A clone with real work on it is not the launcher's to reset. It says
    so, names the count, prints the command, and changes nothing."""
    _, clone = _origin_and_clone(tmp_path)
    (clone / "mine.py").write_text("work in progress\n")
    _git(clone, "add", "mine.py")
    _git(clone, "commit", "-qm", "mine")
    head = _git(clone, "rev-parse", "HEAD").stdout.strip()

    out = _run_block(clone)

    assert _git(clone, "rev-parse", "HEAD").stdout.strip() == head, (
        "a local commit was discarded")
    assert "1 commit(s) origin does not" in out.stdout, out.stdout + out.stderr
    assert "reset --hard" in out.stdout, "no recovery command was offered"


@posix_only
def test_a_history_rewritten_upstream_is_not_called_this_clones_work(tmp_path):
    """Origin rewrote its history (main's was, in September 2026), so every
    commit here is upstream too under a new id. The old message told such a
    clone it had work to throw away, and it sat on an old console. It now
    says nothing unique would be lost, still changes nothing, and prints the
    way across."""
    origin, clone = _origin_and_clone(tmp_path)
    _git(clone, "pull", "-q", "--ff-only")          # this clone has v2
    work = tmp_path / "work"
    _git(work, "commit", "-q", "--amend", "-m", "v2, reworded upstream")
    _git(work, "push", "-q", "--force", str(origin), "main")
    head = _git(clone, "rev-parse", "HEAD").stdout.strip()

    out = _run_block(clone)

    assert "nothing unique would be lost" in out.stdout, out.stdout + out.stderr
    assert "throw this clone's work away" not in out.stdout
    assert (clone.resolve(), "reset --hard origin/main") in _commands(out.stdout)
    assert _git(clone, "rev-parse", "HEAD").stdout.strip() == head, (
        "the launcher reset the clone itself; it must only say how")


@posix_only
def test_a_branch_deleted_upstream_is_named_and_main_offered(tmp_path):
    """The branch this clone follows was deleted upstream after its merge. A
    plain fetch kept its last remote copy, so the clone read "up to date"
    for ever while main moved on. The fetch now prunes, the launcher says the
    branch is gone and names main, and nothing is stashed or switched."""
    origin, clone = _origin_and_clone(tmp_path)
    work = tmp_path / "work"
    _git(work, "push", "-q", str(origin), "main:feature")
    _git(clone, "fetch", "-q")
    _git(clone, "checkout", "-q", "-b", "feature", "--track", "origin/feature")
    _git(work, "push", "-q", str(origin), "--delete", "feature")
    head = _git(clone, "rev-parse", "HEAD").stdout.strip()

    out = _run_block(clone)

    assert "origin/feature no longer exists" in out.stdout, (
        out.stdout + out.stderr)
    assert (clone.resolve(), "checkout main") in _commands(out.stdout)
    assert "up to date with origin" not in out.stdout
    assert _git(clone, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() \
        == "feature"
    assert _git(clone, "rev-parse", "HEAD").stdout.strip() == head
    assert _git(clone, "stash", "list").stdout == ""


@posix_only
def test_a_stash_that_failed_never_pops_an_older_one(tmp_path):
    """When the push fails (another program holds the index lock, the disk is
    full), the pop that followed applied whatever older stash was on top of
    the list: someone's earlier edits, dropped into this tree. A git that
    fails `stash push` and nothing else stands in for the cause."""
    _, clone = _origin_and_clone(tmp_path, also={"notes.txt": "n1\n"})
    (clone / "notes.txt").write_text("an older edit, set aside long ago\n")
    _git(clone, "stash", "push", "-q", "-m", "older")
    (clone / "app.py").write_text("someone edited this\n")
    shim = tmp_path / "shim"
    shim.mkdir()
    (shim / "git").write_text(
        "#!/bin/sh\n"
        '[ "$1 $2" = "stash push" ] && { echo "fatal: stash failed" >&2; exit 1; }\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (shim / "git").chmod(0o755)

    out = _run_block(clone, PATH=f"{shim}{os.pathsep}{os.environ['PATH']}")

    assert "local edits are blocking the update" in out.stdout, (
        out.stdout + out.stderr)
    assert (clone / "notes.txt").read_text() == "n1\n", (
        "an older stash was popped into the working tree")
    assert (clone / "app.py").read_text() == "someone edited this\n"
    assert "older" in _git(clone, "stash", "list").stdout


@posix_only
def test_force_takes_origins_copy(tmp_path):
    """FLUBNF_UPDATE=force is the answer to 'just make this machine match the
    lab'. It is the one path that discards local commits, and only when it is
    asked for by name."""
    _, clone = _origin_and_clone(tmp_path)
    (clone / "mine.py").write_text("work in progress\n")
    _git(clone, "add", "mine.py")
    _git(clone, "commit", "-qm", "mine")

    out = _run_block(clone, FLUBNF_UPDATE="force")

    assert (clone / "app.py").read_text() == "v2\n", out.stdout + out.stderr
    assert not (clone / "mine.py").exists(), "force did not take origin's copy"
    assert "forced to" in out.stdout


@posix_only
def test_off_skips_the_update_entirely(tmp_path):
    _, clone = _origin_and_clone(tmp_path)
    out = _run_block(clone, FLUBNF_UPDATE="off")
    assert out.stdout.strip() == "", out.stdout
    assert (clone / "app.py").read_text() == "v1\n", "it updated anyway"


@posix_only
def test_an_unreachable_origin_says_offline_not_local_changes(tmp_path):
    """The other half of the old message. Offline and local changes have
    opposite remedies, so they cannot share one line."""
    _, clone = _origin_and_clone(tmp_path)
    _git(clone, "remote", "set-url", "origin", str(tmp_path / "gone.git"))

    out = _run_block(clone)

    assert "offline" in out.stdout, out.stdout + out.stderr
    assert (clone / "app.py").read_text() == "v1\n"


# FluBNF.app runs FluBNF.command headless first (FLUBNF_PREPARE_ONLY=1, output
# in a log file). The same block must never set work aside where no one sees.

@posix_only
def test_a_headless_run_hands_a_stray_edit_to_terminal(tmp_path):
    """Setting an edit aside is something the reader must see. The headless
    run stops with 75 (the app then opens Terminal, where the stash happens
    in view) and leaves the edit and the stash list alone."""
    _, clone = _origin_and_clone(tmp_path)
    (clone / "app.py").write_text("someone edited this\n")

    out = _run_block(clone, FLUBNF_PREPARE_ONLY="1")

    assert out.returncode == 75, out.stdout + out.stderr
    assert "handing over to Terminal" in out.stdout
    assert (clone / "app.py").read_text() == "someone edited this\n"
    stashed = subprocess.run(["git", "stash", "list"], cwd=clone, text=True,
                             capture_output=True).stdout
    assert stashed == "", "the headless run stashed the edit out of sight"


@posix_only
def test_a_headless_run_still_fast_forwards_a_clean_clone(tmp_path):
    _, clone = _origin_and_clone(tmp_path)
    out = _run_block(clone, FLUBNF_PREPARE_ONLY="1")
    assert out.returncode == 0, out.stdout + out.stderr
    assert "updated: 1 new commit(s), build " in out.stdout
    assert (clone / "app.py").read_text() == "v2\n"
