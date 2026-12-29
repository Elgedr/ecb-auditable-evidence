"""The metric response test, on invented claims only."""

import csv
import hashlib
import json

import numpy as np
import pytest

from analysis import cli
from analysis import metric_response as mr
from analysis.evidence import Claim, Evidence
from claims.trees import CRITERIA
from extraction.runs import JsonlLog, Refused

VALUE = mr.VALUE


def c(doc, first, last=None, crit="A1", direction="hike_supporting", attr="journalist", cid=""):
    if crit == "other":
        direction = ""
    return Claim(cid, doc, "m", first, first if last is None else last, crit, "L1.1", direction,
                 VALUE.get(direction), attr)


def invented():
    rnd = np.random.default_rng(1)
    dirs = list(VALUE)
    claims, sentences = [], {}
    for d in range(6):
        doc = f"doc_{d:010d}"
        sentences[doc] = 30
        s = 1
        while s < 27:
            last = s + int(rnd.integers(0, 3))
            crit = CRITERIA[int(rnd.integers(0, 15))] if rnd.random() > 0.1 else "other"
            claims.append(c(doc, s, last, crit, dirs[int(rnd.integers(0, 6))],
                            ("journalist", "external_named")[int(rnd.integers(0, 2))], cid=f"{d}-{s}"))
            s = last + 1 + int(rnd.integers(0, 2))
    return Evidence("gold", claims), sentences


def rng():
    return np.random.default_rng(0)


# --- the errors ----------------------------------------------------------------------------------

def test_delete():
    ev, sentences = invented()
    s = mr.series("delete", ev.claims, sentences, rng())
    assert s.units == len(ev.claims)
    assert len(s.build(5)) == len(ev.claims) - 5
    assert s.build(0) == ev.claims and s.build(s.units) == []
    assert set(map(id, s.build(5))) <= set(map(id, s.build(3)))          # nested


def test_add():
    ev, sentences = invented()
    free = mr.free_sentences(ev.claims, sentences)
    s = mr.series("add", ev.claims, sentences, rng())
    assert s.units == len(free) > 0
    copy = s.build(s.units)
    added = copy[len(ev.claims):]
    assert copy[:len(ev.claims)] == ev.claims
    assert sorted((a.document_id, a.first) for a in added) == sorted(free)
    assert all(a.first == a.last and a.criterion in CRITERIA for a in added)
    assert all(a.direction_value == VALUE[a.direction] for a in added)


def test_swap_criterion():
    ev, sentences = invented()
    s = mr.series("swap_criterion", ev.claims, sentences, rng())
    assert s.units == sum(x.criterion in CRITERIA for x in ev.claims)
    copy = s.build(s.units)
    assert all(a.criterion != b.criterion and b.criterion in CRITERIA
               for a, b in zip(ev.claims, copy) if a.criterion != "other")
    assert all(a == b for a, b in zip(ev.claims, copy) if a.criterion == "other")


def test_flip_side():
    claims = [c("d", 1, direction="hike_supporting"), c("d", 2, direction="leaning_cut"),
              c("d", 3, direction="neutral"), c("d", 4, direction="no_direction"), c("d", 5, crit="other")]
    s = mr.series("flip_side", claims, {"d": 5}, rng())
    assert s.units == 2
    copy = s.build(2)
    assert [x.direction for x in copy[:4]] == ["cut_supporting", "leaning_hike", "neutral", "no_direction"]
    assert [x.direction_value for x in copy[:2]] == [-2, 1]


def test_move_grade():
    claims = [c("d", 1, direction="hike_supporting"), c("d", 2, direction="leaning_cut"),
              c("d", 3, direction="neutral")]
    copy = mr.series("move_grade", claims, {"d": 3}, rng()).build(2)
    assert [x.direction for x in copy] == ["leaning_hike", "cut_supporting", "neutral"]
    assert [x.direction_value for x in copy] == [1, -2, 0]


def test_split():
    claims = [c("d", 1, 3), c("d", 5), c("d", 6, 7)]
    s = mr.series("split", claims, {"d": 8}, rng())
    assert s.units == 2
    copy = s.build(2)
    assert [(x.first, x.last) for x in copy] == [(1, 1), (2, 2), (3, 3), (5, 5), (6, 6), (7, 7)]


def test_metrics_at_rate_zero():
    ev, _ = invented()
    m = mr.metrics(ev, list(ev.claims))
    assert m["precision"] == m["recall"] == m["f1"] == 1.0
    assert m["direction_agreement"] == m["side_agreement"] == m["attribution_agreement"] == 1.0
    assert m["direction_alpha_nominal"] == pytest.approx(1.0)


def test_responses_on_invented_claims():
    ev, sentences = invented()
    result = mr.run(ev, sentences, rates=(0, 20, 50, 100), repeats=3)
    cells = mr.cells(result)
    # every error type, split included, has units here and is tested
    assert all(result["units"][e] > 0 for e in mr.ERRORS)
    assert not [x for x in cells if x["verdict"] == mr.NOT_TESTABLE]
    assert len(cells) == sum(len(v[mr.FALL]) + len(v[mr.FLAT]) for v in mr.EXPECTED.values())
    assert mr.passed(cells), [x for x in cells if x["verdict"] != mr.HOLDS]
    rec = result["values"]["delete"]["recall"]
    assert rec[0].tolist() == [1.0] * 3 and rec[-1].tolist() == [0.0] * 3
    # deleting every claim leaves nothing to score: precision undefined, not failed
    assert np.isnan(result["values"]["delete"]["precision"][-1]).all()


def test_the_run_is_fixed_by_its_seed():
    ev, sentences = invented()
    a = mr.run(ev, sentences, rates=(0, 50), repeats=2)
    b = mr.run(ev, sentences, rates=(0, 50), repeats=2)
    for e in mr.ERRORS:
        for m in mr.METRICS:
            assert np.array_equal(a["values"][e][m], b["values"][e][m], equal_nan=True)


# --- the pass rule -------------------------------------------------------------------------------

def arr(*means):
    return np.array([[m, m] for m in means], dtype=float)


def test_fall_rule():
    assert mr.judge(mr.FALL, arr(1, 0.9, 0.9, 0.5, 0)) == mr.HOLDS
    assert mr.judge(mr.FALL, arr(1, 0.8, 0.85, 0.5, 0)) == mr.FAILS        # rises once
    assert mr.judge(mr.FALL, arr(1, 1, 1)) == mr.FAILS                     # never lower
    assert mr.judge(mr.FALL, arr(1, 0.5, np.nan)) == mr.HOLDS              # undefined at 100%
    assert mr.judge(mr.FALL, arr(np.nan, np.nan)) == mr.UNDEFINED
    # the mean over repeats decides, not each repeat
    assert mr.judge(mr.FALL, np.array([[1, 1], [0.6, 1.0], [0.7, 0.8]])) == mr.HOLDS


def test_flat_rule():
    assert mr.judge(mr.FLAT, arr(1, 1, np.nan)) == mr.HOLDS
    assert mr.judge(mr.FLAT, np.array([[1, 1], [1, 0.99], [1, 1]])) == mr.FAILS
    assert mr.judge(mr.FLAT, arr(np.nan, np.nan)) == mr.UNDEFINED


def test_no_units_is_not_testable():
    ev = Evidence("gold", [c("d", 1), c("d", 3, crit="A2")])          # no multi-sentence claim
    result = mr.run(ev, {"d": 4}, rates=(0, 50, 100), repeats=2)
    assert result["units"]["split"] == 0
    split = [x for x in mr.cells(result) if x["error"] == "split"]
    assert {x["verdict"] for x in split} == {mr.NOT_TESTABLE} and all(x["units"] == 0 for x in split)
    assert mr.passed(split)


def test_passed():
    assert mr.passed([{"verdict": mr.HOLDS}, {"verdict": mr.UNDEFINED}, {"verdict": mr.NOT_TESTABLE}])
    assert not mr.passed([{"verdict": mr.HOLDS}, {"verdict": mr.FAILS}])


# --- the command ---------------------------------------------------------------------------------

class Args:
    def __init__(self, dev):
        self.dev = dev
        self.root = None


def _pilot_root(tmp_path, ev, sentences):
    (tmp_path / "coding").mkdir()
    (tmp_path / "work").mkdir()
    for doc, n in sentences.items():
        (tmp_path / "coding" / f"{doc}.json").write_text(
            json.dumps({"sentences": [{"n": i, "text": "x"} for i in range(1, n + 1)]}))
    with open(tmp_path / cli.PILOT_ORDER, "w", newline="") as f:
        f.write("position,document_id\n" + "".join(f"{i},{d}\n" for i, d in enumerate(sentences, 1)))
    fields = ("claim_id", "document_id", "meeting_id", "sentences", "criterion", "tree_path", "direction",
              "direction_value", "attribution_type", "span_verified")
    with open(tmp_path / cli.PILOT_CLAIMS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for x in ev.claims:
            w.writerow({"claim_id": x.claim_id, "document_id": x.document_id, "meeting_id": "m",
                        "sentences": f"S{x.first}" + (f"-S{x.last}" if x.last > x.first else ""),
                        "criterion": x.criterion, "tree_path": x.tree_path, "direction": x.direction,
                        "direction_value": "" if x.direction_value is None else x.direction_value,
                        "attribution_type": x.attribution_type, "span_verified": "True"})
    digest = hashlib.sha256((tmp_path / cli.PILOT_CLAIMS).read_bytes()).hexdigest()
    log = JsonlLog(tmp_path)
    log.log_event("pilot_freeze", {"files_sha256": {cli.PILOT_CLAIMS: digest}})
    return log


def test_dev_run_writes_and_prints_no_ids(tmp_path, capsys, monkeypatch):
    ev, sentences = invented()
    log = _pilot_root(tmp_path, ev, sentences)
    monkeypatch.setattr(mr.config, "METRIC_RESPONSE_REPEATS", 2)
    monkeypatch.setattr(mr.config, "METRIC_RESPONSE_RATES", (0, 50, 100))
    assert cli.cmd_metric_response(Args(True), tmp_path, log) == 0
    out = capsys.readouterr().out
    assert "PASS" in out and "doc_" not in out
    folder = tmp_path / "analysis" / "dev"
    assert (folder / "metric_response_dev.json").exists()
    assert (folder / "metric_response_dev_cells.csv").exists()
    assert not [e for e in log.log_entries() if e["action"] == "metric_response"]


def test_dev_refuses_a_changed_pilot_file(tmp_path):
    ev, sentences = invented()
    log = _pilot_root(tmp_path, ev, sentences)
    with open(tmp_path / cli.PILOT_CLAIMS, "a") as f:
        f.write("\n")
    with pytest.raises(Refused, match="frozen SHA-256"):
        cli.cmd_metric_response(Args(True), tmp_path, log)


def test_official_run_refuses_before_the_freezes(tmp_path):
    log = JsonlLog(tmp_path)
    with pytest.raises(Refused, match="gold_freeze"):
        cli.cmd_metric_response(Args(False), tmp_path, log)
    log.log_event("gold_freeze", {"files_sha256": {}})
    with pytest.raises(Refused, match="analysis_freeze"):
        cli.cmd_metric_response(Args(False), tmp_path, log)


def test_draws_command_refuses_existing_files(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "clean_code", lambda: {"commit": "test"})
    from analysis import draws as D
    monkeypatch.setattr(D, "generate", lambda n=50: D.__dict__["Draws"](*[np.zeros((2, 15))] * 3,
                                                                          np.zeros((2, 7)), np.zeros(2)))
    assert cli.cmd_draws(None, tmp_path) == 0
    with pytest.raises(Refused, match="never regenerated"):
        cli.cmd_draws(None, tmp_path)
