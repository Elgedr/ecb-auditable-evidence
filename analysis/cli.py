"""The analysis commands (DESIGN.md §2, §6):

  python -m analysis.cli draws                   # the decision model's draws, once
  python -m analysis.cli metric-response --dev   # on the codebook-pilot coding, a trial run
  python -m analysis.cli metric-response         # on the frozen gold standard, logged
  python -m analysis.cli r-check --invented      # the smaa cross-check on 40 invented meetings
  python -m analysis.cli report --template       # the results tables with row labels and no values
  python -m analysis.cli adjudication-sheet      # the blind sheet of discrepancies, after rq1_scored
  python -m analysis.cli adjudication-check      # the filled sheet against its key
  python -m analysis.cli analysis-freeze --risk-only-reviewed [--after-gold-freeze REASON] [--reason R] [--dry-run]
  python -m analysis.cli rq1 --run RUN_ID        # after analysis_freeze, gold_freeze, a passing metric_response
  python -m analysis.cli rq2 --run RUN_ID [--rerun RUN_ID]
  python -m analysis.cli stability --run RUN_ID --rerun RUN_ID --date-blind RUN_ID
  python -m analysis.cli variants --run RUN_ID   # the robustness checks, the quiet period, RQ3
  python -m analysis.cli model-only --run RUN_ID
  python -m analysis.cli report                  # the results tables of the current version
  python -m analysis.cli r-check --real          # after rq2 in this version
  python -m analysis.cli rq2 --run RUN_ID --second PATH        # with rung 2b
  python -m analysis.cli three-way --run RUN_ID --second PATH  # α and the three comparisons
  python -m analysis.cli coder-mix --run RUN_ID --second PATH  # the optional coder mix
  python -m analysis.cli adjudication-check --second PATH

Every command that reads real data refuses on uncommitted code, before
analysis_freeze, and if a frozen file has changed (freeze.py). Results go to
analysis/{version}/ in the data folder ($THESIS_DATA, else ~/thesis-data), with
a manifest of SHA-256s. The draws are made once and never regenerated. Only
counts and verdicts are printed, never a document ID or a sentence.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "collection"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from claims import gold                                           # noqa: E402
from extraction.runs import JsonlLog, Refused, _last, clean_code  # noqa: E402

from . import draws as draws_mod                                  # noqa: E402
from . import evidence                                            # noqa: E402
from . import adjudication as adj                                 # noqa: E402
from . import meetings as meetings_mod                            # noqa: E402
from . import r_check                                             # noqa: E402
from . import docsets, freeze, pipeline                           # noqa: E402
from . import report as report_mod                                # noqa: E402
from . import metric_response as mr                               # noqa: E402

PILOT_MEETING = "2025-04-17"
PILOT_CLAIMS = f"coding/claims_pilot_{PILOT_MEETING}.csv"
PILOT_ORDER = Path("work") / f"pilot_order_{PILOT_MEETING}.csv"
GOLD_CLAIMS = "claims_gold.csv"            # the key in gold_freeze's files_sha256
OUT = Path("analysis")


def _root(args) -> Path:
    return Path(args.root or os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sentence_counts(root: Path, documents: list[str]) -> dict[str, int]:
    """Sentences per document, from its stored coding text."""
    out = {}
    for d in documents:
        path = root / "coding" / f"{d}.json"
        if not path.exists():
            raise Refused(f"a coding text is missing ({len(out)} of {len(documents)} read)")
        out[d] = len(json.loads(path.read_text(encoding="utf-8"))["sentences"])
    return out


def _frozen(path: Path, entry: dict, key: str, what: str) -> None:
    expected = entry.get("files_sha256", {}).get(key)
    if expected is None:
        raise Refused(f"the {entry['action']} entry records no SHA-256 for {what}")
    if _sha256(path) != expected:
        raise Refused(f"{what} differs from its frozen SHA-256: it was changed after {entry['action']}")


def _check_ranges(ev: evidence.Evidence, sentences: dict[str, int]) -> None:
    beyond = sum(c.document_id not in sentences or c.last > sentences[c.document_id] for c in ev.claims)
    if beyond:
        raise Refused(f"{beyond} claims lie outside their documents' coding texts")


def dev_input(root: Path, entries: list[dict]) -> tuple[evidence.Evidence, dict[str, int], dict]:
    freeze = _last(entries, "pilot_freeze")
    if freeze is None:
        raise Refused("no pilot_freeze entry: the pilot coding is not frozen")
    path = root / PILOT_CLAIMS
    _frozen(path, freeze, PILOT_CLAIMS, "the pilot claims CSV")
    order = gold.read_order(root / PILOT_ORDER)
    sentences = sentence_counts(root, order)
    ev = evidence.load("pilot", path, documents=set(order))
    _check_ranges(ev, sentences)
    return ev, sentences, {"coding": "codebook pilot", "meeting_id": PILOT_MEETING,
                           "claims_sha256": freeze["files_sha256"][PILOT_CLAIMS],
                           "pilot_freeze_at": freeze["at_utc"]}


def gold_input(root: Path, freeze: dict) -> tuple[evidence.Evidence, dict[str, int], dict]:
    path = root / gold.CLAIMS_OUT
    _frozen(path, freeze, GOLD_CLAIMS, "the gold claims CSV")
    order = gold.read_order(root / gold.ORDER_FILE)
    sentences = sentence_counts(root, order)
    ev = evidence.load("gold", path, documents=set(order))
    _check_ranges(ev, sentences)
    return ev, sentences, {"coding": "gold standard", "claims_sha256": freeze["files_sha256"][GOLD_CLAIMS],
                           "gold_freeze_at": freeze["at_utc"]}


def _write_csv(path: Path, rows: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)
    os.replace(tmp, path)


def write_result(folder: Path, stem: str, result: dict, cell_rows: list[dict], source: dict,
                 counts: dict) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    data = {"source": source, "counts": counts, "rates": result["rates"], "repeats": result["repeats"],
            "seed": result["seed"], "units": result["units"], "expected": mr.EXPECTED,
            "cells": cell_rows, "passed": mr.passed(cell_rows),
            "values": {e: {m: [[None if v != v else v for v in row] for row in arr.tolist()]
                           for m, arr in ms.items()} for e, ms in result["values"].items()}}
    path = folder / f"{stem}.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    _write_csv(folder / f"{stem}_curves.csv", mr.curves(result))
    _write_csv(folder / f"{stem}_cells.csv", cell_rows)
    return path


def cmd_metric_response(args, root: Path, log=None) -> int:
    log = log or JsonlLog(root)
    entries = log.log_entries()
    if args.dev:
        original, sentences, source = dev_input(root, entries)
        folder, stem, code = root / OUT / "dev", "metric_response_dev", None
    else:
        gold_freeze = _last(entries, "gold_freeze")
        if gold_freeze is None:
            raise Refused("no gold_freeze entry: the official test runs on the frozen gold standard")
        analysis_freeze = _frozen_version(entries)
        code = clean_code()
        original, sentences, source = gold_input(root, gold_freeze)
        folder, stem = root / OUT / analysis_freeze["version"] / "metric_response", "metric_response"
    counts = {"documents": len(sentences), "sentences": sum(sentences.values()),
              "claims": len(original.claims), "claims_span_not_verified": sum(original.unverified.values())}
    result = mr.run(original, sentences)
    cell_rows = mr.cells(result)
    path = write_result(folder, stem, result, cell_rows, source, counts)
    ok = mr.passed(cell_rows)
    if not args.dev:
        log.log_event("metric_response", {
            "version": analysis_freeze["version"], "verdict": "pass" if ok else "fail", "result_file": str(path.relative_to(root)),
            "result_sha256": _sha256(path), "commit": code["commit"], "source": source, "counts": counts,
            "cells": {v: sum(c["verdict"] == v for c in cell_rows) for v in mr.VERDICTS}})

    print(f"metric response test{' (--dev, the codebook pilot)' if args.dev else ''}")
    print(f"  documents {counts['documents']}, sentences {counts['sentences']}, claims {counts['claims']}, "
          f"left out (span not verified) {counts['claims_span_not_verified']}")
    print(f"  rates {result['rates'][0]}-{result['rates'][-1]}% by 10, {result['repeats']} repeats, "
          f"seed {result['seed']}")
    print("  units each error type can affect: "
          + ", ".join(f"{e} {result['units'][e]}" for e in mr.ERRORS))
    print(f"\n  {'error':<15} {'units':>5}  {'metric':<24} {'expected':<8} verdict")
    for c in cell_rows:
        print(f"  {c['error']:<15} {c['units']:>5}  {c['metric']:<24} {c['expected']:<8} {c['verdict']}")
    print(f"\n  {sum(c['verdict'] == mr.HOLDS for c in cell_rows)} cells hold, "
          f"{sum(c['verdict'] == mr.FAILS for c in cell_rows)} fail, "
          f"{sum(c['verdict'] == mr.UNDEFINED for c in cell_rows)} undefined, "
          f"{sum(c['verdict'] == mr.NOT_TESTABLE for c in cell_rows)} not testable: "
          f"{'PASS' if ok else 'FAIL'}")
    print(f"  written to {path.parent}" + ("" if args.dev else "; logged as metric_response"))
    return 0 if ok else 1


def cmd_draws(args, root: Path) -> int:
    code = clean_code()
    folder = root / draws_mod.FOLDER
    if (folder / draws_mod.NPZ).exists() or (folder / draws_mod.CSV).exists():
        raise Refused(f"the draws exist in {folder}: they are made once, never regenerated")
    d = draws_mod.generate()
    try:
        digests = draws_mod.write(root, d, {"commit": code["commit"]})
    except FileExistsError as e:
        raise Refused(str(e))
    print(f"draws: {d.n} rows; criterion weights, hypercube and level by level 15 columns "
          f"(seed {draws_mod.config.SEED_CRITERION_WEIGHTS}), source weights 7 by rank "
          f"(seed {draws_mod.config.SEED_SOURCE_WEIGHTS}), leaning (seed {draws_mod.config.SEED_LEANING})")
    for name, h in digests.items():
        print(f"  {h}  {name}")
    print(f"  written to {folder}")
    return 0


def cmd_r_check(args, root: Path, log=None) -> int:
    if args.real:
        ctx = _ctx(root, log)
        rep = pipeline.run_r_check_real(ctx)
        print(f"smaa cross-check ({ctx.version}, real meetings): {rep['meetings']} evidence sets; "
              f"without ties {rep['untied']['agree']} of {rep['untied']['meetings']} agree; with ties "
              f"{rep['tied']['agree_under_smaa_convention']} of {rep['tied']['meetings']} under smaa's rule: "
              f"{'PASS' if rep['passed'] else 'FAIL'}")
        return 0 if rep["passed"] else 1
    if not args.invented:
        raise Refused("r-check needs --invented or --real")
    d = draws_mod.load(root)
    report = r_check.check(root, d, r_check.invented_meetings(), "invented")
    u, t = report["untied"], report["tied"]
    print(f"smaa cross-check (invented): {report['meetings']} meetings, {report['draws']} draws")
    print(f"  {report['r_version']}; smaa {report['smaa_version']}")
    wp = report["weights_parse"]
    print(f"  weights as R parsed the CSV: {wp['differing']} of {wp['values']} one unit in the last place off "
          f"(largest {wp['max_abs']:.1e}; max {wp['max_ulp']:.0f} ulp)")
    print(f"  without ties: {u['agree']} of {u['meetings']} agree "
          f"(rank acceptabilities {u['ra_max_diff']:.1e}, central weights {u['cw_max_diff']:.1e})")
    print(f"  with ties ({t['for_first']} for first, {t['lower_ranks_only']} at lower ranks only): "
          f"{t['agree_under_smaa_convention']} of {t['meetings']} agree under smaa's tie rule "
          f"(shared ranks differ by up to {t['ra_max_diff_shared_ranks']:.3f})")
    print(f"  citation: {report['citation']}")
    print(f"  {'PASS' if report['passed'] else 'FAIL'}; written to {root / r_check.FOLDER / 'invented'}")
    return 0 if report["passed"] else 1


def cmd_report(args, root: Path, log=None) -> int:
    if not args.template:
        ctx = _ctx(root, log)
        out = pipeline.run_report(ctx)
        n = Counter(out["status"].values())
        print(f"report {ctx.version}: {n['filled']} tables filled, {n['template']} still templates; "
              f"versions frozen: {', '.join(out['versions'])}")
        print(f"  written to {out['folder']}")
        return 0
    tables = report_mod.templates(meetings_mod.load(probe=False))
    folder = root / report_mod.TEMPLATES
    paths = report_mod.write(folder, tables)
    print(f"report --template: {len(tables)} tables, {len(paths)} files (CSV and Markdown), no values")
    for t in tables:
        print(f"  {t.key:<34} {len(t.columns):>2} columns, {len(t.rows):>3} rows")
    print(f"  written to {folder}")
    return 0


def _rq1_entry(entries: list[dict]) -> dict:
    """adjudication-sheet refuses until RQ1 has been computed and logged."""
    entry = _last(entries, adj.LOGGED)
    if entry is None:
        raise Refused(f"no {adj.LOGGED} entry: the adjudication sheet is built only after F1 has been "
                      "computed and logged")
    if not entry.get("run_id") or not entry.get("criteria"):
        raise Refused(f"the {adj.LOGGED} entry names no run_id or criteria")
    return entry


def _arms(root: Path, entry: dict) -> tuple:
    gold_entry = _last(JsonlLog(root).log_entries(), "gold_freeze")
    if gold_entry is None:
        raise Refused("no gold_freeze entry")
    _frozen(root / gold.CLAIMS_OUT, gold_entry, GOLD_CLAIMS, "the gold claims CSV")
    order = gold.read_order(root / gold.ORDER_FILE)
    gold_ev = evidence.load("gold", root / gold.CLAIMS_OUT, root / gold.EXCLUSIONS_OUT, documents=set(order))
    run = root / "runs" / entry["run_id"]
    model_ev = evidence.load("model", run / "claims.csv", run / "exclusions.csv", documents=set(order))
    records = {d: json.loads((root / "coding" / f"{d}.json").read_text(encoding="utf-8")) for d in order}
    return gold_ev, model_ev, tuple(entry["criteria"]), records


def cmd_adjudication_sheet(args, root: Path, log=None) -> int:
    log = log or JsonlLog(root)
    clean_code()
    entry = _rq1_entry(log.log_entries())
    sheet, key = root / adj.SHEET, root / adj.KEY
    if sheet.exists() or key.exists():
        raise Refused("the adjudication sheet exists: it is built once and never overwritten")
    gold_ev, model_ev, criteria, records = _arms(root, entry)
    rows, key_rows = adj.build(gold_ev, model_ev, criteria, records)
    adj.write_sheet(sheet, rows)
    adj.write_key(key, key_rows)
    log.log_event("adjudication_sheet", {"rows": len(rows), "sheet_sha256": _sha256(sheet),
                                         "key_sha256": _sha256(key), "run_id": entry["run_id"],
                                         "seed": draws_mod.config.SEED_ADJUDICATION})
    types = Counter(k["type"] for k in key_rows)
    print(f"adjudication sheet: {len(rows)} discrepancies (" + ", ".join(f"{t} {types[t]}" for t in adj.TYPES) + ")")
    print(f"  sheet {sheet}; key {key}")
    return 0


def cmd_adjudication_check(args, root: Path, log=None) -> int:
    log = log or JsonlLog(root)
    clean_code()
    entry = _rq1_entry(log.log_entries())
    gold_ev, model_ev, criteria, _ = _arms(root, entry)
    second, double_coded = None, None
    if getattr(args, "second", None):           # only from the frozen second coding
        sc = pipeline.second_coder(_ctx(root, log), Path(args.second))
        second, double_coded = sc.evidence, sc.documents
    result = adj.check(adj.read_sheet(root / adj.SHEET), adj.read_key(root / adj.KEY), gold_ev, model_ev,
                       criteria, second, double_coded)
    if result["errors"]:
        print(f"{len(result['errors'])} problems: nothing written")
        for e in result["errors"][:40]:
            print(f"  {e}")
        return 1
    folder = root / adj.OUT
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "adjudication.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    report_mod.write(folder, [report_mod.adjudication(result), report_mod.adjudication_row83(result)])
    print(f"adjudication: {result['rows']} rows; " + ", ".join(f"{k} {v}" for k, v in result["overall"].items()))
    print(f"  F1 {report_mod.num(result['f1_overall'])}; against the adjudicated reference "
          f"{report_mod.num(result['f1_adjudicated_overall'])} (sensitivity only)")
    print(f"  written to {folder}")
    return 0


def _frozen_version(entries: list[dict]) -> dict:
    try:
        return freeze.require(entries)
    except freeze.Refused as e:
        raise Refused(str(e))


def _registry(root: Path):
    from registry.store import Registry
    return Registry.load(root)


def _ctx(root: Path, log=None) -> "pipeline.Context":
    """Committed code, a frozen version with unchanged files, the registry."""
    code = clean_code()
    return pipeline.context(root, log or JsonlLog(root), code["commit"], _registry)


def _counts(ctx, names) -> None:
    c = docsets.counts(ctx.sets)
    for name in names:
        per = c[name]
        print(f"  {name}: {sum(per.values())} documents at {len(per)} meetings "
              f"({min(per.values(), default=0)}-{max(per.values(), default=0)} per meeting)")


def cmd_rq1(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_rq1(ctx, args.run)
    print(f"rq1 ({ctx.version}): run {args.run} against the gold standard")
    _counts(ctx, ["gold"])
    print(f"  {len(out['criteria'])} criteria reported; micro-F1 {report_mod.num(out['micro_f1'])}; logged rq1_scored")
    print(f"  written to {out['folder']}")
    return 0


def cmd_rq2(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_rq2(ctx, args.run, args.rerun, Path(args.second) if getattr(args, "second", None) else None)
    sg = out["small_gap"]
    print(f"rq2 ({ctx.version}): rung 2 gold, rung 3 run {args.run}")
    _counts(ctx, ["gold", "main"])
    print(f"  same modal decision at {sg['same_modal']} of {sg['meetings']}; mean absolute difference "
          f"{report_mod.num(sg['mean_abs_difference'])}; small gap: {'yes' if sg['small_gap'] else 'no'}")
    if args.rerun:
        print(f"  modal decisions differ at {out['modal_differs']} gold meetings (runs/modal_comparison.csv)")
    print(f"  written to {out['folder']}")
    return 0


def cmd_stability(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_stability(ctx, args.run, args.rerun, args.date_blind)
    _counts(ctx, ["gold"])
    print(f"stability ({ctx.version}): written to {out['folder']}")
    return 0


def cmd_variants(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_variants(ctx, args.run)
    _counts(ctx, ["gold", "main", "quiet", "volume", "sma_subset", "sma_check"])
    print(f"variants ({ctx.version}): quiet period credited: {'yes' if out['quiet_credited'] else 'no'}; "
          f"written to {out['folder']}")
    return 0


def cmd_model_only(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_model_only(ctx, args.run)
    _counts(ctx, ["main"])
    print(f"model-only ({ctx.version}): written to {out['folder']}")
    return 0


def cmd_three_way(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_three_way(ctx, args.run, Path(args.second))
    low = out["lowest"]
    print(f"three-way ({ctx.version}): {out['documents']} double-coded documents; {len(out['criteria'])} criteria "
          f"with at least 20 claims; lowest α (author–second coder) {report_mod.num(low.value)}, {low.verdict}")
    print(f"  written to {out['folder']}")
    return 0


def cmd_coder_mix(args, root: Path, log=None) -> int:
    ctx = _ctx(root, log)
    out = pipeline.run_coder_mix(ctx, args.run, Path(args.second))
    print(f"coder mix ({ctx.version}): {len(out['meetings'])} fully double-coded meetings; written to {out['folder']}")
    return 0


def cmd_analysis_freeze(args, root: Path, log=None) -> int:
    log = log or JsonlLog(root)
    code = clean_code()
    try:
        entry, passed = freeze.prepare(root, log.log_entries(), code["commit"], args.risk_only_reviewed,
                                       args.after_gold_freeze, args.reason)
    except freeze.Refused as e:
        raise Refused(str(e))
    print(f"analysis-freeze {entry['version']}{' (dry run: nothing logged)' if args.dry_run else ''}")
    for p in passed:
        print(f"  ok  {p}")
    print("\n" + json.dumps({"action": freeze.ACTION, **entry}, indent=1))
    if not args.dry_run:
        log.log_event(freeze.ACTION, entry)
        print(f"\nlogged analysis_freeze {entry['version']}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m analysis.cli")
    p.add_argument("--root", help="data root; default $THESIS_DATA, else ~/thesis-data")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("draws", help="the decision model's draws, once (DESIGN.md §5.2)")
    rc = sub.add_parser("r-check", help="the smaa cross-check (DESIGN.md §5.8)")
    rc.add_argument("--invented", action="store_true", help="on 40 invented meetings")
    rc.add_argument("--real", action="store_true", help="on the real meetings' local priorities, after rq2")
    fz = sub.add_parser("analysis-freeze", help="freeze the analysis code, once per version (DESIGN.md §6)")
    fz.add_argument("--risk-only-reviewed", action="store_true", help="the author has checked risk_only_rows.md")
    fz.add_argument("--after-gold-freeze", metavar="REASON", help="needed if gold_freeze exists (D11)")
    fz.add_argument("--reason", help="needed for a new version after a frozen one")
    fz.add_argument("--dry-run", action="store_true", help="check and print, log nothing")
    for name, helptext in (("rq1", "RQ1: score a run against the gold standard"),
                           ("rq2", "RQ2: the ladder and its summaries"),
                           ("variants", "the §8.4 checks, the quiet period and RQ3"),
                           ("model-only", "the model-only analyses, 34 meetings")):
        x = sub.add_parser(name, help=helptext)
        x.add_argument("--run", required=True, help="the main run's ID")
        if name == "rq2":
            x.add_argument("--rerun", help="the rerun's ID: both summaries and runs/modal_comparison.csv")
            x.add_argument("--second", help="the second coder's frozen claims: rung 2b (row 91)")
    for name, helptext in (("three-way", "the double-coded subset: three comparisons and α (rows 92, 83, 64)"),
                           ("coder-mix", "the optional coder mix (row 94)")):
        x = sub.add_parser(name, help=helptext)
        x.add_argument("--run", required=True, help="the main run's ID")
        x.add_argument("--second", required=True, help="the second coder's frozen claims CSV")
    st = sub.add_parser("stability", help="re-run stability and date-blind movement")
    st.add_argument("--run", required=True)
    st.add_argument("--rerun", required=True)
    st.add_argument("--date-blind", required=True)
    sub.add_parser("adjudication-sheet", help="the blind adjudication sheet (DESIGN.md §4.10)")
    ac = sub.add_parser("adjudication-check", help="the filled adjudication sheet against its key")
    ac.add_argument("--second", help="the second coder's claims CSV, for row 83")
    rp = sub.add_parser("report", help="the §8 tables")
    rp.add_argument("--template", action="store_true", help="row labels and columns, no values")
    m = sub.add_parser("metric-response", help="the metric response test (DESIGN.md §4.9)")
    m.add_argument("--dev", action="store_true",
                   help="a trial run on the codebook-pilot coding; writes to analysis/dev/, logs nothing")
    args = p.parse_args(argv)
    root = _root(args)
    try:
        return {"draws": cmd_draws, "metric-response": cmd_metric_response,
                "r-check": cmd_r_check, "report": cmd_report, "adjudication-sheet": cmd_adjudication_sheet,
                "adjudication-check": cmd_adjudication_check, "analysis-freeze": cmd_analysis_freeze,
                "rq1": cmd_rq1, "rq2": cmd_rq2, "stability": cmd_stability, "variants": cmd_variants,
                "model-only": cmd_model_only, "three-way": cmd_three_way,
                "coder-mix": cmd_coder_mix}[args.command](args, root)
    except (Refused, pipeline.Refused, freeze.Refused) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
