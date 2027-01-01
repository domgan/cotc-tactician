"""Tests for scripts/roster_coverage.py ranking."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from roster_coverage import boss_weaknesses, rank_coverage  # noqa: E402

from src.models import Boss, Character, Job  # noqa: E402


def _char(char_id: str, coverage: list[str], rarity: int = 5) -> Character:
    return Character.model_validate(
        {
            "id": char_id,
            "display_name": char_id,
            "rarity": rarity,
            "job": "thief",
            "weakness_coverage": coverage,
        }
    )


def test_rank_coverage_filters_to_owned_and_sorts_by_hits():
    chars = [
        _char("one-hit", ["dagger"]),
        _char("three-hits", ["dagger", "ice", "wind"]),
        _char("two-hits", ["axe", "dark", "fire"]),
        _char("unowned", ["dagger", "axe", "bow", "ice"]),
    ]
    owned = {"one-hit": 0, "three-hits": 2, "two-hits": 0}

    rows = rank_coverage(chars, {"dagger", "axe", "ice", "wind", "dark"}, owned, min_hits=2)

    assert [r["id"] for r in rows] == ["three-hits", "two-hits"]
    assert rows[0]["hits"] == ["dagger", "ice", "wind"]
    assert rows[0]["awakening"] == 2


def test_rank_coverage_without_roster_ranks_everyone():
    chars = [_char("a", ["dagger", "ice"]), _char("b", ["dagger", "ice", "bow"])]

    rows = rank_coverage(chars, {"dagger", "ice", "bow"}, owned=None, min_hits=2)

    assert [r["id"] for r in rows] == ["b", "a"]
    assert rows[0]["awakening"] is None


def test_boss_weaknesses_includes_parts():
    boss = Boss.model_validate(
        {
            "id": "x",
            "display_name": "X",
            "content_type": "story_boss",
            "difficulty": "hard",
            "weaknesses": {"weapons": ["sword"], "elements": []},
            "enemies": [{"name": "Part", "weaknesses": {"weapons": [], "elements": ["ice"]}}],
        }
    )

    assert boss_weaknesses(boss) == {"sword", "ice"}


def test_rank_coverage_respects_allowed_jobs():
    chars = [_char("thief", ["dagger", "ice"])]
    weak = {"dagger", "ice"}

    assert rank_coverage(chars, weak, None, allowed_jobs=[Job.THIEF])
    assert rank_coverage(chars, weak, None, allowed_jobs=[Job.CLERIC]) == []
