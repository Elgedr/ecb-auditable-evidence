"""The model-only analyses on all 34 meetings (predictions rows 4, 15, 20; DESIGN.md §5.6):

* each criterion's contribution per meeting, and A4's at hike and hold
  meetings;
* A1 claims by label at cut, hold and hike meetings;
* change against continuation meetings;
* criteria without directional evidence, beside the acceptability of the
  realised decision;
* each criterion's mean local priorities per meeting, written to a CSV.
"""

from __future__ import annotations

import csv
import os
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

from claims.sheet import DIRECTIONS

from . import decision as dm
from .evidence import Claim
from .meetings import Meeting
from .variants import modal

Decisions = Mapping[str, dm.Decision]


def contributions(decisions: Decisions) -> list[dict]:
    return [{"meeting_id": m, **d.contributions} for m, d in sorted(decisions.items())]


def a4_by_decision(decisions: Decisions, meetings: Sequence[Meeting]) -> dict:
    """Row 4: A4's contribution at tightening and at holding meetings."""
    out = {}
    for label, kind in (("tightening", "hike"), ("holding", "hold")):
        values = [decisions[m.meeting_id].contributions["A4"] for m in meetings
                  if m.decision == kind and m.meeting_id in decisions]
        out[label] = {"meetings": len(values), "mean": float(np.mean(values)) if values else None,
                      "positive": sum(v > 0 for v in values), "negative": sum(v < 0 for v in values)}
    return out


def a1_labels(claims: Sequence[Claim], meetings: Sequence[Meeting]) -> dict[str, dict[str, int]]:
    """Row 15: A1 claims by label at cut, hold and hike meetings."""
    kind = {m.meeting_id: m.decision for m in meetings}
    n = Counter((kind[c.meeting_id], c.direction) for c in claims
                if c.criterion == "A1" and c.meeting_id in kind)
    return {k: {lab: n[(k, lab)] for lab in DIRECTIONS} for k in dm.ALTERNATIVES}


def change_vs_continuation(decisions: Decisions, meetings: Sequence[Meeting]) -> dict:
    """Row 20: the acceptability of the realised decision and how often it is modal."""
    out = {}
    for label, change in (("change", True), ("continuation", False)):
        ms = [m for m in meetings if m.change == change and m.meeting_id in decisions]
        acc = [decisions[m.meeting_id].acceptability[m.decision] for m in ms]
        out[label] = {"meetings": len(ms), "mean_realised": float(np.mean(acc)) if acc else None,
                      "realised_modal": sum(m.decision in modal(decisions[m.meeting_id].acceptability).split("|")
                                            for m in ms)}
    return out


def without_evidence(decisions: Decisions, meetings: Sequence[Meeting]) -> list[dict]:
    """Row 89: per meeting, criteria without directional evidence and the
    acceptability of the realised decision."""
    rows = []
    for m in meetings:
        if m.meeting_id not in decisions:
            continue
        d = decisions[m.meeting_id]
        rows.append({"meeting_id": m.meeting_id, "realised": m.decision,
                     "absent": sum(s == dm.ABSENT for s in d.status.values()),
                     "uninformed": sum(s == dm.UNINFORMED for s in d.status.values()),
                     "without_directional_evidence": sum(s != dm.DIRECTIONAL for s in d.status.values()),
                     "realised_acceptability": d.acceptability[m.decision]})
    return rows


LP_FIELDS = ("meeting_id", "criterion", "status", "cut", "hold", "hike")


def write_local_priorities(path: Path, decisions: Decisions) -> int:
    """Each criterion's mean local priorities per meeting, for the §8.1 chart."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    n = 0
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(LP_FIELDS)
        for m, d in sorted(decisions.items()):
            for c in dm.CRITERIA:
                w.writerow([m, c, d.status[c], *(repr(float(x)) for x in d.local_priorities_mean[c])])
                n += 1
    os.replace(tmp, path)
    return n
