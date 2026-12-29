"""Tests for resolve_news_codes.py (§5), with a fake metadata
endpoint. Run: pytest -q

Every code and label is invented.
"""

import json
import sys

import pandas as pd
import pytest

import fetch_ecb_news as fen
import resolve_news_codes as rnc


@pytest.fixture
def world(tmp_path, monkeypatch):
    retrieval = tmp_path / "retrieval"
    retrieval.mkdir()
    pd.DataFrame({"subject_codes": ["M:AAA;R:EXMP.MI;P:1234", "M:AAA;G:BBB", "R:EXBK.MC;E:CCC"]}) \
        .to_parquet(retrieval / "headlines_index.parquet")
    cfg = fen.Config(data_root=tmp_path, min_interval_seconds=0, backoff_seconds=0)
    for name, value in (("DATA_DIR", retrieval), ("CACHE_PATH", retrieval / "code_cache.json"),
                        ("TABLE_PATH", retrieval / "code_labels.csv"),
                        ("RUNS_PATH", retrieval / "code_runs.jsonl"), ("CFG", cfg),
                        ("TREE_PATH", retrieval / "code_tree.json")):
        monkeypatch.setattr(rnc, name, value)
    monkeypatch.setattr(rnc, "open_session", lambda: None)
    monkeypatch.setattr(rnc, "close_session", lambda lib: None)
    monkeypatch.setattr(fen, "script_version", lambda path=None: {"script_sha256": "a" * 64,
                                                                   "git_commit": "b" * 40,
                                                                   "script_uncommitted": False})
    monkeypatch.setattr(rnc, "script_version", fen.script_version)

    def fake_get(url, what, errors=None):
        if "GGG" in url or "CCC" in url:
            return rnc.NOT_FOUND
        return {"newsCode": {"label": f"Invented label for {what}", "readable": what}}
    monkeypatch.setattr(rnc, "_get", fake_get)

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["resolve_news_codes.py", "resolve-index", *argv])
        rnc.main()
        return [json.loads(l) for l in (retrieval / "code_runs.jsonl").read_text().splitlines()]
    return tmp_path, run


def test_a_first_run_without_ric_and_permid_codes_then_the_rest(world):
    root, run = world
    started, first = run("--exclude-prefix", "R", "--exclude-prefix", "P")
    # The record is opened before the first request and closed at the end.
    assert started["status"] == "started" and started["codes_in_scope"] == 3
    assert first["status"] == "completed" and first["run_id"] == started["run_id"]
    assert first["excluded_prefixes"] == ["P", "R"] and first["codes_in_index"] == 6
    assert (first["codes"], first["requested"], first["resolved"], first["not_found"]) == (3, 3, 2, 1)
    labels = pd.read_csv(root / "retrieval" / "code_labels.csv")
    assert set(labels.code) == {"M:AAA", "G:BBB", "E:CCC"}
    assert len(first["code_labels_sha256"]) == 64 and first["code_labels_rows"] == 3
    # The second run asks only for what the first left out.
    second = run()[-1]
    assert (second["codes"], second["already_cached"], second["requested"]) == (6, 3, 3)
    assert second["code_labels_rows"] == 6
    assert second["code_labels_sha256"] != first["code_labels_sha256"]
    assert second["git_commit"] == "b" * 40


def test_every_lookup_is_in_the_fetch_log(world):
    root, run = world
    run("--exclude-prefix", "R", "--exclude-prefix", "P")
    lines = [json.loads(l) for l in (root / "retrieval" / "fetch_log.jsonl").read_text().splitlines()]
    assert sorted((l["kind"], l["code"], l["outcome"]) for l in lines) == [
        ("code", "E:CCC", "not_found"), ("code", "G:BBB", "ok"), ("code", "M:AAA", "ok")]


def test_a_stopped_run_is_recorded_as_stopped(world, monkeypatch):
    root, run = world

    def closed(code):
        raise KeyboardInterrupt
    monkeypatch.setattr(rnc, "fetch_code", closed)
    with pytest.raises(KeyboardInterrupt):
        run()
    started, stopped = [json.loads(l) for l in
                        (root / "retrieval" / "code_runs.jsonl").read_text().splitlines()]
    assert (started["status"], stopped["status"]) == ("started", "stopped")
    assert stopped["run_id"] == started["run_id"]


def test_the_worksheet_lists_codes_by_prefix_with_the_table_hash(world, monkeypatch, tmp_path):
    root, run = world
    run("--exclude-prefix", "R", "--exclude-prefix", "P")
    monkeypatch.setattr(rnc, "_get", lambda url, what, errors=None: pytest.fail("a request"))
    out = root / "work" / "code_sets"
    monkeypatch.setattr(sys, "argv", ["resolve_news_codes.py", "worksheet", "--out", str(out)])
    rnc.main()
    sheet = pd.read_csv(out / "code_sets_worksheet.csv")
    assert list(sheet.code) == ["E:CCC", "G:BBB", "M:AAA"]
    meta = json.loads((out / "code_sets_meta.json").read_text())
    import hashlib
    assert meta["code_labels_sha256"] == hashlib.sha256(
        (root / "retrieval" / "code_labels.csv").read_bytes()).hexdigest()
    with pytest.raises(SystemExit, match="inside the code repository"):
        rnc.write_worksheet(rnc.Path(rnc.__file__).parent / "never")


def test_policy_words():
    assert rnc.POLICY_WORDS.search("Central Banks")
    assert rnc.POLICY_WORDS.search("Euro Zone")
    assert not rnc.POLICY_WORDS.search("Automobiles")


def test_the_tree_walks_a_subtree_logs_every_request_and_leaves_the_table(world, monkeypatch):
    root, run = world
    run("--exclude-prefix", "R", "--exclude-prefix", "P")
    table = (root / "retrieval" / "code_labels.csv").read_bytes()
    kids = {"B:1": [{"id": "B:2", "label": "Invented two", "childrenCount": 1},
                    {"id": "B:3", "label": "Invented three", "childrenCount": 0}],
            "B:2": [{"id": "B:9", "label": "Invented nine", "childrenCount": 0}]}
    monkeypatch.setattr(rnc, "_get", lambda url, what, errors=None:
                        {"newsCodes": kids.get(what.split()[-1], [])})
    monkeypatch.setattr(sys, "argv", ["resolve_news_codes.py", "tree", "--recursive", "B:1"])
    rnc.main()
    tree = rnc.load_tree()
    assert rnc.descendants(tree, "B:1") == {"B:2", "B:3", "B:9"}
    assert rnc.tree_labels(tree)["B:9"]["label"] == "Invented nine"
    lines = [json.loads(l) for l in (root / "retrieval" / "fetch_log.jsonl").read_text().splitlines()]
    assert [l["code"] for l in lines if l["kind"] == "code_children"] == ["B:1", "B:2"]
    assert (root / "retrieval" / "code_labels.csv").read_bytes() == table
    started, closed = [json.loads(l) for l in
                       (root / "retrieval" / "code_runs.jsonl").read_text().splitlines()][-2:]
    assert (started["status"], closed["status"], closed["requested"]) == ("started", "completed", 2)


@pytest.mark.parametrize("code, readable, label, expected", [
    ("A:1", "Topic:XX", "Invented area", "A: all"),
    ("I:2", "Topic:YY", "Invented", "I: all"),
    ("E:A", "Topic:INT", "Central Bank Interest Rates / Policy", "economy, policy, bank regulation"),
    ("E:1", "Topic:BACT", "Corporate Events", ""),
    ("M:Y", "Topic:FED", "US Federal Reserve", "other central bank"),
    ("M:5", "Topic:BOE", "Bank of England", "other central bank"),
    ("M:2EP", "Topic:CBDC", "Central Bank Digital Currencies", ""),        # borderline
    ("M:1ZT", "Topic:SIGNWS", "Significant News", "significant news flag"),
    ("M:3A", "Topic:RPOLL", "Reuters Polls", "poll"),
    ("M:K", "Topic:EU", "European Union", ""),                              # borderline
    ("M:2CS", "Source:SUGGFX", "Foreign Exchange", ""),
    ("M:I", "Topic:ECB", "European Central Bank", ""),                      # on every candidate
    ("B:261", "Topic:FINS", "Financials", "financials (B:261 and below)"),
    ("B:128", "Topic:BNKS", "Banks", "financials (B:261 and below)"),
    ("B:234", "Topic:INDS", "Industrials", ""),
    ("G:1", "Topic:DE", "Germany", ""), ("U:1", "Topic:X", "X", ""),
])
def test_policy_category(code, readable, label, expected):
    assert rnc.policy_category(code, readable, label, {"M:I"}, {"B:261", "B:128"}) == expected
