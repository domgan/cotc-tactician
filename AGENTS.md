# AGENTS.md — Architecture Guide for AI Agents

This document describes the COTC Tactician architecture for AI coding assistants and agents working on this codebase.

## Critical Design Principle

**THE LLM KNOWS NOTHING ABOUT COTC**

Most game knowledge must come from human-curated data files. The LLM:
- ❌ CANNOT invent character names, skills, or stats
- ❌ CANNOT invent boss mechanics or strategies
- ❌ CANNOT assume meta or balance knowledge
- ✅ CAN reason over provided data
- ✅ CAN identify patterns and synergies from explicit data
- ✅ CAN propose team compositions using only provided characters

When modifying this codebase:
- Never add game-specific knowledge to code
- All game facts must be stored in `data/*.yaml` files
- Treat most `[HUMAN-REQUIRED]` fields as opaque—don't generate values

## Project Structure

```
cotc-tactician/
├── src/
│   ├── __init__.py         # Package init
│   ├── models.py           # Pydantic models for all entities
│   ├── paths.py            # Data and vector index locations (env overrides)
│   ├── data_loader.py      # YAML loading and validation
│   ├── text_search.py      # Regex and name matching for kits, catalogues and notes
│   ├── vector_store.py     # ChromaDB wrapper
│   ├── retrieval.py        # Retrieval service (combines loader + vectors)
│   ├── prompts.py          # System prompt and templates
│   ├── pipeline.py         # Main reasoning pipeline
│   ├── roster.py           # Player roster load/save + team feasibility
│   ├── roster_ui/          # Local web UI (cotc-tactician roster-ui)
│   ├── team_guide.py       # Builds get_team_building_guide from data/reference YAML
│   ├── community_notes.py  # Search over data/reference/community
│   ├── serializers.py      # JSON shapes the MCP tools return
│   ├── planning.py         # Team planning and buff coverage (no MCP code)
│   ├── soul_weapons.py     # Enemy realm and soul slots from soul_weapons.yaml
│   ├── mcp_server.py       # MCP server startup and logging
│   ├── mcp_tools/          # MCP tools by topic; app.py holds the server object and data access
│   └── main.py             # CLI entry point
├── config/
│   └── roster.example.yaml # Example player roster template
├── scripts/
│   ├── import_*.py         # Importers (characters, skills, adversary log, accessories, keepers, weapons)
│   └── audit_data.py       # Reports data gaps
├── data/
│   ├── characters/         # Character YAML files (260+ from CSV import)
│   ├── bosses/             # Boss YAML files
│   ├── teams/              # Team composition YAML files
│   ├── accessories/        # Generated catalogue + hand-edited overrides
│   ├── keepers/            # Generated pet catalogue + hand-edited overrides
│   ├── weapons/            # Generated weapon catalogue + hand-edited overrides
│   └── reference/          # Reference data (elements, weapons, etc.)
├── resources/              # Source data files
│   └── Character List all.csv  # Community spreadsheet export
├── pyproject.toml
├── README.md
└── AGENTS.md               # This file
```

## Key Components

### 1. Models (`src/models.py`)

Pydantic models for all game entities:

- `Character`: Player characters with skills, roles, synergies
- `Boss`: Enemy encounters with mechanics, weaknesses, phases
- `Team`: Proven team compositions for specific bosses
- `PlayerRoster` / `RosterEntry`: Saved player ownership + investment (awakening, AU, ult)

Each model has:
- `get_embedding_text()`: Returns text for vector embedding
- `get_metadata()`: Returns metadata for vector store filtering

### 2. Data Loader (`src/data_loader.py`)

Loads YAML files from disk:

```python
loader = DataLoader("./data")
characters, bosses, teams = loader.load_all()
```

Skips files starting with `_` (schemas, templates, examples).

### 2b. CSV Import Script (`scripts/import_characters_from_csv.py`)

Converts community spreadsheet data to YAML:

```bash
# Dry run to see what would be created
python scripts/import_characters_from_csv.py --dry-run

# Import all characters
python scripts/import_characters_from_csv.py

# Overwrite existing files
python scripts/import_characters_from_csv.py --overwrite
```

**Note**: CSV import only provides base data (stats, weakness coverage, tier ratings).
Use `merge_character_stats_from_csv.py` to refresh stats on existing YAML without wiping curated fields.
Skills and passives are added by `import_skills_from_markdown.py`.

Default CSV path: newest `resources/Character List/*_all.csv` (277 characters).

### 2b1. Character Index Import (`scripts/import_character_index.py`)

Reads the community Character Index spreadsheet (newer than the Notion export, no skill names):

```bash
D="resources/Character Index <date>"
uv run python scripts/import_character_index.py extract --xlsx <file.xlsx> --dir "$D"
uv run python scripts/import_character_index.py releases --dir "$D"        # JP/GL release dates
uv run python scripts/import_character_index.py new-characters --dir "$D"  # never overwrites
uv run python scripts/import_character_index.py missing-ex --dir "$D"      # EX skills for kits without one
```

`gl_released`: `true` on Global, `false` JP only at the export date, `null` not listed (mostly launch and 3-4★ units).
Re-run `releases` with each new export. Existing kits are already the GL version; the sheet's "Global Unique Kits" tab is a
cross-check, not an import source.

### 2b2. Stats Merge Script (`scripts/merge_character_stats_from_csv.py`)

Updates stats/tiers/progression flags on existing YAML, editing only the lines of fields whose value changed.
Does not touch skills, passives, roles, manual notes or `data_source`. Check the dry run first: the CSV is older than
some hand-made corrections and would revert them.

```bash
uv run python scripts/merge_character_stats_from_csv.py --dry-run
uv run python scripts/merge_character_stats_from_csv.py
```

### 2c. Skill Import Script (`scripts/import_skills_from_markdown.py`)

Parses Notion markdown exports to extract skills and passives (matches `## Support Skills` and `## Passive Skills`):

```bash
# Import skills for all characters
uv run python scripts/import_skills_from_markdown.py

# Dry run
python scripts/import_skills_from_markdown.py --dry-run

# Import specific character
python scripts/import_skills_from_markdown.py --character "Richard"
```

**Note**: The markdown files must be in `resources/Character List/` as Notion exports.
Roles still need manual assignment based on skill analysis.

The parser walks the nested `<aside>` tree: headed children with the same/no name are
upgrades (`upgrades`, 6★ → `limit_break_upgrade`), differently named children are separate
entries, headerless children are glossary terms (`unique_mechanics`) or skill meta (`notes`).
Tier tags like `(Initial)`, `(3★)`, `(EX)` go to `unlock_tier`, never `name`. Only the region
below `# Skills - parsed from markdown` is rewritten; hand-edited kits must drop that marker.
Verify with `uv run python scripts/audit_data.py`.

**Shared data is written for any player.** Example teams state what they need in `requirements`; personal results are
evidence ("player test, GL, date"), never assumptions. Keep one player's plans in private guides (gitignored `docs/`).

Data gaps, priorities and source limits: `docs/CURATION.md` (numbers from `scripts/audit_data.py`).

Boss research → boss YAML + example team (+ optional private guide in `docs/`): follow `.ai/skills/boss-strategy/SKILL.md`.
`scripts/roster_coverage.py --boss <id>` ranks owned characters by boss weaknesses hit (job towers: allowed jobs only).

**NiaDB (meowdb.com)** is allowed as a curation reference for single units (facts/excerpts
with the exact page URL in `data_source`), and for the accessory, keeper and weapon catalogues under the repo's
data-exchange agreement (`scripts/import_accessories_from_csv.py`, `scripts/import_keepers_from_csv.py`,
`scripts/import_weapons_from_csv.py`). Do not crawl NiaDB without permission.

**Accessories, keepers (pets) and weapons** live in generated `data/accessories/catalog.yaml`,
`data/keepers/catalog.yaml` and `data/weapons/catalog.yaml`. Never edit those: put IDs, owners and aliases in the `overrides.yaml`
next to them and re-run the importer. Add an alias only with evidence that it is the same item.
Team slots name exact items in `accessories` / `keepers` / `weapons`; generic wants stay in `accessory_requirements`.

**Weapons**: upgrades I-IV are `tiers` of one weapon. Rank by `grade_factor`, then attack; never calculate damage from
grade, because the formula and enemy grades are unknown. `data/reference/soul_weapons.yaml` lists which bosses are Hell,
Hallow or living-world enemies. Add a boss there only with a source or a player's confirmation; EX versions follow the base.

**Edit data YAML with small text changes.** Never load and re-dump a whole file:
it re-indents and re-wraps lines and buries the real change. Check `git diff --stat` afterwards.

### 2d. Adversary Log Import Script (`scripts/import_adversary_log_from_csv.py`)

Imports boss data from community spreadsheet CSV exports:

```bash
# Dry run to see what would be created
python scripts/import_adversary_log_from_csv.py --dry-run

# Import all bosses
python scripts/import_adversary_log_from_csv.py

# Overwrite existing files
python scripts/import_adversary_log_from_csv.py --overwrite
```

**Source files** (in `resources/Adversary Log/`):
- `EN OT_ COTC _ Adversary Log Enemy Index - Lv. 1~.csv`
- `EN OT_ COTC _ Adversary Log Enemy Index - Lv. 25~.csv`
- `EN OT_ COTC _ Adversary Log Enemy Index - Lv. 50~.csv`
- `EN OT_ COTC _ Adversary Log Enemy Index - Lv. 75~.csv`
- Corresponding `Fight Notes.csv` files with strategy tips

**CRITICAL: EX Variant File Structure**

Each boss with EX variants requires **SEPARATE YAML FILES** for RAG indexing:
```
adversary-francesca-the-actress.yaml      # Base (Rank 1-3)
adversary-francesca-the-actress-ex1.yaml  # EX1 variant
adversary-francesca-the-actress-ex2.yaml  # EX2 variant
adversary-francesca-the-actress-ex3.yaml  # EX3 variant
```

**DO NOT put EX stats in comments** - they won't be indexed by RAG!

Each EX file must have:
- `base_boss_id`: References the base boss file
- `ex_rank`: `ex1`, `ex2`, or `ex3`
- `shield_count`: The actual shield count for that EX rank
- `hp`: The actual HP for that EX rank (from CSV)
- `speed`: The actual speed for that EX rank (from CSV)
- `actions_per_turn`: Usually 2 for EX1/EX2, 3 for EX3
- `general_strategy`: EX-specific strategy notes

See `data/bosses/arena-gertrude-ex1.yaml` for the canonical example.

### 3. Vector Store (`src/vector_store.py`)

ChromaDB wrapper with three collections:
- `characters`: Semantic search for characters
- `bosses`: Semantic search for bosses
- `teams`: Semantic search for team compositions

Key methods:
```python
store.index_all(characters, bosses, teams)
store.search_characters(query, n_results=10)
store.search_bosses(query, n_results=5)
store.search_teams(query, n_results=5)
```

### 4. Retrieval Service (`src/retrieval.py`)

High-level retrieval combining exact matches and semantic search:

```python
service = RetrievalService(data_dir, vector_store)
service.initialize()

# Get context for team composition
context = service.retrieve_context_for_boss(
    boss_id="example-boss",
    available_character_ids=["char1", "char2"]
)
```

### 5. Prompts (`src/prompts.py`)

Contains:
- `SYSTEM_PROMPT`: Enforces data-only reasoning
- `USER_PROMPT_TEMPLATE`: Structures context for LLM
- `OUTPUT_SCHEMA`: Expected JSON output format
- Formatting functions for each entity type

### 6. Pipeline (`src/pipeline.py`)

Main reasoning flow:

```python
pipeline = ReasoningPipeline(retrieval_service, llm_client)

result = pipeline.compose_team(
    boss_id="example-boss",
    available_character_ids=["char1", "char2"]
)
```

Supports two LLM backends:
- `OpenAIClient`: Uses OpenAI API
- `OllamaClient`: Uses local Ollama

`compose --json` and `info` print only JSON on stdout; progress and logs go to stderr. Failed commands exit with 1.

CLI `compose` auto-loads `~/.cotc-tactician/roster.yaml` when `--chars` is omitted.

### 7b. Player Roster (`src/roster.py`)

Optional per-player ownership file at `~/.cotc-tactician/roster.yaml` (`COTC_ROSTER_FILE` override).

```python
from src.roster import (
    resolve_roster,
    battle_skill_slot_count,
    score_team_feasibility,
    teams_for_roster,
)

# filter_ids None = no roster filter (full character pool)
filter_ids, roster = resolve_roster(None, known_ids=known_character_ids)

# Awakening 0-1 → 3 battle slots; awakening 2+ → 4 (4th unlocks at Stage II)
slots = battle_skill_slot_count(entry.awakening)
```

Key behaviors:
- **Lenient load**: unknown character IDs dropped with warnings
- **Strict write**: upsert/save rejects unknown IDs
- **Invalid file**: reads report `error` and act as if there were no roster; writes refuse, so a typo can't wipe the
  roster. Code that saves must load with `_read_roster_file`, never `load_roster`
- **No in-memory cache**: disk read fresh on each MCP/CLI call
- **Feasibility scoring**: proven teams ranked by owned chars + investment gaps

Primary UX: `cotc-tactician roster-ui` (FastAPI + static HTML in `src/roster_ui/`).

### 7c. Team Guide (`src/team_guide.py`)

Builds the dict returned by `get_team_building_guide` from `llm_guidelines.yaml` (party structure, role
priorities, **skill_loadout_guidance**, common mistakes) and `ex_mechanics.yaml` (EX scaling). Read on every call.

### 8. MCP Server (`src/mcp_server.py`, `src/mcp_tools/`)

Alternative interface using Model Context Protocol (MCP) for Cursor/Claude integration.
Instead of using paid LLM APIs, you can use Claude in Cursor as the reasoning engine.

**Start the MCP server:**
```bash
cotc-tactician mcp-serve
```

**Configure Cursor** by adding to `~/.cursor/mcp.json`:
```json
{
  "mcpServers": {
    "cotc-tactician": {
      "command": "cotc-tactician",
      "args": ["mcp-serve"]
    }
  }
}
```

**Available MCP Tools:**

| Tool | Description |
|------|-------------|
| `get_team_building_guide` | **CALL FIRST** - Party structure, roles, skill loadout rules, EX scaling |
| `search_skill_effects` | Regex search over kit text (skills/TP/EX/ultimate/passives/A4); roster-default. Use for effect needs: Def down, Res down, Damage Limit, taunt, BP |
| `search_accessories` | Regex search over `data/accessories/catalog.yaml` (effect/name/alias); A4 `owned` from roster, general items have no ownership field |
| `get_accessory` | Exact/alias/owner lookup for one accessory (e.g. `"Bargello's A4"`); returns all candidates when ambiguous |
| `search_keepers` | Regex search over `data/keepers/catalog.yaml` (pet effect/name/nickname); `ready_by_turn` filters by preparation time at keeper Lv10; no ownership |
| `get_keeper` | Pet lookup by ID, name or nickname (e.g. `"Meowguste"`); `effect_note` marks pets whose effect is not in the source |
| `search_weapons` | Weapons by type, attack, effect or enemy kind (`strong_against`), ranked by grade then attack; `arena=true` ranks by attack; no ownership |
| `get_weapon` | One weapon with all upgrade tiers, by ID, name or alias (a tier in the name is ignored) |
| `search_community_notes` | Regex/character search over `data/reference/community/*.yaml` (meta, stacking rules, investment priority); results are `community_unverified` |
| `search_characters` | Semantic search over names/roles/notes/weakness coverage (no skill text); roster-default |
| `get_character` | Full kit incl. `unlock_tier`, upgrades, glossary (`unique_mechanics`), buff/debuff categories; `investment.battle_skill_slots` when roster configured |
| `find_by_weakness` | Characters covering weaknesses, strongest JP tier first; roster-default |
| `list_by_tier` | Characters by tier rating (S+, S, A, etc.); roster-default |
| `list_by_role` | Exact match on curated `roles` (many are still empty); roster-default |
| `find_tanks_by_type` | Curated `tank_type`; roster-default |
| `get_proven_teams` | Short team summaries (members, `requirements`), most playable first when a roster is configured |
| `get_team` | One example team in full: turn plan, buff stacking, substitute notes, risks |
| `list_all_character_ids` | List all available character IDs |
| `get_database_stats` | Get indexed entity counts |
| `search_bosses` | Search for bosses by description |
| `get_boss` | Get full boss details (mechanics with triggers and effects, weakness sets, HP thresholds, entry rules, strategy) |
| `list_all_boss_ids` | List all available boss IDs |
| `get_soul_weapon_guide` | Souls, slots per series and tier, and how to build a Fortune weapon |
| `plan_team_for_boss` | Team planning: proven_teams, weakness/role picks, `enemy_realm` (which soul weapons fit), `skill_loadout_guidance` |
| `get_my_roster` | Get saved roster — **call before personalized planning** |
| `set_roster_characters` | Upsert owned characters + investment (awakening/AU/ult) |
| `remove_roster_characters` | Remove characters from saved roster |
| `import_roster_yaml_content` | Import roster from YAML (replace or merge) |

Character list tools return `{roster_applied, recommendation_pool, characters|results}`.
The server re-checks `data/` on every call (stat-based fingerprint) and reloads/reindexes
when YAML changed, so edits apply without restarting `mcp-serve`. Adding or renaming
**tools** still needs an MCP server restart in Cursor.

**Roster filtering (`plan_team_for_boss`, `get_proven_teams`, etc.):**

| Field | Meaning |
|-------|---------|
| `roster_applied: true` | Saved roster loaded; recommendations limited to owned IDs |
| `roster_applied: false` | No roster file or empty — **full database** (not a bug) |
| `recommendation_pool: "roster"` | Weakness/role picks are owned characters only |
| `recommendation_pool: "full_database"` | Picks may include units the player does not own |

Always check `roster_applied` / `recommendation_pool` before treating `recommended_characters`
as owned. When unfiltered, call `get_my_roster()` or pass `available_characters` explicitly.

**Roster UX:** Primary input is `cotc-tactician roster-ui` (local FastAPI web UI).
File: `~/.cotc-tactician/roster.yaml` (`COTC_ROSTER_FILE` override). MCP tools auto-apply
the saved roster when `available_characters` is omitted; explicit param overrides per call.
No in-memory roster cache — disk is read fresh on each invocation.

**Skill loadout recommendations (agents using MCP or compose):**

Character YAML lists the **full kit** — not what to equip. Each character has **3–4 battle
skill slots** depending on **their** roster awakening (A0–A1 = 3, A2+ = 4). Ultimate and EX are
**separate** from battle slots. The Lantern (TP) **skill takes a slot** like any other; its passive does not.

The roster does not track 6★ or Lantern levels, because both are cheap next to awakening. Assume they are done and
name the ones a plan depends on in `requirements`.

When recommending loadouts:
- Assign **one skill per slot**, each with a distinct job (break, heal, buff, debuff, utility)
- **Never** list multiple upgrade tiers of the same line as equipped (e.g. Swift Stab + Quad Shredder)
- Use `investment.battle_skill_slots` from roster or `get_character` — do not assume 4 for everyone
- Prefer proven team `key_skills_used` (from `get_team`) when present (intentional loadouts, not full kits)
- See `skill_loadout_guidance` in `get_team_building_guide` / `plan_team_for_boss` output

Compose pipeline `OUTPUT_SCHEMA` uses `equipped_skills` (slot assignments), not flat skill lists.

**MCP scenario tests (`tests/mcp_scenarios/*.yaml`):**

Each scenario has two halves:
- `steps` + `expect`: deterministic tool calls checked by `tests/test_mcp_scenarios.py`,
  which spawns `python -m src.mcp_server` over stdio with the fixture roster
  (`tests/mcp_scenarios/roster.yaml`, or no roster when `roster: none`). Assertions:
  `equals`, `includes_ids`, `excludes_ids`, `ids_owned`, `min_items`, `min_value`, `contains_text`,
  `not_contains_text`, `max_chars` (dotted paths, `*` fans out). Run: `uv run pytest tests/test_mcp_scenarios.py`.
- `agent_prompt` + `agent_checks`: for an agent driving the **live** `cotc-tactician` MCP in
  Cursor against the user's real roster. The agent sends each prompt to itself (tool calls
  only, no file reads of data/), then grades its own transcript against every
  `agent_checks` line and reports pass/fail per check with the tool output it relied on.

When adding a tool or changing a contract, add or update a scenario. Put tools in the matching `src/mcp_tools/`
module and logic outside it. Lists return summaries and a `get_*` tool returns the details: replies fill the agent's
context, so check their size.

**How it works:**
1. Claude in Cursor calls these tools to retrieve game data
2. Tools return structured JSON from the human-curated data files
3. Claude reasons about team composition using its native intelligence
4. No custom prompts needed - Claude handles the reasoning

## Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DATA FLOW                                      │
└─────────────────────────────────────────────────────────────────────────────┘

1. USER INPUT
   boss_id="tikilen" OR description="Boss with party-wide nuke..."

2. RETRIEVAL
   ┌─────────────┐     ┌─────────────┐
   │ DataLoader  │────►│ YAML Files  │
   └──────┬──────┘     └─────────────┘
          │
          ▼
   ┌─────────────┐     ┌─────────────┐
   │ VectorStore │────►│ ChromaDB    │
   └──────┬──────┘     └─────────────┘
          │
          ▼
   ┌─────────────────────────────────────┐
   │ Context:                            │
   │   - boss: Boss | None               │
   │   - similar_bosses: list[Boss]      │
   │   - proven_teams: list[Team]        │
   │   - candidate_characters: list[Char]│
   └─────────────────┬───────────────────┘
                     │
3. PROMPT ASSEMBLY   │
                     ▼
   ┌─────────────────────────────────────┐
   │ System Prompt: "You know nothing..."│
   │ User Prompt: formatted context      │
   │ Output Schema: JSON structure       │
   └─────────────────┬───────────────────┘
                     │
4. LLM REASONING     │
                     ▼
   ┌─────────────────────────────────────┐
   │ LLM (Ollama or OpenAI)              │
   │   - Analyzes mechanics              │
   │   - Matches characters to roles     │
   │   - Proposes teams                  │
   │   - Explains reasoning              │
   └─────────────────┬───────────────────┘
                     │
5. OUTPUT            │
                     ▼
   ┌─────────────────────────────────────┐
   │ Structured JSON:                    │
   │   - boss_analysis                   │
   │   - proposed_teams                  │
   │   - data_gaps                       │
   │   - additional_notes                │
   └─────────────────────────────────────┘
```

## Adding New Features

### Adding a New Entity Type

1. Add Pydantic model in `src/models.py` with:
   - All fields with proper types
   - `get_embedding_text()` method
   - `get_metadata()` method

2. Add YAML schema in `data/[entity_type]/_schema.yaml`

3. Add template in `data/[entity_type]/_template.yaml`

4. Add loading method in `src/data_loader.py`

5. Add collection in `src/vector_store.py`

6. Add retrieval methods in `src/retrieval.py`

### Adding a New LLM Provider

1. Create client class implementing the `LLMClient` protocol:

```python
class MyLLMClient:
    def chat(self, system_prompt: str, user_prompt: str) -> str:
        # Your implementation
        pass
```

2. Add to `src/pipeline.py`

3. Register it in `LLM_CLIENTS` in `src/main.py`

### Modifying the Prompt

Edit `src/prompts.py`:
- `SYSTEM_PROMPT`: Core instructions (be careful—this enforces data-only reasoning)
- `USER_PROMPT_TEMPLATE`: How context is formatted
- `OUTPUT_SCHEMA`: Expected JSON structure
- Formatting functions: How entities are serialized

## Testing Considerations

- Use the `_example-*.yaml` files for testing
- Vector store can use in-memory mode (no persist_directory)
- Mock LLM clients for unit tests

## Future Agent Evolution

The current linear pipeline can evolve to agents:

### Current: Linear Pipeline
```
Parse → Retrieve → Assemble → LLM → Output
```

### Future: Agent with Tools
```python
@tool
def search_bosses(query: str) -> list[Boss]:
    """Find bosses matching description."""
    pass

@tool
def search_characters(requirements: dict) -> list[Character]:
    """Find characters matching role/element/weapon requirements."""
    pass

@tool
def get_proven_teams(boss_id: str) -> list[Team]:
    """Get verified team compositions for a boss."""
    pass
```

### LangGraph Integration

The pipeline maps directly to LangGraph nodes:

```python
graph = StateGraph(CompositionState)

graph.add_node("parse_input", parse_input)
graph.add_node("retrieve_context", retrieve_context)
graph.add_node("analyze", analyze_with_llm)
graph.add_node("propose_teams", propose_teams)
graph.add_node("validate", validate_composition)
graph.add_node("refine", handle_feedback)

# Add edges including loops for refinement
```

## Key Data Fields

### Character Model

Key fields for team composition:
- `weakness_coverage`: List of weaknesses this character can hit (weapons + elements)
- `roles`: Functional roles (tank, healer, buffer, debuffer, breaker, dps)
- `job`: Character class (determines primary weapon)
- `influence`: Character influence type (wealth, power, fame, domination, opulence, approval)
- `origin`: Where character comes from (Orsterra, Solistia, crossover worlds)
- `gl_tier` / `jp_tier`: Community tier ratings

### Progression Systems

See `data/reference/progression_systems.yaml` for details:
- **Awakening Stages (0-4)**: Stat bonuses, Stage II unlocks 4th skill slot, Stage IV gives A4 accessory
- **Limit Break (6★)**: Allows Lv120, may upgrade skills/passives
- **Blessing of the Lantern**: Unlocks TP passive and TP skill

### Weapon/Element Naming

Use these exact values (from community spreadsheet):
- Weapons: `sword`, `polearm`, `dagger`, `axe`, `bow`, `staff`, `tome`, `fan`
- Elements: `fire`, `ice`, `lightning`, `wind`, `light`, `dark`

Note: "Polearm" not "Spear", "Lightning" not "Thunder"

## Reference Files (Game Mechanics)

The `data/reference/` directory contains verified game mechanics knowledge:

| File | Purpose |
|------|---------|
| `damage_mechanics.yaml` | Damage formulas, multipliers, crit rules |
| `break_mechanics.yaml` | Break state, timing, shield shaving, turn order |
| `buff_categories.yaml` | 6 buff/6 debuff brackets, 30% caps, stacking rules |
| `turn_timing.yaml` | Buff activation timing, speed tuning, priority skills |
| `healing_mechanics.yaml` | Healing vs Regen scaling, top healers |
| `status_ailments.yaml` | Bleed, Poison, Burning effects |
| `meta_strategies.yaml` | Speedclear vs Turtle meta, team building principles |
| `roles.yaml` | PDPS, EDPS, Tank, Healer, Buffer, Debuffer, Breaker |
| `elements.yaml` | Element types and weakness order |
| `weapons.yaml` | Weapon types and primary jobs |
| `soul_weapons.yaml` | Which enemies are Hell / Hallow / living world; souls, slots per series, Fortune weapon builds |
| `jobs.yaml` | Job classes and their primary weapons |
| `progression_systems.yaml` | Awakening, Limit Break, Blessing of Lantern |
| `ex_mechanics.yaml` | EX fight mechanics (Adversary Log), HP scaling, auras |
| `survival_strategies.yaml` | Tank archetypes (provoke, dodge, cover, HP barrier) |
| `damage_stacking.yaml` | 5 multiplicative damage categories for speedkill |
| `auto_battle.yaml` | Auto-battle skill choice, team-building rules, player test log |
| `follow_up_attacks.yaml` | Follow-up (追撃) rules: who attacks, triggers, shields, counters |
| `llm_guidelines.yaml` | **CRITICAL** - Party structure (8 chars), skill loadout rules, roster behavior, EX scaling |

### Key Mechanics Summary

**Damage Multipliers:**
- Weakness: 2.5x
- Break: 2x
- Weakness + Break: **5x** (THE damage window)
- Crit: +25% (physical only)

**Buff/Debuff Rules:**
- 6 brackets each, 30% cap per bracket
- **Delayed activation**: Takes effect at START of next unit's turn
- Max duration: 9 turns

**Ultimate Overcharge (unlocked per unit, seen from ultimate Lv10; list it in a team's `requirements`):**
- Gauge fills to 200% (2 bars); spending both bars triggers:
- Superburst (damaging ultimates): about 1.5x damage
- Backsurge (support ultimates): cast from the back row while the paired front-row ally still acts
- Details: `progression_systems.yaml` → `special_skill.overcharge`

**Break Window:**
- Lasts 2 turns (break turn + next turn)
- Enemy cannot act, takes 2x damage
- After break: enemy acts FIRST

### EX Fight (Adversary Log) Schema

EX fights are enhanced rematches of bosses with increased difficulty.

**CRITICAL: Each EX variant requires its OWN YAML file for RAG indexing!**

```
data/bosses/
  adversary-sazantos.yaml      # Base (Rank 1-3)
  adversary-sazantos-ex1.yaml  # EX1 variant  
  adversary-sazantos-ex2.yaml  # EX2 variant
  adversary-sazantos-ex3.yaml  # EX3 variant
```

**DO NOT put EX stats in comments** - they won't be indexed by RAG!

**Boss EX File Fields:**
- `id`: Must include EX suffix (e.g., `adversary-sazantos-ex3`)
- `display_name`: Include EX rank (e.g., `"Sazantos EX3"`)
- `base_boss_id`: Links EX variant to base boss (e.g., `adversary-sazantos`)
- `ex_rank`: `ex1`, `ex2`, or `ex3`
- `shield_count`: Actual shield count for this EX rank (from CSV)
- `hp`: Actual HP for this EX rank (from CSV)
- `speed`: Actual speed for this EX rank (from CSV)
- `actions_per_turn`: 2 for EX1/EX2, 3 for EX3
- `provoke_immunity`: `true` for most EX bosses
- `general_strategy`: EX-specific strategy notes

**EX Rank Scaling (typical):**
- EX1: ~2x HP, +50 speed, 2 actions/turn
- EX2: ~3x HP, +100 speed, 2-3 actions/turn  
- EX3: ~5x HP, +150 speed, 3 actions/turn, extreme difficulty

**Example EX3 file structure:**
```yaml
id: adversary-sazantos-ex3
display_name: "Sazantos EX3"
content_type: adversary_log
difficulty: extreme

# EX VARIANT INFO - Critical for get_ex_variants tool!
base_boss_id: adversary-sazantos
ex_rank: ex3
actions_per_turn: 3
provoke_immunity: true

# Actual stats (indexed by RAG)
shield_count: 22
hp: 2242594
speed: 312

# EX3-specific strategy
general_strategy: |
  EX3 variant - MAXIMUM DIFFICULTY.
  - Speedkill (Solon + Primrose EX) or full turtle
  - Stack all buff/debuff categories to 30%
  - Fiore EX Cover or dodge tank essential
  Recommended HP per character: 4000+
```

**Job towers** (`content_type: tower`, ids `tower-<job>-f5-ex` / `-ex2`): set `allowed_jobs`, and
`required_character_ids` when a character must be in the party to enter. The planner then limits every
recommendation and universal team to those jobs. Support allies can't be summoned in towers (player, GL), so never
plan around Stia's summon passive there.

**Aura Mechanics:**
```yaml
auras:
  - name: "Counter Stance"
    trigger: "Break recovery"
    active_indicator: "Purple flame"
    weakness_changes:
      locked: [sword, polearm]
      unlocked: [light]
    counter_trigger: "Hitting locked weakness"
    counter_effect: "+1 action next turn"
    removal_condition: "Break"
```

### Tank Types

Character schema now includes `tank_type` enum:

- `provoke`: Draw single-target attacks (Gilderoy, Serenoa)
- `dodge`: Evade via Sidestep (H'aanit EX, Canary, Tressa)
- `cover`: Intercept attacks for allies (Fiore EX only)
- `hp_barrier`: Create HP shields (Sazantos, Temenos)
- `none`: Not a tank

### Buff/Debuff Categories for Damage Stacking

Character and Team schemas now track which damage stacking categories are covered:

**5 Multiplicative Categories:**
1. Active Skills (cap 30%)
2. Passives/Equipment (cap 30%)
3. Ultimate (varies, Solon = 100% potency)
4. Pets (varies)
5. Divine Beast (varies)

**Character Schema:**
```yaml
buff_categories:
  active:
    - type: phys_atk_up
      value: 30
      source_skill: "Master's Cheer"
  passive:
    - type: sword_damage_up
      value: 15
      source_passive: "Sword Affinity"
  ultimate:
    - type: potency_up
      value: 100
      source_skill: "Ultimate"
```

**Team Schema:**
```yaml
survival_strategy: dodge_tank  # or provoke_tank, cover_tank, turtle, speedrun
target_ex_rank: ex3
minimum_hp_recommended: 4000
buff_category_coverage:
  active_atk_up: 30
  active_def_down: 30
  ultimate_potency: 100
```

## Common Pitfalls

1. **Don't hardcode game data**: All game facts go in YAML files
2. **Don't trust LLM game knowledge**: It knows nothing about COTC
3. **Keep embedding text focused**: Include only searchable content
4. **Validate data confidence**: Flag low-confidence recommendations
5. **Test with empty data**: System should gracefully handle missing data
6. **CSV-imported characters are incomplete**: They need skills, passives, and roles added manually
7. **Listing full skill kits as loadouts**: Character data has all tiers — recommend one skill per battle slot only
8. **Assuming 4 skill slots for everyone**: Slot count is per-character from roster awakening (A0–A1 = 3)
9. **Ignoring `roster_applied`**: When false, `plan_team_for_boss` recommendations are the full database, not owned units

## Environment Setup

See [README.md](README.md) for setup instructions.
