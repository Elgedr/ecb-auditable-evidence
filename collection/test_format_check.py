"""Tests for the §4 format check (v0.10). Run: pytest -q

Every headline and body is invented.
"""

import json
from datetime import datetime, timedelta, timezone

import pytest

import registry_cli
from registry import format_check as fc
from registry.schema import document_id_for
from registry.store import Registry

BULLETS = ('<div><ul class="tr-summaryinfo"><li class="tr-summaryitem">Invented point</li></ul>'
           '<p>Invented text of the story. A second sentence.</p></div>')
PLAIN = "<div><p>Invented plain text. Another sentence here.</p></div>"


@pytest.mark.parametrize("headline, chain", [
    ("UPDATE 2-LIVE MARKETS-Invented markets", ["LIVE MARKETS"]),
    ("MORNING BID-Invented view", ["MORNING BID"]),
    ("REFILE-Invented plain headline", []),
    ("BUZZ-COMMENT-Invented", ["BUZZ", "COMMENT"]),
])
def test_prefix_chain(headline, chain):
    assert fc.prefix_chain(headline) == chain


def test_the_three_kinds_are_disjoint():
    from registry.story_text import parse_story
    bullets = parse_story(BULLETS)
    assert fc.kind_of("LIVE MARKETS-Invented", bullets) == "market"    # market wins over bullets
    assert fc.kind_of("Invented headline", bullets) == "bullets"
    assert fc.kind_of("UPDATE 1-Invented headline", parse_story(PLAIN)) == "plain"
    assert fc.kind_of("FACTBOX-Invented", parse_story(PLAIN)) is None   # a prefix, no bullets


@pytest.mark.parametrize("sentence, flag", [
    ("Too short.", "a_short"),
    (" ".join(["word"] * 81) + ".", "a_long"),
    ("lower-case start of a sentence.", "b_lower"),
    ("The bank met in the U.S.", "c_abbreviation"),
    ("Invented remarks by J.", "c_abbreviation"),
    ('He said "rates will hold.', "d_quotes"),
    ("He said “rates will hold.", "d_quotes"),
])
def test_each_flag(sentence, flag):
    assert fc.flags(sentence)[flag]


def test_an_ordinary_sentence_raises_no_flag():
    assert not any(fc.flags('The invented bank said "rates will hold" on Thursday.').values())


def test_the_check_picks_one_story_per_kind_and_counts_the_pilot_texts(tmp_path, capsys):
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id="2025-04-17", method="app", query_text="ECB",
                  date_from="2024-04-12", date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=20, tool_version="test")
    t0 = datetime(2025, 3, 10, 9, tzinfo=timezone.utc)
    stories = [("mk1", "LIVE MARKETS-Invented", BULLETS), ("mk2", "MORNING BID-Invented", PLAIN),
               ("bu1", "Invented with bullets", BULLETS), ("pl1", "Invented plain", PLAIN),
               ("pl2", "REFILE-Invented plain two", PLAIN), ("fx1", "FACTBOX-Invented", PLAIN)]
    reg.import_candidates("Q0001", [
        {"story_id": s, "headline": h, "urgency": 3, "published_at_utc": t0 + timedelta(hours=i)}
        for i, (s, h, _) in enumerate(stories)] + [
        {"story_id": "old1", "headline": "Invented other meeting", "urgency": 3,
         "published_at_utc": datetime(2024, 4, 20, 9, tzinfo=timezone.utc)}])
    raw = tmp_path / "corpus" / "raw"
    raw.mkdir(parents=True)
    for s, _, html in stories + [("old1", "", PLAIN)]:
        (raw / f"{document_id_for(s)}.html").write_text(html)
    out = tmp_path / "work" / "format_check"
    assert registry_cli.main(["--root", str(tmp_path), "format-check", "--out", str(out)]) == 0
    summary = json.loads((out / "summary.json").read_text())
    assert summary["kind_sizes"] == {"market": 2, "bullets": 1, "plain": 2}
    assert summary["documents"] == 7                         # both pilot meetings, every body
    picks = summary["picks"]
    assert reg.candidate(picks["bullets"]).story_id == "bu1"
    assert len(list((out / "views").glob("*.txt"))) == 3
    # Repeatable: the same picks again.
    registry_cli.main(["--root", str(tmp_path), "format-check", "--out", str(out)])
    assert json.loads((out / "summary.json").read_text())["picks"] == picks
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(["--root", str(tmp_path), "format-check",
                           "--out", str(registry_cli.REPO / "never")])
