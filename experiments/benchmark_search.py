"""Search benchmarks: nodes with and without pruning, and iterative-deepening depth.

Usage:
    python -m experiments.benchmark_search
"""

from __future__ import annotations

import argparse
import random
import time
from pathlib import Path
from typing import Any

from ai.engine_adapter import hard_search, search_apply_move, search_legal_moves
from ai.evaluator import clear_path_cache
from ai.search import alpha_beta_search
from engine.state import GameState

from .run_matches import RESULTS_DIR, random_opening, write_rows


def sample_positions(count: int, board_size: int, walls: int, seed: int) -> list[GameState]:
    """Unfinished positions reached by 0, 2, 4, ... random moves."""
    positions = []
    for index in range(count):
        rng = random.Random(f"{seed}:benchmark:{index}")
        start = GameState(board_size=board_size, walls_per_player=walls)
        state = random_opening(start, 2 * index, rng)
        while state.winner is not None:
            state = random_opening(start, 2 * index, rng)
        positions.append(state)
    return positions


def pruning_rows(positions: list[GameState], max_depth: int) -> list[dict[str, Any]]:
    """Same candidate moves and order in both runs, so only pruning differs."""
    rows = []
    for depth in range(1, max_depth + 1):
        for index, state in enumerate(positions):
            row: dict[str, Any] = {"depth": depth, "position": index}
            scores = []
            for label, pruning in (("minimax", False), ("alphabeta", True)):
                search_legal_moves.cache_clear()
                clear_path_cache()
                start = time.perf_counter()
                _, score, nodes = alpha_beta_search(
                    state,
                    depth,
                    use_pruning=pruning,
                    legal_moves_fn=search_legal_moves,
                    apply_move_fn=search_apply_move,
                )
                row[f"{label}_nodes"] = nodes
                row[f"{label}_seconds"] = round(time.perf_counter() - start, 4)
                scores.append(score)
            if abs(scores[0] - scores[1]) > 1e-9:
                raise RuntimeError(f"pruning changed the score at depth {depth}: {scores}")
            row["score"] = round(scores[0], 6)
            rows.append(row)
    return rows


def deepening_rows(positions: list[GameState], limits: list[float]) -> list[dict[str, Any]]:
    rows = []
    for limit in limits:
        for index, state in enumerate(positions):
            result = hard_search(state, time_limit=limit)
            rows.append(
                {
                    "time_limit_s": limit,
                    "position": index,
                    "depth_completed": result.depth_completed,
                    "nodes_in_completed_depths": result.nodes_searched,
                    "elapsed_s": round(result.elapsed_seconds, 3),
                }
            )
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", type=int, default=8)
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--limits", type=float, nargs="+", default=[0.5, 1.0, 2.0])
    parser.add_argument("--board-size", type=int, default=9)
    parser.add_argument("--walls", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    positions = sample_positions(args.positions, args.board_size, args.walls, args.seed)

    pruning = pruning_rows(positions, args.max_depth)
    write_rows(args.out / "benchmark_pruning.csv", pruning)
    for depth in range(1, args.max_depth + 1):
        rows = [row for row in pruning if row["depth"] == depth]
        plain = sum(row["minimax_nodes"] for row in rows)
        pruned = sum(row["alphabeta_nodes"] for row in rows)
        print(f"depth {depth}: {plain} -> {pruned} nodes ({1 - pruned / plain:.1%} fewer)")

    deepening = deepening_rows(positions, args.limits)
    write_rows(args.out / "benchmark_deepening.csv", deepening)
    for limit in args.limits:
        depths = [row["depth_completed"] for row in deepening if row["time_limit_s"] == limit]
        print(f"{limit:g} s: mean depth {sum(depths) / len(depths):.2f}, min {min(depths)}")


if __name__ == "__main__":
    main()
