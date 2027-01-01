"""Character, effect and community-note tools."""

from ..community_notes import count_character_notes
from ..community_notes import search_community_notes as search_community_notes_in
from ..paths import get_data_dir
from ..retrieval import _normalize_weakness, strength_sort_key
from ..roster import pool_meta, roster_entry_for_character
from ..serializers import character_summary, character_to_dict, shorten
from .app import get_retrieval, mcp, resolve_pool


@mcp.tool()
def search_characters(
    query: str,
    available_characters: list[str] | None = None,
    limit: int = 8,
) -> dict:
    """
    Search characters by description: names, roles, notes, and what skills and passives do.

    Good when you don't know the game's wording ("kills an ally to become stronger").
    matched_text is the piece of the kit that matched best: read it, because a close match can
    still be wrong. For a complete list of who has an effect (Def down, Damage Limit up,
    taunt) use search_skill_effects instead.

    Args:
        query: Natural language description of what you're looking for.
        available_characters: Optional ID filter. If omitted, the saved roster applies.
        limit: Maximum number of results (default: 8).

    Returns:
        roster_applied, recommendation_pool, characters (summaries + investment + matched_text).
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    meta = pool_meta(filter_ids)
    if filter_ids is not None and not filter_ids:
        return {**meta, "characters": []}

    results = retrieval.vector_store.search_characters(
        query=query,
        n_results=limit,
        ids=filter_ids,
    )
    characters = [
        {**character_summary(char, roster), "matched_text": shorten(result["document"])}
        for result in results
        if (char := retrieval.get_character_by_id(result["id"]))
    ]
    return {**meta, "characters": characters}


@mcp.tool()
def get_character(character_id: str) -> dict | str:
    """
    Get the full kit for one character.

    Includes every skill (with unlock_tier, SP, effects, level/TP upgrades, 6★ upgrade),
    passives, EX, ultimate, A4 accessory, glossary terms (unique_mechanics) and curated
    buff/debuff stacking categories. With a saved roster, includes investment
    (awakening, battle_skill_slots) for loadout planning.

    Args:
        character_id: The character's unique ID (e.g., "richard", "primrose-ex").

    Returns:
        Full character details or error message if not found.
    """
    retrieval, _, roster = resolve_pool(None)
    char = retrieval.get_character_by_id(character_id)
    if char is None:
        return f"Character '{character_id}' not found."

    result = character_to_dict(char)
    a4_catalog = retrieval.get_a4_for_character(character_id)
    if a4_catalog is not None:
        if isinstance(result.get("a4_accessory"), dict):
            result["a4_accessory"]["accessory_id"] = a4_catalog.id
        else:
            result["a4_accessory_id"] = a4_catalog.id
    result["community_notes_available"] = count_character_notes(get_data_dir(), character_id)
    investment = roster_entry_for_character(roster, character_id)
    if investment:
        result["investment"] = investment
    else:
        result["loadout_note"] = (
            "No roster entry — assume 3 battle slots (A0-A1) unless user confirms A2+"
        )
    return result


@mcp.tool()
def search_skill_effects(
    terms: list[str],
    sources: list[str] | None = None,
    match_all: bool = False,
    available_characters: list[str] | None = None,
    limit: int = 15,
) -> dict:
    """
    Find characters whose kit text matches effect terms. Main tool for "who in my
    roster can do X" when building teams for hard fights.

    Searches skills, TP skills, EX, ultimate, passives and A4 accessories using the
    game's own wording. Terms are case-insensitive regexes matched per effect
    sentence. Useful phrasings:
    - Def down: "lower.*Phys\\. Def", "lower.*Elem\\. Def"
    - Res down: "lower.*Elem\\. Res", "lower.*Sword Res", "lower.*Fire Res"
    - Atk buffs: "raise.*Phys\\. Atk", "raise.*Elem\\. Atk", "potency"
    - Damage cap: "Damage Limit"
    - Survival: "taunt|provoke", "Sidestep|evade|avoid", "cover", "HP barrier|shield of"
    - Utility: "BP", "Act faster", "Reduce Shield Points"

    Args:
        terms: Regex terms; an entry matches if any term hits (all, with match_all).
        sources: Optional filter: active, tp, ex, special (ultimate), passive, a4.
        match_all: Require every term within the same skill/passive.
        available_characters: Optional ID filter. If omitted, the saved roster applies.
        limit: Max characters returned (strongest JP tier first).

    Returns:
        roster_applied, recommendation_pool, count, results: [{id, display_name, job,
        jp_tier, investment?, matches: [{source, name?, unlock_tier?, sp_cost?, matched}]}]
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    found = retrieval.search_kit_effects(
        terms, character_ids=filter_ids, sources=sources, match_all=match_all
    )
    results = []
    for char, matches in found[:limit]:
        entry = {
            "id": char.id,
            "display_name": char.display_name,
            "job": char.job.value,
            "jp_tier": char.jp_tier,
            "matches": matches,
        }
        investment = roster_entry_for_character(roster, char.id)
        if investment:
            entry["investment"] = investment
        results.append(entry)
    return {**pool_meta(filter_ids), "count": len(found), "results": results}


@mcp.tool()
def search_community_notes(
    terms: list[str] | None = None,
    character_id: str | None = None,
    limit: int = 10,
) -> dict:
    """
    Search community notes (Reddit/YouTube intake in data/reference/community).

    Covers meta and mechanics discussion that kits do not state: buff stacking rules,
    investment priority (A1/A4/AU), slotting advice, speed tuning, GL release timeline.
    Everything returned is community_unverified: cite the source URL and present it as
    community opinion, never as kit fact. get_character reports community_notes_available.

    Args:
        terms: Case-insensitive regexes that must all match (e.g. ["potency", "stack"]).
        character_id: Only sections that mention this character ID.
        limit: Max sections returned (default 10).

    Returns:
        count and results: [{file, section, text, data_confidence}].
    """
    if not terms and not character_id:
        return {"error": "Pass terms and/or character_id."}
    results = search_community_notes_in(get_data_dir(), terms, character_id, limit)
    return {"count": len(results), "results": results}


@mcp.tool()
def find_by_weakness(
    weakness_types: list[str],
    available_characters: list[str] | None = None,
    limit: int = 8,
) -> dict:
    """
    Find characters that can hit specific enemy weaknesses (strongest JP tier first).

    Args:
        weakness_types: sword, polearm, dagger, axe, bow, staff, tome, fan,
                        fire, ice, lightning, wind, light, dark.
        available_characters: Optional ID filter. If omitted, the saved roster applies.
        limit: Maximum number of results (default: 8).

    Returns:
        roster_applied, recommendation_pool, characters with matching_weaknesses.
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    requested = {_normalize_weakness(w) for w in weakness_types}

    characters = []
    for char in retrieval.find_characters_by_weakness_any(requested, character_ids=filter_ids):
        summary = character_summary(char, roster)
        summary["matching_weaknesses"] = sorted(
            requested & {_normalize_weakness(w) for w in char.weakness_coverage}
        )
        characters.append(summary)
    return {**pool_meta(filter_ids), "characters": characters[:limit]}


@mcp.tool()
def list_by_tier(
    tier: str = "S",
    server: str = "jp",
    available_characters: list[str] | None = None,
    limit: int = 20,
) -> dict:
    """
    List characters whose community tier label contains the given tier.

    JP tiers are more up-to-date; GL tiers reflect Global server meta.

    Args:
        tier: e.g. "S+", "S", "A", "B", "C", "D", "H" (substring match on the label).
        server: "jp" or "gl" (default: "jp").
        available_characters: Optional ID filter. If omitted, the saved roster applies.
        limit: Maximum number of results (default: 20).

    Returns:
        roster_applied, recommendation_pool, characters (strongest first).
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    matching = [
        char
        for char in retrieval.character_pool(filter_ids)
        if tier.upper() in ((char.jp_tier if server == "jp" else char.gl_tier) or "").upper()
    ]
    matching.sort(key=strength_sort_key)
    return {
        **pool_meta(filter_ids),
        "characters": [character_summary(c, roster) for c in matching[:limit]],
    }


@mcp.tool()
def list_by_role(
    role: str,
    available_characters: list[str] | None = None,
    limit: int = 20,
) -> dict:
    """
    List characters by team role using exact match on the curated roles field.

    Many characters still have no curated roles; empty results usually mean
    incomplete data. Fall back to search_skill_effects for effect-level needs.

    Args:
        role: tank, healer, buffer, debuffer, breaker, dps (case-insensitive).
        available_characters: Optional ID filter. If omitted, the saved roster applies.
        limit: Maximum number of results (default: 20).

    Returns:
        roster_applied, recommendation_pool, characters (strongest first).
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    chars = retrieval.find_characters_by_role_exact(role, character_ids=filter_ids, limit=limit)
    return {**pool_meta(filter_ids), "characters": [character_summary(c, roster) for c in chars]}


@mcp.tool()
def find_tanks_by_type(
    tank_type: str,
    available_characters: list[str] | None = None,
) -> dict:
    """
    Find characters by curated tank type (provoke, dodge, cover, hp_barrier).

    Only curated characters carry tank_type; also try search_skill_effects with
    "taunt|provoke", "Sidestep|evade", "cover" to catch uncurated kits.

    Args:
        tank_type: provoke, dodge, cover, hp_barrier.
        available_characters: Optional ID filter. If omitted, the saved roster applies.

    Returns:
        roster_applied, recommendation_pool, characters with tank details.
    """
    retrieval, filter_ids, roster = resolve_pool(available_characters)
    matching = [
        char
        for char in retrieval.character_pool(filter_ids)
        if char.tank_type and char.tank_type.value == tank_type
    ]
    matching.sort(key=strength_sort_key)

    characters = []
    for char in matching:
        summary = character_summary(char, roster)
        summary["tank_type"] = char.tank_type.value
        summary["recommended_min_hp"] = char.recommended_min_hp
        summary["role_notes"] = char.role_notes
        characters.append(summary)
    return {**pool_meta(filter_ids), "characters": characters}


@mcp.tool()
def list_all_character_ids() -> list[str]:
    """
    List all available character IDs in the database.

    Use this to see what characters are available, then use get_character
    to get details on specific ones.

    Returns:
        List of all character IDs (sorted alphabetically).
    """
    return get_retrieval().list_character_ids()
