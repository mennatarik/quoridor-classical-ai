import pytest

from engine.history import HistoryManager
from engine.rules import PawnMove, WallMove
from engine.state import GameState


def test_undo_and_redo_one_pawn_move():
    history = HistoryManager()
    state = GameState(board_size=5)
    played = history.do(state, PawnMove(0, (0, 2), (1, 2)))

    restored = history.undo(played)
    again = history.redo(restored)

    assert restored.pawns == state.pawns
    assert restored.current_player == 0
    assert restored.winner is None
    assert again.pawns == played.pawns
    assert again.current_player == 1


def test_undo_and_redo_one_wall():
    history = HistoryManager()
    state = GameState(board_size=5)
    played = history.do(state, WallMove(0, "H", 2, 1))

    restored = history.undo(played)
    again = history.redo(restored)

    assert restored.horizontal_walls == frozenset()
    assert restored.walls_left == (10, 10)
    assert restored.current_player == 0
    assert again.horizontal_walls == frozenset({(2, 1)})
    assert again.walls_left == (9, 10)
    assert again.current_player == 1


def test_a_new_move_clears_moves_waiting_to_be_redone():
    history = HistoryManager()
    state = GameState(board_size=5)
    first = history.do(state, PawnMove(0, (0, 2), (1, 2)))
    second = history.do(first, PawnMove(1, (4, 2), (3, 2)))
    undone = history.undo(second)

    branch = history.do(undone, PawnMove(1, (4, 2), (4, 1)))

    assert history.redo(branch) is branch
    assert branch.pawns[1] == (4, 1)


def test_undo_and_redo_do_nothing_when_the_stack_is_empty():
    history = HistoryManager()
    state = GameState(board_size=5)

    assert history.undo(state) is state
    assert history.redo(state) is state


def test_undo_of_a_winning_move_clears_the_winner():
    history = HistoryManager()
    state = GameState(board_size=5, pawns=((3, 2), (4, 0)))
    won = history.do(state, PawnMove(0, (3, 2), (4, 2)))

    restored = history.undo(won)
    replay = history.redo(restored)

    assert won.winner == 0
    assert restored.winner is None
    assert restored.pawns == state.pawns
    assert restored.current_player == 0
    assert replay.winner == 0


def test_clear_drops_both_stacks():
    history = HistoryManager()
    state = GameState(board_size=5)
    played = history.do(state, PawnMove(0, (0, 2), (1, 2)))
    history.undo(played)
    history.clear()

    assert history.undo(played) is played
    assert history.redo(state) is state


def test_an_illegal_move_is_not_recorded():
    history = HistoryManager()
    state = GameState(board_size=5)

    with pytest.raises(ValueError):
        history.do(state, PawnMove(0, (0, 2), (2, 2)))

    assert history.undo(state) is state
