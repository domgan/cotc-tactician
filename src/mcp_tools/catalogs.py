"""Accessory and keeper (pet) tools."""

from ..models import Accessory
from ..serializers import accessory_to_dict, keeper_to_dict, owns_a4
from .app import get_retrieval, mcp, resolve_pool

A4_TIER_ORDER = {"SS": 0, "S": 1, "A": 2, "B": 3}


@mcp.tool()
def search_accessories(
    terms: list[str],
    match_all: bool = False,
    kind: str = "all",
    limit: int = 15,
) -> dict:
    """
    Search accessories by effect text, name, or alias (case-insensitive regex).

    Use this to find accessories for a needed effect (e.g. "(Damage|Dmg\\.) Limit", "Comatose",
    "automatic SP", "follow-up", "Extend duration", "lower.*Dark Res") and to find
    alternatives when a player does not own a recommended item.

    Ownership: A4 accessories include `owned: true/false` derived from the saved roster
    (awakening 4 on the owner). General (non-A4) accessories have no ownership field —
    recommend them with alternatives and leave checking/obtaining them to the player.

    Args:
        terms: Case-insensitive regexes matched against effect, name, and aliases.
        match_all: Require every term to match the same accessory (default: False).
        kind: "a4", "general", or "all" (default: "all").
        limit: Maximum number of results (default: 15).

    Returns:
        roster_applied, count, results (owned A4s and general items first, then unowned A4s).
    """
    retrieval, filter_ids, roster = resolve_pool(None)
    found = retrieval.search_accessories(terms, match_all=match_all, kind=kind)

    def sort_key(acc: Accessory) -> tuple[int, int, str]:
        unowned_a4 = acc.owner_character_id is not None and not owns_a4(acc, roster)
        group = 1 if acc.owner_character_id is None or roster is None else 2 if unowned_a4 else 0
        return (group, A4_TIER_ORDER.get(acc.a4_tier or "", 99), acc.name)

    found.sort(key=sort_key)
    return {
        "roster_applied": filter_ids is not None,
        "count": len(found),
        "results": [accessory_to_dict(a, roster) for a in found[:limit]],
    }


@mcp.tool()
def get_accessory(query: str) -> dict | str:
    """
    Look up an accessory by ID, name, alias, or owner shorthand (e.g. "Bargello's A4").

    Returns the accessory details when one matches, or all candidates when a name
    is ambiguous. A4 accessories include `owned` when a roster is saved; general
    accessories carry no ownership field.

    Args:
        query: Accessory ID, name, alias, or "<Character>'s A4".

    Returns:
        Accessory dict, {count, matches} if ambiguous, or error message if not found.
    """
    retrieval, _, roster = resolve_pool(None)
    matches = retrieval.find_accessories(query)
    if not matches:
        return f"Accessory '{query}' not found."
    if len(matches) == 1:
        return accessory_to_dict(matches[0], roster)
    return {
        "count": len(matches),
        "matches": [accessory_to_dict(a, roster) for a in matches],
    }


@mcp.tool()
def search_keepers(
    terms: list[str],
    match_all: bool = False,
    ready_by_turn: int | None = None,
    limit: int = 15,
) -> dict:
    """
    Search keepers (pets) by effect text, name or nickname (case-insensitive regex).

    Useful terms: "Ultimate Gauge", "Damage Limit", "Damage Up", "Phys\\. Atk", "BP",
    "Evade", "Barrier|Damage Taken", "Taunt", "Def\\. Down", "Priority".

    Ownership isn't tracked: suggest alternatives, and use `acquisition` to say how to
    get a keeper. Keepers without an effect in the source only match by name.

    Args:
        terms: Case-insensitive regexes matched against effect, name and aliases.
        match_all: Require every term to match the same keeper (default: False).
        ready_by_turn: Only keepers usable by this turn at keeper level 10
            (N preparation turns = usable from turn N + 1). Lower levels need one turn more.
        limit: Maximum number of results (default: 15).

    Returns:
        count and results, soonest usable first. Fields: effect, max_boost, prep_turns,
        prep_turns_lv10, cooldown_turns, cooldown_turns_lv5, stats, acquisition.
    """
    found = get_retrieval().search_keepers(terms, match_all=match_all, ready_by_turn=ready_by_turn)
    return {"count": len(found), "results": [keeper_to_dict(k) for k in found[:limit]]}


@mcp.tool()
def get_keeper(query: str) -> dict | str:
    """
    Look up a keeper (pet) by ID, name or nickname (e.g. "Penguin Keeper", "Meowguste").

    Args:
        query: Keeper ID, name or alias. Accents and a trailing "keeper"/"pet" don't matter.

    Returns:
        Keeper dict, {count, matches} if ambiguous, or error message if not found.
    """
    matches = get_retrieval().find_keepers(query)
    if not matches:
        return f"Keeper '{query}' not found."
    if len(matches) == 1:
        return keeper_to_dict(matches[0])
    return {"count": len(matches), "matches": [keeper_to_dict(k) for k in matches]}
