# Rules for the D19 screening re-check, fixed before the sample is drawn (14.11.2026)

Decided by the author on 14.11.2026, before the sample was drawn. Protocol v1.0 D19 is unchanged: 2025-04-17, 2024-10-17 and 2026-04-30; hand decisions only, from the first decision logged for each candidate; 25 candidates first judged eligible and 25 first excluded, each drawn with a new `random.Random(19)` over sorted candidate IDs, a smaller stratum taken whole; at least seven days after the last of their first decisions, that is, from 18.11.2026, 20:33 UTC.

## 1. Why the sheet shows what the screening sheet showed

A disagreement should mean that screening is unstable, not that the second reading saw less (or more) than the first. So each item is shown exactly as the coder saw it in the screening export, with every decision left out.

## 2. How the re-check is run

- **The draw:** `registry_cli.py analysis d19-sample --meetings 2025-04-17 2024-10-17 2026-04-30`. It draws as above and logs `d19_sample` with the strata and the sheet's SHA-256. It is run once; the sheet is never rewritten.
- **The sheet:** `work/d19/d19_recheck.csv` (data folder), one row per drawn item, sorted by candidate ID.
  - The columns of the screening export, in the same order, taken from the unfilled export of the item's meeting (`work/{meeting}.csv`): what the coder saw then, including the version proposals shown at the time.
  - `doc_type`, `exclusion_code`, `duplicate_of`, `link` and `note` empty, and an empty `reason` column.
  - The 2025-04-17 export was made before the `link` column existed; its items get the column, empty.
  - The item's full cleaned text is copied to `work/d19/texts/`, and `text_file` points there.
  - No column holds a first decision, and the sheet does not show the stratum.
- **Context:** the three unfilled exports are copied to `work/d19/context/`, their texts to `work/d19/context_texts/`, with `text_file` pointing to the copies. They hold no decisions (checked before the copy; an export with one is refused). They let an item be read beside the other rows of its meeting, as in screening.
- **Filling it in:** each row gets a `doc_type` (eligible) or an `exclusion_code` (excluded), never both, with `duplicate_of` for E6, and a short `reason`. The first decisions, the filled screening sheets and the reasons files are not opened while the re-check is done.
- **The rules used:** the screening guide (`collection/screening_guide.md`) as committed on 13.11.2026 (commit `6512a13`, SHA-256 `292b790679aacf9d96983c0b36eca997d3b9144fd90547cf9b215c8a58217fd1`), and protocol v1.0 D3-D6.

## 3. Agreement

- `registry_cli.py analysis d19-agreement --meetings 2025-04-17 2024-10-17 2026-04-30` reads the sheet: eligible if `doc_type` is filled, excluded if `exclusion_code` is filled; a row with both or neither is an error.
- Reported as protocol D19 states (eligible versus excluded, and the type among items judged eligible both times; per-cent agreement and Krippendorff's α, nominal; overall and per stratum), and twice (commit `ff54b1a`): for all items, and without the items whose document the author has coded (the 15 pilot documents of 2025-04-17 and the gold documents), with the number left out.
- Each disagreement is written to `work/d19/d19_disagreements.csv`: candidate ID, kind (eligible versus excluded, or type), first decision, second decision, second reason. It is not printed.

## 4. Classifying the disagreements

Afterwards, each disagreement is classified as one of:

- **a reading or precedent dated after the first decision:** the second decision follows a guide rule, a screening guideline or a decision at another meeting that was recorded after the item's first decision (the guide's commit history and the registry log give the dates);
- **the same rule decided differently:** the rule that decides the item was in force at the first decision, and the two decisions differ.

## 5. Order

Gold coding starts after the re-check: once the sheet is filled and `d19-agreement` has run.
