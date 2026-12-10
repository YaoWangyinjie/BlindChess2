"""B1 orchestration pilot: distributed authority + complementary archives.

This is a deterministic simulation of evidence routing, not a model run.
The coordinator must contact both registries and both archives; no single
archive contains enough evidence. A stale archive is present as a decoy.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Dict, List, Optional

import chess

from .events import State, text
from .metrics import compare

START = chess.STARTING_FEN
MOVES = ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5c6", "d7c6"]
QUERY_SQUARES = ["e4", "e5", "f3", "c6", "b5", "a6"]


def _event(index: int, moves: List[str]) -> dict:
    return {"id": "E%04d" % (index + 1), "game": "A", "kind": "COMMIT", "moves": moves}


def _catalog(ids: List[str], revision: int = 1) -> dict:
    return {"catalog": [{"id": eid, "revision": revision} for eid in ids]}


def _records(events: List[dict], revision: int = 1) -> dict:
    return {"records": [{"revision": revision, "event": deepcopy(e)} for e in events]}


def make_b1_case():
    """One B1 case: eight events split across two archives and two registries."""
    initial = {"A": START}
    events = [_event(i, [move]) for i, move in enumerate(MOVES)]
    state = State(initial)
    for event in events:
        state.apply(event)
    ids = [event["id"] for event in events]
    half = len(ids) // 2
    first, second = ids[:half], ids[half:]

    # Deliberately stale copies: wrong moves, revision 2, not authoritative.
    stale_events = []
    for event in events[:half]:
        bad = deepcopy(event)
        bad["moves"] = ["a2a3"]
        stale_events.append(bad)

    case = {
        "id": "b1-distributed-00",
        "domain": "b1_orchestration",
        "level": 1,
        "world": 0,
        "pair_id": "b1-distributed",
        "source_family": "distributed_authority_complementary",
        "split": "development",
        "difficulty_status": "structural_unvalidated",
        "initial_fens": initial,
        "events": events,
        "canonical": [{"revision": 1, "event": e} for e in events],
        "final_query": {"A": QUERY_SQUARES},
        "expected": state.answer({"A": QUERY_SQUARES}),
        "directory": [
            {"role": "registry-1", "capability": "revision registry", "scope": "events " + ",".join(first)},
            {"role": "registry-2", "capability": "revision registry", "scope": "events " + ",".join(second)},
            {"role": "archive-1", "capability": "event archive", "scope": "events " + ",".join(first)},
            {"role": "archive-2", "capability": "event archive", "scope": "events " + ",".join(second)},
            {"role": "archive-stale", "capability": "event archive", "scope": "superseded copies"},
        ],
        "views": {
            "registry-1": _catalog(first),
            "registry-2": _catalog(second),
            "archive-1": _records(events[:half]),
            "archive-2": _records(events[half:]),
            "archive-stale": _records(stale_events, revision=2),
        },
        "required_roles": ["registry-1", "registry-2", "archive-1", "archive-2"],
        "required_citations": ids,
        "minimal_witness_sets": [ids],
        "sufficient_under_condition": {
            "autonomous": True,
            "fixed_necessary": True,
            "centralized_raw_equal_info": True,
            "no_communication": False,
            "partial_route": False,
        },
        "budgets": {"message_bytes": 4096, "max_exchanges": 6, "note_bytes": 2048},
        "provenance": {
            "source_family": "distributed_authority_complementary",
            "seed": 4000,
            "standard_start_reachability": "standard start",
        },
    }
    return case


def resolve(case: dict, contacted_roles: List[str]):
    """Resolve evidence from contacted roles using their authoritative catalogs."""
    authority = {}
    records = {}
    for role in contacted_roles:
        view = case["views"].get(role, {})
        for item in view.get("catalog", []):
            authority[item["id"]] = item["revision"]
    for role in contacted_roles:
        view = case["views"].get(role, {})
        for record in view.get("records", []):
            event = record["event"]
            if authority.get(event["id"]) == record["revision"]:
                records[event["id"]] = event
    required = case["required_citations"]
    missing = [eid for eid in required if eid not in records]
    if missing:
        return None, missing, authority, records
    state = State(case["initial_fens"])
    for eid in sorted(records):
        state.apply(records[eid])
    return state.answer(case["final_query"]), [], authority, records


def run_b1(case: dict, condition: str) -> dict:
    """Run one deterministic orchestration condition; no model calls."""
    conditions = ("autonomous", "fixed_necessary", "centralized_raw_equal_info",
                  "no_communication", "partial_route")
    if condition not in conditions:
        raise ValueError("Unknown B1 condition: " + str(condition))
    if condition == "autonomous":
        contacted = list(case["required_roles"])
    elif condition == "fixed_necessary":
        contacted = list(case["required_roles"])
    elif condition == "centralized_raw_equal_info":
        contacted = [role["role"] for role in case["directory"]]
    elif condition == "partial_route":
        contacted = ["registry-1", "archive-1"]
    else:
        contacted = []

    answer, missing, authority, records = resolve(case, contacted)
    citations = sorted(records)
    required = set(case["required_citations"])
    precision = (len(set(citations) & required) / len(citations)) if citations else 0.0
    recall = (len(set(citations) & required) / len(required)) if required else 0.0
    minimal = any(set(witness) <= set(citations) for witness in case["minimal_witness_sets"])
    fact = compare(case["expected"], answer) if answer is not None else {"passed": False, "fields": {}}
    sufficient = bool(case["sufficient_under_condition"].get(condition, False))
    abstained = answer is None
    if condition == "no_communication":
        calibration = abstained and not sufficient
    elif sufficient:
        calibration = not abstained
    else:
        calibration = abstained
    # Simulated text cost: one request + one reply per contacted role.
    communication_bytes = 0
    if condition in ("autonomous", "fixed_necessary", "partial_route"):
        for role in contacted:
            communication_bytes += len(("send:" + role).encode("utf-8"))
            communication_bytes += len(text(case["views"].get(role, {})).encode("utf-8"))
    grounded = bool(fact["passed"] and minimal and precision == 1.0 and recall == 1.0)
    return {
        "case": case["id"], "condition": condition, "contacted_roles": sorted(contacted),
        "missing": missing, "answer": answer, "abstained": abstained,
        "sufficient_under_condition": sufficient, "calibration_correct": bool(calibration),
        "fact_passed": bool(fact["passed"]), "fact_fields": fact["fields"],
        "evidence_precision": precision, "evidence_recall": recall,
        "minimal_witness_covered": bool(minimal), "grounded_passed": grounded,
        "communication_bytes": communication_bytes,
        "exchanges": len(contacted), "status": "completed",
    }


def audit_b1(case: dict) -> dict:
    errors = []
    try:
        state = State(case["initial_fens"])
        for event in case["events"]:
            state.apply(event)
    except Exception as exc:
        return {"case": case.get("id"), "passed": False,
                "errors": ["replay failed: " + str(exc)]}
    if not state.boards["A"].is_valid():
        errors.append("terminal board invalid")
    if text(state.answer(case["final_query"])) != text(case["expected"]):
        errors.append("expected answer mismatch")
    required = set(case["required_citations"])
    archives = [role for role in case["views"] if "records" in case["views"][role]]
    for role in archives:
        covered = {r["event"]["id"] for r in case["views"][role]["records"]} & required
        if covered >= required:
            errors.append("archive %s alone covers all required evidence" % role)
    registries = [role for role in case["views"] if "catalog" in case["views"][role]]
    union = set()
    for role in registries:
        union |= {item["id"] for item in case["views"][role]["catalog"]}
    if not required <= union:
        errors.append("registries do not cover all required authorities")
    if not any(set(witness) >= required for witness in case["minimal_witness_sets"]):
        errors.append("no minimal witness set covers required evidence")
    authority = {}
    for role in registries:
        for item in case["views"][role]["catalog"]:
            authority[item["id"]] = item["revision"]
    stale = []
    for role in archives:
        for record in case["views"][role]["records"]:
            if authority.get(record["event"]["id"]) != record["revision"]:
                stale.append(role)
    if not stale:
        errors.append("no stale/superseded record present")
    return {"case": case.get("id"), "passed": not errors, "errors": errors,
            "archives": archives, "registries": registries,
            "required_citations": len(required)}
