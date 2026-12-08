# knapsack-blitz-fastest-solver

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/vickyair1/knapsack-blitz-fastest-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/vickyair1/knapsack-blitz-fastest-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver in pure Python 3.13 (standard library only), built for
make.fun's "0/1 Knapsack Blitz: Fastest Solver Wins" bounty. Every answer is the
exact optimum; entries that pass all hidden cases are ranked by CPU time.

## How it works

The program reads the batch from `/input/<id>.in` (first line `T`, then per case
`N W` followed by `N` weight/value lines) and writes one maximum-value line per
case to `/output/<id>.out`. Per case it picks the cheapest exact method for the
instance's shape:

- **All-fit shortcut** — if the usable items' total weight fits, the answer is
  their total value.
- **Branch-and-bound with core reduction** — density order, fractional (LP)
  bound, greedy incumbents; items whose reduced cost beats the LP gap are
  fixed in or out (Pisinger-style core), and only the core is branched on.
  A deterministic node budget caps the attempt; on exhaustion it falls back.
- **SWAR packed DP** — the DP row is packed into one big integer with 32/48-bit
  lanes (capacity DP) or 56-bit lanes (value DP), so each item update is a
  handful of C-speed big-int operations (shift, add, lane-wise max/min via a
  high-bit mask trick). Includes gcd scaling and weight/value-class caps.
- **Meet-in-the-middle** — for small `n` with huge weights/values; subsets are
  encoded as single ints (`weight << 48 | value`), Pareto-pruned, and joined
  with binary search.
- **Pareto-frontier DP** — exact fallback for any shape outside the above.

Dispatch is by estimated cell counts (`n·W` vs `n·total value`), with the
branch-and-bound attempt skipped on shapes where it is known to be weak
(small-value instances, many items with tiny capacity).

## Run it

```sh
python3 main.py < input.in
```

In the grader the program reads `/input/<id>.in` and writes `/output/<id>.out`
automatically; with no `/input` directory it falls back to stdin/stdout.

---

<sub>Entered on [make.fun](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>
