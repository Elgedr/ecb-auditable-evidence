# B1–B3: post-hoc analyses of the RQ2 gap and the RQ3 departures (05.12)

Written 2026-12-05 00:20 UTC, before any of the analyses was run. Post hoc: not registered before the results.

## Common inputs and safeguards

- Frozen gold claims: work/claims_gold.csv, checked against the SHA-256 of the last gold_freeze entry in the registry log.
- Model arm: main run main-20261124T223051Z (claims.csv; the run must have ended).
- Document sets from the registry with the frozen code (analysis/docsets.build): gold, main, sma_subset (documents before the survey deadline).
- Draws regenerated with analysis/draws.generate() and the frozen seeds; the frozen decision model (analysis/decision.py), matching (analysis/match.py) and variant rules (analysis/variants.py), unchanged.
- Read-only: nothing is written to the data folder or the registry log. Outputs hold counts and acceptabilities only.

## Verification before any result is read

1. Rung 2 at the eight gold-standard meetings and rung 3 at all 34 meetings, recomputed, must equal v3/rq2/rq2.json: acceptabilities within 1e-12 and the same leading criteria.
2. Rung 2 and rung 3 on the documents before the survey deadline must equal v3/variants/variants.json (rq3).
3. The leaning-full rows of both arms at the gold-standard meetings must equal variants.json.
4. In B1, the classification of the discrepancies must reproduce Table 11 on all fifteen criteria (214 misses, 141 model-only claims, 57 criterion errors, 59 side, 51 grade, 55 attribution errors).
5. In B1, the empty set of error types must reproduce rung 2 and the full set rung 3 exactly, at every meeting.

If any check fails, no result is interpreted.

## B1. What each type of discrepancy does to the estimates

- Meetings: the eight gold-standard meetings, all ten selected documents, main specification.
- Matching: analysis/match.py per meeting, as in RQ1 (matched pairs, criterion errors, misses, model-only claims).
- Six types:
  - miss: gold-standard claims with no model claim on the same sentence (removed);
  - extra: model-only claims (added);
  - criterion: criterion-error pairs (the gold-standard claim is replaced by the model's claim);
  - side and grade: matched pairs whose labels differ in side, or only in grade, as in Table 11 (the gold-standard claim takes the model's label);
  - attribution: matched pairs whose attribution type differs (the gold-standard claim takes the model's type).
- A hybrid for a set S of types starts from the gold standard and applies the model's version for the types in S. S empty gives rung 2; all six give rung 3.
- All 64 sets at each meeting, with the frozen decision model and the same draws.
- Outcome: the acceptability of the decision taken.
  - Per meeting, the Shapley value of each type (its average marginal effect over all orders of adding the six types). The six values sum to the rung 3 − rung 2 difference.
  - Means over the five moves, the three holds and all eight meetings.
  - The mean absolute difference (0.283) decomposed by orienting each meeting's values by the sign of its difference, so that the six shares sum to 0.283.
- Also, for each type: added alone to the gold standard, and removed alone from rung 3. For each, the number of meetings with the same modal decision as rung 2, and the mean absolute difference from rung 2.
- B1b (secondary): the same at the three gold-standard meetings where the SMA expected a move (12 September 2024, 17 October 2024, 10 September 2026), on the documents before the survey deadline.
- Can show: which kinds of discrepancy move the estimates, under this decision model and at these meetings. Cannot show: which reader is right, or how the shares would generalise to other meetings.

## B2. The value of a leaning claim at the meetings from October 2023

- Model arm, documents before the survey deadline, the 24 meetings with an SMA distribution.
- Groups: the SMA's most likely outcome is a move (expected: ten, eight cuts and two hikes) or a hold.
- Specifications: main; leaning claims counted fully (leaning_full); leaning value drawn between 0 and 1 (leaning_sampled); both as frozen in variants.py.
- Reported: per meeting, the modal decision and the acceptability of the decision taken under each specification; per group, at how many meetings each specification gives the SMA's most likely outcome; the mean Brier score against the decisions per group and overall.
- At the six gold-standard meetings from October 2023, the same for rung 2.
- Counts of the model's claims in those documents at the ten move meetings: on the side of the move by grade (supporting, leaning), on the other side, neutral, no_direction.
- Can show: whether the departures from the forecasters depend on the value of a leaning claim, a rule both arms share, and whether the alternative rule keeps the holds. Cannot show: whether the model misread the claims, since there is no hand coding outside the gold standard.

## B3. The cuts of 2024 on the documents before the survey deadline

- Meetings: 12 September 2024 and 17 October 2024.
- On the documents before the survey deadline: each gold-standard claim labelled cut_supporting and what the model did with it (same label, leaning_cut, another label, a criterion error, or missed); per-arm totals of cut_supporting and leaning_cut in the same documents.
- Check: the same counts on all ten documents must reproduce Section 8.5 (17 and 12 supporting; 11 and 5 read as leaning; 2 and 3 missed).