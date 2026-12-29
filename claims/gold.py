"""The gold coding order (collection/gold_rules.md): one order for the
selected main-period documents of all eight gold meetings, drawn once with
random.Random(76) over their sorted document IDs, after every gold meeting
is ranked, and stored with its SHA-256. It is never redrawn; D8
replacements are added at its end, in the order they arise. No meeting is
shown in the order or in the sheets built from it.
"""

from __future__ import annotations

import csv
import hashlib
import random
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WINDOWS = REPO / "collection" / "meetings_windows.csv"
SEED = 76
K = 10          # pilot_results.md §2; the D7 cap, so the documents are those with status selected
ORDER_FILE = Path("work") / "gold_order.csv"


def gold_meetings() -> set[str]:
    with WINDOWS.open(encoding="utf-8") as fh:
        return {r["meeting_id"] for r in csv.DictReader(fh) if r["gold"] == "true"}


def unranked(reg, meetings: set[str]) -> list[str]:
    """The gold meetings whose main period is not ranked yet."""
    ranked = {c.meeting_id.isoformat() for c in reg.candidates
              if c.meeting_id is not None and c.period is not None and c.period.value == "main"
              and c.rank is not None}
    return sorted(meetings - ranked)


def _selected_main(reg, meetings: set[str]):
    return [c for c in reg.candidates
            if c.meeting_id is not None and c.meeting_id.isoformat() in meetings
            and c.period is not None and c.period.value == "main"
            and c.status.value == "selected" and c.rank is not None]


def gold_document_ids(reg, meetings: set[str]) -> list[str]:
    """The selected main-period documents of the gold meetings, sorted."""
    from registry.schema import document_id_for
    return sorted(document_id_for(c.story_id) for c in _selected_main(reg, meetings))


def draw(document_ids: list[str], seed: int = SEED) -> list[str]:
    order = sorted(document_ids)
    random.Random(seed).shuffle(order)
    return order


def write_order(path: Path, order: list[str]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        fh.write("position,document_id\n" + "".join(f"{i},{d}\n" for i, d in enumerate(order, 1)))
    tmp.replace(path)
    return sha256(path)


def read_order(path: Path) -> list[str]:
    with path.open(encoding="utf-8") as fh:
        return [r["document_id"] for r in csv.DictReader(fh)]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def logged_sha256(log_entries: list[dict]) -> str | None:
    """The order's SHA-256 as last logged (gold_order, gold_order_append)."""
    entries = [e for e in log_entries if e.get("action") in ("gold_order", "gold_order_append")]
    return entries[-1]["order_sha256"] if entries else None


def replacements(reg, order: list[str], meetings: set[str]) -> list[str]:
    """Selected gold documents not yet in the order: D8 replacements, in the
    order their exclude_after_read entries were logged."""
    from registry.schema import document_id_for
    have = set(order)
    by_candidate = {c.candidate_id: document_id_for(c.story_id) for c in _selected_main(reg, meetings)}
    new = [d for d in by_candidate.values() if d not in have]
    logged = [e["replacement"] for e in reg.log_entries()
              if e.get("action") == "exclude_after_read" and e.get("replacement") in by_candidate]
    ordered = [by_candidate[c] for c in logged if by_candidate[c] not in have]
    rest = sorted(set(new) - set(ordered))           # selected without a logged replacement
    if rest:
        raise ValueError(f"selected gold documents not in the order and not a logged D8 "
                         f"replacement: {', '.join(rest)}")
    return list(dict.fromkeys(ordered))


# --- the coder's folder (gold_rules.md, amendment of 13.11.2026) ----------------------------
#
# Everything the coder uses is in coding/gold/, and names a document by its
# position in the gold order only: the claims sheet, the timing sheet and a
# copy of each coding view as views/NNN.txt. Document IDs, hashes and the key
# (work/gold_order.csv) stay in work/ and the rest of the data folder.

GOLD_DIR = Path("coding") / "gold"
SHEET_FILE = GOLD_DIR / "claims_gold.xlsx"
TIMING_FILE = GOLD_DIR / "gold_timing_sheet.csv"
VIEWS_DIR = GOLD_DIR / "views"
CLAIMS_OUT = Path("work") / "claims_gold.csv"            # hold document IDs: never in coding/gold
EXCLUSIONS_OUT = Path("work") / "exclusions_gold.csv"

# What no file in coding/gold may contain (scanned, and removed from view copies).
IDENTIFYING = {"document ID": re.compile(r"doc_[0-9a-f]{10}"),
               "candidate ID": re.compile(r"\bC\d{5}\b"),
               "story ID": re.compile(r"urn:\S+"),
               "date": re.compile(r"\b\d{4}-\d{2}-\d{2}\b")}


def view_name(position: int) -> str:
    return f"{position:03d}.txt"


def scan(text: str) -> dict[str, int]:
    return {k: len(p.findall(text)) for k, p in IDENTIFYING.items()}


def view_copy(root: Path, document_id: str, position: int) -> tuple[str, dict[str, int]]:
    """The coding view (coding/views/{document_id}.txt) as the coder sees
    it: its first line, which names the document, becomes "Position NNN";
    anything else that would identify the document or its date is replaced
    by "[removed]". Returns the text and the counts replaced."""
    lines = (root / "coding" / "views" / f"{document_id}.txt").read_text(encoding="utf-8").split("\n")
    if lines[0] != f"Document {document_id}":
        raise ValueError(f"position {position}: the view does not start with its document line")
    lines[0] = f"Position {position:03d}"
    text, removed = "\n".join(lines), {}
    for k, p in IDENTIFYING.items():
        text, removed[k] = p.subn("[removed]", text)
    return text, removed


def write_views(root: Path, order: list[str], start: int = 1, out_dir: Path | None = None) -> dict[str, int]:
    """Copy each coding view to coding/gold/views/NNN.txt (or out_dir), as
    view_copy() makes it; the counts are returned. The stored coding text
    itself is never changed."""
    removed = {"header line replaced": 0, **{k: 0 for k in IDENTIFYING}}
    out_dir = out_dir or root / VIEWS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    for pos, d in enumerate(order[start - 1:], start=start):
        text, counts = view_copy(root, d, pos)
        removed["header line replaced"] += 1
        for k, n in counts.items():
            removed[k] += n
        target = out_dir / view_name(pos)
        if target.exists():
            raise FileExistsError(f"{target} exists; a view copy is never overwritten")
        target.write_text(text, encoding="utf-8")
    return removed


# --- the timing sheet (gold_rules.md §6) --------------------------------------------------

COUNT_COLUMNS = {"claim_rows": "rows", "claim_rows_span_verified": "span_verified",
                 "other_rows": "other", "forced_rows": "forced", "excluded_rows": "excluded",
                 "q19_boundary": "q19"}
TIMING_COLUMNS = ("position", "view_file", "date_utc", "start_utc", "end_utc", "break_minutes",
                  "minutes", "d8_code", "d8_note", *COUNT_COLUMNS, "codebook_gaps")
# D8: a selected document that fails D3 or D4 once read in full, any code
# but E2. E6 is left out here: it needs the kept version, which the coding
# view does not show; such a case is recorded as E8 with a note.
D8_CODES = ("E1", "E3", "E4", "E5", "E7", "E8", "E9")

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def minutes_of(start: str, end: str) -> int:
    """Minutes from start to end (HH:MM, UTC); past midnight if end < start."""
    a = int(start[:2]) * 60 + int(start[3:])
    b = int(end[:2]) * 60 + int(end[3:])
    return b - a if b >= a else b - a + 1440


def timing_rows(order: list[str], start: int = 1) -> list[dict]:
    """New timing rows: position and view file only."""
    return [{"position": i, "view_file": f"views/{view_name(i)}"}
            for i in range(start, len(order) + 1)]


def check_positions(rows: list[dict], order: list[str]) -> None:
    if [r["position"].strip() for r in rows] != [str(i) for i in range(1, len(order) + 1)]:
        raise ValueError(f"the timing sheet's positions are not 1-{len(order)}, the stored order")


def times_complete(rows: list[dict]) -> bool:
    return all(r[k].strip() for r in rows for k in ("date_utc", "start_utc", "end_utc"))


def break_of(r: dict) -> int | None:
    """break_minutes as a whole number of minutes; empty means 0; None if
    it is not a whole number."""
    v = r.get("break_minutes", "").strip()
    return 0 if not v else int(v) if v.isdigit() else None


def net_minutes(r: dict) -> int:
    """end - start - break_minutes, for a row that passed timing_problems()."""
    return minutes_of(r["start_utc"].strip(), r["end_utc"].strip()) - break_of(r)


def timing_problems(rows: list[dict]) -> list[tuple[str, str]]:
    """(position, problem) for the timing sheet: a date as YYYY-MM-DD and
    times as HH:MM, all UTC, given together; break_minutes a whole number of
    minutes (empty means 0) shorter than the session; minutes are computed
    (end - start - break), never typed differently; a D8 code from D8_CODES
    with a note."""
    out = []
    for r in rows:
        d = r["position"]
        date, start, end = (r.get(k, "").strip() for k in ("date_utc", "start_utc", "end_utc"))
        pause = break_of(r)
        if pause is None:
            out.append((d, f"break_minutes {r.get('break_minutes', '').strip()!r}: a whole number of "
                           "minutes, or empty for none"))
        if any((date, start, end)):
            if not _DATE.match(date):
                out.append((d, f"date_utc {date!r}: write YYYY-MM-DD (UTC)"))
            for k, v in (("start_utc", start), ("end_utc", end)):
                if not _TIME.match(v):
                    out.append((d, f"{k} {v!r}: write HH:MM (UTC)"))
            if _TIME.match(start) and _TIME.match(end) and pause is not None:
                span = minutes_of(start, end)
                if pause >= span:
                    out.append((d, f"break_minutes {pause} is not shorter than end - start ({span})"))
                typed = r.get("minutes", "").strip()
                if typed and typed != str(span - pause):
                    out.append((d, f"minutes {typed} is not end - start - break_minutes "
                                   f"({span - pause}); leave it empty, claims check fills it"))
        elif pause:
            out.append((d, "break_minutes without a date, start and end"))
        code, note = r.get("d8_code", "").strip(), r.get("d8_note", "").strip()
        if code and code not in D8_CODES:
            out.append((d, f"d8_code {code!r} is not one of {', '.join(D8_CODES)}"))
        if code and not note:
            out.append((d, "d8_code needs a d8_note: why the full text fails D3 or D4"))
        if note and not code:
            out.append((d, "d8_note without a d8_code"))
    return out


def read_timing(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader.fieldnames), list(reader)


def write_timing(path: Path, header: list[str], rows: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def fill_timing(path: Path, order: list[str], counts) -> int:
    """Minutes and counts for the documents with an end time; nothing else
    changes. Call only after timing_problems() found nothing."""
    header, rows = read_timing(path)
    check_positions(rows, order)
    filled = 0
    for r in rows:
        if r["end_utc"].strip():
            r["minutes"] = net_minutes(r)
            for col, key in COUNT_COLUMNS.items():
                r[col] = counts[order[int(r["position"]) - 1]][key]
            filled += 1
        else:
            r["minutes"] = ""
            for col in COUNT_COLUMNS:
                r[col] = ""
    write_timing(path, header, rows)
    return filled
