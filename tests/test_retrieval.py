"""Tests for RetrievalService weakness matching helpers."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models import (
    Boss,
    Character,
    ContentType,
    Difficulty,
    Element,
    Enemy,
    ExRank,
    InvestmentLevel,
    Job,
    Passive,
    PassiveCategory,
    Role,
    Skill,
    SkillCategory,
    SkillTarget,
    SkillType,
    SoulSeries,
    StrategyType,
    Team,
    TeamRole,
    TeamSlot,
    Weaknesses,
    Weapon,
    WeaponTier,
    WeaponType,
)
from src.retrieval import (
    RetrievalService,
    _character_covers_weakness,
    _normalize_role,
    _normalize_weakness,
    tier_score,
)
from src.vector_store import VectorStore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class _FakeEmbedding:
    def __call__(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * 8 for _ in texts]


def _char(
    char_id: str, display_name: str, coverage: list[str], roles: list[Role] | None = None
) -> Character:
    return Character(
        id=char_id,
        display_name=display_name,
        rarity=5,
        job=Job.HUNTER,
        weakness_coverage=coverage,
        roles=roles or [],
    )


def _service(characters: list[Character]) -> RetrievalService:
    service = RetrievalService(
        DATA_DIR,
        vector_store=VectorStore(embedding_function=_FakeEmbedding()),
    )
    service._characters_cache = {c.id: c for c in characters}
    service._indexed = True
    return service


def test_normalize_weakness():
    assert _normalize_weakness(" Bow ") == "bow"
    assert _normalize_weakness("Light") == "light"


def test_character_covers_weakness_case_insensitive():
    char = _char("scarecrow", "Scarecrow", ["bow", "dark"])
    assert _character_covers_weakness(char, "Bow")
    assert _character_covers_weakness(char, "bow")
    assert not _character_covers_weakness(char, "light")


def test_get_boss_weaknesses_from_boss_level():
    boss = Boss(
        id="test-boss",
        display_name="Test Boss",
        content_type=ContentType.ARENA,
        difficulty=Difficulty.HARD,
        weaknesses=Weaknesses(elements=[Element.LIGHT], weapons=[WeaponType.BOW]),
    )
    service = _service([])
    assert service.get_boss_weaknesses(boss) == ["light", "bow"]


def test_get_boss_weaknesses_from_main_enemy():
    boss = Boss(
        id="arena-tikilen",
        display_name="Tikilen",
        content_type=ContentType.ARENA,
        difficulty=Difficulty.EXTREME,
        enemies=[
            Enemy(
                name="Tikilen",
                is_main_target=True,
                weaknesses=Weaknesses(
                    elements=[Element.LIGHT],
                    weapons=[WeaponType.BOW, WeaponType.FAN],
                ),
            )
        ],
    )
    service = _service([])
    assert service.get_boss_weaknesses(boss) == ["light", "bow", "fan"]


def test_find_characters_by_weakness_global_pool():
    chars = [
        _char("scarecrow", "Scarecrow", ["bow", "dark"]),
        _char("solon", "Solon", ["fire", "polearm", "tome"]),
        _char("fiore-ex", "Fiore EX", ["fan"]),
    ]
    service = _service(chars)

    bow_chars = service.find_characters_by_weakness("bow")
    assert [c.id for c in bow_chars] == ["scarecrow"]


def test_find_characters_by_weakness_strict_roster():
    chars = [
        _char("scarecrow", "Scarecrow", ["bow", "dark"]),
        _char("solon", "Solon", ["fire", "polearm", "tome"]),
        _char("rinyuu-ex", "Rinyuu EX", ["axe", "fire", "ice", "light"]),
        _char("fiore-ex", "Fiore EX", ["fan"]),
    ]
    service = _service(chars)
    roster = ["solon", "scarecrow", "fiore-ex", "viola"]

    assert [c.id for c in service.find_characters_by_weakness("bow", character_ids=roster)] == [
        "scarecrow"
    ]
    assert service.find_characters_by_weakness("light", character_ids=roster) == []


def test_find_characters_by_weakness_roster_does_not_fallback_to_global():
    chars = [
        _char("scarecrow", "Scarecrow", ["bow", "dark"]),
        _char("ophilia", "Ophilia", ["light", "staff"]),
    ]
    service = _service(chars)
    roster = ["scarecrow"]

    light_matches = service.find_characters_by_weakness("light", character_ids=roster)
    assert light_matches == []


def test_find_characters_by_weakness_case_insensitive_query():
    char = _char("scarecrow", "Scarecrow", ["bow"])
    service = _service([char])
    assert service.find_characters_by_weakness("Bow")[0].id == "scarecrow"


def test_find_characters_by_weakness_respects_limit():
    chars = [
        _char("a-hunter", "A Hunter", ["bow"]),
        _char("b-hunter", "B Hunter", ["bow"]),
        _char("c-hunter", "C Hunter", ["bow"]),
    ]
    service = _service(chars)
    assert len(service.find_characters_by_weakness("bow", limit=2)) == 2


def test_normalize_role():
    assert _normalize_role("DPS") == Role.DPS
    assert _normalize_role(" Debuffer ") == Role.DEBUFFER
    assert _normalize_role("not-a-role") is None


def test_find_characters_by_role_exact():
    chars = [
        _char("signa", "Signa", ["fan"], roles=[Role.DEBUFFER, Role.BREAKER]),
        _char("viola", "Viola", ["dagger"], roles=[Role.DEBUFFER]),
        _char("solon", "Solon", ["fire"], roles=[Role.DPS]),
    ]
    service = _service(chars)

    debuffers = service.find_characters_by_role_exact("debuffer")
    assert {c.id for c in debuffers} == {"signa", "viola"}
    assert service.find_characters_by_role_exact("invalid") == []


def test_find_characters_by_role_exact_normalization():
    chars = [_char("signa", "Signa", ["fan"], roles=[Role.DEBUFFER])]
    service = _service(chars)
    assert service.find_characters_by_role_exact("DEBUFFER")[0].id == "signa"
    assert service.find_characters_by_role_exact("garbage") == []


def test_find_characters_by_role_exact_roster_strict():
    chars = [
        _char("signa", "Signa", ["fan"], roles=[Role.DEBUFFER]),
        _char("viola", "Viola", ["dagger"], roles=[Role.DEBUFFER]),
    ]
    service = _service(chars)
    roster = ["solon"]

    assert service.find_characters_by_role_exact("debuffer", character_ids=roster) == []


def test_list_boss_ids_and_character_ids():
    service = RetrievalService(
        DATA_DIR,
        vector_store=VectorStore(embedding_function=_FakeEmbedding()),
    )
    service._bosses_cache = {
        "b-boss": Boss(
            id="b-boss",
            display_name="B Boss",
            content_type=ContentType.ARENA,
            difficulty=Difficulty.HARD,
        ),
        "a-boss": Boss(
            id="a-boss",
            display_name="A Boss",
            content_type=ContentType.ARENA,
            difficulty=Difficulty.HARD,
        ),
    }
    service._characters_cache = {
        "z-char": _char("z-char", "Z Char", []),
        "a-char": _char("a-char", "A Char", []),
    }
    service._indexed = True

    assert service.list_boss_ids() == ["a-boss", "b-boss"]
    assert service.list_character_ids() == ["a-char", "z-char"]


def test_weakness_matches_rank_by_jp_tier_score():
    weak = _char("a-weak", "A Weak", ["bow"])
    weak.jp_tier = "F | 8.0"
    strong = _char("z-strong", "Z Strong", ["bow"])
    strong.jp_tier = "S+ | 9.9"
    unrated = _char("m-unrated", "M Unrated", ["bow"])
    service = _service([weak, strong, unrated])

    assert [c.id for c in service.find_characters_by_weakness("bow")] == [
        "z-strong",
        "a-weak",
        "m-unrated",
    ]
    assert tier_score(strong) == 9.9
    assert tier_score(unrated) == 0.0


def _kit_char(char_id: str, effects: list[str], passive: str) -> Character:
    char = _char(char_id, char_id.title(), [])
    char.skills = [
        Skill(
            skill_category=SkillCategory.ACTIVE,
            unlock_tier="2★",
            sp_cost=60,
            skill_type=SkillType.DEBUFF,
            target=SkillTarget.AOE,
            effects=effects,
        )
    ]
    char.passives = [Passive(passive_category=PassiveCategory.TP, effect=passive)]
    return char


def test_search_kit_effects_returns_only_matching_sentences():
    rocbouquet = _kit_char(
        "rocbouquet",
        [
            "Deal Elem. Wind damage to All Foes.",
            "Also lower their Phys. Def. and Elem. Def. by 15%.",
        ],
        "Raise Damage Limit of All Allies by 15,000.",
    )
    other = _kit_char("other", ["Deal Phys. Sword damage."], "Raise own Fire Res. by 10%.")
    service = _service([rocbouquet, other])

    results = service.search_kit_effects([r"lower.*Elem\. Def"])
    assert [(c.id, m) for c, m in results] == [
        (
            "rocbouquet",
            [
                {
                    "source": "active",
                    "unlock_tier": "2★",
                    "sp_cost": 60,
                    "matched": ["Also lower their Phys. Def. and Elem. Def. by 15%."],
                }
            ],
        )
    ]


def test_search_kit_effects_sources_match_all_and_roster():
    rocbouquet = _kit_char(
        "rocbouquet",
        ["Also lower their Phys. Def. by 15%."],
        "Raise Damage Limit of All Allies by 15,000.",
    )
    service = _service([rocbouquet])

    assert service.search_kit_effects(["damage limit"], sources=["active"]) == []
    assert (
        service.search_kit_effects(["damage limit"], sources=["passive"])[0][0].id == "rocbouquet"
    )
    assert service.search_kit_effects(["lower", "Damage Limit"], match_all=True) == []
    assert service.search_kit_effects(["Phys. Def"], character_ids=["someone-else"]) == []
    assert service.search_kit_effects(["(unclosed"]) == []


def _team(team_id: str, boss_id: str | None, applies_to=(), ex_rank=None) -> Team:
    return Team(
        id=team_id,
        name=team_id,
        boss_id=boss_id,
        applies_to=list(applies_to),
        target_ex_rank=ex_rank,
        strategy_type=StrategyType.BURST,
        investment_level=InvestmentLevel.MEDIUM,
        front_line=[],
        why_it_works="test",
        key_synergies=[],
    )


def test_planning_teams_include_matching_universal_teams_after_boss_teams():
    boss = Boss(
        id="adversary-x-ex3",
        display_name="X EX3",
        content_type=ContentType.ADVERSARY_LOG,
        difficulty=Difficulty.EXTREME,
        ex_rank=ExRank.EX3,
    )
    service = _service([])
    service._bosses_cache = {boss.id: boss}
    service._teams_cache = {
        t.id: t
        for t in [
            _team("universal-ex1", None, [ContentType.ADVERSARY_LOG], ExRank.EX1),
            _team("universal-ex3", None, [ContentType.ADVERSARY_LOG], ExRank.EX3),
            _team("arena-only", None, [ContentType.ARENA]),
            _team("specific", boss.id),
            _team("other-boss", "someone-else"),
        ]
    }

    assert [t.id for t in service.get_teams_for_planning(boss)] == [
        "specific",
        "universal-ex3",
        "universal-ex1",
    ]


def test_job_tower_limits_characters_and_universal_teams():
    warrior = _char("warrior-a", "Warrior", ["sword"]).model_copy(update={"job": Job.WARRIOR})
    thief = _char("thief-a", "Thief", ["sword"]).model_copy(update={"job": Job.THIEF})
    boss = Boss(
        id="tower-warrior",
        display_name="Tower",
        content_type=ContentType.TOWER,
        difficulty=Difficulty.EXTREME,
        allowed_jobs=[Job.WARRIOR],
    )

    def slot(character_id: str) -> TeamSlot:
        return TeamSlot(
            position=1,
            character_id=character_id,
            role_in_team=TeamRole.PRIMARY_DPS,
            is_required=True,
        )

    service = _service([warrior, thief])
    teams = [
        _team("warriors", None, [ContentType.TOWER]).model_copy(
            update={"front_line": [slot("warrior-a")]}
        ),
        _team("mixed", None, [ContentType.TOWER]).model_copy(
            update={"front_line": [slot("warrior-a"), slot("thief-a")]}
        ),
    ]
    service._teams_cache = {t.id: t for t in teams}

    assert service.eligible_character_ids(boss) == ["warrior-a"]
    assert service.eligible_character_ids(boss, ["thief-a"]) == []
    assert [t.id for t in service.get_universal_teams(boss)] == ["warriors"]

    open_boss = boss.model_copy(update={"allowed_jobs": []})
    assert service.eligible_character_ids(open_boss, None) is None
    assert len(service.get_universal_teams(open_boss)) == 2


def test_team_requires_boss_or_scope():
    with pytest.raises(ValidationError):
        _team("nowhere", None)


def test_initialize_reloads_when_data_changes(tmp_path):
    for sub in ("characters", "bosses", "teams"):
        (tmp_path / sub).mkdir()
    char_file = tmp_path / "characters" / "alpha.yaml"
    char_file.write_text(
        "id: alpha\ndisplay_name: Alpha\nrarity: 5\njob: hunter\n", encoding="utf-8"
    )
    store = VectorStore(embedding_function=_FakeEmbedding())
    service = RetrievalService(tmp_path, vector_store=store)

    service.initialize()
    assert service.list_character_ids() == ["alpha"]

    (tmp_path / "characters" / "beta.yaml").write_text(
        "id: beta\ndisplay_name: Beta\nrarity: 5\njob: cleric\n", encoding="utf-8"
    )
    char_file.unlink()
    service.initialize()

    assert service.list_character_ids() == ["beta"]
    assert store.get_collection_stats()["characters"] == 1


def _weapon(name: str, factor: int, p_atk: int, e_atk: int, effect: str | None = None, **fields):
    def tier(number: int, factor: int, effect: str | None) -> WeaponTier:
        stats = {"p_atk": p_atk, "e_atk": e_atk}
        return WeaponTier(
            tier=number, level=1, grade=1.0, grade_factor=factor, stats=stats, effect=effect
        )

    return Weapon(
        id=name.lower().replace(" ", "-").replace("+", "-plus"),
        name=name,
        type=fields.pop("type", WeaponType.TOME),
        # The first tier is bad on purpose: only the highest one may count
        tiers=[tier(1, 1, None), tier(2, factor, effect)],
        **fields,
    )


@pytest.fixture
def armory() -> RetrievalService:
    both = "Raise damage dealt against hellfiends and hallowfoes by 30%."
    hallow = "Raise damage dealt against hallowfoes by 40%."
    service = _service([])
    weapons = [
        _weapon("Old Tome", 100, 900, 900),
        _weapon("Fine Tome", 290, 700, 300),
        _weapon("Arcane Tome", 290, 0, 711),
        _weapon("A Hell Tome", 290, 300, 600, both, soul_series=SoulSeries.HELL),
        _weapon("Z Hallow Tome", 290, 300, 600, hallow, soul_series=SoulSeries.HALLOW),
        _weapon("Stamp Sword", 50, 10, 10, type=WeaponType.SWORD),
        _weapon("Stamp Sword+", 60, 20, 20, type=WeaponType.SWORD, aliases=["Better Stamp"]),
    ]
    service._weapons_cache = {w.id: w for w in weapons}
    return service


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        # Grade first, then the requested attack
        (
            {"weapon_type": "tome", "attack": "e_atk"},
            ["Arcane Tome", "A Hell Tome", "Z Hallow Tome", "Fine Tome", "Old Tome"],
        ),
        ({"weapon_type": "tome"}, ["Arcane Tome", "Fine Tome"]),
        # The Arena ignores grade
        ({"weapon_type": "tome", "attack": "e_atk", "arena": True}, ["Old Tome", "Arcane Tome"]),
        ({"strong_against": SoulSeries.HELL}, ["A Hell Tome"]),
        # Tier IV Hell weapons also count, after the ones made for hallowfoes
        ({"strong_against": SoulSeries.HALLOW}, ["Z Hallow Tome", "A Hell Tome"]),
        ({"strong_against": SoulSeries.LIVING}, []),
        ({"terms": ["40%"]}, ["Z Hallow Tome"]),
    ],
)
def test_search_weapons_ranking_and_filters(armory, filters, expected):
    found = [w.name for w in armory.search_weapons(**filters)]
    assert found[: len(expected)] == expected
    if not expected:
        assert found == []


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Fine Tome II", ["Fine Tome"]),
        ("stamp sword+", ["Stamp Sword+"]),
        ("Stamp Sword", ["Stamp Sword"]),
        ("better stamp", ["Stamp Sword+"]),
        ("Stamp", ["Stamp Sword", "Stamp Sword+"]),
        ("Excalibur", []),
    ],
)
def test_find_weapons(armory, query, expected):
    assert [w.name for w in armory.find_weapons(query)] == expected
