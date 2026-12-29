"""The tables of the results, as CSV and Markdown (DESIGN.md §2, §7 item 6).

Each builder returns a table with its row labels and its values. Without
results (`report --template`) every value is empty, so the columns were fixed
before any result existed. The tables cover extraction fidelity (RQ1), the
comparison ladder (RQ2), the model-only analyses, the robustness checks and the
leakage checks.
"""

from __future__ import annotations

import csv
import os
from datetime import date
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional, Sequence

from claims import trees as tree_mod
from claims.check import TREES_V11
from claims.sheet import ATTRIBUTIONS, DIRECTIONS, GOLD_REASONS
from claims.trees import CRITERIA

from . import config
from . import decision as dm
from .meetings import WINDOWS, Meeting
from .rq1 import NAMED_PAIRS, SIDES

TEMPLATES = Path("analysis") / "templates"
DAGGER = "†"


@dataclass
class Table:
    key: str
    title: str
    columns: list[str]
    rows: list[list] = field(default_factory=list)
    note: str = ""


# --- formatting ------------------------------------------------------------------------------

def num(x, digits: int = 3) -> str:
    if x is None or x == "":
        return ""
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, int):
        return str(x)
    return f"{x:.{digits}f}"


def ci(x, low, high, digits: int = 3) -> str:
    if x is None:
        return ""
    return f"{num(x, digits)} [{num(low, digits)}, {num(high, digits)}]"


def pair(a, b) -> str:
    return "" if a is None and b is None else f"{a if isinstance(a, str) else num(a)} / {b if isinstance(b, str) else num(b)}"


def _roles() -> dict[str, set[str]]:
    with open(WINDOWS, newline="", encoding="utf-8") as f:
        return {r["meeting_id"]: set(filter(None, r["role"].split(";"))) for r in csv.DictReader(f)}


def meeting_label(m: Meeting, roles: Optional[dict] = None) -> str:
    """As Table 8.2: G gold, † used in development (gold), D development
    meeting (codebook pilot, documents-per-day count), P prompt pilot."""
    roles = roles if roles is not None else _roles()
    r = roles.get(m.meeting_id, set())
    marks = []
    if m.gold:
        marks.append("G")
        if m.development:
            marks.append(DAGGER)
    if r & {"codebook_pilot", "per_day_count"}:
        marks.append("D")
    if "prompt_pilot" in r:
        marks.append("P")
    return " ".join([m.meeting_id, *marks])


def gold_label(m: Meeting) -> str:
    return f"{m.meeting_id} {DAGGER}" if m.development else m.meeting_id


def decision_label(m: Meeting) -> str:
    """As the §8.3 tables: Hike (+75), Hold, Cut (−25)."""
    if m.decision == "hold":
        return "Hold"
    sign = "+" if m.size_bp > 0 else "−"
    return f"{m.decision.capitalize()} ({sign}{abs(m.size_bp)})"


# --- Table 8.2, last column ------------------------------------------------------------------

def selected_with_claim(meetings: Sequence[Meeting], counts: Optional[Mapping[str, int]] = None) -> Table:
    roles = _roles()
    t = Table("8.2_selected_with_claim", "Table 8.2, last column: selected documents with ≥ 1 claim",
              ["Meeting", "Selected documents with ≥ 1 claim"])
    for m in meetings:
        t.rows.append([meeting_label(m, roles), num(counts.get(m.meeting_id)) if counts else ""])
    t.rows.append(["Total", num(sum(counts.values())) if counts else ""])
    return t


# --- §8.2 ------------------------------------------------------------------------------------

def prf(result=None) -> Table:
    t = Table("8.2_prf", "RQ1: precision, recall and F1 per criterion",
              ["Criterion", "Gold claims", "Model claims", "TP", "FP", "FN", "Precision [95% CI]",
               "Recall [95% CI]", "F1 [95% CI]", "Reported (n ≥ 20)"],
              note="Wilson 95% intervals; F1 at n = TP + ½(FP + FN) (D4). A criterion with fewer than 20 "
                   "gold claims gets its counts only. `other` is counted apart. Overall: micro-F1 over the "
                   "reported criteria (headline), macro-F1 beside it (D3).")
    for c in (*CRITERIA, "other"):
        if result is None:
            t.rows.append([c] + [""] * 9)
            continue
        s = result.per_criterion[c]
        reported = c in result.reported
        iv = s.intervals()
        show = (lambda v, k: ci(v, *iv[k])) if reported else (lambda v, k: "")
        t.rows.append([c, num(s.n_reference), num(s.n_compared), num(s.tp), num(s.fp), num(s.fn),
                       show(s.precision, "precision"), show(s.recall, "recall"), show(s.f1, "f1"),
                       num(reported) if c != "other" else "apart"])
    if result is None:
        t.rows += [["Overall (micro)"] + [""] * 9, ["Overall (macro)"] + [""] * 9]
    else:
        s = result.micro
        iv = s.intervals()
        t.rows.append(["Overall (micro)", num(s.n_reference), num(s.n_compared), num(s.tp), num(s.fp),
                       num(s.fn), ci(s.precision, *iv["precision"]), ci(s.recall, *iv["recall"]),
                       ci(s.f1, *iv["f1"]), f"{len(result.reported)} criteria"])
        t.rows.append(["Overall (macro)", "", "", "", "", "", "", "", num(result.macro_f1), ""])
    return t


def _matrix(key: str, title: str, labels: Sequence[str], counter=None, note: str = "") -> Table:
    t = Table(key, title, ["Gold \\ Model", *labels, "Total"], note=note)
    for a in labels:
        if counter is None:
            t.rows.append([a] + [""] * (len(labels) + 1))
        else:
            row = [counter[(a, b)] for b in labels]
            t.rows.append([a, *map(num, row), num(sum(row))])
    if counter is None:
        t.rows.append(["Total"] + [""] * (len(labels) + 1))
    else:
        cols = [sum(counter[(a, b)] for a in labels) for b in labels]
        t.rows.append(["Total", *map(num, cols), num(sum(cols))])
    return t


def direction_matrix(result=None) -> Table:
    return _matrix("8.2_direction_matrix", "Direction on paired claims (6 × 6)", DIRECTIONS,
                   result.direction_matrix if result else None,
                   "Paired claims, `other` left out. Agreement: the diagonal over the total.")


def side_matrix(result=None) -> Table:
    return _matrix("8.2_side_matrix", "Direction on paired claims, by side (4 × 4)", SIDES,
                   result.side_matrix if result else None)


def attribution_matrix(result=None) -> Table:
    return _matrix("8.2_attribution_matrix", "Attribution on paired claims (7 × 7)", ATTRIBUTIONS,
                   result.attribution_matrix if result else None)


TYPES = (("Miss", "miss"), ("Model-only claim", "compared_only"), ("Criterion error", "criterion_error"),
         ("Direction error: side", "side_error"), ("Direction error: grade", "grade_error"),
         ("Attribution error", "attribution_error"))


def typology(result=None) -> Table:
    t = Table("8.2_typology", "Typology of discrepancies", ["Type", "Count", "Share of discrepancies"],
              note="Criteria with at least 20 gold claims; a pair can carry a direction and an attribution "
                   "error. Adjudication beside it (row 86).")
    total = sum(result.typology.values()) if result else 0
    for label, k in TYPES:
        n = result.typology[k] if result else None
        t.rows.append([label, num(n), num(n / total) if result and total else ""])
    t.rows.append(["Total", num(total) if result else "", ""])
    return t


def typology_by_criterion(result=None) -> Table:
    t = Table("8.2_typology_by_criterion", "Discrepancies by criterion",
              ["Criterion", "Gold claims", *[label for label, _ in TYPES], "In the typology (n ≥ 20)"])
    for c in (*CRITERIA, "other"):
        if result is None:
            t.rows.append([c] + [""] * (len(TYPES) + 2))
        else:
            typ = result.typology_by_criterion[c]
            t.rows.append([c, num(result.per_criterion[c].n_reference), *[num(typ[k]) for _, k in TYPES],
                           num(c in result.reported) if c != "other" else "apart"])
    return t


def parting_nodes(result=None) -> Table:
    t = Table("8.2_parting_nodes", "Direction errors by the first node at which the two paths part",
              ["Criterion", "Node", "Direction errors"])
    trees = tree_mod.load(TREES_V11)
    for c in CRITERIA:
        for node in trees[c]:
            t.rows.append([c, node, num(result.parting_nodes[(c, node)]) if result else ""])
    return t


def criterion_error_location(result=None) -> Table:
    t = Table("8.2_criterion_error_location", "Where criterion errors fall (§7.2, fixed 26.10; row 95)",
              ["Pair", "Criterion errors", "Share", "Expected share"],
              note="Expected: errors spread evenly over the 105 pairs of the fifteen criteria. Errors with "
                   "`other` are counted apart.")
    loc = result.criterion_error_location if result else None
    for name in NAMED_PAIRS:
        n = loc["named"][name] if loc else None
        t.rows.append([name, num(n), num(n / loc["n"]) if loc and loc["n"] else "", num(1 / 105)])
    t.rows.append(["The five pairs", num(loc["named_total"]) if loc else "", num(loc["named_share"]) if loc else "",
                   num(5 / 105)])
    t.rows.append(["Within a pillar", num(loc["within_pillar"]) if loc else "", num(loc["within_share"]) if loc else "",
                   num(39 / 105)])
    t.rows.append(["Across pillars", num(loc["cross_pillar"]) if loc else "",
                   num(1 - loc["within_share"]) if loc and loc["within_share"] is not None else "", num(66 / 105)])
    t.rows.append(["With `other`", num(loc["with_other"]) if loc else "", "", ""])
    return t


def exclusions(result=None) -> Table:
    t = Table("8.2_exclusions", "Discrepancies on excluded sentences, by exclusion reason (D12; q19)",
              ["Exclusion reason", "Model-only claims on sentences the gold standard excluded",
               "Misses on sentences the model excluded"])
    ex = result.exclusions if result else None
    for r in GOLD_REASONS:
        t.rows.append([r, num(ex["compared_only_on_reference_exclusions"].get(r, 0)) if ex else "",
                       num(ex["misses_on_compared_exclusions"].get(r, 0)) if ex else ""])
    return t


ALPHA_COMPARISONS = (("author_second", "Author–second coder"), ("model_author", "Model–author"),
                     ("model_second", "Model–second coder"))


def alpha_table(three_way: Optional[dict] = None) -> Table:
    cols = ["Variable"]
    for _, label in ALPHA_COMPARISONS:
        cols += [f"{label}: α [95% CI]", f"{label}: below 0.667", f"{label}: verdict"]
    t = Table("8.2_alpha", "Krippendorff's α on the double-coded subset (row 92)", cols,
              note="Document bootstrap, 10,000 replicates, seed 92; judged on the lower bound (reliable ≥ "
                   "0.800, tentative ≥ 0.667). Criteria with fewer than 20 double-coded claims: counts only "
                   "(row 90). Computed before adjudication.")
    names = ([(f"Criterion {c}", f"criterion_alpha_{c}") for c in CRITERIA]
             + [("Direction (nominal)", "direction_alpha_nominal"), ("Direction (ordinal)", "direction_alpha_ordinal"),
                ("Attribution", "attribution_alpha"), ("Lowest α", "alpha_lowest")])
    est = three_way["estimates"]["all"] if three_way else None
    for label, k in names:
        row = [label]
        for comp, _ in ALPHA_COMPARISONS:
            e = est[comp].get(k) if est else None
            if est is None:
                row += ["", "", ""]
            elif e is None:
                row += ["counts only", "", ""]
            else:
                row += [ci(e.value, e.low, e.high), num(e.below), e.verdict or ""]
        t.rows.append(row)
    return t


def verification(rejected_model: Optional[dict] = None, forced_gold: Optional[dict] = None,
                 forced_model: Optional[dict] = None) -> Table:
    t = Table("8.2_verification", "Verification counts per criterion (§7.5)",
              ["Criterion", "Span failures (model)", "Forced branches (gold)", "Forced branches (model)"],
              note="Schema failures are counted by document and reason, below the table.")
    for c in (*CRITERIA, "other"):
        t.rows.append([c, num(rejected_model["span_failures_by_criterion"][c]) if rejected_model else "",
                       num(forced_gold[c]) if forced_gold else "", num(forced_model[c]) if forced_model else ""])
    t.rows.append(["Schema failures (documents)", num(rejected_model["schema_failures"]) if rejected_model else "",
                   "", ""])
    return t


def _row72_cells(r: Optional[dict]) -> list[str]:
    if r is None:
        return ["", "", "", ""]
    return [num(r["directional_claims"]), num(r["pointing"]),
            ci(r["share"], r["low"], r["high"]) if r["compared"] else num(r["share"]), num(r["compared"])]


ROW72_ARMS = (("Gold", "gold set"), ("Model", "gold set"), ("Model", "main set"))


def row72(gold: Optional[Sequence[dict]] = None, model_gold: Optional[Sequence[dict]] = None,
          model_main: Optional[Sequence[dict]] = None) -> Table:
    """The gold standard and the model on the same (gold) documents, and the
    model on the main set (all 34 meetings)."""
    cols = ["Attribution type"]
    for arm, where in ROW72_ARMS:
        label = f"{arm} ({where})"
        cols += [f"{label}: directional claims", f"{label}: pointing the way rates moved",
                 f"{label}: share [95% CI]", f"{label}: compared (n ≥ 20)"]
    t = Table("8.2_row72", "Directional claims pointing the way rates moved, per attribution type (row 72)", cols,
              note="The five graded labels, at meetings where rates moved; Wilson 95% intervals; no comparison "
                   "for a type with fewer than 20 directional claims. The gold standard and the model on the "
                   "gold documents compare like with like; the model on the main set covers all 34 meetings. "
                   "Reported only; never used to set weights.")
    by = [{r["attribution_type"]: r for r in rows} if rows else {} for rows in (gold, model_gold, model_main)]
    for a in ATTRIBUTIONS:
        t.rows.append([a, *[cell for b in by for cell in _row72_cells(b.get(a))]])
    return t


THREE_WAY_MEASURES = (("F1", "f1"), ("Direction agreement", "direction_agreement"),
                      ("Attribution agreement", "attribution_agreement"),
                      ("Direction α (nominal)", "direction_alpha_nominal"),
                      ("Direction α (ordinal)", "direction_alpha_ordinal"),
                      ("Attribution α", "attribution_alpha"), ("Lowest α", "alpha_lowest"))
THREE_WAY_DIFFERENCES = (("model_author - author_second", "Model–author − author–second coder"),
                         ("model_second - author_second", "Model–second coder − author–second coder"),
                         ("model_author - model_second", "Model–author − model–second coder"))


def three_way(result: Optional[dict] = None) -> Table:
    t = Table("8.2_three_way", "The double-coded subset: three comparisons and their differences "
              "(rows 83, 64, 92; §0.5 rows 16, 19)",
              ["Comparison", "Claims", *[label for label, _ in THREE_WAY_MEASURES]],
              note="95% intervals from the document bootstrap (10,000 replicates, seed 92); every comparison "
                   "uses the same resamples, so the differences are paired. Agreed units: a sentence under a "
                   "criterion on which both coders have a claim, or neither; claims outside them are left out "
                   "and counted. On agreed units, direction on pairs the coders labelled alike, attribution "
                   "where they gave the same type.")

    def cells(est: Optional[dict]) -> list[str]:
        if est is None:
            return [""] * len(THREE_WAY_MEASURES)
        return [ci(est[k].value, est[k].low, est[k].high) if k in est else "" for _, k in THREE_WAY_MEASURES]

    est = result["estimates"] if result else None
    dif = result["differences"] if result else None
    for scope, scope_label in (("all", "all claims"), ("agreed", "agreed units")):
        for comp, label in ALPHA_COMPARISONS:
            if scope == "agreed" and comp == "author_second":
                continue
            t.rows.append([label, scope_label, *cells(est[scope].get(comp) if est else None)])
    for scope, scope_label in (("all", "all claims"), ("agreed", "agreed units")):
        for key, label in THREE_WAY_DIFFERENCES:
            if scope == "agreed" and "author_second" in key:
                continue
            t.rows.append([label, scope_label, *cells(dif[scope].get(key) if dif else None)])
    return t


ADJ_CATEGORIES = (("Model departs", "model departs"), ("Gold departs", "gold departs"),
                  ("Both defensible (codebook gap)", "both defensible"), ("Both depart", "both depart"))


def adjudication(result: Optional[dict] = None) -> Table:
    t = Table("8.2_adjudication", "Adjudication of the discrepancies, by criterion (row 86)",
              ["Criterion", "Discrepancies", *[l for l, _ in ADJ_CATEGORIES], "F1",
               "F1 against the adjudicated reference"],
              note="The adjudicator saw the two codings as A and B in a random order, without arm labels. The "
                   "adjudicated reference takes the model's coding where the gold standard departs or both "
                   "are defensible: a sensitivity figure only. Built after F1 was computed and logged.")
    for c in (*CRITERIA, "other", "Overall"):
        if result is None:
            t.rows.append([c] + [""] * (len(ADJ_CATEGORIES) + 3))
            continue
        n = result["overall"] if c == "Overall" else result["by_criterion"][c]
        f1 = result["f1_overall"] if c == "Overall" else result["f1"].get(c)
        f1a = result["f1_adjudicated_overall"] if c == "Overall" else result["f1_adjudicated"].get(c)
        reported = c == "Overall" or c in result["criteria"]
        t.rows.append([c, num(sum(n.values())), *[num(n[k]) for _, k in ADJ_CATEGORIES],
                       num(f1) if reported else "", num(f1a) if reported else ""])
    return t


def adjudication_row83(result: Optional[dict] = None) -> Table:
    t = Table("8.2_adjudication_row83", "Gold departs, by whom the second coder agreed with (double-coded "
              "subset; row 83)", ["The second coder agrees with", "Discrepancies", "Gold departs", "Share"])
    r83 = result.get("row83") if result else None
    for k, label in (("model", "the model"), ("gold", "the gold standard"), ("neither", "neither")):
        x = r83[k] if r83 else None
        t.rows.append([label, num(x["discrepancies"]) if x else "", num(x["gold_departs"]) if x else "",
                       num(x["share"]) if x else ""])
    return t


# --- §8.3 ------------------------------------------------------------------------------------

def _gold(meetings: Sequence[Meeting]) -> list[Meeting]:
    return [m for m in meetings if m.gold]


def by_meeting(meetings: Sequence[Meeting], summary: Optional[dict] = None) -> Table:
    t = Table("8.3_by_meeting", "Table [X]. RQ2 by meeting: decision and acceptability",
              ["Meeting", "Realised decision", "Contested", "Change", "Modal decision (rung 2 / rung 3)",
               "Acceptability of realised decision (rung 2 / rung 3)", "Difference (rung 3 − rung 2)",
               "Brier score (rung 2 / rung 3)", "Near-tie in rung 2"],
              note="Small gap under §0.5 row 13 (same modal decision at 7 or more of 8, and mean absolute "
                   "difference below 0.10): " + (("yes" if summary["all"]["small_gap"]["small_gap"] else "no")
                                                 if summary else "[yes / no]") + ".")
    gold = _gold(meetings)
    rows = {r["meeting_id"]: r for r in summary["rows"]} if summary else {}
    for m in gold:
        r = rows.get(m.meeting_id)
        t.rows.append([gold_label(m), decision_label(m), num(m.contested), num(m.change),
                       pair(r["modal_2"], r["modal_3"]) if r else "",
                       pair(r["realised_2"], r["realised_3"]) if r else "", num(r["difference"]) if r else "",
                       pair(r["brier_2"], r["brier_3"]) if r else "", num(r["near_tie_2"]) if r else ""])
    n_change = sum(m.change for m in gold)
    for label, key in (("All eight", "all"), (f"Without {DAGGER}", f"without_{config.SEPTEMBER_2023}")):
        s = summary[key] if summary else None
        sg = s["small_gap"] if s else None
        t.rows.append([label, "", "", "",
                       f"same at {sg['same_modal']} of {sg['meetings']}" if s else "",
                       "", f"mean signed {num(sg['mean_signed_difference'])}; mean absolute "
                           f"{num(sg['mean_abs_difference'])}" if s else "",
                       pair(s["mean_brier_2"], s["mean_brier_3"]) if s else "", num(s["near_ties_2"]) if s else ""])
    by_change = summary["all"]["by_change"] if summary else {}
    for label, k, n in ((f"Change meetings ({n_change})", "True", n_change),
                        (f"Continuation meetings ({len(gold) - n_change})", "False", len(gold) - n_change)):
        g = by_change.get(k)
        t.rows.append([label, "", "", "", "", f"mean {pair(g['mean_realised_2'], g['mean_realised_3'])}" if g else "",
                       num(g["mean_difference"]) if g else "", pair(g["mean_brier_2"], g["mean_brier_3"]) if g else "", ""])
    return t


def criteria_behind(meetings: Sequence[Meeting], summary: Optional[dict] = None) -> Table:
    t = Table("8.3_criteria", "Table [X]. RQ2 by meeting: criteria behind the result",
              ["Meeting", "Leading criterion (rung 2 / rung 3)", "Criteria in opposite directions",
               "Same decision, different reasons", "Criteria without directional evidence (rung 2 / rung 3)"])
    rows = {r["meeting_id"]: r for r in summary["rows"]} if summary else {}
    for m in _gold(meetings):
        r = rows.get(m.meeting_id)
        t.rows.append([gold_label(m), pair(r["leading_2"], r["leading_3"]) if r else "",
                       ", ".join(r["opposite_signs"]) if r else "",
                       num(r["same_decision_different_reasons"]) if r else "",
                       pair(len(r["without_evidence_2"]), len(r["without_evidence_3"])) if r else ""])
    for label, keep in (("All eight", lambda r: True),
                        (f"Without {DAGGER}", lambda r: r["meeting_id"] != config.SEPTEMBER_2023)):
        rs = [r for r in summary["rows"] if keep(r)] if summary else []
        n = len(rs)
        t.rows.append([label, f"same at {sum(r['leading_2'] == r['leading_3'] for r in rs)} of {n}" if rs else "", "",
                       f"{sum(r['same_decision_different_reasons'] for r in rs)} of {n}" if rs else "",
                       ("mean " + pair(sum(len(r["without_evidence_2"]) for r in rs) / n,
                                       sum(len(r["without_evidence_3"]) for r in rs) / n)) if rs else ""])
    return t


RUNG_COLUMNS = (("Rung 1", "1"), ("Rung 1b", "1b"), ("Rung 2", "2"), ("Rung 2b", "2b"), ("Rung 3", "3"),
                ("Rung 4 (SMA)", "4"), ("Rung 5 (poll)", "5"))


def all_rungs(meetings: Sequence[Meeting], rows: Optional[Sequence[dict]] = None, run_id: str = "") -> Table:
    t = Table("8.3_all_rungs", "Table [X]. Acceptability of the realised decision, all rungs, by meeting",
              ["Meeting", *[c for c, _ in RUNG_COLUMNS]],
              note="Rungs 2 and 2b at gold meetings only; rung 4 from 26 October 2023; rung 5 where a poll "
                   "is recorded (tied polls marked).")
    by = {r["meeting_id"]: r for r in rows} if rows else {}
    roles = _roles()
    for m in meetings:
        r = by.get(m.meeting_id, {})
        cells = []
        for _, k in RUNG_COLUMNS:
            v = r.get(f"3:{run_id}") if k == "3" else r.get(k)
            cell = num(v) if v is not None else ""
            if k == "5" and r.get("5_tied"):
                cell += " (tied)"
            cells.append(cell)
        t.rows.append([meeting_label(m, roles), *cells])
    return t


BRIER_RUNGS = (("Rung 1", "1"), ("Rung 1b", "1b"), ("Rung 2", "2"), ("Rung 2b", "2b"), ("Rung 3", "3"),
               ("Rung 4 (SMA)", "4"), ("Rung 5 (poll)", "5"), ("Rung 5, untied polls", "5_untied"))


def brier(meetings: Sequence[Meeting], ladder: Optional[dict] = None) -> Table:
    """ladder: rungs.ladder() output, with rung 3 under "3"."""
    t = Table("8.3_brier", "Brier score of every rung, by meeting (§7.2)", ["Meeting", *[c for c, _ in BRIER_RUNGS]],
              note="Σ (p − o)² over cut, hold, hike; 0 is perfect, 2 a point mass on a wrong outcome. Means over "
                   "the meetings where the rung exists (their number in brackets). Rung 5 also without meetings "
                   "whose poll's modal set is tied (row 140).")
    by = {(r["meeting_id"], r["rung"]): r["brier"] for r in ladder["rows"]} if ladder else {}
    roles = _roles()
    for m in meetings:
        t.rows.append([meeting_label(m, roles), *[num(by.get((m.meeting_id, k))) for _, k in BRIER_RUNGS]])
    means = ladder["means"] if ladder else {}
    t.rows.append(["Mean", *[f"{num(means[k]['mean'])} ({means[k]['meetings']})" if k in means else ""
                             for _, k in BRIER_RUNGS]])
    return t


def _dist(p: Optional[Mapping[str, float]]) -> str:
    return "" if p is None else " / ".join(num(p[a]) for a in dm.ALTERNATIVES)


def _docs(x: Optional[tuple]) -> str:
    return "" if x is None else f"{x[0]} → {x[1]}"


RQ3_ARMS = (("rung3_subset", "Rung 3, SMA-deadline subset"), ("rung3_first_ten", "Rung 3, first ten pre-deadline stories"),
            ("rung2_subset", "Rung 2, SMA-deadline subset (gold meetings)"))


def rq3(meetings: Sequence[Meeting], rows: Optional[Mapping[str, dict]] = None) -> Table:
    """rows: meeting -> {"sma": dist, "rung3_subset": dist, "rung3_first_ten": dist,
    "rung2_subset": dist, "poll": (n_cut, n_hold, n_hike), "documents": {arm: (before, after)}}."""
    from . import rungs as rungs_mod
    cols = ["Meeting", "Realised decision", "SMA (cut / hold / hike)", *[f"{l} (cut / hold / hike)" for _, l in RQ3_ARMS],
            "Poll modal set", "Brier: SMA", *[f"Brier: {l}" for _, l in RQ3_ARMS], "Brier: poll",
            *[f"Documents before → after: {l}" for _, l in RQ3_ARMS]]
    t = Table("8.5_rq3", "RQ3: the SMA, the poll and the decision model on the documents before the survey "
              "deadline, by meeting from 26 October 2023 (row 112)", cols,
              note="Documents published before 00:00 Frankfurt time on the survey deadline day. The model-arm "
                   "check takes the first ten pre-deadline stories in the stored order.")
    roles = _roles()
    for m in meetings:
        if date_of(m) < config.SMA_FROM:
            continue
        r = rows.get(m.meeting_id) if rows else None
        if r is None:
            t.rows.append([meeting_label(m, roles), decision_label(m)] + [""] * (len(cols) - 2))
            continue
        poll = r.get("poll")
        poll_p, k = rungs_mod.poll(*poll) if poll else (None, 0)
        modal_set = "" if poll_p is None else "|".join(a for a in dm.ALTERNATIVES if poll_p[a] > 0)
        b = lambda p: num(rungs_mod.brier(p, m.decision)) if p is not None else ""
        t.rows.append([meeting_label(m, roles), decision_label(m), _dist(r.get("sma")),
                       *[_dist(r.get(k)) for k, _ in RQ3_ARMS], modal_set, b(r.get("sma")),
                       *[b(r.get(k)) for k, _ in RQ3_ARMS], b(poll_p),
                       *[_docs(r.get("documents", {}).get(k)) for k, _ in RQ3_ARMS]])
    return t


def date_of(m: Meeting) -> date:
    return date.fromisoformat(m.meeting_id)


def extra_reruns(meetings: Sequence[Meeting], spread: Optional[Mapping[str, dict]] = None) -> Table:
    t = Table("8.3_extra_reruns", "Extra re-runs: the realised decision across runs (row 69)",
              ["Meeting", "Runs", "Acceptability of realised decision, by run", "Range", "Standard deviation",
               "Modal decision, by run"],
              note="At a gold meeting where the main run and the rerun give different modal decisions, eight "
                   "extra re-runs; the main run and the rerun are included.")
    for m in _gold(meetings):
        x = spread.get(m.meeting_id) if spread else None
        if x is None:
            t.rows.append([gold_label(m)] + ([""] * 5 if spread is None else ["no extra re-runs", "", "", "", ""]))
            continue
        t.rows.append([gold_label(m), num(x["runs"]), "; ".join(f"{k} {num(v)}" for k, v in x["values"].items()),
                       num(x["range"]), num(x["sd"]), "; ".join(f"{k} {v}" for k, v in x["modal"].items())])
    return t


def model_only_contributions(meetings: Sequence[Meeting], rows: Optional[Sequence[dict]] = None) -> Table:
    t = Table("8.3_model_only_contributions", "Model-only, 34 meetings: each criterion's contribution",
              ["Meeting", "Realised decision", *CRITERIA, "Leading criterion"])
    by = {r["meeting_id"]: r for r in rows} if rows else {}
    roles = _roles()
    for m in meetings:
        r = by.get(m.meeting_id)
        if r:
            best = max(CRITERIA, key=lambda c: r[c])
            lead = best if r[best] > 0 else "none"
        t.rows.append([meeting_label(m, roles), decision_label(m), *[num(r[c]) if r else "" for c in CRITERIA],
                       lead if r else ""])
    return t


def model_only_a1(table: Optional[dict] = None) -> Table:
    t = Table("8.3_model_only_a1", "Model-only: A1 claims by label at cut, hold and hike meetings (row 15)",
              ["Label", "Cut meetings", "Hold meetings", "Hike meetings"])
    for lab in DIRECTIONS:
        t.rows.append([lab, *[num(table[k][lab]) if table else "" for k in dm.ALTERNATIVES]])
    return t


def model_only_groups(a4: Optional[dict] = None, change: Optional[dict] = None) -> Table:
    t = Table("8.3_model_only_groups", "Model-only: A4 at tightening and holding meetings (row 4); change "
              "against continuation meetings (row 20)", ["Group", "Meetings", "Mean", "Also"])
    for k in ("tightening", "holding"):
        g = a4[k] if a4 else None
        t.rows.append([f"A4 contribution, {k} meetings", num(g["meetings"]) if g else "", num(g["mean"]) if g else "",
                       f"{g['positive']} positive, {g['negative']} negative" if g else ""])
    for k in ("change", "continuation"):
        g = change[k] if change else None
        t.rows.append([f"Acceptability of the realised decision, {k} meetings", num(g["meetings"]) if g else "",
                       num(g["mean_realised"]) if g else "", f"realised decision modal at {g['realised_modal']}" if g else ""])
    return t


def model_only_without_evidence(meetings: Sequence[Meeting], rows: Optional[Sequence[dict]] = None) -> Table:
    t = Table("8.3_model_only_without_evidence", "Model-only: criteria without directional evidence and the "
              "acceptability of the realised decision (row 89)",
              ["Meeting", "Absent", "Uninformed", "Without directional evidence", "Acceptability of realised decision"])
    by = {r["meeting_id"]: r for r in rows} if rows else {}
    roles = _roles()
    for m in meetings:
        r = by.get(m.meeting_id)
        t.rows.append([meeting_label(m, roles), *[num(r[k]) if r else "" for k in
                       ("absent", "uninformed", "without_directional_evidence", "realised_acceptability")]])
    return t


# --- §8.4 ------------------------------------------------------------------------------------

CHECKS = (("risk_only_pm2", "Risk-only terminals re-scored at ±2", "both"),
          ("leaning_full", "Leaning claims counted fully for their side", "both"),
          ("level_by_level", "Level-by-level weight sampling", "both"),
          ("ideal_mode", "Ideal-mode synthesis", "both"),
          ("hypercube", "Weights from the unit hypercube", "both"),
          ("leaning_sampled", "Leaning value sampled, not fixed", "both"),
          ("without_ecb", "Without claims attributed to ECB speakers", "both"),
          ("quiet_period", "Quiet-period documents added back", "model"),
          ("uniform_sources", "Uniform source weights", "both"),
          ("exact_repeats_once", "Exact repeats counted once", "both"),
          ("sma_subset", "SMA-deadline subset", "both"),
          ("sma_subset_first_ten", "SMA-deadline subset: first ten pre-deadline stories", "model"),
          ("coder_mix", "(Optional) Coder mix", "gold"),
          ("second_model", "(Optional) Second model", "model"))
ARMS = {"gold": "Rung 2 (gold)", "model": "Rung 3 (model)"}


def _also(name: str, overall: dict, rows: Sequence[dict]) -> str:
    if name == "hypercube":
        return f"mean change in the acceptability of a hold {num(overall.get('mean_hold_change'))}"
    if name == "without_ecb":
        return "share removed " + ", ".join(num(r["share_removed"]) for r in rows)
    if name == "exact_repeats_once":
        return f"claims merged {sum(r['merged'] for r in rows)}"
    if name == "risk_only_pm2":
        return f"claims re-scored {sum(r['claims_changed'] for r in rows)}"
    if name.startswith("sma_subset"):
        return "documents " + ", ".join(f"{r['documents_before']}→{r['documents_after']}" for r in rows)
    return ""


def checks(results: Optional[Mapping[tuple[str, str], dict]] = None, quiet: Optional[dict] = None,
           coder_mix: Optional[dict] = None) -> Table:
    """results: (check, arm) -> variants.compare output; quiet: variants.quiet_period
    output; coder_mix: coder_mix.run output."""
    t = Table("8.4_checks", "The §8.4 checks",
              ["Check", "Arm", "Meetings with a changed modal decision",
               "Mean change in the acceptability of the realised decision", "Also reported"],
              note="Each check changes one thing and holds everything else identical (criteria, claims, "
                   "draws, seeds). Quiet period: thresholds of §0.5 rows 3, 7, 25 (modal outcome changes at 2 "
                   "or more meetings; mean absolute change in its acceptability above 0.20), with a verdict "
                   "per measure against the volume control.")
    for name, label, arms in CHECKS:
        for arm in (("gold", "model") if arms == "both" else (arms,)):
            if name == "coder_mix" and coder_mix is not None:
                ms = coder_mix["meetings"]
                t.rows.append([label, ARMS[arm],
                               ", ".join(k for k, v in ms.items() if v["share_modal_differs"] > 0) or "none", "",
                               "; ".join(f"{k}: 5th–95th {num(v['p05'])}–{num(v['p95'])}, modal differs in "
                                         f"{num(v['share_modal_differs'])}, rung 2b at {num(v['rung2b_percentile'])}, "
                                         f"rung 3 at {num(v['rung3_percentile'])}" for k, v in ms.items())])
                continue
            if name == "coder_mix" and results is not None:
                t.rows.append([label, ARMS[arm], "", "", "see 8.4_coder_mix"])
                continue
            if name == "quiet_period":
                q = quiet
                t.rows.append([label, ARMS[arm],
                               ", ".join(q["quiet_3_vs_1"]["modal_changed"]) or "none" if q else "",
                               num(q["quiet_3_vs_1"]["mean_realised_change"]) if q else "",
                               ("; ".join(f"{k}: {v['verdict']}" for k, v in q["measures"].items())
                                + ("; credited" if q["credited"] else "; not credited")) if q else ""])
                continue
            r = results.get((name, arm)) if results else None
            if r is None:
                t.rows.append([label, ARMS[arm], "", "", "not run" if results is not None else ""])
                continue
            o = r["overall"]
            t.rows.append([label, ARMS[arm], ", ".join(o["modal_changed"]) or "none",
                           num(o["mean_realised_change"]), _also(name, o, r["rows"])])
    return t


def coder_mix_table(meetings: Sequence[Meeting], result: Optional[dict] = None) -> Table:
    t = Table("8.4_coder_mix", "(Optional) Coder mix at the fully double-coded meetings (row 94)",
              ["Meeting", "Blocks where the coders differ", "Acceptability of realised decision, 5th–95th percentile",
               "Mixes whose modal decision differs from rung 2", "Rung 2", "Rung 2b", "Rung 2b: share of mixes at or below",
               "Rung 3", "Rung 3: share of mixes at or below"],
              note="1,000 mixes per meeting, seed 94: wherever the two coders' claims differ (a block of "
                   "overlapping claims), one coder's claims at random; everything else as rung 2.")
    ms = result["meetings"] if result else {}
    for m in _gold(meetings):
        x = ms.get(m.meeting_id)
        if x is None:
            t.rows.append([gold_label(m)] + ([""] * 8 if result is None else ["not fully double-coded"] + [""] * 7))
            continue
        t.rows.append([gold_label(m), num(x["blocks_differing"]), f"{num(x['p05'])}–{num(x['p95'])}",
                       num(x["share_modal_differs"]), num(x["rung2"]), num(x["rung2b"]),
                       num(x["rung2b_percentile"]), num(x["rung3"]), num(x["rung3_percentile"])])
    return t


# --- §8.7 ------------------------------------------------------------------------------------

LEAKAGE_GROUPS = (("all", "All gold documents"), ("probe_recalled", "Probe: recalled"),
                  ("probe_dont_know", "Probe: don't know"), ("probe_wrong", "Probe: wrong"),
                  ("after_release", "Main window opens after 2025-12-11"),
                  ("before_release", "Main window opens on or before 2025-12-11"))


def _moves(x: dict) -> str:
    m = x["moves"]
    return (f"{m['towards']} / {m['away']} / {m['neither']} / "
            f"{m['to_no_direction'] + m['from_no_direction']}")


def leakage(figures: Optional[dict] = None) -> Table:
    t = Table("8.7_leakage", "Leakage: re-run stability and date-blind movement (§7.6; §0.5 rows 41, 42)",
              ["Group", "Documents", "Re-run: claims paired", "Re-run: direction agreement",
               "Re-run: change rate", "Date-blind: claims paired", "Date-blind: direction agreement",
               "Date-blind: change rate",
               "Re-run: changed labels towards / away / neither / to or from no_direction",
               "Date-blind: changed labels towards / away / neither / to or from no_direction",
               "Change rate, date-blind − re-run [95% CI]"],
              note="Main run as the reference; claims paired: 2 · pairs / claims of both runs. Change rate: "
                   "of the paired claims with a label (no_direction included), the share whose label changed "
                   "(§0.5 row 42). Towards: the "
                   "value rises at a hike meeting, falls at a cut meeting, moves towards zero at a hold. "
                   "Paired document bootstrap, seed 92.")
    for k, label in LEAKAGE_GROUPS:
        g = figures.get(k) if figures else None
        if g is None:
            t.rows.append([label] + [""] * 10)
            continue
        r, d, diff = g["rerun"], g["dateblind"], g.get("change_rate_difference")
        t.rows.append([label, num(g["documents"]), num(r["share_paired"]), num(r["direction_agreement"]),
                       num(r["change_rate"]), num(d["share_paired"]), num(d["direction_agreement"]),
                       num(d["change_rate"]), _moves(r), _moves(d),
                       ci(diff["value"], diff["low"], diff["high"]) if diff else ""])
    return t


def probe(meetings: Sequence[Meeting], filled: bool = False) -> Table:
    t = Table("8.7_probe", "The knowledge probe, by meeting (§0.1 row 84; §0.5 row 41)",
              ["Meeting", "Probe", "Main window opens after 2025-12-11"],
              note="Recalled: the right decision and size; don't know: no answer; wrong: another answer.")
    roles = _roles()
    for m in meetings:
        t.rows.append([meeting_label(m, roles), (m.probe or "") if filled else "",
                       num(m.after_release) if filled else ""])
    return t


# --- writing ---------------------------------------------------------------------------------

def templates(meetings: Sequence[Meeting]) -> list[Table]:
    """Every table with its row labels and no values."""
    return [selected_with_claim(meetings), prf(), direction_matrix(), side_matrix(), attribution_matrix(),
            typology(), typology_by_criterion(), parting_nodes(), criterion_error_location(), exclusions(),
            alpha_table(), three_way(), verification(), row72(), adjudication(), adjudication_row83(),
            by_meeting(meetings), criteria_behind(meetings), all_rungs(meetings), brier(meetings),
            extra_reruns(meetings), model_only_contributions(meetings), model_only_a1(), model_only_groups(),
            model_only_without_evidence(meetings), checks(), coder_mix_table(meetings), rq3(meetings), leakage(), probe(meetings)]


def _md_cell(x) -> str:
    return str(x).replace("|", "\\|")


def markdown(t: Table) -> str:
    lines = [f"**{t.title}**", "", "| " + " | ".join(map(_md_cell, t.columns)) + " |",
             "| " + " | ".join("---" for _ in t.columns) + " |"]
    lines += ["| " + " | ".join(_md_cell(x) for x in row) + " |" for row in t.rows]
    if t.note:
        lines += ["", t.note]
    return "\n".join(lines) + "\n"


def write(folder: Path, tables: Sequence[Table]) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for t in tables:
        for suffix, text in ((".md", markdown(t)), (".csv", None)):
            path = folder / f"{t.key}{suffix}"
            tmp = path.with_name(path.name + ".tmp")
            if text is None:
                with tmp.open("w", encoding="utf-8", newline="") as fh:
                    w = csv.writer(fh, lineterminator="\n")
                    w.writerow(t.columns)
                    w.writerows(t.rows)
            else:
                tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
            out.append(path)
    index = folder / "README.md"
    index.write_text("# §8 tables\n\n" + "\n".join(f"- `{t.key}`: {t.title}" for t in tables) + "\n",
                     encoding="utf-8")
    return out
