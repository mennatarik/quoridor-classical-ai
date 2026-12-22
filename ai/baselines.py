"""Easy AI baselines: uniform random and one-ply greedy shortest-path.

Moves come from engine/rules.py (PawnMove / WallMove objects).
"""

from __future__ import annotations

import random
from typing import Any, Callable, Iterable

from engine.rules import legal_actions
from engine.state import GameState

from .engine_adapter import apply_trusted
from .evaluator import shortest_path_length

Move = Any
LegalMovesFn = Callable[[GameState], Iterable[Move]]
ApplyMoveFn = Callable[[GameState, Move], GameState]


def choose_random_move(
    state: GameState,
    rng: random.Random | None = None,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
) -> Move:
    """Easy AI, random mode: uniform choice among legal moves."""
    moves = list((legal_moves_fn or legal_actions)(state))
    if not moves:
        raise ValueError("No legal moves available")
    return (rng or random).choice(moves)


def choose_greedy_move(
    state: GameState,
    rng: random.Random | None = None,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
) -> Move:
    """Easy AI, greedy mode: one-ply lookahead on shortest-path distances.

    Picks the move that leaves the largest gap between the opponent's shortest path
    and our own. An immediate win is always taken. Ties are broken uniformly at random.
    """
    get_moves = legal_moves_fn or legal_actions
    apply_move = apply_move_fn or apply_trusted
    generator = rng or random

    moves = list(get_moves(state))
    if not moves:
        raise ValueError("No legal moves available")

    player = state.current_player
    opponent = 1 - player
    best_score = None
    best_moves: list[Move] = []

    for move in moves:
        after = apply_move(state, move)
        if after.winner == player:
            return move
        my_dist = shortest_path_length(after, player)
        opp_dist = shortest_path_length(after, opponent)
        score = float(opp_dist - my_dist)
        if best_score is None or score > best_score:
            best_score = score
            best_moves = [move]
        elif score == best_score:
            best_moves.append(move)

    return generator.choice(best_moves)
