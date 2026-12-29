# Deviations from protocol v1.0

Protocol v1.0 (frozen 05.11.2026) is never edited. Each change after the freeze is recorded here with its date, commit and reason, and in the thesis (§0.1).

## D4, alerts with a full text (07.11.2026, commit `a8d4f79`, logged before any screening sheet was applied)

An urgency-1 row with 100 or more words of cleaned text is screened by hand instead of automatic E5.

- **Reason:** D4 assumed an alert has no text. 1,098 of 2,912 alert rows had 100+ words, all at new-format meetings, so the automatic exclusion would have fallen only on the 2025 strategy regime.
- **Effect:** 1,098 rows to the coder; 3,571 rows stay automatic E5 (alerts without a full text and stories of 1–99 words).
- Thesis §0.1 row 124.

## C11, counting false version links (reporting only) (08.11.2026, commits `4b5be5a` and `2b77ddb`)

The false-link share is different / (same + different), from the screener's link judgement, instead of v1.0's rejected / (confirmed + e6_other_kept + rejected).

- **Reason:** eligibility is checked before versions, so a row can be the same story and still be E3 or E5, and v1.0's rejected counts those accepted links as false.
- **Timing:** the change was made after the 2025-04-17 counts were seen; the screening notes of 07.11 already recorded those 25 links as accepted.
- Both figures are reported; for 2025-04-17, 0 of 32 (new) and 31 of 38 (v1.0).
- Missed links are as in v1.0: E6 without a proposal plus E6 after ranking (D8).
- No screening decision changed.
- Thesis §0.1 row 132.

## D12, poll alerts with a full text, and partial counts (24.11.2026, 21:19 UTC; commit `204448e`)

Deviation from D12 (24.11.2026, 21:19 UTC, decided by the author before any poll alert's body was read): a new-format alert headed 'REUTERS POLL-' with a stored text of 100 words or more counts as the story on D12's second route ('stories only'), as the D4 deviation of 07.11 treats alerts with a full text. Where several share one text, the one whose headline names this meeting's decision is used. Affects 2025-09-11, 2025-10-30, 2025-12-18, 2026-03-19, 2026-07-23. Rung 5 is reported with and without these five. Also: where a story states only some counts, the others are left empty and n_respondents is the total the story gives.

- **Code:** `add-poll` takes `--respondents` and leaves an unstated count empty (never 0); `--majority` records a story that states the majority view but no counts, with a note. The modal outcome with partial counts is the outcome whose stated count is more than half of the total (commit `204448e`).
- **Analysis:** rung 5 under analysis v2 uses every recorded poll; v1's rule (all three counts) is reported as a check (analysis/DESIGN.md).
- Registry log: `protocol_deviation`, 24.11.2026.

## Analysis v3, matching tier 5 (§7.2, row 118; 25.11.2026, 00:58 UTC; the commit that adds this entry)

Decided by the author on 25.11.2026 at 00:58 UTC, after the v2 test failed (metric_response 00:48:10Z) and before any model output is compared with the gold standard. Cause, found on the gold standard alone: 8 pairs of gold claims share document, criterion, sentences and attribution but differ in direction. Tiers 1–4 cannot tell them apart, so tier 5 pairs them in row order; when the test deletes the first of such a pair, the copy of the second pairs with the first, and direction agreement drops although no direction changed.

- **Change:** a new tier 5 in the matching rule: among claims still tied after tier 4, as many pairs with the same direction as possible. Row order becomes tier 6 and decides only between claims tied on direction too. Tier 5 is the lowest tier of the integer weights, so no tier 1–4 total changes: P, R and F1 are as under v2. `direction_range` is unchanged (over claims tied after tier 4). New count `direction_groups`; `row_order_groups` now counts ties on direction too (analysis/DESIGN.md §4.1, D2).
- **Analysis:** analysis v3; the metric response test is run again on v3.
- The decision time is the time of this commit.

## Analysis v4, comments only (10.12.2026, 18:01 UTC; commit `3e1120a`)

Decided by the author on 10.12.2026, after the results of RQ1 and RQ2 were known, when the code was prepared for the public repository. Only comments and docstrings in the analysis code were shortened.

- **Change:** none in the code. The freeze covers the same 41 files as v3. 26 Python files differ from v3, and each parses to the same code once docstrings are set aside (comments are not part of the parsed code). No other file changed, so `analysis/DESIGN.md`, `checks/smaa_r_check.R` and `requirements.txt` are as in v3.
- **Checks:** the freeze's own checks passed, with the 1,407 analysis tests and the R check on invented meetings. RQ2 run again under v4 gives the v3 results: rung 3's modal decision matches rung 2's at 6 of 8 meetings, and the mean absolute difference in the acceptability of the decision taken is 0.283.
- **Analysis:** the results computed under v3 stand. The analyses run from 10.12 on (the second run, the second coder, the checker) use v4.
- Registry log: `analysis_freeze` v4, 10.12.2026, 18:01:36 UTC, with `--after-gold-freeze`.

## Row 90, the second coder's stopping rule: all four groups used (15.12.2026, 19:10 UTC; logged 19:31 UTC)

Decided by the author on 15.12.2026 at 19:10 UTC, before any matched count was run and before any agreement figure existed.

- **Rule (row 90; decision log row 177):** after each group, the cumulative number of claims matched with the gold standard is computed and logged (`second_matched`); coding stops after the group that reaches N = 113, or on 21.12.2026.
- **What happened:** the second coder coded all four groups (40 documents) on 29 and 30.11.2026, on the author's laptop, without the check between groups. No count was run until all four were coded.
- **Change:** all four groups are used. The counts were then run for groups 1–4 in order, for the record: 83, 136, 167 and 226 matched claims, so N was first reached after group 2. The coding was frozen through group 4 (`second_coder_freeze`, 15.12.2026, 19:32:57 UTC).
- **Reason:** the rule limits the coder's work, which was already done. All four groups give more matched claims and rung 2b at four meetings. The choice was made before the counts and before any agreement figure, so it does not depend on a result.
- **Logging:** the registry entry was written at 19:31:49 UTC, after the four `second_matched` entries (19:21–19:22 UTC); its `logging_note` says so.
- **Also before the freeze:** on 15.12 the author opened both returned claims sheets in Excel, which saved them; nothing was changed, as stated by the author. The training sheet's SHA-256 changed and its counts did not; no hash of the coding sheet exists from before 15.12 (`known_limitation`, 19:31:49 UTC).
- Registry log: `protocol_deviation`, 15.12.2026, 19:31:49 UTC.

## Correction to a figure in v1.0, C16 (07.11.2026)

v1.0 says 16 alerts and 5 stories were not in the archive. Correct: 16 alerts and 1 story. Four more items are listed both as an alert and as a story, so 1 to 5 stories are lost. v1.0's figure counted the index's first row per ID.
