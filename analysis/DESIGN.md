# Analysis code: design (14.11)

**Status.** Agreed by the author on 14.11.2026, 19:47 UTC, with all thirteen decisions in §9 as recommended, before anything was built and before any gold document was opened. Nothing is built. Nothing in it has been run on real evidence. The code is built on invented data, checked, and **frozen by hash before `gold-freeze`**, so that no analysis choice can follow the gold standard or the model output.

**What this design does.** It turns the rules the thesis has already fixed into code, and lists the few points the thesis leaves open. It adds no new analysis, except where §9 says so. Every rule below names its source.

**What is already fixed, and where.**
- RQ1: the matching rule (§7.2; §0.1 rows 59, 118), precision, recall and F1 with the n ≥ 20 rule and Wilson intervals (§7.2), the typology (§8.2), α and its bootstrap (row 92), the three-way comparison on the double-coded subset (rows 83, 64; §0.5 rows 16, 19), the adjudication (row 86), the metric response test and the other checks (§7.5).
- RQ2: local priorities (§6.3.2; row 61), the flat Dirichlet with 10,000 shared draws (§6.3.3; rows 62, 63), source weights ordered by rank (§5.4.5; row 71), synthesis, ties and the four outputs (§6.3.4), the Brier score (§7.2; rows 27, 78), the ladder (§7.3; rows 73, 91), the poll tie rule (row 140), the "small gap" rule and the per-meeting reporting (§0.5 rows 13, 17, 18, 20).
- Checks and variants: the checks of §8.4, the quiet-period check (§0.5 rows 3, 7, 25, 35), the SMA-deadline subset (row 112), the extra re-runs (row 69), leakage (§7.6; §0.5 row 41).

---

## 1. What the code must produce

| Output | Thesis | Main inputs |
| --- | --- | --- |
| RQ1: P, R, F1 per criterion and overall; direction and attribution on matched claims; confusion matrices; typology | §7.2, §7.4, §8.2 | gold claims, model run, coding texts |
| α for author–second coder, model–author, model–second coder, with intervals | row 92; §0.5 rows 16, 19 | the double-coded subset |
| Re-run stability; date-blind label movement | §7.5, §7.6 | main run, rerun, date-blind run |
| Verification counts: rejected rows, forced branches, metric response test | §7.5 | all runs; the gold standard |
| Adjudication sheet and its tables | row 86 | discrepancies, coding texts |
| RQ2: rungs 1, 1b, 2, 2b, 3, 4, 5 per meeting; Brier scores; the §8.3 tables | §6.3, §7.2, §7.3, §8.3 | evidence sets, meeting facts, SMA, polls |
| Model-only analyses on 34 meetings | §0.5 rows 4, 15, 20; row 89; §8.1 | main run |
| The §8.4 checks and the quiet-period check | §8.4; §0.5 rows 3, 7, 25 | as each check says |
| Leakage splits: release date, probe | §7.6; §0.5 row 41 | meeting facts, probe run |

---

## 2. Architecture

A new package `analysis/` in the repository, beside `claims/` and `extraction/`. It reuses what exists:
- `claims/span.py` (normalisation, codebook §2.5) and `claims/trees.py` (paths, labels);
- the claim columns that both arms already write (codebook §2.4; `claims check` for the hand arm, `extraction/verify.py` for the model arm);
- `collection/registry/analyses.py`: `volume_control_set`, `sma_subset`, and the nominal α (to be checked against the new α code, §4.5).

| Module | Does |
| --- | --- |
| `analysis/config.py` | Every fixed number: seeds, N, rates, thresholds (§9 D5). One file, hashed at the freeze |
| `analysis/meetings.py` | Meeting facts: realised decision and size, previous decision, change meeting, contested, gold, development, window start, release-date group, probe group |
| `analysis/sma.py` | The SMA distribution per meeting from the ECB CSVs (§0.5 rows 5, 6, 8, 9); the deadline per meeting |
| `analysis/evidence.py` | Loads an evidence set (claims of one arm, one run, one document set), with the filters of §3 |
| `analysis/match.py` | The §7.2 pairing |
| `analysis/rq1.py` | P/R/F1, intervals, confusion matrices, typology, the counts of §7.5 |
| `analysis/alpha.py` | Krippendorff's α (nominal, ordinal) and the document bootstrap |
| `analysis/metric_response.py` | The metric response test (§7.5) |
| `analysis/adjudication.py` | The adjudication sheet, its check and its tables (row 86) |
| `analysis/draws.py` | All random draws for the decision model, made once and stored with their hash |
| `analysis/decision.py` | Local priorities, synthesis, ties, the four outputs, equal weights |
| `analysis/rungs.py` | Rungs 1–5 and the Brier score |
| `analysis/variants.py` | The §8.4 checks, each a named variant of the main specification |
| `analysis/report.py` | Writes every §8 table as CSV and Markdown, in the thesis's columns |
| `analysis/cli.py` | `draws`, `analysis-freeze`, `metric-response`, `rq1`, `rq2`, `adjudication-sheet`, `adjudication-check`, `report` |
| `checks/smaa_r_check.R` | The independent recomputation with the R package `smaa` (§7.5) |

Results go to the data folder, `~/thesis-data/analysis/{version}/`. Nothing with Reuters text goes into the repository. Tables print meetings and counts; no document or candidate ID is printed to the screen.

---

## 3. Inputs

**Claim rows.** Both arms already have the same columns: `document_id`, `meeting_id`, `sentence_first`, `sentence_last`, `criterion`, `tree_path`, `direction`, `direction_value`, `attribution_type`, `forced_branch`, `span_verified`, `in_quiet_period`, `run_id`, `run_type`, `coder`.
- Gold: `work/claims_gold.csv` after `gold-freeze` (it holds document IDs and is never in `coding/gold/`).
- Model: `runs/{run_id}/claims.csv`.
- Second coder: the same columns, from his sheet, after his freeze.

**Filters, the same for every arm.**
- Rows with `span_verified = false` are left out of every analysis and counted (codebook §2.2; §7.5).
- `no_direction` claims take part in matching and in the six-label comparisons. They give no support in the decision model and are counted per criterion (§6.2).
- `other` claims: see §9 D1.

**Document sets** (from the registry, never from file names).

| Set | Documents | Used by |
| --- | --- | --- |
| Gold | the selected main-period documents of the 8 gold meetings, after every D8 decision | RQ1; rung 2 |
| Main | the selected main-period documents of all 34 meetings | rung 3; model-only analyses |
| Quiet | the selected quiet-period documents | quiet-period check, run (3) |
| Volume control | main ranks 1 to 10 + q (`volume_control_set`) | quiet-period check, run (2) |
| SMA subset | selected main-period documents published before the survey deadline day (`sma_subset`) | rung 4 comparison, both arms |
| SMA check | the first ten pre-deadline stories in the stored order (`sma_subset`, model check) | rung 4 check, model arm |
| Double-coded | whole gold meetings in the order of row 122, as far as the second coder goes | α; rung 2b |

**Meeting facts.**
- `meeting_dataset/meeting_dataset.md`: decision and size, contested, development, gold.
- `collection/meetings_windows.csv`: windows and previous decision.
- The SMA CSVs and the round-dates file (`list_of_sma_survey_round_dates.csv`). They are public ECB data and go into the repository (`meeting_dataset/sma/`), with their SHA-256s.
- Polls: `polls.csv` from the registry (`n_cut`, `n_hold`, `n_hike`, and from v2 `modal`; D12).
- The probe run `runs/probe-20261114T193156Z/probe.csv` (§0.5 row 41).

---

## 4. RQ1: scoring

### 4.1 Matching (§7.2; rows 59, 118)

Within one document and one criterion, a gold claim and a model claim can pair if their sentence ranges share at least one sentence. Pairs are chosen for the whole document and criterion at once:
1. as many pairs as possible;
2. then as many shared sentences as possible, summed over the pairs;
3. then the earliest sentences: the smallest sum of the pairs' first sentences, gold and model;
4. then (new, §9 D2) the same attribution type, where two claims have the same sentences.
5. (new in v3, 25.11; collection/deviations.md) then, among claims still tied after step 4 (within one arm: same criterion, same sentences, same attribution type), as many pairs with the same direction as possible. Groups where this step can decide are counted (`direction_groups`).
6. (step 5 until v2; clarified 14.11, analysis step 2) then row order: claims tied on direction too pair in each arm's order in its file, the first with the first. Groups where this step can decide are counted (`row_order_groups`).

Where claims tied after step 4 differ in direction, direction agreement is also reported both ways: the lowest and the highest that exchanging those claims allows (`direction_range`, unchanged from v2).

This is a maximum-weight bipartite matching with integer weights that encode the order 1 > 2 > 3 > 4 > 5 exactly; step 5 is the lowest tier, so it cannot change a total of steps 1–4, and P, R and F1 are those of v2. Step 6 only exchanges partners within claims tied on direction too, so it cannot undo step 5. Components are small, so a brute-force check runs beside it in the tests.

*Why step 5 (v3).* The v2 metric response test failed (metric_response, 25.11.2026, 00:48:10Z): deleting claims lowered direction agreement. On the gold standard alone, 8 pairs of gold claims share document, criterion, sentences and attribution but differ in direction. Steps 1–4 cannot tell them apart, and v2 paired them in row order; when the test deleted the first of such a pair, the copy of the second paired with the first, and direction agreement dropped although no direction had changed.

Unpaired gold claims are misses; unpaired model claims are spurious. An unpaired gold claim and an unpaired model claim on a shared sentence, under different criteria, form one criterion error (§8.2).

The same pairing serves every comparison: model–gold, model–second coder, author–second coder, main run–rerun, main run–date-blind run.

### 4.2 Precision, recall, F1 (§7.2)

- Per criterion: TP (pairs), FP (unpaired model claims), FN (unpaired gold claims); P, R and F1.
- A criterion with fewer than 20 gold claims gets its counts and confusion matrix only, and is left out of the overall figure. The count is always shown.
- Overall: see §9 D3.
- Intervals: Wilson 95% for P (n = model claims) and R (n = gold claims); for F1 see §9 D4.
- The scoring set is every gold claim (row 64). On the double-coded subset, also the agreed claims only: gold claims the second coder paired by §4.1 and, for the direction figures, gave the same label.

### 4.3 Direction and attribution, on paired claims (§7.4; row 59)

- Direction: per-cent agreement and a 6 × 6 confusion matrix; the same collapsed to sides (hike side, `neutral`, cut side, `no_direction`).
- Attribution: per-cent agreement and a 7 × 7 matrix.
- Both overall and per criterion (with the n ≥ 20 rule).
- α for both, as in §4.5.

### 4.4 Typology (§8.2; §7.2)

Each discrepancy gets one type:
- **miss**, **model-only claim**, **criterion error** (§4.1);
- on paired claims: **direction error**, split into a **side** error and a **grade** error; **attribution error**.

Also reported:
- For every direction error, the **first node at which the two paths part** (thesis texts K7).
- **Expected location** of criterion errors (§7.2, fixed 26.10): the share falling on A1/A2, A4/A8 and A5 against A1, A2, A3, against the share expected if errors fell evenly over all criterion pairs; and within-pillar against cross-pillar (row 95).
- **Exclusions beside the typology** (new, descriptive; §9 D12): model-only claims on sentences the gold standard excluded, by exclusion reason; misses on sentences the model excluded. This shows how much of the error lies on the exclusion boundary (q19). It uses the exclusions both arms already record.
- **Split or merged passages** (row 92): a claim of one arm whose sentences overlap two or more claims of the other arm on the same criterion. Counted.
- The typology is built from criteria with at least 20 gold claims; the others are listed case by case (§7.2).
- *Clarified 14.11, analysis step 2:*
  - A discrepancy is one error, so one pair can carry a direction error and an attribution error.
  - Overall direction and attribution agreement use all paired claims; per-criterion figures and the typology follow the 20-claim rule.
  - A criterion error is counted under the reference claim's criterion; a model-only claim under its own.
  - Criterion errors with `other` are counted apart from the expected-location figures, which cover the 105 pairs of the fifteen criteria.
  - A claim over several exclusions counts under the exclusion sharing most sentences with it; ties go to the earliest.

### 4.5 Krippendorff's α (row 92)

- **Criterion:** one binary variable per criterion, over every sentence of the double-coded documents (the sentence carries a claim on that criterion or not); nominal.
- **Direction:** on paired claims; nominal on six labels; ordinal on the five graded labels, leaving out any pair where either side is `no_direction`.
- **Attribution:** on paired claims; nominal.
- Two coders, no missing values, from the coincidence matrix (Krippendorff 2004, ch. 11). Pooled over the subset, never per meeting.
- **Interval:** document bootstrap, 95% percentile interval, and the share of replicates below 0.667. Judged on the lower bound: reliable ≥ 0.800, tentative ≥ 0.667, unreliable below. The lowest α is stated as the reliability of the data. α is computed before any adjudication.
- **Checks of the code:** the published examples in Krippendorff (2004, ch. 11) reproduced exactly; agreement with the `krippendorff` package on random data; agreement with the nominal α already in `analyses.py`.

### 4.6 The double-coded subset (rows 83, 64; §0.5 rows 16, 19)

- Three comparisons on the same claims and the same matching: author–second coder (the human benchmark), model–author (RQ1), model–second coder.
- Differences between them with 95% intervals from a **paired** bootstrap: every comparison uses the same resampled documents in each replicate.
- Each figure on all claims and on agreed claims only (row 64).

### 4.7 Re-run stability and date-blind movement (§7.5, §7.6)

- **Re-run:** main run against rerun on the 80 gold documents, paired by §4.1: share of claims paired, and direction agreement on pairs. Not as a difference in F1.
- **Date-blind:** main run against the date-blind run on the same 80 documents, measured the same way. Plus, for each paired claim whose label changed, whether it moved **towards the realised decision** (§9 D6).
- Both reported overall, by the probe groups and by the release-date group (§0.5 row 41).
- **Noise baseline (new, §9 D6):** the date-blind movement is read against the re-run movement, because two ordinary runs already differ (the live test of 14.11 showed it on one invented document).

### 4.8 Verification counts (§7.5; row 72)

- Rejected rows per run and per criterion (schema failures and span failures).
- Forced branches per criterion and per arm.
- Per attribution type, the share of directional claims pointing the way rates moved, at meetings where they moved; Wilson intervals; no comparison for a type with fewer than 20 directional claims (row 72). Reported only; never used to set weights.

### 4.9 Metric response test (§7.5)

Run on copies of the frozen gold standard, before any model output is scored. Each copy gets one error type at rates 0, 10, …, 100%, with repeats (§9 D5). Each copy is scored against the original by the RQ1 code.

| Error added | Must fall steadily | Must stay flat |
| --- | --- | --- |
| claims deleted | recall, F1 | precision; direction agreement on pairs |
| claims added on sentences without one | precision, F1 | recall |
| criterion swapped | precision, recall, F1 | — |
| direction moved to the other side (claims with a side) | direction agreement, side agreement, both α | P, R, F1 |
| direction moved by one grade, within its side | direction agreement, nominal α, ordinal α | side agreement, P, R, F1 |
| multi-sentence claims split | precision, F1 | recall |

"Steadily" means: the mean over repeats never rises from one rate to the next (a tolerance for ties at 0 is allowed). "Flat" means: unchanged at every rate. The test passes only if every cell holds. The result is logged (`metric_response`), and `rq1` refuses to score a model run until a passing entry exists. The development run before the freeze uses the codebook-pilot coding of 2025-04-17 (no model output exists for it), with counts only on screen.

### 4.10 Adjudication sheet (row 86)

- One row per discrepancy on the eight gold meetings. The two codings appear as A and B in a random order (seed, §9 D5), with only span, criterion, direction and attribution, inside the coding-text view with the window around the sentence.
- The adjudicator records one of four: the model departs from the codebook; the gold standard does; both are defensible (a codebook gap, listed); both depart.
- Counts per category and per criterion beside F1. F1 against the adjudicated reference only as a sensitivity figure. On the double-coded subset: whether "gold departs" falls more often where the second coder agreed with the model (row 83).
- The sheet is built only after F1 has been computed and logged.

---

## 5. RQ2: the decision model

### 5.1 Local priorities (§6.3.2; row 61)

- Each directional claim with value v gives support: hike max(v, 0)/2; cut max(−v, 0)/2; hold 1 − |v|/2.
- A criterion's local priorities are the average of its claims' support, weighted by **source weights** (§5.2).
- A criterion with no directional claim gets 1/3 each and is flagged **absent** (no claims) or **uninformed** (only `no_direction`). The distribution of labels is written per criterion and meeting, so a contested criterion stays visible (§6.2; row 89).
- `other` claims never enter.

### 5.2 Draws (§6.3.3; rows 62, 63, 65, 66, 71)

Made once by `analysis draws`, stored in the data folder as one file with its SHA-256, and read by every run and by the R check.

| Draw | Size | Distribution | Use |
| --- | --- | --- | --- |
| Criterion weights | 10,000 × 15 | flat Dirichlet | main analysis |
| Criterion weights, hypercube | 10,000 × 15 | independent U(0, 1) | §8.4 check |
| Criterion weights, level by level | 10,000 × (3 + 8 + 5 + 2) | flat Dirichlet over pillars, then within each pillar | §8.4 check |
| Source weights | 10,000 × 7 | ordered by rank (§9 D7) | main analysis |
| Leaning value | 10,000 × 1 | U(0, 1) | §8.4 check |

Seeds in §9 D5. The checks use the same N and seeds as the thesis says ("the number of draws and the seed are unchanged"). Every meeting and both arms use the same rows.

### 5.3 Synthesis and outputs (§6.3.4)

- For each draw: the score of an alternative is the weighted sum of its local priorities (distributive mode). The highest score ranks first. **Ties share the first rank equally** (and the lower ranks the same way), so the acceptabilities sum to one. The share of draws ending in a tie is reported.
- Per meeting and evidence set:
  1. first-rank acceptability of cut, hold, hike;
  2. central weight vector of each alternative, with its number of draws; not interpreted below 500 draws;
  3. contribution of each criterion: acceptability of the realised decision minus that with the criterion set to 1/3; and the leading criterion (largest positive contribution, "none" if none is positive; §0.5 row 18);
  4. rank acceptabilities, 3 × 3;
  - the result under equal weights 1/15, as a single-point reference (its source weights: §9 D13);
  - by pillar (§9 D8).

### 5.4 Rungs and the Brier score (§7.2, §7.3)

| Rung | Distribution |
| --- | --- |
| 1 | point mass on hold |
| 1b | point mass on the previous decision (before July 2022: hold) |
| 2 | decision model on gold evidence |
| 2b | decision model on the second coder's evidence, at fully double-coded meetings (row 91) |
| 3 | decision model on model evidence, for each extraction run |
| 4 | the SMA distribution (from October 2023), by the bin rule of §0.5 rows 5 and 9 |
| 5 | the poll's modal set, 1/m on each of its m outcomes (row 140); also without tied meetings |

**Rung 5 under analysis v2 (24.11.2026; decided by the author before any model output on commentary).** D12, fixed before any poll body was read, accepts a poll that states at least the majority view and the number of respondents; v1 used a poll only with all three counts. v2 brings rung 5 in line with D12: a poll with all three counts gives its modal set as in v1; a poll with partial counts or the majority only (deviation from D12 of 24.11, `collection/deviations.md`) gives its registered modal outcome probability 1 (`pipeline.polls`). Nothing else changes. Rung 5 is reported under v2, over all recorded polls, as the main figure, with two checks: v1's rule (complete counts only), and without the five poll-alert meetings (2025-09-11, 2025-10-30, 2025-12-18, 2026-03-19, 2026-07-23).

Brier score: Σ (pₖ − oₖ)² over cut, hold, hike, per meeting, and the mean per rung. `sma.py` is checked by reproducing the `modal` and `p` columns of `meeting_dataset.md` exactly at all 24 meetings from October 2023.

### 5.5 RQ2 summaries (§0.5 rows 13, 17, 18, 20, 41)

- Per meeting: modal decision in rungs 2 and 3; acceptability of the realised decision in each and the difference (3 − 2); Brier scores; near-tie in rung 2 (two leading acceptabilities less than 0.10 apart).
- Mean signed and mean absolute difference. **Small gap:** same modal decision at 7 or more of 8 meetings **and** mean absolute difference below 0.10. The code prints the verdict with the inputs beside it.
- For both extraction runs (row 69). If the two runs give different modal decisions at a gold meeting, the code writes `runs/modal_comparison.csv` (meeting_id, main_run_id, rerun_id, main_modal, rerun_modal), which `extraction` reads to allow the 8 extra re-runs; their spread is then reported.
- Every summary for all eight and without 14 September 2023 (row 17); a summary that crosses its threshold with and without it is flagged.
- Leading criterion per arm; "criteria in opposite directions"; "same decision, different reasons" (row 18).
- Change meetings against continuation meetings, and by decision type (row 20).
- The groups of §0.5 row 41 (recalled / do-not-know) and the release-date group.

### 5.6 Model-only analyses, 34 meetings

- The full model run with each criterion's contribution; A4's contribution at tightening and holding meetings (§0.5 row 4).
- A1 claims by direction at cut, hold and hike meetings (row 15).
- Change against continuation meetings (row 20).
- Criteria without directional evidence beside the acceptability of the realised decision (row 89).
- The local priorities of every criterion at every meeting, written to a file for the §8.1 trajectory chart.

### 5.7 Checks (§8.4 and the quiet-period check)

Each check is a named variant: it changes one thing and holds everything else identical (criteria, claims, draws, seeds).

| Check | What changes | Arms | Source |
| --- | --- | --- | --- |
| Risk-only terminals at ±2 | claims whose path ends on a "Risk only…" row score ±2 instead of ±1 | both | §8.4; the list of rows is printed for the author before the freeze |
| Leaning counts fully | `leaning_*` gives all its support to its side | both | row 61 |
| Leaning value sampled | the leaning share drawn U(0, 1) per draw | both | row 66 |
| Level-by-level weights | pillar draws, then criterion draws | both | row 62 |
| Hypercube weights | independent U(0, 1) weights | both | row 65 |
| Ideal mode | each criterion's priorities divided by their largest | both | §8.4 |
| Uniform source weights | all seven types weigh the same | both | row 71 |
| Without ECB speakers | the four `ecb_*` attribution types removed; the share removed per meeting reported | both | row 70 |
| Exact repeats once | a span recurring word for word (after §2.5 normalisation) in another selected document of the same meeting counts once | both | §8.4; q20 |
| Quiet period | runs (1) main ranks 1–10; (2) main ranks 1 to 10 + q; (3) main plus quiet; thresholds of §0.5 rows 3, 7, 25 | model | §0.5 rows 3, 7, 25, 35 |
| SMA-deadline subset | documents before the deadline day; the model-arm check with the first ten pre-deadline stories | both / model | row 112 |
| Coder mix (optional) | 1,000 mixes of the two coders' claims, sentence by sentence | hand | row 94 |
| Second model (optional) | another pinned model's run as rung 3 | model | row 60 |

*Clarified 14.11, analysis step 7:*
- **Risk-only terminals at ±2** cover every row whose branch name begins "Risk only" (26 rows) and C2's two "Observed without consequence" rows, L2a.3 and L2b.3: a skew of risks asserted with no response drawn, the risk claims the §5.4.3 departure concerns. The 28 rows are listed in `analysis/risk_only_rows.md`.
- **Quiet period:** a verdict per measure, (a) the modal outcome of run (1) changes at 2 or more meetings, (b) the mean absolute change in the acceptability of run (1)'s modal outcome exceeds 0.20. For each, whether (3) against (1) crosses it and whether it moves more than (2) against (1). The quiet period is credited if at least one measure that (3) against (1) crosses also moves more under (3) than under (2); a crossed measure that moves no more is credited to volume. Both measures' verdicts are reported, with the change in the acceptability of the realised decision.

### 5.8 Verifying the decision model (§7.5)

- **Hand-solvable cases**, for example two criteria and two alternatives, where first-rank acceptability equals the share of the weight interval on which one alternative scores higher; a meeting with all criteria flat (every draw a three-way tie, acceptabilities 1/3); a meeting with one unanimous criterion.
- **Draws against their distribution:** each flat-Dirichlet weight is Beta(1, 14) (a Kolmogorov–Smirnov test on each column); the hypercube columns are U(0, 1); source weights always respect the order.
- **Independent implementation:** `checks/smaa_r_check.R` reads the stored local priorities of every draw (they vary with the source-weight draws) and the stored criterion-weight draws and recomputes the acceptabilities with the R package `smaa`. Without ties they must agree to rounding error; tied meetings are compared separately (§6.3.4). The script records R's version and `citation("smaa")`, which fills "van Valkenhoef [year]" in §7.5.
- None of these uses real evidence (§9 D10).

---

## 6. Freeze and gating

- **`analysis-freeze`**, once: refuses unless every test passes and the R check agrees; then logs `analysis_freeze` in the registry log with the commit, the SHA-256 of every file in `analysis/`, of `config.py`, of the draws file, and of the R script and its output. Recommended **before `gold-freeze`** (§9 D11).
- **Gates:**
  - `metric-response` (official run) refuses before `gold_freeze` and before `analysis_freeze`;
  - `rq1` refuses before `analysis_freeze`, and refuses to score a model run until a passing `metric_response` entry exists;
  - `rq2` refuses before `analysis_freeze`; rung 2 needs `gold_freeze`; rung 3 needs a finished main run;
  - `adjudication-sheet` refuses until RQ1 has been computed and logged;
  - every command refuses on uncommitted code, as `extraction` does.
- **After the freeze**, a change to the analysis is a new version: a new `analysis_freeze` entry with its reason, results written under the new version, and both versions reported (as the thesis requires for every rule fixed in advance).

---

## 7. What this needs from elsewhere

1. **Extraction step 6** grows: besides the volume-control documents, it registers and builds the coding texts of the **SMA-check documents** (the first ten pre-deadline stories, where they are not documents yet), at the meetings of §9 D9, so the main run extracts them.
2. **Polls** (D12) recorded before rung 5 runs.
3. **The SMA files** committed to `meeting_dataset/sma/`.
4. **The second coder's sheet** in the same columns as the gold sheet (later, with his guide).
5. **R and the `smaa` package** installed on the author's computer.
6. **Thesis:** new §0.5 rows for the decisions in §9 (they are pre-registrations); §7.5 "[year]" filled from the R check; the empty §8 tables produced by `report` from invented data, so their columns are fixed before any result exists (§8 instructions).

---

## 8. Build plan (Claude Code, from 15.11, beside D19 and gold coding)

1. `config.py`, `meetings.py`, `sma.py` (SMA files into the repository; test: `modal` and `p` reproduced at all 24 meetings), the deadline file for `sma_subset`.
2. `evidence.py`, `match.py`, `rq1.py` on invented claims, with tests for the hard matches (two claims on one sentence; a claim over three sentences against two over one each; ties).
3. `alpha.py` and the bootstrap, checked against Krippendorff's examples and the `krippendorff` package.
4. `metric_response.py`; a development run on the 2025-04-17 pilot coding, counts only.
5. `draws.py`, `decision.py`, `rungs.py` with the hand-solvable cases and the distribution checks.
6. The R check.
7. `variants.py`, `report.py`: the §8 tables, empty, from invented data, for the thesis.
8. `adjudication.py`; coder mix (optional).
9. The author reads the printed `config.py` values and the risk-only list; `analysis-freeze`.

No step uses gold claims, model output on commentary, or the decision model on any real evidence.

---

## 9. Decisions for the author

**D1. `other` claims.** Recommended: they take part in matching, so that "A1 in one arm, `other` in the other" on one sentence is one criterion error rather than a miss and a spurious claim. F1 is computed over the fifteen criteria; `other` gets its own counts. Never in the decision model. *Alternative:* leave `other` out of matching entirely; then an `other` against a criterion counts twice.

**D2. Two claims with the same criterion and the same sentences** (a sentence with two speakers, codebook "two positions in one sentence"). The rule of row 118 cannot tell which pairs with which. Recommended: pair by the same attribution type, because the codebook separates such claims by their speaker; count how often this is used. *Alternative:* pair by row order, which is arbitrary and can turn two agreements into two disagreements. *(v3, 25.11: where the attribution type is the same too, the same direction decides before row order (§4.1 step 5), after the v2 metric response test showed row order doing exactly that.)*

**D3. The overall F1.** Recommended: micro-F1 (pooled counts over the criteria with at least 20 gold claims) as the headline, macro-F1 beside it. *Alternative:* macro as the headline, which weighs rare criteria as much as common ones.

**D4. The interval for F1.** §7.2 says Wilson for every per-criterion figure, and its worked numbers are Wilson at p = F1. F1 is not a simple proportion, but it can be written as one: F1 = TP / (TP + ½FP + ½FN). Recommended: Wilson with n = TP + ½(FP + FN), stated in §7.2. *Alternative:* the document bootstrap, as for α; more honest about claims clustering in documents, but §7.2's numbers would change.

**D5. Fixed numbers** (named after their rows, as the project's other seeds are):
- draws: N = 10,000; criterion weights seed 63 (main, hypercube and level by level alike); source weights seed 71; leaning values seed 66;
- every document bootstrap: 10,000 replicates, seed 92, the same resamples for the paired comparisons;
- metric response test: rates 0–100% in steps of 10, 20 repeats per rate, seed 7;
- adjudication A/B order: seed 86; coder mix: 1,000 mixes, seed 94.

**D6. Date-blind movement: a noise baseline and a direction.**
- Recommended: read the date-blind change against the change between the main run and the rerun on the same 80 documents. Two ordinary runs already differ, so movement under date removal means something only if it exceeds that.
- "Towards the realised decision": at a hike meeting the value rises; at a cut meeting it falls; at a hold meeting its absolute value falls. Changes to or from `no_direction` are counted apart.
- This adds to §0.5 row 41 and is pre-registered now.

**D7. Source weights.** §5.4.5 says the magnitudes are "sampled subject to the ordering" but not how. Recommended: per draw, a flat Dirichlet over the seven types, sorted so that rank 1 gets the largest. This is how SMAA usually turns a ranking of weights into samples, and it matches the criterion-weight prior. *Alternative:* seven independent U(0, 1) values, sorted; this gives more even weights.

**D8. Results by pillar.** §6.3.3 says the hierarchy "is used to report results by pillar" but not how. Recommended: each pillar's contribution, computed like a criterion's (all its criteria set to 1/3). *Alternative:* report nothing by pillar and delete the phrase.

**D9. SMA-check documents.** Recommended: at the 24 meetings with an SMA distribution (from October 2023), where rung 4 exists. They must be registered and extracted in the main run (§7 item 1). *Alternative:* all 34 meetings, which adds extraction where no comparison can use it.

**D10. No real evidence before the freeze.** Recommended: the decision model is not run on any real evidence before `analysis-freeze`, not even the pilot coding. The RQ1 code is developed on invented claims, and its metric response test on the pilot coding, which no model has read. *Alternative:* try the decision model on the pilot coding; it would show a result for a meeting whose decision is known, at a time when the model can still be changed.

**D11. When to freeze.** Recommended: before `gold-freeze`. Then no analysis choice can follow the gold standard either. Gold coding takes about 7–10 days from 19.11, which leaves time.

**D12. Exclusions beside the typology (new, descriptive).** Recommended: report model-only claims that fall on sentences the gold standard excluded, by exclusion reason, and misses on sentences the model excluded. Both arms already record exclusions, so it costs nothing, and it shows how much of the error sits on the boundary between an argument for a decision and an expectation of it (q19), the error the live test pointed to. *Alternative:* leave exclusions out of RQ1.

**D13. Source weights in the single-point reference.** §6.3.4 reports a result under equal criterion weights as "a single-point reference", but the source weights are sampled, so it is not one point. Recommended: equal criterion weights with the expected values of the sampled source weights. Under D7 these are the rank-order centroid weights, (1/7) Σ from j = k to 7 of 1/j for rank k (0.370, 0.228, 0.156, 0.109, 0.073, 0.044, 0.020). *Alternative:* equal source weights too, which is the uniform-source-weight check rather than a reference for the main specification.

