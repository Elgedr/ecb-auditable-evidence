"""Row formats for the four registry files (collection protocol §2).

Each file has one Pydantic model. A model checks what can be checked within a
single row: required fields, types, allowed values, and rules between fields
(for example, an excluded row needs an exclusion code). Checks across rows
and files are in store.py.

Timestamps are in UTC, written as YYYY-MM-DDTHH:MM:SSZ.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, ClassVar, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --- Protocol constants -----------------------------------------------------

CAP = 10                                   # D7: stories selected per meeting and period
RESERVE = {"main": 5, "quiet": 0}          # D7: backup stories per period
PRIORITY_TYPES = frozenset({"sources", "preview"})  # D7: these types are taken first
MIN_WORDS = 100                            # D4, E5: shorter items are excluded
MAX_LEAD_CHARS = 3000                      # a longer lead supplied by hand is a whole article pasted in
SOURCE = "Reuters"                         # D1

ID_QUERY = re.compile(r"^Q\d{4}$")
ID_CANDIDATE = re.compile(r"^C\d{5}$")
ID_DOCUMENT = re.compile(r"^doc_[0-9a-f]{10}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class Method(str, Enum):
    app = "app"
    api = "api"


class Period(str, Enum):
    main = "main"
    quiet = "quiet"


class DocType(str, Enum):
    sources = "sources"
    interview = "interview"
    preview = "preview"
    analysis = "analysis"
    market = "market"
    news = "news"


class Status(str, Enum):
    unscreened = "unscreened"          # imported, not yet screened
    eligible = "eligible"              # passed screening, not yet ranked
    selected = "selected"              # top 10 ranks (excluded rows not counted)
    reserve = "reserve"                # the next RESERVE[period] ranks
    other_eligible = "other_eligible"  # ranked below the reserve
    excluded = "excluded"


RANKED_STATUSES = frozenset({Status.selected, Status.reserve, Status.other_eligible})


class Code(str, Enum):
    E1 = "E1"  # not an English Reuters text
    E2 = "E2"  # outside every window, or on a decision day
    E3 = "E3"  # fails the eligibility test (D3)
    E4 = "E4"  # a Reuters poll (stored in polls.csv instead)
    E5 = "E5"  # under 100 words, or not text
    E6 = "E6"  # another version of a story that is kept (D6)
    E7 = "E7"  # text not available
    E8 = "E8"  # other reason; a note is required
    E9 = "E9"  # withdrawn or cancelled by the publisher; the note names the advisory


class Selection(str, Enum):
    all_eligible = "all_eligible"  # ten or fewer eligible: all taken
    priority = "priority"          # a preview or sources story, taken first
    random_fill = "random_fill"    # the remaining places, in random order
    reserve = "reserve"
    other = "other"                # downloaded below the reserve (API mode)
    excluded_after_read = "excluded_after_read"


class PollStatus(str, Enum):
    found = "found"
    none = "none"


class Modal(str, Enum):
    hike = "hike"
    hold = "hold"
    cut = "cut"
    tie = "tie"


# --- Helpers -----------------------------------------------------------------

def utc_str(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value: Any) -> datetime:
    """Accept a datetime or ISO string with a time zone; refuse one without."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("timestamp must carry a time zone (UTC 'Z' in the registry)")
    return value.astimezone(timezone.utc).replace(microsecond=0)


def document_id_for(story_id: str) -> str:
    """A fixed ID made from the story ID. It does not reveal the date or meeting."""
    return "doc_" + hashlib.sha256(story_id.encode("utf-8")).hexdigest()[:10]


class Row(BaseModel):
    """Base for all rows: no unknown fields, and empty CSV cells read as None."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    @model_validator(mode="before")
    @classmethod
    def _empty_to_none(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return {k: (None if v == "" else v) for k, v in data.items()}
        return data

    def to_csv_row(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for name in type(self).model_fields:
            v = getattr(self, name)
            if v is None:
                out[name] = ""
            elif isinstance(v, Enum):
                out[name] = v.value
            elif isinstance(v, bool):
                out[name] = "true" if v else "false"
            elif isinstance(v, datetime):
                out[name] = utc_str(v)
            elif isinstance(v, date):
                out[name] = v.isoformat()
            else:
                out[name] = str(v)
        return out

    @classmethod
    def from_csv_row(cls, rec: dict[str, str]):
        return cls.model_validate(rec)

    def changed(self, **updates: Any):
        """A copy with some fields changed, checked again."""
        return type(self).model_validate({**self.model_dump(), **updates})


# --- query_log.csv -----------------------------------------------------------

class QueryRow(Row):
    query_id: str = Field(pattern=ID_QUERY.pattern)
    target_meeting_id: date
    method: Method
    query_text: str = Field(min_length=1)
    date_from: date
    date_to: date
    date_zone: str = Field(min_length=1)   # time zone of the search dates
    run_at_utc: datetime
    hits: int = Field(ge=0)
    tool_version: str = Field(min_length=1)
    note: Optional[str] = None

    @field_validator("run_at_utc", mode="before")
    @classmethod
    def _to_utc(cls, v: Any) -> Any:
        return None if v is None else parse_utc(v)

    @model_validator(mode="after")
    def _dates(self) -> "QueryRow":
        if self.date_from > self.date_to:
            raise ValueError("date_from is after date_to")
        return self


# --- candidates.csv ----------------------------------------------------------

class CandidateRow(Row):
    candidate_id: str = Field(pattern=ID_CANDIDATE.pattern)
    query_id: str = Field(pattern=ID_QUERY.pattern)
    story_id: str = Field(min_length=1)
    chain_id: Optional[str] = None
    version_label: Optional[str] = None
    headline: str = Field(min_length=1)
    # screening_text (D20), computed by register-texts. No length limit here:
    # a computed lead is 150 words, however long the words (a table, say).
    # A lead supplied by hand is limited in Registry.import_candidates.
    lead: Optional[str] = None
    published_at_utc: datetime
    first_published_at_utc: datetime        # when the story's first version came out (D6)
    meeting_id: Optional[date] = None       # set from the publication time; empty only for E2
    period: Optional[Period] = None
    word_count: Optional[int] = Field(default=None, ge=0)
    doc_type: Optional[DocType] = None
    status: Status
    exclusion_code: Optional[Code] = None
    duplicate_of: Optional[str] = Field(default=None, pattern=ID_CANDIDATE.pattern)
    rank: Optional[int] = Field(default=None, ge=1)
    replaces: Optional[str] = Field(default=None, pattern=ID_CANDIDATE.pattern)
    note: Optional[str] = None
    # From the NewsML response (§2); empty for rows imported from a sheet.
    # Never shown on the screening sheet (§5).
    urgency: Optional[int] = Field(default=None, ge=1, le=9)
    subject_codes: Optional[str] = None
    ric_codes: Optional[str] = None
    instance_of: Optional[str] = None
    # What the first-publication rule (D6) corrected or decided for this
    # record, as "code: reason", joined with " | ".
    first_publication_flags: Optional[str] = None

    @field_validator("published_at_utc", "first_published_at_utc", mode="before")
    @classmethod
    def _to_utc(cls, v: Any) -> Any:
        return None if v is None else parse_utc(v)

    @field_validator("lead", mode="before")
    @classmethod
    def _collapse(cls, v: Any) -> Any:
        """Put the lead on one line. It is only used for screening and for
        spotting versions (D6), never for coding."""
        if v is None:
            return None
        text = " ".join(str(v).split())
        return text or None

    @model_validator(mode="after")
    def _rules(self) -> "CandidateRow":
        errs: list[str] = []
        excluded = self.status is Status.excluded
        code = self.exclusion_code

        if self.first_published_at_utc > self.published_at_utc:
            errs.append("first_published_at_utc is after published_at_utc")
        if excluded != (code is not None):
            errs.append("exclusion_code is required for excluded rows and only for them")
        if code is Code.E8 and not self.note:
            errs.append("E8 requires a note")
        # E9 is assigned by hand (pubStatus is not in the headline data), so
        # the note says what it rests on: the withdrawal advisory, or that the
        # body is itself a withdrawal notice. Its content is never checked.
        if code is Code.E9 and not self.note:
            errs.append("E9 requires a note: the withdrawal advisory (e.g. its story ID), "
                        "or that the body is itself a withdrawal notice")
        if (code is Code.E6) != (self.duplicate_of is not None):
            errs.append("duplicate_of is required for E6 rows and only for them")
        if self.duplicate_of == self.candidate_id:
            errs.append("duplicate_of points to the row itself")
        in_window = code is not Code.E2
        if in_window != (self.meeting_id is not None and self.period is not None):
            errs.append("meeting_id and period are empty for E2 rows and set for all others")
        if self.status in RANKED_STATUSES | {Status.eligible} and self.doc_type is None:
            errs.append(f"doc_type is required for status {self.status.value}")
        if self.status in (Status.unscreened, Status.eligible) and self.rank is not None:
            errs.append(f"rank must be empty for status {self.status.value}")
        if self.status in RANKED_STATUSES and self.rank is None:
            errs.append(f"rank is required for status {self.status.value}")
        if excluded and self.rank is not None:
            # Excluded after ranking, on reading the full text (D8).
            if code is Code.E2:
                errs.append("a ranked row cannot be excluded as E2")
            if self.doc_type is None:
                errs.append("a ranked row keeps its doc_type when excluded")
        if excluded and self.rank is None and self.doc_type is not None:
            errs.append("doc_type must be empty for rows excluded at screening")
        if self.status is Status.unscreened and (self.doc_type or code):
            errs.append("unscreened rows carry no doc_type or code")
        if (self.word_count is not None and self.word_count < MIN_WORDS
                and self.status is not Status.unscreened and not excluded):
            errs.append(f"word_count {self.word_count} < {MIN_WORDS}: must be excluded (E5)")
        if self.replaces is not None and self.status is not Status.selected:
            errs.append("only a selected row can replace another")
        if errs:
            raise ValueError("; ".join(errs))
        return self


# --- texts.csv ---------------------------------------------------------------

class FetchStatus(str, Enum):
    ok = "ok"
    empty = "empty"      # the request succeeded and returned nothing
    failed = "failed"    # every attempt failed; requested again in a later pass
    # LSEG answered 404 "Story not found": the archive does not hold it. Not an
    # error but an answer; a candidate for E7, or E5 if not text (D4, D13).
    not_found = "not_found"


NO_BODY = frozenset({FetchStatus.failed, FetchStatus.not_found})   # nothing was stored


class LeadRoute(str, Enum):
    old = "tr-npp-lead"
    new = "tr-story-p1"
    unmarked = "unmarked-text"
    empty = "empty"


class DatelineSource(str, Enum):
    element = "element"
    text = "text"


CLEANING_VERSION = re.compile(r"^[0-9a-f]{12}$")

# The fields D20 computes from a body (story_text.parse_story), in texts.csv.
D20_FIELDS = ("lead_route", "lead_offset", "summary_before_lead", "has_summary_bullets",
              "summary_word_count", "byline", "update_note", "has_opinion_disclaimer",
              "front_matter_words", "front_matter_flag", "link_words_dropped",
              "dateline_city", "dateline_source", "raw_word_count", "body_word_count",
              "kept_share")
# Of these, the ones a body with text always has.
D20_REQUIRED = ("lead_route", "summary_before_lead", "has_summary_bullets", "summary_word_count",
                "has_opinion_disclaimer", "front_matter_words", "front_matter_flag",
                "link_words_dropped", "raw_word_count", "body_word_count")


class TextRow(Row):
    """One downloaded body, before screening (§2, D13, D20). Written by
    register-texts from the raw file and the fetch log; every value is
    computed by the registry, none is supplied by the retrieval script."""
    document_id: str = Field(pattern=ID_DOCUMENT.pattern)
    story_id: str = Field(min_length=1)
    raw_path: Optional[str] = None
    sha256: Optional[str] = Field(default=None, pattern=SHA256.pattern)
    retrieved_at_utc: datetime              # time of the last request in the fetch log
    fetch_status: FetchStatus
    cleaning_version: str = Field(pattern=CLEANING_VERSION.pattern)
    lead_route: Optional[LeadRoute] = None
    lead_offset: Optional[int] = Field(default=None, ge=0)
    summary_before_lead: Optional[bool] = None
    has_summary_bullets: Optional[bool] = None
    summary_word_count: Optional[int] = Field(default=None, ge=0)
    byline: Optional[str] = None
    update_note: Optional[str] = None
    has_opinion_disclaimer: Optional[bool] = None
    front_matter_words: Optional[int] = Field(default=None, ge=0)
    front_matter_flag: Optional[bool] = None
    link_words_dropped: Optional[int] = Field(default=None, ge=0)
    dateline_city: Optional[str] = None
    dateline_source: Optional[DatelineSource] = None
    raw_word_count: Optional[int] = Field(default=None, ge=0)
    body_word_count: Optional[int] = Field(default=None, ge=0)
    kept_share: Optional[float] = Field(default=None, ge=0)

    @field_validator("retrieved_at_utc", mode="before")
    @classmethod
    def _to_utc(cls, v: Any) -> Any:
        return None if v is None else parse_utc(v)

    @model_validator(mode="after")
    def _rules(self) -> "TextRow":
        errs: list[str] = []
        if self.document_id != document_id_for(self.story_id):
            errs.append("document_id does not match story_id")
        if self.fetch_status in NO_BODY:
            # A failed or not-found request stored nothing (D13).
            if self.raw_path or self.sha256 or any(
                    getattr(self, f) is not None for f in D20_FIELDS):
                errs.append(f"a {self.fetch_status.value} row has no file, hash or D20 fields")
        else:
            expected = f"corpus/raw/{self.document_id}.html"
            if self.raw_path != expected:
                errs.append(f"raw_path must be {expected}")
            if self.sha256 is None:
                errs.append("sha256 is required for a stored body")
            missing = [f for f in D20_REQUIRED if getattr(self, f) is None]
            if missing:
                errs.append(f"D20 fields missing: {', '.join(missing)}")
        if errs:
            raise ValueError("; ".join(errs))
        return self


# --- documents.csv -----------------------------------------------------------

class DocumentRow(Row):
    document_id: str = Field(pattern=ID_DOCUMENT.pattern)
    story_id: str = Field(min_length=1)
    # Copied from the candidate row on every save, never typed by hand.
    meeting_id: date
    selection: Selection
    source: str
    headline: str = Field(min_length=1)
    url: Optional[str] = None
    in_quiet_period: bool
    published_at: datetime
    retrieved_at: datetime
    document_type: DocType
    rank: int = Field(ge=1)
    version_label: Optional[str] = None
    # Fields of the stored text itself.
    sha256: str = Field(pattern=SHA256.pattern)
    word_count: int = Field(ge=0)
    raw_path: str = Field(min_length=1)
    replaced_document_id: Optional[str] = Field(default=None, pattern=ID_DOCUMENT.pattern)
    # SHA-256 of the document's coding text as both arms see it (D13): the
    # headline, then every sentence and heading in order.
    # Was canonical_sha256 until 02.11.2026.
    coding_text_sha256: Optional[str] = Field(default=None, pattern=SHA256.pattern)

    @field_validator("published_at", "retrieved_at", mode="before")
    @classmethod
    def _to_utc(cls, v: Any) -> Any:
        return None if v is None else parse_utc(v)

    @model_validator(mode="after")
    def _rules(self) -> "DocumentRow":
        if self.document_id != document_id_for(self.story_id):
            raise ValueError("document_id does not match story_id")
        if self.source != SOURCE:
            raise ValueError(f"source must be {SOURCE}")
        # The body as the API returns it: HTML, never edited (D13). No meeting
        # folder: the path must not reveal the meeting, and a
        # candidate's meeting can still change before ranking.
        expected = f"corpus/raw/{self.document_id}.html"
        if self.raw_path != expected:
            raise ValueError(f"raw_path must be {expected}")
        return self


# --- polls.csv ---------------------------------------------------------------

class PollRow(Row):
    meeting_id: date
    poll_status: PollStatus
    story_id: Optional[str] = None
    headline: Optional[str] = None
    published_at_utc: Optional[datetime] = None
    in_quiet_period: Optional[bool] = None
    n_respondents: Optional[int] = Field(default=None, ge=1)
    n_hike: Optional[int] = Field(default=None, ge=0)
    n_hold: Optional[int] = Field(default=None, ge=0)
    n_cut: Optional[int] = Field(default=None, ge=0)
    sizes: Optional[str] = None       # e.g. "cut 25bp: 40; cut 50bp: 2"
    modal: Optional[Modal] = None
    retrieved_at_utc: Optional[datetime] = None
    raw_path: Optional[str] = None
    sha256: Optional[str] = Field(default=None, pattern=SHA256.pattern)
    note: Optional[str] = None

    @field_validator("published_at_utc", "retrieved_at_utc", mode="before")
    @classmethod
    def _to_utc(cls, v: Any) -> Any:
        return None if v is None else parse_utc(v)

    FOUND_FIELDS: ClassVar[tuple[str, ...]] = ("story_id", "headline", "published_at_utc", "in_quiet_period",
                    "n_respondents", "n_hike", "n_hold", "n_cut", "modal",
                    "retrieved_at_utc", "raw_path", "sha256")
    # A count the story does not state is empty, never 0; so is the total of
    # a story that states only the majority view (deviation from D12, 24.11).
    OPTIONAL_FOUND: ClassVar[tuple[str, ...]] = ("n_respondents", "n_hike", "n_hold", "n_cut")

    @model_validator(mode="after")
    def _rules(self) -> "PollRow":
        missing = [f for f in self.FOUND_FIELDS if getattr(self, f) is None]
        if self.poll_status is PollStatus.none:
            if len(missing) != len(self.FOUND_FIELDS) or self.sizes:
                raise ValueError("a 'none' poll row carries no poll fields")
            return self
        required = [f for f in missing if f not in self.OPTIONAL_FOUND]
        if required:
            raise ValueError(f"missing for a found poll: {', '.join(required)}")
        expected = poll_modal(self.n_hike, self.n_hold, self.n_cut, self.n_respondents,
                              None if self.modal is Modal.tie else self.modal, self.note)
        if self.modal is not expected:
            raise ValueError("modal does not match the counts")
        if self.raw_path != f"corpus/polls/{self.meeting_id.isoformat()}.html":
            raise ValueError("raw_path must be corpus/polls/<meeting_id>.html")
        return self


def modal_of(n_hike: int, n_hold: int, n_cut: int) -> Modal:
    counts = {Modal.hike: n_hike, Modal.hold: n_hold, Modal.cut: n_cut}
    top = max(counts.values())
    leaders = [m for m, n in counts.items() if n == top]
    return leaders[0] if len(leaders) == 1 else Modal.tie


def poll_modal(n_hike: Optional[int], n_hold: Optional[int], n_cut: Optional[int],
               n_respondents: Optional[int], majority: Optional[Modal] = None,
               note: Optional[str] = None) -> Modal:
    """A found poll's modal outcome (D12; deviation of 24.11). A count the
    story does not state is None.
      * all three counts: modal_of (the tie rule); the total, if given, is at
        least their sum;
      * some counts: the outcome whose stated count is more than half of the
        total the story gives (n_respondents, required); otherwise refused;
      * no counts: the majority the story states (majority), with a note.
    Raises ValueError for anything else."""
    counts = {Modal.hike: n_hike, Modal.hold: n_hold, Modal.cut: n_cut}
    stated = {m: n for m, n in counts.items() if n is not None}
    if stated and n_respondents is not None and sum(stated.values()) > n_respondents:
        raise ValueError("the stated counts exceed n_respondents")
    if len(stated) == 3:
        if majority is not None and majority is not modal_of(n_hike, n_hold, n_cut):
            raise ValueError("a majority is given only for a story without counts")
        return modal_of(n_hike, n_hold, n_cut)
    if stated:
        if n_respondents is None:
            raise ValueError("with partial counts, give the total the story states (n_respondents)")
        over = [m for m, n in stated.items() if 2 * n > n_respondents]
        if not over:
            raise ValueError("no stated count is more than half of n_respondents: no modal outcome")
        if majority is not None and majority is not over[0]:
            raise ValueError("the majority given differs from the counts")
        return over[0]
    if majority is None or majority is Modal.tie:
        raise ValueError("a poll with no counts needs the majority the story states (hike, hold or cut)")
    if not note or not note.strip():
        raise ValueError("a poll with only the majority view needs a note")
    return Modal(majority)
