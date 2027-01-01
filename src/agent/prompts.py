"""What the model is told, and how our data is written for it."""

import json

from ..models import Character, Skill, SkillCategory
from ..plan_checker import skill_label

SYSTEM_PROMPT = """\
You plan boss fights for Octopath Traveler: Champions of the Continent (COTC).

You know nothing about this game except the data in the message. Never use a character, skill,
number or boss mechanic that isn't in it. When something is missing, say so in data_gaps.

Rules of the game:
- A party has 8 units in 4 columns, one in the front row and one in the back row of each.
- Each turn one unit per column acts: the front unit, or its partner after a swap.
- An ultimate with Backsurge can be used at 200% gauge while the partner also acts.
- Equip 3 battle skills per unit, or 4 from awakening 2. Ultimate, EX and passives need no slot.
- A unit gets 1 BP per turn (maximum 5), but none on the turn after it boosted.
- A broken enemy can't act and takes double damage until the end of the next turn.

How to fill the plan:
- Use only units from "Units you can use", and write skills exactly as they are labelled there.
- Plan every turn until the boss should be dead, at most 8 turns. One action per entry.
- State gauge, BP and extra uses from passives, accessories and allies in starting_gauge and
  gains, with the source. Only state what the kit text says.
- In mechanic_answers, answer every critical boss mechanic by its name.
- Start from an example team when one fits, and keep the reason each unit is there.
- Survive first: say who protects the front row on turns 1 and 2.
- A checker verifies the rules. When it reports errors, fix all of them and change nothing else
  without a reason.
"""


def format_kit(character: Character, investment: dict | None) -> str:
    """One unit: how strong it is on this account, its skills by label, and its passives."""
    lines = [f"### {character.id} ({character.display_name}, {character.job.value})"]
    if investment:
        lines.append(
            f"Account: awakening {investment['awakening']}, ultimate Lv{investment['ult_level']}, "
            f"AU {'yes' if investment['au'] else 'no'}, {investment['battle_skill_slots']} slots"
        )
    lines.append(f"Hits weaknesses: {', '.join(character.weakness_coverage) or 'unknown'}")
    lines.extend(_format_skill(skill) for skill in character.skills)
    for passive in character.passives:
        text = " ".join([passive.effect, *passive.upgrades])
        lines.append(f"- Passive{f' {passive.name}' if passive.name else ''}: {text}")
    return "\n".join(lines)


def _format_skill(skill: Skill) -> str:
    kinds = {SkillCategory.EX: "EX", SkillCategory.SPECIAL: "Ultimate"}
    label = kinds.get(skill.skill_category) or f'Skill "{skill_label(skill)}"'
    details = [*skill.effects, *skill.upgrades, skill.limit_break_upgrade, skill.notes]
    if skill.ex_trigger:
        details.append(f"Condition: {skill.ex_trigger}")
    if skill.sp_cost:
        details.append(f"{skill.sp_cost} SP")
    return f"- {label}: {' '.join(d for d in details if d)}"


def format_request(context: str, draft: dict | None, problems: list[str]) -> str:
    """The data, plus the last draft and what has to change in it."""
    if draft is None and not problems:
        return context
    parts = [context]
    if draft:
        parts.append(f"# Your last plan\n{json.dumps(draft, ensure_ascii=False)}")
    parts.append("# Change this\n" + "\n".join(f"- {problem}" for problem in problems))
    return "\n\n".join(parts)
