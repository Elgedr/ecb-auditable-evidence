"""Tests for the registry. Run: pytest -q"""

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import registry_cli
from registry.schema import CandidateRow, Code, PollRow, Status
from registry.store import Registry, RegistryError
from test_endcheck import poll_body

M = "2025-04-17"  # main window 7 March - 9 April, quiet 10-16 April (Frankfurt)
NOW = datetime(2025, 11, 3, 10, 0, tzinfo=timezone.utc)


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@pytest.fixture
def reg(tmp_path) -> Registry:
    r = Registry.init(tmp_path)
    r.add_query(target_meeting_id=M, method="app", query_text="ECB AND Reuters",
                date_from="2025-03-06", date_to="2025-04-17", date_zone="Europe/Lisbon",
                run_at_utc=NOW, hits=40, tool_version="test")
    return r


def records(n_main: int, n_quiet: int = 0, extra=()):
    main0, quiet0 = ts("2025-03-10T09:00:00Z"), ts("2025-04-11T09:00:00Z")
    out = [{"story_id": f"m{i:02d}", "headline": f"main story {i}",
            "published_at_utc": main0 + timedelta(hours=6 * i)} for i in range(n_main)]
    out += [{"story_id": f"q{i:02d}", "headline": f"quiet story {i}",
             "published_at_utc": quiet0 + timedelta(hours=6 * i)} for i in range(n_quiet)]
    return out + list(extra)


def screen_all(reg: Registry, doc_type="news", override=None):
    override = override or {}
    reg.apply_screening([{"candidate_id": c.candidate_id,
                          "doc_type": override.get(c.story_id, doc_type)}
                         for c in reg.candidates if c.status is Status.unscreened])


def rank_main(reg: Registry):
    group = [c for c in reg.candidates if c.period and c.period.value == "main"
             and c.status is Status.eligible]
    prio = [c for c in group if c.doc_type.value in ("sources", "preview")]
    rest = [c for c in group if c not in prio]
    reg.set_ranks(M, "main", [c.candidate_id for c in prio + rest])


def register(reg: Registry, bodies: dict[str, str], default: str = "<p>" + "text " * 200 + "</p>"):
    """The story stage and register-texts (D13): a stored body and a fetch
    log line for every candidate, then the hash and D20 fields computed."""
    import json
    from registry.schema import document_id_for
    raw, log = reg.root / "corpus" / "raw", reg.root / "retrieval" / "fetch_log.jsonl"
    raw.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(exist_ok=True)
    with log.open("a") as fh:
        for c in reg.candidates:
            (raw / f"{document_id_for(c.story_id)}.html").write_text(bodies.get(c.story_id, default))
            fh.write(json.dumps({"kind": "story", "time": "2025-11-02T10:00:00.000Z",
                                 "outcome": "ok", "story_id": c.story_id}) + "\n")
    reg.register_texts()


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in (root / "registry").glob("*.csv")}


# --- import and windows ------------------------------------------------------

def test_import_assigns_meeting_period_and_e2(reg):
    added, skipped = reg.import_candidates("Q0001", records(1, 1, extra=[
        {"story_id": "dday", "headline": "decision day",
         "published_at_utc": ts("2025-04-17T08:00:00Z")},
        {"story_id": "m00", "headline": "dup", "published_at_utc": ts("2025-03-10T09:00:00Z")},
    ]))
    assert len(added) == 3 and skipped == ["m00"]
    m, q, d = (reg.candidate(s) for s in ("m00", "q00", "dday"))
    assert (m.meeting_id.isoformat(), m.period.value) == (M, "main")
    assert q.period.value == "quiet"
    assert (d.status, d.exclusion_code, d.meeting_id) == (Status.excluded, Code.E2, None)


def test_boundary_uses_frankfurt_midnight(reg):
    reg.import_candidates("Q0001", [
        {"story_id": "late", "headline": "23:30 Lisbon on 9 April",
         "published_at_utc": ts("2025-04-09T22:30:00Z")}])
    assert reg.candidate("late").period.value == "quiet"  # 00:30 in Frankfurt


# --- single-row rules ----------------------------------------------------------

BASE = {"candidate_id": "C00001", "query_id": "Q0001", "story_id": "s", "headline": "h",
        "published_at_utc": "2025-03-10T09:00:00Z",
        "first_published_at_utc": "2025-03-10T09:00:00Z",
        "meeting_id": M, "period": "main"}


@pytest.mark.parametrize("bad", [
    {"status": "excluded"},                                        # no code
    {"status": "excluded", "exclusion_code": "E8"},                # E8 without note
    {"status": "excluded", "exclusion_code": "E9"},                # E9 without note
    {"status": "excluded", "exclusion_code": "E6"},                # E6 without duplicate_of
    {"status": "eligible"},                                        # no doc_type
    {"status": "eligible", "doc_type": "news", "word_count": 60},  # too short, not excluded
    {"status": "selected", "doc_type": "news"},                    # ranked status, no rank
    {"status": "eligible", "doc_type": "blog"},                    # unknown type
    {"status": "excluded", "exclusion_code": "E10"},               # unknown code
    {"status": "unscreened", "published_at_utc": "2025-03-10 09:00"},  # naive timestamp
    {"status": "unscreened", "extra_field": "x"},                  # unknown column
])
def test_invalid_rows_cannot_be_built(bad):
    with pytest.raises(ValueError):
        CandidateRow.model_validate({**BASE, **bad})


def test_e9_is_accepted_with_a_note_naming_the_advisory(reg):
    advisory = "withdrawn per ADVISORY urn:newsml:reuters.com:20250321:nADV123:0"
    reg.import_candidates("Q0001", records(12))
    reg.apply_screening([{"candidate_id": reg.candidate("m00").candidate_id,
                          "exclusion_code": "E9", "note": advisory}])
    assert reg.candidate("m00").exclusion_code is Code.E9
    # A withdrawal found after ranking (D8) works the same way.
    screen_all(reg)
    rank_main(reg)
    top = min((c for c in reg.candidates if c.rank), key=lambda c: c.rank)
    with pytest.raises(RegistryError, match="E9 requires a note"):
        reg.exclude_after_read(top.candidate_id, "E9")
    reg.exclude_after_read(top.candidate_id, "E9", note=advisory)
    assert reg.candidate(top.candidate_id).exclusion_code is Code.E9
    Registry.load(reg.root)   # the saved files pass every check


def test_every_proposal_and_e6_is_recorded_with_its_decision(reg):
    import json
    times = {"f": "07", "e": "08", "a": "09", "b": "10", "c": "11", "k": "12"}
    reg.import_candidates("Q0001", [{"story_id": s, "headline": f"story {s}",
                                     "published_at_utc": ts(f"2025-03-20T{h}:00:00Z")}
                                    for s, h in times.items()])
    cid = {s: reg.candidate(s).candidate_id for s in times}
    k = cid["k"]   # the latest version: the one D6 keeps
    shown = {"proposal_test": "test 2: same headline"}
    sheet = [
        {"candidate_id": cid["a"], "exclusion_code": "E6", "duplicate_of": k,
         "proposed_duplicate_of": k, **shown},                            # confirmed
        {"candidate_id": cid["b"], "exclusion_code": "E6", "duplicate_of": k,
         "proposed_duplicate_of": cid["c"], **shown},                     # other kept version
        {"candidate_id": cid["c"], "doc_type": "news",
         "proposed_duplicate_of": k, **shown},                            # rejected
        {"candidate_id": cid["e"], "proposed_duplicate_of": k, **shown},  # left undecided
        {"candidate_id": cid["f"], "exclusion_code": "E6", "duplicate_of": k},  # by hand
        {"candidate_id": k, "doc_type": "news"},                          # no proposal, no E6
    ]
    log = reg.regdir / "registry_log.jsonl"

    # A refused sheet records nothing.
    before = log.read_text()
    with pytest.raises(RegistryError):
        reg.apply_screening(sheet + [{"candidate_id": cid["e"], "exclusion_code": "E8"}])
    assert log.read_text() == before

    reg.apply_screening(sheet)
    entry = json.loads(log.read_text().splitlines()[-1])
    assert entry["action"] == "apply_screening"
    assert entry["version_outcomes"] == {"confirmed": 1, "e6_other_kept": 1, "rejected": 1,
                                         "undecided": 1, "e6_without_proposal": 1}
    by_row = {r["candidate_id"]: r for r in entry["version_decisions"]}
    assert k not in by_row   # rows with neither a proposal nor an E6 are not listed
    assert by_row[cid["c"]] == {"candidate_id": cid["c"], "proposed_duplicate_of": k,
                                "proposal_test": "test 2: same headline",
                                "decision": "doc_type:news", "duplicate_of": None,
                                "outcome": "rejected", "link": None}


def test_valid_row_round_trips():
    row = CandidateRow.model_validate({**BASE, "status": "eligible", "doc_type": "preview"})
    assert CandidateRow.from_csv_row(row.to_csv_row()) == row


# --- screening and ranking ------------------------------------------------------

def test_e6_keeps_the_latest_version(reg):
    reg.import_candidates("Q0001", [
        {"story_id": "v1", "headline": "ECB's Lane says inflation on track",
         "published_at_utc": ts("2025-04-03T09:00:00Z")},
        {"story_id": "v2", "headline": "UPDATE 1-ECB's Lane says inflation on track",
         "published_at_utc": ts("2025-04-03T11:40:00Z")}])
    v1, v2 = reg.candidate("v1").candidate_id, reg.candidate("v2").candidate_id
    with pytest.raises(RegistryError, match="latest"):  # keeping the earlier one is refused
        reg.apply_screening([{"candidate_id": v2, "exclusion_code": "E6", "duplicate_of": v1},
                             {"candidate_id": v1, "doc_type": "news"}])
    assert reg.candidate("v2").status is Status.unscreened  # rolled back
    reg.apply_screening([{"candidate_id": v1, "exclusion_code": "E6", "duplicate_of": v2},
                         {"candidate_id": v2, "doc_type": "news"}])
    assert reg.candidate("v1").exclusion_code is Code.E6


def test_story_belongs_to_the_period_of_its_first_version(reg):
    # Original on 9 April 20:00 Frankfurt (main); update on 10 April 09:00 (quiet).
    reg.import_candidates("Q0001", [
        {"story_id": "orig", "headline": "ECB's Nagel says...",
         "published_at_utc": ts("2025-04-09T18:00:00Z")},
        {"story_id": "upd", "headline": "UPDATE 1-ECB's Nagel says...",
         "published_at_utc": ts("2025-04-10T07:00:00Z")}])
    o, u = reg.candidate("orig").candidate_id, reg.candidate("upd").candidate_id
    assert reg.candidate("upd").period.value == "quiet"
    with pytest.raises(RegistryError):  # the update is published after the main window ends
        reg.apply_screening([{"candidate_id": o, "exclusion_code": "E6", "duplicate_of": u},
                             {"candidate_id": u, "doc_type": "news"}])
    reg.apply_screening([{"candidate_id": u, "exclusion_code": "E6", "duplicate_of": o},
                         {"candidate_id": o, "doc_type": "news"}])
    assert reg.candidate("upd").period.value == "main"  # moved to its story's period
    # Undoing the E6 mark restores the update to its own period.
    reg.apply_screening([{"candidate_id": u, "doc_type": "news"}])
    assert reg.candidate("upd").period.value == "quiet"


def test_ranking_sets_selected_reserve_other(reg):
    reg.import_candidates("Q0001", records(18))
    screen_all(reg, override={"m17": "preview"})
    rank_main(reg)
    by_rank = sorted((c for c in reg.candidates if c.rank), key=lambda c: c.rank)
    assert by_rank[0].story_id == "m17"
    assert [c.status for c in by_rank].count(Status.selected) == 10
    assert [c.status for c in by_rank].count(Status.reserve) == 5
    assert [c.status for c in by_rank].count(Status.other_eligible) == 3


def test_ranking_rejects_priority_after_non_priority(reg):
    reg.import_candidates("Q0001", records(3))
    screen_all(reg, override={"m02": "sources"})
    ids = [reg.candidate(s).candidate_id for s in ("m00", "m01", "m02")]
    with pytest.raises(RegistryError):
        reg.set_ranks(M, "main", ids)


def test_ranking_needs_complete_screening(reg):
    reg.import_candidates("Q0001", records(3))
    reg.apply_screening([{"candidate_id": reg.candidate("m00").candidate_id, "doc_type": "news"}])
    with pytest.raises(RegistryError):
        reg.set_ranks(M, "main", [reg.candidate("m00").candidate_id])


# --- documents and replacement ---------------------------------------------------

def test_document_is_copied_hashed_and_derived(reg, tmp_path):
    reg.import_candidates("Q0001", records(12))
    # Old-era markup: the dateline as an element and again as text (D20).
    html = ('<div><div class="tr-npp-dateline"><p>FRANKFURT, March 20 (Reuters)</p></div>'
            '<div class="tr-npp-lead"><p>FRANKFURT, March 20 (Reuters) - '
            + "word " * 150 + "</p></div></div>")
    register(reg, {s: html for s in (f"m{i:02d}" for i in range(12))})
    screen_all(reg)
    rank_main(reg)
    top = min((c for c in reg.candidates if c.rank), key=lambda c: c.rank)
    stored = (tmp_path / "corpus" / "raw").glob("*.html")
    before = {p.name: p.read_bytes() for p in stored}
    d = reg.add_document(top.candidate_id, url="https://example.invalid/x")
    assert d.raw_path == f"corpus/raw/{d.document_id}.html"
    assert M not in d.raw_path  # the path does not reveal the meeting
    # The body registered in texts.csv: nothing copied or changed (§2).
    assert {p.name: p.read_bytes() for p in (tmp_path / "corpus" / "raw").glob("*.html")} == before
    t = {x.story_id: x for x in reg.texts}[top.story_id]
    assert (d.sha256, d.retrieved_at) == (t.sha256, t.retrieved_at_utc)
    assert d.word_count == 150  # cleaned text (D20), not the raw HTML
    assert d.selection.value == "random_fill" and d.document_type.value == "news"
    assert d.document_id.startswith("doc_") and M not in d.document_id
    Registry.load(tmp_path, check_files=True)
    (tmp_path / d.raw_path).write_text("edited", encoding="utf-8")
    with pytest.raises(RegistryError, match="hash"):
        Registry.load(tmp_path, check_files=True)


def test_exclude_after_read_promotes_next(reg, tmp_path):
    reg.import_candidates("Q0001", records(12))
    register(reg, {})
    screen_all(reg)
    rank_main(reg)
    ranked = sorted((c for c in reg.candidates if c.rank), key=lambda c: c.rank)
    first, eleventh = ranked[0], ranked[10]
    assert eleventh.status is Status.reserve
    replacement = reg.exclude_after_read(first.candidate_id, "E5", note="one-line alert")
    assert replacement == eleventh.candidate_id
    promoted = reg.candidate(eleventh.candidate_id)
    assert promoted.status is Status.selected and promoted.replaces == first.candidate_id
    d_first = reg.add_document(ranked[1].candidate_id)
    d_new = reg.add_document(eleventh.candidate_id)
    assert d_new.replaced_document_id is not None and d_first.replaced_document_id is None


def test_exclude_after_read_repoints_e6_rows_to_the_new_kept_version(reg, tmp_path):
    reg.import_candidates("Q0001", records(12))
    register(reg, {})
    m00, m05, m11 = (reg.candidate(s).candidate_id for s in ("m00", "m05", "m11"))
    reg.apply_screening([{"candidate_id": m00, "exclusion_code": "E6", "duplicate_of": m05}])
    screen_all(reg)
    rank_main(reg)
    reg.exclude_after_read(m05, "E6", note="version of m11", duplicate_of=m11)
    loaded = Registry.load(tmp_path)              # the saved files pass every check
    moved = loaded.candidate(m00)
    assert (moved.exclusion_code, moved.duplicate_of) == (Code.E6, m11)
    entry = [e for e in loaded.log_entries() if e["action"] == "exclude_after_read"][-1]
    assert entry["repointed"] == [{"candidate_id": m00, "old_duplicate_of": m05,
                                   "new_duplicate_of": m11}]
    first = loaded.first_decisions()[m00]         # the first decision stays (D19)
    assert (first["exclusion_code"], first["duplicate_of"]) == ("E6", m05)


def test_exclude_after_read_refuses_a_link_that_moves_a_record(reg, tmp_path):
    reg.import_candidates("Q0001", records(12, 1))
    register(reg, {})
    m00, m05, q00 = (reg.candidate(s).candidate_id for s in ("m00", "m05", "q00"))
    reg.apply_screening([{"candidate_id": m00, "exclusion_code": "E6", "duplicate_of": m05}])
    screen_all(reg)
    rank_main(reg)
    before = snapshot(tmp_path)
    with pytest.raises(RegistryError, match="another meeting or period"):
        reg.exclude_after_read(m05, "E6", duplicate_of=q00)   # q00 would join a main-period story
    assert snapshot(tmp_path) == before
    assert reg.candidate(m00).duplicate_of == m05 and reg.candidate(q00).period.value == "quiet"


def test_unranked_candidate_cannot_get_a_document(reg, tmp_path):
    reg.import_candidates("Q0001", records(1))
    register(reg, {})
    with pytest.raises(RegistryError, match="only ranked rows"):
        reg.add_document("m00")
    assert reg.documents == []


def test_a_ranked_story_needs_a_registered_body(reg, tmp_path):
    reg.import_candidates("Q0001", records(2))
    screen_all(reg)
    rank_main(reg)
    with pytest.raises(RegistryError, match="no registered body"):
        reg.add_document("m00")


def test_add_documents_registers_a_whole_meeting(reg, tmp_path):
    reg.import_candidates("Q0001", records(12, 2))
    register(reg, {})
    screen_all(reg)
    reg.rank_meeting(M)
    docs = reg.add_documents(M)
    assert len(docs) == 14 and reg.to_download(M) == []      # main 10 + 2 reserve, quiet 2
    Registry.load(tmp_path, check_files=True)


def test_documents_follow_their_text_after_reprepare(reg, tmp_path, monkeypatch):
    import registry.store as store
    reg.import_candidates("Q0001", records(1))
    register(reg, {})
    screen_all(reg)
    reg.rank_meeting(M)
    d = reg.add_document("m00")
    monkeypatch.setattr(store, "cleaning_version", lambda: "0123456789ab")
    monkeypatch.setattr(store.story_text, "SCREENING_WORDS", 5)
    reg2 = Registry.load(tmp_path, allow_stale_cleaning=True)
    reg2.reprepare()
    assert reg2.documents[0].word_count == d.word_count     # the body's words did not change
    Registry.load(tmp_path, check_files=True)


# --- polls -------------------------------------------------------------------------

def test_poll_rules(reg, tmp_path):
    p = reg.add_poll(M, poll_body(tmp_path, "poll1"), NOW, "poll1", "ECB to cut - Reuters poll",
                     ts("2025-04-11T10:00:00Z"), n_hike=0, n_hold=5, n_cut=65)
    assert (p.modal.value, p.n_respondents, p.in_quiet_period) == ("cut", 70, True)
    with pytest.raises(RegistryError):
        reg.record_no_poll(M)  # one poll row per meeting
    with pytest.raises(RegistryError):  # published on decision day
        reg.add_poll("2025-06-05", poll_body(tmp_path, "poll2"), NOW, "poll2", "h", ts("2025-06-05T10:00:00Z"),
                     n_hike=0, n_hold=1, n_cut=2)
    assert not (tmp_path / "corpus" / "polls" / "2025-06-05.html").exists()
    with pytest.raises(ValueError):
        PollRow.model_validate({"meeting_id": M, "poll_status": "none", "n_cut": 3})


def _poll(reg, tmp_path, **kw):
    return reg.add_poll(M, poll_body(tmp_path, "poll1"), NOW, "poll1", "Invented poll",
                        ts("2025-04-11T10:00:00Z"), **{"n_hike": None, "n_hold": None, "n_cut": None, **kw})


@pytest.mark.parametrize("kw, modal, n", [
    (dict(n_hike=0, n_hold=5, n_cut=65), "cut", 70),                     # all three: the sum
    (dict(n_hike=0, n_hold=5, n_cut=65, respondents=72), "cut", 72),     # all three, a stated total
    (dict(n_hike=10, n_hold=10, n_cut=0), "tie", 20),                    # the tie rule, as before
    (dict(n_cut=40, respondents=70), "cut", 70),                          # one count, over half
    (dict(n_hold=30, n_cut=36, respondents=70), "cut", 70),               # two counts
    (dict(majority="hold", note="majority stated, no counts"), "hold", None),
])
def test_add_poll_stores_unstated_counts_empty_with_its_modal(reg, tmp_path, kw, modal, n):
    p = _poll(reg, tmp_path, **kw)
    assert (p.modal.value, p.n_respondents) == (modal, n)
    stated = {k: kw.get(k) for k in ("n_hike", "n_hold", "n_cut")}
    assert {k: getattr(p, k) for k in stated} == stated                  # None, never 0
    [row] = Registry.load(tmp_path, check_files=True).polls               # reloads: empty stays empty
    assert {k: getattr(row, k) for k in stated} == stated and row.modal.value == modal
    with (tmp_path / "registry" / "polls.csv").open(newline="") as fh:
        [csv_row] = list(csv.DictReader(fh))
    assert [csv_row[k] for k in stated if kw.get(k) is None] == [""] * sum(v is None for v in stated.values())


@pytest.mark.parametrize("kw, message", [
    (dict(n_cut=35, respondents=70), "more than half"),                   # exactly half
    (dict(n_cut=40), "total the story states"),                           # partial, no total
    (dict(n_hold=50, n_cut=40, respondents=70), "exceed"),
    (dict(), "needs the majority"),
    (dict(majority="hold"), "needs a note"),
    (dict(majority="cut", n_cut=40, respondents=70, note="x"), "no counts"),
])
def test_add_poll_refuses_a_poll_without_a_modal_outcome(reg, tmp_path, kw, message):
    with pytest.raises(RegistryError, match=message):
        _poll(reg, tmp_path, **kw)
    assert not reg.polls and not (tmp_path / "corpus" / "polls" / f"{M}.html").exists()


def test_a_poll_row_whose_modal_does_not_follow_its_counts_is_invalid():
    base = {"meeting_id": M, "poll_status": "found", "story_id": "s", "headline": "h",
            "published_at_utc": "2025-04-11T10:00:00Z", "in_quiet_period": True,
            "retrieved_at_utc": "2025-04-11T10:00:00Z", "raw_path": f"corpus/polls/{M}.html",
            "sha256": "0" * 64}
    PollRow.model_validate({**base, "n_cut": 40, "n_respondents": 70, "modal": "cut"})
    for bad in ({"n_cut": 40, "n_respondents": 70, "modal": "hold"},
                {"n_cut": 30, "n_respondents": 70, "modal": "cut"},
                {"modal": "cut"}):                                         # majority only, no note
        with pytest.raises(ValueError):
            PollRow.model_validate({**base, **bad})


def test_poll_note_appends_logs_old_and_new_and_changes_nothing_else(reg, tmp_path):
    _poll(reg, tmp_path, n_cut=40, respondents=70, note="first note")
    before = Registry.load(tmp_path).polls[0].model_dump()
    files = {f: (tmp_path / "registry" / f).read_bytes() for f in ("candidates.csv", "documents.csv")}
    assert registry_cli.main(["--root", str(tmp_path), "poll-note", "--meeting", M,
                              "--append", "passed over: C1 (other question)"]) == 0
    [p] = Registry.load(tmp_path, check_files=True).polls
    assert p.note == "first note; passed over: C1 (other question)"
    assert {k: v for k, v in p.model_dump().items() if k != "note"} == \
        {k: v for k, v in before.items() if k != "note"}
    assert files == {f: (tmp_path / "registry" / f).read_bytes() for f in files}
    e = Registry.load(tmp_path).log_entries()[-1]
    assert (e["action"], e["meeting_id"], e["old_note"], e["new_note"]) == (
        "poll_note", M, "first note", "first note; passed over: C1 (other question)")
    with pytest.raises(RegistryError, match="no poll row"):
        reg.append_poll_note("2025-06-05", "x")
    with pytest.raises(RegistryError, match="text"):
        Registry.load(tmp_path).append_poll_note(M, " ")


def test_add_poll_cli_takes_partial_counts_and_the_majority(reg, tmp_path):
    reg.import_candidates("Q0001", records(1))
    poll_body(tmp_path, "poll1")
    from registry.schema import document_id_for
    root = ["--root", str(tmp_path)]
    common = ["add-poll", "--meeting", M, "--story", "poll1", "--headline", "Invented poll",
              "--published", "2025-04-11T10:00:00Z",
              "--file", f"corpus/poll_bodies/{document_id_for('poll1')}.html"]
    with pytest.raises(SystemExit):
        registry_cli.main(root + common + ["--majority", "tie"])
    import registry.store as store_mod
    orig = store_mod.last_poll_request
    store_mod.last_poll_request = lambda r, s: {"outcome": "ok", "time": "2025-04-12T00:00:00Z"}
    try:
        assert registry_cli.main(root + common + ["--cut", "40", "--respondents", "70"]) == 0
    finally:
        store_mod.last_poll_request = orig
    [p] = Registry.load(tmp_path).polls
    assert (p.n_cut, p.n_hold, p.n_hike, p.n_respondents, p.modal.value) == (40, None, None, 70, "cut")


# --- the guarantee: nothing invalid is written ------------------------------------

def test_failed_command_writes_nothing(reg, tmp_path):
    reg.import_candidates("Q0001", records(2))
    before = snapshot(tmp_path)
    with pytest.raises(RegistryError):
        reg.apply_screening([
            {"candidate_id": reg.candidate("m00").candidate_id, "doc_type": "news"},
            {"candidate_id": reg.candidate("m01").candidate_id, "exclusion_code": "E8"}])
    assert snapshot(tmp_path) == before
    assert reg.candidate("m00").status is Status.unscreened


def test_hand_edit_is_rejected_on_load(reg, tmp_path):
    reg.import_candidates("Q0001", records(1))
    path = tmp_path / "registry" / "candidates.csv"
    path.write_text(path.read_text(encoding="utf-8").replace(",unscreened,", ",selected,"),
                    encoding="utf-8")
    with pytest.raises(RegistryError):
        Registry.load(tmp_path)


def test_query_hits_bound_candidates(reg):
    with pytest.raises(RegistryError):
        reg.import_candidates("Q0001", records(41))


# --- command line ----------------------------------------------------------------------

def _fill_sheet(sheet: Path, decisions: dict[str, dict[str, str]]) -> None:
    with sheet.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        row.update(decisions.get(row["candidate_id"], {}))
    with sheet.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def test_cli_round_trip(tmp_path, capsys):
    root = ["--root", str(tmp_path)]
    assert registry_cli.main(root + ["init"]) == 0
    assert registry_cli.main(root + [
        "add-query", "--meeting", M, "--method", "app", "--query-text", "ECB",
        "--from", "2025-03-06", "--to", "2025-04-17", "--date-zone", "Europe/Lisbon",
        "--hits", "5", "--tool-version", "test", "--run-at", "2025-11-03T10:00:00Z"]) == 0
    hits = tmp_path / "hits.csv"
    hits.write_text("story_id,headline,lead,published,word_count\n"
                    'a,ECB seen cutting,"FRANKFURT, March 20 (Reuters) - Policymakers\n see room to cut",2025-03-20 10:00,450\n'
                    "b,ECB alert,,2025-03-21 10:00,12\n", encoding="utf-8")
    assert registry_cli.main(root + ["import-candidates", str(hits), "--query", "Q0001",
                                     "--tz", "Europe/Lisbon"]) == 0
    sheet = tmp_path / "screening.csv"
    # A search run by hand has no stored bodies: the screening gate (D6)
    # refuses, and the override is logged.
    with pytest.raises(SystemExit, match="no stored body"):
        registry_cli.main(root + ["export-screening", "--meeting", M, "--out", str(sheet)])
    assert registry_cli.main(root + ["export-screening", "--meeting", M, "--out", str(sheet),
                                     "--before-text-run-complete", "app search, no bodies"]) == 0
    import json
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert (entry["action"], entry["reason"], entry["candidates_without_text"]) == \
        ("screening_gate_override", "app search, no bodies", 2)
    with sheet.open(encoding="utf-8-sig", newline="") as fh:
        first = next(csv.DictReader(fh))
    assert first["lead"] == "FRANKFURT, March 20 (Reuters) - Policymakers see room to cut"

    # The 12-word item typed as news must be refused, and nothing applied.
    _fill_sheet(sheet, {"C00001": {"doc_type": "preview"}, "C00002": {"doc_type": "news"}})
    assert registry_cli.main(root + ["apply-screening", str(sheet)]) == 1
    assert "word_count 12" in capsys.readouterr().err
    assert Registry.load(tmp_path).candidate("C00001").status is Status.unscreened

    _fill_sheet(sheet, {"C00002": {"doc_type": "", "exclusion_code": "E5"}})
    assert registry_cli.main(root + ["apply-screening", str(sheet)]) == 0
    reg = Registry.load(tmp_path)
    assert reg.candidate("C00001").status is Status.eligible
    assert reg.candidate("C00002").exclusion_code is Code.E5
    assert registry_cli.main(root + ["validate", "--check-files"]) == 0


# --- lead paragraph -------------------------------------------------------------------

def test_lead_is_stored_on_one_line(reg):
    reg.import_candidates("Q0001", [{
        "story_id": "L1", "headline": "PREVIEW-ECB set to cut",
        "lead": "  FRANKFURT, April 9 (Reuters) -\n\nThe ECB is   set to cut rates  ",
        "published_at_utc": ts("2025-04-02T09:00:00Z")}])
    assert reg.candidate("L1").lead == "FRANKFURT, April 9 (Reuters) - The ECB is set to cut rates"
    reloaded = Registry.load(reg.root)
    assert reloaded.candidate("L1").lead == reg.candidate("L1").lead


def test_lead_is_optional_and_empty_reads_as_none(reg):
    reg.import_candidates("Q0001", [{"story_id": "L2", "headline": "h", "lead": "   ",
                                     "published_at_utc": ts("2025-04-02T09:00:00Z")}])
    assert reg.candidate("L2").lead is None


def test_overlong_lead_is_refused(reg, tmp_path):
    before = snapshot(tmp_path)
    with pytest.raises(RegistryError, match="lead"):
        reg.import_candidates("Q0001", [{"story_id": "L3", "headline": "h",
                                         "lead": "word " * 700,
                                         "published_at_utc": ts("2025-04-02T09:00:00Z")}])
    assert snapshot(tmp_path) == before


def test_add_poll_uses_the_body_the_poll_stage_stored(reg, tmp_path):
    import json
    from registry.schema import document_id_for
    story = "urn:newsml:newsroom:2025:nPOLL00002:0"
    body = tmp_path / "corpus" / "poll_bodies" / f"{document_id_for(story)}.html"
    body.parent.mkdir(parents=True)
    body.write_text("<p>Invented poll text.</p>", encoding="utf-8")
    with pytest.raises(RegistryError, match="no successful poll request"):
        reg.add_poll(M, None, None, story, "Invented poll", ts("2025-04-08T10:00:00Z"),
                     n_hike=0, n_hold=10, n_cut=50)
    (tmp_path / "retrieval").mkdir()
    (tmp_path / "retrieval" / "fetch_log.jsonl").write_text(json.dumps(
        {"kind": "poll", "stage": "body", "outcome": "ok", "story_id": story,
         "time": "2025-11-04T09:00:00.500Z", "meeting_id": M}) + "\n")
    p = reg.add_poll(M, None, None, story, "Invented poll", ts("2025-04-08T10:00:00Z"),
                     n_hike=0, n_hold=10, n_cut=50)
    assert p.raw_path == f"corpus/polls/{M}.html" and p.modal.value == "cut"
    assert (tmp_path / p.raw_path).read_bytes() == body.read_bytes()      # copied unchanged
    assert p.retrieved_at_utc == ts("2025-11-04T09:00:00Z")
    with pytest.raises(RegistryError, match="no stored poll body"):
        reg.add_poll("2024-06-06", None, None, "urn:newsml:newsroom:2024:nNONE00001:0", "h",
                     ts("2024-05-20T10:00:00Z"), n_hike=0, n_hold=1, n_cut=0)


def test_a_documents_file_with_the_old_column_name_still_loads(reg, tmp_path):
    path = tmp_path / "registry" / "documents.csv"
    header = path.read_text().splitlines()[0]
    assert header.endswith(",coding_text_sha256")
    path.write_text(header.replace("coding_text_sha256", "canonical_sha256") + "\n")
    reg2 = Registry.load(tmp_path)                      # read with the new name
    reg2.save("test", {})
    assert path.read_text().splitlines()[0] == header   # rewritten on the next save


def test_add_documents_to_rank_registers_beyond_the_reserve(reg, tmp_path):
    reg.import_candidates("Q0001", records(22, 3))
    register(reg, {})
    screen_all(reg)
    reg.rank_meeting(M)
    reg.add_documents(M)                                        # 10 + 5 main, 3 quiet
    assert len(reg.documents) == 18
    added = reg.add_documents(M, to_rank=20)                    # main ranks 16-20
    assert sorted(d.rank for d in added) == [16, 17, 18, 19, 20]
    assert {d.selection.value for d in added} == {"other"}
    assert reg.add_documents(M, to_rank=20) == []               # nothing left to 20
    Registry.load(tmp_path, check_files=True)


def test_add_listed_documents_registers_the_listed_stories_with_one_note(reg, tmp_path):
    reg.import_candidates("Q0001", records(22, 3))
    register(reg, {})
    screen_all(reg)
    reg.rank_meeting(M)
    reg.add_documents(M)                                        # 10 + 5 main, 3 quiet
    by_rank = {c.rank: c.candidate_id for c in reg.candidates if c.period and c.period.value == "main"}
    added = reg.add_listed_documents([by_rank[17], by_rank[16]], "volume control (D7, D9)")
    assert sorted(d.rank for d in added) == [16, 17] and {d.selection.value for d in added} == {"other"}
    e = reg.log_entries()[-1]
    assert e["action"] == "add_documents" and e["note"] == "volume control (D7, D9)"
    assert e["candidate_ids"] == [by_rank[17], by_rank[16]] and e["added"] == 2
    n = len(reg.documents)
    with pytest.raises(RegistryError, match="already registered"):  # refused as a whole
        reg.add_listed_documents([by_rank[18], by_rank[16]], "x")
    reg.exclude_after_read(by_rank[19], "E3", "invented")
    with pytest.raises(RegistryError, match="not excluded"):
        reg.add_listed_documents([by_rank[19]], "x")
    assert len(Registry.load(tmp_path).documents) == n
    Registry.load(tmp_path, check_files=True)


def test_a_review_is_logged_and_listed(reg, tmp_path, capsys):
    reg.import_candidates("Q0001", records(2))
    entry = reg.log_review("stale_e6", ["C00001"], "still a version of C00002; E6 kept",
                           "no_change")
    assert entry["cause"] == "no_change"
    assert [r["ids"] for r in Registry.load(tmp_path).reviews()] == [["C00001"]]
    for bad in (dict(subject="other"), dict(cause="maybe"), dict(finding=" "), dict(ids=["C09999"])):
        args = {"subject": "section11", "ids": ["C00001"], "finding": "content", "cause": "content",
                **bad}
        with pytest.raises(RegistryError):
            reg.log_review(**args)
    root = ["--root", str(tmp_path)]
    assert registry_cli.main(root + ["log-review", "--subject", "over_strip", "--ids", "m00",
                                     "--finding", "byline only", "--cause", "no_change"]) == 0
    assert registry_cli.main(root + ["reviews", "--subject", "over_strip"]) == 0
    assert "1 review(s)" in capsys.readouterr().out


def test_a_first_publication_review_is_logged_and_listed(reg, tmp_path, capsys):
    reg.import_candidates("Q0001", records(2))
    root = ["--root", str(tmp_path)]
    assert registry_cli.main(root + ["log-review", "--subject", "first_publication", "--ids", "C00001",
                                     "C00002", "--finding", "firstCreated more than 3 days before; "
                                     "rule stands", "--cause", "no_change"]) == 0
    [r] = Registry.load(tmp_path).reviews()
    assert (r["subject"], r["ids"], r["cause"]) == ("first_publication", ["C00001", "C00002"], "no_change")
    assert registry_cli.main(root + ["reviews", "--subject", "first_publication"]) == 0
    assert "1 review(s)" in capsys.readouterr().out


def test_every_screening_decision_is_logged_and_the_first_kept(reg, tmp_path):
    reg.import_candidates("Q0001", records(3))
    m0, m1 = reg.candidate("m00").candidate_id, reg.candidate("m01").candidate_id
    reg.apply_screening([{"candidate_id": m0, "doc_type": "news"},
                         {"candidate_id": m1, "exclusion_code": "E3"}])
    reg.apply_screening([{"candidate_id": m0, "doc_type": "preview"}])     # decided again
    first = Registry.load(tmp_path).first_decisions()
    assert (first[m0]["doc_type"], first[m1]["exclusion_code"]) == ("news", "E3")
    assert reg.candidate(m0).doc_type.value == "preview"                    # the current state
    assert set(first) == {m0, m1} and first[m0]["at_utc"].endswith("Z")


def test_an_applied_sheet_is_logged_with_its_hash(tmp_path):
    import hashlib, json
    root = ["--root", str(tmp_path)]
    registry_cli.main(root + ["init"])
    registry_cli.main(root + ["add-query", "--meeting", M, "--method", "app", "--query-text", "ECB",
                              "--from", "2025-03-07", "--to", "2025-04-16", "--date-zone",
                              "Europe/Berlin", "--hits", "1", "--tool-version", "test",
                              "--run-at", "2025-11-03T10:00:00Z"])
    hits = tmp_path / "hits.csv"
    hits.write_text("story_id,headline,published\na,Invented,2025-03-20T10:00:00Z\n")
    registry_cli.main(root + ["import-candidates", str(hits), "--query", "Q0001"])
    sheet = tmp_path / "sheet.csv"
    sheet.write_text("candidate_id,doc_type,exclusion_code,duplicate_of,note\nC00001,,E3,,\n")
    assert registry_cli.main(root + ["apply-screening", str(sheet)]) == 0
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert entry["sheet_sha256"] == hashlib.sha256(sheet.read_bytes()).hexdigest()
    assert entry["decisions"] == [{"candidate_id": "C00001", "doc_type": None,
                                   "exclusion_code": "E3", "duplicate_of": None}]
