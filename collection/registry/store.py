"""The corpus registry: CSV files in the data folder, outside the repository
(D13), changed only through this module.

    registry/query_log.csv           searches that were run
    registry/candidates.csv          every search hit and what became of it
    registry/texts.csv               every downloaded body, with its D20 fields
    registry/documents.csv           stored texts
    registry/polls.csv               Reuters polls
    registry/registry_log.jsonl      one line per change, only ever added to
    corpus/raw/<document_id>.html    the body as returned, never edited
    corpus/polls/<meeting_id>.html   the poll body as returned, never edited

Every change is a Registry method that ends with save(), which runs every
check. If a check fails, nothing is written; otherwise the change is logged. A
CSV edited by hand is refused.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from build_meetings_windows import WindowRow, assign, load_rows

from . import coding_text as coding, ranking, story_text
from .first_publication import FIRST_FAR_BEFORE, Placement, place_story
from .schema import (CAP, D20_FIELDS, MAX_LEAD_CHARS, MIN_WORDS, PRIORITY_TYPES, RANKED_STATUSES, RESERVE,
                     SOURCE, NO_BODY, CandidateRow, Code, DocumentRow, FetchStatus, Method,
                     Modal, Period, PollRow, PollStatus, QueryRow, Row, Selection,
                     Status, TextRow, document_id_for, modal_of, parse_utc, poll_modal, utc_str)

# Automatic E5 (D4). A withdrawal notice is E9 and an advisory names the
# withdrawn story, so rows matching this, in the headline or the first 50
# words of the cleaned text, stay with the coder. Broad on purpose.
AUTO_E5 = "automatic E5"
E5_WITHDRAWAL = re.compile(r"\b(ADVISORY|WITHDRAW\w*|KILL(ED)?|CANCEL\w*|DISREGARD|DELETE\w*)\b",
                           re.IGNORECASE)
E5_PATTERN_WORDS = 50

FILES: dict[str, tuple[str, type[Row]]] = {
    "queries": ("query_log.csv", QueryRow),
    "candidates": ("candidates.csv", CandidateRow),
    "texts": ("texts.csv", TextRow),
    "documents": ("documents.csv", DocumentRow),
    "polls": ("polls.csv", PollRow),
}
LOG_FILE = "registry_log.jsonl"
FETCH_LOG = Path("retrieval") / "fetch_log.jsonl"   # written by the retrieval script (D13)
# Added after the first registries were made: read as empty if absent.
OPTIONAL_FILES = {"texts"}
# Columns renamed after the first registries were made: old name -> new.
# A file with the old header is read with the new one and rewritten on the
# next save.
RENAMED_COLUMNS = {"documents": {"canonical_sha256": "coding_text_sha256"}}


def cleaning_version() -> str:
    """The first 12 hex characters of the SHA-256 of story_text.py as it is
    now (D20). Any edit, even to a comment, changes it."""
    return hashlib.sha256(Path(story_text.__file__).read_bytes()).hexdigest()[:12]


def last_story_requests(root: Path) -> dict[str, dict[str, Any]]:
    """story_id -> its last line in the fetch log (D13)."""
    last: dict[str, dict[str, Any]] = {}
    path = root / FETCH_LOG
    if not path.exists():
        return last
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue  # a line cut off by a stopped run; that story is requested again
        if entry.get("kind") == "story":
            last[entry["story_id"]] = entry
    return last


def not_found_days(root: Path) -> dict[str, set[str]]:
    """story_id -> the UTC dates on which LSEG answered 404 "Story not found".
    Counts lines logged not_found, and the same answer logged as failed
    before that outcome existed (02.11.2026). A not_found is final only when
    given on two different days (D4)."""
    import re

    days: dict[str, set[str]] = defaultdict(set)
    path = root / FETCH_LOG
    if not path.exists():
        return days
    pattern = re.compile(r"\b404\b.*story not found", re.IGNORECASE)
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("kind") == "story" and (e.get("outcome") == "not_found"
                                         or pattern.search(e.get("error") or "")):
            days[e["story_id"]].add(e["time"][:10])
    return days


def last_poll_request(root: Path, story_id: str) -> Optional[dict[str, Any]]:
    """The last poll body request for a story in the fetch log (D13)."""
    path, last = root / FETCH_LOG, None
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("kind") == "poll" and entry.get("stage") == "body" \
                    and entry.get("story_id") == story_id:
                last = entry
    return last


def prepare(path: Path) -> dict[str, Any]:
    """The hash and every D20 field of one stored body, plus the candidate
    fields D20 fills (lead = screening_text, word_count = body_word_count)."""
    s = story_text.parse_story(path.read_text(encoding="utf-8"))
    return {"sha256": sha256_file(path), **{f: s[f] for f in D20_FIELDS},
            "lead": s["screening_text"] or None, "word_count": s["body_word_count"]}
DEFAULT_WINDOWS = Path(__file__).resolve().parent.parent / "meetings_windows.csv"


def _atomic(method):
    """If a change fails, restore the registry in memory, so a failed command
    changes neither memory nor files."""
    import functools

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        snapshot = {name: list(getattr(self, name)) for name in FILES}

        def restore() -> None:
            for name, rows in snapshot.items():
                setattr(self, name, list(rows))
        try:
            return method(self, *args, **kwargs)
        except ValueError as exc:  # a row failed its format check (pydantic)
            restore()
            raise RegistryError([f"{method.__name__}: {_short(exc)}"]) from exc
        except BaseException:
            restore()
            raise
    return wrapper


class RegistryError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("registry check failed:\n  " + "\n  ".join(errors))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def word_count_file(path: Path) -> int:
    """Words of the cleaned text of a stored body (D20): the count E5 uses,
    not the raw HTML."""
    return story_text.parse_story(path.read_text(encoding="utf-8"))["body_word_count"]


@dataclass
class Registry:
    root: Path
    windows: list[WindowRow]
    queries: list[QueryRow] = field(default_factory=list)
    candidates: list[CandidateRow] = field(default_factory=list)
    texts: list[TextRow] = field(default_factory=list)
    documents: list[DocumentRow] = field(default_factory=list)
    polls: list[PollRow] = field(default_factory=list)
    # Only reprepare loads a registry whose texts were prepared by an older
    # story_text.py; every other command refuses it (D20).
    allow_stale_cleaning: bool = False

    # --- files ----------------------------------------------------------------

    @property
    def regdir(self) -> Path:
        return self.root / "registry"

    @classmethod
    def init(cls, root: Path, windows_path: Path = DEFAULT_WINDOWS) -> "Registry":
        reg = cls(root=root, windows=load_rows(windows_path))
        reg.regdir.mkdir(parents=True, exist_ok=True)
        for name, (fname, _) in FILES.items():
            if (reg.regdir / fname).exists():
                raise FileExistsError(f"{reg.regdir / fname} already exists")
        reg.save("init", {})
        return reg

    @classmethod
    def load(cls, root: Path, windows_path: Path = DEFAULT_WINDOWS,
             check_files: bool = False, allow_stale_cleaning: bool = False) -> "Registry":
        reg = cls(root=root, windows=load_rows(windows_path),
                  allow_stale_cleaning=allow_stale_cleaning)
        errors: list[str] = []
        for name, (fname, model) in FILES.items():
            path = reg.regdir / fname
            if not path.exists() and name in OPTIONAL_FILES:
                continue  # written on the next save
            if not path.exists():
                raise FileNotFoundError(f"{path} missing; run init first")
            with path.open(encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                expected = list(model.model_fields)
                renames = RENAMED_COLUMNS.get(name, {})
                header = [renames.get(f, f) for f in reader.fieldnames or []]
                if header != expected:
                    errors.append(f"{fname}: header {reader.fieldnames} != {expected}")
                    continue
                rows = []
                for lineno, rec in enumerate(reader, start=2):
                    rec = {renames.get(k, k): v for k, v in rec.items()}
                    try:
                        rows.append(model.from_csv_row(rec))
                    except ValueError as exc:
                        errors.append(f"{fname} line {lineno}: {_short(exc)}")
                setattr(reg, name, rows)
        if errors:
            raise RegistryError(errors)
        errors = reg.check(check_files=check_files)
        if errors:
            raise RegistryError(errors)
        return reg

    def save(self, action: str, details: dict[str, Any]) -> None:
        self._recompute()
        errors = self.check(check_files=False)
        if errors:
            raise RegistryError(errors)
        self.regdir.mkdir(parents=True, exist_ok=True)
        tmp_paths = []
        for name, (fname, model) in FILES.items():
            tmp = self.regdir / (fname + ".tmp")
            with tmp.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(model.model_fields),
                                        lineterminator="\n")
                writer.writeheader()
                for row in getattr(self, name):
                    writer.writerow(row.to_csv_row())
            tmp_paths.append((tmp, self.regdir / fname))
        for tmp, final in tmp_paths:
            os.replace(tmp, final)
        entry = {"at_utc": utc_str(datetime.now(timezone.utc)), "action": action, **details}
        with (self.regdir / LOG_FILE).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def log_event(self, action: str, details: dict[str, Any]) -> None:
        """A registry log line for something that changes no file, such as
        an override of the screening gate (D6)."""
        entry = {"at_utc": utc_str(datetime.now(timezone.utc)), "action": action, **details}
        with (self.regdir / LOG_FILE).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    REVIEW_SUBJECTS = ("stale_e6", "reprepare", "section11", "over_strip", "e8_e9",
                       "not_found", "poll", "first_publication")
    REVIEW_CAUSES = ("cleaning_rule", "content", "no_change", "other")

    def log_review(self, subject: str, ids: list[str], finding: str, cause: str,
                   note: Optional[str] = None) -> dict[str, Any]:
        """Record a review the protocol asks to be logged: stale E6 rows (D6),
        screened texts changed by reprepare (D20), the §6 reviews, the
        over-strip review, the E8 and E9 reviews (D4), not_found stories, the
        poll choice (D12) and the "first publication to review" rows (D6).
        Changes no file but the log."""
        errors = []
        if subject not in self.REVIEW_SUBJECTS:
            errors.append(f"subject must be one of {', '.join(self.REVIEW_SUBJECTS)}")
        if cause not in self.REVIEW_CAUSES:
            errors.append(f"cause must be one of {', '.join(self.REVIEW_CAUSES)}")
        if not finding or not finding.strip():
            errors.append("a finding is required")
        if not ids:
            errors.append("name at least one candidate, document or story reviewed")
        known = ({c.candidate_id for c in self.candidates} | {c.story_id for c in self.candidates}
                 | {t.document_id for t in self.texts} | {d.document_id for d in self.documents})
        unknown = [i for i in ids if i not in known]
        if unknown:
            errors.append(f"not in the registry: {', '.join(unknown[:10])}")
        if errors:
            raise RegistryError(errors)
        entry = {"subject": subject, "ids": list(ids), "finding": finding.strip(),
                 "cause": cause, "note": note}
        self.log_event("review", entry)
        return entry

    def reviews(self) -> list[dict[str, Any]]:
        return [e for e in self.log_entries() if e.get("action") == "review"]

    def log_entries(self) -> list[dict[str, Any]]:
        path = self.regdir / LOG_FILE
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()]

    # --- lookups --------------------------------------------------------------

    def _window(self, meeting_id: str) -> WindowRow:
        for w in self.windows:
            if w.meeting_id == meeting_id:
                return w
        raise KeyError(f"unknown meeting {meeting_id}")

    def candidate(self, key: str) -> CandidateRow:
        for c in self.candidates:
            if key in (c.candidate_id, c.story_id):
                return c
        raise KeyError(f"no candidate {key}")

    def _replace_candidate(self, new: CandidateRow) -> None:
        self.candidates = [new if c.candidate_id == new.candidate_id else c
                           for c in self.candidates]

    def _assign(self, ts: datetime) -> Optional[tuple[str, str]]:
        return assign(ts, self.windows)

    def _next_id(self, prefix: str, existing: Iterable[str], width: int) -> str:
        return f"{prefix}{self._next_number(prefix, existing):0{width}d}"

    @staticmethod
    def _next_number(prefix: str, existing: Iterable[str]) -> int:
        nums = [int(x[len(prefix):]) for x in existing]
        return max(nums) + 1 if nums else 1

    # --- mutations ------------------------------------------------------------

    @_atomic
    def add_query(self, **fields: Any) -> QueryRow:
        qid = self._next_id("Q", (q.query_id for q in self.queries), 4)
        self._window(str(fields["target_meeting_id"]))
        row = QueryRow.model_validate({"query_id": qid, **fields})
        self.queries.append(row)
        self.save("add_query", {"query_id": qid})
        return row

    def _place(self, records: list[dict[str, Any]]) -> list[Placement]:
        """The first-publication rule (D6) for new records, story by story:
        records sharing a chain_id are one story; a record without one is a
        story of its own. Grouping by base ID is automatic and final: if a
        coder later rejects a test-1 proposal, the record keeps its chain's
        meeting and period and is screened as its own row. Each record needs
        published_at_utc and may carry first_created (LSEG's firstCreated)."""
        stories: dict[str, list[int]] = defaultdict(list)
        for i, rec in enumerate(records):
            stories[rec.get("chain_id") or f"#{i}"].append(i)
        out: list[Optional[Placement]] = [None] * len(records)
        for idx in stories.values():
            versions = [(records[i].get("first_created"), records[i]["published_at_utc"])
                        for i in idx]
            for i, placement in zip(idx, place_story(versions, self._assign)):
                out[i] = placement
        return out  # type: ignore[return-value]

    @staticmethod
    def _new_candidate(cid: str, query_id: str, rec: dict[str, Any],
                       place: Placement) -> CandidateRow:
        return CandidateRow.model_validate({
            "candidate_id": cid, "query_id": query_id, "story_id": rec["story_id"],
            "chain_id": rec.get("chain_id"), "version_label": rec.get("version_label"),
            "headline": rec["headline"], "lead": rec.get("lead"),
            "published_at_utc": rec["published_at_utc"],
            "first_published_at_utc": place.story_first_published,
            "meeting_id": place.meeting_id, "period": place.period,
            "word_count": rec.get("word_count"),
            "status": Status.excluded if place.exclusion_code else Status.unscreened,
            "exclusion_code": place.exclusion_code,
            "urgency": rec.get("urgency"), "subject_codes": rec.get("subject_codes"),
            "ric_codes": rec.get("ric_codes"), "instance_of": rec.get("instance_of"),
            "first_publication_flags": " | ".join(
                f"{f.code}: {f.reason}" for f in place.flags) or None,
        })

    def _check_new_stories(self, records: list[dict[str, Any]]) -> None:
        """A new record may not join a story already in the registry: its
        placement would have to be worked out again for the stored rows."""
        chains = {c.chain_id for c in self.candidates if c.chain_id}
        joined = sorted({r["chain_id"] for r in records if r.get("chain_id") in chains})
        if joined:
            raise RegistryError([f"chain_id {c} is already in the registry; a story is "
                                 "imported with all its records at once" for c in joined[:10]])

    @_atomic
    def import_candidates(self, query_id: str, records: list[dict[str, Any]]
                          ) -> tuple[list[str], list[str]]:
        """records: dicts with story_id, headline, published_at_utc (with a
        time zone) and optionally lead, first_published_at_utc (LSEG's
        firstCreated), chain_id, version_label, word_count. Stories already
        in the registry are skipped. The first-publication rule (D6) places
        each story, or makes it E2."""
        if query_id not in {q.query_id for q in self.queries}:
            raise KeyError(f"unknown query {query_id}")
        known = {c.story_id for c in self.candidates}
        new, skipped = [], []
        too_long = [str(r["story_id"]) for r in records
                    if r.get("lead") and len(str(r["lead"])) > MAX_LEAD_CHARS]
        if too_long:
            # A lead typed or pasted by hand: a longer one is most likely a
            # whole article pasted in. Computed leads (register-texts) are
            # 150 words and are not limited.
            raise RegistryError([f"{sid}: lead longer than {MAX_LEAD_CHARS} characters; "
                                 "paste the lead only" for sid in too_long[:10]])
        for rec in records:
            sid = str(rec["story_id"]).strip()
            if sid in known:
                skipped.append(sid)
                continue
            first = rec.get("first_published_at_utc")
            new.append({**rec, "story_id": sid,
                        "published_at_utc": parse_utc(rec["published_at_utc"]),
                        "first_created": parse_utc(first) if first else None})
            known.add(sid)
        self._check_new_stories(new)
        n = self._next_number("C", (c.candidate_id for c in self.candidates))
        added = []
        for i, (rec, place) in enumerate(zip(new, self._place(new))):
            row = self._new_candidate(f"C{n + i:05d}", query_id, rec, place)
            self.candidates.append(row)
            added.append(row.candidate_id)
        self.save("import_candidates", {"query_id": query_id, "added": len(added),
                                        "skipped_known": len(skipped)})
        return added, skipped

    @_atomic
    def import_index(self, queries: list[dict[str, Any]], records: list[dict[str, Any]],
                     inputs: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """The whole API collection at once (§2), from registry/adapter.py.

        queries: one per day request, with the QueryRow fields except
        query_id, plus "day" (the Frankfurt date queried). records: one per
        story ID, with the import_candidates fields plus "day" (the day whose
        query returned it first), first_created, urgency, subject_codes,
        ric_codes and instance_of. inputs (hashes of the files read, the
        code's commit) goes into the log entry. Placement needs every record
        of a story, so the collection is imported in one step, and only once.

        IDs follow a fixed order, so a re-import of the same inputs gives the
        same IDs, and seeded draws over sorted IDs (D19, §6) can be repeated:
        queries by meeting, then day; candidates by the day of the query that
        first returned the story, then story ID.
        """
        if any(q.method is Method.api for q in self.queries):
            raise RegistryError(["the API collection is already imported"])
        ids = [r["story_id"] for r in records]
        errors = _duplicates("story_id in the import", ids)
        known = {c.story_id for c in self.candidates}
        errors += [f"{sid}: already in the registry" for sid in ids if sid in known][:10]
        if errors:
            raise RegistryError(errors)
        self._check_new_stories(records)

        n = self._next_number("Q", (q.query_id for q in self.queries))
        qid_of_day: dict[str, str] = {}
        for i, q in enumerate(sorted(queries, key=lambda q: (str(q["target_meeting_id"]),
                                                             q["day"]))):
            fields = {k: v for k, v in q.items() if k != "day"}
            row = QueryRow.model_validate({"query_id": f"Q{n + i:04d}", **fields})
            self.queries.append(row)
            qid_of_day[q["day"]] = row.query_id
        missing = sorted({r["day"] for r in records} - set(qid_of_day))
        if missing:
            raise RegistryError([f"stories from days without a query: {', '.join(missing[:10])}"])

        records = sorted(records, key=lambda r: (r["day"], r["story_id"]))
        n = self._next_number("C", (c.candidate_id for c in self.candidates))
        flags: Counter = Counter()
        for i, (rec, place) in enumerate(zip(records, self._place(records))):
            row = self._new_candidate(f"C{n + i:05d}", qid_of_day[rec["day"]], rec, place)
            self.candidates.append(row)
            flags.update(f.code for f in place.flags)
        report = {"queries": len(queries), "hits": sum(q["hits"] for q in queries),
                  "candidates": len(records),
                  "e2": sum(1 for c in self.candidates[-len(records):]
                            if c.exclusion_code is Code.E2) if records else 0,
                  "flags_per_record": dict(sorted(flags.items()))}
        self.save("import_index", {**report, "inputs": inputs or {}})
        return report

    @_atomic
    def apply_screening(self, decisions: list[dict[str, Any]],
                        sheet_sha256: Optional[str] = None) -> int:
        """Each decision: a candidate_id with either a doc_type (eligible) or an
        exclusion_code (excluded; E6 needs duplicate_of, E8 and E9 need a note).
        Rows with neither stay unscreened. All decisions apply, or none.

        A decision may also carry the version proposal the sheet showed
        (proposed_duplicate_of, proposal_test). Every row with a proposal or
        an E6 is recorded in the log entry of this change, with the coder's
        decision (see _version_decision). Proposals change as E6 marks are
        added, so these counts cannot be rebuilt afterwards (C11)."""
        changed, errors = 0, []
        decided: list[dict[str, Any]] = []
        version_log = [r for r in map(_version_decision, decisions) if r]
        for d in decisions:
            c = self.candidate(d["candidate_id"])
            where = f"{c.candidate_id} ({c.headline[:60]})"
            # The coder's judgement of a version proposal (C11): same or
            # different story; only on a row that showed a proposal.
            link = (d.get("link") or "").strip().lower()
            if link and link not in LINK_VALUES:
                errors.append(f"{where}: link must be same, different or blank, not {link!r}")
            if link and not (d.get("proposed_duplicate_of") or "").strip():
                errors.append(f"{where}: link is only for a row with a version proposal")
            doc_type = d.get("doc_type") or None
            code = d.get("exclusion_code") or None
            if doc_type is None and code is None:
                continue
            if c.status not in (Status.unscreened, Status.eligible,
                                Status.excluded) or c.rank is not None:
                errors.append(f"{where}: already ranked; use exclude-after-read")
                continue
            if c.exclusion_code is Code.E2:
                errors.append(f"{where}: outside every window (E2)")
                continue
            if doc_type and code:
                errors.append(f"{where}: give a doc_type or a code, not both")
                continue
            try:
                self._replace_candidate(c.changed(
                    status=Status.eligible if doc_type else Status.excluded,
                    doc_type=doc_type, exclusion_code=code,
                    duplicate_of=d.get("duplicate_of") or None,
                    # A given note replaces the old one (empty clears it).
                    note=(d["note"] or None) if "note" in d else c.note))
            except ValueError as exc:
                errors.append(f"{where}: {_short(exc)}")
                continue
            changed += 1
            # Every decision, as made: the current row may be decided again
            # later, so first decisions and their dates live only here (D19).
            decided.append({"candidate_id": c.candidate_id, "doc_type": doc_type,
                            "exclusion_code": code,
                            "duplicate_of": d.get("duplicate_of") or None})
        if errors:  # report every mistake in the sheet at once
            raise RegistryError(errors)
        # Logged with the save itself: written if and only if the sheet applies.
        self.save("apply_screening", {
            "changed": changed,
            # The file the decisions came from, so each can be traced to it (D19).
            "sheet_sha256": sheet_sha256,
            "decisions": decided,
            "version_outcomes": dict(sorted(
                Counter(r["outcome"] for r in version_log).items())),
            "version_decisions": version_log,
        })
        return changed

    def first_decisions(self) -> dict[str, dict[str, Any]]:
        """candidate_id -> its first screening decision and when it was made,
        from the apply_screening log entries (D19)."""
        first: dict[str, dict[str, Any]] = {}
        for entry in self.log_entries():
            if entry.get("action") != "apply_screening":
                continue
            for d in entry.get("decisions", []):
                first.setdefault(d["candidate_id"], {**d, "at_utc": entry["at_utc"]})
        return first

    def _group(self, meeting_id: str, period: str) -> list[CandidateRow]:
        return [c for c in self.candidates
                if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id
                and c.period is not None and c.period.value == period]

    def _apply_ranks(self, meeting_id: str, period: str, ordered_ids: list[str]) -> None:
        group = self._group(meeting_id, period)
        if any(c.status is Status.unscreened for c in group):
            raise RegistryError([f"{meeting_id} {period}: screening is not complete"])
        if any(c.rank is not None for c in group):
            raise RegistryError([f"{meeting_id} {period}: already ranked"])
        eligible = {c.candidate_id for c in group if c.status is Status.eligible}
        if set(ordered_ids) != eligible or len(ordered_ids) != len(eligible):
            raise RegistryError([f"{meeting_id} {period}: ranking must list each eligible row once"])
        for r, cid in enumerate(ordered_ids, start=1):
            # Temporary status; _recompute() sets the real one.
            self._replace_candidate(self.candidate(cid).changed(status=Status.other_eligible, rank=r))

    @_atomic
    def set_ranks(self, meeting_id: str, period: str, ordered_ids: list[str]) -> None:
        """Store a given order for one meeting and period (used by tests)."""
        self._apply_ranks(meeting_id, period, ordered_ids)
        self.save("set_ranks", {"meeting_id": meeting_id, "period": period, "n": len(ordered_ids)})

    @_atomic
    def rank_meeting(self, meeting_id: str) -> dict[str, list[str]]:
        """Rank both periods of a meeting (D7): both or neither. A period with
        no eligible story is skipped."""
        self._window(meeting_id)
        done: dict[str, list[str]] = {}
        already = []
        for period in ("main", "quiet"):
            group = self._group(meeting_id, period)
            eligible = [c for c in group if c.status is Status.eligible]
            if any(c.rank is not None for c in group):
                if eligible or any(c.status is Status.unscreened for c in group):
                    raise RegistryError([f"{meeting_id} {period}: already ranked; stories "
                                         "screened after ranking cannot be added to the order"])
                already.append(period)
                continue
            if not eligible:
                if any(c.status is Status.unscreened for c in group):
                    raise RegistryError([f"{meeting_id} {period}: screening is not complete"])
                continue
            order = [c.candidate_id for c in ranking.rank(eligible, meeting_id, period)]
            self._apply_ranks(meeting_id, period, order)
            done[period] = order
        if not done:
            raise RegistryError([f"{meeting_id}: already ranked ({', '.join(already)})" if already
                                 else f"{meeting_id}: nothing to rank (no eligible stories)"])
        self.save("rank_meeting", {"meeting_id": meeting_id, "seed": ranking.SEED,
                                   **{p: len(ids) for p, ids in done.items()}})
        return done

    def version_proposals(self, meeting_id: str,
                          include_ranked: bool = False) -> list[ranking.VersionProposal]:
        """Version suggestions (D6) for a meeting that are not applied yet."""
        rows = ranking.open_rows_for_grouping(self.candidates, meeting_id, include_ranked)
        # Templates are judged on every candidate, across all meetings, so a
        # series crossing a window boundary is still recognised (D6).
        recurring = ranking.recurring_templates(self.candidates)
        out = []
        for p in ranking.propose_versions(rows, self._assign, recurring):
            c = self.candidate(p.candidate_id)
            if not (c.exclusion_code is Code.E6 and c.duplicate_of == p.keep):
                out.append(p)
        return out

    def kept_version(self, candidate_id: str) -> str:
        """The end of a candidate's duplicate_of chain: the version kept."""
        seen = set()
        c = self.candidate(candidate_id)
        while c.exclusion_code is Code.E6 and c.duplicate_of and c.candidate_id not in seen:
            seen.add(c.candidate_id)
            c = self.candidate(c.duplicate_of)
        return c.candidate_id

    def unsettled_version_proposals(self, meeting_id: str, include_ranked: bool = False
                                    ) -> list[ranking.VersionProposal]:
        """Version proposals still to settle (validate, W12, rank, export). A row is settled
        when it is E6 and its chain ends at the same kept version as the
        proposed one's: an earlier version marked E6 of a later one (D6)."""
        return [p for p in self.version_proposals(meeting_id, include_ranked)
                if not (self.candidate(p.candidate_id).exclusion_code is Code.E6
                        and self.kept_version(p.candidate_id) == self.kept_version(p.keep))]

    def text_gaps(self) -> list[CandidateRow]:
        """Candidates without a body registered as ok or empty. Screening
        waits until there are none: the prefix templates of D6 test 3 are
        judged on every candidate's text."""
        # A story the archive does not hold is a final answer too, once it was
        # given on two different days (D4).
        nf_days = not_found_days(self.root)
        done = {t.story_id for t in self.texts
                if t.fetch_status in (FetchStatus.ok, FetchStatus.empty)
                or (t.fetch_status is FetchStatus.not_found and len(nf_days[t.story_id]) >= 2)}
        return [c for c in self.candidates if c.story_id not in done]

    def stale_e6(self) -> list[dict[str, Any]]:
        """Confirmed E6 rows whose pair the rule no longer proposes (D6):
        after the remaining texts came in, after reprepare, or because the
        coder marked them by hand. A row whose duplicate_of chain ends at the
        same kept version as its proposed version's is settled, not listed.
        Each listed row is to be reviewed, and the review logged (a new
        screening decision is logged by apply-screening)."""
        recurring = ranking.recurring_templates(self.candidates)
        last_outcome: dict[str, str] = {}
        for entry in self.log_entries():
            for d in entry.get("version_decisions", []):
                last_outcome[d["candidate_id"]] = d["outcome"]
        out = []
        for mid in sorted({c.meeting_id.isoformat() for c in self.candidates
                           if c.exclusion_code is Code.E6 and c.meeting_id}):
            rows = ranking.open_rows_for_grouping(self.candidates, mid, include_ranked=True)
            proposed = {p.candidate_id: p for p in
                        ranking.propose_versions(rows, self._assign, recurring)}
            for c in rows:
                if c.exclusion_code is not Code.E6:
                    continue
                p = proposed.get(c.candidate_id)
                # Settled when the row's chain ends at the proposed version's
                # kept version: E6 of a later version of the same story (55ecc31).
                if p is not None and self.kept_version(c.candidate_id) == self.kept_version(p.keep):
                    continue
                out.append({"candidate_id": c.candidate_id, "meeting_id": mid,
                            "duplicate_of": c.duplicate_of,
                            "now_proposed": p.keep if p else None,
                            "outcome_when_screened": last_outcome.get(c.candidate_id)})
        return out

    def to_download(self, meeting_id: str) -> list[CandidateRow]:
        """Ranked stories whose text is still missing: selected and reserve in
        the main period, selected in the quiet period."""
        have = {d.story_id for d in self.documents}
        rows = []
        for period, wanted in (("main", {Status.selected, Status.reserve}),
                               ("quiet", {Status.selected})):
            group = sorted((c for c in self._group(meeting_id, period) if c.rank is not None),
                           key=lambda c: c.rank)
            rows += [c for c in group if c.status in wanted and c.story_id not in have]
        return rows

    @_atomic
    def add_document(self, key: str, url: Optional[str] = None,
                     note: Optional[str] = None) -> DocumentRow:
        """Register a ranked story as a document (§2). Its body is the
        one already registered in texts.csv: nothing is copied or downloaded
        again, and the hash, word count, path and retrieval time are those
        of its texts.csv row (§2). A note, such as why a story below the
        reserve is registered, goes to the log entry."""
        c = self.candidate(key)
        if c.status not in RANKED_STATUSES:
            raise RegistryError([f"{c.candidate_id}: status {c.status.value}; only ranked rows "
                                 "become documents"])
        doc_id = document_id_for(c.story_id)
        if any(d.document_id == doc_id for d in self.documents):
            raise RegistryError([f"{doc_id}: document already registered"])
        t = self._texts_by_story().get(c.story_id)
        if t is None or t.fetch_status is not FetchStatus.ok:
            state = "no registered body" if t is None else f"its body is {t.fetch_status.value}"
            raise RegistryError([f"{c.candidate_id}: {state}; run the story stage and "
                                 "register-texts first"])
        row = DocumentRow.model_validate({
            **self._document_derived(c), "document_id": doc_id, "story_id": c.story_id,
            "url": url})
        self.documents.append(row)
        self.save("add_document", {"document_id": doc_id, "candidate_id": c.candidate_id,
                                   **({"note": note} if note else {})})
        return row

    @_atomic
    def add_documents(self, meeting_id: str, to_rank: Optional[int] = None) -> list[DocumentRow]:
        """add_document for every ranked story of a meeting still to register,
        in one save: the selected and reserve stories (to_download), or, with
        to_rank, every story ranked up to that rank in either period and not
        excluded after reading. The model-only runs need ranks beyond ten: the
        volume control (D7) and the SMA re-selection check (D7)."""
        if to_rank is None:
            todo = self.to_download(meeting_id)
        else:
            have = {d.story_id for d in self.documents}
            todo = sorted((c for c in self.candidates
                           if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id
                           and c.rank is not None and c.rank <= to_rank
                           and c.status is not Status.excluded and c.story_id not in have),
                          key=lambda c: (c.period.value, c.rank))
        rows = []
        for c in todo:
            t = self._texts_by_story().get(c.story_id)
            if t is None or t.fetch_status is not FetchStatus.ok:
                raise RegistryError([f"{c.candidate_id}: no stored body; run the story stage "
                                     "and register-texts first"])
            rows.append(DocumentRow.model_validate({
                **self._document_derived(c), "document_id": document_id_for(c.story_id),
                "story_id": c.story_id, "url": None}))
        self.documents.extend(rows)
        self.save("add_documents", {"meeting_id": meeting_id, "to_rank": to_rank,
                                    "added": len(rows)})
        return rows

    @_atomic
    def add_listed_documents(self, keys: list[str], note: str) -> list[DocumentRow]:
        """add_document for the listed ranked stories, in one save, with one
        note for all (the model-only sets: the volume control and the SMA
        check, D7). Refused as a whole if any is not ranked, is excluded, is
        already a document, or has no stored body."""
        have = {d.story_id for d in self.documents}
        rows, problems, ids = [], [], []
        for key in keys:
            c = self.candidate(key)
            t = self._texts_by_story().get(c.story_id)
            if c.rank is None or c.status not in RANKED_STATUSES or c.status is Status.excluded:
                problems.append(f"{c.candidate_id}: status {c.status.value}; only ranked, "
                                "not excluded rows become documents")
            elif c.story_id in have:
                problems.append(f"{c.candidate_id}: document already registered")
            elif t is None or t.fetch_status is not FetchStatus.ok:
                problems.append(f"{c.candidate_id}: no stored body")
            else:
                rows.append(DocumentRow.model_validate({
                    **self._document_derived(c), "document_id": document_id_for(c.story_id),
                    "story_id": c.story_id, "url": None}))
                ids.append(c.candidate_id)
                have.add(c.story_id)
        if problems:
            raise RegistryError(problems)
        self.documents.extend(rows)
        self.save("add_documents", {"note": note, "candidate_ids": ids, "added": len(rows)})
        return rows

    # --- texts (D13, D20) ----------------------------------------------------------

    def _text_row(self, story_id: str, line: dict[str, Any]) -> tuple[TextRow, dict[str, Any]]:
        """The texts.csv row of one requested story, from its last fetch log
        line and its stored file, with the candidate fields to fill."""
        doc_id = document_id_for(story_id)
        status = FetchStatus(line["outcome"])
        raw_path = f"corpus/raw/{doc_id}.html"
        path = self.root / raw_path
        base = {"document_id": doc_id, "story_id": story_id, "retrieved_at_utc": line["time"],
                "fetch_status": status, "cleaning_version": cleaning_version()}
        if status in NO_BODY:
            if path.exists():
                raise RegistryError([f"{story_id}: last request {status.value}, but {raw_path} exists"])
            return TextRow.model_validate(base), {"lead": None, "word_count": None}
        if not path.exists():
            raise RegistryError([f"{story_id}: fetch log says {status.value}, but {raw_path} is missing"])
        fields = prepare(path)
        cand = {"lead": fields.pop("lead"), "word_count": fields.pop("word_count")}
        return TextRow.model_validate({**base, "raw_path": raw_path, **fields}), cand

    @_atomic
    def register_texts(self) -> dict[str, Any]:
        """Register every requested body (D20): one texts.csv row per
        candidate in the fetch log, with the hash and D20 fields computed
        here from the file, and candidates.lead and word_count filled.

        Rows already registered as ok or empty are kept: raw files are never
        edited. A failed row is replaced once a later request succeeded.
        Candidates not yet requested get no row."""
        last = last_story_requests(self.root)
        by_story = {c.story_id: c for c in self.candidates}
        unknown = sorted(set(last) - set(by_story))
        if unknown:
            raise RegistryError([f"{s}: in the fetch log but not a candidate" for s in unknown[:10]])
        have = {t.story_id: t for t in self.texts}
        counts: Counter = Counter()
        for sid, line in sorted(last.items()):
            old = have.get(sid)
            if old is not None and old.fetch_status not in NO_BODY:
                counts["already_registered"] += 1
                continue
            if old is not None and line["outcome"] == old.fetch_status.value:
                counts[f"still_{old.fetch_status.value}"] += 1
                continue
            row, cand = self._text_row(sid, line)
            self.texts = [t for t in self.texts if t.story_id != sid] + [row]
            self._replace_candidate(by_story[sid].changed(**cand))
            counts[row.fetch_status.value] += 1
        self.texts.sort(key=lambda t: t.document_id)
        report = {**dict(sorted(counts.items())),
                  "not_requested": sum(1 for s in by_story if s not in last),
                  "cleaning_version": cleaning_version(),
                  "fetch_log_sha256": (sha256_file(self.root / FETCH_LOG)
                                       if (self.root / FETCH_LOG).exists() else None)}
        self.save("register_texts", report)
        return report

    @_atomic
    def reprepare(self) -> dict[str, Any]:
        """Run D20 again on every stored body: rewrite the D20
        fields, candidates.lead and word_count, and the cleaning version.

        Lists every screened candidate whose screening_text changed; those
        decisions are to be reviewed (D20). A word count that falls under 100
        on a row screened in is refused by the registry's E5 check."""
        old_versions = sorted({t.cleaning_version for t in self.texts})
        by_story = {c.story_id: c for c in self.candidates}
        changed_fields, changed_screened = 0, []
        new_texts = []
        for t in self.texts:
            if t.fetch_status in NO_BODY:
                new_texts.append(t.changed(cleaning_version=cleaning_version()))
                continue
            fields = prepare(self.root / t.raw_path)
            cand = {"lead": fields.pop("lead"), "word_count": fields.pop("word_count")}
            if fields["sha256"] != t.sha256:
                raise RegistryError([f"{t.document_id}: raw file changed since it was registered"])
            new = t.changed(cleaning_version=cleaning_version(), **fields)
            if any(getattr(new, f) != getattr(t, f) for f in D20_FIELDS):
                changed_fields += 1
            c = by_story[t.story_id]
            if c.lead != cand["lead"] and c.status is not Status.unscreened \
                    and c.exclusion_code is not Code.E2:
                changed_screened.append(c.candidate_id)
            self._replace_candidate(c.changed(**cand))
            new_texts.append(new)
        self.texts = new_texts
        report = {"from_versions": old_versions, "to_version": cleaning_version(),
                  "rows": len(self.texts), "rows_with_changed_d20_fields": changed_fields,
                  "screened_with_changed_screening_text": sorted(changed_screened)}
        self.save("reprepare", report)
        return report

    # --- an adopted §5 rule (never run) --------------------------------------------

    @_atomic
    def apply_rule10(self, policy_codes: set[str], equity_ric: str,
                     protocol_version: str) -> dict[str, Any]:
        """Apply an adopted §5 rule: E3 with the fixed note on every candidate
        still unscreened that the rule matches, outside the three test
        meetings. Refused unless the rule is adopted on those meetings. Never
        through a sheet, so these rows are never first decisions (D19)."""
        import re

        from . import analyses

        test = analyses.rule10(self, policy_codes, equity_ric, analyses.RULE10_TEST_MEETINGS)
        if not test["adopted"]:
            raise RegistryError(["the §5 rule is not adopted on its test meetings: "
                                 + "; ".join(f"{m}: {v['eligible_lost']} eligible lost, "
                                             f"{v['unscreened_among_removed']} unscreened"
                                             for m, v in test["meetings"].items())])
        ric = re.compile(equity_ric)
        excluded = []
        for c in list(self.candidates):
            if (c.status is Status.unscreened and c.meeting_id is not None
                    and c.meeting_id.isoformat() not in analyses.RULE10_TEST_MEETINGS
                    and analyses.rule10_matches(c, policy_codes, ric)):
                self._replace_candidate(c.changed(status=Status.excluded, exclusion_code=Code.E3,
                                                  note=analyses.RULE10_NOTE))
                excluded.append(c.candidate_id)
        report = {"policy_codes": sorted(policy_codes), "equity_ric": equity_ric,
                  "protocol_version": protocol_version, "test": test,
                  "excluded": len(excluded), "candidates": excluded}
        self.save("apply_rule10", report)
        return report

    # --- automatic E5 (D4) --------------------------------------------------------------

    def e5_decision(self, c: CandidateRow, t: Optional[TextRow]) -> tuple[Optional[str], str]:
        """(note, reason): the automatic E5 note for one candidate, or None
        with the reason it is left to the coder (D4, guards fixed in v1.0)."""
        if t is None or t.fetch_status is FetchStatus.failed:
            return None, "no body registered"
        opening = " ".join((c.lead or "").split()[:E5_PATTERN_WORDS])
        if E5_WITHDRAWAL.search(c.headline) or E5_WITHDRAWAL.search(opening) \
                or E5_WITHDRAWAL.search(t.update_note or ""):
            return None, "withdrawal pattern"
        if c.urgency == 1:
            # An alert is a one-line flash headline and E5 means "not text" (D4).
            # In the new archive format an urgency-1 record can carry the whole
            # article; such a row goes to the coder (deviation from v1.0's D4
            # wording, logged 07.11.2026).
            if t.fetch_status is FetchStatus.ok and (t.body_word_count or 0) >= MIN_WORDS:
                return None, "alert with a full text"
            return f"{AUTO_E5}: alert (urgency 1)", ""
        if t.fetch_status is not FetchStatus.ok:
            return None, f"story {t.fetch_status.value}"           # empty or not_found: E5 or E7
        words = t.body_word_count or 0
        if words == 0:
            return None, "story with 0 words"                     # a graphic (E5) or no text (E7)
        if words >= MIN_WORDS:
            return None, ""
        if (t.raw_word_count or 0) >= MIN_WORDS:
            return None, "under 100 words only after cleaning"
        return f"{AUTO_E5}: {words} words", ""

    def _e5_order_checked(self) -> None:
        """assign-e5 runs after register-texts and §6, and again after any
        reprepare: a section11 run must follow the last of those."""
        last = {}
        for i, e in enumerate(self.log_entries()):
            last[e.get("action")] = i
        prep = max((last[a] for a in ("register_texts", "reprepare") if a in last), default=None)
        if prep is None:
            raise RegistryError(["no register-texts in the log: run it first"])
        if last.get("section11", -1) < prep:
            raise RegistryError(["run section11 (and its fixes) after the last register-texts "
                                 "or reprepare, then assign-e5"])

    @_atomic
    def assign_e5(self) -> dict[str, Any]:
        """E5 by the registry, as E2 is (D4): alerts, and stories of 1-99
        words, on candidates still unscreened. Left to the coder: empty and
        not-found stories, rows matching the withdrawal pattern, and stories
        under 100 words only after cleaning. A row made E5 here that no
        longer qualifies (after reprepare) is unscreened again. Never through
        a sheet, so these rows are never first decisions (D19)."""
        self._e5_order_checked()
        texts = {t.story_id: t for t in self.texts}
        assigned, lifted, skipped = [], [], defaultdict(list)
        for c in list(self.candidates):
            if c.meeting_id is None:
                continue
            auto = c.exclusion_code is Code.E5 and (c.note or "").startswith(AUTO_E5)
            if not (c.status is Status.unscreened or auto):
                continue
            note, reason = self.e5_decision(c, texts.get(c.story_id))
            if reason:
                skipped[reason].append(c.candidate_id)
            if note and not auto:
                self._replace_candidate(c.changed(status=Status.excluded, exclusion_code=Code.E5,
                                                  note=note))
                assigned.append(c.candidate_id)
            elif note and auto and note != c.note:
                self._replace_candidate(c.changed(note=note))
            elif not note and auto:
                self._replace_candidate(c.changed(status=Status.unscreened, exclusion_code=None,
                                                  note=None))
                lifted.append(c.candidate_id)
        report = {"assigned": len(assigned), "lifted": len(lifted),
                  "auto_e5_total": sum(1 for c in self.candidates if c.exclusion_code is Code.E5
                                       and (c.note or "").startswith(AUTO_E5)),
                  "left_to_coder": {k: len(v) for k, v in sorted(skipped.items())},
                  "pattern": E5_WITHDRAWAL.pattern,
                  "candidates": assigned, "lifted_candidates": lifted,
                  # Every row left to the coder, by reason: the withdrawal-pattern
                  # rows are where the E9 sweep starts (D4).
                  "skipped_candidates": {k: v for k, v in sorted(skipped.items())}}
        self.save("assign_e5", report)
        return report

    # --- coding text (D13) ------------------------------------------------

    @property
    def coding_dir(self) -> Path:
        return self.root / "coding"

    def _coding_record(self, d: DocumentRow) -> dict:
        c = self.candidate(d.story_id)
        return coding.document_record(
            d.document_id, c.headline, (self.root / d.raw_path).read_text(encoding="utf-8"),
            cleaning_version(), utc_str(datetime.now(timezone.utc)))

    @_atomic
    def build_coding_texts(self, meeting_id: Optional[str] = None,
                           document_ids: Optional[list[str]] = None) -> dict[str, Any]:
        """Build the coding text of every document (or of one meeting's, or
        of the given documents only, such as the pilot's):
        THESIS_DATA/coding/{document_id}.json with the numbered sentences,
        coding/views/{document_id}.txt for coders and model, and
        documents.coding_text_sha256. The split is made once: a document
        whose coding text (headline, sentences, headings) would now differ is
        refused, not rebuilt (D13)."""
        built, kept, errors = 0, 0, []
        if document_ids is not None:
            unknown = set(document_ids) - {d.document_id for d in self.documents}
            if unknown:
                raise RegistryError([f"{x}: not a registered document" for x in sorted(unknown)])
        new_docs = []
        views = self.coding_dir / "views"
        for d in self.documents:
            if (meeting_id and d.meeting_id.isoformat() != meeting_id) or (
                    document_ids is not None and d.document_id not in document_ids):
                new_docs.append(d)
                continue
            record = self._coding_record(d)
            if d.coding_text_sha256 is not None:
                if d.coding_text_sha256 != record["sha256"]:
                    errors.append(f"{d.document_id}: its coding text would change; the split "
                                  "is made once (D13), so this needs a decision")
                kept += 1
                new_docs.append(d)
                continue
            views.mkdir(parents=True, exist_ok=True)
            for path, text in ((self.coding_dir / f"{d.document_id}.json",
                                json.dumps(record, ensure_ascii=False, indent=1)),
                               (views / f"{d.document_id}.txt", coding.view(record))):
                tmp = path.with_name(path.name + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                os.replace(tmp, path)
            new_docs.append(d.changed(coding_text_sha256=record["sha256"]))
            built += 1
        if errors:
            raise RegistryError(errors)
        self.documents = new_docs
        report = {"meeting_id": meeting_id,
                  **({"document_ids": sorted(document_ids)} if document_ids is not None else {}),
                  "built": built, "already_built": kept,
                  "pysbd": coding.PYSBD_VERSION, "cleaning_version": cleaning_version()}
        self.save("build_coding_texts", report)
        return report

    @_atomic
    def exclude_after_read(self, key: str, code: str, note: Optional[str] = None,
                           duplicate_of: Optional[str] = None) -> Optional[str]:
        """D8: exclude a ranked story after reading its full text. If it was
        selected, the next one in rank order takes its place. Returns the
        replacement's candidate_id, if any.

        As E6, the E6 rows that named this row as their kept version are
        re-pointed to the new kept version (D6: every earlier version is E6
        of the latest); their code and first decisions stay. Refused if the
        new links would move any record to another meeting or period."""
        c = self.candidate(key)
        if c.status not in RANKED_STATUSES:
            raise RegistryError([f"{c.candidate_id}: only a ranked row can be excluded after reading"])
        was_selected = c.status is Status.selected
        before = self._selected_ids(c)
        placed = {x.candidate_id: (x.meeting_id, x.period) for x in self.candidates}
        self._replace_candidate(c.changed(status=Status.excluded, exclusion_code=code,
                                          duplicate_of=duplicate_of, note=note or c.note))
        repointed = []
        if code == Code.E6.value and duplicate_of:
            for x in list(self.candidates):
                if x.exclusion_code is Code.E6 and x.duplicate_of == c.candidate_id:
                    self._replace_candidate(x.changed(duplicate_of=duplicate_of))
                    repointed.append({"candidate_id": x.candidate_id, "old_duplicate_of": c.candidate_id,
                                      "new_duplicate_of": duplicate_of})
        self._recompute()
        moved = sorted(x.candidate_id for x in self.candidates
                       if (x.meeting_id, x.period) != placed[x.candidate_id])
        if moved:
            raise RegistryError([f"{c.candidate_id}: the new link would move {', '.join(moved)} "
                                 "to another meeting or period"])
        entered = sorted(self._selected_ids(c) - before)
        replacement = None
        if was_selected and entered:
            replacement = entered[0]
            self._replace_candidate(self.candidate(replacement).changed(replaces=c.candidate_id))
        self.save("exclude_after_read", {"candidate_id": c.candidate_id, "code": code,
                                         "duplicate_of": duplicate_of, "note": note,
                                         "replacement": replacement, "repointed": repointed})
        return replacement

    @_atomic
    def add_poll(self, meeting_id: str, source_file: Optional[Path], retrieved_at: Optional[datetime],
                 story_id: str, headline: str, published_at_utc: datetime,
                 n_hike: Optional[int], n_hold: Optional[int], n_cut: Optional[int],
                 sizes: Optional[str] = None, note: Optional[str] = None,
                 respondents: Optional[int] = None, majority: Optional[str] = None) -> PollRow:
        """Record a meeting's poll (D12). A count the story does not state is
        None and stored empty, never 0. respondents: the total the story gives
        (n_respondents); without it, the sum of the counts. majority: for a
        story that states the majority view but no counts (a note is
        required). The modal outcome follows schema.poll_modal. The body must be that story's own
        stored body: corpus/raw/{document_id}.html (the candidate list) or
        corpus/poll_bodies/{document_id}.html (the poll stage, the default
        without source_file), copied unchanged. Anything else is refused, as
        is a body without text. The retrieval time is that body's last
        successful request in the fetch log, unless retrieved_at is given."""
        self._window(meeting_id)
        if majority is not None and any(n is not None for n in (n_hike, n_hold, n_cut)):
            raise RegistryError(["--majority is for a story that states no counts"])
        try:
            modal = poll_modal(n_hike, n_hold, n_cut, respondents if respondents is not None else (
                n_hike + n_hold + n_cut if None not in (n_hike, n_hold, n_cut) else None),
                Modal(majority) if majority else None, note)
        except ValueError as e:
            raise RegistryError([f"{meeting_id}: {e}"]) from None
        if source_file is not None and self.root.resolve() not in source_file.resolve().parents:
            raise RegistryError([f"{source_file} is outside the data folder {self.root}; "
                                 "store the poll text there first (D13)"])
        if any(p.meeting_id.isoformat() == meeting_id for p in self.polls):
            raise RegistryError([f"{meeting_id}: poll row already exists"])
        doc = document_id_for(story_id)
        raw_body = self.root / "corpus" / "raw" / f"{doc}.html"
        poll_body = self.root / "corpus" / "poll_bodies" / f"{doc}.html"
        if source_file is None:
            source_file = poll_body
            if not source_file.exists():
                raise RegistryError([f"{story_id}: no stored poll body at {source_file}; "
                                     "give the candidate's body with --file corpus/raw/"
                                     f"{doc}.html"])
        if source_file.resolve() == raw_body.resolve():
            stage = "story"
        elif source_file.resolve() == poll_body.resolve():
            stage = "poll"
        else:
            raise RegistryError([f"{source_file} is not the stored body of {story_id}: only "
                                 f"corpus/raw/{doc}.html or corpus/poll_bodies/{doc}.html (D12)"])
        if not source_file.exists():
            raise RegistryError([f"{source_file} does not exist"])
        if retrieved_at is None:
            line = (last_story_requests(self.root).get(story_id) if stage == "story"
                    else last_poll_request(self.root, story_id))
            if line is None or line["outcome"] != "ok":
                raise RegistryError([f"{story_id}: no successful {stage} request in the fetch log"])
            retrieved_at = parse_utc(line["time"])
        hit = self._assign(parse_utc(published_at_utc))
        target = self.root / "corpus" / "polls" / f"{meeting_id}.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise RegistryError([f"{target} already exists"])
        # A data file or link item has no text and is not the poll (D12): the
        # topic route's stored bodies are such items, so the poll comes from
        # the candidate list (--file corpus/raw/{document_id}.html).
        if story_text.parse_story(source_file.read_text(encoding="utf-8"))["body_word_count"] == 0:
            raise RegistryError([f"{source_file} has no text (a data file or link item, not the "
                                 "poll, D12); give the poll story's body from the candidate "
                                 "list with --file corpus/raw/<document_id>.html"])
        shutil.copyfile(source_file, target)
        try:
            row = self._poll_row(meeting_id, target, retrieved_at, story_id, headline,
                                 published_at_utc, hit, n_hike, n_hold, n_cut, sizes, note,
                                 respondents, modal)
            self.polls.append(row)
            self.save("add_poll", {"meeting_id": meeting_id})
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return row

    def _poll_row(self, meeting_id, target, retrieved_at, story_id, headline,
                  published_at_utc, hit, n_hike, n_hold, n_cut, sizes, note,
                  respondents, modal) -> PollRow:
        complete = None not in (n_hike, n_hold, n_cut)
        return PollRow.model_validate({
            "meeting_id": meeting_id, "poll_status": PollStatus.found,
            "story_id": story_id, "headline": headline, "published_at_utc": published_at_utc,
            "in_quiet_period": bool(hit and hit[1] == "quiet"),
            "n_respondents": (respondents if respondents is not None
                              else n_hike + n_hold + n_cut if complete else None),
            "n_hike": n_hike, "n_hold": n_hold, "n_cut": n_cut, "sizes": sizes,
            "modal": modal, "retrieved_at_utc": retrieved_at,
            "raw_path": target.relative_to(self.root).as_posix(),
            "sha256": sha256_file(target), "note": note,
        })

    @_atomic
    def append_poll_note(self, meeting_id: str, text: str) -> PollRow:
        """Append text to a poll row's note ("; " between), and log poll_note
        with the old and new note. Nothing else changes."""
        if not text or not text.strip():
            raise RegistryError(["give the text to append"])
        rows = [i for i, p in enumerate(self.polls) if p.meeting_id.isoformat() == meeting_id]
        if not rows:
            raise RegistryError([f"{meeting_id}: no poll row"])
        old = self.polls[rows[0]].note
        new = f"{old}; {text.strip()}" if old else text.strip()
        self.polls[rows[0]] = self.polls[rows[0]].changed(note=new)
        self.save("poll_note", {"meeting_id": meeting_id, "old_note": old, "new_note": new})
        return self.polls[rows[0]]

    @_atomic
    def record_no_poll(self, meeting_id: str, note: Optional[str] = None) -> PollRow:
        self._window(meeting_id)
        if any(p.meeting_id.isoformat() == meeting_id for p in self.polls):
            raise RegistryError([f"{meeting_id}: poll row already exists"])
        row = PollRow.model_validate({"meeting_id": meeting_id,
                                      "poll_status": PollStatus.none, "note": note})
        self.polls.append(row)
        self.save("record_no_poll", {"meeting_id": meeting_id})
        return row

    # --- derived fields -------------------------------------------------------

    def _story_members(self) -> dict[str, list[CandidateRow]]:
        """candidate_id -> every record of its story (D6): the records sharing
        a story base ID (chain_id), joined by the E6 links the coder
        confirmed. Worked out fresh each time, so removing an E6 mark undoes
        its effect. The base-ID part does not depend on screening: rejecting
        a test-1 proposal leaves the record in its chain's story, so its
        meeting and period do not move."""
        parent = {c.candidate_id: c.candidate_id for c in self.candidates}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        first_of_chain: dict[str, str] = {}
        for c in self.candidates:
            if c.chain_id:
                other = first_of_chain.setdefault(c.chain_id, c.candidate_id)
                parent[find(c.candidate_id)] = find(other)
            if c.duplicate_of in parent:
                parent[find(c.candidate_id)] = find(c.duplicate_of)
        groups: dict[str, list[CandidateRow]] = defaultdict(list)
        for c in self.candidates:
            groups[find(c.candidate_id)].append(c)
        return {c.candidate_id: groups[find(c.candidate_id)] for c in self.candidates}

    def _story_first(self, members: Optional[dict[str, list[CandidateRow]]] = None
                     ) -> dict[str, datetime]:
        """candidate_id -> when its story was first published (D6): the
        earliest first publication among the story's records."""
        members = members if members is not None else self._story_members()
        earliest: dict[int, datetime] = {}
        for group in members.values():
            if id(group) not in earliest:
                earliest[id(group)] = min(m.first_published_at_utc for m in group)
        return {cid: earliest[id(group)] for cid, group in members.items()}

    def _groups(self) -> dict[tuple[str, str], list[CandidateRow]]:
        groups: dict[tuple[str, str], list[CandidateRow]] = defaultdict(list)
        for c in self.candidates:
            if c.meeting_id is not None and c.period is not None:
                groups[(c.meeting_id.isoformat(), c.period.value)].append(c)
        return groups

    def _selected_ids(self, c: CandidateRow) -> set[str]:
        key = (c.meeting_id.isoformat(), c.period.value)
        return {x.candidate_id for x in self._groups()[key] if x.status is Status.selected}

    @staticmethod
    def _expected_statuses(group: list[CandidateRow]) -> dict[str, Status]:
        """D7: of the ranked rows not excluded, the top 10 are selected, the
        next RESERVE[period] are reserve, the rest other_eligible."""
        ranked = sorted((c for c in group if c.rank is not None
                         and c.status is not Status.excluded), key=lambda c: c.rank)
        period = group[0].period.value
        out = {}
        for i, c in enumerate(ranked):
            out[c.candidate_id] = (Status.selected if i < CAP else
                                   Status.reserve if i < CAP + RESERVE[period] else
                                   Status.other_eligible)
        return out

    def _recompute(self) -> None:
        first = self._story_first()
        for c in list(self.candidates):
            if c.exclusion_code is Code.E2 or c.rank is not None:
                continue  # E2 rows have no window; ranked rows never move
            hit = self._assign(first[c.candidate_id])
            mine = (c.meeting_id.isoformat(), c.period.value) if c.meeting_id else None
            if hit is not None and hit != mine:
                self._replace_candidate(c.changed(meeting_id=hit[0], period=hit[1]))
        for group in self._groups().values():
            for cid, status in self._expected_statuses(group).items():
                c = self.candidate(cid)
                if c.status is not status:
                    self._replace_candidate(c.changed(
                        status=status, replaces=c.replaces if status is Status.selected else None))
        by_story = {c.story_id: c for c in self.candidates}
        texts = self._texts_by_story()
        self.documents = [d.changed(**self._document_derived(by_story[d.story_id], texts))
                          if d.story_id in by_story and d.story_id in texts else d
                          for d in self.documents]

    def _texts_by_story(self) -> dict[str, TextRow]:
        return {t.story_id: t for t in self.texts}

    def _document_derived(self, c: CandidateRow,
                          texts: Optional[dict[str, TextRow]] = None) -> dict[str, Any]:
        group = self._groups()[(c.meeting_id.isoformat(), c.period.value)]
        n_ranked = sum(1 for x in group if x.rank is not None)
        if c.status is Status.excluded:
            selection = Selection.excluded_after_read
        elif c.status is Status.selected:
            selection = (Selection.all_eligible if n_ranked <= CAP else
                         Selection.priority if c.doc_type.value in PRIORITY_TYPES else
                         Selection.random_fill)
        elif c.status is Status.reserve:
            selection = Selection.reserve
        else:
            selection = Selection.other
        return {
            "meeting_id": c.meeting_id, "selection": selection, "source": SOURCE,
            "headline": c.headline, "in_quiet_period": c.period is Period.quiet,
            "published_at": c.published_at_utc, "document_type": c.doc_type,
            "rank": c.rank, "version_label": c.version_label,
            "replaced_document_id": (document_id_for(self.candidate(c.replaces).story_id)
                                     if c.replaces else None),
            **self._text_derived(c, texts),
        }

    def _text_derived(self, c: CandidateRow,
                      texts: Optional[dict[str, TextRow]] = None) -> dict[str, Any]:
        """A document's text fields, from its texts.csv row (§2)."""
        t = (texts if texts is not None else self._texts_by_story()).get(c.story_id)
        if t is None or t.fetch_status is not FetchStatus.ok:
            return {}
        return {"sha256": t.sha256, "word_count": t.body_word_count,
                "raw_path": t.raw_path, "retrieved_at": t.retrieved_at_utc}

    # --- checks ----------------------------------------------------------------

    def check(self, check_files: bool = False) -> list[str]:
        """Check the rules that link rows and files. Returns the errors found."""
        e: list[str] = []
        e += _duplicates("query_id", [q.query_id for q in self.queries])
        e += _duplicates("candidate_id", [c.candidate_id for c in self.candidates])
        e += _duplicates("story_id in candidates", [c.story_id for c in self.candidates])
        e += _duplicates("document_id", [d.document_id for d in self.documents])
        e += _duplicates("poll meeting_id", [p.meeting_id.isoformat() for p in self.polls])

        meetings = {w.meeting_id for w in self.windows}
        queries = {q.query_id: q for q in self.queries}
        cands = {c.candidate_id: c for c in self.candidates}
        members = self._story_members()
        first = self._story_first(members)

        for q in self.queries:
            if q.target_meeting_id.isoformat() not in meetings:
                e.append(f"{q.query_id}: unknown target meeting")
        per_query = defaultdict(int)
        for c in self.candidates:
            per_query[c.query_id] += 1
            where = f"{c.candidate_id} ({c.story_id})"
            if c.query_id not in queries:
                e.append(f"{where}: unknown query {c.query_id}")
            hit = self._assign(first[c.candidate_id])
            mine = (c.meeting_id.isoformat(), c.period.value) if c.meeting_id else None
            if c.exclusion_code is Code.E2:
                # D6: E2 if first published outside every window, or if no
                # version of the story was published within that period.
                if hit is not None and any(self._assign(m.published_at_utc) == hit
                                           for m in members[c.candidate_id]):
                    e.append(f"{where}: E2, but the story's first publication falls in {hit} "
                             "and a version was published there")
            elif hit != mine:
                e.append(f"{where}: meeting/period {mine} but the story's first publication falls in {hit}")
            kept = c.status in RANKED_STATUSES | {Status.eligible} or (
                c.status is Status.excluded and c.rank is not None)
            if kept and self._assign(c.published_at_utc) != mine:
                e.append(f"{where}: kept version is published after its period ends (D6)")
            if c.duplicate_of:
                k = cands.get(c.duplicate_of)
                if k is None:
                    e.append(f"{where}: duplicate_of {c.duplicate_of} does not exist")
                elif k.exclusion_code is Code.E6:
                    e.append(f"{where}: duplicate_of points to another E6 row")
                elif (k.meeting_id, k.period) != (c.meeting_id, c.period):
                    e.append(f"{where}: versions of one story must share meeting and period")
        members: dict[str, list[CandidateRow]] = defaultdict(list)
        for c in self.candidates:
            if c.duplicate_of in cands:
                members[c.duplicate_of].append(c)
        for kid, dups in members.items():
            k = cands[kid]
            if k.meeting_id is None:
                continue
            period = (k.meeting_id.isoformat(), k.period.value)
            in_period = [x for x in [k, *dups] if self._assign(x.published_at_utc) == period]
            if in_period:
                latest = max(in_period, key=lambda x: (x.published_at_utc, x.candidate_id))
                if latest.candidate_id != kid:
                    e.append(f"{kid}: D6 keeps the latest version published before the period "
                             f"ends, which is {latest.candidate_id}; mark the others E6 of it")
        for qid, n in per_query.items():
            if qid in queries and n > queries[qid].hits:
                e.append(f"{qid}: {n} candidates recorded but only {queries[qid].hits} hits")

        for (mid, period), group in self._groups().items():
            ranked = [c for c in group if c.rank is not None]
            if not ranked:
                continue
            label = f"{mid} {period}"
            if any(c.status in (Status.unscreened, Status.eligible) for c in group):
                e.append(f"{label}: ranked, but some rows are unscreened or unranked")
            ranks = sorted(c.rank for c in ranked)
            if ranks != list(range(1, len(ranks) + 1)):
                e.append(f"{label}: ranks are not 1..{len(ranks)}")
            prio = [c.rank for c in ranked if c.doc_type.value in PRIORITY_TYPES]
            rest = [c.rank for c in ranked if c.doc_type.value not in PRIORITY_TYPES]
            if prio and rest and max(prio) > min(rest):
                e.append(f"{label}: a non-priority row is ranked above a priority row (D7)")
            for cid, status in self._expected_statuses(group).items():
                if cands[cid].status is not status:
                    e.append(f"{cid}: status {cands[cid].status.value}, expected {status.value}")
            for c in group:
                if c.replaces:
                    r = cands.get(c.replaces)
                    if (r is None or r.status is not Status.excluded or r.rank is None
                            or (r.meeting_id, r.period) != (c.meeting_id, c.period)):
                        e.append(f"{c.candidate_id}: replaces must point to a ranked row "
                                 "of its group excluded after reading")

        e += self._check_texts(check_files)

        by_story = {c.story_id: c for c in self.candidates}
        texts = self._texts_by_story()
        for d in self.documents:
            c = by_story.get(d.story_id)
            if c is None:
                e.append(f"{d.document_id}: story {d.story_id} not in candidates")
                continue
            if c.rank is None:
                e.append(f"{d.document_id}: candidate {c.candidate_id} was never ranked")
                continue
            t = texts.get(d.story_id)
            if t is None or t.fetch_status is not FetchStatus.ok:
                e.append(f"{d.document_id}: no stored body registered in texts.csv")
                continue
            derived = self._document_derived(c, texts)
            for k, v in derived.items():
                if getattr(d, k) != v:
                    e.append(f"{d.document_id}: {k} is {getattr(d, k)!r}, expected {v!r}")
            if check_files and d.coding_text_sha256:
                stored = self.coding_dir / f"{d.document_id}.json"
                if not stored.exists():
                    e.append(f"{d.document_id}: coding text {stored.name} missing")
                elif json.loads(stored.read_text(encoding="utf-8"))["sha256"] != d.coding_text_sha256:
                    e.append(f"{d.document_id}: stored coding text does not match coding_text_sha256")
                elif (self.root / d.raw_path).exists() and \
                        self._coding_record(d)["sha256"] != d.coding_text_sha256:
                    e.append(f"{d.document_id}: its raw body no longer gives the stored coding text")
            if check_files:
                path = self.root / d.raw_path
                if not path.exists():
                    e.append(f"{d.document_id}: file {d.raw_path} missing")
                else:
                    if sha256_file(path) != d.sha256:
                        e.append(f"{d.document_id}: file hash does not match")
                    if word_count_file(path) != d.word_count:
                        e.append(f"{d.document_id}: word count does not match")

        for p in self.polls:
            mid = p.meeting_id.isoformat()
            if mid not in meetings:
                e.append(f"poll {mid}: unknown meeting")
                continue
            if p.poll_status is PollStatus.found:
                hit = self._assign(p.published_at_utc)
                if hit is None or hit[0] != mid:
                    e.append(f"poll {mid}: published outside this meeting's windows (D12)")
                elif p.in_quiet_period != (hit[1] == "quiet"):
                    e.append(f"poll {mid}: in_quiet_period does not match its timestamp")
                if check_files:
                    path = self.root / p.raw_path
                    if not path.exists() or sha256_file(path) != p.sha256:
                        e.append(f"poll {mid}: file missing or hash does not match")
        return e

    def _check_texts(self, check_files: bool) -> list[str]:
        """texts.csv against candidates, the cleaning rule and (optionally) the files."""
        e: list[str] = []
        e += _duplicates("document_id in texts", [t.document_id for t in self.texts])
        by_story = {c.story_id: c for c in self.candidates}
        versions = {t.cleaning_version for t in self.texts}
        if len(versions) > 1:
            e.append(f"texts.csv mixes cleaning versions {sorted(versions)}; run reprepare (D20)")
        elif versions and versions != {cleaning_version()} and not self.allow_stale_cleaning:
            e.append(f"texts.csv was prepared by story_text.py {versions.pop()}, the current one is "
                     f"{cleaning_version()}; run reprepare (D20)")
        for t in self.texts:
            c = by_story.get(t.story_id)
            if c is None:
                e.append(f"{t.document_id}: story {t.story_id} not in candidates")
                continue
            if t.fetch_status in NO_BODY:
                if c.lead is not None or c.word_count is not None:
                    e.append(f"{c.candidate_id}: lead or word_count set, but it has no body "
                             f"({t.fetch_status.value})")
                if t.fetch_status is FetchStatus.not_found and (
                        c.status in RANKED_STATUSES or c.status is Status.eligible):
                    e.append(f"{c.candidate_id}: the archive does not hold its text; it cannot "
                             "be kept (E7, or E5 if it is not text; D4)")
                continue
            if c.word_count != t.body_word_count:
                e.append(f"{c.candidate_id}: word_count {c.word_count}, its text has "
                         f"{t.body_word_count} words")
            if check_files:
                path = self.root / t.raw_path
                if not path.exists():
                    e.append(f"{t.document_id}: file {t.raw_path} missing")
                    continue
                fields = prepare(path)
                if fields["sha256"] != t.sha256:
                    e.append(f"{t.document_id}: file hash does not match")
                    continue
                if t.cleaning_version != cleaning_version():
                    continue  # stale rows differ by design until reprepare
                wrong = [f for f in D20_FIELDS if fields[f] != getattr(t, f)
                         and not (isinstance(fields[f], float)
                                  and abs(fields[f] - (getattr(t, f) or 0)) < 1e-9)]
                if fields["lead"] != c.lead:
                    wrong.append("candidates.lead")
                if wrong:
                    e.append(f"{t.document_id}: differs from its file in {', '.join(wrong)}")
        return e

    def warnings(self) -> list[str]:
        """Things worth a look that are not errors."""
        w = []
        e4 = {c.story_id for c in self.candidates if c.exclusion_code is Code.E4}
        for p in self.polls:
            if p.poll_status is PollStatus.found and p.story_id not in e4:
                w.append(f"poll {p.meeting_id}: story {p.story_id} is not an E4 candidate")
        for c in self.candidates:
            if c.exclusion_code is Code.E8:
                w.append(f"{c.candidate_id}: E8 to review at the end of the window ({c.note})")
            elif c.exclusion_code is Code.E9:
                w.append(f"{c.candidate_id}: E9, withdrawn ({c.note})")
            if c.first_publication_flags and FIRST_FAR_BEFORE in c.first_publication_flags:
                w.append(f"{c.candidate_id}: first publication to review "
                         f"({c.first_publication_flags})")
        for mid in sorted({c.meeting_id.isoformat() for c in self.candidates if c.meeting_id}):
            for p in self.unsettled_version_proposals(mid, include_ranked=True):
                w.append(f"{p.candidate_id}: looks like an earlier version of {p.keep} "
                         f"({p.reason}) but is not marked E6")
        return w


LINK_VALUES = ("same", "different")


def _version_decision(d: dict[str, Any]) -> Optional[dict[str, Any]]:
    """The record of one screening row with a version proposal or an E6.

    outcome:
      confirmed            E6 of the proposed version
      e6_other_kept        E6, but of another version than the proposed one
      rejected             proposal shown, row screened as something else
      undecided            proposal shown, row left unscreened
      e6_without_proposal  E6 marked by hand, nothing proposed
    """
    proposed = d.get("proposed_duplicate_of") or None
    code = d.get("exclusion_code") or None
    if not proposed and code != Code.E6.value:
        return None
    doc_type = d.get("doc_type") or None
    duplicate_of = d.get("duplicate_of") or None
    if proposed and code == Code.E6.value:
        outcome = "confirmed" if duplicate_of == proposed else "e6_other_kept"
    elif proposed:
        outcome = "rejected" if (code or doc_type) else "undecided"
    else:
        outcome = "e6_without_proposal"
    return {
        "candidate_id": d["candidate_id"],
        "proposed_duplicate_of": proposed,
        "proposal_test": d.get("proposal_test") or None,
        "decision": code or (f"doc_type:{doc_type}" if doc_type else None),
        "duplicate_of": duplicate_of,
        "outcome": outcome,
        # same, different or None (not judged); C11 counts an E6 with a blank
        # link as same.
        "link": (d.get("link") or "").strip().lower() or None,
    }


def _duplicates(label: str, values: list[str]) -> list[str]:
    seen, dup = set(), set()
    for v in values:
        (dup if v in seen else seen).add(v)
    return [f"duplicate {label}: {v}" for v in sorted(dup)]


def _short(exc: Exception) -> str:
    errors = getattr(exc, "errors", None)
    if callable(errors):
        parts = []
        for x in errors():
            msg = x["msg"].removeprefix("Value error, ")
            loc = ".".join(map(str, x["loc"]))
            parts.append(f"{loc}: {msg}" if loc else msg)
        return "; ".join(parts)
    return str(exc)
