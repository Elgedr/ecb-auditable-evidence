#!/usr/bin/env python3
"""The checker arm (rung 3c), post hoc (design.md).

Commands, in this order, from the repository's root
(ARTEFACTS: this repository; DATA: the data folder):

  checker.py dry-run ARTEFACTS DATA   mock that keeps every claim; no API call
  checker.py smoke   ARTEFACTS DATA   two prompt-pilot documents through the API
  checker.py freeze  ARTEFACTS DATA [--reason TEXT]
  checker.py run     ARTEFACTS DATA   the run, once
  checker.py resume  ARTEFACTS DATA RUN_ID

smoke, run and resume need OPENAI_API_KEY. All but dry-run refuse
uncommitted code. Prints counts only; corpus text stays in DATA.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
NOTE = HERE / "checker_v1.md"
DESIGN = HERE / "design.md"
ANALYSIS = HERE / "checker_analysis.py"
DRY_RUN = Path("runs") / "checker_dry_run.json"

INPUT_RUN = "main-20261124T223051Z"
RUN_TYPE, SMOKE_TYPE, DRY_TYPE = "checker", "checker_smoke", "checker_dry_run"
NAME = "checker_v1"
FREEZE = "post_hoc_checker_freeze"
SMOKE_MEETING, SMOKE_DOCUMENTS = "2023-03-16", 2          # prompt-pilot meeting
DROP_REASONS = ("not a claim (codebook §1, §3 step 3)", "excluded material (codebook §6)",
                "codes again what another claim codes (codebook §3 steps 11-12)")
HEADER = "Claims extracted from this document in an earlier step, to check ({n}):"
TRUE = ("true", "True", "TRUE", "1", "yes")
CHANGED = ("criterion", "tree_path", "direction", "attribution_type", "forced_branch")
OUTCOMES = ("kept unchanged", "kept, changed", "dropped", "missing", "not checked")
CHECK_FIELDS = ("claim_id", "document_id", "meeting_id", "claim_number", "outcome", "drop_reason", "reason",
                *[f"{f}_{w}" for f in CHANGED for w in ("before", "after")])
PROVENANCE = ("run_id", "run_type")

M = SimpleNamespace()


class Refused(Exception):
    pass


def bind(artefacts: Path) -> SimpleNamespace:
    artefacts = Path(artefacts).expanduser().resolve()
    for p in (artefacts / "news_retrieval", artefacts / "collection", artefacts):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    from claims import trees
    from claims.check import DIRECTION_VALUE, TREES_V11
    from claims.gold import gold_meetings
    from claims.sheet import ATTRIBUTIONS, CRITERIA_VALUES
    from extraction import client, prompt, runs, schema, verify, view
    if Path(runs.REPO).resolve() != artefacts:
        raise SystemExit(f"the extraction modules come from {runs.REPO}, not {artefacts}")
    M.__dict__.update(trees=trees, DIRECTION_VALUE=DIRECTION_VALUE, TREES_V11=TREES_V11,
                      gold_meetings=gold_meetings, ATTRIBUTIONS=ATTRIBUTIONS, CRITERIA_VALUES=CRITERIA_VALUES,
                      client=client, prompt=prompt, runs=runs, schema=schema, verify=verify, view=view,
                      artefacts=artefacts)
    return M


# --- small helpers -------------------------------------------------------------------------

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha(Path(path).read_bytes())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_str(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _bool(v) -> bool:
    return v is True or str(v).strip() in TRUE


def _csv(v) -> str:
    return "" if v is None else str(v)


def _last(entries: list[dict], action: str) -> dict | None:
    found = [e for e in entries if e.get("action") == action]
    return found[-1] if found else None


def verified(row: dict) -> bool:
    """As analysis/evidence.py."""
    return "span_verified" not in row or _bool(row["span_verified"])


# --- the schema -------------------------------------------------------------------------------

def _obj(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def _enum(values) -> dict:
    return {"type": "string", "enum": list(values)}


def build_schema() -> dict:
    """One item per claim: reason, then keep (one variant per criterion and other) or drop."""
    trees = M.trees.load(M.TREES_V11)
    if [*trees, "other"] != list(M.CRITERIA_VALUES):
        raise Refused(f"criteria {list(trees)} do not match the sheet's {list(M.CRITERIA_VALUES)}")

    def head() -> dict:
        return {"claim_number": {"type": "integer"}, "reason": {"type": "string"}}

    def keep(criterion: str, options: list[str]) -> dict:
        return _obj({**head(), "verdict": _enum(["keep"]), "criterion": _enum([criterion]),
                     "tree_path": _enum(options), "attribution_type": _enum(M.ATTRIBUTIONS),
                     "forced_branch": {"type": "boolean"}})

    variants = [keep(c, list(M.schema.options(t))) for c, t in trees.items()]
    variants.append(keep("other", [""]))
    variants.append(_obj({**head(), "verdict": _enum(["drop"]), "drop_reason": _enum(DROP_REASONS)}))
    return _obj({"checks": {"type": "array", "items": {"anyOf": variants}}})


def dumps(schema: dict) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2) + "\n"


def schema_errors(answer, schema: dict) -> list[str]:
    import jsonschema
    v = jsonschema.Draft202012Validator(schema)
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
            for e in sorted(v.iter_errors(answer), key=lambda e: list(e.absolute_path))]


# --- what the model reads ---------------------------------------------------------------------

def shown(rows: list[dict]) -> list[dict]:
    out = []
    for i, r in enumerate(rows, 1):
        a, b = int(r["sentence_first"]), int(r["sentence_last"])
        crit = r["criterion"]
        out.append({"claim_number": i, "sentences": f"S{a}" if a == b else f"S{a}-S{b}",
                    "verbatim_span": r["verbatim_span"], "criterion": crit,
                    "tree_path": "" if crit == "other" else M.schema.option(crit, r["tree_path"]),
                    "attribution_type": r["attribution_type"], "forced_branch": _bool(r["forced_branch"])})
    return out


def user_message(record: dict, rows: list[dict]) -> str:
    items = shown(rows)
    return (M.view.user_message(record) + "\n\n" + HEADER.format(n=len(items)) + "\n"
            + json.dumps(items, ensure_ascii=False, indent=1))


def listed(user: str) -> list[dict]:
    i = user.rindex("\n\n" + HEADER.split("{n}")[0])
    return json.loads(user[user.index("\n", i + 2) + 1:])


def keep_all(items: list[dict]) -> dict:
    return {"checks": [{"claim_number": c["claim_number"], "reason": "Unchanged (dry run).", "verdict": "keep",
                        "criterion": c["criterion"], "tree_path": c["tree_path"],
                        "attribution_type": c["attribution_type"], "forced_branch": c["forced_branch"]}
                       for c in items]}


def mock_backend(answer_fn=keep_all):
    def answer(request):
        return M.client.response_body(answer_fn(listed(request["input"][-1]["content"])))
    return M.client.MockBackend(answer)


# --- applying an answer -----------------------------------------------------------------------

def apply(rows: list[dict], answer: dict | None) -> tuple[dict, list[dict], Counter]:
    """answer is None when the call failed. Returns {claim_id: new row or None
    if dropped}, the check rows and counts."""
    n = Counter()
    first: dict[int, dict] = {}
    for a in (answer or {}).get("checks", []):
        k = a["claim_number"]
        if not 1 <= k <= len(rows):
            n["numbers outside the list"] += 1
        elif k in first:
            n["numbers answered twice"] += 1
        else:
            first[k] = a
    new, checks = {}, []
    for i, r in enumerate(rows, 1):
        a = first.get(i)
        check = {"claim_id": r["claim_id"], "document_id": r["document_id"], "meeting_id": r["meeting_id"],
                 "claim_number": i, "drop_reason": "", "reason": "" if a is None else a["reason"],
                 **{f"{f}_before": r[f] for f in CHANGED}}
        if answer is None or a is None:
            out, outcome = dict(r), ("not checked" if answer is None else "missing")
        elif a["verdict"] == "drop":
            out, outcome = None, "dropped"
            check["drop_reason"] = a["drop_reason"]
        else:
            crit = a["criterion"]
            path = M.schema.path_of(crit, a["tree_path"])
            direction = "" if crit == "other" else M.trees.follow(M.verify._trees(), crit, path)[0]
            out = {**r, "criterion": crit, "tree_path": path, "direction": direction,
                   "direction_value": "" if crit == "other" else _csv(M.DIRECTION_VALUE[direction]),
                   "path_consistent": _csv(M.verify.path_consistent(crit, path, direction)),
                   "attribution_type": a["attribution_type"], "forced_branch": _csv(a["forced_branch"])}
            outcome = "kept, changed" if any(out[f] != r[f] for f in CHANGED) else "kept unchanged"
        n[outcome] += 1
        check["outcome"] = outcome
        for f in CHANGED:
            check[f"{f}_after"] = "" if out is None else out[f]
        new[r["claim_id"]] = out
        checks.append(check)
    return new, checks, n


# --- inputs, instruments and the gate ---------------------------------------------------------

def input_rows(root: Path, documents) -> dict[str, list[dict]]:
    docs = set(documents)
    out = {d: [] for d in sorted(docs)}
    for r in read_csv(root / "runs" / INPUT_RUN / "claims.csv"):
        if r["document_id"] in docs:
            out[r["document_id"]].append(r)
    for rows in out.values():
        rows.sort(key=lambda r: int(r["item"]))
    return out


def input_hashes(root: Path) -> dict:
    run = root / "runs" / INPUT_RUN
    m = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    if not m.get("ended_utc"):
        raise Refused(f"{INPUT_RUN} has not ended")
    return {"run_id": INPUT_RUN, "claims_sha256": sha_file(run / "claims.csv"),
            "exclusions_sha256": sha_file(run / "exclusions.csv")}


def instruments(entries: list[dict]) -> dict:
    try:
        p = M.prompt.build(wrapper=NOTE, log_entries=entries)
    except M.prompt.FrozenFileChanged as e:
        raise Refused(str(e)) from None
    schema = build_schema()
    hashes = {"design_sha256": sha_file(DESIGN), "note_sha256": p.wrapper_sha256,
              "system_prompt_sha256": p.sha256, "schema_sha256": sha(dumps(schema).encode("utf-8")),
              "script_sha256": sha_file(Path(__file__)),
              "analysis_sha256": sha_file(ANALYSIS) if ANALYSIS.exists() else None,
              "frozen_sha256": p.frozen_sha256}
    return {"prompt": p, "schema": schema, "hashes": hashes}


def clean_code() -> dict:
    try:
        return M.runs.clean_code()
    except M.runs.Refused as e:
        raise Refused(str(e)) from None


def retention(entries: list[dict]) -> dict:
    r = _last(entries, "retention_basis")
    if not r:
        raise Refused("no retention_basis entry in the registry log")
    return r


def gold_documents(entries: list[dict]) -> dict[str, str]:
    return M.runs.frozen_documents(entries, "rerun")


def smoke_documents(root: Path, entries: list[dict]) -> dict[str, str]:
    pilot = M.runs.frozen_documents(entries, "pilot")
    reg = json.loads((root / "runs" / INPUT_RUN / "manifest.json").read_text(encoding="utf-8"))["registry"]
    rows = input_rows(root, pilot)
    chosen = [d for d in sorted(pilot) if reg[d]["meeting_id"] == SMOKE_MEETING
              and any(verified(r) for r in rows[d])][:SMOKE_DOCUMENTS]
    if len(chosen) < SMOKE_DOCUMENTS or SMOKE_MEETING in M.gold_meetings():
        raise Refused(f"no {SMOKE_DOCUMENTS} checkable documents at {SMOKE_MEETING}, or it is a gold meeting")
    return {d: pilot[d] for d in chosen}


def check_freeze(root: Path, entries: list[dict], inst: dict) -> dict:
    f = _last(entries, FREEZE)
    if not f:
        raise Refused(f"no {FREEZE} entry: freeze first (python3 checker.py freeze ...)")
    diff = [k for k, v in inst["hashes"].items() if f["hashes"].get(k) != v]
    if diff:
        raise Refused(f"changed since the freeze of {f['at_utc']}: {', '.join(diff)}")
    if f["input"] != input_hashes(root):
        raise Refused(f"the files of {INPUT_RUN} differ from those frozen")
    return f


# --- the run folder ---------------------------------------------------------------------------

def params(backend) -> dict:
    return {**backend.params(), "text_format": {"type": "json_schema", "name": NAME, "strict": True}}


def start(root: Path, backend, run_type: str, docs: dict[str, str], inst: dict, code: dict,
          retention_entry: dict | None, freeze_entry: dict | None = None, folder: Path | None = None,
          now: datetime | None = None) -> Path:
    now = now or utc_now()
    run_id = f"{run_type}-{now.strftime('%Y%m%dT%H%M%SZ')}"
    folder = folder or root / "runs" / run_id
    if folder.exists():
        raise Refused(f"{folder} exists; resume it instead")
    rows = input_rows(root, docs)
    reg = json.loads((root / "runs" / INPUT_RUN / "manifest.json").read_text(encoding="utf-8"))["registry"]
    (folder / "calls").mkdir(parents=True)
    p = params(backend)
    manifest = {
        "run_id": run_id, "run_type": run_type, "design": "post_hoc/checker/design.md",
        "started_utc": utc_str(now), "ended_utc": None, "input": input_hashes(root),
        "code": {**code, "python": platform.python_version(), "packages": M.runs._versions(),
                 "script": Path(__file__).name},
        "model": {"requested": p["model"], "returned": []}, "parameters": p, "tools": "none",
        "data_protection": {"store": False, "retention_basis": retention_entry},
        "hashes": inst["hashes"], "freeze": freeze_entry["at_utc"] if freeze_entry else None,
        "documents": [{"document_id": d, "coding_text_sha256": docs[d],
                       "claims_checked": sum(verified(r) for r in rows[d])} for d in sorted(docs)],
        "order": "sorted by document_id, one call at a time; a document without a checked claim is not called",
        "calls": {}, "tokens": {"input": 0, "cached": 0, "output": 0, "calls": 0},
        "failures": {"count": 0, "reasons": {}, "documents": []}, "counts": {},
        "registry": {d: reg[d] for d in sorted(docs)},
    }
    (folder / "schema.json").write_text(dumps(inst["schema"]), encoding="utf-8")
    M.runs._write_json(folder / "manifest.json", manifest)
    return folder


def execute(root: Path, backend, folder: Path, inst: dict, sleep=None) -> dict:
    """Call every document with a checked claim and no stored call, then write the outputs."""
    path = folder / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    if params(backend) != m["parameters"]:
        raise Refused(f"{m['run_id']}: the call parameters differ from the run's")
    if inst["hashes"] != m["hashes"]:
        raise Refused(f"{m['run_id']}: the instruments differ from the run's")
    system, schema = inst["prompt"].text, inst["schema"]
    rows = input_rows(root, [d["document_id"] for d in m["documents"]])
    for d in m["documents"]:
        doc = d["document_id"]
        checked = [r for r in rows[doc] if verified(r)]
        if not checked or (folder / "calls" / f"{doc}.json").exists():
            continue
        record = M.runs.prepared(root, m["run_type"], doc, d["coding_text_sha256"])
        user = user_message(record, checked)
        try:
            result = backend.complete(system, user, schema, name=NAME, **({"sleep": sleep} if sleep else {}))
        except (M.client.TransportError, M.client.RequestError) as e:
            M.runs.log_attempts(folder, doc, e)
            raise
        call = result.to_json()
        M.runs._write_json(folder / "calls" / f"{doc}.json",
                           {"document_id": doc, "coding_text_sha256": d["coding_text_sha256"], "call": call})
        m["calls"][doc] = {k: call[k] for k in ("model_returned", "finish_reason", "http_status", "seconds",
                                                 "usage", "attempts")}
        M.runs._tally(m)
        M.runs._write_json(path, m)
    write_outputs(root, folder, m, schema)
    m["ended_utc"] = utc_str(utc_now())
    M.runs._write_json(path, m)
    return m


def write_outputs(root: Path, folder: Path, m: dict, schema: dict) -> Counter:
    """claims.csv, exclusions.csv, checks.csv and failures.csv from the stored calls."""
    docs = [d["document_id"] for d in m["documents"]]
    rows = input_rows(root, docs)
    keep_docs = set(docs)
    excl = [r for r in read_csv(root / "runs" / INPUT_RUN / "exclusions.csv") if r["document_id"] in keep_docs]
    prov = {"run_id": m["run_id"], "run_type": m["run_type"]}
    claims, checks, failures, n = [], [], [], Counter()
    for doc in docs:
        checked = [r for r in rows[doc] if verified(r)]
        n["claims in, span not verified (carried over)"] += len(rows[doc]) - len(checked)
        new: dict = {}
        if not checked:
            n["documents without a checked claim"] += 1
        else:
            call_path = folder / "calls" / f"{doc}.json"
            if not call_path.exists():
                raise Refused(f"{doc}: no stored call; resume the run first")
            call = json.loads(call_path.read_text(encoding="utf-8"))["call"]
            answer, failed = M.runs.outcome(call)
            if not failed:
                errors = schema_errors(answer, schema)
                if errors:
                    failed = ("schema", "; ".join(errors))
            if failed:
                failures.append({"document_id": doc, "reason": failed[0], "detail": failed[1]})
                answer = None
            new, chk, c = apply(checked, answer)
            checks += chk
            n.update(c)
            n["documents called"] += 1
            n["claims checked"] += len(checked)
        for r in rows[doc]:
            out = new[r["claim_id"]] if r["claim_id"] in new else r
            if out is not None:
                claims.append({**out, **prov})
    M.runs._write_csv(folder / "claims.csv", claims, M.runs.CLAIM_FIELDS)
    M.runs._write_csv(folder / "exclusions.csv", [{**e, **prov} for e in excl], M.runs.EXCLUSION_FIELDS)
    M.runs._write_csv(folder / "checks.csv", checks, CHECK_FIELDS)
    M.runs._write_csv(folder / "failures.csv", failures, M.runs.FAILURE_FIELDS)
    n["claims out"] = len(claims)
    m["failures"] = {"count": len(failures), "reasons": dict(Counter(f["reason"] for f in failures)),
                     "documents": [{"document_id": f["document_id"], "reason": f["reason"]} for f in failures]}
    m["counts"] = dict(n)
    return n


# --- commands ---------------------------------------------------------------------------------

def _report(m: dict) -> None:
    c, t = m["counts"], m["tokens"]
    print(f"  {len(m['documents'])} documents, {t['calls']} calls; tokens {t['input']} in "
          f"({t['cached']} cached), {t['output']} out")
    print("  " + "; ".join(f"{k} {c.get(k, 0)}" for k in ("claims checked", *OUTCOMES)))
    others = {k: v for k, v in c.items() if k not in ("claims checked", *OUTCOMES)}
    print("  " + "; ".join(f"{k} {v}" for k, v in sorted(others.items())))
    print(f"  failed documents {m['failures']['count']} {m['failures']['reasons'] or ''}")


def cmd_dry_run(root: Path) -> int:
    entries = M.runs.JsonlLog(root).log_entries()
    inst = instruments(entries)
    docs = gold_documents(entries)
    backend = mock_backend()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "dry"
        start(root, backend, DRY_TYPE, docs, inst, M.runs._git(), None, folder=folder)
        m = execute(root, backend, folder, inst, sleep=lambda s: None)
        out = read_csv(folder / "claims.csv")
        out_excl = read_csv(folder / "exclusions.csv")
    rows = input_rows(root, docs)
    expected = [r for d in sorted(docs) for r in rows[d]]
    excl = [r for r in read_csv(root / "runs" / INPUT_RUN / "exclusions.csv") if r["document_id"] in docs]

    def differing(a: list[dict], b: list[dict]) -> int:
        if len(a) != len(b):
            return abs(len(a) - len(b)) + min(len(a), len(b))
        return sum(any(x[k] != y[k] for k in x if k not in PROVENANCE) for x, y in zip(a, b))

    sent = backend.sent
    requests_ok = all(r["input"][0]["content"] == inst["prompt"].text
                      and r["text"]["format"]["schema"] == inst["schema"]
                      and r["text"]["format"]["name"] == NAME for r in sent)
    extraction_schema = json.loads(M.schema.SCHEMA_FILE.read_text(encoding="utf-8"))
    result = {
        "result": "pass", "at_utc": utc_str(utc_now()), "hashes": inst["hashes"],
        "documents": len(docs), "calls": len(sent), "requests_as_built": requests_ok,
        "claims_in": len(expected), "claims_out": len(out),
        "claims_differing_from_the_main_run": differing(expected, out),
        "exclusions_differing_from_the_main_run": differing(excl, out_excl),
        "counts": m["counts"], "failures": m["failures"]["count"],
        "schema_stats": {"checker": M.schema.stats(inst["schema"]), "extraction": M.schema.stats(extraction_schema)},
    }
    ok = (requests_ok and result["claims_differing_from_the_main_run"] == 0
          and result["exclusions_differing_from_the_main_run"] == 0 and result["failures"] == 0
          and m["counts"].get("kept unchanged", 0) == m["counts"].get("claims checked", -1))
    result["result"] = "pass" if ok else "fail"
    (root / DRY_RUN).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"dry run: {result['result']}")
    print(f"  {len(docs)} gold-standard documents, {len(sent)} mock calls, requests as built: {requests_ok}")
    print(f"  claims in {len(expected)}, out {len(out)}, differing from the main run "
          f"{result['claims_differing_from_the_main_run']}; exclusions differing "
          f"{result['exclusions_differing_from_the_main_run']}")
    _report(m)
    s = result["schema_stats"]
    print(f"  schema: {s['checker']['enum_values']} enum values, {s['checker']['properties']} properties, "
          f"depth {s['checker']['depth']}, {s['checker']['total_chars']} characters (extraction schema: "
          f"{s['extraction']['enum_values']}, {s['extraction']['properties']}, {s['extraction']['depth']}, "
          f"{s['extraction']['total_chars']})")
    print(f"  written to {root / DRY_RUN}")
    return 0 if ok else 1


def _api_run(root: Path, run_type: str) -> int:
    log = M.runs.JsonlLog(root)
    entries = log.log_entries()
    code = clean_code()
    ret = retention(entries)
    inst = instruments(entries)
    freeze_entry = None
    if run_type == RUN_TYPE:
        freeze_entry = check_freeze(root, entries, inst)
        done = [m["run_id"] for m in M.runs.manifests(root) if m.get("run_type") == RUN_TYPE]
        if done:
            raise Refused(f"a checker run exists ({', '.join(done)}); resume it")
        docs = gold_documents(entries)
    else:
        docs = smoke_documents(root, entries)
    backend = M.client.OpenAIBackend()
    folder = start(root, backend, run_type, docs, inst, code, ret, freeze_entry)
    print(f"{run_type}: {folder.name}")
    m = execute(root, backend, folder, inst)
    _report(m)
    print(f"  written to {folder}")
    return 0


def cmd_resume(root: Path, run_id: str) -> int:
    folder = root / "runs" / run_id
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if m["run_type"] not in (RUN_TYPE, SMOKE_TYPE) or m["ended_utc"]:
        raise Refused(f"{run_id} is not an unfinished checker run")
    entries = M.runs.JsonlLog(root).log_entries()
    if clean_code()["commit"] != m["code"]["commit"]:
        raise Refused(f"{run_id}: the code is not the commit the run started at, {m['code']['commit']}")
    inst = instruments(entries)
    if m["run_type"] == RUN_TYPE:
        check_freeze(root, entries, inst)
    m = execute(root, M.client.OpenAIBackend(), folder, inst)
    _report(m)
    return 0


def cmd_freeze(root: Path, reason: str | None) -> int:
    log = M.runs.JsonlLog(root)
    entries = log.log_entries()
    code = clean_code()
    inst = instruments(entries)
    if inst["hashes"]["analysis_sha256"] is None:
        raise Refused(f"{ANALYSIS.name} is missing")
    dry = json.loads((root / DRY_RUN).read_text(encoding="utf-8")) if (root / DRY_RUN).exists() else {}
    if dry.get("result") != "pass" or dry.get("hashes") != inst["hashes"]:
        raise Refused("no passing dry run with the files as they are now (python3 checker.py dry-run ...)")
    api = ("system_prompt_sha256", "schema_sha256")
    smokes = [m for m in M.runs.manifests(root) if m.get("run_type") == SMOKE_TYPE and m.get("ended_utc")
              and all(m["hashes"][k] == inst["hashes"][k] for k in api) and not m["failures"]["count"]]
    if not smokes:
        raise Refused("no finished smoke test without failures with this prompt and schema "
                      "(python3 checker.py smoke ...)")
    if any(m.get("run_type") == RUN_TYPE for m in M.runs.manifests(root)):
        raise Refused("a checker run exists")
    prev = _last(entries, FREEZE)
    if prev and not reason:
        raise Refused(f"frozen already ({prev['at_utc']}); freeze again only with --reason")
    details = {"hashes": inst["hashes"], "input": input_hashes(root), "artefacts_commit": code["commit"],
               "documents": len(gold_documents(entries)), "dry_run_at_utc": dry["at_utc"],
               "smoke_run_id": smokes[-1]["run_id"], **({"reason": reason} if reason else {})}
    log.log_event(FREEZE, details)
    print(f"{FREEZE} logged: commit {code['commit'][:7]}, smoke test {smokes[-1]['run_id']}")
    for k, v in inst["hashes"].items():
        if k != "frozen_sha256":
            print(f"  {k}: {v}")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    commands = ("dry-run", "smoke", "freeze", "run", "resume")
    if len(argv) < 3 or argv[0] not in commands or (argv[0] == "resume" and len(argv) < 4):
        print(__doc__)
        return 2
    cmd, root = argv[0], Path(argv[2]).expanduser().resolve()
    bind(Path(argv[1]))
    try:
        if cmd == "dry-run":
            return cmd_dry_run(root)
        if cmd == "smoke":
            return _api_run(root, SMOKE_TYPE)
        if cmd == "run":
            return _api_run(root, RUN_TYPE)
        if cmd == "resume":
            return cmd_resume(root, argv[3])
        reason = argv[argv.index("--reason") + 1] if "--reason" in argv[3:-1] else None
        return cmd_freeze(root, reason)
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
