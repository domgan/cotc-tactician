"""
Checks a battle plan against the rules that can be checked from data.

It finds plans that can't be played (not enough BP, an ultimate that isn't charged, a skill the
unit doesn't have). It doesn't judge damage or survival. Whatever it can't read from the data is
reported as not checked, never as correct.
"""

import re
from collections import Counter, defaultdict
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from .models import Boss, Character, ContentType, PlayerRoster, Skill, SkillCategory, ThreatLevel
from .retrieval import RetrievalService
from .roster import battle_skill_slot_count, validate_character_ids_strict
from .text_search import normalize_name

COLUMNS = (1, 2, 3, 4)
NEVER_CHECKED = (
    "Damage, survival, turn order, SP, cooldowns and who is alive. Check these yourself."
)


class Row(str, Enum):
    FRONT = "front"
    BACK = "back"


class ActionKind(str, Enum):
    SKILL = "skill"
    EX = "ex"
    ULTIMATE = "ultimate"
    ATTACK = "attack"
    LATENT = "latent"  # Latent Power, including a skill it unlocks for that turn
    OTHER = "other"  # Defend, keeper only, or no action


class PlanMember(BaseModel):
    """One of the eight units. Partners share a column."""

    character_id: str
    column: int = Field(ge=1, le=4)
    row: Row = Field(description="Row at the start of the fight")
    skills: list[str] = Field(
        description='Equipped battle skills: the name, or tier and SP for unnamed ones ("5★ 118 SP")'
    )
    starting_bp: int | None = Field(None, description="BP on turn 1, only if the fight changes it")
    starting_gauge: int = Field(
        0, description="Extra gauge % at the start, from a passive or accessory"
    )
    awakening: int | None = Field(None, description="Only without a saved roster")
    au: bool | None = Field(None, description="Only without a saved roster")
    ult_level: int | None = Field(None, description="Only without a saved roster")


class PlanAction(BaseModel):
    """What one unit does on one turn."""

    turn: int = Field(ge=1)
    character_id: str
    kind: ActionKind
    skill: str | None = Field(None, description="Required for kind=skill, as written in skills")
    boost: int = Field(
        0, ge=0, le=5, description="BP spent; 3 = Max Boost, more only for skills that say so"
    )
    backsurge: bool = Field(False, description="Ultimate at 200% while the partner also acts")


class PlanGain(BaseModel):
    """Something a skill, passive or keeper gives a unit, usable from that turn on."""

    turn: int = Field(ge=1)
    character_id: str
    bp: int = 0
    gauge: int = 0
    ultimate_uses: int = 0
    ex_uses: int = 0
    source: str = Field(description="Which skill or passive gives it")


class BattlePlan(BaseModel):
    """A team with loadouts and actions per turn."""

    boss_id: str
    members: list[PlanMember]
    actions: list[PlanAction]
    gains: list[PlanGain] = Field(default_factory=list)
    support_allies: list[str] = Field(default_factory=list)
    mechanic_answers: dict[str, str] = Field(
        default_factory=dict, description="Boss mechanic name: how the plan deals with it"
    )


class _Investment(BaseModel):
    awakening: int
    au: bool
    ult_level: int


class _Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.not_checked: list[str] = []

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid": not self.errors,
            "errors": self.errors,
            "warnings": self.warnings,
            "not_checked": [*dict.fromkeys(self.not_checked), NEVER_CHECKED],
        }


def check_plan(
    plan: BattlePlan, retrieval: RetrievalService, roster: PlayerRoster | None, rules: dict
) -> dict[str, Any]:
    """
    Errors, warnings and unchecked parts of a battle plan.

    rules is data/reference/boost_rules.yaml.
    """
    report = _Report()
    boss = retrieval.get_boss_by_id(plan.boss_id)
    if boss is None:
        report.errors.append(f"Boss '{plan.boss_id}' not found.")

    kits = _check_members(plan, retrieval, roster, report)
    if boss:
        _check_boss_rules(plan, boss, kits, rules, report)
    _check_columns(plan, report)

    for member in plan.members:
        if kit := kits.get(member.character_id):
            _UnitCheck(plan, member, kit, _investment(member, roster), rules, report).run()
    return report.as_dict()


def _investment(member: PlanMember, roster: PlayerRoster | None) -> _Investment | None:
    """The roster entry, or what the plan states for a player without a roster."""
    if roster and (entry := roster.characters.get(member.character_id)):
        return _Investment(**entry.model_dump())
    if member.ult_level is None and member.awakening is None:
        return None
    return _Investment(
        awakening=member.awakening or 0, au=bool(member.au), ult_level=member.ult_level or 0
    )


def _check_members(
    plan: BattlePlan, retrieval: RetrievalService, roster: PlayerRoster | None, report: _Report
) -> dict[str, Character]:
    """Check who is in the party. Returns the kits of the units that exist."""
    ids = [m.character_id for m in plan.members]
    if len(ids) != 8:
        report.errors.append(f"A party has 8 units, this plan has {len(ids)}.")
    for character_id, count in Counter(ids).items():
        if count > 1:
            report.errors.append(f"{character_id} is in the party {count} times.")

    _, unknown = validate_character_ids_strict(
        list(dict.fromkeys(ids)), set(retrieval.list_character_ids())
    )
    report.errors.extend(unknown)
    kits = {cid: kit for cid in ids if (kit := retrieval.get_character_by_id(cid))}

    if roster and roster.characters:
        for character_id in kits:
            if character_id not in roster.characters:
                report.errors.append(f"{character_id} is not in the saved roster.")
    else:
        report.not_checked.append("Ownership: no roster is saved.")

    places = Counter((m.column, m.row) for m in plan.members)
    for column in COLUMNS:
        for row in Row:
            if places[column, row] != 1:
                report.errors.append(
                    f"Column {column} needs 1 {row.value}-row unit, it has {places[column, row]}."
                )

    for name, used in (("actions", plan.actions), ("gains", plan.gains)):
        for character_id in sorted({x.character_id for x in used} - set(ids)):
            report.errors.append(f"{character_id} appears in {name} but isn't in the party.")
    return kits


def _check_boss_rules(
    plan: BattlePlan, boss: Boss, kits: dict[str, Character], rules: dict, report: _Report
) -> None:
    if boss.allowed_jobs:
        allowed = "/".join(job.value for job in boss.allowed_jobs)
        for character_id, kit in kits.items():
            if kit.job not in boss.allowed_jobs:
                report.errors.append(
                    f"{character_id} is a {kit.job.value}; only {allowed} units may enter."
                )
    for character_id in boss.required_character_ids:
        if character_id not in kits:
            report.errors.append(f"{character_id} must be in the party to enter.")

    no_allies_in = {ContentType(value) for value in rules["support_allies"]["not_allowed_in"]}
    if plan.support_allies and boss.content_type in no_allies_in:
        report.errors.append(
            f"Support allies can't be summoned here: {', '.join(plan.support_allies)}."
        )

    answered = {normalize_name(name) for name in plan.mechanic_answers}
    for mechanic in boss.mechanics:
        if (
            mechanic.threat_level == ThreatLevel.CRITICAL
            and normalize_name(mechanic.name) not in answered
        ):
            report.warnings.append(
                f"Critical mechanic without an answer: {mechanic.name}. "
                f"{' '.join(mechanic.counter_strategy.split())}"
            )
    if not boss.mechanics:
        report.not_checked.append("Boss mechanics: none are recorded for this boss.")


def _check_columns(plan: BattlePlan, report: _Report) -> None:
    """One unit acts per column and turn. A Backsurge doesn't use the column's action."""
    column_of = {m.character_id: m.column for m in plan.members}
    acting: dict[tuple[int, int], list[PlanAction]] = defaultdict(list)
    for action in plan.actions:
        if column := column_of.get(action.character_id):
            acting[action.turn, column].append(action)

    for (turn, column), actions in sorted(acting.items()):
        per_unit = Counter(a.character_id for a in actions)
        for character_id, count in per_unit.items():
            if count > 1:
                report.errors.append(f"Turn {turn}: {character_id} acts {count} times.")
        normal = [a.character_id for a in actions if not a.backsurge]
        if len(set(normal)) > 1:
            report.errors.append(
                f"Turn {turn}, column {column}: {' and '.join(normal)} can't both act. "
                "Only a Backsurge ultimate lets both partners act."
            )


class _UnitCheck:
    """Follows one unit through the plan: loadout, BP, gauge and uses."""

    def __init__(
        self,
        plan: BattlePlan,
        member: PlanMember,
        kit: Character,
        investment: _Investment | None,
        rules: dict,
        report: _Report,
    ):
        self.id = member.character_id
        self.member = member
        self.kit = kit
        self.investment = investment
        self.bp_rules = rules["bp"]
        self.gauge_rules = rules["ultimate_gauge"]
        self.report = report
        self.actions = {a.turn: a for a in plan.actions if a.character_id == self.id}
        self.gains = [g for g in plan.gains if g.character_id == self.id]
        self.ultimate = self._only_skill(SkillCategory.SPECIAL)
        self.ex = self._only_skill(SkillCategory.EX)

    def run(self) -> None:
        self._check_loadout()
        self._check_bp()
        self._check_ultimate()
        self._check_ex()
        if any(a.kind == ActionKind.LATENT for a in self.actions.values()):
            self._check_latent_power()

    def _error(self, text: str, turn: int | None = None) -> None:
        self.report.errors.append(f"Turn {turn}: {self.id} {text}" if turn else f"{self.id} {text}")

    def _skip(self, text: str) -> None:
        self.report.not_checked.append(f"{self.id}: {text}")

    def _only_skill(self, category: SkillCategory) -> Skill | None:
        found = [s for s in self.kit.skills if s.skill_category == category]
        return found[0] if len(found) == 1 else None

    def _of_kind(self, kind: ActionKind) -> list[PlanAction]:
        return [a for _, a in sorted(self.actions.items()) if a.kind == kind]

    def _gained(self, field: str, turn: int) -> int:
        """Total of one kind of gain the unit has received by the start of a turn."""
        return sum(getattr(g, field) for g in self.gains if g.turn <= turn)

    # Loadout

    def _check_loadout(self) -> None:
        equipable = [
            s
            for s in self.kit.skills
            if s.skill_category in (SkillCategory.ACTIVE, SkillCategory.TP)
        ]
        equipped: list[Skill] = []
        for reference in self.member.skills:
            matches = find_skills(equipable, reference)
            if len({skill_label(s) for s in matches}) == 1:
                # Two skills can share a label; take the one that isn't equipped yet
                matches = [s for s in matches if s not in equipped][:1] or matches[:1]
            if not matches:
                known = ", ".join(skill_label(s) for s in equipable)
                self._error(f"has no battle skill '{reference}'. It has: {known}.")
            elif len(matches) > 1:
                options = ", ".join(skill_label(s) for s in matches)
                self._error(f"has several skills matching '{reference}': {options}.")
            elif matches[0] in equipped:
                self._error(f"has '{reference}' equipped twice.")
            else:
                equipped.append(matches[0])

        if self.investment:
            slots = battle_skill_slot_count(self.investment.awakening)
        else:
            slots = battle_skill_slot_count(0)
            self._skip(f"awakening is unknown, so {slots} skill slots are assumed.")
        if len(self.member.skills) > slots:
            self._error(f"has {len(self.member.skills)} skills for {slots} slots.")

        for action in self._of_kind(ActionKind.SKILL):
            if not action.skill:
                self._error("uses a skill without saying which.", action.turn)
            elif not any(s in equipped for s in find_skills(equipable, action.skill)):
                self._error(f"uses '{action.skill}', which isn't equipped.", action.turn)

    # BP

    def _check_bp(self) -> None:
        rules = self.bp_rules
        bp = self.member.starting_bp
        if bp is None:
            bp = rules["on_turn_1_by_rarity"][self.kit.rarity]
        boosted = False
        for turn in range(1, max(self.actions, default=0) + 1):
            if turn > 1:
                bp += rules["after_boosting"] if boosted else rules["per_turn"]
            bp += self._gained("bp", turn) - self._gained("bp", turn - 1)
            bp = min(bp, rules["max"])
            action = self.actions.get(turn)
            boost = action.boost if action else 0
            if boost > bp:
                reason = " It boosted last turn, so it got no BP this turn." if boosted else ""
                self._error(f"spends {boost} BP but has {bp}.{reason}", turn)
            if boost > rules["max_boost"]:
                self._skip(f"spends {boost} BP on turn {turn}; only some skills take more than 3.")
            boosted = boost > 0
            bp = max(bp - boost, 0)

    # Ultimate

    def _check_ultimate(self) -> None:
        planned = self._of_kind(ActionKind.ULTIMATE)
        for action in self.actions.values():
            if action.backsurge and action.kind != ActionKind.ULTIMATE:
                self._error("can only use Backsurge with its ultimate.", action.turn)
        if not planned:
            return
        notes = self.ultimate.notes or "" if self.ultimate else ""
        if any(a.boost for a in planned):
            self._error("can't boost an ultimate.")
        self._check_backsurge_exists(planned, notes)

        if not self.investment or not self.investment.ult_level:
            self._skip("ultimate level is unknown, so gauge and uses aren't checked.")
            return
        self._check_ultimate_uses(planned, notes)
        gauge = read_gauge(notes, self.investment.ult_level, self.gauge_rules)
        if gauge is None:
            self._skip("the gauge numbers of its ultimate aren't in the data.")
            return
        self._check_gauge(*gauge)

    def _check_backsurge_exists(self, planned: list[PlanAction], notes: str) -> None:
        backsurges = [a for a in planned if a.backsurge]
        if not backsurges or "Backsurge" in notes:
            return
        if "Overcharge:" in notes:
            self._error("has an ultimate without Backsurge.", backsurges[0].turn)
        else:
            self._skip("the data doesn't say whether its ultimate has Backsurge.")

    def _check_ultimate_uses(self, planned: list[PlanAction], notes: str) -> None:
        found = re.match(r"Uses: (\d+)(?:→(\d+))?", notes)
        if not found:
            self._skip("the number of ultimate uses isn't in the data.")
            return
        uses = int(found[2] or found[1]) if self.investment.au else int(found[1])
        self._check_uses(planned, uses, "ultimate", "ultimate_uses")

    def _check_gauge(self, start: int, per_bp: int) -> None:
        rules = self.gauge_rules
        if self.investment.au:
            per_bp *= rules["awakening_multiplier"]
        gauge = start + self.member.starting_gauge
        for turn in range(1, max(self.actions) + 1):
            gauge += self._gained("gauge", turn) - self._gained("gauge", turn - 1)
            gauge = min(gauge, rules["max"])
            action = self.actions.get(turn)
            if action is None:
                continue
            if action.kind == ActionKind.ULTIMATE:
                needed = rules["overcharge_use"] if action.backsurge else rules["normal_use"]
                if gauge < needed:
                    self._error(
                        f"needs {needed}% gauge for its ultimate but has {gauge}% (starts with "
                        f"{start + self.member.starting_gauge}%, {per_bp}% per BP). If a passive, "
                        "accessory or ally adds gauge, state it in starting_gauge or gains.",
                        turn,
                    )
                overcharged = gauge >= rules["overcharge_use"]
                gauge = 0 if overcharged else max(gauge - rules["normal_use"], 0)
            gauge += action.boost * per_bp

    # EX and Latent Power

    def _check_ex(self) -> None:
        planned = self._of_kind(ActionKind.EX)
        if not planned:
            return
        if self.ex is None:
            self._skip("its EX skill isn't clear in the data.")
            return
        notes = self.ex.notes or ""
        uses = re.search(r"Uses: (\d+)", notes)
        if uses or "Once per battle" in notes:
            self._check_uses(planned, int(uses[1]) if uses else 1, "EX skill", "ex_uses")
        else:
            self._skip("the number of EX uses isn't in the data.")

        condition = (self.ex.ex_trigger or "").strip()
        for action in planned:
            met = self._ex_condition_met(condition, action.turn)
            if met is False:
                self._error(f"can't use its EX yet. Condition: {condition}.", action.turn)
            elif met is None:
                self._skip(f"EX condition '{condition or 'unknown'}' needs a manual check.")

    def _ex_condition_met(self, condition: str, turn: int) -> bool | None:
        """None when the condition isn't about turns or the ultimate."""
        if condition.lower() in ("-", "none", "no condition"):
            return True
        if condition.lower() in ("use self ultimate technique", "after using special"):
            return any(a.turn < turn for a in self._of_kind(ActionKind.ULTIMATE))
        patterns = (
            (r"turn (\d+) onwards", lambda n: turn >= n),
            (r"after turn (\d+)", lambda n: turn > n),
            (r"before turn (\d+)", lambda n: turn < n),
            (r"turn (\d+) or earlier", lambda n: turn <= n),
            (r"first (\d+) turns", lambda n: turn <= n),
        )
        for pattern, rule in patterns:
            if found := re.fullmatch(pattern, condition, re.IGNORECASE):
                return rule(int(found[1]))
        return None

    def _check_uses(self, planned: list[PlanAction], uses: int, name: str, gain: str) -> None:
        for number, action in enumerate(planned, 1):
            available = uses + self._gained(gain, action.turn)
            if number > available:
                self._error(f"uses its {name} {number} times but has {available}.", action.turn)

    def _check_latent_power(self) -> None:
        texts = [p.name or "" for p in self.kit.passives] + [p.effect for p in self.kit.passives]
        if not any("latent power" in text.lower() for text in texts):
            self._skip("its kit data doesn't mention a Latent Power.")
        else:
            self._skip("Latent Power conditions and cooldown need a manual check.")


def skill_label(skill: Skill) -> str:
    """How a plan can refer to a skill: its name, or tier and SP when it has none."""
    if skill.name:
        return skill.name
    if skill.skill_category == SkillCategory.TP:
        return "Lantern skill"
    tier = skill.unlock_tier or "Initial"
    return f"{tier} {skill.sp_cost} SP" if skill.sp_cost else tier


def find_skills(skills: list[Skill], reference: str) -> list[Skill]:
    """Skills a reference can mean: by name, else by tier, by tier and SP, or "Lantern skill"."""
    # Strictest first: some kits have both "Fire Soulstone" and "Fire Soulstone (XL)"
    if literal := [s for s in skills if (s.name or "").lower() == reference.strip().lower()]:
        return literal
    for wanted in (reference, re.sub(r"\(.*?\)", "", reference)):
        key = normalize_name(wanted)
        if key and (named := [s for s in skills if s.name and normalize_name(s.name) == key]):
            return named
    if re.search(r"\b(lantern|tp)\b", reference, re.IGNORECASE):
        return [s for s in skills if s.skill_category == SkillCategory.TP]
    tier = re.search(r"\d★|\binitial\b", reference, re.IGNORECASE)
    if not tier:
        return []
    sp = re.search(r"(\d+)\s*SP\b", reference, re.IGNORECASE)
    return [
        s
        for s in skills
        if (s.unlock_tier or "").lower() == tier[0].lower()
        and (sp is None or s.sp_cost == int(sp[1]))
    ]


def read_gauge(notes: str, ult_level: int, rules: dict) -> tuple[int, int] | None:
    """(starting gauge %, % per BP) at an ultimate level, or None when the text is unusual."""
    found = re.search(r"Initial Gauge: ([^A-Za-z]+)Gauge Increase: ([^;*]+)", notes)
    if not found:
        return None
    starts, increases = ([int(n) for n in re.findall(r"\d+", part)] for part in found.groups())
    # Two values: no Lv20 upgrade. Values after the third are for an awakened ultimate.
    if len(starts) not in (2, 3) or len(increases) not in (2, 3, 4, 6):
        return None
    index = max(
        i for level, i in rules["value_by_ultimate_level"].items() if ult_level >= int(level)
    )
    return starts[min(index, len(starts) - 1)], increases[:3][min(index, len(increases) - 1)]
