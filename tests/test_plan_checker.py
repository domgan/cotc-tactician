"""Tests for the plan checker, including three mistakes that were made in real plans."""

from pathlib import Path

import pytest

from src.models import PlayerRoster
from src.plan_checker import BattlePlan, check_plan, find_skills, read_gauge
from src.retrieval import RetrievalService
from src.team_guide import load_reference

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RULES = load_reference(DATA_DIR, "boost_rules")

# Column: (front, back)
SAGA_TEAM = {
    1: ("final-empress", "rocbouquet"),
    2: ("final-emperor", "levina-ex2"),
    3: ("noel", "aviete"),
    4: ("rikku", "auron"),
}
CLERICS = {
    1: ("mydia", "rinyuu"),
    2: ("yan-long", "promme"),
    3: ("emil", "yuna"),
    4: ("osvald-ex", "aviete"),
}


@pytest.fixture(scope="module")
def retrieval() -> RetrievalService:
    """The real data without a search index, which the checker doesn't use."""
    service = RetrievalService(DATA_DIR, vector_store=object())
    characters, bosses, _ = service.data_loader.load_all()
    service._characters_cache = {c.id: c for c in characters}
    service._bosses_cache = {b.id: b for b in bosses}
    service._indexed = True
    return service


def _plan(
    team: dict,
    actions: list[tuple],
    *,
    boss_id: str = "arena-tikilen",
    members: dict | None = None,
    **fields,
) -> BattlePlan:
    """actions: (turn, character_id, kind, {other fields}); members: fields per character."""
    return BattlePlan(
        boss_id=boss_id,
        members=[
            {
                "character_id": character_id,
                "column": column,
                "row": row,
                "skills": [],
                **(members or {}).get(character_id, {}),
            }
            for column, pair in team.items()
            for character_id, row in zip(pair, ("front", "back"), strict=True)
        ],
        actions=[
            {
                "turn": turn,
                "character_id": character_id,
                "kind": kind,
                **(extra[0] if extra else {}),
            }
            for turn, character_id, kind, *extra in actions
        ],
        **fields,
    )


def _roster(team: dict, **investment) -> PlayerRoster:
    defaults = {"awakening": 0, "au": False, "ult_level": 10}
    return PlayerRoster(
        characters={
            cid: {**defaults, **investment.get(cid.replace("-", "_"), {})}
            for pair in team.values()
            for cid in pair
        }
    )


@pytest.fixture
def check(retrieval):
    def run(plan: BattlePlan, roster: PlayerRoster | None = None) -> dict:
        return check_plan(plan, retrieval, roster, RULES)

    return run


# Mistakes from real plans


def _yuna_plan(first_boost: int) -> BattlePlan:
    anima, bahamut = "5★ 240 SP", "5★ 400 SP"
    return _plan(
        CLERICS,
        [
            (2, "yuna", "skill", {"skill": anima, "boost": first_boost}),
            (3, "yuna", "skill", {"skill": bahamut, "boost": 3}),
        ],
        boss_id="tower-cleric-f5-ex2",
        members={"yuna": {"skills": [anima, bahamut]}},
    )


def test_yuna_cannot_max_boost_on_two_turns_in_a_row(check):
    errors = check(_yuna_plan(first_boost=3), _roster(CLERICS))["errors"]
    assert errors == [
        "Turn 3: yuna spends 3 BP but has 1. It boosted last turn, so it got no BP this turn."
    ]


def test_yuna_can_max_boost_after_an_unboosted_turn(check):
    assert check(_yuna_plan(first_boost=0), _roster(CLERICS))["valid"]


def _rocbouquet_plan(**fields) -> BattlePlan:
    return _plan(
        SAGA_TEAM,
        [(1, "rocbouquet", "ex", {"boost": 3}), (2, "rocbouquet", "ultimate", {"backsurge": True})],
        members={"rocbouquet": {"starting_gauge": 100}},
        **fields,
    )


def test_rocbouquet_backsurge_on_turn_2_needs_ultimate_level_20(check):
    errors = check(_rocbouquet_plan(), _roster(SAGA_TEAM))["errors"]
    assert len(errors) == 1
    assert errors[0].startswith("Turn 2: rocbouquet needs 200% gauge for its ultimate but has 175%")

    assert check(_rocbouquet_plan(), _roster(SAGA_TEAM, rocbouquet={"ult_level": 20}))["valid"]


def test_gauge_from_an_ally_counts_when_the_plan_states_it(check):
    gain = {"turn": 2, "character_id": "rocbouquet", "gauge": 25, "source": "Levina EX2 2★"}
    assert check(_rocbouquet_plan(gains=[gain]), _roster(SAGA_TEAM))["valid"]


def test_support_allies_cannot_be_summoned_in_towers(check):
    plan = _yuna_plan(first_boost=0)
    plan.support_allies = ["Devout Cleric"]
    assert check(plan, _roster(CLERICS))["errors"] == [
        "Support allies can't be summoned here: Devout Cleric."
    ]


# Party and entry rules


def test_party_mistakes_are_named(check):
    team = {**SAGA_TEAM, 4: ("rikku", "solonn")}
    roster = _roster(team)
    del roster.characters["noel"]
    plan = _plan(team, [(1, "shana", "attack")])
    plan.members.pop(0)
    errors = check(plan, roster)["errors"]
    assert errors == [
        "A party has 8 units, this plan has 7.",
        "Unknown character 'solonn'. Did you mean 'solon'?",
        "noel is not in the saved roster.",
        "Column 1 needs 1 front-row unit, it has 0.",
        "shana appears in actions but isn't in the party.",
    ]


def test_tower_entry_rules(check):
    team = {**CLERICS, 2: ("noel", "promme")}
    errors = check(_plan(team, [], boss_id="tower-cleric-f5-ex2"), _roster(team))["errors"]
    assert "noel is a thief; only cleric units may enter." in errors
    assert "yan-long must be in the party to enter." in errors


def test_only_backsurge_lets_partners_act_together(check):
    both = _plan(SAGA_TEAM, [(1, "noel", "attack"), (1, "aviete", "attack")])
    assert "Turn 1, column 3: noel and aviete can't both act" in check(both)["errors"][0]

    backsurge = _plan(
        SAGA_TEAM,
        [(1, "noel", "attack"), (1, "aviete", "ultimate", {"backsurge": True})],
        members={"aviete": {"starting_gauge": 200}},
    )
    assert check(backsurge, _roster(SAGA_TEAM))["valid"]


# Loadouts, uses and conditions


def test_loadout_mistakes(check):
    members = {
        "noel": {"skills": ["Salamander Claw", "Salamander Claw", "Mega Flare", "4★"]},
        "rocbouquet": {"skills": ["5★"]},
    }
    actions = [(1, "noel", "skill", {"skill": "Lantern skill"}), (2, "noel", "skill")]
    errors = check(_plan(SAGA_TEAM, actions, members=members), _roster(SAGA_TEAM))["errors"]
    assert errors[0] == ("rocbouquet has several skills matching '5★': Call Lightning, 5★ 63 SP.")
    assert errors[1] == "noel has 'Salamander Claw' equipped twice."
    assert errors[2].startswith("noel has no battle skill 'Mega Flare'. It has: Initial 28 SP")
    assert errors[3:] == [
        "noel has 4 skills for 3 slots.",
        "Turn 1: noel uses 'Lantern skill', which isn't equipped.",
        "Turn 2: noel uses a skill without saying which.",
    ]


def test_awakening_2_has_a_fourth_slot(check):
    members = {"noel": {"skills": ["Salamander Claw", "1★", "4★", "Lantern skill"]}}
    plan = _plan(SAGA_TEAM, [], members=members)
    assert check(plan, _roster(SAGA_TEAM, noel={"awakening": 2}))["valid"]


def test_ex_conditions_and_uses(check):
    actions = [(turn, "noel", "ex") for turn in (2, 3, 4)]
    assert check(_plan(SAGA_TEAM, actions), _roster(SAGA_TEAM))["errors"] == [
        "Turn 4: noel uses its EX skill 3 times but has 2.",
        "Turn 2: noel can't use its EX yet. Condition: Turn 3 onwards.",
    ]


def test_ultimate_uses_grow_with_au_and_refunds(check):
    members = {"noel": {"starting_gauge": 200}}
    refill = {"turn": 4, "character_id": "noel", "gauge": 200, "source": "Levina EX2 2★"}
    actions = [(3, "noel", "ultimate"), (4, "noel", "ultimate")]
    plan = _plan(SAGA_TEAM, actions, members=members, gains=[refill])
    assert check(plan, _roster(SAGA_TEAM))["errors"] == [
        "Turn 4: noel uses its ultimate 2 times but has 1."
    ]
    assert check(plan, _roster(SAGA_TEAM, noel={"au": True}))["valid"]

    refund = {"turn": 4, "character_id": "noel", "ultimate_uses": 1, "source": "Rikku EX"}
    plan = _plan(SAGA_TEAM, actions, members=members, gains=[refill, refund])
    assert check(plan, _roster(SAGA_TEAM))["valid"]


# Honest limits


def test_what_cannot_be_read_is_reported(check):
    plan = _plan(SAGA_TEAM, [(3, "rikku", "ultimate"), (3, "levina-ex2", "ex")])
    with_roster = check(plan, _roster(SAGA_TEAM))
    assert with_roster["valid"]
    assert (
        "rikku: the gauge numbers of its ultimate aren't in the data."
        in (with_roster["not_checked"])
    )
    assert any("Damage, survival" in item for item in with_roster["not_checked"])

    without_roster = check(plan)
    assert "Ownership: no roster is saved." in without_roster["not_checked"]
    assert (
        "rikku: ultimate level is unknown, so gauge and uses aren't checked."
        in (without_roster["not_checked"])
    )


def test_critical_mechanics_need_an_answer(check):
    team = SAGA_TEAM
    plan = _plan(team, [], boss_id="140npc-twin-blades")
    warnings = check(plan, _roster(team))["warnings"]
    assert any(w.startswith("Critical mechanic without an answer: Turn 3 nuke") for w in warnings)

    plan.mechanic_answers = {"turn 3 nuke": "Shana EX on turn 2"}
    assert len(check(plan, _roster(team))["warnings"]) == len(warnings) - 1


@pytest.mark.parametrize(
    ("increase", "level", "expected"),
    [
        ("15%/BP→20%/BP→30%/BP→60%/BP", 20, (40, 30)),
        ("20%/BP→25%/BP→40%/BP 40%/BP→50%/BP→80%/BP", 10, (30, 25)),
        ("15%→20%/BP", 20, (40, 20)),
        ("??%/BP→??%/BP→60%/BP", 10, None),
    ],
)
def test_read_gauge(increase, level, expected):
    notes = f"Uses: 1→2 Initial Gauge: 20%→30%→40% Gauge Increase: {increase}; Overcharge:"
    assert read_gauge(notes, level, RULES["ultimate_gauge"]) == expected


def test_exact_skill_names_win_over_similar_ones(retrieval):
    skills = retrieval.get_character_by_id("largo").skills
    assert [s.name for s in find_skills(skills, "Fire Soulstone (XL)")] == ["Fire Soulstone (XL)"]
