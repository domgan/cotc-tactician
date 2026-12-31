"""Unit tests for scripts/import_accessories_from_csv.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from import_accessories_from_csv import build_catalog, parse_csv_rows, parse_stats


def test_parse_stats_positive_negative_and_empty():
    assert parse_stats("-") == {}
    assert parse_stats("") == {}
    assert parse_stats("PATK200SPD-60") == {"p_atk": 200, "speed": -60}
    assert parse_stats("EATK200PDEF-50EDEF-50SP90") == {
        "e_atk": 200,
        "p_def": -50,
        "e_def": -50,
        "sp": 90,
    }


def test_parse_stats_rejects_unparsed_text():
    with pytest.raises(ValueError, match="Unparsed stat"):
        parse_stats("PATK200???")
    with pytest.raises(ValueError, match="Unknown stat key"):
        parse_stats("LUCK50")


def test_parse_csv_rows_skips_headers_dedupes_and_rejoins_commas(tmp_path: Path):
    csv_file = tmp_path / "accs.csv"
    csv_file.write_text(
        "csv\n"
        ",Lv,Name,A4 Tier ▼,Stats,Special Effect\n"
        ",1,Magic Sphere,-,EATK40,-\n"
        ",1,Magic Sphere,-,EATK40,-\n"
        "csv\n"
        ",Lv,Name,A4 Tier ▼,Stats,Special Effect\n"
        ",1,Love JournalA4 5★Joshua,S,PATK60CRIT80,When breaking an enemy, lower Sword Res.\n",
        encoding="utf-8",
    )
    rows = parse_csv_rows(csv_file)
    assert len(rows) == 2
    assert rows[0] == (1, "Magic Sphere", "-", "EATK40", "-")
    assert rows[1][1] == "Love JournalA4 5★Joshua"
    assert rows[1][4] == "When breaking an enemy, lower Sword Res."


def test_build_catalog_glued_a4_and_alias_from_character_yaml(tmp_path: Path):
    chars = tmp_path / "characters"
    chars.mkdir()
    (chars / "joshua.yaml").write_text(
        "id: joshua\ndisplay_name: Joshua\na4_accessory:\n  name: Old Love Journal\n  passive_effect: x\n",
        encoding="utf-8",
    )
    csv_file = tmp_path / "accs.csv"
    csv_file.write_text(
        ",Lv,Name,A4 Tier ▼,Stats,Special Effect\n"
        ",1,Love JournalA4 5★Joshua,S,PATK60CRIT80,Raise sword damage.\n",
        encoding="utf-8",
    )
    catalog = build_catalog(csv_file, chars, tmp_path / "missing_overrides.yaml")
    assert len(catalog["accessories"]) == 1
    acc = catalog["accessories"][0]
    assert acc["id"] == "love-journal"
    assert acc["name"] == "Love Journal"
    assert acc["owner_character_id"] == "joshua"
    assert acc["a4_tier"] == "S"
    assert acc["stats"] == {"p_atk": 60, "crit": 80}
    assert acc["aliases"] == ["Old Love Journal"]


def test_build_catalog_fails_on_unknown_owner(tmp_path: Path):
    chars = tmp_path / "characters"
    chars.mkdir()
    (chars / "joshua.yaml").write_text("id: joshua\ndisplay_name: Joshua\n", encoding="utf-8")
    csv_file = tmp_path / "accs.csv"
    csv_file.write_text(
        ",Lv,Name,A4 Tier ▼,Stats,Special Effect\n,1,Mystery RingA4 5★Nobody,A,PATK10,Test.\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Unknown A4 owner"):
        build_catalog(csv_file, chars, tmp_path / "overrides.yaml")


def test_build_catalog_fails_on_id_collision(tmp_path: Path):
    chars = tmp_path / "characters"
    chars.mkdir()
    csv_file = tmp_path / "accs.csv"
    csv_file.write_text(
        ",Lv,Name,A4 Tier ▼,Stats,Special Effect\n"
        ",1,Pod 042,-,PATK20HP200,Effect A.\n"
        ",1,Pod 042,-,PATK20HP200,Effect B.\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Accessory ID collision"):
        build_catalog(csv_file, chars, tmp_path / "overrides.yaml")


def test_build_catalog_fails_on_alias_for_unknown_accessory(tmp_path: Path):
    csv_file = tmp_path / "accs.csv"
    csv_file.write_text(",1,Pod 042,-,PATK20HP200,Effect A.\n", encoding="utf-8")
    overrides = tmp_path / "overrides.yaml"
    overrides.write_text("aliases:\n  nope: [X]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown accessory IDs"):
        build_catalog(csv_file, tmp_path / "characters", overrides)
