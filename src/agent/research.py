"""Collects everything the model may use for one boss. No model is involved here."""

import json
from pathlib import Path

from ..models import Boss, PlayerRoster, Team
from ..planning import plan_team
from ..retrieval import RetrievalService
from ..roster import owned_character_ids, rank_teams, roster_entry_for_character
from ..serializers import boss_to_dict
from ..team_guide import load_reference, load_team_building_guide
from .prompts import format_kit

EXAMPLE_TEAMS = 2
MAX_UNITS = 20  # Kits are long: about 1,000 tokens each


def build_context(
    retrieval: RetrievalService, boss: Boss, roster: PlayerRoster | None, data_dir: Path
) -> str:
    """Boss, example teams and the kits of the units that fit, as one text."""
    owned = owned_character_ids(roster) if roster and roster.characters else None
    guide = load_team_building_guide(data_dir)
    plan = plan_team(
        retrieval,
        boss,
        owned,
        roster,
        guide["skill_loadout_guidance"],
        load_reference(data_dir, "soul_weapons"),
    )
    ranked = rank_teams(retrieval.get_teams_for_planning(boss), roster)
    teams = [team for team, _ in ranked[:EXAMPLE_TEAMS]]
    units = _candidate_ids(boss, teams, plan)
    allowed = retrieval.eligible_character_ids(boss, owned)
    if allowed is not None:
        units = [cid for cid in units if cid in set(allowed)]

    kits = [
        format_kit(kit, roster_entry_for_character(roster, kit.id))
        for kit in retrieval.character_pool(units[:MAX_UNITS])
    ]
    return "\n\n".join(
        [
            f"# Boss\n{_as_json(boss_to_dict(boss))}",
            "# Notes\n" + "\n".join(f"- {note}" for note in plan["tactical_notes"]),
            "# Example teams\n"
            + "\n".join(_as_json(t.model_dump(mode="json", exclude_none=True)) for t in teams),
            "# Units you can use\n" + "\n\n".join(kits),
        ]
    )


def _candidate_ids(boss: Boss, teams: list[Team], plan: dict) -> list[str]:
    """Most useful first: entry requirements, example teams, then picks per need in turns."""
    ids = list(boss.required_character_ids)
    for team in teams:
        ids.extend(team.character_ids())
    picks = [*plan["recommended_characters"].values(), *plan["recommended_by_role"].values()]
    for rank in range(max(map(len, picks), default=0)):
        ids.extend(group[rank]["id"] for group in picks if rank < len(group))
    return list(dict.fromkeys(ids))


def _as_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)
