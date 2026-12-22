"""Move ordering heuristics for alpha-beta pruning."""

from __future__ import annotations

from typing import Any, Callable, Iterable

from engine.pathfinder import shortest_path
from engine.state import GameState

from .evaluator import shortest_path_length

Move = Any
ApplyMoveFn = Callable[[GameState, Move], GameState]


def _manhattan_to_goal(state: GameState, player: int, pos: tuple[int, int]) -> int:
    return abs(state.goal_row(player) - pos[0])


def move_priority(
    state: GameState,
    move: Move,
    player: int,
    apply_move_fn: ApplyMoveFn | None = None,
) -> tuple[int, int]:
    """Return a sort key where smaller values are searched first."""
    # Wall moves: ("wall", "h" | "v", (row, col)) or dict/object conventions
    kind = move[0] if isinstance(move, tuple) and move else getattr(move, "kind", None)

    if kind == "move" or (isinstance(move, tuple) and len(move) == 2):
        target = move[1] if kind == "move" else move
        current_pos = state.pawns[player]
        old_dist = _manhattan_to_goal(state, player, current_pos)
        new_dist = _manhattan_to_goal(state, player, target)

        # Immediate winning step has top priority.
        if target[0] == state.goal_row(player):
            return (-100, new_dist)

        opponent = 1 - player
        opp_pos = state.pawns[opponent]
        # Prefer jumps / adjacent pressure when advancing.
        is_jump = abs(target[0] - current_pos[0]) + abs(target[1] - current_pos[1]) > 1
        progress = old_dist - new_dist
        return (-10 * progress - (2 if is_jump else 0), abs(target[1] - opp_pos[1]))

    # Wall placement: prioritize walls near the opponent's current row/column.
    opponent = 1 - player
    opp_row, opp_col = state.pawns[opponent]
    anchor = move[2] if isinstance(move, tuple) and len(move) >= 3 else (opp_row, opp_col)
    if isinstance(anchor, tuple) and len(anchor) == 2:
        proximity = abs(anchor[0] - opp_row) + abs(anchor[1] - opp_col)
    else:
        proximity = state.board_size

    if apply_move_fn is not None:
        try:
            next_state = apply_move_fn(state, move)
            if next_state.winner == player:
                return (-100, 0)
        except Exception:
            pass

    return (5, proximity)


def order_moves(
    state: GameState,
    moves: Iterable[Move],
    player: int | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
) -> list[Move]:
    """Return moves ordered for stronger alpha-beta cutoffs."""
    active_player = state.current_player if player is None else player
    return sorted(
        moves,
        key=lambda m: move_priority(state, m, active_player, apply_move_fn=apply_move_fn),
    )


def _wall_cuts_path(move: Move, path: tuple[tuple[int, int], ...]) -> bool:
    """Whether a ("wall", orientation, anchor) move blocks a step of the path."""
    row, col = move[2]
    if move[1] == "h":
        edges = (((row, col), (row + 1, col)), ((row, col + 1), (row + 1, col + 1)))
    else:
        edges = (((row, col), (row, col + 1)), ((row + 1, col), (row + 1, col + 1)))
    steps = set(zip(path, path[1:]))
    return any((a, b) in steps or (b, a) in steps for a, b in edges)


def rank_candidates(
    state: GameState,
    pawn_moves: list[Move],
    wall_moves: list[Move],
    max_walls: int,
    apply_move_fn: ApplyMoveFn,
) -> list[Move]:
    """All pawn moves plus the best max_walls walls, strongest first.

    Strength is the change in (opponent path length - own path length). Only a wall that
    cuts the opponent's current shortest path can lengthen it, so those are measured and
    the remaining places go to the walls nearest the opponent.
    """
    player = state.current_player
    opponent = 1 - player
    before = shortest_path_length(state, opponent) - shortest_path_length(state, player)

    def gain(move: Move) -> int:
        after = apply_move_fn(state, move)
        if after.winner == player:
            return 1_000
        return shortest_path_length(after, opponent) - shortest_path_length(after, player) - before

    scored = [(gain(m), m) for m in order_moves(state, pawn_moves, player=player)]
    if wall_moves and max_walls > 0:
        opp_row, opp_col = state.pawns[opponent]

        def proximity(move: Move) -> int:
            return abs(move[2][0] - opp_row) + abs(move[2][1] - opp_col)

        path = shortest_path(state, opponent) or ()
        by_distance = sorted(wall_moves, key=proximity)
        cutting = [(gain(m), m) for m in by_distance if _wall_cuts_path(m, path)]
        cutting = sorted((c for c in cutting if c[0] > 0), key=lambda c: -c[0])[:max_walls]
        chosen = {m for _, m in cutting}
        filler = [m for m in by_distance if m not in chosen][: max_walls - len(cutting)]
        scored += cutting + [(gain(m), m) for m in filler]
    # Stable sort: pawn moves stay ahead of walls that gain the same amount.
    scored.sort(key=lambda c: -c[0])
    return [move for _, move in scored]
