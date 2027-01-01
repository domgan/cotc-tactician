"""Tests for player roster load/save and team feasibility scoring."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from src.data_loader import DataLoader
from src.models import PlayerRoster, RosterEntry, Team
from src.roster import (
    RosterFileError,
    battle_skill_slot_count,
    import_roster_yaml,
    load_roster,
    load_roster_with_meta,
    owned_character_ids,
    rank_teams,
    remove_roster_characters,
    resolve_roster,
    roster_entry_for_character,
    sanitize_roster_entries,
    save_roster,
    score_team_feasibility,
    sort_teams_by_roster_feasibility,
    upsert_roster_characters,
    validate_character_ids_strict,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def roster_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "roster.yaml"
    monkeypatch.setenv("COTC_ROSTER_FILE", str(path))
    return path


@pytest.fixture
def known_ids() -> set[str]:
    loader = DataLoader(DATA_DIR)
    return {c.id for c in loader.load_characters()}


@pytest.fixture
def crickari_team() -> Team:
    loader = DataLoader(DATA_DIR)
    teams = loader.load_teams()
    team = next(t for t in teams if t.id == "adversary-ex3-crickari-f2p")
    return team


def test_save_and_load_round_trip(roster_path: Path, known_ids: set[str]) -> None:
    roster = PlayerRoster(
        characters={
            "solon": RosterEntry(awakening=4, au=True, ult_level=20),
            "phenn": RosterEntry(awakening=1, au=False, ult_level=0),
        }
    )
    save_roster(roster, roster_path, known_ids=known_ids)
    loaded = load_roster(roster_path)
    assert loaded is not None
    assert loaded.characters["solon"].awakening == 4
    assert loaded.characters["solon"].au is True
    assert owned_character_ids(loaded) == ["phenn", "solon"]


def test_lenient_load_drops_unknown_ids(roster_path: Path, known_ids: set[str]) -> None:
    payload = {
        "schema_version": "1.0",
        "characters": {
            "solon": {"awakening": 4, "au": True, "ult_level": 20},
            "rinyu-ex": {"awakening": 0, "au": False, "ult_level": 0},
        },
    }
    roster_path.parent.mkdir(parents=True, exist_ok=True)
    with roster_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f)

    meta = load_roster_with_meta(roster_path, known_ids=known_ids)
    assert meta["owned_count"] == 1
    assert "solon" in meta["characters"]
    assert "rinyu-ex" in meta["skipped_invalid_ids"]


def test_strict_write_rejects_unknown_id(roster_path: Path, known_ids: set[str]) -> None:
    roster = PlayerRoster(characters={"not-a-real-char": RosterEntry()})
    with pytest.raises(ValueError, match="Unknown character"):
        save_roster(roster, roster_path, known_ids=known_ids)


def test_validate_character_ids_strict_suggestion(known_ids: set[str]) -> None:
    _, errors = validate_character_ids_strict(["rinyu-ex"], known_ids)
    assert len(errors) == 1
    assert "Did you mean" in errors[0] or "Unknown character" in errors[0]


def test_score_team_feasibility_full(crickari_team: Team) -> None:
    roster = PlayerRoster(
        characters={
            "hikari-ex": RosterEntry(awakening=4),
            "canary": RosterEntry(awakening=3),
            "sazantos-ex": RosterEntry(awakening=3),
            "billy": RosterEntry(awakening=3),
            "shana": RosterEntry(awakening=3),
            "crick": RosterEntry(awakening=3),
            "eunice": RosterEntry(awakening=2),
            "lynette": RosterEntry(awakening=3),
        }
    )
    score = score_team_feasibility(crickari_team, roster)
    assert score["feasibility"] == "full"
    assert score["owned_count"] == 8
    assert score["investment_gap_count"] == 0


def test_score_team_feasibility_with_owned_substitutes(crickari_team: Team) -> None:
    roster = PlayerRoster(
        characters={
            "hikari": RosterEntry(awakening=4),
            "canary": RosterEntry(awakening=3),
            "sazantos": RosterEntry(awakening=3),
            "billy": RosterEntry(awakening=3),
            "shana": RosterEntry(awakening=3),
            "crick": RosterEntry(awakening=3),
            "eunice": RosterEntry(awakening=2),
            "lynette-ex": RosterEntry(awakening=3),
        }
    )
    score = score_team_feasibility(crickari_team, roster)
    assert score["feasibility"] == "full"
    assert score["owned_count"] == 8
    assert score["has_owned_substitutes"] is True
    assert any(s["use_instead"] == "hikari" for s in score["suggested_substitutions"])


def test_battle_skill_slot_count_by_awakening() -> None:
    assert battle_skill_slot_count(0) == 3
    assert battle_skill_slot_count(1) == 3
    assert battle_skill_slot_count(2) == 4
    assert battle_skill_slot_count(4) == 4


def test_roster_entry_includes_battle_skill_slots() -> None:
    roster = PlayerRoster(characters={"oskha": RosterEntry(awakening=1)})
    entry = roster_entry_for_character(roster, "oskha")
    assert entry is not None
    assert entry["awakening"] == 1
    assert entry["battle_skill_slots"] == 3

    roster.characters["oskha"] = RosterEntry(awakening=2)
    entry = roster_entry_for_character(roster, "oskha")
    assert entry["battle_skill_slots"] == 4


def test_score_team_feasibility_partial(crickari_team: Team) -> None:
    roster = PlayerRoster(
        characters={
            "hikari-ex": RosterEntry(awakening=4),
            "canary": RosterEntry(awakening=3),
            "crick": RosterEntry(awakening=3),
            "shana": RosterEntry(awakening=3),
        }
    )
    score = score_team_feasibility(crickari_team, roster)
    assert score["feasibility"] == "partial"
    assert score["owned_count"] == 4
    assert len(score["missing_characters"]) == 4


def test_score_team_feasibility_unavailable(crickari_team: Team) -> None:
    score = score_team_feasibility(crickari_team, PlayerRoster())
    assert score["feasibility"] == "unavailable"
    assert score["owned_count"] == 0


def test_sort_teams_by_roster_feasibility() -> None:
    scored = [
        {
            "feasibility": "unavailable",
            "owned_count": 0,
            "investment_gap_count": 0,
            "has_owned_substitutes": False,
            "investment_level": "whale",
            "team_id": "z",
        },
        {
            "feasibility": "full",
            "owned_count": 8,
            "investment_gap_count": 0,
            "has_owned_substitutes": False,
            "investment_level": "low",
            "team_id": "a",
        },
        {
            "feasibility": "partial",
            "owned_count": 6,
            "investment_gap_count": 1,
            "has_owned_substitutes": True,
            "investment_level": "medium",
            "team_id": "b",
        },
        {
            "feasibility": "partial",
            "owned_count": 5,
            "investment_gap_count": 0,
            "has_owned_substitutes": False,
            "investment_level": "low",
            "team_id": "c",
        },
    ]
    ordered = sort_teams_by_roster_feasibility(scored)
    assert [s["team_id"] for s in ordered] == ["a", "b", "c", "z"]


def test_resolve_roster_explicit_overrides_file(roster_path: Path, known_ids: set[str]) -> None:
    upsert_roster_characters(
        {"solon": RosterEntry(awakening=4)},
        path=roster_path,
        known_ids=known_ids,
    )
    assert resolve_roster(["phenn"], roster_path)[0] == ["phenn"]
    assert resolve_roster(None, roster_path)[0] == ["solon"]


def test_resolve_roster_missing_file_returns_none(roster_path: Path) -> None:
    assert resolve_roster(None, roster_path) == (None, None)


def test_load_roster_sanitizes_with_known_ids(roster_path: Path, known_ids: set[str]) -> None:
    payload = {
        "schema_version": "1.0",
        "characters": {
            "solon": {"awakening": 4, "au": True, "ult_level": 20},
            "rinyu-ex": {"awakening": 0, "au": False, "ult_level": 0},
        },
    }
    roster_path.parent.mkdir(parents=True, exist_ok=True)
    with roster_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f)

    roster = load_roster(roster_path, known_ids=known_ids)
    assert roster is not None
    assert "solon" in roster.characters
    assert "rinyu-ex" not in roster.characters


def test_resolve_roster_single_disk_read(roster_path: Path, known_ids: set[str]) -> None:
    upsert_roster_characters(
        {"solon": RosterEntry(awakening=4)},
        path=roster_path,
        known_ids=known_ids,
    )
    call_count = 0
    original = load_roster

    def counting_load(path=None, known_ids=None):
        nonlocal call_count
        call_count += 1
        return original(path, known_ids)

    with patch("src.roster.load_roster", side_effect=counting_load):
        ids, roster = resolve_roster(None, roster_path, known_ids=known_ids)
    assert ids == ["solon"]
    assert roster is not None
    assert call_count == 1


def test_resolve_roster_fresh_read_no_cache(roster_path: Path, known_ids: set[str]) -> None:
    call_count = 0
    original = load_roster

    def counting_load(path=None, known_ids=None):
        nonlocal call_count
        call_count += 1
        return original(path, known_ids)

    with patch("src.roster.load_roster", side_effect=counting_load):
        resolve_roster(None, roster_path, known_ids=known_ids)
        resolve_roster(None, roster_path, known_ids=known_ids)
    assert call_count == 2


def test_sanitize_roster_entries(known_ids: set[str]) -> None:
    roster = PlayerRoster(
        characters={
            "solon": RosterEntry(awakening=4),
            "bad-id": RosterEntry(),
        }
    )
    cleaned, skipped = sanitize_roster_entries(roster, known_ids)
    assert skipped == ["bad-id"]
    assert "solon" in cleaned.characters
    assert "bad-id" not in cleaned.characters


@pytest.mark.parametrize(
    "content",
    [
        "characters:\n  solon: {awakening: 4}\n  phenn: {awakening: 9}\n",
        "characters: {solon: {awakening: 4}\n",
    ],
    ids=["value out of range", "broken YAML"],
)
def test_invalid_roster_file_is_reported_and_never_overwritten(
    roster_path: Path, content: str
) -> None:
    roster_path.write_text(content, encoding="utf-8")

    assert load_roster(roster_path) is None
    assert str(roster_path) in load_roster_with_meta(roster_path)["error"]
    with pytest.raises(RosterFileError):
        upsert_roster_characters({"noel": RosterEntry()}, path=roster_path)
    with pytest.raises(RosterFileError):
        remove_roster_characters(["solon"], path=roster_path)
    with pytest.raises(RosterFileError):
        import_roster_yaml("characters: {noel: {}}", merge=True, path=roster_path)
    assert roster_path.read_text(encoding="utf-8") == content


def test_import_can_replace_an_invalid_roster_file(roster_path: Path) -> None:
    roster_path.write_text("characters: [", encoding="utf-8")
    import_roster_yaml("characters: {noel: {}}", path=roster_path)
    assert owned_character_ids(load_roster(roster_path)) == ["noel"]


def test_import_rejects_broken_yaml_as_value_error(roster_path: Path) -> None:
    with pytest.raises(ValueError, match="the imported text"):
        import_roster_yaml("characters: [", path=roster_path)
    assert not roster_path.exists()


def test_save_keeps_symlink_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    real = tmp_path / "real.yaml"
    real.touch()
    link = tmp_path / "link.yaml"
    link.symlink_to(real)
    save_roster(PlayerRoster(characters={"noel": RosterEntry()}), link)
    assert link.is_symlink()
    assert "noel" in real.read_text(encoding="utf-8")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["link.yaml", "real.yaml"]


def test_rank_teams_puts_playable_teams_first(crickari_team: Team) -> None:
    solo = crickari_team.model_copy(
        update={"id": "solo", "front_line": crickari_team.front_line[:1], "back_line": []}
    )
    leader = solo.front_line[0].character_id
    roster = PlayerRoster(characters={leader: RosterEntry(awakening=4)})

    ranked = rank_teams([crickari_team, solo], roster)
    assert [(team.id, score["feasibility"]) for team, score in ranked] == [
        ("solo", "full"),
        (crickari_team.id, "partial"),
    ]
    assert rank_teams([crickari_team, solo], None) == [(crickari_team, None), (solo, None)]


def test_parallel_edits_keep_every_change(tmp_path):
    path = tmp_path / "roster.yaml"
    ids = [f"unit-{number}" for number in range(20)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda cid: upsert_roster_characters({cid: {"awakening": 1}}, path), ids))
    assert set(load_roster(path).characters) == set(ids)
