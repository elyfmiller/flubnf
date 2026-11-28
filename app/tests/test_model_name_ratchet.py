"""The two shipped models are named directly in too many places; that number
may only go down.

The Oracle SIHRS and the Groundhog are written into the code by their storage
keys ('pf', 'analogue') and by their display names, file after file: member
tuples, labels, colours, file names, page text. Adding a third model, or
letting a user bring their own, means finding every one of those places. The
planned fix is one model registry that every page, form, file name and record
reads from. Until it exists, this test keeps the count from growing: a new
member list or a name typed again fails here, and the change should read the
name from a constant that already holds it (submit.MODEL_ABBR,
custom_run.MEMBER_LABELS, runs.ENGINE_LABELS, report_v2.MODEL_SHORT,
knobs.MEMBERS) instead.

The ceilings are the counts on `dev` after #12 to #15 (91 files and 845 lines
before them). When a change removes names,
lower them to the new counts in the same commit, so the room cannot be spent
again. Raise them only for a change that cannot be made otherwise, and say
why in its commit message.

What counts: a non-test .py, .html, .js or .css file under app/ or flubnf/,
and each of its lines that holds a quoted 'pf' or 'analogue' (either quote)
or the words "Oracle SIHRS" or "Groundhog". The console's stored runs in
app/state (its default state folder, never committed) are not code and are
skipped, so a clone that has run the console counts the same as CI.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCANNED = ("app", "flubnf")
#: folders under SCANNED that hold data, not code (.gitignore lists them)
SKIPPED = {("app", "state")}
SUFFIXES = {".py", ".html", ".js", ".css"}
NAMES = re.compile(r"""(['"])(?:pf|analogue)\1|Oracle SIHRS|Groundhog""")

MAX_FILES = 89
MAX_LINES = 840


def _is_test(path: Path) -> bool:
    return "tests" in path.parts or path.name.startswith("test_") or path.name == "conftest.py"


def _files(root: Path, top: str):
    """Every file under root/top, in a stable order, without walking into
    SKIPPED folders."""
    for here, dirs, names in os.walk(root / top):
        rel = Path(here).relative_to(root).parts
        dirs[:] = sorted(d for d in dirs if rel + (d,) not in SKIPPED)
        for name in sorted(names):
            yield Path(here) / name


def name_counts(root: Path = ROOT) -> dict[str, int]:
    """Lines naming either model, per file (relative path), for files with any."""
    out: dict[str, int] = {}
    for top in SCANNED:
        for path in _files(root, top):
            if path.suffix not in SUFFIXES or not path.is_file():
                continue
            rel = path.relative_to(root)
            if _is_test(rel):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            n = sum(1 for line in text.splitlines() if NAMES.search(line))
            if n:
                out[rel.as_posix()] = n
    return out


def test_pattern_finds_what_it_should_and_nothing_else():
    hits = [
        "MEMBERS = ('pf', 'analogue')",
        'key = "pf"',
        "Oracle SIHRS forecasts",
        "the Groundhog's donors",
    ]
    misses = [
        "pf_filter = 1",          # another key, counted by the registry work later
        "'pf2s'",
        "pdf",
        "analogues of the week",  # the word, unquoted
        "groundhog_cache",        # lower case: a module or folder name
    ]
    assert all(NAMES.search(s) for s in hits)
    assert not any(NAMES.search(s) for s in misses)


def test_the_consoles_stored_runs_are_not_counted(tmp_path):
    """app/state holds the console's runs and their reports, which name both
    models; they are not code, so a clone that has run the console passes
    as a fresh checkout does."""
    (tmp_path / "app" / "core").mkdir(parents=True)
    (tmp_path / "app" / "core" / "m.py").write_text("x = 'pf'\n")
    (tmp_path / "flubnf").mkdir()
    (tmp_path / "flubnf" / "n.py").write_text("# the Groundhog\n")
    run = tmp_path / "app" / "state" / "workroots" / "20990101T000000-x"
    run.mkdir(parents=True)
    (run / "report.html").write_text("Oracle SIHRS\nGroundhog\n")
    (run / "pf_runner.py").write_text("engine = 'pf'\n")
    # a folder merely named state elsewhere is still code
    (tmp_path / "app" / "ui" / "state").mkdir(parents=True)
    (tmp_path / "app" / "ui" / "state" / "s.js").write_text('k = "analogue"\n')
    assert name_counts(tmp_path) == {"app/core/m.py": 1, "app/ui/state/s.js": 1,
                                     "flubnf/n.py": 1}


def test_the_two_models_are_not_named_in_more_places():
    counts = name_counts()
    files, lines = len(counts), sum(counts.values())
    if files <= MAX_FILES and lines <= MAX_LINES:
        return
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:12]
    listing = "\n".join(f"  {n:4d}  {f}" for f, n in top)
    raise AssertionError(
        f"{files} files and {lines} lines now name 'pf'/'analogue', \"Oracle SIHRS\" "
        f"or \"Groundhog\"; the ceiling is {MAX_FILES} files and {MAX_LINES} lines.\n"
        "Read the model's id, name or colour from an existing constant "
        "(submit.MODEL_ABBR, custom_run.MEMBER_LABELS, runs.ENGINE_LABELS, "
        "report_v2.MODEL_SHORT, knobs.MEMBERS) instead of writing it again.\n"
        f"Files with the most:\n{listing}"
    )
