"""JSON shapes the MCP tools return for each entity."""

import textwrap
from typing import Any

from .models import Accessory, Boss, Character, Keeper, PlayerRoster, Team, Weaknesses, Weapon
from .roster import roster_entry_for_character


def shorten(text: str, max_chars: int = 300) -> str:
    """One line of at most max_chars, so search results stay small."""
    return textwrap.shorten(text, max_chars, placeholder=" ...")


# Returned only when a boss has them
OPTIONAL_BOSS_FIELDS = {
    "auras",
    "base_boss_id",
    "critical_turns",
    "e_def",
    "enrage_description",
    "enrage_turn",
    "ex_rank",
    "immunities",
    "level",
    "location",
    "p_def",
    "phases",
    "provoke_immunity",
    "recommended_weakness_coverage",
    "resistances",
    "shield_phases",
    "status_immunity",
}


def character_to_dict(char: Character) -> dict:
    """Full character kit for JSON output (every skill, passive and stacking category)."""
    kit_fields = {
        "skills",
        "passives",
        "a4_accessory",
        "unique_mechanics",
        "buff_categories",
        "debuff_categories",
    }
    return {
        "id": char.id,
        "display_name": char.display_name,
        "job": char.job.value,
        "rarity": char.rarity,
        "gl_released": char.gl_released,
        "gl_release_date": str(char.gl_release_date) if char.gl_release_date else None,
        "weakness_coverage": char.weakness_coverage,
        "roles": [r.value for r in char.roles],
        "role_notes": char.role_notes,
        "tank_type": char.tank_type.value if char.tank_type else None,
        "gl_tier": char.gl_tier,
        "jp_tier": char.jp_tier,
        "stats": {
            "hp": char.hp,
            "p_atk": char.p_atk,
            "e_atk": char.e_atk,
            "speed": char.speed,
        },
        "stats_lv120": {
            stat: value
            for stat in ("hp", "sp", "p_atk", "p_def", "e_atk", "e_def", "crit", "speed")
            if (value := getattr(char, f"{stat}_120")) is not None
        },
        "best_use_cases": char.best_use_cases,
        "limitations": char.weaknesses,
        **char.model_dump(
            mode="json", include=kit_fields, exclude_none=True, exclude_defaults=True
        ),
        "data_confidence": char.data_confidence.value,
        "data_notes": char.data_notes,
        "data_source": char.data_source,
    }


def character_summary(char: Character, roster: PlayerRoster | None = None) -> dict:
    """Create a brief summary of a character for list results."""
    summary = {
        "id": char.id,
        "display_name": char.display_name,
        "job": char.job.value,
        "weakness_coverage": char.weakness_coverage,
        "roles": [r.value for r in char.roles],
        "gl_tier": char.gl_tier,
        "jp_tier": char.jp_tier,
        "gl_released": char.gl_released,
    }
    investment = roster_entry_for_character(roster, char.id)
    if investment:
        summary["investment"] = investment
    return summary


def owns_a4(acc: Accessory, roster: PlayerRoster | None) -> bool:
    """An A4 accessory is owned once its character reaches awakening 4."""
    if roster is None or acc.owner_character_id is None:
        return False
    entry = roster.characters.get(acc.owner_character_id)
    return entry is not None and entry.awakening >= 4


def plan_team_character_entry(char: Character, roster: PlayerRoster | None = None) -> dict:
    """Compact character entry for plan_team_for_boss recommendations."""
    entry = {
        "id": char.id,
        "display_name": char.display_name,
        "job": char.job.value,
        "roles": [r.value for r in char.roles] if char.roles else [],
        "jp_tier": char.jp_tier,
        "gl_released": char.gl_released,
    }
    investment = roster_entry_for_character(roster, char.id)
    if investment:
        entry["investment"] = investment
    return entry


def accessory_to_dict(acc: Accessory, roster: PlayerRoster | None = None) -> dict:
    """Convert an Accessory model to a JSON-friendly dict.

    A4 accessories include `owned: true/false` when a roster is configured
    (awakening >= 4 on the owner). General accessories never carry `owned`.
    """
    result: dict[str, Any] = {
        "id": acc.id,
        "name": acc.name,
        "level": acc.level,
        "stats": acc.stats,
    }
    if acc.effect is not None:
        result["effect"] = acc.effect
    if acc.owner_character_id is not None:
        result["owner_character_id"] = acc.owner_character_id
        if roster is not None and roster.characters:
            result["owned"] = owns_a4(acc, roster)
    if acc.a4_tier is not None:
        result["a4_tier"] = acc.a4_tier
    if acc.server is not None:
        result["server"] = acc.server
    if acc.aliases:
        result["aliases"] = acc.aliases
    return result


def keeper_to_dict(keeper: Keeper) -> dict:
    """Convert a Keeper to a JSON-friendly dict; says so when the source lists no effect."""
    result = keeper.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    if keeper.effect is None:
        result["effect_note"] = "Effect not in source. Do not assume it has none; check in game."
    return result


def weapon_summary(weapon: Weapon) -> dict:
    """A weapon at its highest tier, for search results."""
    summary = weapon.model_dump(mode="json", exclude_none=True, exclude={"tiers", "aliases"})
    return {
        **summary,
        "tier_count": len(weapon.tiers),
        **weapon.best_tier.model_dump(exclude_none=True, exclude={"grade_factor"}),
    }


def weapon_to_dict(weapon: Weapon) -> dict:
    """A weapon with every upgrade tier."""
    return weapon.model_dump(mode="json", exclude_none=True, exclude_defaults=True)


def team_summary(team: Team, feasibility: dict | None = None) -> dict:
    """What an agent needs to choose a team. get_team returns the rest."""
    summary = {
        "id": team.id,
        "name": team.name,
        "scope": "boss" if team.boss_id else "universal",
        "strategy_type": team.strategy_type.value,
        "investment_level": team.investment_level.value,
        "target_ex_rank": team.target_ex_rank.value if team.target_ex_rank else None,
        "front_line": [slot.character_id for slot in team.front_line],
        "back_line": [slot.character_id for slot in team.back_line],
        "requirements": team.requirements,
        "verified": team.verified,
        "data_confidence": team.data_confidence.value,
        "clear_time": team.clear_time,
        "has_turn_plan": bool(team.turn_plan),
    }
    if feasibility:
        summary["roster_feasibility"] = {
            "feasibility": feasibility["feasibility"],
            "owned_count": feasibility["owned_count"],
            "missing": [m["character_id"] for m in feasibility["missing_characters"]],
            "substitutions": {
                s["missing"]: s["use_instead"] for s in feasibility["suggested_substitutions"]
            },
            "investment_gaps": feasibility["investment_gaps"],
        }
    return summary


def weaknesses_to_dict(weaknesses: Weaknesses | None) -> dict | None:
    if weaknesses is None:
        return None
    return {
        "elements": [e.value for e in weaknesses.elements or []],
        "weapons": [w.value for w in weaknesses.weapons or []],
    }


def boss_summary(boss: Boss) -> dict:
    """Brief boss entry for search results."""
    return {
        "id": boss.id,
        "display_name": boss.display_name,
        "content_type": boss.content_type.value,
        "difficulty": boss.difficulty.value,
        "shield_count": boss.shield_count,
        "weaknesses": weaknesses_to_dict(boss.main_weaknesses) or {"elements": [], "weapons": []},
        "ex_rank": boss.ex_rank.value if boss.ex_rank else None,
        "data_confidence": boss.data_confidence.value,
    }


def boss_to_dict(boss: Boss) -> dict:
    """Full boss details including mechanics and entry rules."""
    result = {
        "id": boss.id,
        "display_name": boss.display_name,
        "content_type": boss.content_type,
        "difficulty": boss.difficulty.value if boss.difficulty else None,
        "shield_count": boss.shield_count,
        "shield_scaling": boss.shield_scaling,
        "hp": boss.hp,
        "speed": boss.speed,
        "actions_per_turn": boss.actions_per_turn,
        "turn_limit": boss.turn_limit,
        "weakness_sets": boss.weakness_sets,
        "weakness_change_trigger": boss.weakness_change_trigger,
        "hp_thresholds": [h.model_dump(exclude_defaults=True) for h in boss.hp_thresholds],
        "common_mistakes": boss.common_mistakes,
        "required_roles": [
            {"role": rr.role.value, "priority": rr.priority, "reason": rr.reason}
            for rr in (boss.required_roles or [])
        ],
        "required_capabilities": boss.required_capabilities,
        "allowed_jobs": [j.value for j in boss.allowed_jobs],
        "required_character_ids": boss.required_character_ids,
        "general_strategy": boss.general_strategy,
        "data_confidence": boss.data_confidence.value,
        "data_notes": boss.data_notes,
        **boss.model_dump(
            mode="json", include=OPTIONAL_BOSS_FIELDS, exclude_none=True, exclude_defaults=True
        ),
    }

    result["weaknesses"] = weaknesses_to_dict(boss.weaknesses)
    if boss.rank_variants:
        result["rank_variants"] = {
            rank: stats.model_dump(exclude_none=True) for rank, stats in boss.rank_variants.items()
        }

    # Handle multi-enemy encounters
    if boss.enemies:
        result["enemies"] = [
            {
                "name": e.name,
                "name_jp": e.name_jp,
                "is_main_target": e.is_main_target,
                "shield_count": e.shield_count,
                "weaknesses": weaknesses_to_dict(e.weaknesses),
                "notes": e.notes,
                **e.model_dump(
                    mode="json",
                    include={"hp", "speed", "p_def", "e_def", "actions"},
                    exclude_none=True,
                    exclude_defaults=True,
                ),
            }
            for e in boss.enemies
        ]

    if boss.mechanics:
        result["mechanics"] = [
            {
                "name": m.name,
                "type": m.mechanic_type,
                "trigger": m.trigger,
                "target": m.target,
                "damage_type": m.damage_type,
                "element": m.element.value if m.element else None,
                "effects": m.effects,
                "threat_level": m.threat_level,
                "counter_strategy": m.counter_strategy,
            }
            for m in boss.mechanics
        ]

    # Include special mechanics if present
    if boss.special_mechanics:
        result["special_mechanics"] = [
            {
                "name": sm.get("name", ""),
                "description": sm.get("description", ""),
            }
            for sm in boss.special_mechanics
        ]

    # Include actions if present
    if boss.actions:
        result["actions"] = [
            {
                "name": a.name,
                "name_jp": a.name_jp,
                "effect": a.effect,
                "threat_level": a.threat_level,
            }
            for a in boss.actions
        ]

    return result
