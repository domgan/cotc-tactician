---
name: boss-strategy
description: >-
  Researches a COTC boss (wiki, NiaDB, Reddit, Game8), writes or corrects its boss YAML, builds an
  owner team YAML from the saved roster, and writes a readable strategy guide in docs/. Use when the
  user asks how to beat a boss, story fight, arena/tourney fight or EX rank, or wants a team and
  tactics doc for one.
---

# Boss strategy workflow

Produces three linked files: `data/bosses/<boss-id>.yaml`, `data/teams/<boss-id>-owner.yaml`,
`docs/<short-name>.md`. Game facts come only from sources (AGENTS.md); this skill is the workflow.

```
- [ ] 1. Identify the fight and check the repo
- [ ] 2. Research
- [ ] 3. Write or correct the boss YAML
- [ ] 4. Build the team from the roster
- [ ] 5. Write the team YAML and the guide
- [ ] 6. Validate
```

## 1. Identify the fight and check the repo

- Pin down the exact fight (level, quest name, rank). Variants live in separate files:
  e.g. "inner tourney / island" Aoi is `arena-aoi-ura`, not `arena-aoi`.
- `rg -il "<name>" data/bosses data/teams data/reference/community` before creating anything.
  Existing files get corrected in place; keep their id.
- Read `~/.cotc-tactician/roster.yaml` (awakening, ult level) and recent user corrections.

## 2. Research

| Source | How | Use for |
|---|---|---|
| NiaDB | WebFetch `https://meowdb.com/db/octopath-traveler-cotc/enemies/<slug>` (per-fight variants: `lyblac-2`) | HP, shields, speed, defenses, weaknesses/resistances, GL skill names, HP-threshold moves |
| Fandom wiki | WebFetch returns 403. Use the API (needs `required_permissions: ["all"]`): `curl -sL -A "Mozilla/5.0" "https://octopathtraveler.fandom.com/api.php?action=parse&page=<Page_Name>&prop=wikitext&format=json"`; find pages with `action=query&list=search&srsearch=<terms>` | Mechanics text, part/sub-pages (`{{:Page}}` includes), quest location |
| Reddit | WebSearch `r/OctopathCotC <boss> ...`, WebFetch thread URLs | Clears, timing tricks, team archetypes |
| Game8 JP | Often already in repo YAML | Turn timelines, stance cycles |

Conflict rules: in-game data (NiaDB enemy pages) beats Game8; the owner's in-game GL text beats
everything. Record conflicts in `data_notes`. Save raw downloads only under `resources/boss-intake/`
(gitignored) and delete it when done.

## 3. Boss YAML

Follow `data/bosses/_schema.yaml`; closest examples: `story-shadow-of-twin-worlds.yaml`
(multi-part, weakness sets), `arena-aoi-ura.yaml` (stances). Include stats, `weaknesses` (+
`resistances`, `weakness_sets` if they rotate), `enemies` for multi-part fights, `mechanics` with
`counter_strategy`, `hp_thresholds`, `common_mistakes`, `data_source` URLs. Community strategy goes
in `general_strategy` with attribution; never in kit fields.

## 4. Build the team

- `uv run --no-sync python scripts/roster_coverage.py --boss <boss-id>` ranks owned units by
  weaknesses hit.
- Start from the owner's main team (`docs/main-team.md`) and swap only what the fight demands.
- Account assumptions (owner-confirmed): A0 = 3 battle slots unless the roster says A2+;
  Blessing of the Lantern and Overcharge on every unit (Backsurge for support ults from the back
  row, Superburst for damaging ults; see `progression_systems.yaml` → `special_skill.overcharge`).
- Use exact kit text (`get_character` or the YAML) for every skill named; one skill per slot.
- Map each boss mechanic to a counter from the kit (shield race, damage caps, ailments, counters).

## 5. Team YAML and guide

- Team: `data/teams/<boss-id>-owner.yaml` with `boss_id`, swap columns in a header comment,
  `key_skills_used`, `speed_order`, `buff_stacking`, phase-based `turn_plan`, `verified: false`,
  `data_confidence: theoretical`, and a header line `Readable guide: docs/<name>.md`.
- Guide: follow [guide-template.md](guide-template.md). Tables for turns and loadouts; bold the
  action; plain language; a "To verify in game" checklist for every unconfirmed assumption.

## 6. Validate

```bash
uv run --no-sync python -c "from src.data_loader import DataLoader; DataLoader('./data').load_all()"
uv run --no-sync pytest -q    # run with required_permissions ["all"]; MCP scenario tests hang in the sandbox
uv run --no-sync ruff check .
```

Also confirm the team scores 8/8 owned (`src.roster.score_team_feasibility`).

## After the owner plays it

- Cleared: team `verified: true`, `data_confidence: tested`, `last_verified`, `clear_time` note;
  guide status line updated.
- Corrections from in-game text: update the character/boss YAML (drop the importer marker if a
  kit is hand-edited), the team and the guide together.
