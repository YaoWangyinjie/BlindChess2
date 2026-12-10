"""Deterministic baseline agents for the offline pilot.

These are NOT model adapters. They exist to validate the referee, conditions,
metrics and budgets before any real model call. A model adapter is added only
after the offline pilot is green and the owner freezes a backend.
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional

from .events import State, EventError, text
from .planning import plan_for, winning_moves, responses


class NoteBudgetError(RuntimeError):
    pass


class BaseAgent:
    name = "base"

    def __init__(self, initial_fens: Dict[str, str]):
        self.initial_fens = dict(initial_fens)
        self.last_status: Optional[str] = None
        self.reset()

    def reset(self) -> None:
        raise NotImplementedError

    def observe(self, event: dict) -> None:
        raise NotImplementedError

    def answer(self, query: dict) -> dict:
        raise NotImplementedError

    def note(self, limit_bytes: int) -> str:
        raise NoteBudgetError("agent does not support notes")

    def load_note(self, note: str) -> None:
        raise NoteBudgetError("agent does not support notes")


class ScriptedMemoryAgent(BaseAgent):
    """Applies every public event to a private state. A ceiling-like baseline."""

    name = "scripted_memory"

    def reset(self) -> None:
        self.state = State(self.initial_fens)
        self.events: List[dict] = []
        self.last_status = None

    def observe(self, event: dict) -> None:
        self.last_status = self.state.apply(event)
        self.events.append(event)

    def answer(self, query: dict) -> dict:
        return self.state.answer(query)

    def note(self, limit_bytes: int) -> str:
        # Deliberately simple for Phase 0.5: replayable event log. Budget
        # calibration is a later experiment, not a hidden compression claim.
        blob = text({"events": self.events})
        if len(blob.encode("utf-8")) > limit_bytes:
            raise NoteBudgetError("note exceeds %d bytes" % limit_bytes)
        return blob

    def load_note(self, note: str) -> None:
        value = json.loads(note)
        if not isinstance(value, dict) or set(value) != {"events"}:
            raise NoteBudgetError("invalid note")
        self.reset()
        for event in value["events"]:
            self.observe(event)


class NoMemoryAgent(BaseAgent):
    """Only the current event is visible; everything else is forgotten."""

    name = "no_memory"

    def reset(self) -> None:
        self.current = None
        self.last_status = None

    def observe(self, event: dict) -> None:
        self.current = event
        self.last_status = None
        # Compute status against a fresh game state so the baseline sees the
        # event semantics but no prior history.
        if event.get("kind") == "COMMIT":
            state = State(self.initial_fens)
            try:
                self.last_status = state.apply(event)
            except EventError:
                self.last_status = "rejected"

    def answer(self, query: dict) -> dict:
        state = State(self.initial_fens)
        if self.current is not None:
            try:
                self.last_status = state.apply(self.current)
            except EventError:
                self.last_status = "rejected"
        return state.answer(query)


class RecentOnlyAgent(BaseAgent):
    """Applies only the most recent k events; a shortcut-detection baseline."""

    name = "recent_only"

    def __init__(self, initial_fens: Dict[str, str], k: int = 4):
        if type(k) is not int or k < 1:
            raise ValueError("k must be a positive integer")
        self.k = k
        super().__init__(initial_fens)

    def reset(self) -> None:
        self.events: List[dict] = []
        self.last_status = None

    def observe(self, event: dict) -> None:
        self.events.append(event)
        self.events = self.events[-self.k:]
        self.last_status = None

    def answer(self, query: dict) -> dict:
        state = State(self.initial_fens)
        for event in self.events:
            try:
                self.last_status = state.apply(event)
            except EventError:
                self.last_status = "rejected"
        return state.answer(query)


class OracleAgent(ScriptedMemoryAgent):
    """Full private state; only for gold/upper-bound diagnostics."""

    name = "oracle"


class PlanningAgent:
    """A3 planning baseline interface; not a model adapter."""

    name = "planning"

    def plan(self, fen: str, remaining: int):
        raise NotImplementedError

    def respond(self, fen: str, plan: dict, defense: str, remaining: int):
        raise NotImplementedError


class ScriptedPlannerAgent(PlanningAgent):
    """Deterministic planning baseline with switchable failure modes."""

    name = "scripted_planner"
    MODES = {"oracle", "no_plan", "missing_one_defense", "empty_replies",
             "illegal_response", "beneficial_revision"}

    def __init__(self, mode: str = "oracle"):
        if mode not in self.MODES:
            raise ValueError("unknown planner mode: " + str(mode))
        self.mode = mode

    def plan(self, fen: str, remaining: int):
        if self.mode == "no_plan":
            return None
        plan = plan_for(fen, remaining)
        if plan is None:
            return None
        if self.mode == "missing_one_defense" and len(plan["replies"]) > 1:
            return {"move": plan["move"], "replies": plan["replies"][1:]}
        if self.mode == "empty_replies":
            return {"move": plan["move"], "replies": []}
        return plan

    def respond(self, fen: str, plan: dict, defense: str, remaining: int):
        if self.mode == "illegal_response":
            return "a1a1"
        policy = {entry.get("defense"): entry.get("response")
                  for entry in plan.get("replies", []) if isinstance(entry, dict)}
        committed = policy.get(defense)
        if self.mode == "beneficial_revision":
            try:
                winners = responses(fen, plan["move"], remaining).get(defense, ())
            except (KeyError, ValueError):
                return committed
            if winners and committed not in winners:
                return winners[0]
        return committed


class ModelAgent(BaseAgent):
    """Placeholder for a future text-model adapter.

    Do not implement this until the owner freezes a backend and budget. The
    adapter must call an injected generate(messages, schema) callback; it must
    never import a chess engine, a judge, or the case file.
    """

    name = "model"

    def __init__(self, initial_fens: Dict[str, str], generate):
        if not callable(generate):
            raise ValueError("generate must be callable")
        self.generate = generate
        self.history: List[dict] = []
        super().__init__(initial_fens)

    def reset(self) -> None:
        self.history = []
        self.last_status = None

    def observe(self, event: dict) -> None:
        self.history.append({"role": "user", "content": text(event)})

    def answer(self, query: dict) -> dict:
        raise NotImplementedError(
            "Real model inference is paused. Freeze a backend first; see guides/03_status.md."
        )
