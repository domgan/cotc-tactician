"""Tests for enemy realms and soul slots, including the real soul_weapons.yaml."""

from pathlib import Path

import pytest

from src.data_loader import DataLoader
from src.models import Boss, ContentType, Difficulty
from src.soul_weapons import enemy_realm, soul_setup
from src.team_guide import load_reference

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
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
    "choosing": "Compare",
    "series": {
        "thorned": {"realm": "hell", "best_for": "Damage"},
        "fortune": {"realm": "living", "best_for": "Anything"},
    },
}


@pytest.fixture(scope="module")
def reference() -> dict:
    return load_reference(DATA_DIR, "soul_weapons")


def _boss(**overrides) -> Boss:
    fields = {
        "id": "x",
        "display_name": "X",
        "content_type": ContentType.ADVERSARY_LOG,
        "difficulty": Difficulty.HARD,
    }
    return Boss(**{**fields, **overrides})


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


def test_enemy_realm_lists_only_its_own_series():
    assert enemy_realm(_boss(id="devil"), SOUL_WEAPONS)["series"] == {"thorned": "Damage"}


def test_every_soul_weapon_has_slots_of_its_own_realm(reference):
    weapons = DataLoader(DATA_DIR).load_weapons()
    setups = {w.id: soul_setup(w, reference) for w in weapons if w.soul_series}
    assert len(setups) == 80
    for weapon in weapons:
        if weapon.soul_series:
            setup = setups[weapon.id]
            assert setup["realm"] == weapon.soul_series.value, weapon.id
            assert max(setup["slots"]) <= weapon.best_tier.tier, weapon.id
    assert setups["thorned-hellblade"]["slots"][1] == ["sun-silver", "sun-gold"]
    assert soul_setup(next(w for w in weapons if not w.soul_series), reference) is None


def test_slots_use_known_shapes_and_grow_with_upgrades(reference):
    for name, series in reference["series"].items():
        counts = [len(slots) for _, slots in sorted(series["slots"].items())]
        assert counts == sorted(counts) and counts[-1] == 4, name
        assert len(series["activation_bonuses"]) == 4, name
        for slot in (s for slots in series["slots"].values() for s in slots):
            shape, rank = slot.split("-")
            assert shape in reference["souls"]["shapes"], slot
            assert rank in ("bronze", "silver", "gold", "rainbow"), slot


def test_stated_hell_damage_matches_the_slots(reference):
    best_sun_roll = {"sun-silver": 16, "sun-gold": 20, "sun-rainbow": 30}
    tier_three_bonus = 30
    for name, series in reference["series"].items():
        if series["realm"] == "hell":
            souls = sum(best_sun_roll.get(slot, 0) for slot in series["slots"][3])
            assert series["max_hell_damage"] == tier_three_bonus + souls, name


def test_stated_fortune_maximum_matches_the_catalogue(reference):
    weapons = DataLoader(DATA_DIR).load_weapons()
    sword = next(w for w in weapons if w.id == "sword-of-fortune")
    souls_and_bonus = 300 + 150 + 150 + 20
    assert reference["fortune"]["attack_target"]["maximum"] == {
        f"tier_{t.tier}": t.stats["p_atk"] + souls_and_bonus for t in sword.tiers
    }


def test_fortune_examples_are_real_characters(reference):
    known = {c.id for c in DataLoader(DATA_DIR).load_characters()}
    examples = {i for build in reference["fortune"]["builds"] for i in build.get("examples", {})}
    assert examples and examples <= known
