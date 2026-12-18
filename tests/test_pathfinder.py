import pytest

from engine.pathfinder import astar_path, path_exists, shortest_path, step_blocked
from engine.state import GameState


def test_open_board_has_a_straight_path_for_both_players():
    state = GameState()

    first = shortest_path(state, 0)
    second = shortest_path(state, 1)
    assert first is not None and second is not None
    assert first[0] == (0, 4) and first[-1][0] == 8 and len(first) == 9
    assert second[0] == (8, 4) and second[-1][0] == 0 and len(second) == 9
    assert path_exists(state, 0) and path_exists(state, 1)


def test_horizontal_wall_blocks_only_the_two_edges_it_covers():
    state = GameState(board_size=5, horizontal_walls=frozenset({(0, 1)}))

    assert step_blocked(state, (0, 1), (1, 1))
    assert step_blocked(state, (0, 2), (1, 2))
    assert not step_blocked(state, (0, 0), (1, 0))
    assert not step_blocked(state, (0, 3), (1, 3))


def test_vertical_wall_blocks_only_the_two_edges_it_covers():
    state = GameState(board_size=5, vertical_walls=frozenset({(1, 2)}))

    assert step_blocked(state, (1, 2), (1, 3))
    assert step_blocked(state, (2, 2), (2, 3))
    assert not step_blocked(state, (0, 2), (0, 3))
    assert not step_blocked(state, (3, 2), (3, 3))


def test_opponent_pawn_does_not_block_the_path():
    state = GameState(board_size=5, pawns=((0, 2), (1, 2)))

    path = shortest_path(state, 0)
    assert path is not None
    assert path[1] == (1, 2)
    assert len(path) == 5


def test_one_wall_lengthens_the_path_without_sealing_the_goal():
    state = GameState(board_size=5, horizontal_walls=frozenset({(0, 1)}))

    path = shortest_path(state, 0)
    assert path is not None
    assert path[0] == (0, 2)
    assert path[-1][0] == 4
    assert len(path) > 5


def test_a_fence_across_the_board_removes_both_paths():
    state = GameState(
        board_size=5,
        horizontal_walls=frozenset({(2, 0), (2, 2), (2, 3)}),
    )

    assert shortest_path(state, 0) is None
    assert shortest_path(state, 1) is None
    assert path_exists(state, 0) is False
    assert path_exists(state, 1) is False


def test_pawn_already_on_the_goal_row_has_a_one_square_path():
    state = GameState(board_size=5, pawns=((4, 2), (0, 1)), winner=0)

    assert shortest_path(state, 0) == ((4, 2),)
    assert astar_path(state, 0) == ((4, 2),)


@pytest.mark.parametrize(
    "walls",
    [
        frozenset(),
        frozenset({(0, 1)}),
        frozenset({(2, 0), (2, 2)}),
        frozenset({(2, 0), (2, 2), (2, 3)}),
    ],
)
def test_astar_reaches_the_same_distance_as_breadth_first_search(walls):
    state = GameState(board_size=5, horizontal_walls=walls)

    for player in (0, 1):
        breadth_first = shortest_path(state, player)
        astar = astar_path(state, player)
        if breadth_first is None:
            assert astar is None
            continue
        assert astar is not None
        assert len(astar) == len(breadth_first)
        assert astar[0] == state.pawns[player]
        assert astar[-1][0] == state.goal_row(player)
