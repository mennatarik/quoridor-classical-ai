"""Shortest paths to a goal row.

Pawns do not block paths; a pawn can jump, so only walls remove edges.
"""

import heapq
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

    # Same search order as neighbors(), with the wall checks written inline: this loop
    # is where the AI spends most of its time.
    last = state.board_size - 1
    h_walls = state.horizontal_walls
    v_walls = state.vertical_walls
    queue: deque[tuple[int, int]] = deque([start])
    previous: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    while queue:
        current = queue.popleft()
        row, col = current
        steps = []
        if row > 0 and (row - 1, col) not in h_walls and (row - 1, col - 1) not in h_walls:
            steps.append((row - 1, col))
        if row < last and current not in h_walls and (row, col - 1) not in h_walls:
            steps.append((row + 1, col))
        if col > 0 and (row, col - 1) not in v_walls and (row - 1, col - 1) not in v_walls:
            steps.append((row, col - 1))
        if col < last and current not in v_walls and (row - 1, col) not in v_walls:
            steps.append((row, col + 1))
        for nxt in steps:
            if nxt in previous:
                continue
            previous[nxt] = current
            if nxt[0] == goal_row:
                return _reconstruct(previous, nxt)
            queue.append(nxt)
    return None


def path_exists(state: GameState, player: int) -> bool:
    return shortest_path(state, player) is not None


def astar_path(state: GameState, player: int) -> tuple[tuple[int, int], ...] | None:
    """A* path using the number of rows still left as the heuristic."""
    start = state.pawns[player]
    goal_row = state.goal_row(player)
    if start[0] == goal_row:
        return (start,)

    def remaining_rows(pos: tuple[int, int]) -> int:
        return abs(pos[0] - goal_row)

    open_nodes = [(remaining_rows(start), 0, start)]
    best_cost = {start: 0}
    previous: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    while open_nodes:
        _, cost, current = heapq.heappop(open_nodes)
        if cost != best_cost.get(current):
            continue
        if current[0] == goal_row:
            return _reconstruct(previous, current)
        for nxt in neighbors(state, current):
            next_cost = cost + 1
            if next_cost < best_cost.get(nxt, 10**9):
                best_cost[nxt] = next_cost
                previous[nxt] = current
                heapq.heappush(
                    open_nodes,
                    (next_cost + remaining_rows(nxt), next_cost, nxt),
                )
    return None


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
