"""Tests for build_meetings_windows.py. Run: pytest -q"""

from datetime import date, datetime, time, timedelta

import pytest

import build_meetings_windows as bw

ROWS = bw.build_rows()
BY_ID = {r.meeting_id: r for r in ROWS}


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def test_valid():
    bw.validate(ROWS)


def test_counts_and_first_window():
    assert len(ROWS) == 34
    assert sum(r.gold for r in ROWS) == 8
    first = ROWS[0]
    assert (first.meeting_id, first.main_start, first.quiet_start) == (
        "2022-07-21", "2022-06-10", "2022-07-14")


def test_matches_protocol_appendix_samples():
    r = BY_ID["2024-06-06"]
    assert (r.main_start, r.main_end, r.quiet_start, r.quiet_end, r.main_days) == (
        "2024-04-12", "2024-05-29", "2024-05-30", "2024-06-05", 48)
    assert BY_ID["2025-04-17"].role == "codebook_pilot;per_day_count"
    assert BY_ID["2026-09-10"].role == "gold"


def test_dst_boundaries():
    # Winter (CET, UTC+1): main window of 2025-04-17 opens 2025-03-07 00:00 CET.
    assert BY_ID["2025-04-17"].main_start_utc == "2025-03-06T23:00:00Z"
    # Summer (CEST, UTC+2): its quiet period opens 2025-04-10 00:00 CEST.
    assert BY_ID["2025-04-17"].quiet_start_utc == "2025-04-09T22:00:00Z"


@pytest.mark.parametrize("ts, expected", [
    ("2025-04-09T21:59:59Z", ("2025-04-17", "main")),   # 23:59:59 CEST on 9 April
    ("2025-04-09T22:00:00Z", ("2025-04-17", "quiet")),  # 00:00 CEST on 10 April
    ("2025-04-16T21:59:59Z", ("2025-04-17", "quiet")),  # last second before decision day
    ("2025-04-16T22:00:00Z", None),                      # decision day: E2
    ("2025-04-17T22:00:00Z", ("2025-06-05", "main")),   # day after the decision
    ("2022-06-09T12:00:00Z", None),                      # before the study period
    ("2026-09-10T12:00:00Z", None),                      # last decision day
])
def test_assign(ts, expected):
    assert bw.assign(utc(ts), ROWS) == expected


def test_every_day_belongs_to_one_window_or_is_a_decision_day():
    decision_days = {r.decision_day for r in ROWS}
    day = date.fromisoformat(ROWS[0].main_start)
    last = date.fromisoformat(ROWS[-1].decision_day)
    while day < last:
        on_decision_day = day.isoformat() in decision_days
        for clock in (time(0, 0, 0), time(12, 0), time(23, 59, 59)):
            got = bw.assign(datetime.combine(day, clock, tzinfo=bw.FRANKFURT), ROWS)
            assert (got is None) == on_decision_day, (day, clock, got)
        day += timedelta(days=1)


def test_naive_timestamp_rejected():
    with pytest.raises(ValueError):
        bw.assign(datetime(2025, 4, 1, 12), ROWS)


def test_validate_catches_broken_tiling():
    broken = list(ROWS)
    broken[5] = bw.WindowRow(**{**broken[5].__dict__, "main_start": "2023-02-04"})
    with pytest.raises(ValueError):
        bw.validate(broken)


def test_load_rows_round_trip(tmp_path):
    path = tmp_path / "w.csv"
    bw.write_csv(ROWS, path)
    assert bw.load_rows(path) == ROWS


def test_assign_period_cli(tmp_path, capsys):
    import assign_period
    path = tmp_path / "w.csv"
    bw.write_csv(ROWS, path)
    assign_period.main(["2025-04-09 23:30", "--tz", "Europe/Lisbon", "--windows", str(path)])
    assert "2025-04-17 quiet" in capsys.readouterr().out  # 00:30 in Frankfurt on 10 April
    assert assign_period.main(["2025-04-09 23:30", "--windows", str(path)]) == 1  # no --tz


def test_csv_is_deterministic(tmp_path):
    a = bw.write_csv(ROWS, tmp_path / "a.csv")
    b = bw.write_csv(bw.build_rows(), tmp_path / "b.csv")
    assert a == b
