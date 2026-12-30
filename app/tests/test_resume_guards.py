"""A season's weeks come from one configuration: a resume that would run
another engine preset, the other way of the Oracle step, another donor
preset, another form of the calendar model, or a shipped default that has
moved is refused with both sides named, by run_season and by the console's
form, before anything is written. What does not change a model resumes: a
season with nothing left to run, a refreshed donor bank, a record that names
an old default. A stopped week's fits are kept when only what runs after
them changed."""
import html as html_mod
import json
import re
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
            """The resume is refused in these words, with nothing written
            and no Stop or Pause asked of a running replay taken back."""
            retro.stop_path(self.root).touch()
            retro.pause_path(self.root).touch()
            before = self.tree()
            with pytest.raises(exc, match=match):
                self.run(**kw)
            assert self.asked == {} and self.tree() == before
            retro.clear_flags(self.root)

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
    # another part's word is not the week's
    oracle_mod.write_provenance(wd, {"bank": {"applied": True},
                                     "applied": False})
    assert oracle_mod.week_applied(wd) is False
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
    season.run([W1, W2])
    now = season.settings["week_extra"]
    was = "aux_preset:flusurv+flusurv@00000000"
    season.edit(week_extra=was)
    assert season.run() == [W3]
    kept = [{"week_extra": was, "through": W2}]
    assert season.settings["week_extra"] == now
    assert season.settings["week_extra_history"] == kept
    # the next resume, on the same bank, adds nothing and keeps the history
    assert season.run() == []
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
    # one whose record has no such key is from before the form existed
    assert "pooled" in retro.groundhog_form_change(
        {"week_extra": PLAIN.__name__}, EA.shipped_local_pools())


def test_weeks_without_a_record_resume_by_what_they_say(season):
    """Its run_meta.json lost: the weeks' own files still hold the step, and
    nothing says the form, so nothing is refused for it."""
    season.run([W1])
    retro.meta_path(season.root).unlink()
    season.refuses("with the Oracle step; this run leaves it out",
                   week_extra=PLAIN)
    assert season.run([W1, W2]) == [W2]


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


def test_what_the_weeks_carry_is_compared_whoever_records_it(season):
    """A caller whose settings leave out what its week_extra carries is held
    to the same rule, and the season's record says what ran."""
    nd = {"oracle.w": 0.25}
    wx = K.retro_week_extra(SHIPPED, nd)
    assert season.run([W1], week_extra=wx) == [W1]
    assert season.settings["knobs"] == nd
    season.refuses(r"modified: oracle.w=0.25 \(\w+\); this run asks "
                   "for default", retro.KnobsMismatch)
    assert season.run([W1, W2], week_extra=wx) == [W2]


@pytest.mark.parametrize("wx, engine", [(PLAIN, "pf"), (SHIPPED, "analogue")])
def test_a_moved_default_the_weeks_never_read_does_not_matter(
        season, monkeypatch, wx, engine):
    season.run([W1], week_extra=wx, engine=engine)
    _move(monkeypatch, "oracle.w", 0.25)
    assert season.run([W1, W2], week_extra=wx, engine=engine) == [W2]


def test_every_moved_default_nobody_named_is_named(season, monkeypatch):
    season.run([W1])
    _move(monkeypatch, "oracle.w", 0.25)
    _move(monkeypatch, "oracle.narrow", 0.7)
    nd = {"oracle.w": 0.5}
    season.refuses(r"with Spread narrowing 1, the default then \(0\.7 now\)\. Set",
                   retro.KnobsMismatch, settings={"knobs": nd},
                   week_extra=K.retro_week_extra(SHIPPED, nd))
    # so is one that moved beside a setting asked for at another value
    season.refuses("with Spread narrowing 1, the default then",
                   retro.KnobsMismatch,
                   week_extra=K.retro_week_extra(SHIPPED, {"oracle.w": 0.3}))


def test_a_stop_from_an_earlier_replay_does_not_end_this_one(season,
                                                             monkeypatch):
    season.run([W1])
    retro.stop_path(season.root).touch()
    retro.pause_path(season.root).touch()
    assert season.run([W1, W2]) == [W2]
    assert not retro.pause_path(season.root).exists()
    # one pressed again while this one was starting is its own
    retro.stop_path(season.root).touch()
    from app.core import engine_build as EB

    def pressed(path=None):
        retro.request_stop(season.root)
        return {}
    monkeypatch.setattr(EB, "engine_build", pressed)
    with pytest.raises(retro.SeasonStopped):
        season.run()
    assert season.asked == {}
    # and one taken back in that moment is no error
    monkeypatch.setattr(EB, "engine_build", lambda path=None: (
        retro.stop_path(season.root).unlink(), {})[1])
    assert season.run() == [W3]


def test_todays_defaults_are_the_ones_an_older_record_is_read_by():
    assert K.replay_differences({}, {}) == []
    # one that came later among them, at the value that changes nothing: an
    # older record does not follow its default when that moves
    assert set(K.replay_defaults()) <= set(K.DEFAULTS_BEFORE_TABLES)


@pytest.mark.parametrize("prior", [
    {}, {K.DEFAULTS_KEY: {}}, {K.DEFAULTS_KEY: "abc"},
    {K.DEFAULTS_KEY: {"pf.jitter": 0.15}}])
def test_a_record_older_than_a_setting_ran_without_it(monkeypatch, prior):
    _move(monkeypatch, "pf.narrow", 0.9)
    assert [(k.key, had, asks) for k, had, asks in K.replay_differences(
        {**prior, "oracle": "none"}, {}, step=False)] == [
            ("pf.narrow", 1.0, 0.9)]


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
    ({"seed_salt": 1}, {}, False),
    ({"continue_states": True}, {}, False),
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
    assert (f"flubnf retro run {SEASON} {command} --locations Ohio, or "
            "archive") in detail


def _work(season, launched, monkeypatch):
    """Do what the console's worker does with a launch: the weeks replayed."""
    (a, kw), = launched
    _, names, width, replicates, particles, settings, engine = a
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))
    season.asked = {}
    retro.run_season(season.root, SEASON, names, replicates=replicates,
                     particles=particles, width=width, settings=settings,
                     engine=engine, **kw)
    return sorted(season.asked)


@pytest.mark.parametrize("begun", [
    ["--oracle", "none"],
    ["--oracle", "none", "--national"],
    ["--oracle", "none", "--locations", "New York,Ohio"],
    ["--oracle", "none", "--knob", "pf.jitter=0.3"],
    ["--oracle", "none", "--knob", "pf.replicates=2"],
    ["--oracle", "none", "--replicates", "2"],
    ["--oracle", "none", "--knob", "run.drop_same_day=true"],
    ["--oracle", "none", "--knob", "groundhog.zero_anchor=level"],
    ["--aux", "iliplus"], ["--aux", "none"],
    ["--aux", "iliplus", "--knob", "groundhog.own_share=0.3"]])
@pytest.mark.parametrize("moved", [False, True])
def test_the_command_a_refusal_gives_finishes_the_season(
        season, console, monkeypatch, tmp_path, begun, moved):
    import re
    import shlex

    import flubnf.settings as fs
    fs.load_locations().to_csv(tmp_path / "locations.csv", index=False)
    monkeypatch.setattr(fs, "LOCATIONS", tmp_path / "locations.csv")

    def run(args, weeks):
        monkeypatch.setattr(retro, "season_vintages", lambda s: list(weeks))
        season.asked = {}
        r = CliRunner().invoke(cli, ["retro", "run", SEASON, "--root",
                                     str(season.root), *args])
        assert r.exit_code == 0, r.output
        return sorted(season.asked)
    assert run(begun, [W1]) == [W1]
    before = season.settings
    if moved:
        _move(monkeypatch, "pf.jitter", 0.4)
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))
    started, _, detail = console()
    assert started == []
    line = re.search(r"flubnf retro run (.*), or archive", detail)[1]
    assert (" --locations " in line) is ("--locations" in begun)
    assert run(shlex.split(line)[1:], WEEKS) == [W2, W3]
    for k in ("locations", "knobs", "groundhog_local_pools", "oracle"):
        assert season.settings.get(k) == before.get(k), k


def test_the_form_and_the_replay_give_one_reason(season, console,
                                                 monkeypatch):
    """A season of the pooled form whose default has moved too: no value
    would resume it, so neither says to set one."""
    season.run([W1])
    launched, _, _ = console()
    season.edit(groundhog_local_pools=None)
    _move(monkeypatch, "oracle.w", 0.25)
    started, flash, detail = console()
    assert started == [] and "the pooled Groundhog" in flash
    assert "Set the value" not in detail and "flubnf retro" not in detail
    with pytest.raises(retro.GroundhogFormMismatch, match="the pooled"):
        _work(season, launched, monkeypatch)


@pytest.mark.parametrize("nd", [{}, {"pf.jitter": 0.3}])
def test_the_value_the_weeks_ran_at_resumes_from_the_form(
        season, console, monkeypatch, nd):
    """What the refusal says to do works to the end: started by the form and
    taken by the replay, on a record with settings of its own or none."""
    season.run([W1], **({"settings": {"knobs": nd}, "week_extra":
                         K.retro_week_extra(SHIPPED, nd)} if nd else {}))
    before = season.settings
    _move(monkeypatch, "oracle.w", 0.25)
    assert "Set the value they ran at" in console()[2]
    fields = retro.resume_form_fields
    monkeypatch.setattr(retro, "resume_form_fields", lambda meta: {
        **fields(meta), "knobs": json.dumps({**nd, "oracle.w": 0.5})})
    assert _work(season, console()[0], monkeypatch) == [W2, W3]
    assert season.asked[W2]["knobs"]["oracle.w"] == 0.5
    assert season.settings.get("knobs") == before.get("knobs")


@pytest.mark.parametrize("form, says", [
    ("x", "a Groundhog whose form cannot be read"), ([], "the pooled")])
def test_a_damaged_record_is_refused_in_words(season, console, form, says):
    season.run([W1])
    season.edit(groundhog_local_pools=form, week_extra_history="abc")
    started, flash, detail = console()
    assert started == [] and says in flash and "Archive" in detail
    season.refuses(says, retro.GroundhogFormMismatch)
    season.edit(groundhog_local_pools=EA.shipped_local_pools())
    season.run([W1, W2])
    assert "week_extra_history" not in season.settings


def test_the_form_resumes_what_it_can(season, console):
    season.run([W1])
    (_, kw), = console()[0]
    assert kw == {}                              # the shipped call, as before
    # a command-line tree of the shipped settings is the same season
    season.edit(scope="custom", national=False)
    assert len(console()[0]) == 1


def _without_step(season, monkeypatch):
    season.edit(week_extra=PLAIN.__name__, oracle="none")
    (season.root / "weeks" / W1 / "oracle.json").unlink()


def _refused_builds(season, monkeypatch):
    from app.core import engine_build as EB
    season.edit(engine_build={"commit": "a" * 40, "dirty": False})
    monkeypatch.setattr(EB, "engine_build",
                        lambda path=None: {"commit": "b" * 40, "dirty": False})


@pytest.mark.parametrize("state", ["stopped", "interrupted", "done"])
@pytest.mark.parametrize("change, taken", [
    (lambda s, m: None, True),
    (lambda s, m: s.edit(groundhog_local_pools=None), False),
    (_without_step, False),
    (lambda s, m: s.edit(particles="12", knobs={"pf.particles": -1}), False),
    (lambda s, m: _move(m, "oracle.w", 0.25), False),
    (lambda s, m: _move(m, "pf.particles", 20_000), True),
    (_refused_builds, False)])
def test_the_pages_offer_resume_exactly_where_it_is_taken(
        season, console, monkeypatch, state, change, taken):
    """The card's button, the season page's link and the start-over prompt
    ask what the form asks, and say why not in its words."""
    season.run([W1])
    change(season, monkeypatch)
    meta = retro.read_meta(season.root)
    retro.write_meta(season.root, {**meta, "status": state})
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))
    page = TestClient(srv.app)

    def read():
        RS._retro_status.clear()
        if state == "interrupted":
            RS._retro_status[SEASON] = state
        before = season.tree()
        out = (page.get("/retro").text, page.get(f"/retro/{SEASON}").text,
               page.get(f"/api/retro/startover?season={SEASON}").json())
        assert before == {k: v for k, v in season.tree().items()
                          if k in before}
        return out
    card, own, prompt = read()
    started, flash, detail = console()
    assert bool(started) is taken, flash
    assert ('class="resume-run"' in card) is taken
    assert ("Resume on Retrospective" in own) is taken
    assert ("Replay on Retrospective" in own) is not taken
    assert (prompt["resume_refused"] == "") is taken
    assert ("Resume cannot" in _card_words(card)) is not taken
    if state == "done":
        assert ("runs only those weeks" in card) is taken
        assert ("(Resume cannot run them)" in own) is not taken
    if not taken:
        why = prompt["resume_refused"]
        if flash:                      # (a refused setting says so in its row)
            assert flash == f"Not started: {why}.".replace(
                "; a resume ", "; this run ")
        assert why in _card_words(card)
        assert not detail or detail in _card_words(card)


def _card_words(html):
    """The first season card's words, without the page's scripts."""
    card = html.split('class="card season-card"')[1].split("<script")[0]
    return re.sub(r"\s+", " ", html_mod.unescape(card))


def test_a_replay_that_cannot_be_resumed_is_priced_whole(season, console,
                                                         monkeypatch):
    """The form's cost counts the weeks left only where a resume runs them."""
    season.run([W1])
    monkeypatch.setattr(retro, "season_vintages", lambda s: list(WEEKS))

    def left(why):
        return ui_retro._form_costs(
            [{"name": SEASON, "resume_refused": why}], {}, ["Ohio"],
            {})["rt_costs"][SEASON]["left"]
    assert left(None) == [W2, W3] and left(("why", "how")) is None


def test_the_form_offers_no_command_that_would_not_match(season, console):
    season.run([W1])
    season.edit(groundhog_local_pools=None)
    started, flash, detail = console()
    assert started == [] and flash.endswith(
        "replayed with the pooled Groundhog; this run asks for the own-state "
        "Groundhog.")
    assert "flubnf retro" not in detail and "Archive or discard" in detail
    # two of the own-state form are told apart by their settings
    assert "own_share 0.3)" in retro.groundhog_form_change(
        {"groundhog_local_pools": {"own_share": 0.3}}, {"own_share": 0.5})
    # nor one that would only be refused in its turn, for the form
    season.edit(week_extra=PLAIN.__name__, oracle="none")
    (season.root / "weeks" / W1 / "oracle.json").unlink()
    started, flash, detail = console()
    assert started == [] and "without the Oracle step" in flash
    assert "flubnf retro" not in detail and "Archive or discard" in detail
    has = {"locations": ["Ohio"], "week_extra": OTHER.__name__}
    assert retro.command_line_flags(has, "applied")
    for prior, step in [({**has, "week_extra": "mine"}, "none"),
                        (has, retro.STEP_MIXED),
                        ({**has, "week_extra": SHIPPED.__name__}, "applied"),
                        ({**has, "engine": "analogue"}, None),
                        ({**has, "locations": None}, "none")]:
        assert retro.command_line_flags(prior, step) == "", prior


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


@pytest.mark.parametrize("step, key, value, other", [
    ("applied", "oracle.w", 0.25, "pf.narrow"),
    ("none", "pf.narrow", 0.9, "oracle.w")])
def test_a_replay_from_before_a_default_moved_is_no_reference(
        monkeypatch, step, key, value, other):
    """An experiment is compared with today's shipped replay; a default the
    replay's step never reads is no difference."""
    meta = {"settings": {
        "engine": "pf", "oracle": step, "particles": 10_000,
        "replicates": 3, "scope": "all", "national": True}}
    assert X._shipped(meta, step)
    _move(monkeypatch, other, 0.75)
    assert X._shipped(meta, step)
    _move(monkeypatch, key, value)
    assert not X._shipped(meta, step)
    assert X._shipped({"settings": {
        **meta["settings"], K.DEFAULTS_KEY: K.replay_defaults()}}, step)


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
