"""Reproduce the figures of the protocol's checks C11, C12 and C13 (§3).

The script reads the stored headline collection and writes a Markdown report
with each figure next to the value the protocol states. Counts only; no
headline or text is written.

    python3 checks/headline_index_checks.py [--out checks/headline_index_checks_<date>.md]

A story ID returned twice counts once. The registry keeps the earliest version
instead, which changes one C13 count by one.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collection"))
from build_meetings_windows import FRANKFURT, assign, load_rows   # noqa: E402
from registry.first_publication import place_story                  # noqa: E402
from registry.ranking import RECURRING_DAYS, VERSION_WINDOW, headline_stem  # noqa: E402

PREFIXED = re.compile(r"^(?:(?:UPDATE ?\d+|REFILE|RPT|CORRECTED(?: \(OFFICIAL\))?)-)+")
NEW_FORMAT = "urn:newsml:reuters.com:"
WINDOWS = Path(__file__).resolve().parent.parent / "collection" / "meetings_windows.csv"


def data_root() -> Path:
    return Path(os.environ.get("THESIS_DATA") or "~/thesis-data").expanduser()


def _label(headline: str) -> str:
    """The first prefix segment, for counting standard labels (DIARY, POLL)."""
    return headline.split("-")[0] if "-" in headline[:20] else "(none)"


def c11(ids: pd.DataFrame) -> list[tuple[str, object, object]]:
    multi = ids.groupby("story_base_id").storyId.nunique()
    pref = ids.headline.str.match(PREFIXED)
    unprefixed_bases = set(ids[~pref].story_base_id)
    d = ids.assign(stem=ids.headline.map(headline_stem),
                   day=ids.version_created.dt.tz_convert(FRANKFURT).dt.date)
    day_count = d.groupby("stem").day.nunique()
    template = set(day_count[day_count > RECURRING_DAYS].index)
    span = d.groupby("stem").version_created.agg(lambda s: s.max() - s.min())
    span_template = set(span[span > VERSION_WINDOW].index)
    in_template_burst = {}
    for stem, g in d.sort_values("version_created").groupby("stem"):
        rows = g.to_dict("records")
        bursts = [[rows[0]]]
        for r in rows[1:]:
            if r["version_created"] - bursts[-1][-1]["version_created"] <= VERSION_WINDOW:
                bursts[-1].append(r)
            else:
                bursts.append([r])
        for b in bursts:
            long = b[-1]["version_created"] - b[0]["version_created"] > VERSION_WINDOW
            for r in b:
                in_template_burst[r["storyId"]] = long
    pairs, label = [], {}
    for stem, g in d.groupby("stem"):
        for a, b in itertools.combinations(g.sort_values("version_created").to_dict("records"), 2):
            if (a["story_base_id"] != b["story_base_id"]
                    and abs(b["version_created"] - a["version_created"]) <= VERSION_WINDOW):
                key = (stem, a["storyId"], b["storyId"])
                pairs.append(key)
                label[key] = _label(a["headline"])
    adopted = {p for p in pairs if p[0] not in template}
    burst = {p for p in pairs if not in_template_burst[p[1]]}
    spanned = {p for p in pairs if p[0] not in span_template}
    return [
        ("distinct story IDs", len(ids), 16981),
        ("base IDs", ids.story_base_id.nunique(), 15210),
        ("base IDs with more than one version", int((multi > 1).sum()), 766),
        ("items with an UPDATE, REFILE, RPT or CORRECTED prefix", int(pref.sum()), 2201),
        ("  of these, no unprefixed item under their base ID",
         int((~ids[pref].story_base_id.isin(unprefixed_bases)).sum()), 2166),
        ("test-2 pairs without the template rule", len(pairs), 3261),
        ("  in groups (headline stems)", len({p[0] for p in pairs}), 844),
        ("  kept by the adopted rule (more than four days)", len(adopted), 924),
        ("  removed by it", len(pairs) - len(adopted), 2337),
        ("template stems", len(template), 59),
        ("  kept by the burst rule", len(burst), 912),
        ("  kept by the span rule", len(spanned), 894),
        ("  pairs where adopted and burst rules differ", len(adopted ^ burst), 16),
        ("  kept by the adopted rule only, by label",
         dict(sorted(Counter(label[p] for p in adopted - burst).items())), {"ANALYSIS": 2, "DIARY": 12}),
        ("  kept by the burst rule only, by label",
         dict(Counter(label[p] for p in burst - adopted)), {"POLL": 2}),
    ]


def c12(root: Path, rows: pd.DataFrame) -> list[tuple[str, object, object]]:
    def keys(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k
                yield from keys(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys(v)
    files = sorted((root / "corpus" / "headlines_raw").glob("*.json"))
    with_pub = sum("pubStatus" in set(keys(json.loads(f.read_text()))) for f in files)
    advisories = rows[rows.headline.str.contains("ADVISORY", case=False)
                      & rows.headline.str.contains(r"withdr|kill|disregard", case=False)]
    return [
        ("stored raw headline responses", len(files), 1378),
        ("  carrying pubStatus anywhere", with_pub, 0),
        ("withdrawal advisories in the index", advisories.storyId.nunique(), 2),
    ]


def c13(rows: pd.DataFrame, ids: pd.DataFrame) -> list[tuple[str, object, object]]:
    def on_day(col):
        return int((rows[col].dt.tz_convert(FRANKFURT).dt.date.astype(str) == rows.window_day).sum())
    new = ids.storyId.str.startswith(NEW_FORMAT)
    old_ids, new_ids = ids[~new], ids[new]
    multi = ids.groupby("story_base_id").storyId.nunique()
    m = ids[ids.story_base_id.isin(set(multi[multi > 1].index))]
    spread = m.groupby("story_base_id").first_created.agg(lambda s: (s.max() - s.min()).total_seconds())
    disagree = spread[spread > 0]
    windows = load_rows(WINDOWS)
    flags, review, e2_stories, e2_records = Counter(), Counter(), defaultdict(set), Counter()
    elsewhere = 0
    for base, g in ids.groupby("story_base_id"):
        recs = g.to_dict("records")
        placed = place_story([(r["first_created"].to_pydatetime(), r["version_created"].to_pydatetime())
                              for r in recs], lambda t: assign(t, windows))
        for r, p in zip(recs, placed):
            for f in p.flags:
                flags[f.code] += 1
                if f.code == "first_far_before_version":
                    review["alerts" if r["urgency"] == 1 else "standing pages"] += 1
                if f.code.startswith("e2_"):
                    e2_stories[f.code].add(base)
                    e2_records[f.code] += 1
            if p.meeting_id and p.meeting_id != r["meeting_date"]:
                elsewhere += 1
    e2_new = {b for b in e2_stories["e2_outside_windows"] if b.startswith(NEW_FORMAT)}
    return [
        ("rows whose versionCreated falls on the queried day", on_day("version_created"), 17843),
        ("rows whose firstCreated falls on the queried day", on_day("first_created"), 17236),
        ("old-format story IDs", len(old_ids), 12072),
        ("  firstCreated earlier / equal / later",
         [int((old_ids.first_created < old_ids.version_created).sum()),
          int((old_ids.first_created == old_ids.version_created).sum()),
          int((old_ids.first_created > old_ids.version_created).sum())], [10388, 0, 1684]),
        ("new-format story IDs", len(new_ids), 4909),
        ("  firstCreated earlier / equal / later",
         [int((new_ids.first_created < new_ids.version_created).sum()),
          int((new_ids.first_created == new_ids.version_created).sum()),
          int((new_ids.first_created > new_ids.version_created).sum())], [1787, 3122, 0]),
        ("multi-version base IDs that are new format",
         f"{m[m.story_base_id.str.startswith(NEW_FORMAT)].story_base_id.nunique()} of "
         f"{m.story_base_id.nunique()}", "766 of 766"),
        ("  versions disagreeing on firstCreated", len(disagree), 490),
        ("  their spread: median minutes", round(statistics.median(disagree) / 60, 1), 1.6),
        ("  their spread: maximum", str(pd.Timedelta(seconds=int(disagree.max()))), "0 days 06:08:07"),
        ("rule: versionCreated used for later values", flags["first_after_version"], 1684),
        ("rule: placeholders", flags["placeholder_first_created"], 2),
        ("rule: records flagged for review", flags["first_far_before_version"], 20),
        ("  standing pages / alerts", [review["standing pages"], review["alerts"]], [12, 8]),
        ("E2 outside the windows: stories / records",
         [len(e2_stories["e2_outside_windows"]), e2_records["e2_outside_windows"]], [69, 75]),
        ("  of these stories, new format", len(e2_new), 2),
        ("E2 no version in the period: stories / records",
         [len(e2_stories["e2_no_version_in_period"]), e2_records["e2_no_version_in_period"]], [16, 16]),
        ("records placed in another meeting than their query day", elsewhere, 3),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--out", default=f"checks/headline_index_checks_{date.today():%Y-%m-%d}.md")
    args = parser.parse_args()
    root = data_root()
    index = root / "retrieval" / "headlines_index.parquet"
    if not index.exists():
        sys.exit(f"headline index not found at {index} (set THESIS_DATA)")
    rows = pd.read_parquet(index)
    ids = rows.drop_duplicates("storyId")          # first row per story ID, as in C11-C13
    sections = [("C11 Version structure", c11(ids)), ("C12 Withdrawal status", c12(root, rows)),
                ("C13 Timestamps and archive format", c13(rows, ids))]
    lines = ["# Checks C11-C13 reproduced from the headline collection", "",
             f"Index: {len(rows)} rows. Written by `checks/headline_index_checks.py` on "
             f"{date.today():%d.%m.%Y}. Counts only.", ""]
    mismatches = 0
    for title, figures in sections:
        lines += [f"## {title}", "", "| figure | computed | protocol | |", "|---|---|---|---|"]
        for name, got, expected in figures:
            same = got == expected
            mismatches += not same
            lines.append(f"| {name} | {got} | {expected} | {'✓' if same else '**differs**'} |")
        lines.append("")
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {args.out}: {mismatches} figure(s) differ from the protocol")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
