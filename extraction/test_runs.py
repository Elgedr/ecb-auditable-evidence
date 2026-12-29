"""Tests of client.py and runs.py with the mock backend, on invented coding
texts in a temporary data folder. No API call and no corpus text."""

import csv
import hashlib
import json
from datetime import timedelta

import pytest

from claims import trees as tree_mod
from claims.check import TREES_V11
from extraction import client, prompt, runs, schema, verify
from registry import coding_text

TREES = tree_mod.load(TREES_V11)
GOLD = "2099-01-01"                       # an invented gold meeting
P1, P2 = runs.PILOT_MEETINGS
NO_SLEEP = []


def sleep(s):
    NO_SLEEP.append(s)


def make_record(doc, n):
    sentences = [coding_text.Sentence(0, f"Invented sentence {i} of {doc}.") for i in range(1, n + 1)]
    headline = f"Invented headline {doc}"
    return {"document_id": doc, "headline": headline,
            "sentences": [{"n": i, "paragraph": 0, "text": s.text} for i, s in enumerate(sentences, 1)],
            "headings": [],
            "sha256": coding_text.coding_text_sha256(headline, coding_text.view_items(sentences, []))}


def add_docs(root, meeting, ids, period="main", status="selected"):
    out = []
    for i, doc in enumerate(ids):
        rec = make_record(doc, 3)
        (root / "coding").mkdir(parents=True, exist_ok=True)
        (root / "coding" / f"{doc}.json").write_text(json.dumps(rec), encoding="utf-8")
        out.append({"document_id": doc, "meeting_id": meeting, "period": period, "status": status,
                    "source": "Reuters", "published_at": "2099-01-01T09:00:00Z",
                    "in_quiet_period": period == "quiet", "coding_text_sha256": rec["sha256"]})
    return out


COMMIT = "c" * 40


@pytest.fixture(autouse=True)
def clean_git(monkeypatch):
    """The git check, stubbed: a clean repository at COMMIT."""
    state = {"commit": COMMIT, "dirty": False}
    monkeypatch.setattr(runs, "_git", lambda: dict(state))
    return state


@pytest.fixture
def root(tmp_path):
    log = runs.JsonlLog(tmp_path)
    log.log_event("codebook_freeze", {key: digest for _, key, digest in prompt.FROZEN})
    return tmp_path


def log(root):
    return runs.JsonlLog(root)


def ready(root, gold=True, retention=True, corpus=True):
    if gold:
        log(root).log_event("gold_freeze", {})
    if retention:
        runs.record_retention(log(root), "2026-11-20", "invented", "invented wording", False)
    if corpus:
        freeze_corpus(root)


PILOT = ["doc_000000000a", "doc_000000000c", "doc_000000000b"]
MAIN = ["doc_00000000f1", "doc_00000000f2"]


def freeze_corpus(root, pilot=PILOT, main=MAIN, sma_check=(), gold=MAIN, hashes=None):
    """A corpus_freeze entry for the invented documents add_docs writes (or
    with the hashes given). A later entry stands in for this one in a test
    that stores other records; the real command writes it once."""
    hashes = hashes or {}
    pairs = lambda ids: [[d, hashes.get(d) or make_record(d, 3)["sha256"]] for d in sorted(ids)]
    sets = {"pilot": pilot, "main": main, "sma_check": sma_check, "gold": gold}
    log(root).log_event("corpus_freeze", {"sets": {k: {"documents": pairs(v)} for k, v in sets.items()}})


def path_and_label(crit="A1"):
    p = tree_mod.all_paths(TREES[crit])[0]
    return p, tree_mod.follow(TREES, crit, p)[0]


def good_answer(request):
    """Two claims and an exclusion, copied from the document in the request."""
    user = request["input"][1]["content"]
    doc = user.split("\n")[0].split()[1]
    path, label = path_and_label()
    s = [f"Invented sentence {i} of {doc}." for i in (1, 2, 3)]
    out = {"claims": [
        {"verbatim_span": s[0], "criterion": "A1", "tree_path": schema.option("A1", path),
         "attribution_type": "journalist", "forced_branch": False},
        {"verbatim_span": f"S2 {s[1]}", "criterion": "other", "tree_path": "",
         "attribution_type": "ecb_institutional", "forced_branch": False}],
        "exclusions": [{"verbatim_span": s[2], "reason": "Reuters poll"}]}
    return client.response_body(out)


def mock(answer=good_answer):
    return client.MockBackend(answer)


def pilot(root, ids=PILOT, backend=None, **kw):
    if ids != PILOT:
        freeze_corpus(root, pilot=ids)
    docs = add_docs(root, P1, ids)
    folder = runs.start(root, log(root), backend or mock(), "pilot", docs, **kw)
    return docs, folder, runs.execute(root, log(root), backend or mock(), folder, sleep=sleep)


def freeze_and_main(root):
    pilot(root)
    runs.prompt_freeze(root, log(root))
    runs.date_rule_freeze(root, log(root))
    docs = add_docs(root, GOLD, ["doc_00000000f1", "doc_00000000f2"])
    folder = runs.start(root, log(root), mock(), "main", docs, gold_meetings={GOLD})
    runs.execute(root, log(root), mock(), folder, sleep=sleep)
    return docs


# --- refusals ---------------------------------------------------------------------

def test_no_call_without_a_retention_basis(root):
    ready(root, retention=False)
    with pytest.raises(runs.Refused, match="retention_basis"):
        pilot(root)


def test_record_retention_is_written_once_with_its_fields(root):
    d = runs.record_retention(log(root), "2026-11-20", "library email", "We confirm ...", True)
    [entry] = [e for e in log(root).log_entries() if e["action"] == "retention_basis"]
    assert entry["date"] == "2026-11-20" and entry["source"] == "library email"
    assert entry["wording"] == "We confirm ..." and entry["covers_abuse_monitoring_retention"] is True
    assert d["covers_abuse_monitoring_retention"] is True
    with pytest.raises(runs.Refused, match="once"):
        runs.record_retention(log(root), "2026-11-21", "x", "y", False)
    with pytest.raises(runs.Refused):
        runs.record_retention(runs.JsonlLog(root / "other"), "20.11.2026", "x", "y", False)


def test_pilot_refuses_before_gold_freeze(root):
    ready(root, gold=False)
    with pytest.raises(runs.Refused, match="gold_freeze"):
        pilot(root)


@pytest.mark.parametrize("meeting, period, status", [
    ("2025-04-17", "main", "selected"), (P2, "quiet", "selected"), (P1, "main", "reserve")])
def test_pilot_takes_only_selected_main_documents_of_the_two_meetings(root, meeting, period, status):
    ready(root)
    docs = add_docs(root, P1, PILOT[:1]) + add_docs(root, meeting, ["doc_00000000ee"], period, status)
    with pytest.raises(runs.Refused, match="only the selected main-period"):
        runs.start(root, log(root), mock(), "pilot", docs)
    assert not (root / "runs").exists()


def test_prompt_freeze_refuses_before_a_pilot_and_is_written_once(root):
    ready(root)
    with pytest.raises(runs.Refused, match="no finished pilot"):
        runs.prompt_freeze(root, log(root))
    pilot(root)
    d = runs.prompt_freeze(root, log(root))
    assert d["prompt_sha256"] == prompt.build().sha256
    assert d["schema_sha256"] == hashlib.sha256(schema.SCHEMA_FILE.read_bytes()).hexdigest()
    with pytest.raises(runs.Refused, match="once"):
        runs.prompt_freeze(root, log(root))
    with pytest.raises(runs.Refused, match="pilot is over"):
        pilot(root, ids=["doc_00000000aa"])


def test_prompt_freeze_refuses_when_no_pilot_used_the_current_prompt(root):
    ready(root)
    _, folder, _ = pilot(root)
    m = json.loads((folder / "manifest.json").read_text())
    m["hashes"]["prompt_sha256"] = "0" * 64
    (folder / "manifest.json").write_text(json.dumps(m))
    with pytest.raises(runs.Refused, match="as they are now"):
        runs.prompt_freeze(root, log(root))


def test_every_run_refuses_uncommitted_changes(root, clean_git):
    ready(root)
    clean_git["dirty"] = True
    with pytest.raises(runs.Refused, match="uncommitted"):
        pilot(root)
    assert not (root / "runs").exists()


def test_a_run_resumes_only_at_the_commit_it_started_at(root, clean_git):
    ready(root)
    docs = add_docs(root, P1, PILOT)
    folder = runs.start(root, log(root), mock(), "pilot", docs)
    clean_git["commit"] = "d" * 40
    with pytest.raises(runs.Refused, match="not the commit"):
        runs.execute(root, log(root), mock(), folder, docs, sleep=sleep)
    clean_git.update(commit=COMMIT, dirty=True)
    with pytest.raises(runs.Refused, match="uncommitted"):
        runs.execute(root, log(root), mock(), folder, docs, sleep=sleep)


def test_main_refuses_without_the_date_rule_freeze(root):
    ready(root)
    pilot(root)
    runs.prompt_freeze(root, log(root))
    docs = add_docs(root, GOLD, ["doc_00000000f1"])
    with pytest.raises(runs.Refused, match="date_rule_freeze"):
        runs.start(root, log(root), mock(), "main", docs)


def test_main_refuses_without_prompt_freeze(root):
    ready(root)
    docs = add_docs(root, GOLD, ["doc_00000000f1"])
    with pytest.raises(runs.Refused, match="no prompt_freeze"):
        runs.start(root, log(root), mock(), "main", docs)


@pytest.mark.parametrize("key", ["prompt_sha256", "schema_sha256"])
def test_main_refuses_if_the_prompt_or_schema_hashes_differently(root, key):
    ready(root)
    pilot(root)
    entry = runs.prompt_freeze(root, log(root))
    runs.date_rule_freeze(root, log(root))
    log(root).log_event("prompt_freeze", {**entry, key: "0" * 64})    # as if the prompt had changed since
    docs = add_docs(root, GOLD, ["doc_00000000f1"])
    with pytest.raises(runs.Refused, match=f"{key} is now"):
        runs.start(root, log(root), mock(), "main", docs)


def test_a_changed_frozen_file_refuses_every_run(root):
    ready(root)
    entry = {key: digest for _, key, digest in prompt.FROZEN}
    log(root).log_event("codebook_freeze", {**entry, "trees_sha256": "0" * 64})
    with pytest.raises(runs.Refused, match="codebook_freeze"):
        pilot(root)


def test_a_document_whose_coding_text_changed_is_refused(root):
    ready(root)
    docs = add_docs(root, P1, PILOT)
    docs[0]["coding_text_sha256"] = "0" * 64
    with pytest.raises(Exception, match="registered"):
        runs.start(root, log(root), mock(), "pilot", docs)


def test_rerun_refuses_without_a_main_run_and_records_the_gap(root):
    ready(root)
    pilot(root)
    runs.prompt_freeze(root, log(root))
    runs.date_rule_freeze(root, log(root))
    docs = add_docs(root, GOLD, ["doc_00000000f1", "doc_00000000f2"])
    with pytest.raises(runs.Refused, match="no finished main run"):
        runs.start(root, log(root), mock(), "rerun", docs, gold_meetings={GOLD})
    folder = runs.start(root, log(root), mock(), "main", docs, gold_meetings={GOLD})
    runs.execute(root, log(root), mock(), folder, sleep=sleep)
    soon = runs.start(root, log(root), mock(), "rerun", docs, gold_meetings={GOLD}, run_id="rerun-soon")
    g = json.loads((soon / "manifest.json").read_text())["gate"]
    assert g["main_run_id"] == folder.name and g["gap_days"] < 1
    assert len(g["warnings"]) == 1 and "under 14" in g["warnings"][0]
    later = runs.start(root, log(root), mock(), "rerun", docs, gold_meetings={GOLD}, run_id="rerun-later",
                       now=runs.utc_now() + timedelta(days=30))
    g = json.loads((later / "manifest.json").read_text())["gate"]
    assert 29.9 < g["gap_days"] < 30.1 and g["warnings"] == []


def test_rerun_takes_only_gold_documents(root):
    ready(root)
    freeze_and_main(root)
    other = add_docs(root, "2025-04-17", ["doc_00000000d1"])
    with pytest.raises(runs.Refused, match="gold meetings"):
        runs.start(root, log(root), mock(), "rerun", other, gold_meetings={GOLD})


def _rerun(root, docs):
    folder = runs.start(root, log(root), mock(), "rerun", docs, gold_meetings={GOLD}, run_id="rerun-1")
    runs.execute(root, log(root), mock(), folder, sleep=sleep)
    return folder


def _comparison(root, main_modal, rerun_modal, main_id=None):
    main_id = main_id or next(m["run_id"] for m in runs.manifests(root) if m["run_type"] == "main")
    (root / runs.COMPARISON).write_text(
        "meeting_id,main_run_id,rerun_id,main_modal,rerun_modal\n"
        f"{GOLD},{main_id},rerun-1,{main_modal},{rerun_modal}\n", encoding="utf-8")


def test_extra_rerun_refuses_until_the_comparison_exists_and_differs(root):
    ready(root)
    docs = freeze_and_main(root)
    _rerun(root, docs)
    start = lambda meeting=GOLD, **kw: runs.start(root, log(root), mock(), "extra_rerun", docs,
                                                  meeting, gold_meetings={GOLD}, **kw)
    with pytest.raises(runs.Refused, match="modal_comparison.csv"):
        start()
    _comparison(root, "hold", "hold")
    with pytest.raises(runs.Refused, match="agree"):
        start()
    with pytest.raises(runs.Refused, match="names one gold meeting"):
        start(meeting=None)
    _comparison(root, "hold", "cut", main_id="main-nonexistent")
    with pytest.raises(runs.Refused, match="does not name"):
        start()
    _comparison(root, "hold", "cut")
    folder = start(run_id="extra-1")
    g = json.loads((folder / "manifest.json").read_text())["gate"]
    assert g["meeting"] == GOLD and g["extra_rerun_number"] == 1


def test_at_most_eight_extra_reruns_per_meeting(root):
    ready(root)
    docs = freeze_and_main(root)
    _rerun(root, docs)
    _comparison(root, "hold", "cut")
    for i in range(runs.EXTRA_RERUNS):
        f = runs.start(root, log(root), mock(), "extra_rerun", docs, GOLD, gold_meetings={GOLD},
                       run_id=f"extra-{i}")
        runs.execute(root, log(root), mock(), f, docs, sleep=sleep, gold_meetings={GOLD})
    with pytest.raises(runs.Refused, match="has its 8"):
        runs.start(root, log(root), mock(), "extra_rerun", docs, GOLD, gold_meetings={GOLD})


def test_second_model_refuses(root):
    ready(root)
    docs = freeze_and_main(root)
    with pytest.raises(runs.Refused, match="not built"):
        runs.start(root, log(root), mock(), "second_model", docs, gold_meetings={GOLD})


# --- calls, retries and failures ------------------------------------------------------

def test_a_transport_error_is_retried_with_the_identical_request(root):
    ready(root)
    failures = iter([client.TransportError("HTTP 429", 429), client.TransportError("timeout")])

    def flaky(request):
        e = next(failures, None)
        if e:
            raise e
        return good_answer(request)
    NO_SLEEP.clear()
    backend = mock(flaky)
    _, folder, m = pilot(root, ids=PILOT[:1], backend=backend)
    assert len(backend.sent) == 3 and all(r == backend.sent[0] for r in backend.sent)
    assert NO_SLEEP == list(client.BACKOFF_SECONDS[:2])
    call = json.loads((folder / "calls" / f"{PILOT[0]}.json").read_text())["call"]
    assert [a["outcome"] for a in call["attempts"]] == ["transport_error", "transport_error", "response"]
    assert call["attempts"][0]["http_status"] == 429
    assert call["request"] == backend.sent[0]
    assert m["failures"]["count"] == 0 and len(m["calls"][PILOT[0]]["attempts"]) == 3


def test_transport_errors_stop_after_three_retries_and_the_run_resumes(root):
    ready(root)
    docs = add_docs(root, P1, PILOT)
    order = sorted(PILOT)

    def down_at_second(request):
        if order[1] in request["input"][1]["content"]:
            raise client.TransportError("HTTP 503", 503)
        return good_answer(request)
    first = mock(down_at_second)
    folder = runs.start(root, log(root), first, "pilot", docs)
    with pytest.raises(client.TransportError, match="4 attempts"):
        runs.execute(root, log(root), first, folder, sleep=sleep)
    assert len(first.sent) == 1 + 1 + client.RETRIES
    assert runs.pending(folder) == order[1:]
    logged = [json.loads(x) for x in (folder / "transport_errors.jsonl").read_text().splitlines()]
    assert [a["attempt"] for a in logged] == [1, 2, 3, 4]
    assert all(a["key"] == order[1] and a["http_status"] == 503 and a["outcome"] == "transport_error"
               and a["error"] == "HTTP 503" and "seconds" in a and "started_utc" in a for a in logged)
    assert "4 attempts" in logged[0]["final_error"]
    assert json.loads((folder / "manifest.json").read_text())["ended_utc"] is None
    second = mock()
    m = runs.execute(root, log(root), second, folder, docs, sleep=sleep)
    called = [r["input"][1]["content"].split()[1] for r in second.sent]
    assert called == order[1:]                         # the first document is not called again
    assert m["ended_utc"] and runs.pending(folder) == [] and m["tokens"]["calls"] == 3


def test_resumption_refuses_a_changed_run(root):
    ready(root)
    docs = add_docs(root, P1, PILOT)
    folder = runs.start(root, log(root), mock(), "pilot", docs)
    with pytest.raises(runs.Refused, match="documents"):
        runs.execute(root, log(root), mock(), folder, docs[:2], sleep=sleep)
    with pytest.raises(runs.Refused, match="parameters"):
        runs.execute(root, log(root), client.MockBackend(good_answer, max_output_tokens=10), folder, docs)
    with pytest.raises(runs.Refused, match="exists"):
        runs.start(root, log(root), mock(), "pilot", docs, run_id=folder.name)


@pytest.mark.parametrize("body, reason", [
    (client.response_body(refusal="I can't help with that."), "refusal"),
    (client.response_body('{"claims": [', status="incomplete", reason="max_output_tokens"), "truncated"),
    (client.response_body(None), "empty answer"),
    (client.response_body("not json"), "invalid JSON"),
    (client.response_body({"claims": []}), "schema"),
])
def test_a_refusal_truncation_or_bad_answer_is_a_failed_document_not_retried(root, body, reason):
    ready(root)
    backend = mock(lambda request: body)
    _, folder, m = pilot(root, ids=PILOT[:2], backend=backend)
    assert len(backend.sent) == 2                       # one call per document, no retry
    assert m["failures"]["count"] == 2 and m["failures"]["reasons"] == {reason: 2}
    with (folder / "failures.csv").open() as fh:
        assert [r["reason"] for r in csv.DictReader(fh)] == [reason, reason]
    assert (folder / "claims.csv").read_text().count("\n") == 1     # the header only


def test_a_request_error_stops_the_run_without_storing_a_call(root):
    ready(root)
    def bad(request):
        raise client.RequestError("HTTP 400: invalid schema")
    backend = mock(bad)
    docs = add_docs(root, P1, PILOT)
    folder = runs.start(root, log(root), backend, "pilot", docs)
    with pytest.raises(client.RequestError):
        runs.execute(root, log(root), backend, folder, sleep=sleep)
    assert len(backend.sent) == 1 and runs.pending(folder) == sorted(PILOT)
    [a] = [json.loads(x) for x in (folder / "transport_errors.jsonl").read_text().splitlines()]
    assert a["outcome"] == "request_error" and a["attempt"] == 1 and "invalid schema" in a["error"]


def test_the_openai_request_has_the_fixed_parameters():
    b = client.OpenAIBackend(client=object())
    r = b.build_request("system text", "user text", {"type": "object"})
    assert r["model"] == "gpt-5.2-2025-12-11" and r["reasoning"] == {"effort": "none"}
    assert r["temperature"] == 0 and r["store"] is False and "tools" not in r
    assert r["max_output_tokens"] == client.MAX_OUTPUT_TOKENS
    assert r["text"]["format"] == {"type": "json_schema", "name": "extraction_v1", "strict": True,
                                   "schema": {"type": "object"}}
    assert r["input"] == [{"role": "system", "content": "system text"}, {"role": "user", "content": "user text"}]
    read = b.read(json.dumps(client.response_body({"claims": [], "exclusions": []}, usage=(10, 4, 2))))
    assert read["usage"] == {"input_tokens": 10, "cached_tokens": 4, "output_tokens": 2}
    assert read["finish_reason"] == "completed" and read["refusal"] is None


# --- the manifest and the CSVs -----------------------------------------------------

def test_the_manifest_holds_every_field_and_hash(root):
    ready(root)
    _, folder, m = pilot(root)
    p = prompt.build()
    assert set(m) >= {"run_id", "run_type", "started_utc", "ended_utc", "code", "model", "parameters",
                      "tools", "data_protection", "hashes", "documents", "order", "calls", "tokens",
                      "failures"}
    assert m["run_type"] == "pilot" and m["tools"] == "none"
    assert m["code"]["commit"] == COMMIT and m["code"]["dirty"] is False and m["code"]["python"]
    assert set(m["code"]["packages"]) == {"openai", "pysbd", "jsonschema"}
    assert m["model"] == {"requested": client.MODEL, "returned": [client.MODEL]}
    assert m["parameters"]["temperature"] == 0 and m["parameters"]["store"] is False
    assert m["parameters"]["max_output_tokens"] == client.MAX_OUTPUT_TOKENS
    assert m["data_protection"]["store"] is False
    assert m["data_protection"]["retention_basis"]["covers_abuse_monitoring_retention"] is False
    h = m["hashes"]
    assert h["prompt_sha256"] == p.sha256 and h["wrapper_sha256"] == p.wrapper_sha256
    assert h["schema_sha256"] == hashlib.sha256(schema.SCHEMA_FILE.read_bytes()).hexdigest()
    for _, key, digest in prompt.FROZEN:
        assert h[key] == digest
    assert [d["document_id"] for d in m["documents"]] == sorted(PILOT)
    assert all(len(d["coding_text_sha256"]) == 64 for d in m["documents"])
    assert m["tokens"] == {"input": 3000, "cached": 2400, "output": 150, "calls": 3}
    assert m["calls"][PILOT[0]]["usage"] == {"input_tokens": 1000, "cached_tokens": 800, "output_tokens": 50}
    assert m["failures"] == {"count": 0, "reasons": {}, "documents": []}


def test_the_call_file_holds_the_request_and_response_unchanged(root):
    ready(root)
    backend = mock()
    _, folder, _ = pilot(root, ids=PILOT[:1], backend=backend)
    stored = json.loads((folder / "calls" / f"{PILOT[0]}.json").read_text())["call"]
    assert stored["request"] == backend.sent[0]
    assert stored["request"]["input"][0]["content"] == prompt.build().text
    assert stored["body"] == json.dumps(good_answer(backend.sent[0]))


def test_claims_csv_rows_equal_verify_output(root):
    ready(root)
    backend = mock()
    docs, folder, m = pilot(root, backend=backend)
    with (folder / "claims.csv").open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    with (folder / "exclusions.csv").open(encoding="utf-8", newline="") as fh:
        excl = list(csv.DictReader(fh))
    expected, expected_ex = [], []
    for doc in sorted(PILOT):
        rec = json.loads((root / "coding" / f"{doc}.json").read_text())
        body = good_answer({"input": [None, {"content": coding_text.view(rec)}]})
        answer = json.loads(body["output"][0]["content"][0]["text"])
        v = verify.verify(rec, answer)
        expected += v.claims
        expected_ex += v.exclusions
    as_csv = lambda r, keys: {k: "" if r[k] is None else str(r[k]) for k in keys}
    keys = [k for k in expected[0] if k in runs.CLAIM_FIELDS]        # tree_option is not a column
    assert set(expected[0]) - set(keys) == {"tree_option"}
    assert [as_csv(r, keys) for r in rows] == [as_csv(r, keys) for r in expected]
    assert [as_csv(r, list(expected_ex[0])) for r in excl] == [as_csv(r, list(expected_ex[0])) for r in expected_ex]
    assert len(rows) == 6 and [r["span_verified"] for r in rows] == ["True", "False"] * 3
    assert rows[0]["coder"] == "model" and rows[0]["run_id"] == m["run_id"]
    assert rows[0]["model_id"] == client.MODEL and rows[0]["codebook_version"] == "1.2"
    assert rows[0]["meeting_id"] == P1 and rows[0]["claim_id"] == f"{m['run_id']}-{sorted(PILOT)[0][4:]}-1"
    before = (folder / "claims.csv").read_bytes()
    runs.reverify(root, m["run_id"])
    assert (folder / "claims.csv").read_bytes() == before


def test_estimate_uses_the_runs_tokens(root):
    ready(root)
    _, _, m = pilot(root)
    e = runs.estimate(m, 1000, price_input=2.0, price_cached=0.5, price_output=10.0)
    # per call: 200 uncached, 800 cached, 50 output
    assert e["per_call"] == {"input": 1000.0, "cached": 800.0, "output": 50.0}
    assert e["cost"] == round(1000 * (200 * 2.0 + 800 * 0.5 + 50 * 10.0) / 1e6, 2)


# --- the CLI's document selection ----------------------------------------------------

def test_cli_selects_each_run_types_documents_from_the_corpus_freeze(root):
    from extraction import cli
    d = lambda i, meeting, period="main", status="selected": {
        "document_id": f"doc_{i:010x}", "meeting_id": meeting, "period": period, "status": status}
    docs = [d(1, P1), d(2, P2), d(3, P1, "quiet"), d(4, P1, status="reserve"), d(5, GOLD),
            d(6, GOLD, "quiet"), d(7, "2025-04-17"), d(8, "2025-04-17", status="other_eligible"),
            d(9, "2099-02-02")]
    with pytest.raises(runs.Refused, match="no corpus_freeze"):
        cli.select(docs, "pilot", None, log(root).log_entries())
    ids = lambda n: [f"doc_{i:010x}" for i in n]
    freeze_corpus(root, pilot=ids([1, 2]), main=ids([1, 2, 3, 4, 5, 6, 7]), sma_check=ids([8]),
                  gold=ids([5, 9]))
    sel = lambda run_type, meeting=None: [x["document_id"][-1] for x in
                                          cli.select(docs, run_type, meeting, log(root).log_entries())]
    assert sel("pilot") == ["1", "2"]
    assert sel("main") == ["1", "2", "3", "4", "5", "6", "7", "8"]     # the SMA check joins the main run
    assert sel("rerun") == sel("date_blind") == ["5", "9"]
    assert sel("extra_rerun", GOLD) == ["5"]
    with pytest.raises(runs.Refused, match="not registered"):
        cli.select(docs[:-1], "rerun", None, log(root).log_entries())


# --- the corpus freeze (corpus.py) and the runs' check against it ------------------

def _corpus_root(root, ids=("doc_00000000a1", "doc_00000000a2", "doc_00000000b1", "doc_00000000c1")):
    """Stored records for four invented documents; the registered hashes."""
    add_docs(root, P1, ids)
    return {d: make_record(d, 3)["sha256"] for d in ids}


def _sets():
    return {"pilot": ["doc_00000000a2", "doc_00000000a1"], "main": ["doc_00000000a1", "doc_00000000b1"],
            "sma_check": ["doc_00000000b1"], "gold": ["doc_00000000c1"]}


def test_corpus_freeze_logs_each_set_sorted_with_its_hashes_once(root):
    from extraction import corpus
    log(root).log_event("gold_freeze", {})
    registered = _corpus_root(root)
    e = corpus.freeze(root, log(root), _sets(), registered, set(), ["doc_00000000c1"])
    [logged] = [x for x in log(root).log_entries() if x["action"] == "corpus_freeze"]
    assert logged["sets"] == e["sets"] and logged["sha256"] == e["sha256"]
    assert e["sets"]["pilot"]["documents"] == [["doc_00000000a1", registered["doc_00000000a1"]],
                                               ["doc_00000000a2", registered["doc_00000000a2"]]]
    assert {k: v["count"] for k, v in e["sets"].items()} == {"pilot": 2, "main": 2, "sma_check": 1, "gold": 1}
    lists = {k: v["documents"] for k, v in e["sets"].items()}
    assert e["sets"]["main"]["sha256"] == hashlib.sha256(
        json.dumps(lists["main"], separators=(",", ":")).encode()).hexdigest()
    assert e["sha256"] == hashlib.sha256(
        json.dumps(lists, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    with pytest.raises(runs.Refused, match="written once"):
        corpus.freeze(root, log(root), _sets(), registered, set(), ["doc_00000000c1"])


def test_corpus_freeze_refuses_before_gold_freeze(root):
    from extraction import corpus
    with pytest.raises(runs.Refused, match="gold_freeze"):
        corpus.freeze(root, log(root), _sets(), _corpus_root(root), set(), ["doc_00000000c1"])


@pytest.mark.parametrize("change, message", [
    (lambda s, reg, ex, order: order.append("doc_00000000a1"), "not exactly the gold order"),
    (lambda s, reg, ex, order: order.clear(), "not exactly the gold order"),
    (lambda s, reg, ex, order: ex.add("doc_00000000b1"), "excluded"),
    (lambda s, reg, ex, order: reg.pop("doc_00000000a2"), "not a registered document"),
    (lambda s, reg, ex, order: reg.update(doc_00000000a2=None), "no coding text built"),
    (lambda s, reg, ex, order: reg.update(doc_00000000a2="0" * 64), "does not hash to the registered"),
])
def test_corpus_freeze_refuses_and_logs_nothing(root, change, message):
    from extraction import corpus
    log(root).log_event("gold_freeze", {})
    sets, registered, excluded, order = _sets(), _corpus_root(root), set(), ["doc_00000000c1"]
    change(sets, registered, excluded, order)
    with pytest.raises(runs.Refused, match=message):
        corpus.freeze(root, log(root), sets, registered, excluded, order)
    assert not [x for x in log(root).log_entries() if x["action"] == "corpus_freeze"]


def test_corpus_freeze_refuses_a_stored_coding_text_that_was_edited(root):
    from extraction import corpus
    log(root).log_event("gold_freeze", {})
    registered = _corpus_root(root)
    path = root / "coding" / "doc_00000000b1.json"
    rec = json.loads(path.read_text())
    rec["sentences"][0]["text"] = "An edited sentence."
    path.write_text(json.dumps(rec))
    with pytest.raises(runs.Refused, match="main: stored coding text"):
        corpus.freeze(root, log(root), _sets(), registered, set(), ["doc_00000000c1"])


def test_every_run_type_refuses_without_the_corpus_freeze(root):
    ready(root, corpus=False)
    with pytest.raises(runs.Refused, match="no corpus_freeze"):
        pilot(root)
    entries = log(root).log_entries()
    for run_type in runs.RUN_TYPES:
        with pytest.raises(runs.Refused, match="no corpus_freeze"):
            runs.frozen_documents(entries, run_type)


def test_a_run_refuses_documents_other_than_its_frozen_ones(root):
    ready(root)
    with pytest.raises(runs.Refused, match="every frozen document"):
        runs.start(root, log(root), mock(), "pilot", add_docs(root, P1, PILOT[:2]))
    extra = add_docs(root, P1, PILOT + ["doc_000000000d"])
    with pytest.raises(runs.Refused, match="not a frozen document of a pilot run"):
        runs.start(root, log(root), mock(), "pilot", extra)


def test_a_run_refuses_a_coding_text_changed_since_the_freeze(root):
    """The registered hash and the stored record both changed, consistently:
    only the freeze shows it."""
    ready(root)
    docs = add_docs(root, P1, PILOT)
    rec = make_record(PILOT[0], 4)
    (root / "coding" / f"{PILOT[0]}.json").write_text(json.dumps(rec))
    docs[0]["coding_text_sha256"] = rec["sha256"]
    with pytest.raises(runs.Refused, match="differs from the corpus freeze"):
        runs.start(root, log(root), mock(), "pilot", docs)


def test_a_resumed_run_refuses_once_its_documents_differ_from_the_freeze(root):
    ready(root)
    docs = add_docs(root, P1, PILOT)
    folder = runs.start(root, log(root), mock(), "pilot", docs)
    freeze_corpus(root, hashes={PILOT[0]: "0" * 64})       # as if the frozen hash were another
    with pytest.raises(runs.Refused, match="differ from the corpus freeze"):
        runs.execute(root, log(root), mock(), folder, sleep=sleep)
    with pytest.raises(runs.Refused, match="corpus freeze"):
        runs.execute(root, log(root), mock(), folder, docs, sleep=sleep)


def test_the_manifest_records_the_corpus_freeze(root):
    ready(root)
    _, folder, _ = pilot(root)
    m = json.loads((folder / "manifest.json").read_text())
    [e] = [x for x in log(root).log_entries() if x["action"] == "corpus_freeze"]
    assert m["gate"]["corpus_freeze"] == e["at_utc"]


def test_record_retention_reads_the_wording_file_exactly(root, tmp_path, monkeypatch):
    from extraction import cli
    monkeypatch.setattr(cli, "_registry", lambda r: runs.JsonlLog(r))
    wording = "Invented line one,\r\n  with “quotes” and a trailing space \n"
    f = tmp_path / "wording.txt"
    f.write_bytes(wording.encode("utf-8"))
    cli.main(["--root", str(root), "record-retention", "--date", "2026-11-20", "--source", "invented",
              "--wording-file", str(f), "--covers-abuse-monitoring", "no"])
    [e] = [e for e in log(root).log_entries() if e["action"] == "retention_basis"]
    assert e["wording"] == wording
    with pytest.raises(SystemExit):
        cli.main(["--root", str(root), "record-retention", "--date", "2026-11-20", "--source", "x",
                  "--wording", "y", "--wording-file", str(f), "--covers-abuse-monitoring", "no"])
