# Extraction pipeline: design (14.11)

**Status.** Agreed by the author on 14.11.2026, 18:11 UTC, with the five decisions in §8, before anything was built and before any gold document was opened. Nothing here is run on corpus text before the gold standard is frozen (thesis §0.1 row 87). Building and testing use invented texts only.

**Already fixed, and where.** The design only assembles decisions already made:
- one stateless call per document, codebook as the instruction, pinned snapshot `gpt-5.2-2025-12-11`, reasoning effort `none`, temperature 0, strict structured output, `store=false`, no tools (§6.1; §0.1 rows 58, 82, 103);
- the model produces only the extracted fields; everything else is computed or assigned (codebook §2);
- span verification by sentence matching after a fixed normalisation (codebook §2.5);
- the model reads the same coding text as the coders (protocol D13; §0.1 row 111);
- prompt pilot on 2023-03-16 and 2026-06-11 after the gold freeze, judged by checks that need no gold standard; then the prompt is hashed and frozen (§0.1 row 87);
- a re-run on the gold meetings at least two weeks later (row 164, amending row 88), and 8 more runs at a gold meeting whose modal decision differs (row 69);
- date-blind re-extraction as a standing check (§7.6); a knowledge probe without documents (row 84);
- run types `main`, `rerun`, `extra_rerun`, `date_blind`, `second_model` (codebook §2.4);
- the quiet-period check with its volume control: model only (protocol D7, D9).

---

## 1. Architecture

A new package `extraction/` in the repository, beside `claims/` and `collection/`. It reuses the hand arm's code where it exists, so both arms are checked by the same functions.

```
coding texts (D13, stored, hashed)      frozen codebook v1.2, criteria v1.0, trees v1.1
            │                                        │
            ▼                                        ▼
   ┌───────────────┐                     ┌──────────────────────┐
   │ view builder  │                     │ prompt builder        │──► prompt SHA-256
   │ (same view as │                     │ (wrapper + codebook + │
   │  the coders)  │                     │  criteria + trees)    │
   └──────┬────────┘                     └─────────┬────────────┘
          │                  ┌─────────────────────┘
          ▼                  ▼
   ┌──────────────────────────────┐      ┌──────────────────────┐
   │ caller: one call per document │◄────│ output schema builder │ (strict JSON schema,
   │ (fresh context, no tools,     │     │ from trees v1.1)      │  paths per criterion)
   │  retries on transport only)   │     └──────────────────────┘
   └──────┬───────────────────────┘
          │ raw request + response, unchanged
          ▼
   ┌──────────────────────────────┐
   │ verifier (claims/span.py,     │ span_verified, sentence_first/last,
   │ claims/trees.py)              │ span_matches, path_consistent,
   └──────┬───────────────────────┘ direction_value, context_window
          ▼
   run folder in the data folder: manifest, raw calls, claims, exclusions, failures
```

**Modules**

| Module | Does | Reuses |
| --- | --- | --- |
| `extraction/view.py` | Builds the model's view of a document from its stored coding text: headline marked as context, sentences numbered S1…, headings marked. Checks the coding text's SHA-256 first | `registry/coding_text.py` |
| `extraction/prompt.py` | Assembles the prompt from the frozen files byte for byte, plus a short wrapper; computes the prompt SHA-256 | the freeze hashes in the registry log |
| `extraction/schema.py` | Builds the strict output schema from `trees_v1.1.md` | `claims/trees.py` |
| `extraction/client.py` | One call per document. A backend interface, so a local open-weight model can be added later (second model, or the fallback in D13) | — |
| `extraction/verify.py` | Computes every derived field | `claims/span.py`, `claims/trees.py` |
| `extraction/runs.py` | Run folders, manifests, gating, resumption | registry log |
| `extraction/dateblind.py` | The date-removal rule for the date-blind run | — |
| `extraction/probe.py` | The knowledge probe | — |
| `extraction/cli.py` | `pilot`, `prompt-freeze`, `run`, `verify`, `probe`, `estimate` | — |

Data stay in the data folder (`~/thesis-data/runs/{run_id}/`): the raw responses contain Reuters sentences and never enter the repository.

---

## 2. What the model sees

**System message (identical for every call, so the provider can cache it):**
1. A wrapper of a few paragraphs: the task (code the document under the codebook, as a coder would), that the headline and headings are context only, how to copy a span (the sentence text exactly, without its `S12` label), and that the output must follow the schema.
2. Codebook v1.2, verbatim.
3. `criteria_v1.0.md`, verbatim.
4. `trees_v1.1.md`, verbatim.

About 137,000 characters, roughly 34,000 tokens. Everything static comes first, so repeated calls reuse the cached prefix.

**User message:** the view exactly as `registry/coding_text.view()` prints it, including its first line, which names the document by its identifier (a hash). No publication time, meeting, dateline, byline or update note (D13). *(Corrected 14.11, build step 2.)*

**What the pilot may change** (row 87): the wrapper, the output format, and the formatting of the document view. Never which text or metadata the model sees, and never the codebook, criteria or trees.

**How the pilot is judged.** Path consistency holds by construction (§3), so it judges nothing. The pilot is judged by schema failures; rejected rows by type (spans that fail verification, and why); the distribution of direction labels, overall and per criterion; and a reading of the exclusions, above all those whose sentence names a Governing Council member or cites sources, where a member's own view may have been excluded as an expectation (codebook §6, "Who speaks decides"). `extraction pilot-report` writes these counts and those exclusions in full to the data folder. *(Corrected 14.11, build step 5b.)*

---

## 3. Output schema

The codebook's extracted fields, and nothing else:

```json
{
  "claims": [
    { "verbatim_span": "…",
      "criterion": "A1",
      "tree_path": "L1.6 Falling or slowing, or at risk of slowing > L2e.2 Risk only → leaning_cut",
      "attribution_type": "journalist",
      "forced_branch": false }
  ],
  "exclusions": [
    { "verbatim_span": "…",
      "reason": "market or analyst expectation of the rate path or decision" }
  ]
}
```

- **The model returns the path; the direction is read from it.** Each `tree_path` option names, in order, the branch taken at each node (its node.row code and the branch's name in `trees_v1.1.md`) and ends with the label the path leads to. The options are built from the trees by `claims/trees.py`, never by hand. The model returns no `direction`: `verify.py` maps the option back to its node.row path, which is what `claims.csv` stores, and takes that path's label as `direction`. *(Corrected 14.11, build step 5b.)*
- **Per-criterion constraint:** each claim is one of 16 variants, one per criterion plus `other`. In a variant, `tree_path` may only take that criterion's options. So no impossible path can be produced, and path and label cannot disagree: `path_consistent` is true by construction for model rows and checks only the hand arm. `other` has an empty path, and its direction stays empty. *(Corrected 14.11, build step 5b.)*
- **Closed lists** for `attribution_type` and the exclusion `reason`, as in the hand sheet. `B2` does not exist.
- **No free-text fields.** The hand arm's `note` and `q19` are hand-only (codebook §2.6).
- **Not requested:** sentence numbers, character offsets, confidence. All are computed, or not used (codebook §2).

The provider's limits on strict schemas (number of enum values, nesting depth) are checked with one live call on an invented text before any corpus text is sent.

---

## 4. The call

- **Request:** one request per document, fresh each time, with no conversation state.
- **Parameters:** `model = gpt-5.2-2025-12-11`, reasoning effort `none`, temperature 0, `store = false`, no tools.
- **Retries:** transport errors only (timeouts, 429, 5xx). The identical request is resent, at most 3 times, with backoff, and every attempt is logged.
- **No other retry.** A refusal, a truncated output (`finish_reason = length`) or an empty answer is recorded as a failed document. The prompt is never changed to rescue a document; failures are counted and reported (§7.5).
- **Order:** documents are processed in a fixed order (sorted document IDs), one at a time or a few in parallel. The order is recorded.
- **Resumption:** an interrupted run continues from the next unprocessed document under the same `run_id`. A document is never called twice in one run unless its call failed in transport.

---

## 5. Verification and the stored rows

For every claim and exclusion, the verifier computes:
- `span_verified`, `sentence_first`, `sentence_last`, `span_matches`, `span_start`, `span_end`, with the same normalisation and matching as the hand arm (`claims/span.py`);
- `path_consistent`, from `claims/trees.py`;
- `direction_value`;
- `context_window`.

A row that fails the span check is kept with `span_verified = false`, excluded from every analysis and counted. It is never repaired. Rejected rows on the gold meetings are classified by hand later (`rejection_type`).

A response that fails the output schema is a failed document, and none of its items is kept. *(Corrected 14.11, build step 2.)*

`pilot` is a development run type, outside the codebook §2.4 list of analysed run types. Pilot rows never enter any analysis. *(Added 14.11, build step 4.)*

**Files written per run** (data folder):

| File | Contents |
| --- | --- |
| `calls/{document_id}.json` | request and response exactly as sent and received, with HTTP metadata and token usage |
| `claims.csv`, `exclusions.csv` | one row per item: the extracted fields, the computed fields and the provenance fields (codebook §2.4) |
| `failures.csv` | each failed document, with the reason |
| `manifest.json` | below |

**Manifest** (§6.1 and §0.1 rows 88 and 103 require most of these):
- run identity: `run_id`, `run_type`, start and end times (UTC), the code commit, and Python and package versions (the SDK and pySBD);
- model: the model requested, the model identifier returned (per call and as a set), and the parameters;
- tools: "none";
- hashes: the prompt SHA-256, the SHA-256 of codebook, criteria and trees (checked against the freeze entries), and the output schema SHA-256;
- documents: the list of document IDs, each with its coding-text SHA-256;
- tokens: input, cached and output, per call and in total;
- failures: the count, with their reasons.

---

## 6. Gating: what the code refuses

| Command | Refuses unless |
| --- | --- |
| every run | `corpus_freeze` exists; the run's documents are exactly its frozen sets (pilot: `pilot`; main: `main` + `sma_check`; rerun, extra_rerun, date_blind: `gold`, an extra_rerun those at its meeting), each with the frozen coding-text SHA-256, checked at start and on resumption *(added 24.11)* |
| `pilot` | `gold_freeze` exists; only documents of 2023-03-16 and 2026-06-11 |
| `prompt-freeze` | the pilot has run; it writes `prompt_freeze` with the prompt and schema SHA-256, once |
| `run --run-type main` | `prompt_freeze` exists, and the prompt now hashes to it |
| `run --run-type rerun` | a main run on the gold meetings exists; it records the gap in days, and warns, without refusing, if the gap is under 14 days (row 164, amending row 88: the gap used is reported) |
| `run --run-type extra_rerun` | the rerun exists, and the meeting named is one where the two runs' modal decisions differ (row 69) |
| `run --run-type date_blind` | the date-removal rule is frozen (below) |

The author never opens a run folder before `gold_freeze` exists. The code cannot enforce this, so it is stated in the gold coding guide.

---

## 7. The runs, in order

| # | Run | Documents | Calls (about) |
| --- | --- | --- | --- |
| 0 | Live schema test | 2 invented documents | 2 |
| 1 | Prompt pilot | selected main documents of 2023-03-16 and 2026-06-11 | 20, repeated per pilot round |
| 2 | Main | all 34 meetings: selected main (340), selected quiet (316), and the volume-control documents (main ranks 11 to 10 + q, about 300) | ~960 |
| 3 | Knowledge probe | 34 meetings, no documents | 34 |
| 4 | Date-blind | the 80 gold documents, dates removed | 80 |
| 5 | Re-run | the 80 gold documents, ≥ 2 weeks after run 2 (row 164) | 80 |
| 6 | Extra re-runs | only at a gold meeting whose modal decision differs between runs 2 and 5 | 8 × 10 per such meeting |
| 7 | Second model | extension, if time allows (§0.5 row 12) | — |

**Volume-control documents.** They are main-period stories at ranks 11 to 10 + q that are not documents yet (ranks 16 and below are "other eligible"). They need registering, and their coding texts building, before run 2. This is a registry step: no screening decision changes.

**Cost.** Estimated before run 2 from the frozen prompt's real token count and the provider's price list on that day (`extraction estimate`).

---

## 8. Decisions (taken by the author on 14.11.2026, all five as recommended)

1. **Exclusions in the model's output: yes (recommended).** The codebook's procedure logs excluded material (§3 step 4), and the hand arm records it. Without it, a model that skipped a market expectation cannot be told from one that never saw it, and the commonest expected failure (coding a market expectation as a C1 claim) becomes invisible.
2. **The prompt pilot uses the 20 selected main documents of the two meetings** (recommended), the same kind of document as the gold standard. Quiet-period documents are left out, as in the gold standard.
3. **Date-blind run: the 80 gold documents** (recommended). There, a label that moves can be compared with the gold standard. The date-removal rule (which patterns count as a written date: full dates, "June 2025", years, month names with a day) is written and tested on invented sentences, and frozen before run 2. The thesis says "several meetings" without naming them, so this choice is a new §0.5 row before run 2.
4. **The model sees numbered sentences** (`S12 …`), as the coders do, and is told to copy the text without the label (recommended). The alternative is plain paragraphs. Numbered sentences make exact copying easier and keep the two arms' views the same. The pilot shows whether labels leak into spans; if they do, the pilot may change the formatting.
5. **Failures are not rescued** (recommended). A refused or truncated document is counted, and is not re-prompted with a changed prompt.

---

## 9. Build plan (Claude Code, from 15.11, in parallel with the author's gold coding)

1. Write `schema.py` and `prompt.py`, with tests: the schema accepts every valid path and rejects an invented invalid one, and the prompt hash is stable.
2. Write `view.py` and `verify.py` on invented coding texts. The test: a hand-made claim set gives the same derived fields as `claims check` would.
3. Write `client.py` with a mock backend, then `runs.py` (gating, manifests, resumption) and its tests.
4. Write `dateblind.py`, with the rule tested on invented sentences.
5. One live call on two invented documents: does the provider accept the schema, and which model identifier is returned. No corpus text is sent.
6. Register the volume-control documents and build their coding texts (a registry step). *(Done 24.11: `extraction run-documents` registers the volume-control stories and the SMA-check stories at the 24 meetings from 2023-10-26 (row 155), and builds every missing coding text of the run sets. `extraction corpus-freeze`, once after `gold_freeze`, logs `corpus_freeze`: per run set (pilot, main, sma_check, gold) the sorted document IDs with their coding-text SHA-256 and the list's SHA-256, plus one SHA-256 over all four (`corpus.py`).)*

Nothing reads a gold view, and nothing calls the API with corpus text, until `gold_freeze` exists.
