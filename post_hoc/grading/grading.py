#!/usr/bin/env python3
"""Post-hoc grading count (design.md). Read-only; writes results.json and
results.md next to this script, with counts and shares only.

usage: python3 grading.py CODE_ROOT DATA_ROOT V4_ROOT
  CODE_ROOT  the public repository with analysis v4
  DATA_ROOT  the data folder (registry/, work/, runs/)
  V4_ROOT    the analysis v4 results (three_way/three_way.json)
"""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

CODE, ROOT, V4 = (Path(p) for p in sys.argv[1:4])
HERE = Path(__file__).resolve().parent
RUN_ID = "main-20261124T223051Z"
TOL = 1e-12
sys.path[:0] = [str(CODE), str(CODE / "collection"), str(CODE / "news_retrieval")]

import numpy as np  # noqa: E402
from analysis import alpha, config, docsets, evidence  # noqa: E402
from analysis import meetings as meetings_mod  # noqa: E402
from analysis.match import match  # noqa: E402
from analysis.rq1 import OTHER  # noqa: E402
from registry.store import Registry  # noqa: E402

LEAN = {"hike_supporting": "leaning_hike", "cut_supporting": "leaning_cut"}    # supporting -> leaning, same side
SUPP = {v: k for k, v in LEAN.items()}                                        # leaning -> supporting, same side
SIDE = {"hike_supporting": "hike", "leaning_hike": "hike", "cut_supporting": "cut", "leaning_cut": "cut"}
KINDS = ("down", "down_same_side", "up")


class Stop(Exception):
    pass


def require(ok: bool, what: str) -> None:
    if not ok:
        raise Stop(what)


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_head(repo: Path) -> str:
    head = (repo / ".git" / "HEAD").read_text().strip()
    if not head.startswith("ref:"):
        return head
    ref = head.split(" ", 1)[1]
    if (repo / ".git" / ref).exists():
        return (repo / ".git" / ref).read_text().strip()
    for line in (repo / ".git" / "packed-refs").read_text().splitlines():
        if line.endswith(" " + ref):
            return line.split(" ", 1)[0]
    raise Stop("cannot read the commit of the code")


def pairs(ref, cmp) -> list:
    """Matched pairs without the criterion other (as in Section 8.2)."""
    return [(a, b) for a, b in match(ref.claims, cmp.claims).pairs if a.criterion != OTHER]


def counts_of(prs, documents, kind) -> dict:
    """{document: [numerator, denominator]} for one measure."""
    out = {d: np.zeros(2) for d in documents}
    for a, b in prs:
        x = out[a.document_id]
        if kind == "down" and a.direction in LEAN:
            x[1] += 1
            x[0] += b.direction == LEAN[a.direction]
        elif kind == "down_same_side" and a.direction in LEAN and SIDE.get(b.direction) == SIDE[a.direction]:
            x[1] += 1
            x[0] += b.direction == LEAN[a.direction]
        elif kind == "up" and a.direction in SUPP:
            x[1] += 1
            x[0] += b.direction == SUPP[a.direction]
    return out


def breakdown(prs) -> dict:
    """How the compared reader labels the reference reader's supporting claims."""
    out = dict.fromkeys(("pairs", "same supporting", "leaning, same side", "neutral", "other side",
                         "no_direction"), 0)
    for a, b in prs:
        if a.direction not in LEAN:
            continue
        out["pairs"] += 1
        out["same supporting" if b.direction == a.direction else
            "leaning, same side" if b.direction == LEAN[a.direction] else
            "neutral" if b.direction == "neutral" else
            "other side" if b.direction in SIDE else "no_direction"] += 1
    return out


def framing(s: float, m: float) -> str:
    """The 04.12 reading rule."""
    if s < m / 2:
        return "A"
    if s >= m - 0.15:
        return "B"
    return "mixed"


def main() -> dict:
    log = [json.loads(x) for x in (ROOT / "registry" / "registry_log.jsonl").read_text(encoding="utf-8")
           .splitlines() if x.strip()]

    # inputs, checked against their freezes
    v4 = [e for e in log if e.get("action") == "analysis_freeze" and e.get("version") == "v4"][-1]
    changed = [f for f, h in v4["files_sha256"].items() if not (CODE / f).is_file() or sha(CODE / f) != h]
    require(not changed, f"the code differs from analysis_freeze v4: {changed}")
    gold_freeze = [e for e in log if e.get("action") == "gold_freeze"][-1]
    gold_csv, gold_excl = ROOT / "work" / "claims_gold.csv", ROOT / "work" / "exclusions_gold.csv"
    require(sha(gold_csv) == gold_freeze["files_sha256"]["claims_gold.csv"],
            "the gold claims differ from gold_freeze")
    second_csv = ROOT / "work" / "claims_second.csv"
    digest = sha(second_csv)
    frozen = [e for e in log if e.get("action") == "second_coder_freeze"
              and digest in e.get("files_sha256", {}).values()]
    require(bool(frozen), "the second coder's claims differ from second_coder_freeze")
    run = ROOT / "runs" / RUN_ID
    require(bool(json.loads((run / "manifest.json").read_text(encoding="utf-8")).get("ended_utc")),
            "the main run has not ended")

    sets = docsets.build(Registry.load(ROOT), meetings_mod.load(ROOT, probe=False))
    gold_docs = docsets.documents(sets, "gold")
    subset = sorted(set(frozen[-1].get("documents") or ()) & set(gold_docs))
    require(len(subset) == 40, f"the double-coded subset has {len(subset)} documents, not 40")

    # check 1: Section 8.2 on all 80 gold documents
    gold_all = evidence.load("gold", gold_csv, gold_excl, documents=set(gold_docs))
    model_all = evidence.load(RUN_ID, run / "claims.csv", run / "exclusions.csv", documents=set(gold_docs))
    p_all = pairs(gold_all, model_all)
    b_all = breakdown(p_all)
    up = np.stack(list(counts_of(p_all, sorted(gold_docs), "up").values())).sum(0)
    check1 = {"documents": len(gold_docs), "pairs": len(p_all),
              "same label": sum(a.direction == b.direction for a, b in p_all),
              "supporting pairs": b_all["pairs"], "read as leaning": b_all["leaning, same side"],
              "kept supporting": b_all["same supporting"], "leaning pairs": int(up[1]),
              "leaning read as supporting": int(up[0])}
    expected = {"documents": 80, "pairs": 334, "same label": 224, "supporting pairs": 68, "read as leaning": 45,
                "kept supporting": 18, "leaning pairs": 173, "leaning read as supporting": 6}
    require(check1 == expected, f"check 1 failed: {check1}")

    # check 2: direction agreement on the 40 documents as in three_way.json
    docs = set(subset)
    author = evidence.load("gold", gold_csv, gold_excl, documents=docs)
    second = alpha._restrict(evidence.load("second", second_csv, documents=set(gold_docs)), docs)
    model = evidence.load(RUN_ID, run / "claims.csv", run / "exclusions.csv", documents=docs)
    comps = {"author -> second coder": pairs(author, second),     # same order as alpha.three_way
             "author -> model": pairs(author, model),
             "second coder -> model": pairs(second, model)}
    stored = json.loads((V4 / "three_way" / "three_way.json").read_text(encoding="utf-8"))["estimates"]["all"]
    check2 = {}
    for name, key in (("author -> second coder", "author_second"), ("author -> model", "model_author"),
                      ("second coder -> model", "model_second")):
        prs = comps[name]
        value = sum(a.direction == b.direction for a, b in prs) / len(prs)
        check2[name] = {"recomputed": value, "stored": stored[key]["direction_agreement"]["value"]}
        require(abs(value - check2[name]["stored"]) <= TOL, f"check 2 failed: {name} {check2[name]}")

    # results
    D = sorted(docs)
    counts = alpha.resamples(D, config.BOOTSTRAP_REPLICATES, config.SEED_BOOTSTRAP)
    measures = {name: {k: alpha.Measure(counts_of(prs, D, k), alpha._ratio) for k in KINDS}
                for name, prs in comps.items()}
    out = {}
    for name, ms in measures.items():
        out[name] = {"breakdown": breakdown(comps[name])}
        for k, m in ms.items():
            k_n = np.stack([m.per_doc[d] for d in D]).sum(0)
            out[name][k] = {"k": int(k_n[0]), "n": int(k_n[1]), **asdict(alpha.estimate(m, D, counts))}

    s_meas, m_meas = measures["author -> second coder"], measures["author -> model"]
    diffs = {k: asdict(alpha.difference(m_meas[k], s_meas[k], D, counts)) for k in ("down", "down_same_side")}

    # the author's supporting claims matched by both the second coder and the model
    keys = [(c.document_id, c.claim_id) for c in author.claims]
    require(len(keys) == len(set(keys)), "the author's claim IDs are not unique")
    by_second = {(a.document_id, a.claim_id): b for a, b in comps["author -> second coder"]}
    by_model = {(a.document_id, a.claim_id): b for a, b in comps["author -> model"]}
    both = [(a, by_second[(a.document_id, a.claim_id)], by_model[(a.document_id, a.claim_id)])
            for a in author.claims if a.criterion != OTHER and a.direction in LEAN
            and (a.document_id, a.claim_id) in by_second and (a.document_id, a.claim_id) in by_model]
    lean_s = [s.direction == LEAN[a.direction] for a, s, _ in both]
    lean_m = [m.direction == LEAN[a.direction] for a, _, m in both]
    same_claims = {"claims": len(both), "second coder leaning": sum(lean_s), "model leaning": sum(lean_m),
                   "both leaning": sum(x and y for x, y in zip(lean_s, lean_m)),
                   "only the second coder leaning": sum(x and not y for x, y in zip(lean_s, lean_m)),
                   "only the model leaning": sum(y and not x for x, y in zip(lean_s, lean_m)),
                   "neither leaning": sum(not x and not y for x, y in zip(lean_s, lean_m))}

    s, m = out["author -> second coder"]["down"]["value"], out["author -> model"]["down"]["value"]
    s2, m2 = (out["author -> second coder"]["down_same_side"]["value"],
              out["author -> model"]["down_same_side"]["value"])
    rule = {"s": s, "m": m, "m / 2": m / 2, "m - 0.15": m - 0.15, "framing": framing(s, m),
            "same-side measure": {"s": s2, "m": m2, "framing": framing(s2, m2)}}

    return {"design_sha256": sha(HERE / "design.md"), "script_sha256": sha(Path(__file__)),
            "code_commit": git_head(CODE), "analysis_version": "v4", "python": platform.python_version(),
            "numpy": np.__version__, "run_id": RUN_ID, "second_sha256": digest, "documents": len(D),
            "replicates": config.BOOTSTRAP_REPLICATES, "seed": config.SEED_BOOTSTRAP,
            "computed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "check1": check1, "check2": check2, "results": out, "differences, model - second coder": diffs,
            "same claims": same_claims, "rule": rule}


def pct(x) -> str:
    return "–" if x is None else f"{100 * x:.1f}%"


def pts(x) -> str:
    return "–" if x is None else f"{100 * x:+.1f}"


def markdown(r: dict) -> str:
    lines = ["# Post-hoc grading count: results", "",
             f"Design: design.md (SHA-256 `{r['design_sha256'][:12]}…`). "
             f"Script: grading.py (`{r['script_sha256'][:12]}…`). Code: analysis {r['analysis_version']}, commit "
             f"`{r['code_commit'][:10]}`. Python {r['python']}, numpy {r['numpy']}. Computed {r['computed_utc']}. "
             "Post hoc.", "",
             "## Checks", "",
             f"- Section 8.2 on all {r['check1']['documents']} gold documents: {r['check1']['pairs']} pairs, "
             f"{r['check1']['same label']} with the same label; {r['check1']['read as leaning']} of "
             f"{r['check1']['supporting pairs']} supporting pairs read as leaning, {r['check1']['kept supporting']} "
             f"kept supporting; {r['check1']['leaning read as supporting']} of {r['check1']['leaning pairs']} leaning "
             "pairs read as supporting. Passed.",
             "- Direction agreement on the 40 documents matches `three_way.json`: "
             + "; ".join(f"{k} {v['recomputed']:.4f}" for k, v in r["check2"].items()) + ". Passed.", "",
             f"## Results on the {r['documents']} double-coded documents", "",
             "| Reference → compared | Supporting pairs | Read as leaning | Share (95% interval) | "
             "Same-side share | Leaning pairs read as supporting |",
             "|---|---|---|---|---|---|"]
    for name, x in r["results"].items():
        d, d2, u = x["down"], x["down_same_side"], x["up"]
        lines.append(f"| {name} | {d['n']} | {d['k']} | {pct(d['value'])} ({pct(d['low'])} to {pct(d['high'])}) | "
                     f"{d2['k']} of {d2['n']} ({pct(d2['value'])}) | {u['k']} of {u['n']} ({pct(u['value'])}) |")
    lines += ["", "How the compared reader labels the reference reader's supporting claims:", "",
              "| Reference → compared | Pairs | Same supporting | Leaning, same side | Neutral | Other side | "
              "no_direction |", "|---|---|---|---|---|---|---|"]
    for name, x in r["results"].items():
        b = x["breakdown"]
        lines.append(f"| {name} | {b['pairs']} | {b['same supporting']} | {b['leaning, same side']} | "
                     f"{b['neutral']} | {b['other side']} | {b['no_direction']} |")
    dd = r["differences, model - second coder"]
    sc = r["same claims"]
    ru = r["rule"]
    lines += ["", "Model minus second coder, in percentage points (95% interval, paired document bootstrap): "
              f"{pts(dd['down']['value'])} ({pts(dd['down']['low'])} to {pts(dd['down']['high'])}); "
              f"same-side measure {pts(dd['down_same_side']['value'])} "
              f"({pts(dd['down_same_side']['low'])} to {pts(dd['down_same_side']['high'])}).", "",
              f"Same claims: {sc['claims']} of the author's supporting claims were matched by both the second "
              f"coder and the model. The second coder reads {sc['second coder leaning']} of them as leaning, the "
              f"model {sc['model leaning']} (both {sc['both leaning']}, only the second coder "
              f"{sc['only the second coder leaning']}, only the model {sc['only the model leaning']}, neither "
              f"{sc['neither leaning']}).", "",
              "## The 04.12 rule", "",
              f"s = {pct(ru['s'])}, m = {pct(ru['m'])}; m / 2 = {pct(ru['m / 2'])}, m − 0.15 = {pct(ru['m - 0.15'])}. "
              f"Framing: **{ru['framing']}**. Same-side measure: s = {pct(ru['same-side measure']['s'])}, "
              f"m = {pct(ru['same-side measure']['m'])}, framing {ru['same-side measure']['framing']}.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    try:
        result = main()
    except Stop as e:
        print(f"STOPPED: {e}")
        sys.exit(1)
    (HERE / "results.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "results.md").write_text(markdown(result), encoding="utf-8")
    print(markdown(result))
