"""The MCP server object and the data access every tool module shares."""

import threading

from mcp.server.mcpserver import MCPServer

from ..models import PlayerRoster
from ..paths import get_data_dir, get_vector_store_dir
from ..retrieval import RetrievalService
from ..roster import resolve_roster
from ..vector_store import VectorStore

mcp = MCPServer("cotc-tactician")

# Created on the first tool call, because loading the embedding model is slow
_retrieval: RetrievalService | None = None
# Tools run in worker threads, and parallel calls must not load or index the data twice
_retrieval_lock = threading.Lock()


def get_retrieval() -> RetrievalService:
    """Get the retrieval service, reloading data when YAML files changed on disk."""
    global _retrieval
    with _retrieval_lock:
        if _retrieval is None:
            _retrieval = RetrievalService(
                data_dir=get_data_dir(),
                vector_store=VectorStore(persist_directory=get_vector_store_dir()),
            )
        _retrieval.initialize()
        return _retrieval


def known_character_ids(retrieval: RetrievalService) -> set[str]:
    return set(retrieval.list_character_ids())


def resolve_pool(
    available_characters: list[str] | None,
) -> tuple[RetrievalService, list[str] | None, PlayerRoster | None]:
    """(retrieval, filter_ids, roster) for a tool call; filter_ids None = full database."""
    retrieval = get_retrieval()
    ids, roster = resolve_roster(available_characters, known_ids=known_character_ids(retrieval))
    return retrieval, ids, roster
