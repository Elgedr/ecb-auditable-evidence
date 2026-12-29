"""Tests of checker.py on invented documents; no API call.

    python3 -m pytest post_hoc/checker -q -p no:cacheprovider
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

import checker as ck

ARTEFACTS = Path(os.environ.get("ARTEFACTS") or Path(__file__).resolve().parents[2]).expanduser()
M = ck.bind(ARTEFACTS)
from registry import coding_text  # noqa: E402

SCHEMA = ck.build_schema()
TREES = M.trees.load(M.TREES_V11)
RUN = ck.INPUT_RUN
REG = {"source": "Reuters", "published_at": "2099-01-01T09:00:00Z", "in_quiet_period": False}


def make_record(doc: str, n: int) -> dict:
    sentences = [coding_text.Sentence(0, f"Invented sentence {i} of {doc}.") for i in range(1, n + 1)]
    headline = f"Invented headline {doc}"
    return {"document_id": doc, "headline": headline,
            "sentences": [{"n": i, "paragraph": 0, "text": s.text} for i, s in enumerate(sentences, 1)],
            "headings": [],
            "sha256": coding_text.coding_text_sha256(headline, coding_text.view_items(sentences, []))}


def opt(criterion: str, k: int = 0) -> str:
    return list(M.schema.options(TREES[criterion]))[k] if criterion != "other" else ""


def model_claim(record: dict, s: int, criterion: str, k: int = 0, **kw) -> dict:
    return {"verbatim_span": record["sentences"][s - 1]["text"], "criterion": criterion,
            "tree_path": opt(criterion, k), "attribution_type": "journalist", "forced_branch": False, **kw}


def rows_for(record: dict, claims: list[dict], meeting: str = "2099-01-01") -> list[dict]:
    v = M.verify.verify(record, {"claims": claims, "exclusions": []})
    assert not v.failed
    prov = {"coder": "model", "run_id": RUN, "run_type": "main", "criteria_version": "1.0",
            "trees_version": "1.1", "codebook_version": "1.2", "model_id": M.client.MODEL, "rejection_type": ""}
    doc = record["document_id"]
    out = []
    for i, c in enumerate(v.claims, 1):
        row = {**c, **REG, "meeting_id": meeting, **prov, "document_id": doc, "item": i,
               "claim_id": f"{RUN}-{doc[4:]}-{i}"}
        out.append({k: ck._csv(row[k]) for k in M.runs.CLAIM_FIELDS})
    return out


@pytest.fixture
def doc():
    rec = make_record("doc-0001", 6)
    rows = rows_for(rec, [model_claim(rec, 1, "A1", 0), model_claim(rec, 2, "C1", 1),
                          model_claim(rec, 3, "other"), model_claim(rec, 5, "A4", 2)])
    return rec, rows


# --- the schema ------------------------------------------------------------------------------

def variants():
    return SCHEMA["properties"]["checks"]["items"]["anyOf"]


def test_one_keep_variant_per_criterion_and_other_and_one_drop_variant():
    keeps = [v for v in variants() if v["properties"]["verdict"]["enum"] == ["keep"]]
    drops = [v for v in variants() if v["properties"]["verdict"]["enum"] == ["drop"]]
    assert [v["properties"]["criterion"]["enum"][0] for v in keeps] == list(M.CRITERIA_VALUES)
    assert len(drops) == 1 and drops[0]["properties"]["drop_reason"]["enum"] == list(ck.DROP_REASONS)
    for v in variants():
        assert list(v["properties"])[:3] == ["claim_number", "reason", "verdict"]     # the reason comes first
        assert v["required"] == list(v["properties"]) and v["additionalProperties"] is False


def test_the_tree_path_options_are_the_extraction_schema_s():
    extraction = json.loads(M.schema.SCHEMA_FILE.read_text(encoding="utf-8"))
    want = {v["properties"]["criterion"]["enum"][0]: v["properties"]["tree_path"]["enum"]
            for v in extraction["properties"]["claims"]["items"]["anyOf"]}
    got = {v["properties"]["criterion"]["enum"][0]: v["properties"]["tree_path"]["enum"]
           for v in variants() if "criterion" in v["properties"]}
    assert got == want


def keep(n, criterion="A1", k=0, **kw):
    return {"claim_number": n, "reason": "Invented reason.", "verdict": "keep", "criterion": criterion,
            "tree_path": opt(criterion, k), "attribution_type": "journalist", "forced_branch": False, **kw}


def drop(n, ground=0):
    return {"claim_number": n, "reason": "Invented reason.", "verdict": "drop", "drop_reason": ck.DROP_REASONS[ground]}


def test_valid_answers_pass():
    assert not ck.schema_errors({"checks": [keep(1), keep(2, "other"), drop(3, 2)]}, SCHEMA)
    assert not ck.schema_errors({"checks": []}, SCHEMA)


@pytest.mark.parametrize("item", [
    {**keep(1), "verdict": "change"},
    {k: v for k, v in keep(1).items() if k != "reason"},
    {**keep(1), "direction": "neutral"},                                    # the model returns no direction
    {**keep(1), "tree_path": opt("C2", 0)},                                 # a path of another criterion
    {**keep(1), "tree_path": "L1.99"},
    {**keep(1, "other"), "tree_path": opt("A1", 0)},
    {**keep(1), "verbatim_span": "Invented sentence 1 of doc-0001."},      # a span cannot be returned
    {k: v for k, v in drop(1).items() if k != "drop_reason"},
    {**drop(1), "drop_reason": "not relevant"},
    {**drop(1), "criterion": "A1"},
    {**keep(1), "claim_number": "1"},
])
def test_invalid_items_fail(item):
    assert ck.schema_errors({"checks": [item]}, SCHEMA)


# --- what the model reads --------------------------------------------------------------------

def test_the_user_message_is_the_document_view_then_the_numbered_claims(doc):
    rec, rows = doc
    user = ck.user_message(rec, rows)
    assert user.startswith(coding_text.view(rec) + "\n\n" + ck.HEADER.format(n=4) + "\n")
    items = ck.listed(user)
    assert [c["claim_number"] for c in items] == [1, 2, 3, 4]
    assert [c["sentences"] for c in items] == ["S1", "S2", "S3", "S5"]
    assert [c["tree_path"] for c in items] == [opt("A1", 0), opt("C1", 1), "", opt("A4", 2)]
    assert all(c["verbatim_span"] == rec["sentences"][int(c["sentences"][1:]) - 1]["text"] for c in items)
    assert set(items[0]) == {"claim_number", "sentences", "verbatim_span", "criterion", "tree_path",
                             "attribution_type", "forced_branch"}


def test_a_two_sentence_span_is_shown_as_a_range():
    rec = make_record("doc-0002", 4)
    span = rec["sentences"][1]["text"] + " " + rec["sentences"][2]["text"]
    rows = rows_for(rec, [{**model_claim(rec, 2, "B1"), "verbatim_span": span}])
    assert ck.shown(rows)[0]["sentences"] == "S2-S3"


def test_a_record_whose_text_changed_is_refused(doc):
    rec, rows = doc
    rec = {**rec, "headline": "Changed"}
    with pytest.raises(M.view.CodingTextChanged):
        ck.user_message(rec, rows)


# --- applying an answer ----------------------------------------------------------------------

def test_keeping_every_claim_reproduces_every_row(doc):
    rec, rows = doc
    new, checks, n = ck.apply(rows, ck.keep_all(ck.shown(rows)))
    assert [new[r["claim_id"]] for r in rows] == rows
    assert n == Counter({"kept unchanged": 4}) and {c["outcome"] for c in checks} == {"kept unchanged"}


def test_a_new_path_changes_the_label_and_its_derived_fields(doc):
    rec, rows = doc
    k = next(i for i, o in enumerate(M.schema.options(TREES["A1"]))
             if not o.endswith("→ " + rows[0]["direction"]))
    new, checks, n = ck.apply(rows, {"checks": [keep(1, "A1", k), *ck.keep_all(ck.shown(rows))["checks"][1:]]})
    r = new[rows[0]["claim_id"]]
    want = list(M.schema.options(TREES["A1"]))[k]
    assert r["tree_path"] == M.schema.path_of("A1", want) and want.endswith("→ " + r["direction"])
    assert r["direction_value"] == ck._csv(M.DIRECTION_VALUE[r["direction"]]) and r["path_consistent"] == "True"
    assert r["verbatim_span"] == rows[0]["verbatim_span"] and r["sentence_first"] == rows[0]["sentence_first"]
    assert checks[0]["outcome"] == "kept, changed" and checks[0]["direction_before"] == rows[0]["direction"]
    assert n["kept, changed"] == 1 and n["kept unchanged"] == 3


def test_a_new_criterion_and_attribution(doc):
    rec, rows = doc
    answer = ck.keep_all(ck.shown(rows))
    answer["checks"][1] = keep(2, "C2", 0, attribution_type="ecb_board_named", forced_branch=True)
    new, checks, _ = ck.apply(rows, answer)
    r = new[rows[1]["claim_id"]]
    assert (r["criterion"], r["attribution_type"], r["forced_branch"]) == ("C2", "ecb_board_named", "True")
    assert checks[1]["criterion_before"] == "C1" and checks[1]["criterion_after"] == "C2"


def test_other_and_back(doc):
    rec, rows = doc
    answer = ck.keep_all(ck.shown(rows))
    answer["checks"][0] = keep(1, "other")
    answer["checks"][2] = keep(3, "B6", 0)
    new, _, _ = ck.apply(rows, answer)
    a, b = new[rows[0]["claim_id"]], new[rows[2]["claim_id"]]
    assert (a["criterion"], a["tree_path"], a["direction"], a["direction_value"], a["path_consistent"]) == \
           ("other", "", "", "", "")
    assert b["criterion"] == "B6" and b["direction"] and b["path_consistent"] == "True"


def test_a_dropped_claim_is_left_out_with_its_ground(doc):
    rec, rows = doc
    answer = ck.keep_all(ck.shown(rows))
    answer["checks"][3] = drop(4, 1)
    new, checks, n = ck.apply(rows, answer)
    assert new[rows[3]["claim_id"]] is None and checks[3]["drop_reason"] == ck.DROP_REASONS[1]
    assert checks[3]["criterion_after"] == "" and n["dropped"] == 1


def test_missing_twice_and_outside_numbers(doc):
    rec, rows = doc
    items = ck.keep_all(ck.shown(rows))["checks"]
    answer = {"checks": [items[0], drop(1), items[1], items[3], keep(9), keep(0)]}
    new, checks, n = ck.apply(rows, answer)
    assert new[rows[0]["claim_id"]] == rows[0]                  # the first answer for 1 is taken
    assert new[rows[2]["claim_id"]] == rows[2] and checks[2]["outcome"] == "missing"
    assert n["numbers answered twice"] == 1 and n["numbers outside the list"] == 2 and n["missing"] == 1


def test_a_failed_document_keeps_every_row(doc):
    rec, rows = doc
    new, checks, n = ck.apply(rows, None)
    assert [new[r["claim_id"]] for r in rows] == rows and n == Counter({"not checked": 4})


# --- a whole run on invented documents, with the mock ------------------------------------------

def write_csv(path: Path, rows: list[dict], fields) -> None:
    M.runs._write_csv(path, rows, fields)


@pytest.fixture
def root(tmp_path):
    """Three documents: four claims; one unverified span; none."""
    recs = {d: make_record(d, 6) for d in ("doc-0001", "doc-0002", "doc-0003")}
    (tmp_path / "coding").mkdir()
    for d, r in recs.items():
        (tmp_path / "coding" / f"{d}.json").write_text(json.dumps(r), encoding="utf-8")
    r1, r2 = recs["doc-0001"], recs["doc-0002"]
    rows = rows_for(r1, [model_claim(r1, 1, "A1", 0), model_claim(r1, 2, "C1", 1),
                         model_claim(r1, 3, "other"), model_claim(r1, 5, "A4", 2)])
    rows += rows_for(r2, [model_claim(r2, 2, "B1"), {**model_claim(r2, 4, "C2"), "verbatim_span": "Not in it."}])
    assert [r["span_verified"] for r in rows] == ["True"] * 5 + ["False"]
    run = tmp_path / "runs" / RUN
    run.mkdir(parents=True)
    write_csv(run / "claims.csv", rows, M.runs.CLAIM_FIELDS)
    excl = {"document_id": "doc-0003", "meeting_id": "2099-01-01", "verbatim_span": r2["sentences"][0]["text"],
            "reason": "market or analyst expectation of the rate path or decision", "span_start": "0",
            "span_end": "1", "sentence_first": "1", "sentence_last": "1", "span_verified": "True",
            "span_matches": "1", "context_window": "", "coder": "model", "run_id": RUN, "run_type": "main",
            "criteria_version": "1.0", "trees_version": "1.1", "codebook_version": "1.2",
            "model_id": M.client.MODEL, "rejection_type": "", "item": "1"}
    write_csv(run / "exclusions.csv", [excl], M.runs.EXCLUSION_FIELDS)
    reg = {d: {**REG, "meeting_id": "2099-01-01"} for d in recs}
    (run / "manifest.json").write_text(json.dumps({"run_id": RUN, "ended_utc": "2099-01-01T00:00:00Z",
                                                   "registry": reg}), encoding="utf-8")
    return tmp_path, {d: r["sha256"] for d, r in recs.items()}, rows


def entries():
    return [{"action": "codebook_freeze", "at_utc": "2099-01-01T00:00:00Z",
             **{key: recorded for _, key, recorded in M.prompt.FROZEN}}]


def run_with(root_dir, docs, answer_fn):
    backend = ck.mock_backend(answer_fn)
    inst = ck.instruments(entries())
    folder = ck.start(root_dir, backend, ck.DRY_TYPE, docs, inst, {"commit": "c" * 40, "dirty": False}, None,
                      folder=root_dir / "out")
    m = ck.execute(root_dir, backend, folder, inst, sleep=lambda s: None)
    return backend, folder, m


def test_keeping_everything_reproduces_the_main_run(root):
    root_dir, docs, rows = root
    backend, folder, m = run_with(root_dir, docs, ck.keep_all)
    out = ck.read_csv(folder / "claims.csv")
    assert len(backend.sent) == 2                                # doc-0003 has no claim, so no call
    assert len(out) == len(rows) and all({k: v for k, v in o.items() if k not in ck.PROVENANCE}
                                         == {k: v for k, v in r.items() if k not in ck.PROVENANCE}
                                         for o, r in zip(out, rows))
    assert {o["run_id"] for o in out} == {m["run_id"]} and {o["run_type"] for o in out} == {ck.DRY_TYPE}
    assert ck.read_csv(folder / "exclusions.csv")[0]["run_type"] == ck.DRY_TYPE
    assert m["counts"]["claims checked"] == 5 and m["counts"]["kept unchanged"] == 5
    assert m["counts"]["claims in, span not verified (carried over)"] == 1
    assert m["counts"]["documents without a checked claim"] == 1 and m["ended_utc"]
    sent = backend.sent[0]
    assert sent["input"][0]["content"].startswith(ck.NOTE.read_text(encoding="utf-8"))
    assert sent["text"]["format"]["name"] == ck.NAME and sent["text"]["format"]["schema"] == ck.build_schema()
    assert ck.listed(sent["input"][1]["content"])[0]["claim_number"] == 1


def test_dropping_everything_leaves_the_unverified_row_alone(root):
    root_dir, docs, rows = root
    _, folder, m = run_with(root_dir, docs, lambda items: {"checks": [drop(c["claim_number"]) for c in items]})
    out = ck.read_csv(folder / "claims.csv")
    assert [o["claim_id"] for o in out] == [rows[-1]["claim_id"]] and out[0]["span_verified"] == "False"
    checks = ck.read_csv(folder / "checks.csv")
    assert len(checks) == 5 and {c["outcome"] for c in checks} == {"dropped"}


def test_a_refused_answer_keeps_the_document_s_rows_and_is_a_failure(root):
    root_dir, docs, rows = root
    backend = M.client.MockBackend(lambda req: M.client.response_body(refusal="No."))
    inst = ck.instruments(entries())
    folder = ck.start(root_dir, backend, ck.DRY_TYPE, docs, inst, {"commit": "c" * 40, "dirty": False}, None,
                      folder=root_dir / "out")
    m = ck.execute(root_dir, backend, folder, inst, sleep=lambda s: None)
    assert m["failures"]["count"] == 2 and m["counts"]["not checked"] == 5
    assert len(ck.read_csv(folder / "claims.csv")) == len(rows)


def test_an_answer_that_fails_the_schema_is_a_failure(root):
    root_dir, docs, rows = root
    _, folder, m = run_with(root_dir, docs, lambda items: {"checks": [{"claim_number": 1, "verdict": "keep"}]})
    assert m["failures"]["reasons"] == {"schema": 2} and m["counts"]["not checked"] == 5


def test_a_run_refuses_other_parameters_or_instruments(root):
    root_dir, docs, rows = root
    backend = ck.mock_backend()
    inst = ck.instruments(entries())
    folder = ck.start(root_dir, backend, ck.DRY_TYPE, docs, inst, {"commit": "c" * 40, "dirty": False}, None,
                      folder=root_dir / "out")
    with pytest.raises(ck.Refused):
        ck.execute(root_dir, M.client.MockBackend(lambda r: {}, max_output_tokens=10), folder, inst)
    with pytest.raises(ck.Refused):
        ck.execute(root_dir, backend, folder, {**inst, "hashes": {**inst["hashes"], "note_sha256": "0" * 64}})


def test_a_changed_frozen_file_refuses_the_prompt():
    bad = [{**entries()[0], "trees_sha256": "0" * 64}]
    with pytest.raises(ck.Refused):
        ck.instruments(bad)


def test_the_freeze_check(root):
    root_dir, docs, rows = root
    inst = ck.instruments(entries())
    good = {"action": ck.FREEZE, "at_utc": "x", "hashes": inst["hashes"], "input": ck.input_hashes(root_dir)}
    assert ck.check_freeze(root_dir, entries() + [good], inst) == good
    with pytest.raises(ck.Refused):
        ck.check_freeze(root_dir, entries(), inst)
    with pytest.raises(ck.Refused):
        ck.check_freeze(root_dir, entries() + [{**good, "hashes": {**inst["hashes"], "design_sha256": "0"}}], inst)
    with pytest.raises(ck.Refused):
        ck.check_freeze(root_dir, entries() + [{**good, "input": {**good["input"], "claims_sha256": "0"}}], inst)
