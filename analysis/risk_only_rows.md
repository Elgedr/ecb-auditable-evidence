# Risk-only rows (§8.4 check risk_only_pm2)

Every row of `decision_trees/trees_v1.1.md` whose branch name begins "Risk only", read with `claims/trees.py` by `analysis/variants.py` (`risk_only_rows`), and C2's two "Observed without consequence" rows (a skew of risks asserted, no response drawn: the risk claims the §5.4.3 departure concerns; clarified 14.11, analysis step 7). In the check, a claim whose tree_path ends on one of these rows scores ±2 instead of ±1. For the author to check before analysis-freeze.

| criterion | node.row | branch | label |
| --- | --- | --- | --- |
| A1 | L2a.4 | Risk only - overshoot asserted as possible, not occurring | `leaning_hike` |
| A1 | L2b.4 | Risk only - undershoot asserted as possible, not occurring | `leaning_cut` |
| A1 | L2e.2 | Risk only - a further slowdown asserted as possible | `leaning_cut` |
| A1 | L2f.2 | Risk only - a further rise asserted as possible | `leaning_hike` |
| A2 | L2a.2 | Risk only - movement asserted as possible, not occurring | `leaning_hike` |
| A2 | L2b.3 | Risk only - movement asserted as possible, not occurring | `leaning_cut` |
| A3 | L2a.4 | Risk only, no response stated | `leaning_hike` |
| A3 | L2b.4 | Risk only, no response stated | `leaning_cut` |
| A4 | L2a.4 | Risk only - overheating asserted as possible, not occurring | `leaning_hike` |
| A4 | L2b.4 | Risk only - recession or undershoot asserted as possible, not occurring | `leaning_cut` |
| A5 | L2a.4 | Risk only - inflationary implication asserted as possible, not occurring | `leaning_hike` |
| A5 | L2b.5 | Risk only - disinflationary implication asserted as possible, not occurring | `leaning_cut` |
| A6 | L2a.4 | Risk only - the shock or its effect asserted as possible | `leaning_hike` |
| A6 | L2b.4 | Risk only | `leaning_cut` |
| A7 | L2a.4 | Risk only - the effect asserted as possible | `leaning_hike` |
| A7 | L2b.4 | Risk only | `leaning_cut` |
| A8 | L2a.4 | Risk only - the effect asserted as possible | `leaning_hike` |
| A8 | L2b.4 | Risk only | `leaning_cut` |
| B1 | L2a.4 | Risk only - further tightening of conditions asserted as possible | `leaning_cut` |
| B1 | L2b.4 | Risk only - weakening of transmission asserted as possible | `leaning_hike` |
| B3 | L2a.3 | Risk only | `leaning_cut` |
| B4 | L2a.4 | Risk only | `leaning_cut` |
| B5 | L2a.4 | Risk only - inflationary implication asserted as possible | `leaning_hike` |
| B5 | L2b.4 | Risk only - disinflationary implication asserted as possible | `leaning_cut` |
| B6 | L2a.4 | Risk only - inflationary effect asserted as possible | `leaning_hike` |
| B6 | L2b.4 | Risk only - disinflationary effect asserted as possible | `leaning_cut` |
| C2 | L2a.3 | Observed without consequence | `leaning_hike` |
| C2 | L2b.3 | Observed without consequence | `leaning_cut` |

28 rows.
