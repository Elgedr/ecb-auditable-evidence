"""α and its bootstrap, on invented data only."""

import random

import numpy as np
import pytest

krippendorff = pytest.importorskip("krippendorff")

from analysis import alpha as A
from analysis.evidence import Claim, Evidence
from registry.analyses import krippendorff_alpha as registry_alpha

N = None

# Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", section A:
# binary data, two observers, no missing data (α = 0.095)
BINARY = [[0, 1, 0, 0, 0, 0, 0, 0, 1, 0],
          [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]]
# section C: four observers, values 1-5, missing data (nominal α = 0.743, ordinal 0.815)
FOUR = [[1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N],
        [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3],
        [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N],
        [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]]


def units(coders):
    return list(zip(*coders))


def test_published_binary():
    assert round(A.alpha(units(BINARY), (0, 1)), 3) == 0.095
    # the paper's own arithmetic: 1 − (20 − 1) · 4 / (14 · 6)
    assert A.alpha(units(BINARY), (0, 1)) == pytest.approx(1 - 19 * 4 / (14 * 6))


def test_published_four_observers():
    assert round(A.alpha(units(FOUR), (1, 2, 3, 4, 5), A.NOMINAL), 3) == 0.743
    assert round(A.alpha(units(FOUR), (1, 2, 3, 4, 5), A.ORDINAL), 3) == 0.815
    # unit 12 has one value only: not pairable
    o = A.coincidence(units(FOUR), (1, 2, 3, 4, 5))
    assert o.sum() == pytest.approx(40)


def _nan(coders):
    return [[np.nan if v is None else v for v in row] for row in coders]


@pytest.mark.parametrize("seed", range(40))
def test_against_the_package(seed):
    rnd = random.Random(seed)
    k, n = rnd.randint(2, 5), rnd.randint(5, 40)
    values = list(range(1, rnd.randint(2, 6) + 1))
    coders = [[rnd.choice(values) if rnd.random() > 0.2 else None for _ in range(n)] for _ in range(k)]
    for metric in (A.NOMINAL, A.ORDINAL):
        ours = A.alpha(units(coders), values, metric)
        try:
            theirs = krippendorff.alpha(reliability_data=_nan(coders), level_of_measurement=metric,
                                        value_domain=values)
        except ValueError:          # the package refuses data with a single value
            assert ours is None
            continue
        if ours is None:
            assert np.isnan(theirs)
        else:
            assert ours == pytest.approx(theirs, abs=1e-9)


@pytest.mark.parametrize("seed", range(40))
def test_against_the_registry_alpha(seed):
    rnd = random.Random(100 + seed)
    labels = ("a", "b", "c")
    pairs = [(rnd.choice(labels), rnd.choice(labels)) for _ in range(rnd.randint(2, 30))]
    ours = A.alpha(pairs, labels)
    theirs = registry_alpha(pairs)
    if theirs is None:
        assert ours is None
    else:
        assert round(ours, 4) == theirs


def test_undefined_alpha():
    assert A.alpha([("a", "a"), ("a", "a")], ("a", "b")) is None
    assert A.alpha([("a", None)], ("a", "b")) is None


def test_ordinal_vectorised_matches_scalar():
    o = A.coincidence(units(FOUR), (1, 2, 3, 4, 5))
    batch = np.stack([o, o * 2, o])
    got = A.from_coincidence(batch, A.ORDINAL)
    assert got[0] == got[2] == pytest.approx(0.815, abs=5e-4)
    assert not np.isnan(got[1])


# --- uses on claims ------------------------------------------------------------------------------

def c(first, last=None, crit="A1", direction="neutral", attr="journalist", doc="d1"):
    if crit == "other":
        direction = ""
    return Claim("", doc, "m", first, first if last is None else last, crit, "L1.1", direction,
                 None, attr)


def test_criterion_units():
    sentences = {"d1": 4}
    a = [c(1, 2)]
    b = [c(2, 3)]
    u = A.criterion_units(a, b, sentences, ("A1", "A2"))
    # A1 over sentences 1-4: (1,0), (1,1), (0,1), (0,0)
    assert u["d1"][0].tolist() == [[2, 2], [2, 2]]
    # A2: no claim in either arm, four (0,0) units
    assert u["d1"][1].tolist() == [[8, 0], [0, 0]]
    expected = A.alpha([(1, 0), (1, 1), (0, 1), (0, 0)], (0, 1))
    assert float(A.from_coincidence(u["d1"][0])) == pytest.approx(expected)
    with pytest.raises(ValueError):
        A.criterion_units([c(1, 5)], [], sentences, ("A1",))


def test_pair_measures():
    pairs = [(c(1, direction="hike_supporting"), c(1, direction="leaning_hike")),
             (c(2, direction="no_direction"), c(2, direction="no_direction")),
             (c(3, direction="cut_supporting"), c(3, direction="cut_supporting")),
             (c(4, crit="other"), c(4, crit="other", attr="external_named"))]
    ms = A.pair_measures(pairs, ["d1"])
    docs = ["d1"]
    assert A._value(ms["direction_agreement"], docs) == pytest.approx(2 / 3)
    # ordinal leaves out the no_direction pair
    assert ms["direction_alpha_ordinal"].per_doc["d1"].sum() == 4
    assert ms["direction_alpha_nominal"].per_doc["d1"].sum() == 6
    assert A._value(ms["attribution_agreement"], docs) == pytest.approx(3 / 4)


# --- bootstrap -----------------------------------------------------------------------------------

def test_resamples_are_fixed_and_whole():
    docs = [f"d{i}" for i in range(7)]
    r1 = A.resamples(docs, 500, 92)
    r2 = A.resamples(docs, 500, 92)
    assert (r1 == r2).all() and (r1.sum(axis=1) == 7).all()
    assert not (A.resamples(docs, 500, 93) == r1).all()


def test_bootstrap_matches_a_loop():
    rnd = random.Random(3)
    docs = [f"d{i}" for i in range(6)]
    labels = ("x", "y", "z")
    data = {d: [(rnd.choice(labels), rnd.choice(labels)) for _ in range(rnd.randint(1, 8))]
            for d in docs}
    m = A.Measure({d: A.pairs_matrix(p, labels) for d, p in data.items()},
                  lambda o: A.from_coincidence(o), True)
    counts = A.resamples(docs, 200, 92)
    reps = A._replicates(m, docs, counts)
    for b in range(0, 200, 37):
        units = [u for d, k in zip(docs, counts[b]) for _ in range(k) for u in data[d]]
        a = A.alpha(units, labels)
        assert (np.isnan(reps[b]) and a is None) or reps[b] == pytest.approx(a)


def test_estimate_and_verdict():
    docs = [f"d{i}" for i in range(30)]
    perfect = A.Measure({d: A.pairs_matrix([("x", "x"), ("y", "y")], ("x", "y")) for d in docs},
                        lambda o: A.from_coincidence(o), True)
    e = A.estimate(perfect, docs, A.resamples(docs, 300, 92))
    assert e.value == 1.0 and e.low == 1.0 and e.verdict == "reliable" and e.below == 0.0
    assert A.verdict(0.8) == "reliable" and A.verdict(0.7999) == "tentative"
    assert A.verdict(0.667) == "tentative" and A.verdict(0.6669) == "unreliable"


def test_paired_difference_of_identical_measures_is_zero():
    rnd = random.Random(4)
    docs = [f"d{i}" for i in range(10)]
    m = A.Measure({d: np.array([rnd.randint(0, 5), 5.0]) for d in docs}, A._ratio)
    e = A.difference(m, m, docs, A.resamples(docs, 300, 92))
    assert e.value == 0 and e.low == 0 and e.high == 0


# --- the three-way comparison --------------------------------------------------------------------

AUTHOR = [c(1, direction="hike_supporting"), c(3, crit="A2"), c(5, crit="B1", attr="external_named"),
          c(1, doc="d2"), c(2, 3, doc="d2", crit="A4", direction="leaning_cut"),
          c(1, doc="d3", crit="C1")]
SECOND = [c(1, direction="hike_supporting"), c(3, crit="A2", direction="leaning_hike"),
          c(1, doc="d2"), c(2, doc="d2", crit="A4", direction="leaning_cut"),
          c(1, doc="d3", crit="C1"), c(4, doc="d3", crit="C2")]
MODEL = [c(1, direction="leaning_hike"), c(3, crit="A2"), c(5, crit="B1"),
         c(1, doc="d2"), c(3, doc="d2", crit="A4", direction="leaning_cut"),
         c(2, doc="d3", crit="C1")]
SENTENCES = {"d1": 6, "d2": 5, "d3": 4}
REPORTED = ("A1", "A2", "A4", "C1")


def test_three_way():
    out = A.three_way(Evidence("author", AUTHOR), Evidence("second", SECOND), Evidence("model", MODEL),
                      SENTENCES, REPORTED, replicates=200)
    est = out["estimates"]
    assert set(est["all"]) == set(A.COMPARISONS)
    assert set(est["agreed"]) == {"model_author", "model_second"}
    # author–second over the reported criteria: 5 pairs, nothing unpaired (B1, C2 not reported)
    assert est["all"]["author_second"]["f1"].value == 1.0
    assert out["criteria"] == REPORTED
    assert {k for k in est["all"]["model_author"] if k.startswith("criterion_alpha_")} == {
        f"criterion_alpha_{x}" for x in REPORTED}
    # the others: counts and a confusion matrix of sentences only
    b1 = out["criterion_counts"]["model_author"]["B1"]
    assert b1["reference_claims"] == 1 and b1["compared_claims"] == 1
    assert b1["sentences"] == [[14, 0], [0, 1]]
    d = out["differences"]["all"]["model_author - author_second"]["f1"]
    assert d.value == pytest.approx(est["all"]["model_author"]["f1"].value - 1.0)
    assert d.low <= d.value <= d.high


def test_three_way_needs_the_criterion_set():
    with pytest.raises(TypeError):
        A.three_way(Evidence("a", AUTHOR), Evidence("s", SECOND), Evidence("m", MODEL), SENTENCES)


def test_agreed_units():
    author = Evidence("author", [c(1, direction="hike_supporting"), c(3, crit="A2"),
                                 c(5, crit="B1", attr="external_named")])
    second = Evidence("second", [c(1, direction="hike_supporting"), c(3, crit="A2", direction="leaning_hike")])
    model = Evidence("model", [c(1, direction="leaning_hike"), c(3, crit="A2"), c(5, crit="B1"), c(2)])
    sentences = {"d1": 6}
    ag = A.agreed(author, second, sentences)
    assert ag.units[("d1", "B1")].tolist() == [True] * 4 + [False, True]
    measures, left = A.agreed_comparison(ag, author, model, sentences, ("A1", "A2"))
    # B1 on sentence 5 is not an agreed unit: the author's and the model's B1 claims are left out
    assert left == {"coder": 1, "model": 1}
    v = {k: A._value(m, ["d1"]) for k, m in measures.items()}
    # kept: A1 S1 and A2 S3 pair; the model's A1 S2 lies on agreed units (neither coder) and is spurious
    assert (v["precision"], v["recall"], v["f1"]) == pytest.approx((2 / 3, 1.0, 0.8))
    # direction only where the coders gave the same label: A1 (hike, hike); the model said leaning_hike
    assert v["direction_agreement"] == 0.0
    assert measures["direction_agreement"].per_doc["d1"].tolist() == [0, 1]


def test_lowest_alpha_is_the_minimum_in_each_replicate():
    out = A.three_way(Evidence("author", AUTHOR), Evidence("second", SECOND), Evidence("model", MODEL),
                      SENTENCES, REPORTED, replicates=300)
    est = out["estimates"]["all"]["model_author"]
    alphas = [e.value for k, e in est.items() if A._is_alpha(k) and e.value is not None]
    assert est["alpha_lowest"].value == min(alphas)
    assert est["alpha_lowest"].verdict == A.verdict(est["alpha_lowest"].low)
    reps = [np.array([1.0, np.nan, 0.2]), np.array([0.5, np.nan, np.nan])]
    assert np.allclose(A._lowest_reps(reps), [0.5, np.nan, 0.2], equal_nan=True)
    e = A.lowest([0.9, None, 0.7], [np.full(10, 0.9), np.full(10, np.nan), np.full(10, 0.7)])
    assert e.value == 0.7 and e.low == e.high == pytest.approx(0.7) and e.verdict == "tentative"
