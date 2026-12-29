"""Extraction runs (DESIGN.md §4-§6): run folders, manifests, checks and resumption.

Each run folder (in the data folder) keeps every call exactly as sent and
received, the claims and exclusions, the failed documents and a manifest.
Documents are called one at a time in a fixed order. A stopped run resumes at
the next document if nothing has changed; no document is called twice in one
run.

A run refuses to start or resume if the repository has uncommitted changes,
there is no basis for sending the texts, or a document is not in the corpus
freeze or its coding text has changed. The date-blind run applies the frozen
date-removal rule (dateblind.py) to each document.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import subprocess
from collections import Counter
from datetime import date, datetime, timezone
from importlib import metadata
from pathlib import Path

from claims.gold import gold_meetings as _gold_meetings

from . import client as client_mod
from . import dateblind
from . import prompt as prompt_mod
from . import schema as schema_mod
from . import verify as verify_mod
from .view import check_record, user_message

REPO = Path(__file__).resolve().parent.parent
RUNS = Path("runs")
CODING = Path("coding")
LOG = prompt_mod.LOG
COMPARISON = RUNS / "modal_comparison.csv"      # written later, from the decision model
DATEBLIND_CHECK = Path("work") / "dateblind_check.txt"

RUN_TYPES = ("pilot", "main", "rerun", "extra_rerun", "date_blind", "second_model")
PILOT_MEETINGS = ("2023-03-16", "2026-06-11")
MIN_RERUN_GAP_DAYS = 14
EXTRA_RERUNS = 8
CODEBOOK_VERSION, CRITERIA_VERSION, TREES_VERSION = "1.2", "1.0", "1.1"

SPAN = ("span_start", "span_end", "sentence_first", "sentence_last", "span_verified",
        "span_matches", "context_window")
PROVENANCE = ("coder", "run_id", "run_type", "criteria_version", "trees_version",
              "codebook_version", "model_id", "rejection_type")
CLAIM_FIELDS = ("claim_id", "document_id", "source", "published_at", "meeting_id", "in_quiet_period",
                "verbatim_span", "criterion", "tree_path", "direction", "attribution_type",
                "forced_branch", *SPAN, "direction_value", "path_consistent", *PROVENANCE, "item")
EXCLUSION_FIELDS = ("document_id", "meeting_id", "verbatim_span", "reason", *SPAN, *PROVENANCE, "item")
FAILURE_FIELDS = ("document_id", "reason", "detail")


class Refused(Exception):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_str(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class JsonlLog:
    """The registry log, read and appended as Registry.log_event does. The
    CLI passes the Registry itself; tests use this."""

    def __init__(self, root: Path):
        self.path = root / LOG

    def log_entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]

    def log_event(self, action: str, details: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at_utc": utc_str(utc_now()), "action": action, **details},
                                ensure_ascii=False, default=str) + "\n")


def _last(entries: list[dict], action: str) -> dict | None:
    found = [e for e in entries if e.get("action") == action]
    return found[-1] if found else None


def _write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _write_csv(path: Path, rows: list[dict], fields: tuple[str, ...]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r[k] is None else r[k]) for k in fields})
    os.replace(tmp, path)


# --- the registry log entries this module writes ----------------------------------

def record_retention(log, on: str, source: str, wording: str, covers_abuse_monitoring: bool) -> dict:
    """The basis for sending corpus text (DESIGN.md §6): the library's written
    confirmation, or zero data retention. Written once."""
    if _last(log.log_entries(), "retention_basis"):
        raise Refused("the registry log already has a retention_basis entry; it is written once")
    try:
        date.fromisoformat(on)
    except ValueError:
        raise Refused(f"date {on!r}: write YYYY-MM-DD") from None
    if not source.strip() or not wording.strip():
        raise Refused("the source and the wording are both required")
    details = {"date": on, "source": source.strip(), "wording": wording,
               "covers_abuse_monitoring_retention": bool(covers_abuse_monitoring)}
    log.log_event("retention_basis", details)
    return details


def instruments(log) -> dict:
    """The prompt and schema as they are now, the frozen files checked
    against codebook_freeze (prompt.build refuses otherwise), and the schema
    file checked against the trees it is built from."""
    entries = log.log_entries()
    try:
        p = prompt_mod.build(log_entries=entries)
    except prompt_mod.FrozenFileChanged as e:
        raise Refused(str(e)) from None
    blob = schema_mod.SCHEMA_FILE.read_bytes()
    if blob.decode("utf-8") != schema_mod.dumps(schema_mod.build()):
        raise Refused(f"{schema_mod.SCHEMA_FILE.name} is not what schema.py builds from the trees")
    freeze = _last(entries, "codebook_freeze")
    return {"prompt": p, "schema": json.loads(blob), "hashes": {
        "prompt_sha256": p.sha256, "wrapper_sha256": p.wrapper_sha256,
        **{key: digest for (_, key, _), digest in zip(prompt_mod.FROZEN, p.frozen_sha256.values())},
        "schema_sha256": hashlib.sha256(blob).hexdigest(),
        "checked_against": f"codebook_freeze {freeze['at_utc']}"}}


def prompt_freeze(root: Path, log) -> dict:
    """Once, after the pilot: the prompt and schema SHA-256 go to the log.
    Refused before a finished pilot run with the prompt and schema as they
    are now."""
    entries = log.log_entries()
    if _last(entries, "prompt_freeze"):
        raise Refused("the registry log already has a prompt_freeze entry; it is written once")
    hashes = instruments(log)["hashes"]
    pilots = [m for m in manifests(root) if m["run_type"] == "pilot" and m["ended_utc"]]
    if not pilots:
        raise Refused("no finished pilot run: the prompt is frozen after the pilot (row 87)")
    current = [m["run_id"] for m in pilots
               if (m["hashes"]["prompt_sha256"], m["hashes"]["schema_sha256"])
               == (hashes["prompt_sha256"], hashes["schema_sha256"])]
    if not current:
        raise Refused("no finished pilot run used the prompt and schema as they are now")
    details = {"prompt_sha256": hashes["prompt_sha256"], "schema_sha256": hashes["schema_sha256"],
               "wrapper_sha256": hashes["wrapper_sha256"], "pilot_run_ids": current,
               "all_pilot_run_ids": [m["run_id"] for m in pilots]}
    log.log_event("prompt_freeze", details)
    return details


def date_rule_freeze(root: Path, log) -> dict:
    """Once, before the main run: run the rule's invented cases, refuse if
    any fails, and log the SHA-256 of dateblind.py (date_rule_freeze)."""
    clean_code()
    if _last(log.log_entries(), "date_rule_freeze"):
        raise Refused("the registry log already has a date_rule_freeze entry; it is written once")
    if any(m["run_type"] == "main" for m in manifests(root)):
        raise Refused("a main run exists: the date-removal rule is frozen before the main run")
    errors = dateblind.check_cases()
    if errors:
        raise Refused("the date-removal rule fails its invented cases:\n" + "\n".join(errors))
    details = {"dateblind_sha256": dateblind.sha256(), "cases": len(dateblind.CASES)}
    log.log_event("date_rule_freeze", details)
    return details


# --- gating ---------------------------------------------------------------------

def manifests(root: Path) -> list[dict]:
    out = []
    for path in sorted((root / RUNS).glob("*/manifest.json")):
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def _comparison(root: Path) -> list[dict]:
    path = root / COMPARISON
    if not path.exists():
        raise Refused(f"no {COMPARISON}: the comparison of the main run's and the rerun's modal "
                      "decisions comes from the decision model, later (row 69)")
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# --- the corpus freeze (DESIGN.md §7, §9 step 6) -------------

CORPUS_SETS = ("pilot", "main", "sma_check", "gold")
# The frozen sets each run type reads. The SMA-check stories are extracted in
# the main run.
RUN_SETS = {"pilot": ("pilot",), "main": ("main", "sma_check"), "rerun": ("gold",),
            "extra_rerun": ("gold",), "date_blind": ("gold",), "second_model": ("gold",)}


def corpus_freeze_entry(entries: list[dict]) -> dict:
    e = _last(entries, "corpus_freeze")
    if not e:
        raise Refused("no corpus_freeze entry: every run reads its documents from the corpus "
                      "freeze (extraction corpus-freeze)")
    return e


def frozen_documents(entries: list[dict], run_type: str) -> dict[str, str]:
    """document_id -> coding-text SHA-256 of a run type's frozen sets."""
    e = corpus_freeze_entry(entries)
    if run_type not in RUN_SETS:
        raise Refused(f"run type {run_type!r} is not one of {', '.join(RUN_TYPES)}")
    return {d: h for name in RUN_SETS[run_type] for d, h in e["sets"][name]["documents"]}


def check_frozen(entries: list[dict], run_type: str, docs: list[dict], meeting: str | None = None) -> str:
    """Refuse documents that are not the run type's frozen documents (all of
    them; for an extra_rerun, all of them at the meeting), or whose
    registered coding-text SHA-256 differs from the frozen one. Returns the
    freeze's time."""
    frozen = frozen_documents(entries, run_type)
    for d in docs:
        if d["document_id"] not in frozen:
            raise Refused(f"{d['document_id']}: not a frozen document of a {run_type} run (corpus_freeze)")
        if d.get("coding_text_sha256") != frozen[d["document_id"]]:
            raise Refused(f"{d['document_id']}: its registered coding-text SHA-256 differs from the "
                          "corpus freeze")
    if run_type != "extra_rerun" and {d["document_id"] for d in docs} != set(frozen):
        raise Refused(f"a {run_type} run takes every frozen document of its sets "
                      f"({len(frozen)}), not {len(docs)}")
    return corpus_freeze_entry(entries)["at_utc"]


def gate(root: Path, log, run_type: str, docs: list[dict], hashes: dict, meeting: str | None = None,
         now: datetime | None = None, gold_meetings: set[str] | None = None,
         run_id: str | None = None) -> dict:
    """Refuse a run DESIGN.md §6 does not allow, or whose documents are not
    the corpus freeze's (check_frozen); otherwise return what the manifest
    records about the gate."""
    out = _gate(root, log, run_type, docs, hashes, meeting, now, gold_meetings, run_id)
    out["corpus_freeze"] = check_frozen(log.log_entries(), run_type, docs, meeting)
    return out


def _gate(root: Path, log, run_type: str, docs: list[dict], hashes: dict, meeting: str | None = None,
          now: datetime | None = None, gold_meetings: set[str] | None = None,
          run_id: str | None = None) -> dict:
    """DESIGN.md §6, per run type. docs: the run's documents, with their
    registry fields (meeting_id, period, status, ...). run_id: the run being
    resumed, which does not count against itself."""
    now = now or utc_now()
    entries = log.log_entries()
    gold = gold_meetings if gold_meetings is not None else _gold_meetings()
    if run_type not in RUN_TYPES:
        raise Refused(f"run type {run_type!r} is not one of {', '.join(RUN_TYPES)}")
    if not docs:
        raise Refused("no documents")
    retention = _last(entries, "retention_basis")
    if not retention:
        raise Refused("no retention_basis entry in the registry log: no corpus text is sent "
                      "before the basis is recorded (record-retention)")
    out = {"retention_basis": retention, "warnings": []}
    selected_main = all(d["period"] == "main" and d["status"] == "selected" for d in docs)
    freeze = _last(entries, "prompt_freeze")
    if run_type == "pilot":
        if not _last(entries, "gold_freeze"):
            raise Refused("no gold_freeze entry: the prompt pilot runs after the gold standard is frozen")
        if freeze:
            raise Refused("the prompt is frozen (prompt_freeze): the pilot is over")
        if not selected_main or {d["meeting_id"] for d in docs} - set(PILOT_MEETINGS):
            raise Refused("the pilot takes only the selected main-period documents of "
                          + " and ".join(PILOT_MEETINGS))
        return out
    if not freeze:
        raise Refused("no prompt_freeze entry: the prompt is frozen after the pilot (prompt-freeze)")
    for key in ("prompt_sha256", "schema_sha256"):
        if hashes[key] != freeze[key]:
            raise Refused(f"{key} is now {hashes[key]}, not the frozen {freeze[key]} "
                          f"(prompt_freeze, {freeze['at_utc']})")
    out["prompt_freeze"] = freeze["at_utc"]
    rule = _last(entries, "date_rule_freeze")
    if run_type == "main":
        if not rule:
            raise Refused("no date_rule_freeze entry: the date-removal rule is frozen before the "
                          "main run (date-rule-freeze)")
        return out
    if run_type == "second_model":
        raise Refused("the second-model run is an extension, not built (§0.5 row 12)")
    if not selected_main or {d["meeting_id"] for d in docs} - gold:
        raise Refused(f"a {run_type} takes only selected main-period documents of the gold meetings")
    if run_type == "date_blind":
        if not rule:
            raise Refused("the date-removal rule is not frozen (date_rule_freeze)")
        if dateblind.sha256() != rule["dateblind_sha256"]:
            raise Refused(f"dateblind.py hashes to {dateblind.sha256()}, not the frozen "
                          f"{rule['dateblind_sha256']} (date_rule_freeze, {rule['at_utc']})")
        out["date_rule_freeze"] = rule["at_utc"]
        return out
    ids = {d["document_id"] for d in docs}
    mains = [m for m in manifests(root) if m["run_type"] == "main" and m["ended_utc"]
             and ids <= {x["document_id"] for x in m["documents"]}]
    if not mains:
        raise Refused(f"no finished main run holds these documents: a {run_type} follows the main run")
    if run_type == "rerun":
        main = mains[-1]
        gap = (now - parse_utc(main["ended_utc"])).total_seconds() / 86400
        out.update(main_run_id=main["run_id"], gap_days=round(gap, 2))
        if gap < MIN_RERUN_GAP_DAYS:
            out["warnings"].append(f"the rerun follows the main run after {gap:.1f} days, under "
                                   f"{MIN_RERUN_GAP_DAYS} (rows 88 and 164: the gap used is reported)")
        return out
    # extra_rerun
    if not meeting or meeting not in gold:
        raise Refused("an extra_rerun names one gold meeting (--meeting)")
    if {d["meeting_id"] for d in docs} != {meeting}:
        raise Refused(f"an extra_rerun takes only the documents of {meeting}")
    reruns = {m["run_id"] for m in manifests(root) if m["run_type"] == "rerun" and m["ended_utc"]}
    rows = [r for r in _comparison(root) if r["meeting_id"] == meeting]
    if not rows:
        raise Refused(f"{COMPARISON} has no row for {meeting}")
    row = rows[-1]
    if row["main_run_id"] not in {m["run_id"] for m in mains} or row["rerun_id"] not in reruns:
        raise Refused(f"{COMPARISON}: {meeting} does not name a finished main run and rerun")
    if row["main_modal"] == row["rerun_modal"]:
        raise Refused(f"at {meeting} the two runs' modal decisions agree: no extra re-runs (row 69)")
    done = [m for m in manifests(root) if m["run_type"] == "extra_rerun"
            and m["gate"].get("meeting") == meeting and m["run_id"] != run_id]
    if len(done) >= EXTRA_RERUNS:
        raise Refused(f"{meeting} has its {EXTRA_RERUNS} extra re-runs")
    out.update(meeting=meeting, comparison=row, extra_rerun_number=len(done) + 1)
    return out


# --- running --------------------------------------------------------------------

def _git() -> dict:
    def run(*args):
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True,
                              check=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def clean_code() -> dict:
    """The commit, refused if the repository has uncommitted changes: the
    manifest's commit must be the code that ran."""
    g = _git()
    if g["dirty"]:
        raise Refused("the repository has uncommitted changes: commit them first, so the "
                      "manifest's commit is the code that runs")
    return g


def _versions() -> dict:
    out = {}
    for pkg in ("openai", "pysbd", "jsonschema"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    return out


def load_record(root: Path, document_id: str) -> dict:
    path = root / CODING / f"{document_id}.json"
    if not path.exists():
        raise Refused(f"{document_id}: no stored coding text")
    return json.loads(path.read_text(encoding="utf-8"))


def prepared(root: Path, run_type: str, document_id: str, expected_sha256: str) -> dict:
    """The record the model reads and its answer is verified against: the
    stored coding text, its hash checked; for a date-blind run, blinded."""
    record = load_record(root, document_id)
    check_record(record, expected_sha256)
    if run_type == "date_blind":
        record, _ = dateblind.blind(record)
    return record


def _view_sha256(record: dict) -> str:
    return hashlib.sha256(user_message(record).encode("utf-8")).hexdigest()


def _documents(docs: list[dict]) -> list[dict]:
    return [{"document_id": d["document_id"], "coding_text_sha256": d["coding_text_sha256"]}
            for d in sorted(docs, key=lambda d: d["document_id"])]


def start(root: Path, log, backend: client_mod.Backend, run_type: str, docs: list[dict],
          meeting: str | None = None, run_id: str | None = None, now: datetime | None = None,
          gold_meetings: set[str] | None = None) -> Path:
    """Check the gate and every document, then create the run folder and
    its manifest. Nothing is called yet."""
    now = now or utc_now()
    code = clean_code()
    inst = instruments(log)
    gated = gate(root, log, run_type, docs, inst["hashes"], meeting, now, gold_meetings)
    blinded = {}
    for d in docs:
        if not d.get("coding_text_sha256"):
            raise Refused(f"{d['document_id']}: no coding text built")
        record = prepared(root, run_type, d["document_id"], d["coding_text_sha256"])
        if run_type == "date_blind":
            blinded[d["document_id"]] = {"removed": record["date_blind"]["removed"],
                                         "view_sha256": _view_sha256(record)}
    run_id = run_id or f"{run_type}-{now.strftime('%Y%m%dT%H%M%SZ')}"
    folder = root / RUNS / run_id
    if folder.exists():
        raise Refused(f"{folder} exists; resume it instead")
    (folder / "calls").mkdir(parents=True)
    params = backend.params()
    manifest = {
        "run_id": run_id, "run_type": run_type, "started_utc": utc_str(now), "ended_utc": None,
        "code": {**code, "python": platform.python_version(), "packages": _versions()},
        "model": {"requested": params["model"], "returned": []},
        "parameters": params, "tools": "none",
        "data_protection": {"store": False, "retention_basis": gated.pop("retention_basis")},
        "hashes": inst["hashes"],
        "documents": _documents(docs), "order": "sorted by document_id, one call at a time",
        "gate": gated,
        "calls": {}, "tokens": {"input": 0, "cached": 0, "output": 0, "calls": 0},
        "failures": {"count": 0, "reasons": {}, "documents": []},
        "registry": {d["document_id"]: {k: d[k] for k in ("source", "published_at", "meeting_id",
                                                           "in_quiet_period")} for d in docs},
    }
    if run_type == "date_blind":
        manifest["date_blind"] = {"rule_sha256": dateblind.sha256(),
                                  "documents": {k: blinded[k] for k in sorted(blinded)}}
    _write_json(folder / "manifest.json", manifest)
    return folder


def pending(folder: Path) -> list[str]:
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return [d["document_id"] for d in m["documents"]
            if not (folder / "calls" / f"{d['document_id']}.json").exists()]


def execute(root: Path, log, backend: client_mod.Backend, folder: Path, docs: list[dict] | None = None,
            sleep=None, gold_meetings: set[str] | None = None) -> dict:
    """Call every document without a stored call, in order; then write the
    CSVs. On resumption (docs given) the run must be what it was."""
    path = folder / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    if clean_code()["commit"] != m["code"]["commit"]:
        raise Refused(f"{m['run_id']}: the code is not the commit the run started at, {m['code']['commit']}")
    inst = instruments(log)
    frozen = frozen_documents(log.log_entries(), m["run_type"])
    if any(frozen.get(d["document_id"]) != d["coding_text_sha256"] for d in m["documents"]):
        raise Refused(f"{m['run_id']}: its documents or their coding texts differ from the corpus freeze")
    if docs is not None:
        if _documents(docs) != m["documents"]:
            raise Refused(f"{m['run_id']}: its documents or their coding texts have changed")
        gate(root, log, m["run_type"], docs, inst["hashes"], m["gate"].get("meeting"),
             gold_meetings=gold_meetings, run_id=m["run_id"])
    for key in ("prompt_sha256", "schema_sha256"):
        if inst["hashes"][key] != m["hashes"][key]:
            raise Refused(f"{m['run_id']}: {key} is now {inst['hashes'][key]}, not the run's {m['hashes'][key]}")
    if backend.params() != m["parameters"]:
        raise Refused(f"{m['run_id']}: the call parameters differ from the run's")
    system, schema = inst["prompt"].text, inst["schema"]
    expected = {d["document_id"]: d["coding_text_sha256"] for d in m["documents"]}
    for doc in pending(folder):
        record = prepared(root, m["run_type"], doc, expected[doc])
        if m["run_type"] == "date_blind" and _view_sha256(record) != m["date_blind"]["documents"][doc]["view_sha256"]:
            raise Refused(f"{m['run_id']}: {doc}: the blinded view differs from the run's")
        user = user_message(record)
        try:
            kw = {"sleep": sleep} if sleep else {}
            result = backend.complete(system, user, schema, **kw)
        except (client_mod.TransportError, client_mod.RequestError) as e:
            log_attempts(folder, doc, e)
            raise
        call = result.to_json()
        _write_json(folder / "calls" / f"{doc}.json",
                    {"document_id": doc, "coding_text_sha256": expected[doc], "call": call})
        m["calls"][doc] = {k: call[k] for k in ("model_returned", "finish_reason", "http_status",
                                                 "seconds", "usage", "attempts")}
        _tally(m)
        _write_json(path, m)
    write_outputs(root, folder, m)
    m["ended_utc"] = utc_str(utc_now())
    _write_json(path, m)
    return m


def log_attempts(folder: Path, key: str, e: Exception) -> None:
    """Every attempt of a call that failed in transport after every retry,
    or with a request error, one line each."""
    with (folder / "transport_errors.jsonl").open("a", encoding="utf-8") as fh:
        for a in getattr(e, "attempts", None) or [{"error": str(e)}]:
            fh.write(json.dumps({"key": key, "final_error": str(e), **a}, ensure_ascii=False) + "\n")


def _tally(m: dict) -> None:
    calls = m["calls"].values()
    m["model"]["returned"] = sorted({c["model_returned"] for c in calls if c["model_returned"]})
    m["tokens"] = {"input": sum(c["usage"].get("input_tokens") or 0 for c in calls),
                   "cached": sum(c["usage"].get("cached_tokens") or 0 for c in calls),
                   "output": sum(c["usage"].get("output_tokens") or 0 for c in calls),
                   "calls": len(m["calls"])}


def outcome(call: dict) -> tuple[object, tuple[str, str] | None]:
    """(parsed answer, None), or (None, (reason, detail)) for a failed
    document. Never retried, never repaired."""
    if call["refusal"]:
        return None, ("refusal", call["refusal"])
    if call["finish_reason"] != "completed":
        return None, ("truncated" if call["finish_reason"] == "max_output_tokens" else "incomplete",
                      str(call["finish_reason"]))
    if not call["output_text"]:
        return None, ("empty answer", "")
    try:
        return json.loads(call["output_text"]), None
    except json.JSONDecodeError as e:
        return None, ("invalid JSON", str(e))


def write_outputs(root: Path, folder: Path, m: dict) -> Counter:
    """claims.csv, exclusions.csv and failures.csv, from the stored calls
    (verify.py on each answer), and the failures in the manifest. Run again
    by the verify command; the result is the same."""
    claims, exclusions, failures, results = [], [], [], []
    prov = {"coder": "model", "run_id": m["run_id"], "run_type": m["run_type"],
            "criteria_version": CRITERIA_VERSION, "trees_version": TREES_VERSION,
            "codebook_version": CODEBOOK_VERSION, "model_id": m["model"]["requested"],
            "rejection_type": ""}
    for d in m["documents"]:
        doc = d["document_id"]
        path = folder / "calls" / f"{doc}.json"
        if not path.exists():
            continue
        call = json.loads(path.read_text(encoding="utf-8"))["call"]
        answer, failed = outcome(call)
        if failed:
            failures.append({"document_id": doc, "reason": failed[0], "detail": failed[1]})
            continue
        v = verify_mod.verify(prepared(root, m["run_type"], doc, d["coding_text_sha256"]), answer)
        results.append(v)
        if v.failed:
            failures.append({"document_id": doc, "reason": "schema", "detail": "; ".join(v.schema_errors)})
            continue
        reg = m["registry"][doc]
        for i, c in enumerate(v.claims, 1):
            claims.append({**c, **reg, **prov, "document_id": doc, "item": i,
                           "claim_id": f"{m['run_id']}-{doc[4:]}-{i}"})
        for i, e in enumerate(v.exclusions, 1):
            exclusions.append({**e, **prov, "document_id": doc, "meeting_id": reg["meeting_id"], "item": i})
    _write_csv(folder / "claims.csv", claims, CLAIM_FIELDS)
    _write_csv(folder / "exclusions.csv", exclusions, EXCLUSION_FIELDS)
    _write_csv(folder / "failures.csv", failures, FAILURE_FIELDS)
    m["failures"] = {"count": len(failures), "reasons": dict(Counter(f["reason"] for f in failures)),
                     "documents": [{"document_id": f["document_id"], "reason": f["reason"]} for f in failures]}
    n = verify_mod.counts(results)
    n["failures"] = len(failures)
    return n


def reverify(root: Path, run_id: str) -> Counter:
    folder = root / RUNS / run_id
    path = folder / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    n = write_outputs(root, folder, m)
    _write_json(path, m)
    return n


def estimate(m: dict, n_documents: int, price_input: float, price_cached: float,
             price_output: float) -> dict:
    """The cost of n_documents calls, from a run's real token counts per call
    (the pilot's, before the main run), at prices per million tokens given
    on the day (DESIGN.md §7)."""
    t = m["tokens"]
    if not t["calls"]:
        raise Refused(f"{m['run_id']} has no calls")
    per = {k: t[k] / t["calls"] for k in ("input", "cached", "output")}
    cost = n_documents * ((per["input"] - per["cached"]) * price_input + per["cached"] * price_cached
                          + per["output"] * price_output) / 1e6
    return {"from_run": m["run_id"], "calls": t["calls"], "tokens": {k: t[k] for k in ("input", "cached", "output")},
            "per_call": {k: round(v, 1) for k, v in per.items()}, "documents": n_documents,
            "cost": round(cost, 2)}


def dateblind_check(root: Path, docs: list[dict], gold_meetings: set[str] | None = None,
                    out_name: str | None = None) -> dict:
    """The rule on real text before it is frozen: the selected main-period
    documents of the two pilot meetings, never a gold meeting. Writes
    work/dateblind_check.txt in the data folder: each changed line before (-)
    and after (+), and each unchanged line still holding a four-digit number
    or a month name (?). Never overwritten."""
    gold = gold_meetings if gold_meetings is not None else _gold_meetings()
    meetings = {d["meeting_id"] for d in docs}
    if meetings & gold:
        raise Refused("the check never reads a gold meeting")
    if not docs or meetings - set(PILOT_MEETINGS) or not all(
            d["period"] == "main" and d["status"] == "selected" for d in docs):
        raise Refused("the check takes only the selected main-period documents of "
                      + " and ".join(PILOT_MEETINGS))
    out = root / (DATEBLIND_CHECK.parent / out_name if out_name else DATEBLIND_CHECK)
    if out_name and (Path(out_name).name != out_name or not out_name.endswith(".txt")):
        raise Refused(f"{out_name!r}: a .txt file name in {DATEBLIND_CHECK.parent}/, no folders")
    if out.exists():
        raise Refused(f"{out} exists; it is never overwritten")
    lines = [f"Date-removal check: dateblind.py {dateblind.sha256()}",
             "- before, + after: a changed line; ? an unchanged line with a four-digit number or a month name", ""]
    n = Counter(documents=len(docs))
    for d in sorted(docs, key=lambda d: d["document_id"]):
        record = load_record(root, d["document_id"])
        check_record(record, d["coding_text_sha256"])
        blinded, removed = dateblind.blind(record)
        n.update(removed)
        before = coding_text_view(record).split("\n")
        after = coding_text_view(blinded).split("\n")
        if len(before) != len(after):
            raise RuntimeError(f"{d['document_id']}: the rule changed the number of lines")
        lines.append(f"== {d['document_id']} ({d['meeting_id']})")
        for b, a in zip(before, after):
            if b != a:
                lines += [f"- {b}", f"+ {a}"]
                n["changed_lines"] += 1
            elif dateblind.MONTH_OR_YEAR.search(b) and not b.startswith("Document "):
                lines.append(f"? {b}")
                n["flagged_lines"] += 1
        lines.append("")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return dict(n)


def coding_text_view(record: dict) -> str:
    return dateblind.coding_text.view(record)
