#!/usr/bin/env python3
"""
Import COTC keepers (pets) from a CSV dump into data/keepers/catalog.yaml.

Rows have different widths (no effect, no "Max Boost", glued preparation time), so
fields are found by their label, not by column. Any row that doesn't fit fails the import.

Usage:
    uv run python scripts/import_keepers_from_csv.py --dry-run
    uv run python scripts/import_keepers_from_csv.py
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
from import_accessories_from_csv import DEFAULT_DATA_SOURCE, load_overrides, slugify

STAT_KEYS = {
    "HP": "hp",
    "SP": "sp",
    "PATK": "p_atk",
    "PDEF": "p_def",
    "MATK": "e_atk",
    "MDEF": "e_def",
    "CRIT": "crit",
    "SPD": "speed",
}
PREP_LEVEL = 10
COOLDOWN_LEVEL = 5

# "1 (Lv10: 0)", "3 (Lv.10: 2)", and "11 (Lv: 10)" where the level itself is missing
TURNS_RE = re.compile(r"(\d+)\s*\(Lv\.?\s*(\d+)?\s*:\s*(\d+)\)")
GLUED_PREP_RE = re.compile(r"^(.*?)\s*Turn Preparation\s*:\s*(.+)$")
MAX_BOOST_RE = re.compile(r"Lv(\d)")

# Spreadsheet shorthand -> the wording used in kits, so one search term fits both
WORDING = [
    (r"\bPatk\b", "Phys. Atk."),
    (r"\bMatk\b", "Elem. Atk."),
    (r"\bPdef\b", "Phys. Def."),
    (r"\bMdef\b", "Elem. Def."),
    (r"\bPhys\b(?!\.)", "Phys."),
    (r"\bMagic\b", "Elem."),
    (r"\bDmg\b", "Damage"),
    (r"\bDamage Cap\b", "Damage Limit"),
    (r"\bRT\b", "Random Target"),
]


def normalize_effect(text: str) -> str:
    """Rewrite spreadsheet shorthand to the wording used in character kits."""
    for pattern, replacement in WORDING:
        text = re.sub(pattern, replacement, text)
    return text


def parse_turns(raw: str, level: int) -> tuple[int, int]:
    """Parse '1 (Lv10: 0)' into (base turns, turns at that keeper level)."""
    match = TURNS_RE.fullmatch(raw.strip())
    if not match or (match.group(2) and int(match.group(2)) != level):
        raise ValueError(f"Unparsed turn count {raw!r} (expected 'N (Lv{level}: N)')")
    return int(match.group(1)), int(match.group(3))


def _parse_effect_cells(name: str, cells: list[str]) -> dict[str, Any]:
    """Parse the cells between category and stats: max boost, effect, prep, cooldown."""
    if not cells:
        return {}

    entry: dict[str, Any] = {}
    rest = list(cells)
    max_boost: int | None = None
    if rest[0] == "Max Boost":
        match = MAX_BOOST_RE.fullmatch(rest[1])
        if not match:
            raise ValueError(f"{name}: unparsed max boost {rest[1]!r}")
        max_boost = int(match.group(1))
        rest = rest[2:]

    effect, labels = rest[0], rest[1:]
    fields = dict(zip(labels[::2], labels[1::2], strict=True))
    if glued := GLUED_PREP_RE.match(effect):
        effect = glued.group(1)
        fields["Prep:"] = glued.group(2)
    if set(fields) != {"Prep:", "Cooldown:"}:
        raise ValueError(f"{name}: expected Prep and Cooldown, got {sorted(fields)}")

    entry["effect"] = normalize_effect(effect)
    if max_boost is not None:
        entry["max_boost"] = max_boost
    entry["prep_turns"], entry["prep_turns_lv10"] = parse_turns(fields["Prep:"], PREP_LEVEL)
    entry["cooldown_turns"], entry["cooldown_turns_lv5"] = parse_turns(
        fields["Cooldown:"], COOLDOWN_LEVEL
    )
    return entry


def parse_row(row: list[str]) -> dict[str, Any]:
    """Parse one CSV row into a keeper entry (without ID and aliases)."""
    cells = [cell.strip() for cell in row]
    name, category = cells[:2]
    stats_at = next(
        (i for i in range(2, len(cells) - 2) if cells[i] == "HP" and cells[i + 2] == "SP"), None
    )
    if stats_at is None:
        raise ValueError(f"{name}: no stat block found")

    stats_end = stats_at + 2 * len(STAT_KEYS)
    stat_cells = cells[stats_at:stats_end]
    if stat_cells[::2] != list(STAT_KEYS):
        raise ValueError(f"{name}: unexpected stat block {stat_cells}")
    stats = {STAT_KEYS[k]: int(v) for k, v in zip(stat_cells[::2], stat_cells[1::2], strict=True)}

    entry = {
        "name": name,
        "category": category,
        **_parse_effect_cells(name, cells[2:stats_at]),
        "stats": stats,
    }
    tail = cells[stats_end:]
    if tail:
        if len(tail) != 2 or tail[0] != "How to get:":
            raise ValueError(f"{name}: unexpected trailing cells {tail}")
        entry["acquisition"] = tail[1]
    return entry


def build_catalog(csv_path: Path, overrides_path: Path) -> dict[str, Any]:
    """Parse the CSV and overrides into the catalogue dict."""
    overrides = load_overrides(overrides_path)
    ids = {(o["name"], o["category"]): o["id"] for o in overrides.get("id_overrides") or []}
    aliases: dict[str, list[str]] = overrides.get("aliases") or {}

    keepers: dict[str, dict[str, Any]] = {}
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if len(row) < 2 or row[0].strip() == "Name":  # "csv" marker and header lines
                continue
            entry = parse_row(row)
            keeper_id = ids.get((entry["name"], entry["category"])) or slugify(entry["name"])
            if keeper_id in keepers:
                raise ValueError(f"Keeper ID collision {keeper_id!r} for {entry['name']!r}")
            keepers[keeper_id] = {"id": keeper_id, **entry}

    for keeper_id, names in aliases.items():
        if keeper_id not in keepers:
            raise ValueError(f"Alias for unknown keeper ID {keeper_id!r}")
        keepers[keeper_id]["aliases"] = names

    return {
        "data_source": DEFAULT_DATA_SOURCE,
        "keepers": [keepers[keeper_id] for keeper_id in sorted(keepers)],
    }


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    keepers_dir = repo_root / "data" / "keepers"
    parser = argparse.ArgumentParser(description="Import keepers (pets) from CSV dump.")
    parser.add_argument(
        "--csv", type=Path, default=repo_root / "resources" / "Keepers" / "keepers.csv"
    )
    parser.add_argument("--output", type=Path, default=keepers_dir / "catalog.yaml")
    parser.add_argument("--overrides", type=Path, default=keepers_dir / "overrides.yaml")
    parser.add_argument("--dry-run", action="store_true", help="Validate without writing output.")
    args = parser.parse_args()

    catalog = build_catalog(args.csv, args.overrides)
    keepers = catalog["keepers"]
    without_effect = sum("effect" not in k for k in keepers)
    print(f"Parsed {len(keepers)} keepers ({without_effect} without an effect in the source)")
    if args.dry_run:
        return 0

    header = (
        "# Generated by scripts/import_keepers_from_csv.py — do not hand-edit.\n"
        "# Put IDs and aliases in data/keepers/overrides.yaml.\n"
        "# No `effect` means the source lists none; it does not mean the keeper has none.\n"
    )
    dumped = yaml.safe_dump(catalog, sort_keys=False, allow_unicode=True, width=120)
    args.output.write_text(header + dumped, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
