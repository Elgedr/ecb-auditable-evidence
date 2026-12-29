"""Step 10: the document sets, the gates, the commands on an invented data
folder and an invented registry, and analysis-freeze. Nothing real is read."""

import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pytest

from analysis import cli, docsets, freeze, pipeline
from analysis import draws as D
from analysis import meetings as meetings_mod
from analysis import r_check, report
from claims.trees import CRITERIA
from extraction.runs import JsonlLog, Refused
from registry.schema import Period, Status, document_id_for

GOLD = [m.meeting_id for m in meetings_mod.load(probe=False) if m.gold]
DIRS = ("hike_supporting", "leaning_hike", "neutral", "leaning_cut", "cut_supporting", "no_direction")
VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1, "cut_supporting": -2,
         "no_direction": ""}
FIELDS = ("claim_id", "document_id", "meeting_id", "sentence_first", "sentence_last", "criterion", "tree_path",
          "direction", "direction_value", "attribution_type", "span_verified")


# --- an invented registry ------------------------------------------------------------------------

def cand(n, meeting, period, rank, status, published):
    return SimpleNamespace(candidate_id=f"C{n:05d}", story_id=f"story-{n}", meeting_id=date.fromisoformat(meeting),
                           period=Period(period), rank=rank, status=Status(status), published_at_utc=published)


def registry():
    """Per meeting: 3 selected main stories (one excluded after reading, replaced), 2 reserve, 1 quiet."""
    cands, n = [], 0
    for m in meetings_mod.load(probe=False):
        day = datetime.fromisoformat(m.meeting_id).replace(tzinfo=timezone.utc)
        for rank, status, days in ((1, "selected", 30), (2, "excluded", 25), (3, "selected", 20), (4, "selected", 3),
                                   (5, "reserve", 18), (6, "reserve", 17)):
            n += 1
            cands.append(cand(n, m.meeting_id, "main", rank, status, day - timedelta(days=days)))
        n += 1
        cands.append(cand(n, m.meeting_id, "quiet", 1, "selected", day - timedelta(days=2)))
    return SimpleNamespace(candidates=cands, polls=[])


def test_docsets():
    reg = registry()
    ms = meetings_mod.load(probe=False)
    sets = docsets.build(reg, ms)
    c = docsets.counts(sets)
    assert len(c["main"]) == 34 and set(c["main"].values()) == {3}       # the D8 exclusion left out
    assert sorted(c["gold"]) == sorted(GOLD) and sets["gold"][GOLD[0]] == sets["main"][GOLD[0]]
    assert set(c["quiet"].values()) == {1}
    assert set(c["volume"].values()) == {5}          # 10 + q, but only 5 ranked and not excluded
    assert len(c["sma_subset"]) == 24
    # the story 3 days before the meeting is after every survey deadline
    assert set(c["sma_subset"].values()) == {2} and set(c["sma_check"].values()) == {4}
    excluded = next(x for x in reg.candidates if x.status is Status.excluded)
    assert document_id_for(excluded.story_id) not in docsets.documents(sets, "main")


# --- an invented data folder ---------------------------------------------------------------------

def write_claims(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def claims_for(docs, rng, shift=0):
    rows = []
    for doc, meeting in sorted(docs.items()):
        for s in range(1, 5):
            d = DIRS[int(rng.integers(0, 6))] if shift == 0 or s % 2 else DIRS[(int(rng.integers(0, 6)) + shift) % 6]
            rows.append({"claim_id": "", "document_id": doc, "meeting_id": meeting, "sentence_first": s,
                         "sentence_last": s, "criterion": CRITERIA[(s * 3 + len(doc)) % 15], "tree_path": "L1.1",
                         "direction": d, "direction_value": VALUE[d], "attribution_type": "journalist",
                         "span_verified": "True"})
    return rows


def run_folder(root, run_id, run_type, rows, meeting=None):
    folder = root / "runs" / run_id
    write_claims(folder / "claims.csv", rows)
    (folder / "exclusions.csv").write_text("document_id,meeting_id,sentence_first,sentence_last,reason,span_verified\n")
    (folder / "failures.csv").write_text("document_id,reason,detail\n")
    (folder / "manifest.json").write_text(json.dumps({"run_id": run_id, "run_type": run_type,
                                                      "ended_utc": "2026-12-01T00:00:00Z",
                                                      "gate": {"meeting": meeting}}))


@pytest.fixture
def root(tmp_path, monkeypatch):
    reg = registry()
    ms = meetings_mod.load(probe=False)
    sets = docsets.build(reg, ms)
    rng = np.random.default_rng(3)
    gold_docs = docsets.documents(sets, "gold")
    all_docs = {**docsets.documents(sets, "main"), **docsets.documents(sets, "quiet"),
                **docsets.documents(sets, "volume"), **docsets.documents(sets, "sma_check")}
    write_claims(tmp_path / "work" / "claims_gold.csv", claims_for(gold_docs, rng))
    (tmp_path / "work" / "exclusions_gold.csv").write_text("document_id,meeting_id,sentences,reason\n")
    run_folder(tmp_path, "main-1", "main", claims_for(all_docs, rng))
    run_folder(tmp_path, "rerun-1", "rerun", claims_for(gold_docs, rng, shift=1))
    run_folder(tmp_path, "blind-1", "date_blind", claims_for(gold_docs, rng, shift=2))
    (tmp_path / "coding").mkdir()
    for doc in all_docs:
        (tmp_path / "coding" / f"{doc}.json").write_text(json.dumps(
            {"headline": "h", "sentences": [{"n": i, "paragraph": i, "text": f"Sentence {i}."} for i in range(1, 6)]}))
    probe = tmp_path / meetings_mod.PROBE
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text("meeting_id,answer,change_bp,actual_decision,actual_change_bp,direction_correct,size_correct,failure\n"
                     + "".join(f"{m.meeting_id},dont_know,,,,,,\n" for m in ms))
    d = D.generate(150)
    D.write(tmp_path, d, {"commit": "test"})
    monkeypatch.setattr(cli, "clean_code", lambda: {"commit": "abc123"})
    monkeypatch.setattr(cli, "_registry", lambda r: reg)
    log = JsonlLog(tmp_path)
    return SimpleNamespace(path=tmp_path, log=log, draws=d)


def freeze_entry(r, version="v1"):
    r.log.log_event(freeze.ACTION, {"version": version, "commit": "abc123", "files_sha256": freeze.file_hashes(),
                                    "draws_content_sha256": D.content_hashes(r.draws)})


def gold_freeze(r):
    digest = hashlib.sha256((r.path / "work" / "claims_gold.csv").read_bytes()).hexdigest()
    r.log.log_event("gold_freeze", {"files_sha256": {"claims_gold.csv": digest}})


class Args(SimpleNamespace):
    pass


A = Args(run="main-1", rerun=None, date_blind="blind-1", template=False, real=False, invented=False)


# --- the gates -----------------------------------------------------------------------------------

def test_every_command_refuses_before_the_freeze(root):
    for cmd in (cli.cmd_rq1, cli.cmd_rq2, cli.cmd_stability, cli.cmd_variants, cli.cmd_model_only, cli.cmd_report):
        with pytest.raises(pipeline.Refused, match="analysis_freeze"):
            cmd(Args(**{**vars(A), "rerun": "rerun-1"}), root.path, root.log)


def test_every_command_refuses_uncommitted_code(root, monkeypatch):
    freeze_entry(root)

    def dirty():
        raise Refused("the repository has uncommitted changes")
    monkeypatch.setattr(cli, "clean_code", dirty)
    for cmd in (cli.cmd_rq1, cli.cmd_rq2, cli.cmd_model_only, cli.cmd_report, cli.cmd_adjudication_sheet):
        with pytest.raises(Refused, match="uncommitted"):
            cmd(A, root.path, root.log)


def test_a_changed_file_after_the_freeze(root):
    freeze_entry(root)
    entries = root.log.log_entries()
    entries[-1]["files_sha256"]["analysis/rq1.py"] = "0" * 64           # as if rq1.py changed since
    with pytest.raises(freeze.Refused, match="analysis/rq1.py"):
        freeze.require(entries)
    root.log.log_event(freeze.ACTION, entries[-1])
    with pytest.raises(pipeline.Refused, match="changed since analysis_freeze"):
        cli.cmd_model_only(A, root.path, root.log)


def test_rq1_gates_and_run(root, capsys):
    freeze_entry(root)
    with pytest.raises(pipeline.Refused, match="gold_freeze"):
        cli.cmd_rq1(A, root.path, root.log)
    gold_freeze(root)
    with pytest.raises(pipeline.Refused, match="metric_response"):
        cli.cmd_rq1(A, root.path, root.log)
    root.log.log_event("metric_response", {"version": "v1", "verdict": "fail"})
    with pytest.raises(pipeline.Refused, match="metric_response"):
        cli.cmd_rq1(A, root.path, root.log)
    root.log.log_event("metric_response", {"version": "v1", "verdict": "pass"})
    assert cli.cmd_rq1(A, root.path, root.log) == 0
    out = capsys.readouterr().out
    assert "doc_" not in out and "C0" not in out
    entry = [e for e in root.log.log_entries() if e["action"] == "rq1_scored"][-1]
    assert entry["run_id"] == "main-1" and entry["version"] == "v1" and entry["result_sha256"]
    folder = root.path / "analysis" / "v1" / "rq1"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert "8.2_prf.csv" in manifest["files_sha256"] and (folder / "rq1.json").exists()


def test_gold_claims_changed_after_gold_freeze(root):
    freeze_entry(root)
    gold_freeze(root)
    root.log.log_event("metric_response", {"version": "v1", "verdict": "pass"})
    with open(root.path / "work" / "claims_gold.csv", "a") as f:
        f.write("\n")
    with pytest.raises(pipeline.Refused, match="frozen SHA-256"):
        cli.cmd_rq1(A, root.path, root.log)


def test_unfinished_run_is_refused(root):
    freeze_entry(root)
    gold_freeze(root)
    m = root.path / "runs" / "main-1" / "manifest.json"
    m.write_text(json.dumps({**json.loads(m.read_text()), "ended_utc": None}))
    with pytest.raises(pipeline.Refused, match="not finished"):
        cli.cmd_rq2(A, root.path, root.log)


def test_rq2_and_the_modal_comparison(root):
    freeze_entry(root)
    with pytest.raises(pipeline.Refused, match="gold_freeze"):
        cli.cmd_rq2(A, root.path, root.log)
    gold_freeze(root)
    assert cli.cmd_rq2(Args(**{**vars(A), "rerun": "rerun-1"}), root.path, root.log) == 0
    assert (root.path / "runs" / "modal_comparison.csv").exists()
    tables = {p.stem for p in (root.path / "analysis" / "v1" / "rq2").glob("*.csv")}
    assert {"8.3_by_meeting", "8.3_criteria", "8.3_all_rungs", "8.3_brier", "8.3_extra_reruns"} <= tables
    assert any(e["action"] == "rq2_run" for e in root.log.log_entries())


def test_stability_variants_model_only_and_report(root):
    freeze_entry(root)
    gold_freeze(root)
    assert cli.cmd_stability(Args(**{**vars(A), "rerun": "rerun-1"}), root.path, root.log) == 0
    assert cli.cmd_variants(A, root.path, root.log) == 0
    assert cli.cmd_model_only(A, root.path, root.log) == 0
    base = root.path / "analysis" / "v1"
    assert (base / "model_only" / "local_priorities.csv").exists()
    assert (base / "variants" / "8.4_checks.csv").exists() and (base / "variants" / "8.5_rq3.csv").exists()
    assert cli.cmd_report(A, root.path, root.log) == 0
    readme = (base / "report" / "README.md").read_text()
    assert "`8.7_leakage`: filled" in readme and "`8.2_prf`: template" in readme
    assert "Versions frozen: v1" in readme
    for p in base.rglob("*"):
        if p.is_file() and p.suffix in (".md", ".csv") and p.name != "local_priorities.csv":
            assert "doc_" not in p.read_text(), p


def test_r_check_real_needs_rq2(root):
    freeze_entry(root)
    gold_freeze(root)
    with pytest.raises(pipeline.Refused, match="rq2"):
        cli.cmd_r_check(Args(**{**vars(A), "real": True}), root.path, root.log)


def test_metric_response_official_writes_to_its_version(root, monkeypatch):
    root.log.log_event("gold_freeze", {"files_sha256": {}})
    with pytest.raises(Refused, match="analysis_freeze"):
        cli.cmd_metric_response(Args(dev=False), root.path, root.log)


# --- analysis-freeze -----------------------------------------------------------------------------

def ready_for_freeze(root):
    """What prepare checks in the data folder: the invented R report with the
    current code, the templates written now."""
    folder = root.path / r_check.FOLDER / "invented"
    folder.mkdir(parents=True)
    (folder / "report.json").write_text(json.dumps({"passed": True, "code_sha256": r_check.code_sha256(),
                                                    "meetings": 40, "r_version": "R version 4.6.2",
                                                    "smaa_version": "0.3.4"}))
    report.write(root.path / report.TEMPLATES, report.templates(meetings_mod.load(probe=False)))


def prep(root, **kw):
    args = {"risk_only_reviewed": True, "after_gold_freeze": None, "reason": None, **kw}
    return freeze.prepare(root.path, root.log.log_entries(), "abc123", run_tests=False, **args)


def test_freeze_refusals(root):
    with pytest.raises(freeze.Refused) as e:
        prep(root, risk_only_reviewed=False)
    msg = str(e.value)
    assert "--risk-only-reviewed" in msg and "no invented R check report" in msg and "template" in msg
    ready_for_freeze(root)
    entry, passed = prep(root)
    assert entry["version"] == "v1" and entry["previous"] is None
    gold_freeze(root)
    with pytest.raises(freeze.Refused, match="after-gold-freeze"):
        prep(root)
    entry, _ = prep(root, after_gold_freeze="D11: the freeze slipped")
    assert entry["after_gold_freeze"] == "D11: the freeze slipped"


def test_freeze_needs_current_r_report(root):
    ready_for_freeze(root)
    p = root.path / r_check.FOLDER / "invented" / "report.json"
    rep = json.loads(p.read_text())
    rep["code_sha256"]["analysis/decision.py"] = "0" * 64
    p.write_text(json.dumps(rep))
    with pytest.raises(freeze.Refused, match="made with other code"):
        prep(root)


def test_freeze_needs_matching_draws(root):
    ready_for_freeze(root)
    m = root.path / D.FOLDER / D.MANIFEST
    manifest = json.loads(m.read_text())
    manifest["arrays"]["leaning"]["sha256"] = "0" * 64
    m.write_text(json.dumps(manifest))
    with pytest.raises(freeze.Refused, match="draws"):
        prep(root)


def test_freeze_once_per_version(root):
    ready_for_freeze(root)
    entry, _ = prep(root)
    root.log.log_event(freeze.ACTION, entry)
    with pytest.raises(freeze.Refused, match="no file has changed"):
        prep(root)
    entries = root.log.log_entries()
    entries[-1]["files_sha256"]["analysis/rq2.py"] = "0" * 64
    root.log.path.write_text("".join(json.dumps(e) + "\n" for e in entries))
    with pytest.raises(freeze.Refused, match="needs --reason"):
        prep(root)
    entry2, _ = prep(root, reason="rq2.py corrected")
    assert entry2["version"] == "v2" and entry2["previous"] == "v1"


def test_freeze_entry_contents(root):
    ready_for_freeze(root)
    entry, _ = prep(root)
    files = entry["files_sha256"]
    for f in ("analysis/DESIGN.md", "analysis/risk_only_rows.md", "analysis/config.py",
              "checks/smaa_r_check.R", "requirements.txt"):
        assert f in files
    assert entry["draws_content_sha256"] == D.content_hashes(root.draws)
    assert entry["r_version"] == "R version 4.6.2" and entry["smaa_version"] == "0.3.4"
    assert entry["templates_index_sha256"] and entry["r_check_report_sha256"]


def test_dry_run_logs_nothing(root, capsys, monkeypatch):
    ready_for_freeze(root)
    monkeypatch.setattr(freeze, "_tests_pass", lambda repo: (True, "all passed"))
    args = Args(risk_only_reviewed=True, after_gold_freeze=None, reason=None, dry_run=True)
    assert cli.cmd_analysis_freeze(args, root.path, root.log) == 0
    out = capsys.readouterr().out
    assert "dry run" in out and '"version": "v1"' in out and "analysis tests: all passed" in out
    assert not [e for e in root.log.log_entries() if e["action"] == freeze.ACTION]
    args.dry_run = False
    assert cli.cmd_analysis_freeze(args, root.path, root.log) == 0
    assert [e["version"] for e in root.log.log_entries() if e["action"] == freeze.ACTION] == ["v1"]


# --- the second coder ----------------------------------------------------------------------------

SECOND_FIELDS = ("claim_id", "document_id", "meeting_id", "sentence_first", "sentence_last", "criterion",
                 "tree_path", "direction", "direction_value", "attribution_type", "span_verified")


def second_file(root, meetings_full=2, extra_doc=True, freeze_it=True, documents=None):
    """The second coder's claims on the whole of the first gold meetings and one
    document of the next; and its second_coder_freeze entry."""
    sets = docsets.build(registry(), meetings_mod.load(probe=False))
    docs = {d: m for m in GOLD[:meetings_full] for d in sets["gold"][m]}
    if extra_doc:
        d = sets["gold"][GOLD[meetings_full]][0]
        docs[d] = GOLD[meetings_full]
    path = root.path / "work" / "claims_second.csv"
    write_claims(path, claims_for(docs, np.random.default_rng(9), shift=1))
    if freeze_it:
        entry = {"files_sha256": {"claims_second.csv": hashlib.sha256(path.read_bytes()).hexdigest()}}
        if documents is not None:
            entry["documents"] = documents
        root.log.log_event("second_coder_freeze", entry)
    return path, sets


S = lambda **kw: Args(**{**vars(A), **kw})


def test_second_coder_refusals(root):
    path, _ = second_file(root, freeze_it=False)
    for cmd in (cli.cmd_three_way, cli.cmd_coder_mix, cli.cmd_rq2):
        with pytest.raises(pipeline.Refused, match="analysis_freeze"):
            cmd(S(second=str(path)), root.path, root.log)
    freeze_entry(root)
    for cmd in (cli.cmd_three_way, cli.cmd_coder_mix, cli.cmd_rq2):
        with pytest.raises(pipeline.Refused, match="gold_freeze"):
            cmd(S(second=str(path)), root.path, root.log)
    gold_freeze(root)
    for cmd in (cli.cmd_three_way, cli.cmd_coder_mix, cli.cmd_rq2):
        with pytest.raises(pipeline.Refused, match="no second_coder_freeze"):
            cmd(S(second=str(path)), root.path, root.log)
    root.log.log_event("second_coder_freeze", {"files_sha256": {"claims_second.csv": "0" * 64}})
    for cmd in (cli.cmd_three_way, cli.cmd_coder_mix, cli.cmd_rq2):
        with pytest.raises(pipeline.Refused, match="differs from every SHA-256"):
            cmd(S(second=str(path)), root.path, root.log)


def test_adjudication_check_second_needs_the_freeze(root):
    path, _ = second_file(root, freeze_it=False)
    freeze_entry(root)
    gold_freeze(root)
    root.log.log_event("rq1_scored", {"run_id": "main-1", "criteria": ["A1"]})
    (root.path / "work" / "gold_order.csv").write_text(
        "position,document_id\n" + "".join(f"{i},{d}\n" for i, d in
                                           enumerate(docsets.documents(docsets.build(registry(), meetings_mod.load(probe=False)), "gold"), 1)))
    with pytest.raises(pipeline.Refused, match="second_coder_freeze"):
        cli.cmd_adjudication_check(S(second=str(path)), root.path, root.log)


def test_double_coded_sets(root):
    path, sets = second_file(root)
    freeze_entry(root)
    gold_freeze(root)
    ctx = pipeline.context(root.path, root.log, "abc123", lambda r: registry())
    sc = pipeline.second_coder(ctx, path)
    assert sc.full_meetings == GOLD[:2]                          # the third meeting is only partly coded
    assert len(sc.documents) == 3 * 2 + 1
    # a list of coded documents in the entry wins: a document without claims still counts
    whole_third = sets["gold"][GOLD[2]]
    root.log.log_event("second_coder_freeze", {"files_sha256": {"x": sc.sha256},
                                               "documents": sorted(sc.documents | set(whole_third))})
    ctx = pipeline.context(root.path, root.log, "abc123", lambda r: registry())
    assert pipeline.second_coder(ctx, path).full_meetings == GOLD[:3]


def test_three_way_command(root):
    path, _ = second_file(root)
    freeze_entry(root)
    gold_freeze(root)
    assert cli.cmd_three_way(S(second=str(path)), root.path, root.log) == 0
    folder = root.path / "analysis" / "v1" / "three_way"
    assert (folder / "8.2_three_way.csv").exists() and (folder / "8.2_alpha.csv").exists()
    entry = [e for e in root.log.log_entries() if e["action"] == "three_way_run"][-1]
    assert entry["documents"] == 7 and entry["second_sha256"]
    rows = list(csv.reader(open(folder / "8.2_three_way.csv")))
    header = rows[0]
    assert rows[1][0] == "Author–second coder"
    assert rows[1][header.index("Direction agreement")] != "" and rows[1][header.index("Lowest α")] != ""
    # no criterion reaches 20 double-coded claims here, so F1 has nothing to pool
    assert entry["criteria"] == [] and rows[1][header.index("F1")] == ""


def test_coder_mix_command(root):
    path, _ = second_file(root)
    freeze_entry(root)
    gold_freeze(root)
    assert cli.cmd_coder_mix(S(second=str(path)), root.path, root.log) == 0
    rows = list(csv.reader(open(root.path / "analysis" / "v1" / "coder_mix" / "8.4_coder_mix.csv")))
    filled = [r for r in rows[1:] if r[1] not in ("", "not fully double-coded")]
    assert len(filled) == 2


def test_coder_mix_needs_a_whole_meeting(root):
    path, _ = second_file(root, meetings_full=0)
    freeze_entry(root)
    gold_freeze(root)
    with pytest.raises(pipeline.Refused, match="fully double-coded"):
        cli.cmd_coder_mix(S(second=str(path)), root.path, root.log)


def test_rq2_with_rung_2b(root):
    path, _ = second_file(root)
    freeze_entry(root)
    gold_freeze(root)
    assert cli.cmd_rq2(S(second=str(path)), root.path, root.log) == 0
    entry = [e for e in root.log.log_entries() if e["action"] == "rq2_run"][-1]
    assert entry["rung2b_meetings"] == GOLD[:2]
    rows = {r[0]: r for r in csv.reader(open(root.path / "analysis" / "v1" / "rq2" / "8.3_all_rungs.csv"))}
    header = rows["Meeting"]
    assert rows[f"{GOLD[0]} G"][header.index("Rung 2b")] != ""
    third = next(k for k in rows if k.startswith(GOLD[2]))
    assert rows[third][header.index("Rung 2b")] == ""


def test_row72_model_on_both_sets(root):
    freeze_entry(root)
    gold_freeze(root)
    root.log.log_event("metric_response", {"version": "v1", "verdict": "pass"})
    assert cli.cmd_rq1(A, root.path, root.log) == 0
    header = next(csv.reader(open(root.path / "analysis" / "v1" / "rq1" / "8.2_row72.csv")))
    assert "Gold (gold set): directional claims" in header
    assert "Model (gold set): directional claims" in header and "Model (main set): directional claims" in header


# --- rung 5 under analysis v2: every recorded poll (D12; deviation of 24.11) ---------------------

def test_a_partial_count_or_majority_only_poll_gives_the_same_rung5_as_complete_counts():
    from analysis import rungs
    from registry.schema import Modal, PollRow
    base = {"poll_status": "found", "story_id": "s", "headline": "h", "published_at_utc": "2025-04-11T10:00:00Z",
            "in_quiet_period": False, "retrieved_at_utc": "2025-04-11T10:00:00Z", "sha256": "0" * 64}
    row = lambda m, **kw: PollRow.model_validate({**base, "meeting_id": m, "raw_path": f"corpus/polls/{m}.html",
                                                  **kw})
    reg = SimpleNamespace(polls=[
        row("2025-04-17", n_hike=2, n_hold=60, n_cut=8, n_respondents=70, modal=Modal.hold),   # complete
        row("2025-06-05", n_hold=40, n_respondents=70, modal=Modal.hold),                     # partial
        row("2025-07-24", modal=Modal.hold, note="majority stated, no counts"),               # majority only
        row("2025-09-11", n_hike=10, n_hold=10, n_cut=0, n_respondents=20, modal=Modal.tie),  # tie, as v1
    ])
    got = pipeline.polls(SimpleNamespace(reg=reg))
    assert got["2025-04-17"] == (8, 60, 2)                                  # complete counts as in v1
    complete = rungs.poll(*got["2025-04-17"])
    assert rungs.poll(*got["2025-06-05"]) == complete == rungs.poll(*got["2025-07-24"])
    assert complete == ({"cut": 0.0, "hold": 1.0, "hike": 0.0}, 1)
    assert rungs.poll(*got["2025-09-11"]) == ({"cut": 0.0, "hold": 0.5, "hike": 0.5}, 2)
    v1 = {m for m, p in zip(("2025-04-17", "2025-06-05", "2025-07-24", "2025-09-11"), reg.polls)
          if None not in (p.n_cut, p.n_hold, p.n_hike)}
    assert v1 == {"2025-04-17", "2025-09-11"} and set(got) == v1 | {"2025-06-05", "2025-07-24"}
