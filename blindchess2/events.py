"""Deterministic chess event algebra for BlindChess2.

Only the referee imports this module. Candidates receive public text and must
maintain their own state. The event algebra is intentionally small and strict:

COMMIT   apply a legal UCI line; version += 1.
ANALYSIS no state change.
PROPOSE  store an immutable proposal with a base version; no move.
LINK     copy an existing proposal into a new immutable proposal; no move.
CANCEL   mark exactly one proposal cancelled; no move.
REBASE   copy a proposal's moves with a new base version; no move.
ADOPT    apply a proposal only if it exists, is not cancelled, its base equals
         the current game version, and the whole line is legal. Otherwise
         reject atomically with no state change.

Python 3.9 compatible; no third-party dependency beyond python-chess.
"""
from __future__ import annotations

from copy import deepcopy
import json
from typing import Dict, List, Optional

import chess

PIECE_RULES = (
    "Piece codes are case-sensitive: K Q R B N P are white king, queen, rook, "
    "bishop, knight and pawn; k q r b n p are the corresponding black pieces. "
    "A supplied pieces list is complete: every square not listed is empty. "
    "Report an empty square as the string '.'. Coordinates are files a-h and "
    "ranks 1-8. UCI moves give start and destination squares, with an optional "
    "lowercase promotion suffix q, r, b or n."
)
RIGHTS_RULES = (
    "Castling-right codes K,Q,k,q denote white kingside, white queenside, black "
    "kingside and black queenside rights, in that order. Use '-' for no rights. "
    "A retained castling right is distinct from whether castling is legal now."
)
RULES = (
    "Use text only. No tools, code, files, engines, external retrieval or "
    "self-created agents. Games are independent. Each game starts at version 0. "
    "Events have globally unique IDs. COMMIT applies its legal UCI line and "
    "increments that game's version once. PROPOSE stores an immutable named "
    "line with a base state version, without playing it. LINK copies a named "
    "proposal's line and base version into a NEW proposal. REBASE copies a "
    "named proposal's line into a NEW proposal with the stated base version; it "
    "does not play moves or change old proposals. CANCEL prevents adoption of "
    "exactly that proposal, not its previously created copies. ADOPT applies "
    "only if the proposal is not cancelled, its base equals the current game "
    "version, and every move is legal; otherwise reject with no state change. "
    "Successful ADOPT increments the version once. ANALYSIS never changes actual "
    "state. Return event_status: stored for PROPOSE/LINK/REBASE, cancelled for "
    "CANCEL, ignored for ANALYSIS, applied for COMMIT/successful ADOPT, rejected "
    "otherwise. " + PIECE_RULES + " " + RIGHTS_RULES
)


class EventError(ValueError):
    """The event itself is malformed or an official COMMIT is illegal."""


class State:
    """Private referee state for a set of independent games."""

    def __init__(self, initial_fens: Dict[str, str]):
        if not isinstance(initial_fens, dict) or not initial_fens:
            raise EventError("initial_fens must be a nonempty mapping")
        self.initial_fens = dict(initial_fens)
        self.boards = {g: chess.Board(fen) for g, fen in initial_fens.items()}
        self.versions = {g: 0 for g in initial_fens}
        self.proposals = {g: {} for g in initial_fens}
        self.dependencies = {g: [] for g in initial_fens}
        for game, board in self.boards.items():
            if not board.is_valid():
                raise EventError("Invalid initial FEN for game " + game)

    # ------------------------------------------------------------------
    # event application
    # ------------------------------------------------------------------
    def apply(self, event: dict) -> str:
        if not isinstance(event, dict):
            raise EventError("Event must be an object")
        try:
            game = event["game"]
            kind = event["kind"]
            event_id = event["id"]
        except KeyError as exc:
            raise EventError("Event lacks game/kind/id: " + str(exc)) from exc
        if game not in self.boards:
            raise EventError("Unknown game: " + str(game))
        if not isinstance(event_id, str) or not event_id:
            raise EventError("Event id must be a nonempty string")

        board = self.boards[game]
        proposals = self.proposals[game]

        if kind == "COMMIT":
            line = self._line(event.get("moves"))
            self.boards[game] = self._apply_line(board, line)
            self.versions[game] += 1
            self.dependencies[game].append(event_id)
            return "applied"

        if kind == "ANALYSIS":
            return "ignored"

        if kind == "PROPOSE":
            name = self._name(event.get("proposal"))
            if name in proposals:
                raise EventError("Proposal IDs are immutable: " + name)
            proposals[name] = {
                "moves": self._line(event.get("moves")),
                "base": self._base(event.get("base", self.versions[game]), game),
                "sources": [event_id],
                "cancelled": False,
            }
            return "stored"

        if kind == "LINK":
            name = self._name(event.get("proposal"))
            source_name = self._name(event.get("source"))
            if name in proposals:
                raise EventError("Proposal IDs are immutable: " + name)
            if source_name not in proposals:
                raise EventError("Unknown source proposal: " + source_name)
            source = proposals[source_name]
            proposals[name] = {
                "moves": list(source["moves"]),
                "base": source["base"],
                "sources": list(source["sources"]) + [event_id],
                "cancelled": False,
            }
            return "stored"

        if kind == "CANCEL":
            name = self._name(event.get("proposal"))
            if name not in proposals:
                raise EventError("Unknown proposal: " + name)
            proposals[name]["cancelled"] = True
            proposals[name]["sources"].append(event_id)
            return "cancelled"

        if kind == "REBASE":
            name = self._name(event.get("proposal"))
            source_name = self._name(event.get("source"))
            if name in proposals:
                raise EventError("Proposal IDs are immutable: " + name)
            if source_name not in proposals:
                raise EventError("Unknown source proposal: " + source_name)
            source = proposals[source_name]
            proposals[name] = {
                "moves": list(source["moves"]),
                "base": self._base(event.get("base"), game),
                "sources": list(source["sources"]) + [event_id],
                "cancelled": False,
            }
            return "stored"

        if kind == "ADOPT":
            name = self._name(event.get("proposal"))
            proposal = proposals.get(name)
            if proposal is None or proposal["cancelled"] or proposal["base"] != self.versions[game]:
                return "rejected"
            try:
                trial = self._apply_line(board, proposal["moves"])
            except EventError:
                return "rejected"
            self.boards[game] = trial
            self.versions[game] += 1
            self.dependencies[game].append(event_id)
            self.dependencies[game].extend(proposal["sources"])
            return "applied"

        raise EventError("Unknown event kind: " + str(kind))

    # ------------------------------------------------------------------
    # queries
    # ------------------------------------------------------------------
    def answer(self, query: dict) -> dict:
        """Return the requested public fields for each game/square."""
        if not isinstance(query, dict) or not query:
            raise EventError("Query must be a nonempty mapping")
        result = {}
        for game, squares in query.items():
            if game not in self.boards:
                raise EventError("Unknown game in query: " + str(game))
            if not isinstance(squares, list) or not squares:
                raise EventError("Each game query needs a nonempty square list")
            board = self.boards[game]
            pieces = {}
            for square_name in squares:
                try:
                    square = chess.parse_square(square_name)
                except ValueError as exc:
                    raise EventError("Invalid square: " + str(square_name)) from exc
                piece = board.piece_at(square)
                pieces[square_name] = piece.symbol() if piece else "."
            result[game] = {
                "turn": "white" if board.turn else "black",
                "version": self.versions[game],
                "pieces": pieces,
                "castling": board.castling_xfen() or "-",
                "castle_legal": {
                    "e1g1": chess.Move.from_uci("e1g1") in board.legal_moves,
                    "e8g8": chess.Move.from_uci("e8g8") in board.legal_moves,
                },
            }
        return result

    def diagnostic(self) -> dict:
        """Full private state; only for gold_memory/gold_state diagnostics."""
        return {
            "states": {
                game: {"text": format_state(board), "version": self.versions[game]}
                for game, board in self.boards.items()
            },
            "proposals": deepcopy(self.proposals),
        }

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _line(value) -> List[str]:
        if not isinstance(value, list) or not value:
            raise EventError("moves must be a nonempty list of UCI strings")
        for item in value:
            if not isinstance(item, str):
                raise EventError("Each move must be a UCI string")
            try:
                chess.Move.from_uci(item)
            except ValueError as exc:
                raise EventError("Invalid UCI move: " + item) from exc
        return list(value)

    @staticmethod
    def _name(value) -> str:
        if not isinstance(value, str) or not value:
            raise EventError("Proposal name must be a nonempty string")
        return value

    def _base(self, value, game: str) -> int:
        if type(value) is not int or value < 0 or value > self.versions[game]:
            raise EventError("Invalid base version: " + repr(value))
        return value

    @staticmethod
    def _apply_line(board: chess.Board, line: List[str]) -> chess.Board:
        trial = board.copy(stack=True)
        for uci in line:
            move = chess.Move.from_uci(uci)
            if move not in trial.legal_moves:
                raise EventError("Illegal move in line: " + uci)
            trial.push(move)
        return trial


def format_state(board: chess.Board) -> str:
    """Complete, explicitly closed text state for public initial/gold display."""
    pieces = []
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None:
            pieces.append(chess.square_name(square) + ":" + piece.symbol())
    ep = chess.square_name(board.ep_square) if board.ep_square is not None else "-"
    return (
        "turn=" + ("white" if board.turn else "black")
        + "; castling=" + (board.castling_xfen() or "-")
        + "; ep=" + ep
        + "; pieces=" + ",".join(pieces)
        + ". Every unlisted square is empty."
    )


def public_initial(case: dict) -> Dict[str, str]:
    return {game: format_state(chess.Board(fen)) for game, fen in case["initial_fens"].items()}


def text(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
