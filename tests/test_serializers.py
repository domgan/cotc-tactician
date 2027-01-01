"""The MCP tools return the data we have, or leave it out on purpose."""

import pytest

from src.models import Boss
from src.serializers import boss_to_dict, character_to_dict

# Bookkeeping that doesn't help to plan a fight
LEFT_OUT = {"data_source", "display_name_jp", "last_updated"}


def _filled_fields(item) -> set[str]:
    return set(item.model_dump(exclude_none=True, exclude_defaults=True))


def test_get_boss_returns_every_field_with_data(service):
    for boss_id in service.list_boss_ids():
        boss: Boss = service.get_boss_by_id(boss_id)
        result = boss_to_dict(boss)
        assert _filled_fields(boss) - LEFT_OUT <= set(result), boss_id
        for enemy, returned in zip(boss.enemies, result.get("enemies", []), strict=True):
            assert _filled_fields(enemy) <= set(returned), boss_id


@pytest.mark.parametrize(
    ("field", "value"),
    [("enrage_turn", 15), ("provoke_immunity", True), ("critical_turns", [])],
)
def test_optional_boss_fields_appear_only_when_set(service, field, value):
    boss = service.get_boss_by_id("arena-tikilen").model_copy(update={field: value})
    assert boss_to_dict(boss).get(field) == (value or None)


def test_multi_enemy_fights_show_hp_and_speed_per_enemy(service):
    enemies = boss_to_dict(service.get_boss_by_id("140npc-twin-blades"))["enemies"]
    assert [(e["name"], e["hp"], e["speed"]) for e in enemies] == [
        ("Erhardt", 66_000_000, 687),
        ("Olberic", 88_000_000, 555),
    ]


def test_characters_include_level_120_stats(service):
    noel = service.get_character_by_id("noel")
    stats = character_to_dict(noel)["stats_lv120"]
    assert stats["speed"] == noel.speed_120
    assert stats["p_atk"] == noel.p_atk_120
