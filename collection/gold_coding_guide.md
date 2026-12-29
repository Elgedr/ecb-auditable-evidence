# Gold coding guide

The rules are fixed in `collection/gold_rules.md` (commit `5ef6baa`, with the amendment "positions only", `e071145`). This guide says how to apply them. Coding uses the frozen codebook v1.2 (`extraction_codebook/extraction_codebook_v1.2.md`), `criteria/criteria_v1.0.md` and `decision_trees/trees_v1.1.md` (thesis §0.1 row 138).

**Start on 19.11, after the D19 re-check** (thesis §0.5 row 39).

## What gold coding is for

You code 80 Reuters documents: the ten selected main-period documents of each of the eight gold meetings. They come in one random order, and no file says which meeting a document belongs to. Your coding is the reference that the model's extraction is compared with (RQ1), and the hand-coded arm of the comparison ladder (RQ2). The time you take per document is part of the results (the cost of each arm).

Code as you coded the pilot: carefully, one document at a time, in the order given. At the pilot's median of 14 minutes a document, the 80 take about 19 hours.

## Five rules that hold throughout

1. **Open only the folder `~/thesis-data/coding/gold/`.** The folder above it, `coding/`, holds the stored coding texts and the original views, named by document ID. The work folder pairs document IDs with meetings. The key from positions to documents is `work/gold_order.csv`. Don't open any of these until gold coding is frozen.
2. **No language model in the coding.** Don't paste a gold sentence into Claude or any other model, and don't ask how to code one (thesis §5.5). Questions about the sheet or a command are fine. A question about the codebook goes into `codebook_gaps`, and you decide it yourself.
3. **The codebook is frozen.** Where it doesn't decide a case, choose the closest reading, code it, and write the point in `codebook_gaps`. Never change the codebook, the criteria or the trees during gold coding.
4. **Don't go back.** Once a document is finished, don't change it because of something you learn later; write what you learned in `codebook_gaps`. You may only fix the slips the check reports.
5. **Times in UTC.** Lisbon is on UTC in winter, so your clock time is UTC. Write the date as `YYYY-MM-DD` and the times as `HH:MM`.

## Your files (all in `coding/gold/`)

| File | What it is | What you do in it |
| --- | --- | --- |
| `gold_timing_sheet.csv` | One row per position, in the order to code them | Date, start time, end time, breaks; a D8 code and note if needed; codebook gaps |
| `views/001.txt` … `080.txt` | Each document's coding view: the headline (context only), then the sentences numbered S1, S2, … | Read |
| `claims_gold.xlsx`, tab **claims** | One row per claim | Code claims |
| same file, tab **exclusions** | One row per excluded sentence (the schema gap log) | Record what codebook §6 excludes |
| same file, tab **help** | What each column takes | Look up |

Edit the timing sheet in a tool that saves plain UTF-8 CSV with commas, or ask Claude Code to make an .xlsx copy and convert it back. **Close both files before you ask Claude Code to run a check**; the commands refuse while a file is open.

Keep beside you: codebook §3 (the procedure), §4 (what a claim asserts), §5 (attribution), §6 (exclusions), §7 (shared words), §8 (edge cases), §9 (worked examples); `criteria_v1.0.md`; `trees_v1.1.md` (use the tables, not the pictures).

## What changed since the pilot (codebook v1.2, trees v1.1)

You coded the pilot with the v1.2 draft and trees v1.0. The frozen versions add these rules (thesis §5.4.6):

- **Excluded material and a claim in one sentence:** record the expectation in the exclusions tab, and code the claim from its own words (§3 step 4).
- **A reason and a policy conclusion in one sentence:** code it once, under the reason's criterion, through its tree's policy-stance branch. Add a C1 row only when no branch matches the argued move (§3 step 11).
- **Inflation "slowing" or "rising" with no position against the target:** A1 has branches for this now (L1.6–L1.8).
- **C1, a move argued with no force or size stated:** take the "none stated" branch on that side.
- **A hypothetical *would*:** if the condition can still happen, the claim asserts a present risk, with or without *if*. Only a condition contrary to fact gives `no_direction` (§4).
- **A dated realised print** (for example "inflation was 2.4% in March") is not an A1 claim. A2 codes realised underlying measures.
- **Two positions in one sentence:** one row each, each with its own speaker.
- **A forecast of the decision from outside the Council** is excluded. A Council member's own view of the next move is C1.
- **A speaker of unknown affiliation** is `external_unnamed`, unless the text places them in or near the Council.
- **Repeats:** a remark repeated in another document is coded again. Within one document, a paraphrase of a quote it also gives is not coded.
- **New column `forced_branch`:** `yes` when no branch fits and you take the closest. Say why in `note`.
- **Dropped:** q20 and q21. **Kept:** q19.

## For each document

### 1. Start
Take the next position in the timing sheet. Write `date_utc` and `start_utc`.

### 2. Read the whole document once (codebook §3 step 1)
Don't code while reading the first time. The headline is context only: no claim is coded from it.

**If the full text shows the document should not be in the corpus (D8).** A selected document can still fail when read in full: it is not about ECB monetary policy (D3), it is a Reuters poll (E4), it is not text (E5), it is not in English (E1), and so on. Then:
- don't code it;
- write `d8_code` (one of E1, E3, E4, E5, E7, E8, E9) and a short `d8_note` saying why;
- write the end time;
- ask Claude Code to run `gold-d8`. It excludes the document and adds the next one in the meeting's order at the end of your list, with a new position and view file. You code that one after position 80.

**If the document looks like a version of one you have already coded** (the same report, shorter or longer), code it normally. Write `VERSION? position N` in `codebook_gaps`. Don't use D8 for this: versions are settled after gold coding (thesis §0.1 row 146).

### 3. Go through it sentence by sentence (codebook §3 steps 2–12)
For each sentence, decide which case it is:

**a) Not a claim:** procedural text, background, a past decision recited, a market move reported as such, or nothing that bears on the rate decision (§3 step 3). Nothing to write.

**b) Excluded (§6):** a market or analyst expectation of the rate path or the decision, a Reuters poll figure, or a refusal to comment. Write one row in the **exclusions** tab: `position`, `sentences` (for example `S5`), `reason`, and `q19 = yes` if it is a boundary case.

**c) A claim:** write one row in the **claims** tab:
1. `position`, and `sentences`: `S7`, or `S7-S8` if the claim needs two consecutive sentences. Pick numbers; never retype the text.
2. `criterion`: what the sentence is **about** (`criteria_v1.0.md`; §7 for shared words).
3. Work out what the claim asserts (§4).
4. `tree_path` and `direction`: follow the criterion's tree in `trees_v1.1.md`, and write the nodes and rows as `L1.3 > L2b.1`. The label you reach is the `direction`. If no branch fits, take the closest, set `forced_branch = yes`, and say why in `note`.
5. `attribution_type`: who makes the claim, not who wrote the article (§5). In a layered claim, such as "sources say Lagarde told colleagues…", code the weakest link: `ecb_source_unnamed`.
6. If the same sentence asserts something about another criterion, or a second position, add another row with the same `sentences`.

**d) A claim that fits no criterion:** `criterion = other`, leave `tree_path` and `direction` empty, and say in `note` what it is about.

**`q19 = yes`**, in either tab, when you can't tell whether the sentence predicts the decision (excluded) or argues for it (C1). Code it as the codebook says, and mark q19.

### 4. Check
Close the files and ask Claude Code to run `claims check --gold`. It reports problems by position. Fix every error and run it again until there are none. The clock keeps running while you fix.

### 5. Stop the clock
When the check shows no errors, write `end_utc`. If you took a break in the middle, write its length in `break_minutes`. Leave `minutes` empty: the check fills it.

In `codebook_gaps`, list every point where the codebook didn't tell you what to do, one short line each, separated by `;`.

### 6. Next document
Go to the next position. Finish each document in one sitting if you can, and take breaks between documents.

## When all 80 are done (and any D8 replacements)

1. Run `claims check --gold` once more over everything. It must show no errors, and every position must have its times.
2. Claude Code freezes the gold standard (`gold-freeze`, below): it records the SHA-256 of the sheet, the claims and exclusions files and the timing sheet in the registry log. **No model output on commentary is seen before this point** (thesis §0.1 row 87).
3. Then, and only then:
   - the two version cases left over from screening are decided (§0.1 row 146);
   - the counts per meeting (`--by-meeting`) are run;
   - the prompt pilot starts.

## Before you start: done

Two tool additions were made on 14.11, before any gold document was opened (commit `215b103`, checked by Claude chat):
- the `break_minutes` column (minutes = end − start − break);
- the `gold-freeze` command, which runs once and refuses until the check passes and every position has its times.

The timing sheet, still empty, now has SHA-256 `5a344b51b33952b46ad2e6861cfdb8bfa76cd6d61c94a35ec4777a9676eab9b2`; the claims sheet is unchanged (`0945077e…225ad633`).
