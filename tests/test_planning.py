"""Tests for team planning and buff coverage without the MCP server."""

import pytest

from src.models import (
    Boss,
    BuffCategories,
    BuffCategoryEntry,
    Character,
    ContentType,
    DebuffCategories,
    Difficulty,
    ExRank,
    InvestmentLevel,
    Job,
    PlayerRoster,
    Role,
    RolePriority,
    RoleRequirement,
    RosterEntry,
    StrategyType,
    Team,
    TeamRole,
    TeamSlot,
    Weaknesses,
)
from src.planning import buff_coverage, enemy_realm, plan_team, tactical_notes
from src.retrieval import RetrievalService

SOUL_WEAPONS = {
    "realms": {
        "hell": {"weapons": "Hell ones", "bosses": [{"ids": ["devil"], "source": "Player"}]},
        "living": {
            "weapons": "Fortune",
            "bosses": [],
            "content_types": {"ids": ["arena"], "source": "Reddit"},
        },
    },
    "unknown_enemy": {"instruction": "Say it is an inference", "rules": ["Look at the map"]},
    "series": {"choosing": "Compare", "hell": {"thorned": "2 slots"}, "living": {}},
}


def _boss(**overrides) -> Boss:
    fields = {
        "id": "x",
        "display_name": "X",
        "content_type": ContentType.ADVERSARY_LOG,
        "difficulty": Difficulty.HARD,
    }
    return Boss(**{**fields, **overrides})


def _char(char_id: str, **overrides) -> Character:
    fields = {"id": char_id, "display_name": char_id, "rarity": 5, "job": Job.HUNTER}
    return Character(**{**fields, **overrides})


@pytest.fixture
def retrieval(tmp_path) -> RetrievalService:
    """Service over an in-memory character list; planning needs no vector search."""
    service = RetrievalService(tmp_path, vector_store=object())
    characters = [
        _char("archer", weakness_coverage=["bow"], roles=[Role.DPS]),
        _char("cleric", weakness_coverage=["light"], roles=[Role.HEALER], job=Job.CLERIC),
    ]
    service._characters_cache = {c.id: c for c in characters}
    service._indexed = True
    return service


BOSS = _boss(
    weaknesses=Weaknesses(elements=["light"], weapons=["bow"]),
    required_roles=[
        RoleRequirement(role=Role.HEALER, priority=RolePriority.REQUIRED, reason="Heavy damage"),
        RoleRequirement(role=Role.TANK, priority=RolePriority.RECOMMENDED, reason="Helps"),
    ],
)


def _ids(picks: dict) -> dict:
    return {need: [c["id"] for c in chars] for need, chars in picks.items()}


def test_plan_without_roster_uses_the_whole_database(retrieval):
    plan = plan_team(retrieval, BOSS, None, None, {}, SOUL_WEAPONS)
    assert plan["recommendation_pool"] == "full_database"
    assert _ids(plan["recommended_characters"]) == {"light": ["cleric"], "bow": ["archer"]}
    assert _ids(plan["recommended_by_role"]) == {"healer": ["cleric"], "tank": []}
    assert plan["coverage_gaps"] == []
    assert "roster_summary" not in plan
    assert "FULL character database" in plan["tactical_notes"][0]


def test_plan_reports_gaps_in_the_owned_pool(retrieval):
    roster = PlayerRoster(characters={"archer": RosterEntry(awakening=2)})
    plan = plan_team(retrieval, BOSS, ["archer"], roster, {}, SOUL_WEAPONS)
    assert plan["recommendation_pool"] == "roster"
    assert plan["coverage_gaps"] == ["light"]
    # Tank is only recommended, so a missing tank is not a gap
    assert plan["role_coverage_gaps"] == ["healer"]
    assert plan["recommended_characters"]["bow"][0]["investment"]["awakening"] == 2
    assert plan["tactical_notes"] == []


def test_plan_respects_entry_rules(retrieval):
    boss = BOSS.model_copy(
        update={"allowed_jobs": [Job.CLERIC], "required_character_ids": ["cleric"]}
    )
    plan = plan_team(retrieval, boss, ["archer"], None, {}, SOUL_WEAPONS)
    assert plan["coverage_gaps"] == ["light", "bow"]
    assert plan["required_characters"] == [{"id": "cleric", "owned": False}]


def test_plan_lists_each_team_once_with_what_the_player_is_missing(retrieval):
    def slot(position: int, character_id: str, substitutes: list[str]) -> TeamSlot:
        return TeamSlot(
            position=position,
            character_id=character_id,
            role_in_team=TeamRole.PRIMARY_DPS,
            is_required=True,
            substitutes=substitutes,
            awakening_required=3,
        )

    team = Team(
        id="duo",
        name="Duo",
        boss_id="x",
        strategy_type=StrategyType.BURST,
        investment_level=InvestmentLevel.LOW,
        front_line=[slot(1, "stranger", ["archer"])],
        back_line=[slot(5, "cleric", [])],
        why_it_works="-",
        key_synergies=[],
    )
    retrieval._teams_cache = {team.id: team}
    roster = PlayerRoster(characters={"archer": RosterEntry(awakening=2)})

    (summary,) = plan_team(retrieval, BOSS, ["archer"], roster, {}, SOUL_WEAPONS)["proven_teams"]
    assert (summary["front_line"], summary["back_line"]) == (["stranger"], ["cleric"])
    assert summary["roster_feasibility"] == {
        "feasibility": "partial",
        "owned_count": 1,
        "missing": ["cleric"],
        "substitutions": {"stranger": "archer"},
        "investment_gaps": [
            {
                "position": 1,
                "character_id": "archer",
                "required_awakening": 3,
                "actual_awakening": 2,
            }
        ],
    }


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"ex_rank": ExRank.EX3}, ["EX3 fight"]),
        ({"ex_rank": ExRank.EX2, "content_type": ContentType.TOWER}, []),
        ({"actions_per_turn": 3}, ["3 actions/turn"]),
        ({"shield_count": 19}, []),
        ({"shield_count": 20}, ["Plan for 2+"]),
        ({"shield_count": 35}, ["High shield count (35)", "Plan for 2+"]),
        ({"allowed_jobs": [Job.THIEF, Job.DANCER]}, ["Only thief/dancer units"]),
        ({"content_type": ContentType.ARENA}, ["Arena ignores weapon grade"]),
    ],
)
def test_tactical_notes(fields, expected):
    notes = tactical_notes(_boss(**fields), has_roster=True)
    assert len(notes) == len(expected)
    for note, start in zip(notes, expected, strict=True):
        assert note.startswith(start)


def test_buff_coverage_reads_every_bucket():
    def entry(kind: str) -> BuffCategoryEntry:
        return BuffCategoryEntry(type=kind, value=30)

    buffer = _char("buffer", buff_categories=BuffCategories(active=[entry("phys_atk_up")]))
    debuffer = _char(
        "debuffer", debuff_categories=DebuffCategories(active=[entry("phys_def_down")])
    )
    coverage = buff_coverage([buffer, debuffer, _char("uncurated")])

    assert coverage["summary"] == {
        "has_active_atk_buff": True,
        "has_active_def_debuff": True,
        "has_passive_damage": False,
        "has_ultimate_potency": False,
        "categories_covered": 2,
    }
    assert coverage["active_buffs"] == [{"character": "buffer", "type": "phys_atk_up", "value": 30}]
    assert coverage["uncurated_character_ids"] == ["uncurated"]
    assert "Passive damage bonuses (30% cap)" in coverage["missing_categories"]


@pytest.mark.parametrize(
    ("fields", "realm"),
    [
        ({"id": "devil"}, "hell"),
        ({"id": "devil-ex3", "base_boss_id": "devil"}, "hell"),
        ({"content_type": ContentType.ARENA}, "living"),
        # A listed boss beats the rule for its content type
        ({"id": "devil", "content_type": ContentType.ARENA}, "hell"),
    ],
)
def test_known_enemy_realm_names_weapons_and_source(fields, realm):
    advice = enemy_realm(_boss(**fields), SOUL_WEAPONS)
    assert advice["realm"] == realm
    assert advice["weapons"] == SOUL_WEAPONS["realms"][realm]["weapons"]
    assert advice["source"] in ("Player", "Reddit")
    assert f'strong_against="{realm}"' in advice["search"]


def test_unknown_enemy_realm_returns_the_rules_instead_of_a_guess():
    advice = enemy_realm(_boss(id="stranger"), SOUL_WEAPONS)
    assert advice == {"realm": None, **SOUL_WEAPONS["unknown_enemy"]}
