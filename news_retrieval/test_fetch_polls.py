"""Tests for the poll stage of fetch_ecb_news.py (D12), with a
fake LSEG library. Run: pytest -q

Story codes, headlines and bodies are invented.
"""

import csv
import json
from pathlib import Path

import pytest

import fetch_ecb_news as fen

MEETINGS = Path(__file__).resolve().parent.parent / "collection" / "meetings_windows.csv"
COMMITTED = {"script_sha256": "a" * 64, "git_commit": "b" * 40, "script_uncommitted": False}
M = "2025-04-17"   # window 07.03-16.04.2025


def item(n: int, when: str, urgency: int = 3, source="NS:RTRS", language="en"):
    return {"storyId": f"urn:newsml:newsroom:2025:nPOLL{n:05d}:0",
            "newsItem": {"_version": 0,
                         "itemMeta": {"title": [{"$": f"Invented poll headline {n}"}],
                                      "firstCreated": {"$": when}, "versionCreated": {"$": when}},
                         "contentMeta": {"urgency": {"$": urgency},
                                         "infoSource": [{"_qcode": source}],
                                         "language": [{"_tag": language}]}}}


def sid(n: int) -> str:
    return f"urn:newsml:newsroom:2025:nPOLL{n:05d}:0"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    cfg = fen.Config(data_root=tmp_path, min_interval_seconds=0, backoff_seconds=0)
    monkeypatch.setattr(fen, "load_library", lambda: (None, "fake", "0"))
    monkeypatch.setattr(fen, "close_session", lambda lib: None)
    monkeypatch.setattr(fen, "script_version", lambda: COMMITTED)

    def run(items, bodies=None, **kw):
        queries = []

        class Response:
            def __init__(self, raw):
                self.data = type("Data", (), {"raw": raw})()

        class News:
            class headlines:
                class Definition:
                    def __init__(self, query, date_from, date_to, count):
                        queries.append((query, date_from, date_to))

                    def get_data(self):
                        return Response({"data": items})

        class Lib:
            class news:
                @staticmethod
                def get_story(story_id):
                    return (bodies or {}).get(story_id, "<p>Invented poll text.</p>")

        monkeypatch.setattr(fen, "open_session", lambda: Lib)
        monkeypatch.setattr(fen, "news_content_module", lambda: News)
        fen.fetch_polls(cfg, MEETINGS, only=[M], **kw)
        return queries
    return cfg, run


def log_lines(cfg):
    return [json.loads(l) for l in cfg.fetch_log_path.read_text().splitlines()]


def test_the_latest_story_is_stored_and_every_hit_listed(setup):
    cfg, run = setup
    queries = run([item(1, "2025-03-20T10:00:00Z"), item(2, "2025-04-08T10:00:00Z"),
                   item(3, "2025-04-09T10:00:00Z", urgency=1)])          # an alert: not a poll text
    # One search over the whole window, main_start to the day before the decision (UTC).
    assert queries == [(fen.POLL_QUERY, "2025-03-06T23:00:00", "2025-04-16T21:59:59")]
    body = cfg.poll_bodies_dir / f"{fen.document_id_for(sid(2))}.html"
    assert body.read_text() == "<p>Invented poll text.</p>"
    lines = log_lines(cfg)
    assert [(l["kind"], l["stage"], l["outcome"]) for l in lines] == \
        [("poll", "search", "ok"), ("poll", "body", "ok")]
    assert lines[0]["rows"] == 3 and lines[1]["story_id"] == sid(2) and lines[1]["meeting_id"] == M
    hits = list(csv.DictReader(cfg.poll_hits_path.open()))
    assert [(h["story_id"], h["default_pick"], h["chosen_this_run"]) for h in hits] == \
        [(sid(1), "", ""), (sid(2), "yes", "yes"), (sid(3), "", "")]
    assert len(list(cfg.poll_searches_dir.glob("20250417__*.json"))) == 1
    record = json.loads(cfg.poll_runs_path.read_text().splitlines()[-1])
    assert record["completed"] and record["chosen"] == {M: sid(2)} and record["query"] == fen.POLL_QUERY


def test_a_pick_overrides_the_default_and_must_be_a_hit(setup):
    cfg, run = setup
    items = [item(1, "2025-03-20T10:00:00Z"), item(2, "2025-04-08T10:00:00Z")]
    run(items, picks={M: sid(1)})
    assert (cfg.poll_bodies_dir / f"{fen.document_id_for(sid(1))}.html").exists()
    assert not (cfg.poll_bodies_dir / f"{fen.document_id_for(sid(2))}.html").exists()
    with pytest.raises(SystemExit, match="not among that meeting's poll hits"):
        run(items, picks={M: sid(9)})


def test_an_item_failing_d1_stops_the_stage(setup):
    cfg, run = setup
    with pytest.raises(SystemExit, match="fail D1"):
        run([item(1, "2025-03-20T10:00:00Z"), item(2, "2025-04-08T10:00:00Z", language="de")])
    assert not cfg.poll_bodies_dir.exists()


def test_no_story_means_no_poll(setup):
    cfg, run = setup
    run([item(3, "2025-04-09T10:00:00Z", urgency=1)])
    assert not cfg.poll_bodies_dir.exists()
    assert json.loads(cfg.poll_runs_path.read_text().splitlines()[-1])["chosen"] == {M: None}


def test_search_only_fetches_no_body_and_a_new_search_keeps_the_old_file(setup):
    cfg, run = setup
    items = [item(1, "2025-03-20T10:00:00Z")]
    run(items, search_only=True)
    assert not cfg.poll_bodies_dir.exists()
    assert [l["stage"] for l in log_lines(cfg)] == ["search"]
    run(items + [item(2, "2025-04-08T10:00:00Z")], search_only=True)
    files = sorted(cfg.poll_searches_dir.glob("20250417__*.json"))
    assert len(files) == 2                                   # the first search is kept
    # The hit list follows the latest search.
    assert len(list(csv.DictReader(cfg.poll_hits_path.open()))) == 2


def test_the_query_can_be_replaced(setup):
    cfg, run = setup
    queries = run([], query="ECB/PDF AND Language:LEN AND Source:RTRS")
    assert queries[0][0] == "ECB/PDF AND Language:LEN AND Source:RTRS"
    assert log_lines(cfg)[0]["query"] == "ECB/PDF AND Language:LEN AND Source:RTRS"


def test_a_pick_on_an_empty_search_is_refused(setup):
    cfg, run = setup
    with pytest.raises(SystemExit, match="not among that meeting's poll hits"):
        run([], picks={M: sid(1)})


def test_the_run_record_is_opened_and_closed(setup):
    cfg, run = setup
    run([item(1, "2025-03-20T10:00:00Z")])
    started, closed = [json.loads(l) for l in cfg.poll_runs_path.read_text().splitlines()]
    assert started["status"] == "started" and started["meetings"] == [M]
    assert closed["status"] == "completed" and closed["run_id"] == started["run_id"]
