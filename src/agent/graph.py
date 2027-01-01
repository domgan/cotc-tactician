"""
The planning agent as a LangGraph graph.

    research -> draft -> check -> review -> end
                  ^        |         |
                  +--------+---------+
                  errors      changes

The model only writes drafts. Our code collects the data, checks the rules and decides the
next step, so a plan with mistakes can't reach the player without them being listed.
"""

import uuid
from pathlib import Path
from typing import Any, TypedDict

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from ..models import PlayerRoster
from ..plan_checker import BattlePlan, check_plan
from ..retrieval import RetrievalService
from ..team_guide import load_reference
from .prompts import SYSTEM_PROMPT, format_request
from .research import build_context

MAX_TRIES = 3


class Draft(BaseModel):
    """A battle plan with the reasoning a player needs to judge it."""

    summary: str = Field(description="How the plan wins, in two or three sentences")
    plan: BattlePlan
    risks: list[str] = Field(default_factory=list, description="What can go wrong, and the answer")
    data_gaps: list[str] = Field(default_factory=list, description="What the data didn't say")


class Review(BaseModel):
    """What the player sees when the graph pauses."""

    draft: dict[str, Any] | None
    check: dict[str, Any]
    tries: int


class ModelCallError(RuntimeError):
    """The model provider failed: no credit, no network, a wrong model name."""


class AgentState(TypedDict, total=False):
    """Shared by all nodes. Plain data only, because the checkpointer saves it."""

    boss_id: str
    context: str
    draft: dict[str, Any] | None
    check: dict[str, Any]
    problems: list[str]  # What the next draft has to fix
    tries: int  # Drafts since the player's last answer
    accepted: bool


class PlanningAgent:
    """Plans one boss fight at a time: start(), then answer() until the plan is accepted."""

    def __init__(
        self,
        model: BaseChatModel,
        retrieval: RetrievalService,
        roster: PlayerRoster | None,
        data_dir: Path,
    ):
        # Function calling works with every provider; other methods reject free-form dicts
        self._drafter = model.with_structured_output(
            Draft, method="function_calling", include_raw=True
        )
        self._retrieval = retrieval
        self._roster = roster
        self._data_dir = data_dir
        self._rules = load_reference(data_dir, "boost_rules")
        self._config: dict[str, Any] = {}
        self._graph = self._build()

    def _build(self):
        graph = StateGraph(AgentState)
        graph.add_node("research", self._research)
        graph.add_node("draft", self._draft)
        graph.add_node("check", self._check)
        graph.add_node("review", self._review)
        graph.add_edge(START, "research")
        graph.add_edge("research", "draft")
        graph.add_edge("draft", "check")
        graph.add_conditional_edges("check", self._after_check, ["draft", "review"])
        graph.add_conditional_edges("review", self._after_review, ["draft", END])
        return graph.compile(checkpointer=InMemorySaver())

    # Running it

    def start(self, boss_id: str) -> Review | None:
        """Plan a boss until the player's answer is needed."""
        self._config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        return self._run({"boss_id": boss_id})

    def answer(self, changes: str) -> Review | None:
        """Continue after a pause. Empty changes accept the plan, and then there is no review."""
        return self._run(Command(resume=changes))

    def _run(self, graph_input: dict | Command) -> Review | None:
        result = self._graph.invoke(graph_input, self._config)
        paused = result.get("__interrupt__")
        return Review(**paused[0].value) if paused else None

    # Nodes: each gets the state and returns what it changes

    def _research(self, state: AgentState) -> AgentState:
        boss = self._retrieval.get_boss_by_id(state["boss_id"])
        if boss is None:
            raise ValueError(f"Boss '{state['boss_id']}' not found.")
        context = build_context(self._retrieval, boss, self._roster, self._data_dir)
        return {"context": context, "draft": None, "problems": [], "tries": 0}

    def _draft(self, state: AgentState) -> AgentState:
        request = format_request(state["context"], state["draft"], state["problems"])
        try:
            answer = self._drafter.invoke([("system", SYSTEM_PROMPT), ("human", request)])
        except Exception as e:  # Every provider raises its own error types
            raise ModelCallError(str(e)) from e
        draft = answer["parsed"]
        update: AgentState = {"tries": state["tries"] + 1, "problems": []}
        if draft is None:
            reason = answer["parsing_error"] or "it contained no plan"
            return {**update, "problems": [f"Your answer couldn't be read: {reason}"]}
        draft.plan.boss_id = state["boss_id"]
        return {**update, "draft": draft.model_dump(mode="json")}

    def _check(self, state: AgentState) -> AgentState:
        if state["problems"]:  # The last answer was unreadable, so there is nothing new to check
            unreadable = {"valid": False, "warnings": [], "not_checked": []}
            return {"check": {**unreadable, "errors": state["problems"]}}
        plan = BattlePlan.model_validate(state["draft"]["plan"])
        check = check_plan(plan, self._retrieval, self._roster, self._rules)
        return {"check": check, "problems": check["errors"]}

    def _review(self, state: AgentState) -> AgentState:
        changes = interrupt(
            {"draft": state["draft"], "check": state["check"], "tries": state["tries"]}
        )
        if not changes:
            return {"accepted": True}
        return {
            "accepted": False,
            "tries": 0,
            "problems": [f"The player asks: {changes}", *state["check"]["errors"]],
        }

    # Edges that depend on the state

    def _after_check(self, state: AgentState) -> str:
        return "draft" if state["problems"] and state["tries"] < MAX_TRIES else "review"

    def _after_review(self, state: AgentState) -> str:
        return END if state["accepted"] else "draft"
