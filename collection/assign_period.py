"""Show which meeting and period a publication time belongs to.

The windows come from meetings_windows.csv. A time without an offset needs
--tz, the time zone it was shown in, so a time is never read in the wrong zone
by accident.

    python assign_period.py 2025-04-09T22:10:00Z
    python assign_period.py "2025-04-09 23:50" --tz Europe/Berlin

Output: the time in Frankfurt, then the meeting and period, or E2.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from build_meetings_windows import FRANKFURT, assign, load_rows


def parse_timestamp(text: str, tz: str | None) -> datetime:
    dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        if tz is None:
            raise ValueError(f"{text!r} has no time zone: add --tz (e.g. --tz Europe/Lisbon)")
        dt = dt.replace(tzinfo=ZoneInfo(tz))
    return dt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("timestamps", nargs="+", help="ISO timestamps, e.g. 2025-04-09T22:10:00Z")
    parser.add_argument("--tz", default=None,
                        help="IANA zone for timestamps without an offset, e.g. Europe/Lisbon")
    parser.add_argument("--windows", type=Path,
                        default=Path(__file__).resolve().parent / "meetings_windows.csv")
    args = parser.parse_args(argv)

    rows = load_rows(args.windows)
    status = 0
    for text in args.timestamps:
        try:
            dt = parse_timestamp(text, args.tz)
        except ValueError as exc:
            print(f"{text} | error: {exc}", file=sys.stderr)
            status = 1
            continue
        local = dt.astimezone(FRANKFURT).strftime("%Y-%m-%d %H:%M:%S %Z")
        result = assign(dt, rows)
        label = f"{result[0]} {result[1]}" if result else "E2 (decision day or outside the study period)"
        print(f"{text} | Frankfurt {local} | {label}")
    return status


if __name__ == "__main__":
    sys.exit(main())
