"""Move ordering heuristics for alpha-beta pruning."""

from __future__ import annotations

from typing import Any, Callable, Iterable

from engine.state import GameState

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