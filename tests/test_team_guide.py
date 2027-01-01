"""Tests for team building guide loader."""

import shutil
from pathlib import Path

import yaml

from src.team_guide import load_team_building_guide

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_load_team_building_guide_includes_signa_and_cecil():
    guide = load_team_building_guide(DATA_DIR)
    debuffer_picks = guide["role_priorities"]["debuffer"]["top_picks"]
    assert debuffer_picks[0] == "signa"
    assert "signa" in debuffer_picks

    tank_ex_notes = guide["role_priorities"]["tank"]["ex_notes"]
    assert "cecil" in tank_ex_notes.lower()
    assert "fiore-ex" in guide["role_priorities"]["tank"]["top_picks"]


def test_load_team_building_guide_includes_skill_loadout_rules():
    guide = load_team_building_guide(DATA_DIR)
    loadout = guide["skill_loadout_guidance"]

    assert guide["skill_slots"]["awakening_0_1"] == 3
    assert guide["skill_slots"]["awakening_2_plus"] == 4
    assert loadout["slots_by_awakening"][0] == 3
    assert loadout["slots_by_awakening"][2] == 4
    assert "ultimate" in loadout["separate_from_slots"]
    assert "tp_skill" not in loadout["separate_from_slots"]
    assert any("upgrade line" in rule.lower() for rule in loadout["rules"])
    assert loadout["format_example"]["character_id"] == "oskha"
    assert len(loadout["format_example"]["equipped_skills"]) >= 1


def test_load_team_building_guide_exposes_core_principles():
    principles = load_team_building_guide(DATA_DIR)["core_principles"]

    assert "Player Roster" in principles
    assert "search_skill_effects" in principles["Effect-Level Search"]
    assert "search_community_notes" in principles["Community Notes"]


def test_ex_scaling_comes_from_reference_data():
    guide = load_team_building_guide(DATA_DIR)
    ex_mechanics = yaml.safe_load(
        (DATA_DIR / "reference" / "ex_mechanics.yaml").read_text(encoding="utf-8")
    )
    assert list(guide["ex_scaling_patterns"]) == ["ex1", "ex2", "ex3"]
    for rank, scaling in guide["ex_scaling_patterns"].items():
        assert scaling["hp_multiplier"] == ex_mechanics["ex_ranks"][rank]["hp_multiplier"]
        assert (
            scaling["recommended_hp"] == ex_mechanics["survival_requirements"]["minimum_hp"][rank]
        )


def test_guide_shows_reference_edits_without_restart(tmp_path):
    shutil.copytree(DATA_DIR / "reference", tmp_path / "reference")
    load_team_building_guide(tmp_path)

    path = tmp_path / "reference" / "llm_guidelines.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace('"signa"', '"edited-unit"'), encoding="utf-8"
    )
    picks = load_team_building_guide(tmp_path)["role_priorities"]["debuffer"]["top_picks"]
    assert picks[0] == "edited-unit"
