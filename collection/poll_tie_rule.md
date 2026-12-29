# Tie rule for the Reuters poll (rung 5)

Fixed by the author on 11.11.2026, before any poll body is read. It fills a gap: protocol v1.0 D12 records the modal outcome as `tie` when two outcomes share the highest count, and thesis §7.2 scores the poll on its modal outcome only, but neither says how a tie is scored.

## Rule
- The poll's **modal set** is every outcome (cut, hold, hike) with the highest count among `n_cut`, `n_hold` and `n_hike`, as recorded by `add-poll`.
- For scoring, the poll places probability 1/m on each outcome in the modal set, where m is its size, and 0 on the others.
- It is scored with the multiclass Brier score of thesis §7.2, like every other rung.
- Without a tie (m = 1) this is the existing rule: all weight on the modal outcome, so the score is 0 or 2.

| Modal set | Realised decision in the set | Realised decision not in the set |
|---|---|---|
| one outcome (weight 1) | 0 | 2 |
| two outcomes (½ each) | 0.5 | 1.5 |
| three outcomes (⅓ each) | 2/3 | (not possible) |

## Also reported
- The number of meetings with a tie, for the gold meetings and the others separately.
- Rung 5 with the tied meetings left out, as a check.

## Alternatives not taken
- **Leaving tied meetings out of rung 5.** It loses meetings from a comparison of 34 meetings (8 gold meetings). It is kept as the check above.
- **Breaking the tie with a fixed outcome, such as hold.** It builds the no-change baseline (rung 1) into rung 5.

The split is the direct extension of "the modal outcome" to a set of modal outcomes, and it favours no decision.

## What was known when the rule was fixed
No poll body had been read. Poll headlines had been visible in the candidate list, including the screening sheets of 2025-04-17, 2024-10-17 and 2026-04-30. A headline gives at most the majority view and sometimes the size of the majority; none of those seen in the screening sheets suggested a tie.
