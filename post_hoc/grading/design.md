# Post-hoc count: does the second coder also grade the author's supporting claims as leaning? (19.12)

Written on 19.12.2026 at about 18:15 UTC, before any count below was computed. It answers the §9.5 sentence: "Which remedy fits depends on the second coder: if that coder also grades arguments more weakly than the author, the difference lies in the author's reading, and the codebook or the author's labels need attention rather than the prompt."

**Post hoc.** The count was not registered in advance, and the other second-coder results of 15.12 were already known (including the graded α between the two coders). Any thesis text that reports it must say it is post hoc.

## Source of the measure

The measure and the reading rule were drafted on 04.12.2026, before any of the second coder's sheets was opened (project doc "Second coder framings (04.12)"), but not logged in the decision log. They are used unchanged, with one clarification: the 04.12 text says "with the same side" but gives the model's share as 45 of 68, which counts all paired supporting claims. So the main measure uses the denominator of Section 8.2 (all pairs), and the same-side version is reported next to it.

## Data

- Gold standard: `work/claims_gold.csv`, checked against the last `gold_freeze` entry.
- Second coder: `work/claims_second.csv`, checked against `second_coder_freeze`.
- Model: the main run `main-20261124T223051Z`.
- Documents: the 40 double-coded documents, as in `three_way`.
- Code: analysis v4 in the public repository (commit `3b3df8c`). Pairs from `analysis.match.match`, as in `alpha.compare`, without the criterion `other` (as in Section 8.2).

## Measures

For a reference reader R and a compared reader C, on their matched pairs:

1. **Downgrade share (main):** of the pairs where R says supporting (`hike_supporting` or `cut_supporting`), the share where C says leaning on the same side (`leaning_hike` or `leaning_cut`).
2. **Same-side downgrade share (04.12 wording):** the same, counting only pairs where C's label is on the same side (supporting or leaning).
3. **Upgrade share:** of the pairs where R says leaning, the share where C says supporting on the same side.

Comparisons, on the 40 documents:

- author → second coder;
- author → model;
- second coder → model;
- the same claims: the author's supporting claims matched by both the second coder and the model, with each one's label.

## Reading rule (04.12, unchanged)

s is the second coder's downgrade share and m the model's (author → model), both from measure 1.

- **Framing A:** s < m / 2. The second coder grades like the author, so the weaker grading is the model's, and the prompt needs attention first.
- **Framing B:** s ≥ m − 0.15. The second coder also grades more weakly, so the difference lies in the author's reading, and the codebook or the author's labels need attention.
- **Mixed:** otherwise.

If measure 2 gives a different framing, the thesis says so.

## Uncertainty (reported, not part of the rule)

Document bootstrap as in `three_way`: `analysis.alpha.resamples` over the 40 documents in sorted order, 10,000 replicates, seed 92. 95% percentile intervals of s, m and m − s from `analysis.alpha.estimate` and `analysis.alpha.difference`, paired because both shares use the same resamples.

## Checks before any result is read

1. On all 80 gold documents, author → model must match Section 8.2: 68 supporting pairs, 45 read as leaning and 18 as supporting; 173 leaning pairs, 6 read as supporting; 334 pairs, 224 with the same label.
2. On the 40 documents, the direction agreement of all three comparisons must equal `three_way.json` (0.8141592920353983, 0.6758620689655173, 0.75) within 1e-12.

If either check fails, the script stops.

## Safeguards

- Read-only on the data folder and the registry log.
- `results.json` and `results.md` hold counts and shares only, never a document ID or a sentence.

## Limits

- **Shows:** whether a second trained reader, using the written codebook, reads the author's supporting claims as leaning about as often as the model does, on the same documents.
- **Does not show:** which grade is right, whether the pattern holds beyond these four meetings, or small differences (there are only a few dozen supporting pairs).
