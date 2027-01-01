#!/usr/bin/env python3
"""Import the community Character Index spreadsheet (xlsx).

    extract         write every tab of the xlsx as a small CSV (the xlsx itself is ~600 MB of art)
    releases        set jp_release_date / gl_release_date / gl_released on existing characters
    new-characters  create YAML for units that have no file yet (never overwrites)
    missing-ex      add the EX skill to existing kits that have none

The sheet has no skill names, so new kits keep `unlock_tier` instead. Its shorthand (Mag, MDef,
Damage Cap) is rewritten to the wording of the other kits, so search_skill_effects finds it.
"""

import argparse
import csv
import re
import unicodedata
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

import yaml

ROOT = Path(__file__).resolve().parent.parent
COMMANDS = ["extract", "releases", "new-characters", "missing-ex"]
# Marks kits that import_skills_from_markdown.py may rewrite
SKILLS_MARKER = "# Skills - parsed from markdown"
CHARACTERS_DIR = ROOT / "data" / "characters"
SHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

# Sheet spelling -> repo id, where the names differ
ALIASES = {
    "araune": "alaune",
    "aluane": "alaune",
    "aval": "avar",
    "black knight": "dark-knight",
    "black maiden": "dark-priestess",
    "cygna": "signa",
    "clauser": "krauser",
    "dolly": "dorrie",
    "elletrix": "eltrix",
    "erika": "elrica",
    "fallen swordsman": "warrior-of-black-corrosion",
    "fior": "fiore",
    "haze": "hayes",
    "l'eeto": "ri-tu",
    "lucette": "lucetta",
    "lyummis": "lumis",
    "mooloo": "molu",
    "ninalana": "nina-lanna",
    "nonya": "nona",
    "o. odio": "o-odio",
    "odio o": "o-odio",
    "odio s": "s-odio",
    "pardis": "pardis-iii",
    "prome": "promme",
    "s. odio": "s-odio",
    "saint of twin blazes": "saint-of-the-twin-blazes",
    "streighbough": "streibough",
    "titi": "tithi",
    "wrath": "lars",
    "zegna": "zenia",
}
JOBS = {
    "Warriors": "warrior",
    "Merchants": "merchant",
    "Thieves": "thief",
    "Apothecaries": "apothecary",
    "Hunters": "hunter",
    "Clerics": "cleric",
    "Scholars": "scholar",
    "Dancers": "dancer",
}
INFLUENCES = {
    "Wealth": "wealth",
    "Power": "power",
    "Fame": "fame",
    "Dominance": "domination",
    "Opulence": "opulence",
    "Glory": "fame",
    "Prestige": "approval",
}
DAMAGE_TYPES = {
    "Sword": "sword",
    "Spear": "polearm",
    "Dagger": "dagger",
    "Axe": "axe",
    "Bow": "bow",
    "Staff": "staff",
    "Tome": "tome",
    "Fan": "fan",
    "Fire": "fire",
    "Ice": "ice",
    "Lightning": "lightning",
    "Wind": "wind",
    "Light": "light",
    "Dark": "dark",
}
# Shorthand -> wording used by the other kits (order matters)
WORDING = [
    (r"\bMDef\b", "Elem. Def."),
    (r"\bM(?:ag|Atk)\b", "Elem. Atk."),
    (r"(?<!Phys\. )(?<!Elem\. )\bAtk\b", "Phys. Atk."),
    (r"(?<!Phys\. )(?<!Elem\. )\bDef\b", "Phys. Def."),
    (r"\bDamage Cap\b", "Damage Limit"),
    (r"\bPhysical/Elemental Res\b", "Phys. Res. and Elem. Res."),
    (r"\bPhysical Res\b", "Phys. Res."),
    (r"\bSpecial Gauge\b", "Ultimate Technique gauge"),
    (r"\bSpear\b", "Polearm"),
    (r"\bRevered Beast\b", "Reverence Points"),
    (r"\bDeep Grudge\b", "Rancor"),
]
STATS_120 = ["hp", "sp", "p_atk", "p_def", "e_atk", "e_def", "crit", "speed"]
_TYPE = "(?:" + "|".join(DAMAGE_TYPES) + r")\b"
TYPE_LIST = rf"{_TYPE}(?:(?:/|,\s*|\s+and\s+){_TYPE})*"
ATTACK = re.compile(rf"(?:AoE|(?:single|random)-target)\s+({TYPE_LIST})", re.IGNORECASE)
EXPLOIT = re.compile(rf"(?:exploits?|also hits?)\s+({TYPE_LIST})", re.IGNORECASE)
TARGETS = [
    ("aoe", r"\bAoE\b"),
    ("random", r"random-target"),
    ("single_enemy", r"single-(?:target|enemy)"),
    ("all_allies", r"all allies|whole party"),
    ("front_row", r"front ?row"),
    ("single_ally", r"single-ally|another ally"),
    ("self", r"\bself\b"),
]


# ---------------------------------------------------------------------------
# Reading the sheet
# ---------------------------------------------------------------------------


def column_index(letters: str) -> int:
    index = 0
    for letter in letters:
        index = index * 26 + ord(letter) - 64
    return index - 1


def extract(xlsx: Path, out_dir: Path) -> list[Path]:
    """Write each non-empty tab to CSV. Tabs whose cleaned names collide get a number."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written, used = [], {}
    with zipfile.ZipFile(xlsx) as archive:
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [
                "".join(t.text or "" for t in item.iter(f"{SHEET_NS}t"))
                for item in root.findall(f"{SHEET_NS}si")
            ]
        rels = {
            rel.get("Id"): rel.get("Target")
            for rel in ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        }
        workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
        for sheet in workbook.find(f"{SHEET_NS}sheets"):
            target = rels[sheet.get(REL_ID)]
            path = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
            rows: dict[int, dict[int, str]] = {}
            for cell in ElementTree.fromstring(archive.read(path)).iter(f"{SHEET_NS}c"):
                value = cell.find(f"{SHEET_NS}v")
                if value is None:
                    text = "".join(t.text or "" for t in cell.iter(f"{SHEET_NS}t"))
                elif cell.get("t") == "s":
                    text = shared[int(value.text)]
                else:
                    text = value.text or ""
                if text.strip():
                    letters, row = re.match(r"([A-Z]+)(\d+)", cell.get("r")).groups()
                    rows.setdefault(int(row), {})[column_index(letters)] = text.strip()
            if not rows:
                continue
            name = re.sub(r"[^\w ()&+-]", "", sheet.get("name")).strip()
            used[name] = used.get(name, 0) + 1
            if used[name] > 1:
                name = f"{name} {used[name]}"
            width = max(max(row) for row in rows.values()) + 1
            out = out_dir / f"{name}.csv"
            with out.open("w", newline="", encoding="utf-8") as handle:
                csv.writer(handle).writerows(
                    [rows[r].get(c, "") for c in range(width)] for r in sorted(rows)
                )
            written.append(out)
    return written


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def known_characters() -> dict[str, dict]:
    files = (p for p in sorted(CHARACTERS_DIR.glob("*.yaml")) if not p.name.startswith("_"))
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in files}


def character_id(sheet_name: str, by_slug: dict[str, str]) -> str:
    """Repo id for a sheet name: 'EX2 Bargello', 'Levina EX2' and 'O. Odio ⚔️' all work."""
    name = re.sub(r"\(.*?\)|[^\w\s.'-]", "", sheet_name).strip()
    suffix = ""
    if match := re.search(r"\bEX(2?)\b", name):
        suffix = f"-ex{match[1]}"
        name = (name[: match.start()] + name[match.end() :]).strip()
    base = ALIASES.get(name.lower()) or by_slug.get(slug(name)) or slug(name)
    return base + suffix


def read_rows(path: Path, width: int = 30) -> list[list[str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [row + [""] * (width - len(row)) for row in csv.reader(handle)]


def unit_blocks(path: Path) -> dict[str, list[list[str]]]:
    rows = read_rows(path)
    starts = [i for i, row in enumerate(rows) if row[6] == "SP" and row[7] == "Active"]
    ends = [*starts[1:], len(rows)]
    return {rows[a][0].strip(): rows[a:b] for a, b in zip(starts, ends, strict=True)}


# ---------------------------------------------------------------------------
# Release dates
# ---------------------------------------------------------------------------


def parse_date(text: str) -> date | None:
    if re.fullmatch(r"\d{5}(\.0)?", text):
        return date(1899, 12, 30) + timedelta(days=int(float(text)))
    cleaned = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text).replace("Febuary", "February")
    cleaned = cleaned.replace("Sept.", "Sep.")
    for fmt in ("%B %d, %Y", "%b. %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def release_dates(
    rows: list[list[str]], date_col: int, name_cols: list[int], by_slug: dict[str, str]
) -> dict[str, date]:
    """First release per unit. Rows without a date continue the date above."""
    dates: dict[str, date] = {}
    current = None
    for row in rows:
        current = parse_date(row[date_col]) or current
        if current is None:
            continue
        for col in name_cols:
            for name in re.split(r"\n|\s&\s|\s\+\s", row[col]):
                if name.strip() and "off week" not in name.lower():
                    dates.setdefault(character_id(name, by_slug), current)
    return dates


def gl_status(jp: date | None, gl: date | None) -> bool | None:
    """True = on GL, False = JP only, None = the sheet does not say."""
    if gl:
        return True
    return False if jp and jp >= date(2025, 1, 1) else None


def set_release_fields(text: str, jp: date | None, gl: date | None, released: bool | None) -> str:
    text = re.sub(r"^(jp_release_date|gl_release_date|gl_released):.*\n", "", text, flags=re.M)
    lines = []
    if jp:
        lines.append(f"jp_release_date: {jp}")
    if gl:
        lines.append(f"gl_release_date: {gl}")
    if released is not None:
        lines.append(f"gl_released: {str(released).lower()}")
    if not lines:
        return text
    return re.sub(r"^(rarity:.*\n)", lambda m: m[1] + "\n".join(lines) + "\n", text, 1, re.M)


# ---------------------------------------------------------------------------
# New characters
# ---------------------------------------------------------------------------


def damage_types(text: str) -> list[str]:
    found = []
    for match in [*ATTACK.finditer(text), *EXPLOIT.finditer(text)]:
        for name in re.findall(_TYPE, match[1], re.IGNORECASE):
            found.append(DAMAGE_TYPES[name.capitalize()])
    return list(dict.fromkeys(found))


def reword(value):
    """Apply WORDING to every string in a kit, dict values included."""
    if isinstance(value, dict):
        return {k: reword(v) if k not in ("unlock_tier", "name") else v for k, v in value.items()}
    if isinstance(value, list):
        return [reword(v) for v in value]
    if isinstance(value, str):
        for pattern, replacement in WORDING:
            value = re.sub(pattern, replacement, value)
        return re.sub(r"\.\.(?=\s|$|/)", ".", value)
    return value


def skill_target(text: str) -> str:
    hits = [(m.start(), target) for target, rx in TARGETS if (m := re.search(rx, text, re.I))]
    return min(hits)[1] if hits else "self"


def skill_type(text: str) -> str:
    attack = bool(ATTACK.search(text))
    debuff = bool(re.search(r"inflict|\bDown\b", text, re.IGNORECASE))
    buff = bool(re.search(r"\b(?:grant|gain)\b|\bUp\b", text, re.IGNORECASE))
    if attack:
        return "mixed" if debuff or buff else "attack"
    if re.search(r"\bheal\b|recovers? .*HP", text, re.IGNORECASE):
        return "heal"
    if debuff:
        return "debuff"
    return "buff" if buff else "utility"


def tier(label: str) -> str:
    return label.replace("*", "★") if label else "Initial"


def add_upgrade(entry: dict, label: str, text: str) -> None:
    if not text:
        return
    if label.startswith("6"):
        entry["limit_break_upgrade"] = text
    else:
        entry.setdefault("upgrades", []).append(f"{label.replace('Lv', 'Lv.')}: {text}")


def build_skill(label: str, row: list[str]) -> dict:
    text = row[7]
    category = {"TP": "tp", "EX": "ex"}.get(label, "active")
    skill = {"skill_category": category}
    if category != "tp":
        skill["unlock_tier"] = "EX" if category == "ex" else tier(label)
    if row[6]:
        skill["sp_cost"] = int(float(row[6]))
    skill["skill_type"] = skill_type(text)
    if types := damage_types(text):
        skill["damage_types"] = types
    skill["target"] = skill_target(text)
    skill["effects"] = [text]
    if "[Priority]" in text:
        skill["priority"] = True
    if category == "ex":
        skill["ex_trigger"] = row[11] or "-"
        if row[9]:
            skill["notes"] = f"Uses: {int(float(row[9]))}"
    else:
        add_upgrade(skill, row[8], row[10])
    return skill


def parse_kit(rows: list[list[str]]) -> tuple[list[dict], list[dict]]:
    skills: list[dict] = []
    passives: list[dict] = []
    ultimate: list[tuple[str, str]] = []
    section, last = "active", None
    for row in rows[1:]:
        label = row[5].strip()
        if label in ("Special", "Passive", "Latent Power"):
            section, last = label, None
            continue
        if section == "Special":
            if row[7]:
                ultimate.append((label, row[7]))
        elif section == "active":
            if row[7]:
                last = build_skill(label, row)
                skills.append(last)
            elif last:
                add_upgrade(last, row[8], row[10])
        else:
            text = row[6] or row[7]
            if text:
                category = {"TP": "tp", "Basic": "basic"}.get(label, "innate")
                last = {"passive_category": category}
                if section == "Latent Power":
                    last |= {"passive_category": "basic", "name": "Latent Power"}
                elif category == "innate":
                    last["unlock_tier"] = tier(label)
                last["effect"] = text
                passives.append(last)
            if last:
                add_upgrade(last, row[8], row[10])
    if ultimate:
        text = ultimate[-1][1]
        special = {"skill_category": "special", "skill_type": skill_type(text)}
        if types := damage_types(text):
            special["damage_types"] = types
        special |= {"target": skill_target(text), "effects": [text]}
        if "[Priority]" in text:
            special["priority"] = True
        if len(ultimate) > 1:
            special["notes"] = (
                "Text above is "
                + ultimate[-1][0]
                + ". "
                + " ".join(f"{level}: {lower}" for level, lower in ultimate[:-1])
            )
        skills.append(special)
    return skills, passives


def side_panel(rows: list[list[str]]) -> tuple[list[dict], list[str]]:
    """Glossary terms and notes from the columns right of the kit."""
    terms: list[dict] = []
    notes: list[str] = []
    section = None
    for row in rows[1:]:
        if row[20] in ("Unique Effects", "Notes"):
            section = row[20]
        elif section == "Unique Effects":
            if row[21]:
                terms.append({"name": row[21], "description": ""})
            if row[20] and terms:
                terms[-1]["description"] = f"{terms[-1]['description']}\n{row[20]}".strip()
        elif section == "Notes" and row[21]:
            notes.append(row[21])
    return [t for t in terms if t["description"]], notes


def stats_120(rows: list[list[str]]) -> dict[str, int]:
    for i, row in enumerate(rows):
        if row[3] == "Lv120":
            values = [r[3] for r in rows[i + 1 : i + 9]]
            if all(re.fullmatch(r"\d+(\.0)?", v) for v in values) and len(values) == 8:
                return {f"{k}_120": int(float(v)) for k, v in zip(STATS_120, values, strict=True)}
    return {}


def display_name(sheet_name: str) -> str:
    match = re.match(r"(EX2?) (.+)", sheet_name)
    return f"{match[2]} {match[1]}" if match else sheet_name


def build_character(
    sheet_name: str, char_id: str, job: str, rows: list[list[str]], source: str, today: date
) -> dict | None:
    skills, passives = parse_kit(rows)
    if not skills:
        return None
    terms, notes = side_panel(rows)
    coverage = {t for s in skills for t in s.get("damage_types", [])}
    coverage |= {t for p in passives for t in damage_types(p["effect"])}
    influence = next((INFLUENCES[r[1]] for r in rows if r[1] in INFLUENCES), None)
    character = {"id": char_id, "display_name": display_name(sheet_name), "rarity": 5, "job": job}
    if influence:
        character["influence"] = influence
    character["weakness_coverage"] = [t for t in DAMAGE_TYPES.values() if t in coverage]
    character |= stats_120(rows)
    character |= {"has_limit_break": True, "has_blessing_of_lantern": True}
    character |= {"skills": reword(skills), "passives": reword(passives)}
    if terms:
        character["unique_mechanics"] = reword(terms)
    text = "Kit reworded from the spreadsheet's shorthand; skill names are not in the source."
    character["data_confidence"] = "incomplete"
    character["data_notes"] = " ".join([text, *reword(notes)])
    character["data_source"] = source
    character["last_updated"] = today
    return character


# ---------------------------------------------------------------------------
# Missing EX skills
# ---------------------------------------------------------------------------


def has_ex(character: dict) -> bool:
    return any(s.get("skill_category") == "ex" for s in character.get("skills") or [])


def sheet_ex_skills(folder: Path, by_slug: dict[str, str]) -> dict[str, dict]:
    """EX skill per character. The Global tab is read last, so the GL version wins."""
    paths = [*sorted(folder.glob("* 5.csv")), *sorted(folder.glob("* 3 & 4.csv"))]
    found = {}
    for path in [*paths, folder / "Global Unique Kits.csv"]:
        for name, rows in unit_blocks(path).items():
            for skill in parse_kit(rows)[0]:
                if skill["skill_category"] == "ex":
                    found[character_id(name, by_slug)] = reword(skill)
    return found


def insert_ex(text: str, skill: dict, source: str, today: date) -> str:
    """Add the EX skill in front of the ultimate, leaving every other line as it is."""
    anchor = re.search(r"^( *)- skill_category: special\n", text, re.M)
    if not anchor:
        raise ValueError("no ultimate to insert the EX skill before")
    body = yaml.safe_dump([skill], sort_keys=False, allow_unicode=True, width=1000)
    entry = "".join(f"{anchor[1]}{line}\n" for line in body.splitlines())
    text = text[: anchor.start()] + entry + text[anchor.start() :]
    marker = f"# Skills: imported from markdown, EX added {today}. Importer skips this file."
    text = text.replace(SKILLS_MARKER, marker)
    text = re.sub(r'^(data_source: ".*)"$', rf'\1; EX: {source}"', text, count=1, flags=re.M)
    return re.sub(r"^last_updated: .*$", f"last_updated: '{today}'", text, count=1, flags=re.M)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def slug_index(known: dict[str, dict]) -> dict[str, str]:
    return {slug(d["display_name"]): i for i, d in known.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--dir", type=Path, required=True, help="Folder with the tab CSVs")
    parser.add_argument("--xlsx", type=Path, help="Spreadsheet to read (extract only)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.command == "extract":
        if not args.xlsx:
            parser.error("extract needs --xlsx")
        print(f"Wrote {len(extract(args.xlsx, args.dir))} tabs to {args.dir}")
        return

    known = known_characters()
    by_slug = slug_index(known)
    if args.command == "releases":
        rows = read_rows(args.dir / "Release History.csv")
        jp = release_dates(rows, 1, [2, 4], by_slug)
        gl = release_dates(rows, 6, [7], by_slug)
        counts = {True: [], False: [], None: []}
        for char_id in known:
            released = gl_status(jp.get(char_id), gl.get(char_id))
            counts[released].append(char_id)
            path = CHARACTERS_DIR / f"{char_id}.yaml"
            old = path.read_text(encoding="utf-8")
            new = set_release_fields(old, jp.get(char_id), gl.get(char_id), released)
            if new != old and not args.dry_run:
                path.write_text(new, encoding="utf-8")
        print(f"On GL: {len(counts[True])}")
        print(f"JP only ({len(counts[False])}): {', '.join(counts[False])}")
        print(f"Not in the sheet ({len(counts[None])}): {', '.join(counts[None])}")
        return

    source = f"Community Character Index spreadsheet ({args.dir.name})"
    if args.command == "missing-ex":
        found = sheet_ex_skills(args.dir, by_slug)
        for char_id, character in known.items():
            if not character.get("skills") or has_ex(character):
                continue
            if char_id not in found:
                print(f"none {char_id}: no EX in the sheet")
                continue
            print(f"ex   {char_id}: {found[char_id]['effects'][0][:80]!r}")
            if not args.dry_run:
                path = CHARACTERS_DIR / f"{char_id}.yaml"
                old = path.read_text(encoding="utf-8")
                path.write_text(insert_ex(old, found[char_id], source, date.today()), "utf-8")
        return

    for path in sorted(args.dir.glob("* 5.csv")):
        for name, rows in unit_blocks(path).items():
            char_id = character_id(name, by_slug)
            if char_id in known:
                continue
            job = JOBS[path.stem.split()[0]]
            character = build_character(name, char_id, job, rows, source, date.today())
            if character is None:
                print(f"skip {char_id}: no kit in the sheet yet")
                continue
            print(f"new  {char_id}: {len(character['skills'])} skills")
            if not args.dry_run:
                body = yaml.safe_dump(character, sort_keys=False, allow_unicode=True, width=1000)
                target = CHARACTERS_DIR / f"{char_id}.yaml"
                target.write_text(f"# Character: {character['display_name']}\n{body}", "utf-8")


if __name__ == "__main__":
    main()
