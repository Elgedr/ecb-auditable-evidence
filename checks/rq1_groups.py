"""RQ1 by group of gold meetings (predictions row 41), and without 2023-09-14, the
development meeting.

    python3 checks/rq1_groups.py [--run main-20261124T223051Z]

The script sits outside analysis/, so the frozen code is untouched, but it
calls the frozen functions under the same checks as `analysis.cli rq1`. The
groups are all eight meetings (which must equal rq1.json), the meetings without
2023-09-14, the meetings the knowledge probe recalled, and those it did not
know. Figures and counts only; no span, sentence or document ID is written.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "collection"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from analysis import cli, docsets, pipeline, rq1      # noqa: E402

RUN = "main-20261124T223051Z"
DEVELOPMENT = "2023-09-14"
RECALLED = ("2022-10-27", "2023-09-14", "2024-03-07")
DO_NOT_KNOW = ("2024-07-18", "2024-09-12", "2024-10-17", "2026-04-30", "2026-09-10")
FIELDS = ("group", "meetings", "documents", "gold_claims", "model_claims", "tp", "fp", "fn",
          "precision", "precision_low", "precision_high", "recall", "recall_low", "recall_high",
          "f1", "f1_low", "f1_high", "macro_f1", "direction_agreement", "direction_low", "direction_high",
          "side_agreement", "attribution_agreement")


def subset(ev: pipeline.Evidence, docs: set[str]) -> pipeline.Evidence:
    """The evidence on some documents, claims in their row order."""
    return pipeline.Evidence(ev.name, [c for c in ev.claims if c.document_id in docs],
                             [x for x in ev.exclusions if x.document_id in docs])


def row(name: str, meetings: list[str], docs: set[str], res: rq1.Result, gold, model) -> dict:
    m = res.micro
    iv = m.intervals()
    rng = res.direction_agreement_range or (None, None)
    return {"group": name, "meetings": len(meetings), "documents": len(docs),
            "gold_claims": len(gold.claims), "model_claims": len(model.claims),
            "tp": m.tp, "fp": m.fp, "fn": m.fn,
            "precision": m.precision, "precision_low": (iv["precision"] or (None, None))[0],
            "precision_high": (iv["precision"] or (None, None))[1],
            "recall": m.recall, "recall_low": (iv["recall"] or (None, None))[0],
            "recall_high": (iv["recall"] or (None, None))[1],
            "f1": m.f1, "f1_low": (iv["f1"] or (None, None))[0], "f1_high": (iv["f1"] or (None, None))[1],
            "macro_f1": res.macro_f1, "direction_agreement": res.direction_agreement,
            "direction_low": rng[0], "direction_high": rng[1],
            "side_agreement": res.side_agreement, "attribution_agreement": res.attribution_agreement}


def same_as_rq1(res: rq1.Result, path: Path) -> None:
    """The all-meetings row against rq1.json, exactly."""
    j = json.loads(path.read_text(encoding="utf-8"))
    got = {"micro": {"tp": res.micro.tp, "fp": res.micro.fp, "fn": res.micro.fn}, "macro_f1": res.macro_f1,
           "direction_agreement": res.direction_agreement,
           "direction_agreement_range": list(res.direction_agreement_range) if res.direction_agreement_range else None,
           "side_agreement": res.side_agreement, "attribution_agreement": res.attribution_agreement,
           "criteria": list(res.reported)}
    differ = [k for k, v in got.items() if j[k] != v]
    if differ:
        sys.exit(f"the all-meetings row differs from rq1.json in: {', '.join(differ)}")


def fmt(v) -> str:
    return "" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", default=RUN)
    args = ap.parse_args(argv)
    root = Path(os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()

    ctx = cli._ctx(root)
    gold_docs = docsets.documents(ctx.sets, "gold")                       # document -> meeting
    gold = pipeline.gold_evidence(ctx, gold_docs)
    model = pipeline.run_evidence(ctx, args.run, gold_docs)
    criteria = rq1.criterion_set(gold)

    present = sorted(set(gold_docs.values()))
    if present != sorted(RECALLED + DO_NOT_KNOW):
        sys.exit(f"the gold meetings are not the two groups of row 41 ({len(present)} meetings)")
    groups = [("all", present), (f"without {DEVELOPMENT}", [x for x in present if x != DEVELOPMENT]),
              ("recalled", list(RECALLED)), ("do not know", list(DO_NOT_KNOW))]

    rows = []
    for name, meetings in groups:
        docs = {d for d, m in gold_docs.items() if m in meetings}
        g, m = subset(gold, docs), subset(model, docs)
        res = rq1.score(g, m, criteria)
        if name == "all":
            same_as_rq1(res, ctx.folder("rq1") / "rq1.json")
        rows.append(row(name, meetings, docs, res, g, m))

    out = ctx.folder("rq1_groups") / "rq1_groups.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in rows)

    print(f"rq1 by group ({ctx.version}): run {args.run}; criteria {', '.join(criteria)}")
    print("  the all-meetings row equals rq1.json")
    for r in rows:
        print(f"  {r['group']}: {r['meetings']} meetings, {r['documents']} documents, "
              f"gold {r['gold_claims']}, model {r['model_claims']}; tp {r['tp']} fp {r['fp']} fn {r['fn']}; "
              f"P {fmt(r['precision'])} [{fmt(r['precision_low'])}, {fmt(r['precision_high'])}], "
              f"R {fmt(r['recall'])} [{fmt(r['recall_low'])}, {fmt(r['recall_high'])}], "
              f"F1 {fmt(r['f1'])} [{fmt(r['f1_low'])}, {fmt(r['f1_high'])}], macro F1 {fmt(r['macro_f1'])}; "
              f"direction {fmt(r['direction_agreement'])} [{fmt(r['direction_low'])}, {fmt(r['direction_high'])}], "
              f"side {fmt(r['side_agreement'])}, attribution {fmt(r['attribution_agreement'])}")
    print(f"  written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
