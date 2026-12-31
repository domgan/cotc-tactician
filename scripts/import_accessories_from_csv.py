#!/usr/bin/env python3
"""
Import COTC accessories from a CSV dump into data/accessories/catalog.yaml.

Reads resources/Accessories/accs.csv (or --csv), applies hand-edited rules from
data/accessories/overrides.yaml, resolves A4 owners against data/characters/,
and writes a deterministic single-file catalogue.

Usage:
    uv run python scripts/import_accessories_from_csv.py --dry-run
    uv run python scripts/import_accessories_from_csv.py
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import yaml

# Allow running directly as a script from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _character_ids import resolve_character_id

A4_NAME_RE = re.compile(r"^(.*?)A4 (\d)★(.*)$")
STAT_TOKEN_RE = re.compile(r"([A-Z]+)(-?\d+)")

STAT_KEY_MAP: dict[str, str] = {
    "PATK": "p_atk",
    "EATK": "e_atk",
    "PDEF": "p_def",
    "EDEF": "e_def",
    "SPD": "speed",
    "CRIT": "crit",
    "HP": "hp",
    "SP": "sp",
}

DEFAULT_DATA_SOURCE = "NiaDB / public game data dump (exchange agreement)"


def slugify(text: str) -> str:
    """Create a URL-safe slug from an accessory name."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in normalized if not unicodedata.combining(c)).lower()
    ascii_text = re.sub(r"[''`’]", "", ascii_text)
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text)
    ascii_text = re.sub(r"-+", "-", ascii_text)
    return ascii_text.strip("-")


def normalize_name(text: str) -> str:
    """Loose alphanumeric key for comparing accessory names."""
    return re.sub(r"[^a-z0-9]", "", text.lower().replace("’", "'"))


def parse_stats(raw: str) -> dict[str, int]:
    """Parse glued stat string like 'PATK200SPD-60' into {'p_atk': 200, 'speed': -60}."""
    cleaned = raw.strip()
    if not cleaned or cleaned == "-":
        return {}

    tokens = STAT_TOKEN_RE.findall(cleaned)
    reconstructed = "".join(f"{k}{v}" for k, v in tokens)
    if reconstructed != cleaned:
        raise ValueError(f"Unparsed stat string: {raw!r}")

    stats: dict[str, int] = {}
    for key, val in tokens:
        mapped = STAT_KEY_MAP.get(key)
        if mapped is None:
            raise ValueError(f"Unknown stat key {key!r} in {raw!r}")
        stats[mapped] = int(val)
    return stats


def parse_csv_rows(csv_path: Path) -> list[tuple[int, str, str, str, str]]:
    """
    Read CSV dump, skipping repeated header/marker lines, rejoining comma-split
    effect columns, and dropping exact duplicates while preserving order.

    Returns list of (level, raw_name, raw_tier, raw_stats, raw_effect).
    """
    seen: set[tuple[int, str, str, str, str]] = set()
    items: list[tuple[int, str, str, str, str]] = []

    with csv_path.open(encoding="utf-8", newline="") as f:
        for line_no, row in enumerate(csv.reader(f), 1):
            if not row or len(row) < 6:
                continue
            if row[2].strip() == "Name":
                continue

            level_str = row[1].strip()
            try:
                level = int(level_str)
            except ValueError as e:
                raise ValueError(f"Line {line_no}: invalid level {level_str!r}") from e

            raw_name = row[2].strip()
            raw_tier = row[3].strip()
            raw_stats = row[4].strip()
            # Rejoin extra columns caused by unescaped commas in Special Effect
            raw_effect = ",".join(row[5:]).strip()

            key = (level, raw_name, raw_tier, raw_stats, raw_effect)
            if key in seen:
                continue
            seen.add(key)
            items.append(key)

    return items


def load_character_index(
    characters_dir: Path,
) -> tuple[set[str], dict[str, str], dict[str, str]]:
    """
    Load character IDs, normalized display names, and existing a4_accessory names.

    Returns (known_character_ids, {normalized_display_name: character_id}, {character_id: a4_name}).
    """
    known_ids: set[str] = set()
    by_display_name: dict[str, str] = {}
    char_a4_names: dict[str, str] = {}

    if not characters_dir.exists():
        return known_ids, by_display_name, char_a4_names

    for path in sorted(characters_dir.glob("*.yaml")):
        if path.name.startswith("_"):
            continue
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        cid = data.get("id")
        if not cid:
            continue
        known_ids.add(cid)
        if data.get("display_name"):
            by_display_name[normalize_name(str(data["display_name"]))] = cid
        a4 = data.get("a4_accessory")
        if isinstance(a4, dict) and a4.get("name"):
            char_a4_names[cid] = str(a4["name"])

    return known_ids, by_display_name, char_a4_names


def load_overrides(overrides_path: Path) -> dict[str, Any]:
    """Load hand-edited overrides YAML (empty dict if missing)."""
    if not overrides_path.exists():
        return {}
    with overrides_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _match_id_override(
    name: str,
    raw_stats: str,
    effect: str | None,
    id_overrides: list[dict[str, str]],
) -> str | None:
    for rule in id_overrides:
        if rule.get("name") != name:
            continue
        if "stats_exact" in rule and rule["stats_exact"] != raw_stats:
            continue
        if "effect_contains" in rule and rule["effect_contains"] not in (effect or ""):
            continue
        return rule["id"]
    return None


def build_catalog(
    csv_path: Path,
    characters_dir: Path,
    overrides_path: Path,
) -> dict[str, Any]:
    """Parse CSV + overrides + character A4 names into the catalogue dict."""
    overrides = load_overrides(overrides_path)
    exclude_names = set(overrides.get("exclude_names") or [])
    owner_overrides: dict[str, dict[str, str]] = overrides.get("owner_overrides") or {}
    id_overrides: list[dict[str, str]] = overrides.get("id_overrides") or []
    manual_aliases: dict[str, list[str]] = overrides.get("aliases") or {}

    known_char_ids, by_display_name, char_a4_names = load_character_index(characters_dir)
    rows = parse_csv_rows(csv_path)

    accessories: list[dict[str, Any]] = []
    seen_ids: dict[str, str] = {}

    for level, raw_name, raw_tier, raw_stats, raw_effect in rows:
        if raw_name in exclude_names:
            continue

        owner_character_id: str | None = None
        server: str | None = None
        match = A4_NAME_RE.match(raw_name)
        if match:
            name = match.group(1).strip()
            owner_raw = match.group(3).strip()
            if owner_raw in owner_overrides:
                override = owner_overrides[owner_raw]
                owner_character_id = override["character_id"]
                server = override.get("server")
            else:
                resolved = resolve_character_id(owner_raw)
                if resolved in known_char_ids:
                    owner_character_id = resolved
                else:
                    owner_character_id = by_display_name.get(normalize_name(owner_raw), resolved)

            if owner_character_id not in known_char_ids:
                raise ValueError(
                    f"Unknown A4 owner {owner_raw!r} (resolved to {owner_character_id!r}) "
                    f"for accessory {raw_name!r}"
                )
        else:
            name = raw_name

        stats = parse_stats(raw_stats)
        effect = None if raw_effect in ("", "-") else raw_effect
        a4_tier = None if raw_tier in ("", "-") else raw_tier

        acc_id = _match_id_override(name, raw_stats, effect, id_overrides) or slugify(name)
        if not acc_id:
            raise ValueError(f"Empty accessory ID for {raw_name!r}")
        if acc_id in seen_ids:
            raise ValueError(
                f"Accessory ID collision {acc_id!r}: {seen_ids[acc_id]!r} vs {raw_name!r}"
            )
        seen_ids[acc_id] = raw_name

        aliases: list[str] = list(manual_aliases.get(acc_id, []))
        # Add character YAML A4 name as alias when it differs from the CSV name
        if owner_character_id and server is None and owner_character_id in char_a4_names:
            yaml_a4_name = char_a4_names[owner_character_id]
            if normalize_name(yaml_a4_name) != normalize_name(name) and yaml_a4_name not in aliases:
                aliases.append(yaml_a4_name)

        entry: dict[str, Any] = {
            "id": acc_id,
            "name": name,
            "level": level,
            "stats": stats,
        }
        if effect is not None:
            entry["effect"] = effect
        if owner_character_id is not None:
            entry["owner_character_id"] = owner_character_id
        if a4_tier is not None:
            entry["a4_tier"] = a4_tier
        if server is not None:
            entry["server"] = server
        if aliases:
            entry["aliases"] = aliases

        accessories.append(entry)

    if unknown := sorted(set(manual_aliases) - set(seen_ids)):
        raise ValueError(f"Aliases for unknown accessory IDs {unknown}")

    accessories.sort(key=lambda a: a["id"])
    return {
        "data_source": DEFAULT_DATA_SOURCE,
        "accessories": accessories,
    }


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Import accessories from CSV dump.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=repo_root / "resources" / "Accessories" / "accs.csv",
        help="Path to accessories CSV dump.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "data" / "accessories" / "catalog.yaml",
        help="Output catalogue YAML path.",
    )
    parser.add_argument(
        "--overrides",
        type=Path,
        default=repo_root / "data" / "accessories" / "overrides.yaml",
        help="Hand-edited overrides YAML path.",
    )
    parser.add_argument(
        "--characters-dir",
        type=Path,
        default=repo_root / "data" / "characters",
        help="Path to character YAML directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and validate without writing output.",
    )
    args = parser.parse_args()

    catalog = build_catalog(
        csv_path=args.csv,
        characters_dir=args.characters_dir,
        overrides_path=args.overrides,
    )
    accessories = catalog["accessories"]
    a4_count = sum(1 for a in accessories if a.get("owner_character_id"))
    print(
        f"Parsed {len(accessories)} accessories ({a4_count} A4, {len(accessories) - a4_count} general)"
    )

    if args.dry_run:
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "# Generated by scripts/import_accessories_from_csv.py — do not hand-edit.\n"
        "# Put manual fixes, owner mappings and aliases in data/accessories/overrides.yaml.\n"
    )
    dumped = yaml.safe_dump(
        catalog,
        sort_keys=False,
        allow_unicode=True,
        width=120,
    )
    args.output.write_text(header + dumped, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
