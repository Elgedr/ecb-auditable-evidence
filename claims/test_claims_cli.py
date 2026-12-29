"""End to end: an invented registry with three documents and their coding
texts, the claims sheet made and filled, then the check."""

import csv
import subprocess

import pytest

from claims import check as chk
from claims import claims_cli
from claims.check import FIELDS
from registry.store import Registry


def _has_pilot_draft() -> bool:
    try:
        return subprocess.run(["git", "-C", str(chk.REPO), "cat-file", "-e",
                               f"{chk.CODEBOOK_DRAFT_COMMIT}^{{commit}}"], capture_output=True).returncode == 0
    except OSError:
        return False


# the pilot checks its codebook draft against this commit, which is only in the private repository
needs_pilot_draft = pytest.mark.skipif(not _has_pilot_draft(),
                                       reason="needs commit d0e48a2 (the pilot's codebook draft)")


M = "2025-04-17"
BODY = ("<div><p class=\"tr-story-p1\">FRANKFURT, March 10 (Reuters) - "
        + " ".join(f"Invented sentence number {i} about rates." for i in range(20))
        + "</p></div>")


@pytest.fixture
def root(tmp_path):
    from test_registry import register
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=3, tool_version="test")
    reg.import_candidates("Q0001", [{"story_id": f"m{i}", "headline": f"Invented headline {i}",
                                     "published_at_utc": f"2025-03-1{i}T09:00:00Z"} for i in range(3)])
    register(reg, {f"m{i}": BODY for i in range(3)})
    reg.apply_screening([{"candidate_id": c.candidate_id, "doc_type": "news"} for c in reg.candidates])
    reg.rank_meeting(M)
    reg.add_documents(M)
    reg.build_coding_texts()
    order = sorted(d.document_id for d in reg.documents)
    (tmp_path / "work").mkdir(exist_ok=True)
    with (tmp_path / "work" / f"pilot_order_{M}.csv").open("w", newline="") as fh:
        fh.write("position,document_id\n" + "".join(f"{i},{d}\n" for i, d in enumerate(order, 1)))
    with (tmp_path / "work" / f"pilot_sheet_{M}.csv").open("w", newline="") as fh:
        fh.write("position,document_id,coding_text_sha256,view_file,start_time,end_time,minutes,"
                 "claim_rows,q19_boundary,q20_repeated,q21_no_type,codebook_gaps\n")
        for i, d in enumerate(order, 1):
            fh.write(f"{i},{d},,,{'10:00' if i == 1 else ''},{'10:30' if i == 1 else ''},"
                     f"{'30' if i == 1 else ''},,,,,\n")
    return tmp_path, order


def fill(path, rows):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    for r in rows:
        wb["claims"].append(r)
    wb.save(path)


@needs_pilot_draft
def test_make_sheet_then_check(root, capsys):
    tmp, order = root
    args = ["--root", str(tmp)]
    assert claims_cli.main(args + ["make-sheet"]) == 0
    sheet = tmp / "coding" / f"claims_pilot_{M}.xlsx"
    assert sheet.exists()
    with pytest.raises(SystemExit, match="never overwritten"):
        claims_cli.main(args + ["make-sheet"])

    fill(sheet, [[order[0], "S2", "B2", "L1.1", "neutral", "journalist"]])
    assert claims_cli.main(args + ["check"]) == 1
    out = capsys.readouterr().out
    assert f"ERROR {order[0]}" in out and "row 2: criterion B2 is retired" in out
    assert not (tmp / "coding" / f"claims_pilot_{M}.csv").exists()

    from openpyxl import load_workbook
    wb = load_workbook(sheet)
    wb["claims"].delete_rows(2)
    wb.save(sheet)
    fill(sheet, [[order[0], "S2-S3", "C1", "L1.3", "neutral", "ecb_board_named", "yes"],
                 [order[0], "S1", "other", None, None, "journalist", None, None, "yes", "no fit"],
                 [order[1], "S1", "A4", "L1.2 > L2b.5", "leaning_cut", "external_named",
                  None, f"{order[0]} S2"]])
    from openpyxl import load_workbook
    wb = load_workbook(sheet)
    wb["exclusions"].append([order[0], "S5", "Reuters poll", None, None])
    wb["exclusions"].append([order[0], "S6", "other", "yes", "invented reason"])
    wb.save(sheet)
    assert claims_cli.main(args + ["check"]) == 0
    out = capsys.readouterr().out
    assert "3 claim rows written" in out and "counts filled for 1 documents" in out
    assert "2 exclusions written" in out
    excl = list(csv.DictReader((tmp / "coding" / f"exclusions_pilot_{M}.csv").open()))
    assert [(x["sentences"], x["verbatim_text"], x["reason"]) for x in excl] == [
        ("S5", "Invented sentence number 4 about rates.", "Reuters poll"),
        ("S6", "Invented sentence number 5 about rates.", "other")]
    rows = list(csv.DictReader((tmp / "coding" / f"claims_pilot_{M}.csv").open()))
    assert tuple(rows[0]) == FIELDS and len(rows) == 3
    assert rows[0]["verbatim_span"] == ("Invented sentence number 1 about rates. "
                                        "Invented sentence number 2 about rates.")
    assert (rows[0]["span_verified"], rows[0]["path_consistent"], rows[0]["meeting_id"]) == (
        "True", "True", M)
    pilot = list(csv.DictReader((tmp / "work" / f"pilot_sheet_{M}.csv").open()))
    assert (pilot[0]["claim_rows"], pilot[0]["claim_rows_span_verified"], pilot[0]["other_rows"],
            pilot[0]["q19_boundary"], pilot[0]["q21_no_type"], pilot[0]["minutes"],
            pilot[0]["excluded_rows"]) == ("2", "2", "1", "2", "1", "30", "2")   # q19: one row in each tab
    assert pilot[1]["claim_rows"] == ""                        # no end_time yet


def test_output_inside_the_repository_is_refused(root):
    tmp, _ = root
    with pytest.raises(SystemExit, match="inside the code repository"):
        claims_cli.main(["--root", str(tmp), "make-sheet", "--out",
                         str(claims_cli.REPO / "claims" / "x.xlsx")])


@needs_pilot_draft
def test_a_sheet_without_the_tab_is_refused_until_it_is_added(root, capsys):
    from openpyxl import load_workbook
    tmp, order = root
    args = ["--root", str(tmp)]
    claims_cli.main(args + ["make-sheet"])
    path = tmp / "coding" / f"claims_pilot_{M}.xlsx"
    wb = load_workbook(path)
    del wb["exclusions"]
    wb["claims"].append([order[0], "S1", "C1", "L1.3", "neutral", "journalist"])
    wb.save(path)
    with pytest.raises(SystemExit, match="run add-exclusions-tab"):
        claims_cli.main(args + ["check"])
    assert claims_cli.main(args + ["add-exclusions-tab"]) == 0
    assert "its 1 claim rows are unchanged" in capsys.readouterr().out
    assert claims_cli.main(args + ["check"]) == 0


@needs_pilot_draft
@pytest.mark.parametrize("lock", ["~$claims_pilot_2025-04-17.xlsx", "~$aims_pilot_2025-04-17.xlsx",
                                  ".~lock.claims_pilot_2025-04-17.xlsx#"])
def test_a_sheet_open_in_a_spreadsheet_program_is_not_touched(root, lock):
    tmp, order = root
    args = ["--root", str(tmp)]
    claims_cli.main(args + ["make-sheet"])
    path = tmp / "coding" / f"claims_pilot_{M}.xlsx"
    before = path.read_bytes()
    (path.parent / lock).write_text("")
    for command in (["check"], ["add-exclusions-tab"]):
        with pytest.raises(SystemExit, match="open in a spreadsheet program"):
            claims_cli.main(args + command)
    assert path.read_bytes() == before
    assert not (tmp / "coding" / f"claims_pilot_{M}.csv").exists()
    (path.parent / lock).unlink()
    assert claims_cli.main(args + ["check"]) == 0


def test_an_open_pilot_sheet_stops_the_check(root):
    tmp, _ = root
    args = ["--root", str(tmp)]
    claims_cli.main(args + ["make-sheet"])
    (tmp / "work" / f"~$pilot_sheet_{M}.csv").write_text("")
    with pytest.raises(SystemExit, match="pilot_sheet_2025-04-17.csv is open"):
        claims_cli.main(args + ["check"])


@needs_pilot_draft
def test_dry_run_checks_and_writes_nothing(root, capsys):
    tmp, order = root
    args = ["--root", str(tmp)]
    claims_cli.main(args + ["make-sheet"])
    fill(tmp / "coding" / f"claims_pilot_{M}.xlsx", [[order[0], "S1", "C1", "L1.3", "neutral", "journalist"]])
    pilot = (tmp / "work" / f"pilot_sheet_{M}.csv").read_bytes()
    assert claims_cli.main(args + ["check", "--dry-run"]) == 0
    assert "no errors; 1 claim rows, 0 exclusions (--dry-run: nothing written)" in capsys.readouterr().out
    assert not (tmp / "coding" / f"claims_pilot_{M}.csv").exists()
    assert (tmp / "work" / f"pilot_sheet_{M}.csv").read_bytes() == pilot


# --- gold coding (collection/gold_rules.md) ---------------------------------------------

def gold_root(root, monkeypatch, meetings=(M,)):
    from claims import gold
    tmp, order = root
    monkeypatch.setattr(gold, "gold_meetings", lambda: set(meetings))
    return tmp, ["--root", str(tmp)]


def freeze(tmp):
    from claims import check as chk
    Registry.load(tmp).log_event("codebook_freeze", {"codebook_sha256": chk._sha256(chk.CODEBOOK),
                                                     "trees_sha256": chk._sha256(chk.TREES_V11),
                                                     "criteria_sha256": chk._sha256(chk.CRITERIA)})


def gold_files(tmp):
    from claims import gold
    return tmp / gold.SHEET_FILE, tmp / gold.TIMING_FILE, tmp / gold.VIEWS_DIR


def scan_folder(folder):
    """Every identifying pattern, counted over every file in the coder's folder."""
    from claims import gold
    total = {k: 0 for k in gold.IDENTIFYING}
    for f in folder.rglob("*"):
        if f.is_file():
            text = f.read_bytes().decode("latin-1")
            if f.suffix == ".xlsx":
                import zipfile
                with zipfile.ZipFile(f) as z:
                    text = "".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
            for k, v in gold.scan(text).items():
                total[k] += v
    return total


def test_the_gold_order_is_the_seed_76_shuffle_and_the_same_every_run(root, monkeypatch, capsys):
    import random
    from claims import gold
    tmp, args = gold_root(root, monkeypatch)
    reg = Registry.load(tmp)
    ids = gold.gold_document_ids(reg, {M})
    expected = sorted(ids)
    random.Random(76).shuffle(expected)
    assert gold.draw(ids) == expected == gold.draw(list(reversed(ids))) == gold.draw(ids)
    assert claims_cli.main(args + ["gold-order"]) == 0
    stored = (tmp / "work" / "gold_order.csv").read_text()
    assert stored == "position,document_id\n" + "".join(f"{i},{d}\n" for i, d in enumerate(expected, 1))
    entry = Registry.load(tmp).log_entries()[-1]
    assert (entry["action"], entry["seed"], entry["k"]) == ("gold_order", 76, 10)
    assert entry["order_sha256"] == gold.sha256(tmp / "work" / "gold_order.csv")
    with pytest.raises(SystemExit, match="drawn once and never redrawn"):
        claims_cli.main(args + ["gold-order"])


def test_a_gold_meeting_not_yet_ranked_is_refused(root, monkeypatch):
    tmp, args = gold_root(root, monkeypatch, meetings=(M, "2025-06-05"))
    for command in (["gold-order"], ["make-sheet", "--gold"]):
        with pytest.raises(SystemExit, match="1 gold meetings are not ranked yet: 2025-06-05"):
            claims_cli.main(args + command)
    assert not (tmp / "work" / "gold_order.csv").exists()


def test_the_gold_sheets_name_positions_only(root, monkeypatch, capsys):
    from openpyxl import load_workbook
    from claims import check as chk, gold
    tmp, args = gold_root(root, monkeypatch)
    with pytest.raises(SystemExit, match="no gold order"):
        claims_cli.main(args + ["make-sheet", "--gold"])
    claims_cli.main(args + ["gold-order"])
    order = gold.read_order(tmp / "work" / "gold_order.csv")
    with pytest.raises(SystemExit, match="not frozen yet"):
        claims_cli.main(args + ["make-sheet", "--gold"])
    freeze(tmp)
    assert claims_cli.main(args + ["make-sheet", "--gold"]) == 0
    assert "view copies: header line replaced 3, document ID 0, candidate ID 0, story ID 0, date 0" \
        in capsys.readouterr().out
    sheet_path, timing, views = gold_files(tmp)
    assert sorted(p.name for p in views.iterdir()) == ["001.txt", "002.txt", "003.txt"]
    assert (views / "002.txt").read_text().splitlines()[0] == "Position 002"
    body = (views / "002.txt").read_text().splitlines()[1:]
    assert body == (tmp / "coding" / "views" / f"{order[1]}.txt").read_text().splitlines()[1:]
    assert scan_folder(tmp / gold.GOLD_DIR) == {k: 0 for k in gold.IDENTIFYING}
    wb = load_workbook(sheet_path)
    assert wb["claims"]["A1"].value == "position" and wb["exclusions"]["A1"].value == "position"
    assert [v for (v,) in wb["lists"].iter_rows(min_row=2, max_col=1, values_only=True) if v] == [1, 2, 3]
    rows = list(csv.DictReader(timing.open()))
    assert tuple(rows[0]) == gold.TIMING_COLUMNS and "document_id" not in rows[0]
    assert [(r["position"], r["view_file"]) for r in rows] == [(str(i), f"views/{i:03d}.txt") for i in (1, 2, 3)]
    with pytest.raises(SystemExit, match="never overwritten"):
        claims_cli.main(args + ["make-sheet", "--gold"])

    fill(sheet_path, [[1, "S1", "A1", "L1.6 > L2e.3", "leaning_cut", "yes", "journalist", None, "forced: why"],
                      [2, "S2", "C1", "L1.2 > L2b.3", "leaning_cut", None, "ecb_board_named"],
                      [7, "S1", "C1", "L1.3", "neutral", None, "journalist"]])
    rows[0].update(date_utc="2026-11-20", start_utc="10:00", end_utc="10:12")
    with timing.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert claims_cli.main(args + ["check", "--gold"]) == 1
    out = capsys.readouterr().out
    assert "position 7" in out and "doc_" not in out                          # problems by position
    wb = load_workbook(sheet_path)
    wb["claims"].delete_rows(4)
    wb.save(sheet_path)
    with pytest.raises(SystemExit, match="--by-meeting is refused until every position has its date"):
        claims_cli.main(args + ["check", "--gold", "--by-meeting"])
    assert claims_cli.main(args + ["check", "--gold"]) == 0
    out = capsys.readouterr().out
    assert "doc_" not in out and M not in out
    claims = list(csv.DictReader((tmp / gold.CLAIMS_OUT).open()))             # in work/, not coding/gold
    assert tuple(claims[0]) == chk.GOLD_FIELDS and [r["document_id"] for r in claims] == order[:2]
    assert [(r["forced_branch"], r["codebook_version"], r["trees_version"]) for r in claims] == [
        ("yes", "1.2", "1.1"), ("", "1.2", "1.1")]
    filled = list(csv.DictReader(timing.open()))
    assert (filled[0]["claim_rows"], filled[0]["forced_rows"], filled[0]["minutes"], filled[1]["claim_rows"]) \
        == ("1", "1", "12", "")
    for r in filled[1:]:
        r.update(date_utc="2026-11-20", start_utc="11:00", end_utc="11:05")
    with timing.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filled[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(filled)
    assert claims_cli.main(args + ["check", "--gold", "--by-meeting"]) == 0   # all times in: allowed
    assert f"{M}          3" in capsys.readouterr().out
    # Once coding starts, the only dates are the coder's own, in date_utc.
    assert scan_folder(tmp / gold.GOLD_DIR) == {**{k: 0 for k in gold.IDENTIFYING}, "date": 3}


def test_a_view_copy_loses_what_would_identify_it(tmp_path):
    from claims import gold
    (tmp_path / "coding" / "views").mkdir(parents=True)
    (tmp_path / "coding" / "views" / "doc_aaaaaaaaaa.txt").write_text(
        "Document doc_aaaaaaaaaa\n\nHeadline (context only; no claim is coded from it):\nInvented\n\n"
        "S1  Invented: see doc_bbbbbbbbbb, C01234 and urn:newsml:x:1 on 2024-03-07.\n")
    removed = gold.write_views(tmp_path, ["doc_aaaaaaaaaa"])
    assert removed == {"header line replaced": 1, "document ID": 1, "candidate ID": 1, "story ID": 1, "date": 1}
    text = (tmp_path / gold.VIEWS_DIR / "001.txt").read_text()
    assert text.startswith("Position 001") and gold.scan(text) == {k: 0 for k in gold.IDENTIFYING}
    assert text.count("[removed]") == 4


def test_check_gold_refuses_a_document_outside_the_gold_meetings_and_an_edited_order(root, monkeypatch):
    from claims import gold
    tmp, args = gold_root(root, monkeypatch)
    claims_cli.main(args + ["gold-order"])
    freeze(tmp)
    claims_cli.main(args + ["make-sheet", "--gold"])
    path = tmp / "work" / "gold_order.csv"
    text = path.read_text()
    path.write_text(text + "4,doc_0000000000\n")
    with pytest.raises(SystemExit, match="never edited by hand"):
        claims_cli.main(args + ["check", "--gold"])
    path.write_text(text)
    monkeypatch.setattr(gold, "gold_meetings", lambda: {"2024-10-17"})
    with pytest.raises(SystemExit, match=r"position 1: not a document of a gold meeting"):
        claims_cli.main(args + ["check", "--gold"])


def gold_meeting_with_documents(tmp_path, monkeypatch, n=13):
    from claims import gold
    from test_ranking import import_and_screen
    from test_registry import register
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-06",
                  date_to="2025-04-17", date_zone="Europe/Lisbon", run_at_utc="2025-11-03T10:00:00Z",
                  hits=60, tool_version="test")
    import_and_screen(reg, n)
    reg.rank_meeting(M)
    register(reg, {})
    reg.add_documents(M)
    monkeypatch.setattr(gold, "gold_meetings", lambda: {M})
    args = ["--root", str(tmp_path)]
    claims_cli.main(args + ["gold-order"])
    Registry.load(tmp_path).build_coding_texts(document_ids=gold.read_order(tmp_path / "work" / "gold_order.csv"))
    freeze(tmp_path)
    claims_cli.main(args + ["make-sheet", "--gold"])
    return args


def write_timing(path, rows):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def test_d8_replacements_get_the_next_positions_in_the_order_they_arise(tmp_path, monkeypatch, capsys):
    from claims import gold
    from registry.schema import document_id_for
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    before = gold.read_order(tmp_path / "work" / "gold_order.csv")
    assert len(before) == 10
    reg = Registry.load(tmp_path)
    selected = sorted((c for c in reg.candidates if c.status.value == "selected"), key=lambda c: c.rank)
    r1 = reg.exclude_after_read(selected[4].candidate_id, "E3", "invented")
    r2 = reg.exclude_after_read(selected[1].candidate_id, "E3", "invented")
    assert claims_cli.main(args + ["gold-order", "--add-replacements"]) == 0
    after = gold.read_order(tmp_path / "work" / "gold_order.csv")
    new = [document_id_for(Registry.load(tmp_path).candidate(c).story_id) for c in (r1, r2)]
    assert after == before + new                                   # excluded ones keep their places
    entry = [e for e in Registry.load(tmp_path).log_entries() if e["action"] == "gold_order_append"][-1]
    assert entry["added"] == new
    sheet_path, timing, views = gold_files(tmp_path)
    assert [r["position"] for r in csv.DictReader(timing.open())] == [str(i) for i in range(1, 13)]
    assert (views / "011.txt").exists() and (views / "012.txt").exists()
    from openpyxl import load_workbook
    lists = load_workbook(sheet_path)["lists"]
    assert [v for (v,) in lists.iter_rows(min_row=2, max_col=1, values_only=True) if v] == list(range(1, 13))
    assert claims_cli.main(args + ["gold-order", "--add-replacements"]) == 0
    assert "no D8 replacements to add" in capsys.readouterr().out
    assert scan_folder(tmp_path / gold.GOLD_DIR) == {k: 0 for k in gold.IDENTIFYING}


def test_the_gold_sheet_offers_the_v11_tree_paths(tmp_path, monkeypatch):
    from openpyxl import load_workbook
    from claims import check as chk, sheet, trees
    gold_meeting_with_documents(tmp_path, monkeypatch)
    wb = load_workbook(gold_files(tmp_path)[0])
    paths = [v for (v,) in wb["lists"].iter_rows(min_row=2, min_col=7, max_col=7, values_only=True) if v]
    assert paths == trees.path_choices(trees.load(chk.TREES_V11))
    for new in ("L1.6 > L2e.1", "L1.7 > L2f.3", "L1.8", "L1.1 > L2a.3", "L1.2 > L2b.3"):
        assert new in paths
    col = chr(65 + sheet.GOLD_COLUMNS.index("tree_path"))
    assert any(str(dv.sqref).startswith(col) and dv.formula1.startswith("=lists!$G$2")
               for dv in wb["claims"].data_validations.dataValidation)


def test_the_timing_sheet_takes_utc_times_and_refuses_bad_ones(tmp_path, monkeypatch, capsys):
    from claims import gold
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    timing = gold_files(tmp_path)[1]
    _, rows = gold.read_timing(timing)
    rows[0].update(date_utc="20.11.2026", start_utc="10:00", end_utc="9:5")
    rows[1].update(date_utc="2026-11-20", start_utc="23:50", end_utc="00:10", minutes="15")
    rows[2].update(d8_code="E3")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["check", "--gold", "--dry-run"]) == 1
    out = capsys.readouterr().out
    for msg in ("write YYYY-MM-DD (UTC)", "end_utc '9:5': write HH:MM (UTC)",
                "minutes 15 is not end - start - break_minutes (20)", "d8_code needs a d8_note"):
        assert msg in out
    assert "ERROR position 1" in out and "doc_" not in out
    rows[0].update(date_utc="2026-11-20", end_utc="10:25")
    rows[1].update(minutes="")
    rows[2].update(d8_code="", d8_note="")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["check", "--gold"]) == 0
    _, filled = gold.read_timing(timing)
    assert [r["minutes"] for r in filled[:3]] == ["25", "20", ""]            # past midnight: 20


def test_a_d8_case_goes_from_the_timing_sheet_to_the_end_of_the_order(tmp_path, monkeypatch, capsys):
    from claims import gold
    from registry.schema import document_id_for
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    order = gold.read_order(tmp_path / "work" / "gold_order.csv")
    _, timing, views = gold_files(tmp_path)
    _, rows = gold.read_timing(timing)
    rows[3].update(d8_code="E3", d8_note="invented: the ECB is named only in paragraph 5")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["gold-d8"]) == 0
    out = capsys.readouterr().out
    assert "position 4: excluded after reading as E3" in out and "positions 11-11" in out
    assert "doc_" not in out
    reg = Registry.load(tmp_path)
    excluded = next(c for c in reg.candidates if document_id_for(c.story_id) == order[3])
    assert (excluded.status.value, excluded.exclusion_code.value) == ("excluded", "E3")
    assert excluded.note.startswith("D8 (gold coding): invented")
    after = gold.read_order(tmp_path / "work" / "gold_order.csv")
    assert after[:10] == order and len(after) == 11                     # its place kept, one added
    replacement = reg.candidate(next(e["replacement"] for e in reg.log_entries()
                                     if e.get("action") == "exclude_after_read"))
    assert after[10] == document_id_for(replacement.story_id) and replacement.replaces == excluded.candidate_id
    _, rows = gold.read_timing(timing)
    assert [r["position"] for r in rows] == [str(i) for i in range(1, 12)] and (views / "011.txt").exists()
    assert (tmp_path / "coding" / f"{after[10]}.json").exists()           # its coding text built
    assert claims_cli.main(args + ["gold-d8"]) == 0                    # applied once only
    assert "no new D8 cases" in capsys.readouterr().out
    assert gold.read_order(tmp_path / "work" / "gold_order.csv") == after


def test_break_minutes_are_taken_off_and_checked(tmp_path, monkeypatch, capsys):
    from claims import gold
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    timing = gold_files(tmp_path)[1]
    _, rows = gold.read_timing(timing)
    assert list(rows[0])[4:7] == ["end_utc", "break_minutes", "minutes"]
    rows[0].update(date_utc="2026-11-19", start_utc="10:00", end_utc="10:40", break_minutes="5")
    rows[1].update(date_utc="2026-11-19", start_utc="11:00", end_utc="11:20", break_minutes="1.5")
    rows[2].update(date_utc="2026-11-19", start_utc="12:00", end_utc="12:10", break_minutes="10")
    rows[3].update(break_minutes="3")
    rows[4].update(date_utc="2026-11-19", start_utc="13:00", end_utc="13:30", break_minutes="5", minutes="30")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["check", "--gold", "--dry-run"]) == 1
    out = capsys.readouterr().out
    for msg in ("break_minutes '1.5': a whole number", "break_minutes 10 is not shorter than end - start (10)",
                "break_minutes without a date, start and end",
                "minutes 30 is not end - start - break_minutes (25)"):
        assert msg in out
    for r in rows[1:5]:
        r.update(date_utc="", start_utc="", end_utc="", break_minutes="", minutes="")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["check", "--gold"]) == 0
    _, filled = gold.read_timing(timing)
    assert (filled[0]["minutes"], filled[1]["minutes"]) == ("35", "")       # 40 - 5


def fill_all_times(timing):
    from claims import gold
    _, rows = gold.read_timing(timing)
    for i, r in enumerate(rows):
        r.update(date_utc="2026-11-19", start_utc=f"{8 + i:02d}:00", end_utc=f"{8 + i:02d}:20")
    write_timing(timing, rows)


def test_gold_freeze_logs_the_four_hashes_once(tmp_path, monkeypatch, capsys):
    import hashlib
    from claims import gold
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    sheet_path, timing, _ = gold_files(tmp_path)
    fill(sheet_path, [[1, "S1", "C1", "L1.3", "neutral", None, "journalist"]])
    with pytest.raises(SystemExit, match="10 positions have no date, start or end yet"):
        claims_cli.main(args + ["gold-freeze"])
    fill_all_times(timing)
    assert claims_cli.main(args + ["gold-freeze"]) == 0
    out = capsys.readouterr().out
    assert "doc_" not in out
    entry = [e for e in Registry.load(tmp_path).log_entries() if e["action"] == "gold_freeze"]
    assert len(entry) == 1 and entry[0]["positions"] == 10
    files = {"claims_gold.xlsx": sheet_path, "claims_gold.csv": tmp_path / gold.CLAIMS_OUT,
             "exclusions_gold.csv": tmp_path / gold.EXCLUSIONS_OUT, "gold_timing_sheet.csv": timing}
    assert entry[0]["files_sha256"] == {k: hashlib.sha256(v.read_bytes()).hexdigest() for k, v in files.items()}
    assert entry[0]["order_sha256"] == gold.sha256(tmp_path / "work" / "gold_order.csv")
    _, rows = gold.read_timing(timing)
    assert rows[0]["claim_rows"] == "1" and rows[0]["minutes"] == "20"     # the check ran before hashing
    with pytest.raises(SystemExit, match="gold-freeze runs once"):
        claims_cli.main(args + ["gold-freeze"])


def test_gold_freeze_refuses_when_the_check_finds_errors(tmp_path, monkeypatch, capsys):
    from claims import gold
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    sheet_path, timing, _ = gold_files(tmp_path)
    fill(sheet_path, [[1, "S1", "B2", "L1.3", "neutral", None, "journalist"]])        # B2 is retired
    fill_all_times(timing)
    with pytest.raises(SystemExit, match="found errors: nothing frozen"):
        claims_cli.main(args + ["gold-freeze"])
    assert not [e for e in Registry.load(tmp_path).log_entries() if e["action"] == "gold_freeze"]


def test_gold_freeze_counts_d8_replacements_as_positions(tmp_path, monkeypatch, capsys):
    from claims import gold
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    _, timing, _ = gold_files(tmp_path)
    _, rows = gold.read_timing(timing)
    rows[2].update(d8_code="E3", d8_note="invented: fails D3 on the full text")
    write_timing(timing, rows)
    assert claims_cli.main(args + ["gold-d8"]) == 0                      # position 11 added
    _, rows = gold.read_timing(timing)
    for i, r in enumerate(rows[:10]):
        r.update(date_utc="2026-11-19", start_utc=f"{8 + i:02d}:00", end_utc=f"{8 + i:02d}:20")
    write_timing(timing, rows)
    with pytest.raises(SystemExit, match="1 positions have no date, start or end yet \\(first: 11\\)"):
        claims_cli.main(args + ["gold-freeze"])


# --- the second coder's training packet (claims/second.py) ------------------------------

def second_root(root, monkeypatch):
    from claims import second
    tmp, order = root
    monkeypatch.setattr(second, "DOCUMENTS", 3)
    return tmp, ["--root", str(tmp)]


def ready_for_training(tmp):
    Registry.load(tmp).log_event("d19_agreement", {"invented": True})
    freeze(tmp)


def encrypted_zip(packet, out, extra=None):
    import shutil
    import subprocess
    if shutil.which("zip") is None:
        pytest.skip("no zip program")
    if extra:
        (packet / extra).write_text("x")
    subprocess.run(["zip", "-qr", "-P", "invented", str(out), packet.name], cwd=packet.parent, check=True)
    if extra:
        (packet / extra).unlink()
    return out


def test_the_training_packet_waits_for_d19_and_names_positions_only(root, monkeypatch, capsys):
    import random
    from openpyxl import load_workbook
    from claims import gold, second
    tmp, args = second_root(root, monkeypatch)
    freeze(tmp)
    with pytest.raises(SystemExit, match="D19 re-check is not finished"):
        claims_cli.main(args + ["second-training"])
    Registry.load(tmp).log_event("d19_agreement", {"invented": True})
    assert claims_cli.main(args + ["second-training"]) == 0
    out = capsys.readouterr().out
    assert "doc_" not in out and "header line replaced 3, document ID 0" in out
    ids = gold.read_order(tmp / "work" / f"pilot_order_{M}.csv")
    expected = sorted(ids)
    random.Random(93).shuffle(expected)
    assert gold.read_order(tmp / second.KEY_FILE) == expected                 # the key, in work/
    packet = tmp / second.PACKET_DIR
    assert sorted(p.name for p in (packet / "views").iterdir()) == ["001.txt", "002.txt", "003.txt"]
    view = (packet / "views" / "002.txt").read_text().splitlines()
    assert view[0] == "Position 002"
    assert view[1:] == (tmp / "coding" / "views" / f"{expected[1]}.txt").read_text().splitlines()[1:]
    for src in second.INSTRUMENT:
        assert (packet / "instrument" / src.name).read_bytes() == src.read_bytes()
    wb = load_workbook(packet / second.SHEET_NAME)
    assert wb.sheetnames == ["claims", "exclusions", "lists", "help"]
    assert [v for (v,) in wb["lists"].iter_rows(min_row=2, max_col=1, values_only=True) if v] == [1, 2, 3]
    rows = list(csv.DictReader((packet / second.TIMING_NAME).open()))
    assert tuple(rows[0]) == second.TIMING_COLUMNS
    assert [(r["position"], r["view_file"]) for r in rows] == [(str(i), f"views/{i:03d}.txt") for i in (1, 2, 3)]
    outside = {k: 0 for k in gold.IDENTIFYING}
    for f in packet.rglob("*"):
        if f.is_file():
            for k, n in second.scan(f).items():
                if k != "date" or "instrument" not in f.parts:
                    outside[k] += n
    assert outside == {k: 0 for k in gold.IDENTIFYING}
    assert not any(e.get("action") == second.TRANSFER for e in Registry.load(tmp).log_entries())
    with pytest.raises(SystemExit, match="built once"):
        claims_cli.main(args + ["second-training"])


def test_the_transfer_is_logged_once_from_the_encrypted_zip_of_the_packet(root, monkeypatch, capsys):
    import hashlib
    import shutil
    import subprocess
    from claims import gold, second
    tmp, args = second_root(root, monkeypatch)
    ready_for_training(tmp)
    claims_cli.main(args + ["second-training"])
    packet = tmp / second.PACKET_DIR
    send = args + ["second-transfer", "--sent-at", "2026-11-23T14:05Z", "--channel", "email"]
    if shutil.which("zip") is None:
        pytest.skip("no zip program")
    plain = tmp / "plain.zip"
    subprocess.run(["zip", "-qr", str(plain), packet.name], cwd=packet.parent, check=True)
    with pytest.raises(SystemExit, match="not encrypted"):
        claims_cli.main(send + ["--zip", str(plain)])
    with pytest.raises(SystemExit, match=r"\.DS_Store: in the zip but not in the packet"):
        claims_cli.main(send + ["--zip", str(encrypted_zip(packet, tmp / "extra.zip", ".DS_Store"))])
    z = encrypted_zip(packet, tmp / "training.zip")
    with pytest.raises(SystemExit, match="in the future"):
        claims_cli.main(args + ["second-transfer", "--sent-at", "2999-01-01T00:00Z", "--channel", "email",
                                "--zip", str(z)])
    capsys.readouterr()
    assert claims_cli.main(send + ["--zip", str(z)]) == 0
    assert "doc_" not in capsys.readouterr().out
    entry = Registry.load(tmp).log_entries()[-1]
    assert (entry["action"], entry["purpose"], entry["sent_at_utc"], entry["channel"]) == (
        second.TRANSFER, "training", "2026-11-23T14:05Z", "email")
    assert entry["document_ids"] == sorted(gold.read_order(tmp / second.KEY_FILE))
    assert entry["zip_sha256"] == hashlib.sha256(z.read_bytes()).hexdigest()
    assert entry["files_sha256"] == second.files_sha256(packet) and len(entry["files_sha256"]) == 9
    with pytest.raises(SystemExit, match="it is logged once"):
        claims_cli.main(send + ["--zip", str(z)])


def test_the_second_coders_sheets_are_checked_for_format_by_position_only(root, monkeypatch, capsys):
    import shutil
    from claims import gold, second
    tmp, args = second_root(root, monkeypatch)
    ready_for_training(tmp)
    claims_cli.main(args + ["second-training"])
    packet = tmp / second.PACKET_DIR
    returned = tmp / "returned"                                  # what the second coder sends back
    shutil.copytree(packet, returned)
    check = args + ["check", "--second", "--sheet", str(returned / second.SHEET_NAME),
                    "--timing", str(returned / second.TIMING_NAME), "--views", str(returned / "views")]
    with pytest.raises(SystemExit, match="was not logged as sent"):
        claims_cli.main(check)
    z = encrypted_zip(packet, tmp / "training.zip")
    claims_cli.main(args + ["second-transfer", "--sent-at", "2026-11-23T14:05Z", "--channel", "email",
                            "--zip", str(z)])
    fill(returned / second.SHEET_NAME, [
        [1, "S1", "A1", "L1.6 > L2e.3", "leaning_cut", None, "journalist"],
        [2, "S99", "C1", "L1.3", "neutral", None, "journalist"],
        [7, "S1", "C1", "L1.3", "neutral", None, "journalist"],
        [3, "S2", "C1", "L1.2 > L2b.3", "neutral", None, "journalist"]])        # path ends elsewhere
    timing = returned / second.TIMING_NAME
    _, rows = gold.read_timing(timing)
    rows[0].update(date_utc="2026-11-24", start_utc="10:00", end_utc="10:20", break_minutes="2")
    rows[1].update(date_utc="24.11.2026", start_utc="11:00", end_utc="11:10")
    write_timing(timing, rows)
    (returned / "views" / "003.txt").write_text("edited")
    assert claims_cli.main(check) == 1
    out = capsys.readouterr().out
    assert "doc_" not in out and M not in out
    for msg in ("ERROR position 2", "sentences S99: the document has S1-S", "ERROR position 7",
                "date_utc '24.11.2026'", "views/003.txt is not the view that was sent",
                "note  position 3 row 5: path_consistent false"):
        assert msg in out
    from openpyxl import load_workbook
    wb = load_workbook(returned / second.SHEET_NAME)
    wb["claims"].delete_rows(3, 2)
    wb.save(returned / second.SHEET_NAME)
    rows[1].update(date_utc="2026-11-24")
    write_timing(timing, rows)
    shutil.copy(packet / "views" / "003.txt", returned / "views" / "003.txt")
    assert claims_cli.main(check) == 0
    assert "minutes filled for 2 positions" in capsys.readouterr().out
    _, filled = gold.read_timing(timing)
    assert [r["minutes"] for r in filled] == ["18", "10", ""]
    assert not (tmp / gold.CLAIMS_OUT).exists()                             # nothing written but minutes


# --- the second coder's coding packet ------------------------------------------------

def test_row_90_order_n_and_groups():
    from claims import gold, second
    assert second.meeting_order(gold.gold_meetings()) == list(second.ROW90_ORDER)   # the real eight
    assert [second.n_required(p) for p in (0.10, 0.05, 0.03)] == [86, 165, 270]       # Krippendorff, Table 11.2
    assert second.n_required(45 / 605) == 113
    rows = [{"criterion": "C1", "direction": d} for d in second.LABELS for _ in range(3)]
    rows[0]["direction"] = "neutral"
    rows.append({"criterion": "other", "direction": ""})
    label, p_c, counts = second.rarest(rows)
    assert (label, p_c, counts["hike_supporting"]) == ("hike_supporting", 2 / 18, 2)
    with pytest.raises(ValueError, match="labels outside the six"):
        second.rarest(rows + [{"criterion": "A1", "direction": "up"}])
    ids = {f"doc_{i:010x}": ("m2" if i % 2 else "m1") for i in range(20)}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(second, "PER_GROUP", 10)
        mp.setattr(second, "GROUPS", 2)
        key = second.gold_groups(ids, ["m2", "m1", "m3"])
    assert [r["position"] for r in key] == list(range(1, 21))
    assert [r["group"] for r in key] == [1] * 10 + [2] * 10
    for g, m in ((1, "m2"), (2, "m1")):
        assert [r["document_id"] for r in key if r["group"] == g] == gold.draw(
            sorted(d for d, x in ids.items() if x == m), seed=95)
    with pytest.raises(ValueError, match="not 10"):
        second.gold_groups({**ids, "doc_ffffffffff": "m1"}, ["m2", "m1"])


def coding_packet_ready(tmp_path, monkeypatch):
    """One invented gold meeting of 10 selected documents, frozen gold
    coding with all six labels, the corpus freeze, a training transfer."""
    import hashlib
    from claims import gold, second
    args = gold_meeting_with_documents(tmp_path, monkeypatch)
    monkeypatch.setattr(second, "ROW90_ORDER", (M,))
    monkeypatch.setattr(second, "GROUPS", 1)
    sheet_path, timing, _ = gold_files(tmp_path)
    fill(sheet_path, [[i + 1, "S1", "C1", "L1.3", label, None, "journalist"]
                      for i, label in enumerate(second.LABELS)] + [[7, "S1", "C1", "L1.3", "neutral", None,
                                                                    "journalist"]])
    fill_all_times(timing)
    assert claims_cli.main(args + ["gold-freeze"]) == 0
    reg = Registry.load(tmp_path)
    order = gold.read_order(tmp_path / gold.ORDER_FILE)
    docs = {d.document_id: d for d in reg.documents}
    reg.log_event("corpus_freeze", {"sets": {"gold": {"documents": [[d, docs[d].coding_text_sha256] for d in order]}}})
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    reg.log_event(second.TRANSFER, {"purpose": "training", "key_sha256": "invented",
                                    "files_sha256": {f"instrument/{p.name}": sha(p) for p in second.INSTRUMENT}})
    reg.log_event("analysis_freeze", {"version": "v0", "files_sha256": {
        n: sha(claims_cli.REPO / n) for n in ("analysis/match.py", "analysis/evidence.py")}})
    return args, order


def test_the_coding_packet_is_the_gold_views_in_groups_and_logs_n(tmp_path, monkeypatch, capsys):
    import csv as csv_mod
    from claims import gold, second
    args, gold_order = coding_packet_ready(tmp_path, monkeypatch)
    capsys.readouterr()
    view = tmp_path / gold.VIEWS_DIR / "003.txt"
    original = view.read_bytes()
    view.write_bytes(original + b"edited")
    with pytest.raises(SystemExit, match="not the gold view of its document"):
        claims_cli.main(args + ["second-gold"])
    assert not (tmp_path / second.GOLD_PACKET.folder).exists() and not (tmp_path / second.GOLD_PACKET.key).exists()
    view.write_bytes(original)
    assert claims_cli.main(args + ["second-gold"]) == 0
    out = capsys.readouterr().out
    assert "doc_" not in out and M not in out
    assert "document ID 0, candidate ID 0, story ID 0, date 0" in out
    key = list(csv_mod.DictReader((tmp_path / second.GOLD_PACKET.key).open()))
    assert [(r["position"], r["group"], r["meeting_id"]) for r in key] == [(str(i), "1", M) for i in range(1, 11)]
    assert [r["document_id"] for r in key] == gold.draw(sorted(gold_order), seed=95)
    packet = tmp_path / second.GOLD_PACKET.folder
    rows = list(csv_mod.DictReader((packet / second.GOLD_PACKET.timing).open()))
    assert tuple(rows[0]) == second.GOLD_TIMING_COLUMNS and {r["group"] for r in rows} == {"1"}
    first = key[0]["document_id"]
    mine = (packet / "views" / "001.txt").read_text().split("\n")
    theirs = (tmp_path / gold.VIEWS_DIR / gold.view_name(gold_order.index(first) + 1)).read_text().split("\n")
    assert mine[0] == "Position 001" and mine[1:] == theirs[1:]
    assert scan_folder(packet)["document ID"] == 0
    entry = [e for e in Registry.load(tmp_path).log_entries() if e["action"] == second.PACKET_ACTION]
    assert len(entry) == 1
    e = entry[0]
    assert (e["meetings"], e["seed"], e["documents"], e["rarest_label"]) == ([M], 95, 10, "hike_supporting")
    assert e["p_c"] == 1 / 7 and e["n_required"] == second.n_required(1 / 7)
    assert e["files_sha256"] == second.files_sha256(packet) and len(e["files_sha256"]) == 16
    assert e["key_sha256"] == gold.sha256(tmp_path / second.GOLD_PACKET.key)
    with pytest.raises(SystemExit, match="built once"):
        claims_cli.main(args + ["second-gold"])


def test_a_group_is_checked_matched_and_frozen(tmp_path, monkeypatch, capsys):
    import shutil
    from analysis import evidence
    from claims import gold, second
    args, gold_order = coding_packet_ready(tmp_path, monkeypatch)
    claims_cli.main(args + ["second-gold"])
    spec = second.GOLD_PACKET
    packet = tmp_path / spec.folder
    z = encrypted_zip(packet, tmp_path / "gold.zip")
    send = args + ["second-transfer", "--purpose", "gold", "--sent-at", "2026-11-28T09:00Z", "--channel", "email"]
    assert claims_cli.main(send + ["--zip", str(z)]) == 0
    t = Registry.load(tmp_path).log_entries()[-1]
    assert (t["purpose"], t["groups"], t["documents"]) == ("gold", 1, 10)
    with pytest.raises(SystemExit, match="logged once"):
        claims_cli.main(send + ["--zip", str(z)])
    returned = tmp_path / "returned"
    shutil.copytree(packet, returned)
    key = gold.read_order(tmp_path / spec.key)
    pos = {d: i for i, d in enumerate(key, start=1)}
    # gold: positions 1-6 of the gold order carry one C1 claim each at S1; the coder codes three of them
    fill(returned / spec.sheet, [[pos[gold_order[i]], "S1", "C1", "L1.3", "neutral", None, "journalist"]
                                 for i in range(3)])
    timing = returned / spec.timing
    _, rows = gold.read_timing(timing)
    for i, r in enumerate(rows):
        r.update(date_utc="2026-12-01", start_utc=f"{8 + i:02d}:00", end_utc=f"{8 + i:02d}:15")
    rows[4]["group"] = "2"
    write_timing(timing, rows)
    files = ["--sheet", str(returned / spec.sheet), "--timing", str(timing), "--views", str(returned / "views")]
    assert claims_cli.main(args + ["check", "--second", "--purpose", "gold"] + files) == 1
    assert "group '2', not 1" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="format errors"):
        claims_cli.main(args + ["second-matched", "--group", "1"] + files)
    rows[4]["group"] = "1"
    write_timing(timing, rows)
    assert claims_cli.main(args + ["check", "--second", "--purpose", "gold"] + files) == 0
    capsys.readouterr()
    assert claims_cli.main(args + ["second-matched", "--group", "1"] + files) == 0
    out = capsys.readouterr().out
    n = Registry.load(tmp_path).log_entries()[-1]["n_required"]
    assert out == f"groups 1-1: 3 claims matched; N = {n} not reached\n"
    monkeypatch.setattr(second, "DEADLINE", "2099-12-31")      # the real deadline (21.12.2026) has passed
    assert claims_cli.main(args + ["second-freeze", "--group", "1"] + files) == 0
    assert "last group" in capsys.readouterr().out
    entry = Registry.load(tmp_path).log_entries()[-1]
    assert entry["action"] == "second_coder_freeze" and entry["documents"] == sorted(key)
    claims_csv = tmp_path / second.CLAIMS_OUT
    assert second.sha256(claims_csv) in entry["files_sha256"].values()
    ev = evidence.load("second", claims_csv)                         # as pipeline.second_coder() reads it
    assert len(ev.claims) == 3 and {c.coder for c in ev.claims} == {"manual_second"}
    with pytest.raises(SystemExit, match="frozen once"):
        claims_cli.main(args + ["second-freeze", "--group", "1"] + files)
