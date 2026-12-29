"""The hand-coding claims sheet (xlsx): one row per claim, with drop-down lists
where the values are fixed (codebook §2.1, §5), and a tab for the exclusions of
codebook §6. It holds sentence numbers, never sentence text.

The pilot sheet and the gold sheets differ in a few columns
(changes_v1.2_from_pilot.md Part C).
"""

from __future__ import annotations

from pathlib import Path

CRITERIA_VALUES = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8",
                   "B1", "B3", "B4", "B5", "B6", "C1", "C2", "other")     # no B2
DIRECTIONS = ("hike_supporting", "leaning_hike", "neutral", "leaning_cut", "cut_supporting",
              "no_direction")
ATTRIBUTIONS = ("ecb_institutional", "ecb_board_named", "ecb_governor_named",
                "ecb_source_unnamed", "external_named", "external_unnamed", "journalist")
YES = ("yes",)

COLUMNS = ("document_id", "sentences", "criterion", "tree_path", "direction",
           "attribution_type", "q19", "q20", "q21", "note")
HELP = {
    "document_id": "a pilot document",
    "sentences": "S12, or S12-S13 for a contiguous run",
    "criterion": "A1-A8, B1, B3-B6, C1, C2, other (no B2)",
    "tree_path": "node.position, e.g. L1.2 > L2b.1; empty for other",
    "direction": "the terminal; empty for other",
    "attribution_type": "the speaker of the claim (§5)",
    "q19": "yes: between expecting the decision and arguing for it",
    "q20": "repeats a remark already coded: earlier document and sentence, e.g. doc_0123456789 S4",
    "q21": "yes: the attribution fits no type",
    "note": "forced branches, reasons for other, points the codebook does not decide",
}
# Gold sheets name a document by its position in the gold order only, never
# by an ID: the key from positions to documents is work/gold_order.csv
# (gold_rules.md, amendment of 13.11.2026).
GOLD_COLUMNS = ("position", "sentences", "criterion", "tree_path", "direction",
                "forced_branch", "attribution_type", "q19", "note")
GOLD_HELP = {**{k: v for k, v in HELP.items() if k in GOLD_COLUMNS},
             "position": "the document's position: views/NNN.txt",
             "forced_branch": "yes: no branch fits and the closest is taken; say why in note",
             "note": "required with other, with forced_branch yes; points the codebook does not decide"}
ROWS = 2000
GOLD_ID_ROWS = 1000        # room in the position list for D8 additions (gold_rules.md §4)
SHEET = "claims"

EXCLUSIONS = "exclusions"
REASONS = ("market or analyst expectation of the rate path or decision", "Reuters poll", "other")
EXCLUSION_COLUMNS = ("document_id", "sentences", "reason", "q19", "note")
GOLD_EXCLUSION_COLUMNS = ("position", "sentences", "reason", "q19", "note")
GOLD_REASONS = (REASONS[0], REASONS[1], "refusal to comment (§8 count)", "other")
EXCLUSION_HELP = {
    "document_id": "a pilot document",
    "sentences": "S12, or S12-S13 for a contiguous run",
    "reason": "why it is not a claim (codebook §6)",
    "q19": "yes: between expecting the decision and arguing for it",
    "note": "required for other",
    "position": "the document's position: views/NNN.txt",
}


def make_sheet(path: Path, document_ids: list, gold: bool = False,
               tree_paths: list[str] | None = None) -> None:
    """document_ids: the pilot's document IDs; for a gold sheet, the
    positions 1..n instead. tree_paths: the complete paths of the trees in
    force (gold: trees v1.1), offered as a dropdown in tree_path; lists tab
    column G."""
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.worksheet.datavalidation import DataValidation

    if path.exists():
        raise FileExistsError(f"{path} exists; it is never overwritten")
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    lists = wb.create_sheet("lists")
    lists.sheet_state = "hidden"
    ranges = {}
    key = "position" if gold else "document_id"
    for col, (name, values) in enumerate(((key, document_ids),
                                          ("criterion", CRITERIA_VALUES),
                                          ("direction", DIRECTIONS),
                                          ("attribution_type", ATTRIBUTIONS),
                                          ("yes", YES)), start=1):
        letter = chr(64 + col)
        lists.cell(1, col, name)
        for i, v in enumerate(values, start=2):
            lists.cell(i, col, v)
        n = GOLD_ID_ROWS if gold and name == key else len(values)
        ranges[name] = f"=lists!${letter}$2:${letter}${n + 1}"
    columns, helps = (GOLD_COLUMNS, GOLD_HELP) if gold else (COLUMNS, HELP)
    author = "gold" if gold else "pilot"
    if tree_paths:
        lists.cell(1, 7, "tree_path")
        for i, v in enumerate(tree_paths, start=2):
            lists.cell(i, 7, v)
        ranges["tree_path"] = f"=lists!$G$2:$G${len(tree_paths) + 1}"
    for col, name in enumerate(columns, start=1):
        cell = ws.cell(1, col, name)
        if not gold:
            cell.comment = Comment(helps[name], author)
        ws.column_dimensions[cell.column_letter].width = 60 if name == "note" else 20
    if gold:
        # Gold sheets carry their column help in a help tab, not in cell
        # comments: Excel stores comments in drawings whose XML declares
        # urn:schemas-microsoft-com namespaces, and nothing in coding/gold may
        # contain "urn:" (gold_rules.md, amendment of 13.11.2026).
        help_ws = wb.create_sheet("help")
        help_ws.append(["tab", "column", "what to enter"])
        for name in columns:
            help_ws.append([SHEET, name, helps[name]])
        help_ws.column_dimensions["C"].width = 90
    dropdowns = ((key, key), ("criterion", "criterion"),
                 ("direction", "direction"), ("attribution_type", "attribution_type"),
                 ("q19", "yes")) + ((("forced_branch", "yes"),) if gold else (("q21", "yes"),)) \
        + ((("tree_path", "tree_path"),) if tree_paths else ())
    for name, source in dropdowns:
        letter = chr(64 + columns.index(name) + 1)
        dv = DataValidation(type="list", formula1=ranges[source], allow_blank=True,
                            showErrorMessage=True, errorTitle=name,
                            error=f"Pick a value from the list ({helps[name]})")
        dv.add(f"{letter}2:{letter}{ROWS + 1}")
        ws.add_data_validation(dv)
    ws.freeze_panes = "A2"
    _add_exclusions(wb, gold)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _add_exclusions(wb, gold: bool = False) -> None:
    """The exclusions tab, its reasons in the lists tab (column F). The
    document IDs (column A) and "yes" (column E) are the claims tab's."""
    from openpyxl.comments import Comment
    from openpyxl.worksheet.datavalidation import DataValidation

    reasons = GOLD_REASONS if gold else REASONS
    lists = wb["lists"]
    lists.cell(1, 6, "reason")
    for i, v in enumerate(reasons, start=2):
        lists.cell(i, 6, v)
    n_docs = GOLD_ID_ROWS if gold else sum(
        1 for (v,) in lists.iter_rows(min_row=2, min_col=1, max_col=1, values_only=True) if v is not None)
    columns = GOLD_EXCLUSION_COLUMNS if gold else EXCLUSION_COLUMNS
    ranges = {columns[0]: f"=lists!$A$2:$A${n_docs + 1}", "reason": f"=lists!$F$2:$F${len(reasons) + 1}",
              "q19": "=lists!$E$2:$E$2"}
    ws = wb.create_sheet(EXCLUSIONS, 1)
    for col, name in enumerate(columns, start=1):
        cell = ws.cell(1, col, name)
        if gold:
            wb["help"].append([EXCLUSIONS, name, EXCLUSION_HELP[name]])
        else:
            cell.comment = Comment(EXCLUSION_HELP[name], "pilot")
        ws.column_dimensions[cell.column_letter].width = {"reason": 55, "note": 60}.get(name, 20)
    for name, formula in ranges.items():
        letter = chr(64 + columns.index(name) + 1)
        dv = DataValidation(type="list", formula1=formula, allow_blank=True,
                            showErrorMessage=True, errorTitle=name,
                            error=f"Pick a value from the list ({EXCLUSION_HELP[name]})")
        dv.add(f"{letter}2:{letter}{ROWS + 1}")
        ws.add_data_validation(dv)
    ws.freeze_panes = "A2"


def add_documents(path: Path, document_ids: list) -> None:
    """Append entries to a gold sheet's position list (D8 additions: the next
    positions); the dropdowns already cover GOLD_ID_ROWS rows."""
    from openpyxl import load_workbook

    wb = load_workbook(path)
    lists = wb["lists"]
    have = [v for (v,) in lists.iter_rows(min_row=2, min_col=1, max_col=1, values_only=True) if v]
    if len(have) + len(document_ids) > GOLD_ID_ROWS:
        raise ValueError(f"{path}: more than {GOLD_ID_ROWS} documents")
    for i, d in enumerate(document_ids, start=len(have) + 2):
        lists.cell(i, 1, d)
    tmp = path.with_name(path.stem + ".tmp.xlsx")
    wb.save(tmp)
    tmp.replace(path)


def add_exclusions_tab(path: Path) -> None:
    """Add the exclusions tab to an existing claims sheet; its rows stay."""
    from openpyxl import load_workbook

    wb = load_workbook(path)
    if EXCLUSIONS in wb.sheetnames:
        raise ValueError(f"{path} already has an {EXCLUSIONS} tab")
    _add_exclusions(wb)
    tmp = path.with_name(path.stem + ".tmp.xlsx")
    wb.save(tmp)
    tmp.replace(path)


def read_sheet(path: Path, tab: str = SHEET, gold: bool = False) -> list[dict]:
    """The filled rows of a tab, each with its sheet row number; empty rows
    skipped."""
    from openpyxl import load_workbook

    columns = ((GOLD_COLUMNS if gold else COLUMNS) if tab == SHEET
               else (GOLD_EXCLUSION_COLUMNS if gold else EXCLUSION_COLUMNS))
    wb = load_workbook(path, data_only=True)
    if tab not in wb.sheetnames:
        raise ValueError(f"{path}: no {tab} tab")
    ws = wb[tab]
    header = [str(c.value).strip() if c.value is not None else "" for c in ws[1]]
    missing = [c for c in columns if c not in header]
    if missing:
        raise ValueError(f"{path}: {tab}: columns missing: {', '.join(missing)}")
    rows = []
    for n, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        row = {name: ("" if values[header.index(name)] is None
                      else str(values[header.index(name)]).strip()) for name in columns}
        if any(row.values()):
            rows.append({"sheet_row": n, **row})
    return rows
