"""Load team-building guide from reference YAML for MCP tools."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_reference(data_dir: Path, name: str) -> dict[str, Any]:
    """Read data/reference/<name>.yaml fresh, so edits show up without a server restart."""
    return yaml.safe_load((data_dir / "reference" / f"{name}.yaml").read_text(encoding="utf-8"))


def _build_ex_scaling_patterns(ex_mechanics: dict[str, Any]) -> dict[str, Any]:
    """EX rank scaling with the recommended HP for each rank."""
    minimum_hp = ex_mechanics["survival_requirements"]["minimum_hp"]
    return {
        rank: {**scaling, "recommended_hp": minimum_hp[rank]}
        for rank, scaling in ex_mechanics["ex_ranks"].items()
        if rank in minimum_hp
    }


def _build_role_priorities(roles: dict[str, Any]) -> dict[str, Any]:
    tank = roles.get("tank", {})
    tank_subtypes = tank.get("subtypes", [])
    subtype_names = [
        s.get("name", "").lower().replace(" tank", "").replace(" ", "_") for s in tank_subtypes
    ]
    # Normalize subtype keys: "Provoke Tank" -> "provoke", "HP Barrier Tank" -> "hp_barrier"
    normalized_subtypes: list[str] = []
    for name in subtype_names:
        if "hp_barrier" in name or "barrier" in name:
            normalized_subtypes.append("hp_barrier")
        elif "provoke" in name:
            normalized_subtypes.append("provoke")
        elif "dodge" in name:
            normalized_subtypes.append("dodge")
        elif "cover" in name:
            normalized_subtypes.append("cover")
        else:
            normalized_subtypes.append(name)

    dodge_chars: list[str] = []
    cover_chars: list[str] = []
    for st in tank_subtypes:
        st_name = st.get("name", "").lower()
        chars = st.get("characters", [])
        if "dodge" in st_name:
            dodge_chars.extend(chars)
        if "cover" in st_name:
            cover_chars.extend(chars)

    ex_notes_parts = ["Most EX bosses are provoke immune!"]
    if dodge_chars:
        dodge_names = ", ".join(dodge_chars[:3])
        ex_notes_parts.append(f"Use dodge ({dodge_names})")
    if cover_chars:
        cover_names = ", ".join(cover_chars)
        ex_notes_parts.append(f"or cover ({cover_names})")
    ex_notes = " ".join(ex_notes_parts) + "."

    tank_top: list[str] = []
    for st in tank_subtypes:
        tank_top.extend(st.get("characters", []))
    # Prefer cover/dodge picks for EX context
    seen: set[str] = set()
    tank_top_picks: list[str] = []
    for cid in cover_chars + dodge_chars + tank_top:
        if cid not in seen:
            seen.add(cid)
            tank_top_picks.append(cid)

    healer = roles.get("healer", {})
    buffer = roles.get("buffer", {})
    debuffer = roles.get("debuffer", {})
    breaker = roles.get("breaker", {})
    dps = roles.get("dps", {})

    debuff_categories = debuffer.get("categories", [])
    debuff_priority = debuff_categories[0] if debuff_categories else "E.ATK Down"

    return {
        "tank": {
            "subtypes": normalized_subtypes or ["provoke", "dodge", "cover", "hp_barrier"],
            "ex_notes": ex_notes,
            "top_picks": tank_top_picks[:6],
        },
        "healer": {
            "key_skills": healer.get("key_skills", []),
            "top_picks": healer.get("top_healers", []),
        },
        "buffer": {
            "buff_caps": buffer.get("buff_caps", "30% per category"),
            "categories": buffer.get("categories", []),
            "top_picks": buffer.get("top_buffers", []),
        },
        "debuffer": {
            "cap": debuffer.get("debuff_caps", "30% per category"),
            "priority": debuff_priority,
            "top_picks": debuffer.get("top_debuffers", []),
        },
        "breaker": {
            "notes": (breaker.get("notes") or "").strip(),
            "top_picks": breaker.get("top_breakers", []),
        },
        "dps": {
            "damage_formula": "Weakness (2.5x) + Break (2x) = 5x damage window",
            "buff_categories": [
                "Active skills (30%)",
                "Passives (30%)",
                "Ultimate (varies)",
                "Pet",
                "Divine Beast",
            ],
            "top_picks": dps.get("top_dps", []),
        },
    }


def _flatten_common_mistakes(mistakes: list[dict[str, str]]) -> list[str]:
    return [
        f"{item['mistake']} → {item['correct']}"
        for item in mistakes
        if item.get("mistake") and item.get("correct")
    ]


def _build_recommendation_format(fmt: dict[str, Any]) -> dict[str, Any]:
    sections = fmt.get("sections", [])
    numbered = [f"{i + 1}. {s.get('name', 'Section')}" for i, s in enumerate(sections)]
    return {"sections": numbered}


def _build_skill_loadout_guidance(guidelines: dict[str, Any]) -> dict[str, Any]:
    """Build skill loadout rules from llm_guidelines.yaml for MCP consumers."""
    rules_block = guidelines.get("skill_loadout_rules", {})
    slots = rules_block.get("battle_skill_slots", {})
    slots_by_awakening = rules_block.get("slots_by_awakening", {}).get(
        "mapping", {"0": 3, "1": 3, "2": 4, "3": 4, "4": 4}
    )
    # YAML may parse numeric keys as int or str
    normalized_slots = {int(k): int(v) for k, v in slots_by_awakening.items()}
    return {
        "battle_skill_slots": {
            "awakening_0_1": slots.get("awakening_0_1", 3),
            "awakening_2_plus": slots.get("awakening_2_plus", 4),
        },
        "slots_by_awakening": normalized_slots,
        "separate_from_slots": rules_block.get(
            "separate_from_slots", ["ultimate", "ex_skill", "tp_skill"]
        ),
        "rules": rules_block.get("rules", []),
        "upgrade_line_signals": rules_block.get("upgrade_line_signals", {}),
        "format_example": rules_block.get("format_example", {}),
        "instruction": (
            "When recommending loadouts: use each character's awakening from roster "
            "(investment.battle_skill_slots or slots_by_awakening) — A0-A1 = 3 slots, "
            "A2+ = 4. Assign one active skill per slot; never stack upgrade tiers. "
            "Note ultimate/EX/TP timing separately."
        ),
    }


def load_team_building_guide(data_dir: Path) -> dict[str, Any]:
    """Build MCP team-building guide dict from reference YAML."""
    guidelines = load_reference(data_dir, "llm_guidelines")
    roles = guidelines.get("roles", {})
    skill_loadout = _build_skill_loadout_guidance(guidelines)

    return {
        "core_principles": {
            p["name"]: p["description"].strip() for p in guidelines.get("core_principles", [])
        },
        "party_structure": {
            "total_characters": 8,
            "front_row": 4,
            "back_row": 4,
            "notes": "ALWAYS recommend 8 characters. Front row is active, back row swaps in.",
        },
        "skill_slots": {
            "awakening_0_1": skill_loadout["battle_skill_slots"]["awakening_0_1"],
            "awakening_2_plus": skill_loadout["battle_skill_slots"]["awakening_2_plus"],
            "separate_from_slots": skill_loadout["separate_from_slots"],
            "notes": skill_loadout["instruction"],
        },
        "skill_loadout_guidance": skill_loadout,
        "accessory_guidance": guidelines.get("accessory_guidance", {}),
        "keeper_guidance": guidelines.get("keeper_guidance", {}),
        "weapon_guidance": {
            **guidelines.get("weapon_guidance", {}),
            "soul_series": load_reference(data_dir, "soul_weapons")["series"],
        },
        "ex_scaling_patterns": _build_ex_scaling_patterns(load_reference(data_dir, "ex_mechanics")),
        "role_priorities": _build_role_priorities(roles),
        "recommendation_format": _build_recommendation_format(
            guidelines.get("team_recommendation_format", {})
        ),
        "common_mistakes": _flatten_common_mistakes(guidelines.get("common_mistakes", [])),
    }
