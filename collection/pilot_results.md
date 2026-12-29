# Pilot results, 2025-04-17

Hashes and counts only; no Reuters text. The coding is in the data folder.

## 1. Freeze (10.11.2026)

The pilot coding files were frozen at 2026-11-10T21:13:07Z (registry log entry `pilot_freeze`). They are not edited from now on; any correction goes in a separate file.

| File (in the data folder) | SHA-256 |
| --- | --- |
| `coding/claims_pilot_2025-04-17.xlsx` | `4d2c0683da86fce6bf181277f53947e7bdb8fc84a29605b384235a6fe112bd2b` |
| `coding/claims_pilot_2025-04-17.csv` | `8a1202c8baa5faa300bd3f1e3943f34ee06fa259de47b5fa6b296791882e38a1` |
| `coding/exclusions_pilot_2025-04-17.csv` | `4bf7db861e1071338109f6438533450af0925fa49aaf29d4ebf06ba568148298` |
| `work/pilot_sheet_2025-04-17.csv` | `9896a4b4ab9ad4cc9dfcf15c6464983e92dd409bef64823e0175efb40fb6b13a` |

The counts were filled by `claims/claims_cli.py check` (commit `000c11b`), which reported no errors. q19 counts the rows of both tabs (pilot_rules.md §5).

| Position | Document | Claim rows | Span verified | Other | Excluded | q19 | q20 | q21 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `doc_49ff84fe2f` | 8 | 8 | 0 | 3 | 0 | 0 | 0 |
| 2 | `doc_6f26840a82` | 6 | 6 | 0 | 3 | 0 | 0 | 0 |
| 3 | `doc_668225500e` | 7 | 7 | 0 | 4 | 1 | 0 | 0 |
| 4 | `doc_4902c55f55` | 1 | 1 | 0 | 2 | 0 | 0 | 0 |
| 5 | `doc_619257bb2e` | 3 | 3 | 0 | 2 | 0 | 0 | 0 |
| 6 | `doc_f78fab956e` | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| 7 | `doc_8113e5b608` | 6 | 6 | 0 | 0 | 0 | 0 | 0 |
| 8 | `doc_b288a8de0d` | 14 | 14 | 0 | 3 | 0 | 0 | 0 |
| 9 | `doc_547b520aa3` | 15 | 15 | 0 | 9 | 2 | 1 | 0 |
| 10 | `doc_83877531a0` | 20 | 20 | 0 | 6 | 0 | 0 | 1 |
| 11 | `doc_0382aef34b` | 7 | 7 | 0 | 3 | 0 | 0 | 0 |
| 12 | `doc_7f718e0c6c` | 17 | 17 | 0 | 1 | 0 | 1 | 0 |
| 13 | `doc_58111a3707` | 5 | 5 | 0 | 0 | 4 | 0 | 0 |
| 14 | `doc_862f23f577` | 3 | 3 | 0 | 2 | 2 | 0 | 0 |
| 15 | `doc_7bfade5878` | 16 | 16 | 0 | 1 | 0 | 1 | 0 |
| | **Total** | **132** | **132** | **0** | **39** | **9** | **3** | **1** |

## 2. Minutes, k, the D5 rule and totals (10.11.2026)

Computed from the frozen files of section 1; nothing in them was changed.

### Minutes

Times as written in the pilot sheet, which records no date. For every document the minutes equal end − start.

| Position | Document | Start | End | Minutes |
| --- | --- | --- | --- | --- |
| 1 | `doc_49ff84fe2f` | 20:20 | 20:36 | 16 |
| 2 | `doc_6f26840a82` | 20:36 | 20:50 | 14 |
| 3 | `doc_668225500e` | 20:50 | 21:06 | 16 |
| 4 | `doc_4902c55f55` | 21:06 | 21:21 | 15 |
| 5 | `doc_619257bb2e` | 21:21 | 21:34 | 13 |
| 6 | `doc_f78fab956e` | 21:34 | 21:48 | 14 |
| 7 | `doc_8113e5b608` | 21:48 | 22:00 | 12 |
| 8 | `doc_b288a8de0d` | 22:00 | 22:11 | 11 |
| 9 | `doc_547b520aa3` | 22:11 | 22:26 | 15 |
| 10 | `doc_83877531a0` | 22:26 | 22:40 | 14 |
| 11 | `doc_0382aef34b` | 22:40 | 22:51 | 11 |
| 12 | `doc_7f718e0c6c` | 22:51 | 23:05 | 14 |
| 13 | `doc_58111a3707` | 23:05 | 23:17 | 12 |
| 14 | `doc_862f23f577` | 23:17 | 23:29 | 12 |
| 15 | `doc_7bfade5878` | 23:29 | 23:43 | 14 |

### k (pilot_rules.md §1)

- m, the median minutes over the pilot documents that stay eligible after the D5 rule (all 15, below): **14**.
- k is the largest whole number up to 10 with 8 × k × 14 ≤ 1,200: 8 × 10 × 14 = 1,120, so **k = 10**. The floor (k ≥ 6) is not needed.

### The D5 market rule (pilot_market_rule.md)

Claims are claim rows that pass the span check, all criteria, including other and no_direction (all 132 pass). Words are the documents' word counts (cleaned text, D20).

| Document | Candidate | Period, rank | Group | Claims | Words | Claims per 100 words |
| --- | --- | --- | --- | --- | --- | --- |
| `doc_49ff84fe2f` | C11234 | main 48 | market | 8 | 591 | 1.35 |
| `doc_6f26840a82` | C11272 | main 12 | market | 6 | 455 | 1.32 |
| `doc_668225500e` | C11161 | main 24 | market | 7 | 536 | 1.31 |
| `doc_4902c55f55` | C11348 | quiet 6 | market | 1 | 572 | 0.17 |
| `doc_0382aef34b` | C11316 | quiet 9 | market | 7 | 453 | 1.55 |
| `doc_7f718e0c6c` | C11295 | main 1 | selected non-market | 17 | 480 | 3.54 |
| `doc_f78fab956e` | C10971 | main 2 | selected non-market | 4 | 165 | 2.42 |
| `doc_619257bb2e` | C11296 | main 3 | selected non-market | 3 | 245 | 1.22 |
| `doc_862f23f577` | C11111 | main 4 | selected non-market | 3 | 186 | 1.61 |
| `doc_7bfade5878` | C11235 | main 5 | selected non-market | 16 | 391 | 4.09 |
| `doc_58111a3707` | C11100 | main 6 | selected non-market | 5 | 100 | 5.00 |
| `doc_547b520aa3` | C10980 | main 7 | selected non-market | 15 | 785 | 1.91 |
| `doc_83877531a0` | C11187 | main 8 | selected non-market | 20 | 531 | 3.77 |
| `doc_8113e5b608` | C11110 | main 9 | selected non-market | 6 | 106 | 5.66 |
| `doc_b288a8de0d` | C11183 | main 10 | selected non-market | 14 | 517 | 2.71 |

- Mean claims per market document: 29 / 5 = **5.8**.
- Mean claims per selected non-market main-period document: 103 / 10 = **10.3**.
- Ratio: 5.8 / 10.3 = **0.563**, at least 0.5. **Decision: market stays eligible at every meeting**; no E8, no ranking redone.
- Claims per 100 words (reported only): market 1.11 pooled (mean per document 1.14); selected non-market 2.94 pooled (mean per document 3.19).
- With five market documents the test is weak (pilot_market_rule.md).

### Totals

| | Count |
| --- | --- |
| Claim rows | 132 |
| Other | 0 (0% of claim rows) |
| Exclusions | 39 |
| market or analyst expectation of the rate path or decision | 36 |
| Reuters poll | 3 |
| other | 0 |
| q19 (both tabs) | 9 (6 claim rows, 3 exclusion rows) |
| q20 | 3 |
| q21 | 1 |
| Sentences in both tabs | 10 |

Repeat check (reporting only): no pair of claim rows in different documents has identical or nearly identical spans after §2.5 normalisation (difflib ratio ≥ 0.9; highest 0.615). The 3 q20 rows mark reworded repeats (ratios 0.31–0.49 to their targets).

## 3. Forced branches and the distribution of claims (10.11.2026)

From the frozen claims CSV (section 1). The 10 selected main-period documents are ranks 1-10 of the main period; the other 5 are the market documents.

### Forced branches

Claim rows whose note says the branch was forced (the note contains "forced"): **16 of 132 (12.1%)**.

| Criterion | Forced | Claim rows | Share of the criterion |
| --- | --- | --- | --- |
| A1 | 4 | 10 | 40.0% |
| A7 | 3 | 29 | 10.3% |
| A8 | 1 | 10 | 10.0% |
| C1 | 8 | 19 | 42.1% |
| **Total** | **16** | **132** | 12.1% |

### All 15 pilot documents (132 claims)

| Criterion | Claims | Share |
| --- | --- | --- |
| A1 | 10 | 7.6% |
| A2 | 9 | 6.8% |
| A3 | 2 | 1.5% |
| A4 | 28 | 21.2% |
| A5 | 6 | 4.5% |
| A6 | 4 | 3.0% |
| A7 | 29 | 22.0% |
| A8 | 10 | 7.6% |
| B1 | 4 | 3.0% |
| B3 | 0 | 0.0% |
| B4 | 2 | 1.5% |
| B5 | 0 | 0.0% |
| B6 | 1 | 0.8% |
| C1 | 19 | 14.4% |
| C2 | 8 | 6.1% |
| other | 0 | 0.0% |
| **Total** | **132** | 100% |

| Direction | Claims | Share |
| --- | --- | --- |
| hike_supporting | 5 | 3.8% |
| leaning_hike | 18 | 13.6% |
| neutral | 38 | 28.8% |
| leaning_cut | 58 | 43.9% |
| cut_supporting | 8 | 6.1% |
| no_direction | 5 | 3.8% |
| **Total** | **132** | 100% |

| Attribution | Claims | Share |
| --- | --- | --- |
| ecb_institutional | 15 | 11.4% |
| ecb_board_named | 7 | 5.3% |
| ecb_governor_named | 15 | 11.4% |
| ecb_source_unnamed | 15 | 11.4% |
| external_named | 22 | 16.7% |
| external_unnamed | 9 | 6.8% |
| journalist | 49 | 37.1% |
| **Total** | **132** | 100% |

Criterion × direction:

| Criterion | hike_supporting | leaning_hike | neutral | leaning_cut | cut_supporting | no_direction | Total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 0 | 1 | 4 | 5 | 0 | 0 | 10 |
| A2 | 0 | 1 | 0 | 6 | 2 | 0 | 9 |
| A3 | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| A4 | 0 | 0 | 1 | 24 | 3 | 0 | 28 |
| A5 | 0 | 2 | 1 | 2 | 1 | 0 | 6 |
| A6 | 0 | 0 | 0 | 2 | 0 | 2 | 4 |
| A7 | 2 | 7 | 11 | 7 | 0 | 2 | 29 |
| A8 | 1 | 5 | 4 | 0 | 0 | 0 | 10 |
| B1 | 0 | 2 | 1 | 1 | 0 | 0 | 4 |
| B3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B4 | 0 | 0 | 0 | 2 | 0 | 0 | 2 |
| B5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B6 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| C1 | 0 | 0 | 8 | 8 | 2 | 1 | 19 |
| C2 | 0 | 0 | 8 | 0 | 0 | 0 | 8 |
| other | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **5** | **18** | **38** | **58** | **8** | **5** | **132** |

### The 10 selected main-period documents (103 claims)

| Criterion | Claims | Share |
| --- | --- | --- |
| A1 | 10 | 9.7% |
| A2 | 9 | 8.7% |
| A3 | 2 | 1.9% |
| A4 | 20 | 19.4% |
| A5 | 4 | 3.9% |
| A6 | 4 | 3.9% |
| A7 | 19 | 18.4% |
| A8 | 9 | 8.7% |
| B1 | 4 | 3.9% |
| B3 | 0 | 0.0% |
| B4 | 1 | 1.0% |
| B5 | 0 | 0.0% |
| B6 | 1 | 1.0% |
| C1 | 18 | 17.5% |
| C2 | 2 | 1.9% |
| other | 0 | 0.0% |
| **Total** | **103** | 100% |

| Direction | Claims | Share |
| --- | --- | --- |
| hike_supporting | 5 | 4.9% |
| leaning_hike | 16 | 15.5% |
| neutral | 24 | 23.3% |
| leaning_cut | 45 | 43.7% |
| cut_supporting | 8 | 7.8% |
| no_direction | 5 | 4.9% |
| **Total** | **103** | 100% |

| Attribution | Claims | Share |
| --- | --- | --- |
| ecb_institutional | 15 | 14.6% |
| ecb_board_named | 3 | 2.9% |
| ecb_governor_named | 13 | 12.6% |
| ecb_source_unnamed | 15 | 14.6% |
| external_named | 12 | 11.7% |
| external_unnamed | 4 | 3.9% |
| journalist | 41 | 39.8% |
| **Total** | **103** | 100% |

Criterion × direction:

| Criterion | hike_supporting | leaning_hike | neutral | leaning_cut | cut_supporting | no_direction | Total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 0 | 1 | 4 | 5 | 0 | 0 | 10 |
| A2 | 0 | 1 | 0 | 6 | 2 | 0 | 9 |
| A3 | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| A4 | 0 | 0 | 0 | 17 | 3 | 0 | 20 |
| A5 | 0 | 2 | 1 | 0 | 1 | 0 | 4 |
| A6 | 0 | 0 | 0 | 2 | 0 | 2 | 4 |
| A7 | 2 | 5 | 5 | 5 | 0 | 2 | 19 |
| A8 | 1 | 5 | 3 | 0 | 0 | 0 | 9 |
| B1 | 0 | 2 | 1 | 1 | 0 | 0 | 4 |
| B3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B4 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| B5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B6 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| C1 | 0 | 0 | 8 | 7 | 2 | 1 | 18 |
| C2 | 0 | 0 | 2 | 0 | 0 | 0 | 2 |
| other | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **5** | **16** | **24** | **45** | **8** | **5** | **103** |

