"""Tests for ranking (D7) and finding story versions (D6). Run: pytest -q"""

import csv
import hashlib
from datetime import datetime, timedelta, timezone

import pytest

import registry_cli
from registry import ranking
from registry.schema import CandidateRow, Status
from registry.store import Registry, RegistryError

M = "2025-04-17"
NOW = datetime(2025, 11, 3, 10, 0, tzinfo=timezone.utc)


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def row(cid: str, story: str, doc_type="news", published="2025-03-20T09:00:00Z",
        headline=None, lead=None, chain=None) -> CandidateRow:
    return CandidateRow.model_validate({
        "candidate_id": cid, "query_id": "Q0001", "story_id": story,
        "headline": headline or f"headline {story}", "lead": lead, "chain_id": chain,
        "published_at_utc": published, "first_published_at_utc": published,
        "meeting_id": M, "period": "main", "status": "eligible", "doc_type": doc_type})


# --- rank() -----------------------------------------------------------------------

def test_priority_first_then_hash_order():
    rows = [row(f"C{i:05d}", f"s{i}", "preview" if i in (3, 7) else "news") for i in range(1, 13)]
    order = ranking.rank(rows, M, "main")
    assert {r.story_id for r in order[:2]} == {"s3", "s7"}
    keys = [ranking.order_key(M, "main", r.story_id) for r in order[2:]]
    assert keys == sorted(keys)


def test_order_key_is_plain_sha256():
    expected = hashlib.sha256(b"23:2025-04-17:main:urn:story:1").hexdigest()
    assert ranking.order_key(M, "main", "urn:story:1") == expected


def test_rank_ignores_input_order_and_is_stable_under_removal():
    rows = [row(f"C{i:05d}", f"s{i}") for i in range(1, 21)]
    a = [r.story_id for r in ranking.rank(rows, M, "main")]
    b = [r.story_id for r in ranking.rank(list(reversed(rows)), M, "main")]
    assert a == b
    removed = [r for r in rows if r.story_id != a[4]]
    c = [r.story_id for r in ranking.rank(removed, M, "main")]
    assert c == [s for s in a if s != a[4]]  # nobody else moves


def test_order_differs_by_meeting_and_period():
    rows = [row(f"C{i:05d}", f"s{i}") for i in range(1, 21)]
    a = [r.story_id for r in ranking.rank(rows, M, "main")]
    assert a != [r.story_id for r in ranking.rank(rows, M, "quiet")]
    assert a != [r.story_id for r in ranking.rank(rows, "2025-06-05", "main")]


# --- version grouping ----------------------------------------------------------------

@pytest.mark.parametrize("headline, stem", [
    ("UPDATE 2-ECB's Lane says inflation on track", "ecb's lane says inflation on track"),
    ("REFILE-UPDATE 1-ECB's Lane says inflation on track", "ecb's lane says inflation on track"),
    ("CORRECTED (OFFICIAL)-ECB  holds rates", "ecb holds rates"),
    ("RPT-ECB set to cut", "ecb set to cut"),
    ("PREVIEW-ECB set to cut", "preview-ecb set to cut"),   # type markers stay
])
def test_headline_stem(headline, stem):
    assert ranking.headline_stem(headline) == stem


def test_same_story_tests():
    lead = "FRANKFURT, April 3 (Reuters) - " + " ".join(f"w{i}" for i in range(40))
    a = row("C00001", "a", headline="ECB's Lane says X", published="2025-04-03T09:00:00Z")
    b = row("C00002", "b", headline="UPDATE 1-ECB's Lane says X", published="2025-04-03T11:00:00Z")
    assert ranking.same_story(a, b).startswith("test 2")
    c = row("C00003", "c", headline="Different", lead=lead, published="2025-04-03T09:00:00Z")
    d = row("C00004", "d", headline="Rewritten headline", lead=lead + " more", published="2025-04-04T09:00:00Z")
    assert ranking.same_story(c, d).startswith("test 3")
    far = row("C00005", "e", headline="ECB's Lane says X", published="2025-04-08T09:00:00Z")
    assert ranking.same_story(a, far) is None              # more than three days apart
    # Test 1: an equal chain ID is enough, at any time distance.
    x1 = row("C00006", "x1", headline="One", chain="ch1", published="2025-04-01T09:00:00Z")
    x2 = row("C00007", "x2", headline="Two", chain="ch1", published="2025-04-20T09:00:00Z")
    assert ranking.same_story(x1, x2).startswith("test 1")
    # A different chain ID is not a reason to stop: tests 2 and 3 still apply.
    y1 = row("C00008", "y1", headline="Same", chain="ch2", published="2025-04-03T09:00:00Z")
    y2 = row("C00009", "y2", headline="UPDATE 1-Same", chain="ch3", published="2025-04-03T10:00:00Z")
    assert ranking.same_story(y1, y2).startswith("test 2")
    z1 = row("C00010", "z1", headline="First", lead=lead, chain="ch4", published="2025-04-03T09:00:00Z")
    z2 = row("C00011", "z2", headline="Other", lead=lead, chain="ch5", published="2025-04-03T12:00:00Z")
    assert ranking.same_story(z1, z2).startswith("test 3")
    # Different chain IDs and nothing else in common: not versions.
    w = row("C00012", "w", headline="Unrelated", chain="ch6", published="2025-04-03T09:30:00Z")
    assert ranking.same_story(y1, w) is None


def test_recurring_templates_count_for_neither_test_2_nor_test_3():
    assert ranking.RECURRING_DAYS == 4   # 72 hours touch at most 4 calendar days
    lead = " ".join(f"boiler{i}" for i in range(40))
    def daily(n, headline, lead=None):
        return [row(f"C{i:05d}", f"d{i}", headline=headline, lead=lead,
                    published=f"2025-04-{1 + i:02d}T09:00:00Z") for i in range(n)]
    four, five = daily(4, "DIARY-Top events"), daily(5, "DIARY-Top events")
    assert ranking.same_story(four[0], four[1], ranking.recurring_templates(four)).startswith("test 2")
    rec = ranking.recurring_templates(five)
    assert "diary-top events" in rec.stems
    assert ranking.same_story(five[0], five[1], rec) is None
    # The same boilerplate opening under different headlines: test 3 is blocked too.
    boiler = [row(f"C{i:05d}", f"b{i}", headline=f"Diary {i}", lead=lead,
                  published=f"2025-04-{1 + i:02d}T09:00:00Z") for i in range(5)]
    rec = ranking.recurring_templates(boiler)
    assert rec.prefixes and ranking.same_story(boiler[0], boiler[1], rec) is None
    assert ranking.same_story(boiler[0], boiler[1]).startswith("test 3")   # without the rule


def test_recurring_templates_are_judged_across_meetings(reg):
    # A daily series: 7 days in the quiet period of 2025-04-17, then 2 days
    # in the next meeting's main window (2025-06-05). Judged per meeting, the
    # 2 days would look like a short burst and be paired as versions.
    days = [f"2025-04-{d:02d}" for d in (10, 11, 12, 13, 14, 15, 16, 18, 19)]
    reg.import_candidates("Q0001", [{"story_id": f"diary{i}", "headline": "DIARY-Top Economic Events",
                                     "published_at_utc": ts(f"{d}T06:00:00Z")}
                                    for i, d in enumerate(days)])
    assert {c.meeting_id.isoformat() for c in reg.candidates} == {"2025-04-17", "2025-06-05"}
    assert reg.version_proposals("2025-06-05") == []
    assert reg.version_proposals(M) == []


def test_lead_start_of_stored_lead_is_the_dedup_prefix():
    from registry import story_text
    assert ranking.LEAD_WORDS == story_text.DEDUP_WORDS
    html = ('<div><p class="tr-advisory">Adds quotes</p><p class="tr-by">By A Writer</p>'
            '<p class="tr-story-p1"><span class="tr-dateline">FRANKFURT, March 3</span>'
            '<span class="tr-dl-sep"> (Reuters) - </span>'
            + " ".join(f"word{i}" for i in range(200)) + "</p></div>")
    s = story_text.parse_story(html)
    c = row("C00001", "s1", lead=s["screening_text"])   # as the import stores it
    assert ranking.lead_start(c.lead) == s["dedup_prefix"]
    assert len(s["dedup_prefix"].split()) == story_text.DEDUP_WORDS


# --- in the registry -------------------------------------------------------------------

@pytest.fixture
def reg(tmp_path) -> Registry:
    r = Registry.init(tmp_path)
    r.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-06",
                date_to="2025-04-17", date_zone="Europe/Lisbon", run_at_utc=NOW, hits=60,
                tool_version="test")
    return r


def import_and_screen(reg: Registry, n_main: int, n_quiet: int = 0, previews=()):
    base_m, base_q = ts("2025-03-10T09:00:00Z"), ts("2025-04-11T09:00:00Z")
    recs = [{"story_id": f"m{i:02d}", "headline": f"main {i}",
             "published_at_utc": base_m + timedelta(hours=6 * i)} for i in range(n_main)]
    recs += [{"story_id": f"q{i:02d}", "headline": f"quiet {i}",
              "published_at_utc": base_q + timedelta(hours=6 * i)} for i in range(n_quiet)]
    reg.import_candidates("Q0001", recs)
    reg.apply_screening([{"candidate_id": c.candidate_id,
                          "doc_type": "preview" if c.story_id in previews else "news"}
                         for c in reg.candidates])


def test_rank_meeting_sets_both_periods(reg):
    import_and_screen(reg, 18, 12, previews={"m05", "q03"})
    done = reg.rank_meeting(M)
    assert len(done["main"]) == 18 and len(done["quiet"]) == 12
    main = sorted((c for c in reg.candidates if c.period.value == "main"), key=lambda c: c.rank)
    quiet = sorted((c for c in reg.candidates if c.period.value == "quiet"), key=lambda c: c.rank)
    assert main[0].story_id == "m05" and quiet[0].story_id == "q03"
    assert [c.status for c in main].count(Status.reserve) == 5
    assert [c.status for c in quiet].count(Status.reserve) == 0
    assert [c.status for c in quiet].count(Status.selected) == 10
    # The stored order is what rank() gives, so anyone can recompute it.
    assert [c.candidate_id for c in main] == [
        r.candidate_id for r in ranking.rank([c for c in main], M, "main")]


def test_rank_meeting_refuses_unfinished_screening_and_reranking(reg):
    reg.import_candidates("Q0001", [{"story_id": "a", "headline": "h",
                                     "published_at_utc": ts("2025-03-20T09:00:00Z")}])
    with pytest.raises(RegistryError, match="screening is not complete"):
        reg.rank_meeting(M)
    reg.apply_screening([{"candidate_id": "C00001", "doc_type": "news"}])
    reg.rank_meeting(M)
    with pytest.raises(RegistryError, match="already ranked"):
        reg.rank_meeting(M)


def test_to_download_lists_selected_and_reserve(reg, tmp_path):
    import_and_screen(reg, 17, 12)
    reg.rank_meeting(M)
    todo = reg.to_download(M)
    assert sum(c.period.value == "main" for c in todo) == 15
    assert sum(c.period.value == "quiet" for c in todo) == 10
    from test_registry import register
    register(reg, {})
    reg.add_document(todo[0].candidate_id)
    assert len(reg.to_download(M)) == 24


def test_version_proposals_are_shown_not_prefilled(reg, tmp_path, capsys):
    reg.import_candidates("Q0001", [
        {"story_id": "v1", "headline": "ECB's Lane says inflation on track",
         "published_at_utc": ts("2025-04-03T09:00:00Z")},
        {"story_id": "v2", "headline": "UPDATE 1-ECB's Lane says inflation on track",
         "published_at_utc": ts("2025-04-03T11:40:00Z")},
        {"story_id": "other", "headline": "ECB's Schnabel speaks",
         "published_at_utc": ts("2025-04-03T10:00:00Z")}])
    from test_registry import register
    register(reg, {s: f"<p>{' '.join(f'{s}word{i}' for i in range(120))}</p>"
                   for s in ("v1", "v2", "other")})                 # distinct texts
    proposals = reg.version_proposals(M)
    assert [(p.candidate_id, p.keep) for p in proposals] == [("C00001", "C00002")]
    sheet = tmp_path / "sheet.csv"
    registry_cli.main(["--root", str(tmp_path), "export-screening", "--meeting", M,
                       "--out", str(sheet)])
    assert "1 rows have a proposed version" in capsys.readouterr().out
    reader = csv.DictReader(sheet.open(encoding="utf-8-sig"))
    assert not registry_cli.SHEET_FORBIDDEN & set(reader.fieldnames)   # no RIC or subject codes
    rows = {r["candidate_id"]: r for r in reader}
    # The proposal is shown, read-only; the decision is left empty.
    v1 = rows["C00001"]
    assert (v1["proposed_duplicate_of"], v1["proposal_test"]) == ("C00002", "test 2: same headline")
    assert (v1["exclusion_code"], v1["duplicate_of"], v1["note"]) == ("", "", "")

    def apply(rows):
        with sheet.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(next(iter(rows.values())).keys()))
            w.writeheader()
            w.writerows(rows.values())
        assert registry_cli.main(["--root", str(tmp_path), "apply-screening", str(sheet)]) == 0
        return Registry.load(tmp_path)

    def last_outcomes():
        import json
        log = (tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()
        return json.loads(log[-1])["version_outcomes"]

    # Applied unchanged, the sheet decides nothing: there is no default.
    assert all(c.status is Status.unscreened for c in apply(rows).candidates)
    assert last_outcomes() == {"undecided": 1}
    # Entering E6 alone confirms; the kept version comes from the proposal.
    v1["exclusion_code"] = "E6"
    for cid in ("C00002", "C00003"):
        rows[cid]["doc_type"] = "news"
    loaded = apply(rows)
    assert (loaded.candidate("C00001").exclusion_code.value,
            loaded.candidate("C00001").duplicate_of) == ("E6", "C00002")
    assert last_outcomes() == {"confirmed": 1}
    assert loaded.version_proposals(M) == []


def test_unmarked_versions_are_warned(reg):
    reg.import_candidates("Q0001", [
        {"story_id": "v1", "headline": "ECB's Lane says X", "published_at_utc": ts("2025-04-03T09:00:00Z")},
        {"story_id": "v2", "headline": "UPDATE 1-ECB's Lane says X", "published_at_utc": ts("2025-04-03T11:00:00Z")}])
    reg.apply_screening([{"candidate_id": "C00001", "doc_type": "news"},
                         {"candidate_id": "C00002", "doc_type": "news"}])
    assert any("earlier version" in w for w in reg.warnings())


def version_chain(reg, first, second, kept_headline, lead=None):
    """Two early versions the D6 tests pair, and a later rewrite they do not
    find: the kept version. The 2025-04-17 bond reports, with invented text."""
    reg.import_candidates("Q0001", [
        {"story_id": "early", "headline": first, "lead": lead,
         "published_at_utc": ts("2025-04-03T04:28:00Z")},
        {"story_id": "repeat", "headline": second, "lead": lead,
         "published_at_utc": ts("2025-04-03T05:13:00Z")},
        {"story_id": "kept", "headline": kept_headline,
         "published_at_utc": ts("2025-04-03T10:09:00Z")}])
    [p] = reg.version_proposals(M, include_ranked=True)
    assert (p.candidate_id, p.keep) == ("C00001", "C00002")
    return p


def version_warnings(reg):
    from registry.endcheck import end_of_window_check
    from registry.endcheck import Level
    w12 = [f.message for f in end_of_window_check(reg, [M]).of(Level.WARN) if f.check == "W12"]
    return [w for w in reg.warnings() if "earlier version" in w], w12


@pytest.mark.parametrize("first, second, lead, test", [
    # An RPT repeat of the first version (test 2).
    ("Yields fall, markets boost bets", "RPT-Yields fall, markets boost bets", None, "test 2"),
    # A reworded headline over the same opening (test 3); the coder named a
    # later version instead of the proposed one.
    ("Area yields jump, bets scaled back", "Zone yields jump, bets scaled back",
     " ".join(f"w{i}" for i in range(40)), "test 3"),
])
def test_e6_of_the_same_kept_version_is_settled(reg, first, second, lead, test):
    p = version_chain(reg, first, second, "Bond yields later rewritten", lead)
    assert test in p.reason
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"}])
    assert reg.kept_version("C00001") == reg.kept_version("C00002") == "C00003"
    assert version_warnings(reg) == ([], [])
    assert reg.unsettled_version_proposals(M) == []          # rank and export-screening


def test_rank_prints_no_warning_for_a_settled_chain(reg, tmp_path, capsys):
    version_chain(reg, "Yields fall", "RPT-Yields fall", "Bond yields later rewritten")
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"}])
    assert registry_cli.main(["--root", str(tmp_path), "rank", "--meeting", M]) == 0
    out = capsys.readouterr().out
    assert "ranked: main 1" in out and "earlier version" not in out


def test_stale_e6_skips_e6_of_the_kept_version_whose_proposed_version_is_e6_of_it_too(reg):
    version_chain(reg, "Yields fall", "RPT-Yields fall", "Bond yields later rewritten")
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"}])
    listed = {r["candidate_id"]: r for r in reg.stale_e6()}
    assert "C00001" not in listed                  # proposed C00002, itself E6 of C00003
    assert listed["C00002"]["now_proposed"] is None   # marked by hand, no proposal: still listed


def test_stale_e6_still_lists_e6_of_a_different_story(reg):
    version_chain(reg, "Yields fall", "RPT-Yields fall", "Bond yields later rewritten")
    reg.import_candidates("Q0001", [{"story_id": "other", "headline": "Stocks rise",
                                     "published_at_utc": ts("2025-04-03T11:00:00Z")}])
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E6", "duplicate_of": "C00004"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"},
        {"candidate_id": "C00004", "doc_type": "market"}])
    assert reg.stale_e6()[0]["candidate_id"] == "C00001"
    assert reg.stale_e6()[0]["now_proposed"] == "C00002"


def test_an_unmarked_row_still_warns(reg):
    version_chain(reg, "Yields fall", "RPT-Yields fall", "Bond yields later rewritten")
    reg.apply_screening([
        {"candidate_id": "C00001", "doc_type": "market"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"}])
    validate, w12 = version_warnings(reg)
    assert len(validate) == len(w12) == 1 and "C00001" in validate[0] and "C00002" in w12[0]


def test_e6_of_a_different_story_still_warns(reg):
    version_chain(reg, "Yields fall", "RPT-Yields fall", "Bond yields later rewritten")
    reg.import_candidates("Q0001", [{"story_id": "other", "headline": "Stocks rise",
                                     "published_at_utc": ts("2025-04-03T11:00:00Z")}])
    reg.apply_screening([
        {"candidate_id": "C00001", "exclusion_code": "E6", "duplicate_of": "C00004"},
        {"candidate_id": "C00002", "exclusion_code": "E6", "duplicate_of": "C00003"},
        {"candidate_id": "C00003", "doc_type": "market"},
        {"candidate_id": "C00004", "doc_type": "market"}])
    validate, w12 = version_warnings(reg)
    assert len(validate) == len(w12) == 1 and "C00001" in validate[0] and "C00002" in w12[0]


def test_an_other_eligible_story_is_registered_with_a_note_and_keeps_its_status(reg, tmp_path):
    import json
    import_and_screen(reg, 17)
    reg.rank_meeting(M)
    from test_registry import register
    register(reg, {})
    low = next(c for c in reg.candidates if c.rank == 17)
    before = [(c.candidate_id, c.status, c.rank) for c in reg.candidates]
    assert registry_cli.main(["--root", str(tmp_path), "add-document", low.candidate_id,
                              "--note", "invented note"]) == 0
    loaded = Registry.load(tmp_path)
    assert [(c.candidate_id, c.status, c.rank) for c in loaded.candidates] == before
    [d] = loaded.documents
    assert d.selection.value == "other" and d.rank == 17
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert (entry["action"], entry["candidate_id"], entry["note"]) == (
        "add_document", low.candidate_id, "invented note")


def test_cli_rank_and_to_download(reg, tmp_path, capsys):
    import_and_screen(reg, 3)
    assert registry_cli.main(["--root", str(tmp_path), "rank", "--meeting", M]) == 0
    out = capsys.readouterr().out
    assert "ranked: main 3" in out and "selected" in out
    assert registry_cli.main(["--root", str(tmp_path), "to-download", "--meeting", M]) == 0
    assert "3 ranked stories to register as documents" in capsys.readouterr().out


def test_add_query_creates_work_folder(tmp_path, capsys):
    root = ["--root", str(tmp_path)]
    registry_cli.main(root + ["init"])
    registry_cli.main(root + ["add-query", "--meeting", M, "--method", "app", "--query-text", "ECB",
                              "--from", "2025-03-06", "--to", "2025-04-17", "--date-zone",
                              "Europe/Lisbon", "--hits", "1", "--tool-version", "t"])
    assert (tmp_path / "work" / M).is_dir()
    assert "Q0001_export" in capsys.readouterr().out
