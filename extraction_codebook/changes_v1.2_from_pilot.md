# Codebook v1.2 and trees v1.1: changes from the pilot

**What this file is.** The exact edits that turn the codebook v1.2 draft (`d0e48a2`) into the frozen codebook v1.2, and `trees_v1.0.md` into `trees_v1.1.md`. It is also the change log. Every change answers a gap found in the pilot of 2025-04-17 (coded 09–10.11.2026, frozen in the registry log entry `pilot_freeze`). Pilot cases are cited by document ID and sentence number. No Reuters text is quoted here, and every example sentence below is invented.

**Decided by the author on 10.11.2026,** after the pilot and before any gold-standard document was opened. `criteria_v1.0.md` is not changed.

**A guard: outcome-blindness.** The pilot meeting's decision is known. No change is justified by moving the pilot's evidence towards that decision. Each answers a coding problem: a gap, a forced branch or an inconsistency. New tree branches are symmetric (cut side and hike side alike).

**Pilot rows keep their versions.** The pilot claims were coded with the codebook draft at `d0e48a2` and `trees_v1.0.md`, and they stay valid against those. `trees_v1.0.md` stays in the repository unchanged. `trees_v1.1.md` is a new file. In `trees_v1.1.md`, rows are only **appended** to tables; no existing row is changed or reordered, so every v1.0 path (e.g. `L1.2 > L2b.1`) means the same in v1.1.

---

## Part A - `extraction_codebook/extraction_codebook_v1.2.md`

### A1 Header
Replace the first three lines with:
```
**Version 1.2** 
**Date:** <date of the freeze>
**Frozen:** yes
```
Add before the paragraph "**Changes from 1.1:**":
```
**Changes from the 1.2 draft (pilot of 2025-04-17, decided 10.11.2026):** rules for sentences that mix excluded material and a claim (§1, §3, §6); a reason and a policy conclusion coded once (§3 step 11); repeats (§3 step 12, §8); conditional _would_ (§4); attribution of beliefs, unknown speakers, sources' accounts and paraphrased ECB publications (§5); who speaks decides between an expectation and an argument (§6); `forced_branch` (§2.1) and the hand-arm fields (§2.6); joining a run of sentences and the text the offsets count in (§2.5); `run_type` for model rows only (§2.4); seventeen new edge cases and three revised (§8); two commentary examples (§9). Trees: `trees_v1.1.md`. The full change log, with the pilot case behind each change: `extraction_codebook/changes_v1.2_from_pilot.md`.
```
In the list of referenced artifacts, and everywhere else outside the "Changes from" paragraphs, replace `trees_v1.0.md` with `trees_v1.1.md`.

### A2 §1, after the paragraph "**One sentence may yield more than one claim.** …"
```
**One sentence may hold excluded material and a claim.** The excluded part is logged in the schema gap log (§6); the claim is coded from its own words.
```
*Pilot: the 10 sentences in both tabs, e.g. doc_49ff84fe2f S1, doc_83877531a0 S5.*

### A3 §2.1, add a row at the end of the table
```
| `forced_branch`    | enum   | no                       | `yes` or empty | `yes` when no branch fits and the closest is taken (§3 step 8, §8). Measures how well the trees fit |
```
*Pilot: 16–18 of 132 rows were forced, but recorded only in free-text notes.*

### A4 §2.2
In the `span_start`, `span_end` row, replace "Character offsets" with:
```
Character offsets in the document's sentences joined by single spaces (§2.5); the headline and headings are not counted
```
Add a row after it:
```
| `sentence_first`, `sentence_last` | integer | the match (§2.5) | Numbers of the first and last matched sentences, from 1. The primary locator of the span |
```
*Pilot gap 2 (logged 09.11).*

### A5 §2.4
In the `run_type` row, add after the five values: "Model rows only; empty for hand-coded rows."
*Pilot gap 3 (logged 09.11).*

### A6 §2.5
Replace the paragraph "**Matching.** …" with:
```
**Matching.** The normalised span must equal one normalised sentence, or a run of two or more consecutive sentences joined by a single space and then normalised as one text, so that step 7 removes only the run's last full stop. Part of a sentence does not match.
```
In the first bullet under **Result**, replace "positions in the original document" with "positions in the document's sentences joined by single spaces".
*Pilot gap 1 (logged 09.11): as written, every multi-sentence span would have failed.*

### A7 New §2.6, after §2.5
```
### 2.6 Recorded in the hand arm only

| Field  | Values         | Notes |
| ------ | -------------- | ----- |
| `q19`  | `yes` or empty | In either the claims or the exclusions tab: the coder cannot tell whether the sentence predicts the decision (excluded, §6) or argues for it (C1). Counts how often this boundary arises |
| `note` | text           | Required with `other`, with `forced_branch = yes`, and with an exclusion whose reason is `other` |
```

### A8 §3 Coding procedure
Step 3, add at the end:
```
So do past decisions and earlier guidance recited as background, the history of a series, market moves reported as such (yields, spreads, the euro's level, equities), and named events with no stated state, direction or risk (§8).
```
Step 4, add at the end:
```
Excluded material is logged in the schema gap log. If the same sentence also asserts something about a criterion, that part is coded in steps 5-10 from its own words; its direction never comes from the excluded part.
```
Step 8, replace "if a claim will not route, force the closest branch and log it." with:
```
if a claim will not route, force the closest branch, set `forced_branch = yes`, and say why in `note`.
```
Add after step 10:
```
11. **A reason and a policy conclusion in one sentence.** Code the reason under its criterion, through its tree's policy-stance branch when that branch matches the argued move. Add a C1 row only when no branch matches - for example, a hold argued from a reason whose tree offers only a tighter or a looser stance - or when the sentence argues the move without a reason from another criterion. One argument is not coded twice.
12. **Repeats.** A remark repeated in another document is coded again there; there is no deduplication across documents. Within one document, a paraphrase of a quote that the document also gives is not coded separately when it adds nothing to the quote; the quote is coded.
```
*Pilot: step 11 - doc_49ff84fe2f S11, doc_619257bb2e S7, doc_f78fab956e S3 coded three different ways; doc_58111a3707 S1. Step 12 - repeat check (no near-identical pair across documents; 3 reworded repeats of 132), doc_8113e5b608 S1–S2.*

### A9 §4 Modality
Replace "Strip any _if_, _unless_ or _without_ clause and examine the remaining verb." with:
```
Strip any conditional clause - _if_, _unless_, _without_, _in case of_, _in the event of_, _should_ (as in "should talks fail"), _assuming_, _in an extreme case_ - and examine the remaining verb.
```
Replace the bullet "**Conditional mood** - …" (including its example) with:
```
- **Conditional mood** - _would_ dependent on a condition. Where the condition is a **possible future event** - stated in a clause ("if tariffs are raised, growth would suffer"), carried by a hypothetical subject ("a wider conflict would hurt growth"), or given in the previous sentence - the claim asserts a present risk, as a present modal does. It takes the tree's risk branch, or, where the tree has none (C1), the leaning label of its direction. "If the economy did not pick up, the likelihood would increase that inflation would undershoot" asserts a downside risk to the inflation outlook. Where the condition is **contrary to fact** - "had the Council not raised rates last year, inflation would now be higher" - the claim asserts nothing about the outlook and routes to `no_direction`.
```
*Pilot: doc_6f26840a82 (hypothetical subject in a direct quote; "in an extreme case"), doc_f78fab956e S4, doc_7f718e0c6c S3 and S7, doc_49ff84fe2f S1. The rule no longer depends on grammar: a possible future event takes the same code with or without "if".*

### A10 §5 Attribution, add at the end
```
**Whose statement the claim is.** A belief attributed to market participants ("worries about a trade war grew") is `external_unnamed`. A fact stated in the article's own voice is `journalist`.

**A speaker of unknown affiliation** ("some have argued") is `external_unnamed`, unless the text places the speaker in or near the Council, when it is `ecb_source_unnamed`.

**Sentences inside a sources' account.** Reported speech that continues the account - backshifted, or introduced by "they said" - takes the sources' attribution. Narration in the article's own voice is `journalist`.

**A paraphrase of an ECB publication** ("the Accounts showed that some members argued…") is `ecb_institutional`.
```
*Pilot: the 10 sentences in both tabs; doc_83877531a0 S15 (q21); doc_7f718e0c6c S2, S7, S11, S12; doc_7bfade5878 S5, S7.*

### A11 §6 Exclusions
After the paragraph ending ""Markets expect a 75 basis point increase" is excluded.", add:
```
**Who speaks decides.** A forecast of the decision, or a reading of the Council's communication as signalling a move, is excluded when it comes from outside the Council: markets, analysts, economists, journalists, or a writer speculating about what the Council may do. A Council member's own view of the next move - named, quoted, or reported by sources ("a cut at the next meeting looks more and more likely", "policymakers see room for a pause") - is forward guidance and is coded as C1. An outsider's prediction of the Council's *assessment* ("the ECB will probably judge that the risks have shifted downwards") is excluded with it; its content is not coded as the forecaster's own claim.

**A sentence with excluded material and a claim.** Typical of market reports: "Traders raised bets on further cuts as fears grew that a trade war would weigh on global demand." The expectation is logged; the reason beside it is coded under its criterion, from its own words (§3 step 4).
```
At the end of the paragraph "**Reuters polls of economists.** …", add: "Poll figures quoted inside an article are excluded in the same way."
*Pilot: the 9 q19 rows (doc_547b520aa3 S5, S7; doc_58111a3707 S1, S2; doc_862f23f577 S3, S5; doc_668225500e S6); doc_b288a8de0d S3, S6.*

### A12 §8 Edge cases
Change these rows (matched by their first cell):
- "A claim is anaphoric - …": add at the end of the rule: "The window never supplies a direction the sentence does not state."
- "A claim will not route through its tree": the rule becomes "Force the closest branch, set `forced_branch = yes`, record the path, explain in `note`. Do not revise the tree."
- "A refusal to comment": the rule becomes "Not a claim. Logged in the schema gap log with the reason "refusal to comment", as a meeting-level count."

Add a row after "A sentence asserts claims about two or three criteria":
```
| Two positions on one criterion in one sentence, held by different speakers or groups ("doves… hawks…") | One row per position, each with its own attribution |
```
Add these rows at the end of the table:
```
| A realised inflation figure for a named period ("eased last month", "slowed to 2.4% in May") | A realised print. Headline: no A1 row unless a forward implication is stated (criteria A1, Exclude). Underlying measures and components (core, services) are coded under A2, which concerns current dynamics. A figure compared with forecasts, or a nowcast, is a realised print |
| Inflation described as moving, with no period named ("inflation is slowing", "price pressures are fading") | A1, through L1.6 or L1.7, unless a specific measure is named (A2, tie-break) |
| Inflation described as away from target without its side ("not yet at target") | A1 L1.8 (`no_direction`). Outside knowledge of where inflation stood is never used (§4) |
| Causes given for a realised inflation figure ("fell on lower energy prices", "lower energy prices pushed inflation down") | Part of the print, whatever the grammar: no separate rows, unless a cause is characterised beyond the print, for example as persisting |
| Data for one euro area country (German inflation, French growth) | Coded under the criterion that would apply to the euro area figure |
| Food inflation | A2 when the component's rate or dynamics are described; A6 when the subject is a shock or its origin (weather, harvests) |
| A market move or market indicator (yields, spreads, the euro's level, equities, a market described as calm) | Not a claim. If it concerns the policy-rate path, excluded (§6). A cause given for the move is coded if it characterises a criterion's subject ("after weak data") |
| A change in the euro's value with no stated implication ("the euro has jumped") | B6, through "None stated". The euro's level with no change ("has held steady") is not a claim |
| A named event with no stated state, direction or risk ("tariffs were announced") | Background; no row |
| A global development listed under A7 (tariffs, trade disputes, global demand, supply chains) in commentary about the ECB | Treated as framed as bearing on the euro area outlook (criteria A7) unless the text says otherwise; routed through "None stated" where no effect is stated |
| An external risk said to have receded ("worries about world demand have faded") | A7 L1.3, effect contained (`neutral`) |
| The size of an external shock asserted without its effect on euro area inflation ("the shock is bigger than markets assume") | A7 L1.5 (`no_direction`) |
| A fiscal measure with an effect on growth only | A8 L2a.5 or L2b.5, "None stated" |
| C1: "cautious", with no direction of change argued | C1 L1.3, maintain (`neutral`) |
| Balance-sheet policy said to remain appropriate | C1 L1.3, maintain (`neutral`) |
| Concern about inflation described as low or high ("inflation worries are subdued") | C2: a statement about risk, not about the central path |
```
*Pilot: doc_8113e5b608 (not yet at target; the refusal to comment); doc_83877531a0 S16 and doc_7f718e0c6c S15 (opposite positions, coded inconsistently); doc_668225500e S2, doc_b288a8de0d S2, S4, S9, doc_83877531a0 S1, S2, S13 (prints, causes, national data, food); doc_49ff84fe2f, doc_6f26840a82, doc_4902c55f55 S11, doc_619257bb2e S10, doc_0382aef34b S13 (market moves and indicators); doc_83877531a0 S5 (the euro); doc_4902c55f55 S5, doc_0382aef34b S2, doc_547b520aa3 S9, S25 (A7, A8); doc_8113e5b608, doc_7f718e0c6c S19 (C1); doc_83877531a0 S7 (C2); doc_7bfade5878 S6 (the window). Pilot coding that departed from existing rules: doc_8113e5b608 "not yet at target" forced to above target; doc_7bfade5878 S6, direction taken from the window.*

### A13 §9 Worked examples, add at the end
```
**Commentary: a Council member gives reasons for a move** - invented example

> "A rate cut at the next meeting looks more and more likely because inflation is slowing and wage growth is moderating, Governing Council member Jane Doe said."

| `criterion` | `tree_path`      | `direction`      | `attribution_type`   |
| ----------- | ---------------- | ---------------- | -------------------- |
| A1          | `L1.6 > L2e.1`   | `cut_supporting` | `ecb_governor_named` |
| A5          | `L1.2 > L2b.4`   | `cut_supporting` | `ecb_governor_named` |

The member's own view of the next move is forward guidance, not an excluded expectation (§6). Each reason is coded through its tree's policy-stance branch, and there is no separate C1 row (§3 step 11).

**Commentary: a market report** - invented example

> "Bond yields fell and traders raised bets on further ECB cuts as fears grew that a trade war would weigh on global demand."

Schema gap log: the traders' bets on cuts (§6). Claim row:

| `criterion` | `tree_path`      | `direction`   | `attribution_type`  |
| ----------- | ---------------- | ------------- | ------------------- |
| A7          | `L1.2 > L2b.4`   | `leaning_cut` | `external_unnamed`  |

The yield move is not a claim (§8). The fear belongs to market participants (§5). "Would weigh" carries a possible future event, so it takes the risk branch (§4).
```

---

## Part B - `decision_trees/trees_v1.1.md` (a copy of `trees_v1.0.md`, edited)

### B1 Header
Replace the first three lines with:
```
**Version 1.1** 
**Date:** <date of the freeze>
**Frozen:** yes
```
Add after them:
```
**Changes from 1.0 (pilot of 2025-04-17, decided 10.11.2026):** rows appended only; no existing row changed or reordered, so every v1.0 path keeps its meaning. A1: L1.6-L1.8 and the nodes L2e and L2f. C1: L2a.3 and L2b.3. Rule 3 rewritten for conditional _would_ (codebook §4). Change log: `extraction_codebook/changes_v1.2_from_pilot.md`.
```

### B2 "Four rules apply to every tree", rule 3
Replace rule 3 with:
```
3. **Conditional claims are coded on the main clause** (codebook §4). Strip the conditional clause. A remaining present modal (_could, may, might_) asserts a present risk and is coded. A _would_ whose condition is a possible future event - stated in a clause, carried by a hypothetical subject ("a wider conflict would…"), or given in the previous sentence - also asserts a present risk and takes the risk branch (in C1, the leaning label). A _would_ under a condition contrary to fact asserts nothing. **Reported-speech _would_ with no condition is backshifted future tense and is an assertion.**
```

### B3 A1, append to the table "L1 - What does the claim assert about the projected path…"
```
| **Falling or slowing, or at risk of slowing** - position against target not stated: "inflation is slowing", "price pressures are fading" | L2e |
| **Rising or accelerating, or at risk of rising** - position against target not stated | L2f |
| **Away from target, side not stated** - "not yet at target" | `no_direction` - deviation asserted without its side |
```
Add after the section "L2d - …":
```
### L2e - Slowing, position against target not stated: is a response asserted?

| Branch | Label | Reason |
| ------ | ----- | ------ |
| **Policy stance** - easing asserted as warranted | `cut_supporting` | Slowing asserted as permitting a less restrictive stance |
| **Risk only** - a further slowdown asserted as possible | `leaning_cut` | Downward risk asserted; slowing not stated as occurring |
| **None stated** | `leaning_cut` | Slowing asserted; position against target and persistence not stated |

### L2f - Rising, position against target not stated: is a response asserted?

| Branch | Label | Reason |
| ------ | ----- | ------ |
| **Policy stance** - restriction asserted as required | `hike_supporting` | Rise asserted as requiring a tighter stance |
| **Risk only** - a further rise asserted as possible | `leaning_hike` | Upward risk asserted; rise not stated as occurring |
| **None stated** | `leaning_hike` | Rise asserted; position against target and persistence not stated |
```
*Pilot: A1 had 4–5 of 10 claims forced (doc_49ff84fe2f S11, doc_8113e5b608, doc_b288a8de0d, doc_7f718e0c6c S11, doc_7bfade5878 S9, S11, doc_83877531a0 S15); doc_58111a3707 S1 fell to C1.*

### B4 C1, append to "L2a - More restriction: is force or urgency asserted?"
```
| **None stated** - tightening argued, with no force, size or measure stated | `leaning_hike` | Tightening argued for; force not addressed |
```
Append to "L2b - Less restriction: is force or urgency asserted?":
```
| **None stated** - easing argued, with no force, size or measure stated | `leaning_cut` | Easing argued for; force not addressed |
```
*Pilot: C1 had 8 of 19 claims forced; most were a cut argued with no force or size stated (e.g. doc_58111a3707 S2, doc_83877531a0 S16). L2a.3 is added for symmetry.*

---

## Part C - Diagrams and the coding instrument

1. Update the A1 and C1 mermaid diagrams for the new rows. Re-render their PNGs. Run the tree cross-check test.
2. `claims check`:
   - the pilot files keep validating against the codebook draft at `d0e48a2` (SHA-256 `9ca8107f…`) and `trees_v1.0.md`;
   - gold files validate against the frozen codebook v1.2 and `trees_v1.1.md`, each by its SHA-256;
   - provenance on gold rows: `codebook_version` 1.2, `trees_version` 1.1, `criteria_version` 1.0.
3. Gold claims sheet:
   - drop q20 and q21;
   - keep q19;
   - add `forced_branch` (dropdown `yes`);
   - add the exclusion reason "refusal to comment (§8 count)";
   - `note` required with `other`, with `forced_branch = yes`, and with an exclusion of reason `other`.
4. Tests for: the appended tree rows (every v1.0 path still resolves to the same label in v1.1), the new paths, `forced_branch`, and the gold sheet.

## Part D - Freeze

When Parts A–C are applied and the tests pass:
1. Set the freeze date in both headers.
2. Record the SHA-256 of `extraction_codebook_v1.2.md` and `trees_v1.1.md` in a registry log entry (`codebook_freeze`), and in `collection/pilot_rules.md` or a new `extraction_codebook/FROZEN.md`.
3. Commit, before any gold-standard document is opened.

---

## Corrections made while applying (11.11.2026)

1. **Example wording.** Fifteen example phrases in the codebook, `trees_v1.1.md` and this file were reworded, to keep the wording of pilot documents out of the public repository. Only the new wording is given here; the rules are unchanged. The phrases now read: "a cut at the next meeting looks more and more likely"; "policymakers see room for a pause"; "the ECB will probably judge that the risks have shifted downwards"; "a trade war would weigh on global demand" (and "Would weigh" carries, in §9); "A rate cut at the next meeting looks more and more likely because inflation"; "inflation worries are subdued"; "the shock is bigger than markets assume"; "worries about world demand have faded"; "the euro has jumped"; "has held steady"; "price pressures are fading"; "slowed to 2.4% in May"; "a wider conflict would hurt growth" (in trees rule 3, "a wider conflict would…"); "worries about a trade war grew".
2. **§8, the anaphoric row.** A full stop added after "(A8)": the sentence added by A12 had run on from the existing rule.
3. **§4, "Reported speech is not conditional mood".** "Where no _if_, _unless_ or _without_ clause is present, _would_ is backshifted future tense and asserts." becomes "Where _would_ has no condition - no conditional clause (see the list above), no hypothetical subject, and no possibility stated in the previous sentence - it is backshifted future tense and asserts.", so that it matches the list of conditional clauses and the conditional-mood rule changed by A9.
