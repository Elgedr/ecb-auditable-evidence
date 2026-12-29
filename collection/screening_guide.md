# Screening guide (protocol v1.0, D3–D6; guidelines and readings of 07.11–13.11)

**Status (13.11.2026): screening is complete.** All 34 meetings were screened, checked, applied, ranked and registered (16,981 candidates). This guide records the rules applied and is the guide for any re-screening (the D19 re-check, the C6 recall check). The precedents at the end were written down on 13.11, after screening ended.

## The routine for one meeting
1. Export: `registry_cli.py export-screening --meeting YYYY-MM-DD --out ~/thesis-data/work/YYYY-MM-DD.csv`
2. Fill in each row: either a **type** (`doc_type`) or an **exclusion code** (`exclusion_code`). Add `duplicate_of` for E6 and `link` (`same` or `different`) for every row with a version proposal, and a `note` for E8, E9 and any rejected version proposal.
3. Hand the sheet to Claude Code to apply (`apply-screening`). A row left empty stays unscreened and comes back in the next export.
4. Work in a tool that saves plain UTF-8 CSV with commas, or ask Claude Code to make an .xlsx copy and convert it back. Excel and Numbers can change the file when saving.
5. After applying: Claude Code ranks the meeting (`rank`) and registers its ranked documents (`add-document --meeting`). Reuters polls (E4) are never corpus documents. They are recorded separately, by hand (D12), under the poll tie rule of 11.11.

**The D19 re-check uses your first decision, so decide each row properly the first time.**

## What you see, and what you don't
- Shown: headline, screening text (the first 150 cleaned words), word count, urgency, period, time, byline, update note, opinion-disclaimer flag, version proposals, and a path to the full cleaned text.
- **When to open the full text:** when the headline or the opening names the ECB or a member, and something hints that policy comes later in the text. The hint can be the update note, an earlier version of the same story, or wording such as "ready to act". Otherwise decide from the headline and screening text. Start the reason with "Full text:" when you open it, so the opened rows can be counted. (See also P10.)
- Don't look anything up outside the sheet, such as the story online or what the ECB decided.

## Decide each row in this order
1. **DIARY- item** (an events calendar): **E5**, note `DIARY: table only`.
2. **Not in English**: **E1**.
3. **Reuters poll of economists**: **E4**. Polls are kept separately and are never corpus documents. **POLL-TAKE A LOOK pages** (rolling lists of Reuters poll results) are E4, with the note `TAKE A LOOK: poll index`.
4. **Not text, or too short**:
   - Under 100 words, or a graphic, video or table only: **E5**. A **headline list** (a weekend news list, a Top News page) is text, not E5: judge it by D3 like any row.
   - Rows flagged "under 100 words only after cleaning": **E5**. The review found the cleaning never cut real text. Judge it normally only if the text looks cut off.
   - A story with 0 words: **E5** if it is a graphic, video or table; otherwise **E7** (no text in the archive).
   - The one not-found story (C12100): **E7**, with a note on whether the headline alone would pass D3.
   - An "alert with a full text": judge it like any story. Only a one-line flash headline is an alert.
5. **Withdrawals** (rows marked by the withdrawal-word pattern):
   - An ADVISORY saying a story is withdrawn: the advisory itself is **E5**. The story it names is **E9**, with the advisory's story ID in the note.
   - A body that is itself a withdrawal notice: **E9**, with a note.
6. **The eligibility test (D3)**. A row is eligible only if both hold:
   - **(a)** The headline or first two paragraphs mention the ECB, the Governing Council or a named member of it.
   - **Summary bullets** at the top of a story are part of its opening, like the headline. The first two paragraphs are the first two after the bullets. So the ECB named only in a bullet passes (a); the ECB first named in the third paragraph after the bullets fails it.
   - Summary bullets are short lines at the top, followed by full paragraphs. A heading line (such as a LIVE MARKETS entry title) is not a paragraph. If the whole text is short lines, as in many FX BUZZ items, there are no summary bullets: each line counts as a paragraph.
   - **(b)** It refers to ECB monetary policy: interest rates, the policy stance, asset purchases or the balance sheet, the TPI, or an upcoming meeting or decision.
   - (b) needs a reference to an instrument or its setting (rates, purchases or the balance sheet, the TPI), the stance (how tight or loose policy is or should be), or the upcoming meeting or decision. A statement only about the inflation target, the outlook, or how long policy takes to work does not count.
   - Supervision, the digital euro, payments, staff, legal cases or the ECB's own finances fail (b), unless the item also refers to the policy decision.
   - For these subjects, "also refers to the policy decision" means the item reports a view on, or news about, the decision or the stance, such as a policymaker's comment on the next rate move. A background sentence that only uses past or expected rate moves to explain the item's subject (bank margins, central bank losses, a career move) does not count.
   - **National central banks' finances** fail (b) in the same way as the ECB's own finances.
   - The finances of **any** central bank (the ECB, a Eurosystem central bank, or another, such as the Swiss National Bank) fail (b) in the same way.
   - **"Ready to act" or financial stability:** a statement that the ECB is ready to act, or is watching financial stability or markets, passes (b) only if the text also mentions rates, bond buying, the TPI or the meeting.
   - Recurring D3 cases are settled by precedents P1–P10 at the end of this guide.
   - If it fails: **E3**.
7. **Versions (E6)**. When the sheet proposes that a row is a version of another, fill `link` first: `same` or `different`. Then apply the rules below.
   - Same story, and the story is eligible: the latest version published before the period ends is kept. The others get **E6**, and the proposal fills `duplicate_of`; you can name another version there instead.
   - **Latest** means the latest time in the sheet, even if Reuters' numbering says otherwise. In the old archive format an UPDATE can show an earlier time than its original; the original is then kept.
   - **Versions that differ in eligibility (D6).** The kept version is always the latest. If the latest version is eligible, every earlier version is E6 of it, even one that would fail D3 on its own. If the latest version is not eligible, the versions are not linked: judge each on its own. A version under 100 words stays E5, because step 4 comes first.
   - **Versions in two periods (D6).** A story belongs to the period of its first version. If a later version falls in the next period (for example, an RPT in the quiet period of a story first published in the main period), the kept version is the latest one published before the *first* period ends, and the later versions are E6 of it. The registry then counts them all in the first period. (Added 12.11 after 2022-07-21, C00705/C00710; no other applied sheet has a version pair across periods.)
   - **Several eligible versions, latest not eligible (D6).** If the latest version is not eligible but two or more earlier versions are, the latest *eligible* version is kept, and the other eligible versions are E6 of it. Versions that are not eligible keep their own code. One story never enters the ranking twice. (Added 13.11 after 2023-12-14, C06977/C06983/C06980; no earlier applied sheet has a version group with two or more eligible rows.)
   - **Same minute.** When two versions show the same minute, the exact time (seconds, from Claude Code) decides which is latest. An RPT is not latest because it is an RPT. If the seconds are equal too, the higher version number in the same chain is the later version. (13.11, after 2023-12-14, C07120/C07122; extended after 2025-09-11 C12333 and 2026-02-05 C13713.)
   - **Reused chain IDs (new format).** A test-1 proposal (same chain ID) can link unrelated stories when an ID is reused, and an alert can then carry another story's text. Judge whether it is the same story from the headline and the text, and reject the proposal (`different`, with a note) if not. A rejected record keeps its chain's meeting and period (D6). If it was published after that period ended and would pass D3, it is E8 with a note. (13.11, after 2026-02-05, C13841–C13846, C14529–C14531.)
   - Not the same story: reject the proposal, screen the row on its own, and write the reason in `note`.
   - Same story but not eligible: nothing is kept, so give each version its own code (usually E3).
   - Two near-identical stories with no proposal: you can still mark one E6 by hand.
8. **Anything that fits no code**: **E8**, with a note. Use it rarely; every E8 is reviewed at the end.
9. **If eligible, give the first type that applies:**

| Type | When | Usual markers |
|---|---|---|
| `sources` | Based mainly on unnamed ECB or Eurosystem officials or sources | "sources said", "people familiar with", EXCLUSIVE- |
| `interview` | Reuters' own interview with a named ECB or national central bank official | INTERVIEW-, "told Reuters in an interview" |
| `preview` | Mainly about the upcoming meeting: what is expected or at stake | PREVIEW-, week-ahead pieces |
| `analysis` | Analysis, column, explainer, factbox | ANALYSIS-, COLUMN-, BREAKINGVIEWS-, FACTBOX-, EXPLAINER-; opinion disclaimer flag |
| `market` | A markets report that discusses the upcoming decision | bond, FX, money-market reports, LIVE MARKETS, MORNING BID |
| `news` | Every other eligible item | — |

Read the whole prefix chain of the headline (`REFILE-UPDATE 2-`, `BUZZ-COMMENT-`).

**The content decides the type; the markers are only hints.** A piece that is mostly about the coming meeting is a `preview`, even if it starts with COLUMN-, ANALYSIS- or BREAKINGVIEWS-. If only about half of it is about the meeting, it is not a preview. This matters because previews and sources stories are selected first (D7).

**Reported views are `news`.** A story that reports what a named person or institution said or forecasts is `news`, even when it is about the coming meeting: a policymaker's speech, a bank's new rate call. `preview` is for pieces whose own subject is the coming meeting: a look-ahead, commentary on the odds, a factbox of forecasts.

**TEXT- transcripts.** A TEXT- item (the full Q&A of a Reuters interview) is its own item, not a version of the interview story. Screen it on its own; it is usually `interview`.

**Global Markets Forum and sideline remarks.** Remarks a named ECB or national central bank official makes at the Reuters Global Markets Forum, or to Reuters on the sidelines of an event, count as Reuters' own interview (`interview`).

**Central bankers outside the euro area.** In the `interview` type, a national central bank is a euro area (Eurosystem) central bank. A Reuters interview with another central banker, such as a Czech or Swedish one, is `news` if it is eligible.

## Order of screening
2025-04-17 (applied 07.11) → 2024-10-17 (11.11) → 2026-04-30 (11.11, 20:33 UTC) → the other six gold meetings (11.11) → 2024-06-06 (12.11) → the remaining 24, in four batches (12.11–13.11). The last sheet, 2026-07-23, was applied on 13.11.

The D19 re-check may start from 18.11, 20:33 UTC, seven days after the last first decision at its three meetings. Gold coding may start: all 8 gold meetings are screened and ranked (`collection/gold_rules.md`).

## Re-screening (the D19 re-check, the C6 recall check)
- Use this guide as committed on 13.11. Do not change it during a re-screening.
- Decide without the first decisions in view. While re-screening, do not open the applied sheets, the reasons files, the rank-check files, the registry or the after-freeze log.
- Decide from what the sheet shows, and open the full text under the same rule as before (including P10).
- When agreement is reported, each disagreement is classified afterwards: a reading or precedent dated after the first decision, or the same rule decided differently. The readings above carry their dates; the precedents below were first applied at checks made on 12–13.11, after the first decisions at the three D19 meetings (07.11–11.11).

## Precedents from the second checks (recorded 13.11)
The second checks settled the recurring cases below. The author accepted each decision when it was made, but the rules were written down only here, after screening ended. Applied decisions were not re-decided, so a sheet screened before a precedent may hold a decision that differs from it. A consistency audit after the D19 re-check lists these cases. The example IDs are from sheets checked on 12–13.11; none is from the three D19 meetings.

**P1. Members named without the word "ECB" (D3(a)).** A named member of the Governing Council passes (a) even if the opening never says "ECB": an Executive Board member, or the governor of a euro area national central bank in office on the day of the item (for example, "the governor of the Bank of France, [name], said"). A nominee or a former member is not a member. (C16041, 2026-07-23.)

**P2. Names the screening text does not show (D3(a)).** A row is judged on the headline and the screening text. If the ECB is named in paragraph 1 or 2 only after word 150, the screening text does not show it: the row fails (a), and the full text is not opened for it. (C10777, 2025-03-06; C14163, 2026-02-05.)

**P3. Rate references on subjects that are not exempt (D3(b)).** If the subject is not one of the exempt subjects (supervision, the digital euro, payments, staff, legal cases, central bank finances), any reference to an ECB rate or instrument passes (b), even in a background sentence: a past or expected rate move, the current rate level, past bond buying. The background exception above applies only to the exempt subjects. Typical cases: an ECB study or survey, an inflation release, a growth forecast that mentions the ECB's latest move. (C06943, 2023-12-14; C12436, 2025-09-11; C12478, 2025-10-30; C16195, 2026-07-23.)

**P4. Descriptions of the ECB's role or mandate (D3(b)).** A clause that only says what the ECB does ("the ECB, which sets interest rates for the euro area") or states its mandate ("we set rates to keep prices stable") is not a reference to a rate setting or to the stance. (C14062, 2026-02-05.)

**P5. Expected rates and the stance in market items (D3(b)).** In FX, bond and equity items, a line on the expected path of ECB rates or on the ECB's stance passes: Fed–ECB terminal rate spreads, the ECB rate outlook, an ECB seen as more hawkish or more dovish, an ECB whose tone has become less hawkish. (C06501, 2023-10-26; C07567, 2024-01-25; C10695, 2025-01-30; C11409, 2025-06-05; C13108 and C13254, 2025-12-18; C16376, 2026-07-23.)

**P6. Wraps that name the coming decision (D3(b)).** A market or options wrap that names the coming ECB meeting or decision (for example, option expiries that include the ECB decision) passes, if the line is in the screening text (P2). (C06560, 2023-10-26; C14805, 2026-03-19.)

**P7. Balance-sheet and liquidity items (D3(b)).** Lending out the ECB's or the Eurosystem's bond holdings is a balance-sheet measure and passes (C02483, 2022-12-15; C13111, 2025-12-18). The collateral framework, swap lines with other central banks and the euro repo facility for other central banks are not instruments for (b): such items are E3 unless they also refer to rates, purchases, the TPI or the meeting (C04378, 2023-05-04; C06982, 2023-12-14; C10268, 2024-12-12; C11603, 2025-06-05; C12421, 2025-09-11; C14182, 2026-03-19).

**P8. Publishing rate projections (D3(b)).** Whether the ECB should publish policymakers' rate projections (a "dot plot") concerns how the policy decision is communicated, and passes. (C08488, 2024-06-06; C09886, 2024-12-12.)

**P9. Career subjects (exempt as "staff").** Appointments, nominations, succession, and a member's departure or candidacy for another office count as "staff". They pass only with a view on, or news about, the decision or the stance. (E3: C13921, 2026-02-05. Passes on a nominee's stated view on the stance and on rates: C12554, 2025-10-30.)

**P10. When the screening text breaks off (full text).** (b) is judged on the whole item. Besides the pointers above, open the full text when the screening text stops just before the item says what it means for ECB policy, or when the opening presents the item as an input to policy (a survey or data series that policymakers watch). (C16101 and C16548, 2026-07-23.)