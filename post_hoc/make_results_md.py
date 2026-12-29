"""Writes results.md from results.json (same folder). Counts and acceptabilities only."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
r = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
T = ("miss", "extra", "criterion", "side", "grade", "attribution")
NAMES = {"miss": "Missed claims", "extra": "Model-only claims", "criterion": "Criterion errors",
         "side": "Side errors", "grade": "Grade errors", "attribution": "Attribution errors"}
L = ["# B1–B3 results (05.12)", "",
     f"Design: design.md (SHA-256 {r['design_sha256'][:12]}…), written before the run. Script b1_b3.py "
     f"(SHA-256 {r['script_sha256'][:12]}…), analysis code at commit {r['artefacts_commit'][:10]}, "
     f"Python {r['python']}, numpy {r['numpy']}, {r['draws_n']} draws. Post hoc: not registered before the results.", "",
     "The hashes are of the versions that produced these results. design.md and b1_b3.py were later edited in "
     "wording, comments and docstrings only.", "",
     "analysis/ and collection/registry/ are unchanged since e718e38, the commit of the frozen v3 results (git diff). "
     "The leaning-value-drawn rule was also checked against variants.json at the gold-standard meetings (deviation 0.0).", "",
     "## Verification", ""]
for k, v in r["verification"].items():
    L.append(f"- {k}: {v}")
b = r["B1"]; s = b["summary"]; pm = b["per_meeting"]
L += ["", "## B1. Shapley decomposition at the eight gold-standard meetings (all ten documents)", "",
      "Acceptability of the decision taken; difference = rung 3 − rung 2. Each type's Shapley value is its average "
      "effect over all orders of swapping in the six types; the six sum to the difference.", "",
      "| Meeting | Decision | Rung 2 | Rung 3 | Difference | " + " | ".join(NAMES[t] for t in T) + " |",
      "|---|---|---|---|---|" + "---|" * len(T)]
for m in sorted(pm):
    x = pm[m]
    L.append(f"| {m} | {x['decision']} | {x['rung2']:.3f} | {x['rung3']:.3f} | {x['difference']:+.3f} | "
             + " | ".join(f"{x['shapley'][t]:+.3f}" for t in T) + " |")
for g, lab in (("moves", "Mean, five moves"), ("holds", "Mean, three holds"), ("all", "Mean, all eight")):
    L.append(f"| {lab} | | | | {s['mean_difference'][g]:+.3f} | " + " | ".join(f"{s['shapley_mean'][g][t]:+.3f}" for t in T) + " |")
L.append(f"| Mean absolute difference, by type | | | | {s['mean_difference']['absolute']:.3f} | "
         + " | ".join(f"{s['absolute_share'][t]:+.3f} ({100 * s['absolute_share'][t] / s['mean_difference']['absolute']:.0f}%)" for t in T) + " |")
no_dev = [m for m in pm if m != "2023-09-14"]
abs7 = sum(abs(pm[m]["difference"]) for m in no_dev) / len(no_dev)
L.append(f"| Same, without 14 Sep 2023 | | | | {abs7:.3f} | "
         + " | ".join(f"{100 * sum((1 if pm[m]['difference'] > 0 else -1) * pm[m]['shapley'][t] for m in no_dev) / len(no_dev) / abs7:.0f}%" for t in T) + " |")
L += ["", "Groups: " + "; ".join(f"{g}: {x['absolute_share']:.3f} of the mean absolute difference, {x['moves']:+.3f} at the moves"
                                  for g, x in s["groups"].items()), "",
      "Each type alone (added to the gold standard) and all but each type (removed from rung 3): meetings with the same "
      "modal decision as rung 2, and the mean absolute difference from rung 2.", "",
      "| Type | Alone: same modal | Alone: mean abs. diff. | All but: same modal | All but: mean abs. diff. |", "|---|---|---|---|---|"]
for t in T:
    a, o = s["alone"][t], s["all_but"][t]
    L.append(f"| {NAMES[t]} | {a['same_modal_as_rung2']} of 8 | {a['mean_abs_from_rung2']:.3f} | {o['same_modal_as_rung2']} of 8 | {o['mean_abs_from_rung2']:.3f} |")
L += ["", "Modal decisions where a single type decides:", ""]
for m in sorted(pm):
    x = pm[m]
    alone = [t for t in T if x["alone"][t]["modal"] != x["modal_rung2"]]
    allbut = [t for t in T if x["all_but"][t]["modal"] != x["modal_rung3"]]
    if alone or allbut:
        L.append(f"- {m} (rung 2 {x['modal_rung2']}, rung 3 {x['modal_rung3']}): alone changes rung 2 → "
                 + (", ".join(f"{NAMES[t].lower()} ({x['alone'][t]['modal']}, {x['alone'][t]['realised']:.3f})" for t in alone) or "none")
                 + "; removed from rung 3 → "
                 + (", ".join(f"{NAMES[t].lower()} ({x['all_but'][t]['modal']}, {x['all_but'][t]['realised']:.3f})" for t in allbut) or "none"))
bb = r["B1b"]
L += ["", "## B1b. The same on the documents before the survey deadline", ""]
for m in sorted(bb["per_meeting"]):
    x = bb["per_meeting"][m]
    L.append(f"- {m} ({bb['documents'][m]} documents; {x['decision']}): rung 2 {x['rung2']:.3f} ({x['modal_rung2']}), rung 3 {x['rung3']:.3f} "
             f"({x['modal_rung3']}), difference {x['difference']:+.3f}: " + ", ".join(f"{t} {x['shapley'][t]:+.3f}" for t in T)
             + ". Alone: " + ", ".join(f"{t} {x['alone'][t]['modal']} {x['alone'][t]['realised']:.3f}" for t in T)
             + ". All but: " + ", ".join(f"{t} {x['all_but'][t]['modal']} {x['all_but'][t]['realised']:.3f}" for t in T) + ".")
for arm in ("model", "gold"):
    b2 = r["B2"][arm]; sm = b2["summary"]
    L += ["", f"## B2. Value of a leaning claim, {arm} arm, documents before the survey deadline", "",
          "| Specification | Moves: SMA outcome given | Holds: hold kept | Brier, moves | Brier, holds | Brier, all |", "|---|---|---|---|---|---|"]
    for name in ("main", "leaning_full", "leaning_sampled"):
        L.append(f"| {name} | {sm['move'][name]['gives_sma_modal']} of {sm['move']['meetings']} | {sm['hold'][name]['gives_sma_modal']} of {sm['hold']['meetings']} | "
                 f"{sm['move'][name]['mean_brier']:.3f} | {sm['hold'][name]['mean_brier']:.3f} | {sm['all'][name]['mean_brier']:.3f} |")
    L.append(f"| SMA | | | | | {sm['sma_mean_brier']:.3f} |")
    if "claims_at_moves" in sm:
        L += ["", "Claims at the move meetings: " + ", ".join(f"{k} {v}" for k, v in sm["claims_at_moves"].items())]
    L += ["", "| Meeting | Decision | Documents | Main | Leaning full | Leaning drawn | Move-side claims (supporting / leaning) |", "|---|---|---|---|---|---|---|"]
    for m, x in sorted(b2["rows"].items()):
        cl = x.get("claims")
        L.append(f"| {m} | {x['decision']} | {x['documents']} | {x['main']['modal']} {x['main']['realised']:.3f} | "
                 f"{x['leaning_full']['modal']} {x['leaning_full']['realised']:.3f} | {x['leaning_sampled']['modal']} {x['leaning_sampled']['realised']:.3f} | "
                 + (f"{cl['supporting_move']} / {cl['leaning_move']}" if cl else "–") + " |")
L += ["", "## B3. Gold cut_supporting claims at the 2024 cuts and what the model did with them", ""]
for m, x in r["B3"].items():
    for name, y in x.items():
        L.append(f"- {m}, {name} ({y['documents']} documents): {y['gold_cut_supporting']} claims → "
                 + ", ".join(f"{k} {v}" for k, v in sorted(y["flows"].items()))
                 + f"; totals cut_supporting / leaning_cut: gold {y['gold_totals']['cut_supporting']} / {y['gold_totals']['leaning_cut']}, "
                   f"model {y['model_totals']['cut_supporting']} / {y['model_totals']['leaning_cut']}.")
(HERE / "results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
