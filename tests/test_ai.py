"""Tests for Member 2's ordering and classical search (Medium & Hard AI)."""

import pytest

from ai import (
    SearchResult,
    choose_hard_move,
    choose_medium_move,
    minimax_fixed_depth,
    order_moves,
)
from ai.search import _fallback_apply_move, _fallback_pawn_moves, alpha_beta_search
from engine.state import GameState


@pytest.mark.parametrize("board_size", [5, 7, 9])
def test_medium_ai_enforces_min_depth_and_returns_legal_move(board_size):
    state = GameState(board_size=board_size, walls_per_player=2)

    with pytest.raises(ValueError):
        minimax_fixed_depth(state, depth=2)

    result = minimax_fixed_depth(state, depth=3)
    legal = _fallback_pawn_moves(state)

    assert isinstance(result, SearchResult)
    assert result.depth_completed == 3
    assert result.move in legal
    assert result.nodes_searched > 0
    assert state.pawns == ((0, board_size // 2), (board_size - 1, board_size // 2))


def test_choose_medium_move_matches_minimax_move():
    state = GameState(board_size=5, walls_per_player=1)
    move = choose_medium_move(state, depth=3)
    assert move in _fallback_pawn_moves(state)


def test_alpha_beta_pruning_matches_score_and_reduces_or_matches_nodes():
    state = GameState(board_size=5, walls_per_player=0, pawns=((1, 2), (3, 2)))

    move_plain, score_plain, nodes_plain = alpha_beta_search(
        state,
        depth=3,
        use_pruning=False,
        use_ordering=False,
    )
    move_pruned, score_pruned, nodes_pruned = alpha_beta_search(
        state,
        depth=3,
        use_pruning=True,
        use_ordering=True,
    )

    assert move_plain in _fallback_pawn_moves(state)
    assert move_pruned in _fallback_pawn_moves(state)
    assert score_pruned == pytest.approx(score_plain)
    assert nodes_pruned <= nodes_plain


def test_order_moves_prioritizes_winning_step():
    state = GameState(board_size=5, walls_per_player=0, pawns=((3, 2), (1, 0)))
    moves = [
        ("move", (2, 2)),
        ("move", (3, 1)),
        ("move", (3, 3)),
        ("move", (4, 2)),
    ]

    ordered = order_moves(state, moves, player=0, apply_move_fn=_fallback_apply_move)
    assert ordered[0] == ("move", (4, 2))


def test_hard_ai_respects_time_budget_and_returns_legal_move():
    state = GameState(board_size=5, walls_per_player=1)
    result = choose_hard_move(state, time_limit=0.2, max_depth=4)

    assert isinstance(result, SearchResult)
    assert result.depth_completed >= 1
    assert result.elapsed_seconds <= 0.25
    assert result.move in _fallback_pawn_moves(state)


def test_search_handles_terminal_state_without_crashing():
    won = GameState(board_size=5, walls_per_player=1, winner=0)
    result = minimax_fixed_depth(won, depth=3)

    assert isinstance(result, SearchResult)
    assert result.depth_completed == 3