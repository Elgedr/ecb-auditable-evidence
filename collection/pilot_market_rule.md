# Threshold for market documents (protocol D5)
Fixed 07.11.2026, before any pilot coding.
- Documents: all eligible market documents of 2025-04-17, main and quiet period (5 at screening).
  They are coded in the pilot together with the selected main-period documents (ranks 1–10).
- Coding order: all pilot documents in one order, random.Random(30).shuffle over their sorted
  document_ids. Market and other documents are mixed.
- Count: claim rows that pass the span check, all criteria, including other and no_direction,
  counted from the pilot coding as first done.
- Rule: market stays eligible if mean claims per market document >= 0.5 x mean claims per
  selected non-market main-period document. Otherwise market is ineligible at every meeting:
  those documents get E8 with the note "market: D5 pilot rule", and each meeting's ranking
  is redone from the stored D7 order without them.
- Computed once, after all pilot coding; not recomputed after later codebook changes.
- Reported: per-document counts, both means, the ratio, and claims per 100 words (reported only).
  With five market documents the test is weak; this is stated.

Note (09.11.2026): the text above was written on 07.11.2026; the file was first committed on 08.11.2026 at 14:42:37 UTC (80ff8e5), which is the time that can be checked. No pilot coding had started. 2025-04-17 had been ranked on 07.11.2026 at 19:52:27 UTC; the ranking holds no claim counts, and the rule takes every eligible market document whatever its rank.
