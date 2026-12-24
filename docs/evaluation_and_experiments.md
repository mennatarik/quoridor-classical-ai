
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
| --- | --- | --- | --- | --- | --- | --- | --- |
| Medium wins out of 40 | 24 | 28 | 30 | 36 | 36 | 33 | 23 |

With a low weight the AI spends walls for small gains and has none left later. With a very high weight it hardly uses them. We chose 1.5.

To illustrate how the wall weight changes a decision in practice, on a 5 by 5 board with `pawns=((1, 2), (3, 2))`, `walls=(2, 2)`, and Player 0 to move, Medium (depth 3) switches from placing a wall to advancing its pawn:

| Wall weight | Chosen move | Reported score |
| --- | --- | --- |
| 0.2 | `('wall', 'h', (0, 2))` | 0.20 |
| 1.5 | `('move', (2, 2))` | 0.00 |
| 3.2 | `('move', (2, 2))` | 0.00 |

## Match series

Each pairing played 50 games on a 9 by 9 board with 10 walls each. Medium searches to depth 3. Hard has 2 seconds per move.

Medium and Hard are deterministic, so repeated games from the starting position would be almost identical. Each pair of games therefore starts with the same four random legal moves, and the two AIs swap sides for the second game.

| Pairing (A vs B) | A wins | B wins | A win rate | 95% CI | Target |
| --- | --- | --- | --- | --- | --- |
| Easy vs Medium | 7 | 43 | 14% | 7% to 26% |  |
| Easy vs Hard | 1 | 49 | 2% | 0% to 10% |  |
| Medium vs Hard | 11 | 39 | 22% | 13% to 35% |  |
| Hard vs Random | 50 | 0 | 100% | 93% to 100% | at least 90%, met |
| Hard vs Greedy | 49 | 1 | 98% | 90% to 100% | at least 70%, met |

There were no draws. The intervals are 95% Wilson intervals. They treat games as independent, although paired games share an opening.

## Search benchmarks

Measured on 20 positions reached by random play on a 9 by 9 board. Both runs use the same candidate moves in the same order, so only pruning differs. The scores were identical in every case.

| Depth | Nodes without pruning | Nodes with alpha-beta | Reduction |
| --- | --- | --- | --- |
| 1 | 235 | 235 | 0.0% |
| 2 | 1,547 | 530 | 65.7% |
| 3 | 9,518 | 1,925 | 79.8% |

On the same 20 positions at depth 3 with alpha-beta pruning enabled, disabling move ordering and candidate wall filtering (`use_ordering=False`) explored 109,353 total nodes versus 1,925 with `use_ordering=True`—a 98.2% reduction (56.8x fewer nodes), reflecting the combined effect of wall filtering and ordering.

| Time limit | 0.5 s | 1 s | 2 s |
| --- | --- | --- | --- |
| Mean depth completed by Hard | 7.5 | 8.9 | 10.2 |

Across the 20 positions, Hard's minimum completed depth at 2 s was 3.

## Surprises and Discussion

* **Deeper late-game searches:** Moving from 8 to 20 random positions lifted Hard's mean 2 s depth from 4.5 to 10.2 plies and cut mean depth-3 unpruned nodes from 980 to 476, as fewer walls and shorter endgames speed up search.
* **Ordering beat pruning:** At depth 3 across 20 positions, pruning alone cut nodes by 79.8% (9,518 -> 1,925), whereas ordering plus wall filtering versus unordered alpha-beta cut 98.2% (109,353 -> 1,925).
* **Greedy upsets:** Hard's 49-1 record (and Medium's 43-7) shows wall caps can still miss a key defense or race shift.

## Limitations

* The search considers every pawn move but only the most promising walls: up to 16 at the root and 4 deeper down. It can miss a good wall outside that set.
* Hard's strength depends on the computer, because its limit is wall-clock time. Six games ran at once during the series.
* The series and depth benchmark stopped each search 0.05 s before the limit. One move still took 2.05 s, so the margin was then raised to 0.15 s. The series was not replayed with the new margin.
* The weight was tuned only on the 9 by 9 board.
