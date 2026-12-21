import random

import pytest

from engine.rules import (
    PawnMove,
    WallMove,
    _keeps_both_paths,
    _wall_fits,
    apply_action,
    legal_actions,
)
from engine.state import GameState


def pawn_destinations(state):
    return {move.dst for move in legal_actions(state) if isinstance(move, PawnMove)}


def test_opening_moves_are_the_three_squares_around_the_baseline():
    dests = pawn_destinations(GameState())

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

    dests = pawn_destinations(state)

    assert (1, 4) not in dests
    assert dests == {(0, 3), (0, 5)}


def test_a_pawn_cannot_land_on_the_opponent():
    state = GameState(board_size=5, pawns=((2, 2), (3, 2)))

    dests = pawn_destinations(state)

    assert (3, 2) not in dests
    assert (2, 1) in dests and (2, 3) in dests and (1, 2) in dests


def test_a_finished_game_accepts_no_further_move():
    state = GameState(winner=0)

    assert legal_actions(state) == ()
    with pytest.raises(ValueError):
        apply_action(state, PawnMove(0, (0, 4), (1, 4)))


def test_an_open_straight_jump_does_not_offer_the_diagonal_squares():
    state = GameState(board_size=9, pawns=((4, 4), (5, 4)))

    dests = pawn_destinations(state)

    assert (6, 4) in dests
    assert (5, 3) not in dests
    assert (5, 5) not in dests
    assert (5, 4) not in dests


def test_a_wall_behind_the_opponent_turns_the_jump_into_diagonals():
    state = GameState(
        board_size=9,
        pawns=((4, 4), (5, 4)),
        horizontal_walls=frozenset({(5, 3)}),
    )

    dests = pawn_destinations(state)

    assert (6, 4) not in dests
    assert (5, 3) in dests
    assert (5, 5) in dests

    nxt = apply_action(state, PawnMove(0, (4, 4), (5, 3)))
    assert nxt.pawns == ((5, 3), (5, 4))
    assert nxt.current_player == 1


def test_a_side_wall_removes_only_that_diagonal_jump():
    state = GameState(
        board_size=9,
        pawns=((4, 4), (5, 4)),
        horizontal_walls=frozenset({(5, 3)}),
        vertical_walls=frozenset({(4, 3)}),
    )

    dests = pawn_destinations(state)

    assert (5, 3) not in dests
    assert (5, 5) in dests


def test_the_edge_of_the_board_also_turns_the_jump_into_diagonals():
    state = GameState(board_size=5, pawns=((3, 2), (4, 2)))

    dests = pawn_destinations(state)

    assert (4, 1) in dests
    assert (4, 3) in dests


def test_a_wall_between_the_pawns_forbids_the_jump():
    state = GameState(
        board_size=9,
        pawns=((4, 4), (5, 4)),
        horizontal_walls=frozenset({(4, 3)}),
    )

    dests = pawn_destinations(state)

    assert (6, 4) not in dests
    assert (5, 3) not in dests
    assert (5, 5) not in dests
    assert (5, 4) not in dests


def test_reaching_the_goal_row_ends_the_game():
    state = GameState(board_size=5, pawns=((3, 2), (4, 0)))

    nxt = apply_action(state, PawnMove(0, (3, 2), (4, 2)))

    assert nxt.winner == 0
    assert nxt.pawns[0] == (4, 2)
    assert nxt.current_player == 0
    assert legal_actions(nxt) == ()
    with pytest.raises(ValueError):
        apply_action(nxt, PawnMove(0, (4, 2), (4, 1)))


def test_the_second_player_wins_by_reaching_row_zero():
    state = GameState(board_size=5, pawns=((4, 0), (1, 2)), current_player=1)

    nxt = apply_action(state, PawnMove(1, (1, 2), (0, 2)))

    assert nxt.winner == 1
    assert nxt.current_player == 1
    assert legal_actions(nxt) == ()


def test_apply_rejects_the_wrong_player_and_an_illegal_square():
    state = GameState()

    with pytest.raises(ValueError):
        apply_action(state, PawnMove(1, (8, 4), (7, 4)))
    with pytest.raises(ValueError):
        apply_action(state, PawnMove(0, (0, 4), (2, 4)))


def test_a_wall_outside_the_grid_is_rejected():
    state = GameState(board_size=5)
    illegal = (
        WallMove(0, "H", -1, 0),
        WallMove(0, "H", 4, 0),
        WallMove(0, "V", 0, 4),
        WallMove(0, "H", 0, -1),
        WallMove(0, "X", 1, 1),
    )

    for move in illegal:
        assert move not in legal_actions(state)
        with pytest.raises(ValueError):
            apply_action(state, move)


def test_overlapping_and_crossing_walls_are_rejected():
    state = GameState(
        board_size=5,
        horizontal_walls=frozenset({(1, 1)}),
        vertical_walls=frozenset({(2, 2)}),
    )
    illegal = (
        WallMove(0, "H", 1, 1),
        WallMove(0, "H", 1, 0),
        WallMove(0, "H", 1, 2),
        WallMove(0, "V", 2, 2),
        WallMove(0, "V", 1, 2),
        WallMove(0, "V", 3, 2),
        WallMove(0, "H", 2, 2),
    )

    for move in illegal:
        assert move not in legal_actions(state)
        with pytest.raises(ValueError):
            apply_action(state, move)

    assert WallMove(0, "H", 1, 3) in legal_actions(state)


def test_a_player_with_no_walls_left_cannot_place_one():
    state = GameState(board_size=5, walls_left=(0, 10))

    assert all(isinstance(move, PawnMove) for move in legal_actions(state))
    with pytest.raises(ValueError):
        apply_action(state, WallMove(0, "H", 2, 1))


def test_a_wall_that_seals_either_player_is_rejected():
    seals_first = GameState(
        board_size=5,
        pawns=((0, 0), (4, 2)),
        vertical_walls=frozenset({(0, 1)}),
    )
    seals_second = GameState(
        board_size=5,
        pawns=((0, 2), (4, 4)),
        vertical_walls=frozenset({(3, 2)}),
    )

    for state, move in (
        (seals_first, WallMove(0, "H", 0, 0)),
        (seals_second, WallMove(0, "H", 3, 3)),
    ):
        assert move not in legal_actions(state)
        with pytest.raises(ValueError):
            apply_action(state, move)


def test_a_fitting_wall_is_spent_and_the_turn_passes():
    state = GameState(board_size=5)
    move = WallMove(0, "H", 2, 1)

    assert move in legal_actions(state)
    nxt = apply_action(state, move)

    assert state.horizontal_walls == frozenset()
    assert state.walls_left == (10, 10)
    assert nxt.horizontal_walls == frozenset({(2, 1)})
    assert nxt.vertical_walls == frozenset()
    assert nxt.walls_left == (9, 10)
    assert nxt.current_player == 1
    assert nxt.pawns == state.pawns
    assert nxt.winner is None


def _exhaustive_walls(state: GameState) -> set[WallMove]:
    player = state.current_player
    if state.walls_left[player] <= 0:
        return set()
    limit = state.board_size - 1
    found = set()
    for row in range(limit):
        for col in range(limit):
            for orientation in ("H", "V"):
                move = WallMove(player, orientation, row, col)
                if _wall_fits(state, move) and _keeps_both_paths(state, move):
                    found.add(move)
    return found


def _random_state(rng: random.Random, size: int) -> GameState:
    squares = [(row, col) for row in range(size) for col in range(size)]
    first, second = rng.sample(squares, 2)
    anchors = [(row, col) for row in range(size - 1) for col in range(size - 1)]
    rng.shuffle(anchors)
    horizontal: set[tuple[int, int]] = set()
    vertical: set[tuple[int, int]] = set()
    for row, col in anchors[: rng.randint(0, 4)]:
        if rng.choice(("H", "V")) == "H":
            horizontal.add((row, col))
        else:
            vertical.add((row, col))
    return GameState(
        board_size=size,
        walls_per_player=10,
        pawns=(first, second),
        walls_left=(rng.randint(1, 10), rng.randint(1, 10)),
        horizontal_walls=frozenset(horizontal),
        vertical_walls=frozenset(vertical),
        current_player=rng.choice((0, 1)),
    )


def test_a_wall_off_the_shortest_path_stays_legal():
    state = GameState(board_size=5)
    walls = {move for move in legal_actions(state) if isinstance(move, WallMove)}

    assert WallMove(0, "H", 0, 0) in walls
    assert WallMove(0, "V", 3, 3) in walls


def test_fast_wall_list_matches_a_full_path_check_on_random_boards():
    rng = random.Random(472)
    for size in (5, 7):
        for _ in range(12):
            state = _random_state(rng, size)
            found = {move for move in legal_actions(state) if isinstance(move, WallMove)}
            assert found == _exhaustive_walls(state)
