"""Tests for the CLI commands that need no model."""

import json

import pytest
from typer.testing import CliRunner

from src import main


@pytest.fixture
def cli(service, monkeypatch):
    monkeypatch.setattr(main, "create_retrieval_service", lambda: service)
    return lambda *args: CliRunner().invoke(main.app, list(args))


def test_info_prints_valid_json(cli, service):
    team_id = "120npc-devout-priest-lad-guide"
    result = cli("info", "team", team_id)
    assert json.loads(result.stdout) == json.loads(
        service.get_team_by_id(team_id).model_dump_json()
    )


def test_info_fails_for_an_unknown_id(cli):
    assert cli("info", "character", "white-gray-cat").exit_code == 1


def test_search_shows_every_type(cli):
    result = cli("search", "Noel absorption", "--limit", "2")
    assert result.exit_code == 0
    for kind in ("characters", "bosses", "teams"):
        assert result.stdout.count(f"│ {kind} ") == 2


def test_search_rejects_an_unknown_type(cli):
    result = cli("search", "Noel", "--type", "pets")
    assert result.exit_code == 1
    assert "Unknown --type 'pets'" in result.stderr
