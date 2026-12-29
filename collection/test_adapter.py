"""Tests for the headline-collection adapter and the first-publication rule
in the registry (§2, D6). Run: pytest -q

The data folder is built from invented rows: story codes, headlines and
codes are made up, and only the 2025-04-17 window is used.
"""

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from build_meetings_windows import load_rows
from registry.adapter import AdapterError, read_collection, window_days
from registry.schema import Code, Status
from registry.store import DEFAULT_WINDOWS, Registry, RegistryError

M = "2025-04-17"   # main 07.03-09.04, quiet 10.04-16.04; previous decision 06.03
WINDOWS = [w for w in load_rows(DEFAULT_WINDOWS) if w.meeting_id == M]
RUN = {"started_at": "2026-10-28T22:50:29.322853+00:00",
       "finished_at": "2026-10-28T23:03:43.795132+00:00",
       "library": "lseg-data", "library_version": "2.1.1",
       "headline_source": "content layer: news.headlines.Definition, raw NewsML stored",
       "query": "Topic:ECB AND Language:LEN AND Source:RTRS",
       "meetings": [[M, "2025-03-07", "2025-04-16"]]}
RETRIEVED = "2026-10-28T22:55:00.000001+00:00"


def utc(s: str) -> pd.Timestamp:
    return pd.Timestamp(s.replace("Z", "+00:00"))


def row(story, day, version, first=None, **kw):
    base, _, v = story.rpartition(":")
    return {"storyId": story, "story_base_id": base, "item_version": int(v),
            "headline": kw.pop("headline", f"Invented headline {story[-8:]}"),
            "first_created": utc(first or version), "version_created": utc(version),
            "urgency": kw.pop("urgency", 3), "subject_codes": "M:I;G:EZ",
            "ric_codes": kw.pop("ric_codes", ""), "info_source": kw.pop("info_source", "NS:RTRS;NS:RTRS"),
            "instance_of": "", "meeting_date": M, "window_day": day, "retrieved_at": RETRIEVED,
            **kw}


# Old format (one record per story) and new format (one record per version).
S1 = "urn:newsml:newsroom:20250310:nTEST00001:0"
S2A = "urn:newsml:reuters.com:20250409:nTEST00002:1"
S2B = "urn:newsml:reuters.com:20250409:nTEST00002:2"
S3 = "urn:newsml:newsroom:20250306:nTEST00003:0"
S4 = "urn:newsml:newsroom:20250409:nTEST00004:0"
S5 = "urn:newsml:newsroom:20250320:nTEST00005:0"

ROWS = [
    row(S1, "2025-03-10", "2025-03-10T09:00:00.120Z"),
    # The API can return one story ID twice, with slightly different times.
    row(S1, "2025-03-10", "2025-03-10T09:00:00.100Z"),
    # Two versions; the first in the main period, the second in the quiet one.
    row(S2A, "2025-04-09", "2025-04-09T20:00:00Z"),
    row(S2B, "2025-04-10", "2025-04-10T10:00:00Z", first="2025-04-09T20:00:00Z"),
    # First published on the previous decision day: E2.
    row(S3, "2025-03-07", "2025-03-07T07:00:00Z", first="2025-03-06T14:00:00Z"),
    # First published in the main period, its only record in the quiet one: E2.
    row(S4, "2025-04-10", "2025-04-10T09:00:00Z", first="2025-04-09T09:00:00Z"),
    # firstCreated twelve days before the record: not trusted, flagged for review.
    row(S5, "2025-03-20", "2025-03-20T12:00:00Z", first="2025-03-08T12:00:00Z"),
]


def build(root: Path, rows=ROWS, runs=(RUN,), language="en", raw_extra=(), log=()):
    (root / "retrieval").mkdir(parents=True)
    raw = root / "corpus" / "headlines_raw"
    raw.mkdir(parents=True)
    df = pd.DataFrame(rows)
    df.to_parquet(root / "retrieval" / "headlines_index.parquet")
    (root / "retrieval" / "headline_runs.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in runs))
    if log:
        (root / "retrieval" / "fetch_log.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in log))
    for day, g in df.groupby("window_day"):
        items = [{"storyId": s, "newsItem": {"contentMeta": {"language": [{"_tag": language}]}}}
                 for s in list(g["storyId"]) + list(raw_extra)]
        (raw / f"{M.replace('-', '')}__{day.replace('-', '')}.json").write_text(json.dumps(
            {"requests": [{"start": "x", "end": "y", "response": {"data": items}}]}))
    return root


@pytest.fixture
def imported(tmp_path):
    build(tmp_path)
    reg = Registry.init(tmp_path)
    c = read_collection(tmp_path, WINDOWS)
    report = reg.import_index(c.queries, c.records, c.inputs)
    return Registry.load(tmp_path), report, c


# --- query rows ---------------------------------------------------------------------

def test_one_query_row_per_window_day(imported):
    reg, report, c = imported
    days = [d.isoformat() for d in window_days(WINDOWS[0])]
    assert [q.date_from.isoformat() for q in reg.queries] == days
    assert all(q.date_from == q.date_to and q.date_zone == "Europe/Berlin" for q in reg.queries)
    assert report["hits"] == len(ROWS) == sum(q.hits for q in reg.queries)
    assert c.notes["query_rows"] == {"from_day_file": 5, "empty_day_run_start": 36}
    assert all("fetch_ecb_news.py version not recorded" in q.tool_version for q in reg.queries)


def test_days_with_results_take_the_file_time_and_empty_days_the_run_start(imported):
    reg = imported[0]
    by_day = {q.date_from.isoformat(): q for q in reg.queries}
    full, empty = by_day["2025-03-10"], by_day["2025-03-11"]
    assert (full.hits, full.note) == (2, None)
    assert full.run_at_utc == datetime(2026, 10, 28, 22, 55, tzinfo=timezone.utc)
    assert empty.hits == 0 and "empty day" in empty.note
    assert empty.run_at_utc == datetime(2026, 10, 28, 22, 50, 29, tzinfo=timezone.utc)


def test_a_logged_day_takes_its_time_from_the_fetch_log(tmp_path):
    run2 = {**RUN, "started_at": "2026-11-05T08:00:00.000Z", "finished_at": "2026-11-05T09:00:00.000Z",
            "script_sha256": "a" * 64}
    build(tmp_path, runs=(RUN, run2), log=[{"kind": "headline_day", "day": "2025-03-11",
                                            "time": "2026-11-05T08:10:00.123Z", "outcome": "empty",
                                            "rows": 0, "calls": 1}])
    q = {q["day"]: q for q in read_collection(tmp_path, WINDOWS).queries}["2025-03-11"]
    assert q["run_at_utc"] == datetime(2026, 11, 5, 8, 10, 0, 123000, tzinfo=timezone.utc)
    assert q["note"] is None and q["tool_version"].endswith("a" * 64)


# --- candidates and first publication (D6) -------------------------------------------

def test_one_candidate_per_story_id_with_the_earliest_record(imported):
    reg = imported[0]
    assert len(reg.candidates) == 6
    s1 = reg.candidate(S1)
    assert s1.published_at_utc == datetime(2025, 3, 10, 9, 0, tzinfo=timezone.utc)
    assert (s1.urgency, s1.subject_codes, s1.ric_codes, s1.chain_id, s1.version_label) == \
        (3, "M:I;G:EZ", None, S1.rpartition(":")[0], "0")


def test_versions_follow_the_first_version_of_their_story(imported):
    reg = imported[0]
    a, b = reg.candidate(S2A), reg.candidate(S2B)
    assert a.first_published_at_utc == b.first_published_at_utc
    assert (a.period.value, b.period.value) == ("main", "main")   # b itself is in the quiet period


def test_both_e2_reasons(imported):
    reg, report, _ = imported
    s3, s4 = reg.candidate(S3), reg.candidate(S4)
    assert (s3.exclusion_code, s4.exclusion_code) == (Code.E2, Code.E2)
    assert "e2_outside_windows" in s3.first_publication_flags
    assert "e2_no_version_in_period" in s4.first_publication_flags
    assert report["e2"] == 2


def test_a_firstcreated_far_before_is_flagged_and_listed_for_review(imported):
    reg = imported[0]
    s5 = reg.candidate(S5)
    assert s5.first_published_at_utc == s5.published_at_utc
    assert "first_far_before_version" in s5.first_publication_flags
    assert any(S5 not in w and s5.candidate_id in w and "review" in w for w in reg.warnings())


def test_check_refuses_an_e2_with_a_version_in_its_period(imported):
    reg = imported[0]
    s4 = reg.candidate(S4)
    # Pretend the only record was published in the main period after all.
    reg._replace_candidate(s4.changed(published_at_utc="2025-04-09T10:00:00Z"))
    assert any("E2, but" in e for e in reg.check())


def test_an_e6_link_joins_two_stories(imported):
    reg = imported[0]
    s1, s5 = reg.candidate(S1), reg.candidate(S5)
    # D6 keeps the latest version: S5 is kept, S1 is E6 of it.
    reg.apply_screening([{"candidate_id": s5.candidate_id, "doc_type": "news"},
                         {"candidate_id": s1.candidate_id, "exclusion_code": "E6",
                          "duplicate_of": s5.candidate_id}])
    first = reg._story_first()
    assert first[s5.candidate_id] == first[s1.candidate_id] == s1.first_published_at_utc
    assert s1.first_published_at_utc < s5.first_published_at_utc


def test_the_import_logs_its_inputs(imported, tmp_path):
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    inputs = entry["inputs"]
    assert entry["action"] == "import_index" and inputs["raw_response_files_read"] == 5
    assert len(inputs["headlines_index_sha256"]) == len(inputs["headline_runs_sha256"]) == 64
    assert inputs["fetch_log_sha256"] is None            # no fetch log in this folder
    assert inputs["git_commit"] and inputs["registry_code_uncommitted"] in (True, False)


def test_ids_follow_a_fixed_order(imported, tmp_path):
    reg = imported[0]
    # Queries by meeting, then day; candidates by first query day, then story ID.
    assert [q.query_id for q in reg.queries] == [f"Q{i:04d}" for i in range(1, 42)]
    order = [c.story_id for c in sorted(reg.candidates, key=lambda c: c.candidate_id)]
    assert order == [S3, S1, S5, S2A, S4, S2B]   # S4 and S2B share a day
    # A second import of the same inputs gives the same IDs.
    other = tmp_path / "again"
    build(other)
    reg2 = Registry.init(other)
    c = read_collection(other, WINDOWS)
    reg2.import_index(c.queries, c.records)
    assert [(x.candidate_id, x.story_id) for x in reg2.candidates] == \
        [(x.candidate_id, x.story_id) for x in reg.candidates]


def test_a_rejected_test_1_proposal_moves_nothing(tmp_path):
    # Two versions of one base ID in the main period, the second with a later
    # first publication of its own. The coder rejects the link (D6); neither
    # row changes its meeting, period or first publication.
    a = "urn:newsml:reuters.com:20250312:nTEST00007:1"
    b = "urn:newsml:reuters.com:20250312:nTEST00007:2"
    build(tmp_path, rows=[row(a, "2025-03-12", "2025-03-12T09:00:00Z"),
                          row(b, "2025-03-14", "2025-03-14T09:00:00Z")])
    reg = Registry.init(tmp_path)
    c = read_collection(tmp_path, WINDOWS)
    reg.import_index(c.queries, c.records)
    before = {x.story_id: (x.meeting_id, x.period, x.first_published_at_utc) for x in reg.candidates}
    reg.apply_screening([{"candidate_id": reg.candidate(s).candidate_id, "doc_type": "news",
                          "note": "not a version of the other (test 1 rejected)"} for s in (a, b)])
    after = {x.story_id: (x.meeting_id, x.period, x.first_published_at_utc) for x in reg.candidates}
    assert before == after
    assert before[b][2] == before[a][2]          # b keeps its chain's first publication


def test_a_kept_record_published_after_its_chains_period_is_refused(imported):
    # S2B was published in the quiet period, but its chain began in the main
    # period, so it belongs there (D6). Rejecting the version link and keeping
    # it as its own story would keep a text published after its period ended.
    reg = imported[0]
    with pytest.raises(RegistryError, match="after its period ends"):
        reg.apply_screening([{"candidate_id": reg.candidate(S2B).candidate_id, "doc_type": "news"}])


def test_the_collection_is_imported_only_once(imported, tmp_path):
    reg, _, c = imported
    with pytest.raises(RegistryError, match="already imported"):
        reg.import_index(c.queries, c.records)


# --- checks that stop the import -------------------------------------------------

@pytest.mark.parametrize("change, message", [
    (dict(rows=ROWS[:-1] + [row(S5, "2025-03-20", "2025-03-20T12:00:00Z", info_source="NS:OTHER")]),
     "lacks NS:RTRS"),
    (dict(language="de"), "language"),
    (dict(raw_extra=["urn:newsml:newsroom:20250310:nTEST09999:0"]), "different story IDs"),
    (dict(runs=()), "no run that queried it"),
    (dict(log=[{"kind": "headline_day", "day": "2025-03-11", "time": "2026-11-05T08:10:00.000Z",
                "outcome": "failed", "rows": None, "calls": 1, "error": "timeout"}]),
     "last request failed"),
])
def test_import_stops(tmp_path, change, message):
    build(tmp_path, **change)
    with pytest.raises(AdapterError, match=message):
        read_collection(tmp_path, WINDOWS)


def test_a_row_outside_its_meetings_window_stops_the_import(tmp_path):
    build(tmp_path, rows=ROWS + [row("urn:newsml:newsroom:20250420:nTEST00006:0",
                                     "2025-04-20", "2025-04-20T09:00:00Z")])
    with pytest.raises(AdapterError, match="not in the window"):
        read_collection(tmp_path, WINDOWS)


# --- the sheet import uses the same rule ---------------------------------------------

def test_import_candidates_applies_the_rule(tmp_path):
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-03T10:00:00Z", hits=3, tool_version="test")
    reg.import_candidates("Q0001", [
        # firstCreated after the record: corrected to versionCreated, with a flag.
        {"story_id": "x1", "headline": "h", "chain_id": "b1",
         "published_at_utc": "2025-03-10T09:00:00Z", "first_published_at_utc": "2025-03-10T10:00:00Z"},
    ])
    x1 = reg.candidate("x1")
    assert x1.first_published_at_utc == x1.published_at_utc
    assert "first_after_version" in x1.first_publication_flags
    with pytest.raises(RegistryError, match="chain_id b1"):
        reg.import_candidates("Q0001", [{"story_id": "x2", "headline": "h", "chain_id": "b1",
                                         "published_at_utc": "2025-03-11T09:00:00Z"}])
    assert reg.candidate("x1").status is Status.unscreened
