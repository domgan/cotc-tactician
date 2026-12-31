"""Tests for the compose pipeline, its prompt and the CLI around it."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src import main
from src.models import Boss, Character, ContentType, Difficulty, Enemy, Job, Weaknesses
from src.pipeline import ReasoningPipeline
from src.prompts import format_boss_data, format_proven_teams
from src.retrieval import RetrievalService
from src.vector_store import VectorStore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _weakness_embedding(texts: list[str]) -> list[list[float]]:
    """Two-dimensional stand-in for the real model: mentions of bow vs everything else."""
    return [[1.0, 0.0] if "bow" in text.lower() else [0.0, 1.0] for text in texts]


class _ScriptedLLM:
    def __init__(self, response: str):
        self.response = response
        self.user_prompt = ""

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        self.user_prompt = user_prompt
        return self.response


@pytest.fixture(scope="module")
def service() -> RetrievalService:
    service = RetrievalService(DATA_DIR, VectorStore(embedding_function=_weakness_embedding))
    service.initialize(force_reindex=True)
    return service


@pytest.fixture
def pipeline(service: RetrievalService) -> ReasoningPipeline:
    return ReasoningPipeline(DATA_DIR, vector_store=service.vector_store)


def _bow_boss(**overrides) -> Boss:
    fields = {
        "id": "x",
        "display_name": "X",
        "content_type": ContentType.ARENA,
        "difficulty": Difficulty.HARD,
        "weaknesses": Weaknesses(weapons=["bow"], elements=[]),
    }
    return Boss(**{**fields, **overrides})


def _without_bow(service: RetrievalService, count: int) -> list[Character]:
    pool = [c for c in service.character_pool() if "bow" not in c.get_embedding_text().lower()]
    return pool[:count]


def test_owned_characters_are_candidates_even_when_they_rank_low(service):
    owned = [c.id for c in _without_bow(service, 12)]
    found = service.find_characters_for_boss(_bow_boss(), owned)
    assert {c.id for c in found} == set(owned)


def test_empty_pool_does_not_fall_back_to_every_character(service):
    assert service.find_characters_for_boss(_bow_boss(), []) == []
    context = service.retrieve_context_for_boss(boss_description="bow", available_character_ids=[])
    assert context["candidate_characters"] == []


def test_job_limit_applies_to_candidates(service):
    found = service.find_characters_for_boss(_bow_boss(allowed_jobs=[Job.CLERIC]))
    assert found and {c.job for c in found} == {Job.CLERIC}


def test_prompt_lists_all_eight_team_members(service):
    team = service.get_team_by_id("120npc-devout-priest-lad-guide")
    text = format_proven_teams([team])
    for slot in team.front_line:
        assert f"(front row): {slot.character_id}\n" in text
    for slot in team.back_line:
        assert f"(back row): {slot.character_id}\n" in text


def test_prompt_shows_weaknesses_of_every_enemy():
    enemies = [
        Enemy(name="Guard", weaknesses=Weaknesses(weapons=["axe"], elements=["fire"])),
        Enemy(name="Mage"),
    ]
    text = format_boss_data(_bow_boss(weaknesses=None, enemies=enemies))
    assert "Weaknesses: Guard: fire, axe; Mage: unknown" in text


def test_unknown_boss_is_named_in_the_error(pipeline):
    pipeline.set_llm_client(_ScriptedLLM("{}"))
    assert pipeline.compose_team(boss_id="nope")["error"] == "Boss 'nope' not found."


@pytest.mark.parametrize("response", ["", "not json", "[]"])
def test_unusable_llm_response_is_an_error(pipeline, response):
    pipeline.set_llm_client(_ScriptedLLM(response))
    result = pipeline.compose_team(boss_id="arena-tikilen")
    assert result["error"] == "LLM did not return a JSON object"
    assert result["raw_response"] == response


@pytest.fixture
def cli(pipeline, service, monkeypatch, tmp_path):
    """CLI with the model and the embedding download replaced; everything else is real."""
    monkeypatch.setenv("COTC_ROSTER_FILE", str(tmp_path / "roster.yaml"))
    monkeypatch.setattr(main, "create_pipeline", lambda **_: pipeline)
    monkeypatch.setattr(main, "create_retrieval_service", lambda: service)
    return lambda *args: CliRunner().invoke(main.app, list(args))


def test_compose_json_output_is_only_json(cli, pipeline):
    pipeline.set_llm_client(_ScriptedLLM('{"additional_notes": ["[Priority] first"]}'))
    result = cli("compose", "--boss", "arena-tikilen", "--json")
    assert result.exit_code == 0
    assert json.loads(result.stdout)["additional_notes"] == ["[Priority] first"]


def test_compose_errors_exit_non_zero(cli, pipeline):
    pipeline.set_llm_client(_ScriptedLLM("{}"))
    result = cli("compose", "--boss", "nope", "--json")
    assert result.exit_code == 1
    assert "not found" in json.loads(result.stdout)["error"]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--llm", "gemini"], "Unknown --llm"),
        (["--chars", "solonn"], "Did you mean 'solon'"),
        (["--chars", ","], "No character data"),
    ],
)
def test_compose_rejects_bad_options(cli, pipeline, args, message):
    pipeline.set_llm_client(_ScriptedLLM("{}"))
    result = cli("compose", "--boss", "arena-tikilen", *args)
    assert result.exit_code == 1
    assert message in result.stderr


def test_info_prints_valid_json(cli, service):
    result = cli("info", "character", "white-gray-cat")
    assert result.exit_code == 1

    result = cli("info", "team", "120npc-devout-priest-lad-guide")
    team = service.get_team_by_id("120npc-devout-priest-lad-guide")
    assert json.loads(result.stdout) == json.loads(team.model_dump_json())
