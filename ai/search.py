"""Classical search routines for Quoridor (Medium fixed-depth & Hard ID-AB)."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable, Iterable, Sequence

from ai.ordering import order_moves
from engine.state import GameState

Move = tuple

LegalMovesFn = Callable[[GameState], Sequence[Move]]
ApplyMoveFn = Callable[[GameState, Move], GameState]
EvaluateFn = Callable[[GameState, int], float]


class _SearchTimeout(Exception):
    """Raised internally when iterative deepening exceeds its time budget."""


@dataclass(frozen=True)
class SearchResult:
    move: Move
    score: float
    depth_completed: int
    nodes_searched: int
    elapsed_seconds: float
    timed_out: bool = False


def _state_key(state: GameState) -> tuple:
    return (
        state.board_size,
        state.pawns,
        state.walls_left,
        state.horizontal_walls,
        state.vertical_walls,
        state.current_player,
        state.winner,
    )


def _resolve_engine_legal_moves() -> LegalMovesFn:
    try:
        from engine import rules  # type: ignore

        for name in ("legal_moves", "get_legal_moves", "generate_legal_moves"):
            fn = getattr(rules, name, None)
            if callable(fn):
                return fn  # type: ignore[return-value]
    except ImportError:
        pass
    return _fallback_pawn_moves


def _resolve_engine_apply_move() -> ApplyMoveFn:
    try:
        from engine import rules  # type: ignore

        for name in ("apply_move", "make_move"):
            fn = getattr(rules, name, None)
            if callable(fn):
                return fn  # type: ignore[return-value]
    except ImportError:
        pass
    return _fallback_apply_move


def _resolve_evaluator() -> EvaluateFn:
    try:
        from ai import evaluator  # type: ignore

        for name in ("evaluate", "evaluate_state", "heuristic"):
            fn = getattr(evaluator, name, None)
            if callable(fn):
                return fn  # type: ignore[return-value]
    except ImportError:
        pass
    return default_evaluate


def _fallback_pawn_moves(state: GameState) -> list[Move]:
    if state.winner is not None:
        return []
    r, c = state.pawns[state.current_player]
    opp_r, opp_c = state.pawns[1 - state.current_player]
    moves: list[Move] = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if not state.on_board(nr, nc):
            continue
        if (nr, nc) == (opp_r, opp_c):
            jr, jc = nr + dr, nc + dc
            if state.on_board(jr, jc):
                moves.append(("move", (jr, jc)))
            else:
                for sr, sc in ((nr, nc - 1), (nr, nc + 1), (nr - 1, nc), (nr + 1, nc)):
                    if state.on_board(sr, sc) and (sr, sc) != (r, c):
                        moves.append(("move", (sr, sc)))
        else:
            moves.append(("move", (nr, nc)))
    return moves


def _fallback_apply_move(state: GameState, move: Move) -> GameState:
    player = state.current_player
    opponent = 1 - player
    pawns = list(state.pawns)
    h_walls = set(state.horizontal_walls)
    v_walls = set(state.vertical_walls)
    walls_left = list(state.walls_left)
    winner = state.winner

    kind = move[0]
    if kind == "move":
        target = move[1]
        pawns[player] = target
        if target[0] == state.goal_row(player):
            winner = player
    elif kind == "wall":
        orientation, anchor = move[1], move[2]
        if orientation == "h":
            h_walls.add(anchor)
        else:
            v_walls.add(anchor)
        walls_left[player] = max(0, walls_left[player] - 1)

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


def default_evaluate(state: GameState, root_player: int) -> float:
    if state.winner is not None:
        return 10_000.0 if state.winner == root_player else -10_000.0

    opp = 1 - root_player
    my_r, my_c = state.pawns[root_player]
    opp_r, opp_c = state.pawns[opp]

    my_dist = abs(state.goal_row(root_player) - my_r)
    opp_dist = abs(state.goal_row(opp) - opp_r)

    wall_diff = state.walls_left[root_player] - state.walls_left[opp]
    lateral_pressure = -0.1 * abs(my_c - opp_c)
    return float((opp_dist - my_dist) * 10 + wall_diff * 2 + lateral_pressure)


def _wall_relevance_key(state: GameState, move: Move) -> tuple[int, int]:
    """Smaller is more relevant: distance to opponent, then distance to midpoint."""
    if not (isinstance(move, tuple) and len(move) >= 3 and move[0] == "wall"):
        return (-1, -1)
    _, anchor = move[1], move[2]
    ar, ac = anchor
    opp_r, opp_c = state.pawns[1 - state.current_player]
    my_r, my_c = state.pawns[state.current_player]

    opp_dist = abs(ar - opp_r) + abs(ac - opp_c)
    mid_r = (my_r + opp_r) // 2
    mid_c = (my_c + opp_c) // 2
    mid_dist = abs(ar - mid_r) + abs(ac - mid_c)
    return (opp_dist, mid_dist)


def select_candidate_moves(
    state: GameState,
    legal_moves: Sequence[Move],
    *,
    apply_move_fn: ApplyMoveFn,
    max_walls: int = 8,
    wall_radius: int = 3,
    is_root: bool = False,
) -> list[Move]:
    """Keep all pawn moves and only the most relevant subset of wall moves."""
    if not legal_moves:
        return []

    pawn_moves: list[Move] = []
    wall_moves: list[Move] = []
    for move in legal_moves:
        if isinstance(move, tuple) and move[0] == "wall":
            wall_moves.append(move)
        else:
            pawn_moves.append(move)

    if not wall_moves or max_walls <= 0:
        return order_moves(state, pawn_moves, player=state.current_player, apply_move_fn=apply_move_fn)

    # Filter walls near the opponent/midpoint first so we don't score 200+ walls.
    opp_r, opp_c = state.pawns[1 - state.current_player]
    nearby_walls = [
        w
        for w in wall_moves
        if (abs(w[2][0] - opp_r) + abs(w[2][1] - opp_c)) <= wall_radius
    ]
    pool = nearby_walls if nearby_walls else wall_moves
    pool.sort(key=lambda w: _wall_relevance_key(state, w))

    wall_cap = max_walls * 2 if is_root else max_walls
    ordered_walls = order_moves(
        state,
        pool[: wall_cap * 2],
        player=state.current_player,
        apply_move_fn=apply_move_fn,
    )[:wall_cap]

    ordered_pawns = order_moves(
        state,
        pawn_moves,
        player=state.current_player,
        apply_move_fn=apply_move_fn,
    )
    return ordered_pawns + ordered_walls


def _eval_cached(
    state: GameState,
    root_player: int,
    evaluate_fn: EvaluateFn,
    eval_cache: dict[tuple[int, tuple], float],
) -> float:
    key = (root_player, _state_key(state))
    cached = eval_cache.get(key)
    if cached is not None:
        return cached
    val = float(evaluate_fn(state, root_player))
    eval_cache[key] = val
    return val


def _minimax(
    state: GameState,
    depth: int,
    root_player: int,
    legal_moves_fn: LegalMovesFn,
    apply_move_fn: ApplyMoveFn,
    evaluate_fn: EvaluateFn,
    eval_cache: dict[tuple[int, tuple], float],
    max_walls: int,
    wall_radius: int,
    counter: list[int],
) -> float:
    counter[0] += 1
    if depth == 0 or state.winner is not None:
        return _eval_cached(state, root_player, evaluate_fn, eval_cache)

    moves = select_candidate_moves(
        state,
        list(legal_moves_fn(state)),
        apply_move_fn=apply_move_fn,
        max_walls=max_walls,
        wall_radius=wall_radius,
        is_root=False,
    )
    if not moves:
        return _eval_cached(state, root_player, evaluate_fn, eval_cache)

    maximizing = state.current_player == root_player
    if maximizing:
        best = float("-inf")
        for move in moves:
            child = apply_move_fn(state, move)
            val = _minimax(
                child,
                depth - 1,
                root_player,
                legal_moves_fn,
                apply_move_fn,
                evaluate_fn,
                eval_cache,
                max_walls,
                wall_radius,
                counter,
            )
            if val > best:
                best = val
        return best

    best = float("inf")
    for move in moves:
        child = apply_move_fn(state, move)
        val = _minimax(
            child,
            depth - 1,
            root_player,
            legal_moves_fn,
            apply_move_fn,
            evaluate_fn,
            eval_cache,
            max_walls,
            wall_radius,
            counter,
        )
        if val < best:
            best = val
    return best


def minimax_fixed_depth(
    state: GameState,
    depth: int = 3,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
    max_walls: int = 8,
    wall_radius: int = 3,
) -> SearchResult:
    """Medium AI: fixed-depth minimax (enforces depth >= 3)."""
    if depth < 3:
        raise ValueError("Medium AI requires depth >= 3")

    start = time.perf_counter()
    legal_fn = legal_moves_fn or _resolve_engine_legal_moves()
    apply_fn = apply_move_fn or _resolve_engine_apply_move()
    eval_fn = evaluate_fn or _resolve_evaluator()
    eval_cache: dict[tuple[int, tuple], float] = {}
    counter = [0]

    root_player = state.current_player
    legal = list(legal_fn(state))
    if state.winner is not None or not legal:
        score = _eval_cached(state, root_player, eval_fn, eval_cache)
        return SearchResult(
            move=("move", state.pawns[root_player]),
            score=score,
            depth_completed=depth,
            nodes_searched=1,
            elapsed_seconds=time.perf_counter() - start,
            timed_out=False,
        )

    candidates = select_candidate_moves(
        state,
        legal,
        apply_move_fn=apply_fn,
        max_walls=max_walls,
        wall_radius=wall_radius,
        is_root=True,
    )

    best_move = candidates[0]
    best_score = float("-inf")
    for move in candidates:
        child = apply_fn(state, move)
        score = _minimax(
            child,
            depth - 1,
            root_player,
            legal_fn,
            apply_fn,
            eval_fn,
            eval_cache,
            max_walls=max(4, max_walls // 2),
            wall_radius=wall_radius,
            counter=counter,
        )
        if score > best_score:
            best_score = score
            best_move = move

    return SearchResult(
        move=best_move,
        score=best_score,
        depth_completed=depth,
        nodes_searched=counter[0],
        elapsed_seconds=time.perf_counter() - start,
        timed_out=False,
    )


def choose_medium_move(
    state: GameState,
    depth: int = 3,
    *,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
    max_walls: int = 8,
    wall_radius: int = 3,
) -> Move:
    return minimax_fixed_depth(
        state,
        depth=depth,
        legal_moves_fn=legal_moves_fn,
        apply_move_fn=apply_move_fn,
        evaluate_fn=evaluate_fn,
        max_walls=max_walls,
        wall_radius=wall_radius,
    ).move


def alpha_beta_search(
    state: GameState,
    depth: int,
    *,
    use_pruning: bool = True,
    use_ordering: bool = True,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
    max_walls: int = 8,
    wall_radius: int = 3,
    deadline: float | None = None,
) -> tuple[Move, float, int]:
    legal_fn = legal_moves_fn or _resolve_engine_legal_moves()
    apply_fn = apply_move_fn or _resolve_engine_apply_move()
    eval_fn = evaluate_fn or _resolve_evaluator()
    eval_cache: dict[tuple[int, tuple], float] = {}
    root_player = state.current_player
    nodes = [0]

    def _ab(
        cur: GameState,
        d: int,
        alpha: float,
        beta: float,
        is_root_ply: bool,
    ) -> tuple[float, Move | None]:
        if deadline is not None and time.perf_counter() >= deadline:
            raise _SearchTimeout()

        nodes[0] += 1
        if d == 0 or cur.winner is not None:
            return _eval_cached(cur, root_player, eval_fn, eval_cache), None

        legal = list(legal_fn(cur))
        if not legal:
            return _eval_cached(cur, root_player, eval_fn, eval_cache), None

        if use_ordering:
            moves = select_candidate_moves(
                cur,
                legal,
                apply_move_fn=apply_fn,
                max_walls=max_walls if is_root_ply else max(4, max_walls // 2),
                wall_radius=wall_radius,
                is_root=is_root_ply,
            )
        else:
            moves = legal

        maximizing = cur.current_player == root_player
        best_move = moves[0]

        if maximizing:
            value = float("-inf")
            for move in moves:
                child = apply_fn(cur, move)
                score, _ = _ab(child, d - 1, alpha, beta, False)
                if score > value:
                    value = score
                    best_move = move
                if use_pruning:
                    alpha = max(alpha, value)
                    if alpha >= beta:
                        break
            return value, best_move

        value = float("inf")
        for move in moves:
            child = apply_fn(cur, move)
            score, _ = _ab(child, d - 1, alpha, beta, False)
            if score < value:
                value = score
                best_move = move
            if use_pruning:
                beta = min(beta, value)
                if alpha >= beta:
                    break
        return value, best_move

    score, best_move = _ab(state, depth, float("-inf"), float("inf"), True)
    if best_move is None:
        best_move = ("move", state.pawns[root_player])
    return best_move, score, nodes[0]


def choose_hard_move(
    state: GameState,
    *,
    time_limit: float = 2.0,
    safety_margin: float = 0.05,
    max_depth: int = 6,
    legal_moves_fn: LegalMovesFn | None = None,
    apply_move_fn: ApplyMoveFn | None = None,
    evaluate_fn: EvaluateFn | None = None,
    max_walls: int = 8,
    wall_radius: int = 3,
) -> SearchResult:
    """Hard AI: iterative deepening with alpha-beta pruning and move ordering."""
    start = time.perf_counter()
    deadline = start + max(0.01, time_limit - safety_margin)

    legal_fn = legal_moves_fn or _resolve_engine_legal_moves()
    apply_fn = apply_move_fn or _resolve_engine_apply_move()
    eval_fn = evaluate_fn or _resolve_evaluator()

    legal = list(legal_fn(state))
    ordered_root = select_candidate_moves(
        state,
        legal,
        apply_move_fn=apply_fn,
        max_walls=max_walls,
        wall_radius=wall_radius,
        is_root=True,
    )
    best_move = ordered_root[0] if ordered_root else ("move", state.pawns[state.current_player])
    best_score = float("-inf")
    depth_completed = 0
    total_nodes = 0
    timed_out = False

    for depth in range(1, max_depth + 1):
        if time.perf_counter() >= deadline:
            timed_out = True
            break
        try:
            move, score, nodes = alpha_beta_search(
                state,
                depth=depth,
                use_pruning=True,
                use_ordering=True,
                legal_moves_fn=legal_fn,
                apply_move_fn=apply_fn,
                evaluate_fn=eval_fn,
                max_walls=max_walls,
                wall_radius=wall_radius,
                deadline=deadline,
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