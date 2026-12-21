"""Legal moves and the state that results from playing one."""

from dataclasses import dataclass, replace

from .pathfinder import path_exists, shortest_path, step_blocked
from .state import GameState


@dataclass(frozen=True)
class PawnMove:
    player: int
    src: tuple[int, int]
    dst: tuple[int, int]


@dataclass(frozen=True)
class WallMove:
    player: int
    orientation: str
    row: int
    col: int


_ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
_Action = PawnMove | WallMove


def legal_actions(state: GameState) -> tuple[_Action, ...]:
    if state.winner is not None:
        return ()
    return (*_pawn_moves(state), *_wall_moves(state))


def _pawn_moves(state: GameState) -> tuple[PawnMove, ...]:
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


def _wall_moves(state: GameState) -> tuple[WallMove, ...]:
    player = state.current_player
    if state.walls_left[player] <= 0:
        return ()
    routes = (shortest_path(state, 0), shortest_path(state, 1))
    if routes[0] is None or routes[1] is None:
        return ()
    path_edges = (_path_edges(routes[0]), _path_edges(routes[1]))
    limit = state.board_size - 1
    moves = []
    for row in range(limit):
        for col in range(limit):
            for orientation in ("H", "V"):
                move = WallMove(player, orientation, row, col)
                if _wall_fits(state, move) and _wall_keeps_paths(state, move, path_edges):
                    moves.append(move)
    return tuple(moves)


def _wall_fits(state: GameState, action: WallMove) -> bool:
    limit = state.board_size - 1
    if action.orientation not in ("H", "V"):
        return False
    if not (0 <= action.row < limit and 0 <= action.col < limit):
        return False
    if action.orientation == "H":
        if (action.row, action.col) in state.horizontal_walls:
            return False
        if (action.row, action.col - 1) in state.horizontal_walls:
            return False
        if (action.row, action.col + 1) in state.horizontal_walls:
            return False
        if (action.row, action.col) in state.vertical_walls:
            return False
        return True
    if (action.row, action.col) in state.vertical_walls:
        return False
    if (action.row - 1, action.col) in state.vertical_walls:
        return False
    if (action.row + 1, action.col) in state.vertical_walls:
        return False
    if (action.row, action.col) in state.horizontal_walls:
        return False
    return True


def _path_edges(
    path: tuple[tuple[int, int], ...],
) -> set[frozenset[tuple[int, int]]]:
    return {frozenset((path[i], path[i + 1])) for i in range(len(path) - 1)}


def _wall_edges(action: WallMove) -> tuple[frozenset[tuple[int, int]], frozenset[tuple[int, int]]]:
    row, col = action.row, action.col
    if action.orientation == "H":
        return (
            frozenset(((row, col), (row + 1, col))),
            frozenset(((row, col + 1), (row + 1, col + 1))),
        )
    return (
        frozenset(((row, col), (row, col + 1))),
        frozenset(((row + 1, col), (row + 1, col + 1))),
    )


def _blocks_path(action: WallMove, edges: set[frozenset[tuple[int, int]]]) -> bool:
    first, second = _wall_edges(action)
    return first in edges or second in edges


def _wall_keeps_paths(
    state: GameState,
    action: WallMove,
    path_edges: tuple[set[frozenset[tuple[int, int]]], set[frozenset[tuple[int, int]]]],
) -> bool:
    cuts = (
        _blocks_path(action, path_edges[0]),
        _blocks_path(action, path_edges[1]),
    )
    # A wall that leaves a player's current shortest path intact cannot seal that player.
    if not cuts[0] and not cuts[1]:
        return True
    candidate = _place_wall(state, action)
    if cuts[0] and not path_exists(candidate, 0):
        return False
    if cuts[1] and not path_exists(candidate, 1):
        return False
    return True


def _keeps_both_paths(state: GameState, action: WallMove) -> bool:
    candidate = _place_wall(state, action)
    return path_exists(candidate, 0) and path_exists(candidate, 1)


def _place_wall(state: GameState, action: WallMove) -> GameState:
    anchor = (action.row, action.col)
    if action.orientation == "H":
        return replace(state, horizontal_walls=state.horizontal_walls | {anchor})
    return replace(state, vertical_walls=state.vertical_walls | {anchor})


def apply_action(state: GameState, action: _Action) -> GameState:
    if not isinstance(action, (PawnMove, WallMove)):
        raise TypeError("unsupported action")
    if state.winner is not None:
        raise ValueError("game is over")
    if action.player != state.current_player:
        raise ValueError("it is not this player's turn")
    if action not in legal_actions(state):
        raise ValueError("illegal move")
    if isinstance(action, WallMove):
        remaining = list(state.walls_left)
        remaining[action.player] -= 1
        placed = _place_wall(state, action)
        return replace(
            placed,
            walls_left=(remaining[0], remaining[1]),
            current_player=1 - state.current_player,
        )
    if action.player == 0:
        pawns = (action.dst, state.pawns[1])
    else:
        pawns = (state.pawns[0], action.dst)
    winner = action.player if action.dst[0] == state.goal_row(action.player) else None
    next_player = state.current_player if winner is not None else 1 - state.current_player
    return replace(state, pawns=pawns, current_player=next_player, winner=winner)
