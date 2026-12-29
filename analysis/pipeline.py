"""The analysis commands that read real data (DESIGN.md §2, §6).

Every command refuses on uncommitted code, before analysis_freeze, and if a
frozen file has changed. Its results go to analysis/{version}/{command}/ in the
data folder, with a manifest of SHA-256s. Only counts per meeting are printed.

| Command      | Needs, beyond the freeze | Logs |
| ------------ | ------------------------ | ---- |
| rq1          | gold_freeze; a passing metric_response | rq1_scored |
| rq2          | gold_freeze (rung 2); a finished run (rung 3) | rq2_run |
| stability    | gold_freeze; finished runs | stability_run |
| variants     | gold_freeze; a finished run | variants_run |
| model-only   | a finished run | model_only_run |
| report       | - | report_run |
| r-check-real | rq2_run in this version | r_check_real |
| three-way    | gold_freeze; second_coder_freeze; a finished run | three_way_run |
| coder-mix    | gold_freeze; second_coder_freeze; a finished run | coder_mix_run |

The second coder's claims are read only after gold_freeze, and only if their
SHA-256 matches the second_coder_freeze entry in the registry log.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from claims import gold as gold_mod

from . import config, docsets, evidence, freeze, meetings as meetings_mod
from . import decision as dm
from . import draws as draws_mod
from . import model_only, r_check, report, rq1, rq2, rungs, sma, stability, variants, verification
from .evidence import Claim, Evidence

OUT = Path("analysis")
GOLD_CLAIMS = "claims_gold.csv"
RUNS = Path("runs")


class Refused(Exception):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _last(entries: list[dict], action: str, **match) -> Optional[dict]:
    found = [e for e in entries if e.get("action") == action and all(e.get(k) == v for k, v in match.items())]
    return found[-1] if found else None


@dataclass
class Context:
    root: Path
    log: object
    entries: list[dict]
    freeze_entry: dict
    commit: str
    reg: object = None
    meetings: list = field(default_factory=list)
    sets: Optional[docsets.DocSets] = None
    _draws: Optional[draws_mod.Draws] = None

    @property
    def version(self) -> str:
        return self.freeze_entry["version"]

    def folder(self, command: str) -> Path:
        f = self.root / OUT / self.version / command
        f.mkdir(parents=True, exist_ok=True)
        return f

    @property
    def draws(self) -> draws_mod.Draws:
        if self._draws is None:
            d = draws_mod.load(self.root)
            if draws_mod.content_hashes(d) != self.freeze_entry["draws_content_sha256"]:
                raise Refused("the draws differ from those frozen")
            self._draws = d
        return self._draws


def context(root: Path, log, commit: str, registry_loader: Callable, probe: bool = True) -> Context:
    """The gate every command passes: committed code (the caller's commit),
    a frozen version with unchanged files; then the registry, the meetings
    and the document sets."""
    entries = log.log_entries()
    try:
        entry = freeze.require(entries)
    except freeze.Refused as e:
        raise Refused(str(e))
    reg = registry_loader(root)
    ms = meetings_mod.load(root, probe=probe)
    return Context(root, log, entries, entry, commit, reg, ms, docsets.build(reg, ms))


def need(ctx: Context, action: str, why: str, **match) -> dict:
    e = _last(ctx.entries, action, **match)
    if e is None:
        raise Refused(f"no {action} entry: {why}")
    return e


# --- inputs ----------------------------------------------------------------------------------

def gold_evidence(ctx: Context, docs: Mapping[str, str]) -> Evidence:
    entry = need(ctx, "gold_freeze", "the gold standard is not frozen")
    path = ctx.root / gold_mod.CLAIMS_OUT
    if _sha(path) != entry.get("files_sha256", {}).get(GOLD_CLAIMS):
        raise Refused("the gold claims CSV differs from its frozen SHA-256")
    return evidence.load("gold", path, ctx.root / gold_mod.EXCLUSIONS_OUT, documents=set(docs))


def run_manifest(ctx: Context, run_id: str) -> dict:
    path = ctx.root / RUNS / run_id / "manifest.json"
    if not path.exists():
        raise Refused(f"no run {run_id}")
    m = json.loads(path.read_text(encoding="utf-8"))
    if not m.get("ended_utc"):
        raise Refused(f"run {run_id} has not finished")
    return m


def run_evidence(ctx: Context, run_id: str, docs: Optional[Mapping[str, str]] = None) -> Evidence:
    run_manifest(ctx, run_id)
    folder = ctx.root / RUNS / run_id
    return evidence.load(run_id, folder / "claims.csv", folder / "exclusions.csv",
                         documents=set(docs) if docs is not None else None)


@dataclass
class Second:
    evidence: Evidence
    documents: set[str]                 # the double-coded subset
    full_meetings: list[str]            # gold meetings whose every selected main document is coded
    sha256: str


def second_coder(ctx: Context, path: Path) -> Second:
    need(ctx, "gold_freeze", "the second coder is compared with the frozen gold standard")
    path = Path(path)
    if not path.exists():
        raise Refused("no second coder's claims file at the path given")
    digest = _sha(path)
    entries = [e for e in ctx.entries if e.get("action") == "second_coder_freeze"]
    if not entries:
        raise Refused("no second_coder_freeze entry: the second coder's claims are not frozen")
    entry = next((e for e in reversed(entries) if digest in e.get("files_sha256", {}).values()), None)
    if entry is None:
        raise Refused("the second coder's claims file differs from every SHA-256 frozen in second_coder_freeze")
    gold_docs = docsets.documents(ctx.sets, "gold")
    ev = evidence.load("second", path, documents=set(gold_docs))
    docs = set(entry["documents"]) & set(gold_docs) if entry.get("documents") else {c.document_id for c in ev.claims}
    full = [m for m, ds in sorted(ctx.sets["gold"].items()) if ds and set(ds) <= docs]
    return Second(ev, docs, full, digest)


def sentence_counts(ctx: Context, docs) -> dict[str, int]:
    return {d: len(json.loads((ctx.root / "coding" / f"{d}.json").read_text(encoding="utf-8"))["sentences"])
            for d in sorted(docs)}


def by_meeting(ev: Evidence, docs: Mapping[str, str],
               meetings: Optional[Sequence[str]] = None) -> dict[str, list[Claim]]:
    """Claims per meeting, for the documents given; every meeting named (or
    every meeting of the documents) gets a list, empty if it has no claim."""
    out: dict[str, list[Claim]] = {m: [] for m in (meetings if meetings is not None else set(docs.values()))}
    for c in ev.claims:
        if c.document_id in docs:
            out[docs[c.document_id]].append(c)
    return out


def texts(ctx: Context, docs: Sequence[str]) -> dict[str, list[str]]:
    return {d: [s["text"] for s in json.loads((ctx.root / "coding" / f"{d}.json").read_text(encoding="utf-8"))["sentences"]]
            for d in docs}


def decisions(ctx: Context, claims: Mapping[str, list[Claim]]) -> dict[str, dm.Decision]:
    facts = {m.meeting_id: m for m in ctx.meetings}
    return {m: dm.decide(cs, facts[m].decision, ctx.draws) for m, cs in sorted(claims.items())}


def polls(ctx: Context) -> dict[str, tuple[int, int, int]]:
    """meeting -> (cut, hold, hike) for rung 5. A poll with all three counts
    gives them, as in v1. A poll with partial counts or the majority only
    (D12; deviation of 24.11) gives its registered modal outcome as 1 and the
    others 0, so rungs.poll() puts 1 on it (analysis v2)."""
    out = {}
    for p in getattr(ctx.reg, "polls", []):
        if p.n_cut is not None and p.n_hold is not None and p.n_hike is not None:
            out[p.meeting_id.isoformat()] = (p.n_cut, p.n_hold, p.n_hike)
        elif p.modal is not None and p.modal.value in dm.ALTERNATIVES:
            out[p.meeting_id.isoformat()] = tuple(int(a == p.modal.value) for a in dm.ALTERNATIVES)
    return out


# --- writing ---------------------------------------------------------------------------------

def write_json(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=_default) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _default(x):
    if isinstance(x, (set, frozenset)):
        return sorted(x)
    if hasattr(x, "__dataclass_fields__"):
        return {k: getattr(x, k) for k in x.__dataclass_fields__ if not k.startswith("_")}
    if hasattr(x, "isoformat"):
        return x.isoformat()
    if hasattr(x, "item"):
        return x.item()
    return str(x)


def finish(ctx: Context, command: str, folder: Path, tables: Sequence[report.Table], action: str,
           details: dict) -> str:
    """Write the tables and the manifest; log the command. Returns the manifest's SHA-256."""
    if tables:
        report.write(folder, tables)
    files = {str(p.relative_to(folder)): _sha(p) for p in sorted(folder.rglob("*"))
             if p.is_file() and p.name != "manifest.json"}
    write_json(folder / "manifest.json", {"command": command, "version": ctx.version, "commit": ctx.commit,
                                          "files_sha256": files, **details})
    digest = _sha(folder / "manifest.json")
    ctx.log.log_event(action, {"version": ctx.version, "commit": ctx.commit, "manifest_sha256": digest, **details})
    return digest


# --- rq1 -------------------------------------------------------------------------------------

def run_rq1(ctx: Context, run_id: str) -> dict:
    need(ctx, "gold_freeze", "RQ1 scores against the frozen gold standard")
    passing = [e for e in ctx.entries if e.get("action") == "metric_response" and e.get("verdict") == "pass"]
    if not passing:
        raise Refused("no passing metric_response entry: the metric response test comes first (§4.9)")
    gold_docs = docsets.documents(ctx.sets, "gold")
    gold = gold_evidence(ctx, gold_docs)
    model = run_evidence(ctx, run_id, gold_docs)
    criteria = rq1.criterion_set(gold)
    res = rq1.score(gold, model, criteria)
    folder = ctx.folder("rq1")
    model_main = run_evidence(ctx, run_id, docsets.documents(ctx.sets, "main"))
    failures = verification.read_failures(ctx.root / RUNS / run_id / "failures.csv")
    summary = {"run_id": run_id, "criteria": list(criteria), "micro": res.micro, "macro_f1": res.macro_f1,
               "per_criterion": res.per_criterion, "direction_agreement": res.direction_agreement,
               "direction_agreement_range": res.direction_agreement_range,
               "side_agreement": res.side_agreement, "attribution_agreement": res.attribution_agreement,
               "typology": dict(res.typology), "criterion_error_location": res.criterion_error_location,
               "exclusions": res.exclusions, "split": res.split, "merged": res.merged,
               "same_span_groups": res.matching.same_span_groups,
               "direction_groups": res.matching.direction_groups,
               "row_order_groups": res.matching.row_order_groups,
               "rejected": verification.rejected(model_main, failures)}
    write_json(folder / "rq1.json", summary)
    tables = [report.prf(res), report.direction_matrix(res), report.side_matrix(res),
              report.attribution_matrix(res), report.typology(res), report.typology_by_criterion(res),
              report.parting_nodes(res), report.criterion_error_location(res), report.exclusions(res),
              report.verification(summary["rejected"], verification.forced(gold), verification.forced(model_main)),
              report.row72(verification.pointing(gold, ctx.meetings), verification.pointing(model, ctx.meetings),
                           verification.pointing(model_main, ctx.meetings))]
    digest = finish(ctx, "rq1", folder, tables, "rq1_scored",
                    {"run_id": run_id, "criteria": list(criteria), "result_sha256": _sha(folder / "rq1.json")})
    return {"folder": folder, "criteria": criteria, "micro_f1": res.micro.f1, "manifest_sha256": digest}


# --- rq2 -------------------------------------------------------------------------------------

def run_rq2(ctx: Context, run_id: str, rerun_id: Optional[str] = None, second: Optional[Path] = None) -> dict:
    gold_docs = docsets.documents(ctx.sets, "gold")
    main_docs = docsets.documents(ctx.sets, "main")
    gold = gold_evidence(ctx, gold_docs)
    rung2 = decisions(ctx, by_meeting(gold, gold_docs))
    rung2b = None
    if second is not None:                      # at fully double-coded meetings
        sc = second_coder(ctx, second)
        full_docs = {d: m for d, m in gold_docs.items() if m in sc.full_meetings}
        rung2b = decisions(ctx, by_meeting(sc.evidence, full_docs, sc.full_meetings))
    rung3_all = decisions(ctx, by_meeting(run_evidence(ctx, run_id, main_docs), main_docs))
    rung3 = {m: d for m, d in rung3_all.items() if m in rung2}
    summary = rq2.summary(ctx.meetings, rung2, rung3)
    sma_p = {m: x.p for m, x in sma.distributions().items()}
    facts = {m.meeting_id: m for m in ctx.meetings}
    ladder = rungs.ladder({m: f.decision for m, f in facts.items()}, {m: f.previous for m, f in facts.items()},
                          model={"2": {m: d.acceptability for m, d in rung2.items()},
                                 **({"2b": {m: d.acceptability for m, d in rung2b.items()}} if rung2b else {}),
                                 "3": {m: d.acceptability for m, d in rung3_all.items()}},
                          sma=sma_p, polls=polls(ctx))
    all_rungs = rq2.all_rungs(ctx.meetings, rung2, {run_id: rung3_all}, rung2b=rung2b, sma=sma_p,
                              polls=polls(ctx))
    folder = ctx.folder("rq2")
    out = {"run_id": run_id, "rerun_id": rerun_id, "summary": summary, "ladder": ladder, "all_rungs": all_rungs,
           "rung2": rung2, "rung2b": rung2b, "rung3": rung3_all}
    tables = [report.by_meeting(ctx.meetings, summary), report.criteria_behind(ctx.meetings, summary),
              report.all_rungs(ctx.meetings, all_rungs, run_id), report.brier(ctx.meetings, ladder)]
    if rerun_id:
        rerun = decisions(ctx, by_meeting(run_evidence(ctx, rerun_id, gold_docs), gold_docs))
        extra = {}
        for p in sorted((ctx.root / RUNS).glob("*/manifest.json")):
            m = json.loads(p.read_text(encoding="utf-8"))
            if m.get("run_type") == "extra_rerun" and m.get("ended_utc"):
                meeting = m.get("gate", {}).get("meeting")
                ev = run_evidence(ctx, m["run_id"], {d: x for d, x in gold_docs.items() if x == meeting})
                extra[m["run_id"]] = decisions(ctx, by_meeting(ev, {d: x for d, x in gold_docs.items() if x == meeting}))
        two = rq2.two_runs(ctx.meetings, rung2, run_id, rung3, rerun_id, rerun, extra)
        rq2.write_modal_comparison(ctx.root, two["modal_differs"])
        out["two_runs"] = two
        tables.append(report.extra_reruns(ctx.meetings, two["extra_rerun_spread"]))
    write_json(folder / "rq2.json", out)
    digest = finish(ctx, "rq2", folder, tables, "rq2_run",
                    {"run_id": run_id, "rerun_id": rerun_id, "result_sha256": _sha(folder / "rq2.json"),
                     "rung2b_meetings": sorted(rung2b) if rung2b else []})
    return {"folder": folder, "small_gap": summary["all"]["small_gap"], "manifest_sha256": digest,
            "modal_differs": len(out.get("two_runs", {}).get("modal_differs", []))}


# --- stability (§4.7) ------------------------------------------------------------------------

def run_stability(ctx: Context, run_id: str, rerun_id: str, dateblind_id: str) -> dict:
    need(ctx, "gold_freeze", "the stability figures run on the gold documents")
    docs = docsets.documents(ctx.sets, "gold")
    main, rerun, blind = (run_evidence(ctx, r, docs) for r in (run_id, rerun_id, dateblind_id))
    figures = stability.stability(main, rerun, blind, ctx.meetings, documents=docs)
    folder = ctx.folder("stability")
    write_json(folder / "stability.json", figures)
    digest = finish(ctx, "stability", folder, [report.leakage(figures), report.probe(ctx.meetings, filled=True)],
                    "stability_run", {"run_id": run_id, "rerun_id": rerun_id, "dateblind_id": dateblind_id,
                                      "result_sha256": _sha(folder / "stability.json")})
    return {"folder": folder, "manifest_sha256": digest}


# --- variants (§5.7) and RQ3 -----------------------------------------------------------------

def run_variants(ctx: Context, run_id: str) -> dict:
    gold_docs = docsets.documents(ctx.sets, "gold")
    facts = {m.meeting_id: m for m in ctx.meetings}
    arms = {"gold": by_meeting(gold_evidence(ctx, gold_docs), gold_docs),
            "model": by_meeting(run_evidence(ctx, run_id, gold_docs), gold_docs)}
    all_text = texts(ctx, sorted(gold_docs))
    subset = {m: set(ds) for m, ds in ctx.sets["sma_subset"].items()}
    results = {}
    for arm, claims in arms.items():
        inputs = {m: variants.MeetingInput(cs, facts[m].decision) for m, cs in claims.items()}
        main = variants.decide_main(inputs, ctx.draws)
        for name in variants.VARIANTS:
            results[(name, arm)] = variants.run(name, inputs, ctx.draws, main=main, texts=all_text,
                                                documents=subset)
    # the model-arm check: the first ten pre-deadline stories
    check_docs = docsets.documents(ctx.sets, "sma_check")
    check_claims = by_meeting(run_evidence(ctx, run_id, check_docs), check_docs)
    main_docs = docsets.documents(ctx.sets, "main")
    model_main = by_meeting(run_evidence(ctx, run_id, main_docs), main_docs)
    # quiet period: (1) main ranks 1-10, (2) ranks 1 to 10 + q, (3) main plus quiet; model arm, 34 meetings
    volume_docs = docsets.documents(ctx.sets, "volume")
    quiet_docs = {**main_docs, **docsets.documents(ctx.sets, "quiet")}
    run1 = decisions(ctx, model_main)
    ids = list(run1)
    run2 = decisions(ctx, by_meeting(run_evidence(ctx, run_id, volume_docs), volume_docs, ids))
    run3 = decisions(ctx, by_meeting(run_evidence(ctx, run_id, quiet_docs), quiet_docs, ids))
    quiet = variants.quiet_period(run1, run2, run3)
    # RQ3: the SMA, the poll, rung 3 on the subset and the check, rung 2 on the subset
    sma_p = {m: x.p for m, x in sma.distributions().items()}
    sub_docs = docsets.documents(ctx.sets, "sma_subset")
    r3_sub = decisions(ctx, {m: [c for c in cs if c.document_id in sub_docs] for m, cs in model_main.items()
                             if m in sma_p})
    r3_check = decisions(ctx, {m: check_claims.get(m, []) for m in sma_p})
    r2_sub = decisions(ctx, {m: [c for c in cs if c.document_id in sub_docs] for m, cs in arms["gold"].items()
                             if m in sma_p})
    pl = polls(ctx)
    rq3_rows = {}
    for m in sma_p:
        n_main = len(ctx.sets["main"].get(m, []))
        rq3_rows[m] = {"sma": sma_p[m], "rung3_subset": r3_sub[m].acceptability,
                       "rung3_first_ten": r3_check[m].acceptability,
                       "rung2_subset": r2_sub[m].acceptability if m in r2_sub else None, "poll": pl.get(m),
                       "documents": {"rung3_subset": (n_main, len(ctx.sets["sma_subset"].get(m, []))),
                                     "rung3_first_ten": (n_main, len(ctx.sets["sma_check"].get(m, []))),
                                     **({"rung2_subset": (n_main, len(ctx.sets["sma_subset"].get(m, [])))}
                                        if m in r2_sub else {})}}
    folder = ctx.folder("variants")
    write_json(folder / "variants.json", {"checks": {f"{k[0]}|{k[1]}": v for k, v in results.items()},
                                          "quiet_period": quiet, "rq3": rq3_rows})
    digest = finish(ctx, "variants", folder, [report.checks(results, quiet), report.rq3(ctx.meetings, rq3_rows)],
                    "variants_run", {"run_id": run_id, "result_sha256": _sha(folder / "variants.json")})
    return {"folder": folder, "quiet_credited": quiet["credited"], "manifest_sha256": digest}


# --- model-only (§5.6) -----------------------------------------------------------------------

def run_model_only(ctx: Context, run_id: str) -> dict:
    main_docs = docsets.documents(ctx.sets, "main")
    ev = run_evidence(ctx, run_id, main_docs)
    claims = by_meeting(ev, main_docs)
    ds = decisions(ctx, claims)
    folder = ctx.folder("model_only")
    n_lp = model_only.write_local_priorities(folder / "local_priorities.csv", ds)
    with_claim = {m: len({c.document_id for c in cs}) for m, cs in claims.items()}
    out = {"run_id": run_id, "a4": model_only.a4_by_decision(ds, ctx.meetings),
           "a1": model_only.a1_labels(ev.claims, ctx.meetings),
           "change": model_only.change_vs_continuation(ds, ctx.meetings),
           "without_evidence": model_only.without_evidence(ds, ctx.meetings),
           "contributions": model_only.contributions(ds), "documents_with_claim": with_claim}
    write_json(folder / "model_only.json", out)
    tables = [report.selected_with_claim(ctx.meetings, with_claim),
              report.model_only_contributions(ctx.meetings, out["contributions"]),
              report.model_only_a1(out["a1"]), report.model_only_groups(out["a4"], out["change"]),
              report.model_only_without_evidence(ctx.meetings, out["without_evidence"])]
    digest = finish(ctx, "model_only", folder, tables, "model_only_run",
                    {"run_id": run_id, "result_sha256": _sha(folder / "model_only.json"),
                     "local_priority_rows": n_lp})
    return {"folder": folder, "manifest_sha256": digest}


# --- report ----------------------------------------------------------------------------------

def run_report(ctx: Context) -> dict:
    """Every §8 table of this version: filled where a command has written it,
    the template otherwise; and the versions frozen so far."""
    base = ctx.root / OUT / ctx.version
    filled = {}
    for p in sorted(base.glob("*/*.csv")):
        if p.parent.name != "report":
            filled[p.stem] = p
    folder = ctx.folder("report")
    keys = []
    for t in report.templates(ctx.meetings):
        keys.append(t.key)
        if t.key in filled:
            for suffix in (".csv", ".md"):
                src = filled[t.key].with_suffix(suffix)
                (folder / src.name).write_bytes(src.read_bytes())
        else:
            report.write(folder, [t])
    status = {k: ("filled" if k in filled else "template") for k in keys}
    (folder / "README.md").write_text(
        f"# §8 tables, analysis {ctx.version}\n\nVersions frozen: {', '.join(freeze.versions(ctx.entries))}\n\n"
        + "\n".join(f"- `{k}`: {v}" for k, v in status.items()) + "\n", encoding="utf-8")
    digest = finish(ctx, "report", folder, [], "report_run", {"filled": sum(v == "filled" for v in status.values()),
                                                              "templates": sum(v == "template" for v in status.values())})
    return {"folder": folder, "status": status, "versions": freeze.versions(ctx.entries), "manifest_sha256": digest}


# --- the R check on the real meetings (§7.5) -------------------------------------------------

def run_r_check_real(ctx: Context) -> dict:
    entry = need(ctx, "rq2_run", "the R check on the real meetings runs after rq2", version=ctx.version)
    gold_docs = docsets.documents(ctx.sets, "gold")
    main_docs = docsets.documents(ctx.sets, "main")
    meetings = [(f"rung2_{m}", cs) for m, cs in sorted(by_meeting(gold_evidence(ctx, gold_docs), gold_docs).items())]
    meetings += [(f"rung3_{m}", cs) for m, cs in
                 sorted(by_meeting(run_evidence(ctx, entry["run_id"], main_docs), main_docs).items())]
    rep = r_check.check(ctx.root, ctx.draws, meetings, f"{ctx.version}_real")
    folder = ctx.root / r_check.FOLDER / f"{ctx.version}_real"
    ctx.log.log_event("r_check_real", {"version": ctx.version, "commit": ctx.commit, "passed": rep["passed"],
                                       "report_sha256": _sha(folder / "report.json"), "meetings": rep["meetings"]})
    return rep


# --- the double-coded subset (§4.6) and the coder mix -----------------------

def run_three_way(ctx: Context, run_id: str, second: Path) -> dict:
    from . import alpha
    sc = second_coder(ctx, second)
    gold_docs = docsets.documents(ctx.sets, "gold")
    subset = {d: m for d, m in gold_docs.items() if d in sc.documents}
    author = gold_evidence(ctx, subset)
    model = run_evidence(ctx, run_id, subset)
    criteria = rq1.criterion_set(author)                   # on the double-coded claims
    result = alpha.three_way(author, sc.evidence, model, sentence_counts(ctx, subset), criteria)
    folder = ctx.folder("three_way")
    write_json(folder / "three_way.json", result)
    digest = finish(ctx, "three_way", folder, [report.three_way(result), report.alpha_table(result)],
                    "three_way_run", {"run_id": run_id, "second_sha256": sc.sha256,
                                      "documents": len(subset), "criteria": list(criteria),
                                      "result_sha256": _sha(folder / "three_way.json")})
    return {"folder": folder, "documents": len(subset), "criteria": criteria,
            "lowest": result["estimates"]["all"]["author_second"]["alpha_lowest"], "manifest_sha256": digest}


def run_coder_mix(ctx: Context, run_id: str, second: Path) -> dict:
    from . import coder_mix
    sc = second_coder(ctx, second)
    if not sc.full_meetings:
        raise Refused("no gold meeting is fully double-coded: the coder mix needs whole meetings")
    gold_docs = docsets.documents(ctx.sets, "gold")
    docs = {d: m for d, m in gold_docs.items() if m in sc.full_meetings}
    author = by_meeting(gold_evidence(ctx, docs), docs, sc.full_meetings)
    other = by_meeting(sc.evidence, docs, sc.full_meetings)
    model = by_meeting(run_evidence(ctx, run_id, docs), docs, sc.full_meetings)
    facts = {m.meeting_id: m for m in ctx.meetings}
    inputs = {m: {"author": author[m], "second": other[m], "realised": facts[m].decision,
                  "rung3": dm.acceptability(model[m], ctx.draws)} for m in sc.full_meetings}
    result = coder_mix.run(inputs, ctx.draws)
    folder = ctx.folder("coder_mix")
    write_json(folder / "coder_mix.json", result)
    digest = finish(ctx, "coder_mix", folder, [report.coder_mix_table(ctx.meetings, result)], "coder_mix_run",
                    {"run_id": run_id, "second_sha256": sc.sha256, "meetings": sc.full_meetings,
                     "result_sha256": _sha(folder / "coder_mix.json")})
    return {"folder": folder, "meetings": sc.full_meetings, "manifest_sha256": digest}
