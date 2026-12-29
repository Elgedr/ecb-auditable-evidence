"""Tests for the §6 check. Run: pytest -q

Every body is invented. Old-era stories fall in the 2025-04-17 window, new-era
ones in the 2025-09-11 window (markup switch: 01.08.2025).
"""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import registry_cli
from registry import section11
from registry.schema import document_id_for
from registry.store import Registry

OLD_T0 = datetime(2025, 3, 10, 9, tzinfo=timezone.utc)
NEW_T0 = datetime(2025, 8, 4, 9, tzinfo=timezone.utc)
PLAIN = "<div><p>" + " ".join(f"plain{i}" for i in range(120)) + "</p></div>"
# Half of the words are bare addresses, which D20 removes: kept_share about 0.5.
HALF = "<div><p>" + " ".join(f"word{i} https://example.net/a{i}" for i in range(60)) + "</p></div>"


def registry_with(tmp_path: Path, bodies: list[tuple[str, datetime, str, str]]) -> Registry:
    """bodies: (story_id, published, headline, html)."""
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id="2025-04-17", method="app", query_text="ECB",
                  date_from="2025-03-07", date_to="2025-09-10", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=1000, tool_version="test")
    reg.import_candidates("Q0001", [{"story_id": s, "headline": h, "published_at_utc": t}
                                    for s, t, h, _ in bodies])
    raw = tmp_path / "corpus" / "raw"
    raw.mkdir(parents=True)
    (tmp_path / "retrieval").mkdir()
    with (tmp_path / "retrieval" / "fetch_log.jsonl").open("w") as fh:
        for s, _, _, html in bodies:
            (raw / f"{document_id_for(s)}.html").write_text(html)
            fh.write(json.dumps({"kind": "story", "time": "2025-11-02T10:00:00.000Z",
                                 "outcome": "ok", "story_id": s}) + "\n")
    reg.register_texts()
    return reg


def old(i, html=PLAIN, headline=None):
    return (f"urn:newsml:newsroom:2025:nOLD{i:05d}:0", OLD_T0 + timedelta(hours=6 * i),
            headline or f"Invented old story {i}", html)


def new(i, html=PLAIN, headline=None):
    return (f"urn:newsml:reuters.com:2025:nNEW{i:05d}:1", NEW_T0 + timedelta(hours=6 * i),
            headline or f"Invented new story {i}", html)


# --- pieces ---------------------------------------------------------------------------

@pytest.mark.parametrize("headline, group", [
    ("UPDATE 2-ECB holds invented rates", "(none)"),
    ("BUZZ-COMMENT-Invented market view", "BUZZ"),
    ("REFILE-PREVIEW-Invented preview", "PREVIEW"),
    ("ECB's invented official speaks", "(none)"),
    ("LIVE MARKETS-Invented markets", "LIVE MARKETS"),
])
def test_headline_group(headline, group):
    assert section11.headline_group(headline) == group


def test_draw_takes_all_up_to_k_and_a_fixed_sample_above():
    ids = [f"doc_{i:010d}" for i in range(250)]
    assert section11.draw(ids[:7], 100) == sorted(ids[:7])
    first, again = section11.draw(ids, 100), section11.draw(list(reversed(ids)), 100)
    assert len(first) == 100 and first == again          # repeatable, whatever the input order


# --- per-document failures ------------------------------------------------------------

def test_each_failure_type_is_found(tmp_path):
    # RIC-like but no exchange suffix, so D20 keeps it and §6 must find it.
    ric = "<div><p>" + " ".join(f"plain{i}" for i in range(110)) + " shares of EXMP.QQ rose</p></div>"
    handle = "<div><p>" + " ".join(f"plain{i}" for i in range(110)) + " said @exampleHandle</p></div>"
    links = "<div><p>" + " ".join(f"https://example.net/x{i}" for i in range(120)) + "</p></div>"
    reg = registry_with(tmp_path, [old(0, ric), old(1, handle), old(2, links), old(3)])
    docs = {d.candidate_id: d for d in section11.collect(reg)}
    assert docs["C00001"].matches == {"ric": ["EXMP.QQ"]}
    assert "code:handle" in docs["C00002"].failures
    assert {"kept_share_below_0.5", "under_100_by_cleaning"} <= set(docs["C00003"].failures)
    assert docs["C00004"].failures == []


def test_a_marked_lead_that_cleaning_removed_is_listed(tmp_path):
    """§6, stated in advance: a LIVE MARKETS story whose marked lead was the
    welcome line is listed, as its cleaned text does not begin with its lead."""
    welcome = ('<div><p class="tr-story-p1">Welcome to the home for real-time coverage of markets '
               'brought to you by Reuters reporters.</p><p>' + " ".join(f"plain{i}" for i in range(120))
               + "</p></div>")
    later = ('<div><p>' + " ".join(f"first{i}" for i in range(20)) + '</p><p class="tr-story-p1">'
             + " ".join(f"plain{i}" for i in range(110)) + "</p></div>")
    reg = registry_with(tmp_path, [new(0, welcome, "LIVE MARKETS-Invented"), new(1, later), new(2)])
    docs = {d.candidate_id: d for d in section11.collect(reg)}
    assert "lead_not_first" in docs["C00001"].failures       # lead removed: offset empty
    assert "lead_not_first" in docs["C00002"].failures       # lead starts later
    assert "lead_not_first" not in docs["C00003"].failures    # no marker


def test_the_review_sample_holds_all_cases_up_to_100(tmp_path):
    reg = registry_with(tmp_path, [old(i, HALF) for i in range(3)] + [new(0)])
    result = section11.run(reg)
    assert result["cases"] == {"old": 3, "new": 0}
    assert len(result["review_sample"]["old"]) == 3 and result["review_sample"]["new"] == []


# --- era comparisons within groups ----------------------------------------------------------

def test_a_group_difference_above_the_threshold_triggers_a_review(tmp_path):
    reg = registry_with(tmp_path, [old(i) for i in range(30)] + [new(i, HALF) for i in range(30)]
                        + [old(100 + i, headline=f"FACTBOX-Invented {i}") for i in range(5)])
    result = section11.run(reg)
    [g] = result["groups"]                   # FACTBOX has fewer than 30 per era: not compared
    assert g["group"] == "(none)"
    measures = {t["measure"]: t["review"] for t in g["triggers"]}
    assert "kept_share_median" in measures and "link_share_median" in measures
    assert len(measures["kept_share_median"]["new"]) == 20


def test_no_trigger_when_the_eras_agree(tmp_path):
    reg = registry_with(tmp_path, [old(i) for i in range(30)] + [new(i) for i in range(30)])
    [g] = section11.run(reg)["groups"]
    assert g["triggers"] == []


# --- the command -------------------------------------------------------------------------

def test_the_report_holds_counts_and_ids_but_no_text(tmp_path):
    registry_with(tmp_path, [old(i, HALF) for i in range(2)] + [new(0)])
    report, cases = tmp_path / "out" / "s11.md", tmp_path / "out" / "cases.csv"
    assert registry_cli.main(["--root", str(tmp_path), "section11",
                              "--report", str(report), "--cases", str(cases)]) == 0
    md = report.read_text()
    assert "## By markup era" in md and "word1" not in md and "plain" not in md
    rows = list(csv.DictReader(cases.open()))
    assert len(rows) == 2 and all(r["in_review_sample"] == "yes" for r in rows)
    entry = json.loads((tmp_path / "registry" / "registry_log.jsonl").read_text().splitlines()[-1])
    assert entry["action"] == "section11" and entry["cases"] == {"old": 2, "new": 0}


def test_the_case_list_is_never_written_inside_the_repository(tmp_path):
    registry_with(tmp_path, [old(0)])
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(["--root", str(tmp_path), "section11",
                           "--cases", str(registry_cli.REPO / "collection" / "never.csv")])


def test_it_waits_for_the_text_run(tmp_path):
    reg = registry_with(tmp_path, [old(0)])
    reg.import_candidates("Q0001", [{"story_id": "late", "headline": "Invented late",
                                     "published_at_utc": "2025-03-20T09:00:00Z"}])
    with pytest.raises(SystemExit, match="1 candidates have no registered body"):
        registry_cli.main(["--root", str(tmp_path), "section11"])


def test_review_files_show_removed_spans_rules_lead_and_a_proposal(tmp_path):
    from registry import section11_review
    lead = ('<div><p class="tr-npp-lead">By Invented Writer</p><p>'
            + " ".join(f"plain{i}" for i in range(120)) + " shares of EXMP.QQ rose, see nTEST12345</p></div>")
    reg = registry_with(tmp_path, [old(0, lead), old(1, HALF), old(2)])
    before = (tmp_path / "registry" / "candidates.csv").read_bytes()
    out = tmp_path / "work" / "s11"
    r = section11_review.write(reg, section11.run(reg), out)
    assert r["documents"] == 2 and r["cleaning_error_proposed"] == 1
    doc = (out / "documents" / f"{document_id_for(old(0)[0])}.txt").read_text()
    assert "front matter (byline) [lead]" in doc and "LEAD: removed: front matter (byline)" in doc
    assert "code:ric: content difference -- not a RIC: EXMP.QQ" in doc
    assert "code:story_code: cleaning error -- story_code left in the text: nTEST12345" in doc
    assert "lead_not_first: content difference -- the marker wraps only what D20 removes" in doc
    half = (out / "documents" / f"{document_id_for(old(1)[0])}.txt").read_text()
    assert "bare address (paragraph 0): https://example.net/a0" in half
    rows = list(csv.DictReader((out / "index.csv").open(encoding="utf-8-sig")))
    assert {r["author_cause"] for r in rows} == {""} and {r["list"] for r in rows} >= {"ric_matches"}
    assert (tmp_path / "registry" / "candidates.csv").read_bytes() == before
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(["--root", str(tmp_path), "section11-review",
                           "--out", str(registry_cli.REPO / "never")])


def test_known_leftovers_are_listed_and_new_cases_marked(tmp_path):
    from registry import section11_review
    label = "<div><p>" + " ".join(f"plain{i}" for i in range(110)) + " STORY_NUMBER: here</p></div>"
    handle = "<div><p>" + " ".join(f"plain{i}" for i in range(110)) + " wrote @invented today</p></div>"
    reg = registry_with(tmp_path, [old(0, label), old(1, handle), old(2)])
    result = section11.run(reg)
    assert result["known_leftovers"]["STORY_NUMBER label"] == [document_id_for(old(0)[0])]
    assert result["known_leftovers"]["@handle in prose"] == [document_id_for(old(1)[0])]
    assert "## Known leftovers" in section11.to_markdown(result)
    previous = {(document_id_for(old(1)[0]), "code:handle")}
    r = section11_review.write(reg, result, tmp_path / "work" / "s11", previous)
    rows = list(csv.DictReader((tmp_path / "work" / "s11" / "index.csv").open(encoding="utf-8-sig")))
    marks = {(x["document_id"], x["failure"]): x["new_since_previous_review"] for x in rows}
    assert marks[(document_id_for(old(1)[0]), "code:handle")] == "no" and r["new_rows"] == 0


def test_the_report_lists_the_logged_fixes(tmp_path):
    reg = registry_with(tmp_path, [old(0), old(1)])
    doc = document_id_for(old(0)[0])
    reg.log_review("section11", [doc], "§6 fix (invented): one rule added", "cleaning_rule")
    reg.log_review("section11", [doc], "an ordinary review", "content")
    registry_cli.main(["--root", str(tmp_path), "section11", "--report", str(tmp_path / "r.md"),
                       "--cases", str(tmp_path / "c.csv")])
    text = (tmp_path / "r.md").read_text()
    assert "## Fixes to the cleaning after the first §6 run" in text
    assert "1 documents changed: §6 fix (invented): one rule added" in text
    assert "an ordinary review" not in text


def test_append_keeps_filled_rows_and_adds_only_missing_ones(tmp_path):
    from registry import section11_review
    reg = registry_with(tmp_path, [old(0, HALF), old(1)])
    out = tmp_path / "work" / "s11"
    section11_review.write(reg, section11.run(reg), out)
    rows = list(csv.DictReader((out / "index.csv").open(encoding="utf-8-sig")))
    rows[0]["author_cause"] = "content"
    with (out / "index.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    r = section11_review.write(reg, section11.run(reg), out, append=True)
    again = list(csv.DictReader((out / "index.csv").open(encoding="utf-8-sig")))
    assert r["added"] == 0 and len(again) == len(rows) and again[0]["author_cause"] == "content"


def test_the_new_known_leftovers_are_listed(tmp_path):
    body = "<div><p>" + " ".join(f"plain{i}" for i in range(110)) + \
           " This Diary is filed daily. Listen to the podcast</p></div>"
    related = ('<div><ul class="tr-summaryinfo"><li class="tr-summaryitem">Related invented story</li></ul>'
               "<p>" + " ".join(f"plain{i}" for i in range(110)) + "</p></div>")
    reg = registry_with(tmp_path, [old(0, body), old(1, related)])
    k = section11.run(reg)["known_leftovers"]
    assert k["DIARY 'filed daily' header"] == k["link label wrapping words"] == [document_id_for(old(0)[0])]
    assert k["'Related' bullet"] == [document_id_for(old(1)[0])]
