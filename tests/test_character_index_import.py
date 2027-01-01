"""Unit tests for scripts/import_character_index.py."""

import csv
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from import_character_index import (  # noqa: E402
    build_character,
    character_id,
    damage_types,
    gl_status,
    has_ex,
    insert_ex,
    parse_date,
    release_dates,
    reword,
    set_release_fields,
    sheet_ex_skills,
)

BY_SLUG = {"bargello": "bargello", "levina": "levina", "rikku": "rikku"}


def sheet_row(**cells: str) -> list[str]:
    row = [""] * 30
    for column, value in cells.items():
        row[int(column[1:])] = value
    return row


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("EX2 Bargello", "bargello-ex2"),
        ("Levina EX2", "levina-ex2"),
        ("O. Odio \u2694\ufe0f", "o-odio"),
        ("Black Knight (Sazantos)", "dark-knight"),
        ("Fallen Swordsman", "warrior-of-black-corrosion"),
    ],
)
def test_character_id_handles_both_naming_styles(name, expected):
    assert character_id(name, BY_SLUG) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("46317.0", date(2026, 10, 22)),
        ("October 28th, 2026", date(2026, 10, 28)),
        ("Febuary 5, 2026", date(2026, 2, 5)),
        ("Nov. 5, 2020", date(2020, 11, 5)),
        ("Date", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_release_dates_keep_first_release_and_carry_dates_down():
    rows = [["Date", "Name"], ["October 28th, 2026", "Rikku"], ["", "Levina"], ["46400", "Rikku"]]
    dates = release_dates(rows, 0, [1], BY_SLUG)
    assert dates == {"rikku": date(2026, 10, 28), "levina": date(2026, 10, 28)}


def test_gl_status_only_claims_jp_only_for_recent_units():
    assert gl_status(date(2020, 1, 1), date(2022, 1, 1)) is True
    assert gl_status(date(2026, 9, 1), None) is False
    assert gl_status(date(2020, 1, 1), None) is None
    assert gl_status(None, None) is None


def test_set_release_fields_is_idempotent():
    text = "id: x\nrarity: 5\njob: thief\n"
    once = set_release_fields(text, date(2026, 1, 1), None, False)
    assert once == "id: x\nrarity: 5\njp_release_date: 2026-01-01\ngl_released: false\njob: thief\n"
    assert set_release_fields(once, date(2026, 1, 1), None, False) == once


def test_damage_types_ignore_buffs_and_include_exploits():
    assert damage_types("2x AoE Spear (80 Power), also hits Dagger/Wind weakness") == [
        "polearm",
        "dagger",
        "wind",
    ]
    assert damage_types("Grant front row 30% Sword Damage Up") == []


def test_reword_uses_repo_terms_once():
    text = "Inflict 15% Atk/Mag/Def/MDef Down, 50000 Damage Cap Up"
    expected = "Inflict 15% Phys. Atk./Elem. Atk./Phys. Def./Elem. Def. Down, 50000 Damage Limit Up"
    assert reword(text) == expected
    assert reword(expected) == expected


def test_build_character_reads_kit_and_skips_empty_units():
    rows = [
        sheet_row(c0="EX2 Bargello", c6="SP", c7="Active"),
        sheet_row(
            c1="Glory", c5="3*", c6="60.0", c7="2x AoE Spear (80 Power)", c8="Lv88", c10="SP"
        ),
        sheet_row(c5="Special"),
        sheet_row(c5="Lv20", c7="[Priority] Grant Self 30% Atk Up"),
        sheet_row(c5="Passive"),
        sheet_row(c5="TP", c6="Self 30% Atk Up", c8="Lv2", c10="40% instead"),
    ]
    built = build_character("EX2 Bargello", "bargello-ex2", "merchant", rows, "x", date.today())
    assert built["display_name"] == "Bargello EX2"
    assert built["influence"] == "fame"
    assert built["weakness_coverage"] == ["polearm"]
    assert [s["skill_category"] for s in built["skills"]] == ["active", "special"]
    assert built["skills"][0]["upgrades"] == ["Lv.88: SP"]
    assert built["passives"][0]["upgrades"] == ["Lv.2: 40% instead"]
    assert build_character("New", "new", "merchant", rows[:1], "x", date.today()) is None


def write_tab(path: Path, ex_text: str) -> None:
    rows = [
        sheet_row(c0="Levina", c6="SP", c7="Active"),
        sheet_row(c5="EX", c7=ex_text, c9="2.0", c11="Turn 3 onwards"),
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows(rows)


def test_sheet_ex_skills_prefer_the_global_tab(tmp_path):
    write_tab(tmp_path / "Scholars 5.csv", "Self 30% Mag Up")
    write_tab(tmp_path / "Global Unique Kits.csv", "Self 50% Mag Up")
    skill = sheet_ex_skills(tmp_path, BY_SLUG)["levina"]
    assert skill["effects"] == ["Self 50% Elem. Atk. Up"]
    assert (skill["ex_trigger"], skill["notes"]) == ("Turn 3 onwards", "Uses: 2")


@pytest.mark.parametrize("indent", ["", "  "])
def test_insert_ex_only_touches_the_kit_and_its_source(indent):
    text = (
        "id: x\n\n# Skills - parsed from markdown\nskills:\n"
        f"{indent}- skill_category: active\n{indent}  sp_cost: 5\n"
        f"{indent}- skill_category: special\n{indent}  name: Ult\n"
        "data_source: \"CSV\"\nlast_updated: '2026-05-31'\n"
    )
    assert not has_ex(yaml.safe_load(text))
    new = insert_ex(text, {"skill_category": "ex", "effects": ["a: b"]}, "sheet", date(2027, 1, 1))
    data = yaml.safe_load(new)
    assert [s["skill_category"] for s in data["skills"]] == ["active", "ex", "special"]
    assert data["skills"][1]["effects"] == ["a: b"]
    assert data["data_source"] == "CSV; EX: sheet"
    assert "parsed from markdown" not in new
