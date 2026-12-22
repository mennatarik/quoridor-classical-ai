"""Hand-crafted evaluation: shortest-path distances, normalized for board size.

Path distances come from engine/pathfinder.py, so the wall convention is defined once.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.pathfinder import shortest_path
from engine.state import GameState


@dataclass(frozen=True)
class EvalWeights:
    """Tunable weights, in path steps: walls=1.5 values a spare wall at 1.5 steps.

    Both terms are divided by board_size, so that trade-off is the same on every board.
    """

    path: float = 1.0
    walls: float = 1.5
    win: float = 10_000.0


DEFAULT_WEIGHTS = EvalWeights()


_path_cache: dict[tuple, int] = {}
_PATH_CACHE_LIMIT = 100_000


def clear_path_cache() -> None:
    _path_cache.clear()


def shortest_path_length(state: GameState, player: int) -> int:
    """Number of steps from player's pawn to its goal row, ignoring the opponent's pawn.

    Returns board_size * board_size if no path exists (should not happen under legal play).
    Lengths are cached: they depend only on the walls and on this player's pawn.
    """
    key = (
        state.board_size,
        player,
        state.pawns[player],
        state.horizontal_walls,
        state.vertical_walls,
    )
    length = _path_cache.get(key)
    if length is None:
        path = shortest_path(state, player)
        length = state.board_size * state.board_size if path is None else len(path) - 1
        if len(_path_cache) >= _PATH_CACHE_LIMIT:
            _path_cache.clear()
        _path_cache[key] = length
    return length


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
    wall_term = weights.walls * wall_diff / state.board_size
    return float(path_term + wall_term)
