"""Tests for the screening sheet and the screening gate (§2). Run: pytest -q

Every headline and body is invented.
"""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import registry_cli
from registry.schema import document_id_for
from registry.store import Registry

M = "2025-04-17"
RIC = ('<a data-type="ric" data-ric="EXBK.MC" href="reuters://x">EXBK.MC</a>')


def body(words: str, note: str = "", byline: str = "") -> str:
    front = (f'<p class="tr-advisory">{note}</p>' if note else "") + \
            (f'<p class="tr-by-line">{byline}</p>' if byline else "")
    return (f"<div>{front}<p class=\"tr-story-p1\">FRANKFURT, March 10 (Reuters) - {words}</p>"
            f"<p>Second invented paragraph about Example Bank {RIC} shares.</p></div>")


def collected(tmp_path: Path, stories: dict[str, tuple[str, str]]) -> Registry:
    """A registry with one query, the given stories (headline, html) on
    successive days, every body fetched and registered."""
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=20, tool_version="test")
    t0 = datetime(2025, 3, 10, 9, tzinfo=timezone.utc)
    reg.import_candidates("Q0001", [
        {"story_id": sid, "headline": h, "published_at_utc": t0 + timedelta(days=i)}
        for i, (sid, (h, _)) in enumerate(stories.items())])
    add_bodies(reg, {sid: html for sid, (_, html) in stories.items()})
    return reg


def add_bodies(reg: Registry, bodies: dict[str, str]) -> None:
    raw = reg.root / "corpus" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (reg.root / "retrieval").mkdir(exist_ok=True)
    with (reg.root / "retrieval" / "fetch_log.jsonl").open("a") as fh:
        for sid, html in bodies.items():
            (raw / f"{document_id_for(sid)}.html").write_text(html)
            fh.write(json.dumps({"kind": "story", "time": "2025-11-02T10:00:00.000Z",
                                 "outcome": "ok", "story_id": sid}) + "\n")
    reg.register_texts()


def export(tmp_path: Path, out: Path) -> list[dict]:
    assert registry_cli.main(["--root", str(tmp_path), "export-screening", "--meeting", M,
                              "--out", str(out)]) == 0
    return list(csv.DictReader(out.open(encoding="utf-8-sig")))


# --- the sheet -------------------------------------------------------------

def test_the_sheet_shows_the_text_fields_and_writes_each_cleaned_text(tmp_path):
    words = " ".join(f"invented{i}" for i in range(160))
    collected(tmp_path, {
        "s1": ("PREVIEW-Invented preview", body(words, note="(Adds invented detail)",
                                                byline="By Jane Writer")),
        "s2": ("Invented news", body("Short invented text.")),
    })
    out = tmp_path / "work" / "sheet.csv"
    rows = {r["candidate_id"]: r for r in export(tmp_path, out)}
    s1 = rows["C00001"]
    assert (s1["lead_route"], s1["byline"], s1["update_note"], s1["has_opinion_disclaimer"]) == \
        ("tr-story-p1", "Jane Writer", "Adds invented detail", "false")
    assert len(s1["lead"].split()) == 150
    # The full cleaned text, by paragraph, named by the opaque document ID.
    text = (out.parent / s1["text_file"]).read_text()
    assert s1["text_file"] == f"sheet_texts/{document_id_for('s1')}.txt" and M not in s1["text_file"]
    assert text.startswith("invented0 ") and "\n\nSecond invented paragraph" in text
    assert "EXBK.MC" not in text and "Jane Writer" not in text      # D20: no RIC, no byline
    assert not registry_cli.SHEET_FORBIDDEN & set(s1)                # no RIC or subject codes


def test_the_sheet_is_never_written_inside_the_repository(tmp_path):
    collected(tmp_path, {"s1": ("Invented news", body("Invented text."))})
    inside = registry_cli.REPO / "collection" / "sheet_never_written.csv"
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(["--root", str(tmp_path), "export-screening", "--meeting", M,
                           "--out", str(inside)])
    assert not inside.exists()


# --- the gate ----------------------------------------------------------------

def test_export_waits_for_every_candidates_text(tmp_path):
    reg = collected(tmp_path, {"s1": ("Invented news", body("Invented text."))})
    reg.import_candidates("Q0001", [{"story_id": "late", "headline": "Invented late story",
                                     "published_at_utc": "2025-03-20T09:00:00Z"}])
    with pytest.raises(SystemExit, match="1 candidates have no stored body"):
        export(tmp_path, tmp_path / "work" / "sheet.csv")
    add_bodies(reg, {"late": body("Invented late text.")})
    assert len(export(tmp_path, tmp_path / "work" / "sheet.csv")) == 2


# --- stale E6 rows -------------------------------------------------------------

def test_an_e6_whose_pair_is_no_longer_proposed_is_listed(tmp_path, capsys):
    # Two stories, a day apart, with different headlines but the same first
    # 30 words: D6 test 3 proposes them as versions.
    opening = " ".join(f"opening{i}" for i in range(120))
    reg = collected(tmp_path, {"a": ("Invented first headline", body(opening)),
                               "b": ("Invented second headline", body(opening + " more"))})
    [p] = reg.version_proposals(M)
    reg.apply_screening([{"candidate_id": p.keep, "doc_type": "news"},
                         {"candidate_id": p.candidate_id, "exclusion_code": "E6",
                          "duplicate_of": p.keep, "proposed_duplicate_of": p.keep,
                          "proposal_test": "test 3"}])
    assert reg.stale_e6() == []
    # Later texts open the same way on five more days: the opening is a
    # template, so the pair is no longer proposed (D6), and is listed.
    reg.import_candidates("Q0001", [
        {"story_id": f"t{i}", "headline": f"Invented table {i}",
         "published_at_utc": datetime(2025, 3, 20 + i, 9, tzinfo=timezone.utc)} for i in range(5)])
    add_bodies(reg, {f"t{i}": body(opening + f" table{i}") for i in range(5)})
    [stale] = Registry.load(tmp_path).stale_e6()
    assert (stale["candidate_id"], stale["duplicate_of"], stale["now_proposed"],
            stale["outcome_when_screened"]) == (p.candidate_id, p.keep, None, "confirmed")
    assert registry_cli.main(["--root", str(tmp_path), "stale-e6"]) == 0
    assert "no longer proposed" in capsys.readouterr().out
