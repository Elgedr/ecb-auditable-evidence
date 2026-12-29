#!/usr/bin/env python3
"""B1-B3 post-hoc analyses (design.md). Read-only; writes results.json to
OUT_DIR, counts and acceptabilities only.

usage: python3 b1_b3.py ARTEFACTS_ROOT DATA_ROOT V3_ROOT OUT_DIR
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import sys
from collections import Counter
from dataclasses import replace
from itertools import combinations
from pathlib import Path

A, ROOT, V3, OUT = (Path(p) for p in sys.argv[1:5])
RUN_ID = "main-20261124T223051Z"
sys.path[:0] = [str(A), str(A / "collection"), str(A / "news_retrieval")]

import numpy as np  # noqa: E402

from analysis import decision as dm  # noqa: E402
from analysis import docsets, evidence, match, rungs, variants  # noqa: E402
from analysis import draws as draws_mod  # noqa: E402
from analysis import meetings as meetings_mod  # noqa: E402
from registry.store import Registry  # noqa: E402

ALT = dm.ALTERNATIVES
TYPES = ("miss", "extra", "criterion", "side", "grade", "attribution")
SIDE = {"hike_supporting": "hike", "leaning_hike": "hike", "leaning_cut": "cut", "cut_supporting": "cut"}
TOL = 1e-12
CUTS_2024 = ("2024-09-12", "2024-10-17")


class Stop(Exception):
    pass


def require(ok: bool, what: str) -> None:
    if not ok:
        raise Stop(what)


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def side(label: str) -> str:
    return SIDE.get(label, label)


def maxdiff(a, b) -> float:
    return max(abs(a[k] - b[k]) for k in ALT)


def mean(xs) -> float:
    xs = list(xs)
    return float(sum(xs) / len(xs)) if xs else float("nan")


def restrict(claims, docs):
    return [c for c in claims if c.document_id in docs]


def dir_kind(g, c):
    """Table 11: side error, or grade error if only the strength differs."""
    if g.direction == c.direction:
        return None
    return "side" if side(g.direction) != side(c.direction) else "grade"


# --- inputs ----------------------------------------------------------------------------------

log = [json.loads(x) for x in (ROOT / "registry" / "registry_log.jsonl").read_text(encoding="utf-8").splitlines()
       if x.strip()]
gold_freeze = [e for e in log if e.get("action") == "gold_freeze"][-1]
gold_path = ROOT / "work" / "claims_gold.csv"
require(sha(gold_path) == gold_freeze["files_sha256"]["claims_gold.csv"],
        "the gold claims differ from the frozen SHA-256")
run = ROOT / "runs" / RUN_ID
require(bool(json.loads((run / "manifest.json").read_text(encoding="utf-8")).get("ended_utc")),
        "the main run has not ended")

reg = Registry.load(ROOT)
meetings = meetings_mod.load(ROOT, probe=False)
realised = {m.meeting_id: m.decision for m in meetings}
sets = docsets.build(reg, meetings)
gold_docs = docsets.documents(sets, "gold")
main_docs = docsets.documents(sets, "main")
sub_docs = docsets.documents(sets, "sma_subset")
D = draws_mod.generate()

gold = evidence.load("gold", gold_path, ROOT / "work" / "exclusions_gold.csv", documents=set(gold_docs))
model = evidence.load(RUN_ID, run / "claims.csv", run / "exclusions.csv", documents=set(main_docs))


def by_meeting(ev, docs):
    out = {m: [] for m in sorted(set(docs.values()))}
    for c in ev.claims:
        if c.document_id in docs:
            out[docs[c.document_id]].append(c)
    return out


G = by_meeting(gold, gold_docs)
M = by_meeting(model, main_docs)
GOLD = sorted(G)
rq2 = json.loads((V3 / "rq2" / "rq2.json").read_text(encoding="utf-8"))
var = json.loads((V3 / "variants" / "variants.json").read_text(encoding="utf-8"))
SMA = sorted(var["rq3"])
GOLD_SMA = [m for m in GOLD if m in var["rq3"]]

head = (A / ".git" / "HEAD").read_text().strip()
commit = (A / ".git" / head.split(" ", 1)[1]).read_text().strip() if head.startswith("ref:") else head
result = {"design_sha256": sha(Path(__file__).with_name("design.md")), "script_sha256": sha(Path(__file__)),
          "artefacts_commit": commit, "python": platform.python_version(), "numpy": np.__version__,
          "run_id": RUN_ID, "draws_n": int(D.n)}

# --- verification against the stored results --------------------------------------------------

checks = {}
r2 = {m: dm.decide(G[m], realised[m], D) for m in GOLD}
r3 = {m: dm.decide(M[m], realised[m], D) for m in sorted(M)}
checks["rung 2, 8 meetings, max deviation"] = max(maxdiff(r2[m].acceptability, rq2["rung2"][m]["acceptability"])
                                                  for m in GOLD)
checks["rung 3, 34 meetings, max deviation"] = max(maxdiff(r3[m].acceptability, rq2["rung3"][m]["acceptability"])
                                                   for m in r3)
checks["leading criteria equal"] = (all(r2[m].leading == rq2["rung2"][m]["leading"] for m in GOLD)
                                    and all(r3[m].leading == rq2["rung3"][m]["leading"] for m in r3))
sub3 = {m: dm.decide(restrict(M[m], sub_docs), realised[m], D) for m in SMA}
sub2 = {m: dm.decide(restrict(G[m], sub_docs), realised[m], D) for m in GOLD_SMA}
checks["rung 3 pre-deadline, 24 meetings, max deviation"] = max(
    maxdiff(sub3[m].acceptability, var["rq3"][m]["rung3_subset"]) for m in SMA)
checks["rung 2 pre-deadline, 6 meetings, max deviation"] = max(
    maxdiff(sub2[m].acceptability, var["rq3"][m]["rung2_subset"]) for m in GOLD_SMA)
dev, same = 0.0, True
for arm, ev in (("gold", G), ("model", M)):
    rows = {r["meeting_id"]: r for r in var["checks"][f"leaning_full|{arm}"]["rows"]}
    for m in GOLD:
        d = dm.decide(ev[m], realised[m], D, support_fn=variants.leaning_full_support)
        dev = max(dev, abs(d.acceptability[realised[m]] - rows[m]["realised_variant"]))
        same &= variants.modal(d.acceptability) == rows[m]["modal_variant"]
checks["leaning full, both arms, max deviation"] = dev
checks["leaning full, modal decisions equal"] = same

comps = {m: match.match(G[m], M[m]) for m in GOLD}
tot = Counter()
for m, res in comps.items():
    require(len(res.pairs) + len(res.criterion_errors) + len(res.misses) == len(G[m]), f"gold partition {m}")
    require(len(res.pairs) + len(res.criterion_errors) + len(res.compared_only) == len(M[m]), f"model partition {m}")
    tot["miss"] += len(res.misses)
    tot["extra"] += sum(c.criterion != "other" for c in res.compared_only)
    tot["extra, other"] += sum(c.criterion == "other" for c in res.compared_only)
    tot["criterion"] += len(res.criterion_errors)
    for g, c in res.pairs:
        k = dir_kind(g, c)
        if k:
            tot[k] += 1
        tot["attribution"] += g.attribution_type != c.attribution_type
checks["Table 11 counts"] = dict(tot)
expected = {"miss": 214, "extra": 141, "criterion": 57, "side": 59, "grade": 51, "attribution": 55}
result["verification"] = checks
for k in ("rung 2, 8 meetings, max deviation", "rung 3, 34 meetings, max deviation",
          "rung 3 pre-deadline, 24 meetings, max deviation", "rung 2 pre-deadline, 6 meetings, max deviation",
          "leaning full, both arms, max deviation"):
    require(checks[k] <= TOL, f"verification failed: {k} = {checks[k]}")
require(checks["leading criteria equal"] and checks["leaning full, modal decisions equal"], "verification failed")
# Table 11 counts model claims coded other as model-only
require(all((tot[k] + (tot["extra, other"] if k == "extra" else 0)) == v for k, v in expected.items()),
        f"Table 11 not reproduced: {dict(tot)}")

# --- B1: Shapley decomposition over six discrepancy types --------------------------------------

SUBSETS = [frozenset(s) for r in range(len(TYPES) + 1) for s in combinations(TYPES, r)]
EMPTY, FULL = frozenset(), frozenset(TYPES)
W = {s: math.factorial(s) * math.factorial(len(TYPES) - s - 1) / math.factorial(len(TYPES))
     for s in range(len(TYPES))}


def hybrid(res, S):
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


def decompose(cps, base, full, label):
    acc = {(S, m): dm.acceptability(hybrid(res, S), D) for m, res in cps.items() for S in SUBSETS}
    d0 = max(maxdiff(acc[(EMPTY, m)], base[m]) for m in cps)
    d1 = max(maxdiff(acc[(FULL, m)], full[m]) for m in cps)
    require(d0 <= TOL and d1 <= TOL, f"{label}: the hybrids do not reproduce the rungs ({d0}, {d1})")

    def f(S, m):
        return acc[(S, m)][realised[m]]

    phi = {m: {t: sum(W[len(S)] * (f(S | {t}, m) - f(S, m)) for S in SUBSETS if t not in S) for t in TYPES}
           for m in cps}
    for m in cps:
        require(abs(sum(phi[m].values()) - (f(FULL, m) - f(EMPTY, m))) < 1e-9, f"{label}: efficiency at {m}")
    per = {}
    for m in cps:
        per[m] = {"decision": realised[m], "rung2": f(EMPTY, m), "rung3": f(FULL, m),
                  "difference": f(FULL, m) - f(EMPTY, m), "shapley": phi[m],
                  "modal_rung2": variants.modal(acc[(EMPTY, m)]), "modal_rung3": variants.modal(acc[(FULL, m)]),
                  "alone": {t: {"realised": f(frozenset({t}), m), "modal": variants.modal(acc[(frozenset({t}), m)])}
                            for t in TYPES},
                  "all_but": {t: {"realised": f(FULL - {t}, m), "modal": variants.modal(acc[(FULL - {t}, m)])}
                              for t in TYPES}}
    return acc, per


def summarise(per):
    ms = sorted(per)
    moves = [m for m in ms if per[m]["decision"] != "hold"]
    holds = [m for m in ms if per[m]["decision"] == "hold"]
    sign = {m: float(np.sign(per[m]["difference"])) for m in ms}
    out = {"meetings": len(ms), "moves": len(moves), "holds": len(holds),
           "mean_difference": {"all": mean(per[m]["difference"] for m in ms),
                               "moves": mean(per[m]["difference"] for m in moves),
                               "holds": mean(per[m]["difference"] for m in holds),
                               "absolute": mean(abs(per[m]["difference"]) for m in ms)},
           "shapley_mean": {g: {t: mean(per[m]["shapley"][t] for m in grp) for t in TYPES}
                            for g, grp in (("all", ms), ("moves", moves), ("holds", holds))},
           "absolute_share": {t: mean(sign[m] * per[m]["shapley"][t] for m in ms) for t in TYPES}}
    out["absolute_share_sum"] = sum(out["absolute_share"].values())
    for key in ("alone", "all_but"):
        out[key] = {t: {"same_modal_as_rung2": sum(per[m][key][t]["modal"] == per[m]["modal_rung2"] for m in ms),
                        "mean_abs_from_rung2": mean(abs(per[m][key][t]["realised"] - per[m]["rung2"]) for m in ms),
                        "mean_signed_from_rung2_moves": mean(per[m][key][t]["realised"] - per[m]["rung2"]
                                                             for m in moves)}
                    for t in TYPES}
    groups = {"detection (miss, extra)": ("miss", "extra"),
              "reading (criterion, side, grade, attribution)": ("criterion", "side", "grade", "attribution")}
    out["groups"] = {g: {"absolute_share": sum(out["absolute_share"][t] for t in ts),
                         "moves": sum(out["shapley_mean"]["moves"][t] for t in ts),
                         "holds": sum(out["shapley_mean"]["holds"][t] for t in ts)} for g, ts in groups.items()}
    return out


_, per1 = decompose(comps, {m: rq2["rung2"][m]["acceptability"] for m in GOLD},
                    {m: rq2["rung3"][m]["acceptability"] for m in GOLD}, "B1")
result["B1"] = {"per_meeting": per1, "summary": summarise(per1)}

B1B = [m for m in GOLD_SMA if variants.modal(var["rq3"][m]["sma"]) != "hold"]
comps_b = {m: match.match(restrict(G[m], sub_docs), restrict(M[m], sub_docs)) for m in B1B}
_, per1b = decompose(comps_b, {m: var["rq3"][m]["rung2_subset"] for m in B1B},
                     {m: var["rq3"][m]["rung3_subset"] for m in B1B}, "B1b")
result["B1b"] = {"meetings": B1B, "per_meeting": per1b,
                 "documents": {m: len({d for d, x in sub_docs.items() if x == m}) for m in B1B}}

# --- B2: the value of a leaning claim at the 24 meetings from October 2023 ---------------------

SPECS = {"main": {}, "leaning_full": {"support_fn": variants.leaning_full_support},
         "leaning_sampled": {"leaning": D.leaning}}


def b2_rows(arm_claims, ms):
    rows = {}
    for m in ms:
        cl = restrict(arm_claims[m], sub_docs)
        sma_modal = variants.modal(var["rq3"][m]["sma"])
        row = {"decision": realised[m], "sma_modal": sma_modal, "group": "hold" if sma_modal == "hold" else "move",
               "documents": len({d for d, x in sub_docs.items() if x == m})}
        for name, kw in SPECS.items():
            d = dm.decide(cl, realised[m], D, **kw)
            row[name] = {"modal": variants.modal(d.acceptability), "realised": d.acceptability[realised[m]],
                         "brier": rungs.brier(d.acceptability, realised[m])}
        if sma_modal != "hold":
            mv, other = sma_modal, ("hike" if sma_modal == "cut" else "cut")
            n = Counter(c.direction for c in cl if c.criterion in dm.CRITERIA)
            row["claims"] = {"supporting_move": n[f"{mv}_supporting"], "leaning_move": n[f"leaning_{mv}"],
                             "other_side": n[f"{other}_supporting"] + n[f"leaning_{other}"],
                             "neutral": n["neutral"], "no_direction": n["no_direction"]}
        rows[m] = row
    return rows


def b2_summary(rows):
    out = {}
    for g in ("move", "hold"):
        ms = [m for m in rows if rows[m]["group"] == g]
        out[g] = {"meetings": len(ms), **{name: {
            "gives_sma_modal": sum(rows[m][name]["modal"] == rows[m]["sma_modal"] for m in ms),
            "mean_brier": mean(rows[m][name]["brier"] for m in ms)} for name in SPECS}}
    out["all"] = {name: {"mean_brier": mean(rows[m][name]["brier"] for m in rows)} for name in SPECS}
    out["sma_mean_brier"] = mean(rungs.brier(var["rq3"][m]["sma"], realised[m]) for m in rows)
    moves = [m for m in rows if rows[m]["group"] == "move"]
    if moves and "claims" in rows[moves[0]]:
        out["claims_at_moves"] = {k: sum(rows[m]["claims"][k] for m in moves) for k in rows[moves[0]]["claims"]}
    return out


rows3 = b2_rows(M, SMA)
for m in SMA:
    require(abs(rows3[m]["main"]["realised"] - var["rq3"][m]["rung3_subset"][realised[m]]) <= TOL, f"B2 main {m}")
rows2 = b2_rows(G, GOLD_SMA)
result["B2"] = {"model": {"rows": rows3, "summary": b2_summary(rows3)},
                "gold": {"rows": rows2, "summary": b2_summary(rows2)}}

# --- B3: the cuts of 2024 on the documents before the survey deadline --------------------------

b3 = {}
for m in CUTS_2024:
    b3[m] = {}
    for name, docs in (("all ten documents", {d for d, x in gold_docs.items() if x == m}),
                       ("before the survey deadline", {d for d, x in sub_docs.items() if x == m})):
        g, mo = restrict(G[m], docs), restrict(M[m], docs)
        res = match.match(g, mo)
        paired = {a.claim_id: b for a, b in res.pairs}
        crit = {a.claim_id: b for a, b in res.criterion_errors}
        missed = {a.claim_id for a in res.misses}
        flows = Counter()
        for c in g:
            if c.direction != "cut_supporting":
                continue
            if c.claim_id in paired:
                flows["model " + (paired[c.claim_id].direction or "other")] += 1
            elif c.claim_id in crit:
                flows["criterion error"] += 1
            elif c.claim_id in missed:
                flows["missed"] += 1
        gt, mt = Counter(c.direction for c in g), Counter(c.direction for c in mo)
        b3[m][name] = {"documents": len(docs), "gold_cut_supporting": gt["cut_supporting"], "flows": dict(flows),
                       "gold_totals": {k: gt[k] for k in ("cut_supporting", "leaning_cut")},
                       "model_totals": {k: mt[k] for k in ("cut_supporting", "leaning_cut")}}
full = {m: b3[m]["all ten documents"] for m in CUTS_2024}
require(full["2024-09-12"]["gold_cut_supporting"] == 17 and full["2024-10-17"]["gold_cut_supporting"] == 12,
        "B3: the totals on all ten documents do not reproduce Section 8.5")
require(full["2024-09-12"]["flows"].get("model leaning_cut") == 11 and full["2024-10-17"]["flows"].get("model leaning_cut") == 5
        and full["2024-09-12"]["flows"].get("missed") == 2 and full["2024-10-17"]["flows"].get("missed") == 3,
        "B3: the flows on all ten documents do not reproduce Section 8.5")
result["B3"] = b3

(OUT / "results.json").write_text(json.dumps(result, indent=1, sort_keys=False) + "\n", encoding="utf-8")
print("verification:", json.dumps(checks))
print("written:", OUT / "results.json")
