"""The metric response test (DESIGN.md §4.9).

Copies of a reference coding each get one type of error, at rates from 0 to
100% in steps of 10%, with 20 repeats per rate. Each copy is scored against the
original with the RQ1 code, and each metric must respond as expected:

| Error          | Must fall                                    | Must stay flat                 |
| -------------- | -------------------------------------------- | ------------------------------ |
| delete         | recall, F1                                   | precision, direction agreement |
| add            | precision, F1                                | recall                         |
| swap_criterion | precision, recall, F1                        | -                              |
| flip_side      | direction and side agreement, α              | precision, recall, F1          |
| move_grade     | direction agreement, α                       | side agreement, P, R, F1       |
| split          | precision, F1                                | recall                         |

The test passes only if no metric moves the wrong way. A metric that cannot be
computed, or an error type with nothing to affect, does not fail the test.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Callable, Optional, Sequence

import numpy as np

from claims.sheet import ATTRIBUTIONS, DIRECTIONS
from claims.trees import CRITERIA

from . import alpha as alpha_mod
from . import config
from .evidence import Claim, Evidence
from .rq1 import OTHER, score

ERRORS = ("delete", "add", "swap_criterion", "flip_side", "move_grade", "split")
METRICS = ("precision", "recall", "f1", "direction_agreement", "side_agreement",
           "direction_alpha_nominal", "direction_alpha_ordinal", "attribution_agreement")
FALL, FLAT = "fall", "flat"
EXPECTED = {
    "delete": {FALL: ("recall", "f1"), FLAT: ("precision", "direction_agreement")},
    "add": {FALL: ("precision", "f1"), FLAT: ("recall",)},
    "swap_criterion": {FALL: ("precision", "recall", "f1"), FLAT: ()},
    "flip_side": {FALL: ("direction_agreement", "side_agreement", "direction_alpha_nominal",
                         "direction_alpha_ordinal"), FLAT: ("precision", "recall", "f1")},
    "move_grade": {FALL: ("direction_agreement", "direction_alpha_nominal", "direction_alpha_ordinal"),
                   FLAT: ("side_agreement", "precision", "recall", "f1")},
    "split": {FALL: ("precision", "f1"), FLAT: ("recall",)},
}
HOLDS, FAILS, UNDEFINED, NOT_TESTABLE = "holds", "fails", "undefined", "not testable"
VERDICTS = (HOLDS, FAILS, UNDEFINED, NOT_TESTABLE)
TOL = 1e-12

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None}
FLIP = {"hike_supporting": "cut_supporting", "cut_supporting": "hike_supporting",
        "leaning_hike": "leaning_cut", "leaning_cut": "leaning_hike"}
GRADE = {"hike_supporting": "leaning_hike", "leaning_hike": "hike_supporting",
         "cut_supporting": "leaning_cut", "leaning_cut": "cut_supporting"}


# --- the errors ------------------------------------------------------------------------------

def _with_direction(c: Claim, direction: str) -> Claim:
    return dataclasses.replace(c, direction=direction, direction_value=VALUE[direction])


def _has_side(c: Claim) -> bool:
    return c.criterion != OTHER and c.direction in FLIP


def free_sentences(claims: Sequence[Claim], sentences: dict[str, int]) -> list[tuple[str, int]]:
    """Every (document, sentence) no claim covers, under any criterion."""
    covered = {(c.document_id, s) for c in claims for s in c.sentences}
    return [(d, s) for d in sorted(sentences) for s in range(1, sentences[d] + 1)
            if (d, s) not in covered]


@dataclasses.dataclass
class Series:
    """One repeat of one error type: the units it can affect, in a random
    order, and how a copy with the first k of them changed is built."""
    units: int
    build: Callable[[int], list[Claim]]


def series(error: str, claims: list[Claim], sentences: dict[str, int],
           rng: np.random.Generator) -> Series:
    n = len(claims)
    if error == "delete":
        order = rng.permutation(n)

        def build(k):
            gone = set(order[:k].tolist())
            return [c for i, c in enumerate(claims) if i not in gone]
        return Series(n, build)

    if error == "add":
        free = free_sentences(claims, sentences)
        order = rng.permutation(len(free))
        crit = rng.integers(0, len(CRITERIA), len(free))
        dirs = rng.integers(0, len(DIRECTIONS), len(free))
        attrs = rng.integers(0, len(ATTRIBUTIONS), len(free))
        meeting = {c.document_id: c.meeting_id for c in claims}
        added = []
        for u in order.tolist():
            doc, s = free[u]
            added.append(Claim(f"added-{u}", doc, meeting.get(doc, ""), s, s, CRITERIA[crit[u]], "",
                               DIRECTIONS[dirs[u]], VALUE[DIRECTIONS[dirs[u]]], ATTRIBUTIONS[attrs[u]]))
        return Series(len(free), lambda k: list(claims) + added[:k])

    if error == "swap_criterion":
        idx = [i for i, c in enumerate(claims) if c.criterion in CRITERIA]
        order = rng.permutation(len(idx))
        new = {}
        for i in idx:
            others = [x for x in CRITERIA if x != claims[i].criterion]
            new[i] = others[rng.integers(0, len(others))]

        def build(k):
            hit = {idx[j] for j in order[:k].tolist()}
            return [dataclasses.replace(c, criterion=new[i]) if i in hit else c
                    for i, c in enumerate(claims)]
        return Series(len(idx), build)

    if error in ("flip_side", "move_grade"):
        change = FLIP if error == "flip_side" else GRADE
        idx = [i for i, c in enumerate(claims) if _has_side(c)]
        order = rng.permutation(len(idx))

        def build(k):
            hit = {idx[j] for j in order[:k].tolist()}
            return [_with_direction(c, change[c.direction]) if i in hit else c
                    for i, c in enumerate(claims)]
        return Series(len(idx), build)

    if error == "split":
        idx = [i for i, c in enumerate(claims) if c.last > c.first]
        order = rng.permutation(len(idx))

        def build(k):
            hit = {idx[j] for j in order[:k].tolist()}
            out = []
            for i, c in enumerate(claims):
                if i in hit:
                    out += [dataclasses.replace(c, claim_id=f"{c.claim_id}-s{s}", first=s, last=s)
                            for s in c.sentences]
                else:
                    out.append(c)
            return out
        return Series(len(idx), build)

    raise ValueError(f"error type {error!r}")


# --- scoring ---------------------------------------------------------------------------------

def _nan(v: Optional[float]) -> float:
    return np.nan if v is None else float(v)


def metrics(original: Evidence, copy: list[Claim]) -> dict[str, float]:
    """The metrics of one copy against the original; nan where undefined."""
    res = score(original, Evidence("copy", copy), CRITERIA)
    micro = res.micro
    direction_pairs = [(a.direction, b.direction) for a, b in res.matching.pairs if a.criterion != OTHER]
    graded = [(a, b) for a, b in direction_pairs
              if a != alpha_mod.NO_DIRECTION and b != alpha_mod.NO_DIRECTION]
    nominal = alpha_mod.from_coincidence(alpha_mod.pairs_matrix(direction_pairs, DIRECTIONS))
    ordinal = alpha_mod.from_coincidence(alpha_mod.pairs_matrix(graded, alpha_mod.GRADED),
                                         alpha_mod.ORDINAL)
    return {"precision": _nan(micro.precision), "recall": _nan(micro.recall), "f1": _nan(micro.f1),
            "direction_agreement": _nan(res.direction_agreement),
            "side_agreement": _nan(res.side_agreement),
            "direction_alpha_nominal": float(nominal), "direction_alpha_ordinal": float(ordinal),
            "attribution_agreement": _nan(res.attribution_agreement)}


def units_at(rate: int, n: int) -> int:
    return math.floor(rate * n / 100 + 0.5)


def run(original: Evidence, sentences: dict[str, int], rates: Optional[Sequence[int]] = None,
        repeats: Optional[int] = None, seed: Optional[int] = None) -> dict:
    """values[error][metric] is an array (rates, repeats); units[error] the
    number of units the type can affect. Rates, repeats and seed default
    to config.py."""
    rates = config.METRIC_RESPONSE_RATES if rates is None else rates
    repeats = config.METRIC_RESPONSE_REPEATS if repeats is None else repeats
    seed = config.SEED_METRIC_RESPONSE if seed is None else seed
    claims = list(original.claims)
    values, units = {}, {}
    for t, error in enumerate(ERRORS):
        arr = {m: np.full((len(rates), repeats), np.nan) for m in METRICS}
        for k in range(repeats):
            s = series(error, claims, sentences, np.random.default_rng([seed, t, k]))
            units[error] = s.units
            for r, rate in enumerate(rates):
                for m, v in metrics(original, s.build(units_at(rate, s.units))).items():
                    arr[m][r, k] = v
        values[error] = arr
    return {"rates": list(rates), "repeats": repeats, "seed": seed, "units": units, "values": values}


# --- the pass rule ---------------------------------------------------------------------------

def _means(arr: np.ndarray) -> list[Optional[float]]:
    out = []
    for row in arr:
        ok = row[~np.isnan(row)]
        out.append(float(ok.mean()) if len(ok) else None)
    return out


def judge(expectation: str, arr: np.ndarray) -> str:
    """The verdict of one cell; arr is (rates, repeats)."""
    means = [m for m in _means(arr) if m is not None]
    if not means:
        return UNDEFINED
    if expectation == FALL:
        if len(means) < 2:
            return UNDEFINED
        steady = all(b <= a + TOL for a, b in zip(means, means[1:]))
        return HOLDS if steady and means[-1] < means[0] - TOL else FAILS
    if expectation == FLAT:
        defined = arr[~np.isnan(arr)]
        first = next(row[~np.isnan(row)] for row in arr if (~np.isnan(row)).any())
        return HOLDS if np.all(np.abs(defined - first[0]) <= TOL) else FAILS
    raise ValueError(expectation)


def cells(result: dict) -> list[dict]:
    out = []
    for error in ERRORS:
        for expectation in (FALL, FLAT):
            for metric in EXPECTED[error][expectation]:
                units = result["units"][error]
                out.append({"error": error, "metric": metric, "expected": expectation,
                            "units": units,
                            "verdict": NOT_TESTABLE if units == 0 else
                            judge(expectation, result["values"][error][metric])})
    return out


def passed(cell_rows: list[dict]) -> bool:
    return all(c["verdict"] != FAILS for c in cell_rows)


def curves(result: dict) -> list[dict]:
    """One row per error type, metric and rate: the mean, min and max over
    the repeats where it is defined, and how many those are."""
    rows = []
    for error in ERRORS:
        for metric in METRICS:
            arr = result["values"][error][metric]
            for r, rate in enumerate(result["rates"]):
                ok = arr[r][~np.isnan(arr[r])]
                rows.append({"error": error, "metric": metric, "rate": rate,
                             "units": units_at(rate, result["units"][error]),
                             "defined": int(len(ok)),
                             "mean": float(ok.mean()) if len(ok) else None,
                             "min": float(ok.min()) if len(ok) else None,
                             "max": float(ok.max()) if len(ok) else None})
    return rows
