"""B2 team pilot: peer team with partitioned evidence.

Deterministic simulation only. Two scripted peers exchange their fragments and
must agree on the final state; matched solo / repeated-review are the controls.
"""
from __future__ import annotations

from copy import deepcopy

import chess

from .events import State, text
from .metrics import compare

MOVES = ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5c6", "d7c6"]
SPLITS = [4, 3, 5, 2]
QUERIES = [
    ["e4", "e5", "f3", "c6"],
    ["e4", "e5", "c6"],
    ["f3", "c6", "b5", "a6"],
    ["e4", "f3", "c6"],
]


def _event(index: int, move: str) -> dict:
    return {"id": "E%04d" % (index + 1), "game": "A", "kind": "COMMIT", "moves": [move]}


def make_b2_case(index: int) -> dict:
    if type(index) is not int or index < 0 or index >= len(SPLITS):
        raise ValueError("B2 index out of range")
    initial = {"A": chess.STARTING_FEN}
    events = [_event(i, move) for i, move in enumerate(MOVES)]
    state = State(initial)
    for event in events:
        state.apply(event)
    query = {"A": QUERIES[index]}
    split = SPLITS[index]
    return {
        "id": "b2-peer-%02d" % index,
        "domain": "b2_team",
        "level": 1,
        "world": 0,
        "pair_id": "b2-peer-%02d" % index,
        "source_family": "peer_team_partitioned",
        "split": "development",
        "difficulty_status": "structural_unvalidated",
        "initial_fens": initial,
        "events": events,
        "query": query,
        "expected": state.answer(query),
        "views": {
            "agent-a": {"events": deepcopy(events[:split])},
            "agent-b": {"events": deepcopy(events[split:])},
        },
        "required_roles": ["agent-a", "agent-b"],
        "sufficient_under_condition": {
            "peer_team": True,
            "matched_solo": True,
            "repeated_review": True,
            "partitioned_no_comm": False,
            "dropout": False,
        },
        "budgets": {"message_bytes": 4096, "max_exchanges": 2},
        "provenance": {
            "source_family": "peer_team_partitioned",
            "seed": 5000 + index,
            "standard_start_reachability": "standard start",
        },
    }


def make_b2_cases():
    return [make_b2_case(index) for index in range(len(SPLITS))]


def _solve(case: dict, events):
    state = State(case["initial_fens"])
    for event in sorted(events, key=lambda item: item["id"]):
        state.apply(event)
    return state.answer(case["query"])


def run_b2(case: dict, condition: str) -> dict:
    conditions = ("peer_team", "matched_solo", "repeated_review",
                  "partitioned_no_comm", "dropout")
    if condition not in conditions:
        raise ValueError("Unknown B2 condition: " + str(condition))
    a_events = case["views"]["agent-a"]["events"]
    b_events = case["views"]["agent-b"]["events"]
    all_events = a_events + b_events
    result = {
        "case": case["id"], "condition": condition, "status": "completed",
        "team_pass": False, "fact_passed": False, "consensus": None,
        "consensus_correct": None, "per_agent_correct": {}, "communication_bytes": 0,
        "exchanges": 0, "error_propagation": None,
    }

    if condition == "peer_team":
        answer_a = _solve(case, all_events)
        answer_b = _solve(case, all_events)
        consensus = text(answer_a) == text(answer_b)
        fact = compare(case["expected"], answer_a)["passed"]
        result.update(
            team_pass=bool(fact and consensus), fact_passed=bool(fact),
            consensus=consensus, consensus_correct=bool(fact and consensus),
            per_agent_correct={"agent-a": bool(fact), "agent-b": bool(fact)},
            communication_bytes=(len(text(a_events).encode("utf-8"))
                                 + len(text(b_events).encode("utf-8"))),
            exchanges=2, error_propagation=not fact,
        )
    elif condition in ("matched_solo", "repeated_review"):
        answer = _solve(case, all_events)
        fact = compare(case["expected"], answer)["passed"]
        result.update(
            team_pass=bool(fact), fact_passed=bool(fact),
            per_agent_correct={"solo": bool(fact)},
            exchanges=2 if condition == "repeated_review" else 1,
            error_propagation=not fact,
        )
    elif condition == "partitioned_no_comm":
        answer = _solve(case, a_events)
        fact = compare(case["expected"], answer)["passed"]
        result.update(
            team_pass=False, fact_passed=bool(fact),
            per_agent_correct={"agent-a": bool(fact)},
            error_propagation=not fact,
        )
    else:  # dropout
        answer = _solve(case, a_events)
        fact = compare(case["expected"], answer)["passed"]
        result.update(
            team_pass=False, fact_passed=bool(fact),
            per_agent_correct={"agent-a": bool(fact)},
            error_propagation=not fact,
        )
    return result


def audit_b2(case: dict) -> dict:
    errors = []
    try:
        state = State(case["initial_fens"])
        for event in case["events"]:
            state.apply(event)
    except Exception as exc:
        return {"case": case.get("id"), "passed": False,
                "errors": ["replay failed: " + str(exc)]}
    if text(state.answer(case["query"])) != text(case["expected"]):
        errors.append("expected answer mismatch")
    all_ids = {event["id"] for event in case["events"]}
    a_ids = {event["id"] for event in case["views"]["agent-a"]["events"]}
    b_ids = {event["id"] for event in case["views"]["agent-b"]["events"]}
    if a_ids | b_ids != all_ids:
        errors.append("peer views do not cover all events")
    if not a_ids or not b_ids:
        errors.append("empty peer view")
    if a_ids >= all_ids or b_ids >= all_ids:
        errors.append("one peer alone has all events")
    if set(case["views"]) != set(case["required_roles"]):
        errors.append("required roles mismatch")
    return {"case": case.get("id"), "passed": not errors, "errors": errors,
            "split": (len(a_ids), len(b_ids))}
