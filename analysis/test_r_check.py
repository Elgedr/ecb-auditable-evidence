"""The smaa cross-check: the driver on invented meetings; the R run itself
where Rscript and smaa are installed."""

import shutil
import subprocess

import numpy as np
import pytest

from analysis import decision as dm
from analysis import draws as D
from analysis import r_check as rc


def test_smaa_tie_convention():
    s = np.array([[1.0, 1.0, 0.0], [0.2, 0.5, 0.3], [0.3, 0.3, 0.3]])
    assert rc.smaa_ranks(s).tolist() == [[1, 1, 3], [3, 1, 2], [1, 1, 1]]
    ra = rc.ra_of(rc.smaa_ranks(s))
    assert ra[:, 0].sum() == pytest.approx(2)            # ties count first for each
    w = np.array([[1.0, 0], [0, 1.0], [0.5, 0.5]])
    cw = rc.cw_of(rc.smaa_ranks(s), w)
    assert cw[0].tolist() == [0.75, 0.25] and cw[1].tolist() == pytest.approx([0.5, 0.5])
    assert cw[2].tolist() == [0.5, 0.5]


def test_invented_meetings():
    ms = rc.invented_meetings()
    assert len(ms) == 40 and ms == rc.invented_meetings()
    d = D.generate(200)
    tied = [name for name, claims in ms
            if dm.rank(dm.scores(d.criterion_weights, rc.priorities(claims, d))).tie_first.any()]
    assert tied[:5] == [name for name, _ in ms[:5]]          # the five built to tie; a random one may too
    lp = dm.local_priorities
    absent = sum(any(v == dm.ABSENT for v in lp(c, d.source_by_type(dm.ATTRIBUTIONS)).status.values())
                 for _, c in ms[5:])
    assert absent >= 10
    assert len({len(c) for _, c in ms}) > 10                 # varied claim counts


def test_python_figures_without_ties_match_both_conventions():
    d = D.generate(300)
    claims = rc.invented_meetings()[5][1]
    py = rc.python_figures(rc.priorities(claims, d), d.criterion_weights)
    assert not py.tied
    assert np.allclose(py.ra, py.smaa_ra) and np.allclose(py.cw, py.smaa_cw, equal_nan=True)


def _r_ready() -> bool:
    if not shutil.which("Rscript"):
        return False
    return subprocess.run(["Rscript", "-e", "library(smaa)"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _r_ready(), reason="Rscript with smaa is not installed")
def test_against_r(tmp_path):
    d = D.generate(500)
    D.write(tmp_path, d, {"commit": "test"})
    report = rc.check(tmp_path, d, rc.invented_meetings()[:8], "test")
    assert report["weights_parse"]["max_ulp"] <= 1
    assert report["tied"]["for_first"] == 5
    assert report["passed"], [r for r in report["rows"] if not r["agrees"]]
    assert report["tied"]["ra_max_diff_shared_ranks"] > 0.1   # the tie rule does differ


def test_a_tie_below_first_counts_as_a_tie():
    # hike only: cut and hold level in every draw, below first
    d = D.generate(100)
    claims = [rc._claim("B6", "hike_supporting", "journalist", 1)]
    py = rc.python_figures(rc.priorities(claims, d), d.criterion_weights)
    assert py.tied and not py.tied_first
    assert py.ra[0].tolist() == [0, 0.5, 0.5] and py.smaa_ra[0].tolist() == [0, 1, 0]
    assert np.array_equal(py.ra[:, 0], py.smaa_ra[:, 0])
