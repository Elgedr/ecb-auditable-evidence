"""Tests for texts.csv, register-texts, the cleaning version and reprepare
(D20). Run: pytest -q

Every body is invented.
"""

import csv
import json
from pathlib import Path

import pytest

import registry.store as store
from registry import story_text
from registry.endcheck import Level, end_of_window_check
from registry.schema import FetchStatus, LeadRoute, Status, document_id_for
from registry.store import Registry, RegistryError

M = "2025-04-17"
LONG = ('<div><p class="tr-story-p1">FRANKFURT, March 10 (Reuters) - Invented officials said '
        + "the invented rate path would stay steady for now. " * 12 + "</p></div>")
GRAPHIC = '<div lang="en"><div class="tr-npp-lead"><p>https://example.net/g1</p></div></div>'


def log(root: Path, story_id: str, outcome: str, time="2025-11-02T10:00:00.123Z") -> None:
    path = root / "retrieval" / "fetch_log.jsonl"
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps({"kind": "story", "time": time, "outcome": outcome,
                             "story_id": story_id, "attempt": 1}) + "\n")


def body(root: Path, story_id: str, html: str) -> Path:
    path = root / "corpus" / "raw" / f"{document_id_for(story_id)}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


@pytest.fixture
def reg(tmp_path) -> Registry:
    r = Registry.init(tmp_path)
    r.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                date_to="2025-04-16", date_zone="Europe/Berlin",
                run_at_utc="2025-11-01T10:00:00Z", hits=4, tool_version="test")
    r.import_candidates("Q0001", [
        {"story_id": f"s{i}", "headline": f"invented {i}",
         "published_at_utc": f"2025-03-1{i}T09:00:00Z"} for i in range(4)])
    return r


def fetched(reg, tmp_path):
    """s0 a text, s1 an empty response, s2 a graphics link only, s3 failed."""
    body(tmp_path, "s0", LONG), log(tmp_path, "s0", "ok")
    body(tmp_path, "s1", ""), log(tmp_path, "s1", "empty")
    body(tmp_path, "s2", GRAPHIC), log(tmp_path, "s2", "ok")
    log(tmp_path, "s3", "failed")
    return reg.register_texts()


# --- register-texts -------------------------------------------------------------------

def test_register_texts_computes_every_field_from_the_file(reg, tmp_path):
    report = fetched(reg, tmp_path)
    assert report["ok"] == 2 and report["empty"] == 1 and report["failed"] == 1
    t = {x.story_id: x for x in Registry.load(tmp_path).texts}
    s = story_text.parse_story(LONG)
    assert t["s0"].body_word_count == s["body_word_count"] and t["s0"].lead_route is LeadRoute.new
    assert t["s0"].sha256 == store.sha256_file(tmp_path / t["s0"].raw_path)
    assert t["s0"].dateline_city == "FRANKFURT" and t["s0"].dateline_source.value == "text"
    assert t["s0"].cleaning_version == store.cleaning_version()
    assert str(t["s0"].retrieved_at_utc) == "2025-11-02 10:00:00+00:00"   # truncated to seconds
    # An empty response, and a body whose cleaned text has no words: both "empty" routes.
    assert (t["s1"].fetch_status, t["s1"].lead_route, t["s1"].body_word_count) == \
        (FetchStatus.empty, LeadRoute.empty, 0)
    assert (t["s2"].fetch_status, t["s2"].lead_route) == (FetchStatus.ok, LeadRoute.empty)
    # A failed request: no file, hash or D20 fields.
    assert (t["s3"].raw_path, t["s3"].sha256, t["s3"].lead_route) == (None, None, None)


def test_candidates_get_lead_and_word_count(reg, tmp_path):
    fetched(reg, tmp_path)
    c = {x.story_id: x for x in reg.candidates}
    assert c["s0"].lead == story_text.parse_story(LONG)["screening_text"]
    assert c["s0"].word_count == story_text.parse_story(LONG)["body_word_count"]
    assert (c["s1"].lead, c["s1"].word_count) == (None, 0)
    assert (c["s3"].lead, c["s3"].word_count) == (None, None)


def test_a_failed_story_is_registered_once_it_succeeds(reg, tmp_path):
    fetched(reg, tmp_path)
    body(tmp_path, "s3", LONG), log(tmp_path, "s3", "ok", time="2025-11-03T09:00:00.000Z")
    report = reg.register_texts()
    assert report["ok"] == 1 and report["already_registered"] == 3
    t = {x.story_id: x for x in reg.texts}["s3"]
    assert t.fetch_status is FetchStatus.ok and t.sha256


def test_not_requested_candidates_get_no_row(reg, tmp_path):
    body(tmp_path, "s0", LONG), log(tmp_path, "s0", "ok")
    report = reg.register_texts()
    assert report["not_requested"] == 3 and len(reg.texts) == 1


@pytest.mark.parametrize("setup, message", [
    (lambda root: log(root, "s0", "ok"), "is missing"),
    (lambda root: (body(root, "s0", LONG), log(root, "s0", "failed")), "but corpus/raw"),
    (lambda root: log(root, "zz", "ok"), "not a candidate"),
])
def test_register_texts_refuses(reg, tmp_path, setup, message):
    setup(tmp_path)
    with pytest.raises(RegistryError, match=message):
        reg.register_texts()
    assert reg.texts == [] and not (tmp_path / "registry" / "texts.csv").read_text().count("\n") > 1


# --- checks ------------------------------------------------------------------------------

def edit_texts(root: Path, story_id: str, **changes) -> None:
    path = root / "registry" / "texts.csv"
    rows = list(csv.DictReader(path.open()))
    for r in rows:
        if r["story_id"] == story_id:
            r.update(changes)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def test_a_hand_edited_word_count_is_refused_on_load(reg, tmp_path):
    fetched(reg, tmp_path)
    edit_texts(tmp_path, "s0", body_word_count="999")
    with pytest.raises(RegistryError, match="its text has 999 words"):
        Registry.load(tmp_path)


def test_check_files_recomputes_the_hash_and_every_field(reg, tmp_path):
    fetched(reg, tmp_path)
    edit_texts(tmp_path, "s0", byline="Invented Name")
    Registry.load(tmp_path)                                # not visible without the files
    with pytest.raises(RegistryError, match="differs from its file in byline"):
        Registry.load(tmp_path, check_files=True)
    edit_texts(tmp_path, "s0", byline="")
    body(tmp_path, "s2", GRAPHIC + " ")                    # a raw file must never change
    with pytest.raises(RegistryError, match="file hash does not match"):
        Registry.load(tmp_path, check_files=True)


def test_a_registry_from_before_texts_csv_still_loads(reg, tmp_path):
    (tmp_path / "registry" / "texts.csv").unlink()
    assert Registry.load(tmp_path).texts == []


# --- cleaning version and reprepare (D20) --------------------------------------------------

def test_texts_from_another_story_text_are_refused(reg, tmp_path, monkeypatch):
    fetched(reg, tmp_path)
    monkeypatch.setattr(store, "cleaning_version", lambda: "0123456789ab")
    with pytest.raises(RegistryError, match="run reprepare"):
        Registry.load(tmp_path)


def test_mixed_versions_are_refused(reg, tmp_path):
    fetched(reg, tmp_path)
    edit_texts(tmp_path, "s0", cleaning_version="0123456789ab")
    with pytest.raises(RegistryError, match="mixes cleaning versions"):
        Registry.load(tmp_path, allow_stale_cleaning=True)


def test_reprepare_updates_every_row_and_lists_screened_changes(reg, tmp_path, monkeypatch):
    fetched(reg, tmp_path)
    s0 = reg.candidate("s0")
    reg.apply_screening([{"candidate_id": s0.candidate_id, "doc_type": "news"}])
    before = store.cleaning_version()
    # A changed rule: a different file hash, and shorter screening texts.
    monkeypatch.setattr(store, "cleaning_version", lambda: "0123456789ab")
    monkeypatch.setattr(story_text, "SCREENING_WORDS", 5)
    with pytest.raises(RegistryError):
        Registry.load(tmp_path)
    reg2 = Registry.load(tmp_path, allow_stale_cleaning=True)
    report = reg2.reprepare()
    assert report["to_version"] == "0123456789ab" and report["rows"] == 4
    assert report["screened_with_changed_screening_text"] == [s0.candidate_id]
    assert len(reg2.candidate("s0").lead.split()) == 5
    assert {t.cleaning_version for t in Registry.load(tmp_path).texts} == {"0123456789ab"}
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert entry["action"] == "reprepare" and entry["from_versions"] == [before]


# --- end of window --------------------------------------------------------------------------

def test_end_of_window_refuses_failed_and_missing_bodies(reg, tmp_path):
    fetched(reg, tmp_path)
    [f] = [f for f in end_of_window_check(reg, [M]).findings if f.check == "W15"]
    assert f.level is Level.ERROR and "1 candidates without a stored body (1 failed" in f.message


def test_registered_bodies_are_not_strays(reg, tmp_path):
    fetched(reg, tmp_path)
    (tmp_path / "corpus" / "raw" / "doc_0000000000.html").write_text("stray")
    strays = [f.message for f in end_of_window_check(reg, [M]).findings if f.check == "W08"]
    assert len(strays) == 1 and "doc_0000000000" in strays[0]


def test_a_lead_of_long_tokens_is_registered(reg, tmp_path):
    # A table-like body: 150 words of 40 characters make a 6,000-character
    # screening_text. The hand-entry limit (3,000) must not refuse it (D20).
    cells = " ".join(f"INVENTED{i:03d}" + "x" * 29 for i in range(200))
    body(tmp_path, "s0", f"<div><p>{cells}</p></div>"), log(tmp_path, "s0", "ok")
    reg.register_texts()
    lead = Registry.load(tmp_path).candidate("s0").lead
    assert len(lead.split()) == 150 and len(lead) > 3000


# --- a story the archive does not hold ------------------------------------------------------

def test_a_story_not_in_the_archive_is_registered_as_not_found(reg, tmp_path):
    body(tmp_path, "s0", LONG), log(tmp_path, "s0", "ok")
    body(tmp_path, "s1", LONG), log(tmp_path, "s1", "ok")
    body(tmp_path, "s2", LONG), log(tmp_path, "s2", "ok")
    log(tmp_path, "s3", "not_found", time="2025-11-02T10:00:00.000Z")
    report = reg.register_texts()
    assert report["not_found"] == 1
    # Given on one day only, it is not final yet (D4): the gate waits, W15 warns.
    assert [c.story_id for c in reg.text_gaps()] == ["s3"]
    [w] = [f for f in end_of_window_check(reg, [M]).findings if f.check == "W15"]
    assert w.level is Level.WARN and "one day only" in w.message
    log(tmp_path, "s3", "not_found", time="2025-11-03T10:00:00.000Z")
    reg.register_texts()
    t = {x.story_id: x for x in reg.texts}["s3"]
    assert (t.fetch_status, t.raw_path, t.sha256) == (FetchStatus.not_found, None, None)
    # A final answer: screening may start, and the end-of-window check only reports it.
    assert reg.text_gaps() == []
    findings = [f for f in end_of_window_check(reg, [M]).findings if f.check == "W15"]
    assert [f.level for f in findings] == [Level.INFO] and "not in LSEG's archive" in findings[0].message
    # It cannot be kept; E7 is accepted.
    s3 = reg.candidate("s3")
    with pytest.raises(RegistryError, match="archive does not hold its text"):
        reg.apply_screening([{"candidate_id": s3.candidate_id, "doc_type": "news"}])
    reg.apply_screening([{"candidate_id": s3.candidate_id, "exclusion_code": "E7"}])


def test_a_not_found_story_is_replaced_when_a_later_request_succeeds(reg, tmp_path):
    log(tmp_path, "s0", "not_found")
    reg.register_texts()
    body(tmp_path, "s0", LONG), log(tmp_path, "s0", "ok", time="2025-11-05T09:00:00.000Z")
    report = reg.register_texts()
    assert report["ok"] == 1
    assert {x.story_id: x for x in reg.texts}["s0"].fetch_status is FetchStatus.ok



def test_a_404_logged_as_failed_before_not_found_existed_counts_as_a_day(reg, tmp_path):
    import json as _json
    path = tmp_path / "retrieval" / "fetch_log.jsonl"
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as fh:
        fh.write(_json.dumps({"kind": "story", "time": "2026-11-02T18:00:00.000Z", "outcome": "failed",
                              "error": "Error code 404 | Error while calling the NEP backend: "
                                       "Story not found", "story_id": "s0"}) + "\n")
    log(tmp_path, "s0", "not_found", time="2026-11-03T09:00:00.000Z")
    for s_ in ("s1", "s2", "s3"):
        body(tmp_path, s_, LONG), log(tmp_path, s_, "ok")
    reg.register_texts()
    assert reg.text_gaps() == []
