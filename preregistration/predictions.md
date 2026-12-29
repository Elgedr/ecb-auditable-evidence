# Predictions and rules fixed before each run (short version)

This is a short, plain-language version of the predictions, written on 29 November 2026, after the runs. Each original row was written before the run it concerns, on the date shown, and is kept by the author. This version keeps every row, with its number, date, figures and thresholds, in fewer words. Row 4 holds the prediction on growth and activity (A4) that Section 9.4 of the thesis cites; it is quoted word for word.

Dates are in 2026.

---

**1 · 08.08 · Representation sub-study**
- Predicted: the table format wins on traceability; the wiki format loses contested criteria.
- Would change my mind: the wiki keeps ≥X% of source attribution, keeps contested criteria and is stable under reordering. The objection is then conceded.

**2 · 15.08 · Opaque-agent rung**
- Predicted: competitive accuracy, but almost no traceable evidence.
- Would change my mind: at least 80% of the agent's reasoning traces to verbatim text. The auditability claim is then weaker than stated.

**3 · 25.08 · Quiet-period check**
- Run: every claim is tagged by whether it was published in the seven days before the meeting. The full pipeline runs twice, with all claims and without the quiet-period ones; everything else is identical.
- Predicted: little movement (after Gnan & Rieder 2023). The modal outcome stays the same at every meeting, and the acceptability of the modal outcome moves by less than 10 points on average.
- Would change my mind: the modal outcome flips at 2 or more meetings, or the acceptability moves by more than 20 points on average. Quiet-period material then carries decision-relevant signal, and the corpus rule changes to exclude it by default.

**4 · 21.09 · The full decision model on all corpus meetings, with each criterion's contribution to the acceptability of the decision taken**
- Predicted (word for word): "**A4 `growth_activity` will contribute little to — or work against — the acceptability of the decision actually taken, particularly at tightening and holding meetings.**" Basis: in the traversal, 7 of 11 A4 claims leaned towards easing, 6 of them at meetings where rates were raised or held, and none said weak activity was lowering inflation. Under the single mandate, growth enters the decision only through inflation.
- Would change my mind: A4 claims spread across directions in line with the decisions, or removing A4 does not lower the acceptability of the decision at tightening meetings. The traversal pattern was then an artefact of the six Accounts sampled.

**5 · 30.09 · Which meetings were contested (SMA)**
- Run: all 34 meetings are classed as contested or not from the SMA results (question 1.2, first row only, measure MEAN, units PR; rounds matched to meetings by the SMA dates file). Cut = all negative bins, hold = the 0 bps bin, hike = all positive bins. A meeting is contested if its largest probability is below 75. If fewer than four meetings are contested at 75, the threshold is 80. Both thresholds were fixed before any value was seen.
- Predicted: four to ten contested meetings, mostly at turning points.
- Would change my mind: the contested meetings are almost all among the 13 development meetings. This is then a limitation, and those meetings' results are reported apart.

**6 · 30.09 · Amendment to row 5**
- Run: the question row 5 uses does not exist in SMA rounds before late 2023. The switch round is the first whose questionnaire has the question; from then on, row 5 applies. Before it, the probabilities are built from the old format: the chance of the next change times the chance it comes at this meeting. This multiplies averages, so it is an approximation. If the old files give no probability for the meeting date, the timing percentiles decide: uncontested if the 75th percentile is at or before the meeting, or the 25th is after it. Seen before this row was written: December 2023, June 2024 and July 2022.
- Predicted: few contested meetings, possibly fewer than four even at 80, because the ECB signalled its decisions heavily; any contested meetings near the end of the tightening cycle.
- Would change my mind: fewer than four are contested even at 80. Contestedness is then dropped as a selection stratum and reported only. The threshold is not lowered further.

**7 · 30.09 · Amendment to row 3**
- Run: the corpus now ends at the start of the quiet period, so the check runs the other way: the main analysis leaves quiet-period documents out, and the check adds them back.
- Predicted: unchanged; little movement.
- Would change my mind: row 3's thresholds. The default is then not reversed; a large effect is reported as a finding and a limitation.

**8 · 01.10 · Result of rows 5 and 6**
- All 34 meetings classed. Switch round found: September 2023, from file labels only (a departure from row 6). Old format, 9 meetings: all uncontested. New format, 25 meetings: 3 contested at 75, so the threshold is 80, which gives 4: 14 Sep 2023 (37.9), 17 Oct 2024 (76.3), 17 Apr 2025 (65.9) and 30 Apr 2026 (74.9). Two of the four are development meetings. September 2023 puts 33.2 on a cut at the last hike.
- Against the predictions: row 5 expected 4–10 at turning points. Result: 3 at 75, 4 at 80, only one at a turning point.
- Decision: contestedness is kept for selection. September 2023's SMA figures are flagged as unreliable for RQ3.

**9 · 01.10 · Correction to row 8**
- The switch round is October 2023, not September: the question wording changed then, though the file labels did not. Row 6's rule would have caught this. September 2023 is a transition round, classed afterwards as contested from its percentiles. The counts do not change.
- Consequence: the SMA gives a distribution only from October 2023, so the ten meetings before it have no SMA comparison.

**10 · 01.10 · Amendment to rows 1 and 2**
- Neither will be run, for lack of time. Their predictions stay recorded and are reported as not run. If time remains, row 2 runs first.

**11 · 05.10 · RQ1: the model against the gold standard at the 8 gold meetings**
- Run: claims are matched by sentence and criterion; direction is compared on matched claims.
- Predicted: direction agreement of about 65% (α about 0.45): above Ornithologist's 51% (Jones 2025), below the 80% two-coder agreement on the A5 tree. Disagreements mostly on B1 and B6, and on conditional or risk claims in A1, A7 and C2.
- Would change my mind: below 51%, the trees and the prompt are examined before the model is blamed. Above 80%, this points to shared-origin bias (one author wrote the codebook, the prompt and the gold standard) and is reported as such, not as a strength.

**12 · 05.10 · Amendment to row 10**
- If time remains, the extensions run in this order: a second-model run; a blind two-coder test of the B1 tree; the opaque-agent arm.

**13 · 09.10 · RQ2: rung 2 against rung 3 at the 8 gold meetings**
- Run: the decision model on hand-coded and on model-extracted evidence, everything else identical. Per meeting: the modal decision, the acceptability of the decision taken, their difference and the Brier scores. No significance test. **Small gap** = the same modal decision at 7 or more of 8 meetings **and** a mean absolute change below 0.10. A changed decision where rung 2's two leading acceptabilities are less than 0.10 apart is a near-tie change. The rule follows Pradhan et al. (2019).
- Predicted: the same modal decision at 7 of 8 meetings; a mean signed change of about −0.03 (between 0 and −0.05), lower in rung 3, because missed claims leave criteria at 1/3; the biggest changes at the contested meetings 14 Sep 2023, 17 Oct 2024 and 30 Apr 2026.
- Would change my mind: different decisions at 2 or more meetings, or a mean change above 0.20. The extraction then changes the results materially, and each changed meeting is traced to its claims.

**14 · 10.10 · Amendment to rows 3 and 7 (reasoning only)**
- Gnan & Rieder's finding concerns counts of breaches, not their content, and Fanta (2026) finds that quiet-period tone predicts the decision. The market anchor is also no longer used. Row 3's prediction is therefore held with less confidence. Thresholds unchanged.

**15 · 10.10 · A1 claims by decision**
- Predicted: at cut meetings, neutral A1 claims outnumber cut-side ones, because staff projections already assume the cuts.
- Would change my mind: cut-side A1 claims outnumber neutral ones at cut meetings.

**16 · 18.10 · Amendment to row 11**
- The human benchmark is the agreement between the author and the second coder, on the same claims.
- Predicted: model–author agreement at or below author–second coder agreement; model–author and model–second coder within 10 points of each other.
- Would change my mind: model–author more than 10 points above model–second coder. This is shared-origin bias, reported as such.

**17 · 19.10 · Amendment to rows 11 and 13 (reporting only)**
- 14 September 2023 was used in development and is a gold meeting. It stays in every pre-registered figure, is marked in every table, and each summary is also given without it.
- If a figure crosses its threshold only with or only without that meeting, both are reported and the result is called sensitive to it.

**18 · 19.10 · Amendment to row 13 (reporting only)**
- Criterion contributions are compared between rungs 2 and 3 at every gold meeting: the leading criterion in each rung, and the criteria whose contribution changes sign. The same decision with a different leading criterion is "same decision, different reasons" (after Hilscher, Mugerman and Raviv 2026).
- Predicted: the same leading criterion at 7 or more of 8 meetings, usually C1 or A1.
- Would change my mind: "same decision, different reasons" at 2 or more meetings. RQ2 is then reported with that caveat.

**19 · 21.10 · Amendment to row 16**
- On the double-coded subset, model–second coder agreement is compared with author–second coder agreement (after He et al. 2025), with paired bootstrap intervals.
- Predicted: model–second coder at or below author–second coder, within [10] points.
- Would change my mind: model–second coder more than 10 points higher, with an interval excluding zero. The author's coding is then the outlier.

**20 · 22.10 · Change meetings**
- Run: the acceptability of the decision taken at the 9 change meetings, against the 25 continuation meetings; also by decision type. Descriptive only.
- Predicted: lower at change meetings, in both arms, because rare events are harder to infer (Krippendorff 2004). On the model run, the mean at the 9 change meetings is below that at the 25 others; at the gold meetings, it is below the continuation mean at 2 or more of the 3 change meetings.
- Would change my mind: change meetings score at or above continuation meetings. This is then reported as a finding.

**21 · 26.10 · Values for rows 11, 13, 16 and 19**
- Fixed before any document was collected. The near-tie margin equals the small-gap threshold (0.10). The 10-point margin is about the smallest difference the double-coded subset can resolve (intervals of roughly ±6 to ±11 points). Row 16 now also requires an interval excluding zero.

**22 · 01.11 · Metadata exclusion rule (protocol §10)**
- A rule that excludes candidates by their subject and RIC codes, to save hand screening.
- It is adopted only if it excludes no eligible story at any of the three test meetings. One false exclusion rejects it.

**23 · 01.11 · Cleaning check across Reuters' two markup formats (protocol §11)**
- Before screening, the cleaning diagnostics are compared between the old and the new format, within headline groups of at least 30 documents.
- Every document-level failure is reviewed. Within a group, a review is triggered if the median share kept differs by more than 0.05, the median share of link words by more than one point, or the share of empty or very short texts by more than two points. Only a cleaning cause changes the rule.

**24 · 01.11 · Recall of the ECB topic tag (C6, protocol §12)**
- Six weekdays (seed 6). A word search without the tag; its untagged results are screened blind with the tagged ones. Miss share = eligible untagged / all eligible, with a 95% Wilson interval.
- Below 5%: a minor limitation. 5–15%: a material one. Above 15%: the corpus is described as ECB-tagged coverage, not all coverage of the ECB. The query is not changed in any case.

**25 · 01.11 · Amendment to rows 3, 7 and 14: a volume control**
- Three runs at all 34 meetings: (1) main ranks 1–10; (2) main ranks 1 to 10 + q; (3) ranks 1–10 plus the q quiet-period documents.
- The quiet period gets credit for a change only if (3) against (1) crosses a row 3 threshold and moves more than (2) against (1). Otherwise the change is put down to the number of documents.

**26 · 02.11 · Prediction for row 24**
- Predicted: a miss share of at least 5%, possibly above 15%, mostly market reports; at most one preview, sources story or interview missed.
- Would change my mind: a miss share below 5%, or two or more previews, sources stories or interviews missed. The latter would be the main finding.

**27 · 03.11 · Note to rows 24 and 26**
- The body test was negative, so the word search matches headlines only (M = 34, T = 76, U = 5). The miss share is a lower bound.

**28 · 03.11 · Result of row 22**
- The rule would remove 1 of 16,890 candidates, and none at the test meetings. Not adopted, because it saves no screening. All candidates are screened by hand, or by the E5 rule.

**29 · 03.11 · Not used** (an empty row).

**30 · 07.11 · Threshold for market documents (protocol D5)**
- All 5 eligible market documents of 2025-04-17 are coded in the pilot with the 10 selected documents, in one random order.
- Market stays eligible if its mean number of claims per document is at least half that of the selected non-market documents. Otherwise market documents are excluded (E8) at every meeting. Computed once. With five documents, the test is weak.

**31 · 08.11 · Note on references**
- Protocol v1.0 renumbered its sections: §10 is now §5, §11 is §6 and §12 is §7.

**32 · 08.11 · Amendment to row 23 (the check as run)**
- Run on 06.11, as protocol v1.0 §6 states. It adds two failure types, a sample of 100 per format above 100 cases, and which losses in short items are not errors. A RIC code left in a text is always fixed. Thresholds unchanged.

**33 · 08.11 · Result of row 23**
- 16,960 texts. Three review rounds found no text removed that should have stayed. Four fixes removed leftover codes, addresses and boilerplate. Closed on 07.11.

**34 · 08.11 · Amendment to row 28**
- The mechanical E5 rule was adopted. Alerts with 100 or more words (1,098 of 2,912) are screened by hand instead; 3,571 rows stay automatic E5.

**35 · 08.11 · Amendment to rows 3, 7 and 25 (wording only)**
- The quiet-period set is chosen by the same rules as the main set (ranks 1–10, no reserve). The check runs on model-extracted evidence only.

**36 · 12.11 · Note to row 30 (timing)**
- Row 30 was committed on 08.11 at 14:42 UTC, after 2025-04-17 was ranked. The ranking shows no claim counts, and no pilot document had been coded, so it could not inform the threshold.

**37 · 10.11 (logged 12.11) · Result of row 30**
- Market documents: a mean of 5.8 claims; selected non-market documents: 10.3. Ratio 0.563, so market stays eligible. Close to the line, and based on five documents.

**38 · 12.11 (logged 14.11) · D19 re-check: items already read in full**
- Some sampled items may have been coded, so their second decision may rest on memory. Agreement is reported for all 50 items and without the coded ones.
- Predicted: agreement on the coded items at least as high as on the others.
- Would change my mind: agreement on the others is clearly lower. The lower figure is then the one discussed.

**39 · 14.11 · How the D19 re-check is run, fixed before the draw**
- 25 items first judged eligible and 25 first excluded, from three meetings (seed 19). Each item is shown as in its screening sheet, without the decisions. Agreement is reported as D19 states, and without the pilot and gold documents. Each disagreement is classed as a later reading or as the same rule decided differently. Gold coding starts after the re-check. No first decision is changed.

**40 · 14.11 · Date-blind run on the 80 gold documents**
- Only written dates are removed, by a rule tested on invented sentences and frozen before the main run. Reported: the share of claims that change, and how many changed labels move towards the decision taken.
- If they mostly move towards it, this is discussed as possible leakage.

**41 · 14.11 · Leakage: results split by what the model recalls**
- The knowledge probe, run on 14.11 before any model output on commentary existed, gave the decision and its size correctly at all 16 meetings up to 6 June 2024, and said "do not know" at all 18 meetings from 18 July 2024. Every per-meeting result is also given for the three gold meetings it recalled (2022-10-27, 2023-09-14, 2024-03-07) and the five it did not (2024-07-18, 2024-09-12, 2024-10-17, 2026-04-30, 2026-09-10).
- Predicted: no clear difference between the two groups.
- Would change my mind: labels move under date removal mainly at the recalled meetings, towards the decision taken. This is reported as leakage; three and five meetings illustrate rather than test.

**42 · 14.11 · Date-blind movement against a noise baseline**
- The main run is compared with the date-blind run and with a re-run, which is the baseline. A changed label moves towards the decision if its value rises at a hike, falls at a cut, or moves towards zero at a hold. The difference between the change rates gets a 95% bootstrap interval.
- Predicted: no more changes under date removal than between ordinary runs, and no lean towards the decision.
- Would change my mind: more changes, with an interval excluding zero, leaning towards the decision at the recalled meetings. This is reported as leakage.

**43 · 23.11 · Result of rows 38 and 39 (D19 re-check)**
- Eligible against excluded: 49 of 50 agree (α = 0.960). Type: 22 of 25 (α = 0.846). Without the 5 pilot or gold items: 44 of 45 (α = 0.956); type 17 of 20 (α = 0.787). All 4 disagreements are the same rule decided differently. One would have changed a selection at 2026-04-30. No first decision is changed.
- Row 38's prediction held. Type α without the coded items is below 0.800.
- The original lists this row twice; the second copy adds the time of the classification (19:19 UTC).

**44 · 23.11 · Deviation from row 39: gold coding began before the re-check**
- Positions 1–54 were coded on 21–22.11, before the re-check, and 55–80 on 23.11, after it. The two gold documents in the D19 sample are among the five items left out of the second figure, which is therefore unaffected. Nothing is redone.

**45 · 24.11 · Result of rows 24, 26 and 27 (C6)**
- 81 items screened blind. Miss share 0.125 (4 of 32; 95% interval 0.050–0.281). After the author's revision: 0.156. Counting versions once: 0.125 to 0.167. All four missed stories are market reports.
- Row 26's prediction held. Under row 24, this is a material limitation. Two counts are above 15%, so the corpus is described as ECB-tagged Reuters coverage.
