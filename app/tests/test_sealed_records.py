"""Two sealed records, one Retrospective tab. The production engine's
record (the reseal) is served ahead of the v1.0.0 seal, a live replay of
the app's own is the season's page as soon as it has a week, the sealed
record then has an address of its own, and both sealed trees are read only
and protected from the storage page."""
from pathlib import Path

import pytest

from app.ui.routes import storage as ui_storage
from app.ui import retro_seasons as ui_retro_seasons


def _season_tree(root: Path, season: str, weeks: int) -> Path:
    d = root / season / "weeks"
    for i in range(weeks):
        w = d / ("2098-01-%02d" % (i + 1))
        w.mkdir(parents=True)
        (w / "samples.json").write_text("{}")
    return root / season


@pytest.fixture()
def roots(tmp_path, monkeypatch):
    live, reseal, seal = (tmp_path / "retro", tmp_path / "retro_reseal",
                          tmp_path / "retro_seal")
    monkeypatch.setattr(ui_retro_seasons, "RETRO_ROOT", live)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_RESEAL", reseal)
    monkeypatch.setattr(ui_retro_seasons, "RETRO_SEAL", seal)
    return live, reseal, seal


def test_the_production_record_is_served_ahead_of_the_seal(roots):
    live, reseal, seal = roots
    _season_tree(reseal, "2025-26", 26)
    _season_tree(seal, "2025-26", 26)
    root, is_seal = ui_retro_seasons._season_root("2025-26")
    assert is_seal and root == reseal / "2025-26"
    assert "production engine" in ui_retro_seasons._sealed_label(root)
    assert "v1.0.0" in ui_retro_seasons._sealed_label(seal / "2025-26")
    assert ui_retro_seasons._sealed_label(live / "2025-26") == ""


def test_the_seal_is_served_when_it_is_the_only_record(roots):
    live, reseal, seal = roots
    _season_tree(seal, "2024-25", 27)
    root, is_seal = ui_retro_seasons._season_root("2024-25")
    assert is_seal and root == seal / "2024-25"


def test_the_apps_own_replay_wins_with_any_week(roots):
    live, reseal, seal = roots
    _season_tree(live, "2023-24", 32)
    _season_tree(reseal, "2023-24", 32)
    assert ui_retro_seasons._season_root("2023-24") == (live / "2023-24", False)
    _season_tree(live, "2024-25", 5)
    _season_tree(reseal, "2024-25", 4)
    assert ui_retro_seasons._season_root("2024-25") == (live / "2024-25", False)
    # beside a fuller record too: that one has its own address
    _season_tree(live, "2025-26", 3)
    _season_tree(reseal, "2025-26", 26)
    assert ui_retro_seasons._season_root("2025-26") == (live / "2025-26", False)
    assert ui_retro_seasons._season_root("2025-26", "sealed") == (
        reseal / "2025-26", True)
    # with none stored that address holds no week, never the live tree's
    root, is_seal = ui_retro_seasons._season_root("2022-23", "sealed")
    assert is_seal and root == seal / "2022-23"


def test_the_sealed_address_is_never_one_to_delete():
    assert ui_retro_seasons._valid_view("sealed")
    assert not ui_retro_seasons._valid_archive("sealed")
    assert not ui_retro_seasons._valid_view("../sealed")


def test_both_sealed_trees_are_read_only_and_protected(roots):
    live, reseal, seal = roots
    for base in (reseal, seal):
        season = _season_tree(base, "2025-26", 1)
        assert ui_retro_seasons._is_sealed_root(season)
        assert ui_storage._storage_protected(season / "weeks")
    assert not ui_retro_seasons._is_sealed_root(_season_tree(live, "2025-26", 1))
