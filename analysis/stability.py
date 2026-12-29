"""Re-run stability and date-blind movement (predictions rows 41, 42; DESIGN.md §4.7, D6).

On the gold documents, the main run is paired by match.py with a re-run, and
with the date-blind run. Reported: the share of claims paired, the direction
agreement and, for labels that changed, whether they moved towards the realised
decision or away from it.

The change rate is the share of paired claims whose label changed. The
date-blind run's change rate minus the re-run's, with a 95% bootstrap interval,
shows whether removing the dates moves the labels more than chance does.
Everything is given overall, by probe group and by release-date group.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping, Optional, Sequence

from . import alpha as alpha_mod
from . import config
from .evidence import Claim, Evidence
from .match import match
from .meetings import Meeting

OTHER = "other"
NO_DIRECTION = "no_direction"
MOVES = ("towards", "away", "neither", "to_no_direction", "from_no_direction")


def move(a: Claim, b: Claim, realised: str) -> Optional[str]:
    """How the label of a paired claim moved from a (main run) to b; None if unchanged."""
    if a.direction == b.direction:
        return None
    if b.direction == NO_DIRECTION:
        return "to_no_direction"
    if a.direction == NO_DIRECTION:
        return "from_no_direction"
    va, vb = a.direction_value, b.direction_value
    if realised == "hike":
        return "towards" if vb > va else "away"
    if realised == "cut":
        return "towards" if vb < va else "away"
    if abs(vb) == abs(va):
        return "neither"
    return "towards" if abs(vb) < abs(va) else "away"


def _restrict(ev: Evidence, documents: set[str]) -> Evidence:
    return Evidence(ev.name, [c for c in ev.claims if c.document_id in documents])


def compare(main: Evidence, other: Evidence, realised: Mapping[str, str]) -> dict:
    m = match(main.claims, other.claims)
    n_main, n_other, pairs = len(main.claims), len(other.claims), len(m.pairs)
    direction = [(a, b) for a, b in m.pairs if a.criterion != OTHER]
    moves = Counter(x for x in (move(a, b, realised[a.meeting_id]) for a, b in direction) if x)
    return {"claims_main": n_main, "claims_other": n_other, "pairs": pairs,
            "share_main_paired": pairs / n_main if n_main else None,
            "share_other_paired": pairs / n_other if n_other else None,
            "share_paired": 2 * pairs / (n_main + n_other) if n_main + n_other else None,
            "direction_pairs": len(direction),
            "direction_agreement": (sum(a.direction == b.direction for a, b in direction) / len(direction)
                                    if direction else None),
            "changed": sum(moves.values()),
            "change_rate": sum(moves.values()) / len(direction) if direction else None,
            "moves": {k: moves[k] for k in MOVES},
            "_pairs": direction}


def _change_measure(pairs: Iterable[tuple[Claim, Claim]], documents: Sequence[str]) -> alpha_mod.Measure:
    def fill(x, changed):
        x[0] += changed
        x[1] += 1
    return alpha_mod.Measure(alpha_mod._per_doc(documents, ((a.document_id, a.direction != b.direction)
                                                            for a, b in pairs), 2, fill), alpha_mod._ratio)


def group_figures(main: Evidence, rerun: Evidence, dateblind: Evidence, documents: Sequence[str],
                  realised: Mapping[str, str], replicates: int, seed: int) -> dict:
    docs = set(documents)
    main, rerun, dateblind = (_restrict(e, docs) for e in (main, rerun, dateblind))
    r, d = compare(main, rerun, realised), compare(main, dateblind, realised)
    documents = sorted(docs)
    out = {"documents": len(documents),
           "rerun": {k: v for k, v in r.items() if not k.startswith("_")},
           "dateblind": {k: v for k, v in d.items() if not k.startswith("_")}}
    if documents:
        counts = alpha_mod.resamples(documents, replicates, seed)
        diff = alpha_mod.difference(_change_measure(d["_pairs"], documents),
                                    _change_measure(r["_pairs"], documents), documents, counts)
        out["change_rate_difference"] = {"value": diff.value, "low": diff.low, "high": diff.high,
                                         "undefined": diff.undefined}
    return out


def stability(main: Evidence, rerun: Evidence, dateblind: Evidence, meetings: Sequence[Meeting],
              documents: Optional[Mapping[str, str]] = None, replicates: int = config.BOOTSTRAP_REPLICATES,
              seed: int = config.SEED_BOOTSTRAP) -> dict:
    """documents: the gold documents, document -> meeting (default every
    document with a claim in any of the three runs), so a document without
    claims still counts in its groups."""
    realised = {m.meeting_id: m.decision for m in meetings}
    meeting_of = dict(documents) if documents is not None else {
        c.document_id: c.meeting_id for e in (main, rerun, dateblind) for c in e.claims}
    docs_all = set(meeting_of)
    facts = {m.meeting_id: m for m in meetings}

    def docs_where(pred) -> list[str]:
        return sorted(d for d in docs_all if pred(facts[meeting_of[d]]))

    groups = {"all": sorted(docs_all)}
    for g in ("recalled", "dont_know", "wrong"):
        groups[f"probe_{g}"] = docs_where(lambda m, g=g: m.probe == g)
    groups["after_release"] = docs_where(lambda m: m.after_release)
    groups["before_release"] = docs_where(lambda m: not m.after_release)
    return {name: group_figures(main, rerun, dateblind, docs, realised, replicates, seed)
            for name, docs in groups.items()}
