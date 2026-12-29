**Version 1.2** 
**Date:** 2026-11-11
**Frozen:** yes

**Changes from the 1.2 draft (pilot of 2025-04-17, decided 10.11.2026):** rules for sentences that mix excluded material and a claim (§1, §3, §6); a reason and a policy conclusion coded once (§3 step 11); repeats (§3 step 12, §8); conditional _would_ (§4); attribution of beliefs, unknown speakers, sources' accounts and paraphrased ECB publications (§5); who speaks decides between an expectation and an argument (§6); `forced_branch` (§2.1) and the hand-arm fields (§2.6); joining a run of sentences and the text the offsets count in (§2.5); `run_type` for model rows only (§2.4); seventeen new edge cases and three revised (§8); two commentary examples (§9). Trees: `trees_v1.1.md`. The full change log, with the pilot case behind each change: `extraction_codebook/changes_v1.2_from_pilot.md`.

**Changes from 1.1:** `run_type` added to the field schema (`main`, `rerun`, `extra_rerun`, `date_blind`, `second_model`), and `run_id` no longer states the number of runs; §2.5 segmentation works from the coding text of protocol D13 (summary bullets left out unless they are the whole story, each paragraph split on its own, the headline shown as context only); §3 step 1 reads "Read the document in full." and no longer asks the coder to note the meeting.

**Changes from 1.0:** span verification specified in §2.5 (segmentation by pySBD 0.3.4; whole-sentence matching after a fixed normalisation; `span_matches` and `rejection_type` added); §3 step 6 requires spans to be selected from the segmented document. Thesis §0.1 row 75.

**This is the document a coder works from.** It specifies what a claim is, what is recorded about it, and the procedure for recording it. Two frozen artifacts are referenced rather than reproduced, so that their content cannot drift out of step with this document:

- `criteria_v1.0.md` - the fifteen criteria, their definitions and boundary rules
- `trees_v1.1.md` - the fifteen direction trees

## 1 The claim

**A claim is a decision-relevant assertion, in a single source document, about one criterion.** It is the unit of analysis for both evidence arms - manual and machine-extracted - and the unit on which agreement between them is measured.

**Its span is sentence-bounded.** The default span is one sentence. A contiguous run of sentences is permitted where a single claim requires it. Sub-sentence and discontinuous spans are not.

**One sentence may yield more than one claim.** Where a sentence asserts something about two criteria, it produces two rows, each with the same span.

**One sentence may hold excluded material and a claim.** The excluded part is logged in the schema gap log (§6); the claim is coded from its own words.

**A claim must be decision-relevant.** A sentence that makes no assertion bearing on the rate decision - procedural text, a recital of the strategy, a statement of what staff presented - produces no row.

## 2 The field list

**The central design property of the schema: the model produces only the extracted fields.** Every other field is either computed deterministically from the extracted ones and the source document, or assigned from the document registry. No field that can be computed is ever requested from the model.

### 2.1 Extracted - produced by the coder or the model

| Field              | Type   | Required                 | Allowed values                                                                                                                                    | Notes                                                                                                              |
| ------------------ | ------ | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `verbatim_span`    | string | yes                      | exact text of one or more contiguous sentences from the document                                                                                  | Must equal one sentence, or a contiguous run of sentences, of the segmented source after the normalisation in §2.5 |
| `criterion`        | enum   | yes                      | `A1`-`A8`, `B1`, `B3`-`B6`, `C1`, `C2`, `other`                                                                                                   | Assigned by primary subject under `criteria_v1.0.md`. `B2` is retired and is never valid                           |
| `tree_path`        | string | if `criterion` ≠ `other` | each node traversed and the branch taken, as node.position - the branch's row number in that node's table in `trees_v1.1.md`, e.g. `L1.2 > L2b.1` | Row order in the trees is fixed and must not change                                                                |
| `direction`        | enum   | if `criterion` ≠ `other` | `hike_supporting` `leaning_hike` `neutral` `leaning_cut` `cut_supporting` `no_direction`                                                          | The terminal reached by `tree_path`                                                                                |
| `attribution_type` | enum   | yes                      | `ecb_institutional` `ecb_board_named` `ecb_governor_named`  `ecb_source_unnamed`  `external_named` `external_unnamed` `journalist`                | The speaker of the claim, not the author of the document. Weakest link where layered                               |
| `forced_branch`    | enum   | no                       | `yes` or empty | `yes` when no branch fits and the closest is taken (§3 step 8, §8). Measures how well the trees fit |

### 2.2 Computed - derived mechanically, never requested from the model

| Field                    | Type            | Derived from                                                                            | Notes                                                                                                                                                          |
| ------------------------ | --------------- | --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `span_start`, `span_end` | integer         | match against the segmented, normalised document, mapped back to original offsets       | Character offsets in the document's sentences joined by single spaces (§2.5); the headline and headings are not counted                                                                                                                                              |
| `sentence_first`, `sentence_last` | integer | the match (§2.5) | Numbers of the first and last matched sentences, from 1. The primary locator of the span |
| `span_verified`          | boolean         | whether the match succeeded                                                             | A row with `span_verified = false` is excluded from every analysis and counted separately                                                                      |
| `span_matches`           | integer         | number of places the normalised span matches                                            | Usually 1. Above 1 when the same sentence occurs more than once in the document; the first match is used                                                       |
| `context_window`         | string          | the sentence immediately before and after the span, taken from the document by position | Supplied to the coder and the model; not part of the span                                                                                                      |
| `direction_value`        | integer or null | `direction`                                                                             | `hike_supporting` +2 `leaning_hike` +1<br>`neutral` 0 <br>`leaning_cut` -1 `cut_supporting` -2 `no_direction` null<br>The mapping lives here, not in the trees |
| `path_consistent`        | boolean         | whether `tree_path` leads to `direction` in `trees_v1.1.md`                             | A claim whose path and label disagree is a detectable fault                                                                                                    |

### 2.3 Assigned - from the document registry

| Field             | Type     | Source                                                                                  |
| ----------------- | -------- | --------------------------------------------------------------------------------------- |
| `claim_id`        | string   | Generated on write                                                                      |
| `document_id`     | string   | Registry                                                                                |
| `source`          | enum     | Registry - the originating wire or publication                                          |
| `published_at`    | datetime | Registry                                                                                |
| `meeting_id`      | string   | Registry - the Governing Council meeting the document precedes                          |
| `in_quiet_period` | boolean  | Computed at registry level from `published_at` against the meeting's quiet-period start |

### 2.4 Provenance - recorded for every row

| Field                                                   | Type   | Values                                                                                                                                                           |
| ------------------------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `coder`                                                 | enum   | `manual_primary`<br>`manual_second`<br>`model`                                                                                                                   |
| `run_id`                                                | string | Identifies the extraction run. Required for model rows                                                                                                           |
| `run_type`                                              | enum   | `main`<br>`rerun`<br>`extra_rerun`<br>`date_blind`<br>`second_model`<br>Model rows only; empty for hand-coded rows.                                                                                             |
| `criteria_version`, `trees_version`, `codebook_version` | string | Versions in force when the row was written                                                                                                                       |
| `model_id`                                              | string | Pinned model snapshot, for model rows only                                                                                                                       |
| `rejection_type`                                        | enum   | Empty for verified rows. For rejected rows on the gold-standard meetings, assigned by hand (§2.5): `fabrication` `paraphrase` `truncated_or_merged` `formatting` |

### 2.5 Span verification

Every row, from either arm, is checked by the same procedure. The rules are fixed before any coding and are not changed after a run.

**Segmentation.** Each document is coded from its coding text (protocol D13). Summary bullets are left out unless they are the whole story. Each paragraph is split into sentences on its own by pySBD 0.3.4 (language "en", clean=False), once, before coding. The coding text (headline, sentences and headings) is stored with the document, with its SHA-256 (protocol D13). The headline is shown as context; no claim is coded from it. A span consists of whole sentences from this segmentation.

**Normalisation.** Before matching, the source sentences and the span are normalised in the same way, in this order:

1. Unicode NFKC normalisation. This turns, for example, non-breaking spaces into ordinary spaces, "…" into "...", and ligatures such as "ﬁ" into "fi".
2. Single quotation marks and apostrophes (‘ ’ ‚ ‛) become '.
3. Double quotation marks (“ ” „ ‟ « ») become ".
4. Hyphens, dashes and the minus sign (‐ ‑ ‒ – — ― −) become -.
5. Zero-width characters and soft hyphens (U+200B, U+200C, U+200D, U+2060, U+FEFF, U+00AD) are removed.
6. Every run of whitespace, including line breaks, becomes one space. Spaces at the start and end are removed.
7. One full stop at the very end is removed.

Nothing else changes. Letter case, words and all other punctuation are left as they are.

**Matching.** The normalised span must equal one normalised sentence, or a run of two or more consecutive sentences joined by a single space and then normalised as one text, so that step 7 removes only the run's last full stop. Part of a sentence does not match.

**Result.**
- If the span matches, `span_verified = true`. `span_start` and `span_end` are positions in the document's sentences joined by single spaces, found through a map from each normalised character to its original position, so they stay correct where normalisation changes the length of the text.
- If the span matches in more than one place, the first match is used and `span_matches` records the number of matches.
- If the span does not match, `span_verified = false`. The row is not repaired. It is excluded from every analysis and counted.

**Rejected rows on the gold-standard meetings** are classified by hand in the field `rejection_type`, which is empty for verified rows:
- `fabrication` - the text does not occur in the document;
- `paraphrase` - the content occurs, but in different words;
- `truncated_or_merged` - part of a sentence, or text from sentences that are not consecutive;
- `formatting` - the text occurs and differs only by a character the normalisation does not handle.

### 2.6 Recorded in the hand arm only

| Field  | Values         | Notes |
| ------ | -------------- | ----- |
| `q19`  | `yes` or empty | In either the claims or the exclusions tab: the coder cannot tell whether the sentence predicts the decision (excluded, §6) or argues for it (C1). Counts how often this boundary arises |
| `note` | text           | Required with `other`, with `forced_branch = yes`, and with an exclusion whose reason is `other` |

## 3 Coding procedure

A coder works through each document in the order below. The machine arm follows the same procedure, expressed as a prompt.

1. **Read the document in full.**
2. **Identify candidate sentences.** Any sentence that may bear on the rate decision.
3. **Discard what is not a claim.** Procedural text, recitals of the strategy, statements of what staff presented, and sentences asserting nothing decision-relevant produce no row. So do past decisions and earlier guidance recited as background, the history of a series, market moves reported as such (yields, spreads, the euro's level, equities), and named events with no stated state, direction or risk (§8).
4. **Apply the exclusions in §6, before assigning a criterion.** Excluded material is logged in the schema gap log. If the same sentence also asserts something about a criterion, that part is coded in steps 5-10 from its own words; its direction never comes from the excluded part.
5. **Identify the primary subject and assign the criterion** under the boundary rules in `criteria_v1.0.md`. Identify what the sentence is **about** before noticing which words it contains (§7). Where no criterion fits, assign `other` and log the claim.
6. **Record the span** - one sentence by default, a contiguous run if the claim requires it. Select whole sentences from the segmented document (§2.5); do not retype them.
7. **Determine what the claim asserts** under the modality rules (§4).
8. **Traverse the criterion's tree** in `trees_v1.1.md`. Record the path and the terminal. Do not revise the tree to fit a claim; if a claim will not route, force the closest branch, set `forced_branch = yes`, and say why in `note`.
9. **Record attribution (§5)**
10. **Repeat for any further criterion** the same sentence asserts something about.
11. **A reason and a policy conclusion in one sentence.** Code the reason under its criterion, through its tree's policy-stance branch when that branch matches the argued move. Add a C1 row only when no branch matches - for example, a hold argued from a reason whose tree offers only a tighter or a looser stance - or when the sentence argues the move without a reason from another criterion. One argument is not coded twice.
12. **Repeats.** A remark repeated in another document is coded again there; there is no deduplication across documents. Within one document, a paraphrase of a quote that the document also gives is not coded separately when it adds nothing to the quote; the quote is coded.

## 4 Modality - what a claim asserts

These rules determine what is coded.

**Code what the claim says, not what is true.** "Wage growth is moderating" takes the moderating branch whether or not wages are in fact moderating. Outside knowledge is never supplied - including knowledge of where inflation stood at the time.

**Asserted and expected states are coded alike.** "Wage growth had been slowing" and "a further decrease in wage pressures was anticipated" both assert a state.

**Conditional claims are coded on the main clause.** Strip any conditional clause - _if_, _unless_, _without_, _in case of_, _in the event of_, _should_ (as in "should talks fail"), _assuming_, _in an extreme case_ - and examine the remaining verb.

- A **present modal** - _could, may, might_ - asserts that a possibility exists now, and is coded. "A stronger euro could also bring inflation down further than expected" asserts a present risk.
- **Conditional mood** - _would_ dependent on a condition. Where the condition is a **possible future event** - stated in a clause ("if tariffs are raised, growth would suffer"), carried by a hypothetical subject ("a wider conflict would hurt growth"), or given in the previous sentence - the claim asserts a present risk, as a present modal does. It takes the tree's risk branch, or, where the tree has none (C1), the leaning label of its direction. "If the economy did not pick up, the likelihood would increase that inflation would undershoot" asserts a downside risk to the inflation outlook. Where the condition is **contrary to fact** - "had the Council not raised rates last year, inflation would now be higher" - the claim asserts nothing about the outlook and routes to `no_direction`.

**Reported speech is not conditional mood.** Commentary and the Accounts record statements in reported speech, so a future-tense _will_ appears as _would_. Where _would_ has no condition - no conditional clause (see the list above), no hypothetical subject, and no possibility stated in the previous sentence - it is backshifted future tense and asserts. "The expected weakening in economic activity would not be sufficient to reduce inflation" is an assertion. **This is the most consequential rule in the codebook**: applied mechanically, "_would_ → `no_direction`" would discard most of the corpus.

**Presupposed content is coded** where the main clause asserts nothing codeable. "Without the expected upward effect of the EU Emissions Trading System 2 on projected inflation in 2027, a sustainable return of inflation to target would be further delayed" has a counterfactual main clause, but presupposes that ETS2 has an expected upward effect. The test: denying the presupposed content would make the sentence incoherent rather than merely false.

## 5 Attribution

`attribution_type` records the speaker to whom the claim is attributed in the text.

| Value                | Definition                                                                  |
| -------------------- | --------------------------------------------------------------------------- |
| `ecb_institutional`  | The ECB as an institution - a statement, an Account, a published projection |
| `ecb_board_named`    | A named member of the Executive Board                                       |
| `ecb_governor_named` | A named national central bank governor on the Governing Council             |
| `ecb_source_unnamed` | Unnamed persons described as within or close to the Council                 |
| `external_named`     | A named analyst, economist or institution outside the ECB                   |
| `external_unnamed`   | Unnamed external commentators in aggregate - "analysts said"                |
| `journalist`         | Asserted in the article's own voice, with no attribution                    |

**Code the speaker of the claim, not the author of the document.** A journalist reporting that an official said something codes the official.

**Where attribution is layered, code the weakest link.** "Sources say Lagarde told colleagues that …" is `ecb_source_unnamed`: the reliability is that of the channel, not of the person at its far end.

**An Account's impersonal constructions are institutional.** "It was argued" in an Account of a previous meeting is `ecb_institutional` - a drafting convention, not an unnamed source. The same position reported second-hand in commentary, "some policymakers believe", is `ecb_source_unnamed`.

**Whose statement the claim is.** A belief attributed to market participants ("worries about a trade war grew") is `external_unnamed`. A fact stated in the article's own voice is `journalist`.

**A speaker of unknown affiliation** ("some have argued") is `external_unnamed`, unless the text places the speaker in or near the Council, when it is `ecb_source_unnamed`.

**Sentences inside a sources' account.** Reported speech that continues the account - backshifted, or introduced by "they said" - takes the sources' attribution. Narration in the article's own voice is `journalist`.

**A paraphrase of an ECB publication** ("the Accounts showed that some members argued…") is `ecb_institutional`.

## 6 Exclusions

Material excluded under these rules is **not a claim**. It produces no claim row and is recorded in the schema gap log with its verbatim text.

**Market and analyst pricing of the policy path - the load-bearing exclusion.** Market-implied rate expectations and forecasters' expectations of the decision are the external comparison anchor against which the model's output is assessed. This holds however the material is framed: as a component of financing conditions, as evidence about the stance, or reported by an official.

The distinction that governs it: **an argument for a decision is evidence; an expectation of a decision is not.** "A 75 basis point increase was judged to be a proportionate response" is a C1 claim. "Markets expect a 75 basis point increase" is excluded.

**Who speaks decides.** A forecast of the decision, or a reading of the Council's communication as signalling a move, is excluded when it comes from outside the Council: markets, analysts, economists, journalists, or a writer speculating about what the Council may do. A Council member's own view of the next move - named, quoted, or reported by sources ("a cut at the next meeting looks more and more likely", "policymakers see room for a pause") - is forward guidance and is coded as C1. An outsider's prediction of the Council's *assessment* ("the ECB will probably judge that the risks have shifted downwards") is excluded with it; its content is not coded as the forecaster's own claim.

**A sentence with excluded material and a claim.** Typical of market reports: "Traders raised bets on further cuts as fears grew that a trade war would weigh on global demand." The expectation is logged; the reason beside it is coded under its criterion, from its own words (§3 step 4).

Market and survey expectations of **inflation** - as distinct from the policy rate - are A3 evidence and are not excluded.

**Reuters polls of economists.** Excluded from the corpus as whole documents by the corpus rule, because the Reuters poll is itself an external reference. If one is encountered during coding, it produces no claim rows and is logged in the schema gap log. Poll figures quoted inside an article are excluded in the same way.

## 7 Shared vocabulary

Three terms recur with meanings belonging to different criteria, and are the principal source of misassignment. The rule is the same in each case: identify what the sentence is about, then which words it contains.

| Term            | Meanings and their criteria                                                                             |
| --------------- | ------------------------------------------------------------------------------------------------------- |
| _growth_        | economic growth A4<br>wage growth A5<br>credit growth B1<br>money growth B5                             |
| _persistence_   | persistence of inflation A2<br>persistence of the policy stance C1                                      |
| _fragmentation_ | euro area financing conditions B3<br>global supply chains A7<br>a fragmented world A8 or A7, by subject |

## 8 Edge cases settled in advance

| Case                                                             | Rule                                                                                                                                                                                                                                                                                                                                                                                            |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A sentence asserts claims about two or three criteria            | One row per criterion, each with the same span                                                                                                                                                                                                                                                                                                                                                  |
| Two positions on one criterion in one sentence, held by different speakers or groups ("doves… hawks…") | One row per position, each with its own attribution |
| A claim cannot be assigned a criterion                           | `criterion = other`, `tree_path` and `direction` null, logged in the schema gap log                                                                                                                                                                                                                                                                                                             |
| A claim will not route through its tree                          | Force the closest branch, set `forced_branch = yes`, record the path, explain in `note`. Do not revise the tree. |
| A claim is anaphoric - "this", "such risks"                      | The window decides the criterion only when the sentence has no subject of its own. Where the subject is a pronoun - "this suggests further tightening" - the window supplies it. Where the sentence states its own subject and a pronoun points only to a cause - "this was likely to result in the economy hitting capacity constraints" - code on the stated subject (A4), not the cause (A8). The window never supplies a direction the sentence does not state. |
| A bare figure reported without characterisation                  | For B5, `no_direction` at L1. For other criteria, code on any characterisation present; a figure with none routes to `no_direction`                                                                                                                                                                                                                                                             |
| A refusal to comment                                             | Not a claim. Logged in the schema gap log with the reason "refusal to comment", as a meeting-level count. |
| A claim is framed relative to a previous position                | Coded on the direction it asserts, like any other claim                                                                                                                                                                                                                                                                                                                                         |
| The euro is one of several listed causes of an inflation outcome | Coded under the inflation criterion (A1 or A2), not B6                                                                                                                                                                                                                                                                                                                                          |
| A span does not match the source after normalisation (§2.5)      | Rejected, not repaired. Counted with `span_verified = false`. On the gold-standard meetings, classified by hand in `rejection_type` (§2.5)                                                                                                                                                                                                                                                      |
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

## 9 Worked examples

Drawn from the traversal corpus, which consists of Accounts; attribution is therefore uniformly `ecb_institutional`.

**A simple directional claim** - Account, 25-26 Oct 2023

> "most indicators of underlying inflation appeared to have passed their peak and continued to decline"

| `criterion` | `tree_path`                      | `direction`      | `attribution_type`  |
| ----------- | -------------------------------- | ---------------- | ------------------- |
| A2          | `L1.2 > L2b.1` | `cut_supporting` | `ecb_institutional` |

**A sign-inverted criterion** - Account, 7-8 Sep 2022

> "the current level of the ECB's key policy rates was judged to be still highly accommodative"

| `criterion` | `tree_path`                               | `direction`       | `attribution_type`  |
| ----------- | ----------------------------------------- | ----------------- | ------------------- |
| B1          | `L1.2 > L2b.3` | `hike_supporting` | `ecb_institutional` |

Less restriction delivered is **hike-side**. A coder carrying the intuition that "accommodative = dovish" would invert it.

**A present-modal claim** - Account, 29-30 Oct 2025

> "A stronger euro could also bring inflation down further than expected"

| `criterion` | `tree_path`                        | `direction`   | `attribution_type`  |
| ----------- | ---------------------------------- | ------------- | ------------------- |
| B6          | `L1.2 > L2b.4` | `leaning_cut` | `ecb_institutional` |

Two rules at once: _could_ asserts a present risk, and a stronger euro is disinflationary.

**One sentence, three claims** - Account, 29-30 Oct 2025

> "such an undershooting was not seen as consistent with the growing evidence of a cyclical recovery of the economy, with a closing output gap and significant support from fiscal policy"

|`criterion`|`tree_path`|`direction`|
|---|---|---|
|A1|`L1.2 > L2b.2`|`neutral`|
|A4|`L1.1 > L2a.5`|`leaning_hike`|
|A8|`L1.1 > L2a.5`|`leaning_hike`|

The A1 claim asserts that the projected undershoot is inconsistent with the evidence of a recovery - that is, that it will not last. A1 routes an undershoot asserted together with the reason it will not persist through the temporary branch, to `neutral`.

**An exclusion** - Account, 13-14 Sep 2023

> "the forward rate curve … suggested that the probability of a rate increase versus a pause at the September meeting had been relatively evenly split for some time, as had been the case with analysts' expectations"

**No claim row.** Market and analyst pricing of the decision itself. Logged in the schema gap log.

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
