"""Cross-file integrity checks over the real data/ directory."""

import re
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

from src.data_loader import DataLoader
from src.models import Character, SkillCategory
from src.team_guide import load_reference

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from import_skills_from_markdown import split_sentences  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
AGENT_CURATED = "Kit-derived (agent"
STAT_PATTERNS = [
    ("atk", r"Atk"),
    ("def", r"Def"),
    ("res", r"Res"),
    ("damage", r"damage"),
    ("potency", r"potency"),
    ("crit", r"Crit|critical"),
]


@pytest.fixture(scope="module")
def data():
    characters, bosses, teams = DataLoader(DATA_DIR).load_all()
    return {c.id: c for c in characters}, {b.id: b for b in bosses}, {t.id: t for t in teams}


def _data_files(kind: str) -> list[Path]:
    return [p for p in (DATA_DIR / kind).glob("*.yaml") if not p.name.startswith("_")]


@pytest.mark.parametrize("kind", ["characters", "bosses", "teams"])
def test_every_file_loads_and_id_matches_filename(data, kind):
    loaded = dict(zip(["characters", "bosses", "teams"], data, strict=True))[kind]
    assert sorted(loaded) == sorted(p.stem for p in _data_files(kind))


def test_team_bosses_exist(data):
    _, bosses, teams = data
    missing = {t.id: t.boss_id for t in teams.values() if t.boss_id and t.boss_id not in bosses}
    assert not missing


def test_every_kit_has_an_ex_skill(data):
    characters, _, _ = data
    missing = [
        c.id
        for c in characters.values()
        if c.skills and not any(s.skill_category == SkillCategory.EX for s in c.skills)
    ]
    assert missing == [], "run: scripts/import_character_index.py missing-ex"


def test_boss_entry_rules_are_possible(data):
    """Characters a boss requires must exist and have a job the boss allows."""
    characters, bosses, _ = data
    problems = [
        (b.id, cid)
        for b in bosses.values()
        for cid in b.required_character_ids
        if cid not in characters or (b.allowed_jobs and characters[cid].job not in b.allowed_jobs)
    ]
    assert not problems


def test_team_character_refs_exist_or_are_declared_unresolved(data):
    characters, _, teams = data
    problems = {}
    for team in teams.values():
        unknown = set(team.character_ids()) - set(characters) - set(team.unresolved_character_ids)
        stale = set(team.unresolved_character_ids) & set(characters)
        if unknown or stale:
            problems[team.id] = {"unknown": sorted(unknown), "now_resolvable": sorted(stale)}
    assert not problems


def _kit_sentences(char: Character) -> list[str]:
    texts = []
    for skill in char.skills:
        texts += [
            *skill.effects,
            *skill.upgrades,
            skill.limit_break_upgrade or "",
            skill.notes or "",
        ]
    for passive in char.passives:
        texts += [passive.effect, *passive.upgrades, passive.limit_break_upgrade or ""]
    if char.a4_accessory:
        texts.append(char.a4_accessory.passive_effect)
    return [s for text in texts if text for s in split_sentences(text)]


def _supported(entry_type: str, value: int, sentences: list[str], debuff: bool) -> bool:
    stat = next((rx for key, rx in STAT_PATTERNS if key in entry_type), None)
    verb = r"lower|down|reduce|inflict" if debuff else r"raise|up|grant|impart|increase|augment"
    return any(
        re.search(rf"(?<!\d){value}%", s)
        and (stat is None or re.search(stat, s, re.IGNORECASE))
        and re.search(verb, s, re.IGNORECASE)
        for s in sentences
    )


def test_agent_curated_categories_are_backed_by_kit_text(data):
    characters, _, _ = data
    unsupported = []
    for char in characters.values():
        if AGENT_CURATED not in (char.role_notes or ""):
            continue
        sentences = _kit_sentences(char)
        for debuff, categories in ((False, char.buff_categories), (True, char.debuff_categories)):
            if categories is None:
                continue
            for bucket, entries in categories.model_dump().items():
                for entry in entries:
                    if not _supported(entry["type"], entry["value"], sentences, debuff):
                        unsupported.append((char.id, bucket, entry["type"], entry["value"]))
    assert not unsupported


def test_tank_type_implies_tank_role(data):
    characters, _, _ = data
    mismatched = [
        c.id
        for c in characters.values()
        if c.tank_type and c.tank_type.value != "none" and "tank" not in {r.value for r in c.roles}
    ]
    assert not mismatched


def test_boss_weaknesses_have_a_source(data):
    """The 'Adversary Log New' stats sheet has no weaknesses, so it can't be their only source."""
    _, bosses, _ = data
    sheet_only = [
        b.id
        for b in bosses.values()
        if b.weaknesses
        and (b.weaknesses.weapons or b.weaknesses.elements)
        and "Adversary Log New" in (b.data_source or "")
        and "http" not in b.data_source
    ]
    assert not sheet_only


def test_keeper_picks_exist(data):
    """Keeper IDs are unique, and team picks and alternatives exist."""
    _, _, teams = data
    ids = [k.id for k in DataLoader(DATA_DIR).load_keepers()]
    assert ids and len(ids) == len(set(ids))

    unknown = [
        (team.id, slot.character_id, keeper_id)
        for team in teams.values()
        for slot in [*team.front_line, *team.back_line]
        for pick in slot.keepers
        for keeper_id in [pick.keeper_id, *pick.alternatives]
        if keeper_id not in ids
    ]
    assert not unknown


def test_weapon_picks_exist_and_fit_the_character(data):
    """Team weapons and alternatives exist and have the weapon type of the character's job."""
    characters, _, teams = data
    weapons = {w.id: w for w in DataLoader(DATA_DIR).load_weapons()}
    jobs = yaml.safe_load((DATA_DIR / "reference" / "jobs.yaml").read_text(encoding="utf-8"))
    type_of_job = {job["id"]: job["primary_weapon"] for job in jobs["jobs"]}

    problems = [
        (team.id, slot.character_id, weapon_id)
        for team in teams.values()
        for slot in [*team.front_line, *team.back_line]
        for pick in slot.weapons
        for weapon_id in [pick.weapon_id, *pick.alternatives]
        if weapon_id not in weapons
        or weapons[weapon_id].type.value != type_of_job[characters[slot.character_id].job.value]
    ]
    assert not problems


def test_weapon_catalogue_is_complete():
    """Loading skips invalid entries, so compare with the raw file."""
    raw = yaml.safe_load((DATA_DIR / "weapons" / "catalog.yaml").read_text(encoding="utf-8"))
    weapons = DataLoader(DATA_DIR).load_weapons()
    assert [w.id for w in weapons] == sorted({w["id"] for w in raw["weapons"]})
    # The wiki lists the same 80 soul weapons
    assert Counter(w.soul_series.value for w in weapons if w.soul_series) == {
        "hell": 48,
        "hallow": 16,
        "living": 16,
    }


def test_enemy_realms_name_real_bosses_once(data):
    _, bosses, _ = data
    realms = load_reference(DATA_DIR, "soul_weapons")["realms"]
    listed = [i for realm in realms.values() for group in realm["bosses"] for i in group["ids"]]
    known = set(bosses) | {b.base_boss_id for b in bosses.values()}
    assert not [boss_id for boss_id in listed if boss_id not in known]
    assert len(listed) == len(set(listed))


def test_accessories_integrity(data):
    """Accessory IDs are unique, A4 owners exist, and team picks/alternatives exist."""
    characters, _, teams = data
    accessories = DataLoader(DATA_DIR).load_accessories()
    assert accessories, "Expected non-empty accessory catalogue"

    ids = [a.id for a in accessories]
    assert len(ids) == len(set(ids)), "Duplicate accessory IDs in catalog.yaml"
    acc_ids = set(ids)

    missing_owners = [
        (a.id, a.owner_character_id)
        for a in accessories
        if a.owner_character_id and a.owner_character_id not in characters
    ]
    assert not missing_owners

    bad_team_picks = []
    for team in teams.values():
        for slot in [*team.front_line, *team.back_line]:
            for pick in slot.accessories:
                if pick.accessory_id not in acc_ids:
                    bad_team_picks.append((team.id, slot.character_id, pick.accessory_id))
                for alt in pick.alternatives:
                    if alt not in acc_ids:
                        bad_team_picks.append((team.id, slot.character_id, f"alt:{alt}"))
    assert not bad_team_picks
