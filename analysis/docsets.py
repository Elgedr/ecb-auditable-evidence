"""The document sets of the analysis, read from the registry, never from file
names (DESIGN.md §3; protocol D7, D8, D9).

| Set        | Documents |
| ---------- | --------- |
| gold       | the selected main-period documents of the 8 gold meetings, after every D8 decision |
| main       | the selected main-period documents of all 34 meetings |
| quiet      | the selected quiet-period documents |
| volume     | main ranks 1 to 10 + q (analyses.volume_control_set) |
| sma_subset | selected main-period documents published before the survey deadline day (analyses.sma_subset) |
| sma_check  | the first ten pre-deadline stories in the stored order (analyses.sma_subset, model check) |

Only counts per meeting are ever printed.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Mapping, Optional, Sequence

from registry.analyses import sma_subset, volume_control_set
from registry.schema import Status, document_id_for

from .sma import DEADLINES

SETS = ("gold", "main", "quiet", "volume", "sma_subset", "sma_check")
DocSets = dict[str, dict[str, list[str]]]


def deadlines(path: Path = DEADLINES) -> dict[str, date]:
    with open(path, newline="", encoding="utf-8") as f:
        return {r["meeting_id"]: date.fromisoformat(r["survey_deadline"]) for r in csv.DictReader(f)}


def _selected(reg, meeting_id: str, period: str) -> list[str]:
    cands = sorted((c for c in reg.candidates
                    if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id
                    and c.period is not None and c.period.value == period
                    and c.status is Status.selected and c.rank is not None), key=lambda c: c.rank)
    return [document_id_for(c.story_id) for c in cands]


def build(reg, meetings: Sequence, sma_deadlines: Optional[Mapping[str, date]] = None) -> DocSets:
    """meetings: meetings.Meeting rows; sma_deadlines: meeting -> deadline
    (default meeting_dataset/sma_deadlines.csv), used from 26 October 2023."""
    from . import config
    story = {c.candidate_id: c.story_id for c in reg.candidates}
    ids = [m.meeting_id for m in meetings]
    out: DocSets = {name: {} for name in SETS}
    for m in meetings:
        out["main"][m.meeting_id] = _selected(reg, m.meeting_id, "main")
        out["quiet"][m.meeting_id] = _selected(reg, m.meeting_id, "quiet")
        out["volume"][m.meeting_id] = [document_id_for(story[c])
                                       for c in volume_control_set(reg, m.meeting_id)["candidates"]]
        if m.gold:
            out["gold"][m.meeting_id] = list(out["main"][m.meeting_id])
    dl = dict(sma_deadlines) if sma_deadlines is not None else deadlines()
    dl = {k: v for k, v in dl.items() if k in ids and date.fromisoformat(k) >= config.SMA_FROM}
    for row in sma_subset(reg, dl):
        out["sma_subset"][row["meeting_id"]] = [document_id_for(story[c]) for c in row["subset"]]
        out["sma_check"][row["meeting_id"]] = [document_id_for(story[c]) for c in row["model_check"]]
    return out


def counts(sets: DocSets) -> dict[str, dict[str, int]]:
    """Documents per set and meeting: what may be printed."""
    return {name: {m: len(d) for m, d in by.items()} for name, by in sets.items()}


def documents(sets: DocSets, name: str) -> dict[str, str]:
    """document -> meeting for one set."""
    return {d: m for m, ds in sets[name].items() for d in ds}
