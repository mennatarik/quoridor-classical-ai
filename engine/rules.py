"""Legal pawn steps and the state that results from playing one."""

from dataclasses import dataclass, replace

from .pathfinder import step_blocked
from .state import GameState


@dataclass(frozen=True)
class PawnMove:
    player: int
    src: tuple[int, int]
    dst: tuple[int, int]


_ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))


def legal_actions(state: GameState) -> tuple[PawnMove, ...]:
    if state.winner is not None:
        return ()
    player = state.current_player
    src = state.pawns[player]
    opponent = state.pawns[1 - player]
    moves: list[PawnMove] = []
    for row_delta, col_delta in _ORTHOGONAL:
        nxt = (src[0] + row_delta, src[1] + col_delta)
        if not state.on_board(nxt[0], nxt[1]) or step_blocked(state, src, nxt):
            continue
        if nxt == opponent:
            continue
        moves.append(PawnMove(player, src, nxt))
    return tuple(moves)


def apply_action(state: GameState, action: PawnMove) -> GameState:
    if not isinstance(action, PawnMove):
        raise TypeError("unsupported action")
    if state.winner is not None:
        raise ValueError("game is over")
    if action.player != state.current_player:
        raise ValueError("it is not this player's turn")
    if action not in legal_actions(state):
        raise ValueError("illegal pawn move")
    pawns = (state.pawns[0], state.pawns[1])
    if action.player == 0:
        pawns = (action.dst, state.pawns[1])
    else:
        pawns = (state.pawns[0], action.dst)
    return replace(state, pawns=pawns, current_player=1 - state.current_player)
