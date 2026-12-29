"""The extraction commands (DESIGN.md §1, §6).

    record-retention   once: the basis for sending corpus text
    run-documents      build step 6: register the remaining run-set documents, build their coding texts
    corpus-freeze      once, after gold_freeze: log the run sets; every run reads its documents from it
    pilot              the prompt pilot on the selected main documents of 2023-03-16 and 2026-06-11
    prompt-freeze      once, after the pilot: log the prompt and schema SHA-256
    dateblind-check    the date-removal rule on the pilot meetings' documents, to read
    date-rule-freeze   once, before the main run: the rule's test cases, then its SHA-256
    run                --run-type main | rerun | extra_rerun --meeting M | date_blind; --resume RUN_ID
    verify RUN_ID      rewrite a run's claims, exclusions and failures from its stored calls
    estimate RUN_ID    token counts of a run, and the cost of N calls at given prices
    probe              once: the knowledge probe, one call per meeting; --resume RUN_ID
    live-test          the invented documents of extraction/live_test/; never analysed
    pilot-report RUN_ID  a pilot run's counts, and the exclusions to read

Every run refuses while the repository has uncommitted changes. Everything is
read from and written to the data folder ($THESIS_DATA, else ~/thesis-data).
Counts are printed, never document IDs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
for p in (REPO, REPO / "collection"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from extraction import client, corpus, live_test, pilot_report, probe, runs     # noqa: E402


def _root(args) -> Path:
    return Path(args.root or os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()


def documents(reg) -> list[dict]:
    """Every registered document with the registry fields a run needs: its
    candidate's period and status (selected, reserve, ...)."""
    from registry.schema import document_id_for
    cands = {document_id_for(c.story_id): c for c in reg.candidates if c.story_id}
    out = []
    for d in reg.documents:
        c = cands.get(d.document_id)
        out.append({"document_id": d.document_id, "meeting_id": d.meeting_id.isoformat(),
                    "period": c.period.value if c and c.period else "",
                    "status": c.status.value if c else "",
                    "source": d.source, "published_at": d.published_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "in_quiet_period": d.in_quiet_period, "coding_text_sha256": d.coding_text_sha256})
    return out


def pilot_documents(all_docs: list[dict]) -> list[dict]:
    """The pilot meetings' selected main documents, from the registry: for
    dateblind-check, which is not a run."""
    return [d for d in all_docs if d["status"] == "selected" and d["period"] == "main"
            and d["meeting_id"] in runs.PILOT_MEETINGS]


def select(all_docs: list[dict], run_type: str, meeting: str | None, entries: list[dict]) -> list[dict]:
    """The documents of a run type: those of its sets in the corpus_freeze
    entry (runs.RUN_SETS), with their registry fields; for an extra_rerun,
    those at the meeting. Refused without the freeze, or if a frozen
    document is no longer registered."""
    frozen = runs.frozen_documents(entries, run_type)
    by_id = {d["document_id"]: d for d in all_docs}
    missing = [d for d in frozen if d not in by_id]
    if missing:
        raise runs.Refused(f"{len(missing)} frozen documents are not registered documents")
    docs = [by_id[d] for d in sorted(frozen)]
    return [d for d in docs if d["meeting_id"] == meeting] if run_type == "extra_rerun" else docs


def _registry(root):
    from registry.store import Registry
    return Registry.load(root)


def _backend(args):
    return client.OpenAIBackend(max_output_tokens=args.max_output_tokens)


def _report(m: dict) -> None:
    print(f"run {m['run_id']} ({m['run_type']}): {len(m['documents'])} documents, "
          f"{m['tokens']['calls']} calls, failures {m['failures']['count']} {m['failures']['reasons']}")
    print(f"tokens: input {m['tokens']['input']}, cached {m['tokens']['cached']}, output {m['tokens']['output']}")
    print(f"model returned: {', '.join(m['model']['returned']) or '-'}")
    for w in m["gate"].get("warnings", []):
        print(f"WARNING: {w}")


def _go(args, root, run_type: str) -> int:
    reg = _registry(root)
    try:
        docs = select(documents(reg), run_type, getattr(args, "meeting", None), reg.log_entries())
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    backend = _backend(args)
    try:
        if args.resume:
            folder = root / runs.RUNS / args.resume
            if not (folder / "manifest.json").exists():
                sys.exit(f"no run {args.resume}")
            m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            if m["run_type"] != run_type:
                sys.exit(f"{args.resume} is a {m['run_type']} run")
        else:
            folder = runs.start(root, reg, backend, run_type, docs, getattr(args, "meeting", None))
            print(f"run folder: {folder} ({len(docs)} documents)")
        for w in json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["gate"].get("warnings", []):
            print(f"WARNING: {w}")
        m = runs.execute(root, reg, backend, folder, docs)
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    except (client.TransportError, client.RequestError) as e:
        sys.exit(f"stopped: {e}\nresume with --resume {folder.name}")
    _report(m)
    return 0


def cmd_record_retention(args, root) -> int:
    wording = args.wording if args.wording is not None else \
        Path(args.wording_file).read_bytes().decode("utf-8")       # exactly as saved
    try:
        d = runs.record_retention(_registry(root), args.date, args.source, wording,
                                  args.covers_abuse_monitoring == "yes")
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    print(f"retention_basis logged: {d['date']}, {d['source']}, "
          f"covers abuse-monitoring retention: {d['covers_abuse_monitoring_retention']}")
    return 0


def cmd_pilot(args, root) -> int:
    return _go(args, root, "pilot")


def cmd_run(args, root) -> int:
    return _go(args, root, args.run_type)


def cmd_prompt_freeze(args, root) -> int:
    try:
        d = runs.prompt_freeze(root, _registry(root))
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    print(f"prompt_freeze logged: prompt {d['prompt_sha256']}, schema {d['schema_sha256']}")
    return 0


def cmd_date_rule_freeze(args, root) -> int:
    try:
        d = runs.date_rule_freeze(root, _registry(root))
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    print(f"date_rule_freeze logged: dateblind.py {d['dateblind_sha256']}, {d['cases']} cases pass")
    return 0


def cmd_dateblind_check(args, root) -> int:
    docs = pilot_documents(documents(_registry(root)))
    try:
        n = runs.dateblind_check(root, docs, out_name=args.out)
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    print(f"{root / runs.DATEBLIND_CHECK.parent / (args.out or runs.DATEBLIND_CHECK.name)}: " + ", ".join(f"{k} {v}" for k, v in n.items()))
    return 0


def cmd_probe(args, root) -> int:
    backend = client.OpenAIBackend(max_output_tokens=args.max_output_tokens)
    try:
        folder = root / runs.RUNS / args.resume if args.resume else \
            probe.start(root, backend, args.knowledge_cutoff, args.cutoff_source)
        if not (folder / "manifest.json").exists():
            sys.exit(f"no probe {args.resume}")
        m = probe.execute(root, backend, folder)
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    except (client.TransportError, client.RequestError) as e:
        sys.exit(f"stopped: {e}\nresume with --resume {folder.name}")
    print(f"probe {m['run_id']}: {m['tokens']['calls']} calls, failures {m['failures']['count']}")
    print(json.dumps(m["report"], indent=1))
    return 0


def cmd_live_test(args, root) -> int:
    try:
        rep = live_test.run(root, client.OpenAIBackend(max_output_tokens=args.max_output_tokens))
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    return 0


def cmd_pilot_report(args, root) -> int:
    try:
        out, counts = pilot_report.report(root, args.run_id)
    except runs.Refused as e:
        sys.exit(f"refused: {e}")
    for k, v in counts.items():
        print(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    print(f"written: {out} (the exclusions to read are in the file only)")
    return 0


def _meetings(root):
    from analysis import meetings
    return meetings.load(root, probe=False)


def cmd_run_documents(args, root) -> int:
    reg = _registry(root)
    rep = corpus.register_run_documents(reg, _meetings(root))
    print("volume control (main ranks up to 10 + q): meeting, q, set size, newly registered")
    for m, v in rep["volume"].items():
        print(f"  {m}  q {v['q']}  size {v['size']}  new {v['new']}" + ("  SHORT" if v["short"] else ""))
    short = [m for m, v in rep["volume"].items() if v["short"]]
    print(f"  total new {sum(v['new'] for v in rep['volume'].values())}; short: {', '.join(short) or 'none'}")
    print("SMA-deadline check (first ten pre-deadline stories): meeting, set size, newly registered")
    for m, v in rep["sma_check"].items():
        print(f"  {m}  size {v['size']}  new {v['new']}")
    print(f"  {len(rep['sma_check'])} meetings, total new {sum(v['new'] for v in rep['sma_check'].values())}")
    print(f"coding texts built: {rep['coding_texts_built']}")
    return 0


def cmd_corpus_freeze(args, root) -> int:
    reg = _registry(root)
    entries = reg.log_entries()
    excluded = corpus.excluded_documents(reg)
    try:
        e = corpus.freeze(root, reg, corpus.run_sets(reg, _meetings(root)),
                          {d.document_id: d.coding_text_sha256 for d in reg.documents},
                          excluded, corpus.gold_order_kept(root, entries, excluded))
    except runs.Refused as err:
        sys.exit(f"refused: {err}")
    at = runs.corpus_freeze_entry(reg.log_entries())["at_utc"]
    print(f"corpus_freeze logged at {at}")
    for name, s in e["sets"].items():
        print(f"  {name}: {s['count']} documents, SHA-256 {s['sha256']}")
    print(f"  all sets: SHA-256 {e['sha256']}")
    return 0


def cmd_verify(args, root) -> int:
    n = runs.reverify(root, args.run_id)
    print(", ".join(f"{k} {v}" for k, v in n.items()))
    return 0


def cmd_estimate(args, root) -> int:
    path = root / runs.RUNS / args.run_id / "manifest.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    try:
        e = runs.estimate(m, args.documents or m["tokens"]["calls"], args.price_input,
                          args.price_cached, args.price_output)
    except runs.Refused as err:
        sys.exit(f"refused: {err}")
    print(f"from {e['from_run']}: {e['calls']} calls, tokens {e['tokens']}")
    print(f"per call: {e['per_call']}")
    print(f"{e['documents']} documents at {args.price_input}/{args.price_cached}/{args.price_output} "
          f"per million (input/cached/output): {e['cost']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", help="data root; default $THESIS_DATA, else ~/thesis-data")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record-retention", help="once: the basis for sending corpus text")
    r.add_argument("--date", required=True, help="the date of the confirmation, YYYY-MM-DD")
    r.add_argument("--source", required=True, help="who confirmed it, and how (the library's email, ZDR, ...)")
    w = r.add_mutually_exclusive_group(required=True)
    w.add_argument("--wording", help="the confirmation's wording, verbatim")
    w.add_argument("--wording-file", help="a UTF-8 file holding the wording, read exactly as saved")
    r.add_argument("--covers-abuse-monitoring", required=True, choices=("yes", "no"),
                   help="whether the wording covers the provider's 30-day abuse-monitoring retention")
    for name, help_ in (("pilot", "the prompt pilot"), ("run", "a frozen-prompt run")):
        s = sub.add_parser(name, help=help_)
        if name == "run":
            s.add_argument("--run-type", required=True,
                           choices=("main", "rerun", "extra_rerun", "date_blind", "second_model"))
            s.add_argument("--meeting", help="extra_rerun: the gold meeting")
        s.add_argument("--resume", metavar="RUN_ID", help="continue a stopped run")
        s.add_argument("--max-output-tokens", type=int, default=client.MAX_OUTPUT_TOKENS)
    sub.add_parser("run-documents", help="build step 6: register the volume-control and SMA-check "
                                         "documents, build missing coding texts")
    sub.add_parser("corpus-freeze", help="once: log the run sets with their coding-text SHA-256")
    sub.add_parser("prompt-freeze", help="once, after the pilot: log the prompt and schema SHA-256")
    sub.add_parser("date-rule-freeze", help="once, before the main run: run the rule's cases, "
                                            "log the SHA-256 of dateblind.py")
    dc = sub.add_parser("dateblind-check", help="the rule on the pilot meetings' documents, written "
                                                "to work/dateblind_check.txt to read")
    dc.add_argument("--out", help="another file name in work/, e.g. dateblind_check_2.txt")
    pr = sub.add_parser("probe", help="once: the knowledge probe (row 84)")
    pr.add_argument("--resume", metavar="RUN_ID", help="continue a stopped probe")
    pr.add_argument("--knowledge-cutoff", metavar="DATE", help="the provider's stated knowledge cutoff")
    pr.add_argument("--cutoff-source", help="where the cutoff is stated (page, date read)")
    pr.add_argument("--max-output-tokens", type=int, default=client.MAX_OUTPUT_TOKENS)
    prp = sub.add_parser("pilot-report", help="a pilot run's counts, and the exclusions to read")
    prp.add_argument("run_id")
    lt = sub.add_parser("live-test", help="invented texts only: does the provider accept the schema")
    lt.add_argument("--max-output-tokens", type=int, default=client.MAX_OUTPUT_TOKENS)
    v = sub.add_parser("verify", help="rewrite a run's CSVs from its stored calls")
    v.add_argument("run_id")
    e = sub.add_parser("estimate", help="token counts of a run, and the cost of N calls")
    e.add_argument("run_id")
    e.add_argument("--documents", type=int, help="calls to price; default the run's")
    for k in ("input", "cached", "output"):
        e.add_argument(f"--price-{k}", type=float, required=True, help=f"price per million {k} tokens")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = _root(args)
    return {"record-retention": cmd_record_retention, "pilot": cmd_pilot, "run": cmd_run,
            "prompt-freeze": cmd_prompt_freeze, "verify": cmd_verify, "estimate": cmd_estimate,
            "date-rule-freeze": cmd_date_rule_freeze, "dateblind-check": cmd_dateblind_check,
            "probe": cmd_probe, "live-test": cmd_live_test,
            "run-documents": cmd_run_documents, "corpus-freeze": cmd_corpus_freeze,
            "pilot-report": cmd_pilot_report}[args.cmd](args, root) or 0


if __name__ == "__main__":
    sys.exit(main())
