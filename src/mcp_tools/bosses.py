"""Boss tools."""

from ..serializers import boss_summary, boss_to_dict, shorten
from .app import get_retrieval, mcp


@mcp.tool()
def search_bosses(query: str, limit: int = 5) -> list[dict]:
    """
    Search for bosses by description or mechanics.

    Use this to find bosses matching a description like:
    - "two knights that must not be broken at the same time"
    - "heals when you hit something it is not weak to"
    - "120 NPC"

    Args:
        query: Natural language description of boss characteristics.
        limit: Maximum number of results (default: 5).

    Returns:
        List of matching bosses with basic info. matched_text is the mechanic or strategy note
        that matched best; check it before treating the boss as the right one.
    """
    retrieval = get_retrieval()

    results = retrieval.vector_store.search_bosses(
        query=query,
        n_results=limit,
    )

    return [
        {**boss_summary(boss), "matched_text": shorten(result["document"])}
        for result in results
        if (boss := retrieval.get_boss_by_id(result["id"]))
    ]


@mcp.tool()
def get_boss(boss_id: str) -> dict | str:
    """
    Get full details for a specific boss.

    Args:
        boss_id: The boss's unique ID (e.g., "120npc-dignified-tutor").

    Returns:
        Full boss details including mechanics and requirements. rank_variants lists shields,
        HP and speed per rank (1-3) when known; use get_ex_variants for EX ranks.
    """
    retrieval = get_retrieval()

    boss = retrieval.get_boss_by_id(boss_id)
    if boss is None:
        return f"Boss '{boss_id}' not found."

    return boss_to_dict(boss)


@mcp.tool()
def get_ex_variants(boss_id: str) -> dict | str:
    """
    Get all EX variants for a base boss.

    Use this to find EX1, EX2, EX3 versions of an arena boss.

    Args:
        boss_id: The base boss ID (e.g., "arena-gertrude").

    Returns:
        Dictionary with base boss info and list of EX variants.
    """
    retrieval = get_retrieval()

    base_boss = retrieval.get_boss_by_id(boss_id)
    if base_boss is None:
        return f"Boss '{boss_id}' not found."

    variants = [
        {
            "id": boss.id,
            "display_name": boss.display_name,
            "ex_rank": boss.ex_rank.value if boss.ex_rank else None,
            "shield_count": boss.shield_count,
            "actions_per_turn": boss.actions_per_turn,
            "provoke_immunity": boss.provoke_immunity,
            "difficulty": boss.difficulty.value,
        }
        for boss in retrieval.get_ex_variants(boss_id)
    ]
    return {
        "base_boss": {
            "id": base_boss.id,
            "display_name": base_boss.display_name,
            "shield_count": base_boss.shield_count,
        },
        "ex_variants": variants,
        "total_variants": len(variants),
    }


@mcp.tool()
def list_all_boss_ids() -> list[str]:
    """
    List all available boss IDs in the database.

    Returns:
        List of all boss IDs (sorted alphabetically).
    """
    return get_retrieval().list_boss_ids()
