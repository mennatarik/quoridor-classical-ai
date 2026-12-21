"""Automated match series between AI tiers, with sides alternated every game.

Usage:
    python -m experiments.run_matches              # full 50-game series
    python -m experiments.run_matches --games 4    # quick smoke run
"""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ai.baselines import choose_greedy_move, choose_random_move
from ai.search import choose_hard_move, choose_medium_move
from engine.rules import apply_action, legal_actions
from engine.state import GameState

Move = Any
Player = Callable[[GameState], Move]

RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEFAULT_GAMES = 50
DEFAULT_MAX_PLIES = 300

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

        result.games += 1
        result.plies.append(plies)
        if winner is None:
            result.draws += 1
            outcome = "draw"
        else:
            a_won = (winner == 0) == a_is_player_zero
            if a_won:
                result.wins_a += 1
                outcome = name_a
            else:
                result.wins_b += 1
                outcome = name_b

        result.rows.append(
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
        "Medium": lambda s: choose_medium_move(
            s, depth=3, legal_moves_fn=legal_actions, apply_move_fn=apply_action
        ),
        "Hard": lambda s: choose_hard_move(
            s,
            time_limit=hard_time_limit,
            legal_moves_fn=legal_actions,
            apply_move_fn=apply_action,
        ).move,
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
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    players = make_players(seed=args.seed, hard_time_limit=args.hard_time)
    summary_rows: list[dict[str, Any]] = []
    all_rows: list[dict[str, Any]] = []

    for name_a, name_b in PAIRINGS:
        series = run_series(
            name_a,
            players[name_a],
            name_b,
            players[name_b],
            games=args.games,
            board_size=args.board_size,
            walls_per_player=args.walls,
            max_plies=args.max_plies,
            seed=args.seed,
        )
        all_rows.extend(series.rows)
        target = TARGETS.get((name_a, name_b))
        summary_rows.append(
            {
                "pairing": f"{name_a} vs {name_b}",
                "games": series.games,
                "wins_a": series.wins_a,
                "wins_b": series.wins_b,
                "draws": series.draws,
                "win_rate_a": round(series.win_rate_a, 3),
                "target": target if target is not None else "",
                "meets_target": (
                    "" if target is None else series.win_rate_a >= target
                ),
                "mean_plies": round(sum(series.plies) / max(1, len(series.plies)), 1),
            }
        )
        print(
            f"{name_a} vs {name_b}: {series.wins_a}-{series.wins_b} "
            f"(draws {series.draws}), win rate {series.win_rate_a:.2%}"
        )

    write_rows(RESULTS_DIR / "match_summary.csv", summary_rows)
    write_rows(RESULTS_DIR / "match_games.csv", all_rows)
    print(f"Wrote {RESULTS_DIR / 'match_summary.csv'}")


if __name__ == "__main__":
    main()
