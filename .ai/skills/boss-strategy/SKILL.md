---
name: boss-strategy
description: >-
  Researches a COTC boss (wiki, NiaDB, Reddit, Game8), writes or corrects its boss YAML, builds an
  example team YAML any player can adapt, and optionally a private strategy guide in docs/. Use when the
  user asks how to beat a boss, story fight, arena/tourney fight or EX rank, or wants a team and
  tactics doc for one.
---

# Boss strategy workflow

Produces `data/bosses/<boss-id>.yaml`, `data/teams/<boss-id>-<strategy>.yaml` and, if the user wants one, a private
`docs/<short-name>.md`. Game facts come only from sources (AGENTS.md); this skill is the workflow.

```
- [ ] 1. Identify the fight and check the repo
- [ ] 2. Research
- [ ] 3. Write or correct the boss YAML
- [ ] 4. Build the team from the roster
- [ ] 5. Write the team YAML and the guide
- [ ] 6. Check the plan (`check_team_plan`) and validate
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
| Game8 JP | Often already in repo YAML; weaknesses are icon `alt` text, so parse the raw HTML | Turn timelines, stance cycles |
| Bahamut (TW) | `forum.gamer.com.tw/C.php?bsn=36225&snA=<id>`; 夜行人 posts free-accessory clears with per-turn skills and gear | Realistic F2P clears |
| Clear videos | `yt-dlp` and `imageio-ffmpeg` in a venv under `/tmp`, then frame contact sheets | Boss HP per phase, damage per hit, action order |

Conflict rules: in-game data (NiaDB enemy pages) beats Game8; in-game GL text from a player beats
everything. Record conflicts in `data_notes`. Save raw downloads only under `resources/boss-intake/`
(gitignored) and delete it when done.

Always read the NiaDB enemy page before planning, even when the boss YAML looks complete. Job tower bosses are
`trial-great-<job>` (also `trial-warrior-v`, `trial-older-great-merchant`, `trial-younger-great-merchant`); EX2 is the
Lv110 row. In the ability list, look for lines where the boss removes its own protection or changes its weakness.

## 3. Boss YAML

Follow `data/bosses/_schema.yaml`; closest examples: `story-shadow-of-twin-worlds.yaml`
(multi-part, weakness sets), `arena-aoi-ura.yaml` (stances). Include stats, `weaknesses` (+
`resistances`, `weakness_sets` if they rotate), `enemies` for multi-part fights, `mechanics` with
`counter_strategy`, `hp_thresholds`, `common_mistakes`, `data_source` URLs. Community strategy goes
in `general_strategy` with attribution; never in kit fields.

## 4. Build the team

- `uv run --no-sync python scripts/roster_coverage.py --boss <boss-id>` ranks owned units by
  weaknesses hit.
- Start from the closest example team (`get_team`, e.g. `manual-noel-absorption` or `manual-saga-ffx`) and swap
  only what the fight demands.
- Protect the front row on turns 1-2 before stacking buffs, and note which defenses act before a faster boss.
- Does the boss have to act to end an immunity phase? A broken boss can't act, so it keeps the immunity (Dancer tower EX2:
  every hit did 1 damage until she had one full turn unbroken).
- A unit that spends 3 BP usually can't do it again next turn (`check_team_plan` counts this). Give Max Boost to the skill that gains most, such as one that activates twice.
- Build on what is confirmed for the content type. Towers: no support ally summons, and some halve the maximum SP.
  Check every planned skill's SP cost against that.
- Plan for a second break: the clears so far needed one more often than the first plan expected.
- Check the gauge before planning a Backsurge (needs 200%). Rikku starts at 100% and can't do it on turn 3.
- Write account assumptions into `requirements`: A0 = 3 battle slots (Lantern skill included) unless the roster says A2+;
  6★ and the highest Lantern level where the plan needs them;
  Blessing of the Lantern and Overcharge on every unit (Backsurge for support ults from the back
  row, Superburst for damaging ults; see `progression_systems.yaml` → `special_skill.overcharge`).
- Use exact kit text (`get_character` or the YAML) for every skill named; one skill per slot.
- Map each boss mechanic to a counter from the kit (shield race, damage caps, ailments, counters).
- Count follow-up attacks in shield math: list providers in the chosen front row
  (`search_skill_effects` pattern `follow-up|pursuit`) and apply `data/reference/follow_up_attacks.yaml`
  (once per action, who attacks, row rules, counters).
- Job towers: only `allowed_jobs` can enter and `required_character_ids` must be in the party. `plan_team_for_boss`
  applies both; check them yourself when picking units another way.

### Gear

Choose gear after the skills, to fill what the kits leave open (survival, SP, Damage Limit, speed).

- Weapons: `plan_team_for_boss` returns `enemy_realm`, which says whether Hell or Hallow soul weapons fit. Then
  `search_weapons` by type and `get_weapon` for tiers and soul slots. For Fortune weapons and soul choice, call
  `get_soul_weapon_guide`: their listed attack is without souls.
- Accessories: `search_accessories` by effect. `owned` is known only for A4 accessories.
- Pets: `search_keepers` with `ready_by_turn` set to the turn the plan needs the effect.
- The roster does not track weapons, general accessories or pets. Name a best pick and an easier alternative for each
  important slot, and never write as if the player owns them.

## 5. Team YAML and guide

- Team: `data/teams/<boss-id>-<strategy>.yaml` with `boss_id`, `requirements`, swap columns in a header comment,
  `key_skills_used`, exact items in `weapons` / `accessories` / `keepers` (generic wants in
  `accessory_requirements`), `speed_order`, `buff_stacking`, phase-based `turn_plan`, `verified: false`,
  `data_confidence: theoretical`.
- Guide: follow [guide-template.md](guide-template.md). Tables for turns and loadouts; bold the
  action; plain language; a "To verify in game" checklist for every unconfirmed assumption.

## 6. Check the plan and validate

Call `check_team_plan` with the lineup, loadouts and every planned turn before showing the plan. Fix each error and check
again. Add gauge and BP from passives, accessories and allies under `starting_gauge` and `gains`, or the tool will report
mistakes that aren't there. It doesn't check damage, survival, turn order or SP.

```bash
uv run --no-sync python -c "from src.data_loader import DataLoader; DataLoader('./data').load_all()"
uv run --no-sync pytest -q    # run with required_permissions ["all"]; MCP scenario tests hang in the sandbox
uv run --no-sync ruff check .
```

Also confirm the team scores 8/8 owned (`src.roster.score_team_feasibility`).

## After a player tries it

- Cleared: team `verified: true`, `data_confidence: tested`, `last_verified`, `clear_time` note;
  guide status line updated.
- Corrections from in-game text: update the character/boss YAML (drop the importer marker if a
  kit is hand-edited), the team and the guide together.
