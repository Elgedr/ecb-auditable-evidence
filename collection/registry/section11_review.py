"""Review files for the §6 check: one file per document.

Each file shows every span the cleaning removed, the rule that removed it, and
a proposed cause for each failure: a content difference or a cleaning error.
The author checks each proposal against the spans shown, and the review is
logged as "proposed by Claude Code, checked by the author". Everything goes to
the data folder; the registry is not changed.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from . import cleaning_trace

CONTENT, ERROR = "content difference", "cleaning error"
# Exchange suffixes of RICs: a RIC-like token ending in one is a code.
RIC_SUFFIXES = set("L DE PA MI MC AS BR LS VI ST CO HE OL SW S N O OQ K P A T HK SS SZ TO AX NS "
                   "BO KS SA MX IR I F AT WA PR BU IS JO SI TW TA KQ NZ DU AD QA CA".split())
PROSE_WORDS = 13          # a removed span this long, ending like a sentence, may be prose
_SENTENCE_END = re.compile(r"[.!?][\"'”’)]*$")
# Update notes and opinion disclaimers are long and end in a full stop, but are not prose.
_NOTE_LIKE = re.compile(r"^(?:Repeats|Adds|Updates|Corrects|Refiles|Recasts|Removes|Changes|"
                        r"Fixes|Clarifies|Rewrites|Reissues|Inserts|This story)\b|"
                        r"opinions expressed (?:here )?are", re.IGNORECASE)


def lists(result: dict) -> dict[str, list[str]]:
    """List name -> document IDs, as the §6 result gives them."""
    out = {f"sample_{era}": ids for era, ids in result["review_sample"].items()}
    for g in result["groups"]:
        for t in g["triggers"]:
            for era, ids in t["review"].items():
                if ids:
                    name = re.sub(r"[^A-Za-z0-9]+", "_", g["group"]).strip("_") or "none"
                    out[f"group_{name}_{t['measure']}_{era}"] = ids
    out["ric_matches"] = sorted(d.document_id for d in result["_docs"] if "code:ric" in d.failures)
    return out


def _prose(r: cleaning_trace.Removal) -> bool:
    """A removed span that may be prose: long and ending like a sentence,
    removed by a rule meant for short items (front matter, credits, the
    text before "(Reuters) -")."""
    short_rules = ("front matter", "credit", "dateline (text up to", "double brackets",
                   "bracketed name", "CLICK HERE")
    return (any(k in r.rule for k in short_rules) and len(r.text.split()) >= PROSE_WORDS
            and bool(_SENTENCE_END.search(r.text)) and not r.text.startswith("(")
            and not _NOTE_LIKE.search(r.text))


def propose(d, t, tr: cleaning_trace.Trace) -> list[tuple[str, str, str]]:
    """(failure, proposed cause, basis) for each of a document's failures."""
    out = []
    prose = [r for r in tr.removals if _prose(r)]
    for f in d.failures:
        if f == "lead_not_first":
            marked = sorted({r.rule for r in tr.removals if r.marked})
            if not tr.raw_lead.strip():
                out.append((f, CONTENT, "the lead marker holds no words"))
            elif tr.lead_offset is not None:
                out.append((f, CONTENT, f"the lead starts at word {tr.lead_offset}, after "
                                        "paragraphs Reuters placed before it"))
            elif any(_prose(r) for r in tr.removals if r.marked):
                out.append((f, ERROR, "the marked lead was removed as " + ", ".join(marked)
                                      + ", but it reads like prose"))
            else:
                out.append((f, CONTENT, "the marker wraps only what D20 removes: "
                                        + ", ".join(marked)))
        elif f in ("kept_share_below_0.5", "under_100_by_cleaning"):
            if prose:
                out.append((f, ERROR, f"{len(prose)} removed span(s) read like prose: "
                                      + "; ".join(sorted({r.rule for r in prose}))))
            else:
                big = sorted({r.rule for r in tr.removals})
                out.append((f, CONTENT, "only items D20 removes by design: " + ", ".join(big)))
        elif f == "front_matter_flag":
            front = [r for r in tr.removals if r.rule.startswith("front matter")]
            if any(_prose(r) for r in front):
                out.append((f, ERROR, "a paragraph removed as front matter reads like prose"))
            else:
                out.append((f, CONTENT, "the removed front matter is notes, bylines or a "
                                        "disclaimer (" + str(sum(len(r.text.split()) for r in front))
                                        + " words)"))
        elif f.startswith("code:"):
            kind = f.split(":", 1)[1]
            tokens = d.matches.get(kind, [])
            if kind == "ric":
                real = [x for x in tokens if x.rsplit(".", 1)[-1] in RIC_SUFFIXES]
                out.append((f, ERROR, f"RIC left in the text: {', '.join(real)}") if real else
                           (f, CONTENT, f"not a RIC: {', '.join(tokens)}"))
            elif kind == "handle":
                text = " ".join(tr.paragraphs)
                credit = [x for x in tokens if re.search(r"\([^()]*" + re.escape(x) + r"[^()]*\)", text)]
                out.append((f, ERROR, f"a credit left in the text ({', '.join(credit)})") if credit else
                           (f, CONTENT, f"a handle in the prose ({', '.join(tokens)})"))
            else:
                out.append((f, ERROR, f"{kind} left in the text: {', '.join(tokens)}"))
        else:
            out.append((f, CONTENT, "no rule for this failure type; read the file"))
    return out


def propose_group(measure: str, t, c, tr: cleaning_trace.Trace) -> tuple[str, str, str]:
    """(measure, cause, basis) for a document on a group trigger's review list,
    which is read whatever its own failures: why it is extreme or flagged."""
    f = f"group:{measure}"
    prose = [r for r in tr.removals if _prose(r)]
    if prose:
        return (f, ERROR, f"{len(prose)} removed span(s) read like prose: "
                          + "; ".join(sorted({r.rule for r in prose})))
    if measure == "empty_share" or not tr.paragraphs:
        return (f, CONTENT, f"no text: urgency {c.urgency} ("
                            + ("an alert" if c.urgency == 1 else "a story with no text body") + ")")
    rules = Counter(r.rule for r in tr.removals)
    top = ", ".join(f"{rule} ({n})" for rule, n in rules.most_common(4)) or "nothing removed"
    if measure == "under_100_share":
        return (f, CONTENT, f"a short item, {t.body_word_count} words; removed: {top}")
    return (f, CONTENT, f"removed by design: {top}")


def document_file(d, t, c, tr: cleaning_trace.Trace, proposals) -> str:
    lead = ("the marker holds no words" if not tr.raw_lead.strip() else
            f"kept, starting at word {tr.lead_offset}" if tr.lead_offset is not None else
            "removed: " + ", ".join(sorted({r.rule for r in tr.removals if r.marked})))
    lines = [f"Document {d.document_id}   candidate {d.candidate_id}   {d.era} markup, "
             f"{d.archive} archive format, group {d.group}",
             f"Headline: {c.headline}",
             f"Words: raw {t.raw_word_count}, cleaned {t.body_word_count}, kept_share {t.kept_share}; "
             f"lead_route {t.lead_route.value if t.lead_route else '-'}",
             "", "PROPOSED (to be checked by the author)"]
    lines += [f"  {f}: {cause} -- {basis}" for f, cause, basis in proposals]
    lines += ["", f"LEAD: {lead}", f"  marked lead, raw: {tr.raw_lead or '(none)'}",
              "", f"REMOVED SPANS ({len(tr.removals)}), in the order D20 removes them; "
                  "[lead] = inside the lead marker"]
    for k, r in enumerate(tr.removals, 1):
        lines.append(f"  {k:>3}. {r.rule}{' [lead]' if r.marked else ''} (paragraph {r.block}): "
                     f"{r.text}")
    lines += ["", "CLEANED TEXT (D20)", ""] + (tr.paragraphs or ["(empty)"])
    return "\n".join(lines) + "\n"


def previous_cases(index: Path) -> set[tuple[str, str]]:
    """(document, failure) pairs of an earlier review's index.csv."""
    with index.open(encoding="utf-8-sig") as fh:
        return {(r["document_id"], r["failure"]) for r in csv.DictReader(fh)}


def write(reg, result: dict, out: Path, previous: set[tuple[str, str]] | None = None,
          append: bool = False, round_label: str = "") -> dict[str, int]:
    """With append, an existing index.csv is kept row for row (with anything
    filled in) and only rows it does not hold are added at the end."""
    docs = {d.document_id: d for d in result["_docs"]}
    texts = {t.document_id: t for t in reg.texts}
    cands = {c.candidate_id: c for c in reg.candidates}
    named = lists(result)
    folder = out / "documents"
    folder.mkdir(parents=True, exist_ok=True)
    measures: dict[str, set[str]] = {}
    for name, ids in named.items():
        m = re.match(r"group_.+?_(kept_share_median|link_share_median|empty_share|under_100_share)_",
                     name)
        for doc_id in ids:
            measures.setdefault(doc_id, set()).update({m.group(1)} if m else set())
    proposed: dict[str, list] = {}
    for doc_id in sorted({i for ids in named.values() for i in ids}):
        d, t = docs[doc_id], texts[doc_id]
        c = cands[d.candidate_id]
        tr = cleaning_trace.trace((reg.root / t.raw_path).read_text(encoding="utf-8"))
        proposed[doc_id] = propose(d, t, tr) + [propose_group(m, t, c, tr)
                                                for m in sorted(measures[doc_id])]
        (folder / f"{doc_id}.txt").write_text(document_file(d, t, c, tr, proposed[doc_id]),
                                              encoding="utf-8")
    fields = ["list", "document_id", "candidate_id", "era", "group", "failure",
              "new_since_previous_review", "added_in_round", "proposed_cause", "proposed_basis",
              "author_cause", "author_note"]
    new_rows = added = 0
    index = out / "index.csv"
    kept = list(csv.DictReader(index.open(encoding="utf-8-sig"))) if append and index.exists() else []
    have = {(r["list"], r["document_id"], r["failure"]) for r in kept}
    with index.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in fields} for r in kept)
        for name, ids in named.items():
            group = re.match(r"group_.+?_(kept_share_median|link_share_median|empty_share|"
                             r"under_100_share)_", name)
            for doc_id in ids:
                d = docs[doc_id]
                # On a group list: the group measure; on a sample or the RIC list: the failures.
                rows = [p for p in proposed[doc_id] if (p[0] == f"group:{group.group(1)}" if group
                                                        else not p[0].startswith("group:"))]
                for f, cause, basis in rows:
                    if (name, doc_id, f) in have:
                        continue
                    added += bool(kept)
                    is_new = previous is not None and (doc_id, f) not in previous
                    new_rows += is_new
                    w.writerow({"list": name, "document_id": doc_id, "candidate_id": d.candidate_id,
                                "era": d.era, "group": d.group, "failure": f,
                                "new_since_previous_review": ("yes" if is_new else "no")
                                if previous is not None else "",
                                "added_in_round": round_label,
                                "proposed_cause": cause, "proposed_basis": basis,
                                "author_cause": "", "author_note": ""})
    return {"documents": len(proposed), "lists": len(named), "new_rows": new_rows, "added": added,
            "cleaning_error_proposed": sum(any(c == ERROR for _, c, _ in p) for p in proposed.values())}
