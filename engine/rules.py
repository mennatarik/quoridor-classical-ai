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
            moves.extend(_jump_landings(state, player, src, opponent, row_delta, col_delta))
            continue
        moves.append(PawnMove(player, src, nxt))
    return tuple(moves)


def _jump_landings(
    state: GameState,
    player: int,
    src: tuple[int, int],
    opponent: tuple[int, int],
    row_delta: int,
    col_delta: int,
) -> tuple[PawnMove, ...]:
    straight = (opponent[0] + row_delta, opponent[1] + col_delta)
    straight_open = state.on_board(straight[0], straight[1]) and not step_blocked(
        state, opponent, straight
    )
    # Diagonal steps are only legal when the straight jump is blocked by a wall or the edge of the board.
    if straight_open:
        return (PawnMove(player, src, straight),)
    if row_delta != 0:
        sides = ((opponent[0], opponent[1] - 1), (opponent[0], opponent[1] + 1))
    else:
        sides = ((opponent[0] - 1, opponent[1]), (opponent[0] + 1, opponent[1]))
    landings = []
    for side in sides:
        if state.on_board(side[0], side[1]) and not step_blocked(state, opponent, side):
            landings.append(PawnMove(player, src, side))
    return tuple(landings)


def apply_action(state: GameState, action: PawnMove) -> GameState:
    if not isinstance(action, PawnMove):
        raise TypeError("unsupported action")
    if state.winner is not None:
        raise ValueError("game is over")
    if action.player != state.current_player:
        raise ValueError("it is not this player's turn")
    if action not in legal_actions(state):
        raise ValueError("illegal pawn move")
    if action.player == 0:
        pawns = (action.dst, state.pawns[1])
    else:
        pawns = (state.pawns[0], action.dst)
    winner = action.player if action.dst[0] == state.goal_row(action.player) else None
    next_player = state.current_player if winner is not None else 1 - state.current_player
    return replace(state, pawns=pawns, current_player=next_player, winner=winner)
