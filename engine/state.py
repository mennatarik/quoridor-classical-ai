"""Parameterized board: size, pawns, walls, turn, and winner."""

from dataclasses import dataclass, field

BOARD_SIZES = (5, 7, 9, 11)
MIN_WALLS_PER_PLAYER = 0
MAX_WALLS_PER_PLAYER = 15


def _as_int(value: object, label: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{label} must be an int")
    return value


def _position(board_size: int, pos: object, label: str) -> tuple[int, int]:
    if not isinstance(pos, tuple) or len(pos) != 2:
        raise ValueError(f"{label} must be a row, column pair")
    row = _as_int(pos[0], f"{label} row")
    col = _as_int(pos[1], f"{label} column")
    if not (0 <= row < board_size and 0 <= col < board_size):
        raise ValueError(f"{label} is off the board")
    return row, col


def _wall_anchors(board_size: int, walls: object, label: str) -> frozenset[tuple[int, int]]:
    if not isinstance(walls, (set, frozenset)):
        raise ValueError(f"{label} must be a set of anchors")
    limit = board_size - 1
    cleaned: list[tuple[int, int]] = []
    for wall in walls:
        if not isinstance(wall, tuple) or len(wall) != 2:
            raise ValueError(f"{label} anchors must be row, column pairs")
        row = _as_int(wall[0], label)
        col = _as_int(wall[1], label)
        if not (0 <= row < limit and 0 <= col < limit):
            raise ValueError(f"{label} anchor is off the wall grid")
        cleaned.append((row, col))
    return frozenset(cleaned)


@dataclass(frozen=True)
class GameState:
    """One position in a two-player game.

    Player 0 starts on row 0 and must reach the last row.
    Player 1 starts on the last row and must reach row 0.
    Omitted pawns and wall counts start a new game.
    """

    board_size: int = 9
    walls_per_player: int = 10
    pawns: tuple[tuple[int, int], tuple[int, int]] | None = None
    walls_left: tuple[int, int] | None = None
    horizontal_walls: frozenset[tuple[int, int]] = field(default_factory=frozenset)
    vertical_walls: frozenset[tuple[int, int]] = field(default_factory=frozenset)
    current_player: int = 0
    winner: int | None = None

    def __post_init__(self) -> None:
        board_size = _as_int(self.board_size, "board_size")
        walls_per_player = _as_int(self.walls_per_player, "walls_per_player")
        if board_size not in BOARD_SIZES:
            raise ValueError(f"board_size must be one of {BOARD_SIZES}")
        if not MIN_WALLS_PER_PLAYER <= walls_per_player <= MAX_WALLS_PER_PLAYER:
            raise ValueError(
                "walls_per_player must be between "
                f"{MIN_WALLS_PER_PLAYER} and {MAX_WALLS_PER_PLAYER}"
            )

        if self.pawns is None:
            middle = board_size // 2
            pawns = ((0, middle), (board_size - 1, middle))
        else:
            if not isinstance(self.pawns, tuple) or len(self.pawns) != 2:
                raise ValueError("pawns must contain two positions")
            first = _position(board_size, self.pawns[0], "first pawn")
            second = _position(board_size, self.pawns[1], "second pawn")
            if first == second:
                raise ValueError("pawns cannot share a square")
            pawns = (first, second)
        object.__setattr__(self, "pawns", pawns)

        if self.walls_left is None:
            walls_left = (walls_per_player, walls_per_player)
        else:
            if not isinstance(self.walls_left, tuple) or len(self.walls_left) != 2:
                raise ValueError("walls_left must contain two counts")
            walls_left = (
                _as_int(self.walls_left[0], "walls_left"),
                _as_int(self.walls_left[1], "walls_left"),
            )
            for count in walls_left:
                if not 0 <= count <= walls_per_player:
                    raise ValueError("walls_left cannot exceed walls_per_player")
        object.__setattr__(self, "walls_left", walls_left)

        object.__setattr__(
            self,
            "horizontal_walls",
            _wall_anchors(board_size, self.horizontal_walls, "horizontal_walls"),
        )
        object.__setattr__(
            self,
            "vertical_walls",
            _wall_anchors(board_size, self.vertical_walls, "vertical_walls"),
        )

        if self.current_player not in (0, 1):
            raise ValueError("current_player must be 0 or 1")
        if self.winner not in (None, 0, 1):
            raise ValueError("winner must be 0, 1, or None")

    def goal_row(self, player: int) -> int:
        if player == 0:
            return self.board_size - 1
        if player == 1:
            return 0
        raise ValueError("player must be 0 or 1")

    def on_board(self, row: int, col: int) -> bool:
        return 0 <= row < self.board_size and 0 <= col < self.board_size
