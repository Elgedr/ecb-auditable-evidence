"""Tests for D12's second route, the poll stories in the candidate list.
Run: pytest -q

Every headline and body is invented.
"""

import csv
import json
from datetime import datetime, timezone

import pytest

import registry_cli
from registry import polls
from registry.schema import document_id_for
from registry.store import Registry, RegistryError

M = "2025-04-17"          # main 7 Mar - 9 Apr, quiet 10-16 Apr 2025
OTHER = "2025-06-05"


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@pytest.fixture
def reg(tmp_path):
    reg = Registry.init(tmp_path)
    for meeting, d0, d1 in ((M, "2025-03-06", "2025-04-17"), (OTHER, "2025-04-17", "2025-06-05")):
        reg.add_query(target_meeting_id=meeting, method="app", query_text="ECB",
                      date_from=d0, date_to=d1, date_zone="Europe/Berlin",
                      run_at_utc="2025-11-01T10:00:00Z", hits=5, tool_version="test")
    reg.import_candidates("Q0001", [
        {"story_id": "p1", "headline": "ECB to cut again - Reuters poll", "urgency": 3,
         "published_at_utc": ts("2025-03-12T10:00:00Z")},
        {"story_id": "p2", "headline": "Invented: ECB to cut in April, Reuters poll finds",
         "urgency": 3, "published_at_utc": ts("2025-04-11T10:00:00Z")},        # quiet period
        {"story_id": "a1", "headline": "REUTERS POLL - INVENTED ALERT", "urgency": 1,
         "published_at_utc": ts("2025-04-12T10:00:00Z")},                      # an alert
        {"story_id": "n1", "headline": "Invented story on the ECB", "urgency": 3,
         "published_at_utc": ts("2025-04-13T10:00:00Z")}])
    reg.import_candidates("Q0002", [
        {"story_id": "p3", "headline": "Invented poll of economists on ECB rates", "urgency": 3,
         "published_at_utc": ts("2025-05-20T10:00:00Z")}])
    raw = tmp_path / "corpus" / "raw"
    raw.mkdir(parents=True)
    for s in ("p1", "p2", "p3"):
        (raw / f"{document_id_for(s)}.html").write_text(f"<p>Invented poll text {s}.</p>")
    return reg


def hits(root, picks):
    path = root / "retrieval" / "poll_hits.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["meeting_id", "story_id", "headline", "version_created", "urgency",
                    "default_pick", "chosen_this_run", "search_file"])
        for meeting, story in picks:
            w.writerow([meeting, story, "Invented", "2025-04-01T00:00:00Z", 3, "yes", "yes", "f.json"])


def test_the_latest_poll_story_is_marked_and_set_beside_the_topic_pick(reg):
    hits(reg.root, [(M, "p2")])
    rows, meetings = polls.list_candidates(reg)
    by_meeting = {m["meeting_id"]: m for m in meetings}
    assert [(r["story_id"], r["period"], r["latest"], r["topic_pick"]) for r in rows
            if r["meeting_id"] == M] == [("p1", "main", "", ""), ("p2", "quiet", "yes", "yes")]
    assert all(r["body_stored"] == "yes" for r in rows)
    assert (by_meeting[M]["route"], by_meeting[M]["agree"], by_meeting[M]["list_count"]) == \
        ("both", "yes", 2)                                  # the alert and n1 are left out
    assert (by_meeting[OTHER]["route"], by_meeting[OTHER]["list_latest"]) == ("list only", "p3")
    assert by_meeting["2024-06-06"]["route"] == "neither"


def test_a_different_topic_pick_is_reported(reg):
    hits(reg.root, [(M, "elsewhere")])
    _, meetings = polls.list_candidates(reg)
    m = next(m for m in meetings if m["meeting_id"] == M)
    assert (m["agree"], m["topic_pick_in_list"]) == ("no", "no")


def test_the_command_writes_to_the_data_folder_only(reg, capsys):
    root = ["--root", str(reg.root)]
    out = reg.root / "work" / "polls"
    assert registry_cli.main(root + ["poll-candidates", "--out", str(out)]) == 0
    assert (out / "poll_candidates.csv").exists() and (out / "poll_routes.csv").exists()
    assert "Reuters poll" not in capsys.readouterr().out          # IDs only on the terminal
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(root + ["poll-candidates", "--out", str(registry_cli.REPO / "never")])


def test_a_candidate_body_is_recorded_with_its_fetch_log_time(reg, capsys):
    log = reg.root / "retrieval" / "fetch_log.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.write_text("".join(json.dumps(l) + "\n" for l in (
        {"kind": "story", "story_id": "p2", "outcome": "failed", "time": "2026-11-01T09:00:00.000Z"},
        {"kind": "story", "story_id": "p2", "outcome": "ok", "time": "2026-11-01T09:00:05.000Z"})))
    raw = reg.root / "corpus" / "raw"
    root = ["--root", str(reg.root)]
    args = ["add-poll", "--meeting", M, "--story", "p2", "--headline", "Invented poll",
            "--published", "2025-04-11T10:00:00Z", "--hike", "0", "--hold", "5", "--cut", "30"]
    # Another story's body is refused.
    assert registry_cli.main(root + args + ["--file", str(raw / f"{document_id_for('p1')}.html")]) == 1
    assert "not the stored body of p2" in capsys.readouterr().err
    assert registry_cli.main(root + args + ["--file", str(raw / f"{document_id_for('p2')}.html")]) == 0
    p = Registry.load(reg.root).polls[0]
    assert p.retrieved_at_utc == datetime(2026, 11, 1, 9, 0, 5, tzinfo=timezone.utc)
    assert p.in_quiet_period
    assert (reg.root / p.raw_path).read_text() == "<p>Invented poll text p2.</p>"


def test_a_candidate_body_without_an_ok_request_is_refused(reg):
    raw = reg.root / "corpus" / "raw"
    with pytest.raises(RegistryError, match="no successful story request"):
        reg.add_poll(M, raw / f"{document_id_for('p1')}.html", None, "p1", "Invented poll",
                     ts("2025-03-12T10:00:00Z"), 0, 5, 30)


def test_a_relative_corpus_path_is_read_from_the_data_folder(reg, tmp_path_factory, monkeypatch, capsys):
    log = reg.root / "retrieval" / "fetch_log.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"kind": "story", "story_id": "p2", "outcome": "ok",
                               "time": "2026-11-01T09:00:05.000Z"}) + "\n")
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    monkeypatch.chdir(elsewhere)                    # not the data folder
    root = ["--root", str(reg.root)]
    args = ["add-poll", "--meeting", M, "--story", "p2", "--headline", "Invented poll",
            "--published", "2025-04-11T10:00:00Z", "--hike", "0", "--hold", "5", "--cut", "30"]
    # A file outside the data folder is refused, even with its retrieval time.
    outside = elsewhere / "poll.html"
    outside.write_text("<p>Invented poll text.</p>")
    assert registry_cli.main(root + args + ["--file", str(outside)]) == 1
    assert "outside the data folder" in capsys.readouterr().err
    assert not Registry.load(reg.root).polls
    # corpus/raw/... is found in the data folder, wherever the command runs.
    rel = f"corpus/raw/{document_id_for('p2')}.html"
    assert registry_cli.main(root + args + ["--file", rel]) == 0
    p = Registry.load(reg.root).polls[0]
    assert p.retrieved_at_utc == datetime(2026, 11, 1, 9, 0, 5, tzinfo=timezone.utc)


def test_views_keep_tables_and_put_the_latest_first(reg):
    hits(reg.root, [(M, "p2")])
    (reg.root / "corpus" / "raw" / f"{document_id_for('p2')}.html").write_text(
        "<div><p>Invented poll text.</p><table><tr><th>Outcome</th><th>Votes</th></tr>"
        "<tr><td>Cut</td><td>30</td></tr></table><pre>Hold      5\nHike      0</pre></div>")
    out = reg.root / "work" / "polls"
    rows, _ = polls.list_candidates(reg)
    assert polls.write_views(reg.root, out, rows) == 3
    first = (out / "views" / f"{M}_01_{document_id_for('p2')}.txt").read_text()
    assert "[latest, topic route's pick]" in first
    assert "Cut | 30" in first and "Hold      5\nHike      0" in first
    assert f"--file corpus/raw/{document_id_for('p2')}.html" in first
    assert (out / "views" / f"{M}_02_{document_id_for('p1')}.txt").exists()


def test_a_body_without_text_is_refused_as_the_poll(reg, capsys):
    """The topic route's stored bodies are data files without text (D12)."""
    from registry.schema import document_id_for as did
    empty = '<div class="tr-npp-body"><p><a href="https://example.net/x.xls"></a></p></div>'
    (reg.root / "corpus" / "raw" / f"{did('p1')}.html").write_text(empty)
    log = reg.root / "retrieval" / "fetch_log.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"kind": "story", "story_id": "p1", "outcome": "ok",
                               "time": "2026-11-01T09:00:05.000Z"}) + "\n")
    args = ["--root", str(reg.root), "add-poll", "--meeting", M, "--story", "p1",
            "--headline", "Invented poll results (XLS)", "--published", "2025-03-12T10:00:00Z",
            "--hike", "0", "--hold", "5", "--cut", "30", "--file", f"corpus/raw/{did('p1')}.html"]
    assert registry_cli.main(args) == 1
    assert "has no text" in capsys.readouterr().err
    assert not Registry.load(reg.root).polls
    assert not (reg.root / "corpus" / "polls" / f"{M}.html").exists()


def test_only_the_storys_own_stored_body_is_accepted(reg, tmp_path, capsys):
    """D12: corpus/raw/ or corpus/poll_bodies/ of that story; nothing else."""
    from registry.schema import document_id_for as did
    other = reg.root / "work" / "poll.html"
    other.parent.mkdir(parents=True)
    other.write_text("<p>" + "invented poll words " * 40 + "</p>")
    args = ["--root", str(reg.root), "add-poll", "--meeting", M, "--story", "p2",
            "--headline", "Invented poll", "--published", "2025-04-11T10:00:00Z",
            "--hike", "0", "--hold", "5", "--cut", "30"]
    assert registry_cli.main(args + ["--file", str(other)]) == 1
    assert "is not the stored body of p2" in capsys.readouterr().err
    # The poll stage's body of that story is accepted, with its time from the fetch log.
    pb = reg.root / "corpus" / "poll_bodies" / f"{did('p2')}.html"
    pb.parent.mkdir(parents=True)
    pb.write_text("<p>" + "invented poll words " * 40 + "</p>")
    log = reg.root / "retrieval" / "fetch_log.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"kind": "poll", "stage": "body", "story_id": "p2", "outcome": "ok",
                               "time": "2026-11-03T20:01:00.000Z"}) + "\n")
    assert registry_cli.main(args) == 0
    assert Registry.load(reg.root).polls[0].retrieved_at_utc == datetime(2026, 11, 3, 20, 1,
                                                                          tzinfo=timezone.utc)
