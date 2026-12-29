"""Krippendorff's α, its document bootstrap, and the comparisons on the
double-coded subset (predictions rows 16, 19; DESIGN.md §4.5, §4.6).

α is computed from the coincidence matrix (Krippendorff 2004, ch. 11) in three
ways: for criteria (one yes-or-no variable per criterion over every sentence),
for direction on paired claims (nominal on six labels, ordinal on the five
graded ones) and for attribution (nominal).

The bootstrap resamples documents: 10,000 replicates, the same for every
figure, so differences are paired. α is judged on the lower bound of its 95%
interval: reliable from 0.800, tentative from 0.667.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Iterable, Optional, Sequence

import numpy as np

from claims.sheet import ATTRIBUTIONS, DIRECTIONS
from claims.trees import CRITERIA

from . import config
from .evidence import Claim, Evidence
from .match import Matching, match

NOMINAL, ORDINAL = "nominal", "ordinal"
NO_DIRECTION = "no_direction"
GRADED = ("cut_supporting", "leaning_cut", "neutral", "leaning_hike", "hike_supporting")   # in order
OTHER = "other"


# --- α ---------------------------------------------------------------------------------------

def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def coincidence(units: Iterable[Sequence], labels: Sequence) -> np.ndarray:
    """The coincidence matrix of units, each the values the coders gave it
    (None or nan where a coder gave none). Units with fewer than two
    values are not pairable and are left out."""
    index = {v: i for i, v in enumerate(labels)}
    o = np.zeros((len(labels), len(labels)))
    for values in units:
        vals = [index[v] for v in values if not _missing(v)]
        m = len(vals)
        if m < 2:
            continue
        for i in range(m):
            for j in range(m):
                if i != j:
                    o[vals[i], vals[j]] += 1 / (m - 1)
    return o


def delta2(n: np.ndarray, metric: str) -> np.ndarray:
    """δ² for the values' totals n (..., K), labels in their order."""
    k = n.shape[-1]
    if metric == NOMINAL:
        return np.broadcast_to(1.0 - np.eye(k), n.shape[:-1] + (k, k))
    if metric == ORDINAL:
        cum = np.cumsum(n, axis=-1)
        r = np.arange(k)
        lo, hi = np.minimum.outer(r, r), np.maximum.outer(r, r)
        between = cum[..., hi] - cum[..., lo] + n[..., lo]        # Σ n_g from the lower to the higher
        return (between - (n[..., :, None] + n[..., None, :]) / 2) ** 2
    raise ValueError(f"metric {metric!r}")


def from_coincidence(o: np.ndarray, metric: str = NOMINAL) -> np.ndarray:
    """α for a coincidence matrix (..., K, K); nan where α is not defined
    (no pairable values, or every value the same)."""
    o = np.asarray(o, dtype=float)
    nc = o.sum(axis=-1)
    n = nc.sum(axis=-1)
    d2 = delta2(nc, metric)
    observed = (o * d2).sum(axis=(-2, -1))
    expected = np.einsum("...c,...k,...ck->...", nc, nc, d2)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(expected > 0, 1 - (n - 1) * observed / np.where(expected > 0, expected, 1),
                        np.nan)


def alpha(units: Iterable[Sequence], labels: Sequence, metric: str = NOMINAL) -> Optional[float]:
    a = float(from_coincidence(coincidence(units, labels), metric))
    return None if math.isnan(a) else a


def pairs_matrix(pairs: Iterable[tuple], labels: Sequence) -> np.ndarray:
    """The coincidence matrix of two coders' values, one pair per unit."""
    index = {v: i for i, v in enumerate(labels)}
    o = np.zeros((len(labels), len(labels)))
    for a, b in pairs:
        o[index[a], index[b]] += 1
        o[index[b], index[a]] += 1
    return o


# --- the document bootstrap ------------------------------------------------------------------

@dataclass
class Measure:
    """A figure computed from per-document arrays that add up over documents."""
    per_doc: dict[str, np.ndarray]
    fn: Callable[[np.ndarray], np.ndarray]          # (..., *shape) -> (...)
    is_alpha: bool = False


@dataclass
class Estimate:
    value: Optional[float]
    low: Optional[float]
    high: Optional[float]
    undefined: float                  # share of replicates where the figure is not defined
    below: Optional[float] = None     # α: share of replicates below 0.667
    verdict: Optional[str] = None     # α: reliable, tentative, unreliable


def resamples(documents: Sequence[str], replicates: int = config.BOOTSTRAP_REPLICATES,
              seed: int = config.SEED_BOOTSTRAP) -> np.ndarray:
    """(replicates, documents): how often each document is drawn in each
    replicate. The documents in the order given (sorted by the callers)."""
    d = len(documents)
    if not d:
        raise ValueError("no documents to resample")
    idx = np.random.default_rng(seed).integers(0, d, size=(replicates, d))
    flat = idx + np.arange(replicates)[:, None] * d
    return np.bincount(flat.ravel(), minlength=replicates * d).reshape(replicates, d)


def _stack(m: Measure, documents: Sequence[str]) -> np.ndarray:
    return np.stack([m.per_doc[d] for d in documents])


def _replicates(m: Measure, documents: Sequence[str], counts: np.ndarray) -> np.ndarray:
    arr = _stack(m, documents)
    return np.asarray(m.fn(np.tensordot(counts, arr, axes=(1, 0))), dtype=float)


def _value(m: Measure, documents: Sequence[str]) -> Optional[float]:
    v = float(m.fn(_stack(m, documents).sum(axis=0)))
    return None if math.isnan(v) else v


def verdict(low: Optional[float]) -> Optional[str]:
    if low is None:
        return None
    return ("reliable" if low >= config.ALPHA_RELIABLE else
            "tentative" if low >= config.ALPHA_TENTATIVE else "unreliable")


def _summarise(value, reps: np.ndarray, is_alpha: bool) -> Estimate:
    ok = reps[np.isfinite(reps)]
    undefined = 1 - len(ok) / len(reps)
    low, high = (None, None) if not len(ok) else map(float, np.percentile(ok, [2.5, 97.5]))
    out = Estimate(value, low, high, undefined)
    if is_alpha:
        out.below = float((ok < config.ALPHA_TENTATIVE).mean()) if len(ok) else None
        out.verdict = verdict(low)
    return out


def estimate(m: Measure, documents: Sequence[str], counts: np.ndarray) -> Estimate:
    return _summarise(_value(m, documents), _replicates(m, documents, counts), m.is_alpha)


def difference(m1: Measure, m2: Measure, documents: Sequence[str], counts: np.ndarray) -> Estimate:
    """m1 − m2, with the interval from the same resamples (paired)."""
    v1, v2 = _value(m1, documents), _value(m2, documents)
    value = None if v1 is None or v2 is None else v1 - v2
    return _summarise(value, _replicates(m1, documents, counts) - _replicates(m2, documents, counts),
                      False)


def _ratio(x: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(x[..., 1] > 0, x[..., 0] / np.where(x[..., 1] > 0, x[..., 1], 1), np.nan)


def _f1(x: np.ndarray) -> np.ndarray:
    n = x[..., 0] + (x[..., 1] + x[..., 2]) / 2
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(n > 0, x[..., 0] / np.where(n > 0, n, 1), np.nan)


def _precision(x: np.ndarray) -> np.ndarray:
    return _ratio(np.stack([x[..., 0], x[..., 0] + x[..., 1]], axis=-1))


def _recall(x: np.ndarray) -> np.ndarray:
    return _ratio(np.stack([x[..., 0], x[..., 0] + x[..., 2]], axis=-1))


def lowest(values: Sequence[Optional[float]], reps: Sequence[np.ndarray]) -> Estimate:
    """The lowest of several α: the minimum of the values, and an
    interval from the minimum in each replicate (over the α defined there)."""
    defined = [v for v in values if v is not None]
    return _summarise(min(defined) if defined else None, _lowest_reps(reps), True)


# --- the uses of row 92 ----------------------------------------------------------------------

def _coverage(claims: Iterable[Claim], sentences: dict[str, int], criteria: Sequence[str]) -> dict:
    """(document, criterion) -> boolean array over the sentences 1..n."""
    out = {}
    for c in claims:
        if c.criterion not in criteria:
            continue
        n = sentences[c.document_id]
        if c.last > n:
            raise ValueError(f"a claim reaches sentence {c.last} of a document with {n}")
        arr = out.setdefault((c.document_id, c.criterion), np.zeros(n, dtype=bool))
        arr[c.first - 1:c.last] = True
    return out


def criterion_units(a: Iterable[Claim], b: Iterable[Claim], sentences: dict[str, int],
                    criteria: Sequence[str], keep: Optional[dict] = None) -> dict[str, np.ndarray]:
    """Per document, the coincidence matrices (criteria, 2, 2) of the
    binary criterion variables over its sentences. keep: (document,
    criterion) -> boolean array of the sentences to use (default all)."""
    ca, cb = _coverage(a, sentences, criteria), _coverage(b, sentences, criteria)
    out = {}
    for doc, n in sentences.items():
        o = np.zeros((len(criteria), 2, 2))
        for k, crit in enumerate(criteria):
            x = ca.get((doc, crit), np.zeros(n, dtype=bool))
            y = cb.get((doc, crit), np.zeros(n, dtype=bool))
            use = keep[(doc, crit)] if keep is not None else np.ones(n, dtype=bool)
            x, y = x[use].astype(int), y[use].astype(int)
            np.add.at(o[k], (x, y), 1)
            np.add.at(o[k], (y, x), 1)
        out[doc] = o
    return out


def _per_doc(documents: Sequence[str], items: Iterable[tuple[str, tuple]], shape, fill) -> dict:
    out = {d: np.zeros(shape) for d in documents}
    for doc, item in items:
        fill(out[doc], item)
    return out


def _pairs_by_doc(pairs, documents, labels, value) -> dict[str, np.ndarray]:
    index = {v: i for i, v in enumerate(labels)}

    def fill(o, ab):
        i, j = index[value(ab[0])], index[value(ab[1])]
        o[i, j] += 1
        o[j, i] += 1
    return _per_doc(documents, ((a.document_id, (a, b)) for a, b in pairs), (len(labels),) * 2, fill)


def _agree_by_doc(pairs, documents, value) -> dict[str, np.ndarray]:
    def fill(x, ab):
        x[0] += value(ab[0]) == value(ab[1])
        x[1] += 1
    return _per_doc(documents, ((a.document_id, (a, b)) for a, b in pairs), 2, fill)


ALPHA_MEASURES = ("direction_alpha_nominal", "direction_alpha_ordinal", "attribution_alpha")


def pair_measures(pairs: list[tuple[Claim, Claim]], documents: Sequence[str],
                  direction_pairs: Optional[list] = None,
                  attribution_pairs: Optional[list] = None) -> dict[str, Measure]:
    """Direction and attribution agreement and α on paired claims."""
    direction_pairs = [(a, b) for a, b in (pairs if direction_pairs is None else direction_pairs)
                       if a.criterion != OTHER]
    graded = [(a, b) for a, b in direction_pairs
              if a.direction != NO_DIRECTION and b.direction != NO_DIRECTION]
    attribution_pairs = pairs if attribution_pairs is None else attribution_pairs
    d, at = (lambda c: c.direction), (lambda c: c.attribution_type)
    return {
        "direction_agreement": Measure(_agree_by_doc(direction_pairs, documents, d), _ratio),
        "direction_alpha_nominal": Measure(_pairs_by_doc(direction_pairs, documents, DIRECTIONS, d),
                                           lambda o: from_coincidence(o, NOMINAL), True),
        "direction_alpha_ordinal": Measure(_pairs_by_doc(graded, documents, GRADED, d),
                                           lambda o: from_coincidence(o, ORDINAL), True),
        "attribution_agreement": Measure(_agree_by_doc(attribution_pairs, documents, at), _ratio),
        "attribution_alpha": Measure(_pairs_by_doc(attribution_pairs, documents, ATTRIBUTIONS, at),
                                     lambda o: from_coincidence(o, NOMINAL), True),
    }


def criterion_measures(units: dict[str, np.ndarray], criteria: Sequence[str]) -> dict[str, Measure]:
    """Criterion α for each reported criterion."""
    return {f"criterion_alpha_{c}": Measure({d: o[k] for d, o in units.items()},
                                            lambda o: from_coincidence(o, NOMINAL), True)
            for k, c in enumerate(criteria)}


def prf_measures(m: Matching, documents: Sequence[str], criteria: Sequence[str]) -> dict[str, Measure]:
    """Pooled P, R and F1 over the criteria given; per document TP, FP, FN."""
    def fill(x, item):
        x[item] += 1
    items = [(a.document_id, 0) for a, _ in m.pairs if a.criterion in criteria]
    items += [(b.document_id, 1) for _, b in m.criterion_errors if b.criterion in criteria]
    items += [(b.document_id, 1) for b in m.compared_only if b.criterion in criteria]
    items += [(a.document_id, 2) for a, _ in m.criterion_errors if a.criterion in criteria]
    items += [(a.document_id, 2) for a in m.misses if a.criterion in criteria]
    per_doc = _per_doc(documents, items, 3, fill)
    return {"precision": Measure(per_doc, _precision), "recall": Measure(per_doc, _recall),
            "f1": Measure(per_doc, _f1)}


def criterion_counts(ref: Evidence, cmp: Evidence, sentences: dict[str, int],
                     criteria: Sequence[str]) -> dict[str, dict]:
    """For the criteria outside the reported set: claim counts and the 2 × 2
    confusion matrix of sentences (reference rows, compared columns)."""
    others = [c for c in CRITERIA if c not in criteria]
    ca, cb = _coverage(ref.claims, sentences, others), _coverage(cmp.claims, sentences, others)
    out = {}
    for crit in others:
        matrix = np.zeros((2, 2), dtype=int)
        for doc, n in sentences.items():
            x = ca.get((doc, crit), np.zeros(n, dtype=bool)).astype(int)
            y = cb.get((doc, crit), np.zeros(n, dtype=bool)).astype(int)
            np.add.at(matrix, (x, y), 1)
        out[crit] = {"reference_claims": sum(c.criterion == crit for c in ref.claims),
                     "compared_claims": sum(c.criterion == crit for c in cmp.claims),
                     "sentences": matrix.tolist()}
    return out


def compare(ref: Evidence, cmp: Evidence, sentences: dict[str, int],
            criteria: Sequence[str]) -> tuple[Matching, dict[str, Measure]]:
    """Every figure of one comparison on one document set (all claims).
    criteria: the reported criteria (rq1.criterion_set on the reference)."""
    documents = sorted(sentences)
    m = match(ref.claims, cmp.claims)
    measures = {**prf_measures(m, documents, criteria), **pair_measures(m.pairs, documents),
                **criterion_measures(criterion_units(ref.claims, cmp.claims, sentences, criteria),
                                     criteria)}
    return m, measures


# --- the double-coded subset: three comparisons (§4.6) ---------------------------------------

COMPARISONS = ("author_second", "model_author", "model_second")
DIFFERENCES = (("model_author", "author_second"), ("model_second", "author_second"),
               ("model_author", "model_second"))
UNIT_CRITERIA = (*CRITERIA, OTHER)        # units for deciding which claims lie on agreed units


@dataclass
class Agreed:
    """What the two coders agree on. A unit is one sentence under
    one criterion; the coders agree on it if both have a claim covering
    that sentence under that criterion, or neither has."""
    units: dict            # (document, criterion) -> boolean array: agreed sentences
    direction: set         # ids of claims (either coder) paired with the same direction label
    attribution: set       # ... with the same attribution type

    def on_agreed_units(self, c: Claim) -> bool:
        return bool(self.units[(c.document_id, c.criterion)][c.first - 1:c.last].all())


def agreed(author: Evidence, second: Evidence, sentences: dict[str, int]) -> Agreed:
    m = match(author.claims, second.claims)
    ca = _coverage(author.claims, sentences, UNIT_CRITERIA)
    cs = _coverage(second.claims, sentences, UNIT_CRITERIA)
    units = {}
    for doc, n in sentences.items():
        for crit in UNIT_CRITERIA:
            none = np.zeros(n, dtype=bool)
            units[(doc, crit)] = ca.get((doc, crit), none) == cs.get((doc, crit), none)
    same_d = [p for p in m.pairs if p[0].direction == p[1].direction]
    same_a = [p for p in m.pairs if p[0].attribution_type == p[1].attribution_type]
    return Agreed(units, {id(x) for p in same_d for x in p}, {id(x) for p in same_a for x in p})


def agreed_comparison(ag: Agreed, coder: Evidence, model: Evidence, sentences: dict[str, int],
                      criteria: Sequence[str]) -> tuple[dict[str, Measure], dict[str, int]]:
    """The model against one coder on the agreed units: claims of either arm
    are scored only where every sentence they cover is an agreed unit for
    their criterion (the others are left out and counted). P, R and F1 on
    those claims; direction on pairs whose coder claim the other coder gave
    the same label, attribution the same type; criterion α on the agreed
    sentences."""
    documents = sorted(sentences)
    ref = [c for c in coder.claims if ag.on_agreed_units(c)]
    cmp = [c for c in model.claims if ag.on_agreed_units(c)]
    left_out = {"coder": len(coder.claims) - len(ref), "model": len(model.claims) - len(cmp)}
    m = match(ref, cmp)
    measures = {
        **prf_measures(m, documents, criteria),
        **pair_measures(m.pairs, documents,
                        direction_pairs=[(a, b) for a, b in m.pairs if id(a) in ag.direction],
                        attribution_pairs=[(a, b) for a, b in m.pairs if id(a) in ag.attribution]),
        **criterion_measures(criterion_units(coder.claims, model.claims, sentences, criteria,
                                             ag.units), criteria),
    }
    return measures, left_out


def _restrict(ev: Evidence, documents: set[str]) -> Evidence:
    return Evidence(ev.name, [c for c in ev.claims if c.document_id in documents],
                    [e for e in ev.exclusions if e.document_id in documents], ev.unverified,
                    ev.unverified_exclusions)


def _is_alpha(name: str) -> bool:
    return name.startswith("criterion_alpha_") or name in ALPHA_MEASURES


def three_way(author: Evidence, second: Evidence, model: Evidence, sentences: dict[str, int],
              criteria: Sequence[str], replicates: int = config.BOOTSTRAP_REPLICATES,
              seed: int = config.SEED_BOOTSTRAP) -> dict:
    """Author–second coder (the human benchmark), model–author (RQ1) and
    model–second coder on the double-coded documents (sentences: document
    -> sentence count). criteria: the reported criteria, from
    rq1.criterion_set on the author's double-coded claims; the
    others get counts and a confusion matrix only. For each comparison,
    on all claims and on the agreed units: P, R, F1, agreement, α and the
    lowest α; and the differences with paired intervals."""
    docs = set(sentences)
    author, second, model = (_restrict(e, docs) for e in (author, second, model))
    documents = sorted(docs)
    counts = resamples(documents, replicates, seed)

    ag = agreed(author, second, sentences)
    agreed_ma, left_ma = agreed_comparison(ag, author, model, sentences, criteria)
    agreed_ms, left_ms = agreed_comparison(ag, second, model, sentences, criteria)
    measures = {
        "all": {"author_second": compare(author, second, sentences, criteria)[1],
                "model_author": compare(author, model, sentences, criteria)[1],
                "model_second": compare(second, model, sentences, criteria)[1]},
        "agreed": {"model_author": agreed_ma, "model_second": agreed_ms},
    }
    out = {"documents": len(documents), "replicates": replicates, "seed": seed,
           "criteria": tuple(criteria), "estimates": {}, "differences": {},
           "agreed_left_out": {"model_author": left_ma, "model_second": left_ms},
           "criterion_counts": {
               "author_second": criterion_counts(author, second, sentences, criteria),
               "model_author": criterion_counts(author, model, sentences, criteria),
               "model_second": criterion_counts(second, model, sentences, criteria)}}
    for scope, comps in measures.items():
        values = {c: {k: _value(v, documents) for k, v in ms.items()} for c, ms in comps.items()}
        reps = {c: {k: _replicates(v, documents, counts) for k, v in ms.items()}
                for c, ms in comps.items()}
        for c in comps:
            alphas = [k for k in comps[c] if _is_alpha(k)]
            low = lowest([values[c][k] for k in alphas], [reps[c][k] for k in alphas])
            values[c]["alpha_lowest"] = low.value
            reps[c]["alpha_lowest"] = _lowest_reps([reps[c][k] for k in alphas])
        out["estimates"][scope] = {
            c: {k: _summarise(values[c][k], reps[c][k], _is_alpha(k) or k == "alpha_lowest")
                for k in values[c]} for c in comps}
        out["differences"][scope] = {
            f"{x} - {y}": {k: _summarise(None if values[x][k] is None or values[y][k] is None
                                         else values[x][k] - values[y][k],
                                         reps[x][k] - reps[y][k], False)
                           for k in values[x] if k in values[y]}
            for x, y in DIFFERENCES if x in comps and y in comps}
    return out


def _lowest_reps(reps: Sequence[np.ndarray]) -> np.ndarray:
    """The minimum in each replicate over the α defined there."""
    stack = np.stack(reps)
    with np.errstate(invalid="ignore"):
        return np.where(np.all(np.isnan(stack), axis=0), np.nan,
                        np.min(np.where(np.isnan(stack), np.inf, stack), axis=0))
