"""Hand-crafted evaluation: shortest-path distances, normalized for board size.

Path distances come from engine/pathfinder.py, so the wall convention is defined once.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.pathfinder import shortest_path
from engine.state import GameState


@dataclass(frozen=True)
class EvalWeights:
    """Tunable weights. Path deltas are divided by board_size so cutoffs stay stable."""

    path: float = 1.0
    walls: float = 0.1
    win: float = 10_000.0


DEFAULT_WEIGHTS = EvalWeights()


def shortest_path_length(state: GameState, player: int) -> int:
    """Number of steps from player's pawn to its goal row, ignoring the opponent's pawn.

    Returns board_size * board_size if no path exists (should not happen under legal play).
    """
    path = shortest_path(state, player)
    if path is None:
        return state.board_size * state.board_size
    return len(path) - 1


def evaluate(
    state: GameState,
    root_player: int,
    weights: EvalWeights = DEFAULT_WEIGHTS,
) -> float:
    """Score from root_player's point of view. Larger is better for root_player."""
    opponent = 1 - root_player
    if state.winner == root_player:
        return weights.win
    if state.winner == opponent:
        return -weights.win

    my_dist = shortest_path_length(state, root_player)
    opp_dist = shortest_path_length(state, opponent)
    wall_diff = state.walls_left[root_player] - state.walls_left[opponent]

    path_term = weights.path * (opp_dist - my_dist) / state.board_size
    wall_term = weights.walls * wall_diff
    return float(path_term + wall_term)
