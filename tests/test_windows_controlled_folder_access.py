"""Windows defaults must not land inside a Controlled Folder Access folder.

CFA is off by default but on for real users (e.g. by IT policy); when on,
Defender blocks git.exe/python.exe writes under Documents and neither
failure mentions Defender (log Id 1123, quoted in docs/WINDOWS.md). Defaults
therefore live under %LOCALAPPDATA%; an existing Documents checkout is
reused in place. settings._checkout runs with the platform faked;
setup.ps1 and FluBNF.bat are checked as text (Windows CI executes them).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PS1 = (REPO / "setup.ps1").read_text(encoding="utf-8")
BAT = (REPO / "FluBNF.bat").read_text(encoding="utf-8")
DOC = (REPO / "docs" / "WINDOWS.md").read_text(encoding="utf-8")
WORKFLOW = (REPO / ".github" / "workflows" / "tests.yml").read_text(
    encoding="utf-8")

LEGACY = "Documents/GitHub"


def _checkout(monkeypatch, *, windows: bool, home: Path, localappdata: Path):
    """Call the real resolver with the platform and the profile faked.

    Seams: settings._windows() (faking os.name would turn every later Path
    into a WindowsPath) and settings._home(). Never fake $HOME: on Windows
    expanduser reads %USERPROFILE% and ignores $HOME, so the fake is inert
    there (see the two tests below).
    """
    from flubnf import settings

    monkeypatch.setattr(settings, "_windows", lambda: windows)
    monkeypatch.setattr(settings, "_home", lambda: home)
    monkeypatch.setenv("LOCALAPPDATA", str(localappdata))
    monkeypatch.delenv("FLUBNF_HUB", raising=False)
    return settings._checkout("FLUBNF_HUB", "FluSight-forecast-hub")


def test_windows_default_is_outside_every_protected_folder(monkeypatch, tmp_path):
    """The whole point: no Documents, no Desktop, no Pictures."""
    got = _checkout(monkeypatch, windows=True, home=tmp_path / "profile",
                    localappdata=tmp_path / "profile" / "AppData" / "Local")
    assert got == (tmp_path / "profile" / "AppData" / "Local" / "FluBNF"
                   / "FluSight-forecast-hub"), got
    parts = [p.lower() for p in got.parts]
    for protected in ("documents", "desktop", "pictures"):
        assert protected not in parts, (
            f"the Windows default resolves inside {protected}, which "
            f"Controlled Folder Access protects: {got}")


def test_an_existing_checkout_under_documents_is_reused_where_it_stands(
        monkeypatch, tmp_path):
    """An existing checkout at the old Documents path still wins, so a
    configured machine keeps working with no action and nothing is moved."""
    home = tmp_path / "profile"
    legacy = home / "Documents" / "GitHub" / "FluSight-forecast-hub"
    legacy.mkdir(parents=True)
    got = _checkout(monkeypatch, windows=True, home=home,
                    localappdata=home / "AppData" / "Local")
    assert got == legacy, got
    assert not (home / "AppData" / "Local" / "FluBNF").exists(), (
        "resolution created something on disk; it must only ever look")


def test_posix_defaults_are_outside_documents(monkeypatch, tmp_path):
    """macOS keeps FluBNF.app out of Documents: settings.py agrees with
    setup.sh, setup_engine.sh and the .command launchers on ~/GitHub. An
    older setup's ~/Documents/GitHub checkout is used while no ~/GitHub one
    exists (FluBNF.command moves it)."""
    home = tmp_path / "profile"
    got = _checkout(monkeypatch, windows=False, home=home,
                    localappdata=tmp_path / "unused")
    assert got == home / "GitHub" / "FluSight-forecast-hub", got
    legacy = home / "Documents" / "GitHub" / "FluSight-forecast-hub"
    legacy.mkdir(parents=True)
    assert _checkout(monkeypatch, windows=False, home=home,
                     localappdata=tmp_path / "unused") == legacy
    (home / "GitHub" / "FluSight-forecast-hub").mkdir(parents=True)
    assert _checkout(monkeypatch, windows=False, home=home,
                     localappdata=tmp_path / "unused") == got


def test_ntpath_ignores_dollar_home_which_is_why_the_seam_exists(monkeypatch,
                                                                 tmp_path):
    """ntpath.expanduser ignores $HOME (it answers %USERPROFILE%), which is
    why _checkout fakes the profile through settings._home(). A note on
    ntpath, not a fence; the next test is the fence."""
    import ntpath

    for var in ("USERPROFILE", "HOMEDRIVE", "HOMEPATH"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "profile"))
    assert ntpath.expanduser("~") == "~", (
        "Windows path semantics now expand ~ from $HOME; the note on "
        "settings._home() says they do not")
    monkeypatch.setenv("USERPROFILE", r"C:\Users\someone")
    assert ntpath.expanduser(r"~\Documents") == r"C:\Users\someone\Documents"


def test_the_profile_fake_still_works_under_the_windows_tilde_rule(monkeypatch,
                                                                   tmp_path):
    """The fence: with the Windows tilde rule installed, the profile fake must
    still win. Putting a $HOME fake back into _checkout is invisible on POSIX
    otherwise. The decoy profile stands in for the CI runner's own profile
    and holds a legacy checkout, so reading it shows up as a wrong path.
    """
    import ntpath

    decoy = tmp_path / "runneradmin"
    (decoy / "Documents" / "GitHub" / "FluSight-forecast-hub").mkdir(
        parents=True)
    monkeypatch.setenv("USERPROFILE", str(decoy))
    for var in ("HOMEDRIVE", "HOMEPATH"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(os.path, "expanduser", ntpath.expanduser)

    home = tmp_path / "profile"
    legacy = home / "Documents" / "GitHub" / "FluSight-forecast-hub"
    legacy.mkdir(parents=True)
    got = _checkout(monkeypatch, windows=True, home=home,
                    localappdata=home / "AppData" / "Local")
    assert got == legacy, (
        f"the profile fake is inert under the Windows tilde rule: {got}. "
        f"_checkout must fake the profile through settings._home(), not "
        f"through $HOME")


def test_the_environment_variable_still_wins_everywhere(monkeypatch, tmp_path):
    from flubnf import settings

    monkeypatch.setattr(settings, "_windows", lambda: True)
    monkeypatch.setenv("FLUBNF_HUB", str(tmp_path / "elsewhere"))
    assert settings._checkout("FLUBNF_HUB", "FluSight-forecast-hub") == (
        tmp_path / "elsewhere")


def _engine_folder(monkeypatch, *, windows: bool, home: Path, pin=None):
    """settings._first_checkout for the engine, the platform and profile
    faked as in _checkout above."""
    from flubnf import settings

    monkeypatch.setattr(settings, "_windows", lambda: windows)
    monkeypatch.setattr(settings, "_home", lambda: home)
    monkeypatch.setenv("LOCALAPPDATA", str(home / "AppData" / "Local"))
    if pin is None:
        monkeypatch.delenv("FLUBNF_PYBNF", raising=False)
    else:
        monkeypatch.setenv("FLUBNF_PYBNF", str(pin))
    return settings._first_checkout("FLUBNF_PYBNF", "PyBNF-pf",
                                    "PyBNF-Private")


def _unpacked(folder: Path) -> Path:
    (folder / "pybnf").mkdir(parents=True)
    (folder / "pybnf" / "pf.py").write_text("")
    return folder


def test_a_pin_to_a_folder_with_no_engine_is_passed_over(monkeypatch,
                                                         tmp_path):
    """An older setup.ps1 recorded FLUBNF_PYBNF=...\\PyBNF-pf before any
    engine existed; FluBNF.bat then unpacked the lab's archive into
    ...\\PyBNF-Private. The console and `flubnf doctor` in a new window
    must find the engine the launcher found, not the empty pin."""
    home = tmp_path / "profile"
    local = home / "AppData" / "Local" / "FluBNF"
    engine = _unpacked(local / "PyBNF-Private")
    got = _engine_folder(monkeypatch, windows=True, home=home,
                         pin=local / "PyBNF-pf")
    assert got == engine, got


def test_a_pin_that_holds_an_engine_still_wins(monkeypatch, tmp_path):
    home = tmp_path / "profile"
    _unpacked(home / "AppData" / "Local" / "FluBNF" / "PyBNF-Private")
    mine = tmp_path / "D" / "engines" / "PyBNF-pf"
    (mine / ".git").mkdir(parents=True)
    assert _engine_folder(monkeypatch, windows=True, home=home,
                          pin=mine) == mine


def test_a_pin_with_no_engine_anywhere_is_what_the_messages_name(
        monkeypatch, tmp_path):
    home = tmp_path / "profile"
    pin = tmp_path / "unplugged" / "PyBNF-pf"
    assert _engine_folder(monkeypatch, windows=True, home=home,
                          pin=pin) == pin


def test_windows_looks_under_both_roots_for_each_name(monkeypatch, tmp_path):
    """FluBNF.bat's order: an empty Documents\\GitHub\\PyBNF-pf does not
    hide the engine at %LOCALAPPDATA%\\FluBNF\\PyBNF-pf."""
    home = tmp_path / "profile"
    (home / "Documents" / "GitHub" / "PyBNF-pf").mkdir(parents=True)
    engine = home / "AppData" / "Local" / "FluBNF" / "PyBNF-pf"
    (engine / ".git").mkdir(parents=True)
    assert _engine_folder(monkeypatch, windows=True, home=home) == engine
    # nothing anywhere: the default, outside Documents
    assert _engine_folder(monkeypatch, windows=True,
                          home=tmp_path / "empty") == (
        tmp_path / "empty" / "AppData" / "Local" / "FluBNF" / "PyBNF-pf")


def test_macos_looks_in_github_before_documents(monkeypatch, tmp_path):
    home = tmp_path / "home"
    old = _unpacked(home / "Documents" / "GitHub" / "PyBNF-Private")
    assert _engine_folder(monkeypatch, windows=False, home=home) == old
    new = home / "GitHub" / "PyBNF-Private"
    (new / ".git").mkdir(parents=True)
    assert _engine_folder(monkeypatch, windows=False, home=home) == new


def test_setup_ps1_no_longer_defaults_a_checkout_into_documents():
    for leaf in ("FluSight-forecast-hub", "PyBNF-pf"):
        assert f'Join-Path $HOME "Documents\\GitHub\\{leaf}"' not in PS1, (
            f"setup.ps1 defaults {leaf} back into Documents, which "
            f"Controlled Folder Access blocks git.exe from writing to")
    assert 'Join-Path $LocalAppData "FluBNF"' in PS1, (
        "setup.ps1 no longer builds its default under %LOCALAPPDATA%")
    assert 'Resolve-Checkout $env:FLUBNF_HUB "FluSight-forecast-hub"' in PS1, (
        "FLUBNF_HUB no longer goes through the resolver that reuses an "
        "existing checkout at the old location")
    # The engine has its own resolver (FluBNF.bat's order, engines only);
    # it too reuses the old location and defaults under %LOCALAPPDATA%.
    body = PS1[PS1.index("function Resolve-PyBnf"):]
    body = body[:body.index("\nfunction ")]
    assert "$PyBnf = Resolve-PyBnf" in PS1
    assert "foreach ($root in $LegacyRoots)" in body
    assert "$script:ReusedLegacy += $legacy" in body
    assert body.rstrip().endswith(
        'return (Join-Path $FluBnfRoot "PyBNF-pf")\n}'), (
        "the engine checkout no longer defaults under %LOCALAPPDATA%")


def test_setup_ps1_reuses_an_old_checkout_and_never_relocates_one():
    assert "Test-Path -LiteralPath $legacy" in PS1
    assert "$script:ReusedLegacy" in PS1, (
        "setup.ps1 no longer records that it reused an old location, so the "
        "plan block cannot say so")
    assert "Reusing folders that are already on this machine" in PS1
    for forbidden in ("Move-Item", "Copy-Item", "robocopy", "xcopy"):
        assert forbidden not in PS1, (
            f"setup.ps1 contains {forbidden}: a user's 143 MB checkout is "
            f"never moved or copied for them")


def test_setup_ps1_asks_defender_and_survives_being_told_nothing():
    assert "Get-MpPreference" in PS1, (
        "setup.ps1 no longer queries Controlled Folder Access at all")
    state = PS1.index("function Get-CfaState")
    body = PS1[state:PS1.index("$Hub = Resolve-Checkout")]
    assert "Get-Command Get-MpPreference" in body, (
        "the cmdlet is called without first testing that it exists")
    assert "-ErrorAction Stop" in body and "catch" in body, (
        "Get-MpPreference is called without a catch, so a machine whose "
        "Defender module errors takes the script down with it")
    assert body.count('State = "unknown"') >= 3, (
        "not every failure mode resolves to an explicit unknown")


def test_setup_ps1_never_changes_a_defender_setting_and_never_elevates():
    for forbidden in ("Set-MpPreference", "Add-MpPreference",
                      "Remove-MpPreference", "-Verb RunAs",
                      "RunAsAdministrator"):
        assert forbidden not in PS1, (
            f"setup.ps1 contains {forbidden}. It reports on Controlled "
            f"Folder Access and never touches it, and it never elevates")
    assert "Do not switch Controlled Folder Access off." in PS1, (
        "the advice no longer tells the reader to leave the protection on")


def test_the_warning_names_the_two_failures_and_precedes_the_work():
    """A warning after the clone has already failed is worth nothing."""
    warn = PS1.index('Say "controlled folder access')
    for later in ('Say "python"', 'Say "FluSight hub data"',
                  '"--filter=blob:none"'.strip('"')):
        assert warn < PS1.index(later), (
            f"the Controlled Folder Access warning is printed after {later}")
    assert "git may fail to clone or to pull" in PS1
    assert "python may fail to write __pycache__" in PS1
    assert "never mention" in PS1, (
        "the warning no longer says that neither failure mentions Defender, "
        "which is the whole reason it is hard to recognise")


def test_the_remedies_are_offered_best_first():
    setx = PS1.index("PREFERRED: put the folder where Controlled Folder")
    allow = PS1.index("Allow the specific programs through")
    exclude = PS1.index("LAST RESORT, and it REDUCES PROTECTION")
    assert setx < allow < exclude, (
        "the remedies are out of order: relocating needs no administrator, "
        "allowing an executable does, and a folder exclusion reduces "
        "protection and must come last")
    assert "needs an ADMINISTRATOR" in PS1
    assert "git.exe and python.exe are the two Defender actually logged" in PS1


def test_the_launcher_resolves_the_hub_the_way_setup_does():
    """FluBNF.bat's own fallback (before setup.ps1 has run) must agree with
    setup.ps1: old Documents checkout first, then %LOCALAPPDATA%."""
    legacy = BAT.index(r"%USERPROFILE%\Documents\GitHub\FluSight-forecast-hub")
    local = BAT.index(r"%LOCALAPPDATA%\FluBNF\FluSight-forecast-hub")
    assert legacy < local, (
        "FluBNF.bat prefers the new default over an existing checkout at the "
        "old location, so a machine that worked before would stop finding "
        "its data")
    assert 'if exist "%HUBDIR%\\." goto :hubresolved' in BAT


@pytest.mark.parametrize("needle", [
    "Id 1123",
    "git.exe has been blocked from modifying",
    "python.exe has been blocked from modifying",
    "Get-MpPreference | Select-Object EnableControlledFolderAccess",
    "Microsoft-Windows-Windows Defender/Operational",
])
def test_windows_doc_carries_the_evidence_a_student_will_search_for(needle):
    """docs/WINDOWS.md quotes the Defender log lines a student will search for."""
    assert needle in DOC, f"docs/WINDOWS.md no longer contains {needle!r}"


def test_windows_doc_states_why_this_project_trips_it():
    for needle in ("__pycache__", "Perl", "LOCALAPPDATA"):
        assert needle in DOC, needle
    assert "keeps working" in DOC or "reused exactly where it is" in DOC, (
        "docs/WINDOWS.md no longer tells an existing install that it is safe")


def test_posix_setup_scripts_were_not_dragged_along():
    """The POSIX setup scripts and launchers keep ~/Documents/GitHub and gain
    no Windows path."""
    for name in ("setup.sh", "setup_engine.sh"):
        src = (REPO / name).read_text(encoding="utf-8")
        assert f'$HOME/{LEGACY}' in src, (
            f"{name} no longer resolves ~/{LEGACY}; the POSIX defaults were "
            f"not part of the Controlled Folder Access change")
        assert "LOCALAPPDATA" not in src, f"{name} grew a Windows path"
    for name in ("FluBNF.command", "SetupEngine.command", "install.sh"):
        assert "LOCALAPPDATA" not in (REPO / name).read_text(encoding="utf-8")


# --- review follow-ups: each test pins one fix ---


def _workflow_steps():
    """(name, shell, body) for every step in .github/workflows/tests.yml.

    A hand parse (PyYAML is not a dependency) of the workflow's consistent
    style: "- name:", "shell:", "run: |". Comment lines are dropped, so a
    comment introducing the next step is not read as this step's tail.
    """
    steps, name, shell, body, in_run = [], None, None, [], False
    for line in WORKFLOW.splitlines():
        stripped = line.strip()
        if stripped.startswith("- name:"):
            if name is not None:
                steps.append((name, shell, "\n".join(body)))
            name, shell, body, in_run = stripped[len("- name:"):].strip(), \
                None, [], False
        elif stripped.startswith("shell:"):
            shell = stripped[len("shell:"):].strip()
        elif stripped.startswith("run:"):
            in_run = True
        elif in_run and name is not None and not stripped.startswith("#"):
            body.append(line)
    if name is not None:
        steps.append((name, shell, "\n".join(body)))
    return steps


def test_the_workflow_parse_finds_the_windows_steps_it_is_meant_to_check():
    """Guard on the guard: the parse really finds the Windows steps."""
    steps = _workflow_steps()
    shells = {s for _, s, _ in steps}
    assert "powershell" in shells, shells
    assert "cmd" in shells, shells
    assert any("run 5" in n for n, _, _ in steps), (
        "the legacy-reuse run is gone from the workflow, and it is the only "
        "automated check that an existing Documents checkout is reused")


def test_no_cmd_only_construct_survives_inside_a_powershell_step():
    """No cmd syntax (e.g. `exit /b`) in a PowerShell step: it fails at parse
    time and runs none of its assertions, so the step fails for a reason
    unrelated to what it checks."""
    offenders = []
    for name, shell, body in _workflow_steps():
        if shell != "powershell":
            continue
        for i, line in enumerate(body.splitlines(), 1):
            text = line.strip()
            if text.startswith("#"):
                continue
            for bad in ("exit /b", "goto :", "errorlevel", "set \"",
                        "rem "):
                if text.startswith(bad):
                    offenders.append(f"{name!r} line {i}: {text!r} ({bad})")
    assert not offenders, (
        "cmd syntax inside a PowerShell step:\n  " + "\n  ".join(offenders))


def test_every_cmd_step_that_ends_in_a_check_still_exits_zero():
    """A cmd step ends with an explicit `exit /b`, or its exit code is
    whatever the last command left."""
    missing = []
    for name, shell, body in _workflow_steps():
        if shell != "cmd":
            continue
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        if lines and not lines[-1].startswith("exit /b"):
            missing.append(name)
    assert not missing, (
        "cmd steps that do not end with an explicit exit: " + repr(missing))


def test_setup_ps1_anchors_on_userprofile_not_on_powershells_home():
    """setup.ps1 anchors on %USERPROFILE% like FluBNF.bat and settings.py;
    PowerShell's $HOME can differ (an AD home directory on a domain machine),
    which would break reusing the legacy checkout."""
    assert '$ProfileRoot = if ($env:USERPROFILE)' in PS1, (
        "setup.ps1 no longer resolves one profile root preferring "
        "%USERPROFILE%")
    for forbidden in ('Join-Path $HOME "Documents',
                      'Join-Path $HOME ".venvs',
                      'Join-Path $HOME "AppData'):
        assert forbidden not in PS1, (
            f"setup.ps1 builds a path from $HOME ({forbidden}), which can be "
            f"a mapped drive on a managed machine while FluBNF.bat and "
            f"flubnf/settings.py read %USERPROFILE%")


def test_setup_ps1_looks_under_every_spelling_of_the_profile_before_giving_up():
    """Lookups probe both profile roots (a checkout an earlier release made
    under the other one); defaults do not."""
    assert "$LegacyRoots" in PS1 and "foreach ($root in $LegacyRoots)" in PS1
    assert "function Get-ProfileRoots" in PS1
    assert "function Resolve-ProfilePath" in PS1
    assert "Resolve-ProfilePath \".venvs\\flubnf-engine\"" in PS1, (
        "the engine venv default no longer probes for one an earlier release "
        "built under a different profile root, so re-running setup on such a "
        "machine would build a second one beside the working install")


def test_the_protected_set_includes_the_public_folders_and_the_machines_own():
    """The protected set includes the C:\\Users\\Public variants and the
    machine's own Get-MpPreference folder list."""
    for name in ("CommonDocuments", "CommonPictures", "CommonVideos",
                 "CommonMusic"):
        assert name in PS1, f"{name} is missing from the protected-folder set"
    assert "ControlledFolderAccessProtectedFolders" in PS1, (
        "setup.ps1 never asks Defender which folders it actually protects, "
        "so a folder IT added is invisible to the warning")
    assert "ControlledFolderAccessDefaultProtectedFolders" in PS1
    assert "Folders = $folders" in PS1 or "Folders = @()" in PS1
    assert "@($Cfa.Folders)" in PS1, (
        "the machine's own protected-folder list is fetched and then not "
        "unioned into the set the paths are tested against")


def test_the_two_disk_only_modes_are_not_reported_as_a_mystery():
    """Modes 3 and 4 guard only boot sectors: not reported as unrecognised."""
    for token in ("BlockDiskModificationOnly", "AuditDiskModificationOnly"):
        assert token in PS1, f"{token} is not handled by Get-CfaState"
    body = PS1[PS1.index("function Get-CfaState"):
               PS1.index("$Hub = Resolve-Checkout")]
    three = body.index('$s -eq "3"')
    unknown = body.rindex('which this script does not recognise')
    assert three < unknown, (
        "mode 3 falls through to the unrecognised branch")


def test_a_failed_clone_does_not_pin_the_location_it_failed_at():
    """FLUBNF_HUB is recorded only after a successful clone: it wins over
    every later resolution, so a failed location would be pinned forever."""
    assert "$HubCloneFailed" in PS1
    assert "if ($HubCloneFailed) {" in PS1, (
        "the FLUBNF_HUB write is unconditional again")
    write = PS1.index('SetEnvironmentVariable("FLUBNF_HUB", $Hub, "User")')
    guard = PS1.index("if ($HubCloneFailed) {")
    assert guard < write, "the guard no longer precedes the write"
    assert 'SetEnvironmentVariable("FLUBNF_HUB", $null' not in PS1, (
        "setup.ps1 DELETES FLUBNF_HUB on failure. A user who deliberately "
        "set it to a drive that happened to be unplugged today would lose "
        "their configuration; withholding the write is the whole fix")


def test_a_stale_recorded_pin_is_named_with_its_remedy():
    """A machine an older script already pinned is told, with the remedy."""
    assert "$Stale" in PS1
    assert "A NOTE ON WHAT IS ALREADY RECORDED ON THIS MACHINE." in PS1
    assert "FromEnv" in PS1, (
        "setup.ps1 no longer distinguishes a path that came from a recorded "
        "variable from one it resolved itself, so it cannot tell a leftover "
        "from a choice")


def test_the_fit_time_writers_are_on_the_allow_list():
    """A fit runs BNG2.pl under perl in app\\state\\workroots, so remedy 2
    (allow programs) must list perl.exe and run_network.exe too."""
    for token in ("$PerlExe", "$RunNetExe"):
        assert token in PS1, f"{token} is not offered to remedy 2"
    allow = PS1.index("Allow the specific programs through")
    tail = PS1[allow:allow + 3000]
    for token in ("$PerlExe", "$RunNetExe", "$GitExe", "$EnginePy", "$VenvPy",
                  "$PublicPy"):
        assert token in tail, f"{token} is not printed under remedy 2"
    # the public engine's Python writes lwf\out under app\state\workroots: on
    # the allow-list on its route (the default), or wherever it is installed
    assert ('if (($EngineRoute -eq "public") -or (Test-Path -LiteralPath '
            '$PublicPy)) {') in tail
    for needle in ("perl.exe", "run_network.exe", "app\\state\\workroots"):
        assert needle in DOC, f"docs/WINDOWS.md never mentions {needle}"


def test_the_doc_no_longer_claims_the_protection_is_on_by_default():
    """CFA is documented as off by default; no user-visible text may claim
    otherwise."""
    # A bare ban would also forbid the correction ("NOT on by default"), so a
    # hit passes when a negation or retraction precedes it within 90 chars.
    ok = ("not ", "n't", "never", "no longer", "opposite", "wrong",
          "retract", "asserted", "said it was", "instead of")
    bad = []
    for text, where in ((DOC, "docs/WINDOWS.md"),
                        ((REPO / "README.md").read_text(encoding="utf-8"),
                         "README.md"),
                        (PS1, "setup.ps1"),
                        (BAT, "FluBNF.bat"),
                        ((REPO / "flubnf" / "settings.py").read_text(
                            encoding="utf-8"), "flubnf/settings.py")):
        low = " ".join(text.lower().replace("*", "").split())
        # "stock ..." carried the same false claim without "by default"
        for claim in ("on by default", "enabled by default",
                      "on in windows 11 by default",
                      "stock windows 11", "stock setting"):
            start = 0
            while True:
                at = low.find(claim, start)
                if at < 0:
                    break
                start = at + 1
                lead = low[max(0, at - 90):at]
                if not any(marker in lead for marker in ok):
                    bad.append(f"{where}: ...{low[max(0, at - 90):at + 40]}")
    assert not bad, (
        "Controlled Folder Access is asserted to be on by default, which "
        "Microsoft's documentation contradicts:\n  " + "\n  ".join(bad))
    assert "turned off by default" in DOC, (
        "docs/WINDOWS.md no longer states the documented default at all")
    assert "policy" in DOC.lower(), (
        "docs/WINDOWS.md does not mention that a managed machine can have "
        "the setting pushed, which is the likely explanation for the one "
        "machine that has it on")


def test_the_doc_reaches_and_reassures_the_reader_who_saw_the_popup():
    """The section's entry condition covers the mid-fit Defender pop-up and
    reassures before it explains."""
    section = DOC[DOC.index("## Controlled Folder Access"):]
    section = section[:section.index("### What it looks like")]
    # collapsed: prose is hard-wrapped, and a phrase may straddle a break
    low = " ".join(section.lower().split())
    for needle in ("pop-up", "fit stopped"):
        assert needle in low, (
            f"the section entry condition does not cover {needle!r}, which "
            f"is how a student actually arrives here")
    for needle in ("not a virus", "nothing is infected", "no data was lost"):
        assert needle in low, (
            f"the section never says {needle!r}; an alarmed reader needs "
            f"that before the mechanism, not instead of it")
    assert low.index("not a virus") < low.index("ransomware protection"), (
        "the section describes itself as ransomware protection before it "
        "reassures, which reads to an anxious student as confirmation")


def test_the_windows_doc_quotes_every_path_it_tells_a_user_to_type():
    """Paths a user is told to type are quoted: a space in the account name
    splits an unquoted %LOCALAPPDATA% argument in two."""
    bad = []
    for i, line in enumerate(DOC.splitlines(), 1):
        text = line.strip()
        if not (text.startswith("git clone") or text.startswith("setx ")):
            continue
        for var in ("%LOCALAPPDATA%", "%USERPROFILE%"):
            if var in text and f'"{var}' not in text:
                bad.append(f"docs/WINDOWS.md:{i}: {text}")
    assert not bad, (
        "unquoted expansion used as a command argument:\n  " +
        "\n  ".join(bad))


# --- the engine on Windows, and what the doc says about CI ---


def _doc_section(heading: str) -> str:
    """One section of docs/WINDOWS.md, up to the next heading of its level
    or above."""
    level = heading.split(" ", 1)[0]
    start = DOC.index(f"\n{heading}\n")
    stops = [DOC.find(f"\n{'#' * n} ", start + 1)
             for n in range(2, len(level) + 1)]
    stops = [s for s in stops if s > 0]
    return DOC[start:min(stops)] if stops else DOC[start:]


def test_the_windows_doc_lists_the_engine_folders_in_the_launchers_order():
    """Which engine folder wins decides which build runs, so the list the
    doc gives is FluBNF.bat's search, in its order, after FLUBNF_PYBNF."""
    probe = BAT[BAT.index("\n:pybnfprobe"):BAT.index("\n:pybnfresolved")]
    searched = re.findall(r'^set "PYBNFDIR=([^"]+)"\n'
                          r'if exist "%PYBNFDIR%\\\.git" goto :pybnfresolved',
                          probe, re.MULTILINE)
    assert len(searched) == 4, f"the parse of FluBNF.bat broke: {searched}"
    section = _doc_section("### Where it goes")
    listed = re.findall(r"^\d+\. `([^`]+)`", section, re.MULTILINE)
    assert listed == searched, (listed, searched)
    assert "1. the folder `FLUBNF_PYBNF` names, if it holds one" in section


def test_the_windows_doc_puts_the_engine_where_the_launcher_does():
    """The folders a reader is sent to are the ones FluBNF.bat uses: where
    it unpacks the archive, the engine venv, the copy a newer file replaced,
    and the record of a failed install."""
    unpacked = re.search(
        r'if exist "([^"]+)\\pybnf\\pf\.py" set "PYBNFDIR=\1"', BAT).group(1)
    venv = re.search(r'if not defined ENGINEVENV set "ENGINEVENV=([^"]+)"',
                     BAT).group(1)
    replaced = re.search(r'set "KEPT=([^"%]+)%TS%"', BAT).group(1)
    attempt = re.search(r'set "ATTEMPT=(?:%CD%\\)?([^"]+)"', BAT).group(1)
    section = _doc_section("## The particle-filter engine on Windows")
    for where in (unpacked, venv, replaced, attempt):
        assert where in section, f"the engine section never names {where}"
    # the defaults table and remedy 1 name the archive's folder too
    assert f"| `{unpacked}` from the lab's file" in DOC
    assert f'setx FLUBNF_PYBNF "{unpacked}"' in DOC
    assert "flubnf engine-update" in section
    assert "not the production build" in section
    assert "(ENGINE.md)" in section


def test_the_windows_doc_describes_ci_as_the_workflow_runs_it():
    """The Windows jobs are required: the workflow has no continue-on-error,
    so the doc neither mentions it nor promises to promote the jobs later,
    and it quotes each job's fuse as the workflow sets it (the validator
    script's job aside: it needs R, on Ubuntu, and nothing of Windows)."""
    assert "continue-on-error" not in WORKFLOW, (
        "a job may fail without failing the run now, so 'Windows CI is "
        "required' in docs/WINDOWS.md is no longer true")
    assert "continue-on-error" not in DOC
    bullet = DOC[DOC.index("- **Windows CI is required.**"):]
    bullet = " ".join(bullet[:bullet.index("\n- **", 1)].split())
    assert "promoted to required" not in bullet
    jobs = dict(re.findall(r"^  ([\w-]+):\n(?:    .*\n)*?    timeout-minutes: "
                           r"(\d+)", WORKFLOW, re.MULTILINE))
    assert jobs.pop("validator-script")
    fuses = list(jobs.values())
    assert len(fuses) == 6, jobs
    for minutes in fuses:
        assert re.search(rf"\b{minutes}\b", bullet), (
            f"the workflow gives a job {minutes} minutes and the doc does "
            f"not say so")


def test_every_windows_command_in_the_docs_quotes_the_paths_it_expands():
    """The rule above, for every doc that gives Windows commands and every
    command they give: an unquoted %LOCALAPPDATA% or %USERPROFILE% splits in
    two at a space in the account name."""
    commands = ("git ", "setx ", "ren ", "cd /d ", "powershell ", "xcopy ",
                "robocopy ")
    bad = []
    for rel in ("docs/WINDOWS.md", "docs/INSTALL-STUDENTS.md",
                "docs/ENGINE.md", "README.md"):
        text = (REPO / rel).read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            cmd = line.strip()
            if not cmd.startswith(commands):
                continue
            for var in ("%LOCALAPPDATA%", "%USERPROFILE%"):
                if cmd.count(var) != cmd.count(f'"{var}'):
                    bad.append(f"{rel}:{i}: {cmd}")
    assert not bad, (
        "unquoted expansion used as a command argument:\n  " +
        "\n  ".join(bad))
