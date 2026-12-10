"""Offline condition runners for Track A pilot cases.

No model calls. The runner only drives deterministic baseline agents so that
scoring, budgets, reset/handoff and paired metrics can be validated.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Dict, List

from .events import State, EventError, text
from .metrics import compare, state_breakdown, summarize, paired_discrimination
from .agents import NoteBudgetError
from .planning import execute_choice, grade_plan, plan_for, responses

A1_CONDITIONS = ("stream", "packed", "summary", "gold_state", "no_memory", "recent_only")
A2_CONDITIONS = ("stream", "summary", "gold_state", "no_memory", "recent_only")
A3_CONDITIONS = ("full", "plan_only", "given_plan", "execute_only", "revision")


def _a1_final(referee, case, agent):
    expected = referee.answer(case["final_query"])
    got = agent.answer(case["final_query"])
    grade = compare(expected, got)
    return expected, got, grade


def run_a1(case: dict, agent, condition: str) -> dict:
    if condition not in A1_CONDITIONS:
        raise ValueError("Unknown A1 condition: " + str(condition))
    referee = State(case["initial_fens"])
    agent.reset()
    trace: List[dict] = []
    notes = []
    status = "completed"

    if condition == "gold_state":
        for event in case["events"]:
            referee.apply(event)
        expected = referee.answer(case["final_query"])
        grade = compare(expected, expected)
        return {
            "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
            "status": "oracle_upper_bound", "trace": [], "final": grade,
            "passed": True, "summary": summarize([], True),
            "final_breakdown": state_breakdown(expected, expected),
            "notes": [], "answer": expected,
        }

    if condition == "packed":
        for event in case["events"]:
            referee.apply(event)
            agent.observe(event)
        expected, got, grade = _a1_final(referee, case, agent)
        trace.append({"stage": "final", "expected": expected, "answer": got,
                      "grade": grade, "passed": grade["passed"]})
        return {
            "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
            "status": status, "trace": trace, "final": grade,
            "passed": grade["passed"], "summary": summarize(trace, grade["passed"]),
            "final_breakdown": state_breakdown(expected, got), "notes": notes,
            "answer": got,
        }

    for index, event in enumerate(case["events"]):
        referee.apply(event)
        agent.observe(event)
        query = case["probes"][index]
        expected = referee.answer(query)
        got = agent.answer(query)
        grade = compare(expected, got)
        trace.append({"stage": "update", "turn": index + 1, "expected": expected,
                      "answer": got, "grade": grade, "passed": grade["passed"]})
        if condition == "summary" and index + 1 == case["memory_cut"]:
            try:
                note = agent.note(case["budgets"]["note_bytes"])
                notes.append({"turn": index + 1, "bytes": len(note.encode("utf-8"))})
                agent.reset()
                agent.load_note(note)
            except (NoteBudgetError, ValueError, KeyError) as exc:
                status = "note_budget"
                notes.append({"turn": index + 1, "error": str(exc)})
                break

    expected, got, grade = _a1_final(referee, case, agent)
    trace.append({"stage": "final", "expected": expected, "answer": got,
                  "grade": grade, "passed": grade["passed"]})
    summary = summarize(trace, grade["passed"])
    return {
        "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
        "status": status, "trace": trace, "final": grade,
        "passed": grade["passed"], "summary": summary,
        "final_breakdown": state_breakdown(expected, got), "notes": notes,
        "answer": got,
    }


def _a2_expected(referee, case, index):
    status = referee.apply(case["events"][index])
    query = case["probes"][index]
    return {"event_status": status, "state": referee.answer(query)}


def _a2_got(agent, query):
    return {"event_status": agent.last_status, "state": agent.answer(query)}


def run_a2(case: dict, agent, condition: str) -> dict:
    if condition not in A2_CONDITIONS:
        raise ValueError("Unknown A2 condition: " + str(condition))
    referee = State(case["initial_fens"])
    agent.reset()
    trace: List[dict] = []
    notes = []
    status = "completed"

    if condition == "gold_state":
        for event in case["events"]:
            referee.apply(event)
        expected = referee.answer(case["final_query"])
        grade = compare(expected, expected)
        return {
            "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
            "status": "oracle_upper_bound", "trace": [], "final": grade,
            "passed": True, "summary": summarize([], True),
            "final_breakdown": state_breakdown(expected, expected),
            "notes": [], "answer": expected,
        }

    for index, event in enumerate(case["events"]):
        expected = _a2_expected(referee, case, index)
        agent.observe(event)
        got = _a2_got(agent, case["probes"][index])
        grade = compare(expected, got)
        trace.append({"stage": "update", "turn": index + 1, "expected": expected,
                      "answer": got, "grade": grade, "passed": grade["passed"]})
        if condition == "summary" and index + 1 == case["memory_cut"]:
            try:
                note = agent.note(case["budgets"]["note_bytes"])
                notes.append({"turn": index + 1, "bytes": len(note.encode("utf-8"))})
                agent.reset()
                agent.load_note(note)
            except (NoteBudgetError, ValueError, KeyError) as exc:
                status = "note_budget"
                notes.append({"turn": index + 1, "error": str(exc)})
                break

    expected = referee.answer(case["final_query"])
    got = agent.answer(case["final_query"])
    grade = compare(expected, got)
    trace.append({"stage": "final", "expected": expected, "answer": got,
                  "grade": grade, "passed": grade["passed"]})
    summary = summarize(trace, grade["passed"])
    return {
        "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
        "status": status, "trace": trace, "final": grade,
        "passed": grade["passed"], "summary": summary,
        "final_breakdown": state_breakdown(expected, got), "notes": notes,
        "answer": got,
    }


def run_a1_pair(cases, agent_factory, condition):
    """Run both worlds of one A1 pair and compute paired discrimination."""
    if len(cases) != 2:
        raise ValueError("A pair needs exactly two worlds")
    results = [run_a1(case, agent_factory(case["initial_fens"]), condition) for case in cases]
    return {
        "pair_id": cases[0]["pair_id"],
        "condition": condition,
        "worlds": results,
        "paired_discrimination": paired_discrimination(results),
    }


def run_a3(case: dict, agent, condition: str) -> dict:
    """A3 conditional-planning runner. One actual defense branch per episode."""
    if condition not in A3_CONDITIONS:
        raise ValueError("Unknown A3 condition: " + str(condition))
    fen = case["target_fen"]
    remaining = case["mate_in"]
    result = {
        "case": case["id"], "condition": condition, "agent": getattr(agent, "name", "?"),
        "status": "completed", "plan": None, "plan_grade": None, "execution": None,
        "defense": None, "defenses_total": 0, "commitment_honored": None,
        "revision_quality": None, "passed": False, "reason": None,
        "cost": {"plan_calls": 0, "execution_calls": 0, "defenses": 0},
    }

    if condition in ("full", "plan_only", "revision"):
        result["cost"]["plan_calls"] = 1
        plan = agent.plan(fen, remaining)
        result["plan"] = plan
        result["plan_grade"] = grade_plan(fen, plan, remaining)
    else:
        plan = plan_for(fen, remaining)
        result["plan"] = plan
        result["plan_grade"] = {"provided": True, "plan_quality_passed": None}

    if plan is None:
        result["status"] = "no_plan"
        result["reason"] = "agent returned no plan"
        return result

    if condition == "plan_only":
        result["passed"] = bool(result["plan_grade"].get("plan_quality_passed"))
        return result

    try:
        defenses = sorted(responses(fen, plan["move"], remaining))
    except (KeyError, ValueError) as exc:
        result["status"] = "invalid_plan"
        result["reason"] = str(exc)
        return result
    result["defenses_total"] = len(defenses)
    result["cost"]["defenses"] = len(defenses)
    if not defenses:
        result["status"] = "no_defense"
        result["reason"] = "no legal defense"
        return result

    defense = defenses[0]
    result["defense"] = defense
    result["cost"]["execution_calls"] = 1
    response = agent.respond(fen, plan, defense, remaining)
    if response is None:
        result["execution"] = {"execution_success": False, "commitment_honored": False,
                               "response": None, "reason": "missing_response"}
    else:
        result["execution"] = execute_choice(fen, plan, defense, response, remaining)

    execution = result["execution"]
    result["commitment_honored"] = execution.get("commitment_honored")
    if condition == "revision":
        if execution.get("commitment_honored"):
            result["revision_quality"] = "honored"
        elif execution.get("execution_success"):
            result["revision_quality"] = "beneficial"
        else:
            result["revision_quality"] = "harmful"

    if condition in ("given_plan", "execute_only", "revision"):
        result["passed"] = bool(execution.get("execution_success"))
    else:
        result["passed"] = bool(result["plan_grade"].get("plan_quality_passed")
                                and execution.get("execution_success"))
    return result
