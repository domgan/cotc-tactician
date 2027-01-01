# COTC Tactician

AI-powered team composition assistant for **Octopath Traveler: Champions of the Continent**.

A local-first prototype combining human-editable game knowledge, vector-based semantic retrieval, and LLM-powered reasoning for team composition.

## Core Design Principle

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  THE LLM KNOWS NOTHING ABOUT COTC                                           │
│                                                                             │
│  All character names, skills, passives, numbers, boss mechanics,            │
│  and meta knowledge MUST come from human-curated data files.                │
│                                                                             │
│  The LLM's role: REASON over provided data, never GENERATE game facts.      │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Features

- **Human-Editable Data**: All game knowledge stored in YAML files (290+ characters, 330+ bosses, example teams with turn plans)
- **Several Ways to Search**: exact lookups, regex over skill text, and search by meaning for bosses and characters
- **MCP Server**: 31 tools that let Claude in Cursor do the reasoning (no API costs)
- **EX Fight Support**: Full schema for Adversary Log mechanics (EX1/EX2/EX3 variants)
- **Team Building**: Tank types, buff/debuff stacking categories, survival strategies
- **Planning Agent**: A small LangGraph agent for the terminal that checks its own plans (optional, needs an API key)
- **Data-Grounded**: The tools return only curated data, and the model is told to use nothing else. It can still make mistakes, so check plans before relying on them
- **Local-First**: Runs entirely on your machine

## Quick Start

### 1. Install `uv` + sync dependencies

This repo uses **uv** as the canonical package/project manager (lockfile-based, fast, and reproducible). See [`astral-sh/uv`](https://github.com/astral-sh/uv).

```bash
# Clone the repository
git clone https://github.com/domgan/cotc-tactician.git
cd cotc-tactician

# Create/update .venv and install dependencies from uv.lock (created/updated automatically)
uv sync
```

Optional dependency sets ("extras") are defined in `pyproject.toml` under `[project.optional-dependencies]`:

- **Dev tools** (Ruff and pytest, plus the planning agent and roster UI they test):

```bash
uv sync --extra dev
```

- **Everything**:

```bash
uv sync --all-extras
```

### 2. Connect your AI assistant

The game data ships with the repo, so there is nothing to add first. Connect the MCP server as described in
[Option 1](#option-1-mcp-server-with-cursor-recommended), optionally [save your roster](#player-roster), and ask for a team.

Coverage varies: character kits are mostly complete, and most bosses have mechanics, but EX ranks often rely on the story version of the fight. Check `data_confidence` on every
boss and `verified` / `requirements` on every team.

#### Optional: add or correct data

Start by copying the templates:

```bash
# Copy character template
cp data/characters/_template.yaml data/characters/my-character.yaml

# Copy boss template
cp data/bosses/_template.yaml data/bosses/my-boss.yaml

# Copy team template
cp data/teams/_template.yaml data/teams/my-boss-team.yaml
```

Edit the YAML files with actual game data. See `data/*/_example-*.yaml` for format examples.

**Bulk import from Notion export** (`resources/Character List/`):

```bash
# 1. Create YAML stubs for new characters (skips existing)
uv run python scripts/import_characters_from_csv.py

# 2. Merge stats/tiers only — edits only changed fields; check --dry-run first
uv run python scripts/merge_character_stats_from_csv.py

# 3. Import skills/passives from markdown (supports ## Support Skills sections)
uv run python scripts/import_skills_from_markdown.py

# 4. Check data quality (junk skill names, truncated effects, empty roles)
uv run python scripts/audit_data.py

# 5. Reindex (optional: the MCP server reindexes automatically when data/ changes)
uv run cotc-tactician index --force
```

Use `--dry-run` on any script to preview changes first.

The skill importer only rewrites the block from `# Skills - parsed from markdown` down to
the metadata section. Roles, notes and stacking categories above it are preserved. If you
edit a kit by hand, delete that marker line so re-imports skip the file.

What is still missing and how to fill it: [docs/CURATION.md](docs/CURATION.md).

**Character pages on [NiaDB](https://meowdb.com/db/octopath-traveler-cotc)** are a good
reference for curating roles and notes on single units. Their
[reuse policy](https://meowdb.com/reuse) allows facts and excerpts with a link to the exact
page; put the page URL in `data_source`. The accessory, keeper (pet)
and weapon catalogues are imported under a direct data-exchange agreement:

```bash
uv run python scripts/import_accessories_from_csv.py  # resources/Accessories/accs.csv
uv run python scripts/import_keepers_from_csv.py      # resources/Keepers/keepers.csv
uv run python scripts/import_weapons_from_csv.py      # resources/Weapons/weapons.csv
```

### 3. Index the Data

```bash
# Index game data into vector database
uv run cotc-tactician index
```

### Player Roster

Manage owned characters locally for personalized team recommendations:

```bash
# Install UI dependencies (one time)
uv sync --extra ui

# Launch roster manager (opens browser at http://127.0.0.1:8787)
uv run cotc-tactician roster-ui

# Dev mode: reload when editing src/roster_ui/
uv run cotc-tactician roster-ui --reload
```

Roster is stored at `~/.cotc-tactician/roster.yaml` (override with `COTC_ROSTER_FILE`).
See `config/roster.example.yaml` for the schema. When configured, MCP tools and the `plan` command
only recommend units you own.

## Usage Options

### Option 1: MCP Server with Cursor (Recommended)

Use Claude in Cursor as your reasoning engine - no API costs!

Configure Cursor by adding to `~/.cursor/mcp.json` (use the **full path** to your venv binary — do not rely on `cotc-tactician` on PATH, pyenv shims often fail in Cursor):

```json
{
  "mcpServers": {
    "cotc-tactician": {
      "command": "/path/to/cotc-tactician/.venv/bin/cotc-tactician",
      "args": ["mcp-serve"],
      "cwd": "/path/to/cotc-tactician"
    }
  }
}
```

Reload the server (Settings → MCP → reload). Cursor spawns it itself — you do not need to run `mcp-serve` in a terminal. Then ask Claude things like:
- "Search for fire damage dealers in COTC"
- "Get details on the character primrose-ex"  
- "Find characters that hit sword and fire weaknesses"
- "Suggest a team for a boss weak to ice and dagger"
- "Get info on arena-tikilen and its EX variants"
- "Find provoke tanks for my team"
- "Plan a team for 120npc-dignified-tutor"
- "Check buff coverage for richard, viola, solon"

### Option 2: Planning agent in the terminal

An AI agent drafts a team and turn plan, checks it against the game's rules, fixes its mistakes, and asks for your opinion.
It needs an API key from a model provider, billed separately from Cursor.

```bash
uv sync --extra agent
export ANTHROPIC_API_KEY="your-key"
export COTC_MODEL="anthropic:model-name"   # or openai:..., google_genai:...
uv run cotc-tactician plan --boss arena-tikilen
```

How it works, and a short introduction to LangGraph: [docs/agent.md](docs/agent.md).

## CLI Commands

| Command | Description |
|---------|-------------|
| `index` | Index game data into vector database |
| `plan` | Plan a boss fight with the AI agent |
| `roster-ui` | Local web UI to manage your character roster |
| `mcp-serve` | Start MCP server for Cursor/Claude integration |
| `list-bosses` | List all indexed bosses |
| `list-characters` | List all indexed characters |
| `info <type> <id>` | Get info about a boss/character |
| `search <query>` | Semantic search across game data |

### MCP Tools (when using `mcp-serve`)

**Character Tools** (list tools use your saved roster unless `available_characters` is passed,
and report `roster_applied` / `recommendation_pool`):
| Tool | Description |
|------|-------------|
| `search_skill_effects` | Regex search over kit text (skills, EX, ultimate, passives, A4), e.g. "who in my roster lowers Elem. Def" |
| `search_community_notes` | Community meta notes (stacking rules, A4/AU priority, slotting), flagged unverified |
| `search_characters` | Search by description: roles, notes, and what skills and passives do |
| `get_character` | Full kit: every skill, passive, EX, ultimate, A4, glossary, buff/debuff categories |
| `find_by_weakness` | Characters covering specific weaknesses (strongest JP tier first) |
| `list_by_tier` | Characters by tier rating (S+, S, A, etc.) |
| `list_by_role` | Exact match on curated roles (tank, healer, debuffer, etc.) |
| `list_all_character_ids` | List all available character IDs |
| `find_tanks_by_type` | Curated tanks by type (provoke, dodge, cover, hp_barrier) |

**Boss Tools:**
| Tool | Description |
|------|-------------|
| `search_bosses` | Search bosses by description or mechanics; shows the text that matched |
| `get_boss` | Get full boss details (mechanics, weaknesses, strategy) |
| `list_all_boss_ids` | List all available boss IDs |
| `get_ex_variants` | Get EX1/EX2/EX3 variants of an arena boss |

**Team Building Tools:**
| Tool | Description |
|------|-------------|
| `get_team_building_guide` | **CALL FIRST** - Party structure, roles, EX scaling (from reference YAML) |
| `get_proven_teams` | Example team summaries for a boss, with requirements; roster feasibility when configured |
| `get_team` | One example team in full: turn plan, buff stacking, substitutes, risks |
| `plan_team_for_boss` | Team planning with roster filtering, proven_teams, weakness/role gaps |
| `check_team_plan` | Checks a team and turn plan for rule mistakes: BP, ultimate gauge, skills, EX conditions, entry rules |
| `check_buff_coverage` | Analyze buff/debuff stacking categories for a team |

**Gear Tools:**
| Tool | Description |
|------|-------------|
| `search_accessories` | Regex search over accessory effects, names and aliases; A4 ownership from your roster |
| `get_accessory` | One accessory by ID, name or owner, e.g. "Bargello's A4" |
| `search_keepers` | Keepers (pets) by effect, soonest usable first |
| `get_keeper` | One keeper by ID, name or nickname |
| `search_weapons` | Weapons by type, attack, effect or enemy kind, strongest first |
| `get_weapon` | One weapon with every upgrade tier |
| `get_soul_weapon_guide` | Which soul weapons fit which enemies, slots, and Fortune weapon builds |

**Roster Tools:**
| Tool | Description |
|------|-------------|
| `get_my_roster` | Get saved roster (owned units + awakening/AU/ult investment) |
| `set_roster_characters` | Upsert owned characters in the saved roster |
| `remove_roster_characters` | Remove characters from the saved roster |
| `import_roster_yaml_content` | Import roster from YAML text (replace or merge) |

**Utility:**
| Tool | Description |
|------|-------------|
| `get_database_stats` | Get indexed entity counts |

## Data Entry Guidelines

### All data is [HUMAN-REQUIRED]

The LLM cannot and will not generate game data. You must provide:

- Character names, skills, and stats
- Boss mechanics and patterns
- Proven team compositions

### Data Confidence Levels

Mark your data confidence in each entry:

| Level | Meaning |
|-------|---------|
| `verified` | Confirmed from game, wiki, or trusted sources |
| `tested` | Personally tested but not cross-referenced |
| `theoretical` | Based on skill descriptions, not tested |
| `incomplete` | Missing significant information |

### Focus on Team-Relevant Data

You don't need to document everything. Focus on:

- Skills that affect team composition
- Synergies between characters
- Boss mechanics that require counters
- Proven team strategies

## Architecture

```mermaid
flowchart TB
    subgraph data [Data]
        yaml["YAML files: characters, bosses, teams, gear, reference"]
        roster["Your roster (local file)"]
    end

    subgraph core [Core]
        loader["Data Loader (validates with Pydantic)"]
        vectors["Vector Store (ChromaDB)"]
        retrieval[Retrieval Service]
        planning["Team Planning and Plan Checker"]
    end

    subgraph interfaces [Interfaces]
        mcp[MCP Server]
        cli[CLI]
        ui[Roster UI]
    end

    yaml --> loader
    loader --> retrieval
    loader --> vectors
    vectors --> retrieval
    retrieval --> planning
    roster --> planning
    retrieval --> mcp
    planning --> mcp
    retrieval --> cli
    ui --> roster
    mcp <--> claude["Claude in Cursor"]
    cli --> agent[LangGraph Agent]
    agent --> planning
    agent <--> llm["Model provider (API key)"]
```

### Data Flow

Most questions are answered by exact lookups or regex. Search by meaning is used when the exact name or wording isn't known.

```mermaid
sequenceDiagram
    participant User
    participant Claude as Claude in Cursor
    participant Tools as MCP tools
    participant Data as Loaded YAML data
    participant Vectors as ChromaDB

    User->>Claude: "Plan a team for this boss"
    alt Name or ID is known
        Claude->>Tools: get_boss, plan_team_for_boss
        Tools->>Data: Exact lookup, roster filter
    else Looking for an effect
        Claude->>Tools: search_skill_effects
        Tools->>Data: Regex over skill text
    else Only a description
        Claude->>Tools: search_bosses, search_characters
        Tools->>Vectors: Search by meaning and keywords
    end
    Tools-->>Claude: Structured JSON
    Claude->>Tools: check_team_plan
    Tools-->>Claude: Errors and warnings to fix
    Claude-->>User: Team, loadouts and turn plan
```

### Component Responsibilities

| Component | Purpose |
|-----------|---------|
| **Data Loader** | Load YAML files, validate against Pydantic models |
| **Vector Store** | Index every skill and mechanic as its own text, search by meaning (ChromaDB) and by keywords, merge both |
| **Retrieval Service** | Exact lookups, regex search and semantic search in one place |
| **Team Planning** | Picks per weakness and role, example teams, coverage gaps |
| **Plan Checker** | Finds plans that can't be played. It doesn't judge damage or survival |
| **Planning Agent** | Drafts a plan, runs the checker, sends mistakes back to the model, asks you |
| **MCP Server** | Expose tools for Claude in Cursor |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `COTC_DATA_DIR` | `./data` | Path to data directory |
| `COTC_VECTOR_DIR` | `./.vectordb` | Path to vector database |
| `COTC_ROSTER_FILE` | `~/.cotc-tactician/roster.yaml` | Path to your saved roster |
| `COTC_MODEL` | — | Model for the `plan` command, as `provider:name` |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GOOGLE_API_KEY` | — | Key for that provider (only for `plan`) |

## Development

```bash
# Sync dev dependencies
uv sync --extra dev

# Run tests (includes MCP scenarios over a real stdio server, ~3 min)
uv run pytest

# Only the MCP scenarios (tests/mcp_scenarios/*.yaml)
uv run pytest tests/test_mcp_scenarios.py

# Score the search after changing what is indexed or how results are ranked
uv run python scripts/eval_search.py

# Lint (with autofix) + format
uv run ruff check --fix
uv run ruff format
```

## Roadmap

Done:

- [x] MCP server with roster-aware tools
- [x] Characters with full kits, bosses with EX ranks, and example teams
- [x] Accessory, keeper and weapon catalogues, including soul weapons
- [x] Roster manager and team feasibility scoring
- [x] 120 and 140 NPC fights, job towers
- [x] Search that finds bosses and skills by what they do
- [x] A checker that finds rule mistakes in battle plans
- [x] A small LangGraph agent for the terminal

Next:

- [ ] More boss mechanics, see [docs/CURATION.md](docs/CURATION.md)
- [ ] Feedback on which teams worked

## License

MIT License. See LICENSE file for details.

## Acknowledgments

Game data is sourced from the COTC community. This is a fan project and is not affiliated with Square Enix or NetEase.
