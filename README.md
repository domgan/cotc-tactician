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
- **Semantic Search**: Vector database for finding relevant characters/bosses/teams
- **MCP Server**: Use Claude in Cursor as your reasoning engine (no API costs!) - 23 tools
- **EX Fight Support**: Full schema for Adversary Log mechanics (EX1/EX2/EX3 variants)
- **Team Building**: Tank types, buff/debuff stacking categories, survival strategies
- **LLM Reasoning**: Alternatively use Ollama or OpenAI for team composition
- **Data-Grounded**: LLM cannot hallucinate game facts - only reasons from provided data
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

- **Dev tools** (Ruff + pytest):

```bash
uv sync --extra dev
```

- **All optional integrations** (OpenAI + Ollama, plus any other extras):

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

### 4. Compose Teams

```bash
# With a known boss
uv run cotc-tactician compose --boss arena-tikilen

# With a description of an unknown boss
uv run cotc-tactician compose --desc "Boss with party-wide nuke every 5 turns, weak to fire"

# With specific available characters
uv run cotc-tactician compose --boss arena-tikilen --chars "char1,char2,char3"

# With saved roster (auto-loaded when --chars omitted and ~/.cotc-tactician/roster.yaml exists)
uv run cotc-tactician compose --boss arena-tikilen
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
See `config/roster.example.yaml` for the schema. When configured, MCP tools and `compose`
auto-filter recommendations to your roster; omit `--chars` on compose to use the saved file.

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

Restart Cursor (Settings → MCP → reload). Cursor spawns the server itself — you do not need to run `mcp-serve` in a terminal.

Restart Cursor, then ask Claude things like:
- "Search for fire damage dealers in COTC"
- "Get details on the character primrose-ex"  
- "Find characters that hit sword and fire weaknesses"
- "Suggest a team for a boss weak to ice and dagger"
- "Get info on arena-tikilen and its EX variants"
- "Find provoke tanks for my team"
- "Plan a team for 120npc-dignified-tutor"
- "Check buff coverage for richard, viola, solon"

### Option 2: Local LLM (Ollama)

Requires [Ollama](https://ollama.ai/) installed:

```bash
ollama pull llama3.1
uv run cotc-tactician compose --boss arena-tikilen --llm ollama
```

### Option 3: Cloud LLM (OpenAI)

```bash
export OPENAI_API_KEY="your-api-key"
uv run cotc-tactician compose --boss arena-tikilen --llm openai
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `index` | Index game data into vector database |
| `compose` | Compose a team for a boss encounter |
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
| `search_characters` | Semantic search over names, roles, notes, weakness coverage |
| `get_character` | Full kit: every skill, passive, EX, ultimate, A4, glossary, buff/debuff categories |
| `find_by_weakness` | Characters covering specific weaknesses (strongest JP tier first) |
| `list_by_tier` | Characters by tier rating (S+, S, A, etc.) |
| `list_by_role` | Exact match on curated roles (tank, healer, debuffer, etc.) |
| `list_all_character_ids` | List all available character IDs |
| `find_tanks_by_type` | Curated tanks by type (provoke, dodge, cover, hp_barrier) |

**Boss Tools:**
| Tool | Description |
|------|-------------|
| `search_bosses` | Semantic search for bosses by description/mechanics |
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
| `check_buff_coverage` | Analyze buff/debuff stacking categories for a team |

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
    subgraph data ["📁 Data Layer"]
        yaml[(YAML Files<br/>290+ characters<br/>bosses, teams)]
        chromadb[(ChromaDB<br/>Vector Store)]
    end

    subgraph core ["⚙️ Core Services"]
        loader[Data Loader]
        models[Pydantic Models]
        retrieval[Retrieval Service]
        vectors[Vector Store]
    end

    subgraph interfaces ["🔌 Interfaces"]
        cli[CLI Commands<br/>compose, search, index]
        mcp[MCP Server<br/>23 tools for Claude]
    end

    subgraph llm ["🤖 LLM Options"]
        cursor[Cursor/Claude<br/>via MCP]
        ollama[Ollama<br/>Local LLM]
        openai[OpenAI<br/>Cloud API]
    end

    yaml --> loader
    loader --> models
    models --> vectors
    vectors --> chromadb
    models --> retrieval
    vectors --> retrieval
    
    retrieval --> cli
    retrieval --> mcp
    
    cli --> ollama
    cli --> openai
    mcp <--> cursor
```

### Data Flow

```mermaid
sequenceDiagram
    participant User
    participant Interface as CLI / MCP
    participant Retrieval
    participant VectorDB as ChromaDB
    participant LLM

    User->>Interface: Query (boss description)
    Interface->>Retrieval: Find relevant context
    Retrieval->>VectorDB: Semantic search
    VectorDB-->>Retrieval: Characters, Bosses, Teams
    Retrieval-->>Interface: Structured context
    
    alt MCP Mode
        Interface-->>User: Claude reasons directly
    else CLI Mode
        Interface->>LLM: Context + System Prompt
        LLM-->>Interface: Team composition
        Interface-->>User: Formatted results
    end
```

### Component Responsibilities

| Component | Purpose |
|-----------|---------|
| **Data Loader** | Load YAML files, validate against Pydantic models |
| **Vector Store** | Index entities, semantic search via ChromaDB |
| **Retrieval Service** | Combine exact lookups + semantic search |
| **Pipeline** | Assemble prompts, call LLM, parse results |
| **MCP Server** | Expose tools for Claude in Cursor |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `COTC_DATA_DIR` | `./data` | Path to data directory |
| `COTC_VECTOR_DIR` | `./.vectordb` | Path to vector database |
| `OPENAI_API_KEY` | — | OpenAI API key (for cloud LLM) |

## Development

```bash
# Sync dev dependencies
uv sync --extra dev

# Run tests (includes MCP scenarios over a real stdio server, ~1 min)
uv run pytest

# Only the MCP scenarios (tests/mcp_scenarios/*.yaml)
uv run pytest tests/test_mcp_scenarios.py

# Lint (with autofix) + format
uv run ruff check --fix
uv run ruff format
```

## Future Roadmap

- [x] MCP Server for Cursor/Claude integration (17 tools)
- [x] Import 290+ characters from community spreadsheet
- [x] Skill/passive data from Notion exports
- [x] EX fight schema (Adversary Log mechanics)
- [x] Arena boss data (8 bosses + EX variants = 32 files)
- [x] 120 NPC boss data (Dignified Tutor, Devout Priest, Well-Trained Beastling)
- [x] Tank types and buff/debuff category tracking
- [x] Team compositions with survival strategies
- [ ] More boss data population (100 NPCs, story bosses)
- [ ] Agent-based multi-step reasoning (LangGraph)
- [ ] User feedback loops for team ratings

## License

MIT License. See LICENSE file for details.

## Acknowledgments

Game data is sourced from the COTC community. This is a fan project and is not affiliated with Square Enix or NetEase.
