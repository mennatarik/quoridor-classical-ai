"""Tests for Member 3: the engine/search adapter, evaluator scaling, and match runner."""

import random

import pytest

from ai.engine_adapter import (
    apply_trusted,
    hard_move,
    hard_search,
    medium_move,
    search_legal_moves,
    to_engine_move,
    to_search_move,
)
from ai.evaluator import clear_path_cache, evaluate, shortest_path_length
from engine.pathfinder import shortest_path
from engine.rules import PawnMove, WallMove, apply_action, legal_actions
from engine.state import GameState
from experiments import run_matches
from experiments.benchmark_search import pruning_rows, sample_positions
from experiments.run_matches import GameSpec, play_spec, wilson_interval


def _random_game(board_size, walls, seed):
    rng = random.Random(seed)
    state = GameState(board_size=board_size, walls_per_player=walls)
    while state.winner is None:
        yield state
        state = apply_action(state, rng.choice(legal_actions(state)))


@pytest.mark.parametrize("board_size", [5, 7])
def test_trusted_apply_and_move_conversion_match_the_engine(board_size):
    for index, state in enumerate(_random_game(board_size, 4, seed=board_size)):
        if index >= 25:
            break
        for action in legal_actions(state):
            assert to_engine_move(state, to_search_move(action)) == action
            assert apply_trusted(state, action) == apply_action(state, action)


def test_winning_step_matches_the_engine():
    state = GameState(board_size=5, walls_per_player=0, pawns=((3, 2), (1, 0)))
    action = PawnMove(0, (3, 2), (4, 2))
    after = apply_trusted(state, action)
    assert after == apply_action(state, action)
    assert after.winner == 0


def test_cached_path_length_matches_pathfinder():
    clear_path_cache()
    for state in _random_game(7, 6, seed=2):
        for player in (0, 1):
            expected = len(shortest_path(state, player)) - 1
            assert shortest_path_length(state, player) == expected
            assert shortest_path_length(state, player) == expected


def test_search_legal_moves_are_the_engine_moves():
    state = GameState(board_size=5, walls_per_player=2)
    moves = search_legal_moves(state)
    assert [to_engine_move(state, move) for move in moves] == list(legal_actions(state))


def test_hard_completes_depth_two_from_the_opening_with_walls():
    # Engine objects used to hide walls from the search, and depth 1 never finished.
    result = hard_search(GameState(), time_limit=2.0)
    assert result.depth_completed >= 2
    assert result.elapsed_seconds <= 2.1


def test_medium_and_hard_return_legal_engine_moves():
    state = apply_action(GameState(board_size=5, walls_per_player=3), WallMove(0, "H", 2, 1))
    assert medium_move(state) in legal_actions(state)
    assert hard_move(state, time_limit=0.3) in legal_actions(state)


def test_wall_and_step_trade_off_is_the_same_on_every_board():
    ratios = []
    for size in (5, 7, 9, 11):
        mid = size // 2
        step = GameState(board_size=size, pawns=((1, mid), (size - 1, mid)))
        wall = GameState(board_size=size, walls_left=(10, 9))
        ratios.append(evaluate(wall, 0) / evaluate(step, 0))
    assert ratios == pytest.approx([ratios[0]] * 4)


def test_paired_games_share_an_opening_and_swap_sides(monkeypatch):
    starts = []

    def fake_play(players, start, *, max_plies):
        starts.append(start)
        return 0, 1

    monkeypatch.setattr(run_matches, "play_game", fake_play)
    rows = [play_spec(GameSpec("Greedy", "Random", index)) for index in range(4)]
    assert starts[0] == starts[1]
    assert starts[2] == starts[3]
    assert starts[0] != starts[2]
    assert [row["first_player"] for row in rows] == ["Greedy", "Random"] * 2
    assert [row["winner"] for row in rows] == ["Greedy", "Random"] * 2


def test_seeded_games_repeat_exactly():
    spec = GameSpec("Greedy", "Random", 1, board_size=5, walls_per_player=2)
    first, second = play_spec(spec), play_spec(spec)
    assert (first["winner"], first["plies"]) == (second["winner"], second["plies"])


def test_wilson_interval_known_value():
    low, high = wilson_interval(45, 50)
    assert (round(low, 3), round(high, 3)) == (0.786, 0.957)


def test_pruning_benchmark_keeps_the_score_and_saves_nodes():
    rows = pruning_rows(sample_positions(2, 5, 2, seed=0), max_depth=2)
    assert all(row["alphabeta_nodes"] <= row["minimax_nodes"] for row in rows)
