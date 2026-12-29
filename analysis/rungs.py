"""The ladder of rungs and the Brier score (DESIGN.md §5.4).

| Rung | Distribution over cut, hold, hike |
| ---- | --------------------------------- |
| 1    | point mass on hold |
| 1b   | point mass on the previous decision (hold before 21 July 2022) |
| 2    | decision model on gold evidence (first-rank acceptabilities) |
| 2b   | decision model on the second coder's evidence, at fully double-coded meetings |
| 3    | decision model on model evidence, for each extraction run |
| 4    | the SMA distribution, normalised (from 26 October 2023) |
| 5    | the poll's modal set, 1/m on each of its m outcomes; also without tied meetings |

The Brier score of a meeting is Σ (p_k − o_k)² over cut, hold and hike: 0 is
perfect, and 2 is a point mass on a wrong outcome.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Optional

ALTERNATIVES = ("cut", "hold", "hike")
RUNGS = ("1", "1b", "2", "2b", "3", "4", "5", "5_untied")


def point(decision: str) -> dict[str, float]:
    if decision not in ALTERNATIVES:
        raise ValueError(f"decision {decision!r}")
    return {a: float(a == decision) for a in ALTERNATIVES}


def distribution(p: Mapping[str, float]) -> dict[str, float]:
    """Checked: the three alternatives, non-negative, summing to one."""
    if set(p) != set(ALTERNATIVES):
        raise ValueError(f"a distribution over {ALTERNATIVES}, not {sorted(p)}")
    if any(v < 0 for v in p.values()) or abs(sum(p.values()) - 1) > 1e-9:
        raise ValueError("probabilities must be non-negative and sum to one")
    return {a: float(p[a]) for a in ALTERNATIVES}


def brier(p: Mapping[str, float], realised: str) -> float:
    p = distribution(p)
    return sum((p[a] - (a == realised)) ** 2 for a in ALTERNATIVES)


def poll(n_cut: int, n_hold: int, n_hike: int) -> tuple[dict[str, float], int]:
    """Rung 5: the poll's modal set, 1/m on each of its m outcomes."""
    counts = dict(zip(ALTERNATIVES, (n_cut, n_hold, n_hike)))
    top = max(counts.values())
    if top <= 0:
        raise ValueError("a poll with no answers")
    modal = [a for a in ALTERNATIVES if counts[a] == top]
    return {a: (1 / len(modal) if a in modal else 0.0) for a in ALTERNATIVES}, len(modal)


def rung1() -> dict[str, float]:
    return point("hold")


def rung1b(previous: str) -> dict[str, float]:
    return point(previous)


def rung4(sma_p: Mapping[str, float]) -> dict[str, float]:
    """The SMA distribution after division by its raw sum (sma.Distribution.p)."""
    return distribution(sma_p)


def ladder(realised: Mapping[str, str], previous: Mapping[str, str],
           model: Mapping[str, Mapping[str, Mapping[str, float]]] = {},
           sma: Mapping[str, Mapping[str, float]] = {},
           polls: Mapping[str, tuple[int, int, int]] = {}) -> dict:
    """Per meeting and rung: the distribution and its Brier score; and the
    mean per rung. realised and previous: meeting -> decision. model: rung
    ("2", "2b", "3" or a named run) -> meeting -> acceptabilities. sma:
    meeting -> normalised distribution. polls: meeting -> (cut, hold, hike)."""
    rows = []
    for mid in sorted(realised):
        dists: dict[str, Optional[dict]] = {"1": rung1(), "1b": rung1b(previous[mid])}
        for r, by_meeting in model.items():
            if mid in by_meeting:
                dists[r] = distribution(by_meeting[mid])
        if mid in sma:
            dists["4"] = rung4(sma[mid])
        if mid in polls:
            p, m = poll(*polls[mid])
            dists["5"] = p
            if m == 1:
                dists["5_untied"] = p
        for r, p in dists.items():
            rows.append({"meeting_id": mid, "rung": r, **p, "brier": brier(p, realised[mid])})
    return {"rows": rows, "means": mean_brier(rows)}


def mean_brier(rows: Iterable[dict]) -> dict[str, dict]:
    by: dict[str, list[float]] = {}
    for r in rows:
        by.setdefault(r["rung"], []).append(r["brier"])
    return {r: {"meetings": len(v), "mean": sum(v) / len(v)} for r, v in by.items()}
