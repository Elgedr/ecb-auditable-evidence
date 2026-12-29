"""The draws against their distributions (DESIGN.md §5.8)."""

import json
import math

import numpy as np
import pytest

from analysis import config
from analysis import draws as D


@pytest.fixture(scope="module")
def d():
    return D.generate()


def ks_p(x: np.ndarray, cdf) -> float:
    """Kolmogorov-Smirnov p-value (asymptotic) of a sample against a CDF."""
    x = np.sort(x)
    n = len(x)
    f = cdf(x)
    i = np.arange(1, n + 1)
    stat = max((i / n - f).max(), (f - (i - 1) / n).max())
    lam = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * stat
    return min(1.0, max(0.0, 2 * sum((-1) ** (k - 1) * math.exp(-2 * k * k * lam * lam)
                                     for k in range(1, 101))))


def beta1(b):
    """CDF of Beta(1, b)."""
    return lambda x: 1 - (1 - x) ** b


P_MIN = 0.001


def test_shapes_and_order(d):
    assert d.criterion_weights.shape == d.hypercube.shape == d.level_by_level.shape == (10_000, 15)
    assert d.source_weights.shape == (10_000, 7) and d.leaning.shape == (10_000,)
    assert np.allclose(d.criterion_weights.sum(axis=1), 1)
    assert np.allclose(d.level_by_level.sum(axis=1), 1)
    assert np.allclose(d.source_weights.sum(axis=1), 1)


def test_reproducible(d):
    again = D.generate()
    for a in D.ARRAYS:
        assert np.array_equal(getattr(d, a), getattr(again, a))


@pytest.mark.parametrize("k", range(15))
def test_flat_dirichlet_columns(d, k):
    col = d.criterion_weights[:, k]
    assert ks_p(col, beta1(14)) > P_MIN
    assert col.mean() == pytest.approx(1 / 15, abs=0.002)


@pytest.mark.parametrize("k", range(15))
def test_hypercube_columns(d, k):
    assert ks_p(d.hypercube[:, k], lambda x: x) > P_MIN


@pytest.mark.parametrize("pillar", ["A", "B", "C"])
def test_level_by_level(d, pillar):
    idx = [config.CRITERION_ORDER.index(c) for c in config.PILLARS[pillar]]
    sums = d.level_by_level[:, idx].sum(axis=1)
    assert ks_p(sums, beta1(2)) > P_MIN
    within = d.level_by_level[:, idx] / sums[:, None]
    # within a pillar of m criteria, each share is Beta(1, m − 1)
    for j in range(len(idx)):
        assert ks_p(within[:, j], beta1(len(idx) - 1)) > P_MIN


def test_source_weights(d):
    s = d.source_weights
    assert (np.diff(s, axis=1) <= 0).all()
    roc = D.rank_order_centroid(7)
    assert np.round(roc, 3).tolist() == [0.370, 0.228, 0.156, 0.109, 0.073, 0.044, 0.020]
    assert np.abs(s.mean(axis=0) - roc).max() < 0.005


def test_source_by_type(d):
    by = d.source_by_type(("journalist", "ecb_institutional"))
    assert np.array_equal(by[:, 1], d.source_weights[:, 0])
    assert np.array_equal(by[:, 0], d.source_weights[:, 6])


def test_leaning(d):
    assert ks_p(d.leaning, lambda x: x) > P_MIN


def test_the_three_criterion_draws_use_fresh_generators(d):
    # the same seed, a fresh generator each: the first Dirichlet draw comes first in both
    g = np.random.default_rng(config.SEED_CRITERION_WEIGHTS)
    assert np.array_equal(g.dirichlet(np.ones(15), 3), d.criterion_weights[:3])
    assert np.array_equal(np.random.default_rng(63).random((3, 15)), d.hypercube[:3])


def test_ks_detects_a_wrong_distribution(d):
    assert ks_p(d.hypercube[:, 0] ** 2, lambda x: x) < P_MIN


def test_write_once_and_load(tmp_path):
    small = D.generate(50)
    digests = D.write(tmp_path, small, {"commit": "test"})
    assert set(digests) == {D.NPZ, D.CSV}
    with pytest.raises(FileExistsError):
        D.write(tmp_path, small, {"commit": "test"})
    loaded = D.load(tmp_path)
    assert np.array_equal(loaded.criterion_weights, small.criterion_weights)
    rows = (tmp_path / D.FOLDER / D.CSV).read_text().splitlines()
    assert rows[0].split(",") == list(config.CRITERION_ORDER)
    assert np.array_equal(np.array([[float(x) for x in r.split(",")] for r in rows[1:]]),
                          small.criterion_weights)              # exact for R
    with open(tmp_path / D.FOLDER / D.CSV, "a") as f:
        f.write("\n")
    with pytest.raises(ValueError):
        D.load(tmp_path)


def test_content_hashes(tmp_path):
    small = D.generate(50)
    D.write(tmp_path, small, {"commit": "test"})
    manifest = json.loads((tmp_path / D.FOLDER / D.MANIFEST).read_text())
    assert manifest["arrays"] == D.content_hashes(small)
    assert manifest["arrays"]["source_weights"]["shape"] == [50, 7]
    # rewriting the .npz changes its file hash, not its content hashes
    np.savez(tmp_path / D.FOLDER / D.NPZ, **{a: getattr(small, a) for a in D.ARRAYS})
    assert D.content_hashes(D.Draws(**dict(np.load(tmp_path / D.FOLDER / D.NPZ)))) == manifest["arrays"]


def test_content_hashes_known_values(d):
    # Claude chat's independent regeneration (Linux, numpy 2.2.3), first 16 hex digits
    expected = {"criterion_weights": "f512c28ab0ce2497", "hypercube": "e89145f5b72aef23",
                "level_by_level": "5e1a8ebb84d8d0f6", "source_weights": "2f08ff4d26cd13ad",
                "leaning": "f4021c5e07816858"}
    assert {a: h["sha256"][:16] for a, h in D.content_hashes(d).items()} == expected
