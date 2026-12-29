"""Hand coding: the pilot, the gold meetings and the second coder.

The pilot uses the codebook v1.2 draft and trees v1.0; the gold meetings use
the frozen codebook v1.2 and trees v1.1.

  python3 claims/claims_cli.py make-sheet           # the pilot's claims sheet, once
  python3 claims/claims_cli.py add-exclusions-tab   # to a sheet made before the tab existed
  python3 claims/claims_cli.py check                # the claims and exclusions CSVs, the counts
  python3 claims/claims_cli.py check --dry-run      # check only; nothing is written

  python3 claims/claims_cli.py gold-order                      # draw the gold order, once
  python3 claims/claims_cli.py gold-order --add-replacements   # D8: reserves at the end
  python3 claims/claims_cli.py make-sheet --gold               # the gold claims and timing sheets
  python3 claims/claims_cli.py check --gold                    # add --by-meeting for meeting totals
  python3 claims/claims_cli.py gold-d8                         # D8 cases recorded in the timing sheet
  python3 claims/claims_cli.py gold-freeze                     # once, when gold coding is finished

  python3 claims/claims_cli.py second-training                 # the second coder's training packet, once
  python3 claims/claims_cli.py second-transfer --zip Z --sent-at 2026-11-23T14:05Z --channel C
  python3 claims/claims_cli.py check --second --sheet S --timing T --views V   # the second coder's sheets, format only

  python3 claims/claims_cli.py second-gold                     # the coding packet, once
  python3 claims/claims_cli.py second-transfer --purpose gold --zip Z --sent-at ... --channel C
  python3 claims/claims_cli.py check --second --purpose gold --sheet S --timing T --views V
  python3 claims/claims_cli.py second-matched --group G --sheet S --timing T --views V
  python3 claims/claims_cli.py second-freeze --group G --sheet S --timing T --views V

Gold coding uses one random order across the eight gold meetings, with the
meetings hidden (collection/gold_rules.md). A document that fails D3 or D4 when
read in full is replaced by the next one in rank order (D8). Everything is read
from and written to the data folder ($THESIS_DATA, else ~/thesis-data); nothing
goes into the repository.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "collection"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from claims import check as chk          # noqa: E402
from claims import gold, second, sheet, trees     # noqa: E402

MEETING = "2025-04-17"


def _root(args) -> Path:
    return Path(args.root or os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()


def _outside_repo(path: Path) -> Path:
    path = path.expanduser().resolve()
    if path == REPO or REPO in path.parents:
        sys.exit(f"{path} is inside the code repository; claims belong in the data folder")
    return path


def _order(root: Path) -> list[str]:
    with (root / "work" / f"pilot_order_{MEETING}.csv").open(encoding="utf-8") as fh:
        return [r["document_id"] for r in csv.DictReader(fh)]


GOLD_SHEET = gold.SHEET_FILE
GOLD_TIMING = gold.TIMING_FILE
GOLD_TIMING_COLUMNS = gold.TIMING_COLUMNS
_DOC_ID = re.compile(r"doc_[0-9a-f]{10}")


def _by_position(order: list[str], outside: str = "a document not in the gold order"):
    """A function that replaces each document ID in a message by its
    position in the order: gold (and second-coder) output names positions
    only."""
    pos = {d: i for i, d in enumerate(order, start=1)}
    return lambda text: _DOC_ID.sub(lambda m: f"position {pos[m.group()]}" if m.group() in pos
                                    else outside, text)


def _to_documents(rows: list[dict], order: list[str]) -> list[dict]:
    """Gold sheet rows name a position; the check works on document IDs,
    taken from the stored order (the key)."""
    out = []
    for r in rows:
        r = dict(r)
        p = r.pop("position")
        try:
            i = int(float(p))
            r["document_id"] = order[i - 1] if 1 <= i <= len(order) and float(p) == i else f"position {p}"
        except ValueError:
            r["document_id"] = f"position {p or '(empty)'}"
        out.append(r)
    return out


def _all_ranked(reg) -> set[str]:
    """The gold meetings, all ranked; else stop."""
    meetings = gold.gold_meetings()
    missing = gold.unranked(reg, meetings)
    if missing:
        sys.exit(f"{len(missing)} gold meetings are not ranked yet: {', '.join(missing)}")
    return meetings


def _stored_order(root, reg) -> list[str]:
    """The stored gold order, checked against its logged SHA-256."""
    path = root / gold.ORDER_FILE
    if not path.exists():
        sys.exit(f"no gold order at {path}: run gold-order once every gold meeting is ranked")
    logged = gold.logged_sha256(reg.log_entries())
    if logged != gold.sha256(path):
        sys.exit(f"{path} has SHA-256 {gold.sha256(path)}, but the registry log has {logged}: "
                 "the stored order is never edited by hand")
    return gold.read_order(path)


def _gold_documents(reg, order: list[str], meetings: set[str]) -> list[str]:
    """Every document of the gold order is a registered main-period document
    of a gold meeting, listed once."""
    docs = {d.document_id: d for d in reg.documents}
    problems = [f"{d}: not a registered document (add-document)" for d in order if d not in docs]
    problems += [f"{d}: not a document of a gold meeting" for d in order
                 if d in docs and docs[d].meeting_id.isoformat() not in meetings]
    problems += [f"{d}: a quiet-period document; they are not hand-coded" for d in order
                 if d in docs and docs[d].in_quiet_period]
    problems += [f"{d}: listed twice" for d in sorted({d for d in order if order.count(d) > 1})]
    return problems


def cmd_gold_order(args, root):
    from registry.store import Registry

    reg = Registry.load(root)
    meetings = _all_ranked(reg)
    path = root / gold.ORDER_FILE
    if not args.add_replacements:
        if path.exists():
            sys.exit(f"{path} exists: the gold order is drawn once and never redrawn "
                     "(D8 replacements: --add-replacements)")
        ids = gold.gold_document_ids(reg, meetings)
        order = gold.draw(ids)
        digest = gold.write_order(path, order)
        reg.log_event("gold_order", {"seed": gold.SEED, "k": gold.K, "documents": len(order),
                                     "gold_meetings": len(meetings), "order_sha256": digest})
        print(f"gold order: {len(order)} documents from {len(meetings)} gold meetings, "
              f"random.Random({gold.SEED}); SHA-256 {digest}\n{path}")
        return
    _append_replacements(root, reg, _stored_order(root, reg), meetings)


def _append_replacements(root, reg, order: list[str], meetings: set[str]) -> list[str]:
    """Logged D8 replacements, added at the end of the gold order
    (gold_order_append), with their coding texts built and a row in each
    sheet. Positions only are printed: the order shows no meeting."""
    try:
        new = gold.replacements(reg, order, meetings)
    except ValueError as e:
        sys.exit(str(e))
    if not new:
        print("no D8 replacements to add")
        return []
    path, sheet_path, timing = root / gold.ORDER_FILE, root / GOLD_SHEET, root / GOLD_TIMING
    _not_open(path, sheet_path, timing)
    digest = gold.write_order(path, order + new)
    reg.log_event("gold_order_append", {"added": new, "documents": len(order) + len(new),
                                        "order_sha256": digest})
    reg.build_coding_texts(document_ids=new)
    full, first = order + new, len(order) + 1
    if sheet_path.exists():
        sheet.add_documents(sheet_path, list(range(first, len(full) + 1)))
    if timing.exists():
        with timing.open("a", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=GOLD_TIMING_COLUMNS, lineterminator="\n")
            w.writerows(gold.timing_rows(full, start=first))
    removed = gold.write_views(root, full, start=first)
    print("view copies: " + ", ".join(f"{k} {v}" for k, v in removed.items()))
    print(f"{len(new)} D8 replacements added at positions {len(order) + 1}-{len(order) + len(new)} "
          f"of the gold order; SHA-256 {digest}")
    return new


def cmd_gold_d8(args, root):
    """The D8 cases recorded in the timing sheet: each document is excluded
    after reading (its code, and its note prefixed "D8 (gold coding)"), and
    the replacements D8 selects are added at the end of the order."""
    from registry.schema import document_id_for
    from registry.store import Registry

    reg = Registry.load(root)
    meetings = _all_ranked(reg)
    order = _stored_order(root, reg)
    timing = root / GOLD_TIMING
    _not_open(timing, root / GOLD_SHEET, root / gold.ORDER_FILE)
    header, rows = gold.read_timing(timing)
    try:
        gold.check_positions(rows, order)
    except ValueError as e:
        sys.exit(str(e))
    problems = gold.timing_problems(rows)
    if problems:
        sys.exit("\n".join(f"position {p}: {m}" for p, m in problems))
    by_doc = {document_id_for(c.story_id): c for c in reg.candidates
              if c.meeting_id is not None and c.meeting_id.isoformat() in meetings}
    done = 0
    for r in rows:
        code = r["d8_code"].strip()
        if not code:
            continue
        c = by_doc[order[int(r["position"]) - 1]]
        if c.status.value == "excluded":
            continue                                   # applied before
        reg.exclude_after_read(c.candidate_id, code, f"D8 (gold coding): {r['d8_note'].strip()}")
        print(f"position {r['position']}: excluded after reading as {code}")
        done += 1
    if not done:
        print("no new D8 cases in the timing sheet")
    reg = Registry.load(root)
    _append_replacements(root, reg, order, meetings)


def cmd_gold_freeze(args, root) -> int:
    """Freeze the gold coding, once: every position (D8 replacements too)
    has its date, start and end; claims check --gold then runs and must find
    no errors (it writes the claims and exclusions CSVs and fills the timing
    sheet); the SHA-256s of the claims sheet, the two CSVs and the timing
    sheet go to the registry log (gold_freeze)."""
    from registry.store import Registry

    reg = Registry.load(root)
    done = [e for e in reg.log_entries() if e.get("action") == "gold_freeze"]
    if done:
        sys.exit(f"the gold coding was frozen at {done[-1]['at_utc']}; gold-freeze runs once")
    order = _stored_order(root, reg)
    files = {"claims_gold.xlsx": root / GOLD_SHEET, "claims_gold.csv": root / gold.CLAIMS_OUT,
             "exclusions_gold.csv": root / gold.EXCLUSIONS_OUT,
             "gold_timing_sheet.csv": root / GOLD_TIMING}
    _not_open(*files.values())
    _, rows = gold.read_timing(root / GOLD_TIMING)
    try:
        gold.check_positions(rows, order)
    except ValueError as e:
        sys.exit(str(e))
    open_rows = [r["position"] for r in rows
                 if not all(r[k].strip() for k in ("date_utc", "start_utc", "end_utc"))]
    if open_rows:
        sys.exit(f"{len(open_rows)} positions have no date, start or end yet "
                 f"(first: {', '.join(open_rows[:10])}): nothing frozen")
    check_args = argparse.Namespace(gold=True, second=False, sheet=None, out=None, exclusions_out=None,
                                    by_meeting=False, dry_run=False)
    if cmd_check(check_args, root) != 0:
        sys.exit("claims check --gold found errors: nothing frozen")
    import hashlib
    digests = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}
    reg = Registry.load(root)
    reg.log_event("gold_freeze", {"positions": len(order), "order_sha256": gold.sha256(root / gold.ORDER_FILE),
                                  "files_sha256": digests})
    print(f"\ngold coding frozen: {len(order)} positions")
    for name, d in digests.items():
        print(f"  {name}  {d}")
    return 0


def lock_files(path: Path) -> list[Path]:
    """The lock files an open spreadsheet program leaves beside a file:
    Excel ~$name (or ~$ and the name less its first two characters, for a
    long name), LibreOffice .~lock.name#."""
    names = {f"~${path.name}", f"~${path.name[2:]}", f".~lock.{path.name}#"}
    return [path.parent / n for n in sorted(names) if (path.parent / n).exists()]


def _not_open(*paths: Path) -> None:
    """Refuse to read or write a file that is open in a spreadsheet program:
    its unsaved rows would be missed, or a rewrite would replace the file
    under the open window."""
    for path in paths:
        locks = lock_files(path)
        if locks:
            sys.exit(f"{path.name} is open in a spreadsheet program ({locks[0].name} exists): "
                     "save and close it first. If no program has it open (a crash can leave the "
                     f"lock behind), delete {locks[0]}")


def cmd_make_sheet(args, root):
    if args.gold:
        return _make_gold_sheets(args, root)
    out = _outside_repo(Path(args.out) if args.out else root / "coding" / f"claims_pilot_{MEETING}.xlsx")
    _not_open(out)
    try:
        sheet.make_sheet(out, _order(root))
    except FileExistsError as e:
        sys.exit(str(e))
    print(f"claims sheet: {out}")


def _make_gold_sheets(args, root):
    from registry.store import Registry

    reg = Registry.load(root)
    _all_ranked(reg)
    order = _stored_order(root, reg)
    instrument = chk.gold_instrument_errors(reg.log_entries())
    if instrument:
        sys.exit("\n".join(instrument))
    out = _outside_repo(Path(args.out) if args.out else root / GOLD_SHEET)
    timing, views = root / GOLD_TIMING, root / gold.VIEWS_DIR
    _not_open(out, timing)
    for path in (out, timing):
        if path.exists():
            sys.exit(f"{path} exists; it is never overwritten")
    if views.exists() and any(views.iterdir()):
        sys.exit(f"{views} is not empty; view copies are never overwritten")
    missing = [i for i, d in enumerate(order, start=1) if not (root / "coding" / f"{d}.json").exists()]
    if missing:
        sys.exit(f"no coding text yet at positions {missing[:10]}: run build-coding-texts --documents")
    sheet.make_sheet(out, list(range(1, len(order) + 1)), gold=True,
                     tree_paths=trees.path_choices(trees.load(chk.TREES_V11)))
    timing.parent.mkdir(parents=True, exist_ok=True)
    with timing.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=GOLD_TIMING_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(gold.timing_rows(order))
    removed = gold.write_views(root, order)
    print(f"gold claims sheet: {out}\ngold timing sheet: {timing}\nviews: {views} "
          f"({len(order)} files)\npositions 1-{len(order)}, in the stored order")
    print("view copies: " + ", ".join(f"{k} {v}" for k, v in removed.items()))


def cmd_add_exclusions_tab(args, root):
    path = _outside_repo(Path(args.sheet) if args.sheet else root / "coding" / f"claims_pilot_{MEETING}.xlsx")
    _not_open(path)
    before = len(sheet.read_sheet(path))
    try:
        sheet.add_exclusions_tab(path)
    except ValueError as e:
        sys.exit(str(e))
    after = len(sheet.read_sheet(path))
    if after != before:
        sys.exit(f"claims rows {before} before, {after} after: check {path}")
    print(f"exclusions tab added to {path}; its {after} claim rows are unchanged")


def _registry_fields(root: Path, reg, order: list[str]) -> tuple[dict, dict]:
    """The registry fields and the stored coding texts of the order's
    documents, by document ID."""
    documents = {d.document_id: {"source": getattr(d.source, "value", d.source),
                                 "published_at": d.published_at.isoformat().replace("+00:00", "Z"),
                                 "meeting_id": d.meeting_id.isoformat(),
                                 "in_quiet_period": d.in_quiet_period,
                                 "coding_text_sha256": d.coding_text_sha256}
                 for d in reg.documents if d.document_id in order}
    records = {}
    for d in order:
        f = root / "coding" / f"{d}.json"
        if f.exists():
            records[d] = json.loads(f.read_text(encoding="utf-8"))
    return documents, records


def _print_report(rep, order: list[str], profile, show=None) -> None:
    """Errors and notes by document, then the counts. With show (a
    _by_position function), positions only."""
    by_doc = {}
    label = show or (lambda text: text)
    for doc, n, msg in rep.errors:
        where = n if isinstance(n, str) else f"row {n}" if n else ""
        by_doc.setdefault(doc, []).append(f"  {where}: {label(msg)}" if where else f"  {label(msg)}")
    for doc, lines in by_doc.items():
        print(f"ERROR {label(doc)}\n" + "\n".join(lines))
    for doc, n, msg in rep.notices:
        print(f"note  {label(doc)} {n if isinstance(n, str) else f'row {n}'}: {label(msg)}")
    print(("\nposition  " if show else "\nposition  document_id     ")
          + "  ".join(f"{c:>13}" for c in profile.counts))
    for i, d in enumerate(order, start=1):
        print(f"{i:>8}  " + ("" if show else f"{d}  ")
              + "  ".join(f"{rep.counts[d][c]:>13}" for c in profile.counts))


def cmd_check(args, root) -> int:
    from registry.store import Registry

    if args.second:
        return cmd_check_second(args, root)
    profile = chk.GOLD if args.gold else chk.PILOT
    stem = "gold" if args.gold else f"pilot_{MEETING}"
    path = _outside_repo(Path(args.sheet) if args.sheet else
                         root / (GOLD_SHEET if args.gold else Path("coding") / f"claims_{stem}.xlsx"))
    out = _outside_repo(Path(args.out) if args.out else
                        root / (gold.CLAIMS_OUT if args.gold else Path("coding") / f"claims_{stem}.csv"))
    out_x = _outside_repo(Path(args.exclusions_out) if args.exclusions_out else
                          root / (gold.EXCLUSIONS_OUT if args.gold else Path("coding") / f"exclusions_{stem}.csv"))
    counts_sheet = root / (GOLD_TIMING if args.gold else Path("work") / f"pilot_sheet_{MEETING}.csv")
    _not_open(path, out, out_x, counts_sheet)
    reg = Registry.load(root)
    timing_problems = []
    if args.gold:
        order = _stored_order(root, reg)
        meetings = gold.gold_meetings()
        label = _by_position(order)
        problems = _gold_documents(reg, order, meetings)
        if problems:
            sys.exit("\n".join(label(p) for p in problems))
        instrument = chk.gold_instrument_errors(reg.log_entries())
        timing_header, timing_rows = gold.read_timing(counts_sheet)
        try:
            gold.check_positions(timing_rows, order)
        except ValueError as e:
            sys.exit(f"{counts_sheet}: {e}")
        if args.by_meeting and not gold.times_complete(timing_rows):
            sys.exit("--by-meeting is refused until every position has its date and times: "
                     "meeting totals are not shown while coding is under way")
        timing_problems = [(order[int(p) - 1], m) for p, m in gold.timing_problems(timing_rows)]
        missing_views = [i for i in range(1, len(order) + 1)
                         if not (root / gold.VIEWS_DIR / gold.view_name(i)).exists()]
        timing_problems += [(order[i - 1], "no view copy in coding/gold/views") for i in missing_views]
    else:
        order = _order(root)
        instrument = chk.pilot_instrument_errors()
    documents, records = _registry_fields(root, reg, order)
    try:
        exclusion_rows = sheet.read_sheet(path, sheet.EXCLUSIONS, gold=args.gold)
    except ValueError as e:
        sys.exit(f"{e}: run add-exclusions-tab")
    claim_rows = sheet.read_sheet(path, gold=args.gold)
    if args.gold:
        claim_rows, exclusion_rows = _to_documents(claim_rows, order), _to_documents(exclusion_rows, order)
    rep = chk.check(claim_rows, order, documents, records,
                    trees.load(profile.trees_path), instrument, exclusion_rows, profile)
    rep.errors.extend((d, "timing sheet", m) for d, m in timing_problems)
    if args.gold:
        d8 = {order[int(r["position"]) - 1] for r in timing_rows if r["d8_code"].strip()}
        rep.notices.extend((d, "timing sheet", "a D8 case with claim or exclusion rows")
                           for d in sorted(d8) if rep.counts[d]["rows"] or rep.counts[d]["excluded"])

    _print_report(rep, order, profile, _by_position(order) if args.gold else None)
    if args.gold and args.by_meeting:
        # Grouped by meeting internally; shown only on request, since the
        # coding view hides the meeting (gold_rules.md §2).
        by_meeting: dict[str, Counter] = {}
        for d in order:
            by_meeting.setdefault(documents[d]["meeting_id"], Counter()).update(rep.counts[d])
        print("\nmeeting     documents  " + "  ".join(f"{c:>13}" for c in profile.counts))
        for m in sorted(by_meeting):
            n = sum(documents[d]["meeting_id"] == m for d in order)
            print(f"{m}  {n:>9}  " + "  ".join(f"{by_meeting[m][c]:>13}" for c in profile.counts))
    if rep.errors:
        print(f"\n{len(rep.errors)} errors: the claims CSV is not written"
              + ("" if args.gold else ", the pilot sheet not filled"))
        return 1
    if args.dry_run:
        print(f"\nno errors; {len(rep.rows)} claim rows, {len(rep.exclusions)} exclusions "
              "(--dry-run: nothing written)")
        return 0
    chk.write_csv(rep.rows, out, profile.fields)
    chk.write_csv(rep.exclusions, out_x, chk.EXCLUSION_FIELDS)
    print(f"\n{len(rep.rows)} claim rows written to {out}")
    print(f"{len(rep.exclusions)} exclusions written to {out_x} (the schema gap log)")
    filled = (gold.fill_timing(counts_sheet, order, rep.counts) if args.gold
              else chk.fill_pilot_sheet(counts_sheet, order, rep.counts))
    print(f"{'gold timing' if args.gold else 'pilot'} sheet: counts filled for {filled} documents "
          f"with an end_time ({counts_sheet})")
    return 0


# --- the second coder (claims/second.py) --------------------------------------------------

def _packet(args) -> "second.Packet":
    return second.GOLD_PACKET if getattr(args, "purpose", "training") == "gold" else second.TRAINING


def _second_key(root: Path, args=None, spec: "second.Packet" = second.TRAINING) -> tuple[Path, list[str]]:
    path = (Path(args.order).expanduser() if args is not None and getattr(args, "order", None)
            else root / spec.key)
    if not path.exists():
        sys.exit(f"no {spec.purpose} key at {path}: run "
                 + ("second-training" if spec is second.TRAINING else "second-gold"))
    return path, gold.read_order(path)


def _groups(key: Path, spec: "second.Packet") -> list[int] | None:
    return None if spec is second.TRAINING else second.read_groups(key)


def _last_entry(entries: list[dict], action: str) -> dict | None:
    found = [e for e in entries if e.get("action") == action]
    return found[-1] if found else None


def _frozen_gold_claims(root: Path, entries: list[dict]) -> Path:
    """work/claims_gold.csv, as frozen in gold_freeze."""
    entry = _last_entry(entries, "gold_freeze")
    if entry is None:
        sys.exit("no gold_freeze entry: the gold standard is not frozen")
    path = root / gold.CLAIMS_OUT
    if not path.exists() or second.sha256(path) != entry.get("files_sha256", {}).get("claims_gold.csv"):
        sys.exit(f"{path} is not the claims CSV frozen in gold_freeze")
    return path


def cmd_second_gold(args, root):
    """Build the coding packet and its key, once (the guide's stage
    2): checked against the gold views and the training transfer's
    instrument, scanned, and logged with N and p_c."""
    from registry.store import Registry

    spec = second.GOLD_PACKET
    reg = Registry.load(root)
    log = reg.log_entries()
    if _last_entry(log, second.PACKET_ACTION):
        sys.exit(f"a {second.PACKET_ACTION} entry exists: the coding packet is built once")
    instrument = chk.gold_instrument_errors(log)
    if instrument:
        sys.exit("\n".join(instrument))
    training = [e for e in log if e.get("action") == second.TRANSFER and e.get("purpose") == second.PURPOSE]
    if not training:
        sys.exit("no training transfer logged: the coding packet's instrument is checked against it")
    corpus = _last_entry(log, "corpus_freeze")
    if corpus is None:
        sys.exit("no corpus_freeze entry: the gold documents are read from it")
    claims_path = _frozen_gold_claims(root, log)
    key, packet = root / spec.key, root / spec.folder
    for path in (key, packet):
        if path.exists():
            sys.exit(f"{path} exists: the coding packet is built once")
    try:
        meetings = second.meeting_order(gold.gold_meetings())
    except ValueError as e:
        sys.exit(str(e))
    frozen = dict(map(tuple, corpus["sets"]["gold"]["documents"]))
    docs = {d.document_id: d for d in reg.documents}
    if any(d not in docs for d in frozen):
        sys.exit("a frozen gold document is not a registered document")
    changed = sum(docs[d].coding_text_sha256 != h for d, h in frozen.items())
    if changed:
        sys.exit(f"{changed} frozen gold documents have a registered coding text other than the frozen one")
    try:
        rows = second.gold_groups({d: docs[d].meeting_id.isoformat() for d in frozen}, meetings)
    except ValueError as e:
        sys.exit(str(e))
    order, groups = [r["document_id"] for r in rows], [r["group"] for r in rows]
    documents, records = _registry_fields(root, reg, order)
    stale = [i for i, d in enumerate(order, 1)
             if d not in records or records[d]["sha256"] != documents[d]["coding_text_sha256"]]
    if stale:
        sys.exit(f"positions {stale}: no coding text, or not the registered one")
    gold_positions = {d: i for i, d in enumerate(_stored_order(root, reg), start=1)}
    sent = training[-1]["files_sha256"]
    differ = [p.name for p in second.INSTRUMENT if sent.get(f"instrument/{p.name}") != second.sha256(p)]
    if differ:
        sys.exit("the instrument differs from the training transfer's: " + ", ".join(differ))
    with claims_path.open(encoding="utf-8", newline="") as fh:
        gold_rows = list(csv.DictReader(fh))
    try:
        label, p_c, counts = second.rarest(gold_rows)
        n = second.n_required(p_c)
    except ValueError as e:
        sys.exit(str(e))
    texts, _ = second.views(root, order)
    problems = second.gold_view_problems(texts, root / gold.VIEWS_DIR, gold_positions, order)
    if problems:
        sys.exit("nothing built:\n" + "\n".join(problems))
    digest = second.write_key(key, rows)
    removed = second.build(root, order, spec, groups)
    built = {n: (packet / n).read_text(encoding="utf-8") for n in texts}
    problems = (second.packet_problems(root, order, spec, groups)
                + second.gold_view_problems(built, root / gold.VIEWS_DIR, gold_positions, order))
    if problems:
        sys.exit("the packet as built is not what it must be (nothing logged):\n" + "\n".join(problems))
    files = second.files_sha256(packet)
    scan = {k: 0 for k in gold.IDENTIFYING}
    for name in files:
        for k, v in second.scan(packet / name).items():
            if k != "date" or not name.startswith("instrument/"):
                scan[k] += v
    reg.log_event(second.PACKET_ACTION, {
        "purpose": spec.purpose, "row90_seed": second.ROW90_SEED, "row90_order": meetings,
        "meetings": meetings[:second.GROUPS], "groups": second.GROUPS, "documents": len(order),
        "seed": second.GOLD_SEED, "key_sha256": digest, "files_sha256": files,
        "n_required": n, "p_c": p_c, "rarest_label": label, "label_counts": counts,
        "gold_claims": sum(counts.values()), "gold_claims_sha256": second.sha256(claims_path),
        "z": second.Z, "alpha_min": second.ALPHA_MIN, "deadline": second.DEADLINE,
        "scan_outside_instrument": scan})
    print(f"coding packet: {second.GROUPS} groups of {second.PER_GROUP}, positions 1-{len(order)} "
          f"(row 90 order; random.Random({second.GOLD_SEED}) within each group); key SHA-256 {digest}")
    print("view copies: " + ", ".join(f"{k} {v}" for k, v in removed.items()))
    print(f"every view is the gold view of its document; the instrument is the training transfer's")
    print(f"packet: {packet} ({len(files)} files); outside the instrument: "
          + ", ".join(f"{k} {v}" for k, v in scan.items()))
    print(f"N = {n} matched claims (p_c = {p_c:.4f}, {label} {counts[label]} of {sum(counts.values())})")


def cmd_second_training(args, root):
    """Build the training packet and its key, once: after the D19 re-check
    (its agreement logged) and with the frozen instrument."""
    from registry.store import Registry

    reg = Registry.load(root)
    log = reg.log_entries()
    if not any(e.get("action") == "d19_agreement" for e in log):
        sys.exit("the D19 re-check is not finished (no d19_agreement entry): the training packet waits")
    instrument = chk.gold_instrument_errors(log)
    if instrument:
        sys.exit("\n".join(instrument))
    if not second.GUIDE.exists():
        sys.exit(f"no {second.GUIDE.relative_to(REPO)}")
    key, packet = root / second.KEY_FILE, root / second.PACKET_DIR
    for path in (key, packet):
        if path.exists():
            sys.exit(f"{path} exists: the training packet is built once")
    ids = second.pilot_documents(root)
    docs = {d.document_id: d for d in reg.documents}
    problems = [d for d in ids if d not in docs or docs[d].meeting_id.isoformat() != second.MEETING]
    if len(ids) != second.DOCUMENTS or len(set(ids)) != second.DOCUMENTS or problems:
        sys.exit(f"{root / second.PILOT_ORDER}: not the {second.DOCUMENTS} pilot documents of {second.MEETING}")
    order = second.draw(ids)
    documents, records = _registry_fields(root, reg, order)
    stale = [i for i, d in enumerate(order, 1)
             if d not in records or records[d]["sha256"] != documents[d]["coding_text_sha256"]]
    if stale:
        sys.exit(f"positions {stale}: no coding text, or not the registered one")
    digest = gold.write_order(key, order)
    removed = second.build(root, order)
    problems = second.packet_problems(root, order)
    if problems:
        sys.exit("the packet as built is not what it must be:\n" + "\n".join(problems))
    files = second.files_sha256(packet)
    print(f"training key: {key} ({len(order)} positions, random.Random({second.SEED})); SHA-256 {digest}")
    print("view copies: " + ", ".join(f"{k} {v}" for k, v in removed.items()))
    dates = sum(second.scan(packet / n)["date"] for n in files if n.startswith("instrument/"))
    print(f"packet: {packet} ({len(files)} files; dates in the instrument copies, unchanged: {dates})")
    for name, d in files.items():
        print(f"  {name}  {d}")


def cmd_second_transfer(args, root):
    """Log the training packet's handover, after it took place: the time
    (UTC), the channel, the document IDs, every file's SHA-256 and the
    zip's (D13). The zip must hold the packet as it is, encrypted."""
    from datetime import datetime, timezone
    from registry.store import Registry

    spec = _packet(args)
    reg = Registry.load(root)
    key, order = _second_key(root, spec=spec)
    groups = _groups(key, spec)
    key_sha = gold.sha256(key)
    done = second.transfer_entry(reg.log_entries(), key_sha)
    if done:
        sys.exit(f"the {spec.purpose} packet's transfer was logged at {done['at_utc']}; it is logged once")
    built = None
    if spec is not second.TRAINING:
        built = _last_entry(reg.log_entries(), second.PACKET_ACTION)
        if built is None or built["key_sha256"] != key_sha:
            sys.exit(f"no {second.PACKET_ACTION} entry for the key {key}")
    try:
        sent = datetime.strptime(args.sent_at, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    except ValueError:
        sys.exit(f"--sent-at {args.sent_at!r}: write YYYY-MM-DDTHH:MMZ (UTC)")
    if sent > datetime.now(timezone.utc):
        sys.exit(f"--sent-at {args.sent_at} is in the future")
    zip_path = _outside_repo(Path(args.zip))
    packet = root / spec.folder
    problems = second.packet_problems(root, order, spec, groups) + second.zip_problems(zip_path, packet)
    files = second.files_sha256(packet)
    if built is not None and files != built["files_sha256"]:
        problems.append(f"the packet's files differ from those logged in {second.PACKET_ACTION}")
    if problems:
        sys.exit("nothing logged:\n" + "\n".join(problems))
    digest = second.sha256(zip_path)
    reg.log_event(second.TRANSFER, {"purpose": spec.purpose, "sent_at_utc": args.sent_at,
                                    "channel": args.channel, "document_ids": sorted(order),
                                    "documents": len(order), "key_sha256": key_sha,
                                    "files_sha256": files, "zip_sha256": digest,
                                    **({"groups": max(groups)} if groups else {})})
    print(f"{second.TRANSFER} logged: {spec.purpose}, sent {args.sent_at}, {len(order)} documents, "
          f"{len(files)} files; zip SHA-256 {digest}")


def cmd_check_second(args, root) -> int:
    """The second coder's returned sheets: the format checks of check --gold,
    errors by position only, never compared with any other coding. Minutes
    are filled in the timing sheet when nothing is wrong."""
    from registry.store import Registry

    if args.gold or args.by_meeting or args.out or args.exclusions_out:
        sys.exit("check --second takes --sheet, --timing, --views, --purpose, --order and --dry-run only")
    r = _second_review(args, root)
    rep, order, show, timing = r["rep"], r["order"], r["show"], r["timing"]
    _print_report(rep, order, r["spec"].profile, show)
    if rep.errors:
        print(f"\n{len(rep.errors)} errors: minutes not filled")
        return 1
    if args.dry_run:
        print(f"\nno errors; {len(rep.rows)} claim rows, {len(rep.exclusions)} exclusions "
              "(--dry-run: nothing written)")
        return 0
    filled = second.fill_minutes(timing, order)
    print(f"\nno errors; {len(rep.rows)} claim rows, {len(rep.exclusions)} exclusions; "
          f"minutes filled for {filled} positions with an end_utc ({timing.name})")
    return 0


def _second_review(args, root) -> dict:
    """The format check of the second coder's returned sheets, by position,
    against the packet logged as handed over; nothing printed or written."""
    from registry.store import Registry

    spec = _packet(args)
    if not (args.sheet and args.timing and args.views):
        sys.exit("the second coder's sheets need --sheet, --timing and --views (the files the coder returned)")
    path, timing, views = (_outside_repo(Path(p)) for p in (args.sheet, args.timing, args.views))
    _not_open(path, timing)
    reg = Registry.load(root)
    key, order = _second_key(root, args, spec)
    groups = _groups(key, spec)
    entry = second.transfer_entry(reg.log_entries(), gold.sha256(key))
    if entry is None:
        sys.exit(f"no {second.TRANSFER} entry for the key {key}: the packet was not logged as sent")
    show = _by_position(order, outside=f"a document not in the {spec.purpose} packet")
    problems = []                                                  # (document, message)
    header, rows = gold.read_timing(timing)
    missing = [c for c in spec.timing_columns if c not in header]
    if missing:
        sys.exit(f"{timing.name}: columns missing: {', '.join(missing)}")
    try:
        gold.check_positions(rows, order)
    except ValueError as e:
        sys.exit(f"{timing.name}: {e}")
    if groups:
        problems += [(order[int(r["position"]) - 1], f"group {r['group']!r}, not {g}")
                     for r, g in zip(rows, groups) if r["group"].strip() != str(g)]
    for r in rows:
        want = f"views/{gold.view_name(int(r['position']))}"
        if r["view_file"].strip() != want:
            problems.append((order[int(r["position"]) - 1], f"view_file {r['view_file']!r}, not {want}"))
    problems += [(order[int(p) - 1], m) for p, m in gold.timing_problems(rows)]
    for i, d in enumerate(order, start=1):
        name = f"views/{gold.view_name(i)}"
        f = views / gold.view_name(i)
        if not f.exists():
            problems.append((d, f"no {name} in {views}"))
        elif second.sha256(f) != entry["files_sha256"][name]:
            problems.append((d, f"{name} is not the view that was sent"))
    documents, records = _registry_fields(root, reg, order)
    try:
        exclusion_rows = sheet.read_sheet(path, sheet.EXCLUSIONS, gold=True)
        claim_rows = sheet.read_sheet(path, gold=True)
    except ValueError as e:
        sys.exit(show(str(e)))
    rep = chk.check(_to_documents(claim_rows, order), order, documents, records,
                    trees.load(spec.profile.trees_path), chk.gold_instrument_errors(reg.log_entries()),
                    _to_documents(exclusion_rows, order), spec.profile)
    rep.errors.extend((d, "timing sheet", m) for d, m in problems)
    return {"spec": spec, "reg": reg, "key": key, "order": order, "groups": groups, "rep": rep,
            "show": show, "sheet": path, "timing": timing, "timing_rows": rows}


def _through_group(r: dict, group: int) -> list[str]:
    """The documents of groups 1..group, every one with its date and times;
    else stop."""
    groups, order = r["groups"], r["order"]
    if not 1 <= group <= max(groups):
        sys.exit(f"--group {group}: the packet has groups 1-{max(groups)}")
    open_ = [p for p, (row, g) in enumerate(zip(r["timing_rows"], groups), start=1)
             if g <= group and not all(row[k].strip() for k in ("date_utc", "start_utc", "end_utc"))]
    if open_:
        sys.exit(f"{len(open_)} positions of groups 1-{group} have no date, start or end yet")
    return [d for d, g in zip(order, groups) if g <= group]


def _frozen_analysis(entries: list[dict]) -> None:
    """analysis/match.py and analysis/evidence.py as the last analysis_freeze has them."""
    freeze = _last_entry(entries, "analysis_freeze")
    if freeze is None:
        sys.exit("no analysis_freeze entry: the matching rule is not frozen")
    for name in ("analysis/match.py", "analysis/evidence.py"):
        if second.sha256(REPO / name) != freeze["files_sha256"].get(name):
            sys.exit(f"{name} differs from analysis_freeze {freeze['version']}")


def _matched_through(r: dict, root: Path, docs: list[str]) -> int:
    from analysis import evidence
    entries = r["reg"].log_entries()
    _frozen_analysis(entries)
    reference = evidence.load("gold", _frozen_gold_claims(root, entries), documents=set(docs))
    compared = evidence.from_rows("second", r["rep"].rows, documents=set(docs))
    return second.matched(reference, compared)


def _gold_review(args, root) -> tuple[dict, dict]:
    args.purpose, args.order, args.dry_run = "gold", None, True
    r = _second_review(args, root)
    built = _last_entry(r["reg"].log_entries(), second.PACKET_ACTION)
    if built is None or built["key_sha256"] != gold.sha256(r["key"]):
        sys.exit(f"no {second.PACKET_ACTION} entry for the key")
    if r["rep"].errors:
        sys.exit(f"{len(r['rep'].errors)} format errors: run check --second --purpose gold first; "
                 "nothing computed")
    return r, built


def cmd_second_matched(args, root) -> int:
    """After a group passes the format check: the cumulative number of
    claims matched with the gold standard through that group, and whether
    N is reached. Nothing else is shown."""
    r, built = _gold_review(args, root)
    docs = _through_group(r, args.group)
    n = _matched_through(r, root, docs)
    reached = n >= built["n_required"]
    r["reg"].log_event(second.MATCHED, {"group": args.group, "matched": n, "n_required": built["n_required"],
                                        "reached": reached, "sheet_sha256": second.sha256(r["sheet"]),
                                        "timing_sha256": second.sha256(r["timing"])})
    print(f"groups 1-{args.group}: {n} claims matched; N = {built['n_required']} "
          + ("reached" if reached else "not reached"))
    return 0


def cmd_second_freeze(args, root) -> int:
    """Once coding stops (the end of the group that reaches N, the
    deadline, or the last group): minutes filled, the claims and exclusions
    CSVs written as claims check writes the gold ones, and second_coder_freeze
    logged with their SHA-256s, the sheets' and the documents coded."""
    from datetime import datetime, timezone

    r, built = _gold_review(args, root)
    if _last_entry(r["reg"].log_entries(), second.FREEZE):
        sys.exit(f"a {second.FREEZE} entry exists: the second coding is frozen once")
    docs = _through_group(r, args.group)
    later = set(r["order"]) - set(docs)
    beyond = (sum(x["document_id"] in later for x in r["rep"].rows + r["rep"].exclusions)
              + sum(any(row[k].strip() for k in ("date_utc", "start_utc", "end_utc"))
                    for row, g in zip(r["timing_rows"], r["groups"]) if g > args.group))
    if beyond:
        sys.exit(f"{beyond} rows or timing entries after group {args.group}: nothing frozen")
    n = _matched_through(r, root, docs)
    today = datetime.now(timezone.utc).date().isoformat()
    stopped = ("N reached" if n >= built["n_required"] else "deadline" if today >= second.DEADLINE
               else "last group" if args.group == max(r["groups"]) else None)
    if stopped is None:
        sys.exit(f"the stopping rule is not met after group {args.group}: N not reached, before "
                 f"{second.DEADLINE}, and groups remain; nothing frozen")
    spec, reg = r["spec"], r["reg"]
    claims_out, excl_out = _outside_repo(root / second.CLAIMS_OUT), _outside_repo(root / second.EXCLUSIONS_OUT)
    _not_open(claims_out, excl_out)
    for path in (claims_out, excl_out):
        if path.exists():
            sys.exit(f"{path} exists; it is never overwritten")
    second.fill_minutes(r["timing"], r["order"])
    keep = set(docs)
    chk.write_csv([x for x in r["rep"].rows if x["document_id"] in keep], claims_out, spec.profile.fields)
    chk.write_csv([x for x in r["rep"].exclusions if x["document_id"] in keep], excl_out, chk.EXCLUSION_FIELDS)
    files = {p.name: second.sha256(p) for p in (claims_out, excl_out, r["sheet"], r["timing"])}
    reg.log_event(second.FREEZE, {"purpose": spec.purpose, "groups": args.group, "positions": len(docs),
                                  "documents": sorted(docs), "stopped_by": stopped, "matched": n,
                                  "n_required": built["n_required"], "key_sha256": gold.sha256(r["key"]),
                                  "files_sha256": files})
    print(f"second coding frozen: groups 1-{args.group}, {len(docs)} positions ({stopped})")
    for name, d in files.items():
        print(f"  {name}  {d}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", help="data root; default $THESIS_DATA, else ~/thesis-data")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make-sheet", help="the empty claims sheet, with dropdowns (never overwritten)")
    m.add_argument("--out")
    m.add_argument("--gold", action="store_true",
                   help="the gold claims and timing sheets, from the stored gold order")
    g = sub.add_parser("gold-order", help="draw the gold order once (gold_rules.md), or add D8 replacements")
    g.add_argument("--add-replacements", action="store_true",
                   help="add D8 replacements at the end of the stored order")
    x = sub.add_parser("add-exclusions-tab", help="add the exclusions tab to the claims sheet; its rows stay")
    x.add_argument("--sheet")
    sub.add_parser("gold-d8", help="D8 cases recorded in the gold timing sheet: exclude after "
                                   "reading, add the replacements at the end of the gold order")
    sub.add_parser("gold-freeze", help="once, when gold coding is finished: check, then log the "
                                       "SHA-256s of the gold sheets and CSVs (gold_freeze)")
    c = sub.add_parser("check", help="verify both tabs, write the claims and exclusions CSVs, "
                                     "fill the pilot sheet's counts")
    c.add_argument("--sheet")
    c.add_argument("--out")
    c.add_argument("--exclusions-out")
    c.add_argument("--gold", action="store_true", help="the gold sheet (codebook v1.2, trees 1.1)")
    c.add_argument("--by-meeting", action="store_true", help="with --gold: also print totals per meeting")
    c.add_argument("--dry-run", action="store_true", help="check only; write nothing")
    c.add_argument("--second", action="store_true",
                   help="the second coder's sheets (with --sheet, --timing, --views): format only")
    c.add_argument("--timing", help="with --second: the second coder's timing sheet")
    c.add_argument("--views", help="with --second: the views folder the second coder coded from")
    c.add_argument("--order", help="with --second: the key; default the packet's key in work/")
    c.add_argument("--purpose", choices=("training", "gold"), default="training",
                   help="with --second: which packet the sheets come from")
    sub.add_parser("second-training", help="build the second coder's training packet and its key, once")
    sub.add_parser("second-gold", help="build the second coder's coding packet (row 90) and its key, once")
    t = sub.add_parser("second-transfer", help="log a packet's handover to the coder (D13)")
    t.add_argument("--zip", required=True, help="the password-protected zip of the packet")
    t.add_argument("--sent-at", required=True, help="when it was handed over, YYYY-MM-DDTHH:MMZ (UTC)")
    t.add_argument("--channel", required=True, help="how it was handed over (for example, on the author's computer)")
    t.add_argument("--purpose", choices=("training", "gold"), default="training")
    for name, text in (("second-matched", "after a group passes the format check: the cumulative "
                                          "number of claims matched with the gold standard, against N"),
                       ("second-freeze", "once coding stops: write and freeze the second coder's claims")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--group", type=int, required=True, help="the last group coded")
        s.add_argument("--sheet", required=True)
        s.add_argument("--timing", required=True)
        s.add_argument("--views", required=True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = _root(args)
    return {"make-sheet": cmd_make_sheet, "add-exclusions-tab": cmd_add_exclusions_tab,
            "gold-order": cmd_gold_order, "gold-d8": cmd_gold_d8, "gold-freeze": cmd_gold_freeze,
            "check": cmd_check, "second-training": cmd_second_training,
            "second-transfer": cmd_second_transfer, "second-gold": cmd_second_gold,
            "second-matched": cmd_second_matched, "second-freeze": cmd_second_freeze}[args.cmd](args, root) or 0


if __name__ == "__main__":
    sys.exit(main())
