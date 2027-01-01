# Data curation guide

What is still missing, what to fill first, and how to fill it without breaking source rules.
Every game fact lives in `data/`; the MCP only reasons over what is written there.

Live numbers: `uv run python scripts/audit_data.py --list` (also ranks your own roster).

## Snapshot (2027-01-01)

| Area | Gap | Count | Fillable from |
|---|---|---|---|
| Characters | `roles` empty | 63 / 295 | Kit text (`get_character`, `search_skill_effects`), NiaDB page |
| Characters | Your **invested** units without roles | 3 | same; do these first |
| Characters | No `buff_categories` / `debuff_categories` | 170 | Kit text |
| Characters | No `tank_type` | 126 | Kit text (taunt, Sidestep, cover, HP barrier) |
| Characters | No `gl_tier` | 127 | Community spreadsheet CSV re-export |
| Characters | EX skill names | 51 | In-game text. The EX text itself came from the Character Index (`import_character_index.py missing-ex`) |
| Characters | Not in repo at all | Aedelgard EX, Hasumi EX (empty in the 2026-12-30 sheet) | Next Character Index export |
| Bosses | No mechanics | 26 of 336 | No source found for Streibough, Siva & Zash, Simurgh, Mysterious Assassin, Yuetu, Kainé, Black Airy, Knave of Hearts. Base Aoi and Kagemune only have the hidden version documented |
| Bosses | No weaknesses | 2 | Black Airy EX3, Knave of Hearts EX3 (in-game) |
| Bosses | EX mechanics come from the story version | most EX files (`theoretical`) | In-game text or EX clears; EX ranks may add skills |
| Bosses | Skill names are translations from Japanese | files citing Game8 | In-game GL text |
| Bosses | EX/arena without HP | 5 | Not in sources at that rank |
| Bosses | **EX4 ranks** (live in GL) | 0 files | New Adversary Log export; `ex_rank: ex4` is supported |
| Bosses | No file at all | Al the Servant, Dreadwrought Endbringer, Aelfric and the guardian beasts (Game8 491074, 505195), Cascade Log, Garrison | Game8 JP, new exports |
| Bosses | Towers | Only floor 5 EX and EX2 of the eight job towers | Game8 JP 406171: lower job tower floors, veteran, Lv100 NPC, giant king and ultimate-skill towers |
| Keepers | No effect in the source | 16 of 74 | In game; the dump lists stats only |
| Bosses | No Hell / Hallow / living-world realm | 163 of 336 | `data/reference/soul_weapons.yaml`. Player confirmation or a source. Open: Lyblac, Rondo, Saint Sazantos, Creator Or'sazantos, both Airys |
| Weapons | Godhand has no base tier | 1 | In game |
| Teams | Names that match no character | 4 teams | Rewatch the source video, then fix `unresolved_character_ids` |
| Teams | EX3 fights without a boss-specific team | 83 | Reddit/YouTube clears with full 8-unit rosters |

Known source conflicts, deliberately left unchanged (verify in game before editing):
King Pardis III EX3 shields 31 vs 28, Cursed Princess Elrica EX3 shields 40 vs 52, Pardis the Scholarking rank 1
shields 15 (sheet) vs 20 (Game8), Adventurer & Fox EX level 100 vs 120, Kagemune EX3 speed/P.Def.
Kainé's weaknesses are unverified.

**Easy to mix up:** `adversary-sazantos` (Lv. 50 log), `adversary-sazantos-signa` (Lv. 75 log) and
`adversary-saint-sazantos` are three fights. `adversary-master-of-all` (全てを極めし者) and `story-master-of-all`
(全てを授けし者) are two different bosses.

## Priority order

1. **Your invested units without roles.** These unblock `list_by_role` / `find_tanks_by_type`
   for your real roster. `search_skill_effects` already works without them.
2. **New GL releases** (kit + roles + buff/debuff categories) as they land.
3. **EX4 boss files** for fights you are attempting.
4. **Boss weaknesses** for anything you plan against.
5. Team promotions from community clears.

## How to curate

### Character roles, tank type, stacking categories

1. Read the kit: `get_character <id>` (or the YAML). For effect lookups across the roster use
   `search_skill_effects`, e.g. `lower.*Elem\. Def`, `Damage Limit`, `taunt|provoke`.
2. Edit **above** the `# Skills - parsed from markdown` marker only: `roles`, `role_notes`,
   `tank_type`, `buff_categories`, `debuff_categories`. Values must be quoted from kit text
   (percentages and conditions exactly as written).
3. Set `data_source` (add the NiaDB page URL if you used it), `data_confidence: complete`,
   and `last_updated`.
4. If you hand-edit skills/passives, delete the marker line so the importer skips the file.

Worked examples: `rocbouquet.yaml`, `noel.yaml`, `final-emperor.yaml`, `final-empress.yaml`.

**Skill names from the game.** For units whose export has no names, add a `skill_overrides`
list above the marker (`match`: a phrase from the skill's effect text, `name`, optional
`sp_cost`). The importer applies it on every re-import and warns if a match hits 0 or 2+
skills. Example: `phenn.yaml`.

**Agent curation.** Bulk passes by an agent follow `tasks/curation_rules.md` and start
`role_notes` with `Kit-derived (agent, <date>, needs review).` `tests/test_data_integrity.py`
rejects any agent-written buff/debuff value that no kit sentence supports (same %, stat and
raise/lower direction), and any `tank_type` without the `tank` role. It cannot tell a self-only
buff from a party buff; that still needs a human read. When you confirm a unit in game, delete
the `Kit-derived` line.

### Kits from a new Notion export

```bash
uv run python scripts/import_characters_from_csv.py            # stubs for new units
uv run python scripts/merge_character_stats_from_csv.py        # stats/tiers, keeps curation
uv run python scripts/import_skills_from_markdown.py --dry-run
uv run python scripts/import_skills_from_markdown.py
uv run python scripts/audit_data.py
```

### Bosses from Adversary Log CSVs

```bash
uv run python scripts/import_adversary_log_from_csv.py --fill-missing --dry-run
uv run python scripts/import_adversary_log_from_csv.py --fill-missing
```

`--fill-missing` only fills empty fields, never overwrites curated values, skips files whose HP
or shields disagree with the sheet, and reports values that sit in the wrong column of their
own row ("Column shift (not changed)"). Fix flagged conflicts by hand and write why in `data_notes`.
Each EX rank is its own file (`base_boss_id`, `ex_rank`, real `hp`/`shield_count`/`speed`).

### Teams

- **Boss-specific team:** `boss_id` must exist in `data/bosses/`.
- **Universal team** (works across content): `boss_id: null` + `applies_to: [adversary_log]`.
  These appear in `plan_team_for_boss` / `get_proven_teams` with `scope: universal`.
- All 8 slots need real character IDs. Names you cannot match go in
  `unresolved_character_ids` (the integrity test enforces this).
- Mark sourcing honestly: `verified: false` + `data_confidence: theoretical` for templates,
  `community_unverified` for reported clears, `verified` only for clears you reproduced.
- Empty skeletons belong in `_draft-*.yaml` (the loader skips `_` files).

### Community notes

Raw Reddit intake goes to `resources/reddit-intake/YYYY-MM-DD-*.md` (gitignored). Promote
condensed, attributed findings to `data/reference/community/*.yaml`; agents read them through
`search_community_notes`. Never copy community claims into character kit fields.

## Sources and their limits

| Source | Use for | Limits |
|---|---|---|
| Notion Character Index export (`resources/Character List/`) | Kits (skills, passives, EX, ultimate, A4) | Newest exports lack skill names; parser keeps `unlock_tier` instead |
| Character Index spreadsheet (`import_character_index.py`) | Release dates per server, new characters, Lantern Lv.1/Lv.2 text | No skill names; some stats are typos, so never bulk-overwrite ours |
| Community spreadsheet CSV | Stats, tiers, progression flags | Tiers are opinions; GL tier lags new units |
| Adversary Log CSVs (`resources/Adversary Log*/`) | Boss HP, shields, speed, defenses | **The new sheet has no weaknesses.** Its blocks sit side by side: check that comments and stats belong to the right boss (several were copied from a neighbour). New export dropped weakness icons; no 120 NPC ranks; EX4 absent |
| [Game8 JP](https://game8.jp/octopathtraveler-sp/357326) | Boss skills, weaknesses, tips, log shields | Japanese. Weaknesses are icon `alt` text in the HTML. Write short own summaries with the page URL, never copy the guide. EX1 is usually the highest log rank listed |
| [NiaDB](https://meowdb.com/db/octopath-traveler-cotc) | Single-unit facts, role curation, accessory, keeper and weapon catalogues (`data/accessories/`, `data/keepers/`, `data/weapons/`) | Excerpts/facts with exact page URL in `data_source`; accessory, keeper and weapon dumps imported under a direct data-exchange agreement. **No crawling or other bulk import** without emailing contact@meowdb.com (then max 1 request / 10 s). Its Community Teams page is sourced from this repo, so it is not an independent team source |
| Reddit (`reddit-rss` MCP) | Meta, clears, mechanics discussion | Curation only, attribute URLs, no redistribution or model training (Reddit Responsible Builder Policy). RSS truncates bodies/comments and rate-limits (~1 call/min) |
| YouTube transcripts (`MCP_DOCKER`) | Creator guides | Auto-captions garble names; verify every ID |
| In-game | Final authority | Manual |

## Checks before committing

```bash
uv run pytest                 # incl. data integrity + MCP scenarios over stdio
uv run ruff check . && uv run ruff format --check .
uv run python scripts/audit_data.py
```
