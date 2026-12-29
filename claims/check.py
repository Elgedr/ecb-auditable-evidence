"""The claims check: reads the hand-coding sheet and writes the claims CSV with
the codebook fields (§2), every row verified as in codebook §2.5.

Errors stop the check: a value outside its list, a sentence the document does
not have, a missing or impossible tree path, a coding text or codebook file
that has changed, and similar. The exclusions tab is checked too. Some problems
are only reported, such as a path that does not lead to its direction.

There are two profiles: the pilot, coded with the codebook draft and trees
v1.0, and the gold meetings, coded with the frozen codebook v1.2, trees v1.1
and criteria v1.0. The hashes of these files are checked before any sheet is
accepted.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import span as spans
from . import trees as tree_mod
from .sheet import ATTRIBUTIONS, CRITERIA_VALUES, DIRECTIONS, GOLD_REASONS, REASONS

REPO = Path(__file__).resolve().parent.parent
CODEBOOK = REPO / "extraction_codebook" / "extraction_codebook_v1.2.md"
CODEBOOK_SHA256 = "9ca8107f7cd41e8204e5404f96ce0b38048b51ae142f42828232a4f8ab8af99a"   # the draft at d0e48a2
CODEBOOK_DRAFT_COMMIT = "d0e48a2"
TREES_V10 = REPO / "decision_trees" / "trees_v1.0.md"
TREES_V10_SHA256 = "9250b68e3b92e12e36d44c56c10cb9c466aa978ddc7fbab9875b2e347f2e42e8"
TREES_V11 = REPO / "decision_trees" / "trees_v1.1.md"
CRITERIA = REPO / "criteria" / "criteria_v1.0.md"
PROVENANCE = {"coder": "manual_primary", "run_id": "", "run_type": "",
              "criteria_version": "1.0", "trees_version": tree_mod.TREES_VERSION,
              "codebook_version": "1.2 draft, d0e48a2", "model_id": "", "rejection_type": ""}
GOLD_PROVENANCE = {**PROVENANCE, "trees_version": "1.1", "codebook_version": "1.2"}
DIRECTION_VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
                   "cut_supporting": -2, "no_direction": None}

FIELDS = ("claim_id", "document_id", "source", "published_at", "meeting_id", "in_quiet_period",
          "verbatim_span", "criterion", "tree_path", "direction", "attribution_type",
          "span_start", "span_end", "span_verified", "span_matches", "context_window",
          "direction_value", "path_consistent",
          "coder", "run_id", "run_type", "criteria_version", "trees_version",
          "codebook_version", "model_id", "rejection_type",
          "sentences", "q19", "q20", "q21", "note", "sheet_row")
COUNTS = ("rows", "span_verified", "other", "q19", "q20", "q21", "excluded")
EXCLUSION_FIELDS = ("document_id", "meeting_id", "sentences", "verbatim_text", "reason", "q19",
                    "note", "coder", "criteria_version", "trees_version", "codebook_version",
                    "sheet_row")
GOLD_FIELDS = ("claim_id", "document_id", "source", "published_at", "meeting_id", "in_quiet_period",
               "verbatim_span", "criterion", "tree_path", "direction", "attribution_type",
               "forced_branch",
               "span_start", "span_end", "sentence_first", "sentence_last", "span_verified",
               "span_matches", "context_window", "direction_value", "path_consistent",
               "coder", "run_id", "run_type", "criteria_version", "trees_version",
               "codebook_version", "model_id", "rejection_type",
               "sentences", "q19", "note", "sheet_row")
GOLD_COUNTS = ("rows", "span_verified", "other", "forced", "q19", "excluded")


@dataclass(frozen=True)
class Profile:
    name: str
    gold: bool
    trees_path: Path
    provenance: dict
    fields: tuple[str, ...]
    counts: tuple[str, ...]
    reasons: tuple[str, ...]
    doc_label: str


PILOT = Profile("pilot", False, TREES_V10, PROVENANCE, FIELDS, COUNTS, REASONS, "a pilot document")
GOLD = Profile("gold", True, TREES_V11, GOLD_PROVENANCE, GOLD_FIELDS, GOLD_COUNTS, GOLD_REASONS,
               "a document in the gold order")


def pilot_instrument_errors() -> list[str]:
    """The pilot was coded with the codebook draft at d0e48a2 and
    trees_v1.0.md: check both are still what their hashes say."""
    errors = []
    try:
        blob = subprocess.run(["git", "-C", str(REPO), "show",
                               f"{CODEBOOK_DRAFT_COMMIT}:extraction_codebook/{CODEBOOK.name}"],
                              capture_output=True, check=True).stdout
        if hashlib.sha256(blob).hexdigest() != CODEBOOK_SHA256:
            errors.append(f"the codebook at {CODEBOOK_DRAFT_COMMIT} does not have SHA-256 {CODEBOOK_SHA256}")
    except (OSError, subprocess.CalledProcessError) as e:
        errors.append(f"cannot read the codebook at {CODEBOOK_DRAFT_COMMIT} from git: {e}")
    if _sha256(TREES_V10) != TREES_V10_SHA256:
        errors.append(f"{TREES_V10.name} has changed: SHA-256 {_sha256(TREES_V10)}, not {TREES_V10_SHA256}")
    return errors


def gold_instrument_errors(log_entries: list[dict]) -> list[str]:
    """Gold sheets are coded with the frozen codebook v1.2, trees_v1.1.md and
    criteria_v1.0.md, checked against the hashes in the last codebook_freeze
    log entry."""
    freezes = [e for e in log_entries if e.get("action") == "codebook_freeze"]
    if not freezes:
        return ["codebook v1.2 and trees_v1.1.md are not frozen yet: the registry log has no "
                "codebook_freeze entry (changes_v1.2_from_pilot.md Part D)"]
    f = freezes[-1]
    errors = []
    for path, key in ((CODEBOOK, "codebook_sha256"), (TREES_V11, "trees_sha256"),
                      (CRITERIA, "criteria_sha256")):
        if key not in f:
            errors.append(f"the codebook_freeze entry has no {key}")
        elif _sha256(path) != f[key]:
            errors.append(f"{path.name} has SHA-256 {_sha256(path)}, not the frozen {f[key]} "
                          f"(codebook_freeze, {f.get('at_utc')})")
    return errors

SENTENCES = re.compile(r"^S(\d+)(?:\s*-\s*S(\d+))?$")
Q20 = re.compile(r"^(doc_[0-9a-f]{10})\s+S(\d+)$")


@dataclass
class Report:
    errors: list[tuple[str, int, str]] = field(default_factory=list)     # document, sheet row, message
    notices: list[tuple[str, int, str]] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)
    exclusions: list[dict] = field(default_factory=list)
    counts: dict[str, Counter] = field(default_factory=dict)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sentence_range(value: str, n_sentences: int) -> tuple[int | None, int | None, str | None]:
    m = SENTENCES.match(value.replace(" ", "") if value else "")
    if not m:
        return None, None, f"sentences {value!r}: write S12, or S12-S13"
    first, last = int(m.group(1)), int(m.group(2) or m.group(1))
    if not 1 <= first <= last <= n_sentences:
        return None, None, (f"sentences {value}: the document has S1-S{n_sentences}"
                            + (", and a run goes forward" if first > last else ""))
    return first, last, None


def check(sheet_rows: list[dict], order: list[str], documents: dict[str, dict],
          records: dict[str, dict], trees, instrument_errors: list[str] = (),
          exclusion_rows: list[dict] = (), profile: Profile = PILOT) -> Report:
    """sheet_rows: read_sheet(). exclusion_rows: read_sheet(path, "exclusions").
    order: the sheet's documents in coding order.
    documents: registry fields by document_id (source, published_at,
    meeting_id, in_quiet_period, coding_text_sha256). records: the stored
    coding texts by document_id. trees: the profile's trees, loaded.
    instrument_errors: pilot_instrument_errors() or gold_instrument_errors()."""
    rep = Report(counts={d: Counter({k: 0 for k in profile.counts}) for d in order})
    rep.errors.extend(("", 0, e) for e in instrument_errors)
    for d in order:
        rec = records.get(d)
        if rec is None:
            rep.errors.append((d, 0, "no stored coding text (build-coding-texts)"))
        elif rec["sha256"] != documents[d]["coding_text_sha256"]:
            rep.errors.append((d, 0, "the stored coding text does not match its registered SHA-256"))
    position = {d: i for i, d in enumerate(order)}
    covered: dict[str, set[int]] = {d: set() for d in order}
    pending_q20 = []
    seen_ids: Counter = Counter()
    for r in sheet_rows:
        doc, n = r["document_id"], r["sheet_row"]
        errs = []

        def err(msg):
            errs.append(msg)

        if doc not in position:
            rep.errors.append((doc or "(no document_id)", n,
                               f"document_id {doc!r} is not {profile.doc_label}"))
            continue
        sentences = [s["text"] for s in records[doc]["sentences"]] if doc in records else []
        first, last, problem = _sentence_range(r["sentences"], len(sentences))
        if problem:
            err(problem)
        crit = r["criterion"]
        if crit == "B2":
            err("criterion B2 is retired and never valid")
        elif crit not in CRITERIA_VALUES:
            err(f"criterion {crit!r} is not one of {', '.join(CRITERIA_VALUES)}")
        is_other = crit == "other"
        if r["direction"] and r["direction"] not in DIRECTIONS:
            err(f"direction {r['direction']!r} is not one of the six values")
        if is_other:
            if r["tree_path"] or r["direction"]:
                err("criterion other: tree_path and direction stay empty (codebook §8)")
            if not r["note"]:
                err("criterion other: the note gives the reason")
        elif crit in CRITERIA_VALUES:
            if not r["tree_path"]:
                err("tree_path is required unless the criterion is other")
            if not r["direction"]:
                err("direction is required unless the criterion is other")
        if not r["attribution_type"]:
            err("attribution_type is required")
        elif r["attribution_type"] not in ATTRIBUTIONS:
            err(f"attribution_type {r['attribution_type']!r} is not one of the seven values")
        for q in (("q19", "forced_branch") if profile.gold else ("q19", "q21")):
            if r[q] not in ("", "yes"):
                err(f"{q} {r[q]!r}: yes or empty")
        if profile.gold and r["forced_branch"] == "yes":
            if is_other:
                err("forced_branch yes: other has no tree path to force")
            elif not r["note"]:
                err("forced_branch yes: the note says why (codebook §3 step 8)")
        if not profile.gold and r["q20"]:
            q = Q20.match(r["q20"])
            if not q:
                err(f"q20 {r['q20']!r}: write the earlier document and sentence, e.g. doc_0123456789 S4")
            elif q.group(1) not in position or position[q.group(1)] >= position[doc]:
                err(f"q20 {q.group(1)} is not a pilot document coded before {doc}")
            elif not 1 <= int(q.group(2)) <= len(records.get(q.group(1), {}).get("sentences", [])):
                err(f"q20: {q.group(1)} has no sentence S{q.group(2)}")
            else:
                pending_q20.append((doc, n, q.group(1), int(q.group(2))))

        path_consistent = ""
        if not is_other and crit in tree_mod.CRITERIA and r["tree_path"]:
            label, problem = tree_mod.follow(trees, crit, r["tree_path"])
            if problem and problem.startswith("invalid"):
                err(f"tree_path {r['tree_path']!r}: {problem}")
            else:
                path_consistent = label is not None and label == r["direction"]
                if not path_consistent and r["direction"] in DIRECTIONS:
                    rep.notices.append((doc, n, f"path_consistent false: {r['tree_path']} "
                                        + (f"ends at {label}" if label else problem)
                                        + f", direction {r['direction']}"))
        rep.counts[doc]["rows"] += 1
        rep.counts[doc]["other"] += is_other
        rep.counts[doc]["q19"] += r["q19"] == "yes"
        if profile.gold:
            rep.counts[doc]["forced"] += r["forced_branch"] == "yes"
        else:
            rep.counts[doc]["q20"] += bool(r["q20"])
            rep.counts[doc]["q21"] += r["q21"] == "yes"
        if errs:
            rep.errors.extend((doc, n, e) for e in errs)
            continue

        text = " ".join(sentences[first - 1:last])
        res = spans.verify(text, sentences)
        rep.counts[doc]["span_verified"] += res.span_verified
        if not res.span_verified:
            rep.notices.append((doc, n, "span_verified false"))
        elif res.span_matches > 1:
            rep.notices.append((doc, n, f"span_matches {res.span_matches}; the first, "
                                        f"S{res.first}, is used (§2.5)"))
        covered[doc].update(range(first, last + 1))
        sid = f"S{first}" + (f"-S{last}" if last != first else "")
        base = f"mp-{doc[4:]}-{sid}-{crit}"
        seen_ids[base] += 1
        claim_id = base if seen_ids[base] == 1 else f"{base}-{seen_ids[base]}"
        reg = documents[doc]
        rep.rows.append({
            "claim_id": claim_id, "document_id": doc, "source": reg["source"],
            "published_at": reg["published_at"], "meeting_id": reg["meeting_id"],
            "in_quiet_period": reg["in_quiet_period"],
            "verbatim_span": text, "criterion": crit,
            "tree_path": r["tree_path"] if not is_other else "",
            "direction": r["direction"] if not is_other else "",
            "attribution_type": r["attribution_type"],
            "span_start": res.span_start, "span_end": res.span_end,
            "span_verified": res.span_verified, "span_matches": res.span_matches,
            "context_window": json.dumps([sentences[first - 2] if first > 1 else "",
                                          sentences[last] if last < len(sentences) else ""],
                                         ensure_ascii=False),
            "direction_value": "" if is_other else DIRECTION_VALUE[r["direction"]],
            "path_consistent": path_consistent,
            **profile.provenance,
            "sentences": sid, "q19": r["q19"], "note": r["note"], "sheet_row": n,
            **({"forced_branch": r["forced_branch"], "sentence_first": res.first,
                "sentence_last": res.last} if profile.gold else
               {"q20": r["q20"], "q21": r["q21"]})})
    for doc, n, other, s in pending_q20:
        if s not in covered.get(other, set()):
            rep.notices.append((doc, n, f"q20 points to {other} S{s}, which no claim row covers"))
    _check_exclusions(rep, exclusion_rows, position, documents, records, covered, profile)
    return rep


def _check_exclusions(rep, rows, position, documents, records, covered, profile=PILOT) -> None:
    for r in rows:
        doc, where = r["document_id"], f"exclusions row {r['sheet_row']}"
        if doc not in position:
            rep.errors.append((doc or "(no document_id)", where,
                               f"document_id {doc!r} is not {profile.doc_label}"))
            continue
        sentences = [s["text"] for s in records[doc]["sentences"]] if doc in records else []
        errs = []
        first, last, problem = _sentence_range(r["sentences"], len(sentences))
        if problem:
            errs.append(problem)
        if r["reason"] not in profile.reasons:
            errs.append(f"reason {r['reason']!r} is not one of: " + "; ".join(profile.reasons))
        if r["q19"] not in ("", "yes"):
            errs.append(f"q19 {r['q19']!r}: yes or empty")
        if r["reason"] == "other" and not r["note"]:
            errs.append("reason other: the note says why")
        rep.counts[doc]["excluded"] += 1
        rep.counts[doc]["q19"] += r["q19"] == "yes"     # q19 counts both tabs (pilot_rules §5)
        if errs:
            rep.errors.extend((doc, where, e) for e in errs)
            continue
        if covered[doc] & set(range(first, last + 1)):
            rep.notices.append((doc, where, f"{r['sentences']} is also in a claim row"))
        rep.exclusions.append({
            "document_id": doc, "meeting_id": documents[doc]["meeting_id"],
            "sentences": f"S{first}" + (f"-S{last}" if last != first else ""),
            "verbatim_text": " ".join(sentences[first - 1:last]),
            "reason": r["reason"], "q19": r["q19"], "note": r["note"],
            **{k: profile.provenance[k] for k in ("coder", "criteria_version", "trees_version",
                                                  "codebook_version")},
            "sheet_row": r["sheet_row"]})


def write_csv(rows: list[dict], path: Path, fields: tuple[str, ...] = FIELDS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r[k] is None else r[k]) for k in fields})
    tmp.replace(path)


GOLD_COUNT_COLUMNS = {"claim_rows": "rows", "claim_rows_span_verified": "span_verified",
                      "other_rows": "other", "forced_rows": "forced", "excluded_rows": "excluded",
                      "q19_boundary": "q19"}
PILOT_COUNT_COLUMNS = {"claim_rows": "rows", "claim_rows_span_verified": "span_verified",
                       "other_rows": "other", "excluded_rows": "excluded", "q19_boundary": "q19", "q20_repeated": "q20",
                       "q21_no_type": "q21"}


def fill_pilot_sheet(path: Path, order: list[str], counts: dict[str, Counter],
                     columns: dict[str, str] | None = None) -> int:
    """Write the counts into the pilot sheet (or the gold timing sheet, with
    GOLD_COUNT_COLUMNS), for the documents whose end_time is filled
    (finished); nothing else in it changes. The count columns are added
    after claim_rows if the sheet lacks them."""
    columns = columns or PILOT_COUNT_COLUMNS
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header, rows = list(reader.fieldnames), list(reader)
    if [r["document_id"] for r in rows] != order:
        raise ValueError(f"{path}: its documents are not the stored order")
    for col in columns:
        if col not in header:
            header.insert(_insert_at(header, col), col)
    filled = 0
    for r in rows:
        for col in columns:
            r.setdefault(col, "")
        if r["end_time"].strip():
            for col, key in columns.items():
                r[col] = counts[r["document_id"]][key]
            filled += 1
        else:
            for col in columns:
                r[col] = ""
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)
    return filled


def _insert_at(header: list[str], col: str) -> int:
    """Count columns go in PILOT_COUNT_COLUMNS order, from claim_rows on."""
    names = list(PILOT_COUNT_COLUMNS)
    before = [c for c in names[:names.index(col)] if c in header]
    return header.index(before[-1]) + 1 if before else header.index("minutes") + 1
