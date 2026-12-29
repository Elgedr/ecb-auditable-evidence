"""Tests of the date-removal rule, its freeze, the date-blind run and the
check file, on invented sentences with the mock backend. No API call and no
corpus text."""

import copy
import csv
import hashlib
import json

import pytest

from extraction import client, dateblind, runs, schema, verify
from extraction.test_runs import (GOLD, P1, PILOT, add_docs, clean_git, freeze_and_main,  # noqa: F401
                                  freeze_corpus, log, mock, path_and_label, pilot, ready, root, sleep)
from registry import coding_text

R = dateblind.TOKEN


@pytest.mark.parametrize("text, want", dateblind.CASES)
def test_each_invented_case(text, want):
    got, counts = dateblind.blind_text(text)
    assert got == (text if want is None else want)
    assert dateblind.blind_text(got)[0] == got               # twice equals once
    if want is None:
        assert sum(counts.values()) == 0


def test_the_module_cases_all_pass_and_cover_each_pattern():
    assert dateblind.check_cases() == []
    used = set()
    for text, want in dateblind.CASES:
        used |= {k for k, v in dateblind.blind_text(text)[1].items() if v}
    assert used == set(dateblind.NAMES)
    stay = [t for t, w in dateblind.CASES if w is None]
    for lookalike in ("rates may fall", "Theresa May", "March on", "2.5%", "S&P 500", "COVID-19"):
        assert any(lookalike.lower() in t.lower() for t in stay), lookalike


def test_counts_are_by_pattern():
    _, n = dateblind.blind_text("On 14 June 2025, in June, rates were cut; in 2024 and 2Q25 too.")
    assert n == {"full_date": 1, "month_year": 0, "month_day": 0, "quarter_year": 1, "year": 1, "month": 1}


def _record(headline, paragraphs, headings=()):
    sentences = [coding_text.Sentence(p, t) for p, t in paragraphs]
    heads = list(headings)
    return {"document_id": "doc_00000000f1", "headline": headline,
            "sentences": [{"n": i, "paragraph": s.paragraph, "text": s.text} for i, s in enumerate(sentences, 1)],
            "headings": [{"paragraph": p, "text": t} for p, t in heads],
            "sha256": coding_text.coding_text_sha256(headline, coding_text.view_items(sentences, heads))}


DATED = _record("Invented bank to cut in June 2025, sources say",
                [(0, "The invented bank will cut on 5 June, invented sources said."),
                 (0, "Rates may fall again in September."),
                 (2, "Theresa May was not asked."),
                 (2, "Growth in Q2 2025 was 0.1%, after 2.5% in 2024.")],
                [(1, "INVENTED OUTLOOK FOR 2025")])


def test_blind_keeps_every_sentence_in_place_and_never_changes_the_record():
    before = copy.deepcopy(DATED)
    out, n = dateblind.blind(DATED)
    assert DATED == before
    assert [(s["n"], s["paragraph"]) for s in out["sentences"]] == [(s["n"], s["paragraph"]) for s in DATED["sentences"]]
    assert [h["paragraph"] for h in out["headings"]] == [h["paragraph"] for h in DATED["headings"]]
    assert out["headline"] == f"Invented bank to cut in {R}, sources say"
    assert out["headings"][0]["text"] == f"INVENTED OUTLOOK FOR {R}"
    assert [s["text"] for s in out["sentences"]] == [
        f"The invented bank will cut on {R}, invented sources said.",
        f"Rates may fall again in {R}.",
        "Theresa May was not asked.",
        f"Growth in {R} was 0.1%, after 2.5% in {R}."]
    assert sum(n.values()) == 6
    assert out["original_sha256"] == DATED["sha256"] and out["sha256"] != DATED["sha256"]
    assert coding_text.view(out).count("\n") == coding_text.view(DATED).count("\n")
    again, n2 = dateblind.blind(out)
    assert [s["text"] for s in again["sentences"]] == [s["text"] for s in out["sentences"]]
    assert sum(n2.values()) == 0


# --- the freeze ------------------------------------------------------------------

def test_date_rule_freeze_is_written_once(root):
    d = runs.date_rule_freeze(root, log(root))
    assert d == {"dateblind_sha256": hashlib.sha256(dateblind.FILE.read_bytes()).hexdigest(),
                 "cases": len(dateblind.CASES)}
    with pytest.raises(runs.Refused, match="once"):
        runs.date_rule_freeze(root, log(root))


def test_date_rule_freeze_refuses_a_failing_case(root, monkeypatch):
    monkeypatch.setattr(dateblind, "CASES", dateblind.CASES + (("Invented: 7 July.", "Invented: 7 July."),))
    with pytest.raises(runs.Refused, match="fails its invented cases"):
        runs.date_rule_freeze(root, log(root))
    assert not [e for e in log(root).log_entries() if e["action"] == "date_rule_freeze"]


def test_date_rule_freeze_refuses_once_a_main_run_exists(root):
    ready(root)
    freeze_and_main(root)
    entries = [e for e in log(root).log_entries() if e["action"] != "date_rule_freeze"]
    log(root).path.write_text("".join(json.dumps(e) + "\n" for e in entries))
    with pytest.raises(runs.Refused, match="main run exists"):
        runs.date_rule_freeze(root, log(root))


def test_date_rule_freeze_refuses_uncommitted_changes(root, clean_git):
    clean_git["dirty"] = True
    with pytest.raises(runs.Refused, match="uncommitted"):
        runs.date_rule_freeze(root, log(root))


# --- the date-blind run ------------------------------------------------------------

def _store(root, record):
    (root / "coding" / f"{record['document_id']}.json").write_text(json.dumps(record))
    freeze_corpus(root, gold=[record["document_id"]], hashes={record["document_id"]: record["sha256"]})
    return {"document_id": record["document_id"], "meeting_id": GOLD, "period": "main", "status": "selected",
            "source": "Reuters", "published_at": "2099-01-01T09:00:00Z", "in_quiet_period": False,
            "coding_text_sha256": record["sha256"]}


def copy_s1_and_s4(request):
    """Copies S1 and S4 from the view the model was sent, as shown."""
    lines = {l.split("  ", 1)[0]: l.split("  ", 1)[1] for l in request["input"][-1]["content"].split("\n")
             if l.startswith("S")}
    path, label = path_and_label()
    return client.response_body({"claims": [
        {"verbatim_span": lines[s], "criterion": "A1", "tree_path": schema.option("A1", path),
         "attribution_type": "journalist", "forced_branch": False} for s in ("S1", "S4")],
        "exclusions": []})


def test_the_date_blind_run_sends_and_verifies_the_blinded_record(root):
    ready(root)
    freeze_and_main(root)
    doc = _store(root, DATED)
    backend = mock(copy_s1_and_s4)
    folder = runs.start(root, log(root), backend, "date_blind", [doc], gold_meetings={GOLD})
    m = runs.execute(root, log(root), backend, folder, sleep=sleep)
    blinded, removed = dateblind.blind(DATED)
    [request] = backend.sent
    assert request["input"][-1]["content"] == coding_text.view(blinded)
    assert "2025" not in request["input"][-1]["content"] and "June" not in request["input"][-1]["content"]
    assert m["date_blind"]["rule_sha256"] == dateblind.sha256()
    assert m["date_blind"]["documents"] == {doc["document_id"]: {
        "removed": removed,
        "view_sha256": hashlib.sha256(coding_text.view(blinded).encode()).hexdigest()}}
    assert m["documents"] == [{"document_id": doc["document_id"], "coding_text_sha256": DATED["sha256"]}]
    with (folder / "claims.csv").open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["span_verified"] for r in rows] == ["True", "True"]
    assert [(r["sentence_first"], r["sentence_last"]) for r in rows] == [("1", "1"), ("4", "4")]
    assert rows[0]["verbatim_span"] == blinded["sentences"][0]["text"]
    assert rows[0]["run_type"] == "date_blind"
    # the same spans against the original text do not verify: they were checked on the blinded one
    answer = json.loads(copy_s1_and_s4(request)["output"][0]["content"][0]["text"])
    assert not verify.verify(DATED, answer).claims[0]["span_verified"]


def test_the_date_blind_run_refuses_a_changed_rule_or_record(root, monkeypatch):
    ready(root)
    freeze_and_main(root)
    doc = _store(root, DATED)
    with monkeypatch.context() as mp:
        mp.setattr(dateblind, "sha256", lambda: "0" * 64)
        with pytest.raises(runs.Refused, match="dateblind.py hashes to"):
            runs.start(root, log(root), mock(), "date_blind", [doc], gold_meetings={GOLD})
    with pytest.raises(Exception, match="registered"):
        runs.start(root, log(root), mock(), "date_blind", [{**doc, "coding_text_sha256": "0" * 64}],
                   gold_meetings={GOLD})


def test_the_date_blind_run_refuses_without_the_rule_and_outside_the_gold_meetings(root):
    ready(root)
    pilot(root)
    runs.prompt_freeze(root, log(root))
    doc = _store(root, DATED)
    with pytest.raises(runs.Refused, match="not frozen"):
        runs.start(root, log(root), mock(), "date_blind", [doc], gold_meetings={GOLD})
    runs.date_rule_freeze(root, log(root))
    with pytest.raises(runs.Refused, match="gold meetings"):
        runs.start(root, log(root), mock(), "date_blind", [doc], gold_meetings={"2099-12-31"})


# --- the check file ----------------------------------------------------------------

def test_dateblind_check_writes_changed_and_flagged_lines(root):
    record = _record("Invented headline for June", [(0, "Rates were cut in June."),
                                                    (0, "The invented index stood at 1234 points."),
                                                    (0, "Nothing here.")])
    record["document_id"] = PILOT[0]
    (root / "coding").mkdir(exist_ok=True)
    (root / "coding" / f"{PILOT[0]}.json").write_text(json.dumps(record))
    doc = {"document_id": PILOT[0], "meeting_id": P1, "period": "main", "status": "selected",
           "coding_text_sha256": record["sha256"]}
    n = runs.dateblind_check(root, [doc], gold_meetings={GOLD})
    text = (root / runs.DATEBLIND_CHECK).read_text()
    assert "- Invented headline for June\n+ Invented headline for [removed]" in text
    assert "- S1  Rates were cut in June.\n+ S1  Rates were cut in [removed]." in text
    assert "? S2  The invented index stood at 1234 points." in text
    assert "Nothing here" not in text
    assert (n["changed_lines"], n["flagged_lines"], n["month"]) == (2, 1, 2)
    with pytest.raises(runs.Refused, match="never overwritten"):
        runs.dateblind_check(root, [doc], gold_meetings={GOLD})
    n2 = runs.dateblind_check(root, [doc], gold_meetings={GOLD}, out_name="dateblind_check_2.txt")
    assert n2 == n and (root / "work" / "dateblind_check_2.txt").exists()
    with pytest.raises(runs.Refused, match="no folders"):
        runs.dateblind_check(root, [doc], gold_meetings={GOLD}, out_name="../x.txt")


def test_dateblind_check_refuses_gold_and_other_meetings(root):
    docs = add_docs(root, GOLD, ["doc_00000000f1"])
    with pytest.raises(runs.Refused, match="never reads a gold meeting"):
        runs.dateblind_check(root, docs, gold_meetings={GOLD})
    other = add_docs(root, "2025-04-17", ["doc_00000000f2"])
    with pytest.raises(runs.Refused, match="only the selected main-period"):
        runs.dateblind_check(root, other, gold_meetings={GOLD})
    assert not (root / runs.DATEBLIND_CHECK).exists()
