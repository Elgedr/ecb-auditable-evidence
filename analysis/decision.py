"""The decision model (DESIGN.md §5.1, §5.3).

Each directional claim with value v (from −2 to 2) gives support

    cut max(−v, 0)/2     hold 1 − |v|/2     hike max(v, 0)/2

A criterion's local priorities are the average support of its claims, weighted
by the source weight of each claim's attribution type. A criterion with no
directional claim gets 1/3 for each decision. In each draw, an alternative's
score is the weighted sum over the criteria; alternatives tied for first share
the rank.

Outputs per meeting and evidence set: the acceptabilities, the rank
acceptabilities, the central weights, the contribution of each criterion and
pillar, and the result with equal weights. Every meeting and evidence set uses
the same draws (draws.py).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Optional, Sequence

import numpy as np

from claims.sheet import ATTRIBUTIONS

from . import config
from .draws import Draws, rank_order_centroid
from .evidence import Claim

ALTERNATIVES = ("cut", "hold", "hike")
CRITERIA = config.CRITERION_ORDER
DIRECTIONAL, ABSENT, UNINFORMED = "directional", "absent", "uninformed"
NONE = "none"


def support(v: int) -> tuple[float, float, float]:
    """(cut, hold, hike) for a direction value v in −2..2."""
    return max(-v, 0) / 2, 1 - abs(v) / 2, max(v, 0) / 2


@dataclass
class Priorities:
    values: np.ndarray                      # (N, 15, 3), or (1, 15, 3) when no draw changes them
    status: dict[str, str]                  # criterion -> directional, absent, uninformed
    labels: dict[str, Counter]              # criterion -> direction labels of its claims


def local_priorities(claims: Sequence[Claim], source_by_type: np.ndarray,
                     support_fn: Callable[[int], tuple] = support,
                     leaning: Optional[np.ndarray] = None) -> Priorities:
    """source_by_type: (N, 7), the weight of each type in ATTRIBUTIONS order.
    leaning: (N,) values u in the leaning_sampled check: a leaning claim
    then gives u to its side and 1 − u to hold in each draw."""
    k, t = len(CRITERIA), len(ATTRIBUTIONS)
    sums = np.zeros((k, t, 3))              # support summed per criterion and type
    counts = np.zeros((k, t))
    lean = np.zeros((2, k, t))              # leaning claims to the cut and to the hike side
    labels = {c: Counter() for c in CRITERIA}
    for c in claims:
        if c.criterion not in labels:       # other
            continue
        labels[c.criterion][c.direction] += 1
        if c.direction_value is None:
            continue
        i, j = CRITERIA.index(c.criterion), ATTRIBUTIONS.index(c.attribution_type)
        counts[i, j] += 1
        if leaning is not None and abs(c.direction_value) == 1:
            lean[int(c.direction_value > 0), i, j] += 1
        else:
            sums[i, j] += support_fn(c.direction_value)
    status = {c: DIRECTIONAL if counts[i].sum() else (UNINFORMED if labels[c] else ABSENT)
              for i, c in enumerate(CRITERIA)}
    num = np.einsum("nt,ktj->nkj", source_by_type, sums)
    if leaning is not None:
        to_cut = np.einsum("nt,kt->nk", source_by_type, lean[0])
        to_hike = np.einsum("nt,kt->nk", source_by_type, lean[1])
        u = leaning[:, None]
        num = num + np.stack([u * to_cut, (1 - u) * (to_cut + to_hike), u * to_hike], axis=-1)
    den = np.einsum("nt,kt->nk", source_by_type, counts)
    with np.errstate(invalid="ignore", divide="ignore"):
        values = np.where(den[..., None] > 0, num / np.where(den > 0, den, 1)[..., None], 1 / 3)
    return Priorities(values, status, labels)


@dataclass
class Ranks:
    shares: np.ndarray        # (N, 3, 3): per draw, alternative × rank, rows summing to one
    tie_first: np.ndarray     # (N,) bool: two or more alternatives share the first rank

    @property
    def acceptability(self) -> np.ndarray:            # (3,)
        return self.shares[:, :, 0].mean(axis=0)

    @property
    def rank_acceptability(self) -> np.ndarray:       # (3, 3)
        return self.shares.mean(axis=0)


def scores(weights: np.ndarray, priorities: np.ndarray) -> np.ndarray:
    """(N, 3): Σ_k w_k · p_k(alternative) per draw."""
    return np.einsum("nk,nkj->nj", weights, np.broadcast_to(priorities, weights.shape + (3,)))


def rank(score: np.ndarray, tol: float = config.TIE_TOLERANCE) -> Ranks:
    """Alternatives within tol share their ranks equally."""
    n, a = score.shape
    diff = score[:, None, :] - score[:, :, None]       # [n, i, j] = s_j − s_i
    above = (diff > tol).sum(axis=2)                     # alternatives strictly better than i
    tied = (np.abs(diff) <= tol).sum(axis=2)             # i and those level with it
    r = np.arange(a)
    inside = (r[None, None, :] >= above[..., None]) & (r[None, None, :] < (above + tied)[..., None])
    shares = inside / tied[..., None]
    return Ranks(shares, (above == 0).sum(axis=1) > 1)


@dataclass
class Decision:
    acceptability: dict[str, float]
    rank_acceptability: dict[str, list[float]]          # alternative -> ranks 1, 2, 3
    tie_share: float
    central_weights: dict[str, Optional[dict[str, float]]]
    central_draws: dict[str, float]
    central_flagged: dict[str, bool]                     # below 500 draws: not interpreted
    realised: str
    contributions: dict[str, float]
    leading: str
    pillar_contributions: dict[str, float]
    equal_weights: dict[str, float]
    status: dict[str, str]
    labels: dict[str, dict[str, int]]
    local_priorities_mean: dict[str, list[float]] = field(default_factory=dict)


def _acceptability_of(weights: np.ndarray, priorities: np.ndarray, alt: int) -> float:
    return float(rank(scores(weights, priorities)).acceptability[alt])


IDEAL, DISTRIBUTIVE = "ideal", "distributive"


def decide(claims: Sequence[Claim], realised: str, d: Draws, weights: Optional[np.ndarray] = None,
           support_fn: Callable[[int], tuple] = support, source_by_type: Optional[np.ndarray] = None,
           leaning: Optional[np.ndarray] = None, mode: str = DISTRIBUTIVE) -> Decision:
    """The decision model on one meeting's evidence. The main specification
    takes the defaults; each §8.4 check changes one of them (variants.py):
    weights, the criterion weight draws (default d.criterion_weights);
    support_fn; source_by_type, (N or 1, 7) in ATTRIBUTIONS order (default
    the source-weight draws by rank); leaning, (N,) values u; mode, ideal
    divides each criterion's local priorities by their largest per draw."""
    weights = d.criterion_weights if weights is None else weights
    src = d.source_by_type(ATTRIBUTIONS) if source_by_type is None else source_by_type
    lp = local_priorities(claims, src, support_fn, leaning)
    pv = np.broadcast_to(lp.values, weights.shape + (3,)) if lp.values.shape[0] != 1 else lp.values
    if mode == IDEAL:
        pv = pv / pv.max(axis=-1, keepdims=True)
    elif mode != DISTRIBUTIVE:
        raise ValueError(f"mode {mode!r}")
    ranks = rank(scores(weights, pv))
    acc = ranks.acceptability
    alt = ALTERNATIVES.index(realised)

    first = ranks.shares[:, :, 0]                        # (N, 3)
    draws_first = first.sum(axis=0)
    central, flagged = {}, {}
    for i, a in enumerate(ALTERNATIVES):
        if draws_first[i] > 0:
            mean = (first[:, i:i + 1] * weights).sum(axis=0) / draws_first[i]
            mean = mean / mean.sum()        # 1 already for simplex draws; hypercube draws are not
            central[a] = dict(zip(CRITERIA, map(float, mean)))
        else:
            central[a] = None
        flagged[a] = bool(draws_first[i] < config.CENTRAL_WEIGHT_MIN_DRAWS)

    def without(members) -> float:
        p = np.array(pv, copy=True)
        for c in members:
            p[:, CRITERIA.index(c), :] = 1 / 3
        return _acceptability_of(weights, p, alt)

    contributions = {c: float(acc[alt] - without([c])) for c in CRITERIA}
    best = max(CRITERIA, key=lambda c: contributions[c])
    leading = best if contributions[best] > 0 else NONE
    pillars = {p: float(acc[alt] - without(members)) for p, members in config.PILLARS.items()}

    roc = rank_order_centroid(len(config.SOURCE_RANK))
    roc_by_type = np.array([[roc[config.SOURCE_RANK.index(t)] for t in ATTRIBUTIONS]])
    lp_eq = local_priorities(claims, roc_by_type, support_fn).values
    eq = rank(scores(np.full((1, len(CRITERIA)), 1 / len(CRITERIA)), lp_eq)).acceptability

    return Decision(
        acceptability=dict(zip(ALTERNATIVES, map(float, acc))),
        rank_acceptability={a: list(map(float, ranks.rank_acceptability[i])) for i, a in enumerate(ALTERNATIVES)},
        tie_share=float(ranks.tie_first.mean()),
        central_weights=central, central_draws=dict(zip(ALTERNATIVES, map(float, draws_first))),
        central_flagged=flagged, realised=realised, contributions=contributions, leading=leading,
        pillar_contributions=pillars, equal_weights=dict(zip(ALTERNATIVES, map(float, eq))),
        status=lp.status, labels={c: dict(v) for c, v in lp.labels.items()},
        local_priorities_mean={c: list(map(float, pv[:, i, :].mean(axis=0))) for i, c in enumerate(CRITERIA)})


def acceptability(claims: Sequence[Claim], d: Draws) -> dict[str, float]:
    """First-rank acceptabilities of the main specification only, without
    contributions or central weights: for checks that run the model many
    times (the coder mix). Equal to decide(...).acceptability."""
    lp = local_priorities(claims, d.source_by_type(ATTRIBUTIONS)).values
    return dict(zip(ALTERNATIVES, map(float, rank(scores(d.criterion_weights, lp)).acceptability)))
