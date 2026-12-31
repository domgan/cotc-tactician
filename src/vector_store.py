"""
Vector Store implementation using ChromaDB.

Provides semantic search capabilities for game entities.
"""

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import chromadb
from chromadb.config import Settings

from .models import Boss, Character, Team

logger = logging.getLogger(__name__)


class EmbeddingFunction(Protocol):
    """Protocol for embedding functions."""

    def __call__(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        ...


class SentenceTransformerEmbedding:
    """Embedding function using sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        # Imported here because it loads PyTorch, which tests and other embeddings don't need
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)

    def __call__(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for texts."""
        return self.model.encode(texts, convert_to_numpy=True).tolist()


def _to_chroma_metadata(metadata: dict) -> dict:
    """ChromaDB stores only scalars: lists become JSON text and None an empty string."""
    return {
        key: json.dumps(value) if isinstance(value, list) else "" if value is None else value
        for key, value in metadata.items()
    }


class VectorStore:
    """
    Vector store for semantic search of game entities.

    Characters, bosses and teams live in separate ChromaDB collections.
    """

    COLLECTIONS = ("characters", "bosses", "teams")
    FINGERPRINT_FILE = "data_fingerprint.txt"

    def __init__(
        self,
        persist_directory: str | Path | None = None,
        embedding_function: EmbeddingFunction | None = None,
    ):
        """
        Initialize the vector store.

        Args:
            persist_directory: Directory to persist the database.
                               If None, uses in-memory storage.
            embedding_function: Function to generate embeddings.
                                If None, uses sentence-transformers.
        """
        self.persist_directory = Path(persist_directory) if persist_directory else None
        self._data_fingerprint: str | None = None

        settings = Settings(anonymized_telemetry=False)
        if self.persist_directory:
            self.persist_directory.mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(
                path=str(self.persist_directory), settings=settings
            )
        else:
            self.client = chromadb.Client(settings=settings)

        self._embedding_fn = embedding_function or SentenceTransformerEmbedding()
        self._open_collections()

    def _open_collections(self) -> None:
        self._collections = {
            name: self.client.get_or_create_collection(name=name) for name in self.COLLECTIONS
        }

    # =========================================================================
    # INDEXING
    # =========================================================================

    def index_all(
        self,
        characters: list[Character],
        bosses: list[Boss],
        teams: list[Team],
    ) -> None:
        """Index all game data."""
        self._index("characters", characters)
        self._index("bosses", bosses)
        self._index("teams", teams)

    def _index(self, collection: str, entities: Sequence[Character | Boss | Team]) -> None:
        if not entities:
            return
        texts = [e.get_embedding_text() for e in entities]
        self._collections[collection].upsert(
            ids=[e.id for e in entities],
            embeddings=self._embedding_fn(texts),
            metadatas=[_to_chroma_metadata(e.get_metadata()) for e in entities],
            documents=texts,
        )
        logger.info(f"Indexed {len(entities)} {collection}")

    # =========================================================================
    # SEARCH
    # =========================================================================

    def search_characters(
        self, query: str, n_results: int = 10, where: dict | None = None
    ) -> list[dict]:
        """
        Semantic search for characters.

        Args:
            query: Search query text.
            n_results: Maximum number of results.
            where: Optional metadata filter.

        Returns:
            List of results with id, document, distance.
        """
        return self._search("characters", query, n_results, where)

    def search_bosses(self, query: str, n_results: int = 5) -> list[dict]:
        """Semantic search for bosses. Results have id, document, distance."""
        return self._search("bosses", query, n_results)

    def search_teams(self, query: str, n_results: int = 5) -> list[dict]:
        """Semantic search for teams. Results have id, document, distance."""
        return self._search("teams", query, n_results)

    def _search(
        self, collection: str, query: str, n_results: int, where: dict | None = None
    ) -> list[dict]:
        results = self._collections[collection].query(
            query_embeddings=self._embedding_fn([query]),
            n_results=n_results,
            where=where,
            include=["documents", "distances"],
        )
        return [
            {"id": id_, "document": document, "distance": distance}
            for id_, document, distance in zip(
                results["ids"][0], results["documents"][0], results["distances"][0], strict=True
            )
        ]

    # =========================================================================
    # UTILITIES
    # =========================================================================

    def get_data_fingerprint(self) -> str | None:
        """Fingerprint of the data the current index was built from."""
        if self.persist_directory is None:
            return self._data_fingerprint
        path = self.persist_directory / self.FINGERPRINT_FILE
        return path.read_text(encoding="utf-8").strip() if path.is_file() else None

    def set_data_fingerprint(self, fingerprint: str) -> None:
        self._data_fingerprint = fingerprint
        if self.persist_directory is not None:
            (self.persist_directory / self.FINGERPRINT_FILE).write_text(
                fingerprint, encoding="utf-8"
            )

    def get_collection_stats(self) -> dict[str, int]:
        """Number of indexed entities per collection."""
        return {name: collection.count() for name, collection in self._collections.items()}

    def clear_all(self) -> None:
        """Delete every indexed entity."""
        for name in self.COLLECTIONS:
            self.client.delete_collection(name)
        self._open_collections()
        logger.info("Cleared all collections")
