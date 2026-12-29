# Checker arm (rung 3c): design (10.12.2026)

Written 10 December 2026, before any checker call. Prompted by a committee question at the pre-defence: why no agent-based setup, with one call that extracts and another that checks? Post hoc: not in the registered plan.

## Question

Does a second call that applies the frozen codebook again to the extracted claims change the discrepancies behind the RQ2 gap, and does it narrow the gap at the decision level?

## Scope

- **Already checked:** every span is compared with the document word for word; unmatched claims are left out of every analysis (one on the 80 gold-standard documents).
- **Not checked:** the reading of each claim (claim or not, criterion, tree path, attribution). The checker addresses this only.
- **Reach:** in Table 27, grade errors account for 46% of the rung 3 − rung 2 difference, model-only claims 32%, criterion errors 23%. Missed claims (214 of 577 discrepancies, about −1%) are out of reach.

## Expected direction (stated before the run)

- **E1:** among matched pairs with a supporting gold label, the share the model labels leaning on the same side falls below 45 of 68.
- **E2:** fewer than 141 model-only claims remain.
- **E3:** the mean absolute change in the acceptability of the decision taken, rung 3c against rung 2, falls below 0.283.

No prediction on whether the gap becomes small by the RQ2 rule.

## Input

- **Claims:** the main run's claims on the 80 gold-standard documents (`main-20261124T223051Z`), unchanged; only span-matched claims are checked (532). No new extraction.
- **Documents:** coding texts of the corpus freeze, checked against their SHA-256. Seven have no claim: 73 calls.

## The checker

- **Calls:** one per document via `extraction/client.py`, main-run settings: `gpt-5.2-2025-12-11`, Responses API, reasoning effort none, temperature 0, store false, no tools, strict JSON schema, max 16,384 output tokens.
- **System prompt:** `checker_v1.md`, then codebook v1.2, criteria v1.0, trees v1.1, byte for byte, checked against the frozen SHA-256s.
- **User message:** the document as the main run showed it, then its claims, numbered, with sentence numbers, span, criterion, tree-path option, attribution type and forced_branch.
- **Note:** apply the codebook again to each claim; the earlier step may be right or wrong on any field. Repeats the main note's rule on who speaks (§6); no other rule; nothing about the main results.
- **Answer per claim:** a one- or two-sentence reason naming the deciding rule or node; then keep (criterion, tree-path option, attribution, forced_branch) or drop on one of three grounds: not a claim (§1, §3 step 3), excluded material (§6), or a second coding of another claim (§3 steps 11–12). Spans cannot change; no claim can be added.
- **Derived fields:** as in `verify.py`; span and sentence fields copied from the main run.
- **Failures:** a refused, truncated or schema-failing document keeps its main-run claims; a missing claim keeps its main-run version; a duplicate number takes its first answer; an out-of-range number is ignored. All counted.
- **One run**, resumed under the same ID after a transport error.

## Before the run

1. **Dry run, offline:** all gold documents through the real code with a keep-all mock; output must equal the main run's claims in every field but run ID and type.
2. **Smoke test:** two documents of the prompt-pilot meeting of 16 March 2023, through the API; counts only.
3. **Freeze:** `post_hoc_checker_freeze` in the registry log with the SHA-256 of this design, the note, the schema, the system prompt, both scripts and the main run's claims file. The run refuses if any changed.

## Outputs

`runs/checker-<timestamp>/` in the data folder: calls, `claims.csv` and `exclusions.csv` (main-run format; exclusions unchanged), `checks.csv`, `failures.csv`, `manifest.json`. No Reuters text leaves the data folder; code and count-only results are in `post_hoc/checker/`.

## Evaluation

Frozen analysis code, read-only, draws regenerated from the frozen seeds.

**Verification, before any result is read:**
1. Rungs 2 and 3 at the eight gold meetings equal `v3/rq2/rq2.json`; their decomposition equals Table 27.
2. Rung 3's RQ1 scores equal `v3/rq1/rq1.json`; Table 11 is reproduced (214, 141, 57, 59, 51, 55).
3. Rung 3's α values match Section 8.2 to two decimals (0.58, 0.75, 0.79, 0.86).
4. The review sheet passes `analysis/adjudication.py` and gives 464, 95, 14, 4.
5. A keep-all answer reproduces rung 3 exactly.
6. The checker run ended with the frozen hashes and the main run's claims file.

If any check fails, nothing is interpreted.

**Claim level** (rung 3, rung 3c and the second run, each against the gold standard):
- precision, recall, F1 on the nine scored criteria with Wilson intervals; macro F1;
- direction, side and attribution agreement on matched pairs;
- α on six labels, sides, graded scale and attribution; 95% document bootstrap (10,000 resamples, seed 92);
- grading row: supporting gold read as leaning on the same side, and the reverse;
- Table 11 typology on all fifteen criteria;
- checker actions (kept unchanged; changed by field; dropped by ground), split by the claim's rung 3 role: agreeing pair, discrepant pair, criterion error, model-only.

**Blind review:**
- **Fix:** the model departed, and the checker drops the model-only claim or moves the field to the gold value.
- **Break:** the gold standard departed, and the checker drops the model's claim or moves the field away from the model's value.
- "Both defensible" and "both depart" are counted without a verdict.
- **Agreements broken:** fully agreeing pairs the checker drops or changes.
- Missed claims are counted apart.

**Decision level** (as RQ2):
- rung 3c modal decision against rung 2 (out of 8);
- mean absolute and signed change in the acceptability of the decision taken: overall, five moves, three holds;
- RQ2 small-gap verdict;
- decomposition by discrepancy type (as B1).

**Noise:** the second run (`rerun-20261210T153136Z`) scored the same way; noise is the mean absolute main − second run difference in the acceptability of the decision taken over the eight meetings.

**Cost:** calls, tokens, minutes.

## Decision rules (fixed before the run)

- **Narrows the gap:** rung 3c's mean absolute change is below 0.283 by more than the noise, and rung 3c gives rung 2's modal decision at ≥ 6 of 8 meetings.
- **Gap is small:** only by the RQ2 rule (≥ 7 of 8 and below 0.10).
- Reported whatever it shows.

## Limits

- **Can show** whether a second pass, same model and codebook, changes the evidence and decision estimates at these eight meetings, and which discrepancy types it moves.
- **Cannot show** whether multi-step pipelines in general are better; what another checker (model, effort, note, rounds) would do; anything outside these meetings.
- **Threats:** designed after the results; the checker sees the extraction's labels and may keep them; the same model checks itself; fix/break counts rest on the author's blind review.

## Decision-log row

| [row] | 10.12 | **Post-hoc checker arm (rung 3c), design fixed before the run** (prompted by a committee question at the pre-defence). One call per gold-standard document, with the main run's model and settings, applies the frozen codebook again to the main run's claims (keep or drop; criterion, tree path and attribution may change; spans cannot; no claim added). Evaluated with the frozen RQ1 and RQ2 code against rung 2, with the second run as the noise level; blind-review fixes and breaks; decomposition by discrepancy type. Dry run, smoke test on two prompt-pilot documents, then design, note, schema and scripts frozen in the registry log before the first gold call | Answer the question in §9.5 only | The span check already rules out invented content, but the reading of claims (grade, model-only claims, criterion), which drives the RQ2 gap, is not checked; a measured answer is stronger than an argued one | No (post hoc) | §8.x, §9.5 |
