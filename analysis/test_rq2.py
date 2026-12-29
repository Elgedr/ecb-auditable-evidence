"""The RQ2 summaries, on invented results only."""

from datetime import date

import pytest

from analysis import config, rq2
from analysis import decision as dm
from analysis.meetings import Meeting
from extraction import runs as runs_mod

GOLD = ("2022-10-27", "2023-09-14", "2024-03-07", "2024-07-18", "2024-09-12", "2024-10-17",
        "2026-04-30", "2026-09-10")
REALISED = ("hike", "hike", "hold", "hold", "cut", "cut", "hold", "hike")


def meeting(mid, decision, previous="hold", gold=True, probe="recalled", after=False):
    return Meeting(mid, decision, {"hike": 25, "hold": 0, "cut": -25}[decision], previous,
                   decision != previous, False, gold, False, False, date.fromisoformat(mid), after, probe)


MEETINGS = [meeting(m, r) for m, r in zip(GOLD, REALISED)]


def decision(acc, realised, leading="none", contributions=None, status=None):
    acc = dict(zip(dm.ALTERNATIVES, acc))
    contributions = contributions or {c: 0.0 for c in dm.CRITERIA}
    return dm.Decision(acceptability=acc, rank_acceptability={}, tie_share=0.0, central_weights={},
                       central_draws={}, central_flagged={}, realised=realised, contributions=contributions,
                       leading=leading, pillar_contributions={}, equal_weights={},
                       status=status or {c: dm.DIRECTIONAL for c in dm.CRITERIA}, labels={})


def point(r, p):
    """p on the realised decision, the rest on the next alternative."""
    other = {"cut": "hold", "hold": "hike", "hike": "hold"}[r]
    return tuple(p if a == r else (1 - p if a == other else 0.0) for a in dm.ALTERNATIVES)


def rungs(p2, p3):
    r2 = {m: decision(point(r, p2[i]), r) for i, (m, r) in enumerate(zip(GOLD, REALISED))}
    r3 = {m: decision(point(r, p3[i]), r) for i, (m, r) in enumerate(zip(GOLD, REALISED))}
    return r2, r3


# --- the small-gap rule at its edges -------------------------------------------------------------

def test_small_gap_7_of_8_with_0_099():
    p2 = [0.9] * 8
    p3 = [0.9 - 0.099] * 7 + [0.3]               # the last changes its modal decision
    rows = rq2.per_meeting(MEETINGS, *rungs(p2, p3))
    rows[-1]["difference"] = -0.099               # keep the mean absolute difference at 0.099
    out = rq2.small_gap(rows)
    assert out["same_modal"] == 7 and out["same_modal_needed"] == 7
    assert out["mean_abs_difference"] == pytest.approx(0.099)
    assert out["small_gap"]


def test_small_gap_7_of_8_with_0_100():
    rows = rq2.per_meeting(MEETINGS, *rungs([0.9] * 8, [0.8] * 7 + [0.3]))
    for r in rows:
        r["difference"] = -0.1
    out = rq2.small_gap(rows)
    assert out["same_modal"] == 7 and not out["small_gap"]    # 0.100 is not below 0.10


def test_small_gap_6_of_8():
    rows = rq2.per_meeting(MEETINGS, *rungs([0.9] * 8, [0.9] * 6 + [0.3, 0.3]))
    for r in rows:
        r["difference"] = 0.0
    assert not rq2.small_gap(rows)["small_gap"]


# --- September 2023 ------------------------------------------------------------------------------

def test_september_2023_flag():
    # all close but 2023-09-14, whose large gap lifts the mean absolute difference over 0.10
    p2 = [0.9] * 8
    p3 = [0.85] * 8
    p3[1] = 0.45
    out = rq2.summary(MEETINGS, *rungs(p2, p3))
    assert not out["all"]["small_gap"]["small_gap"]
    assert out[f"without_{config.SEPTEMBER_2023}"]["small_gap"]["small_gap"]
    assert out[f"without_{config.SEPTEMBER_2023}"]["small_gap"]["meetings"] == 7
    assert out["flagged"]


def test_no_flag_when_both_agree():
    out = rq2.summary(MEETINGS, *rungs([0.9] * 8, [0.85] * 8))
    assert out["all"]["small_gap"]["small_gap"] and not out["flagged"]


# --- per meeting ---------------------------------------------------------------------------------

def test_per_meeting_fields():
    r2, r3 = rungs([0.9] * 8, [0.85] * 8)
    r2[GOLD[0]] = decision((0, 0.46, 0.54), "hike", leading="A1",
                           contributions={**{c: 0.0 for c in dm.CRITERIA}, "A1": 0.3, "A2": -0.1},
                           status={**{c: dm.DIRECTIONAL for c in dm.CRITERIA}, "B3": dm.ABSENT})
    r3[GOLD[0]] = decision((0, 0.15, 0.85), "hike", leading="A2",
                           contributions={**{c: 0.0 for c in dm.CRITERIA}, "A1": -0.2, "A2": 0.4})
    row = rq2.per_meeting(MEETINGS, r2, r3)[0]
    assert row["near_tie_2"] and row["modal_2"] == row["modal_3"] == "hike"
    assert row["difference"] == pytest.approx(0.31)
    assert row["brier_2"] == pytest.approx(0.46 ** 2 * 2)
    assert row["without_evidence_2"] == ["B3"] and row["without_evidence_3"] == []
    assert row["opposite_signs"] == ["A1", "A2"]
    assert row["same_decision_different_reasons"]


def test_groups():
    out = rq2.summary(MEETINGS, *rungs([0.9] * 8, [0.8] * 8))["all"]
    assert set(out["by_decision"]) == {"cut", "hold", "hike"}
    assert out["by_decision"]["hold"]["meetings"] == 3
    assert sum(g["meetings"] for g in out["by_change"].values()) == 8
    assert out["by_probe"]["recalled"]["meetings"] == 8


def test_all_rungs():
    r2, r3 = rungs([0.9] * 8, [0.8] * 8)
    rows = rq2.all_rungs(MEETINGS, r2, {"main": r3}, rung2b={GOLD[2]: r2[GOLD[2]]},
                         sma={GOLD[2]: {"cut": 0.1, "hold": 0.9, "hike": 0.0}}, polls={GOLD[2]: (0, 10, 10)})
    row = rows[2]
    assert row["1"] == 1.0 and row["2"] == 0.9 and row["2b"] == 0.9 and row["3:main"] == 0.8
    assert row["4"] == 0.9 and row["5"] == 0.5 and row["5_tied"]
    assert "2b" not in rows[0]


# --- two extraction runs -------------------------------------------------------------------------

def test_modal_comparison_only_where_modal_decisions_differ(tmp_path):
    r2, main = rungs([0.9] * 8, [0.8] * 8)
    _, rerun = rungs([0.9] * 8, [0.8] * 6 + [0.3, 0.8])          # 2026-04-30 differs
    out = rq2.two_runs(MEETINGS, r2, "main-1", main, "rerun-1", rerun)
    assert [d["meeting_id"] for d in out["modal_differs"]] == ["2026-04-30"]
    rq2.write_modal_comparison(tmp_path, out["modal_differs"])
    rows = runs_mod._comparison(tmp_path)                         # as extraction reads it
    assert rows == [{"meeting_id": "2026-04-30", "main_run_id": "main-1", "rerun_id": "rerun-1",
                     "main_modal": "hold", "rerun_modal": "hike"}]
    same = rq2.two_runs(MEETINGS, r2, "main-1", main, "rerun-1", main)
    rq2.write_modal_comparison(tmp_path, same["modal_differs"])
    assert runs_mod._comparison(tmp_path) == []


def test_extra_rerun_spread():
    r2, main = rungs([0.9] * 8, [0.8] * 8)
    _, rerun = rungs([0.9] * 8, [0.6] * 8)
    extra = {f"extra-{i}": {GOLD[6]: decision(point("hold", p), "hold")} for i, p in enumerate((0.4, 0.7))}
    out = rq2.two_runs(MEETINGS, r2, "main-1", main, "rerun-1", rerun, extra)
    s = out["extra_rerun_spread"]
    assert list(s) == [GOLD[6]]
    assert s[GOLD[6]]["runs"] == 4 and s[GOLD[6]]["range"] == pytest.approx(0.4)


def test_near_tie_edge():
    assert rq2.near_tie({"cut": 0, "hold": 0.4501, "hike": 0.5499})
    assert not rq2.near_tie({"cut": 0, "hold": 0.45, "hike": 0.55})        # 0.10 apart: not less
