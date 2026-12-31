"""Unit tests for scripts/import_keepers_from_csv.py."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from import_keepers_from_csv import build_catalog, normalize_effect, parse_row, parse_turns

STATS = ["HP", "140", "SP", "22", "PATK", "20", "PDEF", "12"]
STATS += ["MATK", "19", "MDEF", "21", "CRIT", "26", "SPD", "27"]


def _write_csv(path: Path, *rows: list[str]) -> Path:
    header = '"Name","Category","Details/Effects","Stats...","Acquisition"'
    lines = ["csv", header, *(",".join(f'"{c}"' for c in row) for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_row_with_max_boost():
    row = ["Crow", "Bird", "Max Boost", "Lv2", "Grant Self 5% - 10% Matk Up 1T"]
    row += ["Prep:", "1 (Lv10: 0)", "Cooldown:", "6 (Lv5: 5)", *STATS, "How to get:", "Quest"]
    assert parse_row(row) == {
        "name": "Crow",
        "category": "Bird",
        "effect": "Grant Self 5% - 10% Elem. Atk. Up 1T",
        "max_boost": 2,
        "prep_turns": 1,
        "prep_turns_lv10": 0,
        "cooldown_turns": 6,
        "cooldown_turns_lv5": 5,
        "stats": {
            "hp": 140,
            "sp": 22,
            "p_atk": 20,
            "p_def": 12,
            "e_atk": 19,
            "e_def": 21,
            "crit": 26,
            "speed": 27,
        },
        "acquisition": "Quest",
    }


def test_row_without_max_boost():
    row = ["Dog", "Canis", "Heal", "Prep:", "2 (Lv10: 1)", "Cooldown:", "5 (Lv5: 4)", *STATS]
    entry = parse_row(row)
    assert "max_boost" not in entry
    assert (entry["effect"], entry["prep_turns_lv10"]) == ("Heal", 1)


def test_row_without_effect_leaves_it_unset():
    entry = parse_row(["Farao", "Collaboration", *STATS])
    assert set(entry) == {"name", "category", "stats"}


def test_glued_preparation_time_is_extracted():
    row = ["Cat", "Lion", "Max Boost", "Lv4", "Inflict Taunt 1T Turn Preparation :4 (Lv10: 3)"]
    entry = parse_row([*row, "Cooldown:", "8 (Lv5: 7)", *STATS])
    assert entry["effect"] == "Inflict Taunt 1T"
    assert (entry["prep_turns"], entry["prep_turns_lv10"]) == (4, 3)


def test_parse_turns_accepts_source_typos():
    assert parse_turns("3 (Lv.10: 2)", 10) == (3, 2)
    assert parse_turns("11 (Lv: 10)", 5) == (11, 10)


@pytest.mark.parametrize("raw", ["3", "3 (Lv5: 2)", "soon"])
def test_parse_turns_rejects_anything_else(raw):
    with pytest.raises(ValueError, match="Unparsed turn count"):
        parse_turns(raw, 10)


def test_normalize_effect_uses_kit_wording():
    assert normalize_effect("Patk/Matk Up") == "Phys. Atk./Elem. Atk. Up"
    assert normalize_effect("Grant Self 50000 Damage Cap 1T") == "Grant Self 50000 Damage Limit 1T"
    assert (
        normalize_effect("Inflict RT 10% Mdef Down") == "Inflict Random Target 10% Elem. Def. Down"
    )


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (["A", "B", "Heal", "Prep:", "1 (Lv10: 0)", *STATS], "expected Prep and Cooldown"),
        (["A", "B", "Heal"], "no stat block"),
        (["A", "B", *STATS[:12], "LUCK", "1", "SPD", "2"], "unexpected stat block"),
        (["A", "B", *STATS, "Price:", "3"], "unexpected trailing cells"),
    ],
)
def test_malformed_rows_fail(row, message):
    with pytest.raises(ValueError, match=message):
        parse_row(row)


def test_duplicate_names_need_explicit_ids(tmp_path: Path):
    csv_file = _write_csv(
        tmp_path / "k.csv", ["White Sheep", "Collab", *STATS], ["White Sheep", "Beast", *STATS]
    )
    overrides = tmp_path / "overrides.yaml"
    with pytest.raises(ValueError, match="Keeper ID collision"):
        build_catalog(csv_file, overrides)

    overrides.write_text(
        "id_overrides:\n  - {name: White Sheep, category: Beast, id: white-sheep-beast}\n"
        "aliases:\n  white-sheep: [Sheep Keeper]\n",
        encoding="utf-8",
    )
    keepers = build_catalog(csv_file, overrides)["keepers"]
    assert [(k["id"], k.get("aliases")) for k in keepers] == [
        ("white-sheep", ["Sheep Keeper"]),
        ("white-sheep-beast", None),
    ]


def test_alias_for_unknown_keeper_fails(tmp_path: Path):
    overrides = tmp_path / "overrides.yaml"
    overrides.write_text("aliases:\n  nope: [X]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown keeper ID"):
        build_catalog(_write_csv(tmp_path / "k.csv", ["Farao", "Collab", *STATS]), overrides)
