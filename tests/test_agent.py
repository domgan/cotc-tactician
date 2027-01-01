"""Tests for the LangGraph agent and the plan command, with a scripted model."""

import json

import pytest
from typer.testing import CliRunner

from src import main
from src.agent import command
from src.agent.graph import Draft, ModelCallError, PlanningAgent
from src.models import PlayerRoster
from tests.conftest import DATA_DIR

BOSS = "arena-tikilen"
TEAM = {
    1: ("final-empress", "rocbouquet"),
    2: ("final-emperor", "levina-ex2"),
    3: ("noel", "aviete"),
    4: ("rikku", "auron"),
}


def _draft(boosts: tuple[int, int], summary: str = "Plan") -> Draft:
    """Noel boosts on turns 1 and 2; (3, 3) is more BP than he has."""
    return Draft.model_validate(
        {
            "summary": summary,
            "plan": {
                "boss_id": "whatever the model wrote",
                "members": [
                    {"character_id": cid, "column": column, "row": row, "skills": []}
                    for column, pair in TEAM.items()
                    for cid, row in zip(pair, ("front", "back"), strict=True)
                ],
                "actions": [
                    {"turn": turn, "character_id": "noel", "kind": "attack", "boost": boost}
                    for turn, boost in enumerate(boosts, 1)
                ],
            },
        }
    )


GOOD, BAD = _draft((3, 0)), _draft((3, 3))
NOEL_ERROR = "Turn 2: noel spends 3 BP but has 0. It boosted last turn, so it got no BP this turn."


class _ScriptedModel:
    """Answers with the given drafts in order; None is an answer that can't be read."""

    def __init__(self, *drafts: Draft | None):
        self.drafts = list(drafts)
        self.requests: list[str] = []

    def with_structured_output(self, schema, **_):
        assert schema is Draft
        return self

    def invoke(self, messages):
        self.requests.append(messages[1][1])
        draft = self.drafts.pop(0)
        if isinstance(draft, Exception):
            raise draft
        error = None if draft else ValueError("not a plan")
        return {"parsed": draft, "parsing_error": error, "raw": None}


@pytest.fixture(scope="module")
def roster() -> PlayerRoster:
    owned = [cid for pair in TEAM.values() for cid in pair]
    return PlayerRoster(characters={cid: {"ult_level": 10} for cid in owned})


@pytest.fixture
def agent(service, roster):
    def build(*drafts: Draft | None) -> tuple[PlanningAgent, _ScriptedModel]:
        model = _ScriptedModel(*drafts)
        return PlanningAgent(model, service, roster, DATA_DIR), model

    return build


def test_a_plan_with_mistakes_goes_back_to_the_model(agent):
    planner, model = agent(BAD, GOOD)
    review = planner.start(BOSS)

    assert review.check["valid"]
    assert review.tries == 2
    assert review.draft["plan"]["boss_id"] == BOSS
    assert NOEL_ERROR not in model.requests[0]
    assert NOEL_ERROR in model.requests[1]
    assert planner.answer("") is None


def test_it_stops_after_three_tries_and_shows_the_mistakes(agent):
    planner, model = agent(BAD, BAD, BAD, GOOD)
    review = planner.start(BOSS)
    assert review.tries == len(model.requests) == 3
    assert review.check["errors"] == [NOEL_ERROR]


def test_the_player_can_ask_for_changes(agent):
    planner, model = agent(GOOD, _draft((0, 3), "Changed"))
    planner.start(BOSS)
    review = planner.answer("Boost on turn 2 instead")

    assert review.draft["summary"] == "Changed"
    assert review.tries == 1
    assert "The player asks: Boost on turn 2 instead" in model.requests[1]
    assert '"summary": "Plan"' in model.requests[1]


def test_an_unreadable_answer_counts_as_a_try(agent):
    planner, model = agent(None, GOOD)
    assert planner.start(BOSS).check["valid"]
    assert "couldn't be read: not a plan" in model.requests[1]

    planner, _ = agent(None, None, None)
    review = planner.start(BOSS)
    assert review.draft is None
    assert not review.check["valid"]


def test_the_model_only_gets_owned_units(agent):
    planner, model = agent(GOOD)
    planner.start(BOSS)
    units = model.requests[0].split("# Units you can use\n", 1)[1]
    headings = [line.split()[1] for line in units.splitlines() if line.startswith("### ")]
    assert headings
    assert set(headings) <= {cid for pair in TEAM.values() for cid in pair}


def test_a_failing_provider_is_told_apart_from_our_own_bugs(agent):
    planner, _ = agent(ConnectionError("no network"))
    with pytest.raises(ModelCallError, match="no network"):
        planner.start(BOSS)


# The command around it


@pytest.fixture
def cli(service, monkeypatch, tmp_path):
    """The real command; only the model and the slow index are replaced."""
    monkeypatch.setenv("COTC_ROSTER_FILE", str(tmp_path / "roster.yaml"))
    monkeypatch.delenv("COTC_MODEL", raising=False)
    monkeypatch.setattr(main, "create_retrieval_service", lambda: service)

    def run(*args: str, answers: str = "\n", drafts: tuple = (GOOD,)):
        monkeypatch.setattr(command, "init_chat_model", lambda *_, **__: _ScriptedModel(*drafts))
        return CliRunner().invoke(main.app, ["plan", *args], input=answers)

    return run


def test_plan_command_prints_mistakes_and_saves(cli, tmp_path):
    output = tmp_path / "plan.json"
    result = cli("-b", BOSS, "-m", "x:y", "-o", str(output), drafts=(BAD, BAD, BAD))
    assert result.exit_code == 0
    assert "Mistakes the agent couldn't fix" in result.stdout
    assert json.loads(output.read_text())["check"]["errors"] == [NOEL_ERROR]


def test_plan_command_asks_again_after_changes(cli, tmp_path):
    output = tmp_path / "plan.json"
    drafts = (GOOD, _draft((0, 3), "Changed"))
    args = ("-b", BOSS, "-m", "x:y", "-o", str(output))
    result = cli(*args, answers="Boost later\n\n", drafts=drafts)
    assert result.exit_code == 0
    assert json.loads(output.read_text())["draft"]["summary"] == "Changed"


@pytest.mark.parametrize(
    ("args", "drafts", "message"),
    [
        (["-b", BOSS], (), "no model"),
        (["-b", "nope", "-m", "x:y"], (), "Boss 'nope' not found"),
        (["-b", BOSS, "-m", "x:y"], (ConnectionError("no network"),), "no network"),
    ],
)
def test_plan_command_explains_failures(cli, args, drafts, message):
    result = cli(*args, drafts=drafts)
    assert result.exit_code == 1
    assert message in result.stderr


def test_an_unknown_provider_is_explained():
    with pytest.raises(ModelCallError, match="not-a-provider"):
        command.create_model("not-a-provider:model")
