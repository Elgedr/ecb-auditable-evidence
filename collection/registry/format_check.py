"""The §4 format check: three 2025-04-17 stories in their coding text, and
counts of likely sentence-split errors over the pilot texts (§4, v0.10).

It reads the candidates and the raw bodies; it needs nothing registered or
ranked, and changes nothing. Its output (views, document IDs and counts) goes
to the data folder, never to the repository.
"""

from __future__ import annotations

import random
import re
from typing import Iterable

from . import coding_text, ranking, story_text

SEED = 5
MEETING = "2025-04-17"
PILOT_MEETINGS = ("2025-04-17", "2024-06-06")
MARKET_PREFIXES = {"LIVE MARKETS", "MORNING BID"}      # D5's market markers that are prefixes
_SEGMENT = re.compile(r"^([A-Z][A-Z0-9&/' ]*?)\s*-(?=\S)")

# (c): sentences whose last word is one of these (compared without case), or
# a single capital letter with a full stop (an initial). Fixed in v0.10.
ABBREVIATIONS = {a.lower() for a in (
    "Mr. Mrs. Ms. Dr. Prof. St. Gen. Gov. Sen. Rep. Jr. Sr. Inc. Corp. Co. Ltd. No. vs. etc. "
    "e.g. i.e. a.m. p.m. Jan. Feb. Aug. Sep. Sept. Oct. Nov. Dec. U.S. U.K. U.N.").split()}
_INITIAL = re.compile(r"^[A-Z]\.$")


def prefix_chain(headline: str) -> list[str]:
    """The headline's prefix segments after the version prefixes of D6 test 2."""
    rest = ranking._VERSION_PREFIX.sub("", headline.strip())
    chain = []
    while True:
        m = _SEGMENT.match(rest)
        if not m:
            return chain
        chain.append(m.group(1).strip())
        rest = rest[m.end():].lstrip()


def kind_of(headline: str, parsed: dict) -> str | None:
    """§4's three disjoint kinds: market, bullets, plain; or None."""
    chain = prefix_chain(headline)
    if MARKET_PREFIXES & set(chain):
        return "market"
    if parsed["has_summary_bullets"]:
        return "bullets"
    if not chain:
        return "plain"
    return None


def flags(sentence: str) -> dict[str, bool]:
    """The four counts of §4 for one sentence. A match is a case to review."""
    words = sentence.split()
    last = words[-1] if words else ""
    return {"a_short": len(words) < 3, "a_long": len(words) > 80,
            "b_lower": bool(sentence) and sentence[0].islower(),
            "c_abbreviation": last.lower() in ABBREVIATIONS or bool(_INITIAL.match(last)),
            "d_quotes": sentence.count('"') % 2 == 1
                        or sentence.count("“") != sentence.count("”")}


def choose(candidates: Iterable, body_of) -> tuple[dict[str, str | None], dict[str, int]]:
    """One story of each kind: a new random.Random(5) over the sorted
    candidate IDs of that kind; None for a kind with no story (§4). Also
    returns the number of stories of each kind."""
    kinds: dict[str, list[str]] = {"market": [], "bullets": [], "plain": []}
    for c in candidates:
        html = body_of(c)
        if html is None:
            continue
        k = kind_of(c.headline, story_text.parse_story(html))
        if k:
            kinds[k].append(c.candidate_id)
    picks = {k: (random.Random(SEED).choice(sorted(ids)) if ids else None)
             for k, ids in kinds.items()}
    return picks, {k: len(v) for k, v in kinds.items()}


def counts(html: str) -> dict[str, int]:
    sentences, _ = coding_text.coding_text(html)
    out = {"sentences": len(sentences), "a_short": 0, "a_long": 0, "b_lower": 0,
           "c_abbreviation": 0, "d_quotes": 0}
    for s in sentences:
        for k, v in flags(s.text).items():
            out[k] += v
    return out
