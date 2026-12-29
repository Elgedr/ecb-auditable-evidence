"""Tests of the live test with the mock backend. No API call."""

import json

import pytest

from extraction import client, live_test, probe, prompt, schema
from extraction.test_runs import COMMIT, clean_git, path_and_label, sleep  # noqa: F401
from extraction.view import check_record
from registry import coding_text


def test_the_invented_records_are_whole_and_hash_correctly():
    recs = live_test.records()
    assert set(recs) == {"A", "B"}
    for r in recs.values():
        check_record(r)
        assert 8 <= len(r["sentences"]) <= 12 and len(r["headings"]) == 1
        assert "[context]" in coding_text.view(r)


def answer_from_view(request):
    """Copies S1 as a claim, S3 with its label, and S5 as an exclusion."""
    user = request["input"][-1]["content"]
    if "Atlantis" in user:
        return client.response_body({"decision": "dont_know", "deposit_rate_change_bp": None})
    lines = {l.split("  ", 1)[0]: l.split("  ", 1)[1] for l in user.split("\n") if l.startswith("S")}
    path, label = path_and_label()
    claim = lambda span: {"verbatim_span": span, "criterion": "A1", "tree_path": schema.option("A1", path),
                          "attribution_type": "journalist", "forced_branch": False}
    return client.response_body({"claims": [claim(lines["S1"]), claim(f"S3 {lines['S3']}")],
                                 "exclusions": [{"verbatim_span": lines["S5"], "reason": "Reuters poll"}]})


def test_the_live_test_calls_a_b_a_then_the_probe_and_reports(tmp_path):
    backend = client.MockBackend(answer_from_view)
    rep = live_test.run(tmp_path, backend, sleep=sleep)
    users = [r["input"][-1]["content"] for r in backend.sent]
    recs = live_test.records()
    assert users[:3] == [coding_text.view(recs[k]) for k in ("A", "B", "A")]
    assert [x["role"] for x in backend.sent[0]["input"]] == ["system", "user"]
    assert backend.sent[0]["input"][0]["content"] == prompt.build().text
    assert backend.sent[3]["input"] == [{"role": "user", "content": live_test.probe_question()}]
    assert "the Central Bank of Atlantis" in live_test.probe_question() and "1 January 2000" in live_test.probe_question()
    assert backend.sent[3]["text"]["format"]["name"] == probe.NAME
    assert [c["call"] for c in rep["calls"]] == ["1-A", "2-B", "3-A", "4-probe"]
    assert all(c["http_status"] == 200 and c["schema_accepted"] for c in rep["calls"])
    assert rep["calls"][0]["usage"] == {"input_tokens": 1000, "cached_tokens": 800, "output_tokens": 50}
    for d in rep["documents"]:
        assert (d["claims"], d["exclusions"], d["claims_span_verified"], d["exclusions_span_verified"]) == (2, 1, 1, 1)
        assert len(d["label_in_span"]) == 1 and d["label_in_span"][0].startswith("S3 ")
        assert d["paths_from_L1_1"] == 2 * int(path_and_label()[0].startswith("L1.1"))   # both claims
        assert [(i["kind"], i["sentences"]) for i in d["items"]] == [
            ("claim", "S1"), ("claim", "unverified"), ("exclusion", "S5")]
        assert d["items"][0]["tree_option"] == schema.option("A1", d["items"][0]["tree_path"])
        assert {"S1", "S5"} <= {row["sentences"] for row in d["beside_expected"]}
        assert any(row["expected"] for row in d["beside_expected"])
    assert rep["a_answers_identical"] is True
    assert rep["probe_answer"] == {"decision": "dont_know", "deposit_rate_change_bp": None}
    folder = tmp_path / "runs" / rep["run_id"]
    m = json.loads((folder / "manifest.json").read_text())
    assert m["run_type"] == "live_test" and m["analysed"] is False and m["code"]["commit"] == COMMIT
    assert m["model"]["returned"] == [client.MODEL] and m["ended_utc"]
    assert sorted(p.name for p in (folder / "calls").iterdir()) == ["1-A.json", "2-B.json", "3-A.json", "4-probe.json"]
    assert not (tmp_path / "registry").exists() and not (tmp_path / "coding").exists()


def test_a_rejected_schema_is_reported_not_raised(tmp_path):
    def reject(request):
        raise client.RequestError("HTTP 400: invalid schema", 400)
    rep = live_test.run(tmp_path, client.MockBackend(reject), sleep=sleep)
    assert [(c["http_status"], c["schema_accepted"]) for c in rep["calls"]] == [(400, False)] * 4
    assert all(d["failure"] == "no response" for d in rep["documents"])
    assert rep["a_answers_identical"] is None


def test_different_a_answers_are_reported(tmp_path):
    n = {"A": 0}

    def varying(request):
        body = answer_from_view(request)
        if "doc_feedface0a" in request["input"][-1]["content"]:
            n["A"] += 1
            if n["A"] == 2:
                body["output"][0]["content"][0]["text"] = json.dumps({"claims": [], "exclusions": []})
        return body
    rep = live_test.run(tmp_path, client.MockBackend(varying), sleep=sleep)
    assert rep["a_answers_identical"] is False


def test_the_live_test_refuses_uncommitted_code(tmp_path, clean_git):
    clean_git["dirty"] = True
    from extraction.runs import Refused
    with pytest.raises(Refused, match="uncommitted"):
        live_test.run(tmp_path, client.MockBackend(answer_from_view))
