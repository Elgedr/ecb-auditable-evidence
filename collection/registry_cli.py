"""Command line for the corpus registry. Every command checks before it writes.

The data folder is --root, else $THESIS_DATA, else ~/thesis-data, outside the
repository (D13). The steps for one meeting:

    registry_cli.py init
    registry_cli.py import-index
    registry_cli.py register-texts
    registry_cli.py export-screening --meeting 2025-04-17 --out screening.csv
    registry_cli.py apply-screening screening.csv
    registry_cli.py rank --meeting 2025-04-17
    registry_cli.py to-download --meeting 2025-04-17
    registry_cli.py add-document --meeting 2025-04-17
    registry_cli.py poll-candidates --out ~/thesis-data/work/polls
    registry_cli.py add-poll --meeting 2025-04-17 ...      or   no-poll --meeting ...
    registry_cli.py validate --check-files
    registry_cli.py check-window --meeting 2025-04-17

At the end, check-window without --meeting checks all 34 meetings.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from assign_period import parse_timestamp
from build_meetings_windows import FRANKFURT
from registry.adapter import AdapterError, read_collection
from registry import story_text
from registry.endcheck import Level, end_of_window_check
from registry.schema import Code, DocType, Status
from registry.store import DEFAULT_WINDOWS, Registry, RegistryError, _short

# The screening sheet. Nothing in it may bias a result measured later:
# * no RIC or subject codes (SHEET_FORBIDDEN): §5 tests a rule built on
#   them against these hand decisions, which must not have seen them;
# * a proposed version (D6) is shown in two read-only columns and is never
#   pre-filled as a decision: the coder confirms it by entering E6, so a
#   rejection is a choice, not a default (C11 counts rejections).
# Shown, read-only: what D3, D4 (E5 or E7: urgency, lead_route), D5 (byline,
# the opinion disclaimer) and D6 (update_note) are decided on, the first 150
# words (lead) and the full cleaned text (text_file).
SCREENING_COLUMNS = ["candidate_id", "period", "published_frankfurt", "urgency", "word_count",
                     "version_label", "lead_route", "headline", "byline", "update_note",
                     "has_opinion_disclaimer", "lead", "text_file",
                     "proposed_duplicate_of", "proposal_test",     # read-only
                     "link",                                        # same or different, on a proposal
                     "doc_type", "exclusion_code", "duplicate_of", "note"]
SHEET_FORBIDDEN = frozenset({"ric_codes", "subject_codes"})
assert not SHEET_FORBIDDEN & set(SCREENING_COLUMNS)
IMPORT_REQUIRED = {"story_id", "headline", "published"}
IMPORT_OPTIONAL = {"lead", "first_published", "chain_id", "version_label", "word_count"}


REPO = Path(__file__).resolve().parent.parent


def _root(args) -> Path:
    # D13: --root, else $THESIS_DATA, else ~/thesis-data (the same default as
    # news_retrieval/fetch_ecb_news.py, written out here because the registry
    # never imports from news_retrieval/).
    return Path(args.root or os.environ.get("THESIS_DATA") or "~/thesis-data").expanduser()


def _ts(text: str | None, tz: str | None) -> datetime:
    return datetime.now(timezone.utc) if text is None else parse_timestamp(text, tz)


def cmd_init(args, root):
    Registry.init(root, args.windows)
    print(f"registry created in {root / 'registry'}")


def cmd_add_query(args, root):
    reg = Registry.load(root, args.windows)
    q = reg.add_query(target_meeting_id=args.meeting, method=args.method,
                      query_text=args.query_text, date_from=args.date_from,
                      date_to=args.date_to, date_zone=args.date_zone,
                      run_at_utc=_ts(args.run_at, args.tz), hits=args.hits,
                      tool_version=args.tool_version, note=args.note)
    work = root / "work" / args.meeting
    work.mkdir(parents=True, exist_ok=True)
    print(q.query_id)
    print(f"save the export of this search in {work} as {q.query_id}_export "
          f"(keep the extension Workspace gives it)")


def cmd_import_candidates(args, root):
    reg = Registry.load(root, args.windows)
    with open(args.file, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = set(reader.fieldnames or [])
        if not IMPORT_REQUIRED <= cols or not cols <= IMPORT_REQUIRED | IMPORT_OPTIONAL:
            sys.exit(f"columns must be {sorted(IMPORT_REQUIRED)} plus any of "
                     f"{sorted(IMPORT_OPTIONAL)}; got {sorted(cols)}")
        records = []
        for rec in reader:
            published = parse_timestamp(rec["published"], args.tz)
            first = rec.get("first_published")
            records.append({
                "story_id": rec["story_id"], "headline": rec["headline"],
                "lead": rec.get("lead") or None, "published_at_utc": published,
                "first_published_at_utc": parse_timestamp(first, args.tz) if first else None,
                "chain_id": rec.get("chain_id") or None,
                "version_label": rec.get("version_label") or None,
                "word_count": rec.get("word_count") or None,
            })
    added, skipped = reg.import_candidates(args.query, records)
    e2 = sum(1 for cid in added if reg.candidate(cid).exclusion_code is Code.E2)
    print(f"added {len(added)} ({e2} outside every window, excluded as E2); "
          f"skipped {len(skipped)} already in the registry")


def cmd_import_index(args, root):
    reg = Registry.load(root, args.windows)
    try:
        collection = read_collection(root, reg.windows)
    except AdapterError as exc:
        raise RegistryError(exc.errors) from exc
    report = reg.import_index(collection.queries, collection.records, collection.inputs)
    print(f"imported {report['queries']} day queries ({report['hits']} hits) and "
          f"{report['candidates']} stories, {report['e2']} of them E2")
    print(f"  {collection.notes}")
    print(f"  first-publication flags per record: {report['flags_per_record']}")
    print(f"  inputs: {collection.inputs}")


def cmd_register_texts(args, root):
    reg = Registry.load(root, args.windows)
    report = reg.register_texts()
    print(f"texts registered: {report}")


def cmd_reprepare(args, root):
    # The one command that may load texts prepared by an older story_text.py.
    reg = Registry.load(root, args.windows, allow_stale_cleaning=True)
    report = reg.reprepare()
    changed = report.pop("screened_with_changed_screening_text")
    print(f"re-prepared: {report}")
    if changed:
        print(f"{len(changed)} screened candidates have a changed screening_text; review their "
              f"decisions and log the review (D20): {', '.join(changed)}")


def cmd_export_screening(args, root):
    reg = Registry.load(root, args.windows)
    out = Path(args.out).expanduser().resolve()
    # The sheet and its text files hold Reuters text (D13): never in the repository.
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the sheet to the data folder "
                 f"(e.g. {root / 'work'})")
    gaps = reg.text_gaps()
    if gaps:
        # The screening gate: the test-3 templates depend on every candidate's text (D6).
        if not args.before_text_run_complete:
            sys.exit(f"{len(gaps)} candidates have no stored body registered as ok or empty "
                     "(D6): finish the story stage and run register-texts. Screening "
                     "earlier is the gate's override: pass --before-text-run-complete \"<reason>\"; "
                     "it is logged, and the E6 proposals are recomputed once all texts are in")
        reg.log_event("screening_gate_override", {
            "meeting_id": args.meeting, "reason": args.before_text_run_complete,
            "candidates_without_text": len(gaps)})
    rows = [c for c in reg.candidates
            if c.meeting_id is not None and c.meeting_id.isoformat() == args.meeting
            and c.status in (Status.unscreened, Status.eligible)]
    rows.sort(key=lambda c: (c.period.value, c.first_published_at_utc, c.story_id))
    proposals = {p.candidate_id: p for p in reg.unsettled_version_proposals(args.meeting)}
    texts = {t.story_id: t for t in reg.texts}
    text_dir = out.parent / f"{out.stem}_texts"
    written = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SCREENING_COLUMNS, lineterminator="\n")
        w.writeheader()
        for c in rows:
            p = proposals.get(c.candidate_id)
            t = texts.get(c.story_id)
            text_file = ""
            if t is not None and t.raw_path:
                # The full cleaned text (D20), named by the opaque document ID
                # so the file name reveals neither date nor meeting.
                s = story_text.parse_story((root / t.raw_path).read_text(encoding="utf-8"))
                text_dir.mkdir(exist_ok=True)
                (text_dir / f"{t.document_id}.txt").write_text(
                    "\n\n".join(s["paragraphs"]) + "\n", encoding="utf-8")
                text_file = f"{text_dir.name}/{t.document_id}.txt"
                written += 1
            w.writerow({
                "candidate_id": c.candidate_id, "period": c.period.value,
                "published_frankfurt": c.published_at_utc.astimezone(FRANKFURT).strftime("%Y-%m-%d %H:%M"),
                "urgency": c.urgency or "", "word_count": "" if c.word_count is None else c.word_count,
                "version_label": c.version_label or "",
                "lead_route": t.lead_route.value if t is not None and t.lead_route else "",
                "headline": c.headline,
                "byline": (t.byline or "") if t is not None else "",
                "update_note": (t.update_note or "") if t is not None else "",
                "has_opinion_disclaimer": ("true" if t.has_opinion_disclaimer else "false")
                                          if t is not None and t.has_opinion_disclaimer is not None else "",
                "lead": c.lead or "", "text_file": text_file,
                "proposed_duplicate_of": p.keep if p else "",
                "proposal_test": p.reason.removeprefix("D6 ") if p else "",
                "link": "",
                # A doc_type already decided is the coder's own earlier
                # decision; a proposal is never written into the decision.
                "doc_type": c.doc_type.value if c.doc_type else "",
                "exclusion_code": "", "duplicate_of": "", "note": c.note or "",
            })
    print(f"wrote {len(rows)} rows to {out}, and {written} cleaned texts to {text_dir}")
    if gaps:
        print(f"WARNING: screening before the text run is complete ({len(gaps)} candidates "
              "without a body); the override is logged (D6)")
    if proposals:
        shown = sum(1 for c in rows if c.candidate_id in proposals)
        print(f"{shown} rows have a proposed version (D6) in proposed_duplicate_of: to confirm, "
              "enter E6 in exclusion_code (duplicate_of is taken from the proposal); "
              "otherwise screen the row as usual and say in note why it is not a version")
    print("fill doc_type with one of: " + ", ".join(t.value for t in DocType))
    print("or exclusion_code with one of: " + ", ".join(c.value for c in Code if c is not Code.E2)
          + " (E6 needs duplicate_of; E8 and E9 need a note)")


def cmd_section11(args, root):
    from registry import section11
    reg = Registry.load(root, args.windows)
    gaps = reg.text_gaps()
    if gaps and not args.partial:
        sys.exit(f"{len(gaps)} candidates have no registered body: §6 runs after the text run "
                 "and register-texts (--partial for a trial only)")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
    report = Path(args.report or root / "reports" / f"section11_{stamp}.md").expanduser().resolve()
    cases = Path(args.cases or root / "reports" / f"section11_cases_{stamp}.csv").expanduser().resolve()
    # The case list holds the matched tokens (addresses, handles): data folder only.
    if REPO == cases or REPO in cases.parents:
        sys.exit(f"{cases} is inside the code repository; the case list belongs in the data folder")
    result = section11.run(reg)
    for path in (report, cases):
        path.parent.mkdir(parents=True, exist_ok=True)
    # The fixes logged as §6 reviews (log-review, cause cleaning_rule, "§6 fix ...").
    fixes = [r for r in reg.reviews() if r["subject"] == "section11" and r["cause"] == "cleaning_rule"
             and r["finding"].startswith("§6 fix")]
    report.write_text(section11.to_markdown(result, fixes) + (
        f"\n**Partial run:** {len(gaps)} candidates had no registered body.\n" if gaps else ""),
        encoding="utf-8")
    with cases.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["document_id", "candidate_id", "era", "archive_format", "group",
                    "failures", "matches", "in_review_sample"])
        sample = {i for ids in result["review_sample"].values() for i in ids}
        for d in result["_docs"]:
            if d.failures:
                w.writerow([d.document_id, d.candidate_id, d.era, d.archive, d.group,
                            ";".join(d.failures),
                            "; ".join(f"{k}: {' '.join(v)}" for k, v in d.matches.items()),
                            "yes" if d.document_id in sample else ""])
    reg.log_event("section11", {"report": report.name, "cases": result["cases"],
                                "documents": result["documents"],
                                "cleaning_version": result["cleaning_version"],
                                "partial": bool(gaps)})
    print(f"§6: {result['documents']} documents; cases {result['cases']}; "
          f"{sum(len(g['triggers']) for g in result['groups'])} group triggers")
    print(f"report: {report}\ncases:  {cases}")


def cmd_build_coding_texts(args, root):
    reg = Registry.load(root, args.windows)
    print(f"coding texts: {reg.build_coding_texts(args.meeting, args.documents)}")


def cmd_coding_text(args, root):
    """The coding-text view of any candidate, from its raw file: for the §4
    format check, before anything is registered or ranked."""
    from registry import coding_text
    from registry.schema import document_id_for
    reg = Registry.load(root, args.windows)
    out = Path(args.out).expanduser().resolve()
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the views to the data folder")
    out.mkdir(parents=True, exist_ok=True)
    for key in args.candidates:
        c = reg.candidate(key)
        doc_id = document_id_for(c.story_id)
        raw = root / "corpus" / "raw" / f"{doc_id}.html"
        if not raw.exists():
            sys.exit(f"{c.candidate_id}: no stored body at {raw}")
        record = coding_text.document_record(doc_id, c.headline, raw.read_text(encoding="utf-8"),
                                             "", "")
        (out / f"{doc_id}.txt").write_text(coding_text.view(record), encoding="utf-8")
        print(f"{c.candidate_id}  {doc_id}.txt  {len(record['sentences'])} sentences")


def cmd_log_review(args, root):
    reg = Registry.load(root, args.windows)
    entry = reg.log_review(args.subject, args.ids, args.finding, args.cause, args.note)
    print(f"review logged: {entry['subject']}, {len(entry['ids'])} item(s), cause {entry['cause']}")


def cmd_reviews(args, root):
    reg = Registry.load(root, args.windows)
    rows = [r for r in reg.reviews() if not args.subject or r["subject"] == args.subject]
    for r in rows:
        print(f"{r['at_utc']}  {r['subject']:10}  {r['cause']:13}  {', '.join(r['ids'][:5])}"
              f"{' …' if len(r['ids']) > 5 else ''}  {r['finding']}")
    print(f"{len(rows)} review(s)")


D19_DIR = Path("work") / "d19"
D19_SHEET = "d19_recheck.csv"
D19_BLANK = ("doc_type", "exclusion_code", "duplicate_of", "link", "note")


def _d19_exports(root: Path, meetings: list[str]) -> dict[str, list[dict]]:
    """The unfilled screening export of each meeting (work/{meeting}.csv),
    as the coder saw it; refused if any decision column is filled."""
    out = {}
    for m in meetings:
        path = root / "work" / f"{m}.csv"
        if not path.exists():
            sys.exit(f"{path}: the unfilled screening export of {m} is needed (D19)")
        with path.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        filled = sorted({k for r in rows for k in D19_BLANK if (r.get(k) or "").strip()})
        if filled:
            sys.exit(f"{path} holds decisions ({', '.join(filled)}): use the export as written, "
                     "before it was filled")
        out[m] = rows
    return out


def _d19_write(root: Path, ids: list[str], exports: dict[str, list[dict]]) -> str:
    """The re-check sheet (D19): each drawn row as the screening export
    showed it, the same columns in the same order, every decision column
    empty and an empty reason column; its text copied to texts/. The three
    exports and their texts are copied to context/ and context_texts/.
    Returns the sheet's SHA-256."""
    import hashlib
    import shutil
    d19 = root / D19_DIR
    for sub in ("texts", "context", "context_texts"):
        (d19 / sub).mkdir(parents=True, exist_ok=True)
    by_id = {r["candidate_id"]: r for rows in exports.values() for r in rows}
    missing = [cid for cid in ids if cid not in by_id]
    if missing:
        sys.exit(f"not in the screening exports: {', '.join(missing[:10])}")

    def copy_text(rel: str, folder: str) -> str:
        if not rel:
            return ""
        src = root / "work" / rel
        shutil.copyfile(src, d19 / folder / src.name)
        return src.name

    with (d19 / D19_SHEET).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SCREENING_COLUMNS + ["reason"], lineterminator="\n")
        w.writeheader()
        for cid in ids:                        # no first decision in view (D19)
            r = by_id[cid]
            row = {c: (r.get(c) or "") for c in SCREENING_COLUMNS}
            row.update({c: "" for c in D19_BLANK}, reason="")
            name = copy_text(r.get("text_file", ""), "texts")
            row["text_file"] = f"texts/{name}" if name else ""
            w.writerow(row)
    for m, rows in exports.items():
        header = list(rows[0])
        with (d19 / "context" / f"{m}.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
            w.writeheader()
            for r in rows:
                name = copy_text(r.get("text_file", ""), "context_texts")
                w.writerow({**r, "text_file": f"../context_texts/{name}" if name else ""})
    return hashlib.sha256((d19 / D19_SHEET).read_bytes()).hexdigest()


def cmd_analysis(args, root):
    """Analyses on the stored registry (registry/analyses.py); none changes it."""
    import json
    from datetime import date
    from registry import analyses
    reg = Registry.load(root, args.windows)
    meetings = args.meetings or sorted({c.meeting_id.isoformat() for c in reg.candidates if c.meeting_id})
    if args.which == "volume-control":
        result = [analyses.volume_control_set(reg, m) for m in meetings]
    elif args.which == "sma-subset":
        if not args.deadlines:
            sys.exit("--deadlines: the SMA round-dates file (meeting_id, survey_deadline)")
        with open(args.deadlines, encoding="utf-8-sig", newline="") as fh:
            deadlines = {r["meeting_id"]: date.fromisoformat(r["survey_deadline"])
                         for r in csv.DictReader(fh) if (r.get("survey_deadline") or "").strip()}
        result = analyses.sma_subset(reg, deadlines)
    elif args.which == "c11":
        result = analyses.c11_version_links(reg, args.meetings)
    elif args.which == "d18":
        result = analyses.d18_counts(reg, args.meetings or analyses.D18_MEETINGS)
    elif args.which == "rule10":
        if not args.policy_codes or not args.equity_ric or not args.meetings:
            sys.exit("rule10 needs --policy-codes, --equity-ric and --meetings (§5)")
        result = analyses.rule10(reg, set(args.policy_codes), args.equity_ric, args.meetings)
    elif args.which == "d19-sample":
        if not args.meetings:
            sys.exit("d19-sample needs --meetings (2025-04-17 and the two gold meetings)")
        if args.out:
            sys.exit(f"d19-sample writes {D19_DIR}/ in the data folder; --out is not used")
        d19 = root / D19_DIR
        if (d19 / D19_SHEET).exists():
            sys.exit(f"{d19 / D19_SHEET} exists: the re-check sheet is written once")
        exports = _d19_exports(root, args.meetings)             # checked before anything is drawn
        strata = analyses.d19_sample(reg, args.meetings)
        ids = sorted(strata["eligible"] + strata["excluded"])
        digest = _d19_write(root, ids, exports)
        reg.log_event("d19_sample", {"meetings": args.meetings, "seed": analyses.D19_SEED,
                                     "strata": strata, "sheet_sha256": digest})
        result = {"sheet": str(d19 / D19_SHEET), "eligible": len(strata["eligible"]),
                  "excluded": len(strata["excluded"]), "sheet_sha256": digest}
    elif args.which == "d19-agreement":
        sheet_path = Path(args.sheet).expanduser() if args.sheet else root / D19_DIR / D19_SHEET
        with sheet_path.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        second, bad = {}, []
        for r in rows:
            t, code = (r.get("doc_type") or "").strip(), (r.get("exclusion_code") or "").strip()
            if bool(t) == bool(code):
                bad.append(r["candidate_id"])
                continue
            second[r["candidate_id"]] = {"decision": "eligible" if t else "excluded",
                                         "doc_type": t or None, "exclusion_code": code or None,
                                         "reason": (r.get("reason") or "").strip()}
        if bad:
            sys.exit(f"each row needs a doc_type (eligible) or an exclusion_code (excluded), not "
                     f"both or neither: {', '.join(bad[:10])}")
        if not args.meetings:
            sys.exit("d19-agreement needs --meetings (the three meetings of the re-check)")
        # The documents the author has coded: the pilot's and the gold order's (D19).
        coded = set()
        for f in (root / "work" / "pilot_order_2025-04-17.csv", root / "work" / "gold_order.csv"):
            if f.exists():
                with f.open(encoding="utf-8") as fh:
                    coded |= {r["document_id"] for r in csv.DictReader(fh)}
        result = analyses.d19_agreement(reg, args.meetings, second, coded)
        dis = analyses.d19_disagreements(reg, args.meetings, second)
        out = root / D19_DIR / "d19_disagreements.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["candidate_id", "kind", "first_decision",
                                               "second_decision", "second_reason"], lineterminator="\n")
            w.writeheader()
            w.writerows(dis)                       # written, not printed: it holds the reasons
        result["disagreements"] = {"n": len(dis), "file": str(out)}
        reg.log_event("d19_agreement", result)
    print(json.dumps(result, indent=1, default=str))


def cmd_apply_rule10(args, root):
    reg = Registry.load(root, args.windows)
    report = reg.apply_rule10(set(args.policy_codes), args.equity_ric, args.protocol_version)
    print(f"§5 rule applied: {report['excluded']} candidates excluded as E3 "
          f"('§5 metadata rule'); test meetings: {report['test']['meetings']}")


def cmd_format_check(args, root):
    """§4: three 2025-04-17 stories in their coding text, and split counts
    over the pilot texts. Views, IDs and counts go to the data folder."""
    import json
    from registry import coding_text, format_check
    from registry.schema import document_id_for
    reg = Registry.load(root, args.windows)
    out = Path(args.out).expanduser().resolve()
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the check to the data folder")

    def body_of(c):
        path = root / "corpus" / "raw" / f"{document_id_for(c.story_id)}.html"
        return path.read_text(encoding="utf-8") if path.exists() else None

    stories = [c for c in reg.candidates if c.meeting_id is not None
               and c.meeting_id.isoformat() == format_check.MEETING and c.urgency == 3]
    picks, sizes = format_check.choose(stories, body_of)
    (out / "views").mkdir(parents=True, exist_ok=True)
    for kind, cid in picks.items():
        if cid:
            c = reg.candidate(cid)
            record = coding_text.document_record(document_id_for(c.story_id), c.headline,
                                                 body_of(c), "", "")
            (out / "views" / f"{kind}_{record['document_id']}.txt").write_text(
                coding_text.view(record), encoding="utf-8")
    fields = ["document_id", "candidate_id", "sentences", "a_short", "a_long", "b_lower",
              "c_abbreviation", "d_quotes"]
    totals = {f: 0 for f in fields[2:]}
    documents = 0
    with (out / "split_counts.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for c in reg.candidates:
            if c.meeting_id is None or c.meeting_id.isoformat() not in format_check.PILOT_MEETINGS:
                continue
            html = body_of(c)
            if html is None:
                continue
            n = format_check.counts(html)
            documents += 1
            for k in totals:
                totals[k] += n[k]
            w.writerow({"document_id": document_id_for(c.story_id),
                        "candidate_id": c.candidate_id, **n})
    summary = {"picks": picks, "kind_sizes": sizes, "documents": documents, "totals": totals}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    reg.log_event("format_check", summary)
    print(json.dumps(summary, indent=1))


def cmd_stale_e6(args, root):
    reg = Registry.load(root, args.windows)
    rows = reg.stale_e6()
    if not rows:
        print("every confirmed E6 row is still proposed by the rule (D6)")
        return
    print(f"{len(rows)} confirmed E6 rows are not (or no longer) proposed; review each and "
          "re-screen it if the decision changes (D6):")
    for r in rows:
        now = f"now proposed as a version of {r['now_proposed']}" if r["now_proposed"] else "no longer proposed"
        print(f"  {r['candidate_id']}  {r['meeting_id']}  E6 of {r['duplicate_of']}; {now}; "
              f"when screened: {r['outcome_when_screened'] or 'not recorded'}")


def cmd_apply_screening(args, root):
    reg = Registry.load(root, args.windows)
    decisions = []
    with open(args.file, encoding="utf-8-sig", newline="") as fh:
        for rec in csv.DictReader(fh):
            # The proposal columns are read-only for the coder; they go along
            # so the registry can record what was shown and what was decided.
            d = {k: (rec.get(k) or "").strip() for k in
                 ("candidate_id", "doc_type", "exclusion_code", "duplicate_of", "note",
                  "proposed_duplicate_of", "proposal_test", "link")}
            # Confirming a proposed version is one entry: E6. The kept version
            # comes from the read-only proposal unless the coder named another.
            if d["exclusion_code"] == "E6" and not d["duplicate_of"]:
                d["duplicate_of"] = d["proposed_duplicate_of"]
            decisions.append(d)
    import hashlib
    n = reg.apply_screening(decisions,
                            sheet_sha256=hashlib.sha256(Path(args.file).read_bytes()).hexdigest())
    left = sum(1 for c in reg.candidates if c.status is Status.unscreened)
    print(f"applied {n} decisions; {left} rows still unscreened in the registry")


def cmd_add_document(args, root):
    reg = Registry.load(root, args.windows)
    if (args.key is None) == (args.meeting is None):
        sys.exit("give a candidate (key) or --meeting, not both")
    if args.to_rank is not None and not args.meeting:
        sys.exit("--to-rank needs --meeting")
    if args.note and not args.key:
        sys.exit("--note needs a candidate (key)")
    docs = ([reg.add_document(args.key, args.url, args.note)] if args.key
            else reg.add_documents(args.meeting, args.to_rank))
    for d in docs:
        print(f"{d.document_id}  {d.raw_path}  sha256 {d.sha256[:12]}…  {d.word_count} words")
    if args.meeting:
        print(f"{len(docs)} documents registered for {args.meeting}")


def cmd_exclude_after_read(args, root):
    reg = Registry.load(root, args.windows)
    replacement = reg.exclude_after_read(args.key, args.code, args.note, args.duplicate_of)
    print(f"excluded as {args.code}" + (f"; replaced by {replacement}" if replacement else ""))


def cmd_add_poll(args, root):
    reg = Registry.load(root, args.windows)
    source = Path(args.file).expanduser() if args.file else None
    if source is not None and not source.is_absolute() and source.parts[:1] == ("corpus",):
        source = root / source                      # corpus/... is read from the data folder
    # The retrieval time is the stored body's last successful request (D12).
    p = reg.add_poll(args.meeting, source, None,
                     args.story, args.headline, parse_timestamp(args.published, args.tz),
                     args.hike, args.hold, args.cut, args.sizes, args.note,
                     args.respondents, args.majority)
    print(f"poll {p.meeting_id}: modal {p.modal.value}, n={p.n_respondents}, "
          f"in quiet period: {p.in_quiet_period}")


def cmd_poll_candidates(args, root):
    """D12's second route: the poll stories in the candidate
    list, set beside the topic route's picks. Headlines go to the data
    folder only; the terminal shows IDs."""
    from registry import polls
    out = Path(args.out).expanduser().resolve()
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the list to the data folder")
    reg = Registry.load(root, args.windows)
    rows, meetings = polls.list_candidates(reg)
    polls.write(out, rows, meetings)
    if args.views:
        print(f"{polls.write_views(root, out, rows)} views written to {out / 'views'}")
    for m in meetings:
        print(f"{m['meeting_id']}  {m['route']:10}  {m['list_count']:>2} in list  "
              f"latest {m['list_latest'] or '-':42}  topic {m['topic_pick'] or '-':42}  "
              f"{'agree' if m['agree'] == 'yes' else 'DIFFER' if m['agree'] == 'no' else ''}")
    both = [m for m in meetings if m["agree"]]
    print(f"\n{Counter(m['route'] for m in meetings)}; "
          f"latest candidate = topic pick at {sum(m['agree'] == 'yes' for m in both)} "
          f"of {len(both)} meetings with both; written to {out}")


def cmd_rule10_preview(args, root):
    """§5: how many candidates the rule would remove with the worksheet's
    policy set, per meeting and overall. Counts only, no screening."""
    import json
    from registry import analyses
    with open(Path(args.worksheet).expanduser(), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    codes = {r["code"] for r in rows if r["policy_set"]}
    if args.with_borderline:
        codes |= {r["code"] for r in rows if r["borderline"]}
    reg = Registry.load(root, args.windows)
    result = analyses.rule10_preview(reg, codes, args.equity_ric)
    for mid, m in result["meetings"].items():
        mark = "  (test meeting)" if mid in analyses.RULE10_TEST_MEETINGS else ""
        print(f"{mid}  {m['removed']:>5} of {m['candidates']:>5}{mark}")
    t = result["total"]
    print(f"\nall      {t['removed']:>5} of {t['candidates']:>5} candidates; policy set of "
          f"{len(codes)} codes{' with the borderline codes' if args.with_borderline else ''}")
    if args.out:
        out = Path(args.out).expanduser().resolve()
        if REPO == out or REPO in out.parents:
            sys.exit(f"{out} is inside the code repository")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"policy_codes": sorted(codes), "equity_ric": args.equity_ric,
                                   "with_borderline": args.with_borderline, **result}, indent=2))


def cmd_assign_e5(args, root):
    """D4: E5 by the registry for alerts and stories of 1-99 words, after
    register-texts and section11, and again after any reprepare."""
    r = Registry.load(root, args.windows).assign_e5()
    print(f"automatic E5: {r['assigned']} assigned, {r['lifted']} lifted, "
          f"{r['auto_e5_total']} in all")
    for reason, n in sorted(r["left_to_coder"].items()):
        print(f"  left to the coder: {n:>5}  {reason}")


def cmd_language_check(args, root):
    """D1, C14: texts that may not be in English, for the coder to notice in
    the sheets (E1 is a screening decision). Decides nothing."""
    from registry import language
    out = Path(args.out).expanduser().resolve()
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the list to the data folder")
    reg = Registry.load(root, args.windows)
    rows = language.check(reg)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["candidate_id", "meeting_id", "likely"]
                           + [f"share_{k}" for k in language.FUNCTION_WORDS], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} possible non-English texts "
          f"({dict(Counter(r['likely'] for r in rows))}); list in {out}")
    reg.log_event("language_check", {"listed": len(rows), "out": out.name})


def cmd_section11_review(args, root):
    """§6: reading files for the review lists (raw beside cleaned), in the
    data folder. Changes nothing in the registry."""
    from registry import section11, section11_review
    out = Path(args.out).expanduser().resolve()
    if REPO == out or REPO in out.parents:
        sys.exit(f"{out} is inside the code repository; write the review files to the data folder")
    reg = Registry.load(root, args.windows)
    previous = section11_review.previous_cases(Path(args.previous).expanduser()) if args.previous else None
    r = section11_review.write(reg, section11.run(reg), out, previous, append=args.append,
                               round_label=args.round or "")
    if args.append:
        print(f"{r['added']} rows added to the existing index")
    if previous is not None:
        print(f"{r['new_rows']} rows written now that are not in the previous review ({args.previous})")
    print(f"{r['documents']} review files from {r['lists']} lists in {out / 'documents'}; "
          f"a cleaning error proposed for {r['cleaning_error_proposed']}; verdicts in "
          f"{out / 'index.csv'}")


def cmd_poll_note(args, root):
    p = Registry.load(root, args.windows).append_poll_note(args.meeting, args.append)
    print(f"poll {p.meeting_id}: note appended (poll_note logged)")


def cmd_no_poll(args, root):
    Registry.load(root, args.windows).record_no_poll(args.meeting, args.note)
    print(f"recorded: no poll for {args.meeting}")


def _print_ranked(reg, meeting_id):
    for period in ("main", "quiet"):
        group = sorted((c for c in reg.candidates if c.rank is not None
                        and c.meeting_id.isoformat() == meeting_id and c.period.value == period),
                       key=lambda c: c.rank)
        if not group:
            continue
        print(f"\n{meeting_id} {period}")
        for c in group:
            print(f"  {c.rank:>3}  {c.status.value:15} {c.doc_type.value:9} {c.candidate_id}  {c.headline[:70]}")


def cmd_rank(args, root):
    reg = Registry.load(root, args.windows)
    pending = reg.unsettled_version_proposals(args.meeting)
    for p in pending:
        print(f"warning: {p.candidate_id} looks like an earlier version of {p.keep} ({p.reason})")
    done = reg.rank_meeting(args.meeting)
    print("ranked: " + ", ".join(f"{p} {len(ids)}" for p, ids in done.items()))
    _print_ranked(reg, args.meeting)
    print(f"\nnext: python registry_cli.py to-download --meeting {args.meeting}")


def cmd_to_download(args, root):
    reg = Registry.load(root, args.windows)
    rows = reg.to_download(args.meeting)
    if not rows:
        print(f"{args.meeting}: nothing left to download")
        return
    print(f"{len(rows)} ranked stories to register as documents for {args.meeting}:")
    for c in rows:
        when = c.published_at_utc.astimezone(FRANKFURT).strftime("%Y-%m-%d %H:%M")
        print(f"  {c.candidate_id}  {c.period.value:5} rank {c.rank:>2}  {c.status.value:8} {when}  {c.headline[:60]}")
    print("their bodies are already stored (texts.csv): "
          f"python registry_cli.py add-document --meeting {args.meeting}")


def cmd_validate(args, root):
    reg = Registry.load(root, args.windows, check_files=args.check_files)
    for w in reg.warnings():
        print("warning:", w)
    print(f"registry valid: {len(reg.queries)} queries, {len(reg.candidates)} candidates, "
          f"{len(reg.texts)} texts, {len(reg.documents)} documents, {len(reg.polls)} polls")


def cmd_check_window(args, root) -> int:
    """Only reads: writes a report, never the registry."""
    reg = Registry.load(root, args.windows)
    report = end_of_window_check(reg, args.meeting, windows_path=args.windows)
    stamp = report.generated_at.strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) if args.out else root / "reports" / f"end_of_window_{stamp}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report.to_markdown(), encoding="utf-8")
    if args.csv:
        report.write_csv(Path(args.csv))
    print(report.summary)
    for level in (Level.ERROR, Level.WARN):
        for f in report.of(level):
            where = f" {f.meeting_id}" if f.meeting_id else ""
            print(f"  {level.value:5} {f.check}{where}: {f.message}")
    print(f"report: {out}")
    return 0 if report.ok else 1


def cmd_status(args, root):
    reg = Registry.load(root, args.windows)
    counts = Counter()
    for c in reg.candidates:
        if c.meeting_id and (not args.meeting or c.meeting_id.isoformat() == args.meeting):
            counts[(c.meeting_id.isoformat(), c.period.value, c.status.value)] += 1
    for (mid, period, status), n in sorted(counts.items()):
        print(f"{mid}  {period:5}  {status:15} {n}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Corpus registry (collection protocol §2)")
    p.add_argument("--root", help="data root; default $THESIS_DATA, else ~/thesis-data")
    p.add_argument("--windows", type=Path, default=DEFAULT_WINDOWS)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create empty registry files")

    q = sub.add_parser("add-query", help="log a search before importing its results")
    q.add_argument("--meeting", required=True)
    q.add_argument("--method", required=True, choices=["app", "api"])
    q.add_argument("--query-text", required=True)
    q.add_argument("--from", dest="date_from", required=True)
    q.add_argument("--to", dest="date_to", required=True)
    q.add_argument("--date-zone", required=True, help="zone the search dates were applied in")
    q.add_argument("--hits", required=True, type=int)
    q.add_argument("--tool-version", required=True)
    q.add_argument("--run-at", help="when the search ran; default now")
    q.add_argument("--tz", help="zone of --run-at if it has no offset")
    q.add_argument("--note")

    i = sub.add_parser("import-candidates", help="add every hit of a logged query")
    i.add_argument("file")
    i.add_argument("--query", required=True)
    i.add_argument("--tz", help="zone of timestamps without an offset")

    sub.add_parser("import-index", help="§2: import the whole headline collection "
                                        "from the data folder (once)")

    sub.add_parser("register-texts", help="D20: register every downloaded body "
                                          "(hash and D20 fields, candidates.lead and word_count)")
    sub.add_parser("reprepare", help="D20: prepare every registered body again with the "
                                     "current story_text.py")

    e = sub.add_parser("export-screening", help="write a screening sheet for one meeting")
    e.add_argument("--meeting", required=True)
    e.add_argument("--out", required=True, help="the sheet (CSV), in the data folder; its "
                                                "cleaned texts go to <name>_texts/ beside it")
    e.add_argument("--before-text-run-complete", metavar="REASON",
                   help="the screening gate's override only: export although some candidates have no body yet; logged")

    sub.add_parser("stale-e6", help="D6: confirmed E6 rows the rule no longer proposes")

    fc = sub.add_parser("format-check", help="§4: three stories in their coding text, and "
                                             "split counts over the pilot texts")
    fc.add_argument("--out", required=True, help="a folder in the data folder")

    lc = sub.add_parser("language-check", help="D1, C14: list texts that may not be in English")
    lc.add_argument("--out", required=True, help="CSV in the data folder")

    sr = sub.add_parser("section11-review", help="§6: one review file per document, removed spans and proposed causes")
    sr.add_argument("--out", required=True, help="a folder in the data folder")
    sr.add_argument("--previous", help="an earlier review's index.csv: rows not in it are marked new")
    sr.add_argument("--round", help="label of the review round, written beside each row added")
    sr.add_argument("--append", action="store_true",
                    help="keep the existing index.csv row for row and add only rows it lacks")

    sub.add_parser("assign-e5", help="D4: automatic E5 for alerts and stories under 100 "
                                     "words (after register-texts and section11)")

    rp = sub.add_parser("rule10-preview", help="§5: candidates the rule would remove, "
                                               "per meeting (counts only)")
    rp.add_argument("--worksheet", required=True, help="code_sets_worksheet.csv")
    rp.add_argument("--with-borderline", action="store_true")
    rp.add_argument("--equity-ric", default=r"^R:[A-Za-z0-9]{1,10}(?:_[a-z]{1,2})?\.[A-Z]{1,3}$")
    rp.add_argument("--out", help="JSON of the counts, in the data folder")

    pc = sub.add_parser("poll-candidates", help="D12: poll stories in the candidate list, "
                                                "beside the topic route (D12)")
    pc.add_argument("--out", required=True, help="a folder in the data folder")
    pc.add_argument("--views", action="store_true",
                    help="also write each poll story as plain text, for reading the figures")

    ar = sub.add_parser("apply-rule10", help="§5: apply an adopted metadata rule (never run)")
    ar.add_argument("--policy-codes", nargs="+", required=True)
    ar.add_argument("--equity-ric", required=True)
    ar.add_argument("--protocol-version", required=True, help="e.g. 1.0")

    an = sub.add_parser("analysis", help="analyses on the stored registry (D7, D18, D19, §5)")
    an.add_argument("which", choices=["volume-control", "sma-subset", "d18", "c11", "rule10",
                                      "d19-sample", "d19-agreement"])
    an.add_argument("--meetings", nargs="+", help="meeting IDs (default: all, where it applies)")
    an.add_argument("--deadlines", help="sma-subset: CSV with meeting_id and survey_deadline")
    an.add_argument("--policy-codes", nargs="+", help="rule10: the policy code set (§5)")
    an.add_argument("--equity-ric", help="rule10: regular expression for an equity-style RIC code")
    an.add_argument("--out", help="not used by d19-sample, which writes work/d19/")
    an.add_argument("--sheet", help="d19-agreement: the filled re-check sheet "
                                    "(default work/d19/d19_recheck.csv)")

    lr = sub.add_parser("log-review", help="record a review the protocol asks to be logged")
    lr.add_argument("--subject", required=True, choices=Registry.REVIEW_SUBJECTS)
    lr.add_argument("--ids", nargs="+", required=True,
                    help="candidate, document or story IDs reviewed")
    lr.add_argument("--finding", required=True, help="what the review found")
    lr.add_argument("--cause", required=True, choices=Registry.REVIEW_CAUSES)
    lr.add_argument("--note")
    rv = sub.add_parser("reviews", help="list the logged reviews")
    rv.add_argument("--subject", choices=Registry.REVIEW_SUBJECTS)

    bc = sub.add_parser("build-coding-texts", help="D13: the coding text of every document "
                                                   "(D13)")
    bc.add_argument("--meeting", help="only this meeting's documents")
    bc.add_argument("--documents", nargs="+", metavar="DOCUMENT_ID",
                    help="only these documents (the pilot's)")
    ct = sub.add_parser("coding-text", help="the coding-text view of given candidates, from "
                                            "their raw files (the §4 format check)")
    ct.add_argument("candidates", nargs="+", help="candidate_id or story_id")
    ct.add_argument("--out", required=True, help="a folder in the data folder")

    s11 = sub.add_parser("section11", help="§6: the text-preparation check across markup eras")
    s11.add_argument("--report", help="Markdown report (counts and IDs only); "
                                      "default <root>/reports/section11_<time>.md")
    s11.add_argument("--cases", help="CSV of cases with matched tokens, in the data folder; "
                                     "default <root>/reports/section11_cases_<time>.csv")
    s11.add_argument("--partial", action="store_true",
                     help="run although some candidates have no body (trial only)")

    a = sub.add_parser("apply-screening", help="apply a filled screening sheet")
    a.add_argument("file")

    d = sub.add_parser("add-document", help="register ranked stories as documents, using "
                                             "their bodies in texts.csv (§2)")
    d.add_argument("key", nargs="?", help="candidate_id or story_id")
    d.add_argument("--meeting", help="every ranked story of this meeting still to register")
    d.add_argument("--to-rank", type=int, help="with --meeting: every story ranked up to this "
                                               "rank, not only the selected and reserve")
    d.add_argument("--url")
    d.add_argument("--note", help="with a candidate: why it is registered; written to the log entry")

    x = sub.add_parser("exclude-after-read", help="D8: exclude a ranked document on its full text")
    x.add_argument("key")
    x.add_argument("--code", required=True, choices=[c.value for c in Code if c is not Code.E2])
    x.add_argument("--duplicate-of", help="for E6: candidate_id of the kept version")
    x.add_argument("--note")

    pl = sub.add_parser("add-poll", help="D12: record the Reuters poll for a meeting")
    pl.add_argument("--meeting", required=True)
    pl.add_argument("--story", required=True)
    pl.add_argument("--headline", required=True)
    pl.add_argument("--published", required=True)
    for k in ("hike", "hold", "cut"):
        pl.add_argument(f"--{k}", type=int, help="the count the story states; leave out a count "
                                                 "it does not state (stored empty, never 0)")
    pl.add_argument("--respondents", type=int, help="the total the story gives (n_respondents); "
                                                    "default the sum of the three counts")
    pl.add_argument("--majority", choices=("hike", "hold", "cut"),
                    help="a story that states the majority view but no counts (needs --note)")
    pl.add_argument("--sizes")
    pl.add_argument("--file", help="the story's own stored body: corpus/raw/<document_id>.html "
                                   "(the candidate list) or corpus/poll_bodies/<document_id>.html "
                                   "(the default); a path starting with corpus/ is read from "
                                   "the data folder (D12)")
    pl.add_argument("--tz")
    pl.add_argument("--note")

    pn = sub.add_parser("poll-note", help="D12: append to a recorded poll's note (logs old and new)")
    pn.add_argument("--meeting", required=True)
    pn.add_argument("--append", required=True, help="the text to append")

    n = sub.add_parser("no-poll", help="D12: record that a meeting has no poll")
    n.add_argument("--meeting", required=True)
    n.add_argument("--note")

    rk = sub.add_parser("rank", help="D7: rank the eligible stories of a meeting")
    rk.add_argument("--meeting", required=True)

    td = sub.add_parser("to-download", help="list the ranked stories not yet registered as documents")
    td.add_argument("--meeting", required=True)

    v = sub.add_parser("validate", help="check every row, link and (optionally) file")
    v.add_argument("--check-files", action="store_true")

    s = sub.add_parser("status", help="counts by meeting, period and status")
    s.add_argument("--meeting")

    cw = sub.add_parser("check-window", help="the end-of-screening check (D4): is the collection complete? (read-only)")
    cw.add_argument("--meeting", action="append",
                    help="check only this meeting; repeat for several (default: all 34)")
    cw.add_argument("--out", help="Markdown report; default <root>/reports/end_of_window_<time>.md")
    cw.add_argument("--csv", help="also write per-meeting counts to this CSV")
    return p


COMMANDS = {
    "init": cmd_init, "add-query": cmd_add_query, "import-candidates": cmd_import_candidates,
    "import-index": cmd_import_index,
    "register-texts": cmd_register_texts, "reprepare": cmd_reprepare,
    "stale-e6": cmd_stale_e6, "section11": cmd_section11,
    "log-review": cmd_log_review, "reviews": cmd_reviews, "analysis": cmd_analysis,
    "apply-rule10": cmd_apply_rule10, "format-check": cmd_format_check,
    "build-coding-texts": cmd_build_coding_texts, "coding-text": cmd_coding_text,
    "export-screening": cmd_export_screening, "apply-screening": cmd_apply_screening,
    "add-document": cmd_add_document, "exclude-after-read": cmd_exclude_after_read,
    "add-poll": cmd_add_poll, "poll-note": cmd_poll_note, "no-poll": cmd_no_poll, "poll-candidates": cmd_poll_candidates, "rule10-preview": cmd_rule10_preview, "assign-e5": cmd_assign_e5, "section11-review": cmd_section11_review, "language-check": cmd_language_check, "validate": cmd_validate,
    "rank": cmd_rank, "to-download": cmd_to_download,
    "status": cmd_status, "check-window": cmd_check_window,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        rc = COMMANDS[args.cmd](args, _root(args))
    except RegistryError as exc:
        print("REFUSED, nothing was written:", file=sys.stderr)
        for err in exc.errors:
            print("  " + err, file=sys.stderr)
        return 1
    except (KeyError, ValueError, FileNotFoundError, FileExistsError) as exc:
        print(f"REFUSED, nothing was written: {_short(exc)}", file=sys.stderr)
        return 1
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())
