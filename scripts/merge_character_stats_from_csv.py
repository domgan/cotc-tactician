#!/usr/bin/env python3
"""
Merge character stats/tiers from CSV into existing YAML without touching curated fields.

Edits only the lines of fields whose value changed, so diffs stay readable. data_source is
curated and stays as it is.

Usage:
    python scripts/merge_character_stats_from_csv.py --dry-run
    python scripts/merge_character_stats_from_csv.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import yaml

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))

from _character_ids import find_default_character_csv, resolve_character_id  # noqa: E402
from _csv_row import row_to_stats_update  # noqa: E402

STAT_KEYS = (
    "display_name",
    "rarity",
    "job",
    "influence",
    "origin",
    "weakness_coverage",
    "hp",
    "p_atk",
    "p_def",
    "e_atk",
    "e_def",
    "speed",
    "crit",
    "sp",
    "hp_120",
    "p_atk_120",
    "p_def_120",
    "e_atk_120",
    "e_def_120",
    "speed_120",
    "crit_120",
    "sp_120",
    "has_blessing_of_lantern",
    "has_limit_break",
    "gl_tier",
    "jp_tier",
)


def set_field(text: str, key: str, value: object) -> str:
    """
    Set one top-level YAML field, leaving every other line as it is.

    Returns the text unchanged when the field already has this value. A missing field is
    added at the end.
    """
    new_field = yaml.safe_dump({key: value}, allow_unicode=True, sort_keys=False)
    # The field's line plus list items or indented lines that belong to it
    match = re.search(rf"^{key}:.*\n(?:(?:- |[ \t]+\S).*\n)*", text, re.MULTILINE)
    if match is None:
        return text.rstrip("\n") + "\n" + new_field
    if yaml.safe_load(match.group())[key] == value:
        return text
    return text[: match.start()] + new_field + text[match.end() :]


def merge_stats(text: str, update: dict) -> str:
    """Apply CSV stats to a character file's text. last_updated moves only if a stat changed."""
    merged = text
    for key in STAT_KEYS:
        if update.get(key) is not None:
            merged = set_field(merged, key, update[key])
    if merged != text:
        merged = set_field(merged, "last_updated", update["last_updated"])
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge CSV stats into character YAML")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--csv-path", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    project_root = SCRIPT_DIR.parent
    csv_path = args.csv_path or find_default_character_csv(project_root)
    output_dir = project_root / "data" / "characters"

    if csv_path is None or not csv_path.exists():
        print(f"ERROR: CSV file not found: {csv_path}")
        return 1

    with csv_path.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    print(f"Using CSV: {csv_path}")
    print(f"Found {len(rows)} characters in CSV")

    if args.limit:
        rows = rows[: args.limit]

    updated = 0
    unchanged = 0
    missing = 0

    for row in rows:
        name = row.get("Name", "").strip()
        if not name:
            continue

        char_id = resolve_character_id(name)
        yaml_path = output_dir / f"{char_id}.yaml"
        if not yaml_path.exists():
            print(f"  MISSING YAML: {char_id} ({name})")
            missing += 1
            continue

        text = yaml_path.read_text(encoding="utf-8")
        merged = merge_stats(text, row_to_stats_update(row))
        if merged == text:
            unchanged += 1
            continue
        if args.dry_run:
            print(f"  WOULD UPDATE: {char_id}")
        else:
            yaml_path.write_text(merged, encoding="utf-8")
            print(f"  UPDATED: {char_id}")
        updated += 1

    print("\nSummary:")
    print(f"  Updated: {updated}")
    print(f"  Unchanged: {unchanged}")
    print(f"  Missing YAML: {missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
