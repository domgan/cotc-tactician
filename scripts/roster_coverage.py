#!/usr/bin/env python3
"""
Rank owned characters by how many of a boss's weaknesses they can hit.
Job towers only list units that may enter.

Usage:
    uv run --no-sync python scripts/roster_coverage.py --boss arena-aoi-ura
    uv run --no-sync python scripts/roster_coverage.py --weak dagger,axe,bow,ice,wind,dark --min 3
    uv run --no-sync python scripts/roster_coverage.py --boss story-shadow-of-twin-worlds --all
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data_loader import DataLoader  # noqa: E402
from src.models import Boss, Character, Job  # noqa: E402
from src.roster import load_roster  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def boss_weaknesses(boss: Boss) -> set[str]:
    """Weapons and elements the boss (or any of its parts) is weak to."""
    sources = [boss.weaknesses, *(enemy.weaknesses for enemy in boss.enemies)]
    return {w.value for source in sources if source for w in [*source.weapons, *source.elements]}


def rank_coverage(
    characters: list[Character],
    weaknesses: set[str],
    owned: dict[str, int] | None,
    min_hits: int = 2,
    allowed_jobs: list[Job] | None = None,
) -> list[dict]:
    """Characters hitting at least min_hits weaknesses, most hits first.

    owned maps character id -> awakening; None ranks the full database.
    allowed_jobs keeps only those jobs; empty or None allows every job.
    """
    rows = []
    for char in characters:
        if owned is not None and char.id not in owned:
            continue
        if allowed_jobs and char.job not in allowed_jobs:
            continue
        hits = sorted(weaknesses & set(char.weakness_coverage))
        if len(hits) < min_hits:
            continue
        rows.append(
            {
                "id": char.id,
                "hits": hits,
                "awakening": owned.get(char.id) if owned is not None else None,
                "jp_tier": char.jp_tier or "-",
                "rarity": char.rarity,
            }
        )
    return sorted(rows, key=lambda r: (-len(r["hits"]), -r["rarity"], r["id"]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--boss", help="Boss id from data/bosses")
    target.add_argument("--weak", help="Comma-separated weaknesses, e.g. dagger,ice")
    parser.add_argument("--min", type=int, default=2, help="Minimum weaknesses hit (default 2)")
    parser.add_argument("--all", action="store_true", help="Rank the full database, not the roster")
    args = parser.parse_args()

    characters, bosses, _ = DataLoader(str(DATA_DIR)).load_all()
    if args.boss:
        boss = next((b for b in bosses if b.id == args.boss), None)
        if boss is None:
            print(f"Unknown boss id: {args.boss}", file=sys.stderr)
            return 1
        weaknesses, jobs = boss_weaknesses(boss), boss.allowed_jobs
    else:
        weaknesses, jobs = {w.strip().lower() for w in args.weak.split(",") if w.strip()}, []

    owned = None
    if not args.all:
        roster = load_roster(known_ids={c.id for c in characters})
        if roster is None:
            print("No roster file; ranking the full database.", file=sys.stderr)
        else:
            owned = {cid: entry.awakening for cid, entry in roster.characters.items()}

    print(f"Weaknesses: {', '.join(sorted(weaknesses))}")
    if jobs:
        print(f"Allowed jobs: {', '.join(job.value for job in jobs)}")
    for row in rank_coverage(characters, weaknesses, owned, args.min, jobs):
        awakening = "" if row["awakening"] is None else f" A{row['awakening']}"
        print(
            f"{len(row['hits'])}  {row['id']:<28}{row['rarity']}★{awakening:<4} "
            f"{row['jp_tier']:<14} {', '.join(row['hits'])}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
