"""The `plan` command: talks to the player and prints what the agent returns."""

import json
import logging
from pathlib import Path

import typer
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..paths import get_data_dir
from ..retrieval import RetrievalService
from ..roster import load_roster
from .graph import ModelCallError, PlanningAgent, Review

logger = logging.getLogger(__name__)

WORKING = "Planning and checking..."
MAX_TOKENS = 16_000  # A full plan is long, and some providers stop early by default


def run_plan(
    boss_id: str,
    model_name: str,
    output: Path | None,
    service: RetrievalService,
    console: Console,
    status_console: Console,
) -> None:
    """Plan a boss with the player: draft, show, change until accepted, then save."""
    roster = load_roster(known_ids=set(service.list_character_ids()))
    if roster is None or not roster.characters:
        status_console.print("[yellow]No saved roster: the plan can use units you don't own.[/]")

    try:
        agent = PlanningAgent(create_model(model_name), service, roster, get_data_dir())
        with status_console.status(WORKING):
            review = agent.start(boss_id)
        while review:
            shown = review
            _print_review(shown, console)
            changes = typer.prompt(
                "Press Enter to accept, or write what to change", default="", show_default=False
            )
            with status_console.status(WORKING):
                review = agent.answer(changes.strip())
    except ModelCallError as e:
        logger.debug("Model call failed", exc_info=True)
        status_console.print(Panel(Text(str(e)), title="The model can't be used", style="red"))
        raise typer.Exit(1) from e

    if output and shown.draft:
        text = json.dumps(shown.model_dump(mode="json"), indent=2, ensure_ascii=False)
        output.write_text(text + "\n", encoding="utf-8")
        status_console.print(f"Saved to {output}")


def create_model(model_name: str) -> BaseChatModel:
    """Chat model for a name like "anthropic:model"."""
    try:
        return init_chat_model(model_name, max_tokens=MAX_TOKENS)
    except ImportError as e:
        raise ModelCallError(
            f"{e}\nProviders outside the agent extra need their own LangChain package, "
            "e.g. langchain-ollama."
        ) from e
    except Exception as e:  # Each provider has its own error for a bad name or missing key
        raise ModelCallError(str(e)) from e


def _print_review(review: Review, console: Console) -> None:
    """Print a plan with everything the checker found."""
    if review.draft:
        _print_draft(review.draft, console)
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


def _print_draft(draft: dict, console: Console) -> None:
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
