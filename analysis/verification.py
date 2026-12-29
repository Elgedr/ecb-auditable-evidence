"""Verification counts (DESIGN.md §4.8):

* rejected rows per run: documents whose response failed the schema, and claims
  whose span did not verify, per criterion;
* forced branches per criterion and arm;
* per attribution type, the share of directional claims pointing the way rates
  moved, with Wilson 95% intervals. This is reported only, and never used to
  set weights.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Mapping, Sequence

from claims.sheet import ATTRIBUTIONS
from claims.trees import CRITERIA

from . import config
from .evidence import Evidence
from .meetings import Meeting
from .rq1 import wilson

OTHER = "other"


def read_failures(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rejected(ev: Evidence, failures: Sequence[dict] = ()) -> dict:
    return {"schema_failures": len(failures),
            "schema_failures_by_reason": dict(Counter(f["reason"] for f in failures)),
            "span_failures": sum(ev.unverified.values()),
            "span_failures_by_criterion": {c: ev.unverified.get(c, 0) for c in (*CRITERIA, OTHER)}}


def forced(ev: Evidence) -> dict[str, int]:
    n = Counter(c.criterion for c in ev.claims if c.forced_branch)
    return {c: n[c] for c in (*CRITERIA, OTHER)}


def pointing(ev: Evidence, meetings: Sequence[Meeting],
             min_claims: int = config.MIN_GOLD_CLAIMS) -> list[dict]:
    """Row 72, per attribution type."""
    moved = {m.meeting_id: m.decision for m in meetings if m.decision != "hold"}
    n, right = Counter(), Counter()
    for c in ev.claims:
        if c.meeting_id not in moved or c.direction_value is None or c.criterion == OTHER:
            continue
        n[c.attribution_type] += 1
        sign = 1 if moved[c.meeting_id] == "hike" else -1
        right[c.attribution_type] += c.direction_value * sign > 0
    rows = []
    for t in ATTRIBUTIONS:
        interval = wilson(right[t], n[t])
        rows.append({"attribution_type": t, "directional_claims": n[t], "pointing": right[t],
                     "share": right[t] / n[t] if n[t] else None,
                     "low": interval[0] if interval else None, "high": interval[1] if interval else None,
                     "compared": n[t] >= min_claims})
    return rows
