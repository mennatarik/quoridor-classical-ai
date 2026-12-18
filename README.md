# Quoridor

Two-player Quoridor on a square board. Each player moves a pawn or places a wall. The first pawn to reach the opposite side wins.

The engine in this repository enforces the rules, checks that a wall never seals a goal, and can undo the last move. A window, computer opponents, and match experiments are not built yet. There is no demo video yet.

## Rules

- The board is an odd size from 5 to 11. The default is 9 by 9.
- Each player starts with the same number of walls, from 0 to 15. The default is 10.
- On your turn, move your pawn one square or place one wall.
- A pawn steps up, down, left, or right. It cannot cross a wall or land on the other pawn.
- If the pawns stand next to each other with no wall between them, you may jump straight over the other pawn.
- If a wall or the edge of the board blocks that straight jump, you may step diagonally to either side of the other pawn. Those side steps are not offered while the straight jump is open.
- A wall covers two edges. Walls cannot overlap, cross, or leave the board, and a placed wall stays where it is.
- A wall is legal only when both players still have a path to their own goal. The path search ignores pawns, because a pawn can be jumped.
- The game stops when a pawn reaches its goal row. No further move is legal.

## Board

Rows and columns are numbered from 0. Column 0 is the left side.

Player 0 starts on row 0, in the center column `board_size // 2`, and must reach the last row. Player 1 starts on the last row, in that same column, and must reach row 0.

```text
column     0    1    2    3    4

row 0      .    .    .    .   P0     player 0 starts, player 1 finishes
row 1      .    .    .    .    .
row 2      .    .    .    .    .
row 3      .    .    .    .    .
row 4      .    .    .    .   P1     player 1 starts, player 0 finishes
```

The picture above is a 5 by 5 board. On a 9 by 9 board the center column is 4, so the pawns start at `(0, 4)` and `(8, 4)`.

A horizontal wall `(r, c)` lies between row `r` and row `r + 1` and covers columns `c` and `c + 1`. A vertical wall `(r, c)` lies between column `c` and column `c + 1` and covers rows `r` and `r + 1`. Wall anchors run from `0` through `board_size - 2`.

```text
(r, c) ---- horizontal wall ---- (r, c+1)
   |                               |
   | vertical                      |
   | wall                          |
(r+1, c)                       (r+1, c+1)
```

## Setup

Use Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

On Windows, activate the virtual environment with `.venv\Scripts\activate`.

`requirements.txt` installs Pygame, pytest, NumPy, and Matplotlib. The tests need pytest. The other packages are for the window and the experiments that are still to come.

## Layout

```text
quoridor-classical-ai/
├── main.py                 # future program entry
├── engine/
│   ├── state.py            # board size, pawns, walls, turn, winner
│   ├── rules.py            # legal pawn moves, jumps, and walls
│   ├── pathfinder.py       # breadth-first search and A*
│   └── history.py          # undo and redo
├── ai/                     # opponents, evaluation, and search
├── ui/                     # drawing, input, and screens
├── experiments/            # match series, timings, and charts
└── tests/
```

`engine/` is implemented. `ai/`, `ui/`, `experiments/`, and `main.py` are present so the rest of the game has a place to land. They do not play a game yet.

## How the pieces fit

Search and the window both talk to the rules. The rules ask the pathfinder whether a wall still leaves a way through. Undo sits beside the rules and stores the moves that were actually played, so a search does not have to carry a history stack.

```mermaid
flowchart LR
  ui[Window]
  ai[Search]
  history[History]
  rules[Rules]
  path[Pathfinder]
  state[GameState]

  ui --> history
  ui --> rules
  ai --> rules
  history --> rules
  rules --> path
  rules --> state
  path --> state
```

`apply_action` returns a new `GameState`. The state you passed in does not change. That lets a search try a move and keep the parent position.

## Using the engine

```python
from engine import GameState, PawnMove, apply_action, legal_actions

state = GameState()  # 9 by 9, 10 walls each, player 0 to move
opening = legal_actions(state)
state = apply_action(state, PawnMove(0, (0, 4), (1, 4)))
```

`legal_actions` returns pawn moves and wall moves for the player about to move. After a winner is set, it returns an empty tuple. `apply_action` raises `ValueError` for an illegal move.

`HistoryManager` plays a move and remembers it. `undo(state, plies=1)` takes back the last move. Pass `plies=2` to take back a move and the reply together, which is what a human-versus-computer turn needs. `redo` puts those moves back. If the stack does not hold enough moves, the position stays as it is. A new move clears the moves that were waiting to be redone.

```python
from engine import HistoryManager, WallMove

history = HistoryManager()
state = history.do(GameState(), PawnMove(0, (0, 4), (1, 4)))
state = history.do(state, WallMove(1, "H", 4, 3))

state = history.undo(state, plies=1)   # wall comes off, player 1 to move
state = history.redo(state, plies=1)   # wall returns
state = history.undo(state, plies=2)   # both moves come off
history.clear()
```

A smaller board is the same object with different numbers:

```python
state = GameState(board_size=5, walls_per_player=3)
```

Allowed board sizes are 5, 7, 9, and 11. `board_size=9` and `walls_per_player=10` are the defaults.

## Tests

```bash
pytest
```

The tests cover starting positions, blocked steps, jumps, walls that overlap or cross, walls that seal a goal, and undo/redo of one and two plies.

## Still to come

- The Pygame window: board, highlights, turn, walls remaining, and reset.
- Choosing a computer opponent and playing against it.
- Easy, medium, and hard search, plus the experiments and charts.
- Screenshots.
- A demo video.

Those are not in the repository yet, so this file does not link to them.
