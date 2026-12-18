"""Shortest paths to a goal row.

Pawns do not block paths; a pawn can jump, so only walls remove edges.
"""

from collections import deque

from .state import GameState


def step_blocked(state: GameState, src: tuple[int, int], dst: tuple[int, int]) -> bool:
    """Return whether a wall sits on the edge between two orthogonal squares."""
    row_a, col_a = src
    row_b, col_b = dst
    if abs(row_a - row_b) + abs(col_a - col_b) != 1:
        raise ValueError("step_blocked expects orthogonal neighbors")
    if row_a == row_b:
        gap = min(col_a, col_b)
        return (row_a, gap) in state.vertical_walls or (row_a - 1, gap) in state.vertical_walls
    gap = min(row_a, row_b)
    return (gap, col_a) in state.horizontal_walls or (gap, col_a - 1) in state.horizontal_walls


def neighbors(state: GameState, pos: tuple[int, int]) -> tuple[tuple[int, int], ...]:
    row, col = pos
    found = []
    for nxt in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
        if state.on_board(nxt[0], nxt[1]) and not step_blocked(state, pos, nxt):
            found.append(nxt)
    return tuple(found)


def shortest_path(state: GameState, player: int) -> tuple[tuple[int, int], ...] | None:
    """Breadth-first path from the pawn to any square on that player's goal row."""
    start = state.pawns[player]
    goal_row = state.goal_row(player)
    if start[0] == goal_row:
        return (start,)

    queue: deque[tuple[int, int]] = deque([start])
    previous: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    while queue:
        current = queue.popleft()
        for nxt in neighbors(state, current):
            if nxt in previous:
                continue
            previous[nxt] = current
            if nxt[0] == goal_row:
                return _reconstruct(previous, nxt)
            queue.append(nxt)
    return None


def path_exists(state: GameState, player: int) -> bool:
    return shortest_path(state, player) is not None


def _reconstruct(
    previous: dict[tuple[int, int], tuple[int, int] | None],
    end: tuple[int, int],
) -> tuple[tuple[int, int], ...]:
    path: list[tuple[int, int]] = []
    current: tuple[int, int] | None = end
    while current is not None:
        path.append(current)
        current = previous[current]
    path.reverse()
    return tuple(path)
