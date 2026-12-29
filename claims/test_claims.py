"""Tests for the hand-coding instrument: span verification (§2.5), the
trees (path_consistent), the sheet and the claims check. Invented
documents only. Run: python3 -m pytest claims"""

import csv
import json
import re
import subprocess
from collections import Counter

import pytest

from claims import check as chk
from claims import sheet, span, trees

TREES = trees.load()


def _has_pilot_draft() -> bool:
    try:
        return subprocess.run(["git", "-C", str(chk.REPO), "cat-file", "-e",
                               f"{chk.CODEBOOK_DRAFT_COMMIT}^{{commit}}"], capture_output=True).returncode == 0
    except OSError:
        return False


# the pilot checks its codebook draft against this commit, which is only in the private repository
needs_pilot_draft = pytest.mark.skipif(not _has_pilot_draft(),
                                       reason="needs commit d0e48a2 (the pilot's codebook draft)")


# --- span verification (codebook §2.5) ----------------------------------------------

@pytest.mark.parametrize("raw, normalised", [
    ("Rates\u00a0rose…", "Rates rose.."),                       # 1 NFKC; then 7 removes one
    ("the ECB’s view", "the ECB's view"),                        # 2
    ("“hold”", '"hold"'),                                        # 3
    ("two–sided — risks −1", "two-sided - risks -1"),            # 4
    ("pre­commit​ment", "precommitment"),               # 5
    ("  a \n\t b  ", "a b"),                                     # 6
    ("Inflation fell..", "Inflation fell."),                     # 7: one full stop only
])
def test_normalisation_steps(raw, normalised):
    assert span.normalise(raw) == normalised


DOC = ["Invented one says rates will hold.", "Invented two: “risks” are two–sided.",
       "Invented three.", "Invented one says rates will hold."]


def test_one_sentence_and_a_run_match_with_offsets():
    r = span.verify("Invented two: \"risks\" are two-sided", DOC)
    text = span.document_text(DOC)
    assert (r.span_verified, r.span_matches, r.first, r.last) == (True, 1, 2, 2)
    assert text[r.span_start:r.span_end] == DOC[1]
    run = span.verify(DOC[1] + " " + DOC[2], DOC)
    assert (run.span_verified, run.first, run.last) == (True, 2, 3)
    assert text[run.span_start:run.span_end] == DOC[1] + " " + DOC[2]


def test_part_of_a_sentence_or_a_gap_does_not_match():
    assert not span.verify("Invented two", DOC).span_verified
    assert not span.verify(DOC[0] + " " + DOC[2], DOC).span_verified
    assert not span.verify("", DOC).span_verified


def test_a_repeated_sentence_uses_the_first_match():
    r = span.verify(DOC[0], DOC)
    assert (r.span_matches, r.first) == (2, 1)


# --- trees ------------------------------------------------------------------------

def test_the_frozen_trees_parse_and_the_worked_examples_route():
    assert tuple(TREES) == trees.CRITERIA
    for crit, path, label in [("A2", "L1.2 > L2b.1", "cut_supporting"),
                              ("B1", "L1.2 > L2b.3", "hike_supporting"),
                              ("B6", "L1.2 > L2b.4", "leaning_cut"),
                              ("A1", "L1.2 > L2b.2", "neutral"),
                              ("A4", "L1.1 > L2a.5", "leaning_hike"),
                              ("A8", "L1.1 > L2a.5", "leaning_hike")]:
        assert trees.follow(TREES, crit, path) == (label, None)
    assert trees.follow(TREES, "C1", "L1.4") == ("no_direction", None)
    assert trees.follow(TREES, "A5", "L1.4 > L2b.2")[0] == "leaning_cut"   # → L2b (direction governs)
    assert trees.follow(TREES, "A2", "L1.1 > L2a.2")[0] == "leaning_hike"  # label without backticks


@pytest.mark.parametrize("path, problem", [
    ("L1.9", "invalid position"),
    ("L3.1", "invalid step"),
    ("L1.1 > L2d.1", "invalid node"),
    ("L1.1 > L2b.1", "does not follow"),
    ("L1.1", "stops at L2a"),
    ("L1.3 > L2a.1", "ends at neutral"),
])
def test_paths_that_do_not_route(path, problem):
    label, why = trees.follow(TREES, "A4", path)
    assert label is None and problem in why


MERMAID = trees.TREES.parent / "mermaid"
EDGE = re.compile(r'^(L1|L2[a-z])\b.*?-->\s*(\w+)(?:[\[{(]+"?([^"\]}]*))?')


def mermaid_targets(path):
    """{node: Counter of next nodes and labels} from a diagram's edges. The
    diagrams order edges freely, so positions are not compared."""
    labels, edges = {}, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := EDGE.match(line.strip()):
            src, dst, text = m.groups()
            if text:
                labels[dst] = text
            edges.append((src, dst))
    out = {}
    for src, dst in edges:
        if re.fullmatch(r"L2[a-z]", dst):
            target = dst
        else:
            found = re.findall("|".join(trees.LABELS), labels.get(dst, ""))
            target = found[0] if found else f"? {dst}"
        out.setdefault(src, Counter())[target] += 1
    return out


TREES_V11 = trees.load(chk.TREES_V11)


@pytest.mark.parametrize("crit", trees.CRITERIA)
def test_each_diagram_reaches_the_same_labels_as_its_table(crit):
    """The diagrams show the current trees, trees_v1.1.md."""
    [path] = MERMAID.glob(f"*/{crit.lower()}-*.md")
    tables = {n: Counter(b.to_node or b.label for b in bs) for n, bs in TREES_V11[crit].items()}
    assert mermaid_targets(path) == tables


def all_paths(tree):
    """Every complete path of one criterion's tree, as written in tree_path."""
    out = []
    for i, b in enumerate(tree["L1"], start=1):
        if b.label:
            out.append(f"L1.{i}")
        else:
            out += [f"L1.{i} > {b.to_node}.{j}" for j in range(1, len(tree[b.to_node]) + 1)]
    return out


def test_every_v10_path_gives_the_same_label_in_v11():
    n = 0
    for crit in trees.CRITERIA:
        for path in all_paths(TREES[crit]):
            assert trees.follow(TREES_V11, crit, path) == trees.follow(TREES, crit, path), (crit, path)
            n += 1
    assert n > 200


def test_v11_only_appends_rows_and_nodes():
    for crit in trees.CRITERIA:
        for node, rows in TREES[crit].items():
            assert TREES_V11[crit][node][:len(rows)] == rows, (crit, node)
    added = {(c, n): len(TREES_V11[c][n]) - len(TREES[c].get(n, []))
             for c in trees.CRITERIA for n in TREES_V11[c]
             if len(TREES_V11[c][n]) != len(TREES[c].get(n, []))}
    assert added == {("A1", "L1"): 3, ("A1", "L2e"): 3, ("A1", "L2f"): 3,
                     ("C1", "L2a"): 1, ("C1", "L2b"): 1}


@pytest.mark.parametrize("crit, path, label", [
    ("A1", "L1.6 > L2e.1", "cut_supporting"), ("A1", "L1.6 > L2e.2", "leaning_cut"),
    ("A1", "L1.6 > L2e.3", "leaning_cut"), ("A1", "L1.7 > L2f.1", "hike_supporting"),
    ("A1", "L1.7 > L2f.2", "leaning_hike"), ("A1", "L1.7 > L2f.3", "leaning_hike"),
    ("A1", "L1.8", "no_direction"), ("C1", "L1.1 > L2a.3", "leaning_hike"),
    ("C1", "L1.2 > L2b.3", "leaning_cut"),
    # codebook v1.2 §9, the two commentary examples
    ("A5", "L1.2 > L2b.4", "cut_supporting"), ("A7", "L1.2 > L2b.4", "leaning_cut"),
    # codebook v1.2 §8, the new edge cases that name a path
    ("A7", "L1.3", "neutral"), ("A7", "L1.5", "no_direction"), ("A8", "L1.1 > L2a.5", "leaning_hike"),
    ("A8", "L1.2 > L2b.5", "leaning_cut"), ("C1", "L1.3", "neutral"),
])
def test_the_new_paths_in_v11(crit, path, label):
    assert trees.follow(TREES_V11, crit, path) == (label, None)
    if (crit, path) in {("A1", "L1.6 > L2e.1"), ("A1", "L1.8"), ("C1", "L1.2 > L2b.3")}:
        assert trees.follow(TREES, crit, path)[0] is None          # not in v1.0


def test_no_diagram_records_an_exclusion_as_other():
    for path in MERMAID.glob("*/*.md"):
        assert "as other" not in path.read_text(encoding="utf-8"), path


def test_an_ambiguous_table_stops_the_parse():
    text = trees.TREES.read_text(encoding="utf-8")
    broken = text.replace("| **Temporary** - base effects, expected to reverse              | `neutral`  ",
                          "| **Temporary** - base effects, expected to reverse              | `neutral` `leaning_cut`", 1)
    assert broken != text
    with pytest.raises(trees.TreeError, match="names"):
        trees.parse(broken)
    with pytest.raises(trees.TreeError, match="no table"):
        trees.parse(text.replace("### L2d - Uncertain", "### Uncertain", 1))


# --- the claims check ----------------------------------------------------------------

ORDER = ["doc_aaaaaaaaaa", "doc_bbbbbbbbbb"]
SENTS = {"doc_aaaaaaaaaa": ["Invented A one.", "Invented A two.", "Invented A three."],
         "doc_bbbbbbbbbb": ["Invented B one.", "Invented B two."]}
RECORDS = {d: {"sha256": f"sha-{d}", "sentences": [{"n": i, "paragraph": 0, "text": t}
                                                   for i, t in enumerate(s, 1)]}
           for d, s in SENTS.items()}
DOCS = {d: {"source": "Reuters", "published_at": "2025-04-01T09:00:00Z", "meeting_id": "2025-04-17",
            "in_quiet_period": d.endswith("b"), "coding_text_sha256": f"sha-{d}"} for d in ORDER}


def row(n, **kw):
    base = {"sheet_row": n, "document_id": "doc_aaaaaaaaaa", "sentences": "S1", "criterion": "A4",
            "tree_path": "L1.1 > L2a.5", "direction": "leaning_hike",
            "attribution_type": "journalist", "q19": "", "q20": "", "q21": "", "note": ""}
    return {**base, **kw}


def run(rows, **kw):
    return chk.check(rows, ORDER, DOCS, RECORDS, TREES, **kw)


def test_a_valid_row_gets_every_codebook_field():
    rep = run([row(2, sentences="S2-S3", q19="yes")])
    assert rep.errors == [] and rep.notices == []
    [r] = rep.rows
    assert r["verbatim_span"] == "Invented A two. Invented A three."
    assert (r["span_verified"], r["span_matches"], r["path_consistent"]) == (True, 1, True)
    assert (r["span_start"], r["span_end"]) == (16, 49)
    assert json.loads(r["context_window"]) == ["Invented A one.", ""]
    assert r["direction_value"] == 1 and r["claim_id"] == "mp-aaaaaaaaaa-S2-S3-A4"
    assert (r["coder"], r["criteria_version"], r["trees_version"], r["codebook_version"]) == (
        "manual_primary", "1.0", "1.0", "1.2 draft, d0e48a2")
    assert (r["meeting_id"], r["source"], r["in_quiet_period"]) == ("2025-04-17", "Reuters", False)
    assert set(chk.FIELDS) == set(r)


@pytest.mark.parametrize("changes, message", [
    ({"criterion": "B2"}, "B2 is retired"),
    ({"criterion": "A9"}, "is not one of"),
    ({"sentences": "S4"}, "has S1-S3"),
    ({"sentences": "S3-S2"}, "a run goes forward"),
    ({"sentences": "12"}, "write S12"),
    ({"direction": ""}, "direction is required"),
    ({"tree_path": ""}, "tree_path is required"),
    ({"direction": "dovish"}, "six values"),
    ({"attribution_type": "ecb"}, "seven values"),
    ({"attribution_type": ""}, "attribution_type is required"),
    ({"tree_path": "L1.7"}, "invalid position"),
    ({"q19": "no"}, "yes or empty"),
    ({"criterion": "other", "tree_path": "", "direction": ""}, "the note gives the reason"),
    ({"criterion": "other", "direction": "", "note": "x"}, "stay empty"),
    ({"document_id": "doc_cccccccccc"}, "not a pilot document"),
    ({"q20": "doc_bbbbbbbbbb S1"}, "not a pilot document coded before"),
    ({"q20": "B one"}, "write the earlier document"),
])
def test_each_error(changes, message):
    rep = run([row(5, **changes)])
    assert rep.rows == [] and any(message in e[2] and e[1] == 5 for e in rep.errors), rep.errors


def test_q20_names_an_earlier_document_and_one_of_its_sentences():
    rep = run([row(2), row(3, document_id="doc_bbbbbbbbbb", q20="doc_aaaaaaaaaa S1"),
               row(4, document_id="doc_bbbbbbbbbb", q20="doc_aaaaaaaaaa S3")])
    assert rep.errors == []
    assert [n for _, n, m in rep.notices] == [4]                 # S3 of A is not a claim row
    rep = run([row(3, document_id="doc_bbbbbbbbbb", q20="doc_aaaaaaaaaa S9")])
    assert "has no sentence S9" in rep.errors[0][2]


def test_an_inconsistent_path_is_reported_not_refused():
    rep = run([row(2, direction="cut_supporting")])
    assert rep.errors == [] and rep.rows[0]["path_consistent"] is False
    assert "ends at leaning_hike" in rep.notices[0][2]


def test_other_and_counts_per_document():
    rep = run([row(2), row(3, sentences="S1", criterion="A1", tree_path="L1.1 > L2a.5"),
               row(4, criterion="other", tree_path="", direction="", note="no criterion fits", q21="yes"),
               row(6, document_id="doc_bbbbbbbbbb", q19="yes", q20="doc_aaaaaaaaaa S1")])
    assert rep.errors == []
    assert rep.counts["doc_aaaaaaaaaa"] == Counter(rows=3, span_verified=3, other=1, q19=0, q20=0, q21=1)
    assert rep.counts["doc_bbbbbbbbbb"] == Counter(rows=1, span_verified=1, other=0, q19=1, q20=1, q21=0)
    other = rep.rows[2]
    assert (other["tree_path"], other["direction"], other["direction_value"],
            other["path_consistent"]) == ("", "", "", "")
    assert [r["claim_id"] for r in rep.rows[:2]] == ["mp-aaaaaaaaaa-S1-A4", "mp-aaaaaaaaaa-S1-A1"]
    assert run([row(2), row(3)]).rows[1]["claim_id"] == "mp-aaaaaaaaaa-S1-A4-2"


def test_a_changed_coding_text_or_instrument_is_an_error():
    docs = {**DOCS, "doc_bbbbbbbbbb": {**DOCS["doc_bbbbbbbbbb"], "coding_text_sha256": "other"}}
    rep = chk.check([row(2)], ORDER, docs, RECORDS, TREES)
    assert any("does not match its registered SHA-256" in e[2] for e in rep.errors)
    assert run([row(2)], instrument_errors=["trees changed"]).errors == [("", 0, "trees changed")]


@needs_pilot_draft
def test_the_pilot_instrument_is_the_draft_at_d0e48a2_and_trees_v10():
    assert chk.pilot_instrument_errors() == []
    assert chk.TREES_V10.exists() and chk._sha256(chk.TREES_V10) == chk.TREES_V10_SHA256


def test_gold_needs_the_codebook_freeze_entry_and_matching_hashes():
    assert "not frozen yet" in chk.gold_instrument_errors([{"action": "pilot_freeze"}])[0]
    good = {"action": "codebook_freeze", "at_utc": "x", "codebook_sha256": chk._sha256(chk.CODEBOOK),
            "trees_sha256": chk._sha256(chk.TREES_V11), "criteria_sha256": chk._sha256(chk.CRITERIA)}
    assert chk.gold_instrument_errors([good]) == []
    stale = {**good, "trees_sha256": "0" * 64}
    assert "trees_v1.1.md has SHA-256" in chk.gold_instrument_errors([good, stale])[0]   # the last entry counts


def test_gold_is_refused_when_the_criteria_no_longer_match_the_freeze():
    good = {"action": "codebook_freeze", "at_utc": "x", "codebook_sha256": chk._sha256(chk.CODEBOOK),
            "trees_sha256": chk._sha256(chk.TREES_V11), "criteria_sha256": chk._sha256(chk.CRITERIA)}
    [error] = chk.gold_instrument_errors([{**good, "criteria_sha256": "0" * 64}])
    assert error.startswith("criteria_v1.0.md has SHA-256") and "not the frozen 000" in error
    no_key = {k: v for k, v in good.items() if k != "criteria_sha256"}
    assert chk.gold_instrument_errors([no_key]) == ["the codebook_freeze entry has no criteria_sha256"]
    rep = run([row(2)], instrument_errors=chk.gold_instrument_errors([{**good, "criteria_sha256": "0" * 64}]))
    assert rep.errors and rep.errors[0][2].startswith("criteria_v1.0.md")          # the check refuses


# --- gold sheets (changes_v1.2_from_pilot.md Part C) ---------------------------------

def grow(n, **kw):
    base = {k: v for k, v in row(n).items() if k not in ("q20", "q21")}
    return {**base, "forced_branch": "", **kw}


def run_gold(rows, **kw):
    return chk.check(rows, ORDER, DOCS, RECORDS, TREES_V11, profile=chk.GOLD, **kw)


def test_a_gold_row_has_the_v12_fields_and_versions():
    rep = run_gold([grow(2, sentences="S2-S3", criterion="A1", tree_path="L1.6 > L2e.3",
                         direction="leaning_cut", forced_branch="yes", note="why forced")])
    assert rep.errors == []
    [r] = rep.rows
    assert set(r) == set(chk.GOLD_FIELDS) and "q20" not in r and "q21" not in r
    assert (r["sentence_first"], r["sentence_last"], r["forced_branch"]) == (2, 3, "yes")
    assert (r["codebook_version"], r["trees_version"], r["criteria_version"]) == ("1.2", "1.1", "1.0")
    assert r["path_consistent"] is True                     # a v1.1 path
    assert rep.counts["doc_aaaaaaaaaa"]["forced"] == 1


@pytest.mark.parametrize("changes, message", [
    ({"forced_branch": "yes"}, "the note says why"),
    ({"forced_branch": "no"}, "yes or empty"),
    ({"criterion": "other", "tree_path": "", "direction": "", "forced_branch": "yes", "note": "x"},
     "other has no tree path"),
    ({"criterion": "other", "tree_path": "", "direction": ""}, "the note gives the reason"),
    ({"tree_path": "L1.9"}, "invalid position"),
])
def test_each_gold_error(changes, message):
    rep = run_gold([grow(5, **changes)])
    assert rep.rows == [] and any(message in e[2] for e in rep.errors), rep.errors


def test_gold_exclusions_take_the_refusal_reason():
    refusal = "refusal to comment (§8 count)"
    rep = run_gold([], exclusion_rows=[xrow(2, reason=refusal), xrow(3, reason="other", note="why")])
    assert rep.errors == [] and [x["reason"] for x in rep.exclusions] == [refusal, "other"]
    assert rep.exclusions[0]["codebook_version"] == "1.2"
    assert run([], exclusion_rows=[xrow(2, reason=refusal)]).errors        # not a pilot reason
    assert any("the note says why" in e[2] for e in run_gold([], exclusion_rows=[xrow(2, reason="other")]).errors)


def test_the_gold_sheet_layout(tmp_path):
    from openpyxl import load_workbook
    path = tmp_path / "gold.xlsx"
    sheet.make_sheet(path, [1, 2], gold=True)
    wb = load_workbook(path)
    ws = wb["claims"]
    assert [c.value for c in ws[1]] == list(sheet.GOLD_COLUMNS) and sheet.GOLD_COLUMNS[0] == "position"
    assert "document_id" not in sheet.GOLD_COLUMNS and "q20" not in sheet.GOLD_COLUMNS
    assert [c.value for c in wb["exclusions"][1]] == list(sheet.GOLD_EXCLUSION_COLUMNS)
    dropdowns = {str(dv.sqref)[0] for dv in ws.data_validations.dataValidation}
    letters = {chr(65 + sheet.GOLD_COLUMNS.index(c)) for c in
               ("position", "criterion", "direction", "forced_branch", "attribution_type", "q19")}
    assert dropdowns == letters
    assert [wb["lists"].cell(i, 1).value for i in range(1, 4)] == ["position", 1, 2]
    assert wb.sheetnames == ["claims", "exclusions", "lists", "help"]
    assert ("claims", "position", sheet.GOLD_HELP["position"]) in list(wb["help"].iter_rows(values_only=True))
    assert all(c.comment is None for c in ws[1])                       # no comments: no VML, no "urn:"
    assert [wb["lists"].cell(i, 6).value for i in range(2, 6)] == list(sheet.GOLD_REASONS)
    ws.append([2, "S1", "C1", "L1.2 > L2b.3", "leaning_cut", "yes", "journalist", None, "n"])
    wb.save(path)
    row = sheet.read_sheet(path, gold=True)[0]
    assert (row["position"], row["forced_branch"]) == ("2", "yes")


# --- the sheet ------------------------------------------------------------------------

def test_the_sheet_has_dropdowns_and_is_read_back(tmp_path):
    from openpyxl import load_workbook
    path = tmp_path / "claims.xlsx"
    sheet.make_sheet(path, ORDER)
    with pytest.raises(FileExistsError):
        sheet.make_sheet(path, ORDER)
    wb = load_workbook(path)
    ws = wb["claims"]
    assert [c.value for c in ws[1]] == list(sheet.COLUMNS)
    formulas = {str(dv.sqref)[0]: dv.formula1
                for dv in ws.data_validations.dataValidation}
    assert set(formulas) == {"A", "C", "E", "F", "G", "I"}    # document, criterion, direction, attribution, q19, q21
    lists = wb["lists"]
    assert [lists.cell(i, 2).value for i in range(2, 18)] == list(sheet.CRITERIA_VALUES)
    assert "B2" not in sheet.CRITERIA_VALUES
    ws.append(["doc_aaaaaaaaaa", "S1", "A4", "L1.1 > L2a.5", "leaning_hike", "journalist"])
    ws.append([])
    ws.append(["doc_bbbbbbbbbb", "S2", "other", None, None, "journalist", None, None, None, "why"])
    wb.save(path)
    rows = sheet.read_sheet(path)
    assert [(r["sheet_row"], r["document_id"], r["note"]) for r in rows] == [
        (2, "doc_aaaaaaaaaa", ""), (4, "doc_bbbbbbbbbb", "why")]


def test_the_pilot_sheet_is_filled_for_finished_documents_only(tmp_path):
    path = tmp_path / "pilot.csv"
    cols = ["position", "document_id", "coding_text_sha256", "view_file", "start_time", "end_time",
            "minutes", "claim_rows", "q19_boundary", "q20_repeated", "q21_no_type", "codebook_gaps"]
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerow({"position": 1, "document_id": ORDER[0], "end_time": "10:40", "minutes": "40",
                    "codebook_gaps": "a gap"})
        w.writerow({"position": 2, "document_id": ORDER[1]})
    counts = run([row(2), row(3, q19="yes")]).counts
    assert chk.fill_pilot_sheet(path, ORDER, counts) == 1
    rows = list(csv.DictReader(path.open()))
    assert list(rows[0])[7:14] == list(chk.PILOT_COUNT_COLUMNS)
    assert (rows[0]["claim_rows"], rows[0]["claim_rows_span_verified"], rows[0]["q19_boundary"],
            rows[0]["minutes"], rows[0]["codebook_gaps"]) == ("2", "2", "1", "40", "a gap")
    assert rows[1]["claim_rows"] == ""
    with pytest.raises(ValueError, match="not the stored order"):
        chk.fill_pilot_sheet(path, list(reversed(ORDER)), counts)


# --- exclusions (codebook §6) ---------------------------------------------------------

MARKET = sheet.REASONS[0]


def xrow(n, **kw):
    return {**{"sheet_row": n, "document_id": "doc_aaaaaaaaaa", "sentences": "S3",
               "reason": MARKET, "q19": "", "note": ""}, **kw}


def test_an_exclusion_is_written_with_its_text_and_counted():
    rep = run([row(2, sentences="S1-S2")], exclusion_rows=[xrow(2, q19="yes"),
                                                           xrow(3, sentences="S2", reason="Reuters poll")])
    assert rep.errors == []
    assert [x["verbatim_text"] for x in rep.exclusions] == ["Invented A three.", "Invented A two."]
    assert (rep.exclusions[0]["reason"], rep.exclusions[0]["q19"], rep.exclusions[0]["coder"],
            rep.exclusions[0]["meeting_id"]) == (MARKET, "yes", "manual_primary", "2025-04-17")
    assert set(rep.exclusions[0]) == set(chk.EXCLUSION_FIELDS)
    assert rep.counts["doc_aaaaaaaaaa"]["excluded"] == 2 and rep.counts["doc_aaaaaaaaaa"]["rows"] == 1
    assert rep.counts["doc_aaaaaaaaaa"]["span_verified"] == 1         # the D5 count: claim rows only
    assert rep.notices == [("doc_aaaaaaaaaa", "exclusions row 3", "S2 is also in a claim row")]


def test_q19_counts_rows_of_both_tabs():
    rep = run([row(2, q19="yes"), row(3, sentences="S2")],
              exclusion_rows=[xrow(2, q19="yes"), xrow(3, sentences="S1")])
    assert rep.counts["doc_aaaaaaaaaa"]["q19"] == 2


@pytest.mark.parametrize("changes, message", [
    ({"reason": "analyst"}, "is not one of"),
    ({"reason": "other"}, "the note says why"),
    ({"q19": "no"}, "yes or empty"),
    ({"sentences": "S9"}, "has S1-S3"),
    ({"sentences": ""}, "write S12"),
    ({"document_id": "doc_cccccccccc"}, "not a pilot document"),
])
def test_each_exclusion_error(changes, message):
    rep = run([], exclusion_rows=[xrow(4, **changes)])
    assert rep.exclusions == []
    assert any(message in e[2] and e[1] == "exclusions row 4" for e in rep.errors), rep.errors


def test_a_new_sheet_has_the_exclusions_tab(tmp_path):
    from openpyxl import load_workbook
    path = tmp_path / "claims.xlsx"
    sheet.make_sheet(path, ORDER)
    wb = load_workbook(path)
    assert wb.sheetnames == ["claims", "exclusions", "lists"]
    ws = wb["exclusions"]
    assert [c.value for c in ws[1]] == list(sheet.EXCLUSION_COLUMNS)
    formulas = {str(dv.sqref)[0]: dv.formula1 for dv in ws.data_validations.dataValidation}
    assert formulas == {"A": "=lists!$A$2:$A$3", "C": "=lists!$F$2:$F$4", "D": "=lists!$E$2:$E$2"}
    assert [wb["lists"].cell(i, 6).value for i in range(2, 5)] == list(sheet.REASONS)
    assert sheet.read_sheet(path, sheet.EXCLUSIONS) == []


def test_the_tab_is_added_to_an_existing_sheet_and_its_rows_stay(tmp_path):
    from openpyxl import load_workbook
    path = tmp_path / "claims.xlsx"
    sheet.make_sheet(path, ORDER)
    wb = load_workbook(path)                       # as a sheet made before the tab existed
    del wb["exclusions"]
    for i in range(2, 5):
        wb["lists"].cell(i, 6).value = None
    wb["lists"].cell(1, 6).value = None
    wb["claims"].append(["doc_aaaaaaaaaa", "S1", "A4", "L1.1 > L2a.5", "leaning_hike", "journalist"])
    wb.save(path)
    with pytest.raises(ValueError, match="no exclusions tab"):
        sheet.read_sheet(path, sheet.EXCLUSIONS)
    before = sheet.read_sheet(path)
    sheet.add_exclusions_tab(path)
    assert sheet.read_sheet(path) == before and len(before) == 1
    wb = load_workbook(path)
    assert len(wb["claims"].data_validations.dataValidation) == 6       # the claims dropdowns stay
    assert len(wb["exclusions"].data_validations.dataValidation) == 3
    with pytest.raises(ValueError, match="already has"):
        sheet.add_exclusions_tab(path)
