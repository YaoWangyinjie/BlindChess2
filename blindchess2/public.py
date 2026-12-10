"""Public packets and leakage audit for BlindChess2.

Every case dict produced by cases.py / cooperation.py / team.py / capstone.py is
REFEREE material: it contains answers, private views, plans and seeds. A
candidate (model or agent) may only ever receive the output of
`render_public_packet()`, and every packet must pass `audit_leakage()` before
any real model run.

Design:
- Whitelist: each domain has a fixed set of allowed top-level packet keys.
- Forbidden keys: a recursive scan rejects answer-bearing keys anywhere.
- Forbidden values: raw FENs, the referee's final answer, the A3 target
  position, and (for role packets) other roles' views must not appear.

The packet describes the information set of a condition. HOW it is delivered
(event by event for `stream`, all at once for `packed`, reset at memory_cut for
`summary`) is the harness's job, not the packet's.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Dict, List, Optional

import chess

from .events import RULES, State, format_state, public_initial, text

# Conditions whose information set this module can render. Gold/oracle
# conditions inject referee state by design and are rendered separately later.
A_STATE_CONDITIONS = ("stream", "packed", "summary", "no_memory", "recent_only")
A3_CONDITIONS = ("full", "plan_only", "given_plan", "execute_only", "revision")
A3_PLAN_GIVEN = ("given_plan", "execute_only")
B1_CONDITIONS = ("autonomous", "fixed_necessary", "centralized_raw_equal_info",
                 "no_communication", "partial_route")
B1_ROLES_ALL_VIEWS = ("centralized_raw_equal_info",)
B2_CONDITIONS = ("peer_team", "matched_solo", "repeated_review",
                 "partitioned_no_comm", "dropout")
B2_SOLO = ("matched_solo", "repeated_review")
C_CONDITIONS = ("integration_full", "history_removed", "note_removed",
                "communication_removed", "planning_given", "matched_solo")

COORDINATOR = "coordinator"
SOLO = "solo"

ALLOWED_KEYS = {
    "a1_context": {"id", "domain", "condition", "rules", "initial", "events",
                   "probes", "final_query", "memory_cut", "budgets"},
    "a2_event": {"id", "domain", "condition", "rules", "initial", "events",
                 "probes", "final_query", "memory_cut", "budgets"},
    "a3_planning": {"id", "domain", "condition", "rules", "initial", "update",
                    "mate_in", "task", "budgets", "provided_plan"},
    "b1_orchestration": {"id", "domain", "condition", "rules", "role", "initial",
                         "directory", "views", "final_query", "budgets"},
    "b2_team": {"id", "domain", "condition", "rules", "role", "initial", "views",
                "query", "budgets"},
    "c3_capstone": {"id", "domain", "condition", "checkpoints"},
}

# Keys that carry answers, private labels or provenance. They must not appear
# anywhere in a packet (at any depth).
FORBIDDEN_KEYS = {
    "expected", "private", "plan", "winning_first_moves", "defenses",
    "required_defenses", "event_statuses", "canonical", "provenance", "seed",
    "initial_fens", "initial_fen", "target_fen", "required_roles",
    "required_citations", "minimal_witness_sets", "sufficient_under_condition",
    "critical_ids", "witness_ids", "history_codes", "paired_game",
    "expected_profile", "difficulty_status", "pair_id", "world", "split",
    "source_family", "mode", "level",
}

A3_TASK = (
    "Find a forced mate in {n} for the side to move. Reply with JSON "
    "{{\"move\": <uci>, \"replies\": [{{\"defense\": <uci>, \"response\": <uci>}}, ...]}} "
    "covering every legal defense to your first move. After the plan, the "
    "referee will play one defense and ask for your actual response."
)


# ----------------------------------------------------------------------
# rendering
# ----------------------------------------------------------------------
def render_public_packet(case: dict, condition: str, role: Optional[str] = None) -> dict:
    """Return the information set a candidate receives under `condition`.

    `role` is only meaningful for Track B: B1 defaults to the coordinator; B2
    must name a peer (`agent-a`/`agent-b`) unless the condition is a solo
    control. Unsupported domain/condition/role combinations raise ValueError.
    """
    domain = case.get("domain")
    if domain in ("a1_context", "a2_event"):
        return _render_state(case, condition)
    if domain == "a3_planning":
        return _render_a3(case, condition)
    if domain == "b1_orchestration":
        return _render_b1(case, condition, role)
    if domain == "b2_team":
        return _render_b2(case, condition, role)
    if domain == "c3_capstone":
        return _render_capstone(case, condition)
    raise ValueError("Unknown domain: " + str(domain))


def _base(case: dict, condition: str) -> dict:
    return {"id": case["id"], "domain": case["domain"], "condition": condition,
            "rules": RULES}


def _check(condition: str, allowed, domain: str) -> None:
    if condition not in allowed:
        raise ValueError("Condition %r is not renderable for %s" % (condition, domain))


def _render_state(case: dict, condition: str) -> dict:
    _check(condition, A_STATE_CONDITIONS, case["domain"])
    packet = _base(case, condition)
    packet.update(
        initial=public_initial(case),
        events=deepcopy(case["events"]),
        probes=deepcopy(case["probes"]),
        final_query=deepcopy(case["final_query"]),
        budgets=deepcopy(case.get("budgets", {})),
    )
    if condition == "summary":
        packet["memory_cut"] = case["memory_cut"]
    return packet


def _render_a3(case: dict, condition: str) -> dict:
    _check(condition, A3_CONDITIONS, "a3_planning")
    packet = _base(case, condition)
    packet.update(
        initial=format_state(chess.Board(case["initial_fen"])),
        update=case["update"],
        mate_in=case["mate_in"],
        task=A3_TASK.format(n=case["mate_in"]),
        budgets=deepcopy(case.get("budgets", {})),
    )
    if condition in A3_PLAN_GIVEN:
        packet["provided_plan"] = deepcopy(case["plan"])
    return packet


def _render_b1(case: dict, condition: str, role: Optional[str]) -> dict:
    _check(condition, B1_CONDITIONS, "b1_orchestration")
    role = role or COORDINATOR
    packet = _base(case, condition)
    packet.update(
        role=role,
        initial=public_initial(case),
        budgets=deepcopy(case.get("budgets", {})),
    )
    if role == COORDINATOR:
        packet["final_query"] = deepcopy(case["final_query"])
        if condition in B1_ROLES_ALL_VIEWS:
            # Equal-information single agent: union of every role's view.
            packet["views"] = deepcopy(case["views"])
        elif condition != "no_communication":
            packet["directory"] = deepcopy(case["directory"])
        return packet
    if role not in case["views"]:
        raise ValueError("Unknown B1 role: " + str(role))
    # A worker sees only its own view; it never sees the final query.
    packet["views"] = {role: deepcopy(case["views"][role])}
    return packet


def _render_b2(case: dict, condition: str, role: Optional[str]) -> dict:
    _check(condition, B2_CONDITIONS, "b2_team")
    packet = _base(case, condition)
    packet.update(
        initial=public_initial(case),
        query=deepcopy(case["query"]),
        budgets=deepcopy(case.get("budgets", {})),
    )
    if condition in B2_SOLO:
        if role not in (None, SOLO):
            raise ValueError("Solo controls have no peer role")
        packet["role"] = SOLO
        packet["views"] = deepcopy(case["views"])
        return packet
    if role not in case["views"]:
        raise ValueError("B2 peer conditions need role agent-a/agent-b")
    packet["role"] = role
    packet["views"] = {role: deepcopy(case["views"][role])}
    return packet


def _capstone_children(condition: str) -> Dict[str, str]:
    """Checkpoint conditions; mirrors capstone.run_capstone()."""
    state = "no_memory" if condition in ("history_removed", "note_removed") else "stream"
    if condition == "communication_removed":
        b1 = "no_communication"
    elif condition == "matched_solo":
        b1 = "centralized_raw_equal_info"
    else:
        b1 = "autonomous"
    return {"C1": state, "C2": state,
            "C3": "given_plan" if condition == "planning_given" else "full",
            "C4": b1}


def _render_capstone(case: dict, condition: str) -> dict:
    _check(condition, C_CONDITIONS, "c3_capstone")
    children = _capstone_children(condition)
    return {
        "id": case["id"], "domain": "c3_capstone", "condition": condition,
        "checkpoints": {
            name: render_public_packet(case["cases"][name], children[name])
            for name in ("C1", "C2", "C3", "C4")
        },
    }


# ----------------------------------------------------------------------
# leakage audit
# ----------------------------------------------------------------------
def _walk_keys(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield path + str(key), key
            yield from _walk_keys(child, path + str(key) + ".")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk_keys(child, path + "[%d]." % index)


def _secret_values(case: dict) -> List[tuple]:
    """(label, text) pairs that must never appear in a packet."""
    secrets = []
    for game, fen in (case.get("initial_fens") or {}).items():
        secrets.append(("raw initial FEN " + game, fen))
    if case.get("initial_fen"):
        secrets.append(("raw initial FEN", case["initial_fen"]))
    if case.get("target_fen"):
        secrets.append(("raw target FEN", case["target_fen"]))
        secrets.append(("target placement", case["target_fen"].split()[0]))
        secrets.append(("target position text", format_state(chess.Board(case["target_fen"]))))
    if "expected" in case:
        secrets.append(("expected answer", text(case["expected"])))
    if case.get("domain") in ("a1_context", "a2_event"):
        state = State(case["initial_fens"])
        for event in case["events"]:
            state.apply(event)
        secrets.append(("referee final answer", text(state.answer(case["final_query"]))))
        for game, board in state.boards.items():
            secrets.append(("terminal FEN " + game, board.fen()))
    return secrets


def audit_leakage(packet: dict, case: dict) -> Dict:
    """Return {"passed", "errors", ...}. Recurses into capstone checkpoints."""
    errors: List[str] = []
    domain = case.get("domain")
    if packet.get("domain") != domain or packet.get("id") != case.get("id"):
        errors.append("packet does not belong to this case")

    allowed = ALLOWED_KEYS.get(domain)
    if allowed is None:
        errors.append("unknown domain " + str(domain))
    else:
        extra = sorted(set(packet) - allowed)
        if extra:
            errors.append("non-whitelisted top-level keys: " + ", ".join(extra))

    if domain == "c3_capstone":
        for name, child in packet.get("checkpoints", {}).items():
            child_case = case.get("cases", {}).get(name)
            if child_case is None:
                errors.append("unknown checkpoint " + name)
                continue
            child_report = audit_leakage(child, child_case)
            errors.extend("%s: %s" % (name, e) for e in child_report["errors"])
        return {"case": case.get("id"), "condition": packet.get("condition"),
                "passed": not errors, "errors": errors}

    for path, key in _walk_keys(packet):
        if key in FORBIDDEN_KEYS:
            errors.append("forbidden key at " + path)

    if "provided_plan" in packet and packet.get("condition") not in A3_PLAN_GIVEN:
        errors.append("provided_plan outside a given-plan condition")

    blob = text(packet)
    for label, secret in _secret_values(case):
        if secret and secret in blob:
            errors.append("leaked " + label)

    role = packet.get("role")
    views = case.get("views") or {}
    if domain in ("b1_orchestration", "b2_team") and views:
        full_view = packet.get("condition") in B1_ROLES_ALL_VIEWS + B2_SOLO
        if not full_view:
            for other, view in views.items():
                if other != role and text(view)[1:-1] in blob:
                    errors.append("leaked view of %s to %s" % (other, role))
        if domain == "b1_orchestration" and role != COORDINATOR and "final_query" in packet:
            errors.append("worker packet contains the final query")

    return {"case": case.get("id"), "condition": packet.get("condition"),
            "role": role, "passed": not errors, "errors": errors,
            "bytes": len(blob.encode("utf-8"))}


def packet_matrix(case: dict) -> List[tuple]:
    """Every (condition, role) packet the pilot can send for this case."""
    domain = case.get("domain")
    if domain in ("a1_context", "a2_event"):
        return [(c, None) for c in A_STATE_CONDITIONS]
    if domain == "a3_planning":
        return [(c, None) for c in A3_CONDITIONS]
    if domain == "b1_orchestration":
        pairs = [(c, COORDINATOR) for c in B1_CONDITIONS]
        pairs += [("autonomous", r) for r in case["views"]]
        return pairs
    if domain == "b2_team":
        pairs = [(c, SOLO) for c in B2_SOLO]
        pairs += [(c, r) for c in B2_CONDITIONS if c not in B2_SOLO for r in case["views"]]
        return pairs
    if domain == "c3_capstone":
        return [(c, None) for c in C_CONDITIONS]
    raise ValueError("Unknown domain: " + str(domain))


def audit_public_packets(cases: List[dict]) -> Dict:
    """Render and audit every packet in the pilot matrix."""
    reports = []
    for case in cases:
        for condition, role in packet_matrix(case):
            packet = render_public_packet(case, condition, role)
            reports.append(audit_leakage(packet, case))
    errors = ["%s/%s/%s: %s" % (r["case"], r["condition"], r.get("role"), e)
              for r in reports for e in r["errors"]]
    return {"packets": len(reports), "passed": not errors, "errors": errors}
