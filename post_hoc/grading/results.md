# Post-hoc grading count: results

Design: design.md (SHA-256 `817ff7ddb73c…`). Script: grading.py (`fa3be80262e9…`). Code: analysis v4, commit `3b3df8cee0`. Python 3.12.5, numpy 2.2.3. Computed 2026-12-19T18:37:50Z. Post hoc.

## Checks

- Section 8.2 on all 80 gold documents: 334 pairs, 224 with the same label; 45 of 68 supporting pairs read as leaning, 18 kept supporting; 6 of 173 leaning pairs read as supporting. Passed.
- Direction agreement on the 40 documents matches `three_way.json`: author -> second coder 0.8142; author -> model 0.6759; second coder -> model 0.7500. Passed.

## Results on the 40 double-coded documents

| Reference → compared | Supporting pairs | Read as leaning | Share (95% interval) | Same-side share | Leaning pairs read as supporting |
|---|---|---|---|---|---|
| author -> second coder | 51 | 17 | 33.3% (19.6% to 47.9%) | 17 of 48 (35.4%) | 5 of 108 (4.6%) |
| author -> model | 34 | 19 | 55.9% (40.0% to 73.1%) | 19 of 32 (59.4%) | 3 of 76 (3.9%) |
| second coder -> model | 23 | 14 | 60.9% (41.7% to 81.0%) | 14 of 23 (60.9%) | 2 of 82 (2.4%) |

How the compared reader labels the reference reader's supporting claims:

| Reference → compared | Pairs | Same supporting | Leaning, same side | Neutral | Other side | no_direction |
|---|---|---|---|---|---|---|
| author -> second coder | 51 | 31 | 17 | 2 | 0 | 1 |
| author -> model | 34 | 13 | 19 | 1 | 1 | 0 |
| second coder -> model | 23 | 9 | 14 | 0 | 0 | 0 |

Model minus second coder, in percentage points (95% interval, paired document bootstrap): +22.5 (+1.6 to +43.4); same-side measure +24.0 (+2.6 to +45.6).

Same claims: 30 of the author's supporting claims were matched by both the second coder and the model. The second coder reads 9 of them as leaning, the model 19 (both 7, only the second coder 2, only the model 12, neither 9).

## The 04.12 rule

s = 33.3%, m = 55.9%; m / 2 = 27.9%, m − 0.15 = 40.9%. Framing: **mixed**. Same-side measure: s = 35.4%, m = 59.4%, framing mixed.
