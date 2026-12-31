"""Unit tests for scripts/import_weapons_from_csv.py."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from import_weapons_from_csv import COLUMNS, build_catalog, dump_catalog

HELL = "Raise damage dealt against hellfiends by 10%."
HELL_AND_HALLOW = "Raise damage dealt against hellfiends and hallowfoes by 30%."


def _row(name: str, *, kind: str = "Staff", stats: str = "PATK1EATK2", effect: str = "—"):
    return ["+", "60", name, kind, "4.6", "260", stats, effect]


def _build(tmp_path: Path, *rows: list[str], overrides: str = "") -> list[dict]:
    csv_path = tmp_path / "weapons.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["csv"], COLUMNS, *rows])
    overrides_path = tmp_path / "overrides.yaml"
    overrides_path.write_text(overrides, encoding="utf-8")
    return build_catalog(csv_path, overrides_path)["weapons"]


def test_upgrades_become_ordered_tiers_with_their_own_effect(tmp_path):
    (weapon,) = _build(
        tmp_path,
        _row("Hellrod II", stats="PATK3EATK4", effect=HELL_AND_HALLOW),
        _row("Hellrod", effect=HELL),
        overrides="aliases: {hellrod: [Hellstaff]}\nnotes: {hellrod: Careful}\n",
    )
    assert weapon == {
        "id": "hellrod",
        "name": "Hellrod",
        "type": "staff",
        "soul_series": "hell",
        "tiers": [
            {
                "tier": 1,
                "level": 60,
                "grade": 4.6,
                "grade_factor": 260,
                "stats": {"p_atk": 1, "e_atk": 2},
                "effect": HELL,
            },
            {
                "tier": 2,
                "level": 60,
                "grade": 4.6,
                "grade_factor": 260,
                "stats": {"p_atk": 3, "e_atk": 4},
                "effect": HELL_AND_HALLOW,
            },
        ],
        "aliases": ["Hellstaff"],
        "note": "Careful",
    }


@pytest.mark.parametrize(
    ("effect", "series"),
    [
        ("Raise damage dealt against hallowfoes by 10%.", "hallow"),
        ("Raise damage dealt against enemies in the living world by 10%.", "living"),
        ("Grant automatic SP recovery (amount: 3).", None),
        ("—", None),
    ],
)
def test_soul_series(tmp_path, effect, series):
    (weapon,) = _build(tmp_path, _row("Rod", effect=effect))
    assert weapon.get("soul_series") == series
    assert weapon["tiers"][0].get("effect") == (None if effect == "—" else effect)


def test_soul_series_can_start_at_a_later_tier(tmp_path):
    living = "Raise damage dealt against enemies in the living world by 10%."
    (weapon,) = _build(tmp_path, _row("Cosmic Staff"), _row("Cosmic Staff II", effect=living))
    assert weapon["soul_series"] == "living"


def test_spear_is_polearm_and_empty_stats_are_allowed(tmp_path):
    (weapon,) = _build(tmp_path, _row("Makeshift Spear", kind="Spear", stats="—"))
    assert (weapon["type"], weapon["tiers"][0]["stats"]) == ("polearm", {})


def test_plus_weapons_are_separate(tmp_path):
    weapons = _build(tmp_path, _row("Stamp Rod+"), _row("Stamp Rod"))
    assert [(w["id"], w["name"]) for w in weapons] == [
        ("stamp-rod", "Stamp Rod"),
        ("stamp-rod-plus", "Stamp Rod+"),
    ]


def test_known_tier_gap_must_be_listed(tmp_path):
    rows = [_row("Godhand II"), _row("Godhand III")]
    with pytest.raises(ValueError, match="incomplete_tiers"):
        _build(tmp_path, *rows)
    (weapon,) = _build(tmp_path, *rows, overrides="incomplete_tiers: {godhand: why}\n")
    assert [t["tier"] for t in weapon["tiers"]] == [2, 3]
    with pytest.raises(ValueError, match="incomplete_tiers"):
        _build(tmp_path, _row("Godhand"), overrides="incomplete_tiers: {godhand: stale}\n")


@pytest.mark.parametrize(
    ("rows", "overrides", "message"),
    [
        ([_row("Rod", kind="Whip")], "", "unknown weapon type"),
        ([_row("Rod", stats="LUCK5")], "", "Unknown stat key"),
        ([_row("Rod"), _row("Rod")], "", "appears twice"),
        ([_row("Rod"), _row("Rod II", kind="Tome")], "", "clashes with"),
        ([_row("Rod")[:7]], "", "Expected 8 columns"),
        ([_row("Rod")], "aliases: {nope: [X]}\n", "unknown weapon ID"),
    ],
)
def test_bad_input_fails(tmp_path, rows, overrides, message):
    with pytest.raises(ValueError, match=message):
        _build(tmp_path, *rows, overrides=overrides)


def test_dump_writes_one_line_per_tier_and_reads_back(tmp_path):
    weapons = _build(tmp_path, _row("Rod", effect=HELL_AND_HALLOW * 5), _row("Rod II"))
    text = dump_catalog({"data_source": "x", "weapons": weapons})
    assert sum(line.startswith("  - {tier: ") for line in text.splitlines()) == 2
    assert yaml.safe_load(text)["weapons"] == weapons
