```markdown
# Quoridor Classical AI

Two-player Quoridor on a square board. Each player moves a pawn or places a wall. The first pawn to reach the opposite side wins.

This repository holds a full rules engine, four classical computer opponents, a Pygame window, match experiments, and a test suite.

- **Source code:** https://github.com/mennatarik/quoridor-classical-ai
- **Demo video:** https://drive.google.com/drive/folders/1dFcS5J6gywhiBMIqbi_bmvVcKkpbtE1t?usp=sharing
- **Evaluation notes:** [docs/evaluation_and_experiments.md](docs/evaluation_and_experiments.md)
- **Final report:** `report.pdf`

## What this project includes

- A rules engine that enforces pawn steps, jumps, walls, and path checks.
- Undo and redo for one move, or for a move and the reply together.
- Four computer opponents: Random, Easy (greedy), Medium (minimax), and Hard (alpha-beta with iterative deepening).
- Candidate wall filtering and move ordering in `ai/ordering.py` (with iterative-deepening best-move caching).
- A Pygame window for human vs human and human vs AI.
- Batch matches, search benchmarks, and charts of the results.
- 90 tests that cover the engine, the search, the evaluator, and the match runner.

## Status

| Part | Status |
| --- | --- |
| `engine/` | Complete. Full Quoridor rules, pathfinding, undo/redo. |
| `ai/` | Search, evaluation, move ordering, baselines, and engine adapter. |
| `ui/` | Pygame menu, board, highlights, undo/redo, and game-over overlay. |
| `main.py` | Program entry. Opens the window. |
| `experiments/` | Match series, search benchmarks, and charts. |
| `tests/` | 90 tests, all passing. |
| Report & links | `report.pdf` and demo video linked above; add screenshots/GIFs to the repo if desired. |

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

## Architecture

`main.py` is the hub. It reads clicks from the window, asks the rules whether a move is legal, stores played moves in history, and asks the AI for a reply.

The engine is the source of truth for a position. The rules ask the pathfinder whether a wall still leaves a way through. Search talks to the engine through `ai/engine_adapter.py`, which converts between engine move objects and the tuples the search uses.

```mermaid
flowchart TB
  main[main.py]

  subgraph ui["ui/"]
    screens[screens]
    controls[controls]
    renderer[renderer]
  end

  subgraph ai["ai/"]
    adapter[engine_adapter]
    baselines[baselines]
    search[search]
    ordering[ordering]
    evaluator[evaluator]
  end

  subgraph engine["engine/"]
    history[history]
    rules[rules]
    path[pathfinder]
    state[GameState]
  end

  subgraph experiments["experiments/"]
    matches[run_matches]
    bench[benchmark_search]
    plots[plots]
  end

  main --> screens
  main --> controls
  main --> renderer
  main --> history
  main --> rules
  main --> baselines
  main --> search
  main --> adapter
  search --> adapter
  search --> ordering
  search --> evaluator
  baselines --> evaluator
  adapter --> rules
  history --> rules
  rules --> path
  rules --> state
  path --> state
  evaluator --> path
  matches --> adapter
  matches --> baselines
  matches --> rules
  bench --> adapter
  plots --> matches

```

`apply_action` returns a new `GameState`. The state you passed in does not change. That lets a search try a move and keep the parent position.

### Play loop

```mermaid
sequenceDiagram
  participant Window
  participant Main
  participant History
  participant Rules
  participant AI

  Window->>Main: click or key
  Main->>Rules: legal_actions / apply_action
  Main->>History: do(state, move)
  alt human vs AI and it is the AI turn
    Main->>AI: choose a move
    AI->>Rules: search legal moves
    Main->>History: do(state, AI move)
  end
  Main->>Window: redraw board and HUD

```

### Search pipeline

Medium AI looks a fixed number of plies ahead. Hard AI repeats that search at deeper depths until a time budget runs out.

```mermaid
flowchart LR
  pos[Position]
  adapter[Engine adapter]
  moves[Legal moves]
  cap[Keep best walls]
  order[Move ordering]
  ab[Alpha-beta]
  eval[Evaluate]
  pick[Best move]

  pos --> adapter
  adapter --> moves
  moves --> cap
  cap --> order
  order --> ab
  ab --> eval
  eval --> pick

```

The search keeps every pawn move. It keeps only the most promising walls: up to 16 at the root and 4 deeper down.

## Layout

```text
quoridor-classical-ai/
├── main.py                         # window entry: menu, play loop, AI turns
├── requirements.txt
├── README.md
├── report.pdf
├── docs/
│   └── evaluation_and_experiments.md
├── engine/
│   ├── state.py                    # board size, pawns, walls, turn, winner
│   ├── rules.py                    # legal pawn moves, jumps, and walls
│   ├── pathfinder.py               # breadth-first search and A*
│   └── history.py                  # undo and redo
├── ai/
│   ├── baselines.py                # Easy: random and greedy shortest-path
│   ├── evaluator.py                # evaluation function and its weights
│   ├── ordering.py                 # which moves to search, and in what order
│   ├── search.py                   # Medium (minimax) and Hard (alpha-beta)
│   └── engine_adapter.py           # plays Medium and Hard with engine moves
├── ui/
│   ├── screens.py                  # menu and game-over overlay
│   ├── controls.py                 # layout, buttons, mouse and keyboard
│   └── renderer.py                 # board, pawns, walls, and HUD
├── experiments/
│   ├── run_matches.py              # AI vs AI series
│   ├── benchmark_search.py         # pruning and iterative deepening
│   ├── plots.py                    # charts and markdown tables
│   └── results/                    # saved CSVs, charts, and tables
└── tests/
    ├── test_state.py
    ├── test_rules.py
    ├── test_pathfinder.py
    ├── test_history.py
    ├── test_ai.py
    ├── test_evaluator_and_baselines.py
    └── test_experiments.py

```

## Setup

Use Python 3.11.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

```

On Windows, activate the virtual environment with `.venv\Scripts\activate`.

`requirements.txt` lists:

| Package | Used for |
| --- | --- |
| `pygame` | The window |
| `pytest` | Tests |
| `matplotlib` | Match and benchmark charts |
| `numpy` | Listed for later work; no source file imports it yet |

The project is a flat layout. Run commands from the repository root, and put that root on `PYTHONPATH` so Python can find `engine`, `ai`, `ui`, and `experiments`:

```bash
export PYTHONPATH=.

```

On Windows PowerShell:

```powershell
$env:PYTHONPATH = "."

```

## Play

```bash
PYTHONPATH=. python main.py

```

The menu lets you choose:

* Human vs Human, or Human vs AI
* AI level: Easy (Random), Easy (Greedy), Medium (Minimax), or Hard (Alpha-Beta)
* Which side you play: Player 0 at the top, or Player 1 at the bottom
* Board size: 5, 7, 9, or 11
* Walls per player: 0 to 15

Press Enter or click **Start Match**.

### In a match

* Click a highlighted square to move the pawn.
* Hover a groove between squares to preview a wall. A green ghost is legal. A red ghost is not.
* Right-click or press Tab to rotate the wall.
* Press `M` for move mode, `H` for a horizontal wall, `V` for a vertical wall.
* Undo with Ctrl+Z (Cmd+Z on macOS). Redo with Ctrl+Shift+Z or Ctrl+Y.
* Press `R` to reset the match. Press Escape to return to the menu.

Against the computer, undo takes back your move and the reply together. After a game ends, you can play again or return to the menu.

## Tests

```bash
PYTHONPATH=. pytest

```

The tests cover:

* Starting positions, board sizes, and wall budgets
* Blocked steps, jumps, and diagonal steps
* Walls that overlap, cross, or seal a goal
* Undo and redo of one and two plies
* Breadth-first search and A*
* Minimax, alpha-beta, move ordering, and the Hard time budget
* Evaluation, greedy and random play, and match series

## Using the engine

```python
from engine import GameState, PawnMove, apply_action, legal_actions

state = GameState()  # 9 by 9, 10 walls each, player 0 to move
opening = legal_actions(state)
state = apply_action(state, PawnMove(0, (0, 4), (1, 4)))

```

`legal_actions` returns pawn moves and wall moves for the player about to move. After a winner is set, it returns an empty tuple. `apply_action` raises `ValueError` for an illegal move.

A pawn move is `PawnMove(player, src, dst)`. A wall move is `WallMove(player, orientation, row, col)`, with orientation `"H"` or `"V"`.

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

### Pathfinding

```python
from engine.pathfinder import astar_path, path_exists, shortest_path

path = shortest_path(state, player=0)   # BFS to any square on the goal row
same = astar_path(state, player=0)      # A* with remaining rows as the heuristic
ok = path_exists(state, player=0)

```

Both searches ignore the opponent pawn. A pawn can be jumped, so only walls remove edges.

## Computer opponents

Each of these functions takes a `GameState` and returns a move that `apply_action` accepts.

```python
from ai.baselines import choose_greedy_move, choose_random_move
from ai.engine_adapter import hard_move, medium_move
from engine import GameState, apply_action

state = GameState()
state = apply_action(state, choose_random_move(state))  # Random
state = apply_action(state, choose_greedy_move(state))  # Easy
state = apply_action(state, medium_move(state))         # Medium: minimax, depth 3
state = apply_action(state, hard_move(state))           # Hard: up to 2 seconds

```

| Name | Function | How it chooses |
| --- | --- | --- |
| Random | `choose_random_move` | Uniform random legal move |
| Easy / Greedy | `choose_greedy_move` | One-ply look at shortest-path distances |
| Medium | `medium_move` | Fixed-depth minimax, depth at least 3 (default 3) |
| Hard | `hard_move` | Iterative deepening with alpha-beta, default 2.0 seconds |

Hard search keeps the best move from the last fully finished depth. A safety margin of 0.15 seconds is subtracted from the time limit so the search can stop cleanly. `hard_search` returns the same search with statistics: depth reached, node count, elapsed time, and whether it timed out.

The search uses tuples such as `("move", (row, col))` and `("wall", "h", (row, col))`. `engine_adapter` converts those to `PawnMove` and `WallMove`. Prefer `medium_move` and `hard_move` unless you are working inside the search itself.

### Evaluation

`ai.evaluator.evaluate` scores a position from one player's point of view:

```text
score = ( 1.0 * (opponent path - own path) + 1.5 * (own walls left - opponent walls left) ) / board_size

```

A win scores `+10000`. A loss scores `-10000`. Distances come from a wall-aware breadth-first search that ignores the other pawn. Both terms are divided by `board_size`, so a spare wall is worth 1.5 steps on every board.

The wall weight was tuned on a 9 by 9 board (and a `5×5` weight-flip example from `0.2` to `1.5`/`3.2` is included). Details are in [docs/evaluation_and_experiments.md](https://www.google.com/search?q=docs/evaluation_and_experiments.md).

### Move ordering

The search tries stronger moves first so alpha-beta can cut more branches:

* An immediate winning step comes first.
* Pawn moves that get closer to the goal come before sideways or backward steps.
* Jumps get a small bonus.
* Walls that lengthen the opponent's path are kept (up to 16 at the root and 4 deeper down). Remaining wall slots go to walls near the opponent.
* A cache keeps the previous iteration's best move near the front during iterative deepening.

## Experiments

Run these from the repository root:

```bash
PYTHONPATH=. python -m experiments.run_matches          # 50 games per pairing, about 40 minutes
PYTHONPATH=. python -m experiments.run_matches --games 4
PYTHONPATH=. python -m experiments.benchmark_search     # pruning and depth, about 1 minute
PYTHONPATH=. python -m experiments.plots                # charts and tables from the saved results

```

### Match series

| Flag | Default | Meaning |
| --- | --- | --- |
| `--games` | 50 | Games per pairing. Must be even. |
| `--board-size` | 9 | Board size |
| `--walls` | 10 | Walls per player |
| `--max-plies` | 300 | Draw if nobody has won by then |
| `--hard-time` | 2.0 | Seconds per Hard move |
| `--opening-plies` | 4 | Random opening moves shared by a pair of games |
| `--seed` | 0 | Random seed |
| `--workers` | about one third of CPU cores | Games played at once |
| `--out` | `experiments/results` | Folder for the CSV files |

The runner plays these pairings, and it swaps who moves first every game:

* Easy vs Medium
* Easy vs Hard
* Medium vs Hard
* Hard vs Random
* Hard vs Greedy

Easy is the greedy baseline. Draws count as half a win. Medium and Hard are deterministic, so each pair of games starts with the same four random legal moves, and the two AIs swap sides for the second game.

The project brief sets two strength targets: Hard should beat Random at least 90% of the time, and Greedy at least 70% of the time.

Results already saved on a 9 by 9 board with 10 walls each, 50 games per pairing:

| Pairing | Result | Target |
| --- | --- | --- |
| Easy vs Medium | 7 - 43 |  |
| Easy vs Hard | 1 - 49 |  |
| Medium vs Hard | 11 - 39 |  |
| Hard vs Random | 50 - 0 | at least 90%, met |
| Hard vs Greedy | 49 - 1 | at least 70%, met |

### Search benchmarks

`benchmark_search` measures two things on 20 positions reached by random play on a 9 by 9 board:

* Nodes visited with and without alpha-beta pruning (`235 / 1,547 / 9,518` without pruning vs. `235 / 530 / 1,925` with pruning at depths 1–3; **65.7%** reduction at depth 2 and **79.8%** at depth 3, with identical scores)
* Depth Hard finishes at 0.5 s, 1 s, and 2 s (mean depths **7.5**, **8.9**, and **10.2** plies; minimum **3** at 2 s)

On the same 20 positions at depth 3 with alpha-beta enabled, disabling move ordering and candidate wall filtering (`use_ordering=False`) explored **109,353** nodes versus **1,925** with `use_ordering=True` (**98.2%** reduction, ~56.8× fewer nodes; reflects combined wall filtering and ordering).

`plots` writes:

* `experiments/results/match_win_rates.png`
* `experiments/results/match_summary.md`
* `experiments/results/benchmark_pruning.png`
* `experiments/results/benchmark_deepening.png`

The method, tuning, surprises, and limits are in [docs/evaluation_and_experiments.md](https://www.google.com/search?q=docs/evaluation_and_experiments.md).

## Public APIs

### Engine

```python
from engine import (
    GameState,
    HistoryManager,
    PawnMove,
    WallMove,
    apply_action,
    legal_actions,
)

```

### AI

```python
from ai.baselines import choose_greedy_move, choose_random_move
from ai.engine_adapter import hard_move, hard_search, medium_move
from ai.evaluator import evaluate, shortest_path_length
from ai.search import SearchResult, choose_hard_move, choose_medium_move

```

### Window

```python
from ui import GameConfig, GameRenderer, MenuScreen

```

```

```
