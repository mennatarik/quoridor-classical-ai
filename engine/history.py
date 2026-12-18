"""Undo and redo stacks for played moves."""

from dataclasses import replace

from .rules import PawnMove, WallMove, apply_action
from .state import GameState

_Move = PawnMove | WallMove


class HistoryManager:
    def __init__(self) -> None:
        self._undo: list[_Move] = []
        self._redo: list[_Move] = []

    def do(self, state: GameState, action: _Move) -> GameState:
        nxt = apply_action(state, action)
        self._undo.append(action)
        self._redo.clear()
        return nxt

    def undo(self, state: GameState, plies: int = 1) -> GameState:
        # Human versus computer passes plies=2 so one undo removes both the human move and the reply.
        if plies not in (1, 2):
            raise ValueError("plies must be 1 or 2")
        if len(self._undo) < plies:
            return state
        for _ in range(plies):
            action = self._undo.pop()
            state = _invert(state, action)
            self._redo.append(action)
        return state

    def redo(self, state: GameState, plies: int = 1) -> GameState:
        if plies not in (1, 2):
            raise ValueError("plies must be 1 or 2")
        if len(self._redo) < plies:
            return state
        for _ in range(plies):
            action = self._redo.pop()
            state = apply_action(state, action)
            self._undo.append(action)
        return state

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()


def _invert(state: GameState, action: _Move) -> GameState:
    if isinstance(action, PawnMove):
        if state.pawns[action.player] != action.dst:
            raise ValueError("cannot undo a pawn move from a different position")
        if action.player == 0:
            pawns = (action.src, state.pawns[1])
        else:
            pawns = (state.pawns[0], action.src)
        winner = None
        for player, pos in enumerate(pawns):
            if pos[0] == state.goal_row(player):
                winner = player
        return replace(
            state,
            pawns=pawns,
            current_player=action.player,
            winner=winner,
        )

    anchor = (action.row, action.col)
    if action.orientation == "H":
        if anchor not in state.horizontal_walls:
            raise ValueError("cannot undo a wall that is not on the board")
        state = replace(state, horizontal_walls=state.horizontal_walls - {anchor})
    else:
        if anchor not in state.vertical_walls:
            raise ValueError("cannot undo a wall that is not on the board")
        state = replace(state, vertical_walls=state.vertical_walls - {anchor})
    remaining = list(state.walls_left)
    remaining[action.player] += 1
    if remaining[action.player] > state.walls_per_player:
        raise ValueError("cannot restore a wall above the budget")
    return replace(
        state,
        walls_left=(remaining[0], remaining[1]),
        current_player=action.player,
        winner=None,
    )
