"""Build meetings_windows.csv: the news collection windows for the 34 ECB meetings.

Under rule D2, the main window runs from the day after the previous decision to
the day before the quiet period. The quiet period is the seven days before the
decision day, which is never collected. Days start at midnight Frankfurt time,
and each boundary is also stored in UTC.

    python build_meetings_windows.py --out meetings_windows.csv \\
        --verify-dataset ../meeting_dataset/meeting_dataset.md

--verify-dataset checks the dates against meeting_dataset.md.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from dataclasses import asdict, dataclass, fields
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

FRANKFURT = ZoneInfo("Europe/Berlin")
QUIET_DAYS = 7  # Gnan and Rieder (2023)

# ECB monetary policy decision days. The first one (9 June 2022) only marks
# where the first window starts; that meeting is not studied.
DECISION_DAYS: tuple[str, ...] = (
    "2022-06-09",
    "2022-07-21", "2022-09-08", "2022-10-27", "2022-12-15",
    "2023-02-02", "2023-03-16", "2023-05-04", "2023-06-15", "2023-07-27",
    "2023-09-14", "2023-10-26", "2023-12-14",
    "2024-01-25", "2024-03-07", "2024-04-11", "2024-06-06", "2024-07-18",
    "2024-09-12", "2024-10-17", "2024-12-12",
    "2025-01-30", "2025-03-06", "2025-04-17", "2025-06-05", "2025-07-24",
    "2025-09-11", "2025-10-30", "2025-12-18",
    "2026-02-05", "2026-03-19", "2026-04-30", "2026-06-11", "2026-07-23",
    "2026-09-10",
)

# Gold-standard meetings, drawn with seed 14 (see meeting_dataset.md).
GOLD: frozenset[str] = frozenset({
    "2022-10-27", "2023-09-14", "2024-03-07", "2024-07-18",
    "2024-09-12", "2024-10-17", "2026-04-30", "2026-09-10",
})

# Extra uses of some meetings (rule D17). Several roles are joined by ";".
ROLES: dict[str, tuple[str, ...]] = {
    "2025-04-17": ("codebook_pilot", "per_day_count"),
    "2024-06-06": ("per_day_count",),
    "2023-03-16": ("prompt_pilot",),
    "2026-06-11": ("prompt_pilot",),
}
ALLOWED_ROLES = frozenset({"gold", "codebook_pilot", "per_day_count", "prompt_pilot"})

N_MEETINGS = 34
N_GOLD = 8


@dataclass(frozen=True)
class WindowRow:
    meeting_id: str          # the decision day
    previous_decision: str
    main_start: str          # dates are Frankfurt dates, first and last day included
    main_end: str
    quiet_start: str
    quiet_end: str
    decision_day: str        # never collected
    main_days: int
    quiet_days: int
    main_start_utc: str      # start of the main window
    quiet_start_utc: str     # end of the main window, start of the quiet period
    decision_start_utc: str  # end of the quiet period
    gold: bool
    role: str


def frankfurt_midnight_utc(d: date) -> datetime:
    """The UTC instant of 00:00 Frankfurt time on date d."""
    return datetime.combine(d, time(0), tzinfo=FRANKFURT).astimezone(timezone.utc)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_rows(decision_days: tuple[str, ...] = DECISION_DAYS) -> list[WindowRow]:
    days = [date.fromisoformat(d) for d in decision_days]
    rows: list[WindowRow] = []
    for previous, decision in zip(days, days[1:]):
        main_start = previous + timedelta(days=1)
        quiet_start = decision - timedelta(days=QUIET_DAYS)
        mid = decision.isoformat()
        roles = (("gold",) if mid in GOLD else ()) + ROLES.get(mid, ())
        rows.append(WindowRow(
            meeting_id=mid,
            previous_decision=previous.isoformat(),
            main_start=main_start.isoformat(),
            main_end=(quiet_start - timedelta(days=1)).isoformat(),
            quiet_start=quiet_start.isoformat(),
            quiet_end=(decision - timedelta(days=1)).isoformat(),
            decision_day=mid,
            main_days=(quiet_start - main_start).days,
            quiet_days=(decision - quiet_start).days,
            main_start_utc=iso_utc(frankfurt_midnight_utc(main_start)),
            quiet_start_utc=iso_utc(frankfurt_midnight_utc(quiet_start)),
            decision_start_utc=iso_utc(frankfurt_midnight_utc(decision)),
            gold=mid in GOLD,
            role=";".join(roles),
        ))
    return rows


def validate(rows: list[WindowRow]) -> None:
    """Raise ValueError if the windows break any rule."""
    errors: list[str] = []
    if len(rows) != N_MEETINGS:
        errors.append(f"expected {N_MEETINGS} meetings, got {len(rows)}")
    if sum(r.gold for r in rows) != N_GOLD:
        errors.append(f"expected {N_GOLD} gold meetings, got {sum(r.gold for r in rows)}")
    unknown = (GOLD | set(ROLES)) - {r.meeting_id for r in rows}
    if unknown:
        errors.append(f"gold or role meetings not in the list: {sorted(unknown)}")

    for i, r in enumerate(rows):
        d = date.fromisoformat
        if d(r.decision_day).weekday() != 3:
            errors.append(f"{r.meeting_id}: decision day is not a Thursday")
        if r.quiet_days != QUIET_DAYS:
            errors.append(f"{r.meeting_id}: quiet period is {r.quiet_days} days")
        if r.main_days < 1:
            errors.append(f"{r.meeting_id}: empty main window")
        # No gaps: main window, quiet period and decision day follow each other.
        if d(r.main_end) + timedelta(days=1) != d(r.quiet_start):
            errors.append(f"{r.meeting_id}: gap between main and quiet window")
        if d(r.quiet_end) + timedelta(days=1) != d(r.decision_day):
            errors.append(f"{r.meeting_id}: gap between quiet window and decision day")
        # The next main window starts the day after this decision.
        if i + 1 < len(rows):
            nxt = rows[i + 1]
            if d(nxt.main_start) != d(r.decision_day) + timedelta(days=1):
                errors.append(f"{nxt.meeting_id}: main window does not start the day after {r.meeting_id}")
            if nxt.previous_decision != r.decision_day:
                errors.append(f"{nxt.meeting_id}: previous_decision is not {r.meeting_id}")
        if not (r.main_start_utc < r.quiet_start_utc < r.decision_start_utc):
            errors.append(f"{r.meeting_id}: UTC boundaries out of order")
        # The UTC times must be Frankfurt midnight of the dates.
        for col, day in (("main_start_utc", r.main_start), ("quiet_start_utc", r.quiet_start),
                         ("decision_start_utc", r.decision_day)):
            if getattr(r, col) != iso_utc(frankfurt_midnight_utc(d(day))):
                errors.append(f"{r.meeting_id}: {col} is not Frankfurt midnight of {day}")
        bad = set(filter(None, r.role.split(";"))) - ALLOWED_ROLES
        if bad:
            errors.append(f"{r.meeting_id}: unknown role {sorted(bad)}")
    if errors:
        raise ValueError("meetings_windows invalid:\n  " + "\n  ".join(errors))


def assign(published_at: datetime, rows: list[WindowRow]) -> tuple[str, str] | None:
    """Return (meeting_id, "main" or "quiet") for a timestamp, or None if it
    falls on a decision day or outside the study (code E2)."""
    if published_at.tzinfo is None:
        raise ValueError("published_at must be timezone-aware")
    ts = iso_utc(published_at)
    for r in rows:
        if r.main_start_utc <= ts < r.quiet_start_utc:
            return r.meeting_id, "main"
        if r.quiet_start_utc <= ts < r.decision_start_utc:
            return r.meeting_id, "quiet"
    return None


def write_csv(rows: list[WindowRow], path: Path) -> str:
    """Write the CSV (same input, same bytes) and return its SHA-256."""
    names = [f.name for f in fields(WindowRow)]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            row = asdict(r)
            row["gold"] = "true" if r.gold else "false"
            writer.writerow(row)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(path: Path) -> list[WindowRow]:
    """Read meetings_windows.csv and check it.

    The other scripts use this file, not build_rows(), so they apply exactly
    the published version."""
    rows: list[WindowRow] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for rec in csv.DictReader(fh):
            rows.append(WindowRow(
                **{**rec,
                   "main_days": int(rec["main_days"]),
                   "quiet_days": int(rec["quiet_days"]),
                   "gold": rec["gold"] == "true"}))
    validate(rows)
    return rows


def verify_against_dataset(rows: list[WindowRow], dataset_md: Path) -> None:
    """Check meeting dates, quiet-period starts and gold flags against
    meeting_dataset.md."""
    pattern = re.compile(
        r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*(?:2021|2025)\s*\|\s*(\d{4}-\d{2}-\d{2})\s*\|(.*)$"
    )
    found: dict[str, tuple[str, bool]] = {}
    for line in dataset_md.read_text(encoding="utf-8").splitlines():
        m = pattern.match(line.strip())
        if m:
            found[m.group(1)] = (m.group(2), "yes" in m.group(3).split("|")[-2])
    ours = {r.meeting_id: (r.quiet_start, r.gold) for r in rows}
    if found != ours:
        diff = sorted(set(found.items()) ^ set(ours.items()))
        raise ValueError(f"mismatch with {dataset_md.name}: {diff}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("meetings_windows.csv"))
    parser.add_argument("--verify-dataset", type=Path, default=None,
                        help="Meeting_dataset.md to cross-check against")
    args = parser.parse_args(argv)

    rows = build_rows()
    validate(rows)
    if args.verify_dataset:
        verify_against_dataset(rows, args.verify_dataset)
        print(f"matches {args.verify_dataset.name}: 34 meetings, quiet starts, gold flags")
    digest = write_csv(rows, args.out)
    print(f"wrote {args.out} ({len(rows)} rows), sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
