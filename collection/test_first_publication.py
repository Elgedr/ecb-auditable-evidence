"""Tests for the first-publication rule (D6). Run: pytest -q"""

from datetime import datetime, timedelta, timezone

import pytest

from build_meetings_windows import assign, load_rows
from registry import first_publication as fp
from registry.store import DEFAULT_WINDOWS

WINDOWS = load_rows(DEFAULT_WINDOWS)
M = "2025-04-17"   # main to 9 Apr 22:00 UTC, quiet to 16 Apr 22:00 UTC


def at(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def place(versions):
    return fp.place_story([(at(f) if f else None, at(v)) for f, v in versions],
                          lambda t: assign(t, WINDOWS))


# --- one record ------------------------------------------------------------------

def test_a_clean_record_keeps_first_created():
    r = fp.first_publication(at("2025-03-20T09:00:00Z"), at("2025-03-20T10:00:00Z"))
    assert r.value == at("2025-03-20T09:00:00Z") and r.flags == ()


@pytest.mark.parametrize("first, version, code", [
    ("2025-03-20T10:01:00Z", "2025-03-20T10:00:00Z", fp.FIRST_AFTER_VERSION),
    ("1970-01-01T00:00:00Z", "2025-03-20T10:00:00Z", fp.PLACEHOLDER),
    ("2017-05-02T10:00:00Z", "2025-03-20T10:00:00Z", fp.FIRST_FAR_BEFORE),
])
def test_untrusted_first_created_falls_back_to_the_version(first, version, code):
    r = fp.first_publication(at(first), at(version))
    assert r.value == at(version)
    assert [f.code for f in r.flags] == [code] and r.flags[0].reason


def test_the_version_window_is_the_limit():
    version = at("2025-03-20T10:00:00Z")
    on_limit = fp.first_publication(version - fp.MAX_GAP, version)
    beyond = fp.first_publication(version - fp.MAX_GAP - timedelta(seconds=1), version)
    assert on_limit.value == version - fp.MAX_GAP and on_limit.flags == ()
    assert beyond.value == version and beyond.flags[0].code == fp.FIRST_FAR_BEFORE


def test_missing_first_created_uses_the_version_without_a_flag():
    r = fp.first_publication(None, at("2025-03-20T10:00:00Z"))
    assert r.value == at("2025-03-20T10:00:00Z") and r.flags == ()


def test_naive_timestamps_are_refused():
    with pytest.raises(ValueError):
        fp.first_publication(datetime(2025, 3, 20, 9), at("2025-03-20T10:00:00Z"))


# --- one story --------------------------------------------------------------------

def test_versions_take_the_period_of_the_first_version():
    # First version in the main window, an update in the quiet period.
    p = place([("2025-04-09T12:00:00Z", "2025-04-09T12:00:00Z"),
               ("2025-04-09T12:00:00Z", "2025-04-10T08:00:00Z")])
    assert [(x.meeting_id, x.period, x.exclusion_code) for x in p] == [(M, "main", None)] * 2


def test_the_story_first_publication_is_the_earliest_over_its_records():
    # Versions disagree on firstCreated across the main/quiet boundary.
    p = place([("2025-04-09T21:30:00Z", "2025-04-09T21:45:00Z"),
               ("2025-04-09T22:30:00Z", "2025-04-10T06:00:00Z")])
    assert {x.story_first_published for x in p} == {at("2025-04-09T21:30:00Z")}
    assert {(x.meeting_id, x.period) for x in p} == {(M, "main")}


def test_no_stored_version_in_the_first_period_is_e2():
    # Old archive format: filed in the main window, the only record is a
    # quiet-period edit 20 hours later.
    [p] = place([("2025-04-09T12:00:00Z", "2025-04-10T08:00:00Z")])
    assert p.exclusion_code == "E2" and p.meeting_id is None and p.period is None
    assert p.flags[-1].code == fp.NO_VERSION_IN_PERIOD
    assert "2025-04-17 main" in p.flags[-1].reason


def test_first_published_on_a_decision_day_is_e2():
    [p] = place([("2025-04-17T08:00:00Z", "2025-04-17T09:00:00Z")])
    assert p.exclusion_code == "E2" and p.flags[-1].code == fp.OUTSIDE_WINDOWS


def test_e2_keeps_the_record_flags_and_adds_the_reason():
    # firstCreated after the version (corrected), and first published on a decision day.
    [p] = place([("2025-04-17T09:30:00Z", "2025-04-17T09:00:00Z")])
    assert [f.code for f in p.flags] == [fp.FIRST_AFTER_VERSION, fp.OUTSIDE_WINDOWS]


def test_review_flag_survives_placement():
    [p] = place([("2017-05-02T10:00:00Z", "2025-03-20T10:00:00Z")])
    assert p.needs_review and (p.meeting_id, p.period) == (M, "main")
