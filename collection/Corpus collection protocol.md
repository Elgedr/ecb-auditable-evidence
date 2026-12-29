Version 1.0, Date 05.11.2026 · **Frozen:** yes. Frozen before `register-texts` first ran on the collected texts and before any screening. Its SHA-256 is recorded in the thesis.

# Corpus collection protocol

**What this document is.** It sets the rules that decide which Reuters texts enter the thesis corpus, how they are cleaned, and how they are checked.

**D1–D20 and C1–C17** keep their numbers, because the thesis and the code cite them.

---

## 1 Rules

### D1 Source

Reuters News, English service, as delivered by LSEG Workspace. Reuters Breakingviews columns are included, as `analysis` (109 in the collection). Other providers in the Workspace feed, IFR, video and broker research are excluded. The query filters `Source:RTRS` and `Language:LEN` enforce this. Each retrieval checked every item's source (`NS:RTRS`) and language (`en`), and all 17,843 headline rows passed (C14). The language tag is not always right, so a text found at screening not to be in English is E1. Each distinct item the query returned is a **candidate**: 16,981 in all, from 17,843 headline rows.

### D2 Windows and time zone

Days start at midnight Frankfurt time. Times are stored in UTC. For each meeting:

- **Main window:** from the day after the previous decision to the day before the quiet period.
- **Quiet period:** from the decision day minus seven to the day before the decision.
- **Decision days are never collected.**

The windows of consecutive meetings follow each other without gaps, so each document belongs to exactly one meeting, decided by its date, not its content. The first window starts on 10.06.2022. All windows are listed in the Appendix. Every boundary falls on a weekday.

### D3 Eligibility test

A candidate is **eligible** if both hold:

1. Its headline or first two paragraphs mention the ECB, the Governing Council or a named member of it.
2. It refers to ECB monetary policy: interest rates, the policy stance, asset purchases or the balance sheet, the TPI, or an upcoming meeting or decision.

The test is applied to the headline and the **screening text**: the first 150 words of the cleaned text (D20). The full text is read only when these are unclear. The lead marked in Reuters' markup is not used, because the marker changed in August 2025 and many later stories have none (C9).

Items about supervision, the digital euro, payments, staff, legal cases or the ECB's own finances fail condition 2 unless they also refer to the policy decision.

### D4 Exclusion codes

A closed list. Every excluded candidate gets one code.

|Code|Reason|
|---|---|
|`E1`|Not Reuters English text|
|`E2`|Outside the windows or on a decision day; or no stored version published within the period of its first publication (D6)|
|`E3`|Fails the eligibility test (D3)|
|`E4`|Reuters poll of economists. Kept separately (D12), never in the corpus|
|`E5`|Under 100 words, or not text (alert, graphic, video, table only)|
|`E6`|Another version of a story that is kept (D6). `duplicate_of` names the kept version|
|`E7`|Text not available in the archive|
|`E8`|Other. A note is required|
|`E9`|Withdrawn by Reuters, shown by a withdrawal advisory or a withdrawal notice in place of the text. A note is required|

**Who assigns the codes.** E2 is assigned by the registry from the first-publication rule (D6), never by hand. Most E5 are assigned by the registry (below). All other codes are screening decisions.

**Word counts.** A text's length is its `body_word_count`: the words of the cleaned text (D20), with summary bullets counted.

**Automatic E5** (`assign-e5`). An alert is a one-line flash headline (urgency 1); a story is a full article (urgency 3). Coded by the registry:

- alerts (urgency 1), whether the archive returned a text or answered `not_found` (the 16 alerts of C16);
- stories of 1–99 words.

Left to the coder:

- stories with 0 words. They are E5 if not text by nature (a graphic, a video, a table), otherwise E7;
- rows where the headline, the first 50 words of the cleaned text or the update note match `\b(ADVISORY|WITHDRAW\w*|KILL(ED)?|CANCEL\w*|DISREGARD|DELETE\w*)\b` (ignoring case), so that withdrawals are judged by hand (E5 or E9);
- stories under 100 words only after cleaning (100 or more words before cleaning);
- rows without a registered body (a failed request). The text run ended with none.

Each automatic row gets the note "automatic E5: alert (urgency 1)" or "automatic E5: N words". Each run logs every row it coded and every row it left to the coder, with the reason. `assign-e5` refuses to run unless `section11` has run after the last `register-texts` or `reprepare`. It is run again after any `reprepare`, and it then lifts automatic E5 rows that no longer qualify. The number of automatic E5 rows is reported after the run.

**Missing texts.** A failed request is retried and is never coded E7. An answer that the story is not in the archive (`not_found`) is final only when given on two different dates. The 21 items not in the archive are final (C16): the 16 alerts are automatic E5, and the 5 stories are E7. Each E7 note records whether the headline alone would meet D3, so that the loss can be sized.

**E9.** A withdrawn story was on the wire before the decision, so its row is kept and counted, not deleted. E9 is assigned by hand when a withdrawal advisory identifies a candidate (the advisory's story ID goes in the note), or when the body is itself a withdrawal notice. The search for withdrawals starts from the rows `assign-e5` left to the coder for the withdrawal pattern. The advisory itself is E5. A withdrawal announced in an advisory without the ECB tag cannot be seen. This and the E9 count are reported as limitations.

**E8 and E9** require a note, and every one is listed for review by the end-of-screening check (`check-window`).

### D5 Document types

Each eligible document gets the **first** type that applies:

|Type|Definition|Usual markers|
|---|---|---|
|`sources`|Based mainly on unnamed ECB or Eurosystem officials or sources|"sources said", "people familiar with", EXCLUSIVE-|
|`interview`|Reuters' own interview with a named ECB or national central bank official|INTERVIEW-, "told Reuters in an interview"|
|`preview`|Mainly about the upcoming meeting: what is expected or at stake|PREVIEW-, week-ahead pieces|
|`analysis`|Analysis, column, explainer or factbox|ANALYSIS-, COLUMN-, BREAKINGVIEWS-, FACTBOX-, EXPLAINER-; an opinion disclaimer (`has_opinion_disclaimer`, D20)|
|`market`|A markets report that discusses the upcoming decision|bond, FX and money-market reports, LIVE MARKETS, MORNING BID|
|`news`|Every other eligible item|—|

Headline prefixes can be chained (`REFILE-UPDATE 2-`, `BUZZ-COMMENT-`); the whole chain is read. `market` is kept apart so that the pilot can measure how many claims such documents yield. Whether `market` documents stay eligible is decided from the pilot's codeable claims per document, by a threshold fixed before the pilot is coded.

### D6 Versions and duplicates

Two candidates are **versions of one story** if any of three tests holds (reference code: `registry/ranking.py`):

1. **Same story base ID** (the story ID without its `:version` ending), at any distance in time.
2. **Same headline stem**, published at most 72 hours apart. The stem is the headline without the prefixes UPDATE n-, REFILE-, RPT-, CORRECTED- and CORRECTED (OFFICIAL)-, in lower case, with spaces normalised.
3. **Same first 30 words** of the screening text, published at most 72 hours apart, when both texts have at least 30 words.

Links chain: if A is a version of B, and B of C, all three are one story. Reuters usually files an update under a new base ID, so tests 2 and 3 matter (C11). Reuters' archive keeps one record per story until 28.07.2025 (old format) and one record per version from 29.07.2025 (new format), so test 1 links nothing before August 2025.

**Templates.** A headline stem or 30-word opening that occurs on more than four Frankfurt days across all candidates is a template (daily diaries, poll lists, standing tables). It is not used by tests 2 or 3. Templates are always computed on the complete candidate list, never on a subset. The `instanceOf` field is not used to link versions.

**Proposals.** The registry proposes version groups in the screening sheet, in read-only columns. Nothing is pre-filled. The coder confirms a proposal by entering E6. A rejected proposal is screened like any other row, with the reason in the note. The update note is shown as evidence. After a `reprepare`, confirmed E6 rows that are no longer proposed are listed (`stale-e6`), reviewed, and the review is logged.

**First publication.** A story belongs to the period (main or quiet) of its first version.

- *Per record:* the first publication is `firstCreated`, except that `versionCreated` is used when `firstCreated` is later than `versionCreated`, is before the year 2000 (a placeholder), or is more than three days before `versionCreated`. The last case is flagged for review. Each correction is recorded.
- *Per story:* the earliest first publication among its records (those sharing a base ID, and those linked by confirmed E6). Then: first published outside every window or on a decision day → **E2**; first published in a window but no stored version published within that period → **E2**; otherwise every record gets that meeting and period. This is applied over the complete candidate list.

**The kept version** is the latest one published before its period ends. The registry refuses anything later. WRAPUP- items count as new stories.

**A rejected test-1 proposal** moves nothing: the record keeps its chain's meeting and period and is screened on its own. If it was published after that period ended, it cannot be kept, so it is E8 with a note, unless another code applies. In the collection this concerns 3 records, all alerts.

**Reported:** the counts of rejected proposals and hand-marked E6 rows (C11), of each E2 reason, and of E8 rows from rejected test-1 proposals. Also reported as limitations: versions of a decision-day story filed the next day under a new code cannot be linked to it, and in the old format a story whose only record was edited on a decision day was never retrieved.

### D7 Ranking, cap and reserve

Within each meeting and period, the eligible stories are put in one fixed order. Previews and sources stories come first, then the rest. Each part is sorted by a key anyone can recompute (reference code: `registry/ranking.py`):

```python
key = sha256(f"23:{meeting_id}:{period}:{story_id}")   # seed 23
order = sorted(priority, key=key) + sorted(rest, key=key)
```

- **Main period:** ranks 1–10 are selected (the cap); ranks 11–15 are the reserve.
- **Quiet period:** ranks 1–10 are selected. No reserve.
- **Volume control for the quiet-period check:** the model also reads the 10 + q highest-ranked main-period stories that are not excluded after reading (D8), where q is the number of quiet-period documents added at that meeting (at most 10). This keeps the number of documents equal, so that an effect of adding the quiet period is not only an effect of reading more. Where the main period has fewer stories, all are taken and the meeting is listed. Model only, like the quiet-period check itself.
- **SMA-deadline subset:** a document is in it if its kept version was published before 00:00 Frankfurt time on the survey deadline day (`survey_deadline` in the SMA round-dates file); the deadline day itself is excluded. Main rule: the selected documents are filtered in both arms, and the number per meeting before and after is reported. Check, model arm only: the first ten pre-deadline stories in the stored order, so that volume is equal.

Because selection takes the start of a stored order, the cap for the hand-coded meetings can later be lowered, from the pilot's minutes per document and the coders' time, by taking a shorter start of the same order, with the same k at every meeting and in both arms. No new download is ever needed.

### D8 Replacement

If a ranked document fails D3 or D4 once its full text is read (any code except E2), it is excluded with that code. If it was selected, the next non-excluded document in the order takes its place, and records which one it replaces. A wrong type found after ranking is not corrected, because that would change the ranking; it is noted. Nothing is replaced for any other reason.

### D9 Quiet-period set

The quiet-period set follows D1–D8 inside the quiet-period window. It is used only in the model-only quiet-period check, never in the main analysis.

### D10 What was stored

For every query day, the raw API response. For every candidate, one registry row with its metadata, and its body exactly as returned (HTML), with its SHA-256. For every request, one line in the fetch log. For the polls, the search responses and the bodies (D12). Headlines were retrieved only through the API's content layer, which returns the full metadata.

### D11 Query

The query as run, unchanged since day 1:

```
Topic:ECB AND Language:LEN AND Source:RTRS
```

`Topic:ECB` is Reuters' editorial tag, not a word search. A story about the ECB without the tag is not returned. Check C6 measures how many eligible stories this misses; the result is a stated limitation, and the query is not changed (§7). Each day was one request, with up to 100 rows; no day reached that limit. The query log has one row per day. For the headline run these rows are partly reconstructed, and the script version was not recorded.

### D12 Reuters polls

For each meeting, the poll is the latest Reuters poll of economists on the ECB's decision at that meeting, published from the main window's start to the day before the decision. It is kept apart from the corpus (E4).

**Where the polls come from.** Two routes were run on 03.11.2026 (C8):

- The poll topic `ECB/PDF` returned an item at 13 meetings (2022-07-21 and every meeting from 2025-04-17) and none at the other 21.
- The candidate list holds 166 stories in the poll windows whose headline matches the poll pattern (`POLL_HEADLINE`, check W10), with stories at every meeting. Their bodies are already stored. All 13 topic-route items are among them (13 of 13).

51 of the 166 stories are data files or link items without text, including all 13 topic-route items ("poll results (XLS)"). At 19 meetings the latest poll-headline story is such a file. A data file is not the poll (next rule), so at those meetings the poll is an earlier story with text. **Every poll is therefore taken from the candidate list**, and the route recorded in each note is always the candidate list. At the 13 topic-route meetings, the note names both story IDs.

**Which story is the poll** (fixed before any poll body was read). A story is the poll if its body reports the results of a Reuters poll of economists on the decision at this meeting: how many expect each outcome, or at least the majority view and the number of respondents. A later story that reports the same poll again (an update, a refile, a story built on the same results) is a version of it, and the latest such version published in the window is used. A story is not the poll if it cites an earlier poll, reports a poll on another question (growth, inflation, another central bank), or is a data file without text. Of two different polls in one window, the later is used. Stories passed over are named in the poll's note, with the reason.

**Recording.** The figures are read by hand and recorded with `add-poll`, which copies the body unchanged to `corpus/polls/{meeting_id}.html`. It accepts only the chosen story's own stored body, from `corpus/raw/` or `corpus/poll_bodies/`, and refuses one whose cleaned text has no words. Recorded: story ID, headline, time, whether it falls in the quiet period, the number expecting each outcome (`n_hike`, `n_hold`, `n_cut`; `n_respondents` is their sum), the sizes of the moves, and the most common outcome (`tie` if two are equal).

**If no poll is found,** the meeting gets `poll_status = none`, the comparison with the poll is missing for it, and nothing is used instead. A poll published in the quiet period is flagged and reported, because it may contain information the corpus does not.

### D13 Storage and the coding text

**Where things are kept.** All licensed material is in the data folder (`THESIS_DATA`), outside the code repository, on an encrypted disk, **in one copy, without a backup**. After 24.11.2026 a loss cannot be repaired by downloading again; this is a stated limitation.

```
THESIS_DATA/
  corpus/       what the API returned, never edited: raw headline responses, raw bodies
                (raw/{document_id}.html, one flat folder), poll searches and bodies,
                polls/{meeting_id}.html
  retrieval/    logs and derived files: headline index, fetch log, run records,
                poll hits, code_labels.csv
  samples/      the 48 bodies of check C10
  checks/c6/    the C6 check, kept apart from the corpus
  coding/       the coding texts and their views
  registry/     the registry files (§2)
  work/         screening sheets and their texts, format check, polls/views/,
                code_sets/, c6_app_check/
  reports/      reports written by the commands
```

- **No Reuters text in the repository.** The repository holds code, this protocol and reports with counts and IDs only. Tests use invented sentences.
- **Raw files are never edited.** If a story is requested again and the answer differs, the first body is kept and the difference logged.
- **File names reveal nothing.** `document_id` is `doc_` plus ten hexadecimal characters derived from the story ID, so a path shows neither the date nor the meeting.
- **The registry computes everything.** The retrieval scripts only store bodies and log requests. The registry reads the stored files and computes each hash and every D20 field itself.

**The coding text.** Both evidence arms (hand coding and the model) read the same text, built once from the stored data after screening and stored with its SHA-256 (reference code: `registry/coding_text.py`):

- the cleaned text (D20), paragraph by paragraph. Summary bullets are left out, because they repeat the body, unless they are the whole story (as in BRIEF items);
- a paragraph is a **heading** if all its letters are capitals and it does not end in a full stop, in a text that is mostly not in capitals. Headings are shown as context and are not coded. A text mostly in capitals is coded as it is;
- a coded paragraph that does not end in sentence punctuation is joined with the next one if that starts in lower case (headings set aside first), because Reuters' markup sometimes breaks a sentence across paragraphs;
- each paragraph is split into sentences by pySBD 0.3.4 (language "en", `clean=False`), so no sentence crosses a paragraph. A sentence ending in "a.m." or "p.m." is joined with the next when that begins with a time-zone abbreviation. Any other pySBD version is refused;
- the headline is shown above the text as context. It is not split, and nothing is coded from it;
- the SHA-256 is taken over compact UTF-8 JSON holding the headline as stored and the list `[[paragraph, kind, text], ...]`, where paragraphs are numbered from 0 among the coding text's paragraphs (a joined paragraph keeps the number of the first), kind is `sentence` or `heading`, and each sentence or heading is stripped of surrounding white space. The exact serialisation is that of `registry/coding_text.py` at the freeze commit. Every later step uses this stored text: hand coding, extraction, span checks and claim matching (codebook §2.5);
- neither arm sees the publication time, the meeting, the dateline, the byline or the update note. A document is known only by its `document_id`;
- dates written in the text are kept. Only the date-blind run removes them, by a rule written before that run, inside sentences, so sentence numbers do not change;
- the same view is used by the second coder and the adjudicator. The prompt pilot may change formatting only, never which text or metadata the model sees.

### D14 Thin meetings and gold replacement

- **All 34 meetings are covered:** headlines and texts reach back to 10.06.2022 (C1, C1b).
- **Thin meeting:** fewer than 3 eligible documents in the main window. It is kept, all its documents are taken, and it is flagged `thin`.
- **Gold replacement:** a thin gold meeting (one of the eight meetings coded by hand as the reference standard) is replaced from its own selection cell, the group of similar meetings it was drawn from, by `random.Random(14).choice(sorted(remaining))`, where `remaining` is the cell's other meetings that are not development meetings and not thin. The other gold meetings do not change. Three cells have no alternative and their meetings stay, flagged: 2023-09-14, 2024-10-17 and 2026-04-30.

### D15 Collection order

Texts were downloaded in a fixed order, so that the most important meetings would be complete first if the window were cut short:

1. 2025-04-17 and 2024-06-06;
2. the eight gold meetings;
3. the two prompt-pilot meetings;
4. the other 22, in the order `random.Random(23).sample(sorted(rest), 22)`: 2024-01-25, 2022-12-15, 2022-07-21, 2025-12-18, 2026-07-23, 2025-03-06, 2025-01-30, 2023-12-14, 2023-06-15, 2026-03-19, 2024-12-12, 2023-02-02, 2023-05-04, 2023-10-26, 2026-02-05, 2022-09-08, 2025-10-30, 2024-04-11, 2025-06-05, 2025-09-11, 2025-07-24, 2023-07-27.

The text run is complete (C16), so the order no longer matters.

### D16 Scope

Nothing was added during the window: no new sources, document types or fields. Ideas for other sources are recorded as future work. The D20 fields are not new data, because they are computed from the stored bodies.

### D17 Pilot meetings and seeds

|Use|Meetings|Rule|
|---|---|---|
|Codebook pilot; second-coder training|2025-04-17|Contested (SMA 65.9), a development meeting, not gold|
|Documents-per-day count (D18)|2025-04-17, 2024-06-06|Two development meetings|
|Prompt pilot|2023-03-16, 2026-06-11|`random.Random(87).sample(pool, 2)`, `pool` = the non-gold meetings except 2025-04-17, sorted by date. Drawn again only if D14 changes the gold set|
|Second-coder meeting order|2024-07-18, 2024-10-17, 2022-10-27, 2026-09-10, 2024-03-07, 2024-09-12, 2023-09-14, 2026-04-30|`random.Random(90).sample(sorted(gold), 8)`|
|Metadata rule test (§5)|Develop 2025-04-17; validate 2022-09-08 and 2026-03-19|Development meetings, not gold, one in each strategy regime|
|Ranking (D7), collection order (D15)|—|Seed 23|
|Gold replacement (D14)|—|Seed 14|
|Format check (§4)|—|Seed 5|
|Screening re-check (D19)|2025-04-17, 2024-10-17, 2026-04-30|Seed 19|
|Cleaning check samples (§6)|—|Seed 11|
|Recall check C6 (§7)|see §7|Seed 6|

### D18 Documents-per-day count

For 2025-04-17 and 2024-06-06, every eligible candidate is counted per day and per type over the whole window, and the share inside the quiet period is reported. Reported only; the windows do not change. For the whole collection: 17,843 headline rows over 1,520 window-days, 11.7 per calendar day on average, with 142 days returning nothing (139 of them Sundays). Weekdays and weekends are reported separately.

### D19 Screening re-check

Fifty screening decisions are made a second time, without the first decisions in view, to check that screening is stable.

- **Meetings:** 2025-04-17 and two gold meetings, one per archive format, each drawn with a new `random.Random(19)`: **2024-10-17** (old) and **2026-04-30** (new).
- **Pool:** hand decisions only, taken from the first decision logged for each candidate. E2 and automatic E5 rows are never hand decisions, so they are left out.
- **Strata:** 25 candidates first judged eligible and 25 first excluded, each drawn with a new `random.Random(19)` over sorted candidate IDs. A stratum with fewer than 25 is taken whole.
- **Timing:** once the three meetings are screened, and at least seven days after the last of their first decisions.
- **Reported:** agreement on eligible versus excluded, and on the type among items judged eligible both times, as per-cent agreement and Krippendorff's α (nominal), overall and per stratum. First decisions are not changed.

### D20 Text preparation (cleaning)

One rule prepares every body, in both markup eras: `registry/story_text.py`. Raw bodies are never changed, so the rule can be run again.

**Removed:**

- the dateline ("FRANKFURT, Sept 10 (Reuters) -") in all its forms, including those naming several places, and generally everything up to and including "(Reuters) -" when it occurs within the first 20 words of the first paragraph that is not a bullet;
- front matter: update notes, opinion disclaimers and bylines. Old-markup front matter is recognised only at the opening of the story, so prose further down is never matched;
- the market-analyst disclaimer, wherever it stands in the story. It sets `has_opinion_disclaimer` and is not counted as front matter;
- images, captions, related-link boxes, sign-off and contact lines;
- column credits: a bracket that opens with "(by" and a capitalised word and contains "Twitter", an @handle, "Charts by", "Graphics by" or "Editing by";
- codes and addresses: RIC and topic-code links, poll app links, mail and messaging links, bare web addresses, story links whose text is only a story code, codes in square or angle brackets ("[ENAV.MI]", "<.SPX>"), the label "Further company coverage:", and e-mail addresses written as text;
- LIVE MARKETS boilerplate: the welcome and contact lines, the "CLICK HERE" lines, the lines with bracketed names, and the block listing earlier posts;
- lines made only of punctuation, lone `*` marks, and brackets left empty.

**Kept:** links that wrap words of a sentence, as words; summary bullets. Bullets count towards the word count, so that a BRIEF item, whose bullets are the whole story, is not lost as E5. (The coding text leaves bullets out unless they are the whole story, D13.)

**Recorded as fields** in `texts.csv`:

|Field|Content|
|---|---|
|`dateline_city`, `dateline_source`|the dateline's city, and whether it came from a separate element or the text|
|`byline`, `update_note`|the removed author lines and update notes|
|`has_opinion_disclaimer`|whether an opinion or market-analyst disclaimer was removed (a D5 `analysis` marker)|
|`has_summary_bullets`, `summary_word_count`|the bullet block. Not comparable across eras for BRIEFs, and not used in any analysis|
|`front_matter_words`, `front_matter_flag`|words removed as front matter; the over-strip flag|
|`raw_word_count`, `body_word_count`, `kept_share`|words before and after cleaning, and their ratio|
|`link_words_dropped`|words removed as codes, contacts or addresses|
|`lead_route`, `lead_offset`, `summary_before_lead`|the lead marker and where the marked lead sits in the cleaned text|

**For screening and versions:** the screening text is the first 150 words of the cleaned text (stored as `candidates.lead`). Test 3 of D6 uses its first 30 words.

**Lead markers are recorded, never used to select text.** `lead_route` is `tr-npp-lead` (old marker), `tr-story-p1` (new marker), `unmarked-text`, or `empty` (no words after cleaning).

**Over-strip flag.** `front_matter_flag` is set if more than 25 words were removed as front matter, or if a removed note or byline ends like a sentence (the opinion disclaimer excepted). Flagged texts are reviewed under §6.

**Cleaning version.** `cleaning_version` is the first 12 characters of the SHA-256 of `story_text.py`. Every row of `texts.csv` carries the same version, and the registry refuses to load if it differs from the current file. At the freeze it is `d237ec951bb6`. `reprepare` runs D20 again on every raw body and rewrites the fields; if screening has begun, it lists the screened candidates whose screening text changed, and those decisions are reviewed and the review logged. A changed word count that crosses 100 words is caught by the registry's own E5 check. `validate --check-files` recomputes every hash and field from the raw files and refuses any difference.

---

## 2 Registry

All registry files are written only by `registry_cli.py`. It checks every row and every link before writing and logs each change in `registry/registry_log.jsonl`. A hand edit is refused the next time the registry loads. Times are UTC.

|File|One row per|Main columns|
|---|---|---|
|`meetings_windows.csv`|meeting|windows (D2), gold flag, roles. SHA-256 `c7d7a5c41103ba8c3d1e0fb4231f73c67bb4a9c1d3cca64ef4bdd43cf8230a1b`|
|`query_log.csv`|day request (1,520)|query text, date, run time, hits, tool version, note|
|`candidates.csv`|distinct story ID (C00001–C16981)|story ID, chain ID, version, headline, `lead` (screening text), times, first publication and its flags, meeting, period, word count, urgency, subject and RIC codes, type, status, exclusion code, `duplicate_of`, rank, `replaces`, note|
|`texts.csv`|requested body|document ID, raw path, SHA-256, retrieval time, fetch status (`ok`, `empty`, `not_found`, `failed`), cleaning version, D20 fields|
|`documents.csv`|ranked document|IDs, meeting, selection, type, rank, period, hashes (body and coding text), word count, replaced document|
|`polls.csv`|meeting|poll status, story ID, headline, time, quiet-period flag, counts per outcome, sizes, most common outcome, raw path, SHA-256, note|

**Status of a candidate:** `unscreened`, then `eligible` or `excluded`; after ranking, `selected` (ranks 1–10), `reserve` (11–15, main period only) or `other_eligible`. Statuses follow from the ranks and are never typed.

**Selection label** in `documents.csv`: `all_eligible` (ten or fewer eligible, all taken), `priority`, `random_fill`, `reserve`, `other` or `excluded_after_read` (D8). It records how the document was chosen and does not change.

**The log also records** each candidate's first screening decision and its time (D19), every version proposal with its decision (C11), every automatic E5 run, and every review (`log-review`).

**Screening sheet.** Screening is done in a sheet exported per meeting and applied all at once or not at all.

- **Shown:** candidate ID, period, time, word count, version, headline, screening text, urgency, `lead_route`, byline, update note, `has_opinion_disclaimer`, and a path to the cleaned text.
- **Never shown:** RIC codes and subject codes. The code refuses a sheet with these columns.
- **Version proposals** are in read-only columns and never pre-filled; an unchanged sheet decides nothing (D6).
- Automatic E5 rows do not appear in the sheets.

---

## 3 Checks and results

|#|Check|Result|
|---|---|---|
|C1|Headlines reach back to 10.06.2022|**Pass.** 1,520 window-days, 17,843 rows, 16,981 stories, 34 meetings, no failed days. 142 days had no results: 139 Sundays, 2 Saturdays, and 26.07.2024, which the Workspace app confirmed as a quiet day for ECB news|
|C1b|Texts reach back as far|**Pass.** Texts from June 2022|
|C2|Exporting texts by hand|Superseded: texts were retrieved by API|
|C3|Data Library under this licence|**Pass.** `lseg-data` 2.1.1, desktop session, full archive|
|C4|Time zones|**Pass.** The API returns UTC with a `Z`|
|C5|Versions and chain IDs|**Pass, with a correction.** Story IDs are `base:version`. `instanceOf` is not a chain ID. Versions are separate records only from 29.07.2025|
|C6|How many eligible stories the tag misses (§7)|**Searches and app check done; screening and report after the freeze.** The mention query matches headlines only, so the check is headline-based and its miss share is a lower bound. Six days: M = 34, T = 76, U = 5; the blind sheet holds 81 items. App check: no item in the app is missing from T (details in §7)|
|C7|Hours per meeting|Superseded: collection was scripted|
|C8|Polls|**Poll stage run for all 34 meetings (03.11.2026).** All 13 topic-route items are data files without text; every poll comes from the candidate list (D12). Still to do after the freeze: read and record the polls, including whether the D12 fields can be read for 2025-04-17|
|C9|Lead markup over time|**Done.** One switch between July and August 2025. After it, about a third of stories have no marker. So screening and versions use the cleaned text, not markers (D20)|
|C10|Cleaning on 48 stories|**Done.** Front-matter removal took 3–16 words per story and never removed a lead. No code, address or contact detail left in any text. After the C17 fixes, 29 of the 48 change, all as intended. Side effects: `lead_offset` is empty where the marked lead was the LIVE MARKETS welcome line; a space is left before a comma where an angle-bracket code is removed; one story (09) gains 8 coded sentences, because once its disclaimer is removed its bullets are the whole story|
|C11|Version structure|**Done.** 766 base IDs have more than one version. 2,166 of 2,201 updates are filed under a new base ID, so test 1 alone misses most updates. The template rule removes 2,337 of 3,261 headline pairs, nearly all daily diaries. How false and missed links are counted is set out below|
|C12|Withdrawal status in metadata|**Done.** No withdrawal field exists, so E9 is assigned by hand (D4)|
|C13|Timestamps and archive formats|**Done.** Two archive formats (old to 28.07.2025, new from 29.07.2025). `firstCreated` is not a reliable first-publication time, hence the rule in D6. On the collection: 1,685 corrections, 2 placeholders, 20 records flagged; E2 for 69 stories (75 records) published outside the windows or on a decision day, and for 16 old-format stories with no version in their period|
|C14|Source and language per item|**Done.** All items pass. The language tag is not always right, so `language-check` lists possible non-English texts after the freeze, and their number is reported. A text that screening finds not to be in English is E1|
|C15|Text-run pilot|**Done (01.11.2026).** 947 stories of 2025-04-17 and 2024-06-06, all stored|
|C16|Text run|**Done (02–03.11.2026).** 16,981 stories requested: 16,960 stored, 0 empty, 21 not in the archive on two dates. All 21 are in the main window of 2025-09-11 (not gold), published 29.07–01.08.2025, the first days of the new format: 16 alerts (E5) and 5 stories (E7), **lost from the corpus**|
|C17|Cleaning look before the freeze|**Done (03.11.2026).** Details below|

**Counting false and missed version links (C11).** Every applied sheet logs, for each row with a proposal or an E6, the proposal, the decision and an outcome: `confirmed`, `e6_other_kept` (E6, but of another version), `rejected`, `undecided` or `e6_without_proposal`. Each candidate's last record counts.

- **False links:** `rejected` as a share of `confirmed` + `e6_other_kept` + `rejected`.
- **Missed links:** `e6_without_proposal`, plus E6 rows marked after ranking (D8).
- `e6_other_kept` is reported on its own.
- At the end of screening no row may be `undecided`.
- These counts cover only rows the coder saw; automatic E5 rows are not among them.

**C17: cleaning look before the freeze.** On 03.11.2026, with approval, before `register-texts` and before any §6 value was seen, the cleaning was checked through counts over the 16,960 texts and the §4 views (script `checks/d20_fix_counts.py`; three runs, all in the registry log, reports `reports/d20_fix_counts_20261103T213949Z`, `…214411Z`, `…215113Z`).

- **Found:** 265 datelines left; angle-bracket codes (11,047 in 1,863 texts); LIVE MARKETS boilerplate in 1,337 texts; 87 sentences split after "a.m." or "p.m."; in the 944 pilot texts, 698 very short sentences and 91 sentences starting in lower case, most from sentences broken across paragraphs. (The welcome and contact lines, about 1,320, and the earlier-posts headings, 1,256, were counted separately; the first report's lower figures came from a pattern that matched only at the start of a paragraph.)
- **Fixed:** in D20 and D13, as written above (commits `01c7152`, `3e45e23`).
- **After:** 4 datelines left; angle-bracket codes 0; boilerplate 0; "a.m./p.m." splits 0; 43,303 headings shown as context in 4,674 texts, and 355 texts mostly in capitals coded as they are; 1,422 broken sentences joined in 510 texts; `has_opinion_disclaimer` in 3,918 texts; in the pilot texts, 295 very short sentences and 1 lower-case start.

---

## 4 Codebook format check

**Done (03.11.2026).** Before the freeze, three stories of 2025-04-17 were read in the coding-text view, one of each kind, each picked with a new `random.Random(5)`: a markets story (C11212, LIVE MARKETS), a story with bullets (C11266) and a plain story (C11340). Likely sentence-split errors were also counted over the 944 texts placed in 2025-04-17 and 2024-06-06, by rules fixed before any count: sentences under 3 or over 80 words; sentences starting with a lower-case letter; sentences whose last word is a common abbreviation (such as "Mr.", "a.m." or "U.S.", from a fixed list in the `format-check` code) or a single initial; and sentences with unbalanced quotation marks. A match is a case for review, not an error.

The plain story had no problem. The other two showed LIVE MARKETS boilerplate, a dateline with its date, splits after "a.m.", an angle-bracket code and a heading. Counts over 21,761 sentences: 698 under 3 words, 38 over 80 words, 91 lower-case starts, 31 abbreviation endings, 30 unbalanced quotes. These led to the fixes in C17. Only structural problems could change the rules; what the texts say did not.

---

## 5 Metadata exclusion rule: result

**What was tested.** Whether a rule using metadata could exclude candidates before hand screening, to save work. The rule could only exclude, and only if it lost **zero** eligible stories on the development meeting and on each of the two validation meetings (D17). D3 stays the definition of eligibility. Shape of the rule: _no code from a named policy set, and an equity-style RIC present → E3_. An equity-style RIC is a RIC matching `^R:[A-Za-z0-9]{1,10}(?:_[a-z]{1,2})?\.[A-Z]{1,3}$` (for example `R:CABK.MC`).

**Policy set.** Fixed by category before any count was made (03.11.2026, 21:00): 282 codes, marked in `work/code_sets/code_sets_worksheet.csv` (all `A:` and `I:` codes, 21 `E:` codes, 59 codes for other central banks, the significant-news and top-news flags, the other `M:` categories, and `B:261`). The codes found on nearly every candidate (`M:1QD`, `M:DU`, `M:E7`, `M:I`, `M:N`, `M:8`, `M:K`) are not in it. 14 borderline codes were listed separately. Codes less frequent than `B:261` were not marked; adding them could only lower the count. The codes cite `code_labels.csv` after the first run (SHA-256 `6f3d3f98…`); the worksheet's SHA-256 is `7ffdea7e…`, so it can be shown that the set was not changed after the counts.

**Result** (no screening was used): 4,794 candidates carry an equity-style RIC, and all but one also carry a policy code. The rule would remove 1 of 16,890 candidates (in 2025-10-30), and 0 in each of the three test meetings; with the borderline codes, 0 (reports `reports/rule10_preview_9afe78f.json` and `…_borderline_9afe78f.json`).

**Decision: the rule is not used.** It meets the criterion trivially but saves no work. That a rule removing very little would not be used was stated before the counts. The policy set was not narrowed after the counts.

---

## 6 Pre-registered check: cleaning across markup eras (run by the `section11` command)

**Why.** Reuters changed its markup between July and August 2025 (C9), and the archive format changes at the same point (C13). The ECB's 2025 strategy regime starts with the meeting of 24.07.2025. So a difference between the regimes could come from the ECB, from Reuters' HTML or from the archive format. This check makes sure the cleaning treats both eras alike.

|Strategy regime|Old markup|Window spans the switch|New markup|
|---|---|---|---|
|2021|24|0|0|
|2025|1|1 (2025-09-11)|8|

**When.** After `register-texts` and before any screening (`registry_cli.py section11`). Before the freeze the cleaning was looked at only through the pilot counts (C15) and the cleaning look (C17). C17's counts of codes left in the texts overlap with one §6 failure type below; no other §6 value was computed.

**Measured by markup era** (old: before 01.08.2025; new: from 01.08.2025):

- the share of each `lead_route`;
- `front_matter_words` and the share with `front_matter_flag`;
- `kept_share` (`body_word_count / raw_word_count`);
- `link_words_dropped`, per text and as a share of `raw_word_count`;
- among texts with a lead marker, the share whose cleaned text does not begin with the lead or the bullets;
- the share under 100 words, and the share with `lead_route = empty`;
- by archive format (old: before 29.07.2025): the share of candidates in proposed version groups, by test, and the share made E2 by each reason.

**Per-text failures.** Each case is a possible cleaning error and is listed:

- a text with a lead marker whose cleaned text does not begin with its lead or bullets. Stated in advance: LIVE MARKETS stories whose marked lead was the welcome line, now removed, will be listed (two among the C10 stories); this is not a cleaning error;
- `front_matter_flag` true;
- a code left in the text, found by these patterns: RIC-like tokens (`\b[A-Z0-9]{2,}\.[A-Z]{1,3}\b`), codes in square brackets (`\[[A-Z0-9][A-Z0-9.=^/_&-]*\]`) and in angle brackets (`<[^<>\s]{1,40}>`), story codes (`\bn[A-Z0-9]{9}\b`), the label "Further company coverage", `http://`, `https://` and `reuters://` addresses, e-mail addresses, and @handles (`(?<![\w.])@\w{2,}`). Some ordinary words match too, so only matches confirmed as codes count;
- `kept_share` below 0.5;
- a text under 100 words only because of cleaning (100 or more words before).

Up to 100 cases per era, all are reviewed against the raw body; above that, 100 per era drawn with a new `random.Random(11)` over the cases sorted by document ID. A case caused by the cleaning rule is fixed in `story_text.py`, all texts are prepared again, and the check is run again. Stated in advance: a short item that loses only datelines (including text before "(Reuters) -"), front matter, the market-analyst disclaimer, contact and sign-off lines, LIVE MARKETS boilerplate, separator lines, labels or link text is not a cleaning error, however low its `kept_share`, and even if cleaning takes it under 100 words. A RIC left in a text is always fixed, because screeners must not see one.

**Era comparisons.** The story mix differs between eras, so eras are compared within groups of the same headline prefix (the first prefix after version prefixes are removed; headlines without a prefix form one group), for groups with at least 30 texts in each era. A review is triggered if, within a group:

- the median `kept_share` differs by more than 0.05;
- the median share of `link_words_dropped` differs by more than one percentage point;
- the share with `lead_route = empty`, or the share under 100 words, differs by more than two percentage points.

A review reads 20 texts of that group and era, raw against cleaned, and records whether the cause is the cleaning or the content. For a median trigger, the 20 with the most extreme values; for a share trigger, 20 drawn from the flagged texts with a new `random.Random(11)` over sorted document IDs. Only a cleaning cause leads to a change.

**Archive format.** Version-group and E2 shares are expected to differ by format, because test 1 of D6 works only in the new format. They are reported, not used as triggers.

The thresholds were set from the C10 sample before any full value was seen and are not changed. Screening and extraction results are not compared by era here, so the cleaning cannot be tuned on results.

**Reported either way:** the measures by era and group, every review and its finding, the per-text failures and their causes, any change to the cleaning, and the counts of each `lead_route`.

---

## 7 Pre-registered check: recall of the tagged query (C6)

**Written before any mention search was run** (committed in `70f0c94`, 01.11.2026).

**Why.** The corpus is retrieved by Reuters' ECB tag (D11). An eligible story without the tag is missed. This check estimates how many. It does not change the query or the corpus; the result is a stated limitation.

**Days.** Six weekdays of the windows, drawn before any search with a new `random.Random(6)` per archive format: `random.Random(6).sample(sorted(days), k)`, four old-format and two new-format days. They are used as drawn.

|Format|Day|Window|
|---|---|---|
|old|06.10.2022|main window of 2022-10-27 (gold)|
|old|27.05.2024|main window of 2024-06-06|
|old|04.10.2024|main window of 2024-10-17 (gold)|
|old|10.07.2025|main window of 2025-07-24|
|new|25.09.2025|main window of 2025-10-30|
|new|21.07.2026|quiet period of 2026-07-23|

**Mention query**, per day, with the source and language filters of D11 and without the tag:

```
("ECB" OR "European Central Bank" OR "Lagarde" OR "Governing Council") AND Language:LEN AND Source:RTRS
```

A story naming only another Council member is outside the check. A test on a day outside the sample (2024-05-28) showed that the query matches headlines only (0 of 5 probes returned). So the check is **headline-based**: an untagged story that names the ECB only in its text is not seen, and the miss share is a **lower bound**.

**Sets.** M: items returned by the mention query. T: the day's tagged candidates. U = M minus T: mentions without the tag. T minus M is reported too. Result: M = 34, T = 76, U = 5. The bodies of U are stored in `THESIS_DATA/checks/c6/`, never in the registry or the corpus.

**Screening.** One sheet holds U and T (81 items), shuffled with `random.Random(6)`, with nothing showing which set an item is from. Each item is judged by D3 only, as eligible or not, from the headline and screening text, with the full text when unclear. These decisions serve this check only.

**Measure.** Miss share = eligible in U / (eligible in U + eligible in T), with a 95% Wilson interval, overall and by archive format. The eligible items of U are listed by headline prefix. With six days the interval will be wide; that is stated.

**Interpretation, fixed in advance.** Below 5%: a minor limitation. From 5% to 15%: a material limitation, stated with the types of story missed. Above 15%: the thesis states that the corpus represents ECB-tagged Reuters coverage, not all Reuters coverage of the ECB, and a mention-based corpus is future work. The query and corpus are never changed.

**App check (done 05.11.2026).** For 06.10.2022 and 25.09.2025, the ECB topic list in the Workspace news app was compared with T. No item in the app is missing from T. 06.10.2022: 25 in the app, 25 in T, the same items. 25.09.2025: 7 in the app, 10 in T; the 3 extra items in T are ECB monetary-statistics alerts, which will be automatic E5. Files in `work/c6_app_check/`. No screenshots were saved; the result rests on the counts read in the app.

**Reported either way:** the query and the body test; |M|, |T|, |U| and |T minus M| per day; the screening counts; the miss share with its interval, overall and by format; the missed eligible items by type; the app check.

---

## Appendix: collection windows

All dates in Frankfurt time. The main window ends the day before the quiet period. Decision days are excluded.

| Meeting    | Main window             | Quiet-period window     | Main days | Role                                           |
| ---------- | ----------------------- | ----------------------- | --------- | ---------------------------------------------- |
| 2022-07-21 | 2022-06-10 – 2022-07-13 | 2022-07-14 – 2022-07-20 | 34        |                                                |
| 2022-09-08 | 2022-07-22 – 2022-08-31 | 2022-09-01 – 2022-09-07 | 41        | §5 validation                                 |
| 2022-10-27 | 2022-09-09 – 2022-10-19 | 2022-10-20 – 2022-10-26 | 41        | gold                                           |
| 2022-12-15 | 2022-10-28 – 2022-12-07 | 2022-12-08 – 2022-12-14 | 41        |                                                |
| 2023-02-02 | 2022-12-16 – 2023-01-25 | 2023-01-26 – 2023-02-01 | 41        |                                                |
| 2023-03-16 | 2023-02-03 – 2023-03-08 | 2023-03-09 – 2023-03-15 | 34        | prompt pilot                                   |
| 2023-05-04 | 2023-03-17 – 2023-04-26 | 2023-04-27 – 2023-05-03 | 41        |                                                |
| 2023-06-15 | 2023-05-05 – 2023-06-07 | 2023-06-08 – 2023-06-14 | 34        |                                                |
| 2023-07-27 | 2023-06-16 – 2023-07-19 | 2023-07-20 – 2023-07-26 | 34        |                                                |
| 2023-09-14 | 2023-07-28 – 2023-09-06 | 2023-09-07 – 2023-09-13 | 41        | gold                                           |
| 2023-10-26 | 2023-09-15 – 2023-10-18 | 2023-10-19 – 2023-10-25 | 34        |                                                |
| 2023-12-14 | 2023-10-27 – 2023-12-06 | 2023-12-07 – 2023-12-13 | 41        |                                                |
| 2024-01-25 | 2023-12-15 – 2024-01-17 | 2024-01-18 – 2024-01-24 | 34        |                                                |
| 2024-03-07 | 2024-01-26 – 2024-02-28 | 2024-02-29 – 2024-03-06 | 34        | gold                                           |
| 2024-04-11 | 2024-03-08 – 2024-04-03 | 2024-04-04 – 2024-04-10 | 27        |                                                |
| 2024-06-06 | 2024-04-12 – 2024-05-29 | 2024-05-30 – 2024-06-05 | 48        | per-day count                                  |
| 2024-07-18 | 2024-06-07 – 2024-07-10 | 2024-07-11 – 2024-07-17 | 34        | gold                                           |
| 2024-09-12 | 2024-07-19 – 2024-09-04 | 2024-09-05 – 2024-09-11 | 48        | gold                                           |
| 2024-10-17 | 2024-09-13 – 2024-10-09 | 2024-10-10 – 2024-10-16 | 27        | gold                                           |
| 2024-12-12 | 2024-10-18 – 2024-12-04 | 2024-12-05 – 2024-12-11 | 48        |                                                |
| 2025-01-30 | 2024-12-13 – 2025-01-22 | 2025-01-23 – 2025-01-29 | 41        |                                                |
| 2025-03-06 | 2025-01-31 – 2025-02-26 | 2025-02-27 – 2025-03-05 | 27        |                                                |
| 2025-04-17 | 2025-03-07 – 2025-04-09 | 2025-04-10 – 2025-04-16 | 34        | codebook pilot; per-day count; §5 development |
| 2025-06-05 | 2025-04-18 – 2025-05-28 | 2025-05-29 – 2025-06-04 | 41        |                                                |
| 2025-07-24 | 2025-06-06 – 2025-07-16 | 2025-07-17 – 2025-07-23 | 41        |                                                |
| 2025-09-11 | 2025-07-25 – 2025-09-03 | 2025-09-04 – 2025-09-10 | 41        | spans the markup switch (§6)                  |
| 2025-10-30 | 2025-09-12 – 2025-10-22 | 2025-10-23 – 2025-10-29 | 41        |                                                |
| 2025-12-18 | 2025-10-31 – 2025-12-10 | 2025-12-11 – 2025-12-17 | 41        |                                                |
| 2026-02-05 | 2025-12-19 – 2026-01-28 | 2026-01-29 – 2026-02-04 | 41        |                                                |
| 2026-03-19 | 2026-02-06 – 2026-03-11 | 2026-03-12 – 2026-03-18 | 34        | §5 validation                                 |
| 2026-04-30 | 2026-03-20 – 2026-04-22 | 2026-04-23 – 2026-04-29 | 34        | gold                                           |
| 2026-06-11 | 2026-05-01 – 2026-06-03 | 2026-06-04 – 2026-06-10 | 34        | prompt pilot                                   |
| 2026-07-23 | 2026-06-12 – 2026-07-15 | 2026-07-16 – 2026-07-22 | 34        |                                                |
| 2026-09-10 | 2026-07-24 – 2026-09-02 | 2026-09-03 – 2026-09-09 | 41        | gold                                           |