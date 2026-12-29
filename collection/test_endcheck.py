"""Tests for the end-of-window check. Run: pytest -q"""

import csv
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import registry_cli
from build_meetings_windows import load_rows, write_csv
from registry.endcheck import Level, end_of_window_check
import json

from registry.schema import Status, document_id_for
from registry.store import DEFAULT_WINDOWS, Registry

M = "2025-04-17"          # not gold: main 7 Mar - 9 Apr, quiet 10-16 Apr 2025 (Frankfurt)
GOLD_M = "2024-10-17"     # gold: main 13 Sep - 9 Oct, quiet 10-16 Oct 2024
NOW = datetime(2025, 11, 3, 10, 0, tzinfo=timezone.utc)


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def query(reg, meeting=M, date_from="2025-03-06", date_to="2025-04-17", hits=60):
    return reg.add_query(target_meeting_id=meeting, method="app", query_text="ECB",
                         date_from=date_from, date_to=date_to, date_zone="Europe/Lisbon",
                         run_at_utc=NOW, hits=hits, tool_version="test").query_id


def stories(n, start, prefix, headline="story"):
    t0 = ts(start)
    return [{"story_id": f"{prefix}{i:02d}", "headline": f"{headline} {prefix}{i}",
             "published_at_utc": t0 + timedelta(hours=6 * i)} for i in range(n)]


def poll_body(root: Path, story_id: str) -> Path:
    """The poll stage's stored body of story_id (D12): the only place,
    besides corpus/raw/, that add-poll takes a poll from."""
    from registry.schema import document_id_for
    p = root / "corpus" / "poll_bodies" / f"{document_id_for(story_id)}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<p>" + "invented poll words " * 40 + "</p>", encoding="utf-8")
    return p


def text(tmp_path: Path, name: str) -> Path:
    p = tmp_path / "src" / f"{name}.txt"
    p.parent.mkdir(exist_ok=True)
    p.write_text("word " * 200, encoding="utf-8")
    return p


def fetch_bodies(reg, outcome="ok", only=None):
    """What the story stage does (D13): a body per candidate in corpus/raw/
    and a fetch log line, then register-texts."""
    raw = reg.root / "corpus" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    with (reg.root / "retrieval").joinpath("fetch_log.jsonl").open("a") as fh:
        for c in reg.candidates:
            if only is not None and c.story_id not in only:
                continue
            if outcome != "failed":
                (raw / f"{document_id_for(c.story_id)}.html").write_text("word " * 200)
            fh.write(json.dumps({"kind": "story", "time": "2025-11-02T10:00:00.000Z",
                                 "outcome": outcome, "story_id": c.story_id}) + "\n")
    reg.register_texts()


def collect(reg, tmp_path, meeting=M, qid=None, main=12, quiet=3,
            main_start="2025-03-10T09:00:00Z", quiet_start="2025-04-11T09:00:00Z",
            extra=(), types=None, poll=True, download=True, bodies=True, e4=()):
    """Run one meeting through the whole protocol."""
    qid = qid or query(reg, meeting)
    recs = stories(main, main_start, "m") + stories(quiet, quiet_start, "q") + list(extra)
    if poll:
        recs.append({"story_id": "poll1", "headline": "Reuters poll: ECB to cut again",
                     "published_at_utc": ts(main_start) + timedelta(days=2)})
    reg.import_candidates(qid, recs)
    if bodies:
        (reg.root / "retrieval").mkdir(exist_ok=True)
        fetch_bodies(reg, only={r["story_id"] for r in recs})
    types = types or {}
    reg.apply_screening([
        {"candidate_id": c.candidate_id, "exclusion_code": "E4"}
        if c.story_id == "poll1" or c.story_id in e4 else
        {"candidate_id": c.candidate_id, "doc_type": types.get(c.story_id, "news")}
        for c in reg.candidates if c.status is Status.unscreened])
    reg.rank_meeting(meeting)
    if download:
        for c in reg.to_download(meeting):
            reg.add_document(c.candidate_id)
    if poll:
        reg.add_poll(meeting, poll_body(tmp_path, "poll1"), NOW, "poll1", "Reuters poll: ECB to cut again",
                     ts(main_start) + timedelta(days=2), n_hike=0, n_hold=5, n_cut=40)
    return qid


def checks(report, level=None):
    return [(f.check, f.meeting_id) for f in report.findings if level is None or f.level is level]


@pytest.fixture
def reg(tmp_path) -> Registry:
    return Registry.init(tmp_path)


# --- a finished meeting passes ------------------------------------------------------

def test_finished_meeting_passes_with_no_findings(reg, tmp_path):
    collect(reg, tmp_path)
    report = end_of_window_check(reg, [M])
    assert report.ok, report.findings
    assert report.findings == []
    m = report.meetings[0]
    assert (m.main_eligible, m.main_selected, m.main_reserve) == (12, 10, 2)
    assert (m.quiet_eligible, m.quiet_selected, m.documents, m.to_download) == (3, 3, 15, 0)
    assert m.poll == "found" and m.codes["E4"] == 1


def test_empty_registry_lists_every_meeting_as_not_collected(reg):
    report = end_of_window_check(reg)
    assert not report.ok
    assert [c for c, _ in checks(report)] == ["W01"] * 34      # one finding per meeting
    md = report.to_markdown()
    assert "## Meetings not collected (D15)" in md and "2022-07-21" in md


def test_unknown_meeting_is_refused(reg):
    with pytest.raises(KeyError):
        end_of_window_check(reg, ["2025-04-18"])


# --- completeness ----------------------------------------------------------------------

def test_query_dates_must_cover_every_window_day(reg, tmp_path):
    qid = query(reg, date_from="2025-03-08")   # main window starts 2025-03-07
    collect(reg, tmp_path, qid=qid)
    report = end_of_window_check(reg, [M])
    [f] = [f for f in report.findings if f.check == "W02"]
    assert f.level is Level.ERROR and "not covered: 2025-03-07" in f.message


def test_exactly_the_window_days_are_enough(reg, tmp_path):
    # main_start to quiet_end, no margin day on either side.
    qid = query(reg, date_from="2025-03-07", date_to="2025-04-16")
    collect(reg, tmp_path, qid=qid)
    assert "W02" not in [c for c, _ in checks(end_of_window_check(reg, [M]))]


def test_split_queries_count_together(reg, tmp_path):
    query(reg, date_from="2025-03-06", date_to="2025-03-25")
    qid = query(reg, date_from="2025-03-26", date_to="2025-04-17")
    collect(reg, tmp_path, qid=qid)
    assert "W02" not in [c for c, _ in checks(end_of_window_check(reg, [M]))]


def test_unscreened_and_unranked_are_errors(reg):
    qid = query(reg)
    reg.import_candidates(qid, stories(4, "2025-03-10T09:00:00Z", "m"))
    assert ("W03", M) in checks(end_of_window_check(reg, [M]), Level.ERROR)
    reg.apply_screening([{"candidate_id": c.candidate_id, "doc_type": "news"} for c in reg.candidates])
    assert ("W04", M) in checks(end_of_window_check(reg, [M]), Level.ERROR)


def test_missing_downloads_are_listed(reg, tmp_path):
    collect(reg, tmp_path, download=False)
    report = end_of_window_check(reg, [M])
    [f] = [f for f in report.findings if f.check == "W06"]
    assert f.level is Level.ERROR and f.message.startswith("15 ranked stories not registered as documents")
    assert "and 5 more" in f.message


def test_thin_meeting_warns_and_thin_gold_meeting_is_an_error(reg, tmp_path):
    collect(reg, tmp_path, main=2, quiet=0, poll=False)
    reg.record_no_poll(M)
    qid = query(reg, GOLD_M, "2024-09-12", "2024-10-17")
    reg.import_candidates(qid, stories(1, "2024-09-20T09:00:00Z", "g"))
    reg.apply_screening([{"candidate_id": c.candidate_id, "doc_type": "news"}
                         for c in reg.candidates if c.status is Status.unscreened])
    reg.rank_meeting(GOLD_M)
    report = end_of_window_check(reg, [M, GOLD_M])
    assert ("W05", M) in checks(report, Level.WARN)
    assert ("W05", GOLD_M) in checks(report, Level.ERROR)
    assert ("W05", M) in checks(report, Level.INFO)            # no quiet-period stories


# --- files -----------------------------------------------------------------------------

def test_changed_missing_and_stray_files(reg, tmp_path):
    collect(reg, tmp_path)
    d1, d2 = reg.documents[0], reg.documents[1]
    (tmp_path / d1.raw_path).write_text("edited by hand", encoding="utf-8")
    (tmp_path / d2.raw_path).unlink()
    (tmp_path / "corpus" / "raw" / "doc_0000000000.html").write_text("stray", encoding="utf-8")
    report = end_of_window_check(reg, [M])
    errors = [f.message for f in report.of(Level.ERROR) if f.check == "W07"]
    assert any("hash differs" in m for m in errors) and any("missing" in m for m in errors)
    # A stray body has no meeting folder, so it is reported without a meeting,
    # even though only one meeting was checked.
    assert ("W08", None) in checks(report, Level.WARN)


# --- windows, recomputed independently ----------------------------------------------------

def test_edited_windows_file_is_caught_and_documents_rechecked(tmp_path):
    rows = load_rows(DEFAULT_WINDOWS)
    edited = [replace(r, quiet_start_utc="2025-04-10T22:00:00Z") if r.meeting_id == M else r
              for r in rows]                      # quiet period starts a day late
    wpath = tmp_path / "edited_windows.csv"
    write_csv(edited, wpath)
    with pytest.raises(ValueError, match="not Frankfurt midnight"):
        load_rows(wpath)                                 # loading refuses the edit,
    reg = Registry.init(tmp_path / "data")
    reg.windows = edited                                 # so put it in use directly
    qid = query(reg)
    # 10 April 11:00 Frankfurt is quiet-period day 1, but the edited file calls it main.
    reg.import_candidates(qid, [{"story_id": "x1", "headline": "ECB story",
                                 "published_at_utc": ts("2025-04-10T09:00:00Z")}])
    (reg.root / "retrieval").mkdir(exist_ok=True)
    fetch_bodies(reg)
    reg.apply_screening([{"candidate_id": "C00001", "doc_type": "news"}])
    reg.rank_meeting(M)
    reg.add_document("C00001")
    assert reg.documents[0].in_quiet_period is False
    report = end_of_window_check(reg, [M], windows_path=wpath)
    assert ("W00", None) in checks(report, Level.ERROR)
    [f] = [f for f in report.findings if f.check == "W09"]
    assert "falls in 2025-04-17 quiet" in f.message


# --- polls -------------------------------------------------------------------------------

def test_poll_row_required_and_quiet_poll_flagged(reg, tmp_path):
    collect(reg, tmp_path, poll=False)
    assert ("W10", M) in checks(end_of_window_check(reg, [M]), Level.ERROR)
    reg.add_poll(M, poll_body(tmp_path, "poll9"), NOW, "poll9", "Reuters poll", ts("2025-04-12T10:00:00Z"),
                 n_hike=0, n_hold=3, n_cut=40)
    report = end_of_window_check(reg, [M])
    assert ("W10", M) in checks(report, Level.INFO)           # published in the quiet period
    assert ("W10", M) in checks(report, Level.WARN)           # poll9 was never screened as E4
    assert report.meetings[0].poll == "found (quiet)"


def test_poll_in_corpus_is_an_error_and_poll_headline_a_warning(reg, tmp_path):
    poll_story = {"story_id": "p1", "headline": "ECB to cut rates again, Reuters poll finds",
                  "published_at_utc": ts("2025-03-20T09:00:00Z")}
    collect(reg, tmp_path, extra=[poll_story], poll=False)
    reg.add_poll(M, poll_body(tmp_path, "p1"), NOW, "p1", poll_story["headline"],
                 poll_story["published_at_utc"], n_hike=0, n_hold=4, n_cut=38)
    report = end_of_window_check(reg, [M])
    assert ("W11", M) in checks(report, Level.ERROR)
    assert ("W11", M) in checks(report, Level.WARN)


def w10_warnings(reg):
    return [f.message for f in end_of_window_check(reg, [M]).findings
            if f.check == "W10" and f.level is Level.WARN]


def poll_story(story_id, when):
    """A candidate with a poll headline."""
    return {"story_id": story_id, "headline": "Reuters poll: invented economists see a hold",
            "published_at_utc": ts(when)}


def test_the_recorded_poll_agrees_with_the_latest_poll_candidate(reg, tmp_path):
    collect(reg, tmp_path)                                    # poll1 is E4 and recorded
    assert w10_warnings(reg) == []


def test_a_later_poll_candidate_than_the_recorded_poll_is_flagged(reg, tmp_path):
    # poll2 comes after poll1 and before the decision; both are E4.
    collect(reg, tmp_path, extra=[poll_story("poll2", "2025-04-02T09:00:00Z")], e4={"poll2"})
    [w] = w10_warnings(reg)
    assert "the recorded poll is poll1" in w and "poll2" in w


def test_no_poll_with_a_poll_candidate_is_flagged(reg, tmp_path):
    collect(reg, tmp_path, poll=False, extra=[poll_story("poll3", "2025-03-20T09:00:00Z")],
            e4={"poll3"})
    reg.record_no_poll(M, note="none found")
    [w] = w10_warnings(reg)
    assert "recorded as no-poll" in w and "poll3" in w


# --- screening reviews -----------------------------------------------------------------------

def test_unmarked_versions_and_e8_are_warnings(reg, tmp_path):
    versions = [{"story_id": "v1", "headline": "ECB's Lane says inflation on track",
                 "published_at_utc": ts("2025-03-20T09:00:00Z")},
                {"story_id": "v2", "headline": "UPDATE 1-ECB's Lane says inflation on track",
                 "published_at_utc": ts("2025-03-20T11:00:00Z")}]
    qid = query(reg)
    reg.import_candidates(qid, versions + stories(3, "2025-03-10T09:00:00Z", "m")
                          + [{"story_id": "odd", "headline": "ECB odd item",
                              "published_at_utc": ts("2025-03-22T09:00:00Z")}])
    reg.apply_screening([
        {"candidate_id": c.candidate_id, "exclusion_code": "E8", "note": "transcript only"}
        if c.story_id == "odd" else {"candidate_id": c.candidate_id, "doc_type": "news"}
        for c in reg.candidates])
    reg.rank_meeting(M)
    report = end_of_window_check(reg, [M])
    warns = {f.check: f.message for f in report.of(Level.WARN)}
    assert "earlier version of" in warns["W12"]
    assert "transcript only" in warns["W13"]


def test_every_e9_is_listed_with_its_note(reg):
    qid = query(reg)
    reg.import_candidates(qid, stories(3, "2025-03-10T09:00:00Z", "m"))
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E9",
         "note": "withdrawn per ADVISORY nADV123"},
        # A body that is itself a withdrawal notice: no advisory ID exists.
        {"candidate_id": "C00002", "exclusion_code": "E9",
         "note": "body is a withdrawal notice"}])
    notes = [f.message for f in end_of_window_check(reg, [M]).of(Level.WARN) if f.check == "W13"]
    assert len(notes) == 2 and any("nADV123" in n for n in notes) \
        and any("withdrawal notice" in n for n in notes)
    assert sum("E9, withdrawn" in w for w in reg.warnings()) == 2   # and in validate


def test_query_with_mostly_e2_results_is_flagged(reg, tmp_path):
    qid = query(reg)
    decision_day = stories(10, "2025-04-17T06:00:00Z", "d")   # decision day: never collected
    for r in decision_day:
        r["published_at_utc"] = ts("2025-04-17T06:00:00Z") + timedelta(minutes=10 * int(r["story_id"][1:]))
    collect(reg, tmp_path, qid=qid, main=4, quiet=0, extra=decision_day)
    report = end_of_window_check(reg, [M])
    assert ("W14", M) in checks(report, Level.WARN)
    assert report.meetings[0].codes["E2"] == 10


def test_e2_by_the_first_publication_rule_does_not_flag_its_query(reg, tmp_path):
    # Published in the quiet period, first published in the main period: E2
    # (D6, no version in its period), but the query itself was right.
    qid = query(reg)
    # Nine stories, 6 hours apart: all within three days of the first publication.
    late = stories(9, "2025-04-10T09:00:00Z", "n")
    for r in late:
        r["first_published_at_utc"] = ts("2025-04-09T09:00:00Z")
    collect(reg, tmp_path, qid=qid, main=4, quiet=0, extra=late)
    report = end_of_window_check(reg, [M])
    assert report.meetings[0].codes["E2"] == 9
    assert ("W14", M) not in checks(report, Level.WARN)


# --- report and command line ------------------------------------------------------------------

def test_cli_writes_reports_and_sets_exit_code(reg, tmp_path, capsys):
    collect(reg, tmp_path)
    root = ["--root", str(tmp_path)]
    md, counts = tmp_path / "r.md", tmp_path / "c.csv"
    assert registry_cli.main(root + ["check-window", "--meeting", M, "--out", str(md),
                                     "--csv", str(counts)]) == 0
    assert "PASS: 0 errors" in capsys.readouterr().out
    assert md.read_text(encoding="utf-8").startswith("# End-of-window check")
    [row] = list(csv.DictReader(counts.open(encoding="utf-8")))
    assert (row["meeting_id"], row["main_selected"], row["code_E4"]) == (M, "10", "1")
    # All meetings: the other 33 are not collected, so the check fails.
    assert registry_cli.main(root + ["check-window"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("FAIL: 33 errors") and "report:" in out
    assert list((tmp_path / "reports").glob("end_of_window_*.md"))


def test_check_window_never_writes_the_registry(reg, tmp_path):
    collect(reg, tmp_path, download=False)
    before = {p.name: p.read_bytes() for p in (tmp_path / "registry").iterdir()}
    registry_cli.main(["--root", str(tmp_path), "check-window", "--out", str(tmp_path / "r.md")])
    after = {p.name: p.read_bytes() for p in (tmp_path / "registry").iterdir()}
    assert before == after
