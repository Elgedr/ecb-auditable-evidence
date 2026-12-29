"""RQ1 code on invented claims only."""

import itertools
import random

import pytest

from analysis import evidence, match, rq1
from analysis.evidence import Claim, Evidence, Exclusion

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None, "": None}


def c(first, last=None, crit="A1", direction="neutral", attr="journalist", doc="d1",
      path="L1.1", cid=""):
    if crit == "other":
        direction, path = "", ""
    return Claim(claim_id=cid, document_id=doc, meeting_id="m", first=first,
                 last=first if last is None else last, criterion=crit, tree_path=path,
                 direction=direction, direction_value=VALUE[direction], attribution_type=attr)


def ev(name, claims, exclusions=()):
    return Evidence(name, list(claims), list(exclusions))


def score(gold, model, criteria=None):
    return rq1.score(gold, model, rq1.criterion_set(gold) if criteria is None else criteria)


# --- evidence ---------------------------------------------------------------------------------

def test_evidence_rows_and_unverified():
    rows = [
        {"claim_id": "1", "document_id": "d1", "meeting_id": "m", "sentence_first": "3",
         "sentence_last": "4", "criterion": "A1", "tree_path": "L1.1", "direction": "neutral",
         "direction_value": "0", "attribution_type": "journalist", "span_verified": "True",
         "forced_branch": "yes"},
        {"claim_id": "2", "document_id": "d1", "meeting_id": "m", "sentences": "S7",
         "criterion": "other", "tree_path": "", "direction": "", "direction_value": "",
         "attribution_type": "journalist", "span_verified": "true"},
        {"claim_id": "3", "document_id": "d1", "meeting_id": "m", "sentence_first": "",
         "sentence_last": "", "criterion": "B1", "tree_path": "L1.1", "direction": "neutral",
         "direction_value": "0", "attribution_type": "journalist", "span_verified": "False"},
        {"claim_id": "4", "document_id": "d2", "meeting_id": "m", "sentence_first": "1",
         "sentence_last": "1", "criterion": "A2", "tree_path": "L1.1", "direction": "neutral",
         "direction_value": "0", "attribution_type": "journalist", "span_verified": "True"},
    ]
    excl = [{"document_id": "d1", "meeting_id": "m", "sentences": "S9-S10", "reason": "Reuters poll",
             "q19": "yes"},
            {"document_id": "d1", "meeting_id": "m", "sentence_first": "", "sentence_last": "",
             "reason": "Reuters poll", "span_verified": "False"}]
    e = evidence.from_rows("gold", rows, excl, documents={"d1"})
    assert [(x.first, x.last) for x in e.claims] == [(3, 4), (7, 7)]
    assert e.claims[0].forced_branch and e.claims[0].direction_value == 0
    assert e.claims[1].direction_value is None
    assert e.unverified == {"B1": 1}
    assert [(x.first, x.last, x.q19) for x in e.exclusions] == [(9, 10, True)]
    assert e.unverified_exclusions == 1


# --- matching ---------------------------------------------------------------------------------

def brute(ref, cmp, allowed=lambda a, b: True):
    """The best key over every matching, by enumeration."""
    edges = [(i, j) for i, a in enumerate(ref) for j, b in enumerate(cmp)
             if match.shared(a, b) and allowed(a, b)]
    best = (0, 0, 0, 0, 0)
    for k in range(1, min(len(ref), len(cmp)) + 1):
        for sub in itertools.combinations(edges, k):
            if len({i for i, _ in sub}) == k and len({j for _, j in sub}) == k:
                best = max(best, match.key((ref[i], cmp[j]) for i, j in sub))
    return best


def test_one_at_a_time_leaves_two_unpaired():
    # g1 alone would take m1 (two shared sentences); then g2 and m2 stay unpaired.
    g1, g2 = c(1, 3), c(3)
    m1, m2 = c(2, 3), c(1)
    out = match.match([g1, g2], [m1, m2])
    assert len(out.pairs) == 2
    assert set(out.pairs) == {(g1, m2), (g2, m1)}
    assert not out.misses and not out.compared_only


def test_three_sentences_against_two_single():
    g = c(1, 3)
    m1, m2 = c(1), c(3)
    out = match.match([g], [m1, m2])
    assert out.pairs == [(g, m1)]                  # tier 3: the earlier first sentence
    assert out.compared_only == [m2]
    r = score(ev("gold", [g]), ev("model", [m1, m2]))
    assert r.split == 1 and r.merged == 0


def test_two_speakers_on_one_sentence():
    g1, g2 = c(5, attr="ecb_board_named"), c(5, attr="external_named")
    m1, m2 = c(5, attr="external_named"), c(5, attr="ecb_board_named")
    out = match.match([g1, g2], [m1, m2])
    assert set(out.pairs) == {(g1, m2), (g2, m1)}
    assert out.same_span_groups == 1 and out.row_order_groups == 0
    r = score(ev("gold", [g1, g2]), ev("model", [m1, m2]))
    assert r.attribution_agreement == 1.0


def test_tier5_same_direction_and_direction_range():
    g1, g2 = c(5, direction="hike_supporting", cid="g1"), c(5, direction="cut_supporting", cid="g2")
    m1, m2 = c(5, direction="cut_supporting", cid="m1"), c(5, direction="hike_supporting", cid="m2")
    out = match.match([g1, g2], [m1, m2])
    assert set(out.pairs) == {(g1, m2), (g2, m1)}      # tier 5, not row order
    assert out.direction_groups == 1 and out.row_order_groups == 0
    assert out.direction_range == {"A1": (0, 2)}       # over the tier-4 ties, as in v2
    r = score(ev("gold", [g1, g2]), ev("model", [m1, m2]))
    assert r.direction_agreement == 1.0
    assert r.direction_agreement_range == (0.0, 1.0)
    # the model's row order no longer matters
    assert set(match.match([g1, g2], [m2, m1]).pairs) == {(g1, m2), (g2, m1)}


def test_tier5_unpaired_tied_claim():
    g1, g2 = c(5, direction="hike_supporting"), c(5, direction="cut_supporting")
    m = c(5, direction="cut_supporting")
    out = match.match([g1, g2], [m])
    assert out.pairs == [(g2, m)] and out.misses == [g1]
    assert out.direction_range == {"A1": (0, 1)}


def test_tier6_row_order_within_one_direction():
    g1, g2 = c(5, cid="g1"), c(5, cid="g2")
    m1, m2 = c(5, direction="leaning_cut"), c(5)
    out = match.match([g1, g2], [m1, m2])
    # tier 5 pairs m2 with a neutral gold claim; g1 and g2 are tied on direction
    # too, so row order decides: the first takes the earlier partner
    assert out.pairs == [(g1, m1), (g2, m2)]
    assert out.direction_groups == 1 and out.row_order_groups == 1     # m1, m2 differ; g1, g2 do not
    assert out.direction_range == {"A1": (1, 1)}       # the gold claims are alike: nothing moves


def test_tier6_does_not_undo_tier5():
    # m1 and m2 are tied on direction (tier 6 may reorder them); g1 and g2 differ
    # in direction, so the row-order pass must leave g2 with the agreeing claim
    g1, g2 = c(5, direction="hike_supporting"), c(5, direction="cut_supporting")
    m1, m2, m3 = c(5, direction="neutral"), c(5, direction="neutral"), c(5, direction="cut_supporting")
    for cmp in ([m1, m2, m3], [m3, m2, m1], [m2, m3, m1]):
        out = match.match([g1, g2], cmp)
        assert (g2, m3) in out.pairs and len(out.pairs) == 2
        assert sum(a.direction == b.direction for a, b in out.pairs) == 1


def test_tier5_metric_response_failure_rebuilt():
    """The v2 failure: two tied gold claims that differ in direction; the copy
    loses the first. Under v2 the copy of the second paired with the first
    (row order) and direction agreement fell to 0 with no direction changed."""
    g1 = c(5, direction="leaning_hike", attr="ecb_board_named", cid="g1")
    g2 = c(5, direction="leaning_cut", attr="ecb_board_named", cid="g2")
    copy = [c(5, direction="leaning_cut", attr="ecb_board_named", cid="g2-copy")]
    r = score(ev("gold", [g1, g2]), ev("copy", copy))
    assert [(a.claim_id, b.claim_id) for a, b in r.matching.pairs] == [("g2", "g2-copy")]
    assert r.direction_agreement == 1.0
    assert r.matching.misses == [g1]


def test_tier5_does_not_cross_attribution_types():
    g1 = c(5, attr="journalist", direction="hike_supporting")
    g2 = c(5, attr="external_named", direction="cut_supporting")
    m1 = c(5, attr="external_named", direction="hike_supporting")
    m2 = c(5, attr="journalist", direction="cut_supporting")
    out = match.match([g1, g2], [m1, m2])
    assert set(out.pairs) == {(g1, m2), (g2, m1)}      # tier 4 decides, not row order
    assert out.row_order_groups == 0
    assert out.direction_range == {"A1": (0, 0)}


@pytest.mark.parametrize("seed", range(200))
def test_direction_range_against_enumeration(seed):
    rnd = random.Random(5000 + seed)
    dirs = ("hike_supporting", "neutral", "cut_supporting")

    def claims(k):
        return [c(rnd.choice((1, 2)), direction=rnd.choice(dirs), attr=rnd.choice(("journalist", "ecb_institutional")))
                for _ in range(k)]

    ref, cmp = claims(rnd.randint(1, 4)), claims(rnd.randint(1, 4))
    pairs = match.best(ref, cmp, lambda a, b: True)
    lo, hi = match.direction_range(ref, cmp, pairs)
    # every pairing that exchanges tied claims of one arm
    agreements = set()
    for rp in itertools.permutations(range(len(ref))):
        if any(match.tie_key(ref[i]) != match.tie_key(ref[rp[i]]) for i in range(len(ref))):
            continue
        for cp in itertools.permutations(range(len(cmp))):
            if any(match.tie_key(cmp[j]) != match.tie_key(cmp[cp[j]]) for j in range(len(cmp))):
                continue
            ri = {id(x): k for k, x in enumerate(ref)}
            ci = {id(y): k for k, y in enumerate(cmp)}
            agreements.add(sum(ref[rp[ri[id(a)]]].direction == cmp[cp[ci[id(b)]]].direction
                               for a, b in pairs))
    assert (lo, hi) == (min(agreements), max(agreements))
    assert lo <= sum(a.direction == b.direction for a, b in pairs) <= hi


def test_shared_sentences_before_first_sentences():
    g = c(2, 4)
    m1, m2 = c(1, 2), c(3, 4)                      # m2 shares two sentences, m1 one
    assert match.match([g], [m1, m2]).pairs == [(g, m2)]


def test_matching_is_per_document_and_criterion():
    out = match.match([c(1, doc="d1"), c(1, crit="A2")], [c(1, doc="d2"), c(1, crit="A2")])
    assert len(out.pairs) == 1 and out.pairs[0][0].criterion == "A2"
    assert len(out.misses) == 1 and len(out.compared_only) == 1


def test_weights_order_tiers():
    w1, w2, w3, w4, w5 = match.weights(3, 10)
    assert w1 > 3 * (w2 * 10 + w3 * 20 + w4 + w5)
    assert w2 > 3 * (w3 * 20 + w4 + w5)
    assert w3 > 3 * (w4 + w5)
    assert w4 > 3 * w5


@pytest.mark.parametrize("seed", range(300))
def test_against_brute_force(seed):
    rnd = random.Random(seed)
    attrs = ("journalist", "external_named")

    def claims(k):
        out = []
        for _ in range(k):
            a = rnd.randint(1, 6)
            out.append(c(a, min(6, a + rnd.choice((0, 0, 1, 2))), attr=rnd.choice(attrs)))
        return out

    ref, cmp = claims(rnd.randint(0, 4)), claims(rnd.randint(0, 4))
    got = match.best(ref, cmp, lambda a, b: True)
    assert len({id(a) for a, _ in got}) == len(got) == len({id(b) for _, b in got})
    assert all(match.shared(a, b) for a, b in got)
    assert match.key(got) == brute(ref, cmp)



def _tied_claims(rnd, k):
    """Claims on few sentences, two attribution types and three directions:
    many ties after tier 4, many of them differing in direction."""
    dirs = ("hike_supporting", "neutral", "cut_supporting")
    return [c(a, min(4, a + rnd.choice((0, 0, 1))), crit=rnd.choice(("A1", "A2")),
              direction=rnd.choice(dirs), attr=rnd.choice(("journalist", "ecb_board_named")))
            for a in (rnd.randint(1, 3) for _ in range(k))]


@pytest.mark.parametrize("seed", range(300))
def test_tier5_against_brute_force(seed):
    rnd = random.Random(7000 + seed)
    ref, cmp = _tied_claims(rnd, rnd.randint(0, 4)), _tied_claims(rnd, rnd.randint(0, 4))
    for k in ("A1", "A2"):
        r = [x for x in ref if x.criterion == k]
        m = [y for y in cmp if y.criterion == k]
        assert match.key(match.best(r, m, lambda a, b: True)) == brute(r, m)


def _v2(monkeypatch):
    """The v2 rule: no direction tier, row order over every tier-4 tie."""
    v3_weights = match.weights
    monkeypatch.setattr(match, "weights", lambda n, top: v3_weights(n, top)[:4] + (0,))
    monkeypatch.setattr(match, "row_key", match.tie_key)


@pytest.mark.parametrize("seed", range(200))
def test_tier5_leaves_precision_recall_f1_as_in_v2(seed, monkeypatch):
    rnd = random.Random(8000 + seed)
    gold = ev("gold", [c(x.first, x.last, x.criterion, x.direction, x.attribution_type, doc=d)
                       for d in ("d1", "d2") for x in _tied_claims(rnd, rnd.randint(0, 6))])
    model = ev("model", [c(x.first, x.last, x.criterion, x.direction, x.attribution_type, doc=d)
                         for d in ("d1", "d2") for x in _tied_claims(rnd, rnd.randint(0, 6))])
    criteria = ("A1", "A2")
    v3 = rq1.score(gold, model, criteria)
    with monkeypatch.context() as mp:
        _v2(mp)
        v2 = rq1.score(gold, model, criteria)
    for k in criteria:
        a, b = v3.per_criterion[k], v2.per_criterion[k]
        assert (a.tp, a.fp, a.fn, a.precision, a.recall, a.f1) == (b.tp, b.fp, b.fn, b.precision, b.recall, b.f1)
    assert (v3.micro.precision, v3.micro.recall, v3.micro.f1) == (v2.micro.precision, v2.micro.recall, v2.micro.f1)
    assert v3.macro_f1 == v2.macro_f1
    # and tier 5 never loses a direction agreement against v2
    same = lambda r: sum(x.direction == y.direction for x, y in r.matching.pairs)
    assert same(v3) >= same(v2)


def test_v2_rule_rebuilds_the_failure(monkeypatch):
    """The helper above is the v2 rule: it gives the v2 failure back."""
    g1 = c(5, direction="leaning_hike", cid="g1")
    g2 = c(5, direction="leaning_cut", cid="g2")
    copy = [c(5, direction="leaning_cut", cid="g2-copy")]
    _v2(monkeypatch)
    assert score(ev("gold", [g1, g2]), ev("copy", copy)).direction_agreement == 0.0

@pytest.mark.parametrize("seed", range(100))
def test_criterion_errors_against_brute_force(seed):
    rnd = random.Random(1000 + seed)

    def claims(k):
        return [c(a, a + rnd.choice((0, 1)), crit=rnd.choice(("A1", "A2", "other")))
                for a in (rnd.randint(1, 5) for _ in range(k))]

    ref, cmp = claims(rnd.randint(0, 4)), claims(rnd.randint(0, 4))
    out = match.match(ref, cmp)
    per_criterion = [brute([x for x in ref if x.criterion == k], [y for y in cmp if y.criterion == k])
                     for k in ("A1", "A2", "other")]
    assert match.key(out.pairs) == tuple(map(sum, zip(*per_criterion)))
    paired = {id(a) for a, _ in out.pairs} | {id(b) for _, b in out.pairs}
    r_left = [x for x in ref if id(x) not in paired]
    m_left = [y for y in cmp if id(y) not in paired]
    differ = lambda a, b: a.criterion != b.criterion
    assert match.key(out.criterion_errors) == brute(r_left, m_left, differ)
    assert len(out.pairs) + len(out.criterion_errors) + len(out.misses) == len(ref)
    assert len(out.pairs) + len(out.criterion_errors) + len(out.compared_only) == len(cmp)


# --- scoring and typology ---------------------------------------------------------------------

def test_criterion_error():
    g, m = c(4, crit="A1"), c(4, crit="A2")
    r = score(ev("gold", [g]), ev("model", [m]))
    assert r.matching.criterion_errors == [(g, m)]
    assert r.typology_by_criterion["A1"]["criterion_error"] == 1
    assert (r.per_criterion["A1"].fn, r.per_criterion["A2"].fp) == (1, 1)
    assert r.criterion_matrix[("A1", "A2")] == 1
    loc = r.criterion_error_location
    assert loc["named"]["A1/A2"] == 1 and loc["within_pillar"] == 1
    assert loc["named_expected"] == pytest.approx(5 / 105)
    assert loc["within_expected"] == pytest.approx(39 / 105)


def test_other_against_a_criterion_is_one_criterion_error():
    r = score(ev("gold", [c(2, crit="other")]), ev("model", [c(2, crit="A5")]))
    assert len(r.matching.criterion_errors) == 1
    assert r.criterion_error_location["n"] == 0 and r.criterion_error_location["with_other"] == 1
    assert r.per_criterion["other"].fn == 1


def test_each_typology_type():
    gold = [c(1, crit="A1", direction="hike_supporting", path="L1.1"),               # side error
            c(2, crit="A1", direction="hike_supporting", path="L1.2 > L2a.1"),       # grade error
            c(3, crit="A1", attr="journalist"),                                       # attribution
            c(4, crit="A1"),                                                          # miss
            c(5, crit="A4"),                                                          # criterion error
            c(7, crit="A1", direction="leaning_cut", attr="journalist")]              # agreement
    model = [c(1, crit="A1", direction="cut_supporting", path="L1.3"),
             c(2, crit="A1", direction="leaning_hike", path="L1.2 > L2a.2"),
             c(3, crit="A1", attr="external_unnamed"),
             c(5, crit="A8"),
             c(6, crit="A1"),                                                         # model only
             c(7, crit="A1", direction="leaning_cut", attr="journalist")]
    r = score(ev("gold", gold), ev("model", model), rq1.CRITERIA)
    t = r.typology
    assert (t["side_error"], t["grade_error"], t["attribution_error"], t["miss"],
            t["criterion_error"], t["compared_only"]) == (1, 1, 1, 1, 1, 1)
    assert r.parting_nodes == {("A1", "L1"): 1, ("A1", "L2a"): 1}
    assert r.criterion_error_location["named"]["A4/A8"] == 1
    assert r.direction_matrix[("hike_supporting", "cut_supporting")] == 1
    assert r.side_matrix[("hike_side", "cut_side")] == 1
    assert r.side_matrix[("hike_side", "hike_side")] == 1
    assert r.direction_agreement == pytest.approx(2 / 4)
    assert r.side_agreement == pytest.approx(3 / 4)
    assert r.attribution_agreement == pytest.approx(3 / 4)
    a1 = r.per_criterion["A1"]
    assert (a1.tp, a1.fp, a1.fn) == (4, 1, 1)
    assert a1.f1 == pytest.approx(4 / 5)


def test_parting_node():
    assert rq1.parting_node("L1.2 > L2b.1", "L1.2 > L2b.3") == "L2b"
    assert rq1.parting_node("L1.2 > L2b.1", "L1.4") == "L1"
    assert rq1.parting_node("L1.2", "L1.2 > L2a.1") == "L2a"


def test_twenty_claim_rule_and_overall():
    gold = [c(i, crit="A1") for i in range(1, 21)] + [c(i, crit="A2") for i in range(1, 6)]
    model = [c(i, crit="A1") for i in range(1, 16)] + [c(30, crit="A1")] + [c(1, crit="A2")]
    r = score(ev("gold", gold), ev("model", model))
    assert r.reported == ("A1",) == rq1.criterion_set(ev("gold", gold))
    a1 = r.per_criterion["A1"]
    assert (a1.tp, a1.fp, a1.fn) == (15, 1, 5)
    assert r.micro.f1 == pytest.approx(15 / (15 + 3))
    assert r.macro_f1 == pytest.approx(a1.f1)
    assert r.per_criterion["A2"].tp == 1          # counted, but not in the overall figure
    lo, hi = a1.intervals()["f1"]
    assert (lo, hi) == pytest.approx(rq1.wilson(15, 18))


def test_other_stays_out_of_f1():
    gold = [c(i, crit="A1") for i in range(1, 21)] + [c(40, crit="other")]
    model = [c(i, crit="A1") for i in range(1, 21)] + [c(41, crit="other")]
    r = score(ev("gold", gold), ev("model", model))
    assert r.micro.f1 == 1.0
    assert (r.per_criterion["other"].fp, r.per_criterion["other"].fn) == (1, 1)
    assert not r.direction_matrix[("", "")]


def test_exclusions_beside_the_typology():
    gold = [c(1)]
    model = [c(1), c(5), c(8)]
    gx = [Exclusion("d1", "m", 4, 6, "Reuters poll")]
    mx = [Exclusion("d1", "m", 1, 1, "market or analyst expectation of the rate path or decision")]
    r = score(ev("gold", gold + [c(9, crit="A3")]), ev("model", model, mx + [
        Exclusion("d1", "m", 9, 9, "Reuters poll")]))
    assert r.exclusions["compared_only_on_reference_exclusions"] == {}
    r = score(ev("gold", gold + [c(9, crit="A3")], gx), ev("model", model, mx + [
        Exclusion("d1", "m", 9, 9, "Reuters poll")]))
    assert r.exclusions["compared_only_on_reference_exclusions"] == {"Reuters poll": 1}
    assert r.exclusions["misses_on_compared_exclusions"] == {"Reuters poll": 1}


def test_merged_passage():
    r = score(ev("gold", [c(1), c(2)]), ev("model", [c(1, 2)]))
    assert r.merged == 1 and r.split == 0


# --- Wilson -----------------------------------------------------------------------------------

@pytest.mark.parametrize("x,n,lo,hi", [
    # Newcombe (1998), Statistics in Medicine 17, Table II, method 3 (score, no correction)
    (81, 263, 0.2553, 0.3662),
    (15, 148, 0.0624, 0.1605),
    (0, 20, 0.0000, 0.1611),
    (1, 29, 0.0061, 0.1718),
])
def test_wilson_against_newcombe(x, n, lo, hi):
    got = rq1.wilson(x, n)
    assert got[0] == pytest.approx(lo, abs=5e-5) and got[1] == pytest.approx(hi, abs=5e-5)


def test_wilson_fractional_n():
    # F1 = TP / (TP + ½(FP + FN)): the interval is Wilson at p = F1 (D4)
    s = rq1.Scores(tp=30, fp=5, fn=10)
    assert s.f1_n == 37.5 and s.f1 == pytest.approx(0.8)
    assert s.intervals()["f1"] == rq1.wilson(30, 37.5)
    assert rq1.wilson(0, 0) is None


def test_criterion_set_is_checked():
    with pytest.raises(ValueError):
        rq1.score(ev("gold", [c(1)]), ev("model", [c(1)]), ("A1", "other"))
