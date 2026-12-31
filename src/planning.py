"""Team planning and buff coverage for a boss, independent of how it is served."""

from .models import Boss, Character, ContentType, ExRank, PlayerRoster, RolePriority
from .retrieval import RetrievalService
from .roster import pool_meta, rank_teams, roster_path
from .serializers import plan_team_character_entry, team_summary

PICKS_PER_NEED = 5
HIGH_SHIELD_COUNT = 35
TWO_BREAK_SHIELD_COUNT = 20


def plan_team(
    retrieval: RetrievalService,
    boss: Boss,
    owned_ids: list[str] | None,
    roster: PlayerRoster | None,
    skill_loadout_guidance: dict,
    soul_weapons: dict,
) -> dict:
    """
    Teams, character picks per weakness and role, and coverage gaps for one boss.

    owned_ids limits the picks; None means no roster, so the whole database.
    soul_weapons is data/reference/soul_weapons.yaml.
    """
    weaknesses = retrieval.get_boss_weaknesses(boss)
    pool_ids = retrieval.eligible_character_ids(boss, owned_ids)

    by_weakness = {
        weakness: [
            plan_team_character_entry(c, roster)
            for c in retrieval.find_characters_by_weakness(
                weakness, character_ids=pool_ids, limit=PICKS_PER_NEED
            )
        ]
        for weakness in weaknesses
    }
    by_role = {
        rr.role.value: [
            plan_team_character_entry(c, roster)
            for c in retrieval.find_characters_by_role_exact(
                rr.role.value, character_ids=pool_ids, limit=PICKS_PER_NEED
            )
        ]
        for rr in boss.required_roles
    }

    plan = {
        "party_structure": {
            "note": "COTC parties have 8 characters: 4 FRONT ROW + 4 BACK ROW",
            "front_row": 4,
            "back_row": 4,
            "instruction": "Pick 8 total from recommended characters below",
        },
        "skill_loadout_guidance": skill_loadout_guidance,
        "boss": {
            "id": boss.id,
            "display_name": boss.display_name,
            "shield_count": boss.shield_count,
            "hp": boss.hp,
            "speed": boss.speed,
            "weaknesses": weaknesses,
            "difficulty": boss.difficulty.value,
            "ex_rank": boss.ex_rank.value if boss.ex_rank else None,
            "actions_per_turn": boss.actions_per_turn,
            "provoke_immunity": boss.provoke_immunity,
            "allowed_jobs": [j.value for j in boss.allowed_jobs],
        },
        "required_characters": [
            {"id": cid, "owned": None if owned_ids is None else cid in owned_ids}
            for cid in boss.required_character_ids
        ],
        "required_roles": [
            {"role": rr.role.value, "priority": rr.priority, "reason": rr.reason}
            for rr in boss.required_roles
        ],
        "proven_teams": [
            team_summary(team, feasibility)
            for team, feasibility in rank_teams(retrieval.get_teams_for_planning(boss), roster)
        ],
        **pool_meta(owned_ids),
        "recommended_characters": by_weakness,
        "recommended_by_role": by_role,
        "coverage_gaps": [weakness for weakness, picks in by_weakness.items() if not picks],
        "role_coverage_gaps": [
            rr.role.value
            for rr in boss.required_roles
            if rr.priority == RolePriority.REQUIRED and not by_role[rr.role.value]
        ],
        "enemy_realm": enemy_realm(boss, soul_weapons),
        "tactical_notes": tactical_notes(boss, has_roster=owned_ids is not None),
    }
    if owned_ids is not None:
        plan["roster_summary"] = {"path": str(roster_path()), "owned_count": len(owned_ids)}
    if boss.general_strategy:
        plan["general_strategy"] = boss.general_strategy
    return plan


def enemy_realm(boss: Boss, soul_weapons: dict) -> dict:
    """
    Whether the boss counts as a Hell, Hallow or living-world enemy, and what to equip.

    EX versions follow their base boss. A boss without a source gets the rules for judging it.
    """
    boss_ids = {boss.id, boss.base_boss_id}
    realms = soul_weapons["realms"]
    by_boss = (
        (realm, group["source"])
        for realm, data in realms.items()
        for group in data["bosses"]
        if boss_ids & set(group["ids"])
    )
    by_content = (
        (realm, data["content_types"]["source"])
        for realm, data in realms.items()
        if boss.content_type.value in data.get("content_types", {}).get("ids", [])
    )
    realm, source = next(by_boss, None) or next(by_content, (None, None))
    if realm is None:
        return {"realm": None, **soul_weapons["unknown_enemy"]}
    return {
        "realm": realm,
        "source": source,
        "weapons": realms[realm]["weapons"],
        "search": f'search_weapons(strong_against="{realm}", weapon_type=...)',
        "series": soul_weapons["series"][realm],
        "choosing": soul_weapons["series"]["choosing"],
    }


def tactical_notes(boss: Boss, has_roster: bool) -> list[str]:
    """Short warnings derived from the boss's entry rules, rank, actions and shields."""
    notes = []
    if not has_roster:
        notes.append(
            "Roster not configured or empty — recommended_characters and recommended_by_role "
            "use the FULL character database. Call get_my_roster() or set roster via roster-ui; "
            "only use picks where you own the character."
        )
    if boss.allowed_jobs:
        jobs = "/".join(j.value for j in boss.allowed_jobs)
        notes.append(
            f"Only {jobs} units may enter. All recommendations are already limited to them."
        )
    if boss.ex_rank not in (None, ExRank.BASE) and boss.content_type != ContentType.TOWER:
        notes.append(
            f"{boss.ex_rank.value.upper()} fight - provoke likely immune, use dodge/cover tank"
        )
    if (boss.actions_per_turn or 0) >= 3:
        notes.append("3 actions/turn - very aggressive, prioritize survival and debuffs")

    if boss.content_type == ContentType.ARENA:
        notes.append(
            "Arena ignores weapon grade - choose weapons by attack (search_weapons arena=true)"
        )

    shields = boss.shield_count or 0
    if shields >= HIGH_SHIELD_COUNT:
        notes.append(f"High shield count ({shields}) - prioritize multi-hit breakers")
    if shields >= TWO_BREAK_SHIELD_COUNT:
        notes.append("Plan for 2+ break cycles unless very strong team")
    return notes


def buff_coverage(characters: list[Character]) -> dict:
    """Which buff/debuff stacking categories the characters' curated data covers."""

    def entries(kind: str, bucket: str) -> list[dict]:
        """Curated entries of one stacking bucket across the team."""
        return [
            {"character": char.id, "type": entry.type, "value": entry.value}
            for char in characters
            if (categories := getattr(char, kind))
            for entry in getattr(categories, bucket)
        ]

    def any_type(found: list[dict], word: str) -> bool:
        return any(word in entry["type"].lower() for entry in found)

    active_buffs = entries("buff_categories", "active")
    active_debuffs = entries("debuff_categories", "active")
    passive_buffs = entries("buff_categories", "passive")
    ultimate_buffs = entries("buff_categories", "ultimate")

    checks = [
        ("has_active_atk_buff", any_type(active_buffs, "atk"), "Active ATK buffs (30% cap)"),
        ("has_active_def_debuff", any_type(active_debuffs, "def"), "Active DEF debuffs (30% cap)"),
        ("has_passive_damage", bool(passive_buffs), "Passive damage bonuses (30% cap)"),
        (
            "has_ultimate_potency",
            any_type(ultimate_buffs, "potency"),
            "Ultimate potency (Solon = 100%)",
        ),
    ]
    return {
        "active_buffs": active_buffs,
        "active_debuffs": active_debuffs,
        "passive_buffs": passive_buffs,
        "ultimate_buffs": ultimate_buffs,
        "ultimate_debuffs": entries("debuff_categories", "ultimate"),
        "summary": {
            **{key: covered for key, covered, _ in checks},
            "categories_covered": sum(covered for _, covered, _ in checks),
        },
        "missing_categories": [
            *(label for _, covered, label in checks if not covered),
            # Not tracked in character data
            "Pet damage bonus (check manually)",
            "Divine Beast bonus (check manually)",
        ],
        "uncurated_character_ids": [
            c.id for c in characters if c.buff_categories is None and c.debuff_categories is None
        ],
    }
