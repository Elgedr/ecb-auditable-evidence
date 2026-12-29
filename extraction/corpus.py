"""The run sets and the corpus freeze (DESIGN.md §7, §9 step 6).

Build step 6 registers the volume-control and SMA-check stories that are not
documents yet, and builds any missing coding text. It changes no screening
decision.

The corpus freeze, made once, logs each run set with the SHA-256 of every
document's coding text. Every run reads its documents from it.

| Set       | Documents |
| --------- | --------- |
| pilot     | the selected main documents of 2023-03-16 and 2026-06-11 |
| main      | selected main + selected quiet + the volume control, all 34 meetings |
| sma_check | the SMA-check stories at the 24 meetings from 2023-10-26 |
| gold      | the gold documents not excluded: the date-blind run and the re-runs |

Only counts and hashes are printed.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from claims import gold as gold_mod

from .runs import CORPUS_SETS, PILOT_MEETINGS, Refused, _last, load_record
from .view import CodingTextChanged, check_record

VOLUME_NOTE = "volume control (D7, D9)"
SMA_NOTE = "SMA-deadline check (row 155)"


def list_sha256(pairs: list[list[str]]) -> str:
    return hashlib.sha256(json.dumps(pairs, separators=(",", ":")).encode("utf-8")).hexdigest()


def overall_sha256(lists: dict[str, list[list[str]]]) -> str:
    return hashlib.sha256(json.dumps(lists, sort_keys=True, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()


# --- from the registry ------------------------------------------------------------

def run_sets(reg, meetings) -> dict[str, list[str]]:
    """The four sets, each a sorted list of document IDs (analysis/docsets.py)."""
    from analysis import docsets
    s = docsets.build(reg, meetings)
    flat = lambda *names: sorted({d for n in names for ds in s[n].values() for d in ds})
    return {"pilot": sorted(d for m in PILOT_MEETINGS for d in s["main"].get(m, [])),
            "main": flat("main", "quiet", "volume"),
            "sma_check": flat("sma_check"),
            "gold": flat("gold")}


def register_run_documents(reg, meetings) -> dict:
    """Steps 1-3. Returns what may be printed: counts per meeting."""
    from analysis import docsets
    from registry.analyses import sma_subset, volume_control_set
    have = {d.story_id for d in reg.documents}
    story = {c.candidate_id: c.story_id for c in reg.candidates}
    volume, vol_new = {}, []
    for m in meetings:
        v = volume_control_set(reg, m.meeting_id)
        new = [c for c in v["candidates"] if story[c] not in have]
        volume[m.meeting_id] = {"q": v["q"], "size": len(v["candidates"]), "new": len(new),
                                "short": v["short"]}
        vol_new += new
        have |= {story[c] for c in new}
    if vol_new:
        reg.add_listed_documents(vol_new, VOLUME_NOTE)
    from analysis import config
    dl = {k: v for k, v in docsets.deadlines().items()
          if k in {m.meeting_id for m in meetings} and k >= config.SMA_FROM.isoformat()}
    sma, sma_new = {}, []
    for row in sma_subset(reg, dl):
        new = [c for c in row["model_check"] if story[c] not in have]
        sma[row["meeting_id"]] = {"size": len(row["model_check"]), "new": len(new)}
        sma_new += new
        have |= {story[c] for c in new}
    if sma_new:
        reg.add_listed_documents(sma_new, SMA_NOTE)
    sets = run_sets(reg, meetings)
    wanted = {d for ds in sets.values() for d in ds}
    todo = sorted(d.document_id for d in reg.documents
                  if d.document_id in wanted and d.coding_text_sha256 is None)
    built = reg.build_coding_texts(document_ids=todo)["built"] if todo else 0
    return {"volume": volume, "sma_check": sma, "coding_texts_built": built}


def excluded_documents(reg) -> set[str]:
    from registry.schema import Status, document_id_for
    return {document_id_for(c.story_id) for c in reg.candidates
            if c.story_id and c.status is Status.excluded}


def gold_order_kept(root: Path, entries: list[dict], excluded: set[str]) -> list[str]:
    """The stored gold order, checked against its logged SHA-256, less the
    documents excluded after reading."""
    path = root / gold_mod.ORDER_FILE
    if not path.exists():
        raise Refused(f"no gold order at {path}")
    if gold_mod.logged_sha256(entries) != gold_mod.sha256(path):
        raise Refused(f"{path} does not hash to its logged SHA-256")
    return [d for d in gold_mod.read_order(path) if d not in excluded]


# --- the freeze -------------------------------------------------------------------

def freeze(root: Path, log, sets: dict[str, list[str]], registered: dict[str, str | None],
           excluded: set[str], gold_order: list[str]) -> dict:
    """Log corpus_freeze, once. sets: set -> document IDs; registered:
    document -> registered coding-text SHA-256 (documents.csv); excluded:
    documents excluded after reading; gold_order: the gold order's documents
    not excluded. Refused unless gold_freeze exists; the gold set is exactly
    gold_order; every listed document is registered, not excluded, and has a
    stored coding text that hashes to its registered SHA-256."""
    entries = log.log_entries()
    if _last(entries, "corpus_freeze"):
        raise Refused("the registry log already has a corpus_freeze entry; it is written once")
    if not _last(entries, "gold_freeze"):
        raise Refused("no gold_freeze entry: the corpus is frozen after the gold standard")
    if set(sets) != set(CORPUS_SETS):
        raise Refused(f"the run sets are {', '.join(CORPUS_SETS)}")
    if sorted(sets["gold"]) != sorted(gold_order) or len(set(gold_order)) != len(gold_order):
        raise Refused(f"the selected main documents of the gold meetings ({len(sets['gold'])}) are not "
                      f"exactly the gold order's documents not excluded ({len(gold_order)})")
    problems = Counter()
    for name in CORPUS_SETS:
        for d in sets[name]:
            if d in excluded:
                problems[f"{name}: excluded"] += 1
            elif d not in registered:
                problems[f"{name}: not a registered document"] += 1
            elif not registered[d]:
                problems[f"{name}: no coding text built"] += 1
            else:
                try:
                    check_record(load_record(root, d), registered[d])
                except (Refused, CodingTextChanged):
                    problems[f"{name}: stored coding text does not hash to the registered SHA-256"] += 1
    if problems:
        raise Refused("nothing frozen: " + "; ".join(f"{k} {v}" for k, v in sorted(problems.items())))
    lists = {name: [[d, registered[d]] for d in sorted(set(sets[name]))] for name in CORPUS_SETS}
    entry = {"sets": {name: {"count": len(lists[name]), "sha256": list_sha256(lists[name]),
                             "documents": lists[name]} for name in CORPUS_SETS},
             "sha256": overall_sha256(lists)}
    log.log_event("corpus_freeze", entry)
    return entry
