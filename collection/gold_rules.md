# Rules for gold coding, fixed before any gold document is known (11.11.2026)

Decided by the author on 11.11.2026, before any gold meeting was screened or ranked. This replaces the per-meeting gold sheets set up on 10.11.2026, to follow thesis §0.1 row 76: hand coding in random order, with dates and meeting identifiers masked in the coding view.

## 1. Documents

- At each of the 8 gold meetings (`meetings_windows.csv`, `gold = true`): the selected main-period documents, ranks 1 to k, with k = 10 from the pilot (`pilot_results.md` §2). k = 10 is the D7 cap, so these are the main-period documents with status `selected`.
- Quiet-period documents are not hand-coded. Protocol D9: the quiet-period set "is used only in the model-only quiet-period check, never in the main analysis"; D7 calls the volume control "Model only, like the quiet-period check itself". Thesis §0.1 row 79 and the amendment of 08.11.2026 (§0.5 row 35): the check runs on model-extracted evidence only, and the quiet-period set is never hand-coded.

## 2. Order

- One order for all gold documents together: `random.Random(76).shuffle` over their sorted document IDs.
- Meetings are mixed, and no meeting is shown: the order, the claims sheet and the timing sheet hold document IDs only, and no file is named after a meeting (thesis §0.1 row 76; protocol D13, the coding view without date or meeting).

## 3. Timing

- The order is drawn once, after all 8 gold meetings are screened and ranked (`claims/claims_cli.py gold-order`, which refuses while any gold meeting is unranked).
- It is stored in the data folder (`work/gold_order.csv`) with its SHA-256 in the registry log entry `gold_order`. It is never redrawn.

## 4. Replacements (D8)

- A document that fails eligibility on its full text is excluded with `exclude-after-read`. It keeps its place in the order.
- Its reserve, the next document D8 selects, is added at the end of the order, in the order the replacements arise (`gold-order --add-replacements`). Each addition is logged with the order's new SHA-256 (`gold_order_append`).

## 5. Codebook and trees

- Codebook v1.2 (`extraction_codebook/extraction_codebook_v1.2.md`) and `decision_trees/trees_v1.1.md`, at the SHA-256s recorded at the freeze (registry log entry `codebook_freeze`). The claims check refuses gold sheets until that entry exists, and while either file differs from it.

## 6. Files (data folder)

| File | What it is |
| --- | --- |
| `work/gold_order.csv` | position, document_id; the stored order |
| `coding/claims_gold.xlsx` | the gold claims sheet: claims and exclusions tabs, in the stored order |
| `work/gold_timing_sheet.csv` | start and end time, minutes, counts and codebook gaps per document, in the stored order |
| `coding/claims_gold.csv`, `coding/exclusions_gold.csv` | written by `check --gold` |

## Amendment (13.11.2026): position numbers only

Decided by the author on 13.11.2026, before any gold document was opened. The gold order itself (`work/gold_order.csv`, SHA-256 in the registry log entry `gold_order`) does not change.

- **What the coder sees.** Every file the coder uses names a document by its position in the gold order (1, 2, …), never by a document ID, candidate ID or story ID.
- **Why.** The screening exports in `work/` (`{meeting}_texts/` folders and sheets) pair document IDs with meetings. A coder who saw a document ID in the gold files could find its meeting there, which §2 and thesis §0.1 row 76 rule out.
- **Where the coder's files are.** One folder, `coding/gold/`:
  - `claims_gold.xlsx`: claims and exclusions tabs keyed by `position` (a dropdown of positions), and a `help` tab with what each column takes;
  - `gold_timing_sheet.csv`: position, view file, date, start and end time (UTC), break minutes (whole minutes, empty means none; added 14.11.2026, before any gold document was opened), minutes (end - start - break, filled by the check), a D8 code and note, the counts, and codebook gaps;
  - `views/NNN.txt`: a copy of each coding view (protocol D13), named by its three-digit position, its first line "Position NNN". Anything in a copy that would name the document or a date is replaced by "[removed]" and counted.
- **The key.** `work/gold_order.csv` maps positions to documents; it and every other file with document IDs or hashes (the claims and exclusions CSVs written by the check, the coding texts and their SHA-256s) stay outside `coding/gold/`. `claims check --gold` and `gold-d8` map positions through the key and check the hashes against it, and report problems by position only. Totals per meeting (`--by-meeting`) are refused until every position has its times.
- **D8.** A replacement gets the next position number and its own view file (§4).
- **Superseded.** The sheets built on 12.11.2026 named documents by ID. Nothing had been entered in them (0 claim rows, 0 exclusion rows, no times); they are kept in `coding/_superseded_2026-11-13/`.
