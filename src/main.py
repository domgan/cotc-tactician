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
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import PlayerRoster
from .paths import get_data_dir, get_vector_store_dir
from .retrieval import RetrievalService
from .roster import load_roster, roster_path
from .vector_store import VectorStore

if TYPE_CHECKING:
    from .agent import Review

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

PLAN_MAX_TOKENS = 16_000  # A full plan is long, and some providers stop early by default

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

    roster = load_roster(known_ids=set(service.list_character_ids()))
    if roster is None or not roster.characters:
        status_console.print("[yellow]No saved roster: the plan can use units you don't own.[/]")

    agent = create_agent(model_name, service, roster)
    review = _ask_agent(lambda: agent.start(boss_id))
    while True:
        _print_review(review)
        changes = typer.prompt(
            "Press Enter to accept, or write what to change", default="", show_default=False
        )
        if not changes.strip():
            break
        review = _ask_agent(lambda: agent.answer(changes))  # noqa: B023 - called right away
    agent.answer()

    if output and review.draft:
        text = json.dumps(review.model_dump(mode="json"), indent=2, ensure_ascii=False)
        output.write_text(text + "\n", encoding="utf-8")
        status_console.print(f"Saved to {output}")


def create_agent(model_name: str, service: RetrievalService, roster: PlayerRoster | None):
    """Planning agent for a model like "anthropic:name"; exits when a package is missing."""
    try:
        from langchain.chat_models import init_chat_model  # Needs the agent extra

        from .agent import PlanningAgent

        chat_model = init_chat_model(model_name, max_tokens=PLAN_MAX_TOKENS)
    except ImportError as e:
        status_console.print(
            f"[red]Error: {e}[/]\nRun: uv sync --extra agent. Providers that aren't in it need "
            "their own LangChain package, e.g. langchain-ollama."
        )
        raise typer.Exit(1) from e
    except Exception as e:  # Each provider has its own error for a bad name or missing key
        status_console.print(Panel(str(e), title="Can't use this model", style="red"))
        raise typer.Exit(1) from e
    return PlanningAgent(chat_model, service, roster, get_data_dir())


def _ask_agent(step: Callable[[], "Review"]) -> "Review":
    """Run the agent to its next pause. Model errors end the command with a message."""
    try:
        with status_console.status("Planning and checking..."):
            return step()
    except Exception as e:  # Each provider raises its own error types
        logger.debug("Agent failed", exc_info=True)
        status_console.print(Panel(str(e), title="The model call failed", style="red"))
        raise typer.Exit(1) from e


def _print_review(review: "Review") -> None:
    """Print a plan with everything the checker found."""
    if review.draft:
        _print_draft(review.draft)
    lists = [
        ("Mistakes the agent couldn't fix", review.check["errors"], "red"),
        ("Warnings", review.check["warnings"], "yellow"),
        ("Not checked", review.check["not_checked"], "dim"),
    ]
    for title, items, style in lists:
        if items:
            console.print(f"\n{title}:", style=style)
            for item in items:
                console.print(f"  • {item}", markup=False)


def _print_draft(draft: dict) -> None:
    battle = draft["plan"]
    console.print(Panel(Text(draft["summary"]), title=battle["boss_id"]))

    team = Table(title="Team")
    for header in ("Column", "Row", "Unit", "Skills"):
        team.add_column(header)
    for member in sorted(battle["members"], key=lambda m: (m["column"], m["row"] == "back")):
        team.add_row(
            str(member["column"]),
            member["row"],
            member["character_id"],
            Text(", ".join(member["skills"])),
        )
    console.print(team)

    turns = Table(title="Turns")
    for header in ("Turn", "Unit", "Action", "BP"):
        turns.add_column(header)
    for action in sorted(battle["actions"], key=lambda a: a["turn"]):
        name = action["skill"] or action["kind"]
        turns.add_row(
            str(action["turn"]),
            action["character_id"],
            Text(f"{name} (Backsurge)" if action["backsurge"] else name),
            str(action["boost"] or ""),
        )
    console.print(turns)

    for title, items in (("Risks", draft["risks"]), ("Missing data", draft["data_gaps"])):
        if items:
            console.print(f"\n[bold]{title}:[/]")
            for item in items:
                console.print(f"  • {item}", markup=False)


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
    limit: int = typer.Option(5, "--limit", "-n", help="Max results"),
):
    """Semantic search across game data."""
    with status_console.status("Loading data..."):
        service = create_retrieval_service()

    vs = service.vector_store

    results = []

    if entity_type in ("characters", "all"):
        chars = vs.search_characters(query, n_results=limit)
        for r in chars:
            r["type"] = "character"
            results.append(r)

    if entity_type in ("bosses", "all"):
        bosses = vs.search_bosses(query, n_results=limit)
        for r in bosses:
            r["type"] = "boss"
            results.append(r)

    if entity_type in ("teams", "all"):
        teams = vs.search_teams(query, n_results=limit)
        for r in teams:
            r["type"] = "team"
            results.append(r)

    if not results:
        console.print("[yellow]No results found.[/]")
        return

    table = Table(title=f"Search Results: '{query}'")
    table.add_column("Type", style="cyan")
    table.add_column("ID", style="green")
    table.add_column("Distance", justify="right")
    table.add_column("Preview")

    for r in sorted(results, key=lambda x: x.get("distance", 999))[:limit]:
        preview = r.get("document", "")[:50] + "..." if r.get("document") else ""
        table.add_row(
            r["type"],
            r["id"],
            f"{r.get('distance', 0):.3f}",
            preview,
        )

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
