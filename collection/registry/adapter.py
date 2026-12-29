"""From the stored headline collection to registry rows (§2).

Reads the headline index, the run records, the fetch log and the raw responses
in the data folder, and returns the query rows and the candidate records for
Registry.import_index(). It writes nothing.

Any failed check stops the import: every item must come from Reuters in English
(D1), match the raw responses and fall in its meeting's window, and every
window day must have been queried. Some query rows of the run of 28 October
2026 are reconstructed from the run records, and their notes say so.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from build_meetings_windows import WindowRow

DATE_ZONE = "Europe/Berlin"   # D2, D11: days are Frankfurt days
SOURCE_CODE = "NS:RTRS"       # D1
LANGUAGE = "en"               # D1


class AdapterError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        shown = errors[:20] + ([f"... and {len(errors) - 20} more"] if len(errors) > 20 else [])
        super().__init__("the headline collection cannot be imported:\n  " + "\n  ".join(shown))


@dataclass
class Collection:
    queries: list[dict[str, Any]]
    records: list[dict[str, Any]]
    notes: dict[str, Any] = field(default_factory=dict)
    # What went into the import: logged with it, so the registry shows which
    # data and which code produced it (like the retrieval run records, D13).
    inputs: dict[str, Any] = field(default_factory=dict)


def _sha256(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def code_version() -> dict[str, Any]:
    """The git commit of this code, and whether collection/registry/ differs
    from it. None where git cannot tell."""
    import subprocess

    here = Path(__file__).resolve().parent
    out: dict[str, Any] = {"git_commit": None, "registry_code_uncommitted": None}
    try:
        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", str(here), *args], capture_output=True,
                                  text=True, check=True, timeout=10).stdout.strip()
        out["git_commit"] = git("rev-parse", "HEAD")
        out["registry_code_uncommitted"] = bool(git("status", "--porcelain", "--", "."))
    except Exception:
        pass
    return out


def _utc(value: Any) -> datetime:
    """A stored time as an aware UTC datetime. The headline run wrote local
    times with an offset; runs from 01.11.2026 write UTC with Z."""
    if isinstance(value, pd.Timestamp):
        value = value.to_pydatetime()
    if isinstance(value, str):
        value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError(f"time without a time zone: {value!r}")
    return value.astimezone(timezone.utc)


def _text(value: Any) -> Optional[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text or None


def window_days(w: WindowRow) -> list[date]:
    start, end = date.fromisoformat(w.main_start), date.fromisoformat(w.quiet_end)
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _tool_version(run: dict) -> str:
    sha = run.get("script_sha256")
    script = f"fetch_ecb_news.py {sha}" if sha else "fetch_ecb_news.py version not recorded"
    return f"{run['library']} {run['library_version']}; {run['headline_source']}; {script}"


def _raw_items(path: Path) -> list[dict]:
    """Every NewsML item in one stored day response, over all its parts and pages."""
    stored = json.loads(path.read_text(encoding="utf-8"))
    items: list[dict] = []
    for part in stored["requests"]:
        raw = part["response"]
        for page in raw if isinstance(raw, list) else [raw]:
            if page:
                items.extend(page.get("data") or [])
    return items


def _language_tags(item: dict) -> set[str]:
    langs = item.get("newsItem", {}).get("contentMeta", {}).get("language") or []
    return {lang.get("_tag") for lang in langs if isinstance(lang, dict)}


def read_collection(root: Path, windows: list[WindowRow]) -> Collection:
    """The query rows and candidate records of the stored headline collection."""
    retrieval, raw_dir = root / "retrieval", root / "corpus" / "headlines_raw"
    index_path = retrieval / "headlines_index.parquet"
    for path in (index_path, retrieval / "headline_runs.jsonl", raw_dir):
        if not path.exists():
            raise AdapterError([f"{path} not found"])

    index = pd.read_parquet(index_path)
    runs = sorted(_jsonl(retrieval / "headline_runs.jsonl"), key=lambda r: _utc(r["started_at"]))
    logged: dict[str, dict] = {}
    for line in _jsonl(retrieval / "fetch_log.jsonl"):
        if line.get("kind") == "headline_day":
            logged[line["day"]] = line          # the last line per day counts
    errors: list[str] = []

    # --- rows: D1 source, meeting of each day ---------------------------------
    meeting_of_day = {d.isoformat(): w.meeting_id for w in windows for d in window_days(w)}
    bad_source = index[~index["info_source"].fillna("").str.split(";").apply(
        lambda codes: SOURCE_CODE in codes)]
    errors += [f"{r.storyId}: infoSource {r.info_source!r} lacks {SOURCE_CODE} (D1)"
               for r in bad_source.itertuples()]
    wrong = index[index["window_day"].map(meeting_of_day) != index["meeting_date"]]
    errors += [f"{r.storyId}: day {r.window_day} is not in the window of {r.meeting_date}"
               for r in wrong.itertuples()]
    rows_by_day = {day: g for day, g in index.groupby("window_day")}

    # --- one query row per window day -----------------------------------------
    def run_at(t: datetime) -> Optional[dict]:
        return next((r for r in runs if _utc(r["started_at"]) <= t <= _utc(r["finished_at"])), None)

    def last_run_for(meeting: str, day: date) -> Optional[dict]:
        covering = [r for r in runs
                    if any(m == meeting and date.fromisoformat(a) <= day <= date.fromisoformat(b)
                           for m, a, b in r.get("meetings", []))]
        return covering[-1] if covering else None

    queries: list[dict[str, Any]] = []
    reconstructed = Counter()
    for w in windows:
        for day in window_days(w):
            key = day.isoformat()
            rows = rows_by_day.get(key)
            n = 0 if rows is None else len(rows)
            note = None
            if key in logged:
                line = logged[key]
                if line["outcome"] == "failed":
                    errors.append(f"{key}: the last request failed; run headlines again")
                    continue
                if line["rows"] != n:
                    errors.append(f"{key}: fetch log says {line['rows']} rows, the index has {n}")
                t, run = _utc(line["time"]), run_at(_utc(line["time"]))
                reconstructed["from_fetch_log"] += 1
            elif rows is not None:
                times = rows["retrieved_at"].unique()
                if len(times) != 1:
                    errors.append(f"{key}: {len(times)} retrieval times in one day file")
                    continue
                t = _utc(times[0])
                run = run_at(t)
                reconstructed["from_day_file"] += 1
            else:
                run = last_run_for(w.meeting_id, day)
                if run is None:
                    errors.append(f"{key}: no file, no log line and no run that queried it")
                    continue
                t = _utc(run["started_at"])
                note = ("empty day: no day file is kept for an empty day, so the request time "
                        "is unknown; run_at_utc is the start of the last run that queried it")
                reconstructed["empty_day_run_start"] += 1
            if run is None:
                errors.append(f"{key}: retrieved at {t:%Y-%m-%dT%H:%M:%SZ}, outside every recorded run")
                continue
            queries.append({
                "day": key, "target_meeting_id": w.meeting_id, "method": "api",
                "query_text": run["query"], "date_from": key, "date_to": key,
                "date_zone": DATE_ZONE, "run_at_utc": t, "hits": n,
                "tool_version": _tool_version(run), "note": note,
            })

    # --- D1 language, and raw responses against the index ----------------------
    raw_files_read = 0
    for key, rows in rows_by_day.items():
        meeting = meeting_of_day.get(key)
        if meeting is None:
            continue  # already reported above
        path = raw_dir / f"{meeting.replace('-', '')}__{key.replace('-', '')}.json"
        if not path.exists():
            errors.append(f"{key}: raw response {path.name} missing")
            continue
        items = _raw_items(path)
        raw_files_read += 1
        for item in items:
            if LANGUAGE not in _language_tags(item):
                errors.append(f"{item.get('storyId')}: language {_language_tags(item) or 'missing'}, "
                              f"not {LANGUAGE!r} (D1)")
        if Counter(i.get("storyId") for i in items) != Counter(rows["storyId"]):
            errors.append(f"{key}: the raw response and the index hold different story IDs")

    if errors:
        raise AdapterError(errors)

    # --- one record per story ID -------------------------------------------------
    # The API returned 862 story IDs twice, mostly on the same day, and in
    # most of them the two rows differ in their timestamps (by milliseconds,
    # sometimes by minutes; checked 01.11.2026). The registry keeps one row
    # per story ID: the one with the earliest versionCreated, and the query
    # of its day. Placement (D6) does not depend on this choice.
    first_rows = (index.sort_values(["window_day", "version_created", "storyId"])
                  .drop_duplicates("storyId", keep="first"))
    records = []
    for r in first_rows.itertuples():
        records.append({
            "story_id": r.storyId, "chain_id": r.story_base_id,
            "version_label": str(r.item_version), "headline": r.headline,
            "published_at_utc": _utc(r.version_created),
            "first_created": None if pd.isna(r.first_created) else _utc(r.first_created),
            "urgency": int(r.urgency), "subject_codes": _text(r.subject_codes),
            "ric_codes": _text(r.ric_codes), "instance_of": _text(r.instance_of),
            "day": r.window_day,
        })
    days_per_story = index.groupby("storyId")["window_day"].nunique()
    return Collection(queries, records, notes={
        "index_rows": len(index), "story_ids": len(records),
        "story_ids_on_two_days": int((days_per_story > 1).sum()),
        "query_rows": dict(reconstructed), "runs": len(runs),
    }, inputs={
        "headlines_index_sha256": _sha256(index_path),
        "headline_runs_sha256": _sha256(retrieval / "headline_runs.jsonl"),
        "fetch_log_sha256": _sha256(retrieval / "fetch_log.jsonl"),
        "raw_response_files_read": raw_files_read,
        **code_version(),
    })
