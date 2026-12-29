"""Ranking (rule D7) and finding versions of the same story (rule D6). Both only
read candidate rows.

Ranking: within one meeting and period, preview and sources stories come first,
then the rest, each part sorted by
sha256("23:<meeting_id>:<period>:<story_id>"). Anyone can recompute this order,
and adding or removing a story does not change the others.

Versions: two items are one story if their chain IDs match or, within three
days, if their headlines or the first 30 words of their leads match. Recurring
templates do not count. The version kept is the latest one published in the
story's period; the others are suggested as E6.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable, Iterable, Optional
from zoneinfo import ZoneInfo

from .schema import PRIORITY_TYPES, CandidateRow, Code, Status
from .story_text import DEDUP_WORDS

SEED = 23                      # D17: the corpus seed
VERSION_WINDOW = timedelta(days=3)
# One constant with story_text.py: candidates.lead holds screening_text, so
# its first LEAD_WORDS words are the dedup prefix, with nothing to disagree.
LEAD_WORDS = DEDUP_WORDS

# A headline stem or lead prefix seen on more days than a set of versions
# can span is a recurring template (a daily diary, a column heading,
# boilerplate), not one story. VERSION_WINDOW (72 hours) touches at most 4
# calendar days, so the limit comes from the window, not the data.
RECURRING_DAYS = VERSION_WINDOW.days + 1
_FRANKFURT = ZoneInfo("Europe/Berlin")

# Version prefixes such as "UPDATE 2-", "REFILE-", "RPT-", "CORRECTED-",
# also several in a row: "REFILE-UPDATE 1-ECB's Lane says ..."
_VERSION_PREFIX = re.compile(
    r"^(?:(?:UPDATE\s*\d+|REFILE|RPT|CORRECTED(?:\s*\(OFFICIAL\))?)\s*-\s*)+",
    re.IGNORECASE)


# --- ranking ---------------------------------------------------------------------

def order_key(meeting_id: str, period: str, story_id: str, seed: int = SEED) -> str:
    return hashlib.sha256(f"{seed}:{meeting_id}:{period}:{story_id}".encode("utf-8")).hexdigest()


def rank(rows: Iterable[CandidateRow], meeting_id: str, period: str,
         seed: int = SEED) -> list[CandidateRow]:
    """The D7 order of the eligible rows of one meeting and period."""
    rows = list(rows)
    def key(r: CandidateRow) -> str:
        return order_key(meeting_id, period, r.story_id, seed)
    priority = sorted((r for r in rows if r.doc_type.value in PRIORITY_TYPES), key=key)
    rest = sorted((r for r in rows if r.doc_type.value not in PRIORITY_TYPES), key=key)
    return priority + rest


# --- version grouping ------------------------------------------------------------

def headline_stem(headline: str) -> str:
    """The headline without version prefixes, in lower case, single-spaced."""
    return " ".join(_VERSION_PREFIX.sub("", headline.strip()).split()).casefold()


def lead_start(lead: Optional[str], n: int = LEAD_WORDS) -> Optional[str]:
    """The first n words of a lead, or None if it is shorter."""
    if not lead:
        return None
    words = lead.split()
    return " ".join(words[:n]) if len(words) >= n else None


@dataclass(frozen=True)
class Recurring:
    """Headline stems and lead prefixes that are recurring templates."""
    stems: frozenset[str] = frozenset()
    prefixes: frozenset[str] = frozenset()


NO_RECURRING = Recurring()


def recurring_templates(rows: Iterable[CandidateRow]) -> Recurring:
    """Stems and prefixes seen on more than RECURRING_DAYS Frankfurt days.

    Pass the WHOLE candidate set, not one meeting: a series crossing a
    window boundary would otherwise look like a short burst in the next
    window, and its last days would be paired as versions.
    """
    stem_days: dict[str, set[date]] = defaultdict(set)
    prefix_days: dict[str, set[date]] = defaultdict(set)
    for r in rows:
        day = r.published_at_utc.astimezone(_FRANKFURT).date()
        stem_days[headline_stem(r.headline)].add(day)
        prefix = lead_start(r.lead)
        if prefix is not None:
            prefix_days[prefix].add(day)
    return Recurring(
        frozenset(s for s, d in stem_days.items() if len(d) > RECURRING_DAYS),
        frozenset(p for p, d in prefix_days.items() if len(d) > RECURRING_DAYS))


def same_story(a: CandidateRow, b: CandidateRow,
               recurring: Recurring = NO_RECURRING) -> Optional[str]:
    """Which test finds a and b to be versions of one story, or None.

    An equal chain ID (the story base ID) is enough; a different one is not
    a reason to stop, because every candidate has one and Reuters can file
    a rewrite of a story under a new ID. Tests 2 and 3 then decide, but a
    recurring template (see recurring_templates) counts for neither.
    """
    if a.chain_id and b.chain_id and a.chain_id == b.chain_id:
        return "test 1: same chain ID"
    if abs(a.published_at_utc - b.published_at_utc) > VERSION_WINDOW:
        return None
    stem = headline_stem(a.headline)
    if stem and stem == headline_stem(b.headline) and stem not in recurring.stems:
        return "test 2: same headline"
    la, lb = lead_start(a.lead), lead_start(b.lead)
    if la is not None and la == lb and la not in recurring.prefixes:
        return f"test 3: same first {LEAD_WORDS} words"
    return None


@dataclass(frozen=True)
class VersionProposal:
    candidate_id: str   # version to exclude as E6
    keep: str           # version to keep (goes in duplicate_of)
    reason: str


def propose_versions(rows: Iterable[CandidateRow],
                     assign: Callable[[datetime], Optional[tuple[str, str]]],
                     recurring: Recurring = NO_RECURRING,
                     ) -> list[VersionProposal]:
    """Group the rows into stories and suggest which versions are E6.

    rows: one meeting's candidates that are still open or already marked E6.
    assign: the registry's assign(), which finds the window of a time.
    recurring: recurring_templates() of the whole candidate set."""
    rows = sorted(rows, key=lambda r: (r.published_at_utc, r.candidate_id))
    parent = {r.candidate_id: r.candidate_id for r in rows}
    reason: dict[frozenset[str], str] = {}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            why = same_story(a, b, recurring)
            if why:
                reason[frozenset((a.candidate_id, b.candidate_id))] = why
                parent[find(b.candidate_id)] = find(a.candidate_id)

    groups: dict[str, list[CandidateRow]] = {}
    for r in rows:
        groups.setdefault(find(r.candidate_id), []).append(r)

    proposals: list[VersionProposal] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        first = min(m.first_published_at_utc for m in members)
        period = assign(first)
        in_period = [m for m in members if period and assign(m.published_at_utc) == period]
        if not in_period:
            continue
        keep = max(in_period, key=lambda m: (m.published_at_utc, m.candidate_id))
        for m in members:
            if m.candidate_id == keep.candidate_id:
                continue
            why = reason.get(frozenset((m.candidate_id, keep.candidate_id)), "same story (via another version)")
            proposals.append(VersionProposal(m.candidate_id, keep.candidate_id, f"D6 {why}"))
    return proposals


def open_rows_for_grouping(rows: Iterable[CandidateRow], meeting_id: str,
                           include_ranked: bool = False) -> list[CandidateRow]:
    """One meeting's candidates to check for versions: those not excluded,
    plus those already marked E6. Ranked rows only if asked."""
    return [r for r in rows
            if r.meeting_id is not None and r.meeting_id.isoformat() == meeting_id
            and (include_ranked or r.rank is None)
            and (r.status is not Status.excluded or r.exclusion_code is Code.E6)]
