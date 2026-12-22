# Evaluation function and experiments

Draft of the "Evaluation & Empirical Benchmarks" section of the report.

## Easy AI

`ai/baselines.py` has two baselines. **Random** picks uniformly among all legal moves. **Greedy** tries every legal move and keeps the one that leaves the largest gap between the opponent's shortest path and its own, breaking ties at random. "Easy" in the results is Greedy, the stronger of the two, so Easy vs Hard and Hard vs Greedy are the same matchup played on different openings.

## Evaluation function

For the player at the root of the search:

```text
score = ( 1.0 * (opponent path - own path) + 1.5 * (own walls left - opponent walls left) ) / board_size
```

A path is the length of the shortest route to the goal row around the walls, found by breadth-first search. It ignores the other pawn. A won position scores +10,000 and a lost one -10,000. The search then adjusts this by the depth remaining, so it prefers quick wins and slow losses.

Both terms are divided by `board_size`. A spare wall is therefore worth 1.5 steps on every board, from 5 by 5 to 11 by 11.

### Choosing the wall weight

Medium (depth 3) played 40 games against Greedy at each weight, on a 9 by 9 board. These games used different random openings from the final series.

| Wall weight | 0.2 | 0.5 | 0.9 | 1.5 | 1.8 | 2.3 | 3.2 |
|---|---|---|---|---|---|---|---|
| Medium wins out of 40 | 24 | 28 | 30 | 36 | 36 | 33 | 23 |

With a low weight the AI spends walls for small gains and has none left later. With a very high weight it hardly uses them. We chose 1.5.

## Match series

Each pairing played 50 games on a 9 by 9 board with 10 walls each. Medium searches to depth 3. Hard has 2 seconds per move.

Medium and Hard are deterministic, so repeated games from the starting position would be almost identical. Each pair of games therefore starts with the same four random legal moves, and the two AIs swap sides for the second game.

| Pairing (A vs B) | A wins | B wins | A win rate | 95% CI | Target |
|---|---|---|---|---|---|
| Easy vs Medium | 7 | 43 | 14% | 7% to 26% | |
| Easy vs Hard | 1 | 49 | 2% | 0% to 10% | |
| Medium vs Hard | 11 | 39 | 22% | 13% to 35% | |
| Hard vs Random | 50 | 0 | 100% | 93% to 100% | at least 90%, met |
| Hard vs Greedy | 49 | 1 | 98% | 90% to 100% | at least 70%, met |

There were no draws. The intervals are 95% Wilson intervals. They treat games as independent, although paired games share an opening.

![Win rates](../experiments/results/match_win_rates.png)

## Search benchmarks

Measured on eight positions reached by 0 to 14 random moves. Both runs use the same candidate moves in the same order, so only pruning differs. The scores were identical in every case.

| Depth | Nodes without pruning | Nodes with alpha-beta | Reduction |
|---|---|---|---|
| 1 | 159 | 159 | 0% |
| 2 | 1,171 | 363 | 69.0% |
| 3 | 7,840 | 1,466 | 81.3% |

| Time limit | 0.5 s | 1 s | 2 s |
|---|---|---|---|
| Mean depth completed by Hard | 3.00 | 3.38 | 4.50 |

![Nodes with and without pruning](../experiments/results/benchmark_pruning.png)

![Depth reached by Hard](../experiments/results/benchmark_deepening.png)

## Limitations

- The search considers every pawn move but only the most promising walls: up to 16 at the root and 4 deeper down. It can miss a good wall outside that set.
- Hard's strength depends on the computer, because its limit is wall-clock time. Six games ran at once during the series.
- The series and depth benchmark stopped each search 0.05 s before the limit. One move still took 2.05 s, so the margin was then raised to 0.15 s. The series was not replayed with the new margin.
- The weight was tuned only on the 9 by 9 board.
