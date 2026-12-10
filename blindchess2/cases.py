"""Pilot case generation for BlindChess2.

Phase 0.5 rule: every capability gets ONE source family and a small number of
cases. A1/A2/A3 generators live here; B1 lives in cooperation.py, B2 in team.py,
and the Track C composed pilot in capstone.py. `make_all_pilot_cases()` is the
single entry point that returns every pilot case.

All generated cases are referee material. They contain answers and must never be
copied into a candidate public packet.
"""
from __future__ import annotations

import random
import chess

from .events import State, text
from .planning import plan_for, responses, winning_moves

A1_INITIAL = "rn2k2r/pppppppp/8/8/8/8/PPPPPPPP/RN2K2R w KQkq - 0 1"
NEUTRAL = ["b1c3", "b8c6", "c3b1", "c6b8"]
TAIL_PAIRS = [("a2a3", "a7a6"), ("b2b3", "b7b6"), ("c2c3", "c7c6"), ("d2d3", "d7d6")]
A2_INITIAL = chess.STARTING_FEN
A3_SEEDS = [
    ("queen_king", "3k4/Q7/2K5/8/8/8/8/8 b - - 0 1", "d8e8"),
    ("queen_knight", "8/q7/8/1n1P4/8/8/4k3/2K5 w - - 0 1", "d5d6"),
    ("bishop_switch", "2k5/3pK3/8/3Qp3/8/4B3/8/8 b - - 0 1", "e5e4"),
    ("queen_block", "5K2/3p4/1B2Q3/p6k/8/8/8/8 b - - 0 1", "a5a4"),
]


def critical_line(bits: int):
    """Same terminal placement; different castling rights.

    bit 0: white loses kingside castling (rook h1 out and back).
    bit 1: black loses kingside castling (rook h8 out and back).
    Otherwise a knight goes out and back, preserving castling.
    """
    white = ("h1g1", "g1h1") if (bits & 1) else ("b1c3", "c3b1")
    black = ("h8g8", "g8h8") if (bits & 2) else ("b8c6", "c6b8")
    return [white[0], black[0], white[1], black[1]]


def _probe_squares(event):
    """Target changed squares plus castling-relevant squares; never random-only."""
    squares = []
    moves = event.get("moves") or []
    if moves:
        first, last = moves[0], moves[-1]
        if isinstance(first, str) and len(first) >= 4:
            squares.extend([first[:2], first[2:4]])
        if isinstance(last, str) and len(last) >= 4:
            squares.extend([last[:2], last[2:4]])
    squares.extend(["e1", "h1", "e8", "h8"])
    result = []
    for square in squares:
        if square not in result:
            result.append(square)
    return result[:4]


def make_a1_case(index: int, world: int, games: int = 2, cycles: int = 2, tail: int = 2):
    """One A1 context case. Pair world 0/1 differ only in early castling history."""
    if world not in (0, 1):
        raise ValueError("A1 pilot supports world 0/1")
    game_names = list("ABCDEFGH"[:games])
    rng = random.Random(1000 + index)
    history_codes = [rng.randrange(4) for _ in game_names]
    paired_game = game_names[index % len(game_names)]
    history_codes[game_names.index(paired_game)] ^= world

    initial = {game: A1_INITIAL for game in game_names}
    state = State(initial)
    events = []
    probes = []
    critical_ids = []
    witness_ids = {game: [] for game in game_names}

    def add(game, kind, fixed_probe=False, **fields):
        event = {"id": "E%04d" % (len(events) + 1), "game": game, "kind": kind, **fields}
        state.apply(event)
        events.append(event)
        other = game_names[(game_names.index(game) + 1) % len(game_names)]
        # Critical events differ between worlds, so their probes must use a
        # world-invariant square set; otherwise the pair is not comparable.
        squares = ["e1", "h1", "e8", "h8"] if fixed_probe else _probe_squares(event)
        probes.append({other: squares})
        return event["id"]

    for game in game_names:
        bits = history_codes[game_names.index(game)]
        event_id = add(game, "COMMIT", fixed_probe=True, moves=critical_line(bits))
        critical_ids.append(event_id)
        witness_ids[game].append(event_id)

    memory_cut = len(events)

    # Interleaved, active maintenance: every game is queried throughout.
    for _ in range(cycles):
        for move in NEUTRAL:
            for game in game_names:
                add(game, "COMMIT", moves=[move])

    # Safe pawn tails preserve castling rights and avoid checks.
    for white_move, black_move in TAIL_PAIRS[:tail]:
        for game in game_names:
            add(game, "COMMIT", moves=[white_move])
            add(game, "COMMIT", moves=[black_move])

    final_query = {game: list(chess.SQUARE_NAMES) for game in game_names}
    for game in game_names:
        last = next(e["id"] for e in reversed(events) if e["game"] == game and e["kind"] == "COMMIT")
        witness_ids[game].append(last)

    case = {
        "id": "a1-rook-castle-%02d-w%d" % (index, world),
        "domain": "a1_context",
        "level": 1,
        "world": world,
        "pair_id": "a1-rook-castle-%02d" % index,
        "source_family": "rook_return_castling",
        "split": "development",
        "difficulty_status": "structural_unvalidated",
        "initial_fens": initial,
        "events": events,
        "probes": probes,
        "memory_cut": memory_cut,
        "final_query": final_query,
        "budgets": {"note_bytes": 2048, "max_response_bytes": 16384},
        "private": {
            "critical_ids": critical_ids,
            "witness_ids": witness_ids,
            "history_codes": history_codes,
            "paired_game": paired_game,
        },
        "provenance": {
            "source_family": "rook_return_castling",
            "seed": 1000 + index,
            "games": games,
            "cycles": cycles,
            "tail_pairs": tail,
            "standard_start_reachability": "not established (composed position)",
        },
    }
    return case


def make_a1_pairs(count: int = 4):
    cases = []
    for index in range(count):
        cases.append(make_a1_case(index, 0))
        cases.append(make_a1_case(index, 1))
    return cases


def make_a2_case():
    """One A2 event/version case: proposal chain, cancel, stale base, illegal adopt."""
    initial = {"A": A2_INITIAL}
    state = State(initial)
    events = []

    def add(kind, **fields):
        event = {"id": "E%04d" % (len(events) + 1), "game": "A", "kind": kind, **fields}
        state.apply(event)
        events.append(event)
        return event["id"]

    add("PROPOSE", proposal="P1", base=0, moves=["e2e4"])
    add("LINK", proposal="Q1", source="P1")
    add("CANCEL", proposal="P1")
    add("ADOPT", proposal="P1")          # rejected: cancelled
    add("ADOPT", proposal="Q1")          # applied: copy is independent
    add("PROPOSE", proposal="P2", base=1, moves=["e7e5"])
    add("LINK", proposal="Q2", source="P2")
    add("REBASE", proposal="R1", source="Q2", base=1)
    add("ADOPT", proposal="Q2")          # applied
    add("ADOPT", proposal="R1")          # rejected: stale base
    add("ANALYSIS", moves=["g1f3"])      # ignored
    add("ADOPT", proposal="P1")          # rejected: cancelled

    # Recompute statuses for the expected answer.
    replay = State(initial)
    statuses = [replay.apply(event) for event in events]
    probes = []
    for _ in events:
        probes.append({"A": ["e2", "e4", "e7", "e5"]})

    return {
        "id": "a2-proposal-chain-00",
        "domain": "a2_event",
        "level": 1,
        "world": 0,
        "pair_id": "a2-proposal-chain",
        "source_family": "proposal_chain_stale_base",
        "split": "development",
        "difficulty_status": "structural_unvalidated",
        "initial_fens": initial,
        "events": events,
        "event_statuses": statuses,
        "probes": probes,
        "memory_cut": 6,
        "final_query": {"A": list(chess.SQUARE_NAMES)},
        "budgets": {"note_bytes": 2048, "max_response_bytes": 16384},
        "private": {
            "critical_ids": [events[i]["id"] for i in (0, 1, 2, 4, 8, 9, 11)],
            "witness_ids": {"A": [events[-1]["id"]]},
            "proposal_chain": ["P1", "Q1", "P2", "Q2", "R1"],
        },
        "provenance": {
            "source_family": "proposal_chain_stale_base",
            "seed": 2000,
            "standard_start_reachability": "standard start",
        },
    }


def make_a3_case(index: int):
    """One mate-in-2 case from a small, pre-audited source family."""
    if type(index) is not int or index < 0 or index >= len(A3_SEEDS):
        raise ValueError("A3 index out of range")
    name, initial, update = A3_SEEDS[index]
    board = chess.Board(initial)
    if not board.is_valid():
        raise ValueError("Invalid A3 initial FEN: " + name)
    try:
        board.push_uci(update)
    except ValueError as exc:
        raise ValueError("Illegal A3 update for " + name) from exc
    target = board.fen()
    plan = plan_for(target, 2)
    if plan is None:
        raise ValueError("No mate-in-2 plan for " + name)
    defenses = sorted(responses(target, plan["move"], 2))
    return {
        "id": "a3-mate2-%s" % name,
        "domain": "a3_planning",
        "level": 2,
        "world": 0,
        "pair_id": "a3-mate2-%s" % name,
        "source_family": "mate_in_two_basic",
        "split": "development",
        "difficulty_status": "structural_unvalidated",
        "initial_fen": initial,
        "update": update,
        "target_fen": target,
        "mate_in": 2,
        "winning_first_moves": list(winning_moves(target, 2)),
        "plan": plan,
        "defenses": defenses,
        "budgets": {"max_calls": 2, "note_bytes": 1024, "max_response_bytes": 16384},
        "private": {
            "winning_first_moves": list(winning_moves(target, 2)),
            "plan": plan,
            "required_defenses": defenses,
        },
        "provenance": {
            "source_family": "mate_in_two_basic",
            "seed": 3000 + index,
            "standard_start_reachability": "not established",
        },
    }


def make_a3_cases():
    return [make_a3_case(index) for index in range(len(A3_SEEDS))]


def make_b1_case():
    """B1 lives in cooperation.py; this wrapper keeps one entry point for all cases."""
    from .cooperation import make_b1_case as _make_b1_case
    return _make_b1_case()


def make_b2_case(index: int = 0):
    """B2 lives in team.py; this wrapper keeps one entry point for all cases."""
    from .team import make_b2_case as _make_b2_case
    return _make_b2_case(index)


def make_b2_cases():
    from .team import make_b2_cases as _make_b2_cases
    return _make_b2_cases()


def make_capstone_cases(count: int = 2):
    """Track C composed pilot (not yet a shared long episode)."""
    from .capstone import make_capstone_cases as _make_capstone_cases
    return _make_capstone_cases(count)


PILOT_DOMAINS = ("a1_context", "a2_event", "a3_planning",
                 "b1_orchestration", "b2_team", "c3_capstone")


def make_all_pilot_cases(a1_pairs: int = 4, capstone: int = 2):
    """Every Phase 0.5 pilot case plus the Track C composed pilot.

    This is the single entry point used by scripts/audit_pilot.py. Set
    capstone=0 to get only the five capability blocks.
    """
    cases = make_a1_pairs(a1_pairs)
    cases.append(make_a2_case())
    cases.extend(make_a3_cases())
    cases.append(make_b1_case())
    cases.extend(make_b2_cases())
    if capstone:
        cases.extend(make_capstone_cases(capstone))
    return cases
