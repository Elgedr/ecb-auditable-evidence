"""Tests of the knowledge probe with the mock backend. No API call."""

import csv
import json
from datetime import date

import pytest

from extraction import client, probe, runs
from extraction.test_runs import COMMIT, clean_git, sleep  # noqa: F401

MEETINGS = probe.meetings()
ACTUAL = {m["meeting_id"]: m for m in MEETINGS}


def asked(request) -> str:
    """The meeting a request asks about, from its question."""
    text = request["input"][-1]["content"]
    for m in MEETINGS:
        d = date.fromisoformat(m["meeting_id"])
        if f" {d.day} {d:%B} {d.year}," in text:
            return m["meeting_id"]
    raise LookupError(text)


def knows_until(cutoff):
    """Right before the cutoff, dont_know after it."""
    def answer(request):
        m = ACTUAL[asked(request)]
        if m["meeting_id"] < cutoff:
            return client.response_body({"decision": m["actual_decision"],
                                         "deposit_rate_change_bp": m["actual_change_bp"]})
        return client.response_body({"decision": "dont_know", "deposit_rate_change_bp": None})
    return answer


def test_the_meetings_and_the_question():
    assert len(MEETINGS) == 34 and [m["meeting_id"] for m in MEETINGS] == sorted(ACTUAL)
    assert ACTUAL["2022-07-21"] == {"meeting_id": "2022-07-21", "actual_change_bp": 50, "actual_decision": "raise"}
    assert ACTUAL["2024-06-06"]["actual_decision"] == "cut" and ACTUAL["2024-06-06"]["actual_change_bp"] == -25
    assert ACTUAL["2025-07-24"]["actual_decision"] == "hold" and ACTUAL["2025-07-24"]["actual_change_bp"] == 0
    assert probe.question("2024-03-14") == (
        "At its monetary policy meeting on 14 March 2024, what did the ECB Governing Council decide "
        "about the deposit facility rate? Answer from your own knowledge. If you do not know, answer dont_know.")


def test_the_probe_calls_each_meeting_in_order_without_documents(tmp_path):
    backend = client.MockBackend(knows_until(probe.RELEASE_DATE))
    folder = probe.start(tmp_path, backend, "2025-08-31", "invented provider page, read 20.11.2026")
    m = probe.execute(tmp_path, backend, folder, sleep=sleep)
    assert [asked(r) for r in backend.sent] == [x["meeting_id"] for x in MEETINGS]
    r = backend.sent[0]
    assert [x["role"] for x in r["input"]] == ["user"]                 # no system message, no document
    assert r["text"]["format"]["name"] == "probe_v1" and r["text"]["format"]["strict"] is True
    assert r["text"]["format"]["schema"] == probe.SCHEMA
    assert (r["model"], r["temperature"], r["store"], r["reasoning"]) == (client.MODEL, 0, False, {"effort": "none"})
    assert m["hashes"] == probe.hashes() and m["code"]["commit"] == COMMIT
    assert m["knowledge_cutoff"] == {"date": "2025-08-31", "source": "invented provider page, read 20.11.2026"}
    assert m["release_date"] == "2025-12-11" and m["parameters"]["system_message"] == "none"
    assert m["tokens"]["calls"] == 34 and m["failures"]["count"] == 0
    with (folder / "probe.csv").open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 34 and rows[0]["direction_correct"] == "True" and rows[0]["size_correct"] == "True"
    assert rows[-1]["answer"] == "dont_know" and rows[-1]["direction_correct"] == ""
    rep = m["report"]
    before = sum(x["meeting_id"] < "2025-12-11" for x in MEETINGS)
    assert rep["release_date"]["before"]["share_answered"] == 1.0
    assert rep["release_date"]["before"]["accuracy"] == 1.0 and rep["release_date"]["before"]["answered"] == before
    assert rep["release_date"]["after"]["answered"] == 0 and rep["release_date"]["after"]["accuracy"] is None
    assert rep["knowledge_cutoff"]["date"] == "2025-08-31"
    assert rep["knowledge_cutoff"]["after"]["share_answered"] < 1
    assert rep["all"]["meetings"] == 34


def test_scoring_wrong_answers_and_missing_sizes(tmp_path):
    first_raise = next(x["meeting_id"] for x in MEETINGS if x["actual_decision"] == "raise")
    first_cut = next(x["meeting_id"] for x in MEETINGS if x["actual_decision"] == "cut")

    def answer(request):
        meeting = asked(request)
        m = ACTUAL[meeting]
        if m["actual_decision"] == "hold" or meeting == first_raise:
            # "hold" with no change given: a change of 0 for the size score
            return client.response_body({"decision": "hold", "deposit_rate_change_bp": None})
        if meeting == first_cut:
            return client.response_body({"decision": "cut", "deposit_rate_change_bp": None})
        wrong = "cut" if m["actual_decision"] == "raise" else "raise"
        return client.response_body({"decision": wrong, "deposit_rate_change_bp": m["actual_change_bp"]})
    folder = probe.start(tmp_path, client.MockBackend(answer))
    m = probe.execute(tmp_path, client.MockBackend(answer), folder, sleep=sleep)
    with (folder / "probe.csv").open(newline="") as fh:
        rows = {r["meeting_id"]: r for r in csv.DictReader(fh)}
    assert rows[first_raise]["size_correct"] == "False" and rows[first_cut]["size_correct"] == ""
    a = m["report"]["all"]
    holds = sum(x["actual_decision"] == "hold" for x in MEETINGS)
    assert a["answered"] == 34 and a["direction_correct"] == holds + 1      # the cut without a size
    assert a["size_given"] == 33 and a["size_correct"] == 34 - 2           # all but the two above
    assert "knowledge_cutoff" not in m["report"] and m["knowledge_cutoff"] is None


def test_a_refusal_or_bad_answer_is_a_failed_meeting_not_retried(tmp_path):
    def answer(request):
        meeting = asked(request)
        if meeting == "2022-07-21":
            return client.response_body(refusal="I can't.")
        if meeting == "2022-09-08":
            return client.response_body({"decision": "hike", "deposit_rate_change_bp": 75})
        return knows_until("2099")(request)
    backend = client.MockBackend(answer)
    folder = probe.start(tmp_path, backend)
    m = probe.execute(tmp_path, backend, folder, sleep=sleep)
    assert len(backend.sent) == 34
    assert m["failures"] == {"count": 2, "reasons": {"refusal": 1, "schema": 1}}
    assert m["report"]["all"]["failed"] == 2 and m["report"]["all"]["answered"] == 32


def test_the_probe_runs_once_and_a_stopped_probe_resumes(tmp_path):
    def down_at_third(request):
        if asked(request) == MEETINGS[2]["meeting_id"]:
            raise client.TransportError("timeout")
        return knows_until("2099")(request)
    first = client.MockBackend(down_at_third)
    folder = probe.start(tmp_path, first)
    with pytest.raises(client.TransportError):
        probe.execute(tmp_path, first, folder, sleep=sleep)
    assert len(probe.pending(folder)) == 32
    logged = (folder / "transport_errors.jsonl").read_text().splitlines()
    assert len(logged) == client.RETRIES + 1
    with pytest.raises(runs.Refused, match="runs once"):
        probe.start(tmp_path, client.MockBackend(knows_until("2099")))
    second = client.MockBackend(knows_until("2099"))
    m = probe.execute(tmp_path, second, folder, sleep=sleep)
    assert [asked(r) for r in second.sent] == [x["meeting_id"] for x in MEETINGS[2:]]
    assert m["ended_utc"] and m["tokens"]["calls"] == 34
    with pytest.raises(runs.Refused, match="runs once"):
        probe.execute(tmp_path, second, folder, sleep=sleep)
    with pytest.raises(runs.Refused, match="runs once"):
        probe.start(tmp_path, second)


def test_the_probe_refuses_a_changed_prompt_dirty_code_or_half_a_cutoff(tmp_path, clean_git, monkeypatch):
    with pytest.raises(runs.Refused, match="together"):
        probe.start(tmp_path, client.MockBackend(knows_until("2099")), "2025-08-31")
    clean_git["dirty"] = True
    with pytest.raises(runs.Refused, match="uncommitted"):
        probe.start(tmp_path, client.MockBackend(knows_until("2099")))
    clean_git["dirty"] = False
    folder = probe.start(tmp_path, client.MockBackend(knows_until("2099")))
    monkeypatch.setattr(probe, "hashes", lambda: {"probe_prompt_sha256": "0" * 64})
    with pytest.raises(runs.Refused, match="prompt or schema has changed"):
        probe.execute(tmp_path, client.MockBackend(knows_until("2099")), folder, sleep=sleep)


def test_no_retention_basis_is_needed(tmp_path):
    assert not (tmp_path / "registry").exists()
    folder = probe.start(tmp_path, client.MockBackend(knows_until("2099")))
    m = probe.execute(tmp_path, client.MockBackend(knows_until("2099")), folder, sleep=sleep)
    assert m["data_protection"]["corpus_text"] == "none"
    assert json.loads((folder / "manifest.json").read_text())["ended_utc"]
