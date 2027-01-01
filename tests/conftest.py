"""Fixtures shared by tests that read the real game data."""

from pathlib import Path

import pytest

from src.retrieval import RetrievalService
from src.vector_store import VectorStore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="session")
def service(tmp_path_factory) -> RetrievalService:
    """The real data, indexed without the embedding model. Read only: every test shares it."""
    store = VectorStore(
        persist_directory=tmp_path_factory.mktemp("vectors"),
        embedding_function=lambda texts: [[1.0, 0.0] for _ in texts],
    )
    service = RetrievalService(DATA_DIR, store)
    service.initialize()
    return service
