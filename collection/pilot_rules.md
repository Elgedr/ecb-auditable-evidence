# Pilot rules for 2025-04-17, fixed before any pilot coding (09.11.2026)

The pilot documents and their coding order: `pilot_market_rule.md` (15 documents, `random.Random(30)`).

## 1. Cap for the hand-coded meetings (protocol D7)

- Budget: 20 hours for the author's first coding of the 8 gold meetings. The second coder is not included.
- k is the largest whole number up to 10 with 8 × k × m ≤ 1,200 minutes, where m is the median minutes per document over the pilot documents that stay eligible after the D5 rule.
- Floor (decided 09.11.2026, before any pilot document was opened): k is never below 6, unless k = 6 needs more than 30 hours, that is, unless m is above 37.5 minutes. In that case k is the largest whole number with 8 × k × m ≤ 1,800 minutes. The budget is therefore 20 hours when the rule gives k of 6 or more, up to 30 hours to keep k = 6, and never more than 30 hours.
- The same k applies at every gold meeting and in both arms, as a shorter start of the stored D7 order.
- k is computed once, after pilot coding.

## 2. Codebook

- The pilot is coded with the codebook v1.2 draft at commit `d0e48a2`: `extraction_codebook/extraction_codebook_v1.2.md`, SHA-256 `9ca8107f7cd41e8204e5404f96ce0b38048b51ae142f42828232a4f8ab8af99a`.
- The codebook is not edited during the pilot; every point where it does not decide is logged.
- v1.2 is frozen after the pilot.

## 3. Replacements (D8)

- If a selected main-period document fails eligibility on its full text, it is excluded with `exclude-after-read`.
- The next reserve is coded after position 15, in rank order.
- A market document that fails is not replaced.
- If the next reserve is C11272, a market document already coded in the pilot, it becomes the replacement and is not coded again. It stays in the market group for the D5 rule and counts once in the median minutes. The reserves are not skipped, so the order is the one D8 gives at any meeting.

## 4. The record for each document

- Start and end time, and minutes.
- Claim rows.
- Claims on the q19 boundary (an expectation of the decision versus an argument for it).
- Remarks repeated from another document (q20).
- Attributions that fit no type (q21).
- Codebook gaps.

## 5. Points settled before pilot coding (09.11.2026)

Points where codebook v1.2 (draft, `d0e48a2`) does not decide, settled before pilot document 1 was opened. They are carried into v1.2 when it is frozen after the pilot. Implemented in `claims/` (commit `417928f`).

- **Runs of sentences (§2.5).** A run is joined with single spaces first, then normalised as one text, so step 7 removes only the run's last full stop. As written, §2.5 would make every multi-sentence span fail, although §2.1 allows them.
- **Pilot sheet.** Two columns are added: `claim_rows_span_verified` (the count the D5 rule uses) and `other_rows`. All counts are filled by `claims/claims_cli.py check`, for documents with an end time, and never typed.
- **`span_start` and `span_end`** are counted in the document's coding-text sentences, joined by single spaces. The sentence numbers (S12-S13) are the main locator.
- **`run_type`** is empty for hand-coded rows; its five values describe model runs.
- Exclusions tab (added 09.11.2026, commit 7aeaea3, before any pilot document was coded). Excluded material (codebook §6) is recorded in the exclusions tab with its sentences and reason; it produces no claim row. The pilot sheet has an excluded_rows column after other_rows. The q19 count is the q19 rows of both tabs together: claims coded as arguments for the decision, and sentences excluded as expectations of it. The D5 count uses claim rows only.
