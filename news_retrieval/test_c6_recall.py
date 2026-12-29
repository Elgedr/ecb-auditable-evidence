"""Tests for the C6 recall check (§7), with a fake LSEG
library. Run: pytest -q

Story codes, headlines and bodies are invented.
"""

import csv
import json
from pathlib import Path

import pandas as pd
import pytest

import c6_recall as c6
import fetch_ecb_news as fen

COMMITTED = {"script_sha256": "a" * 64, "git_commit": "b" * 40, "script_uncommitted": False}
DAY = "2024-05-27"          # a sample day (old format), window of 2024-06-06
OUTSIDE = "2024-05-28"      # a window day outside the sample
TEXT = "<div><p>" + "Invented words about the European Central Bank. " * 30 + "</p></div>"


def sid(tag: str) -> str:
    return f"urn:newsml:newsroom:2024:n{tag:0>9}:0"


def item(story_id: str, headline: str):
    return {"storyId": story_id,
            "newsItem": {"_version": 0,
                         "itemMeta": {"title": [{"$": headline}],
                                      "firstCreated": {"$": "2024-05-27T08:00:00Z"},
                                      "versionCreated": {"$": "2024-05-27T08:00:00Z"}},
                         "contentMeta": {"urgency": {"$": 3},
                                         "infoSource": [{"_qcode": "NS:RTRS"}],
                                         "language": [{"_tag": "en"}]}}}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A data folder with a headline index (T) and T's bodies, and a fake
    LSEG whose mention search returns the given items."""
    tagged = [(sid("T1"), "ECB invented tagged story", DAY),
              (sid("T2"), "Invented tagged story without terms", DAY),
              (sid("T3"), "Invented tagged story, body only", OUTSIDE)]
    (tmp_path / "retrieval").mkdir()
    pd.DataFrame([{"storyId": s, "headline": h, "window_day": d} for s, h, d in tagged]) \
        .to_parquet(tmp_path / "retrieval" / "headlines_index.parquet")
    raw = tmp_path / "corpus" / "raw"
    raw.mkdir(parents=True)
    for s, _, _ in tagged:
        (raw / f"{fen.document_id_for(s)}.html").write_text(TEXT)
    monkeypatch.setattr(fen, "script_version", lambda path=None: COMMITTED)
    monkeypatch.setattr(fen, "load_library", lambda: (None, "fake", "0"))
    monkeypatch.setattr(fen, "close_session", lambda lib: None)
    state = {"items": []}

    class Response:
        def __init__(self, raw_):
            self.data = type("Data", (), {"raw": raw_})()

    class News:
        class headlines:
            class Definition:
                def __init__(self, query, date_from, date_to, count):
                    state.setdefault("queries", []).append(query)

                def get_data(self):
                    return Response({"data": state["items"]})

    class Lib:
        class news:
            @staticmethod
            def get_story(story_id):
                return "<p>Invented untagged body naming Lagarde.</p>"

    monkeypatch.setattr(fen, "open_session", lambda: Lib)
    monkeypatch.setattr(fen, "news_content_module", lambda: News)
    return tmp_path, state


def test_the_six_days_are_those_of_section_12():
    assert c6.draw_days() == c6.PROTOCOL_DAYS
    assert len(c6.sample_days()) == 6


def test_wilson_interval():
    assert c6.wilson(10, 100) == (0.0552, 0.1744)


def test_search_builds_the_sets_and_keeps_u_apart(world):
    root, state = world
    state["items"] = [item(sid("T1"), "ECB invented tagged story"),
                      item(sid("U1"), "Invented untagged story about Lagarde"),
                      item(sid("U2"), "Invented untagged ECB story")]
    counts = c6.search(root, c6.MENTION_QUERY, only=[DAY])
    assert counts == {DAY: {"M": 3, "T": 2, "U": 2, "T_minus_M": 1}}
    c6root = root / "checks" / "c6"
    assert sorted(p.name for p in (c6root / "corpus" / "raw").glob("*.html")) == \
        sorted(f"{fen.document_id_for(s)}.html" for s in (sid("U1"), sid("U2")))
    assert len(list((root / "corpus" / "raw").glob("*.html"))) == 3        # the corpus is untouched
    lines = [json.loads(l) for l in (c6root / "retrieval" / "fetch_log.jsonl").read_text().splitlines()]
    assert [l["kind"] for l in lines] == ["mention_day", "story", "story"]
    assert lines[0]["query"] == c6.MENTION_QUERY and lines[0]["rows"] == 3
    assert not (root / "retrieval" / "fetch_log.jsonl").exists()          # not the corpus fetch log
    rec = json.loads((c6root / "retrieval" / "c6_runs.jsonl").read_text().splitlines()[-1])
    assert rec["step"] == "search" and rec["c6_recall"]["git_commit"]


def test_d1_failure_stops_the_search(world):
    root, state = world
    bad = item(sid("U1"), "Invented")
    bad["newsItem"]["contentMeta"]["language"] = [{"_tag": "de"}]
    state["items"] = [bad]
    with pytest.raises(SystemExit, match="fail D1"):
        c6.search(root, c6.MENTION_QUERY, only=[DAY])


def test_the_sheet_is_blind_and_the_report_scales_a_sample(world, monkeypatch):
    root, state = world
    state["items"] = [item(sid("T1"), "ECB invented tagged story"),
                      item(sid("U1"), "Invented untagged story about Lagarde"),
                      item(sid("U2"), "Invented untagged ECB story")]
    c6.search(root, c6.MENTION_QUERY, only=[DAY])
    monkeypatch.setattr(c6, "U_SAMPLE", 1)                  # U has 2: one is screened
    info = c6.sheet(root)
    assert info == {"items": 3, "U": 2, "U_screened": 1, "T": 2}
    c6root = root / "checks" / "c6"
    rows = list(csv.DictReader((c6root / "sheet.csv").open(encoding="utf-8-sig")))
    assert set(rows[0]) == {"item_id", "headline", "screening_text", "text_file", "eligible", "note"}
    assert all(r["item_id"].startswith("c6_") and (c6root / r["text_file"]).exists() for r in rows)
    key = {r["item_id"]: r for r in csv.DictReader((c6root / "key.csv").open())}
    # Every item eligible: U has 1 of 1 screened (scaled to 2), T has 2.
    filled = c6root / "filled.csv"
    with filled.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows([{**r, "eligible": "yes"} for r in rows])
    text = c6.report(root, filled)
    assert "eligible in U 1 of 1 screened (scaled to 2.0); eligible in T 2; miss share 0.5" in text
    assert "Invented" not in text                            # counts and labels only
    with filled.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)                                    # nothing decided
    with pytest.raises(SystemExit, match="undecided"):
        c6.report(root, filled)
    assert len(key) == 3


def test_bodytest_uses_a_tagged_story_named_only_in_its_body(world):
    root, state = world
    state["items"] = [item(sid("T3"), "Invented tagged story, body only")]
    result = c6.bodytest(root, OUTSIDE, c6.MENTION_QUERY)
    assert result == {"day": OUTSIDE, "query": c6.MENTION_QUERY, "probes": 1, "returned": 1,
                      "body_text_matched": True}
    state["items"] = []
    assert c6.bodytest(root, OUTSIDE, c6.MENTION_QUERY)["body_text_matched"] is False
    with pytest.raises(SystemExit, match="one of the six sample days"):
        c6.bodytest(root, DAY, c6.MENTION_QUERY)


def test_uncommitted_scripts_are_refused(world, monkeypatch):
    root, _ = world
    monkeypatch.setattr(fen, "script_version",
                        lambda path=None: {**COMMITTED, "script_uncommitted": True})
    with pytest.raises(SystemExit, match="not committed"):
        c6.search(root, c6.MENTION_QUERY, only=[DAY])


def test_each_c6_request_step_opens_its_record_first(world):
    root, state = world
    state["items"] = [item(sid("U1"), "Invented untagged story about Lagarde")]
    c6.search(root, c6.MENTION_QUERY, only=[DAY])
    started, closed = [json.loads(l) for l in
                       (root / "checks" / "c6" / "retrieval" / "c6_runs.jsonl").read_text().splitlines()]
    assert (started["status"], started["step"], started["days"]) == ("started", "search", [DAY])
    assert closed["status"] == "completed" and closed["run_id"] == started["run_id"]
