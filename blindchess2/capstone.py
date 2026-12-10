"""Track C composition pilot: C1-C5 checkpoint profile.

This is a COMPOSITION harness, not yet the final shared long episode. It runs
the existing A1/A2/A3/B1 blocks as checkpoints and reports a profile under
integration and ablation conditions. The shared-episode generator is the next
Phase 3.5 task.
"""
from __future__ import annotations

from .cases import make_a1_case, make_a2_case, make_a3_case
from .cooperation import make_b1_case, run_b1
from .agents import ScriptedMemoryAgent, NoMemoryAgent, ScriptedPlannerAgent
from .runner import run_a1, run_a2, run_a3

CONDITIONS = (
    "integration_full", "history_removed", "note_removed",
    "communication_removed", "planning_given", "gold_checkpoints", "matched_solo",
)


def make_capstone_case(index: int = 0) -> dict:
    return {
        "id": "c3-composed-%02d" % index,
        "domain": "c3_capstone",
        "level": 1,
        "world": 0,
        "pair_id": "c3-composed-%02d" % index,
        "source_family": "composed_capstone_pilot",
        "split": "development",
        "mode": "composed_pilot",
        "cases": {
            "C1": make_a1_case(index, 0),
            "C2": make_a2_case(),
            "C3": make_a3_case(index % 4),
            "C4": make_b1_case(),
        },
        "provenance": {
            "source_family": "composed_capstone_pilot",
            "seed": 6000 + index,
            "shared_episode": False,
            "note": "composition of independent checkpoints; not a shared long episode",
        },
    }


def make_capstone_cases(count: int = 2):
    return [make_capstone_case(index) for index in range(count)]


def _agent_for(condition: str, initial_fens):
    if condition in ("history_removed", "note_removed"):
        return NoMemoryAgent(initial_fens)
    return ScriptedMemoryAgent(initial_fens)


def run_capstone(case: dict, condition: str) -> dict:
    if condition not in CONDITIONS:
        raise ValueError("Unknown capstone condition: " + str(condition))
    c1 = case["cases"]["C1"]
    c2 = case["cases"]["C2"]
    c3 = case["cases"]["C3"]
    c4 = case["cases"]["C4"]

    r1 = run_a1(c1, _agent_for(condition, c1["initial_fens"]), "stream")
    r2 = run_a2(c2, _agent_for(condition, c2["initial_fens"]), "stream")
    planning_condition = "given_plan" if condition == "planning_given" else "full"
    r3 = run_a3(c3, ScriptedPlannerAgent("oracle"), planning_condition)
    if condition == "communication_removed":
        b1_condition = "no_communication"
    elif condition == "matched_solo":
        b1_condition = "centralized_raw_equal_info"
    else:
        b1_condition = "autonomous"
    r4 = run_b1(c4, b1_condition)

    checkpoint = {
        "C1": {"passed": bool(r1["passed"]), "detail": r1["summary"]},
        "C2": {"passed": bool(r2["passed"]), "detail": r2["summary"]},
        "C3": {"passed": bool(r3["passed"]), "detail": {
            "plan_quality": bool((r3["plan_grade"] or {}).get("plan_quality_passed")),
            "execution": bool((r3["execution"] or {}).get("execution_success")),
        }},
        "C4": {"passed": bool(r4["grounded_passed"]), "detail": {
            "fact": r4["fact_passed"], "grounded": r4["grounded_passed"],
            "abstained": r4["abstained"], "bytes": r4["communication_bytes"],
        }},
        "C5": {"passed": bool(r1["passed"]), "detail": "final state from C1"},
    }
    profile = {name: bool(value["passed"]) for name, value in checkpoint.items()}

    if condition in ("integration_full", "planning_given", "gold_checkpoints", "matched_solo"):
        expected = {name: True for name in profile}
    elif condition in ("history_removed", "note_removed"):
        expected = {name: name not in ("C1", "C2", "C5") for name in profile}
    else:  # communication_removed
        expected = {name: name != "C4" for name in profile}

    calls = (r1["summary"]["updates"] + r2["summary"]["updates"]
             + (r3["cost"]["plan_calls"] + r3["cost"]["execution_calls"])
             + r4["exchanges"])
    return {
        "case": case["id"], "condition": condition, "mode": case["mode"],
        "checkpoints": checkpoint, "profile": profile, "expected_profile": expected,
        "profile_matches_expected": profile == expected,
        "passed": profile == expected, "status": "completed",
        "cost": {"calls": calls},
        "note": "composed pilot; not a shared long episode",
    }


def audit_capstone(case: dict) -> dict:
    errors = []
    if case.get("mode") != "composed_pilot":
        errors.append("capstone is not marked composed_pilot")
    for name in ("C1", "C2", "C3", "C4"):
        if name not in case.get("cases", {}):
            errors.append("missing checkpoint case " + name)
    if errors:
        return {"case": case.get("id"), "passed": False, "errors": errors}
    result = run_capstone(case, "integration_full")
    if set(result["profile"]) != {"C1", "C2", "C3", "C4", "C5"}:
        errors.append("profile keys mismatch")
    if not all(result["profile"].values()):
        errors.append("integration_full is not all-true")
    if not result["profile_matches_expected"]:
        errors.append("integration_full does not match expected profile")
    return {"case": case.get("id"), "passed": not errors, "errors": errors,
            "profile": result["profile"]}
