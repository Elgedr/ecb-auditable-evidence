"""Tests for the automatic E5 (D4): alerts and stories of 1-99 words, with
the guards that leave a row to the coder. Run: pytest -q

Every headline and body is invented.
"""

import json

import pytest

import registry_cli
from registry.schema import Code, Status
from registry.store import AUTO_E5, Registry, RegistryError
from test_texts import LONG, M, body, log

SHORT = "<div><p>Invented officials said the invented rate would stay steady.</p></div>"
GRAPHIC = '<div lang="en"><div class="tr-npp-lead"><p>https://example.net/g1</p></div></div>'
# 120 words in the raw body, of which only a few survive cleaning (a contact line).
CUT = ("<div><p>Invented officials said rates would hold.</p>"
       '<p class="tr-contactinfo">' + "invented contact words " * 40 + "</p></div>")

ROWS = [  # story_id, headline, urgency, body or None, fetch outcome
    ("alert", "INVENTED ECB ALERT", 1, "<div><p>INVENTED ECB ALERT</p></div>", "ok"),
    ("alert_nf", "INVENTED ALERT NOT HELD", 1, None, "not_found"),
    ("short", "Invented short story", 3, SHORT, "ok"),
    ("long", "Invented long story", 3, LONG, "ok"),
    ("empty", "Invented empty story", 3, "", "empty"),
    ("graphic", "Invented graphic", 3, GRAPHIC, "ok"),
    ("nf", "Invented story not held", 3, None, "not_found"),
    ("adv", "ADVISORY-Invented story withdrawn", 1, "<div><p>Invented advisory.</p></div>", "ok"),
    ("kill", "Invented headline", 3, "<div><p>Invented story KILLED. Disregard it.</p></div>", "ok"),
    ("cancel", "Invented debt auction cancelled", 1, "<div><p>Invented.</p></div>", "ok"),
    ("cut", "Invented cut story", 3, CUT, "ok"),
    ("failed", "Invented failed story", 3, None, "failed"),
]


@pytest.fixture
def reg(tmp_path):
    r = Registry.init(tmp_path)
    r.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                date_to="2025-04-16", date_zone="Europe/Berlin",
                run_at_utc="2025-11-01T10:00:00Z", hits=len(ROWS), tool_version="test")
    r.import_candidates("Q0001", [
        {"story_id": s, "headline": h, "urgency": u,
         "published_at_utc": f"2025-03-{10 + i:02d}T09:00:00Z"}
        for i, (s, h, u, _, _) in enumerate(ROWS)])
    for s, _, _, html, outcome in ROWS:
        if html is not None:
            body(tmp_path, s, html)
        log(tmp_path, s, outcome, time="2026-11-01T10:00:00.000Z")
        if outcome == "not_found":
            log(tmp_path, s, outcome, time="2026-11-03T10:00:00.000Z")   # final: two dates
    r.register_texts()
    return Registry.load(tmp_path)


def by_story(reg):
    return {c.story_id: c for c in Registry.load(reg.root).candidates}


def test_it_waits_for_section11(reg):
    with pytest.raises(RegistryError, match="run section11"):
        reg.assign_e5()


def test_alerts_and_short_stories_become_e5_and_the_guarded_rows_stay(reg):
    reg.log_event("section11", {"report": "test"})
    report = Registry.load(reg.root).assign_e5()
    c = by_story(reg)
    auto = {s for s, x in c.items() if x.exclusion_code is Code.E5}
    assert auto == {"alert", "alert_nf", "short"}
    assert c["alert"].note == f"{AUTO_E5}: alert (urgency 1)"
    assert c["short"].note.startswith(f"{AUTO_E5}: ") and c["short"].note.endswith(" words")
    assert all(c[s].status is Status.excluded for s in auto)
    # Left to the coder, each for its reason.
    for s in ("long", "empty", "graphic", "nf", "adv", "kill", "cancel", "cut", "failed"):
        assert c[s].status is Status.unscreened, s
    assert report["left_to_coder"] == {
        "story empty": 1, "story with 0 words": 1, "story not_found": 1,
        "withdrawal pattern": 3, "under 100 words only after cleaning": 1,
        "no body registered": 1}
    # Every skipped row is in the log by ID, for the E9 sweep.
    entry = Registry.load(reg.root).log_entries()[-1]
    assert sorted(entry["skipped_candidates"]["withdrawal pattern"]) == sorted(
        c[s].candidate_id for s in ("adv", "kill", "cancel"))
    assert entry["skipped_candidates"]["story not_found"] == [c["nf"].candidate_id]
    # Never a first decision, so never in D19's pool.
    assert not {f.candidate_id for f in Registry.load(reg.root).first_decisions()} & \
        {c[s].candidate_id for s in auto}


def test_a_second_run_changes_nothing_and_a_row_that_no_longer_qualifies_is_lifted(reg):
    reg.log_event("section11", {"report": "test"})
    Registry.load(reg.root).assign_e5()
    again = Registry.load(reg.root).assign_e5()
    assert (again["assigned"], again["lifted"], again["auto_e5_total"]) == (0, 0, 3)
    # The short story's body grows past 100 words (as after a reprepare).
    loaded = Registry.load(reg.root)
    t = next(x for x in loaded.texts if x.story_id == "short")
    loaded.texts = [x.changed(body_word_count=150, raw_word_count=150) if x is t else x
                    for x in loaded.texts]
    c = loaded.candidate("short")
    loaded._replace_candidate(c.changed(word_count=150))
    r = loaded.assign_e5()
    assert r["lifted_candidates"] == [c.candidate_id]
    assert Registry.load(reg.root).candidate("short").status is Status.unscreened


def test_hand_decisions_are_never_touched(reg):
    reg.log_event("section11", {"report": "test"})
    loaded = Registry.load(reg.root)
    c = loaded.candidate("short")
    loaded._replace_candidate(c.changed(status=Status.excluded, exclusion_code=Code.E8,
                                        note="invented hand decision"))
    loaded.assign_e5()
    assert Registry.load(reg.root).candidate("short").exclusion_code is Code.E8


def test_the_command(reg, capsys):
    reg.log_event("section11", {"report": "test"})
    assert registry_cli.main(["--root", str(reg.root), "assign-e5"]) == 0
    out = capsys.readouterr().out
    assert "3 assigned" in out and "withdrawal pattern" in out
    entry = Registry.load(reg.root).log_entries()[-1]
    assert entry["action"] == "assign_e5" and entry["assigned"] == 3


def test_an_alert_with_a_full_text_goes_to_the_coder(tmp_path):
    r = Registry.init(tmp_path)
    r.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                date_to="2025-04-16", date_zone="Europe/Berlin",
                run_at_utc="2025-11-01T10:00:00Z", hits=2, tool_version="test")
    r.import_candidates("Q0001", [
        {"story_id": "full", "headline": "INVENTED ALERT WITH A STORY", "urgency": 1,
         "published_at_utc": "2025-03-10T09:00:00Z"},
        {"story_id": "flash", "headline": "INVENTED FLASH", "urgency": 1,
         "published_at_utc": "2025-03-11T09:00:00Z"}])
    body(tmp_path, "full", LONG), log(tmp_path, "full", "ok")
    body(tmp_path, "flash", "<div><p>INVENTED FLASH</p></div>"), log(tmp_path, "flash", "ok")
    r.register_texts()
    r = Registry.load(tmp_path)
    r.log_event("section11", {"report": "test"})
    report = Registry.load(tmp_path).assign_e5()
    c = {x.story_id: x for x in Registry.load(tmp_path).candidates}
    assert c["full"].status is Status.unscreened and c["flash"].exclusion_code is Code.E5
    assert report["skipped_candidates"]["alert with a full text"] == [c["full"].candidate_id]
