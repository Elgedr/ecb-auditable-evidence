"""Step 9 on invented data: the new tables, the adjudication sheet and its
check, the coder mix."""

import csv
import hashlib
import json
from datetime import date

import numpy as np
import pytest

from analysis import adjudication as adj
from analysis import alpha, cli, coder_mix, report, rq2, rungs
from analysis import decision as dm
from analysis import draws as D
from analysis import meetings as meetings_mod
from analysis.evidence import Claim, Evidence
from extraction.runs import JsonlLog, Refused

VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None, "": None}


def c(doc, s, direction="neutral", crit="A1", attr="journalist", last=None, meeting="2024-03-07"):
    if crit == "other":
        direction = ""
    return Claim("", doc, meeting, s, last or s, crit, "L1.1", direction, VALUE[direction], attr)


@pytest.fixture(scope="module")
def d():
    return D.generate(400)


@pytest.fixture(scope="module")
def all_meetings():
    return meetings_mod.load(probe=False)


# --- the new tables ------------------------------------------------------------------------------

def test_templates_complete(all_meetings):
    tables = {t.key: t for t in report.templates(all_meetings)}
    for k in ("8.2_three_way", "8.3_brier", "8.5_rq3", "8.3_extra_reruns", "8.2_adjudication",
              "8.2_adjudication_row83"):
        assert k in tables
    assert len(tables["8.5_rq3"].rows) == 24                      # from 26 October 2023
    assert len(tables["8.3_brier"].rows) == 35 and tables["8.3_brier"].rows[-1][0] == "Mean"
    assert tables["8.3_brier"].columns[-1] == "Rung 5, untied polls"
    assert [r[0] for r in tables["8.3_extra_reruns"].rows][1] == "2023-09-14 †"
    cols = tables["8.2_row72"].columns
    assert cols[1].startswith("Gold (gold set):") and cols[5].startswith("Model (gold set):")
    assert cols[9].startswith("Model (main set):") and len(cols) == 13
    tw = tables["8.2_three_way"]
    assert [(r[0], r[1]) for r in tw.rows] == [
        ("Author–second coder", "all claims"), ("Model–author", "all claims"), ("Model–second coder", "all claims"),
        ("Model–author", "agreed units"), ("Model–second coder", "agreed units"),
        ("Model–author − author–second coder", "all claims"), ("Model–second coder − author–second coder", "all claims"),
        ("Model–author − model–second coder", "all claims"), ("Model–author − model–second coder", "agreed units")]
    assert all(cell == "" for r in tw.rows for cell in r[2:])


def test_row72_both_arms():
    g = [{"attribution_type": "journalist", "directional_claims": 30, "pointing": 20, "share": 2 / 3,
          "low": 0.5, "high": 0.8, "compared": True}]
    m = [{"attribution_type": "journalist", "directional_claims": 5, "pointing": 1, "share": 0.2,
          "low": 0.03, "high": 0.6, "compared": False}]
    row = next(r for r in report.row72(g, m).rows if r[0] == "journalist")
    assert row[1:5] == ["30", "20", "0.667 [0.500, 0.800]", "yes"]
    assert row[5:9] == ["5", "1", "0.200", "no"]                     # no interval below 20


def test_three_way_filled():
    author = Evidence("a", [c("d1", 1), c("d1", 2, "leaning_hike"), c("d2", 1, crit="A2")])
    second = Evidence("s", [c("d1", 1), c("d1", 2, "leaning_hike"), c("d2", 1, crit="A2")])
    model = Evidence("m", [c("d1", 1), c("d1", 2, "leaning_cut"), c("d2", 3, crit="A2")])
    out = alpha.three_way(author, second, model, {"d1": 4, "d2": 4}, ("A1", "A2"), replicates=100)
    t = report.three_way(out)
    first = t.rows[0]
    assert first[2].startswith("1.000 [")                              # author–second F1
    model_author = t.rows[1]
    assert model_author[2].startswith(f"{2 / 3:.3f}")                  # 2 pairs, 1 miss, 1 model-only
    assert model_author[3].startswith("0.500")                         # one of two directions agrees
    assert t.rows[5][2] != ""                                          # a difference is filled


def test_brier_table(all_meetings):
    ladder = rungs.ladder({"2024-03-07": "hold", "2026-04-30": "hold"},
                          {"2024-03-07": "hold", "2026-04-30": "hold"},
                          model={"3": {"2024-03-07": {"cut": 0, "hold": 0.6, "hike": 0.4}}},
                          polls={"2024-03-07": (0, 5, 5), "2026-04-30": (0, 9, 1)})
    t = report.brier(all_meetings, ladder)
    row = next(r for r in t.rows if r[0].startswith("2024-03-07"))
    assert row[1] == "0.000" and row[5] == "0.320" and row[7] == "0.500" and row[8] == ""
    assert t.rows[-1][7] == "0.250 (2)" and t.rows[-1][8] == "0.000 (1)"


def test_rq3_table(all_meetings):
    rows = {"2024-03-07": {"sma": {"cut": 0.1, "hold": 0.9, "hike": 0.0},
                           "rung3_subset": {"cut": 0.0, "hold": 0.6, "hike": 0.4},
                           "rung2_subset": {"cut": 0.0, "hold": 1.0, "hike": 0.0},
                           "poll": (2, 20, 0), "documents": {"rung3_subset": (10, 6), "rung2_subset": (10, 6)}}}
    t = report.rq3(all_meetings, rows)
    row = next(r for r in t.rows if r[0].startswith("2024-03-07"))
    cols = t.columns
    assert row[cols.index("SMA (cut / hold / hike)")] == "0.100 / 0.900 / 0.000"
    assert row[cols.index("Poll modal set")] == "hold"
    assert row[cols.index("Brier: SMA")] == "0.020"
    assert row[cols.index("Brier: Rung 3, SMA-deadline subset")] == "0.320"
    assert row[cols.index("Documents before → after: Rung 3, SMA-deadline subset")] == "10 → 6"
    assert row[cols.index("Brier: Rung 3, first ten pre-deadline stories")] == ""


def test_extra_reruns_table(all_meetings, d):
    gold = [m for m in all_meetings if m.gold]
    r = {m.meeting_id: dm.decide([c("x", 1, "hike_supporting")], m.decision, d) for m in gold}
    lean = {m.meeting_id: dm.decide([c("x", 1, "leaning_hike")], m.decision, d) for m in gold}
    extra = {"extra-1": {"2026-04-30": lean["2026-04-30"]}}
    out = rq2.two_runs(all_meetings, r, "main", r, "rerun", lean, extra)
    t = report.extra_reruns(all_meetings, out["extra_rerun_spread"])
    row = next(x for x in t.rows if x[0] == "2026-04-30")
    assert row[1] == "3" and row[2].startswith("main 0.000; rerun ")
    assert row[5].startswith("main hike; rerun hold|hike")
    assert next(x for x in t.rows if x[0] == "2022-10-27")[1] == "no extra re-runs"


# --- adjudication --------------------------------------------------------------------------------

def records(docs, n=6):
    return {doc: {"headline": f"Headline of {doc[-1]}",
                  "sentences": [{"n": i, "paragraph": i, "text": f"Sentence {i} on 14 March."} for i in range(1, n + 1)]}
            for doc in docs}


GOLD = Evidence("gold", [c("doc_000000000a", 1), c("doc_000000000a", 2, "leaning_hike"),
                         c("doc_000000000a", 3, crit="A2"), c("doc_000000000b", 1, attr="external_named"),
                         c("doc_000000000b", 4, "hike_supporting")])
MODEL = Evidence("model", [c("doc_000000000a", 1), c("doc_000000000a", 2, "leaning_cut", attr="ecb_institutional"),
                           c("doc_000000000a", 3, crit="A4"), c("doc_000000000b", 1),
                           c("doc_000000000b", 6, crit="B1")])
RECORDS = records(["doc_000000000a", "doc_000000000b"])


def test_discrepancies():
    found = adj.discrepancies(GOLD, MODEL, ("A1",))
    assert sorted(x.type for x in found) == sorted(["direction_error", "attribution_error", "criterion_error",
                                                    "attribution_error", "miss", "model_only"])


def test_sheet_is_blind_and_fixed():
    rows, key = adj.build(GOLD, MODEL, ("A1",), RECORDS)
    assert len(rows) == len(key) == 6
    for r in rows:
        assert not any("doc_" in cell or "2024" in cell for cell in r)
        assert r[1] in set(adj.SHOWN_TYPE.values())
    assert {k["a_arm"] for k in key} == {"gold", "model"}                 # both orders occur
    assert rows == adj.build(GOLD, MODEL, ("A1",), RECORDS)[0]           # seed 86
    assert "14 March" in rows[0][3]                                       # dates in the text are kept
    one_only = [r for r in rows if r[1] == "claim in one coding only"]
    assert all("no claim" in (r[4], r[8]) for r in one_only)


def _fill(rows, key, choose):
    sheet = []
    for r, k in zip(rows, key):
        s = dict(zip(adj.COLUMNS, r))
        s["decision"], s["note"] = choose(k)
        sheet.append(s)
    return sheet


def _a_for(k, departs):
    """The A/B choice that says `departs` departs."""
    if departs == "both":
        return "both depart"
    return "A departs" if k["a_arm"] == departs else "B departs"


def test_validate():
    rows, key = adj.build(GOLD, MODEL, ("A1",), RECORDS)
    sheet = _fill(rows, key, lambda k: ("", ""))
    assert len(adj.validate(sheet, key)) == 6
    sheet = _fill(rows, key, lambda k: (adj.CHOICES[2], ""))
    assert all("note" in e for e in adj.validate(sheet, key))
    sheet = _fill(rows, key, lambda k: (adj.CHOICES[3], ""))
    sheet[0]["A criterion"] = "C2"
    assert adj.validate(sheet, key) == ["row 1: a shown cell was changed"]


def test_category_mapping():
    assert adj.category("A departs", "model") == adj.MODEL_DEPARTS
    assert adj.category("B departs", "model") == adj.GOLD_DEPARTS
    assert adj.category("A departs", "gold") == adj.GOLD_DEPARTS
    assert adj.category(adj.CHOICES[2], "gold") == adj.BOTH_DEFENSIBLE


def test_check_counts_and_adjudicated_f1():
    criteria = ("A1",)
    rows, key = adj.build(GOLD, MODEL, criteria, RECORDS)
    out = adj.check(_fill(rows, key, lambda k: (_a_for(k, "gold"), "")), key, GOLD, MODEL, criteria)
    assert out["errors"] == [] and out["overall"]["gold departs"] == 6
    assert out["f1_adjudicated_overall"] == pytest.approx(1.0)           # the model's coding throughout
    assert out["f1_overall"] < 1
    out = adj.check(_fill(rows, key, lambda k: (_a_for(k, "model"), "")), key, GOLD, MODEL, criteria)
    assert out["overall"]["model departs"] == 6 and out["f1_adjudicated_overall"] == out["f1_overall"]
    by = out["by_criterion"]
    assert sum(sum(v.values()) for v in by.values()) == 6 and sum(by["A1"].values()) == 4


def test_row83():
    criteria = ("A1",)
    rows, key = adj.build(GOLD, MODEL, criteria, RECORDS)
    second = Evidence("second", [c("doc_000000000a", 1), c("doc_000000000a", 2, "leaning_cut"),
                                 c("doc_000000000a", 3, crit="A2")])
    out = adj.check(_fill(rows, key, lambda k: (_a_for(k, "gold" if k["type"] == "direction_error" else "model"),
                                                "")), key, GOLD, MODEL, criteria, second, {"doc_000000000a"})
    r83 = out["row83"]
    assert r83["model"] == {"discrepancies": 1, "gold_departs": 1, "share": 1.0}    # the direction error
    # the criterion error (second coder: A2, as gold) and the attribution error (second coder:
    # journalist, as gold)
    assert r83["gold"] == {"discrepancies": 2, "gold_departs": 0, "share": 0.0}
    assert r83["neither"]["discrepancies"] == 0


def _root(tmp_path):
    (tmp_path / "work").mkdir()
    (tmp_path / "coding").mkdir()
    run = tmp_path / "runs" / "main-1"
    run.mkdir(parents=True)
    fields = ("claim_id", "document_id", "meeting_id", "sentence_first", "sentence_last", "criterion",
              "tree_path", "direction", "direction_value", "attribution_type", "span_verified")

    def write(path, ev):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for x in ev.claims:
                w.writerow({"claim_id": "", "document_id": x.document_id, "meeting_id": x.meeting_id,
                            "sentence_first": x.first, "sentence_last": x.last, "criterion": x.criterion,
                            "tree_path": x.tree_path, "direction": x.direction,
                            "direction_value": "" if x.direction_value is None else x.direction_value,
                            "attribution_type": x.attribution_type, "span_verified": "True"})
    write(tmp_path / "work" / "claims_gold.csv", GOLD)
    (tmp_path / "work" / "exclusions_gold.csv").write_text("document_id,meeting_id,sentences,reason\n")
    write(run / "claims.csv", MODEL)
    (run / "exclusions.csv").write_text("document_id,meeting_id,sentence_first,sentence_last,reason,span_verified\n")
    (tmp_path / "work" / "gold_order.csv").write_text("position,document_id\n1,doc_000000000a\n2,doc_000000000b\n")
    for doc, rec in RECORDS.items():
        (tmp_path / "coding" / f"{doc}.json").write_text(json.dumps(rec))
    log = JsonlLog(tmp_path)
    digest = hashlib.sha256((tmp_path / "work" / "claims_gold.csv").read_bytes()).hexdigest()
    log.log_event("gold_freeze", {"files_sha256": {"claims_gold.csv": digest}})
    return log


def test_sheet_command_gate_and_once(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "clean_code", lambda: {"commit": "test"})
    log = _root(tmp_path)
    with pytest.raises(Refused, match="rq1_scored"):
        cli.cmd_adjudication_sheet(None, tmp_path, log)
    log.log_event("rq1_scored", {"run_id": "main-1", "criteria": ["A1"]})
    assert cli.cmd_adjudication_sheet(None, tmp_path, log) == 0
    assert "doc_" not in capsys.readouterr().out
    sheet = adj.read_sheet(tmp_path / adj.SHEET)
    assert len(sheet) == 6 and all("doc_" not in v for r in sheet for v in r.values())
    with pytest.raises(Refused, match="never overwritten"):
        cli.cmd_adjudication_sheet(None, tmp_path, log)
    # fill it and check it
    from openpyxl import load_workbook
    wb = load_workbook(tmp_path / adj.SHEET)
    ws = wb.active
    for row in ws.iter_rows(min_row=2):
        row[adj.COLUMNS.index("decision")].value = "both depart"
    wb.save(tmp_path / adj.SHEET)

    class A:
        second = None
    assert cli.cmd_adjudication_check(A(), tmp_path, log) == 0
    out = json.loads((tmp_path / adj.OUT / "adjudication.json").read_text())
    assert out["overall"]["both depart"] == 6
    assert (tmp_path / adj.OUT / "8.2_adjudication.md").exists()


# --- the coder mix -------------------------------------------------------------------------------

def test_acceptability_matches_decide(d):
    claims = [c("x", 1, "leaning_hike"), c("x", 2, "cut_supporting", crit="B1", attr="ecb_board_named")]
    assert dm.acceptability(claims, d) == pytest.approx(dm.decide(claims, "hold", d).acceptability)


def test_blocks():
    a = [c("d", 1, last=2), c("d", 4), c("e", 1)]
    s = [c("d", 2, last=3), c("d", 4), c("d", 7)]
    bs = coder_mix.blocks(a, s)
    assert [(len(x), len(y)) for x, y in bs] == [(1, 1), (1, 1), (0, 1), (1, 0)]
    assert [coder_mix.differs(b) for b in bs] == [True, False, True, True]


def test_identical_coders_give_identical_mixes(d):
    claims = [c("d", 1, "leaning_hike"), c("d", 2, "cut_supporting", crit="B1")]
    out = coder_mix.run({"m": {"author": claims, "second": list(claims), "realised": "hike", "rung3": None}},
                        d, n=20)["meetings"]["m"]
    assert out["blocks_differing"] == 0 and out["p05"] == out["p95"] == out["rung2"] == out["rung2b"]
    assert out["share_modal_differs"] == 0 and out["rung3_percentile"] is None


def test_mixes_vary_and_are_fixed_by_the_seed(d):
    author = [c("d", 1, "hike_supporting"), c("d", 3, "hike_supporting", crit="A4")]
    second = [c("d", 1, "cut_supporting"), c("d", 3, "cut_supporting", crit="A4")]
    x = {"m": {"author": author, "second": second, "realised": "hike",
               "rung3": {"cut": 0.5, "hold": 0.0, "hike": 0.5}}}
    a = coder_mix.run(x, d, n=200)["meetings"]["m"]
    assert a == coder_mix.run(x, d, n=200)["meetings"]["m"]
    assert a["blocks_differing"] == 2
    assert a["p05"] == 0 and a["p95"] == 1                       # all-cut and all-hike mixes occur
    # all-cut differs from rung 2's hike; of the two mixed combinations (hike against cut, about 0.5
    # each way) exactly one leaves hike modal: about half the mixes differ
    assert 0.4 < a["share_modal_differs"] < 0.65
    assert a["rung2"] == 1 and a["rung2b"] == 0 and a["rung2b_percentile"] > 0
    row = next(r for r in report.checks(coder_mix={"meetings": {"m": a}}).rows if r[0] == "(Optional) Coder mix")
    assert "5th–95th 0.000–1.000" in row[4]
