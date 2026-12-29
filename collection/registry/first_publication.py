"""First publication of a story, and the meeting and period it belongs to (D6).

LSEG's firstCreated time is not always reliable: it can be later than a
version's own time, a 1970 placeholder, or years too early. In those cases
versionCreated is used, and a large gap is flagged for review.

A story's first publication is the earliest of its records. A story first
published outside every window, on a decision day, or with no version kept in
its period, is excluded as E2. Otherwise every record gets that meeting and
period.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional, Sequence

from .ranking import VERSION_WINDOW

PLACEHOLDER_BEFORE = datetime(2000, 1, 1, tzinfo=timezone.utc)
MAX_GAP = VERSION_WINDOW  # 3 days, the D6 version window

# Flag codes. Each flag also carries a sentence saying what happened.
FIRST_AFTER_VERSION = "first_after_version"
PLACEHOLDER = "placeholder_first_created"
FIRST_FAR_BEFORE = "first_far_before_version"      # needs review
OUTSIDE_WINDOWS = "e2_outside_windows"
NO_VERSION_IN_PERIOD = "e2_no_version_in_period"

REVIEW_FLAGS = frozenset({FIRST_FAR_BEFORE})


@dataclass(frozen=True)
class Flag:
    code: str
    reason: str


@dataclass(frozen=True)
class FirstPublication:
    value: datetime                 # the first publication to use
    flags: tuple[Flag, ...] = ()


@dataclass(frozen=True)
class Placement:
    first_published: datetime       # this record's own first publication
    story_first_published: datetime  # the earliest over the story's records
    meeting_id: Optional[str]       # None for E2
    period: Optional[str]
    exclusion_code: Optional[str]   # "E2" or None
    flags: tuple[Flag, ...] = field(default=())

    @property
    def needs_review(self) -> bool:
        return any(f.code in REVIEW_FLAGS for f in self.flags)


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("timestamps must carry a time zone")
    return dt.astimezone(timezone.utc)


def first_publication(first_created: Optional[datetime],
                      version_created: datetime) -> FirstPublication:
    """The first publication of one record, with flags for any correction."""
    version = _utc(version_created)
    if first_created is None:
        return FirstPublication(version)
    first = _utc(first_created)
    if first < PLACEHOLDER_BEFORE:
        return FirstPublication(version, (Flag(
            PLACEHOLDER, f"firstCreated {first:%Y-%m-%d} is a placeholder; "
                         "versionCreated used"),))
    if first > version:
        return FirstPublication(version, (Flag(
            FIRST_AFTER_VERSION, f"firstCreated is {first - version} after versionCreated; "
                                 "versionCreated used"),))
    if version - first > MAX_GAP:
        return FirstPublication(version, (Flag(
            FIRST_FAR_BEFORE, f"firstCreated is {version - first} before versionCreated, "
                              f"more than the {MAX_GAP.days}-day version window; "
                              "versionCreated used; review"),))
    return FirstPublication(first)


def place_story(versions: Sequence[tuple[Optional[datetime], datetime]],
                assign: Callable[[datetime], Optional[tuple[str, str]]]
                ) -> list[Placement]:
    """Meeting, period or E2 for every record of one story.

    versions: (firstCreated, versionCreated) of each record sharing a story
    base ID, in any order. assign: build_meetings_windows.assign with the
    windows bound, returning (meeting_id, period) or None.
    Returns one Placement per record, in the order given.
    """
    if not versions:
        return []
    firsts = [first_publication(f, v) for f, v in versions]
    story_first = min(fp.value for fp in firsts)
    hit = assign(story_first)

    story_flag: Optional[Flag] = None
    if hit is None:
        story_flag = Flag(OUTSIDE_WINDOWS,
                          f"first published {story_first:%Y-%m-%d %H:%M}Z, outside every "
                          "window or on a decision day")
    elif not any(assign(_utc(v)) == hit for _, v in versions):
        story_flag = Flag(NO_VERSION_IN_PERIOD,
                          f"first published in {hit[0]} {hit[1]}, but no stored version "
                          "was published within that period")

    out = []
    for fp in firsts:
        flags = fp.flags + ((story_flag,) if story_flag else ())
        if story_flag:
            out.append(Placement(fp.value, story_first, None, None, "E2", flags))
        else:
            out.append(Placement(fp.value, story_first, hit[0], hit[1], None, flags))
    return out
