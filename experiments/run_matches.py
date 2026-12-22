"""Automated match series between AI tiers, with sides alternated every game.

Usage:
    python -m experiments.run_matches              # full 50-game series
    python -m experiments.run_matches --games 4    # quick smoke run

Games come in pairs that share the same random opening with the sides swapped. Medium
and Hard are deterministic, so without varied openings a series would repeat one game.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ai.baselines import choose_greedy_move, choose_random_move
from ai.engine_adapter import hard_move, medium_move
from engine.rules import apply_action, legal_actions
from engine.state import GameState

Move = Any
Player = Callable[[GameState], Move]

RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEFAULT_GAMES = 50
DEFAULT_MAX_PLIES = 300
DEFAULT_OPENING_PLIES = 4

# Strength targets from the project brief.
TARGETS = {
    ("Hard", "Random"): 0.90,
    ("Hard", "Greedy"): 0.70,
}


@dataclass
class SeriesResult:
    name_a: str
    name_b: str
    games: int = 0
    wins_a: int = 0
    wins_b: int = 0
    draws: int = 0
    plies: list[int] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def win_rate_a(self) -> float:
        """Share of games won by A, with draws counted as half a win each."""
        if self.games == 0:
            return 0.0
        return (self.wins_a + 0.5 * self.draws) / self.games

    def add(self, row: dict[str, Any]) -> None:
        """Record one finished game."""
        self.games += 1
        self.plies.append(row["plies"])
        self.rows.append(row)
        if row["winner"] == self.name_a:
            self.wins_a += 1
        elif row["winner"] == self.name_b:
            self.wins_b += 1
        else:
            self.draws += 1


def wilson_interval(wins: float, games: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson confidence interval for a win rate."""
    if games == 0:
        return 0.0, 1.0
    rate = wins / games
    scale = 1 + z * z / games
    centre = (rate + z * z / (2 * games)) / scale
    half = z * math.sqrt(rate * (1 - rate) / games + z * z / (4 * games * games)) / scale
    return max(0.0, centre - half), min(1.0, centre + half)


def random_opening(state: GameState, plies: int, rng: random.Random) -> GameState:
    """Play `plies` uniformly random legal moves."""
    for _ in range(plies):
        moves = legal_actions(state)
        if not moves:
            break
        state = apply_action(state, rng.choice(moves))
    return state


def play_game(
    players: dict[int, Player],
    start: GameState,
    *,
    max_plies: int = DEFAULT_MAX_PLIES,
    legal_moves_fn: Callable[[GameState], Any] | None = None,
    apply_move_fn: Callable[[GameState, Move], GameState] | None = None,
) -> tuple[int | None, int]:
    """Play one game. Returns (winner or None for a draw, plies played)."""
    get_moves = legal_moves_fn or legal_actions
    apply_move = apply_move_fn or apply_action

    state = start
    plies = 0
    while state.winner is None and plies < max_plies:
        if not list(get_moves(state)):
            # No legal move: treat as a loss for the side to move.
            return 1 - state.current_player, plies
        move = players[state.current_player](state)
        state = apply_move(state, move)
        plies += 1
    return state.winner, plies


def run_series(
    name_a: str,
    player_a: Player,
    name_b: str,
    player_b: Player,
    *,
    games: int = DEFAULT_GAMES,
    board_size: int = 9,
    walls_per_player: int = 10,
    max_plies: int = DEFAULT_MAX_PLIES,
    seed: int = 0,
    legal_moves_fn: Callable[[GameState], Any] | None = None,
    apply_move_fn: Callable[[GameState, Move], GameState] | None = None,
) -> SeriesResult:
    """Play `games` games, alternating which player moves first."""
    result = SeriesResult(name_a=name_a, name_b=name_b)
    for game_index in range(games):
        a_is_player_zero = game_index % 2 == 0
        players = (
            {0: player_a, 1: player_b} if a_is_player_zero else {0: player_b, 1: player_a}
        )
        winner, plies = play_game(
            players,
            GameState(board_size=board_size, walls_per_player=walls_per_player),
            max_plies=max_plies,
            legal_moves_fn=legal_moves_fn,
            apply_move_fn=apply_move_fn,
        )
        if winner is None:
            outcome = "draw"
        else:
            outcome = name_a if (winner == 0) == a_is_player_zero else name_b
        result.add(
            {
                "pairing": f"{name_a} vs {name_b}",
                "game": game_index + 1,
                "first_player": name_a if a_is_player_zero else name_b,
                "winner": outcome,
                "plies": plies,
                "board_size": board_size,
                "walls_per_player": walls_per_player,
                "seed": seed,
            }
        )
    return result


def make_players(seed: int = 0, hard_time_limit: float = 2.0) -> dict[str, Player]:
    """Return one callable per AI tier, each taking a GameState and returning a move."""
    rng = random.Random(seed)
    greedy = lambda s: choose_greedy_move(s, rng)  # noqa: E731
    return {
        "Random": lambda s: choose_random_move(s, rng),
        "Greedy": greedy,
        # "Easy" is the greedy baseline; it is the stronger of the two Easy options.
        "Easy": greedy,
        "Medium": medium_move,
        "Hard": lambda s: hard_move(s, time_limit=hard_time_limit),
    }


@dataclass(frozen=True)
class GameSpec:
    """Everything a worker process needs to play one game."""

    name_a: str
    name_b: str
    index: int
    board_size: int = 9
    walls_per_player: int = 10
    max_plies: int = DEFAULT_MAX_PLIES
    opening_plies: int = DEFAULT_OPENING_PLIES
    hard_time: float = 2.0
    seed: int = 0


def play_spec(spec: GameSpec) -> dict[str, Any]:
    """Play one seeded game between two named AIs and return its result row."""
    label = f"{spec.seed}:{spec.name_a}:{spec.name_b}"
    # Games 0 and 1 share an opening, as do 2 and 3, and so on. The sides swap in between.
    opening_rng = random.Random(f"{label}:opening:{spec.index // 2}")
    game_seed = random.Random(f"{label}:game:{spec.index}").getrandbits(32)
    ais = make_players(seed=game_seed, hard_time_limit=spec.hard_time)

    a_is_player_zero = spec.index % 2 == 0
    names = (spec.name_a, spec.name_b) if a_is_player_zero else (spec.name_b, spec.name_a)
    slowest = {spec.name_a: 0.0, spec.name_b: 0.0}

    def timed(name: str) -> Player:
        def choose(state: GameState) -> Move:
            start = time.perf_counter()
            move = ais[name](state)
            slowest[name] = max(slowest[name], time.perf_counter() - start)
            return move

        return choose

    start_state = random_opening(
        GameState(board_size=spec.board_size, walls_per_player=spec.walls_per_player),
        spec.opening_plies,
        opening_rng,
    )
    winner, plies = play_game(
        {0: timed(names[0]), 1: timed(names[1])}, start_state, max_plies=spec.max_plies
    )
    return {
        "pairing": f"{spec.name_a} vs {spec.name_b}",
        "game": spec.index + 1,
        "first_player": names[0],
        "winner": "draw" if winner is None else names[winner],
        "plies": plies,
        "slowest_move_a_s": round(slowest[spec.name_a], 3),
        "slowest_move_b_s": round(slowest[spec.name_b], 3),
        "opening_plies": spec.opening_plies,
        "board_size": spec.board_size,
        "walls_per_player": spec.walls_per_player,
        "seed": spec.seed,
    }


def summarize(series: SeriesResult) -> dict[str, Any]:
    target = TARGETS.get((series.name_a, series.name_b))
    low, high = wilson_interval(series.wins_a + 0.5 * series.draws, series.games)
    return {
        "pairing": f"{series.name_a} vs {series.name_b}",
        "games": series.games,
        "wins_a": series.wins_a,
        "wins_b": series.wins_b,
        "draws": series.draws,
        "win_rate_a": round(series.win_rate_a, 3),
        "ci_low": round(low, 3),
        "ci_high": round(high, 3),
        "target": target if target is not None else "",
        "meets_target": "" if target is None else series.win_rate_a >= target,
        "mean_plies": round(sum(series.plies) / max(1, len(series.plies)), 1),
        "slowest_move_a_s": max((r["slowest_move_a_s"] for r in series.rows), default=0),
        "slowest_move_b_s": max((r["slowest_move_b_s"] for r in series.rows), default=0),
    }


PAIRINGS = (
    ("Easy", "Medium"),
    ("Easy", "Hard"),
    ("Medium", "Hard"),
    ("Hard", "Random"),
    ("Hard", "Greedy"),
)


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=DEFAULT_GAMES)
    parser.add_argument("--board-size", type=int, default=9)
    parser.add_argument("--walls", type=int, default=10)
    parser.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    parser.add_argument("--hard-time", type=float, default=2.0)
    parser.add_argument("--opening-plies", type=int, default=DEFAULT_OPENING_PLIES)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--workers",
        type=int,
        default=max(1, (os.cpu_count() or 2) // 3),
        help="games played at once; too many slows Hard, which has a wall-clock limit",
    )
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    if args.games < 1 or args.workers < 1:
        parser.error("--games and --workers must be at least 1")
    if args.games % 2:
        parser.error("--games must be even so both AIs move first equally often")

    summary_rows: list[dict[str, Any]] = []
    all_rows: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name_a, name_b in PAIRINGS:
            specs = [
                GameSpec(
                    name_a=name_a,
                    name_b=name_b,
                    index=index,
                    board_size=args.board_size,
                    walls_per_player=args.walls,
                    max_plies=args.max_plies,
                    opening_plies=args.opening_plies,
                    hard_time=args.hard_time,
                    seed=args.seed,
                )
                for index in range(args.games)
            ]
            series = SeriesResult(name_a=name_a, name_b=name_b)
            for row in pool.map(play_spec, specs):
                series.add(row)
            all_rows.extend(series.rows)
            summary_rows.append(summarize(series))
            print(
                f"{name_a} vs {name_b}: {series.wins_a}-{series.wins_b} "
                f"(draws {series.draws}), win rate {series.win_rate_a:.2%}",
                flush=True,
            )
            # Saved after every pairing, so a stopped run keeps what it finished.
            write_rows(args.out / "match_summary.csv", summary_rows)
            write_rows(args.out / "match_games.csv", all_rows)
    print(f"Wrote {args.out / 'match_summary.csv'}")


if __name__ == "__main__":
    main()
