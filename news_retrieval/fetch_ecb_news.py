"""
Retrieval stage for the ECB pre-meeting commentary corpus.

Runs on a machine with LSEG Workspace Desktop running. Fetches Reuters News
headlines and story bodies for a fixed window before each Governing Council
meeting and writes them to disk unmodified.

No filtering, screening or deduplication happens here; every judgement on a
document is made later, on the stored files.

Needs: pip install lseg-data pandas pyarrow

Usage (from the news_retrieval folder):
    python3 fetch_ecb_news.py probe
    python3 fetch_ecb_news.py survey --meetings ../collection/meetings_windows.csv
    python3 fetch_ecb_news.py headlines --meetings ../collection/meetings_windows.csv --limit 3
    python3 fetch_ecb_news.py stories --meetings ../collection/meetings_windows.csv --meeting 2025-04-17 --limit 3
    python3 fetch_ecb_news.py manifest

The meetings CSV is collection/meetings_windows.csv: the meeting_id column
plus the window columns (main_start, main_end, quiet_start, quiet_end).

Headlines come from the content layer (news.headlines.Definition), whose raw
NewsML response carries firstCreated, versionCreated, urgency and subject
codes. The unparsed response is stored next to the parsed rows.

Story bodies are stored as returned, one file per story at
corpus/raw/{document_id}.html, in the collection order of D15. Every request
(headline day or story) writes a line to retrieval/fetch_log.jsonl, and every
run record carries this file's SHA-256 and git commit (D13).
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

# CodeBook restricts what a local file may import at module level, so other
# imports are made inside the functions that need them.

log = logging.getLogger("fetch")


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Config:
    # Reuters news query, in the syntax of the Workspace news monitor app.
    query: str = "Topic:ECB AND Language:LEN AND Source:RTRS"

    # Which window to retrieve, from the columns of the meetings file.
    # "full"  : main_start -> quiet_end   (everything before decision day)
    # "main"  : main_start -> main_end    (inter-meeting, pre-quiet)
    # "quiet" : quiet_start -> quiet_end  (the quiet period only)
    window: str = "full"

    # Fallback only, used when the meetings file has no window columns.
    days_before: int = 30

    # Per-day headline cap; a day returning this many rows may be truncated.
    per_day_count: int = 100

    # The data folder (protocol D13): THESIS_DATA, or ~/thesis-data. Licensed
    # material never goes inside the code repository.
    data_root: Path = field(default_factory=lambda: data_root())

    # The meeting ID (decision date).
    meetings_col: str = "meeting_id"

    # Meeting columns copied onto every headline row, for filtering the index.
    carry_columns: tuple[str, ...] = (
        "gold", "role", "decision_day", "main_days", "quiet_days",
    )

    max_retries: int = 3
    backoff_seconds: float = 2.0

    # LSEG allows 5 requests per second, counted across everything connected
    # to the same Workspace. A gap of 0.25 s keeps this script at 4 or fewer.
    min_interval_seconds: float = 0.25

    # Waits after a "429 Too many requests" answer. The per-second and
    # per-minute limits clear within a minute; if the answer is still 429
    # after these waits, the daily limit is reached and the script stops.
    limit_waits: tuple[int, ...] = (10, 60)

    # Longest wait for one answer. On 02.11.2026 Workspace sometimes held a
    # request for 15-17 minutes before dropping it; after this many seconds
    # the attempt counts as failed and is retried like any other.
    request_timeout_seconds: float = 60.0

    # Layout (D13): corpus/ holds what the API returned, never edited;
    # retrieval/ holds what the scripts derive from it, and their logs.
    @property
    def corpus_dir(self) -> Path:
        return self.data_root / "corpus"

    @property
    def retrieval_dir(self) -> Path:
        return self.data_root / "retrieval"

    @property
    def headlines_raw_dir(self) -> Path:
        # The unparsed API responses per day, so nothing needs to be fetched again.
        return self.corpus_dir / "headlines_raw"

    @property
    def headlines_dir(self) -> Path:
        return self.retrieval_dir / "headlines"

    @property
    def raw_dir(self) -> Path:
        # Story bodies as returned, one file per story: {document_id}.html.
        return self.corpus_dir / "raw"

    @property
    def index_path(self) -> Path:
        return self.retrieval_dir / "headlines_index.parquet"

    @property
    def manifest_path(self) -> Path:
        return self.retrieval_dir / "manifest.json"

    @property
    def runs_path(self) -> Path:
        # One line per headlines run: the settings it actually used.
        return self.retrieval_dir / "headline_runs.jsonl"

    @property
    def story_runs_path(self) -> Path:
        # One line per stories run.
        return self.retrieval_dir / "story_runs.jsonl"

    @property
    def poll_searches_dir(self) -> Path:
        # Raw responses of the poll searches, one file per meeting and run.
        return self.corpus_dir / "poll_searches"

    @property
    def poll_bodies_dir(self) -> Path:
        # Poll bodies as returned, by story: {document_id}.html. add-poll
        # copies the chosen one to corpus/polls/{meeting_id}.html (D12).
        return self.corpus_dir / "poll_bodies"

    @property
    def poll_hits_path(self) -> Path:
        return self.retrieval_dir / "poll_hits.csv"

    @property
    def poll_runs_path(self) -> Path:
        return self.retrieval_dir / "poll_runs.jsonl"

    @property
    def fetch_log_path(self) -> Path:
        # One line per request, as it happens (D13).
        return self.retrieval_dir / "fetch_log.jsonl"


def data_root() -> Path:
    """The data folder: $THESIS_DATA, or ~/thesis-data (protocol D13)."""
    import os  # lazy: see the import note at the top of this file

    return Path(os.environ.get("THESIS_DATA") or "~/thesis-data").expanduser()


def require(path: Path, what: str) -> Path:
    """Stop if an expected file or folder is missing (D13)."""
    if not path.exists():
        raise SystemExit(
            f"{what} not found at {path}. The data folder is {data_root()} "
            "(set THESIS_DATA to use another)."
        )
    return path


def utc_now() -> str:
    """The current time as written in every log and record: UTC, with
    milliseconds and Z, e.g. 2026-11-02T08:15:04.123Z. Milliseconds measure
    the time per request; the registry truncates to seconds (§2)."""
    from datetime import timezone  # lazy: see the import note at the top

    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")[:-6] + "Z"


ERROR_CHARS = 300  # an error message is logged up to this length


def short_error(text: str | None) -> str | None:
    """The first line of an error message, at most ERROR_CHARS long (a
    gateway error can carry a whole HTML page)."""
    if text is None:
        return None
    lines = str(text).strip().splitlines()
    return lines[0][:ERROR_CHARS] if lines else ""


def log_request(cfg: Config, kind: str, outcome: str, error: str | None = None,
                **fields) -> None:
    """Append one line to the fetch log (D13), as the request happens.

    kind is headline_day, story or poll; outcome is ok, empty or failed.
    """
    line = {"kind": kind, "time": utc_now(),
            "outcome": outcome, "error": short_error(error), **fields}
    cfg.fetch_log_path.parent.mkdir(parents=True, exist_ok=True)
    with cfg.fetch_log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line) + "\n")


def run_started(path: Path, **fields) -> str:
    """Write a run's record before its first request, so that a run stopped
    part-way still leaves one. Returns the run_id the closing record repeats."""
    import uuid  # lazy: see the import note at the top of this file

    run_id = uuid.uuid4().hex[:12]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"run_id": run_id, "status": "started", "started_at": utc_now(),
                             **fields}) + "\n")
    return run_id


def script_version(path: str | Path | None = None) -> dict:
    """The SHA-256 of this file (or of path) and, if git can tell, its
    commit (D13).

    script_uncommitted is True when the file differs from that commit; the
    SHA-256 then identifies the version that ran, the commit does not.
    """
    import hashlib
    import subprocess  # lazy: see the import note at the top of this file

    here = Path(path or __file__).resolve()
    out = {"script_sha256": hashlib.sha256(here.read_bytes()).hexdigest(),
           "git_commit": None, "script_uncommitted": None}

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(here.parent), *args],
                              capture_output=True, text=True, check=True,
                              timeout=10).stdout.strip()
    try:
        out["git_commit"] = git("rev-parse", "HEAD")
        # Staged or not, any difference from the commit counts.
        out["script_uncommitted"] = bool(git("status", "--porcelain", "--", here.name))
    except Exception as exc:  # no git, not a repository, or blocked
        log.warning("git commit not recorded: %s", exc)
    return out


# --------------------------------------------------------------------------
# CodeBook ships v1 (refinitiv.data), newer environments v2 (lseg.data); the
# news calls are the same.
# --------------------------------------------------------------------------

def load_library():
    """Return (module, name, version) for whichever data library is present."""
    try:
        import lseg.data as lib
        return lib, "lseg-data", getattr(lib, "__version__", "unknown")
    except ImportError:
        pass
    try:
        import refinitiv.data as lib
        return lib, "refinitiv-data", getattr(lib, "__version__", "unknown")
    except ImportError as exc:
        raise SystemExit(
            "Neither lseg.data nor refinitiv.data is available. Inside "
            "CodeBook one of them is preinstalled; outside it, run "
            "`pip install lseg-data`."
        ) from exc


SESSION_HELP = (
    "  In CodeBook: the session should open with no configuration; "
    "if it fails, restart the kernel.\n"
    "  Outside CodeBook: LSEG Workspace must be running and signed "
    "in on this machine."
)


def open_session():
    lib, name, version = load_library()
    log.info("Using %s %s", name, version)
    try:
        session = lib.open_session()
    except Exception as exc:
        raise SystemExit(
            f"Could not open a data session.\n{SESSION_HELP}\n  {exc}"
        ) from exc
    # The library may only print a failed connection and return a closed
    # session: stop here.
    state = getattr(session, "open_state", None)
    if state is not None and getattr(state, "value", str(state)) != "Opened":
        raise SystemExit(
            f"Could not open a data session (state: {state}).\n{SESSION_HELP}"
        )
    return lib


def close_session(lib) -> None:
    try:
        lib.close_session()
    except Exception:
        pass


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

STORY_ID_CANDIDATES = ("storyId", "story_id", "storyID", "id")


def find_story_id_column(df: pd.DataFrame) -> str:
    """The story ID column; its name differs between library versions.
    Stops if none is found."""
    for name in STORY_ID_CANDIDATES:
        if name in df.columns:
            return name
    lowered = {c.lower(): c for c in df.columns}
    for name in STORY_ID_CANDIDATES:
        if name.lower() in lowered:
            return lowered[name.lower()]
    raise KeyError(
        f"No story id column found. Columns present: {list(df.columns)}. "
        "Add the correct name to STORY_ID_CANDIDATES."
    )


WINDOW_BOUNDS = {
    "full": ("main_start", "quiet_end"),
    "main": ("main_start", "main_end"),
    "quiet": ("quiet_start", "quiet_end"),
}


def day_range(start: date, end: date):
    """Yield each day from start to end inclusive, oldest first."""
    if end < start:
        raise ValueError(f"window end {end} precedes start {start}")
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


DAY_BOUNDARIES = "Frankfurt midnight (Europe/Berlin), requested in UTC"


def frankfurt_day_utc(day: date) -> tuple[datetime, datetime]:
    """First and last second of a Frankfurt calendar day, in UTC.

    The API reads request times and returns timestamps in UTC (checked on
    2026-10-28 against the ECB decision of 23 July 2026). A Frankfurt day
    starts at 23:00 UTC (winter) or 22:00 UTC (summer) the evening before.
    The end is the last second before the next Frankfurt midnight; the API
    includes the whole of that second.
    """
    from datetime import timezone
    from zoneinfo import ZoneInfo  # lazy: see the import note at the top

    tz = ZoneInfo("Europe/Berlin")
    start = datetime(day.year, day.month, day.day, tzinfo=tz)
    nxt = day + timedelta(days=1)
    end = datetime(nxt.year, nxt.month, nxt.day, tzinfo=tz) - timedelta(seconds=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _api_time(dt: datetime) -> str:
    """UTC datetime as the API expects it: no offset."""
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _as_date(value) -> date:
    parsed = pd.to_datetime(value, errors="coerce", utc=False)
    if pd.isna(parsed):
        raise ValueError(f"unparseable date: {value!r}")
    return parsed.date()


def load_meetings(path: str | Path, cfg: Config) -> pd.DataFrame:
    """The meetings file with each row's window: meeting_id, window_start
    and window_end as dates, and any carry_columns present."""
    df = pd.read_csv(path)

    if cfg.meetings_col not in df.columns:
        raise SystemExit(
            f"Column '{cfg.meetings_col}' not in {path}. "
            f"Found: {list(df.columns)}"
        )

    start_col, end_col = WINDOW_BOUNDS[cfg.window]
    has_bounds = start_col in df.columns and end_col in df.columns

    rows = []
    for _, row in df.iterrows():
        try:
            meeting = _as_date(row[cfg.meetings_col])
        except ValueError as exc:
            log.warning("Skipping row with %s", exc)
            continue

        if has_bounds:
            try:
                start, end = _as_date(row[start_col]), _as_date(row[end_col])
            except ValueError as exc:
                log.warning("Skipping meeting %s: %s", meeting, exc)
                continue
        else:
            # No window columns: fall back to a fixed offset ending the day
            # before the decision.
            start = meeting - timedelta(days=cfg.days_before)
            end = meeting - timedelta(days=1)

        record = {
            "meeting_id": meeting.isoformat(),
            "window_start": start,
            "window_end": end,
        }
        for col in cfg.carry_columns:
            if col in df.columns:
                record[col] = row[col]
        rows.append(record)

    if not rows:
        raise SystemExit(f"No usable meeting rows parsed from {path}.")

    out = pd.DataFrame(rows).sort_values("meeting_id").reset_index(drop=True)
    total_days = int((out["window_end"] - out["window_start"]).apply(
        lambda d: d.days + 1
    ).sum())

    if has_bounds:
        log.info(
            "Loaded %d meetings using '%s' window (%s -> %s), %d days total",
            len(out), cfg.window, start_col, end_col, total_days,
        )
    else:
        log.warning(
            "Meetings file has no '%s'/'%s' columns; falling back to a fixed "
            "%d-day window. %d days total.",
            start_col, end_col, cfg.days_before, total_days,
        )
    return out


_last_request = 0.0  # time.monotonic() of the last request sent


def call_with_timeout(fn, timeout: float, *args, **kwargs):
    """fn(*args, **kwargs), or TimeoutError if it gives no answer within
    timeout seconds. The call runs in a daemon thread; one that never
    returns is left behind and does not keep the script alive."""
    import threading  # lazy: see the import note at the top of this file

    result: dict = {}

    def run():
        try:
            result["value"] = fn(*args, **kwargs)
        except BaseException as exc:  # handed to the caller below
            result["error"] = exc

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        raise TimeoutError(f"no answer within {timeout:g} s")
    if "error" in result:
        raise result["error"]
    return result["value"]


def with_retries(fn, *args, what: str, cfg: Config, on_error=None, **kwargs):
    """Send one request within LSEG's limits. Returns None on failure.

    Requests are min_interval_seconds apart. A failure is retried with linear
    backoff; a 429 is waited out separately. Stops the script if the session
    is closed or the daily limit is reached. on_error, if given, gets each
    exception before any retry or stop, for the log.
    """
    global _last_request
    attempt = limited = 0
    while True:
        gap = cfg.min_interval_seconds - (time.monotonic() - _last_request)
        if gap > 0:
            time.sleep(gap)
        _last_request = time.monotonic()
        try:
            return call_with_timeout(fn, cfg.request_timeout_seconds, *args, **kwargs)
        except Exception as exc:  # the library raises a wide range of types
            if on_error is not None:
                on_error(exc)
            message = str(exc).lower()
            if "session is not opened" in message:
                # The connection is gone: every further request would fail.
                raise SystemExit(
                    f"{what}: the data session is closed ({exc}).\n{SESSION_HELP}\n"
                    "  Run the command again; finished days and stories are kept."
                ) from exc

            if "429" in message or "too many requests" in message:
                if limited == len(cfg.limit_waits):
                    raise SystemExit(
                        f"{what}: LSEG still answers 'Too many requests' after "
                        f"waiting {sum(cfg.limit_waits)} s, so the daily limit "
                        "(10,000 requests or 5 GB, shared by everything on this "
                        "Workspace) is most likely reached.\n"
                        "  Run the command again tomorrow; finished days and "
                        "stories are kept."
                    ) from exc
                wait = cfg.limit_waits[limited]
                limited += 1
                log.warning("%s: LSEG rate limit (429). Waiting %d s", what, wait)
                time.sleep(wait)
                continue

            attempt += 1
            if attempt == cfg.max_retries:
                log.error("%s failed permanently: %s", what, exc)
                return None
            wait = cfg.backoff_seconds * attempt
            log.warning(
                "%s failed (%d/%d): %s. Retrying in %.1fs",
                what, attempt, cfg.max_retries, exc, wait,
            )
            time.sleep(wait)


# --------------------------------------------------------------------------
# Content layer: headlines with their NewsML metadata
# --------------------------------------------------------------------------

def news_content_module():
    """The content-layer news module of whichever library is present.

    No fallback to lib.news.get_headlines: it has no firstCreated, which D6
    needs.
    """
    try:
        from lseg.data.content import news
        return news
    except ImportError:
        pass
    try:
        from refinitiv.data.content import news
        return news
    except ImportError as exc:
        raise SystemExit(
            "The content-layer news module (lseg.data.content.news) is not "
            "available, so firstCreated cannot be retrieved. Install or update "
            "lseg-data; the script does not fall back to the plain headline call."
        ) from exc


def _first(seq, default=None):
    return seq[0] if isinstance(seq, list) and seq else default


def _dig(node, *keys, default=None):
    for key in keys:
        if isinstance(node, dict) and key in node:
            node = node[key]
        else:
            return default
    return node


def extract_newsml_fields(items: list) -> pd.DataFrame:
    """One row per NewsML item, with the fields the protocol needs.

    first_created is D6's first_published_at_utc; story_base_id and
    version_suffix group versions (D6). Times are parsed as UTC; the raw
    response keeps the original strings.
    """
    rows = []
    for item in items:
        ni = item.get("newsItem", {}) if isinstance(item, dict) else {}
        story_id = item.get("storyId", "") if isinstance(item, dict) else ""
        subjects = [
            s.get("_qcode")
            for s in _dig(ni, "contentMeta", "subject", default=[]) or []
            if isinstance(s, dict) and s.get("_qcode")
        ]
        # The part after the last colon is the version number; the rest
        # identifies the story across its versions.
        base_id, _, version_suffix = story_id.rpartition(":")
        rows.append(
            {
                "storyId": story_id,
                "story_base_id": base_id or story_id,
                "version_suffix": version_suffix,
                "item_version": ni.get("_version"),
                "headline": _dig(
                    _first(_dig(ni, "itemMeta", "title", default=[]), {}),
                    "$", default="",
                ),
                "first_created": _dig(ni, "itemMeta", "firstCreated", "$"),
                "version_created": _dig(ni, "itemMeta", "versionCreated", "$"),
                "urgency": _dig(ni, "contentMeta", "urgency", "$"),
                "subject_codes": ";".join(subjects),
                "subject_count": len(subjects),
                # R: entries are RICs; company tickers usually mean a company
                # or supervision story.
                "ric_codes": ";".join(s for s in subjects if s.startswith("R:")),
                "info_source": ";".join(
                    s.get("_qcode", "")
                    for s in _dig(ni, "contentMeta", "infoSource", default=[]) or []
                    if isinstance(s, dict)
                ),
                # Not used as a chain ID: unrelated stories share these codes
                # and the field is often absent.
                "instance_of": ";".join(
                    i.get("_qcode", "")
                    for i in _dig(ni, "itemMeta", "instanceOf", default=[]) or []
                    if isinstance(i, dict)
                ),
            }
        )
    df = pd.DataFrame(rows)
    for col in ("first_created", "version_created"):
        if col in df:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    return df


def _response_items(raw) -> list | None:
    """The NewsML items of a raw response, or None if its shape is unknown.

    The library returns one page as a dict ({"data": [...], "meta": ...}),
    or, when it pages through the results itself, a list of such dicts; a
    page past the last result is an empty dict (seen 2026-10-28).
    """
    pages = raw if isinstance(raw, list) else [raw]
    items: list = []
    for page in pages:
        if not isinstance(page, dict):
            return None
        if not page:
            continue  # empty page after the last result
        data = page.get("data")
        if not isinstance(data, list):
            return None
        items.extend(data)
    return items


MIN_SLICE = timedelta(minutes=1)  # smallest range split_fetch() will split


def split_fetch(news, cfg: Config, start: datetime, end: datetime, what: str,
                errors: list[str] | None = None):
    """All headlines from start to end (UTC, both seconds included).

    One call returns at most 100 rows, whatever count is asked for (checked
    2026-10-28). When a call returns cfg.per_day_count rows, the range is
    split in two halves and each is fetched again, until every part is under
    the cap.

    Returns (frame, responses, calls, truncated). frame is None if any part
    failed. responses lists the raw response of every part whose rows are in
    the frame, as {"start", "end", "response"}. truncated is True if a part
    of MIN_SLICE or less still hit the cap. The text of every failed
    attempt is appended to errors, if given, for the fetch log.
    """
    def note(exc):
        if errors is not None:
            errors.append(short_error(exc))

    def call():
        return news.headlines.Definition(
            cfg.query,
            date_from=_api_time(start),
            date_to=_api_time(end),
            count=cfg.per_day_count,
        ).get_data()

    resp = with_retries(call, what=what, cfg=cfg, on_error=note)
    if resp is None:
        return None, [], 1, False
    raw = getattr(resp.data, "raw", None)
    items = _response_items(raw)
    if items is None:
        # Unknown shape (no news is an empty list): counted as a failure.
        log.error("%s: unexpected response shape (%s); not saved",
                  what, type(raw).__name__)
        note(f"unexpected response shape ({type(raw).__name__})")
        return None, [], 1, False
    part = [{"start": _api_time(start), "end": _api_time(end), "response": raw}]

    if len(items) < cfg.per_day_count:
        return extract_newsml_fields(items), part, 1, False
    if end - start <= MIN_SLICE:
        log.warning("%s: %s to %s still hits the %d-row cap; rows may be missing",
                    what, _api_time(start), _api_time(end), cfg.per_day_count)
        return extract_newsml_fields(items), part, 1, True

    mid = (start + (end - start) / 2).replace(microsecond=0)
    left, r_left, n_left, t_left = split_fetch(
        news, cfg, start, mid - timedelta(seconds=1), what, errors)
    right, r_right, n_right, t_right = split_fetch(news, cfg, mid, end, what, errors)
    calls = 1 + n_left + n_right
    if left is None or right is None:
        return None, [], calls, False
    # No deduplication: the halves do not overlap, and a story ID the API
    # returns several times (versions) is kept as returned.
    parts = [p for p in (left, right) if len(p)]
    combined = pd.concat(parts, ignore_index=True) if parts else left
    if len(combined):
        combined = combined.sort_values("version_created", ascending=False,
                                        ignore_index=True)
    return combined, r_left + r_right, calls, t_left or t_right


# --------------------------------------------------------------------------
# probe
# --------------------------------------------------------------------------

def probe(cfg: Config) -> pd.DataFrame:
    """Query single days at earlier and earlier dates to find how far back
    the archive reaches (documented: 15 months; entitlements differ).
    """
    lib = open_session()
    today = date.today()
    rows = []

    for months in (1, 6, 12, 15, 18, 24, 36, 48, 60):
        day = today - timedelta(days=int(months * 30.44))
        df = with_retries(
            lib.news.get_headlines,
            query=cfg.query,
            start=f"{day.isoformat()}T00:00:00",
            end=f"{day.isoformat()}T23:59:59",
            count=10,
            what=f"probe {day}",
            cfg=cfg,
        )
        rows.append(
            {
                "probe_date": day.isoformat(),
                "months_back": months,
                "rows": 0 if df is None else len(df),
                "error": df is None,
            }
        )

    close_session(lib)
    result = pd.DataFrame(rows)
    print(result.to_string(index=False))
    print(
        "\nThe point where rows drop to zero is the archive floor. Zero "
        "everywhere means the query returns nothing: check it in the "
        "Workspace news app first.\n"
    )
    return result


# --------------------------------------------------------------------------
# survey
# --------------------------------------------------------------------------

def survey(cfg: Config, meetings_csv: str | Path, sample: int = 24) -> pd.DataFrame:
    """Estimate the corpus size from days spread evenly across the study
    period (about 1,500 query days in all, one call per story body).
    """
    meetings = load_meetings(meetings_csv, cfg)
    days = [
        day
        for _, row in meetings.iterrows()
        for day in day_range(row["window_start"], row["window_end"])
    ]
    if sample >= len(days):
        picked = days
    else:
        # Even spacing: covers the whole period, same days on every run.
        step = len(days) / sample
        picked = [days[int(i * step)] for i in range(sample)]

    log.info("Sampling %d of %d query-days", len(picked), len(days))
    lib = open_session()
    news = news_content_module()
    rows = []
    try:
        for day in picked:
            start, end = frankfurt_day_utc(day)
            df, _, calls, truncated = split_fetch(news, cfg, start, end, f"survey {day}")
            rows.append(
                {
                    "day": day.isoformat(),
                    "year": day.year,
                    "weekday": day.strftime("%a"),
                    "rows": 0 if df is None else len(df),
                    "calls": calls,
                    "failed": df is None,
                    "truncated": truncated,
                }
            )
    finally:
        close_session(lib)

    result = pd.DataFrame(rows)
    print("\n" + result.to_string(index=False))

    ok = result[~result["failed"]]  # failed days would count as 0 rows
    mean = ok["rows"].mean()
    print(f"\nSampled days          : {len(result)}")
    print(f"Mean rows per day     : {mean:.1f}")
    print(f"Median rows per day   : {ok['rows'].median():.1f}")
    print(f"Max rows per day      : {ok['rows'].max()}")
    print(f"Days split (over {cfg.per_day_count} rows): {int((result['calls'] > 1).sum())}")
    print(f"Days failed           : {int(result['failed'].sum())}")
    print(f"\nProjected '{cfg.window}' corpus: {len(days)} days "
          f"x {mean:.1f} = ~{int(mean * len(days)):,} headline rows")
    print("(before deduplication and relevance screening)")

    print("\nBy year:")
    print(ok.groupby("year")["rows"].agg(["count", "mean", "max"]).to_string())

    if result["truncated"].any():
        print(
            "\nWARNING: some days still hit the row cap within a single "
            f"{MIN_SLICE} slice, so they may be missing rows."
        )
    if result["failed"].any():
        print("\nWARNING: some sampled days failed; the estimate leaves them out.")
    return result


# --------------------------------------------------------------------------
# headlines
# --------------------------------------------------------------------------

def fetch_headlines(cfg: Config, meetings_csv: str | Path, limit: int = 0) -> None:
    """Fetch headlines day by day and cache each non-empty day. Empty days
    and days not yet over are fetched again by a later run.
    """
    import hashlib  # lazy: see the import note at the top of this file

    started_at = utc_now()
    lib = open_session()
    news = news_content_module()
    meetings = load_meetings(meetings_csv, cfg)
    if limit:
        meetings = meetings.tail(limit)
        log.info("Limited to the %d most recent meetings", limit)

    cfg.headlines_dir.mkdir(parents=True, exist_ok=True)
    columns_logged = False
    fetched = cached = empty = not_over = split = 0
    failed_days: list[str] = []
    truncated_days: list[str] = []
    now = datetime.now().astimezone()

    for _, meeting_row in meetings.iterrows():
        meeting = meeting_row["meeting_id"]
        stamp = meeting.replace("-", "")
        for day in day_range(
            meeting_row["window_start"], meeting_row["window_end"]
        ):
            start, end = frankfurt_day_utc(day)
            if end >= now:
                not_over += 1
                continue
            path = cfg.headlines_dir / f"{stamp}__{day:%Y%m%d}.parquet"
            if path.exists():
                cached += 1
                continue

            errors: list[str] = []
            df, responses, calls, truncated = split_fetch(
                news, cfg, start, end, f"headlines {day}", errors)
            log_request(
                cfg, "headline_day",
                "failed" if df is None else "ok" if len(df) else "empty",
                error="; ".join(errors) or None,
                meeting_id=meeting, day=day.isoformat(),
                rows=None if df is None else len(df), calls=calls,
                truncated=truncated,
            )
            if df is None:
                # Not saved, so the next run tries the whole day again.
                failed_days.append(day.isoformat())
                continue

            if len(df) == 0:
                empty += 1
                continue

            if not columns_logged:
                log.info("Headline columns: %s", list(df.columns))
                columns_logged = True
            if calls > 1:
                split += 1
                log.info("%s: %d rows, fetched in %d calls", day, len(df), calls)
            if truncated:
                truncated_days.append(day.isoformat())

            df = df.copy()
            df["meeting_date"] = meeting
            df["window_day"] = day.isoformat()
            df["window_kind"] = cfg.window
            df["retrieved_at"] = utc_now()
            for col in cfg.carry_columns:
                if col in meeting_row.index:
                    df[col] = meeting_row[col]

            # Raw responses first: the parquet file marks the day as done.
            cfg.headlines_raw_dir.mkdir(parents=True, exist_ok=True)
            (cfg.headlines_raw_dir / f"{stamp}__{day:%Y%m%d}.json").write_text(
                json.dumps({
                    "query": cfg.query,
                    "meeting_id": meeting,
                    "window_day": day.isoformat(),
                    "day_start_utc": _api_time(start),
                    "day_end_utc": _api_time(end),
                    "requests": responses,
                }),
                encoding="utf-8",
            )
            df.to_parquet(path, index=False)
            fetched += 1

    log.info("Headlines: fetched=%d cached=%d empty=%d not_over=%d failed=%d "
             "split=%d truncated=%d", fetched, cached, empty, not_over,
             len(failed_days), split, len(truncated_days))
    if not_over:
        log.warning("%d days are not over yet and were skipped.", not_over)
    if failed_days:
        log.error("%d days failed and were not saved: %s. Run headlines again "
                  "to retry them.", len(failed_days), ", ".join(failed_days))
    if truncated_days:
        log.error("%d days may be missing rows even after splitting: %s",
                  len(truncated_days), ", ".join(truncated_days))

    # The settings this run used; write_manifest() reads them.
    start_col, end_col = WINDOW_BOUNDS[cfg.window]
    header = pd.read_csv(meetings_csv, nrows=0).columns
    has_bounds = start_col in header and end_col in header
    _, lib_name, lib_version = load_library()
    csv_bytes = Path(meetings_csv).read_bytes()
    run = {
        "started_at": started_at,
        "finished_at": utc_now(),
        "library": lib_name,
        "library_version": lib_version,
        **script_version(),
        "headline_source": "content layer: news.headlines.Definition, raw NewsML stored",
        "query": cfg.query,
        # The name only: a full path holds this computer's user name.
        "meetings_csv": Path(meetings_csv).name,
        "meetings_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
        "meetings_csv_bytes": len(csv_bytes),
        "meetings_col": cfg.meetings_col,
        "limit": limit,
        "window": cfg.window,
        "window_bounds": (f"{start_col} -> {end_col}" if has_bounds
                          else f"fixed {cfg.days_before} days before"),
        "day_boundaries": DAY_BOUNDARIES,
        "per_day_count": cfg.per_day_count,
        "meetings": [
            [r["meeting_id"], r["window_start"].isoformat(), r["window_end"].isoformat()]
            for _, r in meetings.iterrows()
        ],
        "days_fetched": fetched,
        "days_cached": cached,
        "days_empty": empty,
        "days_not_over": not_over,
        "days_split": split,
        "failed_days": failed_days,
        "truncated_days": truncated_days,
        "raw_responses_stored": len(list(cfg.headlines_raw_dir.glob("*.json"))),
    }
    cfg.runs_path.parent.mkdir(parents=True, exist_ok=True)
    with cfg.runs_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(run) + "\n")

    build_index(cfg)
    close_session(lib)


def build_index(cfg: Config) -> pd.DataFrame:
    """Consolidate per-day headline files into a single index."""
    frames = []
    for path in sorted(cfg.headlines_dir.glob("*.parquet")):
        try:
            df = pd.read_parquet(path)
        except Exception as exc:
            log.warning("Unreadable file %s: %s", path.name, exc)
            continue
        if len(df):
            frames.append(df)

    if not frames:
        log.warning("No headline rows found; nothing to index.")
        return pd.DataFrame()

    index = pd.concat(frames, ignore_index=True)
    cfg.index_path.parent.mkdir(parents=True, exist_ok=True)
    index.to_parquet(cfg.index_path, index=False)
    id_col = find_story_id_column(index)
    log.info(
        "Index: %d rows, %d unique stories, %d meetings",
        len(index), index[id_col].nunique(), index["meeting_date"].nunique(),
    )
    return index


# --------------------------------------------------------------------------
# stories
# --------------------------------------------------------------------------

FIRST_MEETINGS = ("2025-04-17", "2024-06-06")   # D15 step 1
ORDER_SEED = 23                                 # D15 step 4


def collection_order(meetings: pd.DataFrame) -> list[str]:
    """The meetings in the text collection order of D15.

    First the day-1 pilot and 2024-06-06, then the gold meetings, then the
    prompt-pilot meetings, then the rest in the order
    random.Random(23).sample(sorted(rest), len(rest)).
    """
    import random  # lazy: see the import note at the top of this file

    for col in ("gold", "role"):
        if col not in meetings.columns:
            raise SystemExit(f"The meetings file has no '{col}' column, which "
                             "the collection order (D15) needs.")
    ids = meetings["meeting_id"].tolist()
    first = [m for m in FIRST_MEETINGS if m in ids]
    gold = sorted(m for m, g in zip(ids, meetings["gold"])
                  if str(g).lower() == "true" and m not in first)
    pilots = sorted(m for m, r in zip(ids, meetings["role"].fillna(""))
                    if "prompt_pilot" in str(r).split(";") and m not in first + gold)
    head = first + gold + pilots
    rest = sorted(m for m in ids if m not in head)
    return head + random.Random(ORDER_SEED).sample(rest, len(rest))


def document_id_for(story_id: str) -> str:
    """The file name of a body: doc_ plus ten hex characters (D13).

    Restated from collection/registry/schema.py, which must not depend on
    this folder; a test checks that the two agree.
    """
    import hashlib  # lazy: see the import note at the top of this file

    return "doc_" + hashlib.sha256(story_id.encode("utf-8")).hexdigest()[:10]


def last_story_outcomes(cfg: Config) -> dict[str, str]:
    """The last outcome in the fetch log for every story requested."""
    last: dict[str, str] = {}
    if not cfg.fetch_log_path.exists():
        return last
    for n, line in enumerate(cfg.fetch_log_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            # A line cut off by a crash: the story is requested again.
            log.warning("Unreadable line %d in %s", n, cfg.fetch_log_path.name)
            continue
        if entry.get("kind") == "story":
            last[entry["story_id"]] = entry["outcome"]
    return last


def _outcome(data: bytes) -> str:
    # "empty": the request succeeded with no body. Whether a body has usable
    # text is for the registry (D20).
    return "ok" if data.strip() else "empty"


# LSEG's answer for a story its archive does not hold: logged "not_found",
# not "failed". A later run asks again; if still missing, it is a candidate
# for E7 (D4, D13).
def is_story_not_found(error: str) -> bool:
    import re  # lazy: see the import note at the top of this file

    return bool(re.search(r"\b404\b.*story not found", error, re.IGNORECASE))


def fetch_story(lib, cfg: Config, story_id: str, folder: Path | None = None,
                kind: str = "story", **extra) -> str:
    """Request one body, store it, and log every attempt. Returns the outcome.

    The body is stored as returned, in UTF-8, at {folder}/{document_id}.html
    (default corpus/raw/). If a file is already there and the new response
    differs, the stored body is kept and the difference is logged (D13).
    kind and extra go into every fetch log line (a poll body: kind "poll").
    """
    import hashlib
    import os  # lazy: see the import note at the top of this file

    folder = folder or cfg.raw_dir
    document_id = document_id_for(story_id)
    attempts = 0
    last_not_found = False

    def on_error(exc):
        nonlocal attempts, last_not_found
        attempts += 1
        last_not_found = is_story_not_found(str(exc))
        log_request(cfg, kind, "not_found" if last_not_found else "failed",
                    error=str(exc), story_id=story_id, document_id=document_id,
                    attempt=attempts, **extra)

    # In a tuple, so a body of None is not taken for a failure.
    result = with_retries(lambda: (lib.news.get_story(story_id),),
                          what=f"story {story_id}", cfg=cfg, on_error=on_error)
    if result is None:
        # Each attempt is already in the fetch log.
        return "not_found" if last_not_found else "failed"

    body = "" if result[0] is None else str(result[0])
    data = body.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    fields = {"story_id": story_id, "document_id": document_id,
              "attempt": attempts + 1, "bytes": len(data), "sha256": sha, **extra}

    path = folder / f"{document_id}.html"
    outcome = _outcome(data)
    if path.exists():
        stored = path.read_bytes()
        stored_sha = hashlib.sha256(stored).hexdigest()
        if stored_sha != sha:
            # Keep-first: the stored file stays; the outcome describes it.
            log.warning("%s: the new response differs from the stored body; "
                        "the stored body is kept", story_id)
            fields.update(kept_first=True, stored_sha256=stored_sha,
                          stored_bytes=len(stored))
            outcome = _outcome(stored)
    else:
        # Temporary name, then renamed: a stopped run leaves no partial body.
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / f".{document_id}.part"
        part.write_bytes(data)
        os.replace(part, path)

    log_request(cfg, kind, outcome, **fields)
    return outcome


def committed_version(allow_uncommitted: bool) -> dict:
    """script_version(), refusing a corpus run from uncommitted code unless
    overridden."""
    version = script_version()
    if version["script_uncommitted"] is not False:
        reason = ("differs from the commit" if version["script_uncommitted"]
                  else "cannot be compared with a git commit")
        if not allow_uncommitted:
            raise SystemExit(
                f"fetch_ecb_news.py {reason}, so the run record could not cite "
                "the code that ran. Commit it first, or pass --allow-uncommitted "
                "(recorded in the run record)."
            )
        log.warning("fetch_ecb_news.py %s; running anyway (--allow-uncommitted)", reason)
    return version


def fetch_stories(cfg: Config, meetings_csv: str | Path,
                  only: list[str] | None = None, limit: int = 0,
                  allow_uncommitted: bool = False) -> None:
    """Fetch the body of every story in the headline index, in D15 order.

    A story is done when its body is stored and its last outcome in the
    fetch log is ok or empty; done stories are not requested again. A story
    whose request failed is requested once more in a second pass at the
    end; if that fails too, it stays failed and the next run tries again.

    Refused if this file differs from its git commit, or git cannot tell;
    allow_uncommitted overrides this, and the override is recorded.
    """
    import hashlib  # lazy: see the import note at the top of this file

    version = committed_version(allow_uncommitted)

    started_at = utc_now()
    index = pd.read_parquet(require(cfg.index_path, "headlines index"))
    id_col = find_story_id_column(index)
    order = collection_order(load_meetings(meetings_csv, cfg))
    if only:
        unknown = sorted(set(only) - set(order))
        if unknown:
            raise SystemExit(f"Not in the meetings file: {', '.join(unknown)}")
        order = [m for m in order if m in only]

    last = last_story_outcomes(cfg)

    def done(story_id: str) -> bool:
        return (last.get(story_id) in ("ok", "empty")
                and (cfg.raw_dir / f"{document_id_for(story_id)}.html").exists())

    in_scope = 0
    todo: list[str] = []
    for meeting in order:
        # Sorted, so a run is repeatable; the index can hold an ID twice.
        ids = sorted(index.loc[index["meeting_date"] == meeting, id_col]
                     .dropna().astype(str).unique())
        in_scope += len(ids)
        todo += [s for s in ids if not done(s)]
    already = in_scope - len(todo)
    if limit:
        todo = todo[:limit]
    log.info("Stories: %d in scope, %d already stored, %d to fetch",
             in_scope, already, len(todo))
    if not todo:
        return

    counts = {"ok": 0, "empty": 0, "failed": 0, "not_found": 0}
    failed: list[str] = []
    not_found: list[str] = []
    finished = False
    run_id = run_started(cfg.story_runs_path, stage="stories", stories_to_fetch=len(todo),
                         **version)
    lib = open_session()
    _, lib_name, lib_version = load_library()
    try:
        for n, story_id in enumerate(todo, start=1):
            outcome = fetch_story(lib, cfg, story_id)
            counts[outcome] += 1
            if outcome == "failed":
                failed.append(story_id)
            elif outcome == "not_found":
                # An answer, not an error: no second pass in this run; a
                # later run asks again (D13).
                not_found.append(story_id)
            if n % 100 == 0:
                log.info("%d/%d requested (%d failed so far)", n, len(todo), len(failed))

        if failed:
            log.info("Second pass over %d failed stories", len(failed))
            first_pass, failed = failed, []
            for story_id in first_pass:
                outcome = fetch_story(lib, cfg, story_id)
                if outcome == "failed":
                    failed.append(story_id)
                else:
                    counts["failed"] -= 1
                    counts[outcome] += 1
                    if outcome == "not_found":
                        not_found.append(story_id)
        finished = True
    finally:
        # Also when stopped (closed session, daily limit, Ctrl-C).
        csv_bytes = Path(meetings_csv).read_bytes()
        run = {
            "run_id": run_id,
            "status": "completed" if finished else "stopped",
            "started_at": started_at,
            "finished_at": utc_now(),
            "completed": finished,
            "library": lib_name,
            "library_version": lib_version,
            **version,
            "uncommitted_override": (allow_uncommitted
                                     and version["script_uncommitted"] is not False),
            "meetings_csv": Path(meetings_csv).name,
            "meetings_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
            "meetings": order,
            "limit": limit,
            "stories_in_scope": in_scope,
            "stories_already_stored": already,
            "stories_to_fetch": len(todo),
            "outcomes": counts,
            "still_failed": failed,
            "not_found": not_found,
        }
        cfg.story_runs_path.parent.mkdir(parents=True, exist_ok=True)
        with cfg.story_runs_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(run) + "\n")
        close_session(lib)

    log.info("Stories: ok=%d empty=%d failed=%d not_found=%d", counts["ok"], counts["empty"],
             counts["failed"], counts["not_found"])
    if not_found:
        log.warning("%d stories are not in LSEG's archive (404, story not found); a later "
                    "run asks again, and any still missing are candidates for E7 (D4).",
                    len(not_found))
    if failed:
        log.error("%d stories failed twice and are not stored; run stories "
                  "again to retry them.", len(failed))


# --------------------------------------------------------------------------
# polls (D12)
# --------------------------------------------------------------------------

# The Reuters poll topic named in D12. The exact query syntax is confirmed by
# C8 on the first meeting before the other meetings are searched; --query
# replaces it, and the query used is in every log line and run record.
POLL_QUERY = "Topic:ECB/PDF AND Language:LEN AND Source:RTRS"
SOURCE_CODE = "NS:RTRS"
LANGUAGE = "en"


def d1_failures(items: list) -> list[str]:
    """Items that do not list NS:RTRS as a source or do not carry the
    language en (D1). With the query's filters, any failure means the query
    or the API misbehaved, so the caller stops."""
    bad = []
    for item in items:
        ni = item.get("newsItem", {}) if isinstance(item, dict) else {}
        sources = {s.get("_qcode") for s in _dig(ni, "contentMeta", "infoSource", default=[]) or []
                   if isinstance(s, dict)}
        langs = {l.get("_tag") for l in _dig(ni, "contentMeta", "language", default=[]) or []
                 if isinstance(l, dict)}
        if SOURCE_CODE not in sources or LANGUAGE not in langs:
            bad.append(f"{item.get('storyId')}: source {sorted(filter(None, sources))}, "
                       f"language {sorted(filter(None, langs))}")
    return bad


def default_poll_pick(hits: pd.DataFrame) -> str | None:
    """The latest story (urgency 3) among a meeting's poll hits, or None.
    D12: the latest poll published between the main window's start and the
    day before the decision; the search covers exactly that range. Alerts
    (urgency 1) are headlines, not the poll's text."""
    stories = hits[pd.to_numeric(hits["urgency"], errors="coerce") == 3]
    if stories.empty:
        return None
    return str(stories.sort_values(["version_created", "storyId"]).iloc[-1]["storyId"])


def fetch_polls(cfg: Config, meetings_csv: str | Path, only: list[str] | None = None,
                query: str = POLL_QUERY, picks: dict[str, str] | None = None,
                search_only: bool = False, allow_uncommitted: bool = False) -> None:
    """Search each meeting's window for the Reuters poll and store its body.

    Per meeting: one search over main_start to the day before the decision
    (split as needed under the 100-row cap), its raw response stored in
    corpus/poll_searches/, every item checked against D1, every hit listed
    in retrieval/poll_hits.csv, and the body of the chosen poll stored as
    returned in corpus/poll_bodies/{document_id}.html. The choice is the
    latest story in the window unless --pick names another; the figures are
    read by hand and recorded with registry_cli.py add-poll (D12, C8).
    """
    import dataclasses
    import hashlib  # lazy: see the import note at the top of this file

    version = committed_version(allow_uncommitted)
    started_at = utc_now()
    picks = picks or {}
    meetings = load_meetings(meetings_csv, cfg)
    order = collection_order(meetings)
    if only:
        unknown = sorted(set(only) - set(order))
        if unknown:
            raise SystemExit(f"Not in the meetings file: {', '.join(unknown)}")
        order = [m for m in order if m in only]
    unknown = sorted(set(picks) - set(order))
    if unknown:
        raise SystemExit(f"--pick for meetings not searched: {', '.join(unknown)}")
    qcfg = dataclasses.replace(cfg, query=query)
    by_id = meetings.set_index("meeting_id")

    run_id = run_started(cfg.poll_runs_path, stage="polls", query=query, meetings=order,
                         **version)
    lib = open_session()
    news = news_content_module()
    _, lib_name, lib_version = load_library()
    chosen: dict[str, str | None] = {}
    outcomes: dict[str, str] = {}
    failed: list[str] = []
    finished = False
    try:
        for meeting in order:
            row = by_id.loc[meeting]
            start = frankfurt_day_utc(row["window_start"])[0]
            end = frankfurt_day_utc(row["window_end"])[1]
            errors: list[str] = []
            df, responses, calls, truncated = split_fetch(
                news, qcfg, start, end, f"poll search {meeting}", errors)
            log_request(cfg, "poll", "failed" if df is None else "ok" if len(df) else "empty",
                        error="; ".join(errors) or None, stage="search", meeting_id=meeting,
                        query=query, rows=None if df is None else len(df), calls=calls,
                        truncated=truncated)
            if df is None:
                failed.append(meeting)
                continue
            items = [i for r in responses for i in (_response_items(r["response"]) or [])]
            bad = d1_failures(items)
            if bad:
                raise SystemExit(f"poll search {meeting}: {len(bad)} items fail D1, so the query "
                                 f"or the API misbehaved; nothing chosen: {bad[:5]}")
            cfg.poll_searches_dir.mkdir(parents=True, exist_ok=True)
            # One file per meeting and search: an earlier search is never overwritten.
            stamp = utc_now().replace("-", "").replace(":", "").replace(".", "")
            target = cfg.poll_searches_dir / f"{meeting.replace('-', '')}__{stamp}.json"
            n = 1
            while target.exists():
                n += 1
                target = target.with_name(f"{meeting.replace('-', '')}__{stamp}_{n}.json")
            target.write_text(
                json.dumps({"query": query, "meeting_id": meeting,
                            "from_utc": _api_time(start), "to_utc": _api_time(end),
                            "requests": responses}), encoding="utf-8")
            pick = picks.get(meeting) or (default_poll_pick(df) if len(df) else None)
            if meeting in picks and (df.empty or pick not in set(df["storyId"])):
                raise SystemExit(f"--pick {meeting}={pick}: not among that meeting's poll hits")
            chosen[meeting] = pick
            if pick is None:
                log.info("%s: no poll found (%d hits); record it with registry_cli.py no-poll",
                         meeting, len(df))
                continue
            if search_only:
                continue
            outcomes[meeting] = fetch_story(lib, cfg, pick, folder=cfg.poll_bodies_dir,
                                            kind="poll", stage="body", meeting_id=meeting)
        finished = True
    finally:
        csv_bytes = Path(meetings_csv).read_bytes()
        run = {"run_id": run_id, "status": "completed" if finished else "stopped",
               "started_at": started_at, "finished_at": utc_now(), "completed": finished,
               "library": lib_name, "library_version": lib_version, **version,
               "uncommitted_override": allow_uncommitted and version["script_uncommitted"] is not False,
               "query": query, "meetings_csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
               "meetings": order, "search_only": search_only, "picks_given": picks,
               "chosen": chosen, "body_outcomes": outcomes, "failed_searches": failed}
        cfg.poll_runs_path.parent.mkdir(parents=True, exist_ok=True)
        with cfg.poll_runs_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(run) + "\n")
        close_session(lib)
    write_poll_hits(cfg, chosen)
    log.info("Polls: %d meetings searched, %d with a poll chosen, %d without, %d failed",
             len(order) - len(failed), sum(v is not None for v in chosen.values()),
             sum(v is None for v in chosen.values()), len(failed))


def write_poll_hits(cfg: Config, chosen: dict[str, str | None]) -> None:
    """retrieval/poll_hits.csv: every hit of each meeting's latest search,
    for the C8 check and the choice of poll. Rebuilt from the stored
    searches, so it always matches them."""
    import csv  # lazy: see the import note at the top of this file

    latest: dict[str, Path] = {}
    for path in sorted(cfg.poll_searches_dir.glob("*.json")):
        latest[json.loads(path.read_text(encoding="utf-8"))["meeting_id"]] = path
    rows = []
    for meeting, path in sorted(latest.items()):
        stored = json.loads(path.read_text(encoding="utf-8"))
        items = [i for r in stored["requests"] for i in (_response_items(r["response"]) or [])]
        df = extract_newsml_fields(items)
        if df.empty:
            continue
        default = default_poll_pick(df)
        for r in df.sort_values("version_created").itertuples():
            rows.append({"meeting_id": meeting, "story_id": r.storyId, "headline": r.headline,
                         "version_created": pd.Timestamp(r.version_created).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "urgency": r.urgency, "default_pick": "yes" if r.storyId == default else "",
                         "chosen_this_run": "yes" if chosen.get(meeting) == r.storyId else "",
                         "search_file": path.name})
    cfg.poll_hits_path.parent.mkdir(parents=True, exist_ok=True)
    with cfg.poll_hits_path.open("w", encoding="utf-8", newline="") as fh:
        fields = ["meeting_id", "story_id", "headline", "version_created", "urgency",
                  "default_pick", "chosen_this_run", "search_file"]
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


# --------------------------------------------------------------------------
# manifest
# --------------------------------------------------------------------------

INCONSISTENT = "INCONSISTENT ACROSS RUNS - see headline_runs"


def write_manifest(cfg: Config) -> dict:
    """Write the provenance record for the retrieval stage. Settings come
    from the run records, never from this command's defaults.
    """
    import sys  # lazy: see the import note at the top of this file

    index = (
        pd.read_parquet(cfg.index_path)
        if cfg.index_path.exists() else pd.DataFrame()
    )
    runs = []
    if cfg.runs_path.exists():
        for line in cfg.runs_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                runs.append(json.loads(line))
            except json.JSONDecodeError as exc:
                log.warning("Unreadable line in %s: %s", cfg.runs_path.name, exc)

    manifest: dict = {
        "written_at": utc_now(),
        "python": sys.version.split()[0],
        "meeting_day_included": False,
        "headline_rows": int(len(index)),
        "day_files": len(list(cfg.headlines_dir.glob("*.parquet"))),
        "raw_response_files": len(list(cfg.headlines_raw_dir.glob("*.json"))),
        "raw_bodies_stored": len(list(cfg.raw_dir.glob("*.html"))),
    }

    if not runs:
        manifest["warning"] = (
            "No headline runs recorded. The stored files were not produced by "
            "this script, or the run log was lost. Retrieval settings are "
            "unknown and are deliberately not guessed here."
        )
    else:
        # A setting is reported only where every run agrees.
        for field in ("query", "window", "window_bounds", "day_boundaries",
                      "per_day_count", "meetings_col", "meetings_csv_sha256",
                      "headline_source", "library", "library_version"):
            values = {json.dumps(r.get(field), sort_keys=True) for r in runs}
            if len(values) == 1:
                manifest[field] = runs[0].get(field)
            else:
                manifest[field] = INCONSISTENT
                manifest.setdefault("inconsistent_fields", []).append(field)

        # Only days without a saved file are still missing.
        saved = {p.stem.split("__")[1] for p in cfg.headlines_dir.glob("*.parquet")}
        for key in ("failed_days", "truncated_days"):
            days = sorted({d for r in runs for d in r.get(key, [])})
            if key == "failed_days":
                days = [d for d in days if d.replace("-", "") not in saved]
            manifest[key] = days

    if len(index):
        id_col = find_story_id_column(index)
        manifest.update(
            unique_story_ids=int(index[id_col].nunique()),
            meetings_covered=int(index["meeting_date"].nunique()),
            window_first_day=str(index["window_day"].min()),
            window_last_day=str(index["window_day"].max()),
        )
    manifest["headline_runs"] = runs

    cfg.manifest_path.parent.mkdir(parents=True, exist_ok=True)
    cfg.manifest_path.write_text(json.dumps(manifest, indent=2))

    # A summary; the run records are long.
    preview = {k: v for k, v in manifest.items() if k != "headline_runs"}
    preview["headline_runs"] = f"<{len(runs)} run(s), see {cfg.manifest_path.name}>"
    print(json.dumps(preview, indent=2))
    if manifest.get("inconsistent_fields"):
        print(f"\nWARNING: runs disagree on {', '.join(manifest['inconsistent_fields'])}; "
              "the corpus was not built under one set of settings.")
    if manifest.get("failed_days"):
        print(f"\nWARNING: {len(manifest['failed_days'])} day(s) failed and are "
              "still missing; run headlines again.")
    if manifest.get("truncated_days"):
        print(f"\nWARNING: {len(manifest['truncated_days'])} day(s) may be missing "
              "rows even after splitting.")
    return manifest


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main() -> None:
    import argparse  # lazy: see the import note at the top of this file

    parser = argparse.ArgumentParser(description="ECB news retrieval")
    parser.add_argument("--data-root", type=Path, default=None,
                        help="data folder; default $THESIS_DATA or ~/thesis-data (D13)")
    parser.add_argument("--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("probe", help="test how far back the archive reaches")

    def add_window_args(parser_):
        parser_.add_argument("--meetings", required=True)
        parser_.add_argument(
            "--window", choices=sorted(WINDOW_BOUNDS), default=Config.window,
            help="which window to retrieve (default: full)",
        )
        parser_.add_argument(
            "--days-before", type=int, default=Config.days_before,
            help="fallback window length when the meetings file has no "
                 "window columns",
        )
        parser_.add_argument(
            "--meetings-col", default=Config.meetings_col,
            help="name of the meeting date column",
        )

    v = sub.add_parser("survey", help="estimate corpus size from a sample of days")
    add_window_args(v)
    v.add_argument("--sample", type=int, default=24,
                   help="how many days to sample (default 24)")

    p = sub.add_parser("headlines", help="fetch headlines per meeting window")
    add_window_args(p)
    p.add_argument("--limit", type=int, default=0,
                   help="only the N most recent meetings (trial run)")

    s = sub.add_parser("stories", help="fetch story bodies, in D15 order")
    s.add_argument("--meetings", required=True)
    s.add_argument("--meeting", action="append", default=None,
                   help="only this meeting (repeatable), e.g. 2025-04-17")
    s.add_argument("--limit", type=int, default=0,
                   help="stop after N stories (trial run)")
    s.add_argument("--allow-uncommitted", action="store_true",
                   help="run although this script differs from its git commit "
                        "(recorded in the run record)")

    pl = sub.add_parser("polls", help="D12: search each meeting for its Reuters poll, store the body")
    pl.add_argument("--meetings", required=True)
    pl.add_argument("--meeting", action="append", default=None,
                    help="only this meeting (repeatable); C8 runs on 2025-04-17 first")
    pl.add_argument("--query", default=POLL_QUERY,
                    help=f"poll query, as confirmed by C8 (default: {POLL_QUERY})")
    pl.add_argument("--pick", action="append", default=[], metavar="MEETING=STORY_ID",
                    help="choose this story as the meeting's poll instead of the latest story")
    pl.add_argument("--search-only", action="store_true",
                    help="search and list the hits (retrieval/poll_hits.csv), fetch no body")
    pl.add_argument("--allow-uncommitted", action="store_true",
                    help="run although this script differs from its git commit (recorded)")

    sub.add_parser("manifest", help="write the provenance record")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    root = (args.data_root or data_root()).expanduser()
    cfg = Config(data_root=root)
    if args.command in ("headlines", "survey"):
        cfg = Config(
            data_root=root,
            window=args.window,
            days_before=args.days_before,
            meetings_col=args.meetings_col,
        )
    log.info("Data folder: %s", cfg.data_root)

    if args.command == "probe":
        probe(cfg)
    elif args.command == "survey":
        survey(cfg, args.meetings, sample=args.sample)
    elif args.command == "headlines":
        fetch_headlines(cfg, args.meetings, limit=args.limit)
    elif args.command == "stories":
        fetch_stories(cfg, args.meetings, only=args.meeting, limit=args.limit,
                      allow_uncommitted=args.allow_uncommitted)
    elif args.command == "polls":
        picks = {}
        for item in args.pick:
            meeting, sep, story = item.partition("=")
            if not sep or not story:
                raise SystemExit(f"--pick {item!r}: use MEETING=STORY_ID")
            picks[meeting] = story
        fetch_polls(cfg, args.meetings, only=args.meeting, query=args.query, picks=picks,
                    search_only=args.search_only, allow_uncommitted=args.allow_uncommitted)
    elif args.command == "manifest":
        write_manifest(cfg)


if __name__ == "__main__":
    main()