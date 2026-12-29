"""The pilot report (DESIGN.md §2): what a prompt-pilot run is judged by.

Counts schema failures, rejected rows, direction labels per criterion, forced
branches, `other` and exclusions. A file in the data folder lists in full every
exclusion whose sentence names a Governing Council member or cites sources, for
the author to read. Rejection types here are mechanical; on the gold meetings
they are assigned by hand.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from claims import span as spans

from .runs import RUNS, Refused, load_record

WORK = Path("work")

# Governing Council members, 21 July 2022 - 10 September 2026, by the surname
# as written in news text (diacritics are removed before matching). Sources:
# the ECB's pages on the Executive Board and the Governing Council
# (ecb.europa.eu/ecb/orga/decisions/govc), and for the 2025-2026 changes
# en.wikipedia.org/wiki/Boris_Vujčić, en.wikipedia.org/wiki/Primož_Dolenc and
# HCOB "ECB Watcher" (30.01.2026), read 14.11.2026. The list errs on the
# side of inclusion: an extra name only adds an exclusion to read.
MEMBERS = {
    # Executive Board
    "Lagarde": "President", "de Guindos": "Vice-President to 31.05.2026",
    "Vujcic": "Vice-President from 01.06.2026; Croatia's governor before",
    "Lane": "Executive Board", "Schnabel": "Executive Board", "Elderson": "Executive Board",
    "Panetta": "Executive Board to 31.10.2023; Italy's governor from 01.11.2023",
    "Cipollone": "Executive Board from 01.11.2023",
    # national central bank governors
    "Holzmann": "Austria to 08.2025", "Kocher": "Austria from 09.2025",
    "Wunsch": "Belgium", "Radev": "Bulgaria from 01.2026", "Zigman": "Croatia from 2026",
    "Herodotou": "Cyprus to 2024", "Patsalides": "Cyprus from 2024",
    "Muller": "Estonia (Madis Müller)", "Rehn": "Finland", "Villeroy": "France",
    "Nagel": "Germany", "Stournaras": "Greece", "Makhlouf": "Ireland",
    "Visco": "Italy to 31.10.2023", "Kazaks": "Latvia", "Simkus": "Lithuania",
    "Reinesch": "Luxembourg", "Scicluna": "Malta to 31.12.2025", "Demarco": "Malta from 2026",
    "Knot": "Netherlands to 06.2025", "Sleijpen": "Netherlands from 07.2025",
    "Centeno": "Portugal to 2025", "Santos Pereira": "Portugal from 2025",
    "Kazimir": "Slovakia", "Vasle": "Slovenia to 2025", "Dolenc": "Slovenia from 03.2026",
    "Hernandez de Cos": "Spain to 06.2024", "Escriva": "Spain from 09.2024",
}
MEMBER = re.compile(r"\b(" + "|".join(re.escape(n) for n in sorted(MEMBERS, key=len, reverse=True)) + r")\b")
SOURCES = re.compile(r"\b(sources?|officials?|policy ?makers?|people familiar|person familiar"
                     r"|familiar with)\b", re.IGNORECASE)
LABEL = re.compile(r"^\s*S\d+\b")


def plain(text: str) -> str:
    """Diacritics removed, so "Vujčić" matches "Vujcic"."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def flags(text: str) -> list[str]:
    t = plain(text)
    return sorted({f"member: {m}" for m in MEMBER.findall(t)} | {f"cites: {s.lower()}" for s in SOURCES.findall(t)})


def rejection(span: str, sentences: list[str]) -> str:
    if LABEL.match(span):
        return "label"
    target = spans.normalise(span)
    return "part_of_text" if target and target in spans.normalise(spans.document_text(sentences)) else "not_in_text"


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def report(root: Path, run_id: str) -> tuple[Path, dict]:
    folder = root / RUNS / run_id
    m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if m["run_type"] != "pilot":
        raise Refused(f"{run_id} is a {m['run_type']} run; the pilot report reads pilot runs only")
    if not m["ended_utc"]:
        raise Refused(f"{run_id} has not finished")
    out = root / WORK / f"pilot_report_{run_id}.txt"
    if out.exists():
        raise Refused(f"{out} exists; it is never overwritten")
    claims, exclusions = _read(folder / "claims.csv"), _read(folder / "exclusions.csv")
    failures = _read(folder / "failures.csv")
    texts = {}

    def sentences(doc):
        if doc not in texts:
            texts[doc] = [s["text"] for s in load_record(root, doc)["sentences"]]
        return texts[doc]

    rejected = Counter()
    for kind, rows in (("claim", claims), ("exclusion", exclusions)):
        for r in rows:
            if r["span_verified"] != "True":
                rejected[f"{kind} {rejection(r['verbatim_span'], sentences(r['document_id']))}"] += 1
    labels = defaultdict(Counter)
    for r in claims:
        labels[r["criterion"]][r["direction"] or "(none)"] += 1
    counts = {
        "documents": len(m["documents"]), "calls": m["tokens"]["calls"],
        "failures": dict(Counter(f["reason"] for f in failures)),
        "schema_failures": sum(f["reason"] == "schema" for f in failures),
        "claims": len(claims), "exclusions": len(exclusions),
        "rejected": dict(sorted(rejected.items())),
        "labels": dict(Counter(r["direction"] or "(none)" for r in claims)),
        "labels_per_criterion": {c: dict(labels[c]) for c in sorted(labels)},
        "forced_branches": dict(Counter(r["criterion"] for r in claims if r["forced_branch"] == "True")),
        "other": sum(r["criterion"] == "other" for r in claims),
        "exclusions_by_reason": dict(Counter(r["reason"] for r in exclusions)),
    }
    to_read = [(r, flags(r["verbatim_span"])) for r in exclusions]
    to_read = [(r, f) for r, f in to_read if f]
    counts["exclusions_to_read"] = len(to_read)

    lines = [f"Pilot report: {run_id}", f"prompt {m['hashes']['prompt_sha256']}",
             f"schema {m['hashes']['schema_sha256']}", "", "== Counts"]
    lines += [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in counts.items()]
    lines += ["", "== Exclusions that name a Governing Council member or cite sources (read each:",
              "   is it an outsider's expectation, or a member's own view, codebook §6?)", ""]
    for r, f in to_read:
        where = (f"S{r['sentence_first']}" + (f"-S{r['sentence_last']}" if r["sentence_last"] != r["sentence_first"] else "")
                 if r["span_verified"] == "True" else "span not verified")
        lines += [f"-- {r['document_id']} {where} | {r['reason']} | {', '.join(f)}", r["verbatim_span"], ""]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, counts
