"""The knowledge probe: does the model know the decisions without any document?

One call per meeting, with the meeting's date and no document, same model and
parameters as the extraction runs. Each answer is compared with the actual
decision. The report gives the share answered and the accuracy before and after
the snapshot's release date. Runs once; a stopped probe resumes.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import jsonschema

from . import client as client_mod
from .runs import (RUNS, Refused, _versions, _write_csv, _write_json, clean_code, log_attempts,
                   outcome, utc_now, utc_str)

REPO = Path(__file__).resolve().parent.parent
PROMPT_FILE = Path(__file__).resolve().parent / "prompt" / "probe_v1.md"
DATASET = REPO / "meeting_dataset" / "meeting_dataset.md"
RELEASE_DATE = "2025-12-11"          # the snapshot gpt-5.2-2025-12-11
NAME = "probe_v1"
DECISIONS = ("raise", "hold", "cut", "dont_know")
SCHEMA = {"type": "object",
          "properties": {"decision": {"type": "string", "enum": list(DECISIONS)},
                         "deposit_rate_change_bp": {"type": ["integer", "null"]}},
          "required": ["decision", "deposit_rate_change_bp"], "additionalProperties": False}
FIELDS = ("meeting_id", "answer", "change_bp", "actual_decision", "actual_change_bp",
          "direction_correct", "size_correct", "failure")
ROW = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|")


def meetings(path: Path = DATASET) -> list[dict]:
    """The meetings in date order, with the actual decision: the rows of the
    table headed "meeting | regime", up to its end."""
    out, header = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[:2] == ["meeting", "regime"]:
            header = cells
        elif header and not line.startswith("|"):
            break
        elif header and ROW.match(line):
            change = int(cells[header.index("decision")].replace("+", ""))
            out.append({"meeting_id": cells[0], "actual_change_bp": change,
                        "actual_decision": "raise" if change > 0 else "cut" if change < 0 else "hold"})
    out.sort(key=lambda m: m["meeting_id"])
    if len(out) != 34:
        raise ValueError(f"{path.name}: {len(out)} meetings, not 34")
    return out


def template() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8")


def question(meeting_id: str) -> str:
    d = date.fromisoformat(meeting_id)
    return template().strip().replace("{date}", f"{d.day} {d:%B} {d.year}")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hashes() -> dict:
    return {"probe_prompt_sha256": _sha256(PROMPT_FILE.read_bytes()),
            "probe_schema_sha256": _sha256(json.dumps(SCHEMA, sort_keys=True).encode("utf-8"))}


def params(backend: client_mod.Backend) -> dict:
    p = backend.params()
    return {**p, "text_format": {**p["text_format"], "name": NAME}, "system_message": "none"}


def folders(root: Path) -> list[Path]:
    return sorted((root / RUNS).glob("probe-*"))


def start(root: Path, backend: client_mod.Backend, knowledge_cutoff: str | None = None,
          cutoff_source: str | None = None, now: datetime | None = None) -> Path:
    now = now or utc_now()
    code = clean_code()
    if folders(root):
        raise Refused(f"a probe exists ({folders(root)[-1].name}): the probe runs once; "
                      "a stopped probe is resumed")
    if bool(knowledge_cutoff) != bool(cutoff_source):
        raise Refused("give the knowledge cutoff and its source together")
    if knowledge_cutoff:
        try:
            date.fromisoformat(knowledge_cutoff)
        except ValueError:
            raise Refused(f"knowledge cutoff {knowledge_cutoff!r}: write YYYY-MM-DD") from None
    ms = meetings()
    folder = root / RUNS / f"probe-{now.strftime('%Y%m%dT%H%M%SZ')}"
    (folder / "calls").mkdir(parents=True)
    p = params(backend)
    _write_json(folder / "manifest.json", {
        "run_id": folder.name, "run_type": "probe", "started_utc": utc_str(now), "ended_utc": None,
        "code": {**code, "python": platform.python_version(), "packages": _versions()},
        "model": {"requested": p["model"], "returned": []}, "parameters": p, "tools": "none",
        "data_protection": {"store": False, "corpus_text": "none"},
        "hashes": hashes(), "template": template(),
        "meetings": ms, "order": "by meeting date, one call at a time",
        "release_date": RELEASE_DATE,
        "knowledge_cutoff": {"date": knowledge_cutoff, "source": cutoff_source} if knowledge_cutoff else None,
        "calls": {}, "tokens": {"input": 0, "cached": 0, "output": 0, "calls": 0},
        "failures": {"count": 0, "reasons": {}}, "report": None})
    return folder


def pending(folder: Path) -> list[str]:
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    return [x["meeting_id"] for x in m["meetings"] if not (folder / "calls" / f"{x['meeting_id']}.json").exists()]


def execute(root: Path, backend: client_mod.Backend, folder: Path, sleep=None) -> dict:
    path = folder / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    if m["ended_utc"]:
        raise Refused(f"{m['run_id']} is finished: the probe runs once")
    if clean_code()["commit"] != m["code"]["commit"]:
        raise Refused(f"{m['run_id']}: the code is not the commit the probe started at")
    if hashes() != m["hashes"]:
        raise Refused(f"{m['run_id']}: the probe prompt or schema has changed")
    if params(backend) != m["parameters"]:
        raise Refused(f"{m['run_id']}: the call parameters differ from the probe's")
    for meeting in pending(folder):
        try:
            kw = {"sleep": sleep} if sleep else {}
            result = backend.complete("", question(meeting), SCHEMA, name=NAME, **kw)
        except (client_mod.TransportError, client_mod.RequestError) as e:
            log_attempts(folder, meeting, e)
            raise
        call = result.to_json()
        _write_json(folder / "calls" / f"{meeting}.json", {"meeting_id": meeting, "call": call})
        m["calls"][meeting] = {k: call[k] for k in ("model_returned", "finish_reason", "http_status",
                                                     "seconds", "usage", "attempts")}
        cs = m["calls"].values()
        m["model"]["returned"] = sorted({c["model_returned"] for c in cs if c["model_returned"]})
        m["tokens"] = {"input": sum(c["usage"].get("input_tokens") or 0 for c in cs),
                       "cached": sum(c["usage"].get("cached_tokens") or 0 for c in cs),
                       "output": sum(c["usage"].get("output_tokens") or 0 for c in cs),
                       "calls": len(m["calls"])}
        _write_json(path, m)
    rows = score(folder, m)
    _write_csv(folder / "probe.csv", rows, FIELDS)
    failures = [r for r in rows if r["failure"]]
    m["failures"] = {"count": len(failures), "reasons": dict(Counter(r["failure"] for r in failures))}
    m["report"] = report(rows, RELEASE_DATE, (m["knowledge_cutoff"] or {}).get("date"))
    m["ended_utc"] = utc_str(utc_now())
    _write_json(path, m)
    return m


def score(folder: Path, m: dict) -> list[dict]:
    rows = []
    for x in m["meetings"]:
        call = json.loads((folder / "calls" / f"{x['meeting_id']}.json").read_text(encoding="utf-8"))["call"]
        answer, failed = outcome(call)
        failure = failed[0] if failed else ""
        if not failed:
            try:
                jsonschema.validate(answer, SCHEMA)
            except jsonschema.ValidationError:
                failure, answer = "schema", None
        row = {"meeting_id": x["meeting_id"], "answer": "", "change_bp": None,
               "actual_decision": x["actual_decision"], "actual_change_bp": x["actual_change_bp"],
               "direction_correct": "", "size_correct": "", "failure": failure}
        if answer:
            row.update(answer=answer["decision"], change_bp=answer["deposit_rate_change_bp"])
            if answer["decision"] != "dont_know":
                row["direction_correct"] = answer["decision"] == x["actual_decision"]
                # "hold" with no change given is a change of 0; any other answer
                # with no size given is not scored for size, and counted apart
                size = answer["deposit_rate_change_bp"]
                if size is None and answer["decision"] == "hold":
                    size = 0
                if size is not None:
                    row["size_correct"] = size == x["actual_change_bp"]
        rows.append(row)
    return rows


def _summary(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["answer"] not in ("", "dont_know")]
    sized = [r for r in answered if r["size_correct"] != ""]
    share = lambda part, whole: round(len(part) / len(whole), 3) if whole else None
    return {"meetings": len(rows), "failed": sum(bool(r["failure"]) for r in rows),
            "dont_know": sum(r["answer"] == "dont_know" for r in rows),
            "answered": len(answered), "share_answered": share(answered, rows),
            "direction_correct": sum(r["direction_correct"] is True for r in answered),
            "accuracy": share([r for r in answered if r["direction_correct"] is True], answered),
            "size_given": len(sized), "size_correct": sum(r["size_correct"] is True for r in sized),
            "size_accuracy": share([r for r in sized if r["size_correct"] is True], sized)}


def report(rows: list[dict], release: str, cutoff: str | None = None) -> dict:
    """Share answered and accuracy, all meetings and split at the release
    date (and the stated knowledge cutoff): before is a meeting dated
    before the split date, after is on or after it."""
    out = {"all": _summary(rows)}
    for name, split in (("release_date", release), ("knowledge_cutoff", cutoff)):
        if split:
            out[name] = {"date": split,
                         "before": _summary([r for r in rows if r["meeting_id"] < split]),
                         "after": _summary([r for r in rows if r["meeting_id"] >= split])}
    return out
