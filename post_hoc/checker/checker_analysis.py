#!/usr/bin/env python3
"""The checker arm's analysis (design.md). Read-only; writes results.json
and results.md to OUT_DIR, counts and scores only.

usage: python3 checker_analysis.py ARTEFACTS DATA OUT_DIR [--verify-only]

--verify-only runs checks 1-5 and writes nothing.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime
from itertools import combinations
from pathlib import Path

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(ARGS) != 3:
    sys.exit(__doc__)
A, ROOT, OUT = (Path(p).expanduser().resolve() for p in ARGS)
VERIFY_ONLY = "--verify-only" in sys.argv[1:]
HERE = Path(__file__).resolve().parent
V3 = ROOT / "analysis" / "v3"
MAIN, RERUN = "main-20261124T223051Z", "rerun-20261210T153136Z"
sys.path[:0] = [str(A), str(A / "collection"), str(A / "news_retrieval"), str(HERE)]

import numpy as np  # noqa: E402

import checker as ck  # noqa: E402
from analysis import adjudication, alpha, docsets, evidence, freeze, match, rq1, rq2, variants  # noqa: E402
from analysis import decision as dm  # noqa: E402
from analysis import draws as draws_mod  # noqa: E402
from analysis import meetings as meetings_mod  # noqa: E402
from claims import gold as gold_mod  # noqa: E402
from registry.store import Registry  # noqa: E402

ck.bind(A)
ALT = dm.ALTERNATIVES
TYPES = ("miss", "extra", "criterion", "side", "grade", "attribution")
SIDE = {"hike_supporting": "hike", "leaning_hike": "hike", "leaning_cut": "cut", "cut_supporting": "cut"}
SUPPORT = {"cut_supporting": "leaning_cut", "hike_supporting": "leaning_hike"}
LEANING = {v: k for k, v in SUPPORT.items()}
TOL = 1e-12
TABLE_11 = {"miss": 214, "extra": 141, "criterion": 57, "side": 59, "grade": 51, "attribution": 55}
SECTION_8_2 = {"six labels": (0.58, 0.50, 0.65), "sides": (0.75, 0.68, 0.80), "graded": (0.86, 0.81, 0.89),
               "attribution": (0.79, 0.71, 0.87)}            # value, 95% interval
REVIEW = {adjudication.MODEL_DEPARTS: 464, adjudication.GOLD_DEPARTS: 95, adjudication.BOTH_DEPART: 14,
          adjudication.BOTH_DEFENSIBLE: 4}
ALPHAS = ("six labels", "sides", "graded", "attribution")


class Stop(Exception):
    pass


def require(ok: bool, what: str) -> None:
    if not ok:
        raise Stop(what)


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mean(xs) -> float:
    xs = list(xs)
    return float(sum(xs) / len(xs)) if xs else float("nan")


def maxdiff(a, b) -> float:
    return max(abs(a[k] - b[k]) for k in ALT)


def side(label: str) -> str:
    return SIDE.get(label, label)


def dir_kind(g, c):
    """Table 11: side error, or grade error if only the strength differs."""
    if g.direction == c.direction:
        return None
    return "side" if side(g.direction) != side(c.direction) else "grade"


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(A), *args], capture_output=True, text=True, check=True).stdout.strip()


# --- inputs ----------------------------------------------------------------------------------

def load_inputs() -> dict:
    log = [json.loads(x) for x in (ROOT / "registry" / "registry_log.jsonl").read_text(encoding="utf-8").splitlines()
           if x.strip()]
    try:
        fz = freeze.require(log)
    except freeze.Refused as e:
        raise Stop(str(e)) from None
    gold_freeze = [e for e in log if e.get("action") == "gold_freeze"][-1]
    require(sha(ROOT / gold_mod.CLAIMS_OUT) == gold_freeze["files_sha256"]["claims_gold.csv"],
            "the gold claims differ from the frozen SHA-256")
    D = draws_mod.generate()
    require(draws_mod.content_hashes(D) == fz["draws_content_sha256"], "the regenerated draws differ from those frozen")
    reg = Registry.load(ROOT)
    meetings = meetings_mod.load(ROOT, probe=True)
    sets = docsets.build(reg, meetings)
    gold_docs = docsets.documents(sets, "gold")
    main_docs = docsets.documents(sets, "main")
    gold_meetings = sorted(set(gold_docs.values()))
    require({d for d, m in main_docs.items() if m in gold_meetings} == set(gold_docs),
            "the main run's documents at the gold meetings are not the gold documents")
    return {"log": log, "analysis_freeze": fz, "D": D, "meetings": meetings, "gold_docs": gold_docs,
            "docs": sorted(gold_docs), "gold_meetings": gold_meetings,
            "realised": {m.meeting_id: m.decision for m in meetings},
            "gold": evidence.load("gold", ROOT / gold_mod.CLAIMS_OUT, ROOT / gold_mod.EXCLUSIONS_OUT,
                                  documents=set(gold_docs))}


def run_evidence(run_id: str, gold_docs) -> tuple[dict, evidence.Evidence]:
    folder = ROOT / "runs" / run_id
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    require(bool(m.get("ended_utc")), f"{run_id} has not ended")
    return m, evidence.load(run_id, folder / "claims.csv", folder / "exclusions.csv", documents=set(gold_docs))


def checker_run() -> dict | None:
    found = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "runs").glob("*/manifest.json"))]
    found = [m for m in found if m.get("run_type") == ck.RUN_TYPE]
    if not found:
        return None
    require(len(found) == 1, f"{len(found)} checker runs: the design has one")
    require(bool(found[0].get("ended_utc")), f"{found[0]['run_id']} has not ended")
    return found[0]


# --- scores --------------------------------------------------------------------------------

def by_meeting(claims, gold_docs, meetings) -> dict[str, list]:
    out = {m: [] for m in meetings}
    for c in claims:
        out[gold_docs[c.document_id]].append(c)
    return out


def table11(mt: match.Matching) -> dict[str, int]:
    t = Counter(miss=len(mt.misses), extra=len(mt.compared_only), criterion=len(mt.criterion_errors))
    for g, c in mt.pairs:
        k = dir_kind(g, c)
        if k:
            t[k] += 1
        t["attribution"] += g.attribution_type != c.attribution_type
    return {k: t[k] for k in TYPES}


def grading(mt: match.Matching) -> dict[str, int]:
    dp = [(a, b) for a, b in mt.pairs if a.criterion != "other"]
    sup = [(a, b) for a, b in dp if a.direction in SUPPORT]
    lean = [(a, b) for a, b in dp if a.direction in LEANING]
    return {"supporting_pairs": len(sup), "supporting_read_as_leaning": sum(b.direction == SUPPORT[a.direction]
                                                                            for a, b in sup),
            "leaning_pairs": len(lean), "leaning_read_as_supporting": sum(b.direction == LEANING[a.direction]
                                                                          for a, b in lean)}


def measures(mt: match.Matching, docs, criteria) -> dict[str, alpha.Measure]:
    pm = alpha.pair_measures(mt.pairs, docs)
    dp = [(a, b) for a, b in mt.pairs if a.criterion != "other"]
    sides = alpha.Measure(alpha._pairs_by_doc(dp, docs, rq1.SIDES, lambda c: rq1.side(c.direction)),
                          lambda o: alpha.from_coincidence(o, alpha.NOMINAL), True)
    prf = alpha.prf_measures(mt, docs, criteria)
    return {"six labels": pm["direction_alpha_nominal"], "sides": sides, "graded": pm["direction_alpha_ordinal"],
            "attribution": pm["attribution_alpha"], "f1": prf["f1"], "precision": prf["precision"],
            "recall": prf["recall"]}


def est(e: alpha.Estimate) -> dict:
    return {"value": e.value, "low": e.low, "high": e.high, "undefined": e.undefined,
            **({"below_0.667": e.below, "verdict": e.verdict} if e.below is not None else {})}


def score_arm(name: str, ev, inp: dict, criteria, counts) -> tuple[dict, rq1.Result, dict]:
    res = rq1.score(inp["gold"], ev, criteria)
    ms = measures(res.matching, inp["docs"], criteria)
    m = res.micro
    row = {"arm": name, "claims": len(ev.claims), "tp": m.tp, "fp": m.fp, "fn": m.fn,
           "precision": m.precision, "recall": m.recall, "f1": m.f1,
           "wilson": {k: list(v) if v else None for k, v in m.intervals().items()},
           "macro_f1": res.macro_f1, "direction_agreement": res.direction_agreement,
           "side_agreement": res.side_agreement, "attribution_agreement": res.attribution_agreement,
           "alpha": {k: est(alpha.estimate(ms[k], inp["docs"], counts)) for k in ALPHAS},
           "grading": grading(res.matching), "table11": table11(res.matching),
           "typology_reported_criteria": dict(res.typology), "pairs": len(res.matching.pairs)}
    return row, res, ms


# --- decomposition by type of discrepancy (as B1) ------------------------------------------------

SUBSETS = [frozenset(s) for r in range(len(TYPES) + 1) for s in combinations(TYPES, r)]
EMPTY, FULL = frozenset(), frozenset(TYPES)
WEIGHT = {s: math.factorial(s) * math.factorial(len(TYPES) - s - 1) / math.factorial(len(TYPES))
          for s in range(len(TYPES))}


def hybrid(res: match.Matching, S) -> list:
    out = []
    for g, c in res.pairs:
        h = g
        k = dir_kind(g, c)
        if k is not None and k in S:
            h = replace(h, direction=c.direction, direction_value=c.direction_value, tree_path=c.tree_path)
        if g.attribution_type != c.attribution_type and "attribution" in S:
            h = replace(h, attribution_type=c.attribution_type)
        out.append(h)
    out.extend(c if "criterion" in S else g for g, c in res.criterion_errors)
    if "miss" not in S:
        out.extend(res.misses)
    if "extra" in S:
        out.extend(res.compared_only)
    return out


def decompose(cps: dict, base: dict, full: dict, realised: dict, D, label: str) -> dict:
    acc = {(S, m): dm.acceptability(hybrid(res, S), D) for m, res in cps.items() for S in SUBSETS}
    d0 = max(maxdiff(acc[(EMPTY, m)], base[m]) for m in cps)
    d1 = max(maxdiff(acc[(FULL, m)], full[m]) for m in cps)
    require(d0 <= TOL and d1 <= TOL, f"{label}: the hybrids do not reproduce the rungs ({d0}, {d1})")

    def f(S, m):
        return acc[(S, m)][realised[m]]

    per = {}
    for m in cps:
        phi = {t: sum(WEIGHT[len(S)] * (f(S | {t}, m) - f(S, m)) for S in SUBSETS if t not in S) for t in TYPES}
        require(abs(sum(phi.values()) - (f(FULL, m) - f(EMPTY, m))) < 1e-9, f"{label}: efficiency at {m}")
        per[m] = {"decision": realised[m], "difference": f(FULL, m) - f(EMPTY, m), "shapley": phi}
    ms = sorted(per)
    sign = {m: float(np.sign(per[m]["difference"])) for m in ms}
    moves = [m for m in ms if per[m]["decision"] != "hold"]
    holds = [m for m in ms if per[m]["decision"] == "hold"]
    return {"per_meeting": per,
            "mean_absolute_difference": mean(abs(per[m]["difference"]) for m in ms),
            "absolute_share": {t: mean(sign[m] * per[m]["shapley"][t] for m in ms) for t in TYPES},
            "shapley_mean": {g: {t: mean(per[m]["shapley"][t] for m in grp) for t in TYPES}
                             for g, grp in (("all", ms), ("moves", moves), ("holds", holds))}}


# --- the checker's actions and the blind review ---------------------------------------------------

def roles(mt: match.Matching) -> dict[str, str]:
    out = {}
    for g, c in mt.pairs:
        agree = g.direction == c.direction and g.attribution_type == c.attribution_type
        out[c.claim_id] = "pair, full agreement" if agree else "pair, discrepancy"
    for _, c in mt.criterion_errors:
        out[c.claim_id] = "criterion error"
    for c in mt.compared_only:
        out[c.claim_id] = "model-only"
    return out


ROLES = ("pair, full agreement", "pair, discrepancy", "criterion error", "model-only")
FIELDS = ("criterion", "side", "grade", "attribution", "forced branch")


def changes(row: dict) -> list[str]:
    out = []
    if row["criterion_before"] != row["criterion_after"]:
        out.append("criterion")
    if row["direction_before"] != row["direction_after"]:
        out.append("side" if side(row["direction_before"]) != side(row["direction_after"]) else "grade")
    if row["attribution_type_before"] != row["attribution_type_after"]:
        out.append("attribution")
    if row["forced_branch_before"] != row["forced_branch_after"]:
        out.append("forced branch")
    return out


def actions(checks: list[dict], role: dict[str, str]) -> dict:
    out = {"outcomes": Counter(), "by_role": {r: Counter() for r in ROLES}, "changed_fields": Counter(),
           "changed_fields_by_role": {r: Counter() for r in ROLES}, "drop_grounds": Counter(),
           "drop_grounds_by_role": {r: Counter() for r in ROLES}}
    for row in checks:
        r = role[row["claim_id"]]
        out["outcomes"][row["outcome"]] += 1
        out["by_role"][r][row["outcome"]] += 1
        if row["outcome"] == "kept, changed":
            for f in changes(row):
                out["changed_fields"][f] += 1
                out["changed_fields_by_role"][r][f] += 1
        if row["outcome"] == "dropped":
            out["drop_grounds"][row["drop_reason"]] += 1
            out["drop_grounds_by_role"][r][row["drop_reason"]] += 1
    return json.loads(json.dumps(out))


def action(kind: str, g, b, after) -> str:
    if after is None:
        return "dropped"
    if kind == "model_only":
        same = (after.criterion, after.direction, after.attribution_type) == (b.criterion, b.direction,
                                                                             b.attribution_type)
        return "kept unchanged" if same else "kept, relabelled"
    if kind == "criterion_error":
        field = "criterion"
    else:
        if after.criterion != b.criterion:
            return "moved elsewhere"
        field = "direction" if kind == "direction_error" else "attribution_type"
    new, old, ref = getattr(after, field), getattr(b, field), getattr(g, field)
    if new == old:
        return "unchanged"
    return "to the gold value" if new == ref else "moved elsewhere"


def verdict(kind: str, category: str, act: str) -> str:
    if category == adjudication.MODEL_DEPARTS and (act == "to the gold value"
                                                   or (kind == "model_only" and act == "dropped")):
        return "fix"
    if category == adjudication.GOLD_DEPARTS and (act == "dropped" or (kind != "model_only" and act in (
            "to the gold value", "moved elsewhere"))):
        return "break"
    return ""


def review(inp: dict, model, criteria) -> tuple[list[dict], list[str]]:
    sheet = adjudication.read_sheet(ROOT / adjudication.SHEET)
    key = adjudication.read_key(ROOT / adjudication.KEY)
    errors = adjudication.validate(sheet, key)
    require(not errors, f"the review sheet fails its check ({len(errors)} errors)")
    cats = [adjudication.category(s["decision"], k["a_arm"]) for s, k in zip(sheet, key)]
    require(Counter(cats) == Counter(REVIEW), f"the review does not give 464, 95, 14 and 4: {dict(Counter(cats))}")
    gold = inp["gold"]
    for k in key:
        g = gold.claims[int(k["gold_index"])] if k["gold_index"] != "" else None
        b = model.claims[int(k["model_index"])] if k["model_index"] != "" else None
        require((g or b) is not None and all(c.document_id == k["document_id"] for c in (g, b) if c)
                and (g or b).criterion == k["criterion"], f"review row {k['row']}: the key does not fit the claims")
    return key, cats


def fixes_and_breaks(inp: dict, model, key, cats, after_by_id: dict, mt3: match.Matching) -> dict:
    gold = inp["gold"]
    table = {t: {c: Counter() for c in adjudication.CATEGORIES} for t in adjudication.TYPES}
    totals = Counter()
    for k, cat in zip(key, cats):
        t = k["type"]
        if t == "miss":
            table[t][cat]["out of reach"] += 1
            totals[f"misses, {cat}"] += 1
            continue
        g = gold.claims[int(k["gold_index"])] if k["gold_index"] != "" else None
        b = model.claims[int(k["model_index"])]
        act = action(t, g, b, after_by_id.get(b.claim_id))
        table[t][cat][act] += 1
        v = verdict(t, cat, act)
        if v:
            totals[v] += 1
            totals[f"{v}, {t}"] += 1
    agreements = [(g, c) for g, c in mt3.pairs if g.direction == c.direction
                  and g.attribution_type == c.attribution_type]
    broken = 0
    for g, c in agreements:
        a = after_by_id.get(c.claim_id)
        broken += a is None or (a.criterion, a.direction, a.attribution_type) != (c.criterion, c.direction,
                                                                                c.attribution_type)
    reviewed = Counter(cats)
    return {"by_type": json.loads(json.dumps(table)), "fixes": totals["fix"], "breaks": totals["break"],
            "detail": dict(totals), "model_departs": reviewed[adjudication.MODEL_DEPARTS],
            "gold_departs": reviewed[adjudication.GOLD_DEPARTS],
            "agreements": len(agreements), "agreements_broken": broken}


# --- decisions -----------------------------------------------------------------------------

def decision_level(inp: dict, r2: dict, arms: dict[str, dict]) -> dict:
    realised = inp["realised"]
    ms = inp["gold_meetings"]
    moves = [m for m in ms if realised[m] != "hold"]
    holds = [m for m in ms if realised[m] == "hold"]
    rows = {m: {"realised": realised[m], "modal": {"2": variants.modal(r2[m].acceptability)},
                "acceptability": {"2": r2[m].acceptability[realised[m]]}} for m in ms}
    summaries = {}
    for name, r in arms.items():
        for m in ms:
            rows[m]["modal"][name] = variants.modal(r[m].acceptability)
            rows[m]["acceptability"][name] = r[m].acceptability[realised[m]]
        s = rq2.summary(inp["meetings"], r2, r)
        diff = {m: r[m].acceptability[realised[m]] - r2[m].acceptability[realised[m]] for m in ms}
        summaries[name] = {"small_gap": s["all"]["small_gap"],
                           "without_2023-09-14": s["without_2023-09-14"]["small_gap"],
                           "mean_signed": {"moves": mean(diff[m] for m in moves), "holds": mean(diff[m] for m in holds)},
                           "mean_absolute": {"moves": mean(abs(diff[m]) for m in moves),
                                             "holds": mean(abs(diff[m]) for m in holds)}}
    return {"meetings": rows, "summaries": summaries, "moves": moves, "holds": holds}


# --- main ----------------------------------------------------------------------------------

def main() -> int:
    inp = load_inputs()
    D, realised, GOLD = inp["D"], inp["realised"], inp["gold_meetings"]
    gold = inp["gold"]
    checks: dict = {}
    result = {"design_sha256": sha(HERE / "design.md"), "script_sha256": sha(Path(__file__)),
              "artefacts_commit": git("rev-parse", "HEAD"), "artefacts_dirty": bool(git("status", "--porcelain")),
              "analysis_freeze": inp["analysis_freeze"]["version"], "python": platform.python_version(),
              "numpy": np.__version__, "main_run": MAIN, "second_run": RERUN, "draws_n": int(D.n)}
    main_m, model = run_evidence(MAIN, inp["gold_docs"])
    criteria = rq1.criterion_set(gold)
    counts = alpha.resamples(inp["docs"])
    G = by_meeting(gold.claims, inp["gold_docs"], GOLD)
    M3 = by_meeting(model.claims, inp["gold_docs"], GOLD)

    # 1. rungs 2 and 3, Table 27
    rq2j = json.loads((V3 / "rq2" / "rq2.json").read_text(encoding="utf-8"))
    r2 = {m: dm.decide(G[m], realised[m], D) for m in GOLD}
    r3 = {m: dm.decide(M3[m], realised[m], D) for m in GOLD}
    checks["1 rung 2, max deviation from rq2.json"] = max(maxdiff(r2[m].acceptability, rq2j["rung2"][m]["acceptability"])
                                                       for m in GOLD)
    checks["1 rung 3, max deviation from rq2.json"] = max(maxdiff(r3[m].acceptability, rq2j["rung3"][m]["acceptability"])
                                                       for m in GOLD)
    checks["1 leading criteria equal"] = all(r2[m].leading == rq2j["rung2"][m]["leading"]
                                             and r3[m].leading == rq2j["rung3"][m]["leading"] for m in GOLD)
    require(checks["1 rung 2, max deviation from rq2.json"] <= TOL and checks["1 rung 3, max deviation from rq2.json"]
            <= TOL and checks["1 leading criteria equal"], "check 1 failed: rung 2 or rung 3")
    comps3 = {m: match.match(G[m], M3[m]) for m in GOLD}
    acc2 = {m: r2[m].acceptability for m in GOLD}
    b1_3 = decompose(comps3, acc2, {m: r3[m].acceptability for m in GOLD}, realised, D, "rung 3")
    b1_file = HERE.parent / "results.json"
    if b1_file.exists():
        b1 = json.loads(b1_file.read_text(encoding="utf-8"))["B1"]["summary"]["absolute_share"]
        checks["1 Table 27, max deviation from B1"] = max(abs(b1[t] - b1_3["absolute_share"][t]) for t in TYPES)
        require(checks["1 Table 27, max deviation from B1"] < 1e-9, "check 1 failed: Table 27")

    # 2. RQ1 scores, Table 11
    rq1j = json.loads((V3 / "rq1" / "rq1.json").read_text(encoding="utf-8"))
    row3, res3, ms3 = score_arm("rung 3", model, inp, criteria, counts)
    got = {"criteria": list(res3.reported), "micro": {"tp": res3.micro.tp, "fp": res3.micro.fp, "fn": res3.micro.fn},
           "macro_f1": res3.macro_f1, "direction_agreement": res3.direction_agreement,
           "side_agreement": res3.side_agreement, "attribution_agreement": res3.attribution_agreement,
           "typology": dict(res3.typology)}
    checks["2 rq1.json fields that differ"] = [k for k, v in got.items() if rq1j[k] != v]
    checks["2 Table 11"] = row3["table11"]
    require(not checks["2 rq1.json fields that differ"] and row3["table11"] == TABLE_11, "check 2 failed")
    require(row3["grading"]["supporting_pairs"] == 68 and row3["grading"]["supporting_read_as_leaning"] == 45,
            "check 2 failed: the grading row is not 45 of 68")

    # 3. α, Section 8.2
    checks["3 alpha (value, low, high)"] = {k: [round(row3["alpha"][k][x], 3) for x in ("value", "low", "high")]
                                            for k in ALPHAS}
    require(all(tuple(round(row3["alpha"][k][x], 2) for x in ("value", "low", "high")) == SECTION_8_2[k]
                for k in ALPHAS), "check 3 failed: α")

    # 4. blind review
    key, cats = review(inp, model, criteria)
    checks["4 review categories"] = dict(Counter(cats))

    # 5. identity
    rows = ck.input_rows(ROOT, inp["docs"])
    ident = []
    for d in inp["docs"]:
        checked = [r for r in rows[d] if ck.verified(r)]
        new, _, n = ck.apply(checked, ck.keep_all(ck.shown(checked))) if checked else ({}, [], Counter())
        require(all(new[r["claim_id"]] == r for r in checked), "check 5 failed: a kept claim changed")
        ident += [new.get(r["claim_id"], r) for r in rows[d]]
    ev_id = evidence.from_rows("identity", ident, documents=set(inp["gold_docs"]))
    require(ev_id.claims == model.claims, "check 5 failed: the claims differ")
    M_id = by_meeting(ev_id.claims, inp["gold_docs"], GOLD)
    checks["5 identity, max deviation from rung 3"] = max(
        maxdiff(dm.decide(M_id[m], realised[m], D).acceptability, r3[m].acceptability) for m in GOLD)
    require(checks["5 identity, max deviation from rung 3"] <= TOL, "check 5 failed: the acceptabilities differ")
    checks["5 claims checked"] = sum(ck.verified(r) for d in inp["docs"] for r in rows[d])

    result["verification"] = checks
    print("verification, checks 1 to 5: passed")
    for k, v in checks.items():
        print(f"  {k}: {v}")
    if VERIFY_ONLY:
        return 0

    # 6. checker run
    cm = checker_run()
    require(cm is not None, "no checker run yet")
    fz = [e for e in inp["log"] if e.get("action") == ck.FREEZE]
    require(bool(fz), f"no {ck.FREEZE} entry")
    fz = fz[-1]
    require(cm["hashes"] == fz["hashes"] and cm["input"] == fz["input"], "check 6 failed: the run's hashes")
    require(fz["hashes"]["analysis_sha256"] == result["script_sha256"]
            and fz["hashes"]["design_sha256"] == result["design_sha256"],
            "check 6 failed: this script or the design changed since the freeze")
    frozen = ck.M.runs.frozen_documents(inp["log"], "rerun")
    require({d["document_id"]: d["coding_text_sha256"] for d in cm["documents"]} == frozen
            and set(frozen) == set(inp["gold_docs"]), "check 6 failed: the run's documents")
    require(cm["input"] == ck.input_hashes(ROOT), f"check 6 failed: the files of {MAIN} changed")
    folder = ROOT / "runs" / cm["run_id"]
    need = [d["document_id"] for d in cm["documents"] if d["claims_checked"]]
    require(all((folder / "calls" / f"{d}.json").exists() for d in need), "check 6 failed: calls missing")
    checks["6 checker run"] = {"run_id": cm["run_id"], "freeze": fz["at_utc"], "calls": len(need)}
    print(f"  6 checker run: {cm['run_id']}, frozen {fz['at_utc']}, {len(need)} calls: passed")

    _, checker_ev = run_evidence(cm["run_id"], inp["gold_docs"])
    _, rerun_ev = run_evidence(RERUN, inp["gold_docs"])
    MC = by_meeting(checker_ev.claims, inp["gold_docs"], GOLD)
    MR = by_meeting(rerun_ev.claims, inp["gold_docs"], GOLD)
    r3c = {m: dm.decide(MC[m], realised[m], D) for m in GOLD}
    r3r = {m: dm.decide(MR[m], realised[m], D) for m in GOLD}

    check_rows = ck.read_csv(folder / "checks.csv")
    role = roles(res3.matching)
    require(set(role) == {r["claim_id"] for r in check_rows} == {c.claim_id for c in model.claims},
            "the checked claims are not rung 3's")
    result["actions"] = actions(check_rows, role)
    result["actions"]["failed_documents"] = cm["failures"]
    result["actions"]["counts"] = cm["counts"]

    row3c, res3c, ms3c = score_arm("rung 3c", checker_ev, inp, criteria, counts)
    row3r, res3r, ms3r = score_arm("second run", rerun_ev, inp, criteria, counts)
    result["claim_level"] = {"rung 3": row3, "rung 3c": row3c, "second run": row3r,
                             "difference, rung 3c - rung 3": {k: est(alpha.difference(ms3c[k], ms3[k], inp["docs"], counts))
                                                              for k in ("f1", *ALPHAS)},
                             "difference, second run - rung 3": {k: est(alpha.difference(ms3r[k], ms3[k], inp["docs"], counts))
                                                                 for k in ("f1", *ALPHAS)}}

    after = {c.claim_id: c for c in checker_ev.claims}
    result["review"] = fixes_and_breaks(inp, model, key, cats, after, res3.matching)

    dl = decision_level(inp, r2, {"3": r3, "3c": r3c, "second run": r3r})
    a = {m: dl["meetings"][m]["acceptability"] for m in GOLD}
    noise = mean(abs(a[m]["3"] - a[m]["second run"]) for m in GOLD)
    dl["noise"] = {"mean_absolute_difference_main_second_run": noise,
                   "same_modal_main_second_run": sum(dl["meetings"][m]["modal"]["3"] == dl["meetings"][m]["modal"]["second run"]
                                                     for m in GOLD)}
    comps3c = {m: match.match(G[m], MC[m]) for m in GOLD}
    dl["decomposition"] = {"rung 3": b1_3, "rung 3c": decompose(comps3c, acc2, {m: r3c[m].acceptability for m in GOLD},
                                                                realised, D, "rung 3c")}
    result["decision_level"] = dl

    s3, s3c = dl["summaries"]["3"]["small_gap"], dl["summaries"]["3c"]["small_gap"]
    g3, g3c = row3["grading"], row3c["grading"]
    share = lambda g: g["supporting_read_as_leaning"] / g["supporting_pairs"] if g["supporting_pairs"] else float("nan")
    result["rules"] = {
        "E1 grading share below 45/68": {"rung 3": share(g3), "rung 3c": share(g3c), "holds": share(g3c) < share(g3)},
        "E2 model-only claims below 141": {"rung 3c": row3c["table11"]["extra"], "holds": row3c["table11"]["extra"] < 141},
        "E3 mean absolute change below 0.283": {"rung 3": s3["mean_abs_difference"], "rung 3c": s3c["mean_abs_difference"],
                                                "holds": s3c["mean_abs_difference"] < s3["mean_abs_difference"]},
        "narrows the gap": {"reduction": s3["mean_abs_difference"] - s3c["mean_abs_difference"], "noise": noise,
                            "same_modal": s3c["same_modal"],
                            "holds": (s3["mean_abs_difference"] - s3c["mean_abs_difference"] > noise
                                      and s3c["same_modal"] >= 6)},
        "small gap (RQ2 rule)": {"same_modal": s3c["same_modal"], "mean_abs_difference": s3c["mean_abs_difference"],
                                 "holds": s3c["small_gap"]}}

    t = cm["tokens"]
    minutes = (datetime.strptime(cm["ended_utc"], "%Y-%m-%dT%H:%M:%SZ")
               - datetime.strptime(cm["started_utc"], "%Y-%m-%dT%H:%M:%SZ")).total_seconds() / 60
    result["cost"] = {"calls": t["calls"], "tokens": t, "minutes": round(minutes, 1),
                      "model_returned": cm["model"]["returned"]}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, indent=1, default=float) + "\n", encoding="utf-8")
    (OUT / "results.md").write_text(markdown(result), encoding="utf-8")
    print(f"written: {OUT / 'results.json'}, {OUT / 'results.md'}")
    return 0


# --- results.md ------------------------------------------------------------------------------

def num(x, d: int = 3) -> str:
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else (f"{x:.{d}f}" if isinstance(x, float) else str(x))


def markdown(r: dict) -> str:
    L = ["# Checker arm (rung 3c): results", "",
         f"Post hoc; design `design.md` ({r['design_sha256'][:12]}), script ({r['script_sha256'][:12]}), "
         f"repository commit {r['artefacts_commit'][:7]}, analysis {r['analysis_freeze']}, checker run "
         f"{r['verification']['6 checker run']['run_id']}. Counts, scores and acceptabilities only.", "",
         "## Verification", ""]
    L += [f"- {k}: {v}" for k, v in r["verification"].items()]
    a = r["actions"]
    L += ["", "## What the checker did", "",
          "| Claim at rung 3 | " + " | ".join(ck.OUTCOMES) + " |", "|---|" + "---:|" * len(ck.OUTCOMES)]
    for role, n in a["by_role"].items():
        L.append(f"| {role} | " + " | ".join(str(n.get(o, 0)) for o in ck.OUTCOMES) + " |")
    L.append("| all | " + " | ".join(str(a["outcomes"].get(o, 0)) for o in ck.OUTCOMES) + " |")
    L += ["", "Changed fields (a claim can change in several): "
          + ", ".join(f"{f} {a['changed_fields'].get(f, 0)}" for f in FIELDS) + ".",
          "Drop grounds: " + (", ".join(f"{k} {v}" for k, v in a["drop_grounds"].items()) or "none") + ".",
          f"Failed documents: {a['failed_documents']['count']}"
          + (f" ({a['failed_documents']['reasons']})" if a['failed_documents']['reasons'] else "") + ".", "",
          "## Claim level, against the gold standard", "",
          "| Arm | Claims | TP | FP | FN | P | R | F1 | Macro F1 | Dir. agr. | Side agr. | Attr. agr. "
          "| α six | α sides | α graded | α attr. | Supporting read as leaning | Leaning read as supporting |",
          "|---|" + "---:|" * 17]
    for name in ("rung 3", "rung 3c", "second run"):
        x = r["claim_level"][name]
        al = x["alpha"]
        L.append(f"| {name} | {x['claims']} | {x['tp']} | {x['fp']} | {x['fn']} | {num(x['precision'])} | "
                 f"{num(x['recall'])} | {num(x['f1'])} | {num(x['macro_f1'])} | {num(x['direction_agreement'])} | "
                 f"{num(x['side_agreement'])} | {num(x['attribution_agreement'])} | "
                 + " | ".join(f"{num(al[k]['value'], 2)} ({num(al[k]['low'], 2)}–{num(al[k]['high'], 2)})"
                              for k in ALPHAS)
                 + f" | {x['grading']['supporting_read_as_leaning']} of {x['grading']['supporting_pairs']} | "
                   f"{x['grading']['leaning_read_as_supporting']} of {x['grading']['leaning_pairs']} |")
    L += ["", "Table 11 typology (all fifteen criteria and other):", "",
          "| Arm | " + " | ".join(TYPES) + " | total |", "|---|" + "---:|" * (len(TYPES) + 1)]
    for name in ("rung 3", "rung 3c", "second run"):
        t = r["claim_level"][name]["table11"]
        L.append(f"| {name} | " + " | ".join(str(t[k]) for k in TYPES) + f" | {sum(t.values())} |")
    L += ["", "Paired differences from rung 3, document bootstrap 95% interval:", ""]
    for name in ("difference, rung 3c - rung 3", "difference, second run - rung 3"):
        d = r["claim_level"][name]
        L.append(f"- {name}: " + "; ".join(f"{k} {num(v['value'])} ({num(v['low'])} to {num(v['high'])})"
                                           for k, v in d.items()))
    rv = r["review"]
    L += ["", "## Blind review", "",
          f"Fixes {rv['fixes']} (of {rv['model_departs']} discrepancies where the model departed); breaks "
          f"{rv['breaks']} (of {rv['gold_departs']} where the gold standard departed). Matched pairs in full "
          f"agreement: {rv['agreements']}, of which the checker dropped or changed {rv['agreements_broken']}.", "",
          "| Type | Review | Checker's action: count |", "|---|---|---|"]
    for t, by_cat in rv["by_type"].items():
        for c, n in by_cat.items():
            if n:
                L.append(f"| {t} | {c} | " + ", ".join(f"{k} {v}" for k, v in sorted(n.items())) + " |")
    dl = r["decision_level"]
    L += ["", "## Decision level", "",
          "| Meeting | Decided | Modal 2 | Modal 3 | Modal 3c | Modal 2nd run | Acc. 2 | Acc. 3 | Acc. 3c | Acc. 2nd run |",
          "|---|---|---|---|---|---|---:|---:|---:|---:|"]
    for m, x in dl["meetings"].items():
        mo, ac = x["modal"], x["acceptability"]
        L.append(f"| {m} | {x['realised']} | {mo['2']} | {mo['3']} | {mo['3c']} | {mo['second run']} | "
                 f"{num(ac['2'])} | {num(ac['3'])} | {num(ac['3c'])} | {num(ac['second run'])} |")
    L += ["", "| Arm against rung 2 | Same modal | Mean abs. change | Mean signed | Moves, signed | Holds, signed | Small gap |",
          "|---|---:|---:|---:|---:|---:|---|"]
    for name, s in dl["summaries"].items():
        g = s["small_gap"]
        L.append(f"| {name} | {g['same_modal']} of {g['meetings']} | {num(g['mean_abs_difference'])} | "
                 f"{num(g['mean_signed_difference'])} | {num(s['mean_signed']['moves'])} | "
                 f"{num(s['mean_signed']['holds'])} | {g['small_gap']} |")
    n = dl["noise"]
    L += ["", f"Run-to-run noise: mean absolute difference between the main run and the second run "
              f"{num(n['mean_absolute_difference_main_second_run'])}; same modal decision at "
              f"{n['same_modal_main_second_run']} of 8.", "",
          "Decomposition of the mean absolute difference by type (shares that sum to it):", "",
          "| Arm | " + " | ".join(TYPES) + " | sum |", "|---|" + "---:|" * (len(TYPES) + 1)]
    for name, x in dl["decomposition"].items():
        s = x["absolute_share"]
        L.append(f"| {name} | " + " | ".join(num(s[t]) for t in TYPES) + f" | {num(sum(s.values()))} |")
    L += ["", "## Expectations and decision rules (fixed before the run)", ""]
    for k, v in r["rules"].items():
        L.append(f"- {k}: " + ", ".join(f"{a} {num(b) if isinstance(b, float) else b}" for a, b in v.items()))
    c = r["cost"]
    L += ["", "## Cost", "",
          f"{c['calls']} calls; tokens {c['tokens']['input']} in ({c['tokens']['cached']} cached), "
          f"{c['tokens']['output']} out; {c['minutes']} minutes; model {', '.join(c['model_returned'])}.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as e:
        print(f"stopped: {e}", file=sys.stderr)
        sys.exit(1)
