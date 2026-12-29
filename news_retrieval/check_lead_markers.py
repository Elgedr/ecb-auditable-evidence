"""Check how Reuters story texts mark their lead, month by month.

Samples plain news stories (headlines without a type prefix such as BUZZ-,
DIARY- or UPDATE 1-) from the headlines index: the earliest and the middle
story of every month, ordered by version_created. Fetches each story's HTML
text and records which lead marker it carries:

    tr-npp-lead      <div class="tr-npp-lead">  (older markup)
    tr-story-p1      <p class="tr-story-p1">    (newer markup)
    both             both markers
    unmarked-text    no marker, but the story has text
    empty            no text at all (a candidate for E7)

It also lists every "tr-" class seen, so a third marker would show up.

Writes to checks/ (no headline or story text, only dates, story IDs,
markers and counts, so the files can be committed):
    lead_markers_<date>.md    summary by month, with the script's SHA-256
    lead_markers_<date>.csv   one row per sampled story

Needs LSEG Workspace running and signed in, fetch_ecb_news.py in the same
folder, and a headlines index (fetch_ecb_news.py headlines). About 100
requests. Run from anywhere:
    python3 news_retrieval/check_lead_markers.py
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

from fetch_ecb_news import Config, close_session, data_root, open_session, require, with_retries

HERE = Path(__file__).resolve().parent
INDEX = data_root() / "retrieval" / "headlines_index.parquet"   # D13
OUT_DIR = HERE.parent / "checks"
PER_MONTH = 2  # the earliest and the middle story of each month

PREFIX = re.compile(r"^[A-Z][A-Z0-9/&' ]{1,24}?(?:\s\d+)?-")
MARKERS = ("tr-npp-lead", "tr-story-p1")


class StoryOutline(HTMLParser):
    """Class names and word count of a story's HTML."""

    def __init__(self):
        super().__init__()
        self.classes: set[str] = set()
        self.words = 0

    def handle_starttag(self, tag, attrs):
        self.classes.update((dict(attrs).get("class") or "").split())

    def handle_data(self, data):
        self.words += len(data.split())


def route(classes: set[str], words: int) -> str:
    found = [m for m in MARKERS if m in classes]
    if len(found) == 2:
        return "both"
    if found:
        return found[0]
    return "unmarked-text" if words else "empty"


def sample(index: pd.DataFrame) -> pd.DataFrame:
    plain = index[~index["headline"].fillna("").str.match(PREFIX)].copy()
    plain["month"] = plain["window_day"].str[:7]
    picks = []
    for _, g in plain.sort_values("version_created").groupby("month"):
        positions = sorted({0, len(g) // 2})[:PER_MONTH]
        picks.append(g.iloc[positions])
    return pd.concat(picks, ignore_index=True)


def main() -> None:
    picks = sample(pd.read_parquet(require(INDEX, "headlines index")))
    cfg = Config()
    rows = []
    lib = open_session()
    try:
        for _, r in picks.iterrows():
            body = with_retries(lib.news.get_story, r["storyId"],
                                what=f"story {r['storyId']}", cfg=cfg)
            if body is None:
                rows.append({"window_day": r["window_day"], "month": r["month"],
                             "storyId": r["storyId"], "route": "FAILED"})
                continue
            outline = StoryOutline()
            outline.feed(str(body))
            rows.append({
                "window_day": r["window_day"],
                "month": r["month"],
                "storyId": r["storyId"],
                "route": route(outline.classes, outline.words),
                "words": outline.words,
                "html_chars": len(str(body)),
                "tr_classes": ";".join(sorted(c for c in outline.classes if c.startswith("tr-"))),
            })
    finally:
        close_session(lib)

    result = pd.DataFrame(rows)
    run_at = datetime.now(timezone.utc)
    OUT_DIR.mkdir(exist_ok=True)
    stem = f"lead_markers_{run_at:%Y-%m-%d}"
    result.to_csv(OUT_DIR / f"{stem}.csv", index=False)

    by_month = (result.groupby(["month", "route"]).size()
                .unstack(fill_value=0).sort_index())
    tr_seen = Counter(c for cs in result["tr_classes"].dropna() for c in cs.split(";") if c)
    script_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    lines = [
        f"# Lead markers in Reuters story texts, {run_at:%Y-%m-%d}",
        "",
        "| | |",
        "| --- | --- |",
        "| Script | `news_retrieval/check_lead_markers.py` |",
        f"| SHA-256 | `{script_sha}` |",
        f"| Run at (UTC) | {run_at:%Y-%m-%d %H:%M} |",
        f"| Sample | plain news stories (no type prefix), the earliest and the middle "
        f"story of each month by version_created: {len(result)} stories, "
        f"{result['month'].nunique()} months |",
        "| Per-story data | "
        f"`checks/{stem}.csv` |",
        "",
        "## Routes",
        "",
        "| Route | Stories |",
        "| --- | --- |",
    ]
    lines += [f"| {k} | {v} |" for k, v in result["route"].value_counts().items()]
    lines += ["", "## By month", "",
              "| Month | " + " | ".join(by_month.columns) + " |",
              "| --- |" + " --- |" * len(by_month.columns)]
    lines += [f"| {m} | " + " | ".join(str(v) for v in row) + " |"
              for m, row in by_month.iterrows()]
    lines += ["", "## `tr-` classes seen (stories carrying each)", ""]
    lines += [f"- `{c}`: {n}" for c, n in tr_seen.most_common()]
    for name in MARKERS:
        months = sorted(result.loc[result["route"] == name, "month"])
        if months:
            lines.append(f"\n`{name}` seen from {months[0]} to {months[-1]}.")
    (OUT_DIR / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(by_month.to_string())
    print(f"\nWrote {OUT_DIR / (stem + '.md')} and {stem}.csv")


if __name__ == "__main__":
    main()
