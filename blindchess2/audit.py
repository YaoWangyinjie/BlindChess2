"""Offline audits: counterfactual pairs, event statuses, planning, B1/B2, capstone.

These checks are referee-side only. Passing them means the generated cases are
internally consistent; it does NOT mean a model can solve them.

Public packet rendering and leakage audit are implemented in public.py and tested
in test_public.py. Every case dict here is referee material and contains answers.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

import chess

from .events import State, EventError, text
from .planning import grade_plan, plan_for, responses, winning_moves
from .cooperation import audit_b1
from .team import audit_b2
from .capstone import audit_capstone


class AuditError(AssertionError):
    pass


def terminal_state(case: dict) -> State:
    state = State(case["initial_fens"])
    for event in case["events"]:
        state.apply(event)
    return state


def audit_a1_pair(a: dict, b: dict) -> Dict:
    errors = []
    if a.get("pair_id") != b.get("pair_id"):
        errors.append("pair_id mismatch")
    cut = a.get("memory_cut")
    if not isinstance(cut, int) or cut <= 0 or cut >= len(a["events"]):
        errors.append("invalid memory_cut")
        cut = 0
    if text(a["events"][cut:]) != text(b["events"][cut:]):
        errors.append("suffix differs after memory_cut")
    if a.get("probes") != b.get("probes"):
        errors.append("probes differ")
    if a.get("final_query") != b.get("final_query"):
        errors.append("final_query differs")
    if a.get("initial_fens") != b.get("initial_fens"):
        errors.append("initial_fens differ")

    try:
        sa, sb = terminal_state(a), terminal_state(b)
    except EventError as exc:
        errors.append("event replay failed: " + str(exc))
        return {"pair_id": a.get("pair_id"), "passed": False, "errors": errors}

    for game in a["initial_fens"]:
        if sa.boards[game].board_fen() != sb.boards[game].board_fen():
            errors.append("terminal piece placement differs for " + game)
    if text(sa.answer(a["final_query"])) == text(sb.answer(b["final_query"])):
        errors.append("truth does not differ between worlds")

    critical = set(a.get("private", {}).get("critical_ids", []))
    event_ids = {event["id"] for event in a["events"]}
    if not critical:
        errors.append("no critical_ids")
    if not critical.issubset(event_ids):
        errors.append("critical id missing from events")

    return {"pair_id": a.get("pair_id"), "passed": not errors, "errors": errors}


def audit_a1(cases: List[dict]) -> Dict:
    groups = defaultdict(list)
    for case in cases:
        groups[case.get("pair_id")].append(case)
    results = []
    errors = []
    for pair_id, members in groups.items():
        if len(members) != 2:
            errors.append("pair %s has %d worlds" % (pair_id, len(members)))
            continue
        result = audit_a1_pair(members[0], members[1])
        results.append(result)
        errors.extend(result["errors"])
    return {"pairs": results, "passed": not errors, "errors": errors}


def audit_a2(case: dict) -> Dict:
    errors = []
    try:
        replay = State(case["initial_fens"])
        statuses = [replay.apply(event) for event in case["events"]]
    except EventError as exc:
        return {"case": case.get("id"), "passed": False, "errors": ["replay failed: " + str(exc)]}
    if statuses != case.get("event_statuses"):
        errors.append("event statuses differ from frozen expectation")
    for game, board in replay.boards.items():
        if not board.is_valid():
            errors.append("terminal board invalid for " + game)
    if len(case.get("probes", [])) != len(case.get("events", [])):
        errors.append("probe count must equal event count")
    return {"case": case.get("id"), "passed": not errors, "errors": errors,
            "statuses": statuses}


def audit_a3(case: dict) -> Dict:
    errors = []
    try:
        board = chess.Board(case["initial_fen"])
        board.push_uci(case["update"])
        target = board.fen()
    except Exception as exc:
        return {"case": case.get("id"), "passed": False,
                "errors": ["replay failed: " + str(exc)]}
    if target != case.get("target_fen"):
        errors.append("target_fen mismatch")
    mate_in = case.get("mate_in")
    if winning_moves(target, mate_in - 1):
        errors.append("shorter mate exists; declared mate_in is not exact")
    moves = winning_moves(target, mate_in)
    if not moves:
        errors.append("no winning first move")
    plan = plan_for(target, mate_in)
    if plan is None:
        errors.append("no valid referee plan")
        defenses = []
    else:
        grade = grade_plan(target, plan, mate_in)
        if not grade["plan_quality_passed"]:
            errors.append("referee plan does not pass its own grading")
        try:
            defenses = sorted(responses(target, plan["move"], mate_in))
        except (KeyError, ValueError) as exc:
            errors.append("responses failed: " + str(exc))
            defenses = []
        if defenses != case.get("defenses"):
            errors.append("defense set mismatch")
    return {"case": case.get("id"), "passed": not errors, "errors": errors,
            "winning_first_moves": list(moves), "defenses": len(defenses)}


def audit_cases(cases: List[dict]) -> Dict:
    a1 = [case for case in cases if case.get("domain") == "a1_context"]
    a2 = [case for case in cases if case.get("domain") == "a2_event"]
    a3 = [case for case in cases if case.get("domain") == "a3_planning"]
    b1 = [case for case in cases if case.get("domain") == "b1_orchestration"]
    b2 = [case for case in cases if case.get("domain") == "b2_team"]
    c3 = [case for case in cases if case.get("domain") == "c3_capstone"]
    a1_result = audit_a1(a1) if a1 else {"passed": True, "pairs": [], "errors": []}
    a2_results = [audit_a2(case) for case in a2]
    a3_results = [audit_a3(case) for case in a3]
    b1_results = [audit_b1(case) for case in b1]
    b2_results = [audit_b2(case) for case in b2]
    c3_results = [audit_capstone(case) for case in c3]
    errors = list(a1_result["errors"])
    for result in a2_results + a3_results + b1_results + b2_results + c3_results:
        errors.extend(result["errors"])
    return {
        "a1": a1_result,
        "a2": a2_results,
        "a3": a3_results,
        "b1": b1_results,
        "b2": b2_results,
        "c3": c3_results,
        "passed": not errors,
        "errors": errors,
        "pending_capabilities": [
            "Shared-episode capstone generator (Phase 3.5)",
        ],
    }


def witness_bytes(case: dict) -> Dict:
    """Report sizes used to calibrate note budgets later; not a pass/fail gate."""
    state = State(case["initial_fens"])
    for event in case["events"]:
        state.apply(event)
    return {
        "case": case["id"],
        "events_json_bytes": len(text(case["events"]).encode("utf-8")),
        "diagnostic_json_bytes": len(text(state.diagnostic()).encode("utf-8")),
        "final_answer_json_bytes": len(text(state.answer(case["final_query"])).encode("utf-8")),
        "note_budget_bytes": case.get("budgets", {}).get("note_bytes"),
    }
