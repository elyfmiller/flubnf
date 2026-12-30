"""The setup instruction the console prints must be runnable on the machine
reading it: never the macOS-only SetupEngine.command alone on Windows, and
on Windows the route that needs no GitHub account (the lab's engine file in
Downloads, then FluBNF.bat), not setup.ps1, which only diagnoses.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi.testclient import TestClient           # noqa: E402

import flubnf.settings as fs                        # noqa: E402
from app.core import engine_build                   # noqa: E402
from app.ui import templating as ui_templating      # noqa: E402
from app.ui.server import app as srv                # noqa: E402

client = TestClient(srv)
TEMPLATES = Path(__file__).resolve().parents[1] / "ui" / "templates"

MAC_ONLY = "SetupEngine.command"
WINDOWS_SCRIPT = "FluBNF.bat"


def test_engine_setup_hint_names_a_script_this_platform_can_run(monkeypatch):
    for platform, wanted, unwanted in (
        ("darwin", MAC_ONLY, WINDOWS_SCRIPT),
        ("win32", WINDOWS_SCRIPT, MAC_ONLY),
        ("linux", "setup_engine.sh", MAC_ONLY),
    ):
        monkeypatch.setattr(ui_templating, "_platform", lambda p=platform: p)
        hint = str(ui_templating._engine_setup_hint())
        assert wanted in hint, (platform, hint)
        assert unwanted not in hint, (platform, hint)
    # and it is markup, not escaped text: the <code> must survive rendering
    monkeypatch.setattr(ui_templating, "_platform", lambda: "darwin")
    assert "<code>" in str(ui_templating._engine_setup_hint())


def test_the_windows_hint_is_the_lab_file_and_needs_no_github_account(
        monkeypatch):
    monkeypatch.setattr(ui_templating, "_platform", lambda: "win32")
    hint = str(ui_templating._engine_setup_hint())
    assert (f"save the engine file from the lab (<code>"
            f"{engine_build.archive_name()}</code>) in your Downloads folder "
            "and open <code>FluBNF.bat</code> again") in hint
    assert "no GitHub account is needed" in hint
    assert "docs\\ENGINE.md" in hint
    # setup.ps1 installs no engine: it is named only as the switch back to
    # the default; bash scripts do not run there
    assert hint.count("setup.ps1") == 1
    assert ("(this copy is set to the private engine, the fallback; "
            "setup.ps1 -Engine public goes back to the default)") in hint
    for gone in ("setup_engine.sh", "WINDOWS.md"):
        assert gone not in hint, gone


def test_on_the_public_engine_the_hint_is_its_install_step(monkeypatch):
    """The default engine installs with no lab file on every platform: the
    hint is lwf's step, and the private engine's switch comes after it only
    where that engine is installed (engine_fallback)."""
    from app.core.engines import lwf
    monkeypatch.setenv("FLUBNF_ENGINE", "public")
    for platform in ("darwin", "win32", "linux"):
        monkeypatch.setattr(ui_templating, "_platform", lambda p=platform: p)
        hint = str(ui_templating._engine_setup_hint())
        assert hint == str(lwf._setup_step(platform)), (platform, hint)
        assert "engine file" not in hint and "--private" not in hint
    monkeypatch.setattr(ui_templating, "_platform", lambda: "darwin")
    monkeypatch.setattr(fs, "private_engine_installed", lambda: False)
    assert str(ui_templating._engine_fallback_hint()) == ""
    monkeypatch.setattr(fs, "private_engine_installed", lambda: True)
    assert str(ui_templating._engine_fallback_hint()) == (
        "; the private engine installed here runs instead after "
        "./setup_engine.sh --private in the FluBNF folder")
    monkeypatch.setattr(ui_templating, "_platform", lambda: "win32")
    assert ("after powershell -NoProfile -ExecutionPolicy Bypass -File "
            "setup.ps1 -Engine private in the FluBNF folder, then open "
            "FluBNF.bat again") in str(ui_templating._engine_fallback_hint())
    # on the private engine nothing comes after the hint
    monkeypatch.setenv("FLUBNF_ENGINE", "private")
    assert str(ui_templating._engine_fallback_hint()) == ""


def test_no_console_page_names_a_mac_only_script_by_itself_on_windows(
        monkeypatch):
    """A page may name SetupEngine.command only beside the Windows equivalent
    (methods.html lists all three for the platform-neutral public site)."""
    monkeypatch.setattr(ui_templating, "_platform", lambda: "win32")
    for path in ("/", "/methods", "/retro"):
        r = client.get(path)
        assert r.status_code == 200, (path, r.status_code)
        if MAC_ONLY in r.text:
            assert WINDOWS_SCRIPT in r.text, (
                f"{path} names {MAC_ONLY} to a Windows reader with no "
                f"Windows instruction anywhere on the page")


def test_home_and_retro_defer_to_the_platform_hint(monkeypatch):
    """The Setup card and retro warning are conditional (absent on a fully
    installed machine), so check the template sources directly."""
    for name in ("_setup.html", "retro.html"):
        src = (TEMPLATES / name).read_text(encoding="utf-8")
        assert MAC_ONLY not in src, (
            f"{name} hardcodes {MAC_ONLY}; use engine_setup_hint() instead")
        assert "engine_setup_hint()" in src, name


def _missing(*names):
    """settings.check()'s rows for the named components."""
    return [(n, f"/nowhere/{n}", f"{n}: not here") for n in names]


def test_home_offers_the_engine_install_only_when_the_engine_is_missing(
        monkeypatch):
    monkeypatch.setattr(ui_templating, "_platform", lambda: "win32")
    monkeypatch.setattr(fs, "check", lambda verbose=True: _missing(
        "FLUBNF_PY_ENGINE", "FLUBNF_PYBNF", "perl"))
    html = client.get("/").text
    assert "To add the particle-filter engine, save the engine file" in html
    # the engine is installed and only Perl is missing (a first Windows open
    # whose PATH predates the Strawberry Perl it just installed): the run
    # preflight's own Perl message, never "add the engine"
    monkeypatch.setattr(fs, "check", lambda verbose=True: _missing("perl"))
    # every probed version present: the badge counts Perl alone (the probe's
    # "not installed" values count too; test_setup_badge.py)
    from app.ui import versions as _v
    for k in ("pybnf", "bngsim", "bionetgen", "fastapi", "plotly"):
        monkeypatch.setitem(_v.VERSIONS, k, "1.0")
    monkeypatch.setitem(_v.VERSIONS, "perl", "not installed")
    html = client.get("/").text
    assert "To add the particle-filter engine" not in html
    assert "Perl was not found on PATH" in html
    assert "install Strawberry Perl" in html
    assert "1 not installed" in html
    # the hub alone is no engine matter either
    monkeypatch.setattr(fs, "check",
                        lambda verbose=True: _missing("FLUBNF_HUB"))
    html = client.get("/").text
    assert "To add the particle-filter engine" not in html
    assert "Perl was not found" not in html


def test_the_perl_message_on_home_follows_the_platform(monkeypatch):
    monkeypatch.setattr(fs, "check", lambda verbose=True: _missing("perl"))
    monkeypatch.setattr(ui_templating, "_platform", lambda: "darwin")
    html = client.get("/").text
    assert "perl ships with macOS" in html
    assert "Strawberry Perl" not in html


def test_methods_page_stays_platform_neutral_for_the_public_site():
    """app/core/site_build.py harvests methods.html into site/index.html, so
    a platform conditional there would publish the builder's platform."""
    src = (TEMPLATES / "methods.html").read_text(encoding="utf-8")
    assert "engine_setup_hint" not in src
    body = re.sub(r"\{#.*?#\}", "", src, flags=re.S)   # drop Jinja comments
    for name in (MAC_ONLY, "setup_engine.sh", WINDOWS_SCRIPT):
        assert name in body, name


def test_the_engine_venv_and_its_pin_are_credited_to_the_real_installers():
    """FluBNF.bat builds the engine venv on Windows (setup.ps1 only prints
    what is missing), and the bngsim pin is in every engine installer."""
    # Methods' engine fold names them; the public site keeps the pin but
    # not the console's install lines
    methods = " ".join(client.get("/methods").text.split())
    assert ("<code>setup_engine.sh</code> on Linux, <code>FluBNF.bat</code> "
            "on Windows") in methods
    assert "<code>setup.ps1</code> on Windows" not in methods
    assert "bngsim 0.15.1 (pinned by every engine installer)" in methods
    assert "FluBNF.bat installs its own Perl for BNG2.pl, with no administrator" in methods
    from app.core import site_build
    site = " ".join(site_build.harvest_methods({}).split())
    assert "bngsim 0.15.1 (pinned by every engine installer)" in site
    assert "setup_engine.sh" not in site and "no administrator" not in site
    # Home's note names the pin from versions.BNGSIM_PIN
    from app.ui import versions
    assert versions.BNGSIM_PIN == "0.15.1"
    home = (TEMPLATES / "_setup.html").read_text(encoding="utf-8")
    assert "bngsim {{ bngsim_pin }} (pinned by every engine installer)" in home
    assert "(setup_engine.sh)" not in home
    # each installer really pins it (setup_engine.sh names the pin once)
    repo = Path(__file__).resolve().parents[2]
    bat, sh = ((repo / name).read_text(encoding="utf-8")
               for name in ("FluBNF.bat", "setup_engine.sh"))
    assert '"bngsim==0.15.1"' in bat
    assert 'PRIVATE_BNGSIM="0.15.1"' in sh
    assert 'install -q "bngsim==$PRIVATE_BNGSIM"' in sh
