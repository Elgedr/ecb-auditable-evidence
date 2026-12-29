"""Tests for the text stage of fetch_ecb_news.py (D10), with a fake
LSEG library: no request leaves this machine. Run: pytest -q

Story codes and bodies are invented.
"""

import json
import re
from pathlib import Path

import pandas as pd
import pytest

import fetch_ecb_news as fen

MEETINGS = Path(__file__).resolve().parent.parent / "collection" / "meetings_windows.csv"

# D15 as written in the protocol.
PROTOCOL_ORDER_TAIL = [
    "2024-01-25", "2022-12-15", "2022-07-21", "2025-12-18", "2026-07-23", "2025-03-06",
    "2025-01-30", "2023-12-14", "2023-06-15", "2026-03-19", "2024-12-12", "2023-02-02",
    "2023-05-04", "2023-10-26", "2026-02-05", "2022-09-08", "2025-10-30", "2024-04-11",
    "2025-06-05", "2025-09-11", "2025-07-24", "2023-07-27",
]


COMMITTED = {"script_sha256": "a" * 64, "git_commit": "b" * 40, "script_uncommitted": False}


def sid(n: int) -> str:
    return f"urn:newsml:reuters.com:20250401:nTEST{n:04d}:1"


class FakeNews:
    """get_story answers from a script: a body, or an exception to raise."""

    def __init__(self, answers: dict):
        self.answers = {k: list(v) for k, v in answers.items()}
        self.calls: list[str] = []

    def get_story(self, story_id):
        self.calls.append(story_id)
        answer = self.answers[story_id].pop(0) if len(self.answers[story_id]) > 1 \
            else self.answers[story_id][0]
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeLib:
    def __init__(self, answers):
        self.news = FakeNews(answers)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """A data folder whose index has four stories in 2025-04-17 and one in
    2024-06-06, and a Config without waits."""
    cfg = fen.Config(data_root=tmp_path, min_interval_seconds=0, backoff_seconds=0)
    rows = [(sid(n), "2025-04-17") for n in (1, 2, 3, 4)] + [(sid(9), "2024-06-06")]
    cfg.retrieval_dir.mkdir(parents=True)
    pd.DataFrame(rows, columns=["storyId", "meeting_date"]).to_parquet(cfg.index_path)
    monkeypatch.setattr(fen, "load_library", lambda: (None, "fake", "0"))
    monkeypatch.setattr(fen, "close_session", lambda lib: None)
    # As if the script were committed; the guard has its own tests below.
    monkeypatch.setattr(fen, "script_version", lambda: COMMITTED)

    def run(answers, **kw):
        lib = FakeLib(answers)
        monkeypatch.setattr(fen, "open_session", lambda: lib)
        fen.fetch_stories(cfg, MEETINGS, **kw)
        return lib.news.calls
    return cfg, run


def log_lines(cfg):
    return [json.loads(l) for l in cfg.fetch_log_path.read_text().splitlines()]


def raw(cfg, n):
    return cfg.raw_dir / f"{fen.document_id_for(sid(n))}.html"


def test_collection_order_is_d15():
    order = fen.collection_order(fen.load_meetings(MEETINGS, fen.Config()))
    assert order[:2] == ["2025-04-17", "2024-06-06"]
    assert order[2:10] == ["2022-10-27", "2023-09-14", "2024-03-07", "2024-07-18",
                           "2024-09-12", "2024-10-17", "2026-04-30", "2026-09-10"]
    assert order[10:12] == ["2023-03-16", "2026-06-11"]
    assert order[12:] == PROTOCOL_ORDER_TAIL


def test_document_id_matches_the_registry():
    from registry.schema import document_id_for
    for story_id in (sid(1), "urn:newsml:newsroom:20220610:nTEST0002:0"):
        assert fen.document_id_for(story_id) == document_id_for(story_id)


def test_bodies_are_stored_as_returned_and_every_attempt_is_logged(setup):
    cfg, run = setup
    boom = RuntimeError("connection reset")
    calls = run({
        sid(1): ["<p>Invented body one.</p>"],
        sid(2): [""],                                       # empty
        sid(3): [boom, "<p>Invented body thrée.</p>"],       # one retry
        sid(4): [boom],                                     # fails in both passes
        sid(9): ["<p>Invented body nine.</p>"],
    })
    # D15 order: 2025-04-17 before 2024-06-06; story 4 again in the second pass.
    assert calls[:3] == [sid(1), sid(2), sid(3)]
    assert calls[-1] == sid(4) and sid(9) in calls

    assert raw(cfg, 1).read_bytes() == "<p>Invented body one.</p>".encode()
    assert raw(cfg, 3).read_text(encoding="utf-8") == "<p>Invented body thrée.</p>"
    assert raw(cfg, 2).read_bytes() == b""
    assert not raw(cfg, 4).exists()
    assert not list(cfg.raw_dir.glob(".*.part"))

    lines = log_lines(cfg)
    by_story = {}
    for line in lines:
        assert line["kind"] == "story" and line["time"]
        by_story.setdefault(line["story_id"], []).append(line)
    assert [l["outcome"] for l in by_story[sid(2)]] == ["empty"]
    assert [(l["outcome"], l["attempt"]) for l in by_story[sid(3)]] == [("failed", 1), ("ok", 2)]
    assert by_story[sid(3)][0]["error"] == "connection reset"
    assert by_story[sid(3)][1]["bytes"] == len("<p>Invented body thrée.</p>".encode())
    assert [l["outcome"] for l in by_story[sid(4)]] == ["failed"] * 6   # 3 attempts x 2 passes

    record = json.loads(cfg.story_runs_path.read_text().splitlines()[-1])
    assert record["completed"] and len(record["script_sha256"]) == 64
    assert record["outcomes"] == {"ok": 3, "empty": 1, "failed": 1, "not_found": 0}
    assert record["still_failed"] == [sid(4)]


def test_a_later_run_requests_only_what_is_not_done(setup):
    cfg, run = setup
    run({sid(1): ["<p>One.</p>"], sid(2): [""], sid(3): ["<p>Three.</p>"],
         sid(4): [RuntimeError("timeout")], sid(9): ["<p>Nine.</p>"]})
    calls = run({sid(4): ["<p>Four.</p>"]})
    assert calls == [sid(4)]
    assert raw(cfg, 4).read_text() == "<p>Four.</p>"


def test_only_and_limit(setup):
    cfg, run = setup
    calls = run({sid(9): ["<p>Nine.</p>"]}, only=["2024-06-06"])
    assert calls == [sid(9)]
    calls = run({sid(n): ["<p>X.</p>"] for n in (1, 2, 3, 4)}, limit=2)
    assert calls == [sid(1), sid(2)]
    with pytest.raises(SystemExit):
        run({}, only=["2025-04-18"])


def test_a_changed_body_keeps_the_first(setup):
    cfg, run = setup
    # A body stored by a run stopped before its log line was written.
    cfg.raw_dir.mkdir(parents=True)
    raw(cfg, 1).write_text("<p>First version.</p>", encoding="utf-8")
    run({sid(1): ["<p>Second version.</p>"]}, only=["2025-04-17"], limit=1)
    assert raw(cfg, 1).read_text() == "<p>First version.</p>"
    line = log_lines(cfg)[-1]
    assert line["kept_first"] and line["outcome"] == "ok"
    assert line["stored_sha256"] != line["sha256"]


@pytest.mark.parametrize("uncommitted", [True, None])   # changed, or git cannot tell
def test_an_uncommitted_script_is_refused(setup, monkeypatch, uncommitted):
    cfg, run = setup
    monkeypatch.setattr(fen, "script_version",
                        lambda: {**COMMITTED, "script_uncommitted": uncommitted})
    with pytest.raises(SystemExit, match="--allow-uncommitted"):
        run({sid(1): ["<p>One.</p>"]})
    assert not cfg.fetch_log_path.exists() and not cfg.story_runs_path.exists()


def test_the_override_is_recorded(setup, monkeypatch):
    cfg, run = setup
    monkeypatch.setattr(fen, "script_version",
                        lambda: {**COMMITTED, "script_uncommitted": True})
    assert run({sid(1): ["<p>One.</p>"]}, limit=1, allow_uncommitted=True) == [sid(1)]
    record = json.loads(cfg.story_runs_path.read_text().splitlines()[-1])
    assert record["uncommitted_override"] and record["script_uncommitted"]


def test_a_committed_run_records_no_override(setup):
    cfg, run = setup
    run({sid(1): ["<p>One.</p>"]}, limit=1, allow_uncommitted=True)
    record = json.loads(cfg.story_runs_path.read_text().splitlines()[-1])
    assert record["uncommitted_override"] is False


def test_script_version_reads_this_repository():
    v = fen.script_version()
    assert len(v["script_sha256"]) == 64
    assert v["git_commit"] and v["script_uncommitted"] in (True, False)


UTC_MS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")


def test_utc_now_format():
    assert UTC_MS.match(fen.utc_now())


def test_every_written_time_is_utc_with_z(setup, monkeypatch, tmp_path):
    cfg, run = setup
    # Story stage: fetch log and run record.
    run({sid(1): ["<p>One.</p>"], sid(2): [RuntimeError("timeout")]}, limit=2)

    # Headline stage, for the latest meeting (48 days), one day with one item.
    item = {"storyId": "urn:newsml:reuters.com:20260801:nTEST0005:1",
            "newsItem": {"_version": 1, "itemMeta": {
                "title": [{"$": "Invented headline"}],
                "firstCreated": {"$": "2026-08-01T09:00:00.000Z"},
                "versionCreated": {"$": "2026-08-01T09:00:00.000Z"}}}}

    class Response:
        def __init__(self, raw):
            self.data = type("Data", (), {"raw": raw})()

    class News:
        class headlines:
            class Definition:
                def __init__(self, query, date_from, date_to, count):
                    self.date_from = date_from

                def get_data(self):
                    hit = self.date_from.startswith("2026-07-31T22")   # 1 Aug, Frankfurt
                    return Response({"data": [item] if hit else []})

    monkeypatch.setattr(fen, "open_session", lambda: None)
    monkeypatch.setattr(fen, "news_content_module", lambda: News)
    fen.fetch_headlines(cfg, MEETINGS, limit=1)
    fen.write_manifest(cfg)

    lines = log_lines(cfg)
    assert {l["kind"] for l in lines} == {"story", "headline_day"}
    assert sum(l["outcome"] == "ok" for l in lines if l["kind"] == "headline_day") == 1
    times = [l["time"] for l in lines]
    for path in (cfg.story_runs_path, cfg.runs_path):
        for record in map(json.loads, path.read_text().splitlines()):
            times += [record[k] for k in ("started_at", "finished_at") if k in record]
    manifest = json.loads(cfg.manifest_path.read_text())
    times.append(manifest["written_at"])
    times += list(pd.read_parquet(cfg.headlines_dir).loc[:, "retrieved_at"])
    assert times and all(UTC_MS.match(t) for t in times), \
        [t for t in times if not UTC_MS.match(t)]


def test_headline_day_errors_are_collected():
    class Failing:
        class headlines:
            class Definition:
                def __init__(self, *a, **kw):
                    pass

                def get_data(self):
                    raise RuntimeError("gateway timeout")

    cfg = fen.Config(min_interval_seconds=0, backoff_seconds=0)
    start, end = fen.frankfurt_day_utc(pd.Timestamp("2025-04-01").date())
    errors: list[str] = []
    df, _, calls, _ = fen.split_fetch(Failing, cfg, start, end, "test day", errors)
    assert df is None and errors == ["gateway timeout"] * 3


def test_error_text_is_trimmed_to_its_first_line(setup):
    cfg, run = setup
    page = "Error code 502 | <html>\r\n<head><title>502 Bad Gateway</title></head>\r\n" + "x" * 2000
    run({sid(1): [RuntimeError(page), "<p>One.</p>"],
         sid(2): [RuntimeError("y" * 1000), "<p>Two.</p>"]}, limit=2)
    errors = [l["error"] for l in log_lines(cfg) if l["outcome"] == "failed"]
    assert errors == ["Error code 502 | <html>", "y" * 300]
    assert fen.short_error(None) is None


def test_a_request_that_hangs_counts_as_a_failed_attempt(setup, monkeypatch):
    import threading
    import time
    cfg, run = setup
    release = threading.Event()

    class Hangs:
        def __init__(self):
            self.calls = 0

        def get_story(self, story_id):
            self.calls += 1
            if self.calls == 1:
                release.wait(5)           # the first attempt never answers in time
            return "<p>Invented body.</p>"

    news = Hangs()
    lib = type("Lib", (), {"news": news})()
    cfg2 = fen.Config(data_root=cfg.data_root, min_interval_seconds=0, backoff_seconds=0,
                      request_timeout_seconds=0.2)
    start = time.monotonic()
    assert fen.fetch_story(lib, cfg2, sid(1)) == "ok"
    release.set()
    assert time.monotonic() - start < 3
    lines = log_lines(cfg2)
    assert [(l["outcome"], l["attempt"]) for l in lines] == [("failed", 1), ("ok", 2)]
    assert lines[0]["error"] == "no answer within 0.2 s"


def test_a_story_the_archive_does_not_hold_is_not_found_and_asked_again(setup):
    cfg, run = setup
    nf = RuntimeError("Error code 404 | Error while calling the NEP backend: Story not found")
    calls = run({sid(1): ["<p>One.</p>"], sid(2): [nf], sid(3): ["<p>Three.</p>"],
                 sid(4): ["<p>Four.</p>"], sid(9): ["<p>Nine.</p>"]})
    assert calls.count(sid(2)) == 3                      # retried, but no second pass
    lines = [l for l in log_lines(cfg) if l["story_id"] == sid(2)]
    assert [l["outcome"] for l in lines] == ["not_found"] * 3
    record = json.loads(cfg.story_runs_path.read_text().splitlines()[-1])
    assert record["outcomes"]["not_found"] == 1 and record["not_found"] == [sid(2)]
    assert record["still_failed"] == []
    # A later run asks again, and stores the body if the archive now has it.
    assert run({sid(2): ["<p>Two.</p>"]}) == [sid(2)]
    assert raw(cfg, 2).read_text() == "<p>Two.</p>"


def test_only_a_404_story_not_found_counts_as_not_found():
    assert fen.is_story_not_found("Error code 404 | Error while calling the NEP backend: Story not found")
    assert not fen.is_story_not_found("Error code 500 | Network Error")
    assert not fen.is_story_not_found("Error code 404 | Access Denied")


def test_the_run_record_is_opened_before_the_first_request(setup, monkeypatch):
    """A run stopped part-way (sleep, a killed process) still
    leaves a record; a completed one closes it under the same run_id."""
    cfg, _ = setup
    seen = []

    class News:
        def get_story(self, story_id):
            if not seen:
                seen.extend(json.loads(l) for l in cfg.story_runs_path.read_text().splitlines())
            return "<p>Invented body.</p>"

    monkeypatch.setattr(fen, "open_session", lambda: type("Lib", (), {"news": News()})())
    fen.fetch_stories(cfg, MEETINGS)
    assert [(r["status"], r["stories_to_fetch"]) for r in seen] == [("started", 5)]
    assert seen[0]["git_commit"] == "b" * 40
    started, closed = [json.loads(l) for l in cfg.story_runs_path.read_text().splitlines()]
    assert started == seen[0]
    assert closed["status"] == "completed" and closed["run_id"] == started["run_id"]
    # Nothing left to fetch: no request, no record.
    fen.fetch_stories(cfg, MEETINGS)
    assert len(cfg.story_runs_path.read_text().splitlines()) == 2


def test_an_interrupted_run_is_closed_as_stopped(setup, monkeypatch):
    cfg, run = setup
    real = fen.fetch_story

    def stop_at_two(lib, cfg_, story_id, *a, **kw):      # Ctrl-C in the main loop
        if story_id == sid(2):
            raise KeyboardInterrupt
        return real(lib, cfg_, story_id, *a, **kw)
    monkeypatch.setattr(fen, "fetch_story", stop_at_two)
    with pytest.raises(KeyboardInterrupt):
        run({sid(1): ["<p>One.</p>"]})
    started, closed = [json.loads(l) for l in cfg.story_runs_path.read_text().splitlines()]
    assert (started["status"], closed["status"]) == ("started", "stopped")
    assert closed["run_id"] == started["run_id"] and not closed["completed"]
