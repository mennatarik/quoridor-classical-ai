import pytest

from engine.rules import PawnMove, apply_action, legal_actions
from engine.state import GameState


def test_opening_moves_are_the_three_squares_around_the_baseline():
    dests = {move.dst for move in legal_actions(GameState())}

    assert dests == {(1, 4), (0, 3), (0, 5)}


def test_apply_moves_the_pawn_and_leaves_the_previous_state_unchanged():
    state = GameState()
    move = PawnMove(0, (0, 4), (1, 4))

    nxt = apply_action(state, move)

    assert state.pawns == ((0, 4), (8, 4))
    assert state.current_player == 0
    assert nxt.pawns == ((1, 4), (8, 4))
    assert nxt.current_player == 1
    assert nxt.walls_left == state.walls_left
    assert nxt.winner is None


def test_a_wall_removes_the_step_it_covers():
    state = GameState(horizontal_walls=frozenset({(0, 3)}))

    dests = {move.dst for move in legal_actions(state)}

    assert (1, 4) not in dests
    assert dests == {(0, 3), (0, 5)}


def test_a_pawn_cannot_land_on_the_opponent():
    state = GameState(board_size=5, pawns=((2, 2), (3, 2)))

    dests = {move.dst for move in legal_actions(state)}

    assert (3, 2) not in dests
    assert (2, 1) in dests and (2, 3) in dests and (1, 2) in dests


def test_a_finished_game_accepts_no_further_move():
    state = GameState(winner=0)

    assert legal_actions(state) == ()
    with pytest.raises(ValueError):
        apply_action(state, PawnMove(0, (0, 4), (1, 4)))


def test_apply_rejects_the_wrong_player_and_an_illegal_square():
    state = GameState()

    with pytest.raises(ValueError):
        apply_action(state, PawnMove(1, (8, 4), (7, 4)))
    with pytest.raises(ValueError):
        apply_action(state, PawnMove(0, (0, 4), (2, 4)))
