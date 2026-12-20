"""Classical adversarial search: fixed-depth Minimax (Medium) and Alpha-Beta + ID (Hard)."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from engine.state import GameState

from .ordering import order_moves

Move = Any
LegalMovesFn = Callable[[GameState], Iterable[Move]]
ApplyMoveFn = Callable[[GameState, Move], GameState]
EvaluateFn = Callable[[GameState, int], float]


class _SearchTimeout(Exception):
    """Raised when iterative deepening exceeds its time budget."""


@dataclass(frozen=True)
class SearchResult:
    move: Move
    score: float
    depth_completed: int
    nodes_searched: int
    elapsed_seconds: float
    timed_out: bool = False


def default_evaluate(state: GameState, root_player: int) -> float:
    """Fallback heuristic until ai/evaluator.py is wired in."""
    opponent = 1 - root_player
    if state.winner == root_player:
        return 10_000.0
    if state.winner == opponent:
        return -10_000.0

    my_dist = abs(state.goal_row(root_player) - state.pawns[root_player][0])
    opp_dist = abs(state.goal_row(opponent) - state.pawns[opponent][0])
    wall_diff = state.walls_left[root_player] - state.walls_left[opponent]
    return float((opp_dist - my_dist) * 10 + wall_diff * 2)


def _fallback_pawn_moves(state: GameState) -> list[Move]:
    """Minimal fallback so search tests can run before engine/rules.py is merged."""
    row, col = state.pawns[state.current_player]
    candidates = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = row + dr, col + dc
        if state.on_board(nr, nc) and (nr, nc) != state.pawns[1 - state.current_player]:
            candidates.append(("move", (nr, nc)))
    return candidates


def _fallback_apply_move(state: GameState, move: Move) -> GameState:
    player = state.current_player
    opponent = 1 - player
    pawns = list(state.pawns)
    walls_left = list(state.walls_left)
    h_walls = set(state.horizontal_walls)
    v_walls = set(state.vertical_walls)
    winner = state.winner

    if isinstance(move, tuple) and len(move) == 2 and move[0] == "move":
        target = move[1]
        pawns[player] = target
        if target[0] == state.goal_row(player):
            winner = player
    elif isinstance(move, tuple) and len(move) == 3 and move[0] == "wall":
        orientation, anchor = move[1], move[2]
        if orientation == "h":
            h_walls.add(anchor)
        else:
            v_walls.add(anchor)
        walls_left[player] -= 1

    return GameState(
        board_size=state.board_size,
        walls_per_player=state.walls_per_player,
        pawns=(pawns[0], pawns[1]),
        walls_left=(walls_left[0], walls_left[1]),
        horizontal_walls=frozenset(h_walls),
        vertical_walls=frozenset(v_walls),
        current_player=opponent,
        winner=winner,
    )


def minimax_fixed_depth(
    state: GameState,
    depth: int = 3,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
) -> SearchResult:
    """Medium AI: fixed-depth minimax (enforces depth >= 3)."""
    if depth < 3:
        raise ValueError("Medium AI minimax depth must be at least 3")

    get_moves = legal_moves_fn or _fallback_pawn_moves
    apply_move = apply_move_fn or _fallback_apply_move
    evaluate = evaluate_fn or default_evaluate

    root_player = state.current_player
    start = time.perf_counter()
    nodes = 0

    def minimax(curr: GameState, d: int, maximizing: bool) -> float:
        nonlocal nodes
        nodes += 1
        if curr.winner is not None or d == 0:
            return evaluate(curr, root_player)

        moves = list(get_moves(curr))
        if not moves:
            return evaluate(curr, root_player)

        if maximizing:
            best = -math.inf
            for move in moves:
                val = minimax(apply_move(curr, move), d - 1, False)
                if val > best:
                    best = val
            return best

        best = math.inf
        for move in moves:
            val = minimax(apply_move(curr, move), d - 1, True)
            if val < best:
                best = val
        return best

    root_moves = list(get_moves(state))
    if not root_moves:
        raise ValueError("No legal moves available")

    best_move = root_moves[0]
    best_score = -math.inf
    for move in root_moves:
        score = minimax(apply_move(state, move), depth - 1, False)
        if score > best_score:
            best_score = score
            best_move = move

    return SearchResult(
        move=best_move,
        score=best_score,
        depth_completed=depth,
        nodes_searched=nodes,
        elapsed_seconds=time.perf_counter() - start,
    )


def alpha_beta_search(
    state: GameState,
    depth: int,
    *,
    use_pruning: bool = True,
    use_ordering: bool = True,
    deadline: float | None = None,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
) -> tuple[Move, float, int]:
    """Return (best_move, best_score, nodes_searched) for a single depth."""
    get_moves = legal_moves_fn or _fallback_pawn_moves
    apply_move = apply_move_fn or _fallback_apply_move
    evaluate = evaluate_fn or default_evaluate

    root_player = state.current_player
    nodes = 0

    def check_time() -> None:
        if deadline is not None and time.perf_counter() >= deadline:
            raise _SearchTimeout()

    def search(curr: GameState, d: int, alpha: float, beta: float, maximizing: bool) -> float:
        nonlocal nodes
        check_time()
        nodes += 1

        if curr.winner is not None or d == 0:
            return evaluate(curr, root_player)

        moves = list(get_moves(curr))
        if not moves:
            return evaluate(curr, root_player)

        if use_ordering:
            moves = order_moves(curr, moves, player=curr.current_player, apply_move_fn=apply_move)

        if maximizing:
            value = -math.inf
            for move in moves:
                score = search(apply_move(curr, move), d - 1, alpha, beta, False)
                if score > value:
                    value = score
                if use_pruning:
                    alpha = max(alpha, value)
                    if alpha >= beta:
                        break
            return value

        value = math.inf
        for move in moves:
            score = search(apply_move(curr, move), d - 1, alpha, beta, True)
            if score < value:
                value = score
            if use_pruning:
                beta = min(beta, value)
                if beta <= alpha:
                    break
        return value

    root_moves = list(get_moves(state))
    if not root_moves:
        raise ValueError("No legal moves available")

    if use_ordering:
        root_moves = order_moves(state, root_moves, player=root_player, apply_move_fn=apply_move)

    best_move = root_moves[0]
    best_score = -math.inf
    alpha = -math.inf
    beta = math.inf

    for move in root_moves:
        check_time()
        score = search(apply_move(state, move), depth - 1, alpha, beta, False)
        if score > best_score:
            best_score = score
            best_move = move
        if use_pruning:
            alpha = max(alpha, best_score)

    return best_move, best_score, nodes


def choose_medium_move(
    state: GameState,
    depth: int = 3,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
) -> Move:
    return minimax_fixed_depth(
        state,
        depth=depth,
        legal_moves_fn=legal_moves_fn,
        apply_move_fn=apply_move_fn,
        evaluate_fn=evaluate_fn,
    ).move


def choose_hard_move(
    state: GameState,
    time_limit: float = 2.0,
    max_depth: int = 6,
    *,
    safety_margin: float = 0.05,
    use_ordering: bool = True,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
) -> SearchResult:
    """Hard AI: iterative deepening with alpha-beta pruning inside time_limit."""
    start = time.perf_counter()
    budget = max(0.01, time_limit - safety_margin)
    deadline = start + budget

    moves = list((legal_moves_fn or _fallback_pawn_moves)(state))
    if not moves:
        raise ValueError("No legal moves available")

    best_move = order_moves(state, moves, apply_move_fn=apply_move_fn)[0]
    best_score = -math.inf
    total_nodes = 0
    depth_completed = 0
    timed_out = False

    for depth in range(1, max_depth + 1):
        if time.perf_counter() >= deadline and depth_completed >= 1:
            timed_out = True
            break
        try:
            move, score, nodes = alpha_beta_search(
                state,
                depth,
                use_pruning=True,
                use_ordering=use_ordering,
                deadline=deadline,
                legal_moves_fn=legal_moves_fn,
                apply_move_fn=apply_move_fn,
                evaluate_fn=evaluate_fn,
            )
            total_nodes += nodes
            best_move = move
            best_score = score
            depth_completed = depth
        except _SearchTimeout:
            timed_out = True
            break

    return SearchResult(
        move=best_move,
        score=best_score,
        depth_completed=depth_completed,
        nodes_searched=total_nodes,
        elapsed_seconds=time.perf_counter() - start,
        timed_out=timed_out,
    )