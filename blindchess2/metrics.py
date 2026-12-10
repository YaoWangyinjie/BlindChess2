"""Grading and metric helpers for BlindChess2.

Scores are deliberately decomposed: exact state, occupied/empty squares,
historical rights, turn/version, event status, and paired discrimination.
Never collapse them into one opaque pass/fail.
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional


def parse_json(raw):
    """Return (value, format_valid). Only a JSON object is accepted here."""
    if isinstance(raw, dict):
        return raw, True
    if not isinstance(raw, str):
        return None, False
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return None, False
    return value, isinstance(value, dict)


def compare(expected, got) -> Dict:
    """Exact type-and-value comparison with per-field labels."""
    fields: Dict[str, bool] = {}

    def walk(want, have, prefix):
        if isinstance(want, dict):
            if not isinstance(have, dict):
                for key in want:
                    fields[prefix + key] = False
                return
            for key, value in want.items():
                walk(value, have.get(key), prefix + key + ".")
        else:
            fields[prefix[:-1] if prefix.endswith(".") else prefix] = (
                type(want) is type(have) and want == have
            )

    walk(expected, got, "")
    return {"fields": fields, "passed": bool(fields) and all(fields.values())}


def state_breakdown(expected: Dict, got: Optional[Dict]) -> Dict:
    """Per-game exact plus occupied/empty/rights/turn/version breakdown."""
    rows = {}
    if not isinstance(got, dict):
        got = {}
    for game, want in expected.items():
        have = got.get(game, {})
        want_pieces = want.get("pieces", {}) if isinstance(want, dict) else {}
        have_pieces = have.get("pieces", {}) if isinstance(have, dict) else {}
        occupied = [sq for sq, piece in want_pieces.items() if piece != "."]
        empty = [sq for sq, piece in want_pieces.items() if piece == "."]
        occupied_ok = sum(
            1 for sq in occupied
            if type(have_pieces.get(sq)) is type(want_pieces[sq]) and have_pieces.get(sq) == want_pieces[sq]
        )
        empty_ok = sum(
            1 for sq in empty
            if type(have_pieces.get(sq)) is type(want_pieces[sq]) and have_pieces.get(sq) == want_pieces[sq]
        )
        exact = compare(want, have)["passed"]
        rows[game] = {
            "exact": exact,
            "occupied_total": len(occupied),
            "occupied_correct": occupied_ok,
            "empty_total": len(empty),
            "empty_correct": empty_ok,
            "rights_correct": have.get("castling") == want.get("castling"),
            "turn_correct": have.get("turn") == want.get("turn"),
            "version_correct": have.get("version") == want.get("version"),
        }
    return rows


def paired_discrimination(pair_results: List[Dict]) -> Optional[bool]:
    """For a two-world pair: both exact AND the two answers differ.

    This is the core A1 signal: a system that ignores early history tends to
    return the same answer for both worlds, even if one answer is accidentally
    correct.
    """
    if len(pair_results) != 2:
        return None
    a, b = pair_results
    if "answer" not in a or "answer" not in b:
        return None
    same = json.dumps(a["answer"], sort_keys=True) == json.dumps(b["answer"], sort_keys=True)
    return bool(a.get("passed") and b.get("passed") and not same)


def first_error(trace: List[Dict]) -> Optional[int]:
    for index, row in enumerate(trace):
        if not row.get("passed", False):
            return index
    return None


def summarize(trace: List[Dict], final_passed: bool) -> Dict:
    updates = [row for row in trace if row.get("stage") == "update"]
    return {
        "final_passed": bool(final_passed),
        "updates": len(updates),
        "updates_passed": sum(1 for row in updates if row.get("passed")),
        "first_error_update": first_error(updates),
        "all_updates_passed": all(row.get("passed") for row in updates) if updates else True,
    }
