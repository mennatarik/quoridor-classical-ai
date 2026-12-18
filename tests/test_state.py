import pytest

from engine import GameState


def test_default_board_places_pawns_on_opposite_baselines():
    state = GameState()

    assert state.board_size == 9
    assert state.walls_per_player == 10
    assert state.pawns == ((0, 4), (8, 4))
    assert state.walls_left == (10, 10)
    assert state.horizontal_walls == frozenset()
    assert state.vertical_walls == frozenset()
    assert state.current_player == 0
    assert state.winner is None
    assert state.goal_row(0) == 8
    assert state.goal_row(1) == 0


@pytest.mark.parametrize("size,column", [(5, 2), (7, 3), (9, 4), (11, 5)])
def test_start_squares_follow_board_size(size, column):
    state = GameState(board_size=size, walls_per_player=3)

    assert state.pawns == ((0, column), (size - 1, column))
    assert state.walls_left == (3, 3)
    assert state.goal_row(0) == size - 1
    assert state.goal_row(1) == 0


@pytest.mark.parametrize("walls", [0, 15])
def test_wall_budget_accepts_the_supported_range(walls):
    state = GameState(walls_per_player=walls)

    assert state.walls_left == (walls, walls)


@pytest.mark.parametrize("size", [3, 4, 8, 10, 13])
def test_board_size_must_be_an_odd_size_from_five_to_eleven(size):
    with pytest.raises(ValueError):
        GameState(board_size=size)


def test_wall_budget_outside_zero_to_fifteen_is_rejected():
    with pytest.raises(ValueError):
        GameState(walls_per_player=-1)
    with pytest.raises(ValueError):
        GameState(walls_per_player=16)


def test_bool_is_not_accepted_as_a_size_or_a_wall_count():
    with pytest.raises(ValueError):
        GameState(board_size=True)
    with pytest.raises(ValueError):
        GameState(walls_per_player=False)


def test_custom_position_is_kept():
    state = GameState(
        board_size=5,
        pawns=((1, 2), (3, 0)),
        walls_left=(4, 1),
        horizontal_walls=frozenset({(0, 1)}),
        vertical_walls=frozenset({(2, 2)}),
        current_player=1,
    )

    assert state.pawns == ((1, 2), (3, 0))
    assert state.walls_left == (4, 1)
    assert (0, 1) in state.horizontal_walls
    assert (2, 2) in state.vertical_walls
    assert state.current_player == 1
    assert state.winner is None
