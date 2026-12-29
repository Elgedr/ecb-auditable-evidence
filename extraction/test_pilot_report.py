"""Tests of the pilot report on a mock pilot run of invented texts."""

import json

import pytest

from extraction import cli, client, pilot_report, runs, schema
from extraction.test_runs import P1, clean_git, freeze_corpus, log, path_and_label, ready, root, sleep  # noqa: F401
from registry import coding_text

DOC = "doc_000000000a"
TEXTS = ["Invented: Lagarde said a cut next month looks more and more likely.",
         "Policymakers see room for a pause, two sources familiar with the talks said.",
         "Invented economists expect a cut in the coming months.",
         "Vujčić said the invented risks were balanced.",
         "Invented wages slowed sharply.",
         "The invented index rose."]


def store(root):
    sentences = [coding_text.Sentence(0, t) for t in TEXTS]
    rec = {"document_id": DOC, "headline": "Invented headline",
           "sentences": [{"n": i, "paragraph": 0, "text": t} for i, t in enumerate(TEXTS, 1)],
           "headings": [], "sha256": coding_text.coding_text_sha256("Invented headline",
                                                                    coding_text.view_items(sentences, []))}
    (root / "coding").mkdir(exist_ok=True)
    (root / "coding" / f"{DOC}.json").write_text(json.dumps(rec))
    freeze_corpus(root, pilot=[DOC], hashes={DOC: rec["sha256"]})
    return [{"document_id": DOC, "meeting_id": P1, "period": "main", "status": "selected",
             "source": "Reuters", "published_at": "2099-01-01T09:00:00Z", "in_quiet_period": False,
             "coding_text_sha256": rec["sha256"]}]


def answer(request):
    path, _ = path_and_label()
    a5 = schema.option("A5", "L1.2 > L2b.6")
    claim = lambda span, crit, opt, forced=False: {"verbatim_span": span, "criterion": crit, "tree_path": opt,
                                                   "attribution_type": "journalist", "forced_branch": forced}
    excl = lambda span, reason: {"verbatim_span": span, "reason": reason}
    mae = "market or analyst expectation of the rate path or decision"
    return client.response_body({
        "claims": [claim(TEXTS[4], "A5", a5, forced=True),
                   claim(f"S5 {TEXTS[4]}", "A5", a5),                     # label copied
                   claim("Invented wages slowed", "A5", a5),             # part of a sentence
                   claim("Wages are invented.", "A5", a5),               # not in the text
                   claim(TEXTS[5], "other", "")],
        "exclusions": [excl(TEXTS[0], mae), excl(TEXTS[1], mae), excl(TEXTS[2], mae),
                       excl(TEXTS[3], "other")]})


def run_pilot(root):
    ready(root)
    docs = store(root)
    folder = runs.start(root, log(root), client.MockBackend(answer), "pilot", docs)
    return runs.execute(root, log(root), client.MockBackend(answer), folder, sleep=sleep)


def test_the_pilot_report_counts_and_lists_the_exclusions_to_read(root):
    m = run_pilot(root)
    out, n = pilot_report.report(root, m["run_id"])
    assert out == root / "work" / f"pilot_report_{m['run_id']}.txt"
    assert (n["documents"], n["schema_failures"], n["claims"], n["exclusions"]) == (1, 0, 5, 4)
    assert n["rejected"] == {"claim label": 1, "claim not_in_text": 1, "claim part_of_text": 1}
    assert n["labels_per_criterion"] == {"A5": {"leaning_cut": 4}, "other": {"(none)": 1}}
    assert n["forced_branches"] == {"A5": 1} and n["other"] == 1
    assert n["exclusions_by_reason"] == {"market or analyst expectation of the rate path or decision": 3, "other": 1}
    assert n["exclusions_to_read"] == 3
    text = out.read_text()
    assert f"-- {DOC} S1 | market" in text and "member: Lagarde" in text and TEXTS[0] in text
    assert f"-- {DOC} S2 |" in text and "cites: sources" in text and "cites: policymakers" in text
    assert "member: Vujcic" in text and TEXTS[3] in text            # found with its diacritics removed
    assert TEXTS[2] not in text                                      # an outsider, no member, no sources
    with pytest.raises(runs.Refused, match="never overwritten"):
        pilot_report.report(root, m["run_id"])


def test_the_cli_prints_counts_but_no_text(root, capsys, monkeypatch):
    m = run_pilot(root)
    cli.main(["--root", str(root), "pilot-report", m["run_id"]])
    shown = capsys.readouterr().out
    assert "exclusions_to_read: 3" in shown
    assert not any(t in shown for t in TEXTS)


def test_the_pilot_report_reads_only_finished_pilot_runs(root):
    m = run_pilot(root)
    path = root / "runs" / m["run_id"] / "manifest.json"
    manifest = json.loads(path.read_text())
    path.write_text(json.dumps({**manifest, "run_type": "main"}))
    with pytest.raises(runs.Refused, match="pilot runs only"):
        pilot_report.report(root, m["run_id"])
    path.write_text(json.dumps({**manifest, "ended_utc": None}))
    with pytest.raises(runs.Refused, match="not finished"):
        pilot_report.report(root, m["run_id"])


def test_member_and_source_flags():
    assert pilot_report.flags("Villeroy de Galhau said so.") == ["member: Villeroy"]
    assert pilot_report.flags("Hernández de Cos said so.") == ["member: Hernandez de Cos"]
    assert pilot_report.flags("Officials said, according to people familiar with the matter.") == [
        "cites: officials", "cites: people familiar"]
    assert pilot_report.flags("A person familiar with the talks said so.") == ["cites: person familiar"]
    assert pilot_report.flags("Analysts expect a cut.") == []
