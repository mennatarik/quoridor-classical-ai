"""Tests for Member 3: evaluator, Easy AI baselines, and match runner."""

import random

import pytest

from ai.baselines import choose_greedy_move, choose_random_move
from ai.evaluator import evaluate, shortest_path_length
from ai.search import _fallback_apply_move, _fallback_pawn_moves
from engine.state import GameState
from experiments.run_matches import play_game, run_series


@pytest.mark.parametrize("board_size", [5, 7, 9, 11])
def test_open_board_path_length_is_rows_to_goal(board_size):
    state = GameState(board_size=board_size, walls_per_player=0)
    assert shortest_path_length(state, 0) == board_size - 1
    assert shortest_path_length(state, 1) == board_size - 1


def test_horizontal_wall_forces_detour():
    # Blocks vertical moves between rows 0 and 1 in columns 2 and 3.
    state = GameState(
        board_size=5,
        walls_per_player=2,
        pawns=((0, 2), (4, 2)),
        horizontal_walls=frozenset({(0, 2)}),
    )
    # One sideways step to column 1, then four rows down.
    assert shortest_path_length(state, 0) == 5


def test_vertical_wall_blocks_sideways_step():
    # Blocks horizontal moves between columns 1 and 2 in rows 0 and 1.
    state = GameState(
        board_size=5,
        walls_per_player=2,
        pawns=((0, 1), (4, 2)),
        vertical_walls=frozenset({(0, 1)}),
    )
    assert shortest_path_length(state, 0) == 4
    walled = GameState(
        board_size=5,
        walls_per_player=2,
        pawns=((0, 1), (4, 2)),
        vertical_walls=frozenset({(0, 1)}),
        horizontal_walls=frozenset({(0, 0)}),
    )
    # Can't step right at row 0 or 1, and the left column is blocked below row 0.
    assert shortest_path_length(walled, 0) > 4


def test_evaluate_is_antisymmetric_for_symmetric_position():
    state = GameState(board_size=9, walls_per_player=10)
    assert evaluate(state, 0) == pytest.approx(0.0)
    assert evaluate(state, 0) == pytest.approx(-evaluate(state, 1))


def test_evaluate_prefers_shorter_own_path():
    closer = GameState(board_size=9, walls_per_player=10, pawns=((3, 4), (8, 4)))
    farther = GameState(board_size=9, walls_per_player=10, pawns=((1, 4), (8, 4)))
    assert evaluate(closer, 0) > evaluate(farther, 0)


def test_evaluate_terminal_states_are_extreme():
    won = GameState(board_size=5, walls_per_player=1, winner=0)
    lost = GameState(board_size=5, walls_per_player=1, winner=1)
    assert evaluate(won, 0) > 0 > evaluate(lost, 0)


def test_random_baseline_returns_legal_move():
    state = GameState(board_size=5, walls_per_player=1, pawns=((1, 2), (3, 2)))
    move = choose_random_move(state, random.Random(1))
    assert move in _fallback_pawn_moves(state)


def test_greedy_takes_winning_step():
    state = GameState(board_size=5, walls_per_player=0, pawns=((3, 2), (1, 0)))
    move = choose_greedy_move(state, random.Random(0), apply_move_fn=_fallback_apply_move)
    assert move == ("move", (4, 2))


def test_greedy_returns_legal_move():
    state = GameState(board_size=7, walls_per_player=2, pawns=((2, 3), (4, 3)))
    move = choose_greedy_move(state, random.Random(0), apply_move_fn=_fallback_apply_move)
    assert move in _fallback_pawn_moves(state)


def test_play_game_reaches_a_winner_with_pawn_only_players():
    def greedy(s):
        return choose_greedy_move(s, random.Random(0), apply_move_fn=_fallback_apply_move)

    winner, plies = play_game(
        {0: greedy, 1: greedy},
        GameState(board_size=5, walls_per_player=0),
        max_plies=100,
        apply_move_fn=_fallback_apply_move,
    )
    assert winner in (0, 1)
    assert 0 < plies <= 100


def test_run_series_alternates_first_player_and_counts_games():
    rng = random.Random(3)

    def random_player(s):
        return choose_random_move(s, rng)

    def greedy_player(s):
        return choose_greedy_move(s, rng, apply_move_fn=_fallback_apply_move)

    result = run_series(
        "Greedy",
        greedy_player,
        "Random",
        random_player,
        games=4,
        board_size=5,
        walls_per_player=0,
        max_plies=200,
        apply_move_fn=_fallback_apply_move,
    )
    assert result.games == 4
    assert result.wins_a + result.wins_b + result.draws == 4
    firsts = [row["first_player"] for row in result.rows]
    assert firsts == ["Greedy", "Random", "Greedy", "Random"]
