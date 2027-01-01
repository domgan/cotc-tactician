"""
CLI Entry Point for COTC Tactician.

Provides commands for:
- Indexing game data
- Planning boss fights with an AI agent
- Exploring data
"""

import json
import logging
import os
import webbrowser
from pathlib import Path

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table
from rich.text import Text

from .paths import get_data_dir, get_vector_store_dir
from .retrieval import RetrievalService
from .roster import roster_path
from .serializers import shorten
from .vector_store import VectorStore

# Results go to stdout; progress, warnings and logs go to stderr
console = Console()
status_console = Console(stderr=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(console=status_console, rich_tracebacks=True)],
)
logger = logging.getLogger(__name__)

# Create Typer app
app = typer.Typer(
    name="cotc-tactician",
    help="AI-powered team composition assistant for COTC",
    add_completion=False,
)


def _print_json(data: dict) -> None:
    """Print machine-readable JSON. Rich would wrap lines and eat [bracketed] text."""
    typer.echo(json.dumps(data, indent=2, default=str, ensure_ascii=False))


def create_retrieval_service(force_reindex: bool = False) -> RetrievalService:
    """Load the game data and bring the vector index up to date."""
    service = RetrievalService(
        data_dir=get_data_dir(),
        vector_store=VectorStore(persist_directory=get_vector_store_dir()),
    )
    service.initialize(force_reindex=force_reindex)
    return service


# =============================================================================
# COMMANDS
# =============================================================================


@app.command()
def index(
    force: bool = typer.Option(False, "--force", "-f", help="Force reindex"),
):
    """Index game data into the vector database."""
    console.print("[bold blue]COTC Tactician - Indexing Data[/]")
    console.print()

    data_dir = get_data_dir()
    vector_dir = get_vector_store_dir()

    console.print(f"Data directory: {data_dir}")
    console.print(f"Vector store: {vector_dir}")
    console.print()

    if not data_dir.exists():
        console.print(f"[red]Error: Data directory not found: {data_dir}[/]")
        raise typer.Exit(1)

    with console.status("Indexing data..."):
        stats = create_retrieval_service(force_reindex=force).vector_store.get_collection_stats()

    table = Table(title="Indexed Data")
    table.add_column("Entity Type", style="cyan")
    table.add_column("Count", style="green", justify="right")

    for entity_type, count in stats.items():
        table.add_row(entity_type.title(), str(count))

    console.print(table)
    console.print()
    console.print("[green]Indexing complete![/]")


@app.command()
def plan(
    boss_id: str = typer.Option(..., "--boss", "-b", help="Boss ID"),
    model: str | None = typer.Option(
        None, "--model", "-m", help="Model as provider:name (default: COTC_MODEL)"
    ),
    output: Path | None = typer.Option(None, "--output", "-o", help="Save the plan as JSON"),
):
    """Plan a boss fight with an AI agent that checks its own plan. Needs the agent extra."""
    try:
        from .agent.command import run_plan  # Needs the agent extra
    except ImportError as e:
        status_console.print(
            "[red]Error: plan needs the agent extra. Run: uv sync --extra agent[/]"
        )
        raise typer.Exit(1) from e

    model_name = model or os.environ.get("COTC_MODEL")
    if not model_name:
        status_console.print(
            "[red]Error: no model. Pass --model or set COTC_MODEL, as provider:name[/]"
        )
        raise typer.Exit(1)

    with status_console.status("Loading data..."):
        service = create_retrieval_service()
    if service.get_boss_by_id(boss_id) is None:
        similar = ", ".join(r["id"] for r in service.vector_store.search_bosses(boss_id, 3))
        status_console.print(f"[red]Error: Boss '{boss_id}' not found. Similar: {similar}[/]")
        raise typer.Exit(1)

    run_plan(boss_id, model_name, output, service, console, status_console)


@app.command()
def list_bosses():
    """List all indexed bosses."""
    with status_console.status("Loading data..."):
        service = create_retrieval_service()

    bosses = service.list_boss_ids()

    if not bosses:
        console.print("[yellow]No bosses indexed. Run 'index' command first.[/]")
        return

    console.print("[bold]Indexed Bosses:[/]")
    for boss_id in bosses:
        console.print(f"  • {boss_id}")


@app.command()
def list_characters():
    """List all indexed characters."""
    with status_console.status("Loading data..."):
        service = create_retrieval_service()

    characters = service.list_character_ids()

    if not characters:
        console.print("[yellow]No characters indexed. Run 'index' command first.[/]")
        return

    console.print("[bold]Indexed Characters:[/]")
    for char_id in characters:
        console.print(f"  • {char_id}")


@app.command()
def info(
    entity_type: str = typer.Argument(..., help="Type: boss, character, or team"),
    entity_id: str = typer.Argument(..., help="Entity ID"),
):
    """Get information about a specific entity."""
    with status_console.status("Loading data..."):
        service = create_retrieval_service()

    if entity_type == "boss":
        boss = service.get_boss_by_id(entity_id)
        data = boss.model_dump() if boss else None
    elif entity_type == "character":
        character = service.get_character_by_id(entity_id)
        data = character.model_dump() if character else None
    elif entity_type == "team":
        team = service.get_team_by_id(entity_id)
        data = team.model_dump() if team else None
    else:
        status_console.print(f"[red]Unknown entity type: {entity_type}[/]")
        raise typer.Exit(1)

    if data is None:
        status_console.print(f"[yellow]Not found: {entity_type} '{entity_id}'[/]")
        raise typer.Exit(1)

    _print_json(data)


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    entity_type: str = typer.Option(
        "all", "--type", "-t", help="Entity type: characters, bosses, teams, or all"
    ),
    limit: int = typer.Option(5, "--limit", "-n", help="Max results per type"),
):
    """Semantic search across game data."""
    with status_console.status("Loading data..."):
        service = create_retrieval_service()

    store = service.vector_store
    searches = {
        "characters": store.search_characters,
        "bosses": store.search_bosses,
        "teams": store.search_teams,
    }
    wanted = list(searches) if entity_type == "all" else [entity_type]
    if unknown := [kind for kind in wanted if kind not in searches]:
        status_console.print(f"[red]Error: Unknown --type '{unknown[0]}'[/]")
        raise typer.Exit(1)

    table = Table(title=f"Search Results: '{query}'")
    table.add_column("Type", style="cyan")
    table.add_column("ID", style="green")
    table.add_column("Best match")
    for kind in wanted:
        for result in searches[kind](query, n_results=limit):
            table.add_row(kind, result["id"], Text(shorten(result["document"], 120)))

    if not table.row_count:
        console.print("[yellow]No results found.[/]")
        return
    console.print(table)


@app.command("roster-ui")
def roster_ui(
    port: int = typer.Option(8787, "--port", "-p", help="Local port"),
    no_open: bool = typer.Option(False, "--no-open", help="Do not open browser"),
    reload: bool = typer.Option(False, "--reload", help="Reload on file changes (dev)"),
):
    """Launch local web UI to manage your character roster."""
    try:
        import uvicorn
    except ImportError as e:
        console.print("[red]Error: roster-ui requires the ui extra. Run: uv sync --extra ui[/]")
        raise typer.Exit(1) from e

    from .roster_ui.app import create_app  # Needs the ui extra

    url = f"http://localhost:{port}"
    console.print("[bold blue]COTC Tactician — Roster UI[/]")
    console.print(f"Roster file: {roster_path()}")
    console.print(f"Open [link={url}]{url}[/] in your browser")
    if reload:
        console.print("[dim]Hot reload enabled — edit src/roster_ui/ and refresh[/]")
    console.print("[dim]Press Ctrl+C to stop[/]")
    console.print()

    if not no_open:
        webbrowser.open(url)

    data_dir = get_data_dir()
    if reload:
        os.environ.setdefault("COTC_DATA_DIR", str(data_dir))
        roster_ui_dir = Path(__file__).parent / "roster_ui"
        uvicorn.run(
            "src.roster_ui.app:create_app_for_uvicorn",
            factory=True,
            host="127.0.0.1",
            port=port,
            reload=True,
            reload_dirs=[str(roster_ui_dir)],
            log_level="warning",
        )
    else:
        app = create_app(data_dir)
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


@app.command("mcp-serve")
def mcp_serve():
    """
    Start the MCP server for Cursor/Claude integration.

    This exposes COTC game data as MCP tools that Claude can call.
    Use this instead of the plan command when working in Cursor.

    Configure Cursor by adding to ~/.cursor/mcp.json:

    {
      "mcpServers": {
        "cotc-tactician": {
          "command": "cotc-tactician",
          "args": ["mcp-serve"]
        }
      }
    }
    """
    from .mcp_server import run_mcp_server  # Replaces the logging setup on import

    run_mcp_server()


def main():
    """Entry point."""
    app()


if __name__ == "__main__":
    main()
