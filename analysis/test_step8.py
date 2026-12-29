"""Step 8 on invented data: re-run and date-blind figures, verification
counts, the model-only analyses, and the §8 tables."""

import csv
from collections import Counter
from datetime import date

import numpy as np
import pytest

from analysis import decision as dm
from analysis import draws as D
from analysis import meetings as meetings_mod
from analysis import model_only, report, rq1, rq2, stability, verification
from analysis import variants as V
from analysis.evidence import Claim, Evidence
from analysis.meetings import Meeting

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None, "": None}


def c(doc, s, direction="neutral", crit="A1", attr="journalist", meeting="m-hike", forced=False):
    if crit == "other":
        direction = ""
    return Claim("", doc, meeting, s, s, crit, "L1.1", direction, VALUE[direction], attr, forced_branch=forced)


def mt(mid, decision, probe="recalled", after=False, previous="hold", gold=True):
    size = {"hike": 25, "hold": 0, "cut": -25}[decision]
    return Meeting(mid, decision, size, previous, decision != previous, False, gold, False, False,
                   date(2026, 1, 1), after, probe)


MEETINGS = [mt("m-hike", "hike"), mt("m-cut", "cut", probe="dont_know", after=True), mt("m-hold", "hold")]


# --- the direction of a changed label ------------------------------------------------------------

@pytest.mark.parametrize("a,b,realised,expected", [
    ("neutral", "leaning_hike", "hike", "towards"), ("leaning_hike", "neutral", "hike", "away"),
    ("neutral", "leaning_cut", "cut", "towards"), ("cut_supporting", "leaning_cut", "cut", "away"),
    ("leaning_hike", "neutral", "hold", "towards"), ("neutral", "leaning_cut", "hold", "away"),
    ("leaning_hike", "leaning_cut", "hold", "neither"),
    ("neutral", "no_direction", "hike", "to_no_direction"), ("no_direction", "neutral", "cut", "from_no_direction"),
    ("neutral", "neutral", "hike", None)])
def test_move(a, b, realised, expected):
    assert stability.move(c("d", 1, a), c("d", 1, b), realised) == expected


def _runs():
    main = [c("d1", 1, "neutral"), c("d1", 2, "leaning_hike"), c("d1", 3, crit="other"),
            c("d2", 1, "neutral", meeting="m-cut"), c("d2", 2, "leaning_cut", meeting="m-cut"),
            c("d3", 1, "leaning_hike", meeting="m-hold")]
    rerun = [c("d1", 1, "neutral"), c("d1", 2, "leaning_hike"),
             c("d2", 1, "neutral", meeting="m-cut"), c("d2", 2, "leaning_cut", meeting="m-cut"),
             c("d3", 1, "neutral", meeting="m-hold"), c("d3", 5, "neutral", meeting="m-hold")]
    blind = [c("d1", 1, "leaning_hike"), c("d1", 2, "neutral"), c("d1", 3, crit="other"),
             c("d2", 1, "leaning_cut", meeting="m-cut"), c("d2", 2, "no_direction", meeting="m-cut"),
             c("d3", 1, "leaning_hike", meeting="m-hold")]
    return Evidence("main", main), Evidence("rerun", rerun), Evidence("blind", blind)


def test_compare_runs():
    main, rerun, blind = _runs()
    realised = {m.meeting_id: m.decision for m in MEETINGS}
    r = stability.compare(main, rerun, realised)
    assert (r["claims_main"], r["claims_other"], r["pairs"]) == (6, 6, 5)
    assert r["share_main_paired"] == pytest.approx(5 / 6) and r["share_paired"] == pytest.approx(10 / 12)
    assert r["direction_pairs"] == 5 and r["direction_agreement"] == pytest.approx(4 / 5)
    assert r["moves"]["towards"] == 1                     # d3: leaning_hike to neutral at a hold
    d = stability.compare(main, blind, realised)
    assert d["pairs"] == 6 and d["direction_pairs"] == 5
    assert d["moves"] == {"towards": 2, "away": 1, "neither": 0, "to_no_direction": 1, "from_no_direction": 0}
    # every paired claim with a label is in the denominator; a change to no_direction counts
    assert d["changed"] == 4 and d["change_rate"] == pytest.approx(4 / 5)
    assert r["change_rate"] == pytest.approx(1 / 5)


def test_stability_groups_and_difference():
    main, rerun, blind = _runs()
    docs = {"d1": "m-hike", "d2": "m-cut", "d3": "m-hold", "d4": "m-hold"}       # d4: no claims
    out = stability.stability(main, rerun, blind, MEETINGS, documents=docs, replicates=300)
    assert out["all"]["documents"] == 4
    assert out["probe_dont_know"]["documents"] == 1 and out["after_release"]["documents"] == 1
    assert out["probe_recalled"]["documents"] == 3 and out["probe_wrong"]["documents"] == 0
    diff = out["all"]["change_rate_difference"]
    assert diff["value"] == pytest.approx(4 / 5 - 1 / 5)
    assert diff["low"] <= diff["value"] <= diff["high"]
    assert "change_rate_difference" not in out["probe_wrong"]


# --- verification ---------------------------------------------------------------------------------

def test_verification_counts():
    ev = Evidence("model", [c("d1", 1, forced=True), c("d1", 2, crit="B1", forced=True), c("d1", 3)],
                  unverified=Counter({"A1": 2, "other": 1}))
    rej = verification.rejected(ev, [{"document_id": "x", "reason": "schema"}] * 3)
    assert rej["schema_failures"] == 3 and rej["schema_failures_by_reason"] == {"schema": 3}
    assert rej["span_failures"] == 3 and rej["span_failures_by_criterion"]["A1"] == 2
    f = verification.forced(ev)
    assert f["A1"] == 1 and f["B1"] == 1 and f["A2"] == 0


def test_row72():
    claims = ([c("d1", i, "leaning_hike", attr="journalist") for i in range(15)]
              + [c("d1", 20 + i, "neutral", attr="journalist") for i in range(5)]
              + [c("d2", i, "cut_supporting", attr="journalist", meeting="m-cut") for i in range(4)]
              + [c("d3", i, "hike_supporting", attr="journalist", meeting="m-hold") for i in range(9)]  # no move
              + [c("d1", 40 + i, "no_direction", attr="journalist") for i in range(9)]                 # not graded
              + [c("d1", 60, "cut_supporting", attr="external_named")])
    rows = {r["attribution_type"]: r for r in verification.pointing(Evidence("x", claims), MEETINGS)}
    j = rows["journalist"]
    assert (j["directional_claims"], j["pointing"]) == (24, 19) and j["compared"]
    assert (j["low"], j["high"]) == pytest.approx(rq1.wilson(19, 24))
    e = rows["external_named"]
    assert (e["directional_claims"], e["pointing"], e["compared"]) == (1, 0, False)
    assert rows["ecb_institutional"]["share"] is None


# --- model-only ----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def d():
    return D.generate(400)


def test_model_only(d, tmp_path):
    claims = {"m-hike": [c("d1", 1, "hike_supporting", crit="A4"), c("d1", 2, "leaning_hike")],
              "m-cut": [c("d2", 1, "cut_supporting", meeting="m-cut"), c("d2", 2, "no_direction", meeting="m-cut")],
              "m-hold": [c("d3", 1, "neutral", crit="A4", meeting="m-hold")]}
    decisions = {m.meeting_id: dm.decide(claims[m.meeting_id], m.decision, d) for m in MEETINGS}
    a4 = model_only.a4_by_decision(decisions, MEETINGS)
    assert a4["tightening"]["meetings"] == 1 and a4["tightening"]["mean"] > 0
    assert a4["holding"]["meetings"] == 1
    a1 = model_only.a1_labels([x for v in claims.values() for x in v], MEETINGS)
    assert a1["hike"]["leaning_hike"] == 1 and a1["cut"]["cut_supporting"] == 1 and a1["cut"]["no_direction"] == 1
    assert a1["hold"] == {lab: 0 for lab in a1["hold"]}
    ch = model_only.change_vs_continuation(decisions, MEETINGS)
    assert ch["change"]["meetings"] == 2 and ch["continuation"]["meetings"] == 1
    assert ch["change"]["realised_modal"] == 2
    we = {r["meeting_id"]: r for r in model_only.without_evidence(decisions, MEETINGS)}
    assert we["m-hold"]["absent"] == 14 and we["m-hold"]["without_directional_evidence"] == 14
    assert we["m-cut"]["uninformed"] == 0                  # A1 has a directional claim
    n = model_only.write_local_priorities(tmp_path / "lp.csv", decisions)
    assert n == 45
    rows = list(csv.DictReader(open(tmp_path / "lp.csv")))
    hike_a4 = next(r for r in rows if r["meeting_id"] == "m-hike" and r["criterion"] == "A4")
    assert (float(hike_a4["cut"]), float(hike_a4["hold"]), float(hike_a4["hike"])) == (0, 0, 1)
    assert hike_a4["status"] == dm.DIRECTIONAL


# --- the §8 tables -------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def all_meetings():
    return meetings_mod.load(probe=False)


def test_templates_have_labels_and_no_values(all_meetings):
    tables = report.templates(all_meetings)
    keys = [t.key for t in tables]
    assert len(set(keys)) == len(keys)
    for t in tables:
        assert all(len(r) == len(t.columns) for r in t.rows), t.key
    by = {t.key: t for t in tables}
    # every value cell empty in the result-only tables
    for k in ("8.2_prf", "8.2_alpha", "8.2_typology", "8.4_checks", "8.7_leakage", "8.3_all_rungs"):
        assert all(cell == "" for r in by[k].rows for cell in r[2 if k == "8.4_checks" else 1:]), k


def test_table_8_2_labels_follow_the_thesis(all_meetings):
    labels = [r[0] for r in report.selected_with_claim(all_meetings).rows]
    assert len(labels) == 35 and labels[-1] == "Total"
    for expected in ("2022-10-27 G", "2023-03-16 P", "2023-09-14 G †", "2024-06-06 D", "2025-04-17 D",
                     "2026-06-11 P", "2026-09-10 G", "2022-07-21"):
        assert expected in labels


def test_section_8_3_columns_follow_the_thesis(all_meetings):
    t = report.by_meeting(all_meetings)
    assert t.columns == ["Meeting", "Realised decision", "Contested", "Change", "Modal decision (rung 2 / rung 3)",
                         "Acceptability of realised decision (rung 2 / rung 3)", "Difference (rung 3 − rung 2)",
                         "Brier score (rung 2 / rung 3)", "Near-tie in rung 2"]
    assert t.rows[0][:4] == ["2022-10-27", "Hike (+75)", "no", "no"]
    assert t.rows[1][:4] == ["2023-09-14 †", "Hike (+25)", "yes", "no"]
    assert t.rows[4][:2] == ["2024-09-12", "Cut (−25)"]
    assert [r[0] for r in t.rows[8:]] == ["All eight", "Without †", "Change meetings (3)",
                                          "Continuation meetings (5)"]
    assert report.criteria_behind(all_meetings).columns == [
        "Meeting", "Leading criterion (rung 2 / rung 3)", "Criteria in opposite directions",
        "Same decision, different reasons", "Criteria without directional evidence (rung 2 / rung 3)"]
    assert report.all_rungs(all_meetings).columns == [
        "Meeting", "Rung 1", "Rung 1b", "Rung 2", "Rung 2b", "Rung 3", "Rung 4 (SMA)", "Rung 5 (poll)"]


def test_filled_rq1_tables():
    gold = Evidence("gold", [c("d1", i, "leaning_hike") for i in range(1, 21)] + [c("d1", 30, crit="A2")])
    model = Evidence("model", [c("d1", i, "leaning_hike") for i in range(1, 19)]
                     + [c("d1", 19, "leaning_cut"), c("d1", 30, crit="A3")])
    res = rq1.score(gold, model, rq1.criterion_set(gold))
    prf = {r[0]: r for r in report.prf(res).rows}
    assert prf["A1"][1:6] == ["20", "19", "19", "0", "1"]
    assert prf["A1"][8].startswith(f"{19 / 19.5:.3f} [")
    assert prf["A2"][6] == "" and prf["A2"][9] == "no"          # counts only
    typ = {r[0]: r[1] for r in report.typology(res).rows}
    assert typ["Miss"] == "1" and typ["Direction error: side"] == "1"
    m = report.direction_matrix(res)
    assert m.rows[1][1 + 1] == "18"                              # leaning_hike / leaning_hike


def test_filled_rq2_and_checks(d, all_meetings):
    gold = [m for m in all_meetings if m.gold]
    r2 = {m.meeting_id: dm.decide([c("d", 1, "hike_supporting" if m.decision == "hike" else "neutral")],
                                  m.decision, d) for m in gold}
    s = rq2.summary(all_meetings, r2, r2)
    t = report.by_meeting(all_meetings, s)
    assert t.rows[0][4] == "hike / hike" and t.rows[8][4] == "same at 8 of 8"
    assert t.note.endswith("yes.")                               # the same evidence in both rungs: no gap
    assert t.rows[8][6] == "mean signed 0.000; mean absolute 0.000"
    inputs = {m.meeting_id: V.MeetingInput([c("d", 1, "leaning_hike")], m.decision) for m in gold}
    results = {("leaning_full", "gold"): V.run("leaning_full", inputs, d)}
    ck = {(r[0], r[1]): r for r in report.checks(results).rows}
    row = ck[("Leaning claims counted fully for their side", "Rung 2 (gold)")]
    assert row[3] != "" and ck[("Ideal-mode synthesis", "Rung 2 (gold)")][4] == "not run"
