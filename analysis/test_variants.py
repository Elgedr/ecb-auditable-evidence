"""The §8.4 checks, on invented meetings only."""

from types import SimpleNamespace

import numpy as np
import pytest

from analysis import config
from analysis import decision as dm
from analysis import draws as D
from analysis import variants as V
from analysis.evidence import Claim

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None}


def c(crit, direction, attr="journalist", doc="d1", s=1, path="L1.1"):
    return Claim("", doc, "m1", s, s, crit, path, direction, VALUE[direction], attr)


@pytest.fixture(scope="module")
def d():
    return D.generate(600)


def same(a: dm.Decision, b: dm.Decision) -> bool:
    return (a.acceptability == pytest.approx(b.acceptability, abs=1e-12)
            and a.contributions == pytest.approx(b.contributions, abs=1e-12))


def inputs(claims, realised="hike"):
    return {"m1": V.MeetingInput(list(claims), realised)}


MIXED = [c("A1", "leaning_hike", "journalist", s=1), c("A1", "hike_supporting", "external_named", s=2),
         c("A4", "leaning_cut", "ecb_board_named", s=3), c("B1", "neutral", "external_unnamed", s=4),
         c("C1", "cut_supporting", "journalist", s=5)]


# --- equal to the main specification where the change cannot apply -------------------------------

def _equal(name, claims, d, **kw):
    main = V.decide_main(inputs(claims), d)
    var, _ = V.decide_variant(name, inputs(claims), d, **kw)
    return same(main["m1"], var["m1"])


def test_risk_only_without_risk_only_claims(d):
    assert _equal("risk_only_pm2", MIXED, d)


def test_uniform_sources_with_one_type_per_criterion(d):
    claims = [c("A1", "leaning_hike", "journalist", s=1), c("A1", "cut_supporting", "journalist", s=2),
              c("A4", "leaning_cut", "ecb_board_named", s=3), c("C1", "hike_supporting", "external_named", s=4)]
    assert _equal("uniform_sources", claims, d)
    assert not _equal("uniform_sources", MIXED, d)          # two types in A1: it can apply


def test_ideal_mode_with_only_flat_criteria(d):
    assert _equal("ideal_mode", [c("A1", "no_direction")], d)
    assert _equal("ideal_mode", [], d)


def test_without_ecb_with_no_ecb_claims(d):
    claims = [x for x in MIXED if not x.attribution_type.startswith("ecb_")]
    assert _equal("without_ecb", claims, d)
    _, notes = V.decide_variant("without_ecb", inputs(MIXED), d)
    assert notes["m1"]["share_removed"] == pytest.approx(1 / 5)


def test_exact_repeats_once_with_no_repeats(d):
    texts = {"d1": [f"Sentence {i}." for i in range(1, 6)]}
    assert _equal("exact_repeats_once", MIXED, d, texts=texts)


def test_leaning_sampled_at_one_half_is_the_main_specification(d):
    half = D.Draws(d.criterion_weights, d.hypercube, d.level_by_level, d.source_weights, np.full(d.n, 0.5))
    assert _equal("leaning_sampled", MIXED, half)


# --- the variants change what they should --------------------------------------------------------

def test_risk_only_rows():
    rows = V.risk_only_rows()
    assert len(rows) == 28
    assert all(r["label"].startswith("leaning_") for r in rows)
    assert sum(r["branch"].startswith("Risk only") for r in rows) == 26
    assert [(r["row"], r["branch"], r["label"]) for r in rows if r["criterion"] == "C2"] == [
        ("L2a.3", "Observed without consequence", "leaning_hike"),
        ("L2b.3", "Observed without consequence", "leaning_cut")]
    assert {"criterion": "A1", "row": "L2a.4", "branch": "Risk only - overshoot asserted as possible, "
            "not occurring", "label": "leaning_hike"} in rows


def test_risk_only_pm2_changes_risk_only_claims(d):
    claims = [c("A1", "leaning_hike", path="L1.2 > L2a.4"), c("A1", "leaning_hike", s=2, path="L1.2 > L2a.3")]
    changed, n = V.risk_only_pm2(claims, V.risk_only_rows())
    assert n == 1 and [x.direction_value for x in changed] == [2, 1]
    assert changed[0].direction == "leaning_hike"           # the label is kept


def test_leaning_full(d):
    claims = [c("A1", "leaning_hike"), c("A2", "leaning_cut", s=2)]
    main = V.decide_main(inputs(claims, "hold"), d)["m1"]
    var, _ = V.decide_variant("leaning_full", inputs(claims, "hold"), d)
    assert main.acceptability["hold"] == 1
    assert var["m1"].acceptability["hold"] == 0              # now hike against cut


def test_leaning_sampled_uses_u(d):
    claims = [c("A1", "leaning_hike")]
    lp = dm.local_priorities(claims, np.ones((d.n, 7)), leaning=d.leaning)
    assert np.allclose(lp.values[:, 0, :], np.stack([np.zeros(d.n), 1 - d.leaning, d.leaning], axis=1))


def test_hypercube_reports_hold_and_normalised_central_weights(d):
    out = V.run("hypercube", inputs(MIXED), d)
    assert "mean_hold_change" in out["overall"] and "hold_change" in out["rows"][0]
    var, _ = V.decide_variant("hypercube", inputs(MIXED), d)
    for a, w in var["m1"].central_weights.items():
        if w is not None:
            assert sum(w.values()) == pytest.approx(1)


def test_ideal_mode_divides_by_the_largest(d):
    var, _ = V.decide_variant("ideal_mode", inputs([c("A1", "leaning_hike")]), d)
    assert var["m1"].local_priorities_mean["A1"] == pytest.approx([0, 1, 1])
    assert var["m1"].local_priorities_mean["A2"] == pytest.approx([1, 1, 1])


def test_exact_repeats_once_merges_across_documents(d):
    texts = {"d1": ["Rates must rise.", "Other."], "d2": ["Rates  must rise", "Different."]}
    claims = [c("A1", "hike_supporting", doc="d1", s=1), c("A1", "hike_supporting", doc="d2", s=1),
              c("A1", "leaning_hike", doc="d2", s=1),                 # another label: kept
              c("A2", "hike_supporting", doc="d2", s=1)]              # another criterion: kept
    kept, merged = V.exact_repeats_once(claims, texts)
    assert merged == 1 and len(kept) == 3 and claims[1] not in kept


def test_sma_subset_counts_documents(d):
    claims = [c("A1", "hike_supporting", doc="d1"), c("A2", "cut_supporting", doc="d2")]
    out = V.run("sma_subset", inputs(claims), d, documents={"m1": {"d1"}})
    row = out["rows"][0]
    assert (row["documents_before"], row["documents_after"]) == (2, 1)
    assert row["realised_variant"] == 1.0                   # only the hike claim is left


def test_every_variant_runs(d):
    texts = {"d1": [f"S{i}." for i in range(1, 6)]}
    for name in V.VARIANTS:
        out = V.run(name, inputs(MIXED), d, texts=texts, documents={"m1": {"d1"}})
        assert out["overall"]["variant"] == name and out["overall"]["meetings"] == 1


# --- the quiet-period check ----------------------------------------------------------------------

def shift(changes, moved):
    return {"modal_changes": changes, "mean_abs_modal_change": moved, "modal_changed": [],
            "mean_realised_change": 0.0}


def test_quiet_period_credited():
    out = V.credit(volume=shift(0, 0.05), quiet=shift(2, 0.10))
    assert out["crossed"] == ["modal_changes"] and out["credited"]


def test_quiet_period_credited_to_volume():
    out = V.credit(volume=shift(1, 0.30), quiet=shift(1, 0.25))
    assert out["crossed"] == ["mean_abs_modal_change"] and not out["credited"]
    assert out["measures"]["mean_abs_modal_change"]["verdict"] == "volume"
    assert out["measures"]["modal_changes"]["verdict"] == "not crossed"


def test_quiet_period_no_threshold_crossed():
    out = V.credit(volume=shift(0, 0.0), quiet=shift(1, 0.20))     # 0.20 is not above 0.20
    assert out["crossed"] == [] and not out["credited"]


def test_quiet_period_both_crossed_one_beyond_volume_is_enough():
    assert V.credit(volume=shift(1, 0.10), quiet=shift(3, 0.25))["credited"]
    out = V.credit(volume=shift(3, 0.10), quiet=shift(3, 0.25))
    assert out["credited"]
    assert out["measures"]["modal_changes"]["verdict"] == "volume"
    assert out["measures"]["mean_abs_modal_change"]["verdict"] == "quiet period"
    assert not V.credit(volume=shift(3, 0.30), quiet=shift(3, 0.25))["credited"]


def _decisions(accs, realised="hold"):
    return {m: SimpleNamespace(acceptability=dict(zip(dm.ALTERNATIVES, a)), realised=realised)
            for m, a in accs.items()}


def test_quiet_period_on_constructed_runs():
    run1 = _decisions({"a": (0, 1, 0), "b": (0, 0.8, 0.2), "c": (0, 0.6, 0.4)})
    run2 = _decisions({"a": (0, 0.9, 0.1), "b": (0, 0.7, 0.3), "c": (0, 0.6, 0.4)})
    run3 = _decisions({"a": (0, 0.4, 0.6), "b": (0, 0.3, 0.7), "c": (0, 0.6, 0.4)})
    out = V.quiet_period(run1, run2, run3)
    assert out["quiet_3_vs_1"]["modal_changed"] == ["a", "b"]
    assert out["quiet_3_vs_1"]["mean_abs_modal_change"] == pytest.approx((0.6 + 0.5 + 0) / 3)
    assert out["volume_2_vs_1"]["mean_abs_modal_change"] == pytest.approx(0.2 / 3)
    assert out["quiet_3_vs_1"]["mean_realised_change"] == pytest.approx(-1.1 / 3)
    assert out["credited"]
    # the same change with the volume control moving as far: credited to volume
    assert not V.quiet_period(run1, run3, run3)["credited"]


def test_modal_names_ties():
    assert V.modal({"cut": 0.2, "hold": 0.4, "hike": 0.4}) == "hold|hike"
