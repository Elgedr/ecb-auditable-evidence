"""The decision model and the rungs, on invented cases only (DESIGN.md §5.8)."""

import numpy as np
import pytest

from analysis import config, rungs
from analysis import decision as M
from analysis import draws as D
from analysis.evidence import Claim

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None}


def c(crit, direction, attr="journalist", s=1):
    return Claim("", "d", "m", s, s, crit, "L1.1", direction, VALUE.get(direction), attr)


@pytest.fixture(scope="module")
def d():
    return D.generate()


def acc(decision):
    return [decision.acceptability[a] for a in M.ALTERNATIVES]


def test_support():
    assert M.support(2) == (0, 0, 1) and M.support(-2) == (1, 0, 0)
    assert M.support(1) == (0, 0.5, 0.5) and M.support(-1) == (0.5, 0.5, 0)
    assert M.support(0) == (0, 1, 0)


def test_local_priorities_by_source_weight():
    claims = [c("A1", "hike_supporting", "ecb_institutional"), c("A1", "cut_supporting", "journalist"),
              c("A2", "no_direction"), c("other", "", s=2)]
    src = np.zeros((1, 7))
    src[0, M.ATTRIBUTIONS.index("ecb_institutional")] = 0.6
    src[0, M.ATTRIBUTIONS.index("journalist")] = 0.1
    lp = M.local_priorities(claims, src)
    assert lp.values[0, 0].tolist() == pytest.approx([0.1 / 0.7, 0, 0.6 / 0.7])
    assert lp.status["A1"] == M.DIRECTIONAL and lp.status["A2"] == M.UNINFORMED
    assert lp.status["A3"] == M.ABSENT
    assert lp.values[0, 1].tolist() == pytest.approx([1 / 3] * 3)
    assert lp.labels["A1"] == {"hike_supporting": 1, "cut_supporting": 1}
    assert "other" not in lp.labels


def test_one_unanimous_criterion(d):
    out = M.decide([c("A3", "hike_supporting"), c("A3", "hike_supporting", "external_named", 2)], "hike", d)
    assert acc(out) == [0, 0, 1]
    assert out.tie_share == 0
    assert out.leading == "A3" and out.contributions["A3"] == pytest.approx(2 / 3)
    assert out.equal_weights == {"cut": 0, "hold": 0, "hike": 1}


def test_every_criterion_flat(d):
    out = M.decide([c("B1", "no_direction")], "hold", d)
    assert acc(out) == pytest.approx([1 / 3] * 3)
    assert out.tie_share == 1
    assert out.rank_acceptability["hold"] == pytest.approx([1 / 3] * 3)
    assert out.leading == M.NONE
    assert out.status["B1"] == M.UNINFORMED


def test_hike_against_cut(d):
    out = M.decide([c("A1", "hike_supporting"), c("A2", "cut_supporting")], "hike", d)
    cut, hold, hike = acc(out)
    assert hold == 0
    assert hike == pytest.approx(0.5, abs=0.02) and cut == pytest.approx(0.5, abs=0.02)
    assert cut + hike == pytest.approx(1)
    # hike first exactly when A1 outweighs A2
    w = d.criterion_weights
    assert hike == pytest.approx((w[:, 0] > w[:, 1]).mean())


def test_leaning_compromise(d):
    out = M.decide([c("A1", "leaning_hike"), c("A2", "leaning_cut")], "hold", d)
    assert acc(out) == [0, 1, 0]
    assert out.tie_share == 0
    assert out.rank_acceptability["hold"] == [1, 0, 0]


def test_contribution_by_hand():
    # four draws: A1 (hike) outweighs B1 (cut) in three; the other 13 criteria share the rest
    w = np.array([[0.5, 0.2], [0.4, 0.1], [0.3, 0.2], [0.1, 0.3]])
    weights = np.zeros((4, 15))
    weights[:, 0] = w[:, 0]
    weights[:, 8] = w[:, 1]
    others = [i for i in range(15) if i not in (0, 8)]
    weights[:, others] = ((1 - w.sum(axis=1)) / 13)[:, None]
    d = D.Draws(weights, weights, weights, np.tile(D.rank_order_centroid(7), (4, 1)), np.full(4, 0.5))
    out = M.decide([c("A1", "hike_supporting"), c("B1", "cut_supporting")], "hike", d)
    assert out.acceptability["hike"] == 0.75 and out.acceptability["cut"] == 0.25
    # A1 at 1/3: cut wins every draw (B1 > 0), so hike falls to 0: contribution 0.75
    # B1 at 1/3: hike wins every draw: contribution 0.75 − 1 = −0.25
    assert out.contributions["A1"] == pytest.approx(0.75)
    assert out.contributions["B1"] == pytest.approx(-0.25)
    assert out.leading == "A1"
    assert out.pillar_contributions == pytest.approx({"A": 0.75, "B": -0.25, "C": 0.0})
    # central weights: the hike draws are the first three
    assert out.central_draws == {"cut": 1, "hold": 0, "hike": 3}
    assert out.central_weights["hike"]["A1"] == pytest.approx(0.4)
    assert out.central_weights["hold"] is None
    assert all(out.central_flagged.values())          # fewer than 500 draws each


def test_ties_share_ranks():
    s = np.array([[1.0, 1.0, 0.0], [0.2, 0.5, 0.3], [0.3, 0.3, 0.3]])
    r = M.rank(s)
    assert r.shares[0].tolist() == [[0.5, 0.5, 0], [0.5, 0.5, 0], [0, 0, 1]]
    assert r.shares[1].tolist() == [[0, 0, 1], [1, 0, 0], [0, 1, 0]]
    assert np.allclose(r.shares[2], 1 / 3)
    assert r.tie_first.tolist() == [True, False, True]
    assert np.allclose(r.shares.sum(axis=2), 1) and np.allclose(r.shares.sum(axis=1), 1)
    # within the tolerance counts as a tie
    assert M.rank(np.array([[0.5, 0.5 + 1e-13, 0]])).tie_first.tolist() == [True]


def test_central_weights_below_500_are_flagged(d):
    out = M.decide([c("A1", "hike_supporting"), c("A2", "cut_supporting")], "hike", d)
    assert out.central_draws["hike"] + out.central_draws["cut"] == pytest.approx(10_000)
    assert not out.central_flagged["hike"] and out.central_flagged["hold"]


# --- rungs and the Brier score -------------------------------------------------------------------

def test_brier_thesis_examples():
    assert rungs.brier({"cut": 0, "hold": 0.6, "hike": 0.4}, "hold") == pytest.approx(0.32)
    assert rungs.brier({"cut": 0.2, "hold": 0.6, "hike": 0.2}, "hold") == pytest.approx(0.24)
    assert rungs.brier(rungs.point("hold"), "hike") == 2
    assert rungs.brier(rungs.point("hike"), "hike") == 0


def test_poll_ties():
    p, m = rungs.poll(10, 10, 2)
    assert m == 2 and rungs.brier(p, "hold") == pytest.approx(0.5)
    assert rungs.brier(p, "hike") == pytest.approx(1.5)
    p, m = rungs.poll(5, 5, 5)
    assert m == 3 and rungs.brier(p, "cut") == pytest.approx(2 / 3)


def test_ladder():
    out = rungs.ladder(realised={"m1": "hike", "m2": "hold"}, previous={"m1": "hold", "m2": "hike"},
                       model={"2": {"m1": {"cut": 0, "hold": 0.6, "hike": 0.4}}},
                       sma={"m2": {"cut": 0.1, "hold": 0.9, "hike": 0}},
                       polls={"m1": (0, 10, 10), "m2": (0, 20, 1)})
    means = out["means"]
    assert means["1"] == {"meetings": 2, "mean": pytest.approx((2 + 0) / 2)}
    assert means["1b"]["mean"] == pytest.approx((2 + 2) / 2)
    assert means["2"] == {"meetings": 1, "mean": pytest.approx(0.36 + 0.36)}
    assert means["4"]["mean"] == pytest.approx(0.01 + 0.01)
    assert means["5"]["meetings"] == 2 and means["5_untied"]["meetings"] == 1
    assert means["5"]["mean"] == pytest.approx((0.5 + 0) / 2)


def test_distribution_is_checked():
    with pytest.raises(ValueError):
        rungs.brier({"cut": 0.5, "hold": 0.6, "hike": 0}, "hold")
    with pytest.raises(ValueError):
        rungs.point("raise")
