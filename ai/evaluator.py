"""Hand-crafted evaluation: wall-aware shortest paths, normalized for board size.

Wall convention (matches GameState's (board_size - 1) x (board_size - 1) anchor grid):
- A horizontal wall anchored at (r, c) blocks vertical moves between rows r and r+1
  in columns c and c+1.
- A vertical wall anchored at (r, c) blocks horizontal moves between columns c and c+1
  in rows r and r+1.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from engine.state import GameState


@dataclass(frozen=True)
class EvalWeights:
    """Tunable weights. Path deltas are divided by board_size so cutoffs stay stable."""

    path: float = 1.0
    walls: float = 0.1
    win: float = 10_000.0


DEFAULT_WEIGHTS = EvalWeights()


def _step_blocked(state: GameState, r1: int, c1: int, r2: int, c2: int) -> bool:
    """True if a wall stops the one-cell step (r1, c1) -> (r2, c2)."""
    if r1 == r2:  # horizontal step, columns differ by one
        col = min(c1, c2)
        return (r1, col) in state.vertical_walls or (r1 - 1, col) in state.vertical_walls
    # vertical step, rows differ by one
    row = min(r1, r2)
    return (row, c1) in state.horizontal_walls or (row, c1 - 1) in state.horizontal_walls


def shortest_path_length(state: GameState, player: int) -> int:
    """Wall-aware BFS distance from player's pawn to its goal row.

    The opponent's pawn is ignored, which is the usual convention for this heuristic.
    Returns board_size * board_size if no path exists (should not happen under legal play).
    """
    size = state.board_size
    start = state.pawns[player]
    goal = state.goal_row(player)
    if start[0] == goal:
        return 0

    seen = {start}
    queue: deque[tuple[tuple[int, int], int]] = deque([(start, 0)])
    while queue:
        (r, c), dist = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if not state.on_board(nr, nc) or (nr, nc) in seen:
                continue
            if _step_blocked(state, r, c, nr, nc):
                continue
            if nr == goal:
                return dist + 1
            seen.add((nr, nc))
            queue.append(((nr, nc), dist + 1))
    return size * size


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
