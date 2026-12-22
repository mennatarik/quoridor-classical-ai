"""Bridge between the engine's move objects and the tuples ai/search.py expects.

The engine uses PawnMove / WallMove objects. The search recognises walls only as
("wall", "h" | "v", (row, col)) and pawn steps as ("move", (row, col)). Given engine
objects directly it cannot tell walls from pawn steps, so its wall cap never applies
and even a depth-1 search runs out of time on a 9 by 9 board.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

from engine.rules import PawnMove, WallMove, legal_actions
from engine.state import GameState

from .evaluator import clear_path_cache
from .search import SearchResult, choose_hard_move, choose_medium_move

EngineMove = PawnMove | WallMove


def to_search_move(action: EngineMove) -> tuple:
    if isinstance(action, WallMove):
        return ("wall", action.orientation.lower(), (action.row, action.col))
    return ("move", action.dst)


def to_engine_move(state: GameState, move: tuple) -> EngineMove:
    player = state.current_player
    if move[0] == "wall":
        row, col = move[2]
        return WallMove(player, move[1].upper(), row, col)
    return PawnMove(player, state.pawns[player], move[1])


@lru_cache(maxsize=20_000)
def search_legal_moves(state: GameState) -> tuple[tuple, ...]:
    """Legal moves as search tuples.

    Cached because iterative deepening visits the same positions again at each depth.
    """
    return tuple(to_search_move(action) for action in legal_actions(state))


def _clear_caches() -> None:
    """Start each move cold, so no player benefits from work done by its opponent."""
    search_legal_moves.cache_clear()
    clear_path_cache()


def apply_trusted(state: GameState, action: EngineMove) -> GameState:
    """Same result as engine.rules.apply_action, without re-checking legality.

    Only pass moves that came from legal_actions(state). apply_action regenerates every
    legal move on each call, which is too slow inside a search.
    """
    player = state.current_player
    if isinstance(action, WallMove):
        anchor = {(action.row, action.col)}
        left = list(state.walls_left)
        left[player] -= 1
        walls = (
            {"horizontal_walls": state.horizontal_walls | anchor}
            if action.orientation == "H"
            else {"vertical_walls": state.vertical_walls | anchor}
        )
        return replace(
            state, walls_left=(left[0], left[1]), current_player=1 - player, **walls
        )
    pawns = (action.dst, state.pawns[1]) if player == 0 else (state.pawns[0], action.dst)
    won = action.dst[0] == state.goal_row(player)
    return replace(
        state,
        pawns=pawns,
        current_player=player if won else 1 - player,
        winner=player if won else None,
    )


def search_apply_move(state: GameState, move: tuple) -> GameState:
    return apply_trusted(state, to_engine_move(state, move))


def medium_move(state: GameState, depth: int = 3) -> EngineMove:
    """Medium AI on the real rules. Returns a PawnMove or WallMove."""
    _clear_caches()
    move = choose_medium_move(
        state,
        depth=depth,
        legal_moves_fn=search_legal_moves,
        apply_move_fn=search_apply_move,
    )
    return to_engine_move(state, move)


def hard_search(state: GameState, time_limit: float = 2.0) -> SearchResult:
    """Hard AI on the real rules, with search statistics. The move is a search tuple."""
    _clear_caches()
    return choose_hard_move(
        state,
        time_limit=time_limit,
        legal_moves_fn=search_legal_moves,
        apply_move_fn=search_apply_move,
    )


def hard_move(state: GameState, time_limit: float = 2.0) -> EngineMove:
    """Hard AI on the real rules. Returns a PawnMove or WallMove."""
    return to_engine_move(state, hard_search(state, time_limit).move)
