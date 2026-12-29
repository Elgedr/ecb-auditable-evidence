"""The pre-registered check of text cleaning across the two markup formats (§6).

It runs after the texts are stored and before any screening. It compares
failures of the cleaning rule between the old and the new format, overall and
within headline groups, and draws review samples with a fixed seed. Nothing
here changes the registry.
"""

from __future__ import annotations

import random
import re
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from build_meetings_windows import FRANKFURT

from . import ranking, story_text
from .schema import Code, FetchStatus, LeadRoute

SEED = 11
NEW_MARKUP_FROM = date(2025, 8, 1)          # C9
NEW_FORMAT_PREFIX = "urn:newsml:reuters.com:"  # C13: from 29.07.2025
REVIEW_CASES = 100                          # per era
GROUP_MIN = 30                              # documents per era in a group
GROUP_REVIEW = 20
KEPT_SHARE_FLOOR = 0.5
MIN_WORDS = 100
# Era comparisons within a group: a review is triggered above these.
KEPT_SHARE_DIFF = 0.05
LINK_SHARE_DIFF = 0.01
SHARE_DIFF = 0.02

# Codes that must not be left in a cleaned text (§6). A match is a case to
# review, not yet a failure: the patterns also match some ordinary tokens.
CODE_PATTERNS = {
    "ric": re.compile(r"\b[A-Z0-9]{2,}\.[A-Z]{1,3}\b"),
    "bracketed_code": re.compile(r"\[[A-Z0-9][A-Z0-9.=^/_&-]*\]"),
    "angle_code": re.compile(r"<[^<>\s]{1,40}>"),
    "story_code": re.compile(r"\bn[A-Z0-9]{9}\b"),
    "coverage_label": re.compile(r"Further company coverage"),
    "address": re.compile(r"(?:https?|reuters)://\S+"),
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "handle": re.compile(r"(?<![\w.])@\w{2,}"),
}
MARKED = {LeadRoute.old, LeadRoute.new}
# Left in the text on purpose after the §6 reviews (06-07.11.2026), and listed
# in the report: a "STORY_NUMBER:" label whose link was removed; @handles in
# story prose (a handle in a credit, contact or "Follow @" line is removed);
# link labels that wrap words, which D20 keeps; "Related" bullets, as bullets
# are kept; the DIARY "filed daily" header and closing NOTE, which are not in
# D20's list. Matched on the cleaned text; "Related" bullets on the bullets.
KNOWN_LEFTOVERS = {
    "STORY_NUMBER label": re.compile(r"STORY_NUMBER:"),
    "@handle in prose": CODE_PATTERNS["handle"],
    "link label wrapping words": re.compile(r"Listen to the podcast|Related (?:comments?|columns?)\s*:"),
    "DIARY 'filed daily' header": re.compile(r"This Diary is filed daily"),
    "DIARY closing NOTE": re.compile(r"NOTE: The inclusion of items in this diary"),
}
RELATED_BULLET = re.compile(r"^Related\b")
_GROUP = re.compile(r"^([A-Z][A-Z0-9&/' ]*?)\s*-(?=\S)")


def headline_group(headline: str) -> str:
    """The first segment of the headline's prefix chain (D5), after the
    version prefixes of D6 test 2: "UPDATE 2-ECB …" goes with its
    unprefixed story, "BUZZ-COMMENT-…" to BUZZ. No prefix: "(none)"."""
    rest = ranking._VERSION_PREFIX.sub("", headline.strip())
    m = _GROUP.match(rest)
    return m.group(1).strip() if m else "(none)"


@dataclass
class Doc:
    document_id: str
    candidate_id: str
    era: str
    archive: str
    group: str
    lead_route: Optional[LeadRoute]
    front_matter_words: int
    front_matter_flag: bool
    kept_share: Optional[float]
    link_words_dropped: int
    link_share: Optional[float]
    raw_word_count: int
    body_word_count: int
    failures: list[str] = field(default_factory=list)
    matches: dict[str, list[str]] = field(default_factory=dict)
    leftovers: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return self.lead_route is LeadRoute.empty

    @property
    def under_100(self) -> bool:
        return self.body_word_count < MIN_WORDS


def _share(n: int, d: int) -> Optional[float]:
    return round(n / d, 4) if d else None


def _median(xs: list[float]) -> Optional[float]:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 4) if xs else None


def draw(ids: list[str], k: int) -> list[str]:
    """All ids if there are at most k, else k drawn with a new Random(11)
    over the sorted ids (§6)."""
    ids = sorted(ids)
    return ids if len(ids) <= k else sorted(random.Random(SEED).sample(ids, k))


def collect(reg) -> list[Doc]:
    """One Doc per registered body (ok or empty), with its failures."""
    cands = {c.story_id: c for c in reg.candidates}
    docs = []
    for t in sorted(reg.texts, key=lambda t: t.document_id):
        if t.fetch_status not in (FetchStatus.ok, FetchStatus.empty):
            continue   # no body: failed or not in the archive
        c = cands[t.story_id]
        day = c.published_at_utc.astimezone(FRANKFURT).date()
        d = Doc(t.document_id, c.candidate_id,
                "old" if day < NEW_MARKUP_FROM else "new",
                "new" if c.story_id.startswith(NEW_FORMAT_PREFIX) else "old",
                headline_group(c.headline), t.lead_route, t.front_matter_words,
                t.front_matter_flag, t.kept_share, t.link_words_dropped,
                _share(t.link_words_dropped, t.raw_word_count) if t.raw_word_count else None,
                t.raw_word_count, t.body_word_count)
        # A marked text whose cleaned text does not begin with its lead: the
        # lead starts later, or none of it is left (lead_offset empty), as
        # where the marked lead was the LIVE MARKETS welcome line (§6).
        if t.lead_route in MARKED and (t.lead_offset is None or t.lead_offset > 0) \
                and not t.summary_before_lead:
            d.failures.append("lead_not_first")
        if t.front_matter_flag:
            d.failures.append("front_matter_flag")
        if t.kept_share is not None and t.kept_share < KEPT_SHARE_FLOOR:
            d.failures.append("kept_share_below_0.5")
        if t.raw_word_count >= MIN_WORDS and t.body_word_count < MIN_WORDS:
            d.failures.append("under_100_by_cleaning")
        parsed = story_text.parse_story((reg.root / t.raw_path).read_text(encoding="utf-8"))
        text = " ".join(parsed["body_words"])
        if any(b and RELATED_BULLET.match(p) for p, b in zip(parsed["paragraphs"],
                                                              parsed["paragraph_is_bullet"])):
            d.leftovers.append("'Related' bullet")
        for name, pattern in CODE_PATTERNS.items():
            found = pattern.findall(text)
            if found:
                d.matches[name] = found
                d.failures.append(f"code:{name}")
        for name, pattern in KNOWN_LEFTOVERS.items():
            if pattern.search(text):
                d.leftovers.append(name)
        docs.append(d)
    return docs


def era_diagnostics(docs: list[Doc]) -> dict[str, dict[str, Any]]:
    out = {}
    for era in ("old", "new"):
        ds = [d for d in docs if d.era == era]
        n = len(ds)
        marked = [d for d in ds if d.lead_route in MARKED]
        routes = Counter(d.lead_route.value if d.lead_route else "none" for d in ds)
        out[era] = {
            "documents": n,
            "lead_route_share": {r.value: _share(routes[r.value], n) for r in LeadRoute},
            "front_matter_words_median": _median([d.front_matter_words for d in ds]),
            "front_matter_words_mean": round(statistics.mean(d.front_matter_words for d in ds), 2) if ds else None,
            "front_matter_flag_share": _share(sum(d.front_matter_flag for d in ds), n),
            "kept_share_median": _median([d.kept_share for d in ds]),
            "link_words_dropped_median": _median([d.link_words_dropped for d in ds]),
            "link_share_median": _median([d.link_share for d in ds]),
            "lead_not_first_share_of_marked": _share(
                sum("lead_not_first" in d.failures for d in marked), len(marked)),
            "under_100_share": _share(sum(d.under_100 for d in ds), n),
            "empty_share": _share(sum(d.empty for d in ds), n),
        }
    return out


def archive_diagnostics(reg) -> dict[str, dict[str, Any]]:
    """Version-group shares by D6 test, and E2 shares by reason, per archive
    format (§6: reported, not triggers)."""
    fmt = {c.candidate_id: ("new" if c.story_id.startswith(NEW_FORMAT_PREFIX) else "old")
           for c in reg.candidates}
    in_test: dict[str, set[str]] = defaultdict(set)
    meetings = sorted({c.meeting_id.isoformat() for c in reg.candidates if c.meeting_id})
    for mid in meetings:
        for p in reg.version_proposals(mid):
            test = re.search(r"test (\d)", p.reason)
            key = f"test_{test.group(1)}" if test else "via_another_version"
            in_test[key] |= {p.candidate_id, p.keep}
    out = {}
    for f in ("old", "new"):
        ids = {cid for cid, v in fmt.items() if v == f}
        n = len(ids)
        e2 = Counter()
        for c in reg.candidates:
            if fmt[c.candidate_id] == f and c.exclusion_code is Code.E2:
                for reason in ("e2_outside_windows", "e2_no_version_in_period"):
                    if reason in (c.first_publication_flags or ""):
                        e2[reason] += 1
        out[f] = {"candidates": n,
                  "in_version_groups_share": {k: _share(len(v & ids), n)
                                              for k, v in sorted(in_test.items())},
                  "e2_share": {k: _share(v, n) for k, v in sorted(e2.items())}}
    return out


def group_comparisons(docs: list[Doc]) -> list[dict[str, Any]]:
    """Era comparisons within headline groups of at least GROUP_MIN
    documents in each era, with a review list for every trigger."""
    by_group: dict[str, dict[str, list[Doc]]] = defaultdict(lambda: {"old": [], "new": []})
    for d in docs:
        by_group[d.group][d.era].append(d)
    out = []
    for group, eras in sorted(by_group.items()):
        if min(len(eras["old"]), len(eras["new"])) < GROUP_MIN:
            continue
        stat = {e: {"documents": len(ds),
                    "kept_share_median": _median([d.kept_share for d in ds]),
                    "link_share_median": _median([d.link_share for d in ds]),
                    "empty_share": _share(sum(d.empty for d in ds), len(ds)),
                    "under_100_share": _share(sum(d.under_100 for d in ds), len(ds))}
                for e, ds in eras.items()}
        triggers = []

        def diff(key):
            a, b = stat["old"][key], stat["new"][key]
            return None if a is None or b is None else abs(a - b)

        if (diff("kept_share_median") or 0) > KEPT_SHARE_DIFF:
            triggers.append(("kept_share_median", {
                e: [d.document_id for d in sorted((d for d in ds if d.kept_share is not None),
                                                  key=lambda d: (d.kept_share, d.document_id))[:GROUP_REVIEW]]
                for e, ds in eras.items()}))
        if (diff("link_share_median") or 0) > LINK_SHARE_DIFF:
            triggers.append(("link_share_median", {
                e: [d.document_id for d in sorted((d for d in ds if d.link_share is not None),
                                                  key=lambda d: (-d.link_share, d.document_id))[:GROUP_REVIEW]]
                for e, ds in eras.items()}))
        for key, flagged in (("empty_share", lambda d: d.empty),
                             ("under_100_share", lambda d: d.under_100)):
            if (diff(key) or 0) > SHARE_DIFF:
                triggers.append((key, {e: draw([d.document_id for d in ds if flagged(d)], GROUP_REVIEW)
                                       for e, ds in eras.items()}))
        out.append({"group": group, "eras": stat,
                    "triggers": [{"measure": m, "review": r} for m, r in triggers]})
    return out


def run(reg) -> dict[str, Any]:
    """Every diagnostic, the cases and the review lists (§6)."""
    docs = collect(reg)
    cases = {era: [d for d in docs if d.era == era and d.failures] for era in ("old", "new")}
    return {
        "cleaning_version": sorted({t.cleaning_version for t in reg.texts}),
        "documents": len(docs),
        "by_era": era_diagnostics(docs),
        "by_archive_format": archive_diagnostics(reg),
        "failures_by_type": {era: dict(sorted(Counter(f for d in ds for f in d.failures).items()))
                             for era, ds in cases.items()},
        "cases": {era: len(ds) for era, ds in cases.items()},
        "review_sample": {era: draw([d.document_id for d in ds], REVIEW_CASES)
                          for era, ds in cases.items()},
        "groups": group_comparisons(docs),
        "known_leftovers": {name: sorted(d.document_id for d in docs if name in d.leftovers)
                            for name in [*KNOWN_LEFTOVERS, "'Related' bullet"]},
        "_docs": docs,
    }


def to_markdown(result: dict[str, Any], fixes: list[dict[str, Any]] | None = None) -> str:
    """The report: counts and document IDs only, no text (D13, L4)."""
    lines = ["# §6 text preparation across markup eras", "",
             f"Documents: {result['documents']}; cleaning version {', '.join(result['cleaning_version'])}.", "",
             "## By markup era", "", "| measure | old | new |", "|---|---|---|"]
    old, new = result["by_era"]["old"], result["by_era"]["new"]
    for key in old:
        if key == "lead_route_share":
            for r in old[key]:
                lines.append(f"| lead_route {r} | {old[key][r]} | {new[key][r]} |")
        else:
            lines.append(f"| {key} | {old[key]} | {new[key]} |")
    lines += ["", "## By archive format (reported, not triggers)", ""]
    for f, v in result["by_archive_format"].items():
        lines.append(f"- {f}: {v}")
    lines += ["", "## Per-document failures", ""]
    for era in ("old", "new"):
        lines.append(f"- {era}: {result['cases'][era]} cases; {result['failures_by_type'][era]}")
    for era in ("old", "new"):
        sample = result["review_sample"][era]
        lines += ["", f"### Review sample, {era} era ({len(sample)} of {result['cases'][era]})", "",
                  ", ".join(sample) or "none"]
    lines += ["", "## Fixes to the cleaning after the first §6 run", ""]
    for f in fixes or []:
        lines.append(f"- {f['at_utc']}, {len(f['ids'])} documents changed: {f['finding']}")
    if not fixes:
        lines.append("none")
    lines += ["", "## Known leftovers (kept on purpose after the §6 reviews of 06-07.11.2026)", ""]
    for name, ids in result.get("known_leftovers", {}).items():
        shown = ", ".join(ids[:40]) + (f", and {len(ids) - 40} more (case list)" if len(ids) > 40 else "")
        lines.append(f"- {name}: {len(ids)} texts: {shown or 'none'}")
    lines += ["", f"## Era comparisons within headline groups (at least {GROUP_MIN} per era)", ""]
    for g in result["groups"]:
        lines.append(f"- **{g['group']}**: old {g['eras']['old']}; new {g['eras']['new']}")
        for t in g["triggers"]:
            lines.append(f"  - review triggered by {t['measure']}: "
                         + "; ".join(f"{e}: {', '.join(ids) or 'none'}" for e, ids in t["review"].items()))
        if not g["triggers"]:
            lines.append("  - no trigger")
    return "\n".join(lines) + "\n"
