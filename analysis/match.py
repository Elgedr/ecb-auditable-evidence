"""The pairing of two arms' claims (DESIGN.md §4.1, D1, D2; tier 5 from analysis v3).

Within one document and criterion, two claims can pair if they share at least
one sentence. The pairs are chosen for the whole document and criterion at
once, in this order of priority:

  1. as many pairs as possible;
  2. as many shared sentences as possible;
  3. the earliest sentences;
  4. as many pairs with the same attribution type as possible;
  5. among claims still tied, as many pairs with the same direction as possible;
  6. the rest in row order.

Unpaired claims that share a sentence under different criteria are then paired
as criterion errors. What is left is a miss, or a claim of the compared arm
only. The same code pairs model against gold, coder against coder and run
against run.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterable

import networkx as nx

from .evidence import Claim

OTHER = "other"
MAX_ALTERNATIVES = 1_000_000       # direction_range enumerates; refuse rather than run for hours


@dataclass
class Matching:
    pairs: list[tuple[Claim, Claim]] = field(default_factory=list)            # same criterion
    criterion_errors: list[tuple[Claim, Claim]] = field(default_factory=list)
    misses: list[Claim] = field(default_factory=list)                         # reference only
    compared_only: list[Claim] = field(default_factory=list)
    same_span_groups: int = 0     # document-criterion groups where D2 can decide
    direction_groups: int = 0     # of those, groups with claims tied after tier 4 that differ in direction (tier 5)
    row_order_groups: int = 0     # of those, groups with claims tied on direction too (tier 6)
    # criterion -> (lowest, highest) direction agreements over the pairs the tier-4 ties allow
    direction_range: dict[str, tuple[int, int]] = field(default_factory=dict)


def shared(a: Claim, b: Claim) -> int:
    return max(0, min(a.last, b.last) - max(a.first, b.first) + 1)


def tie_key(c: Claim) -> tuple:
    """Claims tied after tier 4."""
    return (c.criterion, c.first, c.last, c.attribution_type)


def row_key(c: Claim) -> tuple:
    """Claims tied after tier 5: tier 6 (row order) decides between them."""
    return tie_key(c) + (c.direction,)


def weights(n: int, top: int) -> tuple[int, int, int, int, int]:
    """(W1, W2, W3, W4, W5) for at most n pairs on sentences 1..top. An edge
    weighs W1 + W2·shared + W3·(2·top + 1 − first_a − first_b) + W4·same_type
    + W5·same_direction; the tier-3 term is at least 1 and at most
    2·top − 1 per pair."""
    w5 = 1
    w4 = w5 * n + 1                                       # > every tier-5 total
    w3 = w4 * n + w5 * n + 1                              # > every tier-4 and tier-5 total
    w2 = w3 * n * 2 * top + w4 * n + w5 * n + 1           # > every tier-3, 4 and 5 total
    w1 = w2 * n * top + w3 * n * 2 * top + w4 * n + w5 * n + 1
    return w1, w2, w3, w4, w5


def key(pairs: Iterable[tuple[Claim, Claim]]) -> tuple[int, int, int, int, int]:
    """The order of the rule, tiers 1-5, as a tuple to compare: larger is better."""
    pairs = list(pairs)
    return (len(pairs), sum(shared(a, b) for a, b in pairs),
            -sum(a.first + b.first for a, b in pairs),
            sum(a.attribution_type == b.attribution_type for a, b in pairs),
            sum(a.direction == b.direction for a, b in pairs))


def _classes(claims: list[Claim], by_key: Callable[[Claim], tuple] = tie_key) -> list[list[int]]:
    """Indices of tied claims, each class in row order; singletons left out."""
    by = defaultdict(list)
    for i, c in enumerate(claims):
        by[by_key(c)].append(i)
    return [ix for ix in by.values() if len(ix) > 1]


def _row_order(ref: list[Claim], cmp: list[Claim], chosen: dict[int, int]) -> dict[int, int]:
    """Tier 6: within each class of either arm tied on direction too, the
    first claims in row order take the partners, in the partners' row
    order. Exchanging partners within such a class changes no tier-1-5
    total."""
    ref_classes, cmp_classes = _classes(ref, row_key), _classes(cmp, row_key)
    for _ in range(100):
        before = dict(chosen)
        for members in ref_classes:
            partners = sorted(chosen.pop(i) for i in members if i in chosen)
            chosen.update(zip(members, partners))
        inverse = {j: i for i, j in chosen.items()}
        for members in cmp_classes:
            partners = sorted(inverse.pop(j) for j in members if j in inverse)
            inverse.update(zip(members, partners))
        chosen = {i: j for j, i in inverse.items()}
        if chosen == before:
            return chosen
    raise RuntimeError("tier 6 did not settle")


def best(ref: list[Claim], cmp: list[Claim],
         allowed: Callable[[Claim, Claim], bool]) -> list[tuple[Claim, Claim]]:
    """The pairs the rule chooses between ref and cmp (each in row order),
    among allowed pairs that share a sentence; in reference row order.
    allowed must depend on the criteria only, so tied claims stay tied."""
    edges = [(i, j) for i, a in enumerate(ref) for j, b in enumerate(cmp)
             if shared(a, b) and allowed(a, b)]
    if not edges:
        return []
    n = min(len(ref), len(cmp))
    top = max(c.last for c in ref + cmp)
    w1, w2, w3, w4, w5 = weights(n, top)
    g = nx.Graph()
    g.add_nodes_from([("r", i) for i in range(len(ref))] + [("c", j) for j in range(len(cmp))])
    for i, j in edges:
        a, b = ref[i], cmp[j]
        g.add_edge(("r", i), ("c", j), weight=w1 + w2 * shared(a, b)
                   + w3 * (2 * top + 1 - a.first - b.first)
                   + w4 * (a.attribution_type == b.attribution_type)
                   + w5 * (a.direction == b.direction))
    chosen = {}
    for u, v in nx.max_weight_matching(g, maxcardinality=False):
        (_, i), (_, j) = (u, v) if u[0] == "r" else (v, u)
        chosen[i] = j
    chosen = _row_order(ref, cmp, chosen)
    return [(ref[i], cmp[chosen[i]]) for i in sorted(chosen)]


def direction_range(ref: list[Claim], cmp: list[Claim],
                    pairs: list[tuple[Claim, Claim]]) -> tuple[int, int]:
    """The lowest and highest number of pairs with the same direction over
    every pairing tiers 1-4 leave open: claims of one arm tied after tier 4
    exchange their places (paired or not). One document and criterion."""
    slot_ref = {id(a): k for k, (a, _) in enumerate(pairs)}
    slot_cmp = {id(b): k for k, (_, b) in enumerate(pairs)}
    # each varying class: the slots its members hold (None: unpaired) and their directions
    varying = []
    for claims, slot in ((ref, slot_ref), (cmp, slot_cmp)):
        for members in _classes(claims):
            dirs = [claims[i].direction for i in members]
            if len(set(dirs)) > 1:
                varying.append((claims is ref, [slot.get(id(claims[i])) for i in members], dirs))
    base_ref = [a.direction for a, _ in pairs]
    base_cmp = [b.direction for _, b in pairs]
    if not varying:
        n = sum(x == y for x, y in zip(base_ref, base_cmp))
        return n, n
    options = [sorted(set(itertools.permutations(dirs))) for _, _, dirs in varying]
    total = 1
    for o in options:
        total *= len(o)
    if total > MAX_ALTERNATIVES:
        raise RuntimeError(f"{total} alternative pairings: too many to enumerate")
    low, high = len(pairs) + 1, -1
    for choice in itertools.product(*options):
        r, c = list(base_ref), list(base_cmp)
        for (is_ref, slots, _), dirs in zip(varying, choice):
            target = r if is_ref else c
            for s, d in zip(slots, dirs):
                if s is not None:
                    target[s] = d
        n = sum(x == y for x, y in zip(r, c))
        low, high = min(low, n), max(high, n)
    return low, high


def match(ref: list[Claim], cmp: list[Claim]) -> Matching:
    """ref and cmp in each arm's row order."""
    out = Matching()
    order_r = {id(c): i for i, c in enumerate(ref)}
    order_m = {id(c): i for i, c in enumerate(cmp)}
    groups: dict[tuple[str, str], tuple[list, list]] = defaultdict(lambda: ([], []))
    for c in ref:
        groups[(c.document_id, c.criterion)][0].append(c)
    for c in cmp:
        groups[(c.document_id, c.criterion)][1].append(c)
    left: dict[str, tuple[list, list]] = defaultdict(lambda: ([], []))
    low, high = defaultdict(int), defaultdict(int)
    for (doc, crit), (r, m) in sorted(groups.items()):
        pairs = best(r, m, lambda a, b: True)
        out.pairs.extend(pairs)
        if r and m:
            same_span = [_same_span(r), _same_span(m)]
            out.same_span_groups += any(s for s, _, _ in same_span)
            out.direction_groups += any(d for _, d, _ in same_span)
            out.row_order_groups += any(t for _, _, t in same_span)
        if crit != OTHER and pairs:
            lo, hi = direction_range(r, m, pairs)
            low[crit] += lo
            high[crit] += hi
        paired_r = {id(a) for a, _ in pairs}
        paired_m = {id(b) for _, b in pairs}
        left[doc][0].extend(c for c in r if id(c) not in paired_r)
        left[doc][1].extend(c for c in m if id(c) not in paired_m)
    out.direction_range = {k: (low[k], high[k]) for k in sorted(low)}
    for doc, (r, m) in sorted(left.items()):
        r = sorted(r, key=lambda c: order_r[id(c)])
        m = sorted(m, key=lambda c: order_m[id(c)])
        errors = best(r, m, lambda a, b: a.criterion != b.criterion)
        out.criterion_errors.extend(errors)
        used_r = {id(a) for a, _ in errors}
        used_m = {id(b) for _, b in errors}
        out.misses.extend(c for c in r if id(c) not in used_r)
        out.compared_only.extend(c for c in m if id(c) not in used_m)
    return out


def _same_span(claims: list[Claim]) -> tuple[bool, bool, bool]:
    """(two claims share their sentences; two also share their attribution
    type and differ in direction; two share their direction too)."""
    spans = defaultdict(list)
    for c in claims:
        spans[(c.first, c.last)].append(c)
    multi = [cs for cs in spans.values() if len(cs) > 1]
    tied = [g for cs in multi for g in _group(cs, lambda c: c.attribution_type)]
    return (bool(multi), any(len({c.direction for c in cs}) > 1 for cs in tied),
            any(len({c.direction for c in cs}) < len(cs) for cs in tied))


def _group(claims: list[Claim], by: Callable[[Claim], object]) -> list[list[Claim]]:
    """Classes of more than one claim with the same by(c)."""
    out = defaultdict(list)
    for c in claims:
        out[by(c)].append(c)
    return [cs for cs in out.values() if len(cs) > 1]
