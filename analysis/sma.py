"""The SMA distribution per meeting (rung 4) and the survey deadline per meeting
(DESIGN.md §3, §5.4; predictions rows 5, 6, 8, 9).

The ECB's SMA result files are in meeting_dataset/sma/, unchanged. From 26
October 2023, the distribution comes from the question on the size of the first
rate decision: cut is every negative bin, hold the 0 bps bin and hike every
positive bin, normalised to sum to one. Earlier rounds give no distribution.

The survey deadline is the last day of the survey period, from the round-dates
file or from the round's results report.

    python -m analysis.sma     writes meeting_dataset/sma_deadlines.csv
"""

from __future__ import annotations

import csv
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import config
from .meetings import REPO, load

SMA = REPO / "meeting_dataset" / "sma"
ROUND_DATES = SMA / "list_of_sma_survey_round_dates.csv"
REPORTS = SMA / "reports"
DEADLINES = REPO / "meeting_dataset" / "sma_deadlines.csv"
FROM_ROUND_DATES = "round-dates file"
ITEM = "DFR_SIZE_DIST_FIRST"
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
MONTH_NAMES = ("january", "february", "march", "april", "may", "june", "july", "august",
               "september", "october", "november", "december")
PERIOD = re.compile(r"The survey period was from (.{1,40}?) to (\d{1,2}) ([A-Z][a-z]+) (\d{4})")


@dataclass(frozen=True)
class Distribution:
    meeting_id: str
    raw: dict             # cut, hold, hike in per cent, before dividing
    raw_sum: float
    p: dict               # cut, hold, hike, summing to one

    @property
    def modal(self) -> str:
        return max(self.raw, key=self.raw.get)


def _vintage(meeting_id: str) -> str:
    d = date.fromisoformat(meeting_id)
    return f"{MONTHS[d.month - 1]}{d.year % 100:02d}"


def _rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def files() -> dict[str, Path]:
    """vintage -> results file."""
    out = {}
    for path in sorted(SMA.glob("ecb.smar*.csv")):
        vintages = {r["vintage"] for r in _rows(path)}
        if len(vintages) != 1:
            raise ValueError(f"{path.name}: {len(vintages)} vintages")
        out[vintages.pop()] = path
    return out


def distribution(meeting_id: str, path: Path) -> Distribution:
    bins = [r for r in _rows(path) if r["measure"] == "MEAN" and r["question_no"] == "1.2"
            and r["units"] == "PR" and r["item"] == ITEM]
    if not bins:
        raise ValueError(f"{path.name}: no {ITEM} rows")
    if len({r["category"] for r in bins}) != len(bins):
        raise ValueError(f"{path.name}: a {ITEM} bin appears twice")
    raw = {"cut": 0.0, "hold": 0.0, "hike": 0.0}
    for r in bins:
        bp = int(r["category"])
        raw["cut" if bp < 0 else "hike" if bp > 0 else "hold"] += float(r["value"])
    total = sum(raw.values())
    return Distribution(meeting_id, raw, total, {k: v / total for k, v in raw.items()})


def distributions() -> dict[str, Distribution]:
    """meeting_id -> distribution, for every meeting from 2023-10-26."""
    by_vintage = files()
    out = {}
    for m in load(probe=False):
        if date.fromisoformat(m.meeting_id) < config.SMA_FROM:
            continue
        path = by_vintage.get(_vintage(m.meeting_id))
        if path is None:
            raise ValueError(f"{m.meeting_id}: no SMA results file")
        out[m.meeting_id] = distribution(m.meeting_id, path)
    return out


def survey_period(text: str) -> tuple[str, date]:
    """The sentence stating the survey period, and its last day."""
    m = PERIOD.search(re.sub(r"\s+", " ", text))
    if m is None:
        raise ValueError("no survey period stated")
    day, month, year = int(m.group(2)), MONTH_NAMES.index(m.group(3).lower()) + 1, int(m.group(4))
    return m.group(0), date(year, month, day)


def report_text(path: Path) -> str:
    import pypdf                  # only for the reports; the rest of the analysis does not need it
    return " ".join(p.extract_text() or "" for p in pypdf.PdfReader(path).pages[:3])


def reports() -> dict[str, Path]:
    """vintage -> results report, named as its results file (.pdf for .csv)."""
    by_vintage = files()
    out = {}
    for vintage, csv_path in by_vintage.items():
        pdf = REPORTS / (csv_path.stem + ".pdf")
        if pdf.exists():
            out[vintage] = pdf
    return out


def deadlines() -> tuple[dict[str, tuple[str, str]], list[str]]:
    """meeting_id -> (survey_deadline, source): from the round-dates file,
    matched on govc_date, else from the round's results report; and the
    meetings with neither."""
    rounds = {r["govc_date"]: r["survey_deadline"] for r in _rows(ROUND_DATES)}
    pdfs = reports()
    found, missing = {}, []
    for m in load(probe=False):
        mid = m.meeting_id
        if mid in rounds:
            found[mid] = (rounds[mid], FROM_ROUND_DATES)
        elif _vintage(mid) in pdfs:
            pdf = pdfs[_vintage(mid)]
            found[mid] = (survey_period(report_text(pdf))[1].isoformat(), pdf.name)
        else:
            missing.append(mid)
    return found, missing


def write_deadlines(path: Path = DEADLINES) -> tuple[dict, list[str]]:
    found, missing = deadlines()
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("meeting_id", "survey_deadline", "source"))
        w.writerows((mid, d, src) for mid, (d, src) in sorted(found.items()))
    return found, missing


if __name__ == "__main__":
    found, missing = write_deadlines()
    from_reports = sum(src != FROM_ROUND_DATES for _, src in found.values())
    print(f"{DEADLINES.name}: {len(found)} meetings with a deadline ({from_reports} from reports); "
          f"{len(missing)} without" + (f": {', '.join(missing)}" if missing else ""))
    sys.exit(0)
