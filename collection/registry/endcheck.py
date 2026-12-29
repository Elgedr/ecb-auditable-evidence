"""End-of-window check: is the collection complete?

While the news archive can still be reached, the check looks for anything
missing or needing a decision. It only reads, and returns a report as Markdown
and as a CSV with one row per meeting. Findings are ERROR (fix now), WARN
(needs a look) or INFO.

Run it after each meeting (--meeting) and on all meetings at the end. Its
checks are numbered W00–W15, apart from the protocol's checks C1–C15.
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field, fields
from datetime import date, datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Iterable, Optional

from build_meetings_windows import WindowRow, assign, build_rows

from .schema import RANKED_STATUSES, Code, DocType, FetchStatus, PollStatus, Status, utc_str
from .store import Registry, not_found_days, sha256_file, word_count_file

THIN = 3                  # D14: under 3 eligible main-window stories is "thin"
E2_SHARE_WARN = 0.25      # D11: searches add only one day each side, so E2 should be rare
E2_MIN_ROWS = 10          # only judge searches with at least this many results
POLL_HEADLINE = re.compile(
    r"\breuters poll\b|^poll\s*[-:]|\bpoll of (economists|analysts)\b", re.IGNORECASE)

CHECKS: dict[str, str] = {
    "W00": "Windows in use equal the windows built from the code (D2)",
    "W01": "Meeting collected: at least one query logged (D15)",
    "W02": "Queries cover every window day, main_start to quiet_end (D11)",
    "W03": "Screening complete",
    "W04": "Every period with eligible stories is ranked (D7)",
    "W05": "Thin or empty main window (D14)",
    "W06": "Every selected and reserve story is registered as a document (D7, D8)",
    "W07": "Stored files exist and match their hash and word count (D13)",
    "W08": "Files in the corpus folders that the registry does not list",
    "W09": "Every document lies in its window, recomputed independently (D2)",
    "W10": "A poll row for every meeting, and its timing (D12)",
    "W11": "No poll in the corpus (D4, E4)",
    "W12": "Versions not marked E6 (D6)",
    "W13": "E8 and E9 exclusions to review, with their notes (D4)",
    "W14": "Queries whose results fall mostly outside every window (D11)",
    "W15": "Every candidate has a stored body: none failed or never requested (D7, D13)",
}


class Level(str, Enum):
    ERROR = "ERROR"
    WARN = "WARN"
    INFO = "INFO"


_LEVEL_ORDER = {Level.ERROR: 0, Level.WARN: 1, Level.INFO: 2}


@dataclass(frozen=True)
class Finding:
    level: Level
    check: str
    meeting_id: Optional[str]
    message: str


@dataclass
class MeetingStats:
    meeting_id: str
    gold: bool
    role: str
    queries: int = 0
    candidates: int = 0
    unscreened: int = 0
    main_eligible: int = 0
    main_selected: int = 0
    main_reserve: int = 0
    quiet_eligible: int = 0
    quiet_selected: int = 0
    documents: int = 0
    to_download: int = 0
    poll: str = "missing"
    codes: Counter = field(default_factory=Counter)
    types_main: Counter = field(default_factory=Counter)
    types_quiet: Counter = field(default_factory=Counter)

    @property
    def collected(self) -> bool:
        return self.queries > 0


@dataclass
class Report:
    generated_at: datetime
    root: Path
    scope: list[str]
    full_scope: bool
    windows_sha256: Optional[str]
    findings: list[Finding]
    meetings: list[MeetingStats]

    def of(self, level: Level) -> list[Finding]:
        return [f for f in self.findings if f.level is level]

    @property
    def ok(self) -> bool:
        return not self.of(Level.ERROR)

    @property
    def summary(self) -> str:
        n = {lv: len(self.of(lv)) for lv in Level}
        verdict = "PASS" if self.ok else "FAIL"
        return (f"{verdict}: {n[Level.ERROR]} errors, {n[Level.WARN]} warnings, "
                f"{n[Level.INFO]} notes; {len(self.scope)} meetings checked")

    # --- output ---------------------------------------------------------------

    def to_markdown(self) -> str:
        out = ["# End-of-window check", ""]
        out.append(f"- Generated: {utc_str(self.generated_at)}")
        out.append(f"- Data root: `{self.root}`")
        out.append(f"- Scope: {'all ' + str(len(self.scope)) + ' meetings' if self.full_scope else ', '.join(self.scope)}")
        if self.windows_sha256:
            out.append(f"- Windows file SHA-256: `{self.windows_sha256}`")
        out += ["", f"**{self.summary}**", ""]

        for level, title in ((Level.ERROR, "Errors: fix while the licence lasts"),
                             (Level.WARN, "Warnings: look at each one"),
                             (Level.INFO, "Notes")):
            items = self.of(level)
            out.append(f"## {title} ({len(items)})")
            out.append("")
            if not items:
                out += ["None.", ""]
                continue
            for f in items:
                where = f" {f.meeting_id}:" if f.meeting_id else ""
                out.append(f"- `{f.check}`{where} {f.message}")
            out.append("")

        missing = [m.meeting_id for m in self.meetings if not m.collected]
        if missing:
            out += ["## Meetings not collected (D15)", "", ", ".join(missing), ""]

        out += ["## Meetings", "",
                "| Meeting | Role | Queries | Candidates | Unscreened | Main eligible | "
                "Main selected | Main reserve | Quiet eligible | Quiet selected | Documents | "
                "To download | Poll |",
                "|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|"]
        for m in self.meetings:
            out.append(f"| {m.meeting_id} | {m.role or '-'} | {m.queries} | {m.candidates} | "
                       f"{m.unscreened} | {m.main_eligible} | {m.main_selected} | "
                       f"{m.main_reserve} | {m.quiet_eligible} | {m.quiet_selected} | "
                       f"{m.documents} | {m.to_download} | {m.poll} |")
        tot = _totals(self.meetings)
        out.append(f"| **Total** | | {tot['queries']} | {tot['candidates']} | {tot['unscreened']} | "
                   f"{tot['main_eligible']} | {tot['main_selected']} | {tot['main_reserve']} | "
                   f"{tot['quiet_eligible']} | {tot['quiet_selected']} | {tot['documents']} | "
                   f"{tot['to_download']} | |")
        out.append("")

        codes = [c.value for c in Code]
        out += ["## Exclusion codes", "",
                "E2 rows have no meeting; they are counted under the meeting their query targeted.", "",
                "| Meeting | " + " | ".join(codes) + " |",
                "|---|" + "--:|" * len(codes)]
        for m in self.meetings:
            out.append(f"| {m.meeting_id} | " + " | ".join(str(m.codes.get(c, 0)) for c in codes) + " |")
        out.append(f"| **Total** | " + " | ".join(
            str(sum(m.codes.get(c, 0) for m in self.meetings)) for c in codes) + " |")
        out.append("")

        types = [t.value for t in DocType]
        out += ["## Eligible stories by type (main / quiet)", "",
                "| Meeting | " + " | ".join(types) + " |",
                "|---|" + "--:|" * len(types)]
        for m in self.meetings:
            out.append(f"| {m.meeting_id} | " + " | ".join(
                f"{m.types_main.get(t, 0)} / {m.types_quiet.get(t, 0)}" for t in types) + " |")
        out.append(f"| **Total** | " + " | ".join(
            f"{sum(m.types_main.get(t, 0) for m in self.meetings)} / "
            f"{sum(m.types_quiet.get(t, 0) for m in self.meetings)}" for t in types) + " |")
        out.append("")

        out += ["## Checks run", ""]
        out += [f"- `{k}` {v}" for k, v in CHECKS.items()]
        out.append("")
        return "\n".join(out)

    def write_csv(self, path: Path) -> None:
        scalar = [f.name for f in fields(MeetingStats)
                  if f.name not in ("codes", "types_main", "types_quiet")]
        names = (scalar + [f"code_{c.value}" for c in Code]
                 + [f"main_{t.value}" for t in DocType] + [f"quiet_{t.value}" for t in DocType])
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=names, lineterminator="\n")
            w.writeheader()
            for m in self.meetings:
                row = {n: getattr(m, n) for n in scalar}
                row["gold"] = "true" if m.gold else "false"
                row |= {f"code_{c.value}": m.codes.get(c.value, 0) for c in Code}
                row |= {f"main_{t.value}": m.types_main.get(t.value, 0) for t in DocType}
                row |= {f"quiet_{t.value}": m.types_quiet.get(t.value, 0) for t in DocType}
                w.writerow(row)


# --- the check ------------------------------------------------------------------

def end_of_window_check(reg: Registry, meetings: Optional[Iterable[str]] = None,
                        windows_path: Optional[Path] = None,
                        now: Optional[datetime] = None) -> Report:
    """Check the collection for the given meetings (default: all 34)."""
    known = [w.meeting_id for w in reg.windows]
    if meetings is None:
        scope, full = known, True
    else:
        scope, full = sorted(set(meetings)), False
        unknown = sorted(set(scope) - set(known))
        if unknown:
            raise KeyError(f"unknown meeting(s): {', '.join(unknown)}")
    in_scope = set(scope)
    windows = {w.meeting_id: w for w in reg.windows}
    built = build_rows()
    findings: list[Finding] = []

    def add(level: Level, check: str, meeting: Optional[str], message: str) -> None:
        findings.append(Finding(level, check, meeting, message))

    # W00: the windows in use are the ones the code defines.
    built_by_id = {w.meeting_id: w for w in built}
    differing = sorted(mid for mid, w in windows.items() if built_by_id.get(mid) != w)
    if len(windows) != len(built_by_id) or differing:
        add(Level.ERROR, "W00", None,
            f"the windows file differs from build_meetings_windows.py at: {', '.join(differing) or 'meeting list'}")

    by_meeting: dict[str, list] = defaultdict(list)
    for c in reg.candidates:
        if c.meeting_id is not None:
            by_meeting[c.meeting_id.isoformat()].append(c)
    queries_by_meeting: dict[str, list] = defaultdict(list)
    for q in reg.queries:
        queries_by_meeting[q.target_meeting_id.isoformat()].append(q)
    query_target = {q.query_id: q.target_meeting_id.isoformat() for q in reg.queries}
    docs_by_meeting: dict[str, list] = defaultdict(list)
    for d in reg.documents:
        docs_by_meeting[d.meeting_id.isoformat()].append(d)
    polls = {p.meeting_id.isoformat(): p for p in reg.polls}
    e4_stories = {c.story_id for c in reg.candidates if c.exclusion_code is Code.E4}
    cands_by_id = {c.candidate_id: c for c in reg.candidates}

    stats: list[MeetingStats] = []
    for mid in scope:
        w = windows[mid]
        s = MeetingStats(meeting_id=mid, gold=w.gold, role=w.role)
        group = by_meeting.get(mid, [])
        qs = queries_by_meeting.get(mid, [])
        s.queries = len(qs)
        s.candidates = len(group) + sum(
            1 for c in reg.candidates if c.exclusion_code is Code.E2
            and query_target.get(c.query_id) == mid)
        s.unscreened = sum(c.status is Status.unscreened for c in group)
        for c in group:
            if c.exclusion_code:
                s.codes[c.exclusion_code.value] += 1
        s.codes[Code.E2.value] += sum(1 for c in reg.candidates if c.exclusion_code is Code.E2
                                      and query_target.get(c.query_id) == mid)
        active = [c for c in group if c.status in RANKED_STATUSES | {Status.eligible}]
        for c in active:
            (s.types_main if c.period.value == "main" else s.types_quiet)[c.doc_type.value] += 1
        main = [c for c in active if c.period.value == "main"]
        quiet = [c for c in active if c.period.value == "quiet"]
        s.main_eligible, s.quiet_eligible = len(main), len(quiet)
        s.main_selected = sum(c.status is Status.selected for c in main)
        s.main_reserve = sum(c.status is Status.reserve for c in main)
        s.quiet_selected = sum(c.status is Status.selected for c in quiet)
        s.documents = len(docs_by_meeting.get(mid, []))
        pending = reg.to_download(mid)
        s.to_download = len(pending)
        stats.append(s)

        # W01: a meeting not collected gets one finding, not one per check.
        if not qs:
            add(Level.ERROR, "W01", mid, "not collected: no query logged")
            p = polls.get(mid)
            s.poll = "missing" if p is None else p.poll_status.value
            continue

        # W02: exactly the window days, as Frankfurt dates. The API queries
        # use Frankfurt-midnight boundaries, so no margin day is needed, and
        # anything on the days around the window would be E2 anyway (D6).
        need_from = date.fromisoformat(w.main_start)
        need_to = date.fromisoformat(w.quiet_end)
        gaps = _uncovered(need_from, need_to, [(q.date_from, q.date_to) for q in qs])
        if gaps:
            add(Level.ERROR, "W02", mid,
                f"queries must cover {need_from} to {need_to}; not covered: "
                + ", ".join(_fmt_range(a, b) for a, b in gaps))

        # W03
        if s.unscreened:
            add(Level.ERROR, "W03", mid, f"{s.unscreened} candidates not screened")

        # W04
        for period in ("main", "quiet"):
            unranked = [c for c in group if c.status is Status.eligible and c.period.value == period]
            if unranked:
                add(Level.ERROR, "W04", mid,
                    f"{period}: {len(unranked)} eligible stories not ranked (run rank)")

        # W05
        if s.main_eligible < THIN:
            what = "no eligible main-window stories" if s.main_eligible == 0 else \
                f"thin: {s.main_eligible} eligible main-window {'story' if s.main_eligible == 1 else 'stories'}"
            if w.gold:
                add(Level.ERROR, "W05", mid, f"{what}; gold meeting, so the D14 replacement applies "
                    "(update GOLD in build_meetings_windows.py and rebuild the windows file)")
            else:
                add(Level.WARN, "W05", mid, f"{what}; flag the meeting `thin` (D14)")
        if s.quiet_eligible == 0:
            add(Level.INFO, "W05", mid, "no eligible quiet-period stories")

        # W06
        if pending:
            listed = ", ".join(f"{c.candidate_id} ({c.period.value} rank {c.rank}, {c.status.value})"
                               for c in pending[:10])
            more = f" and {len(pending) - 10} more" if len(pending) > 10 else ""
            add(Level.ERROR, "W06", mid, f"{len(pending)} ranked stories not registered as documents (add-document --meeting): {listed}{more}")

        # W10
        poll_candidates = [c for c in group if c.exclusion_code is Code.E4
                           and POLL_HEADLINE.search(c.headline)]
        _poll_findings(add, mid, polls.get(mid), e4_stories, s, poll_candidates)

        # W12
        for p in reg.unsettled_version_proposals(mid, include_ranked=True):
            a, b = cands_by_id[p.candidate_id], cands_by_id[p.keep]
            notes = "; ".join(f"{x.candidate_id} note: {x.note}" for x in (a, b) if x.note)
            add(Level.WARN, "W12", mid,
                f"{p.candidate_id} looks like an earlier version of {p.keep} ({p.reason}) "
                f"but is not marked E6" + (f" [{notes}]" if notes else ""))

        # W13: E8 and E9 are both reviewed (D4). E9 matches an advisory that
        # names the withdrawn story in words, not by ID, so the match is a
        # judgement, and a wrong one silently loses a story.
        for c in group:
            if c.exclusion_code is Code.E8:
                add(Level.WARN, "W13", mid, f"{c.candidate_id} E8: {c.note}")
            elif c.exclusion_code is Code.E9:
                add(Level.WARN, "W13", mid, f"{c.candidate_id} E9 (withdrawn): {c.note}")

        # W11: eligible stories whose headline looks like a poll
        for c in active:
            if POLL_HEADLINE.search(c.headline):
                add(Level.WARN, "W11", mid,
                    f"{c.candidate_id} is eligible but its headline looks like a poll: {c.headline[:80]}")

    # W07: files behind documents and polls.
    for d in reg.documents:
        mid = d.meeting_id.isoformat()
        if mid not in in_scope:
            continue
        path = reg.root / d.raw_path
        if not path.exists():
            add(Level.ERROR, "W07", mid, f"{d.document_id}: file {d.raw_path} missing")
            continue
        if sha256_file(path) != d.sha256:
            add(Level.ERROR, "W07", mid, f"{d.document_id}: file changed since it was stored (hash differs)")
        elif word_count_file(path) != d.word_count:
            add(Level.ERROR, "W07", mid, f"{d.document_id}: word count differs")
    for mid, p in polls.items():
        if mid in in_scope and p.poll_status is PollStatus.found:
            path = reg.root / p.raw_path
            if not path.exists() or sha256_file(path) != p.sha256:
                add(Level.ERROR, "W07", mid, "poll file missing or changed since it was stored")

    # W08: files nobody listed.
    # Raw body paths show no meeting, so a stray body is reported in every
    # check, whatever the scope. Poll files are named by meeting.
    # A body in texts.csv counts as listed: every candidate's body is
    # downloaded, only ranked ones become documents (D7).
    listed = ({d.raw_path for d in reg.documents} | {t.raw_path for t in reg.texts if t.raw_path}
              | {p.raw_path for p in reg.polls if p.raw_path})
    for sub in ("corpus/raw", "corpus/polls"):
        base = reg.root / sub
        if not base.exists():
            continue
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            rel = path.relative_to(reg.root).as_posix()
            if rel in listed:
                continue
            mid = path.stem if sub == "corpus/polls" else None
            if mid is not None and mid not in in_scope and full is False:
                continue
            add(Level.WARN, "W08", mid if mid in windows else None,
                f"{rel} is not in the registry (a stray copy, or a document never registered)")

    # W09: windows recomputed from the code, not from the file in use.
    for d in reg.documents:
        mid = d.meeting_id.isoformat()
        if mid not in in_scope:
            continue
        expected = (mid, "quiet" if d.in_quiet_period else "main")
        hit = assign(d.published_at, built)
        if hit != expected:
            where = "on a decision day or outside the study period" if hit is None else f"in {hit[0]} {hit[1]}"
            add(Level.ERROR, "W09", mid, f"{d.document_id}: registered as {expected[1]} but "
                f"published {utc_str(d.published_at)}, which falls {where}")

    # W11: a poll's story in the corpus.
    doc_stories = {d.story_id: d for d in reg.documents}
    for mid, p in polls.items():
        if mid in in_scope and p.story_id and p.story_id in doc_stories:
            add(Level.ERROR, "W11", mid,
                f"the poll story {p.story_id} is also document {doc_stories[p.story_id].document_id}; "
                "exclude it after reading as E4")

    # W14: queries whose results mostly fall outside every window, by their
    # own timestamps. A wrong date range or zone shows here. E2 rows placed
    # by the first-publication rule (D6) are not counted: a story first
    # published in the main period whose only record falls in the quiet
    # period is E2, but its query was right.
    per_query: dict[str, Counter] = defaultdict(Counter)
    for c in reg.candidates:
        per_query[c.query_id]["all"] += 1
        if reg._assign(c.published_at_utc) is None:
            per_query[c.query_id]["e2"] += 1
    for q in reg.queries:
        mid = q.target_meeting_id.isoformat()
        n = per_query[q.query_id]
        if mid in in_scope and n["all"] >= E2_MIN_ROWS and n["e2"] / n["all"] > E2_SHARE_WARN:
            add(Level.WARN, "W14", mid,
                f"{q.query_id}: {n['e2']} of {n['all']} results fall outside every window; "
                f"check its dates ({q.date_from} to {q.date_to}) and zone ({q.date_zone})")

    # W15: every candidate's body was requested and stored (D7). A request
    # that failed is never E7 (D4): it is requested again, and until then the
    # collection is not complete (D13).
    texts = {t.story_id: t for t in reg.texts}
    nf_days = not_found_days(reg.root)
    missing: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, list[str]] = defaultdict(list)
    for c in reg.candidates:
        mid = (c.meeting_id.isoformat() if c.meeting_id is not None
               else query_target.get(c.query_id))
        if mid not in in_scope:
            continue
        t = texts.get(c.story_id)
        kind = ("not_requested" if t is None else
                "failed" if t.fetch_status is FetchStatus.failed else
                ("not_found" if len(nf_days[c.story_id]) >= 2 else "not_found_one_day")
                if t.fetch_status is FetchStatus.not_found else None)
        if kind:
            missing[mid][kind] += 1
            if len(examples[mid]) < 5:
                examples[mid].append(c.candidate_id)
    for mid, n in sorted(missing.items()):
        if n["failed"] or n["not_requested"]:
            add(Level.ERROR, "W15", mid,
                f"{n['failed'] + n['not_requested']} candidates without a stored body "
                f"({n['failed']} failed, {n['not_requested']} not registered or never "
                f"requested), e.g. {', '.join(examples[mid])}: run the story stage, then "
                "register-texts")
        if n["not_found_one_day"]:
            add(Level.WARN, "W15", mid,
                f"{n['not_found_one_day']} candidates answered 'story not found' on one day "
                "only; request them again on a later day before coding them E7 (D4)")
        if n["not_found"]:
            # An answer, not a gap in the collection: reported, coded E7 or E5 (D4).
            add(Level.INFO, "W15", mid,
                f"{n['not_found']} candidates not in LSEG's archive (404, story not found); "
                "each is coded E7, or E5 if it is not text")

    findings.sort(key=lambda f: (_LEVEL_ORDER[f.level], f.check, f.meeting_id or "", f.message))
    return Report(
        generated_at=now or datetime.now(timezone.utc), root=reg.root, scope=scope,
        full_scope=full, windows_sha256=(hashlib.sha256(windows_path.read_bytes()).hexdigest()
                                         if windows_path and windows_path.exists() else None),
        findings=findings, meetings=stats)


# --- helpers ----------------------------------------------------------------------

def _poll_findings(add, mid: str, p, e4_stories: set[str], s: MeetingStats,
                   poll_candidates: list = ()) -> None:
    # The other direction of the poll cross-check (D12): the latest E4
    # candidate with a poll headline in the meeting's windows, which run from
    # the main window's start to the day before the decision (D12).
    latest = max(poll_candidates, key=lambda c: (c.published_at_utc, c.story_id), default=None)
    if p is None:
        add(Level.ERROR, "W10", mid, "no poll row: record the poll (add-poll) or its absence (no-poll)")
        return
    if p.poll_status is PollStatus.none:
        s.poll = "none"
        add(Level.INFO, "W10", mid, "no Reuters poll for this meeting (recorded)")
        if latest is not None:
            add(Level.WARN, "W10", mid,
                f"recorded as no-poll, but {latest.candidate_id} ({latest.story_id}) is an E4 "
                "candidate with a poll headline; check it, and explain in the poll's note")
        return
    if latest is not None and latest.story_id != p.story_id:
        add(Level.WARN, "W10", mid,
            f"the recorded poll is {p.story_id}, but the latest E4 candidate with a poll "
            f"headline is {latest.candidate_id} ({latest.story_id}); explain the choice in "
            "the poll's note")
    s.poll = "found (quiet)" if p.in_quiet_period else "found"
    if p.in_quiet_period:
        add(Level.INFO, "W10", mid, "poll published in the quiet period: flag it in rung 5 (D12)")
    if p.story_id not in e4_stories:
        add(Level.WARN, "W10", mid,
            f"poll story {p.story_id} is not among the candidates as E4; check it was screened out")


def _uncovered(start: date, end: date, intervals: list[tuple[date, date]]) -> list[tuple[date, date]]:
    """Ranges of days in [start, end] that no interval covers."""
    gaps, run = [], None
    day = start
    while day <= end:
        covered = any(a <= day <= b for a, b in intervals)
        if not covered and run is None:
            run = day
        if covered and run is not None:
            gaps.append((run, day - timedelta(days=1)))
            run = None
        day += timedelta(days=1)
    if run is not None:
        gaps.append((run, end))
    return gaps


def _fmt_range(a: date, b: date) -> str:
    return str(a) if a == b else f"{a} to {b}"


def _totals(meetings: list[MeetingStats]) -> dict[str, int]:
    keys = ["queries", "candidates", "unscreened", "main_eligible", "main_selected",
            "main_reserve", "quiet_eligible", "quiet_selected", "documents", "to_download"]
    return {k: sum(getattr(m, k) for m in meetings) for k in keys}
