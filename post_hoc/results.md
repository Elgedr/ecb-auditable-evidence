# B1–B3 results (05.12)

Design: design.md (SHA-256 eefaf7c946af…), written before the run. Script b1_b3.py (SHA-256 79f3d10adcbc…), analysis code at commit f98653e6c7, Python 3.10.12, numpy 2.2.6, 10000 draws. Post hoc: not registered before the results.

The hashes are of the versions that produced these results. design.md and b1_b3.py were later edited in wording, comments and docstrings only.

analysis/ and collection/registry/ are unchanged since e718e38, the commit of the frozen v3 results (git diff). The leaning-value-drawn rule was also checked against variants.json at the gold-standard meetings (deviation 0.0).

## Verification

- rung 2, 8 meetings, max deviation: 0.0
- rung 3, 34 meetings, max deviation: 0.0
- leading criteria equal: True
- rung 3 pre-deadline, 24 meetings, max deviation: 0.0
- rung 2 pre-deadline, 6 meetings, max deviation: 0.0
- leaning full, both arms, max deviation: 0.0
- leaning full, modal decisions equal: True
- Table 11 counts: {'miss': 214, 'extra': 136, 'extra, other': 5, 'criterion': 57, 'attribution': 55, 'side': 59, 'grade': 51}

## B1. Shapley decomposition at the eight gold-standard meetings (all ten documents)

Acceptability of the decision taken; difference = rung 3 − rung 2. Each type's Shapley value is its average effect over all orders of swapping in the six types; the six sum to the difference.

| Meeting | Decision | Rung 2 | Rung 3 | Difference | Missed claims | Model-only claims | Criterion errors | Side errors | Grade errors | Attribution errors |
|---|---|---|---|---|---|---|---|---|---|---|
| 2022-10-27 | hike | 0.859 | 0.000 | -0.859 | -0.314 | -0.060 | -0.503 | -0.018 | +0.039 | -0.002 |
| 2023-09-14 | hike | 0.004 | 0.002 | -0.003 | +0.007 | +0.003 | +0.009 | +0.020 | -0.046 | +0.004 |
| 2024-03-07 | hold | 0.803 | 1.000 | +0.197 | -0.028 | +0.017 | +0.143 | -0.003 | +0.071 | -0.004 |
| 2024-07-18 | hold | 0.978 | 1.000 | +0.022 | -0.007 | +0.011 | +0.006 | +0.002 | +0.009 | +0.001 |
| 2024-09-12 | cut | 0.411 | 0.000 | -0.411 | +0.089 | -0.041 | +0.115 | -0.001 | -0.511 | -0.061 |
| 2024-10-17 | cut | 0.711 | 0.047 | -0.664 | -0.025 | -0.422 | -0.005 | +0.025 | -0.219 | -0.018 |
| 2026-04-30 | hold | 0.921 | 0.967 | +0.045 | -0.104 | +0.116 | +0.014 | -0.040 | +0.045 | +0.014 |
| 2026-09-10 | hike | 0.191 | 0.131 | -0.060 | +0.138 | -0.054 | +0.023 | -0.025 | -0.180 | +0.037 |
| Mean, five moves | | | | -0.399 | -0.021 | -0.115 | -0.072 | +0.000 | -0.183 | -0.008 |
| Mean, three holds | | | | +0.088 | -0.046 | +0.048 | +0.054 | -0.014 | +0.042 | +0.004 |
| Mean, all eight | | | | -0.216 | -0.030 | -0.054 | -0.025 | -0.005 | -0.099 | -0.004 |
| Mean absolute difference, by type | | | | 0.283 | -0.004 (-1%) | +0.090 (32%) | +0.066 (23%) | -0.005 (-2%) | +0.130 (46%) | +0.006 (2%) |
| Same, without 14 Sep 2023 | | | | 0.323 | -1% | 32% | 24% | -1% | 44% | 2% |

Groups: detection (miss, extra): 0.086 of the mean absolute difference, -0.136 at the moves; reading (criterion, side, grade, attribution): 0.197 of the mean absolute difference, -0.264 at the moves

Each type alone (added to the gold standard) and all but each type (removed from rung 3): meetings with the same modal decision as rung 2, and the mean absolute difference from rung 2.

| Type | Alone: same modal | Alone: mean abs. diff. | All but: same modal | All but: mean abs. diff. |
|---|---|---|---|---|
| Missed claims | 7 of 8 | 0.127 | 6 of 8 | 0.258 |
| Model-only claims | 7 of 8 | 0.097 | 6 of 8 | 0.255 |
| Criterion errors | 6 of 8 | 0.122 | 7 of 8 | 0.212 |
| Side errors | 8 of 8 | 0.028 | 6 of 8 | 0.291 |
| Grade errors | 8 of 8 | 0.123 | 5 of 8 | 0.259 |
| Attribution errors | 8 of 8 | 0.028 | 6 of 8 | 0.283 |

Modal decisions where a single type decides:

- 2022-10-27 (rung 2 hike, rung 3 hold): alone changes rung 2 → criterion errors (hold, 0.392); removed from rung 3 → criterion errors (hike, 0.508)
- 2024-09-12 (rung 2 hold, rung 3 hold): alone changes rung 2 → missed claims (cut, 0.599), criterion errors (cut, 0.667); removed from rung 3 → grade errors (cut, 0.639)
- 2024-10-17 (rung 2 cut, rung 3 hold): alone changes rung 2 → model-only claims (hold, 0.272); removed from rung 3 → none

## B1b. The same on the documents before the survey deadline

- 2024-09-12 (7 documents; cut): rung 2 0.701 (cut), rung 3 0.000 (hold), difference -0.701: miss -0.015, extra -0.045, criterion +0.114, side -0.007, grade -0.684, attribution -0.065. Alone: miss cut 0.676, extra cut 0.597, criterion cut 0.908, side cut 0.614, grade hold 0.001, attribution cut 0.519. All but: miss hold 0.000, extra hold 0.000, criterion hold 0.000, side hold 0.000, grade cut 0.738, attribution hold 0.001.
- 2024-10-17 (7 documents; cut): rung 2 0.691 (cut), rung 3 0.060 (hold), difference -0.630: miss -0.039, extra -0.436, criterion -0.011, side +0.041, grade -0.165, attribution -0.019. Alone: miss cut 0.653, extra hold 0.243, criterion cut 0.685, side cut 0.726, grade cut 0.552, attribution cut 0.676. All but: miss hold 0.098, extra hold 0.477, criterion hold 0.073, side hold 0.041, grade hold 0.240, attribution hold 0.067.
- 2026-09-10 (7 documents; hike): rung 2 0.048 (hold), rung 3 0.015 (hold), difference -0.033: miss +0.022, extra -0.017, criterion -0.039, side -0.013, grade -0.003, attribution +0.016. Alone: miss hold 0.101, extra hold 0.014, criterion hold 0.000, side hold 0.018, grade hold 0.044, attribution hold 0.073. All but: miss hold 0.004, extra hold 0.011, criterion hold 0.038, side hold 0.010, grade hold 0.017, attribution hold 0.000.

## B2. Value of a leaning claim, model arm, documents before the survey deadline

| Specification | Moves: SMA outcome given | Holds: hold kept | Brier, moves | Brier, holds | Brier, all |
|---|---|---|---|---|---|
| main | 0 of 10 | 14 of 14 | 1.903 | 0.053 | 0.824 |
| leaning_full | 8 of 10 | 2 of 14 | 0.354 | 1.113 | 0.797 |
| leaning_sampled | 0 of 10 | 13 of 14 | 1.186 | 0.127 | 0.568 |
| SMA | | | | | 0.036 |

Claims at the move meetings: supporting_move 23, leaning_move 185, other_side 96, neutral 90, no_direction 40

| Meeting | Decision | Documents | Main | Leaning full | Leaning drawn | Move-side claims (supporting / leaning) |
|---|---|---|---|---|---|---|
| 2023-10-26 | hold | 8 | hold 0.688 | cut 0.059 | hold 0.602 | – |
| 2023-12-14 | hold | 9 | hold 0.994 | cut 0.213 | hold 0.829 | – |
| 2024-01-25 | hold | 9 | hold 1.000 | cut 0.054 | hold 0.749 | – |
| 2024-03-07 | hold | 10 | hold 1.000 | hike 0.088 | hold 0.752 | – |
| 2024-04-11 | hold | 5 | hold 0.506 | cut 0.035 | cut 0.468 | – |
| 2024-06-06 | cut | 8 | hold 0.000 | hike 0.005 | hold 0.000 | 0 / 2 |
| 2024-07-18 | hold | 8 | hold 0.977 | hold 0.606 | hold 0.926 | – |
| 2024-09-12 | cut | 7 | hold 0.000 | cut 0.904 | hold 0.317 | 1 / 34 |
| 2024-10-17 | cut | 7 | hold 0.060 | cut 0.849 | hold 0.251 | 5 / 19 |
| 2024-12-12 | cut | 10 | hold 0.000 | cut 0.924 | hold 0.260 | 2 / 38 |
| 2025-01-30 | cut | 5 | hold 0.033 | cut 0.506 | hold 0.158 | 1 / 9 |
| 2025-03-06 | cut | 8 | hold 0.000 | hold 0.220 | hold 0.040 | 2 / 8 |
| 2025-04-17 | cut | 7 | hold 0.046 | cut 0.721 | hold 0.229 | 3 / 24 |
| 2025-06-05 | cut | 8 | hold 0.000 | cut 0.948 | hold 0.315 | 1 / 20 |
| 2025-07-24 | hold | 8 | hold 1.000 | hold 0.491 | hold 0.926 | – |
| 2025-09-11 | hold | 6 | hold 1.000 | hike 0.363 | hold 0.900 | – |
| 2025-10-30 | hold | 8 | hold 1.000 | cut 0.360 | hold 0.896 | – |
| 2025-12-18 | hold | 8 | hold 1.000 | cut 0.291 | hold 0.884 | – |
| 2026-02-05 | hold | 8 | hold 1.000 | cut 0.313 | hold 0.874 | – |
| 2026-03-19 | hold | 6 | hold 1.000 | hike 0.343 | hold 0.890 | – |
| 2026-04-30 | hold | 8 | hold 0.824 | hike 0.000 | hold 0.540 | – |
| 2026-06-11 | hike | 7 | hold 0.014 | hike 0.739 | hold 0.223 | 4 / 12 |
| 2026-07-23 | hold | 10 | hold 1.000 | hike 0.109 | hold 0.777 | – |
| 2026-09-10 | hike | 7 | hold 0.015 | hike 0.819 | hold 0.215 | 4 / 19 |

## B2. Value of a leaning claim, gold arm, documents before the survey deadline

| Specification | Moves: SMA outcome given | Holds: hold kept | Brier, moves | Brier, holds | Brier, all |
|---|---|---|---|---|---|
| main | 2 of 3 | 3 of 3 | 0.658 | 0.032 | 0.345 |
| leaning_full | 2 of 3 | 0 of 3 | 0.264 | 1.508 | 0.886 |
| leaning_sampled | 2 of 3 | 3 of 3 | 0.598 | 0.179 | 0.388 |
| SMA | | | | | 0.053 |

Claims at the move meetings: supporting_move 28, leaning_move 61, other_side 28, neutral 36, no_direction 14

| Meeting | Decision | Documents | Main | Leaning full | Leaning drawn | Move-side claims (supporting / leaning) |
|---|---|---|---|---|---|---|
| 2024-03-07 | hold | 10 | hold 0.803 | hike 0.058 | hold 0.639 | – |
| 2024-07-18 | hold | 8 | hold 0.892 | hike 0.058 | hold 0.694 | – |
| 2024-09-12 | cut | 7 | cut 0.701 | cut 0.970 | cut 0.629 | 12 / 24 |
| 2024-10-17 | cut | 7 | cut 0.691 | cut 0.973 | cut 0.598 | 11 / 19 |
| 2026-04-30 | hold | 8 | hold 0.979 | cut 0.013 | hold 0.693 | – |
| 2026-09-10 | hike | 7 | hold 0.048 | cut 0.368 | hold 0.131 | 5 / 18 |

## B3. Gold cut_supporting claims at the 2024 cuts and what the model did with them

- 2024-09-12, all ten documents (10 documents): 17 claims → missed 2, model cut_supporting 2, model leaning_cut 11, model neutral 2; totals cut_supporting / leaning_cut: gold 17 / 45, model 2 / 47.
- 2024-09-12, before the survey deadline (7 documents): 12 claims → missed 1, model cut_supporting 1, model leaning_cut 8, model neutral 2; totals cut_supporting / leaning_cut: gold 12 / 24, model 1 / 34.
- 2024-10-17, all ten documents (10 documents): 12 claims → missed 3, model cut_supporting 4, model leaning_cut 5; totals cut_supporting / leaning_cut: gold 12 / 26, model 5 / 24.
- 2024-10-17, before the survey deadline (7 documents): 11 claims → missed 3, model cut_supporting 4, model leaning_cut 4; totals cut_supporting / leaning_cut: gold 11 / 19, model 5 / 19.
