"""A season's weeks come from one configuration: a resume that would run
another engine preset, the other way of the Oracle step, another donor
preset, another form of the calendar model, or a shipped default that has
moved is refused with both sides named, by run_season and by the console's
form, before anything is written. What does not change a model resumes: a
season with nothing left to run, a refreshed donor bank, a record that names
an old default. A stopped week's fits are kept when only what runs after
them changed."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest                                                # noqa: E402
from fastapi.testclient import TestClient                    # noqa: E402
from typer.testing import CliRunner                          # noqa: E402

from app.core import experiments as X                        # noqa: E402
from app.core import knobs as K                              # noqa: E402
from app.core import oracle as oracle_mod                    # noqa: E402
from app.core import retro                                   # noqa: E402
from app.core.engines import analogue as EA                  # noqa: E402
from app.ui import retro_seasons as RS                       # noqa: E402
from app.ui import server as srv                             # noqa: E402
from app.ui import state as ui_state                         # noqa: E402
from app.ui.routes import retro as ui_retro                  # noqa: E402
from flubnf import cli_retro                                 # noqa: E402
from flubnf.cli import app as cli                            # noqa: E402

SEASON = "2098-99"
W1, W2, W3 = WEEKS = ["2098-11-07", "2098-11-14", "2098-11-21"]
SHIPPED = EA.aux_preset(EA.SHIPPED_AUX)
PLAIN = cli_retro._oracle_none(SHIPPED)
OTHER = EA.aux_preset("iliplus")


@pytest.fixture
def season(tmp_path, monkeypatch):
    """run(weeks, **run_season's) replays SEASON with nothing fitted: each
    week is stored with the oracle.json its extra asks for. season.asked is
    {week: the extra it ran}."""
    class Season:
        root = tmp_path / SEASON
        asked: dict = {}

        def run(self, weeks=WEEKS, **kw):
            monkeypatch.setattr(retro, "season_vintages",
                                lambda s: list(weeks))
            self.asked = {}
            return retro.run_season(self.root, SEASON, ["Ohio"], width=1, **kw)

        @property
        def settings(self):
            return retro.read_meta(self.root)["settings"]

        def edit(self, **change):
            """Rewrite the record's settings; None takes a key out."""
            m = retro.read_meta(self.root)
            for k, v in change.items():
                m["settings"].pop(k, None)
                if v is not None:
                    m["settings"][k] = v
            retro.write_meta(self.root, m)

        def tree(self):
            return {str(f.relative_to(self.root)): f.read_bytes()
                    for f in sorted(self.root.rglob("*")) if f.is_file()}

        def refuses(self, match, exc=retro.ResumeMismatch, **kw):
            """The resume is refused in these words, with nothing written."""
            before = self.tree()
            with pytest.raises(exc, match=match):
                self.run(**kw)
            assert self.asked == {} and self.tree() == before

    s = Season()

    def week(root, season_, asof, *a, extra=None, engine="pf", **kw):
        s.asked[asof] = dict(extra or {})
        wd = Path(root) / "weeks" / asof
        wd.mkdir(parents=True)
        (wd / retro.SAMPLES_JSON).write_text(json.dumps({"asof": asof}))
        if engine == "pf":
            oracle_mod.write_provenance(
                wd, {"applied": oracle_mod.wanted(extra)})
    monkeypatch.setattr(retro, "run_week", week)
    from app.core import engine_build as EB
    monkeypatch.setattr(EB, "engine_build", lambda path=None: {})
    return s


# ------------------------------------------------ what a week_extra declares

@pytest.mark.parametrize("base", [SHIPPED, OTHER, EA.bare_analogue])
@pytest.mark.parametrize("plain", [False, True])
@pytest.mark.parametrize("nd", [{}, {"oracle.narrow": 0.7},
                                {"pf.jitter": 0.3}])
def test_every_wrapper_declares_what_its_weeks_carry(base, plain, nd):
    """The season's record is read from what the callable declares, never by
    calling it: the two must agree, however it was wrapped."""
    wx = K.retro_week_extra(cli_retro._oracle_none(base) if plain else base,
                            nd)
    week = wx(W1, 0, [W1])
    assert getattr(wx, "local_pools", None) == week.get("local_pools")
    assert wx.oracle == ("applied" if oracle_mod.wanted(week) else "none")
    assert (wx.oracle == "none") is plain
    assert retro.donor_names(wx.__name__) == retro.donor_names(base.__name__)
    assert base(W1, 0, [W1]) == {k: v for k, v in week.items()
                                 if k in ("aux_pools", "local_pools")}


@pytest.mark.parametrize("step", [True, False])
def test_an_experiments_weeks_declare_the_same(step):
    from app.core import library
    ref = "sihrs"
    fp = library.resolve(ref)["fingerprint"]
    wx = X._week_extra({"model": ref, "model_fingerprint": fp,
                        "oracle": step})
    week = wx(W1, 0, [W1])
    assert wx.local_pools == week["local_pools"] == EA.shipped_local_pools()
    assert wx.oracle == ("applied" if step else "none")
    assert oracle_mod.wanted(week) is step and week["model"] == ref


def test_a_replay_without_the_step_records_the_form_it_ran(season):
    season.run([W1], week_extra=PLAIN)
    assert (season.settings["groundhog_local_pools"]
            == season.asked[W1]["local_pools"] == EA.shipped_local_pools())


# ------------------------------------------------------------ the Oracle step

@pytest.mark.parametrize("first, then, words", [
    (SHIPPED, PLAIN, "with the Oracle step; this run leaves it out"),
    (PLAIN, SHIPPED, "without the Oracle step; this run takes it")])
@pytest.mark.parametrize("files", [True, False])
def test_a_resume_never_takes_the_step_the_other_way(season, first, then,
                                                     words, files):
    season.run([W1], week_extra=first)
    if files:                        # each week's own file says it, whatever
        season.edit(oracle="none" if first is SHIPPED else "applied")
    else:                            # the record does; and that, when none do
        (season.root / "weeks" / W1 / "oracle.json").unlink()
    season.refuses(words, week_extra=then)
    assert season.run(week_extra=first) == [W2, W3]
    assert set(season.asked) == {W2, W3}
    assert season.settings["oracle"] == retro.ORACLE_STEP_WORDS[first.oracle]


def test_weeks_of_both_kinds_are_never_added_to(season):
    season.run([W1, W2], week_extra=SHIPPED)
    oracle_mod.write_not_applied(season.root / "weeks" / W2, W2, "test")
    for wx in (SHIPPED, PLAIN):
        season.refuses("some replayed with the Oracle step and some without",
                       week_extra=wx)


def test_weeks_from_before_the_step_resume_as_they_did(season):
    season.run([W1])
    (season.root / "weeks" / W1 / "oracle.json").unlink()
    season.edit(oracle=None)
    assert season.run() == [W2, W3]
    assert season.settings["oracle"] == "applied"


@pytest.mark.parametrize("wx, says", [(SHIPPED, "applied"),
                                      (PLAIN, "none (the plain filter, a "
                                              "research run)")])
def test_a_resume_with_nothing_left_keeps_the_record(season, wx, says):
    season.run(week_extra=wx)
    before = season.settings
    assert before["oracle"] == says
    assert season.run(week_extra=wx) == [] and season.asked == {}
    assert season.settings == {**before,
                               "output_floor": before["output_floor"]}


def test_a_caller_that_declares_nothing_is_held_to_the_step(season):
    """A week_extra of one's own says which way the step goes only in each
    week's dictionary: a week that turns is not stored."""
    def turns(asof, i, vintages):
        return {"oracle": "none"} if asof == W2 else {}
    assert season.run(week_extra=turns) == [W1, W3]
    assert set(season.asked) == {W1, W3}
    assert (f"{W2}: the season's weeks were replayed with the Oracle step; "
            "this week leaves it out") in (
                season.root / "failures.log").read_text()


def test_a_stored_week_is_asked_without_its_quantiles(tmp_path, monkeypatch):
    """The key is read from the head of the file: a week's oracle.json is a
    few MB. A file that says it later is read whole; none says nothing."""
    wd = tmp_path / W1
    wd.mkdir()
    assert oracle_mod.week_applied(wd) is None
    pad = {"quantiles": "x" * 9000}
    oracle_mod.write_provenance(wd, {**pad, "applied": False})
    assert oracle_mod.week_applied(wd) is False
    (wd / "oracle.json").write_text("{}")
    assert oracle_mod.week_applied(wd) is None
    oracle_mod.write_provenance(wd, {"applied": True, **pad})
    monkeypatch.setattr(oracle_mod, "read_provenance",
                        lambda d: pytest.fail("the whole file was parsed"))
    assert oracle_mod.week_applied(wd) is True


# -------------------------------------------- donors, engine preset and form

@pytest.mark.parametrize("engine", retro.ENGINES)
@pytest.mark.parametrize("first, then, words", [
    (SHIPPED, OTHER, "donor preset flusurv; this run asks for donor preset "
                     "iliplus"),
    (OTHER, SHIPPED, "donor preset iliplus; this run asks for donor preset "
                     "flusurv"),
    (SHIPPED, EA.bare_analogue, "donor preset flusurv; this run asks for no "
                                "donor preset")])
def test_a_resume_never_draws_on_other_donors(season, engine, first, then,
                                              words):
    season.run([W1], engine=engine, week_extra=first)
    season.refuses(words, engine=engine, week_extra=then)


@pytest.mark.parametrize("by_knob_first", [True, False])
def test_donors_named_two_ways_are_the_same_donors(season, by_knob_first):
    """--aux names the donors, the form sets a knob: a season begun one way
    resumes the other, under the record it began with."""
    nd = {"groundhog.aux": "iliplus"}
    knob = {"settings": {"knobs": nd},
            "week_extra": K.retro_week_extra(OTHER, nd)}
    flag = {"week_extra": OTHER}
    first, then = (knob, flag) if by_knob_first else (flag, knob)
    season.run([W1], **first)
    before = season.settings
    assert season.run([W1, W2], **then) == [W2]
    assert season.settings.get("knobs") == before.get("knobs")
    assert season.settings.get("knobs_digest") == before.get("knobs_digest")
    season.refuses("donor preset iliplus; this run asks for donor preset "
                   "flusurv", week_extra=SHIPPED)


def test_a_refreshed_bank_resumes_and_both_are_on_record(season):
    season.run([W1])
    now = season.settings["week_extra"]
    was = "aux_preset:flusurv+flusurv@00000000"
    season.edit(week_extra=was)
    assert season.run([W1, W2]) == [W2]
    kept = [{"week_extra": was, "through": W1}]
    assert season.settings["week_extra"] == now
    assert season.settings["week_extra_history"] == kept
    # the next resume, on the same bank, adds nothing and keeps the history
    assert season.run() == [W3]
    assert season.settings["week_extra_history"] == kept


def test_a_resume_never_changes_the_engine_preset(season):
    season.run([W1], engine="analogue")
    season.refuses("from the Groundhog only preset, which fits no filter; "
                   "this run asks for Oracle SIHRS and the Groundhog")
    season.edit(engine="pf")
    season.refuses("from the Oracle SIHRS and the Groundhog preset; this run "
                   "asks for Groundhog only", engine="analogue")


def test_a_filter_replay_of_the_pooled_form_is_not_resumed(season):
    """Its record has no groundhog_local_pools: from before 2026-10-15."""
    season.run([W1])
    season.edit(groundhog_local_pools=None)
    season.refuses("the pooled Groundhog", retro.GroundhogFormMismatch)


def test_a_command_line_record_that_misnamed_its_form_resumes(season):
    """Until 2026-12-30 a replay without the Oracle step recorded the pooled
    form (null) and ran its preset's; the bare one did run pooled."""
    season.run([W1], week_extra=PLAIN)
    m = retro.read_meta(season.root)
    m["settings"]["groundhog_local_pools"] = None
    retro.write_meta(season.root, m)
    assert season.run([W1, W2], week_extra=PLAIN) == [W2]
    assert (season.settings["groundhog_local_pools"]
            == EA.shipped_local_pools())
    bare = {"groundhog_local_pools": None,
            "week_extra": "bare_analogue+oracle:none"}
    assert "pooled" in retro.groundhog_form_change(
        bare, EA.shipped_local_pools())
    assert retro.groundhog_form_change(bare, None) is None


# ------------------------------------------------------- defaults that move

def _move(monkeypatch, key, value):
    import dataclasses
    new = dataclasses.replace(K.BY_KEY[key], default=value)
    monkeypatch.setitem(K.BY_KEY, key, new)
    monkeypatch.setattr(K, "REGISTRY", tuple(
        new if k.key == key else k for k in K.REGISTRY))


@pytest.mark.parametrize("table", [True, False])
def test_a_default_that_moved_is_not_run_into_a_season(season, monkeypatch,
                                                       table):
    """By the season's own defaults, or those of 2026-12-30 for a season
    whose record has none."""
    season.run([W1])
    assert season.settings[K.DEFAULTS_KEY] == K.replay_defaults()
    if not table:
        season.edit(**{K.DEFAULTS_KEY: None})
    before = season.settings
    _move(monkeypatch, "oracle.w", 0.25)
    season.refuses(r"Oracle blend weight 0\.5, the default then \(0\.25 now\)",
                   retro.KnobsMismatch)
    # the value they ran at, asked for by name, is the same model: it
    # resumes, and the record its weeks were stored under stays
    nd = {"oracle.w": 0.5}
    assert season.run([W1, W2], settings={"knobs": nd},
                      week_extra=K.retro_week_extra(SHIPPED, nd)) == [W2]
    assert season.asked[W2]["knobs"] == nd
    now = season.settings
    assert "knobs" not in now and "knobs_digest" not in now
    assert now.get(K.DEFAULTS_KEY) == before.get(K.DEFAULTS_KEY)
    # one that does not reach the weeks is no difference
    assert K.replay_differences(now, {}, members=K.GH_ONLY) == []
    assert K.replay_differences(now, {}, step=False) == []
    assert [k.key for k, _, _ in K.replay_differences(now, {})] == ["oracle.w"]


def test_todays_defaults_are_the_ones_an_older_record_is_read_by():
    assert K.replay_differences({}, {}) == []
    assert set(K.replay_defaults()) <= set(K.DEFAULTS_BEFORE_TABLES)


# ------------------------------------------------- the fits a stop leaves

def _manifest(**extra):
    return {"locations": ["Ohio"], "replicates": 3, "extra": extra}


@pytest.mark.parametrize("a, b, same", [
    (SHIPPED(W1, 0, []), OTHER(W1, 0, []), True),
    (SHIPPED(W1, 0, []), PLAIN(W1, 0, []), True),
    (SHIPPED(W1, 0, []), {}, True),
    ({"oracle": "applied"}, {}, True),
    ({"knobs": {"oracle.w": 0.25}}, {"knobs": {"oracle.narrow": 0.7}}, True),
    ({"knobs": {"pf.jitter": 0.3}, "jitter": 0.3}, {}, False),
    ({"model": "sihrs"}, {}, False),
    ({"seed_anchor": 5}, {"seed_anchor": 6}, False)])
def test_only_what_a_fit_reads_starts_a_week_again(tmp_path, monkeypatch,
                                                   a, b, same):
    a, b = _manifest(**a), _manifest(**b)
    assert K.same_fits(a, b) is K.same_fits(b, a) is same
    assert not K.same_fits(a, {**b, "replicates": 2})
    assert not K.same_fits(None, b)
    prepared = []

    def prepare(spec, wd):
        prepared.append(wd)
        (wd / "cells.json").write_text('[{"key": "c"}]')
        return [{"key": "c"}]
    monkeypatch.setattr(retro.pf_engine, "prepare", prepare)
    retro._prepare_week(tmp_path, W1, None, a)
    retro.mark_cell_done(tmp_path / "weeks" / W1, "c")
    retro._prepare_week(tmp_path, W1, None, b)
    assert len(prepared) == (1 if same else 2)
    assert retro.cells_done(tmp_path / "weeks" / W1) == (
        {"c"} if same else set())


# ------------------------------------------------------- the console's form

@pytest.fixture
def console(season, tmp_path, monkeypatch, pf_engine_ready):
    monkeypatch.setattr(RS, "RETRO_ROOT", tmp_path)
    monkeypatch.setattr(RS, "RETRO_SEAL", tmp_path / "noseal")
    monkeypatch.setattr(retro, "available_seasons", lambda: [SEASON])
    status, seasons = dict(ui_state._status), dict(RS._retro_status)
    ui_state._status["running"] = None
    launched = []
    monkeypatch.setattr(ui_retro, "_retro_bg",
                        lambda *a, **k: launched.append((a, k)))

    def resume():
        """Press Resume: (what started, the notice, its detail)."""
        launched.clear()
        RS._retro_status.clear()
        for k in ("flash", "flash_kind", "flash_detail"):
            ui_state._status[k] = None
        r = TestClient(srv.app).post(
            "/retro/run", data=retro.resume_form_fields(
                retro.read_meta(season.root)), follow_redirects=False)
        assert r.status_code == 303
        return (list(launched), ui_state._status.get("flash") or "",
                ui_state._status.get("flash_detail") or "")
    yield resume
    ui_state._status.clear()
    ui_state._status.update(status)
    RS._retro_status.clear()
    RS._retro_status.update(seasons)


@pytest.mark.parametrize("wx, words, command", [
    (PLAIN, "without the Oracle step; this run takes it", "--oracle none"),
    (OTHER, "donor preset iliplus; this run asks for donor preset flusurv",
     "--aux iliplus"),
    (cli_retro._oracle_none(EA.bare_analogue), "without the Oracle step",
     "--oracle none --aux none")])
def test_the_form_refuses_what_it_cannot_ask_for(season, console, wx, words,
                                                 command):
    season.run([W1], week_extra=wx)
    before = season.tree()
    started, flash, detail = console()
    assert started == [] and season.tree() == before
    assert flash.startswith(f"Not started: {SEASON} has 1 week replayed ")
    assert words in flash
    assert f"flubnf retro run {SEASON} {command}, or archive" in detail


def test_the_form_resumes_what_it_can(season, console):
    season.run([W1])
    (_, kw), = console()[0]
    assert kw == {}                              # the shipped call, as before
    # a command-line tree of the shipped settings is the same season
    season.edit(scope="custom", national=False)
    assert len(console()[0]) == 1


def test_the_form_offers_no_command_that_would_not_match(season, console):
    season.run([W1])
    season.edit(groundhog_local_pools=None)
    started, flash, detail = console()
    assert started == [] and "the pooled Groundhog" in flash
    assert "flubnf retro" not in detail and "Archive or discard" in detail
    assert retro.command_line_flags({"week_extra": "mine"}, "none") == ""
    assert retro.command_line_flags({}, retro.STEP_MIXED) == ""
    assert retro.command_line_flags(
        {"week_extra": SHIPPED.__name__}, "applied") == ""


def test_the_form_names_a_default_that_moved(season, console, monkeypatch):
    season.run([W1])
    _move(monkeypatch, "oracle.w", 0.25)
    started, flash, detail = console()
    assert started == []
    assert "Oracle blend weight 0.5, the default then (0.25 now)" in flash
    assert "Set the value they ran at" in detail


# ---------------------------------------------------------- the command line

@pytest.fixture
def command(season, monkeypatch, tmp_path):
    import flubnf.settings as fs
    t = fs.load_locations()                  # the packaged table: no clone
    t.to_csv(tmp_path / "locations.csv", index=False)
    monkeypatch.setattr(fs, "LOCATIONS", tmp_path / "locations.csv")
    states = list(t.location_name[(t.location.str.len() == 2)
                                  & (t.abbreviation != "US")])
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))
    got = []
    monkeypatch.setattr(retro, "run_season",
                        lambda *a, **k: got.append((a, k)) or [])

    def run(*args):
        got.clear()
        r = CliRunner().invoke(cli, ["retro", "run", SEASON, "--root",
                                     str(season.root), *args])
        assert len(got) == 1, r.output
        return got[0][0][2], got[0][1]["settings"]
    run.states = states
    return run


def test_the_command_line_records_its_scope(command):
    names, said = command()
    assert names == command.states and len(names) == 52
    assert said == {"scope": "all", "national": False}
    names, said = command("--national")
    assert names == [*command.states, "US"]
    assert said == {"scope": "all", "national": True}
    assert command("--locations", "Ohio, Utah")[1] == {
        "scope": "custom", "national": False}


def test_a_command_line_replay_can_be_an_experiments_reference(season,
                                                               command):
    _, said = command("--national")
    assert X._shipped({"settings": {
        "engine": "pf", "oracle": "applied", "particles": 10_000,
        "replicates": 3, **said}})


@pytest.mark.parametrize("us", ["US", "United States", None])
def test_all_follows_the_seasons_own_list(season, command, us):
    """A season the console began with US resumes from the command line, and
    one begun without it is not given it."""
    begun = [*reversed(command.states), *([us] if us else [])]
    retro.write_meta(season.root, {"settings": {"locations": begun}})
    names, said = command()
    assert names == begun and said == {"scope": "all", "national": bool(us)}
    assert command("--national")[0] == (begun if us else [*begun, "US"])
    # a season over a few states is not "all": its scope refuses the resume
    retro.write_meta(season.root, {"settings": {"locations": ["Ohio"]}})
    assert command()[0] == command.states
