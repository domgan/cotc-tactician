"""Which enemies soul weapons fit and how their souls are set up (soul_weapons.yaml)."""

from .models import Boss, Weapon


def enemy_realm(boss: Boss, soul_weapons: dict) -> dict:
    """
    Whether the boss counts as a Hell, Hallow or living-world enemy, and what to equip.

    EX versions follow their base boss. A boss without a source gets the rules for judging it.
    """
    boss_ids = {boss.id, boss.base_boss_id}
    realms = soul_weapons["realms"]
    by_boss = (
        (realm, group["source"])
        for realm, data in realms.items()
        for group in data["bosses"]
        if boss_ids & set(group["ids"])
    )
    by_content = (
        (realm, data["content_types"]["source"])
        for realm, data in realms.items()
        if boss.content_type.value in data.get("content_types", {}).get("ids", [])
    )
    realm, source = next(by_boss, None) or next(by_content, (None, None))
    if realm is None:
        return {"realm": None, **soul_weapons["unknown_enemy"]}
    return {
        "realm": realm,
        "source": source,
        "weapons": realms[realm]["weapons"],
        "search": f'search_weapons(strong_against="{realm}", weapon_type=...)',
        "series": {
            name: series["best_for"]
            for name, series in soul_weapons["series"].items()
            if series["realm"] == realm
        },
        "choosing": soul_weapons["choosing"],
    }


def soul_setup(weapon: Weapon, soul_weapons: dict) -> dict | None:
    """Slots and activation bonuses of a soul weapon's series; None for other weapons."""
    if weapon.soul_series is None:
        return None
    # Every soul weapon carries its series in its name: "Thorned Hellrod", "Staff of Fortune"
    words = weapon.name.lower().split()
    name = next(name for name in soul_weapons["series"] if name in words)
    return {"series": name, **soul_weapons["series"][name]}
