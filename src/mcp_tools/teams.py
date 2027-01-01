"""Example teams, planning and team-building guidance."""

from ..paths import get_data_dir
from ..plan_checker import BattlePlan, check_plan
from ..planning import buff_coverage, plan_team
from ..roster import rank_teams, score_team_feasibility
from ..serializers import team_summary
from ..team_guide import load_reference, load_team_building_guide
from .app import get_retrieval, mcp, resolve_pool


@mcp.tool()
def get_team_building_guide() -> dict:
    """
    Get essential COTC team building guidelines.

    CALL THIS FIRST before making team recommendations!

    Returns critical information:
    - Party structure (8 characters: 4 front + 4 back)
    - Skill slot limits (3-4 battle slots, Lantern skill included; ult/EX separate)
    - Skill loadout rules (one skill per slot, no upgrade-line stacking)
    - Role definitions with top characters
    - EX fight scaling patterns for extrapolation
    - Common mistakes to avoid

    Returns:
        Dictionary with team building guidelines (loaded from reference YAML).
    """
    return load_team_building_guide(get_data_dir())


@mcp.tool()
def plan_team_for_boss(
    boss_id: str,
    available_characters: list[str] | None = None,
) -> dict:
    """
    Get strategic team planning advice for a specific boss.

    IMPORTANT: COTC parties have 8 characters (4 front + 4 back).
    Use get_team_building_guide() first for full context.

    Returns recommended_characters (weakness matches; filtered to saved roster when
    roster_applied is true), recommended_by_role (same), proven_teams, coverage_gaps,
    role_coverage_gaps, recommendation_pool ("roster" or "full_database"), and
    skill_loadout_guidance. Check roster_applied before using recommendations — when
    false, recommended_* lists the entire character database, not owned units.
    For Global players skip units with gl_released=false (JP only so far; null = unknown).
    Prioritize proven_teams when non-empty: they are summaries, most playable first with a
    roster, and get_team returns a chosen team in full. Recommendations are ranked by JP tier.
    Many characters lack curated roles: fill role/effect needs (Def down, Damage
    Limit, taunt, BP) with search_skill_effects over the same pool.
    Do not invent characters to fill empty weakness or role slots.
    enemy_realm says if the boss is a Hell, Hallow or living-world enemy and which soul weapons
    fit. When its realm is null, judge by its rules and tell the user it is an inference.
    Job towers: boss.allowed_jobs limits the whole party; required_characters must be in it.

    Args:
        boss_id: The boss to plan for.
        available_characters: Optional list of character IDs the user owns.
                             If not provided, uses saved roster when configured.

    Returns:
        Dictionary with boss analysis, proven teams, character recommendations
        grouped by weakness and role, plus coverage gaps.
    """
    retrieval, owned_ids, roster = resolve_pool(available_characters)
    boss = retrieval.get_boss_by_id(boss_id)
    if boss is None:
        return {"error": f"Boss '{boss_id}' not found."}

    skill_loadout = load_team_building_guide(get_data_dir())["skill_loadout_guidance"]
    soul_weapons = load_reference(get_data_dir(), "soul_weapons")
    return plan_team(retrieval, boss, owned_ids, roster, skill_loadout, soul_weapons)


@mcp.tool()
def get_proven_teams(boss_id: str) -> dict | str:
    """
    Get human-curated proven team compositions for a specific boss.

    Returns short summaries for choosing a team: members, strategy, requirements, verified.
    Call get_team for the chosen team's roles, skills, gear, keepers, turn plan,
    substitutes and risks. Prefer these over inferred comps when present.
    Includes universal teams (scope "universal") whose applies_to matches the boss's
    content type, besides boss-specific ones (scope "boss").

    Args:
        boss_id: The boss's unique ID (e.g., "arena-tikilen").

    Returns:
        boss_id, roster_applied, count, teams; or error if boss not found. With a saved roster,
        teams are sorted by roster_feasibility (missing units, owned substitutions,
        investment gaps), most playable first. Otherwise boss-specific teams come first.
    """
    retrieval, _, roster = resolve_pool(None)

    boss = retrieval.get_boss_by_id(boss_id)
    if boss is None:
        return f"Boss '{boss_id}' not found."

    ranked = rank_teams(retrieval.get_teams_for_planning(boss), roster)
    return {
        "boss_id": boss_id,
        "roster_applied": roster is not None,
        "count": len(ranked),
        "teams": [team_summary(team, feasibility) for team, feasibility in ranked],
    }


@mcp.tool()
def get_team(team_id: str) -> dict | str:
    """
    Get one example team in full: turn plan, buff stacking, substitutes and risks.

    Team lists (get_proven_teams, plan_team_for_boss) are summaries. Call this when a team
    is a good starting point, then adapt it: keep the reason each unit is there, and swap
    units the player lacks. Check `requirements` against the player's account first, and
    treat teams with verified=false as ideas, not clears.

    Args:
        team_id: Team ID from get_proven_teams (e.g., "manual-noel-absorption").

    Returns:
        Full team data with roster_feasibility when a roster is saved; or error if not found.
    """
    retrieval, _, roster = resolve_pool(None)
    team = retrieval.get_team_by_id(team_id)
    if team is None:
        return f"Team '{team_id}' not found."

    result = team.model_dump(mode="json", exclude_none=True)
    if roster is not None and roster.characters:
        result["roster_feasibility"] = score_team_feasibility(team, roster)
    return result


@mcp.tool()
def check_buff_coverage(character_ids: list[str]) -> dict:
    """
    Analyze which buff/debuff stacking categories a team covers.

    This helps optimize damage for EX fights by ensuring all 5
    multiplicative damage categories are covered.

    Args:
        character_ids: List of character IDs in the team.

    Returns:
        Coverage of each damage stacking category. IDs in unknown_character_ids don't exist, and
        uncurated_character_ids have no category data yet, so "missing" may be wrong for them.
    """
    characters = get_retrieval().character_pool(character_ids)
    known = {c.id for c in characters}
    return {
        **buff_coverage(characters),
        "unknown_character_ids": [cid for cid in character_ids if cid not in known],
    }


@mcp.tool()
def check_team_plan(plan: BattlePlan) -> dict:
    """
    Check a team and turn plan for rule mistakes. CALL THIS BEFORE showing a plan to the user.

    Finds plans that can't be played: units the player doesn't own or that may not enter, skills
    the unit doesn't have or too many of them, both partners of a column acting without
    Backsurge, more BP than a unit has, ultimates without enough gauge, EX skills used too early
    or too often, support allies in job towers, and critical boss mechanics without an answer.

    How to fill the plan:
    - members: 8 units, one front and one back per column. skills: names from get_character, or
      tier and SP for unnamed skills ("5★ 118 SP"), "Lantern skill" for an unnamed TP skill.
    - actions: one per acting unit and turn, with the BP spent as boost. Write a turn range as
      single turns. Skip units that do nothing.
    - starting_gauge and gains: BP, gauge or extra uses from passives, accessories and allies.
      They aren't read from skill text, so without them an error can be wrong. Only state what
      the kit text says.
    - mechanic_answers: mechanic names from get_boss and how the plan handles them.

    Fix every error and check again. Tell the user about warnings you accept and about
    everything in not_checked that matters for the plan. valid=true means no rule mistake was
    found, not that the plan wins.

    Returns:
        valid, errors, warnings, not_checked.
    """
    retrieval, _, roster = resolve_pool(None)
    return check_plan(plan, retrieval, roster, load_reference(get_data_dir(), "boost_rules"))


@mcp.tool()
def get_database_stats() -> dict:
    """
    Get statistics about the COTC database.

    Returns:
        Dictionary with counts of characters, bosses, teams, accessories, keepers and weapons.
    """
    retrieval = get_retrieval()
    stats = retrieval.vector_store.get_collection_stats()
    stats["accessories"] = retrieval.accessory_count()
    stats["keepers"] = retrieval.keeper_count()
    stats["weapons"] = retrieval.weapon_count()
    return stats
