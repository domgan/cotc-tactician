"""Tests for the data access shared by the MCP tools."""

import time
from concurrent.futures import ThreadPoolExecutor

from src.mcp_tools import app
from src.vector_store import VectorStore


def test_parallel_first_calls_load_the_data_once(monkeypatch, tmp_path):
    created = []

    def slow_store(persist_directory):
        created.append(persist_directory)
        time.sleep(0.05)  # Long enough for the other calls to arrive
        return VectorStore(persist_directory, lambda texts: [[1.0, 0.0] for _ in texts])

    monkeypatch.setenv("COTC_VECTOR_DIR", str(tmp_path))
    monkeypatch.setattr(app, "VectorStore", slow_store)
    monkeypatch.setattr(app, "_retrieval", None)
    with ThreadPoolExecutor(max_workers=4) as pool:
        services = list(pool.map(lambda _: app.get_retrieval(), range(4)))

    assert len(created) == 1
    assert len({id(service) for service in services}) == 1
