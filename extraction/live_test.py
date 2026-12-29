"""The live test (DESIGN.md §9 step 5): does the provider accept the schema, and
what does a real answer look like?

Two invented documents are sent in the order A, B, A through the same path as a
real run, then one probe question about an invented bank. No corpus text is
read. The run is stored but never analysed.
"""

from __future__ import annotations

import csv
import json
import platform
import re
from datetime import datetime
from pathlib import Path

from . import client as client_mod
from . import probe
from . import prompt as prompt_mod
from . import schema as schema_mod
from . import verify as verify_mod
from .runs import (RUNS, Refused, _versions, _write_json, clean_code, log_attempts, outcome,
                   utc_now, utc_str)
from .view import user_message

DIR = Path(__file__).resolve().parent / "live_test"
ORDER = ("A", "B", "A")
BANK, BANK_DATE = "the Central Bank of Atlantis", "1 January 2000"
LABEL = re.compile(r"\bS\d+\b")
EXPECTED = DIR / "expected.csv"          # the author's coding, written before any call


def expected(document: str) -> list[dict]:
    with EXPECTED.open(encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["document"] == document]


def _sentences(item: dict) -> str:
    if not item["span_verified"]:
        return "unverified"
    f, l = item["sentence_first"], item["sentence_last"]
    return f"S{f}" if f == l else f"S{f}-S{l}"


def items(v) -> list[dict]:
    """Every claim and exclusion of a verified answer, in full."""
    out = [{"kind": "claim", "sentences": _sentences(c), "criterion": c["criterion"],
            "tree_option": c["tree_option"], "tree_path": c["tree_path"], "direction": c["direction"],
            "attribution_type": c["attribution_type"], "forced_branch": c["forced_branch"],
            "span_verified": c["span_verified"], "verbatim_span": c["verbatim_span"]} for c in v.claims]
    out += [{"kind": "exclusion", "sentences": _sentences(e), "reason": e["reason"],
             "span_verified": e["span_verified"], "verbatim_span": e["verbatim_span"]} for e in v.exclusions]
    return out


def compare(document: str, got: list[dict]) -> list[dict]:
    """Each sentence the model or expected.csv codes, the two side by side."""
    def key(s):
        return int(s.split("-")[0][1:]) if s.startswith("S") else 10_000
    exp = [r for r in expected(document) if r["kind"] != "none"]
    sentences = sorted({r["sentence"] for r in exp} | {g["sentences"] for g in got}, key=key)
    show_e = lambda r: (f"{r['criterion']} {r['tree_path']} -> {r['label']} [{r['attribution_type']}]"
                        if r["kind"] == "claim" else f"excluded: {r['reason']}")
    show_g = lambda g: (f"{g['criterion']} {g['tree_path']} -> {g['direction']} [{g['attribution_type']}]"
                        + (" forced" if g["forced_branch"] else "")
                        if g["kind"] == "claim" else f"excluded: {g['reason']}")
    return [{"sentences": s, "expected": [show_e(r) for r in exp if r["sentence"] == s],
             "model": [show_g(g) for g in got if g["sentences"] == s]} for s in sentences]


def records() -> dict[str, dict]:
    return {k: json.loads((DIR / f"{k}.json").read_text(encoding="utf-8")) for k in sorted(set(ORDER))}


def probe_question() -> str:
    text = probe.template().strip()
    if "the ECB Governing Council" not in text or "{date}" not in text:
        raise ValueError("the probe template no longer names the ECB Governing Council and {date}")
    return text.replace("the ECB Governing Council", BANK).replace("{date}", BANK_DATE)


def _call(backend, folder: Path, n: int, label: str, system: str, user: str, schema: dict,
          name: str, sleep) -> dict:
    """One call; a request or transport error is recorded, not raised, so
    the report shows whether the schema was accepted."""
    key = f"{n}-{label}"
    kw = {"sleep": sleep} if sleep else {}
    try:
        result = backend.complete(system, user, schema, name=name, **kw)
    except (client_mod.TransportError, client_mod.RequestError) as e:
        log_attempts(folder, key, e)
        _write_json(folder / "calls" / f"{key}.json", {"label": label, "error": str(e),
                                                       "attempts": e.attempts})
        return {"call": key, "http_status": e.http_status, "schema_accepted": False,
                "error": str(e), "attempts": len(e.attempts)}
    call = result.to_json()
    _write_json(folder / "calls" / f"{key}.json", {"label": label, "call": call})
    return {"call": key, "http_status": call["http_status"], "schema_accepted": call["http_status"] == 200,
            "model_returned": call["model_returned"], "finish_reason": call["finish_reason"],
            "refusal": call["refusal"], "usage": call["usage"], "seconds": call["seconds"],
            "attempts": len(call["attempts"]), "_call": call}


def run(root: Path, backend: client_mod.Backend, now: datetime | None = None, sleep=None) -> dict:
    now = now or utc_now()
    code = clean_code()
    recs = records()
    for r in recs.values():
        user_message(r)                     # checks the record's own hash
    p = prompt_mod.build()
    schema = json.loads(schema_mod.SCHEMA_FILE.read_text(encoding="utf-8"))
    folder = root / RUNS / f"live-test-{now.strftime('%Y%m%dT%H%M%SZ')}"
    if folder.exists():
        raise Refused(f"{folder} exists")
    (folder / "calls").mkdir(parents=True)
    manifest = {
        "run_id": folder.name, "run_type": "live_test", "analysed": False,
        "started_utc": utc_str(now), "ended_utc": None,
        "code": {**code, "python": platform.python_version(), "packages": _versions()},
        "parameters": backend.params(), "tools": "none",
        "data_protection": {"store": False, "corpus_text": "none: invented texts only"},
        "hashes": {"prompt_sha256": p.sha256, "wrapper_sha256": p.wrapper_sha256,
                   "schema_sha256": prompt_mod._sha256(schema_mod.SCHEMA_FILE.read_bytes()),
                   **{f"record_{k}": r["sha256"] for k, r in recs.items()},
                   **probe.hashes()},
        "order": [*ORDER, "probe"],
    }
    _write_json(folder / "manifest.json", manifest)

    calls, documents, answers = [], [], []
    for n, label in enumerate(ORDER, 1):
        rec = recs[label]
        c = _call(backend, folder, n, label, p.text, user_message(rec), schema, "extraction_v1", sleep)
        doc = {"call": c["call"], "document": label}
        raw = c.pop("_call", None)
        if raw:
            answer, failed = outcome(raw)
            answers.append((label, raw["output_text"]))
            if failed:
                doc["failure"] = failed[0]
            else:
                v = verify_mod.verify(rec, answer)
                if v.failed:
                    doc["failure"], doc["schema_errors"] = "schema", v.schema_errors
                else:
                    found = items(v)
                    doc.update(claims=len(v.claims), exclusions=len(v.exclusions),
                               claims_span_verified=sum(x["span_verified"] for x in v.claims),
                               exclusions_span_verified=sum(x["span_verified"] for x in v.exclusions),
                               path_inconsistent=sum(x["path_consistent"] is False for x in v.claims),
                               criteria=[x["criterion"] for x in v.claims],
                               exclusion_reasons=[x["reason"] for x in v.exclusions],
                               label_in_span=[x["verbatim_span"][:60] for x in found
                                              if LABEL.search(x["verbatim_span"])],
                               paths_from_L1_1=sum(c["tree_path"].startswith("L1.1") for c in v.claims),
                               items=found, beside_expected=compare(label, found))
        else:
            doc["failure"] = "no response"
        calls.append(c)
        documents.append(doc)

    c = _call(backend, folder, len(ORDER) + 1, "probe", "", probe_question(), probe.SCHEMA, probe.NAME, sleep)
    raw = c.pop("_call", None)
    probe_answer = None
    if raw:
        answer, failed = outcome(raw)
        probe_answer = failed[0] if failed else answer
    calls.append(c)

    a_texts = [t for label, t in answers if label == "A"]
    report = {"run_id": folder.name, "calls": calls, "documents": documents,
              "a_answers_identical": (a_texts[0] == a_texts[1]) if len(a_texts) == 2 else None,
              "probe_question": probe_question(), "probe_answer": probe_answer}
    _write_json(folder / "report.json", report)
    manifest["ended_utc"] = utc_str(utc_now())
    manifest["model"] = {"requested": backend.params()["model"],
                         "returned": sorted({x["model_returned"] for x in calls if x.get("model_returned")})}
    _write_json(folder / "manifest.json", manifest)
    return report
