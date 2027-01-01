"""Tests for the CLI commands that need no model."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src import main
from src.retrieval import RetrievalService
from src.vector_store import VectorStore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def service() -> RetrievalService:
    store = VectorStore(embedding_function=lambda texts: [[1.0, 0.0] for _ in texts])
    service = RetrievalService(DATA_DIR, store)
    service.initialize(force_reindex=True)
    return service


def test_info_prints_valid_json(service, monkeypatch):
    monkeypatch.setattr(main, "create_retrieval_service", lambda: service)
    result = CliRunner().invoke(main.app, ["info", "character", "white-gray-cat"])
    assert result.exit_code == 1

    team_id = "120npc-devout-priest-lad-guide"
    result = CliRunner().invoke(main.app, ["info", "team", team_id])
    assert json.loads(result.stdout) == json.loads(
        service.get_team_by_id(team_id).model_dump_json()
    )
