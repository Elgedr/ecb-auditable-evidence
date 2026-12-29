# Checker arm (rung 3c): results

Post hoc; design `design.md` (d3b507295803), script (2d4939a7dbb1), repository commit 3bed0fe, analysis v4, checker run checker-20261210T175231Z. Counts, scores and acceptabilities only.

## Verification

- 1 rung 2, max deviation from rq2.json: 0.0
- 1 rung 3, max deviation from rq2.json: 0.0
- 1 leading criteria equal: True
- 1 Table 27, max deviation from B1: 1.3877787807814457e-17
- 2 rq1.json fields that differ: []
- 2 Table 11: {'miss': 214, 'extra': 141, 'criterion': 57, 'side': 59, 'grade': 51, 'attribution': 55}
- 3 alpha (value, low, high): {'six labels': [0.577, 0.5, 0.651], 'sides': [0.747, 0.682, 0.804], 'graded': [0.856, 0.807, 0.893], 'attribution': [0.794, 0.71, 0.869]}
- 4 review categories: {'gold departs': 95, 'model departs': 464, 'both depart': 14, 'both defensible': 4}
- 5 identity, max deviation from rung 3: 0.0
- 5 claims checked: 532
- 6 checker run: {'run_id': 'checker-20261210T175231Z', 'freeze': '2026-12-10T17:52:29Z', 'calls': 73}

## What the checker did

| Claim at rung 3 | kept unchanged | kept, changed | dropped | missing | not checked |
|---|---:|---:|---:|---:|---:|
| pair, full agreement | 150 | 26 | 12 | 0 | 0 |
| pair, discrepancy | 88 | 42 | 16 | 0 | 0 |
| criterion error | 32 | 18 | 7 | 0 | 0 |
| model-only | 64 | 39 | 38 | 0 | 0 |
| all | 334 | 125 | 73 | 0 | 0 |

Changed fields (a claim can change in several): criterion 25, side 55, grade 10, attribution 39, forced branch 13.
Drop grounds: codes again what another claim codes (codebook §3 steps 11-12) 25, not a claim (codebook §1, §3 step 3) 37, excluded material (codebook §6) 11.
Failed documents: 0.

## Claim level, against the gold standard

| Arm | Claims | TP | FP | FN | P | R | F1 | Macro F1 | Dir. agr. | Side agr. | Attr. agr. | α six | α sides | α graded | α attr. | Supporting read as leaning | Leaning read as supporting |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rung 3 | 532 | 314 | 181 | 238 | 0.634 | 0.569 | 0.600 | 0.580 | 0.671 | 0.823 | 0.835 | 0.58 (0.50–0.65) | 0.75 (0.68–0.80) | 0.86 (0.81–0.89) | 0.79 (0.71–0.87) | 45 of 68 | 6 of 173 |
| rung 3c | 459 | 287 | 140 | 265 | 0.672 | 0.520 | 0.586 | 0.551 | 0.685 | 0.815 | 0.821 | 0.59 (0.53–0.66) | 0.73 (0.67–0.79) | 0.85 (0.80–0.89) | 0.78 (0.69–0.86) | 35 of 59 | 4 of 158 |
| second run | 511 | 307 | 171 | 245 | 0.642 | 0.556 | 0.596 | 0.573 | 0.698 | 0.858 | 0.812 | 0.61 (0.53–0.68) | 0.79 (0.74–0.84) | 0.87 (0.83–0.90) | 0.77 (0.68–0.85) | 50 of 65 | 2 of 176 |

Table 11 typology (all fifteen criteria and other):

| Arm | miss | extra | criterion | side | grade | attribution | total |
|---|---:|---:|---:|---:|---:|---:|---:|
| rung 3 | 214 | 141 | 57 | 59 | 51 | 55 | 577 |
| rung 3c | 242 | 96 | 61 | 56 | 39 | 54 | 548 |
| second run | 228 | 134 | 52 | 46 | 52 | 61 | 573 |

Paired differences from rung 3, document bootstrap 95% interval:

- difference, rung 3c - rung 3: f1 -0.013 (-0.037 to 0.007); six labels 0.017 (-0.039 to 0.073); sides -0.014 (-0.071 to 0.043); graded -0.008 (-0.053 to 0.037); attribution -0.016 (-0.082 to 0.032)
- difference, second run - rung 3: f1 -0.004 (-0.037 to 0.027); six labels 0.028 (-0.036 to 0.097); sides 0.047 (-0.004 to 0.100); graded 0.014 (-0.018 to 0.050); attribution -0.029 (-0.089 to 0.019)

## Blind review

Fixes 47 (of 464 discrepancies where the model departed); breaks 13 (of 95 where the gold standard departed). Matched pairs in full agreement: 188, of which the checker dropped or changed 31.

| Type | Review | Checker's action: count |
|---|---|---|
| miss | model departs | out of reach 183 |
| miss | gold departs | out of reach 23 |
| miss | both defensible | out of reach 3 |
| miss | both depart | out of reach 5 |
| model_only | model departs | dropped 31, kept unchanged 44, kept, relabelled 22 |
| model_only | gold departs | dropped 6, kept unchanged 24, kept, relabelled 10 |
| model_only | both depart | dropped 1, kept unchanged 1, kept, relabelled 2 |
| criterion_error | model departs | dropped 6, moved elsewhere 4, to the gold value 2, unchanged 34 |
| criterion_error | gold departs | unchanged 6 |
| criterion_error | both depart | dropped 1, unchanged 4 |
| direction_error | model departs | dropped 12, moved elsewhere 10, to the gold value 9, unchanged 58 |
| direction_error | gold departs | dropped 1, moved elsewhere 3, to the gold value 1, unchanged 15 |
| direction_error | both defensible | dropped 1 |
| attribution_error | model departs | dropped 2, moved elsewhere 7, to the gold value 5, unchanged 35 |
| attribution_error | gold departs | to the gold value 2, unchanged 4 |

## Decision level

| Meeting | Decided | Modal 2 | Modal 3 | Modal 3c | Modal 2nd run | Acc. 2 | Acc. 3 | Acc. 3c | Acc. 2nd run |
|---|---|---|---|---|---|---:|---:|---:|---:|
| 2022-10-27 | hike | hike | hold | hold | hold | 0.859 | 0.000 | 0.152 | 0.000 |
| 2023-09-14 | hike | hold | hold | hold | hold | 0.004 | 0.002 | 0.004 | 0.000 |
| 2024-03-07 | hold | hold | hold | hold | hold | 0.803 | 1.000 | 1.000 | 0.936 |
| 2024-07-18 | hold | hold | hold | hold | hold | 0.978 | 1.000 | 1.000 | 1.000 |
| 2024-09-12 | cut | hold | hold | hold | hold | 0.411 | 0.000 | 0.000 | 0.000 |
| 2024-10-17 | cut | cut | hold | hold | hold | 0.711 | 0.047 | 0.062 | 0.005 |
| 2026-04-30 | hold | hold | hold | hold | hold | 0.921 | 0.967 | 0.763 | 0.707 |
| 2026-09-10 | hike | hold | hold | hold | hold | 0.191 | 0.131 | 0.180 | 0.070 |

| Arm against rung 2 | Same modal | Mean abs. change | Mean signed | Moves, signed | Holds, signed | Small gap |
|---|---:|---:|---:|---:|---:|---|
| 3 | 6 of 8 | 0.283 | -0.216 | -0.399 | 0.088 | False |
| 3c | 6 of 8 | 0.269 | -0.215 | -0.356 | 0.020 | False |
| second run | 6 of 8 | 0.309 | -0.270 | -0.420 | -0.020 | False |

Run-to-run noise: mean absolute difference between the main run and the second run 0.054; same modal decision at 8 of 8.

Decomposition of the mean absolute difference by type (shares that sum to it):

| Arm | miss | extra | criterion | side | grade | attribution | sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| rung 3 | -0.004 | 0.090 | 0.066 | -0.005 | 0.130 | 0.006 | 0.283 |
| rung 3c | 0.069 | 0.054 | 0.049 | 0.020 | 0.079 | -0.002 | 0.269 |

## Expectations and decision rules (fixed before the run)

- E1 grading share below 45/68: rung 3 0.662, rung 3c 0.593, holds True
- E2 model-only claims below 141: rung 3c 96, holds True
- E3 mean absolute change below 0.283: rung 3 0.283, rung 3c 0.269, holds True
- narrows the gap: reduction 0.013, noise 0.054, same_modal 6, holds False
- small gap (RQ2 rule): same_modal 6, mean_abs_difference 0.269, holds False

## Cost

73 calls; tokens 2463343 in (2289280 cached), 57253 out; 15.0 minutes; model gpt-5.2-2025-12-11.
