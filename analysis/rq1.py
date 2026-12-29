"""RQ1 scoring of one arm against another (DESIGN.md §4.2-4.4, D3, D4, D12).

score(reference, compared) pairs the claims of the two arms (match.py) and
returns:

* per criterion: precision, recall and F1, with Wilson 95% intervals; a
  criterion with fewer than 20 reference claims gets its counts only;
* overall: micro-F1 as the headline and macro-F1 beside it; `other` is counted
  apart;
* on pairs: the direction, side and attribution confusion matrices and
  agreement;
* the typology of discrepancies: misses, compared-only claims, and criterion,
  side, grade and attribution errors.

For model against gold, FN are the model's misses and FP its spurious claims.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from typing import Optional

from claims.sheet import ATTRIBUTIONS, DIRECTIONS
from claims.trees import CRITERIA

from . import config
from .evidence import Claim, Evidence, Exclusion
from .match import Matching, match, shared

Z = 1.959963984540054                     # two-sided 95%
OTHER = "other"
NONE = "none"                             # no claim in the other arm
SIDES = ("hike_side", "neutral", "cut_side", "no_direction")
NAMED_PAIRS = {"A1/A2": ("A1", "A2"), "A4/A8": ("A4", "A8"), "A5/A1": ("A5", "A1"),
               "A5/A2": ("A5", "A2"), "A5/A3": ("A5", "A3")}         # §7.2, fixed 26.10
ALL_PAIRS = len(CRITERIA) * (len(CRITERIA) - 1) // 2                  # 105


def pillar(criterion: str) -> str:
    return criterion[0]


WITHIN_PILLAR_PAIRS = sum(pillar(a) == pillar(b) for a, b in combinations(CRITERIA, 2))   # 39


def wilson(x: float, n: float, z: float = Z) -> Optional[tuple[float, float]]:
    """Wilson score interval for x successes in n; n need not be whole (D4)."""
    if n <= 0:
        return None
    p = x / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


@dataclass
class Scores:
    tp: int
    fp: int
    fn: int

    @property
    def n_reference(self) -> int:
        return self.tp + self.fn

    @property
    def n_compared(self) -> int:
        return self.tp + self.fp

    @property
    def precision(self) -> Optional[float]:
        return self.tp / self.n_compared if self.n_compared else None

    @property
    def recall(self) -> Optional[float]:
        return self.tp / self.n_reference if self.n_reference else None

    @property
    def f1_n(self) -> float:
        return self.tp + (self.fp + self.fn) / 2

    @property
    def f1(self) -> Optional[float]:
        return self.tp / self.f1_n if self.f1_n else None

    def intervals(self) -> dict:
        return {"precision": wilson(self.tp, self.n_compared), "recall": wilson(self.tp, self.n_reference),
                "f1": wilson(self.tp, self.f1_n)}


def side(direction: str) -> str:
    return {"hike_supporting": "hike_side", "leaning_hike": "hike_side", "neutral": "neutral",
            "leaning_cut": "cut_side", "cut_supporting": "cut_side"}.get(direction, "no_direction")


def steps(tree_path: str) -> list[tuple[str, str]]:
    return [tuple(s.strip().split(".", 1)) for s in tree_path.split(">") if s.strip()]


def parting_node(a: str, b: str) -> str:
    """The first node at which two tree paths take different branches."""
    sa, sb = steps(a), steps(b)
    for x, y in zip(sa, sb):
        if x != y:
            return x[0]
    if len(sa) != len(sb):
        return (sa if len(sa) > len(sb) else sb)[min(len(sa), len(sb))][0]
    return "same path"


def agreement(matrix: Counter) -> Optional[float]:
    n = sum(matrix.values())
    return sum(v for (a, b), v in matrix.items() if a == b) / n if n else None


def table(matrix: Counter, labels: tuple[str, ...]) -> list[list[int]]:
    """A confusion matrix as rows (reference) by columns (compared)."""
    return [[matrix[(a, b)] for b in labels] for a in labels]


@dataclass
class Result:
    reference: str
    compared: str
    matching: Matching
    per_criterion: dict[str, Scores] = field(default_factory=dict)       # the fifteen and other
    reported: tuple[str, ...] = ()          # criteria with at least 20 reference claims
    criterion_matrix: Counter = field(default_factory=Counter)          # (ref crit, cmp crit)
    direction_matrix: Counter = field(default_factory=Counter)
    side_matrix: Counter = field(default_factory=Counter)
    attribution_matrix: Counter = field(default_factory=Counter)
    direction_by_criterion: dict[str, Counter] = field(default_factory=dict)
    attribution_by_criterion: dict[str, Counter] = field(default_factory=dict)
    typology: Counter = field(default_factory=Counter)
    typology_by_criterion: dict[str, Counter] = field(default_factory=dict)
    parting_nodes: Counter = field(default_factory=Counter)             # (criterion, node)
    criterion_error_location: dict = field(default_factory=dict)
    exclusions: dict = field(default_factory=dict)
    split: int = 0              # reference claims overlapping two or more compared claims
    merged: int = 0             # compared claims overlapping two or more reference claims
    unverified: dict = field(default_factory=dict)

    @property
    def micro(self) -> Scores:
        s = [self.per_criterion[c] for c in self.reported]
        return Scores(sum(x.tp for x in s), sum(x.fp for x in s), sum(x.fn for x in s))

    @property
    def macro_f1(self) -> Optional[float]:
        f = [self.per_criterion[c].f1 for c in self.reported]
        return sum(f) / len(f) if f and None not in f else None

    @property
    def direction_agreement(self) -> Optional[float]:
        return agreement(self.direction_matrix)

    @property
    def direction_agreement_range(self) -> Optional[tuple[float, float]]:
        """The lowest and highest direction agreement the tier-5 ties allow."""
        n = sum(self.direction_matrix.values())
        if not n:
            return None
        lo = sum(v[0] for v in self.matching.direction_range.values())
        hi = sum(v[1] for v in self.matching.direction_range.values())
        return lo / n, hi / n

    @property
    def side_agreement(self) -> Optional[float]:
        return agreement(self.side_matrix)

    @property
    def attribution_agreement(self) -> Optional[float]:
        return agreement(self.attribution_matrix)


def _covering(c: Claim, exclusions: list[Exclusion]) -> Optional[str]:
    """The reason of the exclusion sharing most sentences with c (the
    earliest such on a tie), or None."""
    best, reason = 0, None
    for e in sorted(exclusions, key=lambda e: (e.first, e.last)):
        if e.document_id != c.document_id:
            continue
        n = len(set(c.sentences) & set(e.sentences))
        if n > best:
            best, reason = n, e.reason
    return reason


def _overlapping(c: Claim, others: dict) -> int:
    """others: claims by (document, criterion), from _by_group."""
    return sum(shared(c, o) > 0 for o in others.get((c.document_id, c.criterion), ()))


def _by_group(claims: list[Claim]) -> dict:
    out: dict = {}
    for c in claims:
        out.setdefault((c.document_id, c.criterion), []).append(c)
    return out


def _location(errors: list[tuple[Claim, Claim]]) -> dict:
    pairs = [frozenset((a.criterion, b.criterion)) for a, b in errors
             if a.criterion != OTHER and b.criterion != OTHER]
    n = len(pairs)
    named = {k: sum(p == frozenset(v) for p in pairs) for k, v in NAMED_PAIRS.items()}
    within = sum(len({pillar(c) for c in p}) == 1 for p in pairs)
    return {
        "n": n, "with_other": len(errors) - n,
        "named": named, "named_total": sum(named.values()),
        "named_share": sum(named.values()) / n if n else None,
        "named_expected": len(NAMED_PAIRS) / ALL_PAIRS,
        "within_pillar": within, "cross_pillar": n - within,
        "within_share": within / n if n else None,
        "within_expected": WITHIN_PILLAR_PAIRS / ALL_PAIRS,
    }


def criterion_set(reference: Evidence, min_claims: int = config.MIN_GOLD_CLAIMS) -> tuple[str, ...]:
    """The criteria with at least 20 claims in the reference arm (§7.2;
    on the double-coded subset), computed once and passed to every
    figure that uses it."""
    n = Counter(c.criterion for c in reference.claims)
    return tuple(c for c in CRITERIA if n[c] >= min_claims)


def score(reference: Evidence, compared: Evidence, criteria: tuple[str, ...]) -> Result:
    """criteria: the reported criteria, from criterion_set() on the reference arm."""
    unknown = set(criteria) - set(CRITERIA)
    if unknown:
        raise ValueError(f"not among the fifteen criteria: {sorted(unknown)}")
    m = match(reference.claims, compared.claims)
    res = Result(reference.name, compared.name, m,
                 unverified={reference.name: dict(reference.unverified),
                             compared.name: dict(compared.unverified)})
    tp, fp, fn = Counter(), Counter(), Counter()
    typ = {c: Counter() for c in (*CRITERIA, OTHER)}

    for a, b in m.pairs:
        crit = a.criterion
        tp[crit] += 1
        res.criterion_matrix[(crit, crit)] += 1
        res.attribution_matrix[(a.attribution_type, b.attribution_type)] += 1
        res.attribution_by_criterion.setdefault(crit, Counter())[(a.attribution_type, b.attribution_type)] += 1
        if a.attribution_type != b.attribution_type:
            typ[crit]["attribution_error"] += 1
        if crit == OTHER:
            continue
        res.direction_matrix[(a.direction, b.direction)] += 1
        res.side_matrix[(side(a.direction), side(b.direction))] += 1
        res.direction_by_criterion.setdefault(crit, Counter())[(a.direction, b.direction)] += 1
        if a.direction != b.direction:
            typ[crit]["side_error" if side(a.direction) != side(b.direction) else "grade_error"] += 1
            res.parting_nodes[(crit, parting_node(a.tree_path, b.tree_path))] += 1

    for a, b in m.criterion_errors:
        fn[a.criterion] += 1
        fp[b.criterion] += 1
        res.criterion_matrix[(a.criterion, b.criterion)] += 1
        typ[a.criterion]["criterion_error"] += 1
    for a in m.misses:
        fn[a.criterion] += 1
        res.criterion_matrix[(a.criterion, NONE)] += 1
        typ[a.criterion]["miss"] += 1
    for b in m.compared_only:
        fp[b.criterion] += 1
        res.criterion_matrix[(NONE, b.criterion)] += 1
        typ[b.criterion]["compared_only"] += 1

    res.per_criterion = {c: Scores(tp[c], fp[c], fn[c]) for c in (*CRITERIA, OTHER)}
    res.reported = tuple(c for c in CRITERIA if c in criteria)
    res.typology_by_criterion = typ
    for c in res.reported:          # the typology from the reported criteria
        res.typology.update(typ[c])
    res.criterion_error_location = _location(m.criterion_errors)

    on_ref = Counter(r for r in (_covering(b, reference.exclusions) for b in m.compared_only) if r)
    on_cmp = Counter(r for r in (_covering(a, compared.exclusions) for a in m.misses) if r)
    res.exclusions = {"compared_only_on_reference_exclusions": dict(on_ref),
                      "misses_on_compared_exclusions": dict(on_cmp)}
    by_ref, by_cmp = _by_group(reference.claims), _by_group(compared.claims)
    res.split = sum(_overlapping(a, by_cmp) >= 2 for a in reference.claims)
    res.merged = sum(_overlapping(b, by_ref) >= 2 for b in compared.claims)
    return res


DIRECTION_LABELS = tuple(DIRECTIONS)
ATTRIBUTION_LABELS = tuple(ATTRIBUTIONS)
CRITERION_LABELS = (*CRITERIA, OTHER, NONE)
