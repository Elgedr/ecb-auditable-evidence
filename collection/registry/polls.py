"""D12's second route: the Reuters poll stories already in the candidate list.

For each meeting, it lists the stories in the D12 window whose headline matches
the poll pattern, marks the latest and sets it beside the topic route's pick.
It sends no request and changes nothing. Its output names headlines, so it goes
to the data folder only. The poll used is chosen by reading the bodies (D12).
"""

from __future__ import annotations

import csv
import re
from html.parser import HTMLParser
from pathlib import Path

from .endcheck import POLL_HEADLINE
from .schema import document_id_for

POLL_HITS = Path("retrieval") / "poll_hits.csv"


def topic_picks(root: Path) -> dict[str, str]:
    """meeting_id -> the topic route's default pick in poll_hits.csv."""
    path = root / POLL_HITS
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {r["meeting_id"]: r["story_id"] for r in csv.DictReader(fh)
                if r["default_pick"] == "yes"}


def list_candidates(reg) -> tuple[list[dict], list[dict]]:
    """(one row per poll-headline candidate, one row per meeting)."""
    picks = topic_picks(reg.root)
    rows, meetings = [], []
    for w in reg.windows:
        mid = w.meeting_id
        group = sorted((c for c in reg.candidates
                        if c.meeting_id is not None and c.meeting_id.isoformat() == mid
                        and c.period is not None and c.urgency == 3
                        and POLL_HEADLINE.search(c.headline)),
                       key=lambda c: (c.published_at_utc, c.story_id))
        latest = group[-1].story_id if group else None
        pick = picks.get(mid)
        for c in group:
            body = reg.root / "corpus" / "raw" / f"{document_id_for(c.story_id)}.html"
            rows.append({
                "meeting_id": mid, "candidate_id": c.candidate_id, "story_id": c.story_id,
                "published_at_utc": c.published_at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "period": c.period.value, "headline": c.headline,
                "body_stored": "yes" if body.exists() and body.stat().st_size else "",
                "latest": "yes" if c.story_id == latest else "",
                "topic_pick": "yes" if c.story_id == pick else ""})
        if pick:
            route = "both" if group else "topic only"
        else:
            route = "list only" if group else "neither"
        meetings.append({
            "meeting_id": mid, "route": route, "list_count": len(group),
            "list_latest": latest or "", "topic_pick": pick or "",
            "topic_pick_in_list": ("yes" if any(c.story_id == pick for c in group) else "no")
                                  if pick else "",
            "agree": ("yes" if pick == latest else "no") if pick and latest else ""})
    return rows, meetings


class _Plain(HTMLParser):
    """Every piece of text in the body, in order, for reading the figures:
    tables kept as rows of cells, preformatted text as it is. Unlike D20's
    cleaning, nothing is removed, because a poll's figures are often in a
    table or a fixed-width block."""

    BLOCK = {"p", "div", "li", "br", "tr", "table", "h1", "h2", "h3", "h4", "h5", "h6",
             "ul", "ol", "pre", "section"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.pre = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag in ("td", "th"):
            self.parts.append(" | ")
        if tag == "pre":
            self.pre += 1

    def handle_endtag(self, tag):
        if tag == "pre":
            self.pre = max(0, self.pre - 1)
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data if self.pre else re.sub(r"\s+", " ", data))


def plain_text(html: str) -> str:
    parser = _Plain()
    parser.feed(html)
    parser.close()
    lines = [line.rstrip() for line in "".join(parser.parts).split("\n")]
    text = "\n".join(line.lstrip() if not line.startswith("  ") else line for line in lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def write_views(root: Path, out: Path, rows: list[dict]) -> int:
    """One text file per listed poll story, for reading the figures under
    D12: {meeting}_{n}_{document_id}.txt, n = 1 for the latest. Headlines
    and text go to the data folder only."""
    views = out / "views"
    views.mkdir(parents=True, exist_ok=True)
    for old in views.glob("*.txt"):
        old.unlink()
    by_meeting: dict[str, list[dict]] = {}
    for r in rows:
        by_meeting.setdefault(r["meeting_id"], []).append(r)
    written = 0
    for mid, group in by_meeting.items():
        for n, r in enumerate(sorted(group, key=lambda r: (r["published_at_utc"], r["story_id"]),
                                     reverse=True), start=1):
            doc = document_id_for(r["story_id"])
            body = root / "corpus" / "raw" / f"{doc}.html"
            if not r["body_stored"]:
                continue
            marks = ", ".join(m for m, k in (("latest", "latest"), ("topic route's pick", "topic_pick"))
                              if r[k])
            head = [f"Meeting {mid}  ({n} of {len(group)}, latest first){'  [' + marks + ']' if marks else ''}",
                    f"Story {r['story_id']}", f"Document {doc}  (add-poll --file corpus/raw/{doc}.html)",
                    f"Published {r['published_at_utc']}  ({r['period']} period)",
                    f"Headline: {r['headline']}", "", "-" * 72, ""]
            (views / f"{mid}_{n:02d}_{doc}.txt").write_text(
                "\n".join(head) + plain_text(body.read_text(encoding="utf-8")), encoding="utf-8")
            written += 1
    return written


def write(out: Path, rows: list[dict], meetings: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, table in (("poll_candidates.csv", rows), ("poll_routes.csv", meetings)):
        if not table:
            continue
        with (out / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
