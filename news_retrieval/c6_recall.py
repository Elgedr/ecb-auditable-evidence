"""
The recall check C6 (protocol §7): how many eligible stories does the topic-tag
query miss?

Everything is stored under THESIS_DATA/checks/c6/, with its own fetch log;
nothing enters the registry or the corpus.

    python3 c6_recall.py days                      the six days, checked against §7
    python3 c6_recall.py bodytest --day 2024-02-14 does the mention query match body text?
    python3 c6_recall.py search                    the searches of each day
    python3 c6_recall.py sheet                     the blind screening sheet
    python3 c6_recall.py report --sheet FILLED.csv the miss share with a 95% Wilson interval

search and bodytest need LSEG Workspace running; the others do not.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import math
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

import fetch_ecb_news as fen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collection"))
from registry import story_text                    # noqa: E402  D20, as the registry applies it
from registry.section11 import headline_group      # noqa: E402

log = logging.getLogger("c6")

SEED = 6
MENTION_QUERY = ('("ECB" OR "European Central Bank" OR "Lagarde" OR "Governing Council") '
                 'AND Language:LEN AND Source:RTRS')
TERMS = re.compile(r"\bECB\b|European Central Bank|Lagarde|Governing Council", re.IGNORECASE)
OLD_FORMAT_TO = date(2025, 7, 28)                  # C13: the archive format changes on 29.07.2025
PER_FORMAT = {"old": 4, "new": 2}
U_SAMPLE = 400
# The six days of §7, as drawn and written into the protocol before any search.
PROTOCOL_DAYS = {"old": ["2022-10-06", "2024-05-27", "2024-10-04", "2025-07-10"],
                 "new": ["2025-09-25", "2026-07-21"]}
MEETINGS = Path(__file__).resolve().parent.parent / "collection" / "meetings_windows.csv"


def c6_root(root: Path | None = None) -> Path:
    return (root or fen.data_root()) / "checks" / "c6"


def c6_config(root: Path | None = None) -> fen.Config:
    """A Config whose data folder is checks/c6/: its fetch log, raw bodies and
    run records are kept apart from the corpus (§7)."""
    return fen.Config(data_root=c6_root(root))


def archive_format(day: date) -> str:
    return "old" if day <= OLD_FORMAT_TO else "new"


def window_weekdays(meetings_csv: Path = MEETINGS) -> list[date]:
    df = pd.read_csv(meetings_csv)
    days = []
    for _, r in df.iterrows():
        d, end = date.fromisoformat(r["main_start"]), date.fromisoformat(r["quiet_end"])
        while d <= end:
            if d.weekday() < 5:
                days.append(d)
            d += timedelta(days=1)
    return sorted(days)


def draw_days(meetings_csv: Path = MEETINGS) -> dict[str, list[str]]:
    """§7: per archive format, a new random.Random(6).sample(sorted(days), k)."""
    days = window_weekdays(meetings_csv)
    out = {}
    for fmt, k in PER_FORMAT.items():
        pool = [d for d in days if archive_format(d) == fmt]
        out[fmt] = sorted(d.isoformat() for d in random.Random(SEED).sample(pool, k))
    return out


def sample_days() -> list[str]:
    drawn = draw_days()
    if drawn != PROTOCOL_DAYS:
        raise SystemExit(f"the drawn days {drawn} differ from §7's {PROTOCOL_DAYS}")
    return sorted(PROTOCOL_DAYS["old"] + PROTOCOL_DAYS["new"])


def versions(allow_uncommitted: bool) -> dict:
    """Both scripts' versions; refused unless both are committed."""
    out = {}
    for name, path in (("fetch_ecb_news", Path(fen.__file__)), ("c6_recall", Path(__file__))):
        v = fen.script_version(path)
        if v["script_uncommitted"] is not False and not allow_uncommitted:
            raise SystemExit(f"{path.name} is not committed, so the run record could not cite "
                             "the code that ran. Commit it, or pass --allow-uncommitted.")
        out[name] = v
    return out


def search_day(news, cfg: fen.Config, day: date, query: str, stage: str) -> pd.DataFrame:
    """M for one Frankfurt day: the raw response stored, every item checked
    against D1, the request logged."""
    import dataclasses

    start, end = fen.frankfurt_day_utc(day)
    errors: list[str] = []
    df, responses, calls, truncated = fen.split_fetch(
        news, dataclasses.replace(cfg, query=query), start, end, f"mention search {day}", errors)
    fen.log_request(cfg, "mention_day", "failed" if df is None else "ok" if len(df) else "empty",
                    error="; ".join(errors) or None, stage=stage, day=day.isoformat(),
                    query=query, rows=None if df is None else len(df), calls=calls,
                    truncated=truncated)
    if df is None:
        raise SystemExit(f"mention search {day} failed; run again")
    if df.empty:
        df = pd.DataFrame(columns=["storyId", "headline"])   # no hits: no columns either
    items = [i for r in responses for i in (fen._response_items(r["response"]) or [])]
    bad = fen.d1_failures(items)
    if bad:
        raise SystemExit(f"mention search {day}: {len(bad)} items fail D1: {bad[:5]}")
    folder = cfg.corpus_dir / "searches"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = fen.utc_now().replace("-", "").replace(":", "").replace(".", "")
    (folder / f"{day:%Y%m%d}__{stage}__{stamp}.json").write_text(
        json.dumps({"query": query, "day": day.isoformat(), "requests": responses}),
        encoding="utf-8")
    return df


def tagged(day: str, root: Path) -> pd.DataFrame:
    """T: the day's candidates from the tagged query (D11), one row per story ID."""
    index = pd.read_parquet(fen.require(root / "retrieval" / "headlines_index.parquet",
                                        "headline index"))
    return index[index["window_day"] == day].drop_duplicates("storyId")


def run_record(cfg: fen.Config, record: dict) -> None:
    cfg.retrieval_dir.mkdir(parents=True, exist_ok=True)
    with (cfg.retrieval_dir / "c6_runs.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


# --- bodytest -----------------------------------------------------------------------------

def bodytest(root: Path, day: str, query: str, allow_uncommitted: bool = False) -> dict:
    """§7: on a day outside the sample, tagged stories whose headline has
    none of the terms but whose stored body has one must be returned."""
    if day in sample_days():
        raise SystemExit(f"{day} is one of the six sample days; use a day outside the sample")
    v = versions(allow_uncommitted)
    cfg = c6_config(root)
    t = tagged(day, root)
    probes = []
    for r in t.itertuples():
        if TERMS.search(r.headline):
            continue
        body = root / "corpus" / "raw" / f"{fen.document_id_for(r.storyId)}.html"
        if body.exists() and TERMS.search(body.read_text(encoding="utf-8")):
            probes.append(r.storyId)
    if not probes:
        raise SystemExit(f"{day}: no tagged story names the terms only in its body; try another day")
    run_id = fen.run_started(cfg.retrieval_dir / "c6_runs.jsonl", step="bodytest", day=day,
                             query=query, **v)
    lib = fen.open_session()
    try:
        m = search_day(fen.news_content_module(), cfg, date.fromisoformat(day), query, "bodytest")
    finally:
        fen.close_session(lib)
    returned = sorted(set(probes) & set(m["storyId"]))
    result = {"day": day, "query": query, "probes": len(probes), "returned": len(returned),
              "body_text_matched": bool(returned)}
    run_record(cfg, {"run_id": run_id, "status": "completed", "step": "bodytest",
                     "at": fen.utc_now(), **v, **result})
    return result


# --- search ---------------------------------------------------------------------------------

def search(root: Path, query: str, only: list[str] | None = None,
           allow_uncommitted: bool = False) -> dict:
    """M, T, U = M - T and T - M for the six days; U's bodies downloaded
    into checks/c6/corpus/raw/ with the same text stage (§7)."""
    v = versions(allow_uncommitted)
    cfg = c6_config(root)
    days = [d for d in sample_days() if not only or d in only]
    run_id = fen.run_started(cfg.retrieval_dir / "c6_runs.jsonl", step="search", days=days,
                             query=query, **v)
    lib = fen.open_session()
    news = fen.news_content_module()
    rows, counts = [], {}
    try:
        for day in days:
            m = search_day(news, cfg, date.fromisoformat(day), query, "sample")
            t = tagged(day, root)
            m_ids, t_ids = set(m["storyId"]), set(t["storyId"])
            u = m[~m["storyId"].isin(t_ids)].drop_duplicates("storyId")
            counts[day] = {"M": len(m_ids), "T": len(t_ids), "U": len(u),
                           "T_minus_M": len(t_ids - m_ids)}
            for r in u.itertuples():
                outcome = fen.fetch_story(lib, cfg, r.storyId, day=day)
                rows.append({"day": day, "story_id": r.storyId, "set": "U", "headline": r.headline,
                             "fetch": outcome})
            for r in t.itertuples():
                rows.append({"day": day, "story_id": r.storyId, "set": "T", "headline": r.headline,
                             "fetch": "corpus", "in_M": "yes" if r.storyId in m_ids else "no"})
    finally:
        fen.close_session(lib)
    path = cfg.retrieval_dir / "sets.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["day", "story_id", "set", "headline", "fetch", "in_M"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    run_record(cfg, {"run_id": run_id, "status": "completed", "step": "search",
                     "at": fen.utc_now(), **v, "query": query, "counts": counts})
    return counts


# --- sheet ----------------------------------------------------------------------------------

def item_id(story_id: str) -> str:
    """Opaque: reveals neither the set, the day nor the meeting."""
    return "c6_" + hashlib.sha256(story_id.encode("utf-8")).hexdigest()[:10]


def sheet(root: Path) -> dict:
    """The blind sheet: U (a random 400 if larger, seed 6) and T, shuffled
    with a new random.Random(6); no column shows the set. The key is a
    separate file."""
    cfg = c6_config(root)
    sets = list(csv.DictReader(fen.require(cfg.retrieval_dir / "sets.csv", "C6 sets").open()))
    u = sorted({r["story_id"] for r in sets if r["set"] == "U"})
    u_kept = set(u if len(u) <= U_SAMPLE else random.Random(SEED).sample(u, U_SAMPLE))
    rows = [r for r in sets if r["set"] == "T" or r["story_id"] in u_kept]
    missing = [r["story_id"] for r in rows if r["set"] == "U" and r["fetch"] not in ("ok", "empty")]
    if missing:
        raise SystemExit(f"{len(missing)} U bodies were not stored; run search again: {missing[:5]}")
    order = sorted({item_id(r["story_id"]) for r in rows})
    random.Random(SEED).shuffle(order)
    by_item = {item_id(r["story_id"]): r for r in rows}
    texts = cfg.data_root / "sheet_texts"
    texts.mkdir(parents=True, exist_ok=True)
    with (cfg.data_root / "sheet.csv").open("w", encoding="utf-8-sig", newline="") as fs, \
            (cfg.data_root / "key.csv").open("w", encoding="utf-8", newline="") as fk:
        ws = csv.DictWriter(fs, fieldnames=["item_id", "headline", "screening_text", "text_file",
                                            "eligible", "note"], lineterminator="\n")
        wk = csv.DictWriter(fk, fieldnames=["item_id", "story_id", "set", "day", "format", "group",
                                            "u_size", "u_screened"], lineterminator="\n")
        ws.writeheader()
        wk.writeheader()
        for iid in order:
            r = by_item[iid]
            folder = cfg.raw_dir if r["set"] == "U" else root / "corpus" / "raw"
            body = fen.require(folder / f"{fen.document_id_for(r['story_id'])}.html", "a body")
            parsed = story_text.parse_story(body.read_text(encoding="utf-8"))
            (texts / f"{iid}.txt").write_text("\n\n".join(parsed["paragraphs"]) + "\n",
                                              encoding="utf-8")
            ws.writerow({"item_id": iid, "headline": r["headline"],
                         "screening_text": parsed["screening_text"],
                         "text_file": f"sheet_texts/{iid}.txt", "eligible": "", "note": ""})
            wk.writerow({"item_id": iid, "story_id": r["story_id"], "set": r["set"], "day": r["day"],
                         "format": archive_format(date.fromisoformat(r["day"])),
                         "group": headline_group(r["headline"]),
                         "u_size": len(u), "u_screened": len(u_kept)})
    return {"items": len(order), "U": len(u), "U_screened": len(u_kept),
            "T": sum(r["set"] == "T" for r in rows)}


# --- report ---------------------------------------------------------------------------------

def wilson(x: float, n: float, z: float = 1.96) -> tuple[float, float]:
    """The 95% Wilson interval for x successes in n."""
    if n <= 0:
        return (math.nan, math.nan)
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4))


def report(root: Path, filled: Path) -> str:
    """§7's measure from the filled sheet: counts and labels only."""
    cfg = c6_config(root)
    key = {r["item_id"]: r for r in csv.DictReader((cfg.data_root / "key.csv").open())}
    decisions = {r["item_id"]: r["eligible"].strip().lower()
                 for r in csv.DictReader(filled.open(encoding="utf-8-sig"))}
    bad = sorted(i for i, d in decisions.items() if d not in ("yes", "no"))
    if bad or set(decisions) != set(key):
        raise SystemExit(f"every item needs eligible = yes or no, and the sheet must match the "
                         f"key; {len(bad)} undecided, {len(set(key) ^ set(decisions))} unmatched")
    lines = ["# C6: recall of the tag-based query (§7)", ""]
    for scope in ("all", "old", "new"):
        rows = [r for r in key.values() if scope == "all" or r["format"] == scope]
        u_rows = [r for r in rows if r["set"] == "U"]
        e_u = sum(decisions[r["item_id"]] == "yes" for r in u_rows)
        e_t = sum(decisions[r["item_id"]] == "yes" for r in rows if r["set"] == "T")
        # If U was subsampled (a simple random sample of all of U, §7), the
        # eligible count in U is scaled by the sampling fraction.
        any_row = next(iter(key.values()))
        frac = int(any_row["u_screened"]) / int(any_row["u_size"]) if int(any_row["u_size"]) else 1.0
        est_u = e_u / frac
        n = est_u + e_t
        share = round(est_u / n, 4) if n else None
        lo, hi = wilson(round(est_u), round(n))
        lines.append(f"- **{scope}**: eligible in U {e_u} of {len(u_rows)} screened"
                     + (f" (scaled to {est_u:.1f})" if frac < 1 else "")
                     + f"; eligible in T {e_t}; miss share {share}; 95% Wilson interval {lo}–{hi}")
    groups = {}
    for r in key.values():
        if r["set"] == "U" and decisions[r["item_id"]] == "yes":
            groups[r["group"]] = groups.get(r["group"], 0) + 1
    lines += ["", f"Eligible items of U by headline prefix: {dict(sorted(groups.items()))}", ""]
    return "\n".join(lines)


# --- command line --------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="C6 recall check (§7)")
    parser.add_argument("--data-root", type=Path, default=None)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("days", help="the six days, checked against §7")
    b = sub.add_parser("bodytest", help="does the mention query match body text?")
    b.add_argument("--day", required=True, help="a window day outside the sample")
    s = sub.add_parser("search", help="M, T, U and T-M for the six days; U's bodies")
    s.add_argument("--day", action="append", default=None)
    for p in (b, s):
        p.add_argument("--query", default=MENTION_QUERY)
        p.add_argument("--allow-uncommitted", action="store_true")
    sub.add_parser("sheet", help="the blind sheet of U and T")
    r = sub.add_parser("report", help="miss share from the filled sheet")
    r.add_argument("--sheet", type=Path, required=True)
    r.add_argument("--out", type=Path, help="Markdown report (counts only)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s",
                        datefmt="%H:%M:%S")
    root = (args.data_root or fen.data_root()).expanduser()

    if args.command == "days":
        for d in sample_days():
            print(d, archive_format(date.fromisoformat(d)))
    elif args.command == "bodytest":
        print(bodytest(root, args.day, args.query, args.allow_uncommitted))
    elif args.command == "search":
        print(json.dumps(search(root, args.query, args.day, args.allow_uncommitted), indent=1))
    elif args.command == "sheet":
        print(sheet(root))
    elif args.command == "report":
        text = report(root, args.sheet)
        print(text)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
