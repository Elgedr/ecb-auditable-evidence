"""Meeting facts for the analysis, one row per meeting (DESIGN.md §2, §3).

    decision, size_bp     meeting_dataset.md (change in the deposit facility rate, bps)
    previous              the decision at the meeting before; hold before 2022-07-21 (rung 1b)
    change                the decision differs from the previous one
    contested, gold, development
                          meeting_dataset.md
    prompt_pilot, main_start
                          meetings_windows.csv
    after_release         the main window opens after the model snapshot's release date
    probe                 recalled, dont_know or wrong, from the knowledge probe (predictions row 41)
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from . import config

REPO = Path(__file__).resolve().parent.parent
DATASET = REPO / "meeting_dataset" / "meeting_dataset.md"
WINDOWS = REPO / "collection" / "meetings_windows.csv"
PROBE = Path("runs") / "probe-20261114T193156Z" / "probe.csv"
DECISIONS = ("cut", "hold", "hike")


@dataclass(frozen=True)
class Meeting:
    meeting_id: str
    decision: str
    size_bp: int
    previous: str
    change: bool
    contested: bool
    gold: bool
    development: bool
    prompt_pilot: bool
    main_start: date
    after_release: bool
    probe: Optional[str]


def data_root() -> Path:
    return Path(os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()


def label(size_bp: int) -> str:
    return "hike" if size_bp > 0 else "cut" if size_bp < 0 else "hold"


def _yes(cell: str) -> bool:
    return cell.strip().strip("*").strip() == "yes"


def dataset_rows(path: Path = DATASET) -> list[dict]:
    """The rows of the Meetings table of meeting_dataset.md, cells stripped."""
    rows, header = [], None
    in_table = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            in_table = line.strip() == "## Meetings"
            continue
        if not in_table or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = cells
        elif not set(cells[0]) <= set("-: "):
            rows.append(dict(zip(header, cells)))
    return rows


def _probe_group(r: dict) -> str:
    if r["answer"] == "dont_know":
        return "dont_know"
    return "recalled" if r["direction_correct"] == r["size_correct"] == "True" else "wrong"


def probe_groups(path: Path) -> dict[str, str]:
    """predictions row 41: recalled where the probe gave the right decision and size,
    dont_know where it gave none, wrong where it gave another."""
    with open(path, newline="", encoding="utf-8") as f:
        return {r["meeting_id"]: _probe_group(r) for r in csv.DictReader(f)}


def load(root: Optional[Path] = None, probe: bool = True) -> list[Meeting]:
    """The 34 meetings in date order. probe=False leaves the probe group empty
    (the probe file is in the data folder, not the repository)."""
    with open(WINDOWS, newline="", encoding="utf-8") as f:
        windows = {r["meeting_id"]: r for r in csv.DictReader(f)}
    groups = probe_groups((root or data_root()) / PROBE) if probe else {}
    out, previous = [], None
    for r in sorted(dataset_rows(), key=lambda r: r["meeting"]):
        mid = r["meeting"]
        size = int(r["decision"].replace("+", ""))
        decision = label(size)
        if previous is None or date.fromisoformat(mid) <= config.PREVIOUS_HOLD_BEFORE:
            previous = "hold"
        w = windows[mid]
        start = date.fromisoformat(w["main_start"])
        out.append(Meeting(
            meeting_id=mid, decision=decision, size_bp=size, previous=previous,
            change=decision != previous, contested=_yes(r["contested"]),
            gold=_yes(r["selected"]), development=_yes(r["dev"]),
            prompt_pilot="prompt_pilot" in w["role"].split(";"),
            main_start=start, after_release=start > config.RELEASE_DATE,
            probe=groups.get(mid)))
        previous = decision
    if len(out) != 34 or set(windows) != {m.meeting_id for m in out}:
        raise ValueError("meeting_dataset.md and meetings_windows.csv do not name the same 34 meetings")
    if probe and set(groups) != {m.meeting_id for m in out}:
        raise ValueError("the probe file does not cover the 34 meetings")
    return out
