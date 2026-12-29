"""The RQ2 summaries (DESIGN.md §5.5; predictions rows 13, 17, 18, 20, 41, 42).

Inputs are the decision model's results per meeting for rungs 2, 2b and 3, and
the meeting facts. Outputs:

* per meeting: the modal decision and the acceptability of the realised
  decision in each rung, their difference and the Brier scores;
* the small-gap verdict: the same modal decision at 7 or more of the 8
  meetings, and a mean absolute difference below 0.10;
* every summary with and without 2023-09-14;
* the leading criteria in each rung;
* the comparison between extraction runs, where there are several.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Mapping, Optional, Sequence

import numpy as np

from . import config
from . import decision as dm
from . import rungs as rungs_mod
from .meetings import Meeting
from .variants import modal

COMPARISON = Path("runs") / "modal_comparison.csv"          # read by extraction/runs.py
COMPARISON_FIELDS = ("meeting_id", "main_run_id", "rerun_id", "main_modal", "rerun_modal")
Decisions = Mapping[str, dm.Decision]
GOLD_MEETINGS = 8
# 7 or more of 8: at most one meeting may differ; without 2023-09-14, 6 or more of 7
MODAL_MISSES = GOLD_MEETINGS - config.SMALL_GAP_MODAL_AGREE


EDGE = 1e-12        # "below 0.10" means below 0.10 − EDGE: a value meant as 0.100 is not below it,
                    # whatever the floating-point sum; acceptabilities move in steps of 1/N


def below(x: float, threshold: float) -> bool:
    return x < threshold - EDGE


def near_tie(acceptability: Mapping[str, float]) -> bool:
    top = sorted(acceptability.values(), reverse=True)
    return below(top[0] - top[1], config.NEAR_TIE)


def without_evidence(d: dm.Decision) -> list[str]:
    """Criteria with no directional claim: absent or uninformed."""
    return [c for c, s in d.status.items() if s != dm.DIRECTIONAL]


def per_meeting(meetings: Sequence[Meeting], rung2: Decisions, rung3: Decisions) -> list[dict]:
    rows = []
    for m in meetings:
        if m.meeting_id not in rung2 or m.meeting_id not in rung3:
            continue
        a, b = rung2[m.meeting_id], rung3[m.meeting_id]
        r = m.decision
        rows.append({
            "meeting_id": m.meeting_id, "realised": r, "contested": m.contested, "change": m.change,
            "probe": m.probe, "after_release": m.after_release,
            "modal_2": modal(a.acceptability), "modal_3": modal(b.acceptability),
            "realised_2": a.acceptability[r], "realised_3": b.acceptability[r],
            "difference": b.acceptability[r] - a.acceptability[r],
            "brier_2": rungs_mod.brier(a.acceptability, r), "brier_3": rungs_mod.brier(b.acceptability, r),
            "near_tie_2": near_tie(a.acceptability),
            "without_evidence_2": without_evidence(a), "without_evidence_3": without_evidence(b),
            "leading_2": a.leading, "leading_3": b.leading,
            "opposite_signs": [c for c in dm.CRITERIA
                               if a.contributions[c] * b.contributions[c] < 0],
        })
        rows[-1]["same_modal"] = rows[-1]["modal_2"] == rows[-1]["modal_3"]
        rows[-1]["same_decision_different_reasons"] = (rows[-1]["same_modal"]
                                                       and a.leading != b.leading)
    return rows


def small_gap(rows: Sequence[dict]) -> dict:
    """predictions row 13: the same modal decision at all but at most one meeting
    (7 or more of 8) and the mean absolute difference below 0.10."""
    n = len(rows)
    same = sum(r["same_modal"] for r in rows)
    diffs = [r["difference"] for r in rows]
    mean_abs = float(np.mean(np.abs(diffs))) if diffs else None
    needed = n - MODAL_MISSES
    verdict = bool(n) and same >= needed and below(mean_abs, config.SMALL_GAP)
    return {"meetings": n, "same_modal": same, "same_modal_needed": needed,
            "mean_abs_difference": mean_abs, "threshold": config.SMALL_GAP,
            "mean_signed_difference": float(np.mean(diffs)) if diffs else None,
            "small_gap": verdict}


def _group(rows: Sequence[dict], key: str) -> dict:
    out = {}
    for value in sorted({str(r[key]) for r in rows}):
        g = [r for r in rows if str(r[key]) == value]
        out[value] = {"meetings": len(g),
                      "mean_realised_2": float(np.mean([r["realised_2"] for r in g])),
                      "mean_realised_3": float(np.mean([r["realised_3"] for r in g])),
                      "mean_difference": float(np.mean([r["difference"] for r in g])),
                      "mean_brier_2": float(np.mean([r["brier_2"] for r in g])),
                      "mean_brier_3": float(np.mean([r["brier_3"] for r in g])),
                      "same_modal": sum(r["same_modal"] for r in g)}
    return out


def _summary(rows: Sequence[dict]) -> dict:
    return {
        "small_gap": small_gap(rows),
        "mean_brier_2": float(np.mean([r["brier_2"] for r in rows])) if rows else None,
        "mean_brier_3": float(np.mean([r["brier_3"] for r in rows])) if rows else None,
        "near_ties_2": sum(r["near_tie_2"] for r in rows),
        "same_decision_different_reasons": [r["meeting_id"] for r in rows if r["same_decision_different_reasons"]],
        "by_change": _group(rows, "change"),
        "by_decision": _group(rows, "realised"),
        "by_probe": _group(rows, "probe"),
        "by_release": _group(rows, "after_release"),
    }


def summary(meetings: Sequence[Meeting], rung2: Decisions, rung3: Decisions) -> dict:
    """Every summary for all meetings and without 2023-09-14."""
    rows = per_meeting(meetings, rung2, rung3)
    without = [r for r in rows if r["meeting_id"] != config.SEPTEMBER_2023]
    all_s, wo_s = _summary(rows), _summary(without)
    flags = {"small_gap": all_s["small_gap"]["small_gap"] != wo_s["small_gap"]["small_gap"]}
    return {"rows": rows, "all": all_s, f"without_{config.SEPTEMBER_2023}": wo_s,
            "verdict_differs_without_september_2023": flags,
            "flagged": any(flags.values())}


def all_rungs(meetings: Sequence[Meeting], rung2: Decisions, rung3: Mapping[str, Decisions],
              rung2b: Optional[Decisions] = None, sma: Mapping[str, Mapping[str, float]] = {},
              polls: Mapping[str, tuple[int, int, int]] = {}) -> list[dict]:
    """Per meeting, the acceptability (probability) of the realised decision
    in every rung that exists there. rung3: run id -> decisions."""
    rows = []
    for m in meetings:
        r, mid = m.decision, m.meeting_id
        row = {"meeting_id": mid, "realised": r, "1": float(r == "hold"), "1b": float(r == m.previous)}
        if mid in rung2:
            row["2"] = rung2[mid].acceptability[r]
        if rung2b and mid in rung2b:
            row["2b"] = rung2b[mid].acceptability[r]
        for run_id, decisions in rung3.items():
            if mid in decisions:
                row[f"3:{run_id}"] = decisions[mid].acceptability[r]
        if mid in sma:
            row["4"] = rungs_mod.rung4(sma[mid])[r]
        if mid in polls:
            p, k = rungs_mod.poll(*polls[mid])
            row["5"] = p[r]
            row["5_tied"] = k > 1
        rows.append(row)
    return rows


def two_runs(meetings: Sequence[Meeting], rung2: Decisions, main_run_id: str, main: Decisions,
             rerun_id: str, rerun: Decisions, extra: Mapping[str, Decisions] = {}) -> dict:
    """Both runs' summaries; the gold meetings where their modal decisions
    differ; the spread across every run of a meeting with extra
    re-runs (extra: run id -> decisions at that meeting)."""
    gold = [m for m in meetings if m.gold]
    differ = []
    for m in gold:
        if m.meeting_id in main and m.meeting_id in rerun:
            a, b = modal(main[m.meeting_id].acceptability), modal(rerun[m.meeting_id].acceptability)
            if a != b:
                differ.append({"meeting_id": m.meeting_id, "main_run_id": main_run_id, "rerun_id": rerun_id,
                               "main_modal": a, "rerun_modal": b})
    spread = {}
    for m in gold:
        extras = {k: d[m.meeting_id] for k, d in extra.items() if m.meeting_id in d}
        if extras:
            runs = {main_run_id: main[m.meeting_id], rerun_id: rerun[m.meeting_id], **extras}
            values = {k: x.acceptability[m.decision] for k, x in runs.items()}
            v = list(values.values())
            spread[m.meeting_id] = {"runs": len(v), "values": values,
                                    "modal": {k: modal(x.acceptability) for k, x in runs.items()},
                                    "min": min(v), "max": max(v), "range": max(v) - min(v),
                                    "sd": float(np.std(v, ddof=1))}
    return {"main": summary(meetings, rung2, main), "rerun": summary(meetings, rung2, rerun),
            "modal_differs": differ, "extra_rerun_spread": spread}


def write_modal_comparison(root: Path, differ: Sequence[dict]) -> Path:
    """runs/modal_comparison.csv: one row per gold meeting where the two
    runs' modal decisions differ; the header alone where none do."""
    path = root / COMPARISON
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COMPARISON_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r[k] for k in COMPARISON_FIELDS} for r in differ)
    os.replace(tmp, path)
    return path
