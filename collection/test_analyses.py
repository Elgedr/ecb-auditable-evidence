"""Tests for the analyses on the stored registry (D7, D18, D19, §5).
Run: pytest -q

Every story is invented.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

import registry_cli
from registry import analyses
from registry.store import Registry
from test_registry import M, register, screen_all

T0 = datetime(2025, 3, 10, 9, tzinfo=timezone.utc)          # main window of 2025-04-17
Q0 = datetime(2025, 4, 11, 9, tzinfo=timezone.utc)          # its quiet period


def build(tmp_path, n_main, n_quiet, extra=(), types=None, rank=True):
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=500, tool_version="test")
    recs = [{"story_id": f"m{i:02d}", "headline": f"Invented main {i}",
             "published_at_utc": T0 + timedelta(hours=6 * i)} for i in range(n_main)]
    recs += [{"story_id": f"q{i:02d}", "headline": f"Invented quiet {i}",
              "published_at_utc": Q0 + timedelta(hours=6 * i)} for i in range(n_quiet)]
    reg.import_candidates("Q0001", recs + list(extra))
    register(reg, {})
    screen_all(reg, override=types or {})
    if rank:
        reg.rank_meeting(M)
    return reg


# --- D7 -------------------------------------------------------------------------------------

def test_the_volume_control_set_is_ten_plus_q_stories_not_excluded(tmp_path):
    reg = build(tmp_path, 22, 3)
    v = analyses.volume_control_set(reg, M)
    assert (v["q"], v["wanted"], len(v["candidates"]), v["short"]) == (3, 13, 13, False)
    second = sorted((c for c in reg.candidates if c.rank and c.period.value == "main"),
                    key=lambda c: c.rank)[1]
    reg.exclude_after_read(second.candidate_id, "E3", note="not about policy")
    v2 = analyses.volume_control_set(reg, M)
    assert second.candidate_id not in v2["candidates"] and len(v2["candidates"]) == 13


def test_a_short_main_period_is_listed(tmp_path):
    reg = build(tmp_path, 11, 3)
    v = analyses.volume_control_set(reg, M)
    assert len(v["candidates"]) == 11 and v["short"]


# --- D7 ----------------------------------------------------------------------------------------

def test_the_sma_subset_excludes_the_deadline_day_by_frankfurt_time(tmp_path):
    late = {"story_id": "edge", "headline": "Invented edge",
            "published_at_utc": datetime(2025, 3, 11, 23, 30, tzinfo=timezone.utc)}  # 00:30 on 12.03
    reg = build(tmp_path, 8, 0, extra=[late])
    [row] = analyses.sma_subset(reg, {M: date(2025, 3, 12)})
    subset = {reg.candidate(cid).story_id for cid in row["subset"]}
    # m00-m07 run from 10.03 09:00 UTC in 6-hour steps; m06 (11.03 21:00 UTC) is 22:00 in
    # Frankfurt, so m00-m06 are before 12.03 00:00 Frankfurt; edge (00:30 on 12.03) is not.
    assert subset == {f"m{i:02d}" for i in range(7)}
    assert row["selected"] == 9 and row["before_deadline"] == 7
    assert len(row["model_check"]) == 7


# --- D19 ---------------------------------------------------------------------------------------

LATER = datetime(2030, 1, 1, tzinfo=timezone.utc)            # long after any test decision


def test_d19_draws_two_strata_of_25_from_the_first_decisions(tmp_path):
    reg = build(tmp_path, 40, 0, rank=False)                  # 40 first judged eligible
    excluded = [c.candidate_id for c in reg.candidates][:30]
    reg.apply_screening([{"candidate_id": cid, "exclusion_code": "E3"} for cid in excluded])
    strata = analyses.d19_sample(reg, [M], now=LATER)
    # Both strata come from the first decisions: all 40 were first judged eligible.
    assert (len(strata["eligible"]), len(strata["excluded"])) == (25, 0)
    assert strata == analyses.d19_sample(reg, [M], now=LATER)  # repeatable


def test_d19_waits_for_complete_screening_and_seven_days(tmp_path):
    reg = build(tmp_path, 30, 0, rank=False)
    with pytest.raises(ValueError, match="waits 7 days"):
        analyses.d19_sample(reg, [M])                          # decided just now
    reg.import_candidates("Q0001", [{"story_id": "late", "headline": "Invented late",
                                     "published_at_utc": T0 + timedelta(days=3)}])
    with pytest.raises(ValueError, match="not complete"):
        analyses.d19_sample(reg, [M], now=LATER)


def test_a_small_stratum_is_taken_whole(tmp_path):
    reg = build(tmp_path, 30, 0, rank=False)                  # 30 first judged eligible
    reg.import_candidates("Q0001", [{"story_id": f"x{i}", "headline": f"Invented alert {i}",
                                     "published_at_utc": T0 + timedelta(days=5, hours=i)}
                                    for i in range(10)])
    register(reg, {})
    xs = [reg.candidate(f"x{i}").candidate_id for i in range(10)]
    reg.apply_screening([{"candidate_id": cid, "exclusion_code": "E5"} for cid in xs])
    strata = analyses.d19_sample(reg, [M], now=LATER)
    assert len(strata["eligible"]) == 25 and strata["excluded"] == sorted(xs)


def test_d19_agreement_is_against_first_decisions_with_alpha(tmp_path):
    reg = build(tmp_path, 30, 0, rank=False)                  # first: all eligible, news
    ids = sorted(c.candidate_id for c in reg.candidates)
    second = {cid: {"decision": "eligible", "doc_type": "news"} for cid in ids}
    second[ids[0]] = {"decision": "excluded", "doc_type": None}
    second[ids[1]] = {"decision": "eligible", "doc_type": "preview"}
    a = analyses.d19_agreement(reg, [M], second)["all_items"]
    assert a["all"]["eligible_vs_excluded"]["n"] == 30
    assert a["all"]["eligible_vs_excluded"]["agreement"] == round(29 / 30, 4)
    assert a["all"]["type"] == {"n": 29, "agreement": round(28 / 29, 4),
                                "alpha": analyses.krippendorff_alpha([("news", "news")] * 28 + [("news", "preview")])}
    assert a["excluded"]["eligible_vs_excluded"]["n"] == 0


def test_d19_agreement_is_reported_twice_without_author_coded_documents(tmp_path):
    from registry.schema import document_id_for
    reg = build(tmp_path, 30, 0, rank=False)
    ids = sorted(c.candidate_id for c in reg.candidates)
    second = {cid: {"decision": "eligible", "doc_type": "news"} for cid in ids}
    second[ids[0]] = {"decision": "excluded", "doc_type": None}        # the one disagreement
    coded = {document_id_for(reg.candidate(c).story_id) for c in ids[:3]} | {"doc_0000000000"}
    r = analyses.d19_agreement(reg, [M], second, coded)
    assert (r["left_out"], r["coded_documents"]) == (3, 4)
    assert r["all_items"]["all"]["eligible_vs_excluded"]["n"] == 30
    assert r["all_items"]["all"]["eligible_vs_excluded"]["agreement"] == round(29 / 30, 4)
    without = r["without_author_coded_documents"]["all"]["eligible_vs_excluded"]
    assert (without["n"], without["agreement"]) == (27, 1.0)            # the disagreement was coded
    none = analyses.d19_agreement(reg, [M], second)
    assert none["without_author_coded_documents"] == none["all_items"] and none["left_out"] == 0


def test_the_d19_draw_does_not_depend_on_coded_documents(tmp_path):
    reg = build(tmp_path, 30, 0, rank=False)
    import inspect
    assert list(inspect.signature(analyses.d19_sample).parameters) == ["reg", "meetings", "now"]
    assert analyses.d19_sample(reg, [M], now=LATER) == analyses.d19_sample(reg, [M], now=LATER)


def test_krippendorff_alpha_nominal():
    # Units (a,a), (b,b), (a,b), (b,b): D_o = 2/8, D_e = 30/56, alpha = 1 - 7*2/30.
    assert analyses.krippendorff_alpha([("a", "a"), ("b", "b"), ("a", "b"), ("b", "b")]) == 0.5333
    assert analyses.krippendorff_alpha([("a", "a")] * 5) is None   # no variation
    assert analyses.krippendorff_alpha([]) is None


# --- D18 ---------------------------------------------------------------------------------------

def test_d18_counts_per_day_type_and_quiet_share(tmp_path):
    reg = build(tmp_path, 4, 1, types={"m00": "preview"})
    d = analyses.d18_counts(reg, [M])[M]
    assert d["eligible"] == 5 and d["quiet_share"] == 0.2
    assert d["per_day"]["2025-03-10"] == {"preview": 1, "news": 2}   # m00-m02, 10:00-22:00 Frankfurt


# --- §5 ---------------------------------------------------------------------------------------

def test_rule10_reports_removals_and_eligible_stories_lost(tmp_path):
    company = {"story_id": "co1", "headline": "Invented company story",
               "published_at_utc": T0 + timedelta(hours=1),
               "subject_codes": "B:123;R:EXMP.MI", "ric_codes": "R:EXMP.MI"}
    policy = {"story_id": "po1", "headline": "Invented policy story",
              "published_at_utc": T0 + timedelta(hours=2),
              "subject_codes": "M:I;R:EXBK.MC", "ric_codes": "R:EXBK.MC"}
    reg = build(tmp_path, 3, 0, extra=[company, policy], rank=False)
    r = analyses.rule10(reg, {"M:I"}, r"^R:[A-Z0-9]+\.[A-Z]{1,3}$", [M])
    m = r["meetings"][M]
    # Only co1 lacks a policy code and has an equity RIC; it was screened eligible.
    assert (m["removed"], m["eligible_lost"], r["adopted"]) == (1, 1, False)


def test_the_analysis_command_runs(tmp_path, capsys):
    build(tmp_path, 12, 2)
    root = ["--root", str(tmp_path)]
    assert registry_cli.main(root + ["analysis", "volume-control", "--meetings", M]) == 0
    assert '"wanted": 12' in capsys.readouterr().out
    with pytest.raises(SystemExit, match="--out is not used"):
        registry_cli.main(root + ["analysis", "d19-sample", "--meetings", M,
                                  "--out", str(tmp_path / "work" / "d19.csv")])
    with pytest.raises(SystemExit, match="unfilled screening export"):
        registry_cli.main(root + ["analysis", "d19-sample", "--meetings", M])
    assert not (tmp_path / "work" / "d19").exists()


# --- D19: the re-check sheet shows what the screening sheet showed --------------------------

def exported_and_screened(tmp_path, n=40, first_excluded=30):
    """Invented stories exported for screening (work/{M}.csv, as the coder
    saw them), then screened: the first `first_excluded` excluded, the rest
    eligible."""
    import csv as _csv
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=500, tool_version="test")
    reg.import_candidates("Q0001", [{"story_id": f"m{i:02d}", "headline": f"Invented main {i}",
                                     "published_at_utc": T0 + timedelta(hours=6 * i)} for i in range(n)])
    register(reg, {})
    assert registry_cli.main(["--root", str(tmp_path), "export-screening", "--meeting", M,
                              "--out", str(tmp_path / "work" / f"{M}.csv")]) == 0
    reg = Registry.load(tmp_path)
    ids = sorted(c.candidate_id for c in reg.candidates)
    reg.apply_screening([{"candidate_id": cid, "exclusion_code": "E3"} for cid in ids[:first_excluded]])
    screen_all(reg)
    return Registry.load(tmp_path), ids


def run_d19_sample(tmp_path, monkeypatch):
    import functools
    monkeypatch.setattr(analyses, "d19_sample", functools.partial(analyses.d19_sample, now=LATER))
    return registry_cli.main(["--root", str(tmp_path), "analysis", "d19-sample", "--meetings", M])


def read_sheet(path):
    import csv as _csv
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = _csv.DictReader(fh)
        return reader.fieldnames, list(reader)


def test_the_d19_draw_is_unchanged_and_the_sheet_holds_no_first_decision(tmp_path, monkeypatch):
    import random
    reg, ids = exported_and_screened(tmp_path)
    # The draw as protocol D19 states it, computed independently.
    expected = sorted(random.Random(19).sample(sorted(ids[30:]), 10) if len(ids[30:]) > 25 else ids[30:]) \
        + sorted(random.Random(19).sample(sorted(ids[:30]), 25))
    strata = analyses.d19_sample(reg, [M], now=LATER)
    assert sorted(strata["eligible"] + strata["excluded"]) == sorted(expected)
    assert run_d19_sample(tmp_path, monkeypatch) == 0
    header, rows = read_sheet(tmp_path / "work" / "d19" / "d19_recheck.csv")
    assert [r["candidate_id"] for r in rows] == sorted(strata["eligible"] + strata["excluded"])
    assert header == registry_cli.SCREENING_COLUMNS + ["reason"]
    for r in rows:
        assert all(r[c] == "" for c in ("doc_type", "exclusion_code", "duplicate_of", "link", "note", "reason"))
        assert r["text_file"].startswith("texts/")
        assert (tmp_path / "work" / "d19" / r["text_file"]).exists()
    # Every other column is the export's, unchanged: what the coder saw then.
    _, export = read_sheet(tmp_path / "work" / f"{M}.csv")
    shown = {r["candidate_id"]: r for r in export}
    for r in rows:
        assert all(r[c] == shown[r["candidate_id"]][c] for c in header
                   if c not in ("text_file", "reason", "doc_type", "exclusion_code", "duplicate_of", "link", "note"))
    # No column of the sheet holds a first decision.
    first = Registry.load(tmp_path).first_decisions()
    values = {v for r in rows for v in r.values() if v}
    assert not values & {d.get("exclusion_code") for d in first.values()} - {None}
    assert not values & {d.get("doc_type") for d in first.values()} - {None}
    # Context: the export and its texts, the text paths pointing to the copies.
    _, context = read_sheet(tmp_path / "work" / "d19" / "context" / f"{M}.csv")
    assert len(context) == len(export) and all(r["text_file"].startswith("../context_texts/") for r in context)
    assert all((tmp_path / "work" / "d19" / "context" / r["text_file"]).exists() for r in context)
    entry = Registry.load(tmp_path).log_entries()[-1]
    assert entry["action"] == "d19_sample" and entry["seed"] == 19 and len(entry["sheet_sha256"]) == 64
    with pytest.raises(SystemExit, match="written once"):
        run_d19_sample(tmp_path, monkeypatch)


def test_a_filled_export_is_refused_as_context(tmp_path, monkeypatch):
    reg, _ = exported_and_screened(tmp_path)
    path = tmp_path / "work" / f"{M}.csv"
    text = path.read_text(encoding="utf-8-sig").splitlines()
    head = text[0].split(",")
    first = text[1].split(",")
    first[head.index("exclusion_code")] = "E3"
    path.write_text("\n".join([text[0], ",".join(first)] + text[2:]) + "\n", encoding="utf-8-sig")
    with pytest.raises(SystemExit, match="holds decisions"):
        run_d19_sample(tmp_path, monkeypatch)
    assert not (tmp_path / "work" / "d19" / "d19_recheck.csv").exists()


def test_d19_agreement_reads_the_sheet_and_writes_the_disagreements(tmp_path, monkeypatch, capsys):
    import csv as _csv
    reg, ids = exported_and_screened(tmp_path)
    run_d19_sample(tmp_path, monkeypatch)
    path = tmp_path / "work" / "d19" / "d19_recheck.csv"
    header, rows = read_sheet(path)
    first = Registry.load(tmp_path).first_decisions()
    for r in rows:                                   # the re-check agrees ...
        f = first[r["candidate_id"]]
        r["doc_type"], r["exclusion_code"] = (f.get("doc_type") or ""), (f.get("exclusion_code") or "")
    flip_e = next(r for r in rows if r["exclusion_code"])        # ... except on two items
    flip_e.update(exclusion_code="", doc_type="news", reason="invented reason one")
    flip_t = next(r for r in rows if r["doc_type"] == "news" and r is not flip_e)
    flip_t.update(doc_type="preview", reason="invented reason two")

    def write(rows):
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            w = _csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    write(rows)
    capsys.readouterr()
    assert registry_cli.main(["--root", str(tmp_path), "analysis", "d19-agreement", "--meetings", M]) == 0
    out = capsys.readouterr().out
    assert "invented reason" not in out                              # not printed
    _, dis = read_sheet(tmp_path / "work" / "d19" / "d19_disagreements.csv")
    assert [(d["candidate_id"], d["kind"], d["first_decision"], d["second_decision"], d["second_reason"])
            for d in dis] == sorted([
        (flip_e["candidate_id"], "eligible_vs_excluded", "excluded: E3", "eligible: news", "invented reason one"),
        (flip_t["candidate_id"], "type", "eligible: news", "eligible: preview", "invented reason two")])
    rows[0].update(doc_type="news", exclusion_code="E3")                # both: an error
    write(rows)
    with pytest.raises(SystemExit, match="not both or neither"):
        registry_cli.main(["--root", str(tmp_path), "analysis", "d19-agreement", "--meetings", M])


# --- §5: applying an adopted rule (never run) ----------------------------------------------

RIC = r"^R:[A-Za-z0-9]{1,10}(?:_[a-z]{1,2})?\.[A-Z]{1,3}$"


def rule_registry(tmp_path, test_story_eligible: bool):
    """A test-meeting company story screened by hand, and three stories of
    2024-06-06 still unscreened: one the rule matches, one it does not, and
    one matching that is already decided by hand."""
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2024-04-12",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=10, tool_version="test")
    company = {"subject_codes": "B:123;R:EXMP.MI", "ric_codes": "R:EXMP.MI"}
    reg.import_candidates("Q0001", [
        {"story_id": "t1", "headline": "Invented test company story", **company,
         "published_at_utc": "2025-03-12T09:00:00Z"},
        {"story_id": "o1", "headline": "Invented company story", **company,
         "published_at_utc": "2024-04-15T09:00:00Z"},
        {"story_id": "o2", "headline": "Invented policy story", "subject_codes": "M:I",
         "published_at_utc": "2024-04-16T09:00:00Z"},
        {"story_id": "o3", "headline": "Invented company story decided", **company,
         "published_at_utc": "2024-04-17T09:00:00Z"}])
    t1 = reg.candidate("t1").candidate_id
    reg.apply_screening([{"candidate_id": t1, **({"doc_type": "news"} if test_story_eligible
                                                  else {"exclusion_code": "E3"})},
                         {"candidate_id": reg.candidate("o3").candidate_id, "doc_type": "news"}])
    return reg


def test_the_rule_is_refused_unless_adopted(tmp_path):
    from registry.store import RegistryError
    reg = rule_registry(tmp_path, test_story_eligible=True)     # the rule would lose t1
    with pytest.raises(RegistryError, match="not adopted"):
        reg.apply_rule10({"M:I"}, RIC, "1.0")
    assert reg.candidate("o1").status.value == "unscreened"


def test_an_adopted_rule_excludes_only_unscreened_matches_outside_the_test_meetings(tmp_path):
    import json
    reg = rule_registry(tmp_path, test_story_eligible=False)
    report = reg.apply_rule10({"M:I"}, RIC, "1.0")
    o1, o2, o3 = (reg.candidate(s) for s in ("o1", "o2", "o3"))
    assert (o1.exclusion_code.value, o1.note) == ("E3", "§5 metadata rule")
    assert o2.status.value == "unscreened"                       # has a policy code
    assert o3.status.value == "eligible"                         # a hand decision is never changed
    assert report["candidates"] == [o1.candidate_id] and report["protocol_version"] == "1.0"
    # Not a sheet decision: D19's pool never sees it.
    assert o1.candidate_id not in Registry.load(tmp_path).first_decisions()
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert entry["action"] == "apply_rule10" and entry["equity_ric"] == RIC


def test_rule10_preview_counts_without_reading_decisions(tmp_path):
    from registry.analyses import rule10_preview
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id="2025-04-17", method="app", query_text="ECB",
                  date_from="2025-03-06", date_to="2025-04-17", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=3, tool_version="test")
    t = datetime(2025, 3, 12, 10, tzinfo=timezone.utc)
    reg.import_candidates("Q0001", [
        {"story_id": "s1", "headline": "Invented", "urgency": 3, "published_at_utc": t,
         "subject_codes": "M:X", "ric_codes": "R:ABCD.DE"},                  # removed
        {"story_id": "s2", "headline": "Invented", "urgency": 3, "published_at_utc": t,
         "subject_codes": "M:X;E:A", "ric_codes": "R:ABCD.DE"},              # a policy code
        {"story_id": "s3", "headline": "Invented", "urgency": 3, "published_at_utc": t,
         "subject_codes": "M:X", "ric_codes": ".STOXX"}])                    # no equity RIC
    r = rule10_preview(reg, {"E:A"}, RIC)
    assert r["meetings"]["2025-04-17"] == {"candidates": 3, "removed": 1}
    assert r["total"] == {"candidates": 3, "removed": 1}


def _c11_registry(tmp_path):
    from test_registry import records
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-06",
                  date_to="2025-04-17", date_zone="Europe/Lisbon", run_at_utc="2025-11-01T10:00:00Z",
                  hits=12, tool_version="test")
    reg.import_candidates("Q0001", records(12))
    cid = {c.story_id: c.candidate_id for c in reg.candidates}
    row = lambda s, proposed=None, **kw: {"candidate_id": cid[s], "proposed_duplicate_of":
                                          cid[proposed] if proposed else "", **kw}
    return reg, cid, row


def test_c11_counts_by_the_screeners_link(tmp_path):
    """The screener's judgement decides, not the row's code: E3 or E5 with
    link same is an accepted link; different is a real rejection; blank is
    not judged; the share is different / (same + different)."""
    reg, cid, row = _c11_registry(tmp_path)
    reg.apply_screening([
        row("m00", "m01", exclusion_code="E3", link="same"), row("m01", doc_type="news"),
        row("m02", "m03", exclusion_code="E5", link="same"), row("m03", doc_type="news"),
        row("m04", "m05", doc_type="news", link="different"), row("m05", doc_type="news"),
        row("m06", "m07", exclusion_code="E3"), row("m07", exclusion_code="E3"),
        row("m08", "m09", exclusion_code="E6", duplicate_of=cid["m09"]), row("m09", doc_type="news"),
    ])
    r = analyses.c11_version_links(Registry.load(tmp_path))
    assert r["outcomes"] == {"confirmed": 1, "rejected": 4}
    assert r["rejected_split"] == {
        "link accepted, row excluded for another reason | proposed kept version eligible": 2,
        "real rejection | proposed kept version eligible": 1,
        "not judged | proposed kept version E3": 1}
    # the E6 with a blank link counts as same: 3 same, 1 different
    assert r["proposal_rows_by_link"] == {"different": 1, "not judged": 1, "same": 3}
    assert r["false_links"] == {"different": 1, "of": 4, "share": 0.25,
                                "v1.0 formula": {"rejected": 4, "of": 5, "share": 0.8}}


def test_a_later_link_judgement_fills_a_record_without_one(tmp_path):
    reg, cid, row = _c11_registry(tmp_path)
    reg.apply_screening([row("m00", "m01", exclusion_code="E5"), row("m01", doc_type="news")])
    reg.log_event("link_judgements", {"links": {cid["m00"]: "same"}})
    r = analyses.c11_version_links(Registry.load(tmp_path))
    assert r["rejected_split"] == {"link accepted, row excluded for another reason | proposed kept version eligible": 1}


def test_link_is_refused_without_a_proposal_or_with_another_value(tmp_path):
    from registry.store import RegistryError
    reg, cid, row = _c11_registry(tmp_path)
    with pytest.raises(RegistryError, match="only for a row with a version proposal"):
        reg.apply_screening([row("m00", doc_type="news", link="same")])
    with pytest.raises(RegistryError, match="link must be same, different or blank"):
        reg.apply_screening([row("m00", "m01", doc_type="news", link="maybe")])


def test_c11_reports_the_v1_0_formula_beside_the_new_share(tmp_path):
    reg, cid, row = _c11_registry(tmp_path)
    reg.apply_screening([
        row("m00", "m01", exclusion_code="E3", link="same"), row("m01", doc_type="news"),
        row("m02", "m03", doc_type="news", link="different"), row("m03", doc_type="news"),
        row("m04", "m05", exclusion_code="E6", duplicate_of=cid["m05"]), row("m05", doc_type="news"),
    ])
    f = analyses.c11_version_links(Registry.load(tmp_path))["false_links"]
    assert (f["different"], f["of"], f["share"]) == (1, 3, 0.3333)          # same 2, different 1
    assert f["v1.0 formula"] == {"rejected": 2, "of": 3, "share": 0.6667}  # 2 rejected of 1 + 0 + 2


def test_c11_counts_e6_after_ranking_as_missed_links(tmp_path):
    reg = build(tmp_path, 12, 0)
    ranked = sorted((c for c in reg.candidates if c.rank), key=lambda c: c.published_at_utc)
    early, late = ranked[0], ranked[-1]
    reg.exclude_after_read(early.candidate_id, "E6", duplicate_of=late.candidate_id,
                           note="version of a later row")
    reg.exclude_after_read(ranked[1].candidate_id, "E3", note="not about policy")   # not a link
    logged = [e for e in Registry.load(tmp_path).log_entries() if e["action"] == "exclude_after_read"]
    assert [(e["candidate_id"], e["duplicate_of"], e["note"]) for e in logged] == [
        (early.candidate_id, late.candidate_id, "version of a later row"),
        (ranked[1].candidate_id, None, "not about policy")]
    m = analyses.c11_version_links(Registry.load(tmp_path), [M])["missed_links"]
    assert m == {"e6_without_proposal": 0, "e6_after_ranking": 1, "total": 1}
    assert analyses.c11_version_links(Registry.load(tmp_path), ["2024-06-06"])["missed_links"]["total"] == 0
