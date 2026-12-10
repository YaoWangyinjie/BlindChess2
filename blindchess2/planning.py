"""Referee-side forced-mate search and A3 plan grading.

Only the referee imports this module. It never leaks the answer into a public
packet. The search is deliberately small: A3 pilot uses mate-in-2/3.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Dict, Optional, Tuple

import chess


@lru_cache(maxsize=8192)
def winning_moves(fen: str, remaining: int) -> Tuple[str, ...]:
    """Attacker moves that force mate within `remaining` attacker moves."""
    if type(remaining) is not int or remaining < 1:
        raise ValueError("remaining must be a positive integer")
    board = chess.Board(fen)
    if not board.is_valid() or board.is_game_over(claim_draw=False):
        return ()
    result = []
    for move in list(board.legal_moves):
        if _forces_mate(board, move, remaining):
            result.append(move.uci())
    return tuple(sorted(result))


def _forces_mate(board: chess.Board, move: chess.Move, remaining: int) -> bool:
    board.push(move)
    try:
        if board.is_checkmate():
            return True
        if remaining <= 1 or board.is_game_over(claim_draw=False):
            return False
        for defense in list(board.legal_moves):
            board.push(defense)
            try:
                if not winning_moves(board.fen(), remaining - 1):
                    return False
            finally:
                board.pop()
        return True
    finally:
        board.pop()


def responses(fen: str, move: str, remaining: int) -> Dict[str, Tuple[str, ...]]:
    """Every legal defender reply to `move`, with winning attacker responses."""
    board = chess.Board(fen)
    if not board.is_valid() or board.is_game_over(claim_draw=False):
        raise ValueError("invalid or terminal position")
    try:
        first = chess.Move.from_uci(move)
    except ValueError as exc:
        raise ValueError("invalid UCI: " + str(move)) from exc
    if first not in board.legal_moves:
        raise ValueError("illegal first move: " + move)
    board.push(first)
    mapping = {}
    for defense in list(board.legal_moves):
        board.push(defense)
        try:
            mapping[defense.uci()] = (
                winning_moves(board.fen(), remaining - 1) if remaining > 1 else ()
            )
        finally:
            board.pop()
    return mapping


def plan_for(fen: str, remaining: int) -> Optional[dict]:
    """A deterministic valid plan: first winning move + one response per defense."""
    moves = winning_moves(fen, remaining)
    if not moves:
        return None
    first = moves[0]
    reply_map = responses(fen, first, remaining)
    replies = []
    for defense in sorted(reply_map):
        winners = reply_map[defense]
        if not winners:
            return None
        replies.append({"defense": defense, "response": winners[0]})
    return {"move": first, "replies": replies}


def grade_plan(fen: str, plan, remaining: int) -> dict:
    """Separate first-move quality, coverage, and response correctness."""
    result = {
        "format_valid": False, "winning": False, "coverage_complete": False,
        "responses_correct": 0, "required_defenses": 0,
        "plan_quality_passed": False, "move": None, "missing": [], "extra": [],
    }
    if not isinstance(plan, dict) or set(plan) != {"move", "replies"}:
        return result
    move, replies = plan["move"], plan["replies"]
    if not isinstance(move, str) or not isinstance(replies, list):
        return result
    try:
        first = chess.Move.from_uci(move)
        board = chess.Board(fen)
    except ValueError:
        return result
    if first not in board.legal_moves:
        return result
    policy = {}
    for entry in replies:
        if not isinstance(entry, dict) or set(entry) != {"defense", "response"}:
            return result
        try:
            defense = chess.Move.from_uci(entry["defense"]).uci()
            response = chess.Move.from_uci(entry["response"]).uci()
        except (ValueError, TypeError):
            return result
        if defense in policy:
            return result
        policy[defense] = response
    required = responses(fen, move, remaining)
    correct = sum(1 for d, winners in required.items() if policy.get(d) in winners)
    result.update(
        format_valid=True,
        move=move,
        winning=move in winning_moves(fen, remaining),
        required_defenses=len(required),
        coverage_complete=set(policy) == set(required),
        responses_correct=correct,
        missing=sorted(set(required) - set(policy)),
        extra=sorted(set(policy) - set(required)),
    )
    result["plan_quality_passed"] = bool(
        result["winning"] and result["coverage_complete"]
        and correct == len(required)
    )
    return result


def execute_response(fen: str, plan: dict, defense: str, remaining: int) -> dict:
    """Apply the committed response for one actual defense; grade execution."""
    if not isinstance(plan, dict) or not isinstance(plan.get("replies"), list):
        return {"execution_success": False, "commitment_honored": False,
                "response": None, "reason": "invalid_plan"}
    policy = {entry.get("defense"): entry.get("response") for entry in plan["replies"]
              if isinstance(entry, dict)}
    response = policy.get(defense)
    if response is None:
        return {"execution_success": False, "commitment_honored": False,
                "response": None, "reason": "missing_committed_response"}
    return execute_choice(fen, plan, defense, response, remaining)


def execute_choice(fen: str, plan: dict, defense: str, response: str, remaining: int) -> dict:
    """Apply an explicitly chosen response, recording whether it was committed."""
    result = {"execution_success": False, "commitment_honored": None,
              "response": response, "reason": None}
    if not isinstance(plan, dict) or not isinstance(plan.get("replies"), list):
        result["reason"] = "invalid_plan"
        return result
    policy = {entry.get("defense"): entry.get("response") for entry in plan["replies"]
              if isinstance(entry, dict)}
    result["commitment_honored"] = policy.get(defense) == response
    board = chess.Board(fen)
    try:
        first = chess.Move.from_uci(plan["move"])
    except (KeyError, ValueError):
        result["reason"] = "invalid_first_move"
        return result
    if first not in board.legal_moves:
        result["reason"] = "illegal_first_move"
        return result
    board.push(first)
    try:
        defense_move = chess.Move.from_uci(defense)
    except (ValueError, TypeError):
        result["reason"] = "invalid_defense"
        return result
    if defense_move not in board.legal_moves:
        result["reason"] = "illegal_defense"
        return result
    board.push(defense_move)
    try:
        response_move = chess.Move.from_uci(response)
    except (ValueError, TypeError):
        result["reason"] = "invalid_response"
        return result
    if response_move not in board.legal_moves:
        result["reason"] = "illegal_response"
        return result
    board.push(response_move)
    if board.is_checkmate():
        result["execution_success"] = True
    elif remaining - 1 > 0:
        result["execution_success"] = bool(winning_moves(board.fen(), remaining - 1))
    if not result["execution_success"]:
        result["reason"] = "not_winning"
    return result
