"""
Search index for game entities, stored in ChromaDB.

Every entity is indexed as several short pieces (one skill, one mechanic), because the
embedding model only reads the first 256 tokens of a text. A search ranks pieces by meaning
and by keywords, merges both rankings, and returns each entity once with its best piece.
"""

import json
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import chromadb
from chromadb.config import Settings

from .models import Boss, Character, Team
from .text_search import KeywordIndex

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
    # Raise when the indexed texts change for the same data, so saved indexes are rebuilt
    INDEX_VERSION = 2
    # Pieces taken from the search by meaning; enough to hold many different entities
    PIECE_CANDIDATES = 300
    # Lower = the first few ranks count more when the two rankings are merged
    RANK_SMOOTHING = 3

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
        self._stats: dict[str, int] | None = None
        self._keyword_indexes: dict[str, tuple[KeywordIndex, list[str], list[str]]] = {}
        self._synonym_groups: list[list[str]] = []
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
        """Make the index match this data. Only new and changed pieces are embedded again."""
        self._forget_data_fingerprint()
        self._sync("characters", characters)
        self._sync("bosses", bosses)
        self._sync("teams", teams)
        self._stats = None

    def _sync(self, name: str, entities: Sequence[Character | Boss | Team]) -> None:
        collection = self._collections[name]
        wanted = {
            f"{entity.id}#{number}": (piece, metadata)
            for entity in entities
            for metadata in [_to_chroma_metadata(entity.get_metadata())]
            for number, piece in enumerate(entity.get_search_pieces())
        }
        stored = collection.get(include=["documents", "metadatas"])
        current = {
            id_: (piece, metadata)
            for id_, piece, metadata in zip(
                stored["ids"], stored["documents"], stored["metadatas"], strict=True
            )
        }

        batch = self.client.get_max_batch_size()
        outdated = [id_ for id_ in current if id_ not in wanted]
        for start in range(0, len(outdated), batch):
            collection.delete(ids=outdated[start : start + batch])

        changed = [(id_, *row) for id_, row in wanted.items() if current.get(id_) != row]
        for start in range(0, len(changed), batch):
            ids, pieces, metadatas = zip(*changed[start : start + batch], strict=True)
            collection.upsert(
                ids=list(ids),
                embeddings=self._embedding_fn(list(pieces)),
                metadatas=list(metadatas),
                documents=list(pieces),
            )
        self._keyword_indexes.pop(name, None)
        logger.info(f"Indexed {len(entities)} {name}: {len(changed)} of {len(wanted)} pieces new")

    # =========================================================================
    # SEARCH
    # =========================================================================

    def search_characters(
        self, query: str, n_results: int = 10, ids: list[str] | None = None
    ) -> list[dict]:
        """
        Search characters by description, including what their skills and passives do.

        Args:
            query: Search query text.
            n_results: Maximum number of results.
            ids: Only these characters. None searches everyone.

        Returns:
            List of results with id and document (the piece that matched best).
        """
        return self._search("characters", query, n_results, ids)

    def search_bosses(self, query: str, n_results: int = 5) -> list[dict]:
        """Search bosses by name, strategy or mechanics. Results have id and document."""
        return self._search("bosses", query, n_results)

    def search_teams(self, query: str, n_results: int = 5) -> list[dict]:
        """Search example teams. Results have id and document."""
        return self._search("teams", query, n_results)

    def _search(
        self, collection: str, query: str, n_results: int, ids: list[str] | None = None
    ) -> list[dict]:
        if ids is not None and not ids:
            return []
        rankings = [
            # Keywords first: on equal ranks their piece explains the match better
            self._pieces_by_keywords(collection, query, ids),
            self._pieces_by_meaning(collection, query, ids),
        ]
        scores: dict[str, float] = {}
        best_piece: dict[str, tuple[int, str]] = {}
        for pieces in rankings:
            # Keep an entity's best piece only, so many weak matches don't beat one good one
            first_pieces = dict(reversed(pieces))
            ranked_ids = dict.fromkeys(entity_id for entity_id, _ in pieces)
            for rank, entity_id in enumerate(ranked_ids, 1):
                scores[entity_id] = scores.get(entity_id, 0) + 1 / (self.RANK_SMOOTHING + rank)
                if entity_id not in best_piece or rank < best_piece[entity_id][0]:
                    best_piece[entity_id] = (rank, first_pieces[entity_id])
        best = sorted(scores, key=lambda entity_id: -scores[entity_id])[:n_results]
        return [{"id": entity_id, "document": best_piece[entity_id][1]} for entity_id in best]

    def _pieces_by_meaning(
        self, collection: str, query: str, ids: list[str] | None
    ) -> list[tuple[str, str]]:
        """(entity ID, piece) pairs, closest embedding first."""
        results = self._collections[collection].query(
            query_embeddings=self._embedding_fn([query]),
            n_results=self.PIECE_CANDIDATES,
            where={"id": {"$in": ids}} if ids is not None else None,
            include=["documents", "metadatas"],
        )
        return [
            (metadata["id"], document)
            for metadata, document in zip(
                results["metadatas"][0], results["documents"][0], strict=True
            )
        ]

    def _pieces_by_keywords(
        self, collection: str, query: str, ids: list[str] | None
    ) -> list[tuple[str, str]]:
        """(entity ID, piece) pairs that share a word with the query, best BM25 score first."""
        indexed = self._keyword_indexes.get(collection)
        if indexed is None:
            stored = self._collections[collection].get(include=["documents", "metadatas"])
            indexed = (
                KeywordIndex(stored["documents"], self._synonym_groups),
                [metadata["id"] for metadata in stored["metadatas"]],
                stored["documents"],
            )
            self._keyword_indexes[collection] = indexed
        index, owners, documents = indexed
        wanted = None if ids is None else set(ids)
        found = [
            (score, owner, document)
            for score, owner, document in zip(index.scores(query), owners, documents, strict=True)
            if score > 0 and (wanted is None or owner in wanted)
        ]
        found.sort(key=lambda item: -item[0])
        return [(owner, document) for _, owner, document in found]

    # =========================================================================
    # UTILITIES
    # =========================================================================

    def set_synonyms(self, groups: list[list[str]]) -> None:
        """Words that keyword search treats as the same word."""
        self._synonym_groups = groups
        self._keyword_indexes.clear()

    def get_data_fingerprint(self) -> str | None:
        """Fingerprint of the data the current index was built from; None if it is outdated."""
        if self.persist_directory is None:
            return self._data_fingerprint
        path = self.persist_directory / self.FINGERPRINT_FILE
        saved = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
        version, _, fingerprint = saved.partition(":")
        return fingerprint if version == str(self.INDEX_VERSION) else None

    def _forget_data_fingerprint(self) -> None:
        """Mark the index as outdated, so an interrupted change is never taken as complete."""
        self._data_fingerprint = None
        if self.persist_directory is not None:
            (self.persist_directory / self.FINGERPRINT_FILE).unlink(missing_ok=True)

    def set_data_fingerprint(self, fingerprint: str) -> None:
        self._data_fingerprint = fingerprint
        if self.persist_directory is not None:
            (self.persist_directory / self.FINGERPRINT_FILE).write_text(
                f"{self.INDEX_VERSION}:{fingerprint}", encoding="utf-8"
            )

    def get_collection_stats(self) -> dict[str, int]:
        """Number of indexed entities per collection."""
        if self._stats is None:
            self._stats = {
                name: len({m["id"] for m in collection.get(include=["metadatas"])["metadatas"]})
                for name, collection in self._collections.items()
            }
        return dict(self._stats)

    def clear_all(self) -> None:
        """Delete every indexed entity."""
        self._forget_data_fingerprint()
        for name in self.COLLECTIONS:
            self.client.delete_collection(name)
        self._keyword_indexes.clear()
        self._stats = None
        self._open_collections()
        logger.info("Cleared all collections")
