#!/usr/bin/env python3
"""
Import COTC weapons from a CSV dump into data/weapons/catalog.yaml.

The dump has one row per upgrade ("Inferno Tome", "Inferno Tome II", ...). They become one
weapon with a list of tiers. Any row that doesn't fit fails the import.

Usage:
    uv run python scripts/import_weapons_from_csv.py --dry-run
    uv run python scripts/import_weapons_from_csv.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path
from typing import Any

import yaml

# Allow running directly as a script from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_accessories_from_csv import DEFAULT_DATA_SOURCE, load_overrides, parse_stats, slugify

COLUMNS = ["", "Lv ▼", "Name", "Type", "Grade", "Grade Factor", "Stats", "Special Effect"]
TYPES = {
    "Sword": "sword",
    "Spear": "polearm",
    "Dagger": "dagger",
    "Axe": "axe",
    "Bow": "bow",
    "Staff": "staff",
    "Tome": "tome",
    "Fan": "fan",
}
TIER_NAME_RE = re.compile(r"^(.*?)(?: (II|III|IV))?$")
TIERS = {None: 1, "II": 2, "III": 3, "IV": 4}
# Phrase in the effect -> series
SOUL_SERIES = [("hellfiends", "hell"), ("hallowfoes", "hallow"), ("the living world", "living")]


class _OneLine(dict):
    """A mapping written on one line, so each tier is one readable row."""


class _Dumper(yaml.SafeDumper):
    pass


_Dumper.add_representer(
    _OneLine,
    lambda dumper, data: dumper.represent_mapping(
        "tag:yaml.org,2002:map", data.items(), flow_style=True
    ),
)


def parse_row(row: list[str]) -> tuple[str, str, dict[str, Any]]:
    """Parse one CSV row into (weapon name without tier, weapon type, tier)."""
    _, level, full_name, type_name, grade, grade_factor, stats, effect = (c.strip() for c in row)
    if type_name not in TYPES:
        raise ValueError(f"{full_name}: unknown weapon type {type_name!r}")

    name, numeral = TIER_NAME_RE.fullmatch(full_name).groups()
    tier = {
        "tier": TIERS[numeral],
        "level": int(level),
        "grade": float(grade),
        "grade_factor": int(grade_factor),
        "stats": parse_stats("" if stats == "—" else stats),
    }
    if effect != "—":
        tier["effect"] = effect
    return name, TYPES[type_name], tier


def soul_series(tiers: list[dict[str, Any]]) -> str | None:
    """
    Which kind of enemy a soul weapon is made for; None for other weapons.

    The first tier that names an enemy kind decides: Hell weapons also name hallowfoes at
    tier IV, and Cosmic weapons name the living world only at tier IV.
    """
    return next(
        (s for tier in tiers for text, s in SOUL_SERIES if text in tier.get("effect", "")), None
    )


def build_catalog(csv_path: Path, overrides_path: Path) -> dict[str, Any]:
    """Group the CSV's rows into weapons and apply the overrides."""
    overrides = load_overrides(overrides_path)
    incomplete = overrides.get("incomplete_tiers") or {}

    weapons: dict[str, dict[str, Any]] = {}
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if len(row) <= 1 or row == COLUMNS:  # Blank, "csv" marker and header lines
                continue
            if len(row) != len(COLUMNS):
                raise ValueError(f"Expected {len(COLUMNS)} columns, got {row}")

            name, weapon_type, tier = parse_row(row)
            # "Stamp Sword+" and "Stamp Sword" are different weapons
            weapon_id = slugify(name.replace("+", " plus"))
            weapon = weapons.setdefault(
                weapon_id, {"id": weapon_id, "name": name, "type": weapon_type, "tiers": []}
            )
            if (weapon["name"], weapon["type"]) != (name, weapon_type):
                raise ValueError(f"{weapon_id}: {name!r} ({weapon_type}) clashes with {weapon}")
            if tier["tier"] in [t["tier"] for t in weapon["tiers"]]:
                raise ValueError(f"{name}: tier {tier['tier']} appears twice")
            weapon["tiers"].append(tier)

    for weapon in weapons.values():
        tiers = weapon["tiers"] = sorted(weapon["tiers"], key=lambda t: t["tier"])
        complete = [t["tier"] for t in tiers] == list(range(1, len(tiers) + 1))
        if complete == (weapon["id"] in incomplete):
            raise ValueError(
                f"{weapon['name']}: tiers {[t['tier'] for t in tiers]} don't match "
                "incomplete_tiers in the overrides"
            )
        if series := soul_series(tiers):
            weapon["soul_series"] = series

    for field, key in (("aliases", "aliases"), ("notes", "note")):
        for weapon_id, value in (overrides.get(field) or {}).items():
            if weapon_id not in weapons:
                raise ValueError(f"{field} for unknown weapon ID {weapon_id!r}")
            weapons[weapon_id][key] = value

    order = ("id", "name", "type", "soul_series", "tiers", "aliases", "note")
    return {
        "data_source": DEFAULT_DATA_SOURCE,
        "weapons": [
            {key: weapons[weapon_id][key] for key in order if key in weapons[weapon_id]}
            for weapon_id in sorted(weapons)
        ],
    }


def dump_catalog(catalog: dict[str, Any]) -> str:
    """Catalogue as YAML with one line per tier."""
    weapons = [{**w, "tiers": [_OneLine(t) for t in w["tiers"]]} for w in catalog["weapons"]]
    header = (
        "# Generated by scripts/import_weapons_from_csv.py — do not hand-edit.\n"
        "# Put aliases, notes and known gaps in data/weapons/overrides.yaml.\n"
        "# A tier without `effect` has none. grade: what the game shows (4.2 = grade 4 plus 2 bars).\n"
    )
    return header + yaml.dump(
        {**catalog, "weapons": weapons},
        Dumper=_Dumper,
        sort_keys=False,
        allow_unicode=True,
        width=10_000,
    )


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    weapons_dir = repo_root / "data" / "weapons"
    parser = argparse.ArgumentParser(description="Import weapons from CSV dump.")
    parser.add_argument(
        "--csv", type=Path, default=repo_root / "resources" / "Weapons" / "weapons.csv"
    )
    parser.add_argument("--output", type=Path, default=weapons_dir / "catalog.yaml")
    parser.add_argument("--overrides", type=Path, default=weapons_dir / "overrides.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing output.")
    args = parser.parse_args()

    catalog = build_catalog(args.csv, args.overrides)
    weapons = catalog["weapons"]
    print(
        f"Parsed {len(weapons)} weapons with {sum(len(w['tiers']) for w in weapons)} tiers "
        f"({sum('soul_series' in w for w in weapons)} soul weapons)"
    )
    if args.dry_run:
        return 0

    args.output.write_text(dump_catalog(catalog), encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
