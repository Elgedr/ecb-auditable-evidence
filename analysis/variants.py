"""The robustness checks and the quiet-period check (DESIGN.md §5.7; predictions
rows 3, 7, 25, 35; q20).

Each check changes one thing in the main specification and holds everything
else identical. It reports the meetings whose modal decision changes and the
mean change in the acceptability of the realised decision.

| Variant            | What changes |
| ------------------ | ------------ |
| risk_only_pm2      | claims on a "Risk only" row score ±2 instead of ±1 (analysis/risk_only_rows.md) |
| leaning_full       | a leaning claim gives all its support to its side |
| leaning_sampled    | a leaning claim gives u to its side and 1 − u to hold |
| level_by_level     | the level-by-level weight draws |
| hypercube          | the hypercube weight draws |
| ideal_mode         | each criterion's local priorities divided by their largest |
| uniform_sources    | all seven attribution types weigh the same |
| without_ecb        | claims of the four ecb_* types removed |
| exact_repeats_once | a span repeated word for word in another document of the meeting counts once |
| sma_subset         | only documents published before the survey deadline day |
| quiet_period       | three evidence sets compared by quiet_period() |

Span text is never printed or written.
"""

from __future__ import annotations

import dataclasses
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

import numpy as np

from claims import span as span_mod
from claims import trees as tree_mod
from claims.check import TREES_V11
from claims.sheet import ATTRIBUTIONS

from . import config
from . import decision as dm
from .draws import Draws
from .evidence import Claim

REPO = Path(__file__).resolve().parent.parent
RISK_ONLY_FILE = REPO / "analysis" / "risk_only_rows.md"
RISK_ONLY = "risk only"
# Added by the author (clarified 14.11, analysis step 7): C2's "Observed without consequence"
# rows, a skew of risks asserted with no response drawn: the risk claims the §5.4.3 departure
# concerns, though their branch names do not begin "Risk only".
EXTRA_RISK_ROWS = (("C2", "L2a.3"), ("C2", "L2b.3"))
ECB_TYPES = tuple(t for t in ATTRIBUTIONS if t.startswith("ecb_"))
TOL = 1e-12


# --- inputs ----------------------------------------------------------------------------------

@dataclass
class MeetingInput:
    claims: list[Claim]
    realised: str


Inputs = Mapping[str, MeetingInput]


def modal(acceptability: Mapping[str, float]) -> str:
    """The alternative with the largest acceptability; a tie names both, joined by |."""
    top = max(acceptability.values())
    return "|".join(a for a in dm.ALTERNATIVES if acceptability[a] >= top - TOL)


# --- risk-only rows --------------------------------------------------------------------------

def _branch_name(text: str) -> str:
    return text.replace("**", "").strip()


def risk_only_rows(trees=None) -> list[dict]:
    """Every row of trees_v1.1.md whose branch name begins "Risk only", and
    the rows of EXTRA_RISK_ROWS."""
    trees = trees or tree_mod.load(TREES_V11)
    out = []
    for crit, nodes in trees.items():
        for node, branches in nodes.items():
            for i, b in enumerate(branches, 1):
                if (_branch_name(b.text).lower().startswith(RISK_ONLY)
                        or (crit, f"{node}.{i}") in EXTRA_RISK_ROWS):
                    if b.label is None:
                        raise ValueError(f"{crit} {node}.{i}: a risk-only row leads to a node, not a label")
                    out.append({"criterion": crit, "row": f"{node}.{i}", "branch": _branch_name(b.text),
                                "label": b.label})
    return out


def write_risk_only_rows(path: Path = RISK_ONLY_FILE) -> list[dict]:
    rows = risk_only_rows()
    lines = ["# Risk-only rows (§8.4 check risk_only_pm2)", "",
             "Every row of `decision_trees/trees_v1.1.md` whose branch name begins \"Risk only\", read with "
             "`claims/trees.py` by `analysis/variants.py` (`risk_only_rows`), and C2's two \"Observed without "
             "consequence\" rows (a skew of risks asserted, no response drawn: the risk claims the §5.4.3 "
             "departure concerns; clarified 14.11, analysis step 7). In the check, a claim whose tree_path "
             "ends on one of these rows scores ±2 instead of ±1. For the author to check before "
             "analysis-freeze.", "",
             "| criterion | node.row | branch | label |", "| --- | --- | --- | --- |"]
    lines += [f"| {r['criterion']} | {r['row']} | {r['branch']} | `{r['label']}` |" for r in rows]
    lines += ["", f"{len(rows)} rows.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return rows


def _last_step(tree_path: str) -> str:
    return tree_path.split(">")[-1].strip()


def risk_only_pm2(claims: Sequence[Claim], rows: Sequence[dict]) -> tuple[list[Claim], int]:
    """The claims with ±1 on a risk-only row set to ±2; and how many."""
    risky = {(r["criterion"], r["row"]) for r in rows}
    out, n = [], 0
    for c in claims:
        if (c.criterion, _last_step(c.tree_path)) in risky and c.direction_value in (-1, 1):
            out.append(dataclasses.replace(c, direction_value=2 * c.direction_value))
            n += 1
        else:
            out.append(c)
    return out, n


# --- claim-level variants --------------------------------------------------------------------

def leaning_full_support(v: int) -> tuple[float, float, float]:
    """A leaning claim gives all its support to its side."""
    return dm.support(2 * v if abs(v) == 1 else v)


def without_ecb(claims: Sequence[Claim]) -> tuple[list[Claim], float]:
    """The claims less the ecb_* types, and the share removed."""
    kept = [c for c in claims if c.attribution_type not in ECB_TYPES]
    return kept, (1 - len(kept) / len(claims)) if claims else 0.0


def span_text(c: Claim, texts: Mapping[str, Sequence[str]]) -> str:
    """The claim's sentences from its document's coding text, normalised (codebook §2.5)."""
    return span_mod.normalise(" ".join(texts[c.document_id][c.first - 1:c.last]))


def exact_repeats_once(claims: Sequence[Claim], texts: Mapping[str, Sequence[str]]) -> tuple[list[Claim], int]:
    """Claims whose normalised span text recurs word for word in another
    document of the meeting, with the same criterion and label, count once:
    the first document in row order keeps its claims, the others' are
    dropped. Returns the claims kept and the number merged (q20; §8.4)."""
    first_doc: dict[tuple, str] = {}
    out, merged = [], 0
    for c in claims:
        key = (c.meeting_id, span_text(c, texts), c.criterion, c.direction)
        doc = first_doc.setdefault(key, c.document_id)
        if doc != c.document_id:
            merged += 1
        else:
            out.append(c)
    return out, merged


def restrict(claims: Sequence[Claim], documents: set[str]) -> list[Claim]:
    return [c for c in claims if c.document_id in documents]


# --- running a variant -----------------------------------------------------------------------

VARIANTS = ("risk_only_pm2", "leaning_full", "leaning_sampled", "level_by_level", "hypercube",
            "ideal_mode", "uniform_sources", "without_ecb", "exact_repeats_once", "sma_subset")


def decide_main(inputs: Inputs, d: Draws) -> dict[str, dm.Decision]:
    return {m: dm.decide(x.claims, x.realised, d) for m, x in inputs.items()}


def decide_variant(name: str, inputs: Inputs, d: Draws, texts: Optional[Mapping[str, Sequence[str]]] = None,
                   documents: Optional[Mapping[str, set[str]]] = None,
                   risk_rows: Optional[Sequence[dict]] = None) -> tuple[dict[str, dm.Decision], dict[str, dict]]:
    """The variant's decisions per meeting, and per meeting what it changed.
    texts: document -> sentences (exact_repeats_once). documents: meeting ->
    the document set (sma_subset)."""
    out, notes = {}, {}
    for m, x in inputs.items():
        claims, note = list(x.claims), {}
        kw: dict = {}
        if name == "risk_only_pm2":
            claims, note["claims_changed"] = risk_only_pm2(claims, risk_rows if risk_rows is not None
                                                           else risk_only_rows())
        elif name == "leaning_full":
            kw["support_fn"] = leaning_full_support
        elif name == "leaning_sampled":
            kw["leaning"] = d.leaning
        elif name == "level_by_level":
            kw["weights"] = d.level_by_level
        elif name == "hypercube":
            kw["weights"] = d.hypercube
        elif name == "ideal_mode":
            kw["mode"] = dm.IDEAL
        elif name == "uniform_sources":
            kw["source_by_type"] = np.ones((1, len(ATTRIBUTIONS)))
        elif name == "without_ecb":
            claims, note["share_removed"] = without_ecb(claims)
        elif name == "exact_repeats_once":
            if texts is None:
                raise ValueError("exact_repeats_once needs the coding texts")
            claims, note["merged"] = exact_repeats_once(claims, texts)
        elif name == "sma_subset":
            if documents is None:
                raise ValueError("sma_subset needs the document set of each meeting")
            before = {c.document_id for c in claims}
            claims = restrict(claims, documents.get(m, set()))
            note["documents_before"] = len(before)
            note["documents_after"] = len({c.document_id for c in claims})
        else:
            raise ValueError(f"variant {name!r}")
        out[m] = dm.decide(claims, x.realised, d, **kw)
        notes[m] = note
    return out, notes


def compare(name: str, main: Mapping[str, dm.Decision], variant: Mapping[str, dm.Decision],
            notes: Optional[Mapping[str, dict]] = None) -> dict:
    """Per meeting and overall: modal decision changed, change in the
    acceptability of the realised decision (and of a hold, for hypercube)."""
    rows = []
    for m in sorted(main):
        a, b = main[m], variant[m]
        r = a.realised
        row = {"meeting_id": m, "modal_main": modal(a.acceptability), "modal_variant": modal(b.acceptability),
               "realised_main": a.acceptability[r], "realised_variant": b.acceptability[r],
               "realised_change": b.acceptability[r] - a.acceptability[r], **(notes or {}).get(m, {})}
        row["modal_changed"] = row["modal_main"] != row["modal_variant"]
        if name == "hypercube":
            row["hold_change"] = b.acceptability["hold"] - a.acceptability["hold"]
        rows.append(row)
    overall = {"variant": name, "meetings": len(rows),
               "modal_changed": [r["meeting_id"] for r in rows if r["modal_changed"]],
               "mean_realised_change": float(np.mean([r["realised_change"] for r in rows])) if rows else None}
    if name == "hypercube":
        overall["mean_hold_change"] = float(np.mean([r["hold_change"] for r in rows])) if rows else None
    return {"overall": overall, "rows": rows}


def run(name: str, inputs: Inputs, d: Draws, main: Optional[Mapping[str, dm.Decision]] = None, **kw) -> dict:
    main = main if main is not None else decide_main(inputs, d)
    variant, notes = decide_variant(name, inputs, d, **kw)
    return compare(name, main, variant, notes)


# --- the quiet-period check (predictions rows 3, 7, 25, 35) -----------------------------------------

def _shift(base: Mapping[str, dm.Decision], other: Mapping[str, dm.Decision]) -> dict:
    """Against run (1): meetings whose modal outcome changes; the mean
    absolute change in the acceptability of run (1)'s modal outcome; the
    mean change in the acceptability of the realised decision."""
    changed, moved, realised = [], [], []
    for m in sorted(base):
        a, b = base[m].acceptability, other[m].acceptability
        mod = modal(a)
        if modal(b) != mod:
            changed.append(m)
        # a tied modal outcome: the mean over the tied alternatives
        alts = mod.split("|")
        moved.append(abs(np.mean([b[x] for x in alts]) - np.mean([a[x] for x in alts])))
        r = base[m].realised
        realised.append(b[r] - a[r])
    return {"modal_changed": changed, "modal_changes": len(changed),
            "mean_abs_modal_change": float(np.mean(moved)) if moved else 0.0,
            "mean_realised_change": float(np.mean(realised)) if realised else 0.0}


def crosses(shift: dict) -> dict[str, bool]:
    return {"modal_changes": shift["modal_changes"] >= config.QUIET_MODAL_CHANGES,
            "mean_abs_modal_change": shift["mean_abs_modal_change"] > config.QUIET_THRESHOLD}


MEASURES = ("modal_changes", "mean_abs_modal_change")


def credit(volume: dict, quiet: dict) -> dict:
    """A verdict per measure: (3) against (1) crosses its threshold, and
    moves more than (2) against (1) on it. The quiet period is credited if
    at least one crossed measure moves more under (3) than under (2); a
    crossed measure that moves no more than under the volume control is
    credited to volume (clarified 14.11, analysis step 7)."""
    crossed = crosses(quiet)
    measures = {}
    for k in MEASURES:
        beyond = quiet[k] > volume[k]
        measures[k] = {"crossed": crossed[k], "quiet_3_vs_1": quiet[k], "volume_2_vs_1": volume[k],
                       "beyond_volume": beyond,
                       "verdict": ("not crossed" if not crossed[k] else
                                   "quiet period" if beyond else "volume")}
    credited = any(m["verdict"] == "quiet period" for m in measures.values())
    return {"measures": measures, "crossed": [k for k in MEASURES if crossed[k]], "credited": credited}


def quiet_period(run1: Mapping[str, dm.Decision], run2: Mapping[str, dm.Decision],
                 run3: Mapping[str, dm.Decision]) -> dict:
    """Run (1) main ranks 1-10; (2) main ranks 1 to 10 + q; (3) main plus quiet."""
    volume, quiet = _shift(run1, run2), _shift(run1, run3)
    return {"volume_2_vs_1": volume, "quiet_3_vs_1": quiet, "thresholds": {
        "modal_changes": config.QUIET_MODAL_CHANGES, "mean_abs_modal_change": config.QUIET_THRESHOLD},
        **credit(volume, quiet)}
