#!/usr/bin/env python3
"""Offline pilot: deterministic baselines only. No model calls.

This validates the runner, conditions, scoring and paired-discrimination
plumbing. It is not an empirical capability experiment.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blindchess2.cases import make_a1_pairs, make_a2_case, make_a3_cases
from blindchess2.cooperation import make_b1_case, run_b1
from blindchess2.team import make_b2_cases, run_b2
from blindchess2.capstone import make_capstone_cases, run_capstone
from blindchess2.agents import (
    ScriptedMemoryAgent, NoMemoryAgent, RecentOnlyAgent, OracleAgent, ScriptedPlannerAgent,
)
from blindchess2.runner import run_a1_pair, run_a2, run_a3


def factory(cls, **kwargs):
    def build(initial_fens):
        return cls(initial_fens, **kwargs)
    return build


def main():
    cases = make_a1_pairs(2)
    pairs = [cases[i:i + 2] for i in range(0, len(cases), 2)]
    conditions = [
        ("stream", ScriptedMemoryAgent, {}),
        ("summary", ScriptedMemoryAgent, {}),
        ("no_memory", NoMemoryAgent, {}),
        ("recent_only", RecentOnlyAgent, {"k": 4}),
        ("gold_state", OracleAgent, {}),
    ]

    rows = []
    for condition, cls, kwargs in conditions:
        pair_results = [
            run_a1_pair(pair, factory(cls, **kwargs), condition)
            for pair in pairs
        ]
        worlds = [world for result in pair_results for world in result["worlds"]]
        rows.append({
            "condition": condition,
            "agent": cls.name,
            "worlds": len(worlds),
            "worlds_passed": sum(1 for world in worlds if world["passed"]),
            "pairs": len(pair_results),
            "paired_discrimination": sum(
                1 for result in pair_results if result["paired_discrimination"] is True
            ),
            "note_budget": sum(
                1 for world in worlds if world["status"] == "note_budget"
            ),
        })

    a2 = make_a2_case()
    a2_rows = []
    for condition, cls, kwargs in [
        ("stream", ScriptedMemoryAgent, {}),
        ("no_memory", NoMemoryAgent, {}),
        ("recent_only", RecentOnlyAgent, {"k": 4}),
    ]:
        result = run_a2(a2, cls(a2["initial_fens"], **kwargs), condition)
        a2_rows.append({
            "condition": condition,
            "agent": cls.name,
            "passed": result["passed"],
            "updates_passed": result["summary"]["updates_passed"],
            "updates": result["summary"]["updates"],
            "status": result["status"],
        })

    a3_cases = make_a3_cases()
    a3_conditions = [
        ("full", "oracle"),
        ("plan_only", "oracle"),
        ("given_plan", "oracle"),
        ("full", "empty_replies"),
        ("full", "illegal_response"),
        ("revision", "empty_replies"),
    ]
    a3_rows = []
    for condition, mode in a3_conditions:
        results = [
            run_a3(case, ScriptedPlannerAgent(mode), condition)
            for case in a3_cases
        ]
        a3_rows.append({
            "condition": condition,
            "agent": "scripted_planner:" + mode,
            "cases": len(results),
            "passed": sum(1 for result in results if result["passed"]),
            "plan_quality": sum(
                1 for result in results
                if (result["plan_grade"] or {}).get("plan_quality_passed")
            ),
            "execution": sum(
                1 for result in results
                if (result["execution"] or {}).get("execution_success")
            ),
            "revision": {
                label: sum(1 for result in results if result["revision_quality"] == label)
                for label in ("honored", "beneficial", "harmful")
            },
        })

    b1 = make_b1_case()
    b1_rows = []
    for condition in ("autonomous", "fixed_necessary", "centralized_raw_equal_info",
                      "no_communication", "partial_route"):
        result = run_b1(b1, condition)
        b1_rows.append({
            "condition": condition,
            "fact": result["fact_passed"],
            "grounded": result["grounded_passed"],
            "abstained": result["abstained"],
            "calibration": result["calibration_correct"],
            "precision": round(result["evidence_precision"], 3),
            "recall": round(result["evidence_recall"], 3),
            "minimal": result["minimal_witness_covered"],
            "bytes": result["communication_bytes"],
            "exchanges": result["exchanges"],
        })

    b2_cases = make_b2_cases()
    b2_rows = []
    for condition in ("peer_team", "matched_solo", "repeated_review",
                      "partitioned_no_comm", "dropout"):
        results = [run_b2(case, condition) for case in b2_cases]
        b2_rows.append({
            "condition": condition,
            "cases": len(results),
            "team_passed": sum(1 for result in results if result["team_pass"]),
            "fact_passed": sum(1 for result in results if result["fact_passed"]),
            "consensus_correct": sum(
                1 for result in results if result["consensus_correct"] is True
            ),
            "communication_bytes": sum(
                result["communication_bytes"] for result in results
            ),
            "error_propagation": sum(
                1 for result in results if result["error_propagation"]
            ),
        })

    capstone_cases = make_capstone_cases(2)
    capstone_rows = []
    for condition in ("integration_full", "history_removed", "note_removed",
                      "communication_removed", "planning_given",
                      "gold_checkpoints", "matched_solo"):
        results = [run_capstone(case, condition) for case in capstone_cases]
        capstone_rows.append({
            "condition": condition,
            "cases": len(results),
            "passed": sum(1 for result in results if result["passed"]),
            "profiles": [result["profile"] for result in results],
            "calls": sum(result["cost"]["calls"] for result in results),
        })

    print(json.dumps({"a1": rows, "a2": a2_rows, "a3": a3_rows,
                      "b1": b1_rows, "b2": b2_rows, "c3": capstone_rows},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
